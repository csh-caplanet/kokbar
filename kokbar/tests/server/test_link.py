"""콕바 ↔ Atelier 연동 (link 1, 2026-12-04) — 수신기 쪽 약속.

- /ping 에 caps · atelier 덧붙임 (옛 칸 · ?n 되돌림은 그대로, n 은 맨 끝)
- /about 에 links.atelier (허용 출처만)
- <문의 폴더>/.run/kokbar.json 실행 파일 — 켜지면 쓰고 깨끗이 끝날 때(SIGTERM · once 한 건) 지운다
- <문의 폴더>/card-links.json → /history 항목에 card 칸. 없으면 바이트 그대로
- [serve] link = auto|off (KOKBAR_LINK) — auto 면 같은 프로젝트 폴더의 .devtools/data/run.json 의 Atelier 출처를 허용 목록에 더한다
KOKBAR_RUNTIME 이 고른 판으로 돈다. LinkParity 는 두 판을 다 띄워 바이트를 맞댄다.
"""
import http.server
import json
import os
import re
import shutil
import subprocess
import threading
import time
import unittest

import support as S

CAPS = ['ask', 'history', 'notes', 'events', 'activity', 'inbox', 'cards', 'trace']
CARD_LINKS = {
    'aaaaaaaaaaa1': {'card': 'kq-aaaaaaaaaaa1', 'state': '새로', 'title': '숫자 출처', 'at': '2026-12-04 10:00:00', 'extra': 'x'},
    'aaaaaaaaaaa3': {'card': 'D-12', 'state': '고침', 'title': '색', 'at': '2026-12-04 10:01:00'},
    'bbbbbbbbbbb1': {'card': 'nope', 'state': '새로', 'title': 'also 칸은 안 붙는다', 'at': ''},
    'zzz': 'not-a-dict',
    'ccc': {'state': '새로'},
}


class FakeAtelier:
    """/__at/ping 만 답하는 작은 Atelier — 시험 프로세스 안 스레드"""

    def __init__(self, project, nonce='n0nce', tool='atelier'):
        self.body = {'tool': tool, 'version': '0.9.0', 'link': 1, 'board': 'b', 'project': project, 'nonce': nonce,
                     'kokbar': {'state': 'down', 'version': '', 'port': 0}}
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                data = json.dumps(me.body).encode() if self.path == '/__at/ping' else b'{}'
                self.send_response(200 if self.path == '/__at/ping' else 404)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        self.port = S.pick()
        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', self.port), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def origin(self):
        return f'http://127.0.0.1:{self.port}'

    def run_file(self, root, project=None, pid=None, nonce=None):
        d = root / '.devtools' / 'data'
        d.mkdir(parents=True, exist_ok=True)
        (d / 'run.json').write_text(json.dumps({'tool': 'atelier', 'version': '0.9.0', 'link': 1, 'port': self.port,
                                                 'pid': pid or os.getpid(), 'project': self.body['project'] if project is None else project,
                                                 'nonce': nonce or self.body['nonce'], 'started': '2026-12-04T10:00:00',
                                                 'caps': ['ping']}), encoding='utf-8')

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def start(folder, *extra, env=None, mode='continuous'):
    port = S.pick()
    p, ready = S.spawn(S.new_cmd(port, folder, '--mode', mode, '--allow-origin', S.ORIGIN, '--project', 'lp', *extra), port, env=env)
    return p, port


