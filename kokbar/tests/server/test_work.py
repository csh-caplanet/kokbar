"""업무 (1.0.38) — 화면에 안 묶인 문의. csh 2026-11-25 「인스타로 들어와 추적되게(백엔드에서 돎) 같은 건 어디 짚기도 애매하다」.

- 종류에 「업무」 를 더한다 — POST /ask 의 kind:'업무' 는 「종류: 업무」 줄로 남고, /history 의 kind 가 업무 · kind_guess 없음
- /history?kind=업무 는 업무만, kinds 에 업무 칸(total · open)
- 옛 종류(요청 · 답변 · 질문 · 기타)는 그대로 · 모르는 종류는 전처럼 글로 추정
"""
import json
import pathlib
import unittest

import support as S
from kokbar_server import records as R

ASKS = """
- [ ] 2026-11-25 09:00 · eeeeeeee0001
    화면: 생산
    주소: http://localhost:15123/production
    종류: 업무
    요청: 무엇: 인스타 유입 추적
    다 됐다는 기준: 주문에 유입 경로가 남는다

- [x] 2026-11-25 09:05 · eeeeeeee0002
    화면: 주문
    주소: http://localhost:15123/orders
    종류: 기타
    요청: 이거 뭐야?
    결과: 설명함

- [ ] 2026-11-25 09:06 · eeeeeeee0003
    화면: 주문
    주소: http://localhost:15123/orders
    종류: 질문
    요청: 숫자 어디서 와?

- [ ] 2026-11-25 08:00 · eeeeeeee0004
    [로컬 화면 문의]
    업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다
    화면: 생산
    주소: http://localhost:15123/production
    종류: 요청
    요청: 무엇: 옛 수신기가 받은 업무

- [ ] 2026-11-25 08:01 · eeeeeeee0005
    [로컬 화면 문의]
    화면: 주문
    주소: http://localhost:15123/orders
    업무: 영업
    종류: 요청
    요청: 이 줄 고쳐 줘

- [ ] 2026-11-25 08:02 · eeeeeeee0006
    [로컬 화면 문의]
    업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다
    화면: 생산
    종류: 업무
    요청: 무엇: 취소한 업무

- [ ] 2026-11-25 08:03 · eeeeeeee0007
    화면: 생산
    종류: 요청
    요청: [취소 eeeeeeee0006] 문의 취소

- [x] 2026-11-25 08:04 · eeeeeeee0008
    [로컬 화면 문의]
    업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다
    화면: 생산
    종류: 업무
    요청: 무엇: 끝난 업무
    결과: 다 함

- [ ] 2026-11-25 08:05 · eeeeeeee0009
    [로컬 화면 문의]
    업무: 화면에 안 묶인 일 (손으로 쓴 다른 글)
    화면: 주문
    종류: 요청
    요청: 머리 글이 정해진 글이 아니면 업무 아님
"""


class WorkKind(unittest.TestCase):
    def test_kinds_has_work(self):
        self.assertIn('업무', R.KINDS)
        for k in ('요청', '답변', '질문', '기타'):
            self.assertIn(k, R.KINDS)   # 옛 종류는 그대로

    def test_parse_keeps_work_line(self):
        tmp = S.TempDir()
        try:
            S.seed(tmp.path, ASKS, [])
            it = {x['id']: x for x in R.read_history(str(tmp.path))['items']}
            self.assertEqual(it['eeeeeeee0001']['kind'], '업무')
            self.assertFalse(it['eeeeeeee0001']['kind_guess'])
            self.assertEqual(it['eeeeeeee0002']['kind'], '기타')
            self.assertEqual(it['eeeeeeee0003']['kind'], '질문')
        finally:
            tmp.cleanup()


