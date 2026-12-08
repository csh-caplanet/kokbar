"""활동 기록 (1.0.43) — POST /activity · GET /activity · /activity/data · --activity off · /ping 의 activity.

KOKBAR_RUNTIME(python · node) 로 고른 판 하나를 띄워 HTTP 로만 본다. 두 판 바이트 맞대기는 test_runtime_parity.py test_09_activity.
실제 값을 본다: 응답 상태 · 본문, <dir>/activity/<날짜>.jsonl 줄, dropped.json, /activity/data 집계(많이 누른 요소 · 10분 칸 · 낱건 쪽).
"""
import datetime
import json
import os
import unittest

import support as S

P = None
H = {'Origin': S.ORIGIN}
T0 = 1764720000000   # 2025-12-03 무렵 ms — 시각 칸은 받은 날과 다르면 받은 시각(rt)으로 센다


def today():
    return datetime.date.today().isoformat()


def ev(k='click', **kw):
    e = {'t': kw.pop('t', int(datetime.datetime.now().timestamp() * 1000)), 'k': k, 'page': kw.pop('page', '/admin/user')}
    e.update(kw)
    return e


def click(name='저장', sel='main > button.save', **kw):
    return ev('click', el={'tag': 'button', 'id': kw.pop('id', ''), 'role': '', 'name': name, 'sel': sel}, x=kw.pop('x', 0.5), y=kw.pop('y', 0.25), **kw)