class PingAbout(unittest.TestCase):
    """Atelier 없음 (모드 a) — atelier:false, links.atelier 빈 글"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'proj' / 'asks'
        S.seed(cls.d)
        cls.p, cls.port = start(cls.d)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def test_ping_shape(self):
        st, _, raw = S.req(self.port, 'GET', '/ping')
        j = json.loads(raw)
        self.assertEqual(list(j), ['ok', 'tool', 'v', 'project', 'server', 'activity', 'caps', 'atelier', 'nonce'])
        self.assertEqual(j['caps'], CAPS)
        self.assertIs(j['atelier'], False)
        # 실행 파일과 같은 nonce (W8 c-6) — Atelier 가 .run/kokbar.json 이 이 수신기 것인지 맞대 본다
        run = json.loads((self.d / '.run' / 'kokbar.json').read_text(encoding='utf-8'))
        self.assertEqual(j['nonce'], run['nonce'])

    def test_ping_n_stays_last(self):
        j = json.loads(S.req(self.port, 'GET', '/ping?n=abc123')[2])
        self.assertEqual(list(j)[-2:], ['nonce', 'n'])
        self.assertEqual(j['n'], 'abc123')
        self.assertIs(j['atelier'], False)

    def test_about_links(self):
        st, _, raw = S.req(self.port, 'GET', '/about', headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200)
        j = json.loads(raw)
        self.assertEqual(list(j)[-1], 'links')
        self.assertEqual(j['links'], {'atelier': ''})
        self.assertEqual(S.req(self.port, 'GET', '/about', headers={'Origin': S.OTHER})[0], 403)

    def test_run_file(self):
        f = self.d / '.run' / 'kokbar.json'
        self.assertTrue(f.is_file())
        j = json.loads(f.read_text(encoding='utf-8'))
        self.assertEqual(list(j), ['tool', 'version', 'link', 'port', 'pid', 'project', 'nonce', 'started', 'caps'])
        self.assertEqual((j['tool'], j['link'], j['port'], j['project'], j['caps']), ('kokbar', 1, self.port, 'lp', CAPS))
        self.assertTrue(re.fullmatch(r'[0-9a-f]{16}', j['nonce']))
        self.assertTrue(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d', j['started']))
        self.assertTrue(S.free(self.port) is False)
        self.assertEqual((self.d / '.run' / '.gitignore').read_text(), '*\n')

    def test_history_without_card_links_has_no_card(self):
        j = json.loads(S.req(self.port, 'GET', '/history', headers={'Origin': S.ORIGIN})[2])
        self.assertTrue(j['items'])
        self.assertFalse(any('card' in it for it in j['items']))


class RunFileLifecycle(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'asks'
        S.seed(self.d)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, **kw):
        p, port = start(self.d, **kw)
        self.addCleanup(S.stop, p)   # 단언이 실패해도 수신기가 남지 않게
        return p, port

    def test_sigterm_removes(self):
        p, port = self.start()
        f = self.d / '.run' / 'kokbar.json'
        self.assertTrue(f.is_file())
        S.stop(p)
        self.assertFalse(f.exists())

    def test_once_removes(self):
        p, port = self.start(mode='once')
        f = self.d / '.run' / 'kokbar.json'
        self.assertTrue(f.is_file())
        st, _, raw = S.req(port, 'POST', '/ask', {'text': '요청: 한 건'}, {'Origin': S.ORIGIN})
        self.assertEqual(st, 200)
        p.wait(10)
        self.assertEqual(p.returncode, 0)
        self.assertFalse(f.exists())

    def test_not_removed_if_someone_else_wrote(self):
        p, port = self.start()
        f = self.d / '.run' / 'kokbar.json'
        other = dict(json.loads(f.read_text(encoding='utf-8')), nonce='ffffffffffffffff', pid=1)
        f.write_text(json.dumps(other), encoding='utf-8')
        S.stop(p)
        self.assertTrue(f.is_file())   # 뒤에 켜진 다른 수신기의 것 — 지우지 않는다


class CardLinks(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d, cls.also = cls.tmp.path / 'asks', cls.tmp.path / 'also'
        S.seed(cls.d)
        S.seed(cls.also, S.ALSO_ASKS, [])
        (cls.d / 'card-links.json').write_text(json.dumps(CARD_LINKS, ensure_ascii=False), encoding='utf-8')
        cls.p, cls.port = start(cls.d, '--also', f'Atelier={cls.also}')

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def items(self, q=''):
        j = json.loads(S.req(self.port, 'GET', '/history' + q, headers={'Origin': S.ORIGIN})[2])
        return {(it.get('src', ''), it['id']): it for it in j['items']}

    def test_card_added(self):
        it = self.items()
        self.assertEqual(it[('', 'aaaaaaaaaaa1')]['card'], {'card': 'kq-aaaaaaaaaaa1', 'state': '새로', 'title': '숫자 출처', 'at': '2026-12-04 10:00:00'})
        self.assertEqual(list(it[('', 'aaaaaaaaaaa1')])[-1], 'card')
        self.assertEqual(it[('', 'aaaaaaaaaaa3')]['card']['card'], 'D-12')
        self.assertNotIn('card', it[('', 'aaaaaaaaaaa2')])
        self.assertNotIn('card', it[('Atelier', 'bbbbbbbbbbb1')])   # --also 는 그 폴더 것이 아니다

    def test_card_with_ids_and_open(self):
        it = self.items('?ids=aaaaaaaaaaa1')
        self.assertEqual(it[('', 'aaaaaaaaaaa1')]['card']['state'], '새로')
        it = self.items('?open=1')
        self.assertIn('card', it[('', 'aaaaaaaaaaa3')])

    def test_broken_file_ignored(self):
        f = self.d / 'card-links.json'
        keep = f.read_bytes()
        try:
            f.write_text('{broken', encoding='utf-8')
            it = self.items()
            self.assertFalse(any('card' in x for x in it.values()))
            f.write_text('[1,2]', encoding='utf-8')
            self.assertFalse(any('card' in x for x in self.items().values()))
        finally:
            f.write_bytes(keep)


class LinkAuto(unittest.TestCase):
    """모드 c — 같은 프로젝트 폴더의 Atelier 실행 파일을 보고 출처를 더한다"""

    def setUp(self):
        self.tmp = S.TempDir()
        self.root = self.tmp.path / 'proj'
        self.d = self.root / 'asks'
        S.seed(self.d)
        self.at = FakeAtelier('lp')
        self.ps = []

    def tearDown(self):
        for p in self.ps:
            S.stop(p)
        self.at.close()
        self.tmp.cleanup()

    def run_rx(self, *extra, env=None):
        p, port = start(self.d, *extra, env=env)
        self.ps.append(p)
        return port

    def ping(self, port):
        return json.loads(S.req(port, 'GET', '/ping')[2])

    def test_linked(self):
        self.at.run_file(self.root)
        port = self.run_rx()
        self.assertIs(self.ping(port)['atelier'], True)
        st, hdr, raw = S.req(port, 'GET', '/history', headers={'Origin': self.at.origin()})
        self.assertEqual(st, 200)
        self.assertEqual(hdr.get('access-control-allow-origin'), self.at.origin())
        lo = f'http://localhost:{self.at.port}'
        self.assertEqual(S.req(port, 'GET', '/notes', headers={'Origin': lo})[0], 200)
        j = json.loads(S.req(port, 'GET', '/about', headers={'Origin': S.ORIGIN})[2])
        self.assertEqual(j['links'], {'atelier': self.at.origin()})

    def ask_source(self, *extra):
        p, port = start(self.d, *extra)
        self.ps.append(p)
        st, _, raw = S.req(port, 'POST', '/ask', {'text': '요청: Atelier 채팅에서'}, {'Origin': self.at.origin()})
        self.assertEqual(st, 200, raw)
        ask = json.loads(p.stdout.readline()[4:])
        j = json.loads(S.req(port, 'GET', '/history', headers={'Origin': S.ORIGIN})[2])
        it = next(x for x in j['items'] if x['id'] == ask['id'])
        return ask, it

    def test_atelier_label_default(self):
        # 찾은 Atelier 출처의 이름표 기본값 「Atelier」 (W4 요청) — ASK 줄 · /history 둘 다
        self.at.run_file(self.root)
        ask, it = self.ask_source()
        self.assertEqual((ask['source'], ask['origin']), ('Atelier', f'127.0.0.1:{self.at.port}'))
        self.assertEqual(it['source'], 'Atelier')

    def test_atelier_label_user_wins(self):
        self.at.run_file(self.root)
        ask, it = self.ask_source('--source', f'{self.at.port}=보드')
        self.assertEqual((ask['source'], it['source']), ('보드', '보드'))

    def test_off(self):
        self.at.run_file(self.root)
        port = self.run_rx(env={'KOKBAR_LINK': 'off'})
        self.assertIs(self.ping(port)['atelier'], False)
        self.assertEqual(S.req(port, 'GET', '/history', headers={'Origin': self.at.origin()})[0], 403)

    def test_toml_off(self):
        self.at.run_file(self.root)
        (self.root / 'kokbar.toml').write_text('[serve]\nlink = "off"\n', encoding='utf-8')
        port = self.run_rx(env={'KOKBAR_CONFIG': str(self.root / 'kokbar.toml')})
        self.assertIs(self.ping(port)['atelier'], False)

    def test_project_mismatch(self):
        self.at.body['project'] = 'other'
        self.at.run_file(self.root)
        port = self.run_rx()
        self.assertIs(self.ping(port)['atelier'], False)
        self.assertEqual(S.req(port, 'GET', '/history', headers={'Origin': self.at.origin()})[0], 403)

    def test_nonce_mismatch(self):
        self.at.run_file(self.root, nonce='different')
        port = self.run_rx()
        self.assertIs(self.ping(port)['atelier'], False)

    def test_dead_pid(self):
        q = subprocess.Popen(['true'])
        q.wait()
        self.at.run_file(self.root, pid=q.pid)
        port = self.run_rx()
        self.assertIs(self.ping(port)['atelier'], False)

    def test_not_atelier(self):
        self.at.body['tool'] = 'kokbar'
        self.at.run_file(self.root)
        port = self.run_rx()
        self.assertIs(self.ping(port)['atelier'], False)

    def test_follows_changes(self):
        port = self.run_rx()
        self.assertIs(self.ping(port)['atelier'], False)
        self.at.run_file(self.root)
        self.assertTrue(S.wait_for(lambda: self.ping(port)['atelier'] is True, 8))
        self.assertEqual(S.req(port, 'GET', '/history', headers={'Origin': self.at.origin()})[0], 200)
        (self.root / '.devtools' / 'data' / 'run.json').unlink()
        self.assertTrue(S.wait_for(lambda: self.ping(port)['atelier'] is False, 8))
        self.assertEqual(S.req(port, 'GET', '/history', headers={'Origin': self.at.origin()})[0], 403)


NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'node 가 없다')
class LinkParity(unittest.TestCase):
    """두 판 — /ping · /about · /history(card) · 실행 파일 꼴이 바이트까지 같은지"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.at = FakeAtelier('lp')
        cls.side = {}
        for rt in ('python', 'node'):
            root = cls.tmp.path / rt
            d = root / 'asks'
            S.seed(d)
            (d / 'card-links.json').write_text(json.dumps(CARD_LINKS, ensure_ascii=False), encoding='utf-8')
            cls.at.run_file(root)
            try:
                p, port = start(d, env={'KOKBAR_RUNTIME': rt})
            except Exception:
                cls.tearDownClass()   # setUpClass 가 실패하면 tearDownClass 가 안 불린다 — 먼저 띄운 판을 끈다
                raise
            cls.side[rt] = {'p': p, 'port': port, 'd': d, 'root': root}

    @classmethod
    def tearDownClass(cls):
        for s in cls.side.values():
            S.stop(s['p'])
        cls.at.close()
        cls.tmp.cleanup()

    def norm(self, rt, raw):
        s = self.side[rt]
        t = raw.decode() if isinstance(raw, bytes) else raw
        t = t.replace(str(s['root']), '<ROOT>').replace(os.path.realpath(str(s['root'])), '<ROOT>')
        t = re.sub(r'"(port|pid)": \d+', r'"\1": 0', t)
        t = re.sub(r'"nonce": "[0-9a-f]{16}"', '"nonce": "N"', t)
        return re.sub(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d', 'T', t)

    def both(self, path, headers=None):
        out = []
        for rt, s in self.side.items():
            st, hdr, raw = S.req(s['port'], 'GET', path, headers=headers)
            out.append((st, self.norm(rt, raw)))
        self.assertEqual(out[0], out[1], path)
        return out[0]

    def test_bytes(self):
        H = {'Origin': S.ORIGIN}
        self.assertIn('"atelier": true', self.both('/ping')[1])
        self.both('/ping?n=Z9')
        self.assertIn('"links": {"atelier": "http://127.0.0.1:', self.both('/about', H)[1])
        self.assertIn('"card": {"card": "kq-aaaaaaaaaaa1"', self.both('/history', H)[1])
        self.both('/history?ids=aaaaaaaaaaa1,aaaaaaaaaaa3', H)
        self.both('/history?open=1', H)
        self.both('/history', {'Origin': self.at.origin()})
        files = [self.norm(rt, (s['d'] / '.run' / 'kokbar.json').read_text(encoding='utf-8')) for rt, s in self.side.items()]
        self.assertEqual(files[0], files[1])


if __name__ == '__main__':
    unittest.main()
