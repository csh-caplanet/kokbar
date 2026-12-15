"""Atelier 진단 기록(trace) — atelier/trace.py · link.py · v1.py · routes.py · kb trace (2026-12-11, 명세 .tmp/forge-suite/trace/spec.md 1 · 2 · 5 · 6).

한 줄 꼴 · 칸 허용 목록(글 · 이메일 · 5자리 숫자 버림) · 하루 한도 · 보관 지우기(다른 파일 안 지움) · bid 중복 · 끄기 ·
link 사건(down → up) · 콕바 기록 합치기(with=kokbar) · 읽기 실패 why · POST /__at/v1/trace · 화면 · kb trace.
"""
import datetime
import io
import json
import os
import socket
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import util as import_util
from pathlib import Path

from support import EVIL, ORIGIN, HubCase, free_port, make_project
from test_link import FakeKokbar, LinkCase
from test_v1 import V1Case, atelier_extra

HERE = Path(__file__).resolve()
FORGE = HERE.parents[2]


def load_trace():
    spec = import_util.spec_from_file_location('atelier_trace_t', FORGE / 'atelier' / 'trace.py')
    mod = import_util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


T = load_trace()
TODAY = datetime.date.today().isoformat()


def rows_of(base, day=None):
    p = Path(base) / 'trace' / f'{day or TODAY}.jsonl'
    try:
        return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
    except OSError:
        return []


class LineTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.tr = T.Trace(self.base, version='1.0.3')

    def tearDown(self):
        self._tmp.cleanup()

    def test_line_shape(self):
        self.assertTrue(self.tr.emit('ask.recv', id='a1b2c3', cid='c-0123abcd', ok=True, st=200, why='ok', ms=12, o='127.0.0.1:5173'))
        (r,) = rows_of(self.base)
        self.assertEqual(r['src'], 'at')
        self.assertEqual(r['ev'], 'ask.recv')
        self.assertEqual((r['id'], r['cid'], r['ok'], r['st'], r['why'], r['ms'], r['o']), ('a1b2c3', 'c-0123abcd', True, 200, 'ok', 12, '127.0.0.1:5173'))
        self.assertIsInstance(r['t'], int)
        self.assertLess(abs(r['t'] - time.time() * 1000), 5000)
        self.assertEqual(set(r) - {'t', 'src', 'ev', 'id', 'cid', 'ok', 'st', 'why', 'ms', 'v', 'o', 'n'}, set())

    def test_allowlist_drops_text_email_digits(self):
        self.tr.emit('ask.reject', id='a1b2', ok=False, st=400, why='나쁜 글자 you@example.com', text='비밀 문의 글', extra='x')
        self.tr.emit('ask.reject', id='me@example.com', cid='x' * 80, ok=False, why='Has Upper', o='http://h:1/path?q=1')
        self.tr.emit('ask.reject', id='a2', ok=False, why='order-1234567')
        self.tr.emit('link.state', ok=True, why='up', v='1.0.3', o='localhost')
        rows = rows_of(self.base)
        raw = (self.base / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        for bad in ('비밀', 'example.com', 'order-', 'path', 'q=1'):
            self.assertNotIn(bad, raw)
        for r in rows:
            self.assertNotIn('text', r)
            self.assertNotIn('extra', r)
        self.assertNotIn('why', rows[0])
        self.assertNotIn('id', rows[1])
        self.assertNotIn('cid', rows[1])
        self.assertNotIn('why', rows[1])
        self.assertNotIn('o', rows[1])
        self.assertNotIn('why', rows[2])
        self.assertEqual((rows[3]['v'], rows[3]['o']), ('1.0.3', 'localhost'))

    def test_unknown_event_dropped(self):
        self.assertFalse(self.tr.emit('made.up', ok=True))
        self.assertEqual(rows_of(self.base), [])

    def test_off_writes_nothing(self):
        off = T.Trace(self.base / 'x', enabled=False)
        self.assertFalse(off.emit('serve.start'))
        self.assertFalse((self.base / 'x').exists())

    def test_day_limit_counts_dropped(self):
        small = T.Trace(self.base, day_max=1200)
        for i in range(40):
            small.emit('ask.recv', id=f'a{i}', ok=True, st=200)
        p = self.base / 'trace' / f'{TODAY}.jsonl'
        self.assertLessEqual(p.stat().st_size, 1200)
        lost = json.loads((self.base / 'trace' / 'dropped.json').read_text(encoding='utf-8'))[TODAY]
        self.assertGreater(lost, 0)
        self.assertEqual(lost + len(rows_of(self.base)), 40)

    def test_prune_old_only_matching_files(self):
        d = self.base / 'trace'
        d.mkdir(parents=True, exist_ok=True)
        old = (datetime.date.today() - datetime.timedelta(days=20)).isoformat()
        mid = (datetime.date.today() - datetime.timedelta(days=5)).isoformat()
        for n in (f'{old}.jsonl', f'{mid}.jsonl', 'notes.txt', 'dropped.json', f'{old}.jsonl.bak', 'x-2020-01-01.jsonl'):
            (d / n).write_text('{}\n', encoding='utf-8')
        T.Trace(self.base, keep=14)
        left = sorted(p.name for p in d.iterdir())
        self.assertNotIn(f'{old}.jsonl', left)
        self.assertEqual(sorted(left), sorted([f'{mid}.jsonl', 'notes.txt', 'dropped.json', f'{old}.jsonl.bak', 'x-2020-01-01.jsonl']))

    def test_keep_range(self):
        self.assertEqual(T.clamp_keep(0), 14)
        self.assertEqual(T.clamp_keep(400), 14)
        self.assertEqual(T.clamp_keep(30), 30)
        self.assertEqual(T.clamp_keep('x'), 14)

    def test_write_failure_is_counted_not_raised(self):
        (self.base / 'trace').write_text('file in the way', encoding='utf-8')
        tr = T.Trace(self.base)
        self.assertFalse(tr.emit('serve.start'))
        self.assertGreaterEqual(tr.write_errors, 1)


class DataTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name) / 'at'
        self.kb = Path(self._tmp.name) / 'kb'
        self.tr = T.Trace(self.base)
        self.now = int(time.time() * 1000)

    def tearDown(self):
        self._tmp.cleanup()

    def put(self, base, rows):
        d = Path(base) / 'trace'
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f'{TODAY}.jsonl', 'a', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')

    def test_shape_and_states(self):
        n = self.now
        self.put(self.base, [
            {'t': n - 5000, 'src': 'at', 'ev': 'ask.recv', 'id': 'aaa111', 'cid': 'cid-aaa111', 'ok': True, 'st': 200},
            {'t': n - 4000, 'src': 'at', 'ev': 'link.send', 'id': 'aaa111', 'ok': True, 'st': 200, 'ms': 8},
            {'t': n - 3000, 'src': 'say', 'ev': 'note.say', 'id': 'aaa111', 'ok': True, 'why': 'done'},
            {'t': n - 2000, 'src': 'at', 'ev': 'ask.recv', 'id': 'bbb222', 'ok': True, 'st': 200},
            {'t': n - 1000, 'src': 'at', 'ev': 'ask.reject', 'id': 'ccc333', 'ok': False, 'st': 400, 'why': 'json'},
            {'t': n - 4 * 3600 * 1000, 'src': 'at', 'ev': 'ask.recv', 'id': 'old444', 'ok': True, 'st': 200},
            {'t': n - 500, 'src': 'at', 'ev': 'rx.error', 'ok': False, 'why': 'oserror'},
            {'t': n - 400, 'src': 'at', 'ev': 'link.state', 'ok': False, 'why': 'mismatch-project-empty'},
            {'t': n - 300, 'src': 'at', 'ev': 'link.state', 'ok': False, 'why': 'down-no-run'},
        ])
        d = T.data(self.base, now_ms=n)
        self.assertEqual(d['day'], TODAY)
        self.assertIn(TODAY, d['days'])
        for k in ('asks', 'done', 'stuck', 'rejects', 'conn_down', 'send_fail', 'mismatch', 'errors'):
            self.assertIn(k, d['summary'])
        st = {a['id']: a['state'] for a in d['asks']}
        self.assertEqual(st['aaa111'], 'done')
        self.assertEqual(st['bbb222'], 'waiting')
        self.assertEqual(st['ccc333'], 'failed')
        self.assertEqual(st['old444'], 'stuck')
        a = next(x for x in d['asks'] if x['id'] == 'aaa111')
        self.assertEqual(a['cid'], 'cid-aaa111')
        self.assertEqual([s['ev'] for s in a['steps']], ['ask.recv', 'link.send', 'note.say'])
        self.assertEqual(set(a['steps'][0]), {'t', 'src', 'ev', 'ok', 'st', 'why', 'ms'})
        s = d['summary']
        self.assertEqual((s['asks'], s['done'], s['stuck'], s['rejects'], s['mismatch'], s['conn_down'], s['errors']), (4, 1, 1, 1, 1, 1, 1))
        self.assertTrue(any(i['ev'] == 'ask.stuck' and i['id'] == 'old444' for i in d['items']))
        self.assertEqual((d['page'], d['page_count']), (1, 1))
        self.assertEqual(d['total'], len(d['items']))
        self.assertEqual(d['kokbar']['with'], False)

    def test_filters_and_paging(self):
        n = self.now
        self.put(self.base, [{'t': n - i, 'src': 'at', 'ev': 'ask.recv', 'id': f'x{i:04d}', 'ok': True, 'st': 200} for i in range(130)]
                 + [{'t': n, 'src': 'at', 'ev': 'rx.error', 'ok': False, 'why': 'oserror'}])
        d1 = T.data(self.base, now_ms=n)
        self.assertEqual((d1['total'], d1['page_count'], len(d1['items'])), (131, 2, 100))
        d2 = T.data(self.base, page=2, now_ms=n)
        self.assertEqual(len(d2['items']), 31)
        de = T.data(self.base, errors=True, now_ms=n)
        self.assertEqual([i['ev'] for i in de['items']], ['rx.error'])
        di = T.data(self.base, id='x0003', now_ms=n)
        self.assertEqual([i['id'] for i in di['items']], ['x0003'])

    def test_merge_with_kokbar_pairs_by_cid_and_pair(self):
        n = self.now
        self.put(self.base, [
            {'t': n - 5000, 'src': 'at', 'ev': 'ask.recv', 'id': 'at1111', 'ok': True, 'st': 200},
            {'t': n - 4900, 'src': 'at', 'ev': 'link.send', 'id': 'at1111', 'ok': True, 'st': 200},
            {'t': n - 2000, 'src': 'at', 'ev': 'link.inbox', 'id': 'kq-kb2222', 'ok': True},
        ])
        self.put(self.kb, [
            {'t': n - 4800, 'src': 'rx', 'ev': 'ask.recv', 'id': 'kb1111', 'cid': 'at1111', 'ok': True, 'st': 200},
            {'t': n - 3000, 'src': 'say', 'ev': 'note.say', 'id': 'kb1111', 'ok': True, 'why': 'done'},
            {'t': n - 2500, 'src': 'rx', 'ev': 'ask.recv', 'id': 'kb2222', 'ok': True, 'st': 200},
        ])
        solo = T.data(self.base, now_ms=n)
        self.assertEqual(len(solo['asks']), 2)                      # 콕바 쪽은 안 섞임
        d = T.data(self.base, with_kokbar=self.kb, now_ms=n)
        self.assertEqual(d['kokbar'], {'with': True, 'ok': True, 'why': '', 'rows': 3})
        g = next(a for a in d['asks'] if 'at1111' in (a['id'], a['cid']) or a['id'] == 'kb1111')
        self.assertEqual([s['ev'] for s in g['steps']], ['ask.recv', 'link.send', 'ask.recv', 'note.say'])
        self.assertEqual([s['src'] for s in g['steps']], ['at', 'at', 'rx', 'say'])
        self.assertEqual(g['state'], 'done')
        k2 = [a for a in d['asks'] if 'kb2222' in (a['id'], a['cid'])]                     # kq-<id> 로 짝
        self.assertEqual(len(k2), 1)
        self.assertEqual([s['ev'] for s in k2[0]['steps']], ['ask.recv', 'link.inbox'])
        self.assertEqual(len(d['asks']), 2)

    def test_merge_with_pair_map(self):
        n = self.now
        self.put(self.base, [{'t': n - 5000, 'src': 'at', 'ev': 'ask.recv', 'id': 'at9999', 'ok': True}])
        self.put(self.kb, [{'t': n - 4000, 'src': 'rx', 'ev': 'ask.recv', 'id': 'kb9999', 'ok': True}])
        d = T.data(self.base, with_kokbar=self.kb, pairs={'kb9999': 'at9999'}, now_ms=n)
        self.assertEqual(len(d['asks']), 1)
        self.assertEqual(len(d['asks'][0]['steps']), 2)

    def test_kokbar_read_failures_give_why(self):
        n = self.now
        self.put(self.base, [{'t': n, 'src': 'at', 'ev': 'serve.start', 'ok': True}])
        d = T.data(self.base, with_kokbar=self.kb, now_ms=n)                 # 폴더에 trace/ 가 아직 없다
        self.assertEqual((d['kokbar']['ok'], d['kokbar']['why']), (False, 'no-trace'))
        d = T.data(self.base, with_kokbar=None, want_kokbar=True, now_ms=n)   # 폴더를 모른다
        self.assertEqual((d['kokbar']['ok'], d['kokbar']['why']), (False, 'no-kokbar'))
        (self.kb / 'trace').mkdir(parents=True)
        p = self.kb / 'trace' / f'{TODAY}.jsonl'
        p.write_text('{}\n', encoding='utf-8')
        os.chmod(p, 0)
        try:
            if os.access(p, os.R_OK):
                self.skipTest('root 라 읽기 권한을 못 막는다')
            d = T.data(self.base, with_kokbar=self.kb, now_ms=n)
            self.assertEqual((d['kokbar']['ok'], d['kokbar']['why']), (False, 'unreadable'))
        finally:
            os.chmod(p, 0o644)

    def test_ingest_validation(self):
        tr = T.Trace(self.base)
        body = {'project': 'test', 'bid': 'bid-12345678', 'events': [
            {'ev': 'send.ok', 'cid': 'c-1', 'ok': True, 'st': 200, 'ms': 30, 't': 1765432100000, 'text': '글'},
            {'ev': 'ask.recv', 'ok': True},          # 막대가 쓸 수 없는 사건
            {'ev': 'nope'}, 'junk']}
        saved, bad = tr.ingest(body, 'test', origin='http://127.0.0.1:5173')
        self.assertEqual((saved, bad), (1, 3))
        (r,) = rows_of(self.base)
        self.assertEqual((r['src'], r['ev'], r['cid'], r['bt'], r['o']), ('bar', 'send.ok', 'c-1', 1765432100000, '127.0.0.1:5173'))
        self.assertNotIn('text', r)
        self.assertLess(abs(r['t'] - time.time() * 1000), 5000)
        self.assertEqual(tr.ingest(body, 'test', origin='http://127.0.0.1:5173'), (0, 0))   # 같은 bid
        self.assertEqual(len(rows_of(self.base)), 1)
        for bad_body, code in (([], 400), ({'events': 'x'}, 400), ({'events': [], 'project': 'other'}, 409), ({'events': [{'ev': 'conn.up'}] * 201}, 413)):
            with self.assertRaises(T.BodyError) as cm:
                tr.ingest(bad_body, 'test', origin='')
            self.assertEqual(cm.exception.code, code)
        saved, _ = tr.ingest({'events': [], 'lost': 7}, 'test', origin='')
        self.assertTrue(any(x.get('ev') == 'bar.error' and x.get('why') == 'lost' and x.get('n') == 7 for x in rows_of(self.base)))


