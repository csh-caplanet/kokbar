"""이 메뉴 · 검색 (1.0.24) — 문의마다 menu(접은 경로), /history?path= 로 그 메뉴만, ?q= 로 글 · 답 · 번호 · 화면 검색.

메뉴 = 주소 경로에서 쿼리 · # · 숫자/긴 16진 상세 칸을 뺀 것(/production/67 → /production). 이어 묻기는 처음 문의의 메뉴.
그 메뉴에서 그냥 물은 것(공통 · 다른 메뉴 이야기)도 그 메뉴에 든다 — 1년 시뮬레이션 결론(2026-11-18).
"""
import json
from urllib.parse import quote
import unittest

import support as S
from kokbar_server import records as R

ASKS = """
- [x] 2026-11-17 09:00 · aaaaaaaa0001
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 질문
    요청: 체크 박스 모양 어때

- [ ] 2026-11-17 09:05 · aaaaaaaa0002
    화면: 생산 상세
    주소: http://127.0.0.1:3201/production/67?tab=log#x
    종류: 요청
    요청: 폰트가 갑자기 커졌어

- [ ] 2026-11-17 09:10 · aaaaaaaa0003
    화면: 주문
    주소: http://127.0.0.1:3201/orders
    종류: 요청
    요청: [이어서 aaaaaaaa0001] 이것도 같이

- [ ] 2026-11-17 09:20 · bbbbbbbb0004
    화면: 주문
    주소: http://127.0.0.1:3201/orders/
    종류: 요청
    요청: 날짜 잘리지 않게
"""
NOTES = [{'id': 'n1', 'ts': '2026-11-17 09:30:00', 'kind': '완료', 'ask': 'bbbbbbbb0004', 'text': '날짜 칸 넓힘 → orders.tsx'}]


class MenuKey(unittest.TestCase):
    def test_fold(self):
        f = R.menu_key
        self.assertEqual(f('http://127.0.0.1:3201/production/67?tab=log#x'), '/production')
        self.assertEqual(f('http://h/orders/'), '/orders')
        self.assertEqual(f('http://h/'), '/')
        self.assertEqual(f('http://h/ui-kit#e=toggle'), '/ui-kit')
        self.assertEqual(f('http://h/admin/user/4992/edit'), '/admin/user/edit')
        self.assertEqual(f('http://h/a/3f2b9c1d7e8a4b6c'), '/a')
        self.assertEqual(f('http://h/materials/v14'), '/materials/v14')   # 판 번호는 메뉴 이름
        self.assertEqual(f(''), '')


class Menu(unittest.TestCase):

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

    def ids(self, q):
        st, _, raw = S.req(self.port, 'GET', '/history?limit=100&' + quote(q, safe='=&/'), headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200, raw)
        d = json.loads(raw)
        return [x['id'] for x in d['items']], d

    def test_menu_field_and_follow_up_inherits(self):
        _, d = self.ids('')
        m = {x['id']: x['menu'] for x in d['items']}
        self.assertEqual(m['aaaaaaaa0002'], '/production')
        self.assertEqual(m['aaaaaaaa0003'], '/production')   # 이어 묻기 → 처음 문의 메뉴
        self.assertEqual(m['bbbbbbbb0004'], '/orders')

    def test_path_filter_includes_anything_asked_there(self):
        ids, d = self.ids('path=/production')
        self.assertEqual(ids, ['aaaaaaaa0003', 'aaaaaaaa0002', 'aaaaaaaa0001'])   # 공통(폰트) 도 그 메뉴에 든다
        self.assertEqual((d['total'], d['open']), (3, 2))
        self.assertEqual(self.ids('path=' + '/production/99')[0], ids)            # 상세 주소를 줘도 같은 메뉴

    def test_search_text_answer_id_spacing(self):
        self.assertEqual(self.ids('q=체크박스')[0], ['aaaaaaaa0001'])        # 띄어쓰기 무시
        self.assertEqual(self.ids('q=orders.tsx')[0], ['bbbbbbbb0004'])      # 세션 답 글
        self.assertEqual(self.ids('q=bbbbb')[0], ['bbbbbbbb0004'])           # 번호 앞자리
        self.assertEqual(self.ids('q=날짜 넓힘')[0], ['bbbbbbbb0004'])       # 낱말 여럿 = 모두 (글 + 답)
        self.assertEqual(self.ids('q=폰트&path=/orders')[0], [])

    def test_menus_list(self):
        _, d = self.ids('')
        self.assertEqual({k: v['total'] for k, v in d['menus'].items()}, {'/production': 3, '/orders': 1})


if __name__ == '__main__':
    unittest.main()