class WorkHead(unittest.TestCase):
    """codex 1.0.38 1차 P1-2 · claude 1차 P2 — 옛 수신기(1.0.37)는 「종류: 업무」 를 「종류: 요청」 으로 바꿔 적지만 막대가 넣은 머리 줄은 남긴다.
    머리 줄은 정해진 자리(맨 앞 [..] 줄 바로 다음) · 정해진 글(WORK_LINE) 그대로일 때만 업무 — 「업무: 영업」 같은 보통 줄은 아니다"""
    def setUp(self):
        self.tmp = S.TempDir()
        S.seed(self.tmp.path, ASKS, [])
        self.it = {x['id']: x for x in R.read_history(str(self.tmp.path))['items']}

    def tearDown(self):
        self.tmp.cleanup()

    def test_old_receiver_work_is_work(self):
        self.assertEqual(self.it['eeeeeeee0004']['kind'], '업무')
        self.assertFalse(self.it['eeeeeeee0004']['kind_guess'])

    def test_other_work_lines_are_not_work(self):
        self.assertEqual(self.it['eeeeeeee0005']['kind'], '요청')
        self.assertEqual(self.it['eeeeeeee0009']['kind'], '요청')

    def test_open_filter(self):
        d = R.read_history(str(self.tmp.path), 2, '업무', open_only=True)
        ids = [x['id'] for x in d['items']]
        self.assertIn('eeeeeeee0004', ids)   # 상한(2)과 상관없이 열린 것 전부
        self.assertIn('eeeeeeee0001', ids)
        self.assertNotIn('eeeeeeee0006', ids)   # 취소
        self.assertNotIn('eeeeeeee0008', ids)   # 끝남

    def test_open_cap_truncated(self):
        d = R.read_history(str(self.tmp.path), None, '업무', open_only=True)
        self.assertIs(d.get('open_only'), True)   # 막대가 「수신기가 open=1 을 안다」 를 알아보는 표
        self.assertIs(d.get('truncated'), False)
        keep = R.OPEN_MAX
        try:
            R.OPEN_MAX = 1
            d = R.read_history(str(self.tmp.path), None, '업무', open_only=True)
            self.assertEqual(len(d['items']), 1)
            self.assertIs(d['truncated'], True)
        finally:
            R.OPEN_MAX = keep
        self.assertEqual(R.OPEN_MAX, 2000)

    def test_ids_lookup(self):
        d = R.read_history(str(self.tmp.path), 1, None, ids=['eeeeeeee0008', 'eeeeeeee0006'])
        self.assertEqual(sorted(x['id'] for x in d['items']), ['eeeeeeee0006', 'eeeeeeee0008'])


CASES = json.loads((pathlib.Path(__file__).with_name('work_head_cases.json')).read_text(encoding='utf-8'))


class WorkHeadSpaces(unittest.TestCase):
    """퍼징 1.0.38 P3 — 업무 머리 줄의 공백 규칙. 기준은 수신기(Python strip 집합 · BOM 은 공백 아님). 막대 util.js 는 tests/web/util.test.cjs 가 같은 표로 본다"""
    def test_cases(self):
        for c in CASES:
            with self.subTest(c['name']):
                self.assertEqual(R.work_head(c['text'].split('\n')), c['work'])


