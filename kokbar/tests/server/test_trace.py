"""진단 기록 (trace, 1.0.46) — POST /trace · GET /trace · /trace/data · --trace off · /ping caps · say 의 note.say · kokbar trace.

KOKBAR_RUNTIME(python · node) 로 고른 판 하나를 띄워 HTTP · 명령으로만 본다 (단위 칸은 Python 모듈 trace.py 를 직접 — Node 판은 parity 가 같은 바이트를 본다).
두 판 바이트 맞대기는 test_runtime_parity.py test_13_trace. 실제 값을 본다: 응답 · <dir>/trace/<날짜>.jsonl 줄 · /trace/data 집계 · 명령 출력.
"""
import datetime
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import support as S
from kokbar_server import releases, trace as T

P = None
H = {'Origin': S.ORIGIN}
RT = os.environ.get('KOKBAR_RUNTIME', 'python')


def today():
    return datetime.date.today().isoformat()


def ev(name='send.ok', **kw):
    e = {'ev': name, 't': int(datetime.datetime.now().timestamp() * 1000)}
    e.update(kw)
    return e


def kb(*args, cwd=None, env=None):
    return subprocess.run(['sh', str(S.BIN), *args], capture_output=True, text=True, cwd=cwd, timeout=30,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', **(env or {})))


class TraceHttp(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d)
        global P
        P = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(P, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'trc'), P)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, body, headers=H):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        st, _, raw = S.req(P, 'POST', '/trace', body, headers)
        return st, S.jbody(raw)

    def lines(self, day=None):
        f = self.d / 'trace' / f'{day or today()}.jsonl'
        return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()] if f.is_file() else []

    def data(self, q=''):
        st, h, raw = S.req(P, 'GET', '/trace/data' + q, headers={'Host': f'127.0.0.1:{P}'})
        self.assertEqual(st, 200, raw[:200])
        return json.loads(raw)

    # ── 켤 때 · /ping
    def test_00_serve_start_line_and_caps(self):
        got = [x for x in self.lines() if x['ev'] == 'serve.start']
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]['src'], got[0]['ok'], got[0]['why']), ('rx', True, 'continuous'))
        self.assertRegex(got[0]['v'], r'^\d+\.\d+\.\d+$')
        self.assertEqual(list(got[0])[:3], ['t', 'src', 'ev'])
        st, _, raw = S.req(P, 'GET', '/ping')
        self.assertIn('trace', json.loads(raw)['caps'])

    # ── POST /trace
    def test_post_saves_lines_in_fixed_order(self):
        n0 = len(self.lines())
        bt = int(datetime.datetime.now().timestamp() * 1000) - 5000
        st, j = self.post({'project': 'trc', 'bid': 'bid-aaaaaa1', 'events': [
            {'ev': 'send.ok', 't': bt, 'cid': 'c-abc123', 'id': 'a1b2c3', 'ok': True, 'st': 200, 'ms': 12, 'why': 'ok.fast', 'v': '1.0.46'},
            {'ev': 'conn.down', 't': bt, 'why': 'refused', 'n': 3, 'ok': False}]})
        self.assertEqual((st, j), (200, {'ok': True, 'saved': 2, 'bad': 0}))
        got = self.lines()[n0:]
        self.assertEqual((got[0]['src'], got[0]['id'], got[0]['cid'], got[0]['st'], got[0]['bt'], got[0]['o']), ('bar', 'a1b2c3', 'c-abc123', 200, bt, 'localhost:15123'))
        self.assertNotEqual(got[0]['t'], bt)   # t 는 받은 시각
        self.assertEqual((got[1]['ev'], got[1]['n'], got[1]['ok']), ('conn.down', 3, False))
        keys = list(got[0])
        order = ['t', 'src', 'ev', 'id', 'cid', 'ok', 'st', 'why', 'ms', 'v', 'o', 'n', 'bt']
        self.assertEqual(keys, [k for k in order if k in keys])

    def test_allow_list_drops_text_email_digits(self):
        n0 = len(self.lines())
        st, j = self.post({'events': [
            ev('send.ok', cid='c-1', why='ok', text='문의 글', email='a@b.co', value='입력값', path='/user/1?q=비밀'),
            ev('send.fail', cid='c-2', why='a@b.co'), ev('send.fail', cid='c-3', why='err 12345678'), ev('send.fail', cid='a@b.co', why='x' * 41),
            ev('send.fail', cid='c-12345678901', why='refused', st=99999, ms=-1, n=0, v='1.0', ok='yes'),
            ev('nope'), ev('ask.recv'), {'t': 1}, 'str', None, 5]})
        self.assertEqual((st, j), (200, {'ok': True, 'saved': 5, 'bad': 6}))
        got = self.lines()[n0:]
        raw = json.dumps(got, ensure_ascii=False)
        for bad in ('문의 글', 'a@b.co', '입력값', '비밀', 'err 12345678', 'text', 'email', 'value', 'path'):
            self.assertNotIn(bad, raw)
        self.assertNotIn('why', got[1])
        self.assertNotIn('why', got[2])
        self.assertNotIn('cid', got[3])   # 이메일 모양 cid 는 버린다
        self.assertEqual(got[4]['cid'], 'c-12345678901')   # id · cid 칸은 숫자 5자리 이상이어도 된다
        for k in ('st', 'ms', 'n', 'v', 'ok'):
            self.assertNotIn(k, got[4])
        self.assertEqual(got[4]['why'], 'refused')

    def test_origin_project_limits(self):
        for h in ({'Origin': S.OTHER}, {}, {'Origin': 'null'}):
            self.assertEqual(S.req(P, 'POST', '/trace', {'events': []}, h)[0], 403, h)
        self.assertEqual(self.post({'project': 'other', 'events': []}), (409, {'ok': False, 'reason': 'project'}))
        self.assertEqual(self.post({'events': [ev()] * 201}), (413, {'ok': False, 'reason': 'too-many'}))
        self.assertEqual(self.post(b'{"events": [' + b' ' * (64 * 1024) + b']}'), (413, {'ok': False, 'reason': 'too-large'}))
        self.assertEqual(self.post(b'{bad')[1], {'ok': False, 'reason': 'json'})
        self.assertEqual(self.post({'events': 'x'})[1], {'ok': False, 'reason': 'shape'})
        self.assertEqual(self.post(['x'])[1], {'ok': False, 'reason': 'shape'})
        self.assertEqual(self.post({'events': [ev()] * 200})[1]['saved'], 200)

    def test_same_bid_not_twice(self):
        n0 = len(self.lines())
        body = {'bid': 'bid-dup-0001', 'events': [ev('chat.gap', why='sse-down')]}
        self.assertEqual(self.post(body), (200, {'ok': True, 'saved': 1, 'bad': 0}))
        self.assertEqual(self.post(body), (200, {'ok': True, 'saved': 0, 'bad': 0, 'dup': True}))
        self.assertEqual(len(self.lines()) - n0, 1)

    def test_lost_count_recorded(self):
        n0 = len(self.lines())
        self.assertEqual(self.post({'events': [], 'lost': 7})[1]['saved'], 0)
        got = self.lines()[n0:]
        self.assertEqual([(g['ev'], g['n'], g['why'], g['ok']) for g in got], [('bar.error', 7, 'lost', False)])

    # ── 화면 · 자료는 이 컴퓨터에서만
    def test_page_and_data_local_only(self):
        st, h, raw = S.req(P, 'GET', '/trace', headers={'Host': f'127.0.0.1:{P}'})
        self.assertEqual(st, 200)
        self.assertIn(b"location.pathname", raw)
        self.assertIn('default-src', h['content-security-policy'])
        self.assertEqual(raw, (Path(T.__file__).parent / 'trace.html').read_bytes())
        self.assertEqual(S.req(P, 'GET', '/trace', headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(S.req(P, 'GET', '/trace/data', headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(S.req(P, 'GET', '/trace/data', headers={'Host': f'127.0.0.1:{P}', 'Sec-Fetch-Site': 'cross-site'})[0], 403)
        nav = {'Host': f'127.0.0.1:{P}', 'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'}
        self.assertEqual(S.req(P, 'GET', '/trace', headers=nav)[0], 200)

    def test_foreign_origin_and_http_errors(self):
        """허용 안 된 origin(ping 포함)은 why=origin 한 줄로 묶이고, 4xx 응답은 모두 한 줄"""
        bad = {'Origin': 'http://evil-ping.test:4321'}
        for _ in range(3):
            self.assertEqual(S.req(P, 'GET', '/ping', headers=bad)[0], 200)
        self.assertEqual(S.req(P, 'POST', '/ask', {'text': 'x'}, bad)[0], 403)
        self.assertEqual(S.req(P, 'GET', '/no-such-page', headers=H)[0], 404)
        rows = self.lines()
        mine = [r for r in rows if r.get('o') == 'evil-ping.test:4321']
        self.assertEqual(len(mine), 1, mine)
        self.assertEqual((mine[0]['ev'], mine[0]['why'], mine[0]['st'], mine[0]['ok']), ('ask.reject', 'origin', 403, False))
        self.assertEqual([r['why'] for r in rows if r.get('st') == 404], ['http-404'])
        st, _, raw = S.req(P, 'GET', '/trace/data', headers={'Host': f'127.0.0.1:{P}'})
        self.assertGreaterEqual(json.loads(raw)['summary']['origin'], 1)

    # ── 문의 하나가 흐른 뒤
    def test_flow_ask_say_data_cli(self):
        st, _, raw = S.req(P, 'POST', '/ask', {'text': '흐름 시험 문의', 'url': S.ORIGIN + '/x', 'cid': 'c-flow-0001'}, H)
        self.assertEqual(st, 200, raw)
        aid = json.loads(raw)['id']
        st, _, raw = S.req(P, 'POST', '/ask', {'text': '흐름 시험 문의', 'url': S.ORIGIN + '/x', 'cid': 'c-flow-0001'}, H)
        self.assertTrue(json.loads(raw).get('dup'))
        self.assertEqual(S.req(P, 'POST', '/ask', b'{bad', H)[0], 400)
        self.assertEqual(S.req(P, 'POST', '/ask', {'text': 'x'}, {'Origin': S.OTHER})[0], 403)
        self.assertEqual(self.post({'events': [ev('send.ok', cid='c-flow-0001', id=aid, ok=True, st=200, ms=30)]})[0], 200)
        r = kb('say', '고쳤다', '--ask', aid, '--kind', '진행', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = kb('say', '끝', '--ask', aid, '--kind', '완료', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        by = [(x['ev'], x['src'], x.get('why'), x.get('ok')) for x in self.lines() if x.get('id') == aid]
        self.assertEqual(by, [('ask.recv', 'rx', None, True), ('ask.dup', 'rx', None, True), ('send.ok', 'bar', None, True),
                              ('note.say', 'say', 'progress', True), ('note.say', 'say', 'done', True), ('ask.done', 'say', None, True)])
        d = self.data()
        a = next(x for x in d['asks'] if x['id'] == aid)
        self.assertEqual((a['state'], a['cid']), ('done', 'c-flow-0001'))
        self.assertEqual([s['ev'] for s in a['steps']], ['ask.recv', 'ask.dup', 'send.ok', 'note.say', 'note.say', 'ask.done'])
        self.assertTrue(all(isinstance(s['t'], int) for s in a['steps']))
        self.assertGreaterEqual(d['summary']['rejects'], 2)
        rej = [x for x in self.lines() if x['ev'] == 'ask.reject']
        self.assertEqual(sorted((x['st'], x['why']) for x in rej)[-2:], [(400, 'json'), (403, 'origin')])
        self.assertEqual(len(d['strip']), 144)
        self.assertEqual(self.data('?id=' + aid)['total'], 6)
        self.assertEqual(self.data('?id=c-flow-0001')['total'], 6)
        self.assertEqual(self.data('?errors=1&id=' + aid)['total'], 0)
        # CLI
        r = kb('trace', '--dir', str(self.d), '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        j = json.loads(r.stdout)
        self.assertEqual(j['summary']['done'], d['summary']['done'])
        r = kb('trace', '--dir', str(self.d), '--id', aid)
        self.assertIn('어긋남', r.stdout)
        r = kb('trace', '--dir', str(self.d), '--day', '2001-01-01')
        self.assertEqual(r.returncode, 0)
        self.assertIn('기록 없음', r.stdout)

    def test_page_param_errors_filter(self):
        self.post({'events': [ev('send.fail', cid='c-bad-0001', ok=False, why='timeout', st=0)]})
        d = self.data('?errors=1')
        self.assertTrue(d['items'])
        self.assertTrue(all(x.get('ok') is False or x['ev'] in T.ERR_EVS for x in d['items']))
        self.assertTrue(any(a['cid'] == 'c-bad-0001' and a['state'] == 'failed' for a in d['asks']))
        self.assertEqual(self.data('?page=abc&day=x')['page'], 1)


class TraceUnit(unittest.TestCase):
    """trace.py 를 직접 — 보관 지우기 · 하루 한도 · 자료 계산(stuck · state) · 끄기"""

    def setUp(self):
        self.tmp = S.TempDir()
        self.base = str(self.tmp.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_bar_click_keeps_only_button_name(self):
        """1.0.49 bar.click — 단추 이름(why)만, id · 글 · 선택자 · 엉뚱한 why 는 남기지 않는다"""
        r = T.build(1, 'bar', 'bar.click', {'why': 'copy', 'id': 'fixture-id', 'text': 'x', 'selector': '#a', 'bt': 5})
        self.assertEqual(r, {'t': 1, 'src': 'bar', 'ev': 'bar.click', 'why': 'copy', 'bt': 5})
        r = T.build(1, 'bar', 'bar.click', {'why': 'private-fixture', 'id': 'fixture-id'})
        self.assertEqual(r, {'t': 1, 'src': 'bar', 'ev': 'bar.click'})

    def put(self, rows, day=None):
        d = Path(self.base) / 'trace'
        d.mkdir(exist_ok=True)
        with open(d / f'{day or today()}.jsonl', 'a', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')

    def test_retention_deletes_only_dated_old_files(self):
        d = Path(self.base) / 'trace'
        d.mkdir()
        old = (datetime.date.today() - datetime.timedelta(days=20)).isoformat()
        edge = (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
        for n in (f'{old}.jsonl', f'{edge}.jsonl', f'{today()}.jsonl', 'dropped.json', 'notes.txt', '2020-01-01.jsonl.bak', 'x-2020-01-01.jsonl'):
            (d / n).write_text('{}\n')
        (d / 'sub').mkdir()
        (d / 'sub' / '2020-01-01.jsonl').write_text('{}\n')
        self.assertEqual(T.purge(self.base, datetime.date.today(), 14), 1)
        self.assertEqual(sorted(p.name for p in d.iterdir()), sorted([f'{edge}.jsonl', f'{today()}.jsonl', 'dropped.json', 'notes.txt', '2020-01-01.jsonl.bak', 'x-2020-01-01.jsonl', 'sub']))
        self.assertEqual(T.purge(self.base, datetime.date.today(), 1), 1)   # keep 1 → 14 일 전 것도

    def test_tracer_purges_on_first_emit_and_day_change(self):
        d = Path(self.base) / 'trace'
        d.mkdir()
        (d / '2020-01-01.jsonl').write_text('{}\n')
        tr = T.Tracer(self.base, True, 14)
        tr.emit('serve.start', ok=True, v='1.0.46', why='once')
        self.assertFalse((d / '2020-01-01.jsonl').exists())
        (d / '2020-01-02.jsonl').write_text('{}\n')
        tr.emit('serve.stop')
        self.assertTrue((d / '2020-01-02.jsonl').exists())   # 같은 날엔 다시 안 지운다
        tr.day = '2000-01-01'
        tr.emit('serve.stop')
        self.assertFalse((d / '2020-01-02.jsonl').exists())

    def test_off_writes_nothing(self):
        tr = T.Tracer(self.base, False)
        tr.emit('serve.start', ok=True)
        self.assertFalse((Path(self.base) / 'trace').exists())

    def test_day_limit_counts_dropped(self):
        old = T.DAY_MAX
        T.DAY_MAX = 600
        try:
            t = int(datetime.datetime.now().timestamp() * 1000)
            rows = [T.build(t, 'rx', 'ask.recv', {'id': f'a{i}', 'ok': True}) for i in range(20)]
            lost = T.save(self.base, rows, t)
        finally:
            T.DAY_MAX = old
        f = Path(self.base) / 'trace' / f'{today()}.jsonl'
        self.assertGreater(lost, 0)
        self.assertLessEqual(f.stat().st_size, 600)
        self.assertEqual(len(f.read_text().splitlines()) + lost, 20)
        self.assertEqual(json.loads((Path(self.base) / 'trace' / 'dropped.json').read_text()), {today(): lost})

    def test_data_states_and_stuck(self):
        now = int(datetime.datetime.now().timestamp() * 1000)
        m = 60 * 1000
        R = lambda t, ev, **kw: dict({'t': t, 'src': 'rx', 'ev': ev}, **kw)
        self.put([
            R(now - 50 * m, 'ask.recv', id='aaaaaaaaa1', ok=True),                       # 50분 전 받고 답 없음 → stuck
            R(now - 5 * m, 'ask.recv', id='aaaaaaaaa2', ok=True),                         # 5분 전 → waiting
            R(now - 50 * m, 'ask.recv', id='aaaaaaaaa3', ok=True), R(now - 40 * m, 'note.say', id='aaaaaaaaa3', src='say', ok=True, why='progress'),   # answered
            R(now - 50 * m, 'ask.recv', id='aaaaaaaaa4', ok=True), R(now - 40 * m, 'ask.done', id='aaaaaaaaa4', ok=True),                             # done
            R(now - 3 * m, 'send.fail', src='bar', cid='c-never-1', ok=False, why='refused'),                                                         # failed (못 받음)
            R(now - 30 * m, 'ask.reject', st=403, why='origin', ok=False),
            R(now - 20 * m, 'conn.down', src='bar', why='refused', n=4, ok=False),
            R(now - 19 * m, 'bar.mount', src='bar', v='1.0.46', why='server-1.0.45'),
            R(now - 18 * m, 'rx.error', why='oserror', ok=False),
            {'t': now, 'src': 'rx', 'ev': 'unknown.ev'}, {'t': 'x', 'src': 'rx', 'ev': 'ask.recv'}, 'junk',
        ])
        d = T.data(self.base, 'p', True, now=now)
        st = {a['id'] or a['cid']: a['state'] for a in d['asks']}
        self.assertEqual(st, {'aaaaaaaaa1': 'stuck', 'aaaaaaaaa2': 'waiting', 'aaaaaaaaa3': 'answered', 'aaaaaaaaa4': 'done', 'c-never-1': 'failed'})
        self.assertEqual(d['summary'], {'asks': 5, 'done': 1, 'stuck': 1, 'rejects': 1, 'conn_down': 4, 'send_fail': 1, 'mismatch': 1, 'errors': 1, 'origin': 1})
        stuck = next(a for a in d['asks'] if a['state'] == 'stuck')
        self.assertEqual(stuck['steps'][-1]['ev'], 'ask.stuck')   # 파일에 쓰지 않고 data() 가 만든다
        self.assertNotIn('ask.stuck', Path(self.base, 'trace', f'{today()}.jsonl').read_text())
        self.assertTrue(any(x['ev'] == 'ask.stuck' and x['id'] == 'aaaaaaaaa1' for x in d['items']))
        e = T.data(self.base, 'p', True, errors=True, now=now)
        self.assertEqual(sorted(a['state'] for a in e['asks']), ['failed', 'stuck'])
        self.assertTrue(all(x.get('ok') is False or x['ev'] in T.ERR_EVS for x in e['items']))
        self.assertEqual(T.total_bad(d), 1 + 1 + 1 + 4 + 1 + 1 + 1)
        # 하루 띠 — 클릭한 시각 ±10분
        import datetime as dt
        h, mi = dt.datetime.fromtimestamp((now - 20 * m) // 1000).hour, dt.datetime.fromtimestamp((now - 20 * m) // 1000).minute
        slot = d['strip'][h * 6 + mi // 10]
        self.assertGreaterEqual(slot['conn_bad'], 1)
        at = f'{h:02d}:{mi:02d}'
        near = T.data(self.base, 'p', True, at=at, now=now)
        self.assertIn('conn.down', [x['ev'] for x in near['items']])
        self.assertNotIn('ask.recv', [x['ev'] for x in near['items'] if x.get('id') == 'aaaaaaaaa1' and x['t'] == now - 50 * m])

    def test_say_writes_note_say_without_receiver(self):
        S.seed(Path(self.base))
        r = kb('say', '진행 중', '--dir', self.base, '--ask', 'aaaaaaaaaaa3', '--kind', '질문')
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = [json.loads(x) for x in Path(self.base, 'trace', f'{today()}.jsonl').read_text().splitlines()]
        self.assertEqual([(x['src'], x['ev'], x['why'], x['id']) for x in rows], [('say', 'note.say', 'question', 'aaaaaaaaaaa3')])

    def test_say_off_by_env(self):
        S.seed(Path(self.base))
        r = kb('say', '진행 중', '--dir', self.base, env={'KOKBAR_TRACE': 'off'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(Path(self.base, 'trace').exists())

    def test_doc_tables_match_code(self):
        """칸 이름 · ev 이름 목록이 trace.md 의 표(형식 v1 정본)와 같다 — 다른 도구(Atlas)가 이 표를 믿고 읽는다"""
        import re
        text = (Path(T.__file__).parents[2] / 'docs' / 'trace.md').read_text(encoding='utf-8')
        def names(head):
            sec = text.split(head, 1)[1].split('\n#', 1)[0]
            return re.findall(r'(?m)^\| `([^`]+)` \|', sec)
        self.assertEqual(names('### 칸 표'), list(T.FIELDS))
        self.assertEqual(names('### ev 표'), list(T.EVENTS))

    def test_html_ships_in_release_snapshot(self):
        self.assertTrue((Path(T.__file__).parent / 'trace.html').is_file())
        srcs = {str(a): b for a, b in releases.server_snapshot_sources()}
        self.assertIn(str(Path(T.__file__).parent), srcs)   # kokbar_server 폴더째 실린다 — trace.html 도
        text = (Path(T.__file__).parent / 'trace.html').read_text(encoding='utf-8')
        self.assertIn("location.pathname", text)
        self.assertNotIn('http://', text.replace('http://www.w3.org', ''))   # 바깥 요청 없음


class TraceOff(unittest.TestCase):

    def test_off_flags(self):
        for how in ('flag', 'env', 'toml'):
            tmp = S.TempDir()
            try:
                d = tmp.path / 'asks'
                S.seed(d)
                port = S.pick()
                extra, env = [], {}
                if how == 'flag':
                    extra = ['--trace', 'off']
                elif how == 'env':
                    env = {'KOKBAR_TRACE': 'off'}
                else:
                    (tmp.path / 'kokbar.toml').write_text('[serve]\ntrace = false\n')
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, *extra), port, cwd=str(tmp.path), env=env)
                try:
                    st, _, raw = S.req(port, 'GET', '/ping')
                    self.assertNotIn('trace', json.loads(raw)['caps'], how)
                    st, _, raw = S.req(port, 'POST', '/trace', {'events': []}, H)
                    self.assertEqual((st, json.loads(raw)), (404, {'ok': False, 'reason': 'off'}), how)
                    S.req(port, 'POST', '/ask', {'text': '꺼짐 시험', 'url': S.ORIGIN + '/x'}, H)
                    st, _, raw = S.req(port, 'GET', '/trace/data', headers={'Host': f'127.0.0.1:{port}'})
                    self.assertFalse(json.loads(raw)['trace'], how)
                finally:
                    S.stop(p)
                self.assertFalse((d / 'trace').exists(), how)
            finally:
                tmp.cleanup()

    def test_keep_range(self):
        r = kb('serve', '9', '--trace-keep', '0')
        self.assertEqual(r.returncode, 1)
        self.assertIn('--trace-keep', r.stderr)


class TraceMultiProcess(unittest.TestCase):
    """r49 K7 — say 명령(다른 프로세스) 여럿과 수신기가 같은 하루 파일에 같이 덧붙여도 줄이 섞이거나 잃지 않고, 5MB 검사 · dropped.json 이 맞는다.
    Python · Node 두 판 모두(KOKBAR_RUNTIME). 잠금 파일 trace/.lock — 본문 파일은 rename 하지 않는다"""

    SAYS = 40
    HITS = 20
    RX_RT = SAY_RT = None   # 수신기 · say 판을 따로 고를 때(KOKBAR_RUNTIME 값)

    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'asks'
        S.seed(self.d)
        self.port = S.pick()
        self.p, _ = S.spawn(S.new_cmd(self.port, self.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'trc'), self.port,
                              env={'KOKBAR_RUNTIME': self.RX_RT} if self.RX_RT else None)
        self.f = self.d / 'trace' / f'{today()}.jsonl'

    def tearDown(self):
        S.stop(self.p)
        self.tmp.cleanup()

    def storm(self):
        """say 프로세스 SAYS 개를 한꺼번에 띄우고, 그동안 수신기에 거절될 요청 HITS 번"""
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        env.pop('KOKBAR_TRACE', None)
        if self.SAY_RT:
            env['KOKBAR_RUNTIME'] = self.SAY_RT
        procs = [subprocess.Popen(['sh', str(S.BIN), 'say', f'진행 {i}', '--dir', str(self.d), '--ask', 'aaaaaaaaaaa3'], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for i in range(self.SAYS)]
        for _ in range(self.HITS):
            self.assertEqual(S.req(self.port, 'POST', '/ask', {'text': 'x'})[0], 403)
        for q in procs:
            err = q.communicate(timeout=60)[1]
            self.assertEqual(q.returncode, 0, err)

    def settle(self, total, limit=6):
        """수신기는 잠금이 막히면 뒤에서 쓴다(G4K02) — 쓴 줄 + 센 수가 total 이 될 때까지 마감 안에서만 기다린다. 모자라거나 넘치면 부른 시험이 실패한다"""
        dp = self.d / 'trace' / 'dropped.json'
        end = time.time() + limit
        while True:
            mine = sum(1 for r in self.rows() if r and r['ev'] in ('note.say', 'ask.reject'))
            try:
                lost = json.loads(dp.read_text()).get(today(), 0)
            except (OSError, ValueError):
                lost = 0
            if mine + lost >= total or time.time() > end:
                return
            time.sleep(0.05)

    def rows(self):
        out = []
        for raw in self.f.read_bytes().split(b'\n'):
            if not raw.strip():
                continue
            try:
                out.append(json.loads(raw))
            except ValueError:
                out.append(None)   # 섞인 줄
        return out

    def test_concurrent_lines_not_mixed_not_lost(self):
        self.storm()
        self.settle(self.SAYS + self.HITS)
        rows = self.rows()
        self.assertNotIn(None, rows, '섞인 줄')
        self.assertEqual(sum(1 for r in rows if r['ev'] == 'note.say'), self.SAYS)
        self.assertEqual(sum(1 for r in rows if r['ev'] == 'ask.reject' and r.get('why') == 'http-403'), self.HITS)
        self.assertFalse((self.d / 'trace' / 'dropped.json').exists())

    def test_concurrent_day_limit_and_dropped_exact(self):
        """5MB 가 거의 찬 파일에 동시에 덧붙이면 — 파일은 5MB 를 안 넘고, 쓴 줄 + dropped.json = 시도한 줄"""
        self.f.parent.mkdir(parents=True, exist_ok=True)
        left = 3000
        pad = T.DAY_MAX - left - (self.f.stat().st_size if self.f.exists() else 0)
        with open(self.f, 'ab') as fh:
            fh.write(b'x' * (pad - 1) + b'\n')
        self.storm()
        self.settle(self.SAYS + self.HITS)
        self.assertLessEqual(self.f.stat().st_size, T.DAY_MAX)
        mine = [r for r in self.rows() if r and r['ev'] in ('note.say', 'ask.reject')]
        dp = self.d / 'trace' / 'dropped.json'
        lost = json.loads(dp.read_text())[today()] if dp.exists() else 0
        self.assertGreater(lost, 0)
        self.assertEqual(len(mine) + lost, self.SAYS + self.HITS)

    def test_lock_file_is_separate_and_body_not_renamed(self):
        self.storm()
        self.assertTrue((self.d / 'trace' / '.lock').is_file())
        ino = self.f.stat().st_ino
        self.storm()
        self.assertEqual(self.f.stat().st_ino, ino)
        self.assertEqual([n for n in os.listdir(self.d / 'trace') if n.endswith('.tmp')], [])


@unittest.skipIf(RT == 'node', '두 판을 섞는 칸 — 한 번만')
class TraceMultiProcessCrossRuntime(TraceMultiProcess):
    """수신기 Node 판 + say Python 판 (flock · O_EXCL 두 길이 섞여도 같은 결과)"""
    RX_RT, SAY_RT = 'node', 'python'


@unittest.skipIf(RT == 'node', '두 판을 섞는 칸 — 한 번만')
class TraceMultiProcessCrossRuntimeRev(TraceMultiProcess):
    RX_RT, SAY_RT = 'python', 'node'


if __name__ == '__main__':
    unittest.main()
