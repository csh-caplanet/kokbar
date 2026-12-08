"""이어 묻기 사슬 (1.0.21) — GET /context?id= 가 앞선 문의(처음 → 바로 앞)와 각 문의의 세션 답을 돌려준다.

기록 판은 최근 30건 · 종류 거르기만 받아 와서 부모가 목록 밖일 수 있다. 펼칠 때 이것으로 「앞선 대화」 를 그린다.
"""
import json
import unittest

import support as S

ASKS = """
- [x] 2026-11-17 09:00 · aaaaaaaa0001
    화면: 생산
    종류: 질문
    요청: 탭 모양 2개 비교해줘
    결과: 1 · 2 평점

- [x] 2026-11-17 09:05 · aaaaaaaa0002
    화면: 생산
    종류: 질문
    요청: [이어서 aaaaaaaa0001] 하나 더 만들어줘

- [ ] 2026-11-17 09:12 · aaaaaaaa0003
    화면: 생산
    종류: 질문
    요청: [이어서 aaaaaaaa0002] 이것까지 해서 3개

- [ ] 2026-11-17 09:20 · aaaaaaaa0009
    요청: [이어서 aaaaaaaa0009] 제 자신 — 순환
"""
NOTES = [
    {'id': 'n1', 'ts': '2026-11-17 09:06:00', 'kind': '진행', 'ask': 'aaaaaaaa0002', 'text': '만드는 중'},
    {'id': 'n2', 'ts': '2026-11-17 09:08:00', 'kind': '완료', 'ask': 'aaaaaaaa0002', 'text': '3안 넣음'},
]


class Context(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d, ASKS, NOTES)
        cls.port = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(cls.port, cls.d, '--allow-origin', S.ORIGIN), cls.port)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def get(self, q, origin=S.ORIGIN):
        st, _, raw = S.req(self.port, 'GET', '/context?' + q, headers={'Origin': origin})
        return st, (json.loads(raw) if st == 200 else None)

    def test_chain_oldest_first_with_answers(self):
        st, d = self.get('id=aaaaaaaa0003')
        self.assertEqual(st, 200)
        self.assertEqual([x['id'] for x in d['chain']], ['aaaaaaaa0001', 'aaaaaaaa0002'])
        first, second = d['chain']
        self.assertIn('탭 모양 2개', first['request'])
        self.assertEqual(first['answer'], {'kind': '완료', 'text': '1 · 2 평점', 'ts': ''})   # 답 줄이 없으면 결과
        self.assertEqual((second['answer']['kind'], second['answer']['text']), ('완료', '3안 넣음'))   # 마지막 세션 답
        self.assertEqual(second['notes'], 2)

    def test_not_follow_up_is_empty(self):
        self.assertEqual(self.get('id=aaaaaaaa0001')[1]['chain'], [])

    def test_cycle_and_unknown(self):
        self.assertEqual(self.get('id=aaaaaaaa0009')[1]['chain'], [])
        self.assertEqual(self.get('id=ffffffffffff')[0], 404)
        self.assertEqual(self.get('id=')[0], 400)

    def test_origin_checked(self):
        self.assertEqual(self.get('id=aaaaaaaa0003', S.OTHER)[0], 403)


if __name__ == '__main__':
    unittest.main()