class WorkReceiver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d, ASKS, [])
        cls.port = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(cls.port, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), cls.port)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, body):
        st, _, raw = S.req(self.port, 'POST', '/ask', body, headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200, raw)
        return json.loads(raw)

    def history(self, q=''):
        st, _, raw = S.req(self.port, 'GET', '/history?limit=100' + q, headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200, raw)
        return json.loads(raw)

    def test_body_kind_work_without_line(self):
        r = self.post({'text': '[로컬 화면 문의]\n화면: 생산\n주소: http://localhost:15123/production\n요청: 무엇: 백엔드 정산 배치 확인', 'url': 'http://localhost:15123/production', 'kind': '업무'})
        raw = (self.d / 'asks.md').read_text(encoding='utf-8')
        self.assertIn('종류: 업무', raw)
        it = {x['id']: x for x in self.history()['items']}[r['id']]
        self.assertEqual(it['kind'], '업무')
        self.assertFalse(it['kind_guess'])

    def test_line_work_kept_even_if_body_says_other(self):
        r = self.post({'text': '화면: 생산\n종류: 업무\n요청: 고쳐 줘', 'url': 'http://localhost:15123/production', 'kind': '요청'})
        it = {x['id']: x for x in self.history()['items']}[r['id']]
        self.assertEqual(it['kind'], '업무')   # 글 안의 「종류:」 줄이 먼저 — 전과 같은 해석

    def test_history_kind_filter_and_counts(self):
        d = self.history('&kind=' + '%EC%97%85%EB%AC%B4')   # 업무
        self.assertTrue(d['items'])
        self.assertTrue(all(x['kind'] == '업무' for x in d['items']))
        self.assertIn('업무', d['kinds'])
        self.assertEqual(set(d['kinds']['업무']), {'total', 'open'})
        self.assertGreaterEqual(d['kinds']['업무']['total'], 1)

    def test_old_kinds_unchanged(self):
        d = self.history('&kind=' + '%EA%B8%B0%ED%83%80')   # 기타
        self.assertEqual([x['id'] for x in d['items']], ['eeeeeeee0002'])
        r = self.post({'text': '화면: 주문\n요청: 이거 고쳐 줘', 'url': 'http://localhost:15123/orders', 'kind': '모름'})
        it = {x['id']: x for x in self.history()['items']}[r['id']]
        self.assertEqual(it['kind'], '요청')   # 모르는 종류는 전처럼 글로 추정

    def test_old_receiver_head_in_kind_filter(self):
        d = self.history('&kind=' + '%EC%97%85%EB%AC%B4')
        ids = [x['id'] for x in d['items']]
        self.assertIn('eeeeeeee0004', ids)
        self.assertNotIn('eeeeeeee0005', ids)
        self.assertNotIn('eeeeeeee0009', ids)

    def test_open_param(self):
        st, _, raw = S.req(self.port, 'GET', '/history?limit=1&own=1&open=1&kind=%EC%97%85%EB%AC%B4', headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200, raw)
        ids = [x['id'] for x in json.loads(raw)['items']]
        self.assertIn('eeeeeeee0004', ids)
        self.assertIn('eeeeeeee0001', ids)
        self.assertNotIn('eeeeeeee0006', ids)
        self.assertNotIn('eeeeeeee0008', ids)

    def test_open_param_marks(self):
        st, _, raw = S.req(self.port, 'GET', '/history?own=1&open=1&kind=%EC%97%85%EB%AC%B4', headers={'Origin': S.ORIGIN})
        d = json.loads(raw)
        self.assertIs(d.get('open_only'), True)
        self.assertIs(d.get('truncated'), False)
        st, _, raw = S.req(self.port, 'GET', '/history?own=1', headers={'Origin': S.ORIGIN})
        self.assertNotIn('open_only', json.loads(raw))   # 평소 응답은 그대로(골든)

    def test_ids_param(self):
        st, _, raw = S.req(self.port, 'GET', '/history?limit=1&own=1&ids=eeeeeeee0008,eeeeeeee0006,zz', headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200, raw)
        d = json.loads(raw)
        self.assertEqual(sorted(x['id'] for x in d['items']), ['eeeeeeee0006', 'eeeeeeee0008'])
        self.assertTrue({x['id']: x for x in d['items']}['eeeeeeee0008']['done'])
        by = {x['id']: x for x in d['items']}
        self.assertIs(by['eeeeeeee0006'].get('canceled'), True)   # 취소한 업무 — 막대가 열린 id 기억에서 조용히 뺀다 (claude 1.0.38 4차)
        self.assertIs(by['eeeeeeee0008'].get('canceled'), False)

    def test_head_cases_http(self):
        for c in CASES:
            if not c['http']:
                continue   # 줄 바꿈 문자가 든 것은 수신기가 저장하며 줄을 나눈다 — 메모리 판정만 본다
            with self.subTest(c['name']):
                r = self.post({'text': c['text'] + '\n요청: 공백 ' + c['name'], 'url': 'http://localhost:15123/x', 'kind': '요청'})
                it = {x['id']: x for x in self.history()['items']}[r['id']]
                self.assertEqual(it['kind'] == '업무', c['work'])

    def test_text_not_string_is_empty(self):
        for bad in (None, 123, ['a'], {'a': 1}, True):
            with self.subTest(repr(bad)):
                st, _, raw = S.req(self.port, 'POST', '/ask', {'text': bad, 'url': 'http://localhost:15123/x'}, headers={'Origin': S.ORIGIN})
                self.assertEqual(st, 400, raw)
                self.assertEqual(json.loads(raw).get('reason'), 'empty')


if __name__ == '__main__':
    unittest.main()
