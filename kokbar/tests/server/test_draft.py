"""임시 저장 사진 — POST /draft {w, images} → <문의 폴더>/drafts/<사이트>-<칸>/ · GET /draft?w= 로 되읽기 · 빈 목록이면 지움."""
import base64
import json
import unittest

import support as S

PNG = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\nfake').decode()
JPG = 'data:image/jpeg;base64,' + base64.b64encode(b'\xff\xd8\xffjpeg').decode()


class Draft(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d)
        cls.port = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(cls.port, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), cls.port)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, body, origin=S.ORIGIN):
        st, _, raw = S.req(self.port, 'POST', '/draft', body, {'Origin': origin})
        return st, S.jbody(raw)

    def get(self, w, origin=S.ORIGIN):
        st, _, raw = S.req(self.port, 'GET', '/draft?w=' + w, headers={'Origin': origin})
        return st, S.jbody(raw)

    def test_save_load_clear(self):
        self.assertEqual(self.post({'w': 'ask', 'images': [JPG, PNG]})[0], 200)
        folder = self.d / 'drafts' / 'localhost_15123-ask'
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['1.jpg', '2.png'])
        st, r = self.get('ask')
        self.assertEqual((st, r['images']), (200, [JPG, PNG]))
        self.post({'w': 'chat', 'images': []})
        self.assertEqual(self.get('chat')[1]['images'], [])          # 칸마다 따로
        self.assertEqual(self.post({'w': 'ask', 'images': [PNG]})[0], 200)   # 바꾸면 통째로 바뀐다
        self.assertEqual(self.get('ask')[1]['images'], [PNG])
        self.assertEqual(self.post({'w': 'ask', 'images': []})[0], 200)
        self.assertFalse(folder.exists())
        self.assertEqual(self.get('ask')[1]['images'], [])

    def test_followup_box(self):
        # 이어서 묻기 칸마다 따로 — w = fu-<문의 id>
        self.assertEqual(self.post({'w': 'fu-1a2b3', 'images': [PNG]})[0], 200)
        self.assertEqual(len(self.get('fu-1a2b3')[1]['images']), 1)
        self.assertEqual(self.get('ask')[1]['images'], [])
        self.assertEqual(self.post({'w': 'fu-1a2b3', 'images': []})[0], 200)
        self.assertEqual(self.get('fu-1a2b3')[1]['images'], [])
        for bad in ('fu-', 'fu-../x', 'fu-a/b', 'fu-XYZ', 'fu-' + 'a' * 65):
            self.assertEqual(self.post({'w': bad, 'images': [PNG]})[0], 400, bad)
            self.assertEqual(self.get(bad)[0], 400, bad)

    def test_stale_save_dropped(self):
        # seq (1.0.20) — 늦게 도착한 옛 저장(낮은 seq)은 버린다. 지우기가 먼저 와도 사진이 되살아나지 않는다
        self.assertEqual(self.post({'w': 'fu-5e9', 'images': [], 'seq': 2000})[0], 200)
        st, r = self.post({'w': 'fu-5e9', 'images': [PNG], 'seq': 1000})
        self.assertEqual((st, r.get('stale')), (200, True))
        self.assertEqual(self.get('fu-5e9')[1]['images'], [])
        self.assertEqual(self.post({'w': 'fu-5e9', 'images': [PNG], 'seq': 3000})[0], 200)   # 더 새 저장은 받는다
        self.assertEqual(len(self.get('fu-5e9')[1]['images']), 1)
        self.post({'w': 'fu-5e9', 'images': [], 'seq': 4000})

    def post_ask(self, text, **extra):
        st, _, _ = S.req(self.port, 'POST', '/ask', dict({'text': text, 'url': S.ORIGIN + '/x'}, **extra), {'Origin': S.ORIGIN})
        return st

    def test_ask_clears_its_draft(self):
        # 문의를 받으면 그 자리의 사진 초안을 수신기가 지운다 (1.0.20) — 막대의 지우기가 새로고침으로 안 나가도
        self.assertEqual(self.post({'w': 'chat', 'images': [PNG], 'seq': 10})[0], 200)
        self.assertEqual(self.post({'w': 'fu-abc12', 'images': [PNG], 'seq': 10})[0], 200)
        self.assertEqual(self.post_ask('화면: 시험\n요청: 채팅 문의', draft='chat', draft_seq=20), 200)
        self.assertEqual(self.get('chat')[1]['images'], [])
        self.assertEqual(self.post({'w': 'chat', 'images': [PNG], 'seq': 15})[0], 200)   # 보내기 전에 시작한 늦은 저장
        self.assertEqual(self.get('chat')[1]['images'], [])
        self.assertEqual(len(self.get('fu-abc12')[1]['images']), 1)                      # 다른 칸은 그대로
        self.assertEqual(self.post_ask('화면: 시험\n요청: [이어서 abc12] 이것도', draft_seq=30), 200)        # 이어 묻기 → fu-<id>
        self.assertEqual(self.get('fu-abc12')[1]['images'], [])
        self.assertEqual(self.post_ask('화면: 시험\n요청: 엉뚱한 칸', draft='../x', draft_seq=40), 200)   # 이상한 칸 이름은 무시
        # draft_seq 가 없으면(옛 막대 · 쌓아 두었다 나중에 보낸 문의) 지금 칸에 새로 붙인 사진일 수 있어 그대로 둔다
        self.assertEqual(self.post({'w': 'chat', 'images': [PNG], 'seq': 50})[0], 200)
        self.assertEqual(self.post_ask('화면: 시험\n요청: 쌓였던 문의', draft='chat'), 200)
        self.assertEqual(len(self.get('chat')[1]['images']), 1)
        self.post({'w': 'chat', 'images': [], 'seq': 60})

    def test_ask_keeps_newer_draft(self):
        # 보낸 뒤에 그 칸에 새로 붙인 사진(seq 가 보낸 draft_seq 보다 큼)이 문의보다 먼저 도착하면 지우지 않는다 (1.0.37)
        self.assertEqual(self.post({'w': 'chat', 'images': [PNG], 'seq': 200})[0], 200)
        self.assertEqual(self.post_ask('화면: 시험\n요청: 늦게 온 문의', draft='chat', draft_seq=150), 200)
        self.assertEqual(len(self.get('chat')[1]['images']), 1)
        # 그 새 사진의 seq 도 그대로 — 그보다 옛 저장은 여전히 버린다
        st, r = self.post({'w': 'chat', 'images': [], 'seq': 180})
        self.assertEqual((st, r.get('stale')), (200, True))
        self.assertEqual(len(self.get('chat')[1]['images']), 1)
        # 같은 seq 면 그 사진이 보낸 문의의 것이라 지운다
        self.assertEqual(self.post_ask('화면: 시험\n요청: 같은 seq', draft='chat', draft_seq=200), 200)
        self.assertEqual(self.get('chat')[1]['images'], [])

    def test_refused(self):
        self.assertEqual(self.post({'w': 'ask', 'images': [PNG]}, origin=S.OTHER)[0], 403)
        self.assertEqual(self.get('ask', origin=S.OTHER)[0], 403)
        self.assertEqual(self.post({'w': '../x', 'images': [PNG]})[0], 400)
        self.assertEqual(self.post({'w': 'ask', 'images': ['javascript:1']})[0], 400)
        self.assertEqual(self.post({'w': 'ask', 'images': [PNG] * 21})[0], 400)
        self.assertFalse((self.d / 'drafts' / 'localhost_15123-..').exists())

    def test_not_in_history(self):
        self.post({'w': 'chat', 'images': [PNG]})
        st, _, raw = S.req(self.port, 'GET', '/history?limit=500', headers={'Origin': S.ORIGIN})
        self.assertNotIn('drafts', raw.decode())


if __name__ == '__main__':
    unittest.main()
