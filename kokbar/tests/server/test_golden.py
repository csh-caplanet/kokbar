"""골든 비교 — 옛 serve_ask.py 와 새 kokbar serve 에 같은 입력을 넣고 응답 · 표준출력 · 기록 파일이 같은지.

옛 수신기는 읽기만 한다(임시 폴더에 기록하게 python3 -B 로 띄운다). 파일이 없으면 건너뛴다.
다른 점으로 허용하는 것: /ping 의 server · activity(1.0.43) · caps · atelier · nonce(link 1) 필드(새로 더함) · send_error 의 HTML 본문(상태 코드만 본다) ·
출처(1.0.12에서 더함) — asks.md 의 「출처:」 · 「보낸 곳:」 줄, ASK 줄의 source · origin · from · parent, /history 의 sources 와 항목의 출처 칸.
업무(1.0.38에서 더한 종류) — /history 의 kinds 에 새로 생긴 「업무」 칸 하나(옛 종류 칸의 값은 그대로 비교한다).
"""
import json
import re
import unittest

import support as S
from kokbar_server import __version__

SOURCE_LINES = re.compile(r'^[ ]*(출처|보낸 곳):[^\n]*\n', re.M)
SOURCE_ASK_KEYS = ('source', 'origin', 'from', 'parent')
SOURCE_ITEM_KEYS = ('source', 'origin', 'from', 'from_label', 'parent', 'source_set', 'menu')


def drop_source(obj):
    """새 수신기만 내는 출처 칸 · 줄을 걷어 옛 판과 비교한다"""
    if isinstance(obj, str):
        return SOURCE_LINES.sub('', obj)
    if 'items' in obj:
        obj.pop('sources', None)
        obj.pop('menus', None)   # 1.0.24 이 메뉴
        obj.get('kinds', {}).pop('업무', None)   # 1.0.38 업무 — 옛 판에 없는 종류 칸만 뺀다
        for it in obj['items']:
            for k in SOURCE_ITEM_KEYS:
                it.pop(k, None)
            it['raw'] = SOURCE_LINES.sub('', it['raw'] + '\n').rstrip('\n') if it.get('raw') else it.get('raw')
        return obj
    for k in SOURCE_ASK_KEYS:
        obj.pop(k, None)
    obj['text'] = SOURCE_LINES.sub('', obj['text'] + '\n').rstrip('\n')
    return obj


FIX_IDS = {'aaaaaaaaaaa1', 'aaaaaaaaaaa2', 'aaaaaaaaaaa3', 'bbbbbbbbbbb1', 'at-20260927-1001'}


class Norm:
    """임의 id · 지금 시각 · 임시 폴더 · 사진 이름을 자리표로 바꾼다 (두 서버가 같은 순서로 받으므로 순번이 맞는다)."""

    def __init__(self, folder):
        self.folder = str(folder)
        self.ids = {}

    def text(self, s):
        s = s.replace(self.folder, '<DIR>')
        # 1.0 은 사진 이름에 문의 id 를 넣는다(같은 초 덮어쓰기 막기) — 그 칸만 빼고 비교한다
        s = re.sub(r'\d{8}-\d{6}-(?:[0-9a-f]{12}-)?(\d+)\.(png|jpg)', r'<SHOT>-\1.\2', s)
        s = re.sub(r'(?<![0-9a-f])[0-9a-f]{12}(?![0-9a-f])', lambda m: m.group(0) if m.group(0) in FIX_IDS else self.ids.setdefault(m.group(0), f'<ID{len(self.ids)}>'), s)
        s = re.sub(r'^- \[( |x)\] \d{4}-\d{2}-\d{2} \d{2}:\d{2} · <ID', r'- [\1] <NOW> · <ID', s, flags=re.M)
        return s

    def history(self, d):
        for it in d.get('items', []):
            if it['id'] not in FIX_IDS:
                it['date'] = it['time'] = it['at'] = '<NOW>'
        return json.loads(self.text(json.dumps(d, ensure_ascii=False)))


