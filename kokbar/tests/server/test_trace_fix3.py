"""진단 기록 게이트 3차 지적 고침 (G3K01 · G3K02 · G3K03 · G3K04 · G3K06 · 거절 why) — Python · Node 같은 값.

HTTP · 명령으로 본다(KOKBAR_RUNTIME 으로 고른 판). 두 판 맞대기는 CrossRuntime 칸이 두 수신기를 같은 입력으로 띄운다.
"""
import datetime
import glob
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import support as S
from kokbar_server import trace as T

H = {'Origin': S.ORIGIN}
RT = os.environ.get('KOKBAR_RUNTIME', 'python')

HOLDER = r'''
import fcntl, os, sys, time
d, secs = sys.argv[1], float(sys.argv[2])
os.makedirs(d, exist_ok=True)
f = open(os.path.join(d, '.lock'), 'a')
fcntl.flock(f, fcntl.LOCK_EX)
open(os.path.join(d, '.lock.x'), 'w').write(f'{os.getpid()} {int(time.time() * 1000)}\n')
print('LOCKED', flush=True)
time.sleep(secs)
os.unlink(os.path.join(d, '.lock.x'))
'''


def today():
    return datetime.date.today().isoformat()


def kb(*args, env=None):
    return subprocess.run(['sh', str(S.BIN), *args], capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', **(env or {})))


def lost_total(base, day=None):
    """dropped.json + 잠금 없이 남긴 dropped.pending-*.json 의 합"""
    day = day or today()
    n = 0
    td = Path(base) / 'trace'
    for f in [td / 'dropped.json'] + [Path(x) for x in glob.glob(str(td / 'dropped.pending-*.json'))]:
        try:
            n += int(json.loads(f.read_text()).get(day, 0))
        except (OSError, ValueError):
            pass
    return n


def hold(base, secs):
    p = subprocess.Popen([sys.executable, '-B', '-c', HOLDER, str(Path(base) / 'trace'), str(secs)], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == 'LOCKED'
    return p


def release(p):
    if p.poll() is None:
        p.terminate()
    p.wait()
    p.stdout.close()
    # SIGTERM 으로 끝나면 .lock.x 가 남는다 — 치운다
    for x in glob.glob(str(Path(p.args[-2]) / '.lock.x')):
        os.unlink(x)


class Server(unittest.TestCase):
    ENV = None

    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'asks'
        S.seed(self.d)
        self.port = S.pick()
        self.p, _ = S.spawn(S.new_cmd(self.port, self.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'trc'), self.port, env=self.ENV)
        self.f = self.d / 'trace' / f'{today()}.jsonl'

    def tearDown(self):
        S.stop(self.p)
        self.tmp.cleanup()

    def post(self, body):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        st, _, raw = S.req(self.port, 'POST', '/trace', body, H)
        return st, S.jbody(raw)

    def lines(self):
        return [json.loads(x) for x in self.f.read_text(encoding='utf-8').splitlines() if x.strip()] if self.f.is_file() else []

    def data(self, q=''):
        st, _, raw = S.req(self.port, 'GET', '/trace/data' + q, headers={'Host': f'127.0.0.1:{self.port}'})
        self.assertEqual(st, 200, raw[:200])
        return json.loads(raw)


class G3K01BarTime(Server):
    def test_bar_time_bt_kept(self):
        """막대가 보낸 사건 시각(bt)은 저장 줄 bt 에 남고, t 는 받은 시각이다"""
        bt = int(time.time() * 1000) - 120000
        st, got = self.post({'events': [{'ev': 'conn.down', 'bt': bt, 'why': 'refused', 'n': 2, 'ok': False}, {'ev': 'send.ok', 'bt': bt + 5, 'ok': True}]})
        self.assertEqual((st, got['saved']), (200, 2))
        rows = [r for r in self.lines() if r['src'] == 'bar']
        self.assertEqual([r.get('bt') for r in rows], [bt, bt + 5])
        self.assertGreater(rows[0]['t'], bt + 60000)

    def test_old_bar_t_still_bt(self):
        """옛 본문(bt 없이 t)도 그대로 bt — 이미 나간 막대와 같은 뜻"""
        bt = int(time.time() * 1000) - 5000
        self.post({'events': [{'ev': 'send.ok', 't': bt}]})
        self.assertEqual([r.get('bt') for r in self.lines() if r['src'] == 'bar'], [bt])

    def test_bt_wins_over_t(self):
        bt = int(time.time() * 1000) - 7000
        self.post({'events': [{'ev': 'send.ok', 'bt': bt, 't': 5}]})
        self.assertEqual([r.get('bt') for r in self.lines() if r['src'] == 'bar'], [bt])


class RejectWhy(Server):
    def rejects(self):
        return [(r['st'], r['why']) for r in self.lines() if r['ev'] == 'ask.reject' and r.get('st', 0) != 403]

    def test_post_trace_reject_why_codes(self):
        self.assertEqual(self.post(b'{not json')[0], 400)
        self.assertEqual(self.post({'events': 'x'})[0], 400)
        self.assertEqual(self.post({'project': 'other', 'events': []})[0], 409)
        self.assertEqual(self.post(b'{"events":[],"pad":"' + b'x' * (70 * 1024) + b'"}')[0], 413)
        self.assertEqual(self.post({'events': [{'ev': 'send.ok'}] * 201})[0], 413)
        self.assertEqual(self.rejects(), [(400, 'json'), (400, 'shape'), (409, 'project'), (413, 'too-large'), (413, 'too-many')])

    def test_one_line_per_reject(self):
        self.post(b'{not json')
        self.assertEqual(len([r for r in self.lines() if r['ev'] == 'ask.reject']), 1)


class G3K03Unreadable(Server):
    @unittest.skipIf(os.geteuid() == 0, 'root 는 권한을 무시한다')
    def test_unreadable_is_not_empty_success(self):
        self.post({'events': [{'ev': 'send.ok', 't': int(time.time() * 1000)}]})
        self.assertTrue(self.f.is_file())
        self.f.chmod(0)
        try:
            d = self.data()
            self.assertIs(d['ok'], False)
            self.assertEqual(d['read'], 'unreadable')
            r = kb('trace', '--dir', str(self.d), '--json', env={'KOKBAR_RUNTIME': RT})
            self.assertEqual(json.loads(r.stdout)['read'], 'unreadable')
            txt = kb('trace', '--dir', str(self.d), env={'KOKBAR_RUNTIME': RT}).stdout
            self.assertIn('읽기 실패', txt)
        finally:
            self.f.chmod(0o644)
        d = self.data()
        self.assertIs(d['ok'], True)
        self.assertEqual(d['read'], '')

    def test_missing_day_is_plain_empty(self):
        d = self.data('?day=2020-01-01')
        self.assertIs(d['ok'], True)
        self.assertEqual((d['read'], d['total']), ('', 0))


class G3K02Deadline(Server):
    def test_ask_not_blocked_by_stuck_trace_lock(self):
        """다른 프로세스가 trace 잠금을 6초 잡아도 POST /ask 는 1초 안에 성공 — trace 줄은 못 쓰면 버리고 센다"""
        h = hold(self.d, 6)
        try:
            t0 = time.monotonic()
            st, _, raw = S.req(self.port, 'POST', '/ask', {'text': '잠금 시험 문의', 'cid': 'c-lock-0001'}, H)
            dt = time.monotonic() - t0
            self.assertEqual(st, 200, raw)
            self.assertLess(dt, 1.0, f'/ask 가 {dt:.2f}초')
            t0 = time.monotonic()
            st, _, _ = S.req(self.port, 'POST', '/ask', {'text': '두 번째', 'cid': 'c-lock-0002'}, H)
            self.assertEqual(st, 200)
            self.assertLess(time.monotonic() - t0, 1.0)
        finally:
            release(h)
        # 잠금이 풀린 뒤 — 줄이 들어갔거나 센 수로 남는다 (잃은 줄 0)
        recv = lambda: len([r for r in self.lines() if r['ev'] == 'ask.recv'])
        S.wait_for(lambda: recv() + lost_total(self.d) >= 2, 12)
        self.assertEqual(recv() + lost_total(self.d), 2)

    def test_trace_post_waits_at_most_deadline(self):
        h = hold(self.d, 8)
        try:
            t0 = time.monotonic()
            st, got = self.post({'events': [{'ev': 'send.ok', 't': int(time.time() * 1000)}]})
            dt = time.monotonic() - t0
            self.assertEqual(st, 200)
            self.assertEqual(got['saved'], 0)
            self.assertLess(dt, 6.0, f'{dt:.2f}초')
            # Node 는 응답을 막지 않고(G4K02) 뒤에서 마감까지 시도한 뒤 센다 — 잠금이 잡혀 있는 동안 센 수가 생긴다
            S.wait_for(lambda: lost_total(self.d) >= 1, 7)
        finally:
            release(h)
        self.assertGreaterEqual(lost_total(self.d), 1)


class G3K02Unit(unittest.TestCase):
    def test_python_flock_wait_has_deadline(self):
        tmp = S.TempDir()
        try:
            h = hold(tmp.path, 6.3)
            try:
                t = int(time.time() * 1000)
                t0 = time.monotonic()
                lost = T.save(tmp.path, [T.build(t, 'rx', 'ask.recv', {'id': 'a1'})], t)
                dt = time.monotonic() - t0
            finally:
                release(h)
            self.assertEqual(lost, 1)
            self.assertLessEqual(dt, T.LOCK_WAIT + 0.5)
        finally:
            tmp.cleanup()


class G3K04ShortSay(unittest.TestCase):
    def test_short_lived_say_keeps_lost_count(self):
        tmp = S.TempDir()
        try:
            d = tmp.path / 'asks'
            S.seed(d)
            h = hold(d, 30)
            try:
                env = dict(os.environ, KOKBAR_RUNTIME=RT, PYTHONDONTWRITEBYTECODE='1')
                env.pop('KOKBAR_TRACE', None)
                r = subprocess.run(['sh', str(S.BIN), 'say', '진행 시험', '--ask', 'a1', '--dir', str(d)], env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(lost_total(d), 1)
            finally:
                release(h)
            # 잠금이 풀린 뒤 첫 쓰기가 센 수를 dropped.json 에 모은다
            r = subprocess.run(['sh', str(S.BIN), 'say', '두 번째', '--ask', 'a1', '--dir', str(d)], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            got = json.loads((d / 'trace' / 'dropped.json').read_text())
            self.assertEqual(got.get(today()), 1)
            self.assertEqual(glob.glob(str(d / 'trace' / 'dropped.pending-*')), [])
            self.assertEqual(lost_total(d), 1)
        finally:
            tmp.cleanup()


class G3K06Speed(unittest.TestCase):
    """하루 한도 안에서 가장 많은 줄(65k)을 읽어도 한 번에 1초 안"""

    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path
        (self.d / 'trace').mkdir()
        day = datetime.date.today()
        base = int(datetime.datetime.combine(day, datetime.time(0, 0)).timestamp() * 1000)
        n = 0
        size = 0
        out = []
        i = 0
        while True:
            t = base + (i * 1327) % 86399000
            line = json.dumps({'t': t, 'src': 'rx', 'ev': 'ask.recv', 'id': f'a{i}', 'ok': True}) + '\n'
            if size + len(line) > T.DAY_MAX:
                break
            out.append(line)
            size += len(line)
            i += 1
        (self.d / 'trace' / f'{day.isoformat()}.jsonl').write_text(''.join(out))
        self.n = len(out)

    def tearDown(self):
        self.tmp.cleanup()

    def test_biggest_day_under_one_second(self):
        self.assertGreater(self.n, 40000)
        best = None
        for _ in range(2):
            t0 = time.monotonic()
            r = kb('trace', '--dir', str(self.d), '--json', env={'KOKBAR_RUNTIME': RT})
            dt = time.monotonic() - t0
            self.assertEqual(r.returncode, 0, r.stderr[:300])
            best = dt if best is None else min(best, dt)
            self.assertTrue(json.loads(r.stdout)['ok'])
        print(f'\n[G3K06 {RT}] {self.n} lines: {best * 1000:.0f} ms', file=sys.stderr)
        self.assertLess(best, 1.0)

    def test_python_data_under_one_second(self):
        t0 = time.monotonic()
        d = T.data(str(self.d))
        dt = time.monotonic() - t0
        print(f'\n[G3K06 python data()] {self.n} lines: {dt * 1000:.0f} ms', file=sys.stderr)
        self.assertEqual(d['summary']['asks'], self.n)
        self.assertLess(dt, 1.0)

    def test_python_data_with_slow_localtime_under_one_second(self):
        """시각 변환(fromtimestamp)이 줄마다 66µs 걸리는 환경(게이트 독립 검토 측정 4.3초 / 65k)에서도 — 줄마다 부르지 않는다"""
        real = T.datetime.datetime

        class Slow(real):
            @classmethod
            def fromtimestamp(cls, ts, tz=None):
                end = time.perf_counter() + 66e-6
                while time.perf_counter() < end:
                    pass
                return real.fromtimestamp(ts, tz)

        class Mod:
            datetime = Slow
            date = T.datetime.date
            time = T.datetime.time
            timedelta = T.datetime.timedelta

        saved = T.datetime
        T.datetime = Mod
        try:
            t0 = time.monotonic()
            d = T.data(str(self.d))
            dt = time.monotonic() - t0
        finally:
            T.datetime = saved
        print(f'\n[G3K06 python slow-localtime] {self.n} lines: {dt * 1000:.0f} ms', file=sys.stderr)
        self.assertEqual(d['summary']['asks'], self.n)
        self.assertLess(dt, 1.0)


class CrossRuntime(unittest.TestCase):
    """두 수신기에 같은 입력 — bt · 거절 why · 읽기 실패 · /trace/data 가 같다"""

    @unittest.skipIf(RT == 'node', '두 판을 섞는 칸 — 한 번만')
    def test_same_lines_and_data(self):
        out = {}
        bt = int(time.time() * 1000) - 90000
        for rt in ('python', 'node'):
            tmp = S.TempDir()
            d = tmp.path / 'asks'
            S.seed(d)
            port = S.pick()
            p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'trc'), port, env={'KOKBAR_RUNTIME': rt})
            try:
                for body in (b'{x', {'events': 'x'}, {'project': 'o', 'events': []}, {'events': [{'ev': 'conn.down', 'bt': bt, 'why': 'refused', 'n': 3, 'ok': False}, {'ev': 'send.ok', 't': bt + 9}]}):
                    b = body if isinstance(body, bytes) else json.dumps(body).encode()
                    S.req(port, 'POST', '/trace', b, H)
                f = d / 'trace' / f'{today()}.jsonl'
                rows = [json.loads(x) for x in f.read_text().splitlines()]
                for r in rows:
                    r.pop('t')
                st, _, raw = S.req(port, 'GET', '/trace/data', headers={'Host': f'127.0.0.1:{port}'})
                dd = json.loads(raw)
                f.chmod(0)
                st, _, raw2 = S.req(port, 'GET', '/trace/data', headers={'Host': f'127.0.0.1:{port}'})
                f.chmod(0o644)
                un = json.loads(raw2)
                out[rt] = (rows, {k: dd[k] for k in ('ok', 'read', 'summary', 'total')}, {k: un[k] for k in ('ok', 'read', 'total')})
            finally:
                S.stop(p)
                tmp.cleanup()
        self.assertEqual(out['python'], out['node'])


if __name__ == '__main__':
    unittest.main()
