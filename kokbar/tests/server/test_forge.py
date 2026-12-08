"""막대 「!」 — GET /about · POST /forge(forge 폴더 · ASK 줄 없음 · --on-forge) · POST /done(사람이 완료) · 기록에 forge 섞임."""
import json
import sys
import time
import unittest

import support as S
from kokbar_server import __version__, records

P = None


class Forge(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        t = cls.tmp.path
        cls.d, cls.forge, cls.also = t / 'asks', t / 'forge', t / 'also'
        S.seed(cls.d)
        S.seed(cls.also, S.ALSO_ASKS, [])
        cls.hooked = t / 'onforge.jsonl'
        hook = f'{sys.executable} -B -c "import sys; open({str(cls.hooked)!r}, \'a\').write(sys.stdin.read())"'
        global P
        P = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(P, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'fx',
                                     '--also', f'Atelier={cls.also}', '--forge-dir', str(cls.forge), '--on-forge', hook), P)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, path, body, origin=S.ORIGIN):
        st, _, raw = S.req(P, 'POST', path, body, headers={'Origin': origin})
        try:
            return st, json.loads(raw)
        except ValueError:
            return st, {}

    def test_about(self):
        self.assertEqual(S.req(P, 'GET', '/about', headers={'Origin': S.OTHER})[0], 403)
        st, _, raw = S.req(P, 'GET', '/about', headers={'Origin': S.ORIGIN})
        a = json.loads(raw)
        self.assertEqual((st, a['project'], a['server'], a['dir'], a['forge']), (200, 'fx', __version__, str(self.d), str(self.forge)))
        self.assertEqual([x['name'] for x in a['also']], ['Atelier'])
        self.assertIs(a['forge_handler'], True)   # --on-forge 가 있다 (1.0.37)
        self.assertIsInstance(a['forge_updates'], list)

    def test_forge_ask_goes_to_forge_only(self):
        before = len(records.read_asks(self.d))
        st, r = self.post('/forge', {'text': '요청: 막대 글자 키워줘', 'url': 'http://localhost:15123/x', 'kind': '요청'})
        self.assertEqual(st, 200)
        self.assertEqual(len(records.read_asks(self.d)), before)
        self.assertIn(r['id'], {x['id'] for x in records.read_asks(self.forge)})
        self.assertEqual(self.post('/forge', {'text': 'x'}, origin=S.OTHER)[0], 403)
        for _ in range(50):
            if self.hooked.exists() and r['id'] in self.hooked.read_text():
                break
            time.sleep(0.05)
        self.assertIn(r['id'], self.hooked.read_text())
        # 기록에는 forge 로 섞여 보인다
        st, _, raw = S.req(P, 'GET', '/history?limit=100', headers={'Origin': S.ORIGIN})
        self.assertIn(('forge', r['id']), {(x.get('src', ''), x['id']) for x in json.loads(raw)['items']})
        # 사람이 완료 — forge 문의도 닫힌다
        st, d = self.post('/done', {'ask': r['id']})
        self.assertEqual((st, d['marked']), (200, True))
        self.assertTrue(next(x for x in records.read_asks(self.forge) if x['id'] == r['id'])['done'])

    def test_done_own_and_refusals(self):
        self.assertEqual(self.post('/done', {'ask': 'aaaaaaaaaaa3'}, origin=S.OTHER)[0], 403)
        st, d = self.post('/done', {'ask': 'aaaaaaaaaaa3'})
        self.assertEqual((st, d['marked']), (200, True))
        self.assertTrue(next(x for x in records.read_asks(self.d) if x['id'] == 'aaaaaaaaaaa3')['done'])
        notes = [json.loads(l) for l in (self.d / 'notes.jsonl').read_text().splitlines() if l.strip()]
        self.assertEqual((notes[-1]['ask'], notes[-1]['kind'], notes[-1].get('by')), ('aaaaaaaaaaa3', '완료', 'bar'))
        also_id = records.read_asks(self.also)[0]['id']
        self.assertEqual(self.post('/done', {'ask': also_id}), (403, {'ok': False, 'reason': 'read-only'}))
        self.assertEqual(self.post('/done', {'ask': 'ffffffffffff'})[0], 404)
        self.assertEqual(self.post('/done', {})[0], 400)


if __name__ == '__main__':
    unittest.main()