@unittest.skipUnless(S.OLD_SERVE_ASK.is_file(), '옛 serve_ask.py 가 없다')
class GoldenContinuous(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.a, cls.b, cls.c = cls.tmp.path / 'old', cls.tmp.path / 'new', cls.tmp.path / 'also'
        for d in (cls.a, cls.b):
            S.seed(d)
        S.seed(cls.c, S.ALSO_ASKS, [{'id': 'x1', 'ts': '2026-09-28 12:05:00', 'kind': '진행', 'ask': 'bbbbbbbbbbb1', 'text': '봄'}])
        common = ['--mode', 'continuous', '--allow-origin', S.ORIGIN, '--allow-origin', 'http://127.0.0.1:15123',
                  '--project', 'golden', '--also', f'Atelier={cls.c}']
        global P_OLD, P_NEW
        P_OLD = S.pick()
        cls.po, cls.ready_old = S.spawn(S.old_cmd(P_OLD, cls.a, *common), P_OLD)
        P_NEW = S.pick()
        cls.pn, cls.ready_new = S.spawn(S.new_cmd(P_NEW, cls.b, *common), P_NEW)
        cls.na, cls.nb = Norm(cls.a), Norm(cls.b)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.po)
        S.stop(cls.pn)
        cls.tmp.cleanup()

    def both(self, method, path, body=None, headers=None, raw=False):
        r1 = S.req(P_OLD, method, path, body, headers)
        r2 = S.req(P_NEW, method, path, body, headers)
        return r1, r2

    def same_status_and_cors(self, r1, r2):
        self.assertEqual(r1[0], r2[0])
        for h in ('access-control-allow-origin', 'access-control-allow-private-network', 'vary', 'access-control-allow-methods',
                  'access-control-allow-headers'):
            self.assertEqual(r1[1].get(h), r2[1].get(h), h)

    def test_01_ready_line(self):
        self.assertEqual(self.na.text(self.ready_old).replace(str(P_OLD), 'P'), self.nb.text(self.ready_new).replace(str(P_NEW), 'P'))

    def test_02_ping(self):
        for h in ({'Origin': S.ORIGIN}, {}):
            r1, r2 = self.both('GET', '/ping', headers=h)
            self.same_status_and_cors(r1, r2)
            j1, j2 = S.jbody(r1[2]), S.jbody(r2[2])
            self.assertEqual(j2.pop('server'), __version__)
            self.assertIs(j2.pop('activity'), True)   # 활동 기록 (1.0.43) — 새로 더한 칸
            self.assertEqual(j2.pop('caps'), ['ask', 'history', 'notes', 'events', 'activity', 'inbox', 'cards', 'trace'])   # 연동 (link 1) — 덧붙인 칸
            self.assertIs(j2.pop('atelier'), False)
            self.assertRegex(j2.pop('nonce'), r'^[0-9a-f]{16}$')   # 실행 파일과 같은 nonce (link 1, W8 c-6)
            self.assertEqual(j1, j2)
            self.assertEqual(list(j1), ['ok', 'tool', 'v', 'project'])

    def test_03_options(self):
        for o in (S.ORIGIN, S.OTHER):
            self.same_status_and_cors(*self.both('OPTIONS', '/ask', headers={'Origin': o}))

    def test_04_asks(self):
        H = {'Origin': S.ORIGIN}
        cases = [
            ({'text': '화면: 회원\n주소: http://localhost:15123/user\n요청: 버튼 고쳐줘', 'url': 'http://localhost:15123/user'}, H),
            ({'text': '화면: 주문\n종류: 기타\n요청: 이거 뭐야?'}, H),
            ({'text': '요청: 음', 'kind': '답변'}, H),
            ({'text': '종류: 이상함\n요청: 표가 왜 비어 있나?', 'kind': '요청'}, H),
            ({'text': '요청: 사진 봐줘', 'images': [S.PNG_1PX]}, H),
            ({'text': '   '}, H),
            ({'text': 'x', 'images': ['http://x/y.png']}, H),
            ({'text': 'x', 'images': ['data:image/png;base64,@@@']}, H),
            (['not', 'dict'], H),
            (b'{bad json', H),
            ({'text': '요청: 막혀야 한다'}, {'Origin': S.OTHER}),
            ({'text': '요청: Origin 없음'}, {}),
        ]
        for body, h in cases:
            with self.subTest(body=str(body)[:40]):
                r1, r2 = self.both('POST', '/ask', body, h)
                self.same_status_and_cors(r1, r2)
                j2 = S.jbody(r2[2])
                if r1[0] == 200:   # 1.0.37 계약 — 새 판은 처음 응답에 새 id 를 붙인다(옛 수신기에는 없다). 그 밖은 옛것과 같다
                    new_id = j2.pop('id', None)
                if r1[0] != 403:
                    self.assertEqual(S.jbody(r1[2]), j2)
                if r1[0] == 200:
                    a1 = json.loads(self.po.stdout.readline()[4:])
                    raw2 = json.loads(self.pn.stdout.readline()[4:])
                    self.assertEqual(new_id, raw2['id'])
                    a2 = drop_source(raw2)
                    self.assertEqual(json.loads(self.na.text(json.dumps(a1, ensure_ascii=False))),
                                     json.loads(self.nb.text(json.dumps(a2, ensure_ascii=False))))
                    if a1['images']:
                        type(self).shots = (a1['images'][0].rsplit('/', 1)[-1], a2['images'][0].rsplit('/', 1)[-1])
        r1, r2 = self.both('POST', '/elsewhere', {'text': 'x'}, H)
        self.assertEqual(r1[0], r2[0])

    def test_05_asks_md(self):
        t1 = (self.a / 'asks.md').read_text(encoding='utf-8')
        t2 = drop_source((self.b / 'asks.md').read_text(encoding='utf-8'))
        self.assertEqual(self.na.text(t1), self.nb.text(t2))
        self.assertEqual(sorted(self.na.text(p.name) for p in (self.a / 'asks').iterdir()),
                         sorted(self.nb.text(p.name) for p in (self.b / 'asks').iterdir()))

    def test_06_history(self):
        for q in ('/history', '/history?limit=2', '/history?kind=질문', '/history?limit=abc&kind=답변', '/history?kind=모름&limit=999'):
            with self.subTest(q=q):
                path = q.replace('질문', '%EC%A7%88%EB%AC%B8').replace('답변', '%EB%8B%B5%EB%B3%80').replace('모름', '%EB%AA%A8%EB%A6%84')
                r1, r2 = self.both('GET', path, headers={'Origin': S.ORIGIN})
                self.same_status_and_cors(r1, r2)
                self.assertEqual(self.na.history(S.jbody(r1[2])), self.nb.history(drop_source(S.jbody(r2[2]))))
        r1, r2 = self.both('GET', '/history', headers={'Origin': S.OTHER})
        self.assertEqual((r1[0], r2[0]), (403, 403))

    def test_07_notes(self):
        r1, r2 = self.both('GET', '/notes', headers={'Origin': S.ORIGIN})
        self.same_status_and_cors(r1, r2)
        self.assertEqual(S.jbody(r1[2]), S.jbody(r2[2]))
        self.assertEqual(S.jbody(r1[2])['notes'][1]['src'], 'Atelier')
        r1, r2 = self.both('GET', '/notes')
        self.assertEqual((r1[0], r2[0]), (403, 403))

    def test_08_shot(self):
        s1, s2 = getattr(self, 'shots', (None, None))
        self.assertTrue(s1, 'test_04 가 사진 문의를 못 만들었다')
        for ref, want in ((S.ORIGIN + '/user', 200), ('', 403), (S.OTHER + '/', 403)):
            r1 = S.req(P_OLD, 'GET', '/shot/' + s1, headers={'Referer': ref} if ref else {})
            r2 = S.req(P_NEW, 'GET', '/shot/' + s2, headers={'Referer': ref} if ref else {})
            self.assertEqual((r1[0], r2[0]), (want, want))
            if want == 200:
                self.assertEqual(r1[2], r2[2])
                self.assertEqual(r1[1]['content-type'], r2[1]['content-type'])
        r1, r2 = self.both('GET', '/shot/../asks.md', headers={'Referer': S.ORIGIN + '/'})
        self.assertEqual(r1[0], r2[0])
        r1, r2 = self.both('GET', '/shot/none.png', headers={'Referer': S.ORIGIN + '/'})
        self.assertEqual((r1[0], r2[0]), (404, 404))

    def test_09_unknown(self):
        r1, r2 = self.both('GET', '/nope')
        self.assertEqual((r1[0], r2[0]), (404, 404))


