"""글 칸 다듬기 (1.0.43 r48 사냥 F213 · F214) — 홀로 선 서로게이트는 U+FFFD 로, text null 은 빈 글로.

F213: 막대가 이모지(서로게이트 쌍)를 반으로 잘라 보내면 Python 수신기는 asks.md 쓰기에서 UnicodeEncodeError 500(다시 보내도 실패),
      Node 는 U+FFFD 로 저장했다. 두 판 다 본문을 읽자마자 홀로 선 서로게이트를 U+FFFD 로 바꿔 같은 바이트로 남긴다 — /ask · /forge · /done · /inbox/say.
F214: POST /done {"text": null} 이 답 글 「None」 으로 남았다 → 빈 글(= 기본 글 「화면에서 완료 처리」). /inbox/say 의 null 도 빈 글(400 shape).
KOKBAR_RUNTIME(python · node) 로 고른 판 하나. 두 판 바이트 맞대기는 test_runtime_parity.py test_12_wellformed.
"""
import json
import unittest

import support as S

P = None
LONE = 'a\ud83d b 😀 c \ude00'      # 앞 · 뒤 홀로 선 것 둘 + 온전한 쌍 하나
FIXED = 'a� b \U0001f600 c �'


def ascii_body(obj):
    return json.dumps(obj).encode()   # ascii — \ud83d 가 그대로 실린다(막대가 자른 글과 같은 꼴)


class WellFormed(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        cls.forge = cls.tmp.path / 'forge'
        S.seed(cls.d)
        cls.forge.mkdir()
        global P
        P = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(P, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'wf', '--forge-dir', str(cls.forge)), P)
        cls.me = f'http://127.0.0.1:{P}'

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, path, obj, origin=S.ORIGIN, host=None):
        h = {'Origin': origin}
        if host:
            h['Host'] = host
        st, _, raw = S.req(P, 'POST', path, ascii_body(obj), h)
        return st, S.jbody(raw)

    def notes(self, folder=None):
        f = (folder or self.d) / 'notes.jsonl'
        return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()]

    def test_ask_lone_surrogate(self):
        st, j = self.post('/ask', {'text': '요청: ' + LONE, 'url': 'http://localhost:15123/wf'})
        self.assertEqual(st, 200, j)
        md = (self.d / 'asks.md').read_text(encoding='utf-8')
        self.assertIn('요청: ' + FIXED, md)
        st2, j2 = self.post('/ask', {'text': '요청: 두 번째 ' + LONE})
        self.assertEqual(st2, 200, j2)

    def test_forge_lone_surrogate(self):
        st, j = self.post('/forge', {'text': '요청: forge ' + LONE, 'url': 'http://localhost:15123/wf'})
        self.assertEqual(st, 200, j)
        self.assertIn('요청: forge ' + FIXED, (self.forge / 'asks.md').read_text(encoding='utf-8'))

    def test_done_lone_surrogate_and_null(self):
        st, j = self.post('/done', {'ask': 'aaaaaaaaaaa3', 'text': '끝 ' + LONE})
        self.assertEqual(st, 200, j)
        self.assertEqual(self.notes()[-1]['text'], '끝 ' + FIXED)
        st, j = self.post('/done', {'ask': 'aaaaaaaaaaa1', 'text': None})
        self.assertEqual(st, 200, j)
        self.assertEqual(self.notes()[-1]['text'], '화면에서 완료 처리')   # F214 — 「None」 이 아니다

    def test_inbox_say_lone_surrogate_and_null(self):
        host = f'127.0.0.1:{P}'
        st, j = self.post('/inbox/say', {'ask': 'aaaaaaaaaaa1', 'text': '봄 ' + LONE, 'kind': '진행'}, origin=self.me, host=host)
        self.assertEqual(st, 200, j)
        self.assertEqual(self.notes()[-1]['text'], '봄 ' + FIXED)
        n = len(self.notes())
        st, j = self.post('/inbox/say', {'ask': 'aaaaaaaaaaa1', 'text': None, 'kind': '진행'}, origin=self.me, host=host)
        self.assertEqual((st, j), (400, {'ok': False, 'reason': 'shape'}))   # F214 — 빈 글
        self.assertEqual(len(self.notes()), n)


if __name__ == '__main__':
    unittest.main()
