"""Delivery simulation — 100 runs. python3 tests/sim.py [--runs 100] [--seed 1]

Each run boots kokjip on 8794 with a fresh data folder and the fakes on 8795, then:
  destinations: a random subset of github · slack · email · webhook · atelier · kokbar · file
  pictures 0–10 · message length 1 / 300 / 4900 · pins 0–5 · 1–8 reports sent at once
  fault: none · 5xx · timeout · slow · restart (server stopped mid-retry, started again) · mixed
  bad input: too-large body · wrong origin · honeypot · flood (over the per-minute limit)
Checks every run:
  every accepted report is in reports.jsonl · every destination got it exactly once · retries arrived ·
  refusals have the right status code · honeypot kept nothing.
Writes tests/SIM-RESULT.md. Exit 1 if any run fails.
"""
import argparse
import concurrent.futures as cf
import json
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakes  # noqa: E402
import helpers as H  # noqa: E402
from kokjip import config  # noqa: E402
from kokjip import server as kserver  # noqa: E402

FAULTS = ['none', '5xx', 'timeout', 'slow', 'restart', 'mixed']
BAD = ['large', 'origin', 'honeypot', 'flood']
FLOOD_KEY = 'pk_flood_999999'
FLOOD_LIMIT = 5
HTTP_ROUTES = {'github': 'github', 'slack': 'slack', 'webhook': 'webhook', 'kokbar': 'kokbar', 'email': 'smtp'}


def plan_for(fault, rnd):
    if fault == 'none':
        return ['ok']
    if fault == '5xx':
        return [rnd.choice(['500', '502', '503', '429'])] * rnd.randint(1, 3) + ['ok']
    if fault == 'timeout':
        return ['timeout'] + ['ok']
    if fault == 'slow':
        return ['slow']
    if fault == 'restart':
        return ['503']           # keeps failing until the restart changes the plan
    return [rnd.choice(['500', 'timeout', 'slow', '503', 'ok']) for _ in range(rnd.randint(1, 3))] + ['ok']


def raw_cfg(tmp, combo):
    raw = H.raw_config(tmp, combo, limits={'per_minute': 1000, 'per_hour': 100000, 'ip_per_minute': 100000,
                                           'max_body_mb': 6, 'max_image_mb': 1})
    raw['projects'].append({'name': 'flood', 'key': FLOOD_KEY, 'origins': [H.ORIGIN], 'send_to': []})
    return raw


def count_in(hub, route, rid):
    n = 0
    for c in hub.got(route):
        blob = c['raw'] if route == 'smtp' else c['body']
        if rid.encode() in blob:
            n += 1
    return n


def delivered_counts(tmp, hub, combo, rid):
    out = {}
    for d in combo:
        if d in HTTP_ROUTES:
            out[d] = count_in(hub, HTTP_ROUTES[d], rid)
        elif d == 'atelier':
            p = os.path.join(tmp, 'atelier-cards.json')
            out[d] = sum(1 for c in json.load(open(p))['cards'] if c['id'] == rid) if os.path.exists(p) else 0
        elif d == 'file':
            p = os.path.join(tmp, 'out.md')
            out[d] = open(p).read().count(f'<!-- kokjip:{rid} -->') if os.path.exists(p) else 0
    return out