class Activity(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d)
        global P
        P = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(P, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'act'), P)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, body, headers=H, port=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()   # ascii — 홀로 선 \ud800 도 그대로 실린다
        st, _, raw = S.req(port or P, 'POST', '/activity', body, headers)
        return st, S.jbody(raw)

    def lines(self, day=None):
        f = self.d / 'activity' / f'{day or today()}.jsonl'
        return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()] if f.is_file() else []

    def data(self, q=''):
        st, h, raw = S.req(P, 'GET', '/activity/data' + q, headers={'Host': f'127.0.0.1:{P}'})
        self.assertEqual(st, 200, raw[:200])
        return json.loads(raw)

    # ── /ping
    def test_ping_activity_on_by_default(self):
        st, _, raw = S.req(P, 'GET', '/ping')
        self.assertIs(json.loads(raw).get('activity'), True)
        st, _, raw = S.req(P, 'GET', '/ping?n=abc123')
        self.assertIs(json.loads(raw).get('activity'), True)

    # ── POST /activity
    def test_post_saves_lines(self):
        n0 = len(self.lines())
        st, j = self.post({'project': 'act', 'events': [click(t=T0 + 1), ev('route', t=T0 + 2, page='/admin/order')]})
        self.assertEqual((st, j), (200, {'ok': True, 'saved': 2, 'bad': 0, 'dropped': 0}))
        got = self.lines()[n0:]
        self.assertEqual(len(got), 2)
        self.assertEqual(list(got[0]), ['rt', 't', 'k', 'page', 'el', 'x', 'y', 'o'])
        self.assertEqual(got[0]['el'], {'tag': 'button', 'id': '', 'role': '', 'name': '저장', 'sel': 'main > button.save'})
        self.assertEqual((got[0]['x'], got[0]['y'], got[0]['o'], got[0]['t']), (0.5, 0.25, 'localhost:15123', T0 + 1))
        self.assertRegex(got[0]['rt'], r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$')
        self.assertEqual(list(got[1]), ['rt', 't', 'k', 'page', 'o'])

    def test_origin_checked(self):
        for h in ({'Origin': S.OTHER}, {}, {'Origin': 'null'}):
            st, _, _ = S.req(P, 'POST', '/activity', {'events': [click()]}, h)
            self.assertEqual(st, 403, h)

    def test_project_checked(self):
        st, j = self.post({'project': 'other', 'events': [click()]})
        self.assertEqual((st, j), (409, {'ok': False, 'reason': 'project'}))
        self.assertEqual(self.post({'events': [click()]})[0], 200)   # project 를 안 실은 막대(data-project 없음)는 받는다

    def test_limits(self):
        st, j = self.post(b'{"events": [' + b' ' * (256 * 1024) + b']}')
        self.assertEqual((st, j), (413, {'ok': False, 'reason': 'too-large'}))
        st, j = self.post({'events': [ev('key', n=1)] * 1001})
        self.assertEqual((st, j), (413, {'ok': False, 'reason': 'too-many'}))
        self.assertEqual(self.post({'events': [ev('key')] * 1000})[1]['saved'], 1000)
        self.assertEqual(self.post(b'{bad')[1], {'ok': False, 'reason': 'json'})
        self.assertEqual(self.post({'events': 'x'})[1], {'ok': False, 'reason': 'shape'})
        self.assertEqual(self.post(['x'])[1], {'ok': False, 'reason': 'shape'})

    def test_sanitize(self):
        n0 = len(self.lines())
        evs = [
            # 쿼리 값 · 해시는 버리고 키 이름만. 입력값 칸(value · text · html)은 받지 않는다
            ev('click', page='/admin/user/123456?q=비밀글&token=abc&page=2#frag', el={'tag': 'INPUT', 'name': '이메일 a@b.co 전화 12345678', 'sel': 'input#q',
                                                                              'value': '쓴 글', 'text': '쓴 글'}, value='쓴 글', x=1.2, y=0.1236),
            ev('nope'), 'str', {'k': 'click'}, ev('key', n=0), ev('scroll', n=7), ev('click', el={'name': 'x' * 99, 'sel': 's' * 999, 'tag': 'a"><b'}, x=0, y=1),
            ev('click', el={'name': 'a\x00b\nc\ud800'}),
        ]
        st, j = self.post({'events': evs})
        self.assertEqual((st, j), (200, {'ok': True, 'saved': 5, 'bad': 3, 'dropped': 0}))
        got = self.lines()[n0:]
        raw = json.dumps(got, ensure_ascii=False)
        self.assertNotIn('쓴 글', raw)
        self.assertNotIn('비밀글', raw)
        self.assertNotIn('abc', raw.replace('"abc', ''))
        self.assertNotIn('frag', raw)
        self.assertNotIn('a@b.co', raw)
        self.assertNotIn('12345678', raw)
        self.assertEqual(got[0]['page'], '/admin/user/***?q&token&page')
        self.assertEqual(got[0]['el'], {'tag': 'input', 'id': '', 'role': '', 'name': '이메일 ***@*** 전화 ***', 'sel': 'input#q'})
        self.assertNotIn('x', got[0])   # x 가 0~1 밖이면 x · y 둘 다 뺀다
        self.assertEqual(got[1]['n'], 1)
        self.assertEqual(got[2]['n'], 7)
        self.assertEqual((len(got[3]['el']['name']), len(got[3]['el']['sel']), got[3]['el']['tag'], got[3]['x'], got[3]['y']), (40, 200, 'ab', 0, 1))
        self.assertEqual(got[4]['el']['name'], 'abc\ufffd')   # 홀로 선 서로게이트는 본문을 읽을 때 U+FFFD (F213 — /ask 들과 같은 규칙)

    def test_bar_dropped_line(self):
        n0 = len(self.lines())
        st, j = self.post({'events': [ev('key')], 'dropped': 12})
        self.assertEqual(j['saved'], 1)
        tail = self.lines()[n0:]
        self.assertEqual([x['k'] for x in tail], ['key', 'dropped'])
        self.assertEqual(list(tail[1]), ['rt', 'k', 'n', 'o'])
        self.assertEqual(tail[1]['n'], 12)

    def test_day_full_counts_dropped(self):
        day = today()
        f = self.d / 'activity' / f'{day}.jsonl'
        self.post({'events': [ev('key')]})
        keep = f.read_bytes()
        try:
            with open(f, 'r+b') as h:
                h.truncate(20 * 1024 * 1024)   # 성긴 파일 — 하루 20MB 를 채운 꼴
            st, j = self.post({'events': [click(), click()]})
            self.assertEqual((st, j), (200, {'ok': True, 'saved': 0, 'bad': 0, 'dropped': 2}))
            self.assertEqual(f.stat().st_size, 20 * 1024 * 1024)
            st, j = self.post({'events': [click()]})
            self.assertEqual(j['dropped'], 1)
            self.assertEqual(json.loads((self.d / 'activity' / 'dropped.json').read_text(encoding='utf-8'))[day], {'full': 3, 'bar': 0})
        finally:
            f.write_bytes(keep)
            (self.d / 'activity' / 'dropped.json').unlink(missing_ok=True)

    # ── GET /activity · /activity/data
    def test_page_local_only(self):
        st, h, raw = S.req(P, 'GET', '/activity', headers={'Host': f'127.0.0.1:{P}'})
        self.assertEqual(st, 200)
        self.assertIn('text/html', h['content-type'])
        self.assertIn("default-src 'self'", h['content-security-policy'])
        page = raw.decode('utf-8')
        for sid in ('id="act-top"', 'id="act-time"', 'id="act-list"'):
            self.assertIn(sid, page)
        for host in ('evil.example', f'evil.example:{P}'):
            self.assertEqual(S.req(P, 'GET', '/activity', headers={'Host': host})[0], 403)
            self.assertEqual(S.req(P, 'GET', '/activity/data', headers={'Host': host})[0], 403)
        # 다른 화면에서 연 링크(탐색) — 페이지는 열리고, 자료는 같은 출처만
        nav = {'Host': f'127.0.0.1:{P}', 'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'}
        self.assertEqual(S.req(P, 'GET', '/activity', headers=nav)[0], 200)
        self.assertEqual(S.req(P, 'GET', '/activity', headers=dict(nav, **{'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Dest': 'empty'}))[0], 403)
        self.assertEqual(S.req(P, 'GET', '/activity/data', headers=dict(nav, **{'Sec-Fetch-Site': 'cross-site'}))[0], 403)

    def test_data_aggregates(self):
        base = self.data()
        b0 = base['totals']['click']
        evs = [click('저장', 'main > button.save', page='/agg')] * 3 + [click('취소', 'main > button.cancel', page='/agg'), ev('key', n=5, page='/agg'), ev('scroll', page='/agg')]
        self.assertEqual(self.post({'events': evs})[1]['saved'], 6)
        d = self.data('?path=%2Fagg')
        self.assertEqual(d['path'], '/agg')
        self.assertEqual(d['day'], today())
        self.assertIn(today(), d['days'])
        self.assertIs(d['activity'], True)
        self.assertEqual([(x['name'], x['n']) for x in d['top']], [('저장', 3), ('취소', 1)])
        self.assertEqual(list(d['top'][0]), ['name', 'sel', 'tag', 'role', 'id', 'page', 'n', 'last'])
        self.assertEqual(d['totals'], {'events': 6, 'click': 4, 'key': 5, 'scroll': 1, 'route': 0, 'visible': 0, 'hidden': 0})
        self.assertEqual(len(d['buckets']), 144)
        self.assertEqual(d['buckets'][0]['at'], '00:00')
        self.assertEqual(d['buckets'][143]['at'], '23:50')
        self.assertEqual(sum(b['click'] for b in d['buckets']), 4)
        self.assertEqual(sum(b['key'] for b in d['buckets']), 5)
        self.assertGreaterEqual(sum(b['minutes'] for b in d['buckets']), 1)
        self.assertEqual(d['total'], 6)
        self.assertEqual(d['items'][0]['k'], 'scroll')   # 최신부터
        self.assertEqual(self.data()['totals']['click'], b0 + 4)
        self.assertIn({'page': '/agg', 'n': 6}, self.data()['paths'])

    def test_data_pages(self):
        evs = [ev('route', page='/many', t=T0 + i) for i in range(250)]
        self.post({'events': evs})
        d1 = self.data('?path=%2Fmany')
        self.assertEqual((d1['total'], d1['page'], d1['page_count'], d1['size'], len(d1['items'])), (250, 1, 3, 100, 100))
        self.assertEqual(d1['items'][0]['t'], T0 + 249)
        d3 = self.data('?path=%2Fmany&page=3')
        self.assertEqual((d3['page'], len(d3['items']), d3['items'][-1]['t']), (3, 50, T0))
        self.assertEqual(self.data('?path=%2Fmany&page=99')['page'], 3)
        self.assertEqual(self.data('?path=%2Fmany&page=x')['page'], 1)

    def test_data_other_day(self):
        (self.d / 'activity').mkdir(exist_ok=True)
        (self.d / 'activity' / '2020-01-02.jsonl').write_text(
            json.dumps({'rt': '2020-01-02 09:15:00', 't': T0, 'k': 'click', 'page': '/old', 'el': {'tag': 'a', 'id': '', 'role': '', 'name': '옛', 'sel': 'a'}, 'o': 'x'}, ensure_ascii=False)
            + '\n{broken\n', encoding='utf-8')
        d = self.data('?day=2020-01-02')
        self.assertEqual((d['day'], d['total'], d['top'][0]['name']), ('2020-01-02', 1, '옛'))
        self.assertEqual(d['buckets'][9 * 6 + 1]['click'], 1)   # t 가 다른 날이면 받은 시각 09:15 칸
        self.assertEqual(self.data('?day=../../etc')['day'], today())


    # ── review1 (r48) — 고친 칸
    def full(self, size):
        """오늘 파일을 size 바이트(성긴 파일)로 — 되돌릴 바이트를 돌려준다"""
        f = self.d / 'activity' / f'{today()}.jsonl'
        self.post({'events': [ev('key', page='/full-prep')]})
        keep = f.read_bytes()
        with open(f, 'r+b') as h:
            h.truncate(size)
        return f, keep

    def test_r3_same_bid_saved_once(self):
        """R3 — 수신기는 저장했는데 응답만 끊겨 막대가 같은 묶음(같은 bid)을 다시 보내면 한 번만 남는다"""
        body = {'bid': 'b48r3aaaa0001', 'events': [click('R3', page='/r3')]}
        self.assertEqual(self.post(body), (200, {'ok': True, 'saved': 1, 'bad': 0, 'dropped': 0}))
        self.assertEqual(self.post(body), (200, {'ok': True, 'saved': 0, 'bad': 0, 'dropped': 0, 'dup': True}))
        self.assertEqual(len([x for x in self.lines() if x.get('page') == '/r3']), 1)
        # bid 꼴이 아니면(짧음 · 다른 글자) 거르지 않는다 — 저장은 된다
        for bad in ('short', 'b48 r3 bad id', 7):
            self.assertEqual(self.post({'bid': bad, 'events': [click('R3x', page='/r3x')]})[1]['saved'], 1)
        # 거절된 묶음(409)의 bid 는 기억하지 않는다 — 고쳐 보내면 받는다
        self.assertEqual(self.post({'bid': 'b48r3bbbb0002', 'project': 'other', 'events': [click(page='/r3y')]})[0], 409)
        self.assertEqual(self.post({'bid': 'b48r3bbbb0002', 'events': [click(page='/r3y')]})[1]['saved'], 1)

    def test_r7_day_limit_counts_new_bytes(self):
        """R7 — 하루 20MB 바로 밑에서 더 붙여 20MB 를 넘기지 않는다(들어가는 앞부분만 쓰고 나머지는 버린 수로)"""
        cap = 20 * 1024 * 1024
        f, keep = self.full(cap - 1)
        try:
            st, j = self.post({'events': [click()]})
            self.assertEqual((st, j), (200, {'ok': True, 'saved': 0, 'bad': 0, 'dropped': 1}))
            self.assertEqual(f.stat().st_size, cap - 1)
            with open(f, 'r+b') as h:
                h.truncate(cap - 700)
            st, j = self.post({'events': [click('R7', page='/r7')] * 5})
            self.assertEqual(f.stat().st_size <= cap, True, f.stat().st_size)
            self.assertGreaterEqual(j['saved'], 1)
            self.assertEqual(j['saved'] + j['dropped'], 5)
        finally:
            f.write_bytes(keep)
            (self.d / 'activity' / 'dropped.json').unlink(missing_ok=True)

    def test_r9_full_day_keeps_bar_dropped(self):
        """R9 — 하루가 찬 뒤 막대가 보낸 넘침 수(dropped)도 사라지지 않는다 → /activity/data dropped.bar"""
        f, keep = self.full(20 * 1024 * 1024)
        try:
            b0 = self.data()['dropped']['bar']
            self.assertEqual(self.post({'events': [], 'dropped': 4}), (200, {'ok': True, 'saved': 0, 'bad': 0, 'dropped': 0}))
            self.assertEqual(self.post({'events': [click()], 'dropped': 3})[1]['dropped'], 1)
            d = self.data()
            self.assertEqual(d['dropped']['bar'], b0 + 7)
            self.assertEqual(d['dropped']['full'], 1)
        finally:
            f.write_bytes(keep)
            (self.d / 'activity' / 'dropped.json').unlink(missing_ok=True)

    def test_r11_path_filter_keeps_bar_dropped(self):
        """R11 — 페이지로 걸러도 막대 넘침 수는 그날 전체 그대로"""
        self.post({'events': [ev('key', page='/r11')], 'dropped': 5})
        self.assertEqual(self.data('?path=%2Fr11')['dropped']['bar'], self.data()['dropped']['bar'])
        self.assertGreaterEqual(self.data('?path=%2Fr11')['dropped']['bar'], 5)

    def test_r12_query_keys_once(self):
        """R12 — 쿼리 키가 겹치면 한 번만(막대 actPage 와 같다)"""
        n0 = len(self.lines())
        self.post({'events': [click(page='/r12?q=1&q=2&a=&q&b')]})
        self.assertEqual(self.lines()[n0]['page'], '/r12?q&a&b')

    def test_r10_long_text_fast(self):
        """R10 (gemini, 재 봄) — 이메일 꼴 정규식이 「a…a@」 에서 제곱으로 느리다. 글 칸은 가리기 전에 자른다 — 250KB 한 칸도 1초 안"""
        import time
        n0 = len(self.lines())
        t0 = time.monotonic()
        st, j = self.post({'events': [click('a' * 240000 + '@ kim@ex.co', page='/r10', id='b' * 3000 + '@')]})
        self.assertEqual(st, 200)
        self.assertLess(time.monotonic() - t0, 1.0)
        got = self.lines()[n0]
        self.assertEqual((len(got['el']['name']), len(got['el']['id'])), (40, 60))

    def test_r8_more_anchored(self):
        """R8 — 「더 보기」 사이에 새 사건이 와도 같은 줄이 두 번 안 나온다 — 첫 쪽의 total 을 n 으로 실어 보낸다"""
        self.post({'events': [ev('route', page='/r8', t=T0 + i) for i in range(150)]})
        d1 = self.data('?path=%2Fr8')
        self.assertEqual((d1['total'], d1['items'][-1]['t']), (150, T0 + 50))
        self.post({'events': [ev('route', page='/r8', t=T0 + 1000 + i) for i in range(10)]})
        d2 = self.data('?path=%2Fr8&page=2&n=150')
        self.assertEqual((d2['total'], d2['page'], d2['page_count'], len(d2['items'])), (150, 2, 2, 50))
        self.assertEqual((d2['items'][0]['t'], d2['items'][-1]['t']), (T0 + 49, T0))
        self.assertEqual(self.data('?path=%2Fr8')['total'], 160)
        self.assertEqual(self.data('?path=%2Fr8&n=999999')['total'], 160)   # 있는 것보다 크면 있는 만큼
        self.assertEqual(self.data('?path=%2Fr8&n=x')['total'], 160)


class ActivityOff(unittest.TestCase):

    def test_off(self):
        t = S.TempDir()
        try:
            d = t.path / 'asks'
            S.seed(d)
            port = S.pick()
            p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--activity', 'off'), port)
            try:
                self.assertIs(json.loads(S.req(port, 'GET', '/ping')[2]).get('activity'), False)
                st, _, raw = S.req(port, 'POST', '/activity', {'events': [click()]}, H)
                self.assertEqual((st, json.loads(raw)), (404, {'ok': False, 'reason': 'off'}))
                self.assertFalse((d / 'activity').exists())
                st, _, raw = S.req(port, 'GET', '/activity/data', headers={'Host': f'127.0.0.1:{port}'})
                self.assertEqual(st, 200)
                self.assertIs(json.loads(raw)['activity'], False)
            finally:
                S.stop(p)
            # 환경 변수 · kokbar.toml 로도 끈다
            port = S.pick()
            p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous'), port, env={'KOKBAR_ACTIVITY': 'off'})
            try:
                self.assertIs(json.loads(S.req(port, 'GET', '/ping')[2]).get('activity'), False)
            finally:
                S.stop(p)
            w = t.path / 'w'
            w.mkdir()
            (w / 'kokbar.toml').write_text('[serve]\nactivity = false\n', encoding='utf-8')
            port = S.pick()
            p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous'), port, cwd=str(w))
            try:
                self.assertIs(json.loads(S.req(port, 'GET', '/ping')[2]).get('activity'), False)
            finally:
                S.stop(p)
        finally:
            t.cleanup()


if __name__ == '__main__':
    unittest.main()
