"""새로 더한 것 — /v/<버전>/ · /kokbar.js · /inbox(Host · Origin 검사, --also 읽기만) · --on-ask · 설정(환경변수 · kokbar.toml)."""
import json
import os
import sys
import unittest

import support as S
from kokbar_server import __version__
from kokbar_server import releases

P = None
JS = b'window.Kokbar={version:"1.0.0"};\n'


class ReceiverExtras(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        t = cls.tmp.path
        cls.d, cls.also = t / 'asks', t / 'also'
        S.seed(cls.d)
        S.seed(cls.also, S.ALSO_ASKS, [])
        rel = t / 'releases'
        for v, body in (('1.0.0', JS), ('1.2.0', b'/* 1.2.0 */\n'), ('1.10.0', b'/* 1.10.0 */\n')):
            (rel / v).mkdir(parents=True)
            (rel / v / 'kokbar.js').write_bytes(body)
            if v == '1.10.0':
                (rel / v / 'early.js').write_bytes(b'/* early 1.10.0 */\n')
            releases.write_sums(rel / v)
        cls.onask = t / 'onask.jsonl'
        hook = f'{sys.executable} -B -c "import sys; open({str(cls.onask)!r}, \'a\').write(sys.stdin.read())"'
        global P
        P = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(P, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'extras',
                                     '--also', f'Atelier={cls.also}', '--releases', str(rel), '--version', '1.0.0',
                                     '--on-ask', hook), P)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def test_ping_server_field(self):
        st, _, raw = S.req(P, 'GET', '/ping')
        # activity (1.0.43) — 활동 기록을 받는가. 기본 켬
        # caps · atelier (link 1) — 연동 칸. Atelier 가 없으면 atelier:false
        j = json.loads(raw)
        self.assertRegex(j.pop('nonce'), r'^[0-9a-f]{16}$')   # 실행 파일과 같은 nonce (link 1)
        self.assertEqual(j, {'ok': True, 'tool': 'kokbar', 'v': 1, 'project': 'extras', 'server': __version__, 'activity': True,
                                           'caps': ['ask', 'history', 'notes', 'events', 'activity', 'inbox', 'cards', 'trace'], 'atelier': False})

    def test_history_own_skips_also_before_limit(self):
        # 화면 표시(1.0.34) — own=1 이면 --also 문의를 자르기 전에 뺀다. 섞인 남의 문의가 한도를 먹어 이 수신기 문의가 0건이 되지 않게 (codex 1.0.34)
        st, _, raw = S.req(P, 'GET', '/history?limit=500', headers={'Origin': S.ORIGIN})
        mixed = json.loads(raw)['items']
        self.assertTrue(any(x.get('src') for x in mixed), '시험 전제: --also 문의가 섞여 있어야 한다')
        st, _, raw = S.req(P, 'GET', '/history?limit=500&own=1', headers={'Origin': S.ORIGIN})
        own = json.loads(raw)['items']
        self.assertEqual(st, 200)
        self.assertFalse([x for x in own if x.get('src')], 'own=1 인데 --also 문의가 나왔다')
        self.assertEqual(len(own), len([x for x in mixed if not x.get('src')]))

    def test_versioned_js(self):
        st, h, raw = S.req(P, 'GET', '/v/1.0.0/kokbar.js')
        self.assertEqual((st, raw), (200, JS))
        self.assertTrue(h['content-type'].startswith('text/javascript'))
        self.assertIn('immutable', h['cache-control'])
        st, h2, _ = S.req(P, 'GET', '/v/1.0.0/kokbar.js', headers={'If-None-Match': h['etag']})
        self.assertEqual(st, 304)
        st, h, raw = S.req(P, 'GET', '/v/latest/kokbar.js')
        self.assertEqual((st, raw, h['x-kokbar-version'], h['cache-control']), (200, b'/* 1.10.0 */\n', '1.10.0', 'no-cache'))
        st, h, raw = S.req(P, 'GET', '/kokbar.js')
        self.assertEqual((st, raw, h['x-kokbar-version']), (200, JS, '1.0.0'))
        for bad in ('/v/9.9.9/kokbar.js', '/v/1.0.0/SHA256SUMS', '/v/../kokbar.js', '/v/1.0.0/kokbar.mjs', '/v/x/kokbar.js'):
            self.assertEqual(S.req(P, 'GET', bad)[0], 404, bad)

    def test_early_js(self):
        # 1.0.30 — 먼저 받기. 있는 판에서만 내주고 한글 charset 을 붙인다 (1.0.30 첫 시험에서 KeyError 로 빈 응답이었다)
        st, h, raw = S.req(P, 'GET', '/v/1.10.0/early.js')
        self.assertEqual((st, raw, h['content-type']), (200, b'/* early 1.10.0 */\n', 'text/javascript; charset=utf-8'))
        self.assertEqual(S.req(P, 'GET', '/v/1.0.0/early.js')[0], 404)   # 옛 판에는 없다

    def test_content_types_have_charset(self):
        # 한글이 든 JS 를 charset 없이 내주면 브라우저가 글자를 깨뜨려 문법 오류가 난다
        for path in ('/v/1.0.0/kokbar.js', '/v/latest/kokbar.js', '/kokbar.js'):
            st, h, _ = S.req(P, 'GET', path)
            self.assertEqual((st, h['content-type']), (200, 'text/javascript; charset=utf-8'), path)
        local = {'Host': f'127.0.0.1:{P}'}
        self.assertEqual(S.req(P, 'GET', '/inbox', headers=local)[1]['content-type'], 'text/html; charset=utf-8')
        self.assertEqual(S.req(P, 'GET', '/inbox/data', headers=local)[1]['content-type'], 'application/json; charset=utf-8')
        self.assertIn('<meta charset="utf-8">', S.req(P, 'GET', '/inbox', headers=local)[2].decode())

    def test_inbox_page_local_only(self):
        st, h, raw = S.req(P, 'GET', '/inbox', headers={'Host': f'127.0.0.1:{P}'})
        self.assertEqual(st, 200)
        self.assertIn('콕바 받은 문의', raw.decode())
        self.assertIn("default-src 'self'", h['content-security-policy'])
        self.assertEqual(S.req(P, 'GET', '/inbox', headers={'Host': f'localhost:{P}'})[0], 200)
        self.assertEqual(S.req(P, 'GET', '/inbox', headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(S.req(P, 'GET', '/inbox/data', headers={'Host': f'127.0.0.1:{P}', 'Sec-Fetch-Site': 'cross-site'})[0], 403)
        st, _, raw = S.req(P, 'GET', '/inbox/data', headers={'Host': f'127.0.0.1:{P}'})
        d = json.loads(raw)
        ro = {x['id']: x['readonly'] for x in d['items']}
        self.assertEqual((ro['bbbbbbbbbbb1'], ro['aaaaaaaaaaa3']), (True, False))

    def test_inbox_say_origin_and_readonly(self):
        me = f'http://127.0.0.1:{P}'
        body = {'ask': 'aaaaaaaaaaa3', 'text': '사람이 고쳤다', 'kind': '완료'}
        for h in ({}, {'Origin': S.ORIGIN}, {'Origin': S.OTHER}, {'Origin': me, 'Host': 'evil.example'}):
            self.assertEqual(S.req(P, 'POST', '/inbox/say', body, h, 'application/json')[0], 403, h)
        st, _, raw = S.req(P, 'POST', '/inbox/say', {'ask': 'bbbbbbbbbbb1', 'text': 'x', 'kind': '완료'}, {'Origin': me}, 'application/json')
        self.assertEqual((st, json.loads(raw)['reason']), (403, 'read-only'))
        self.assertNotIn('결과: x', (self.also / 'asks.md').read_text(encoding='utf-8'))
        self.assertEqual(S.req(P, 'POST', '/inbox/say', {'ask': 'ffffffffffff', 'text': 'x'}, {'Origin': me}, 'application/json')[0], 404)
        self.assertEqual(S.req(P, 'POST', '/inbox/say', {'ask': 'aaaaaaaaaaa3', 'text': 'x', 'kind': '끝'}, {'Origin': me}, 'application/json')[0], 400)
        st, _, raw = S.req(P, 'POST', '/inbox/say', body, {'Origin': me}, 'application/json')
        self.assertEqual(st, 200, raw)
        self.assertEqual(json.loads(raw)['note']['by'], 'inbox')
        st, _, raw = S.req(P, 'GET', '/history', headers={'Origin': S.ORIGIN})
        it = next(x for x in json.loads(raw)['items'] if x['id'] == 'aaaaaaaaaaa3')
        self.assertEqual((it['done'], it['result']), (True, '사람이 고쳤다'))

    def test_inbox_shot_referer(self):
        st, _, _ = S.req(P, 'POST', '/ask', {'text': '요청: 사진', 'images': [S.PNG_1PX]}, {'Origin': S.ORIGIN})
        self.assertEqual(st, 200)
        ask = json.loads(self.p.stdout.readline()[4:])
        name = os.path.basename(ask['images'][0])
        self.assertEqual(S.req(P, 'GET', '/shot/' + name, headers={'Referer': f'http://127.0.0.1:{P}/inbox'})[0], 200)
        self.assertEqual(S.req(P, 'GET', '/shot/' + name, headers={'Referer': f'http://127.0.0.1:{P}/history'})[0], 403)
        # --on-ask 는 문의 JSON 을 표준입력으로 받았다
        got = S.wait_for(lambda: self.onask.is_file() and self.onask.read_text(encoding='utf-8').strip())
        rows = [json.loads(l) for l in got.splitlines()]
        self.assertTrue(any(r['id'] == ask['id'] and r['project'] == 'extras' and r['kind'] == '요청' for r in rows), rows)


class ConfigSources(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_toml_then_env_then_arg(self):
        root = self.tmp.path
        pt = S.pick()
        (root / 'kokbar.toml').write_text(
            f'project = "from-toml"\ndir = "rec"\n[serve]\nport = {pt}\norigins = ["http://localhost:3000"]\nmode = "continuous"\n', encoding='utf-8')
        sub = root / 'a' / 'b'
        sub.mkdir(parents=True)
        p, ready = S.spawn(['sh', str(S.BIN), 'serve'], pt, cwd=str(sub))
        try:
            self.assertIn(str((root / 'rec').resolve()), ready)
            self.assertIn('continuous', ready)
            self.assertEqual(json.loads(S.req(pt, 'GET', '/ping')[2])['project'], 'from-toml')
            self.assertEqual(S.req(pt, 'POST', '/ask', {'text': '요청: toml'}, {'Origin': 'http://localhost:3000'})[0], 200)
        finally:
            S.stop(p)
        pt = S.pick()
        p, ready = S.spawn(['sh', str(S.BIN), 'serve', '--project', 'from-arg'], pt, cwd=str(sub),
                           env={'KOKBAR_PORT': str(pt), 'KOKBAR_PROJECT': 'from-env'})
        try:
            self.assertEqual(json.loads(S.req(pt, 'GET', '/ping')[2])['project'], 'from-arg')
        finally:
            S.stop(p)
        pt = S.pick()
        p, ready = S.spawn(['sh', str(S.BIN), 'serve'], pt, cwd=str(sub), env={'KOKBAR_PORT': str(pt), 'KOKBAR_PROJECT': 'from-env'})
        try:
            self.assertEqual(json.loads(S.req(pt, 'GET', '/ping')[2])['project'], 'from-env')
        finally:
            S.stop(p)


if __name__ == '__main__':
    unittest.main()