@unittest.skipUnless(S.OLD_SERVE_ASK.is_file(), '옛 serve_ask.py 가 없다')
class GoldenOnceAndPort(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_once_mode_exits_0_after_one(self):
        out = []
        for cmd, d in ((S.old_cmd, self.tmp.path / 'o'), (S.new_cmd, self.tmp.path / 'n')):
            port = S.pick()
            p, _ = S.spawn(cmd(port, d, '--allow-origin', S.ORIGIN), port)
            try:
                st, _, raw = S.req(port, 'POST', '/ask', {'text': '요청: 한 건'}, {'Origin': S.ORIGIN})
                line = p.stdout.readline()
                rc = p.wait(5)
                j = S.jbody(raw)
                if cmd is S.new_cmd:   # 1.0.37 — 새 판은 처음 응답에 ASK 줄과 같은 id
                    self.assertEqual(j.pop('id'), json.loads(line[4:])['id'])
                out.append((st, j, line.startswith('ASK '), rc, (d / 'asks.md').is_file()))
            finally:
                S.stop(p)
        self.assertEqual(out[0], out[1])
        self.assertEqual(out[0], (200, {'ok': True}, True, 0, True))

    def test_port_busy_exits_2(self):
        port = S.pick()
        holder, _ = S.spawn(S.new_cmd(port, self.tmp.path / 'h', '--mode', 'continuous'), port)
        try:
            codes = []
            for cmd in (S.old_cmd, S.new_cmd):
                r = S.subprocess.run(cmd(port, self.tmp.path / 'x'), capture_output=True, text=True, timeout=10)
                codes.append(r.returncode)
            self.assertEqual(codes, [2, 2])
        finally:
            S.stop(holder)


if __name__ == '__main__':
    unittest.main()
