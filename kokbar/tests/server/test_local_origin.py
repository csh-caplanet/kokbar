"""--allow-origin local — 이 컴퓨터 화면(localhost · 127.0.0.1 · [::1] · *.localhost · *.test)이면 포트와 상관없이 받는다."""
import json
import unittest

import support as S


class LocalOrigin(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d)
        cls.port = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(cls.port, cls.d, '--mode', 'continuous', '--allow-origin', 'local'), cls.port)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def history(self, origin):
        return S.req(self.port, 'GET', '/history?limit=1', headers={'Origin': origin})

    def test_any_local_port(self):
        for o in ('http://localhost:3000', 'http://127.0.0.1:5173', 'http://localhost:15123', 'https://app.test',
                  'http://shop.localhost:8080', 'http://[::1]:4000'):
            st, h, _ = self.history(o)
            self.assertEqual(st, 200, o)
            self.assertEqual(h.get('access-control-allow-origin'), o)

    def test_not_local_refused(self):
        for o in ('http://evil.example', 'http://localhost.evil.com:3000', 'http://127.0.0.1.nip.io', 'null', ''):
            self.assertEqual(self.history(o)[0], 403, o)

    def test_post_ask(self):
        body = json.dumps({'text': '요청: 아무 포트', 'url': 'http://localhost:4321/x', 'images': []}).encode()
        st, _, raw = S.req(self.port, 'POST', '/ask', body, {'Origin': 'http://localhost:4321'})
        self.assertEqual(st, 200, raw)


if __name__ == '__main__':
    unittest.main()