class AtelierTraceCase(V1Case):
    link_mode = 'off'

    def rows(self):
        return rows_of(self.hub.cfg.data_dir)

    def evs(self, ev):
        return [r for r in self.rows() if r['ev'] == ev]


class ServerTraceTest(AtelierTraceCase):
    def test_serve_start_and_stop(self):
        (s,) = self.evs('serve.start')
        self.assertEqual((s['src'], s['ok']), ('at', True))
        self.assertRegex(s['v'], r'\d+\.\d+\.\d+')
        data_dir = self.hub.cfg.data_dir
        self.hub.stop()
        self.assertEqual(len([r for r in rows_of(data_dir) if r['ev'] == 'serve.stop']), 1)
        self.hub.stop = lambda: None            # tearDown 이 다시 끄지 않게

    def test_ask_recv_dup_and_no_text(self):
        st, _, d = self.ask('요청: 비밀문구-zzz', cid='c0123456789abcdef')
        self.assertEqual(st, 200)
        st, _, d2 = self.ask('요청: 비밀문구-zzz', cid='c0123456789abcdef')
        self.assertTrue(d2['dup'])
        (rec,) = self.evs('ask.recv')
        self.assertEqual((rec['id'], rec['cid'], rec['ok'], rec['st']), (d['id'], 'c0123456789abcdef', True, 200))
        self.assertEqual(rec['o'], '127.0.0.1:8799')
        (dup,) = self.evs('ask.dup')
        self.assertEqual(dup['cid'], 'c0123456789abcdef')
        raw = (Path(self.hub.cfg.data_dir) / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('비밀문구', raw)

    def test_ask_reject_origin_and_json(self):
        st, _, _ = self.ask(origin=EVIL)
        self.assertEqual(st, 403)
        st, _, _ = self.req('POST', '/__at/v1/ask', b'{not json', origin=ORIGIN)
        self.assertEqual(st, 400)
        st, _, _ = self.req('POST', '/__at/v1/ask', {'text': 5}, origin=ORIGIN)
        self.assertEqual(st, 400)
        why = [r['why'] for r in self.evs('ask.reject')]
        self.assertEqual(why, ['origin', 'json', 'empty'])
        self.assertTrue(all(r['ok'] is False for r in self.evs('ask.reject')))
        self.assertEqual(self.evs('ask.reject')[0]['st'], 403)
        self.assertEqual(self.evs('ask.reject')[0].get('o'), 'evil.example')

    def test_origin_allowed_still_works_without_trace_regression(self):
        st, _, d = self.ask()
        self.assertEqual(st, 200)
        self.assertTrue(d['ok'])

    def test_post_trace_caps_and_save(self):
        st, _, d = self.req('GET', '/__at/v1/ping')
        self.assertIn('trace', d['caps'])
        body = {'project': 'test', 'bid': 'bid-aaaaaaaa', 'events': [{'ev': 'conn.up', 'ok': True, 'v': '1.0.46', 't': 1765432100000}, {'ev': 'send.ok', 'cid': 'c-2', 'ok': True, 'st': 200, 'ms': 9}]}
        st, _, d = self.req('POST', '/__at/v1/trace', body, origin=ORIGIN)
        self.assertEqual((st, d['ok'], d['saved'], d['bad']), (200, True, 2, 0))
        st, _, d = self.req('POST', '/__at/v1/trace', body, origin=ORIGIN)
        self.assertEqual((st, d['saved']), (200, 0))
        self.assertEqual([r['ev'] for r in self.rows() if r['src'] == 'bar'], ['conn.up', 'send.ok'])

    def test_post_trace_errors(self):
        self.assertEqual(self.req('POST', '/__at/v1/trace', {'events': []}, origin=EVIL)[0], 403)
        self.assertEqual(self.req('POST', '/__at/v1/trace', {'events': []})[0], 403)
        self.assertEqual(self.req('POST', '/__at/v1/trace', b'{x', origin=ORIGIN)[0], 400)
        self.assertEqual(self.req('POST', '/__at/v1/trace', {'events': 3}, origin=ORIGIN)[0], 400)
        st, _, d = self.req('POST', '/__at/v1/trace', {'events': [], 'project': 'other'}, origin=ORIGIN)
        self.assertEqual((st, d['reason']), (409, 'project'))
        big = {'events': [{'ev': 'conn.up', 'why': 'x' * 200}] * 20, 'pad': 'p' * 70000}
        st, _, d = self.req('POST', '/__at/v1/trace', big, origin=ORIGIN)
        self.assertEqual((st, d['reason']), (413, 'too-large'))
        st, _, d = self.req('POST', '/__at/v1/trace', {'events': [{'ev': 'conn.up'}] * 201}, origin=ORIGIN)
        self.assertEqual(st, 413)

    def test_screen_and_data(self):
        self.ask(cid='c0123456789abcdef')
        st, r, raw = self.req('GET', '/__at/trace', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertIn('text/html', r.getheader('Content-Type'))
        html = raw.decode('utf-8')
        self.assertIn('location.pathname', html)         # 자료 주소는 화면 주소 + /data (콕바 화면과 같은 꼴)
        self.assertIn('/data', html)
        self.assertNotRegex(html, r'(?i)(src|href)=["\']https?://')
        st, _, d = self.req('GET', '/__at/trace/data', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual(d['summary']['asks'], 1)
        self.assertEqual(self.req('GET', '/__at/trace/data', origin=EVIL)[0], 403)
        self.assertEqual(self.req('GET', '/__at/trace/data', token=True)[0], 200)
        self.assertEqual(self.req('GET', '/__at/trace/data?day=2020-01-01', origin=ORIGIN)[2]['total'], 0)
        st, _, d = self.req('GET', '/__at/trace/data?with=kokbar', origin=ORIGIN)
        self.assertEqual((d['kokbar']['with'], d['kokbar']['ok'], d['kokbar']['why']), (True, False, 'no-kokbar'))
        self.assertEqual(self.req('GET', '/__at/trace/data?errors=1&page=zz&n=-3', origin=ORIGIN)[0], 200)

    def test_link_status_has_trace_url(self):
        st, _, d = self.req('GET', '/__at/link', origin=ORIGIN)
        self.assertTrue(d['trace_url'].endswith('/__at/trace'))
        self.assertTrue(d['trace_url'].startswith(f'http://127.0.0.1:{self.port}'))

    def test_prefers_shared_kokbar_html_when_it_fits(self):
        shared = Path(self.tmp) / 'shared-trace.html'
        shared.write_text("<!doctype html><title>shared</title><script>var u=location.pathname + '/data';</script><body></body>", encoding='utf-8')
        os.environ['DEVTOOLS_TRACE_HTML'] = str(shared)
        try:
            st, _, raw = self.req('GET', '/__at/trace', origin=ORIGIN)
            self.assertEqual(st, 200)
            self.assertIn(b'<title>shared</title>', raw)
            self.assertIn('콕바 기록 같이 보기'.encode(), raw)          # 토글을 덧붙인다
            shared.write_text('<!doctype html><title>other</title>', encoding='utf-8')    # 맞지 않으면 Atelier 자체 화면
            st, _, raw = self.req('GET', '/__at/trace', origin=ORIGIN)
            self.assertNotIn(b'<title>other</title>', raw)
        finally:
            del os.environ['DEVTOOLS_TRACE_HTML']


class TraceOffTest(V1Case):
    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=atelier_extra('off') .replace('board = "b1"', 'board = "b1"\ntrace = false'))
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def test_off(self):
        st, _, d = self.req('GET', '/__at/v1/ping')
        self.assertNotIn('trace', d['caps'])
        self.assertEqual(self.req('POST', '/__at/v1/trace', {'events': []}, origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', '/__at/trace/data', origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', '/__at/trace', origin=ORIGIN)[0], 404)
        self.ask()
        self.assertFalse((Path(self.cfg.data_dir) / 'trace').exists())
        st, _, d = self.req('GET', '/__at/link', origin=ORIGIN)
        self.assertEqual(d['trace_url'], '')


class ConfigTraceTest(unittest.TestCase):
    def test_config_keys(self):
        from devhub import config
        with tempfile.TemporaryDirectory() as tmp:
            cfg = make_project(tmp, extra='\n[atelier]\nenabled = true\ntrace = false\ntrace_keep = 30\n')
            self.assertFalse(cfg.section('atelier')['trace'])
            self.assertEqual(cfg.section('atelier')['trace_keep'], 30)
            cfg = make_project(tmp + '/b', extra='\n[atelier]\nenabled = true\n')
            self.assertTrue(cfg.section('atelier')['trace'])
            self.assertEqual(cfg.section('atelier')['trace_keep'], 14)
            with self.assertRaises(config.ConfigError):
                make_project(tmp + '/c', extra='\n[atelier]\nenabled = true\ntrace = "no"\n')
            with self.assertRaises(config.ConfigError):
                make_project(tmp + '/d', extra='\n[atelier]\nenabled = true\ntrace_keep = 0\n')


class LinkTraceTest(LinkCase):
    def rows(self, ev=None):
        r = rows_of(self.hub.cfg.data_dir)
        return [x for x in r if ev is None or x['ev'] == ev]

    def test_link_state_up_then_down_then_up(self):
        first = self.rows('link.state')
        self.assertEqual([(r['ok'], r['why']) for r in first], [(True, 'up')])
        self.assertEqual(first[0]['src'], 'at')
        self.fake.stop()
        self.tick()
        self.fake.start()
        self.tick()
        seq = [(r['ok'], r['why'].split('-')[0]) for r in self.rows('link.state')]
        self.assertEqual(seq, [(True, 'up'), (False, 'down'), (True, 'up')])

    def test_link_send_ok_and_fail_and_drop(self):
        aid = self.chat('요청: 보내기-시험', cid='c0123456789abcdef')
        self.tick()
        (ok,) = self.rows('link.send')
        self.assertEqual((ok['id'], ok['ok'], ok['st']), (aid, True, 200))
        self.assertIn('ms', ok)
        self.fake.ask_status = 403
        aid2 = self.chat('요청: 둘째', cid='c0123456789abcde2')
        self.tick()
        sends = self.rows('link.send')
        self.assertEqual((sends[-1]['id'], sends[-1]['ok'], sends[-1]['st'], sends[-1]['n']), (aid2, False, 403, 1))
        self.assertEqual(self.rows('link.drop'), [])
        self.fake.ask_status = 400
        aid3 = self.chat('요청: 셋째', cid='c0123456789abcde3')
        self.tick()
        (drop,) = self.rows('link.drop')
        self.assertEqual((drop['id'], drop['ok'], drop['st']), (aid3, False, 400))
        raw = (Path(self.hub.cfg.data_dir) / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('보내기-시험', raw)

    def test_link_send_connection_refused_has_name_only(self):
        self.fake.stop()
        self.tick()
        with self.link.lock:                         # 일꾼 스레드가 chat 의 poke 로 깨어 state 를 down 으로 되돌리지 못하게
            self.link.kb['state'] = 'up'             # 방금 끈 수신기를 모르고 보내 본다
            self.link.kb['port'] = self.fake.port
            aid = self.chat('요청: 끊김', cid='c0123456789abcde4')
            self.link.flush_outbox()
        s = [r for r in self.rows('link.send') if r['id'] == aid][-1]
        self.assertFalse(s['ok'])
        self.assertRegex(s['why'], r'^[a-z0-9.-]{1,40}$')

    def test_link_inbox_applied_and_dropped(self):
        self.fake.add_ask('받은 쪽지용')
        self.tick()
        kid = self.fake.ask_ids()[-1]
        inbox = Path(self.hub.cfg.data_dir) / 'link-inbox.jsonl'
        inbox.write_text(json.dumps({'card': 'kq-' + kid, 'state': '확인대기', 'note_id': 'n-aaaa', 'ask': kid}) + '\n'
                         + json.dumps({'card': 'kq-' + kid, 'state': '없는상태', 'note_id': 'n-bbbb'}) + '\n', encoding='utf-8')
        self.tick()
        rs = self.rows('link.inbox')
        self.assertEqual([(r['ok'], r.get('why')) for r in rs], [(True, 'applied'), (False, 'state')])
        self.assertEqual(rs[0]['id'], 'kq-' + kid)

    def test_card_source_fail_and_recover(self):
        src = Path(self.tmp) / 'cards.json'
        self.hub.stop()
        from devhub.http import Hub
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=(
            f'\n[atelier]\nenabled = true\nboard = "b1"\nsource = "{src}"\n\n[atelier.link]\nkokbar = "off"\n'))
        self.hub = Hub(self.cfg, port=port, out=io.StringIO()).start()
        at = self.hub.app.atelier
        at.sync_source(force=True)                                # 파일이 없다
        src.write_text('{broken', encoding='utf-8')
        at.sync_source(force=True)
        src.write_text(json.dumps({'cards': [{'id': 'c1', 'title': 't'}]}), encoding='utf-8')
        at.sync_source(force=True)
        rs = [r for r in rows_of(self.hub.cfg.data_dir) if r['ev'] == 'card.source']
        self.assertEqual([r['ok'] for r in rs], [False, False, True])
        self.assertEqual(rs[0]['why'], 'missing')
        self.assertEqual(rs[1]['why'], 'jsondecodeerror')
        raw = (Path(self.hub.cfg.data_dir) / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('broken', raw)

    def test_proxy_fail(self):
        self.hub.stop()
        from devhub.http import Hub
        port = free_port()
        with socket.socket() as sk:                               # 아무도 안 듣는 포트 (허브 자기 자신이면 안 된다)
            sk.bind(('127.0.0.1', 0))
            dead = sk.getsockname()[1]
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=(
            f'\n[atelier]\nenabled = true\nboard = "b1"\nproxy = "http://127.0.0.1:{dead}"\n\n[atelier.link]\nkokbar = "off"\n'))
        self.hub = Hub(self.cfg, port=port, out=io.StringIO()).start()
        self.port = self.hub.port
        st, _, _ = self.req('GET', '/some/page?secret=1')
        self.assertEqual(st, 502)
        (r,) = [x for x in rows_of(self.hub.cfg.data_dir) if x['ev'] == 'proxy.fail']
        self.assertEqual((r['ok'], r['st'], r['why']), (False, 502, 'refused'))
        self.assertNotIn('o', r)
        raw = (Path(self.hub.cfg.data_dir) / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('secret', raw)
        self.assertNotIn('/some/page', raw)

    def test_link_loop_exception_logged_as_rx_error(self):
        orig = self.link.locate
        self.link.locate = lambda: (_ for _ in ()).throw(ValueError('내부 메시지 abc@x.io'))
        try:
            with redirect_stderr(io.StringIO()):
                self.link.start()
                for _ in range(100):
                    if self.rows('rx.error'):
                        break
                    time.sleep(0.05)
        finally:
            self.link.locate = orig
        rs = self.rows('rx.error')
        self.assertTrue(rs)
        self.assertEqual((rs[0]['ok'], rs[0]['why']), (False, 'valueerror'))
        raw = (Path(self.hub.cfg.data_dir) / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('abc@x.io', raw)

    def test_data_with_kokbar_merges_and_flags_failures(self):
        aid = self.chat('요청: 합치기', cid='c0123456789abcdef')
        self.tick()
        kid = self.fake.cids[aid]
        # 수신기 쪽 trace 를 같은 날 파일로 둔다 (수신기 문의 폴더 = self.kbdir)
        n = int(time.time() * 1000)
        d = self.kbdir / 'trace'
        d.mkdir(exist_ok=True)
        (d / f'{TODAY}.jsonl').write_text(
            json.dumps({'t': n, 'src': 'rx', 'ev': 'ask.recv', 'id': kid, 'cid': aid, 'ok': True, 'st': 200}) + '\n'
            + json.dumps({'t': n + 10, 'src': 'say', 'ev': 'note.say', 'id': kid, 'ok': True, 'why': 'done'}) + '\n', encoding='utf-8')
        st, _, data = self.req('GET', '/__at/trace/data?with=kokbar', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual((data['kokbar']['with'], data['kokbar']['ok'], data['kokbar']['rows']), (True, True, 2))
        g = [a for a in data['asks'] if aid in (a['id'], a['cid']) or kid == a['id']]
        self.assertEqual(len(g), 1, data['asks'])
        srcs = {s['src'] for s in g[0]['steps']}
        self.assertEqual(srcs, {'at', 'rx', 'say'})
        self.assertEqual(g[0]['state'], 'done')
        st, _, solo = self.req('GET', '/__at/trace/data', origin=ORIGIN)
        self.assertFalse(any(s['src'] == 'rx' for a in solo['asks'] for s in a['steps']))


class CliTraceTest(AtelierTraceCase):
    def run_cli(self, *args):
        from devhub import cli
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(['--config', str(self.cfg.path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_kb_trace_text_and_json(self):
        self.ask(cid='c0123456789abcdef')
        self.ask(origin=EVIL)
        code, out, _ = self.run_cli('trace')
        self.assertEqual(code, 0)
        self.assertIn('어긋남', out)
        code, out, _ = self.run_cli('trace', '--json')
        d = json.loads(out)
        self.assertEqual(d['summary']['asks'], 1)
        self.assertEqual(d['summary']['rejects'], 1)
        code, out, _ = self.run_cli('trace', '--errors', '--json')
        self.assertTrue(all(i['ok'] is False or i['ev'] in T.ERR_EVS for i in json.loads(out)['items']))
        code, out, _ = self.run_cli('trace', '--id', 'zzzz-none', '--json')
        self.assertEqual(json.loads(out)['total'], 0)
        code, out, _ = self.run_cli('trace', '--day', '2020-01-01', '--json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['total'], 0)

    def test_kb_trace_works_with_hub_stopped(self):
        self.ask(cid='c0123456789abcdef')
        self.hub.stop()
        code, out, _ = self.run_cli('trace', '--json')
        self.assertEqual(code, 0)
        self.assertGreaterEqual(json.loads(out)['summary']['asks'], 1)
        self.hub.stop = lambda: None

    def test_kb_say_done_leaves_note_say(self):
        aid = self.ask(cid='c0123456789abcdef')[2]['id']
        code, out, err = self.run_cli('say', '--ask', aid, '--kind', '완료', '고쳤다 비밀-내용')
        self.assertEqual(code, 0, err)
        r = [x for x in rows_of(self.hub.cfg.data_dir) if x['ev'] == 'note.say']
        self.assertEqual((r[-1]['src'], r[-1]['id'], r[-1]['why']), ('say', aid, 'done'))
        raw = (Path(self.hub.cfg.data_dir) / 'trace' / f'{TODAY}.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('비밀-내용', raw)
        self.assertTrue(any(x['ev'] == 'ask.done' for x in rows_of(self.hub.cfg.data_dir)))


if __name__ == '__main__':
    unittest.main()
