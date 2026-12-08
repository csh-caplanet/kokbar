"""다시 보기 별표 (1.0.29) — csh 콕바 요청 2026-11-19: 「새 답은 다 보는 게 아니라 다시 꼭 봐야 하는 것만 체크하면 보는 걸로」.
claude · codex · gemini 셋 다 넣기(2순위)로 합의.

- <폴더>/stars.json = {문의 id: true | false}. false 는 「이어서」 로 물려받은 별을 끈 것
- /history 의 문의마다 star = true (없으면 칸 없음). [이어서 X] 문의는 X 의 별을 물려받는다(자기 값이 있으면 자기 값)
- POST /star {ask, on} (허용 origin) · POST /ask 의 star: true 는 그 문의에 별
"""
import json
import unittest

import support as S
from kokbar_server import records as R

ASKS = """
- [ ] 2026-11-19 09:00 · dddddddd0001
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 질문
    요청: 첫째

- [ ] 2026-11-19 09:05 · dddddddd0002
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 요청
    요청: [이어서 dddddddd0001] 둘째

- [ ] 2026-11-19 09:06 · dddddddd0003
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 요청
    요청: 셋째
"""


class Stars(unittest.TestCase):
    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'asks'
        S.seed(self.d, ASKS, [])

    def tearDown(self):
        self.tmp.cleanup()

    def items(self):
        return {x['id']: x for x in R.read_history(str(self.d))['items']}

    def test_set_and_clear(self):
        R.set_star(str(self.d), 'dddddddd0003', True)
        self.assertEqual(R.star_marks(str(self.d)), {'dddddddd0003': True})
        self.assertTrue(self.items()['dddddddd0003']['star'])
        R.set_star(str(self.d), 'dddddddd0003', False)
        self.assertNotIn('star', self.items()['dddddddd0003'])

    def test_follow_up_inherits(self):
        R.set_star(str(self.d), 'dddddddd0001', True)
        it = self.items()
        self.assertTrue(it['dddddddd0002']['star'])     # 이어서 → 물려받음
        self.assertNotIn('star', it['dddddddd0003'])
        R.set_star(str(self.d), 'dddddddd0002', False)  # 이어서 문의만 끔
        it = self.items()
        self.assertNotIn('star', it['dddddddd0002'])
        self.assertTrue(it['dddddddd0001']['star'])

    def test_bad_file_ignored(self):
        (self.d / 'stars.json').write_text('[1,2', encoding='utf-8')
        self.assertEqual(R.star_marks(str(self.d)), {})
        R.set_star(str(self.d), 'dddddddd0001', True)
        self.assertEqual(R.star_marks(str(self.d)), {'dddddddd0001': True})


class StarRoute(unittest.TestCase):
    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'asks'
        S.seed(self.d, ASKS, [])
        self.port = S.pick()
        self.p, _ = S.spawn(S.new_cmd(self.port, self.d, '--allow-origin', S.ORIGIN), self.port)

    def tearDown(self):
        S.stop(self.p)
        self.tmp.cleanup()

    def post(self, path, body, origin=S.ORIGIN):
        return S.req(self.port, 'POST', path, body=json.dumps(body).encode(),
                     headers={'Origin': origin, 'Content-Type': 'text/plain'})

    def test_star_route(self):
        st, _, _ = self.post('/star', {'ask': 'dddddddd0003', 'on': True})
        self.assertEqual(st, 200)
        st, _, raw = S.req(self.port, 'GET', '/history?limit=10', headers={'Origin': S.ORIGIN})
        items = {x['id']: x for x in json.loads(raw)['items']}
        self.assertTrue(items['dddddddd0003']['star'])
        st, _, _ = self.post('/star', {'ask': 'dddddddd0003', 'on': False})
        self.assertEqual(st, 200)
        self.assertEqual(R.star_marks(str(self.d)), {'dddddddd0003': False})

    def test_history_star_filter(self):
        R.set_star(str(self.d), 'dddddddd0001', True)   # 0002 는 이어서로 물려받음
        st, _, raw = S.req(self.port, 'GET', '/history?star=1&limit=500', headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200)
        self.assertEqual(sorted(x['id'] for x in json.loads(raw)['items']), ['dddddddd0001', 'dddddddd0002'])
        for i in range(3):   # 별 목록은 limit 과 상관없이 통째로
            R.set_star(str(self.d), 'dddddddd0003', True)
        st, _, raw = S.req(self.port, 'GET', '/history?star=1&limit=1', headers={'Origin': S.ORIGIN})
        self.assertEqual(len(json.loads(raw)['items']), 3)

    def test_star_route_checks(self):
        st, _, _ = self.post('/star', {'ask': 'nope00000000', 'on': True})
        self.assertEqual(st, 404)
        st, _, _ = self.post('/star', {'on': True})
        self.assertEqual(st, 400)
        st, _, _ = self.post('/star', {'ask': 'dddddddd0003', 'on': True}, origin='http://evil.example')
        self.assertEqual(st, 403)

    def test_ask_with_star(self):
        st, _, raw = self.post('/ask', {'text': '[로컬 화면 문의]\n화면: 생산\n요청: 별 붙여 보냄', 'url': 'http://127.0.0.1:3201/x', 'star': True})
        self.assertEqual(st, 200, raw)
        stars = R.star_marks(str(self.d))
        self.assertEqual(list(stars.values()), [True])
        new_id = next(iter(stars))
        self.assertNotIn(new_id, {'dddddddd0001', 'dddddddd0002', 'dddddddd0003'})


if __name__ == '__main__':
    unittest.main()