def run_one(i, rnd, hub):
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix=f'kokjip-sim-{i}-')
    k = rnd.randint(0, 7)
    combo = rnd.sample(H.ALL, k)
    n_img = rnd.randint(0, 10)
    msg_len = rnd.choice([1, 300, 4900])
    pins = rnd.randint(0, 5)
    fault = FAULTS[i % len(FAULTS)] if i < 60 else rnd.choice(FAULTS)
    conc = rnd.randint(1, 8)
    bad = rnd.sample(BAD, rnd.randint(0, 4))
    hub.reset()
    hub.timeout_s = 1.3
    for d, route in HTTP_ROUTES.items():
        hub.plan(route, plan_for(fault, rnd))
    problems = []
    srv = None
    try:
        cfg = config.from_dict(raw_cfg(tmp, combo), base=tmp)
        srv, app = kserver.start(cfg, log=lambda m: None)

        def one(j):
            body = H.report_body(message=('가' * msg_len), pins=pins, images=n_img if j == 0 else rnd.randint(0, n_img),
                                 mode=rnd.choice(['fix', 'fix', 'question']))
            return H.post('/api/reports', body)

        with cf.ThreadPoolExecutor(conc) as ex:
            res = list(ex.map(one, range(conc)))
        ids = []
        for st, _, b in res:
            j = json.loads(b)
            if st != 200 or not j.get('ok'):
                problems.append(f'send {st} {j}')
            else:
                ids.append(j['id'])
        # bad inputs
        codes = {}
        if 'large' in bad:
            st, _, _ = H.post('/api/reports', None, raw=b'{"key":"' + H.KEY.encode() + b'","x":"' + b'a' * (7 * 1024 * 1024) + b'"}')
            codes['large'] = st
            if st != 413:
                problems.append(f'large → {st}')
        if 'origin' in bad:
            st, hd, _ = H.post('/api/reports', H.report_body(), origin='https://evil.example.net')
            codes['origin'] = st
            if st != 403 or 'Access-Control-Allow-Origin' in hd:
                problems.append(f'origin → {st}')
        if 'honeypot' in bad:
            before = len(app.store.order)
            st, _, b = H.post('/api/reports', H.report_body(website='http://spam.example.com'))
            codes['honeypot'] = st
            if st != 200 or len(app.store.order) != before:
                problems.append('honeypot stored or refused')
        if 'flood' in bad:
            app.cfg.limits['per_minute'] = FLOOD_LIMIT
            sts = [H.post('/api/reports', dict(H.report_body(), key=FLOOD_KEY))[0] for _ in range(FLOOD_LIMIT + 3)]
            app.cfg.limits['per_minute'] = 1000
            codes['flood'] = f'{sts.count(200)}×200 {sts.count(429)}×429'
            if sts.count(200) != FLOOD_LIMIT or sts.count(429) != 3:
                problems.append(f'flood {sts}')
        # stored before answer
        with open(os.path.join(tmp, 'reports.jsonl')) as f:
            stored = {json.loads(line)['id'] for line in f if line.strip()}
        if not set(ids) <= stored:
            problems.append('accepted report missing from reports.jsonl')
        expected = {rid: [d for d in combo if app.store.get(rid)['mode'] in cfg.destinations[d]['modes']] for rid in ids}
        # restart: stop while failing, switch fakes to ok, start again on the same folder
        if fault == 'restart' and ids:
            H.wait(lambda: any(d['attempts'] >= 1 for rid in ids for d in app.store.deliveries_of(rid)) or not any(
                d['dest'] in HTTP_ROUTES for rid in ids for d in app.store.deliveries_of(rid)), 5)
            kserver.stop(srv)
            for route in HTTP_ROUTES.values():
                hub.plan(route, ['ok'])
            srv, app = kserver.start(cfg, log=lambda m: None)
        ok = H.wait(lambda: all(d['state'] == 'ok' for rid in ids for d in app.store.deliveries_of(rid)), 30, 0.05)
        if not ok:
            problems.append('not all delivered: ' + str([(d['dest'], d['state'], d['error'][:60]) for rid in ids
                                                         for d in app.store.deliveries_of(rid) if d['state'] != 'ok'][:4]))
        time.sleep(0.05)
        tries = 0
        for rid in ids:
            got = delivered_counts(tmp, hub, expected[rid], rid)
            for d in expected[rid]:
                if got.get(d) != 1:
                    problems.append(f'{rid} → {d} arrived {got.get(d)} times')
            tries += sum(d['attempts'] for d in app.store.deliveries_of(rid))
        n_deliv = sum(len(v) for v in expected.values())
    except Exception as e:  # noqa: BLE001
        problems.append(f'crash {e!r}')
        ids, n_deliv, tries, codes = [], 0, 0, {}
    finally:
        if srv:
            kserver.stop(srv)
        shutil.rmtree(tmp, ignore_errors=True)
    return {'i': i + 1, 'dests': ','.join(sorted(combo)) or '(inbox only)', 'imgs': n_img, 'msg': msg_len, 'pins': pins,
            'fault': fault, 'conc': conc, 'bad': ' '.join(f'{k}:{v}' for k, v in codes.items()) or '-',
            'accepted': len(ids), 'deliveries': n_deliv, 'tries': tries, 'ok': not problems,
            'why': '; '.join(problems)[:300], 's': round(time.time() - t0, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', type=int, default=100)
    ap.add_argument('--seed', type=int, default=20261111)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'SIM-RESULT.md'))
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    fsrv, hub = fakes.start()
    rows = []
    t0 = time.time()
    try:
        for i in range(a.runs):
            r = run_one(i, rnd, hub)
            rows.append(r)
            print(f"{r['i']:3} {'PASS' if r['ok'] else 'FAIL'} {r['fault']:8} dests={r['dests']:40} acc={r['accepted']} "
                  f"del={r['deliveries']} tries={r['tries']} {r['s']}s {r['why']}", flush=True)
    finally:
        fakes.stop(fsrv)
    passed = sum(r['ok'] for r in rows)
    total_s = round(time.time() - t0, 1)
    by_fault = {f: (sum(1 for r in rows if r['fault'] == f and r['ok']), sum(1 for r in rows if r['fault'] == f)) for f in FAULTS}
    lines = ['# kokjip delivery simulation', '',
             f'- when: {time.strftime("%Y-%m-%d %H:%M:%S")} · seed {a.seed} · {a.runs} runs · {total_s}s',
             f'- result: **{passed}/{len(rows)} passed**',
             f'- reports accepted: {sum(r["accepted"] for r in rows)} · deliveries checked (exactly once): '
             f'{sum(r["deliveries"] for r in rows)} · send attempts: {sum(r["tries"] for r in rows)}',
             '- by fault: ' + ' · '.join(f'{f} {p}/{n}' for f, (p, n) in by_fault.items()),
             f'- ports: kokjip {H.KJ_PORT}, fakes (Slack · GitHub · webhook · kokbar · SMTP) {H.FAKE_PORT}. Nothing left this machine.', '',
             '| # | result | fault | destinations | pics | msg | pins | at once | bad input → code | accepted | deliveries | attempts | s | why |',
             '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f"| {r['i']} | {'PASS' if r['ok'] else 'FAIL'} | {r['fault']} | {r['dests']} | {r['imgs']} | {r['msg']} | {r['pins']} | "
                     f"{r['conc']} | {r['bad']} | {r['accepted']} | {r['deliveries']} | {r['tries']} | {r['s']} | {r['why'].replace('|', '/')} |")
    with open(a.out, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'\n{passed}/{len(rows)} passed in {total_s}s → {a.out}')
    return 0 if passed == len(rows) else 1


if __name__ == '__main__':
    sys.exit(main())
