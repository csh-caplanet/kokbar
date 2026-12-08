"""say hook — server/hooks/atelier_hub.py (콕바 say → Atelier 카드 상태, 실패면 link-inbox.jsonl).

가짜 Atelier 는 표준 라이브러리 HTTP 서버(임시 포트 0)로 띄운다. 운영 Atelier · 콕바에는 붙지 않는다.
"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import support as S

HOOK = S.SERVER / 'hooks' / 'atelier_hub.py'
TOKEN = 'secret-token-abc123'


class Fake:
    """가짜 Atelier — 받은 요청을 모은다. mode: ok · 401 · 403 · 400state · 404 · slow"""

    def __init__(self, mode='ok'):
        self.mode = mode
        self.got = []
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get('Content-Length') or 0)
                body = self.rfile.read(n)
                fake.got.append({'path': self.path, 'headers': dict(self.headers), 'body': json.loads(body or b'{}')})
                if fake.mode == 'slow':
                    time.sleep(5)
                code, obj = {'ok': (200, {'ok': True, 'seq': 3}), '401': (401, {'error': 'token'}),
                             '403': (403, {'error': 'origin'}), '400state': (400, {'error': 'state', 'allowed': ['새로']}),
                             '404': (404, {'error': 'card'}), 'slow': (200, {'ok': True})}[fake.mode]
                data = json.dumps(obj).encode()
                try:
                    self.send_response(code)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass

        self.srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        self.t = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.t.start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def dead_port():
    s = __import__('socket').socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


class HookBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='w3-hook-', dir=os.environ.get('W3_TMP') or None)
        self.root = Path(self.tmp.name) / 'proj'
        self.dev = self.root / '.devtools'
        self.asks = self.root / 'k' / 'asks'
        self.asks.mkdir(parents=True)
        self.fake = None

    def tearDown(self):
        if self.fake:
            self.fake.close()
        self.tmp.cleanup()

    def devtools(self, port, token=True, run=True, board='bd', run_pid=None, run_port=None):
        (self.dev / 'data').mkdir(parents=True, exist_ok=True)
        (self.dev / 'config.toml').write_text(
            f'project = "proj"\nport = {port}\n\n[atelier]\nenabled = true\nboard = "{board}"\n', encoding='utf-8')
        if token:
            (self.dev / 'token').write_text(TOKEN + '\n', encoding='utf-8')
            os.chmod(self.dev / 'token', 0o600)
        if run:
            (self.dev / 'data' / 'run.json').write_text(json.dumps({
                'tool': 'atelier', 'version': '0.0.0', 'link': 1, 'port': run_port or port,
                'pid': run_pid or os.getpid(), 'project': 'proj', 'nonce': 'n1', 'started': 'x', 'caps': []}), encoding='utf-8')

    def call(self, payload=None, args=(), cwd=None, timeout=15):
        ev = {'text': '고쳤다', 'ask': 'aaaaaaaaaaa3', 'kind': '완료', 'card': 'c7', 'state': '확인대기', 'label': '',
              'ts': '2026-12-04 10:00:00', 'note_id': 'n-001', 'asks_dir': str(self.asks), 'notes': str(self.asks / 'notes.jsonl')}
        ev.update(payload or {})
        env = {k: v for k, v in os.environ.items() if k != 'DEVTOOLS_CONFIG'}
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, '-B', str(HOOK), *args], input=json.dumps(ev, ensure_ascii=False).encode(),
                           capture_output=True, cwd=cwd or self.tmp.name, env=env, timeout=timeout)
        r.elapsed = time.monotonic() - t0
        return r

    def inbox(self):
        p = self.dev / 'data' / 'link-inbox.jsonl'
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]


class HookAtelierHub(HookBase):
    def test_success_posts_state(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port)
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.fake.got), 1)
        g = self.fake.got[0]
        self.assertEqual(g['path'], '/__at/boards/bd/cards/c7/state')
        self.assertEqual(g['headers'].get('X-Devtools-Token'), TOKEN)
        self.assertNotIn('Origin', g['headers'])
        self.assertEqual(g['body']['state'], '확인대기')
        self.assertEqual(g['body']['note_id'], 'n-001')
        self.assertEqual(g['body']['by'], 'kokbar')
        self.assertEqual(g['body']['ask'], 'aaaaaaaaaaa3')
        self.assertEqual(g['body']['note'], '고쳤다')
        self.assertEqual(self.inbox(), [])

    def test_card_id_quoted(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port)
        r = self.call({'card': 'kq-a/b c'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.fake.got[0]['path'], '/__at/boards/bd/cards/kq-a%2Fb%20c/state')

    def test_401_goes_to_inbox(self):
        self.fake = Fake('401')
        self.devtools(self.fake.port)
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = self.inbox()
        self.assertEqual(len(rows), 1)
        self.assertEqual({k: rows[0][k] for k in ('note_id', 'ask', 'card', 'state')},
                         {'note_id': 'n-001', 'ask': 'aaaaaaaaaaa3', 'card': 'c7', 'state': '확인대기'})
        self.assertTrue(rows[0]['at'])
        self.assertEqual(rows[0]['why'], 'http-401')
        self.assertEqual(stat.S_IMODE(os.stat(self.dev / 'data' / 'link-inbox.jsonl').st_mode), 0o600)

    def test_403_goes_to_inbox(self):
        self.fake = Fake('403')
        self.devtools(self.fake.port)
        self.assertEqual(self.call().returncode, 0)
        self.assertEqual(self.inbox()[0]['why'], 'http-403')

    def test_404_card_goes_to_inbox(self):
        self.fake = Fake('404')
        self.devtools(self.fake.port)
        self.assertEqual(self.call().returncode, 0)
        self.assertEqual(self.inbox()[0]['why'], 'http-404')

    def test_bad_state_is_2(self):
        """Atelier 가 상태 값이 틀렸다(400 state)고 하면 atelier_card.py 처럼 2 — say 는 asks.md 를 고치지 않는다"""
        self.fake = Fake('400state')
        self.devtools(self.fake.port)
        r = self.call()
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.inbox(), [])

    def test_atelier_down(self):
        self.devtools(dead_port())
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.inbox()), 1)
        self.assertEqual(self.inbox()[0]['why'], 'down')

    def test_run_json_dead_pid_no_post(self):
        """run.json 의 pid 가 죽었으면 보내지 않고 바로 inbox"""
        self.fake = Fake('ok')
        self.devtools(self.fake.port, run_pid=99999999)
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.fake.got, [])
        self.assertEqual(self.inbox()[0]['why'], 'down')

    def test_run_json_port_wins(self):
        """config 의 port 와 run.json 의 port 가 다르면 run.json(실제로 뜬 포트)"""
        self.fake = Fake('ok')
        self.devtools(dead_port(), run_port=self.fake.port)
        self.assertEqual(self.call().returncode, 0)
        self.assertEqual(len(self.fake.got), 1)

    def test_no_run_json_tries_config_port(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port, run=False)
        self.assertEqual(self.call().returncode, 0)
        self.assertEqual(len(self.fake.got), 1)
        self.assertEqual(self.inbox(), [])

    def test_slow_times_out(self):
        self.fake = Fake('slow')
        self.devtools(self.fake.port)
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(r.elapsed, 4.5)
        self.assertEqual(self.inbox()[0]['why'], 'timeout')

    def test_no_token(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port, token=False)
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.fake.got, [])
        self.assertEqual(self.inbox()[0]['why'], 'no-token')

    def test_no_devtools_quiet(self):
        r = self.call()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, b'')
        self.assertEqual(r.stderr, b'')
        self.assertFalse(self.dev.exists())

    def test_nothing_to_do(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port)
        self.assertEqual(self.call({'state': ''}).returncode, 0)
        self.assertEqual(self.call({'card': ''}).returncode, 0)
        self.assertEqual(self.fake.got, [])
        self.assertEqual(self.inbox(), [])

    def test_token_never_printed(self):
        for mode in ('ok', '401', 'slow'):
            with self.subTest(mode=mode):
                if self.fake:
                    self.fake.close()
                self.fake = Fake(mode)
                self.devtools(self.fake.port)
                r = self.call()
                self.assertNotIn(TOKEN.encode(), r.stdout + r.stderr)
                p = self.dev / 'data' / 'link-inbox.jsonl'
                if p.exists():
                    self.assertNotIn(TOKEN, p.read_text(encoding='utf-8'))

    def test_bad_json_input(self):
        r = subprocess.run([sys.executable, '-B', str(HOOK)], input=b'not json', capture_output=True, timeout=10)
        self.assertEqual(r.returncode, 0)   # say 를 막지 않는다

    def test_empty_note_id_gets_one(self):
        """state 만 바꾼 say(답 글 없음)는 note_id 가 비어 온다 — hook 이 kh- 로 지어 한 번만 적용되게"""
        self.devtools(dead_port())
        self.call({'note_id': '', 'text': ''})
        nid = self.inbox()[0]['note_id']
        self.assertTrue(nid.startswith('kh-'), nid)

    def test_explicit_devtools_arg(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port)
        other = Path(self.tmp.name) / 'elsewhere'
        other.mkdir()
        r = self.call({'asks_dir': str(other)}, args=['--devtools', str(self.dev)])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.fake.got), 1)

    def test_find_from_cwd_when_asks_outside(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port)
        other = Path(self.tmp.name) / 'elsewhere'
        other.mkdir()
        r = self.call({'asks_dir': str(other)}, cwd=str(self.root / 'k'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.fake.got), 1)

    def test_concurrent_inbox_lines_whole(self):
        self.devtools(dead_port())
        ps = []
        for i in range(12):
            ev = {'text': 'x' * 2000, 'ask': 'a', 'kind': '진행', 'card': f'c{i}', 'state': '처리중', 'label': '',
                  'ts': '', 'note_id': f'n{i}', 'asks_dir': str(self.asks), 'notes': ''}
            p = subprocess.Popen([sys.executable, '-B', str(HOOK)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            p.stdin.write(json.dumps(ev).encode())
            p.stdin.close()
            ps.append(p)
        for p in ps:
            self.assertEqual(p.wait(timeout=20), 0)
        rows = self.inbox()
        self.assertEqual(sorted(r['note_id'] for r in rows), sorted(f'n{i}' for i in range(12)))


class HookViaSay(HookBase):
    """kokbar say --card --state --hook "…/atelier_hub.py" 꼴 그대로"""

    def test_say_end_to_end(self):
        self.fake = Fake('ok')
        self.devtools(self.fake.port)
        S.seed(self.asks, S.FIXTURE_ASKS, None)
        hook = f'{sys.executable} -B {HOOK}'
        r = subprocess.run(['sh', str(S.BIN), 'say', '고쳤다', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--card', 'c7',
                            '--state', '확인대기', '--asks-dir', str(self.asks), '--notes', str(self.asks / 'notes.jsonl'),
                            '--hook', hook], capture_output=True, text=True, cwd=str(self.root), timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        note = json.loads((self.asks / 'notes.jsonl').read_text(encoding='utf-8').splitlines()[-1])
        self.assertEqual(self.fake.got[0]['body']['note_id'], note['id'])
        line = [x for x in (self.asks / 'asks.md').read_text(encoding='utf-8').splitlines() if 'aaaaaaaaaaa3' in x][0]
        self.assertIn('[x]', line)

    def test_say_atelier_down_not_blocked(self):
        self.devtools(dead_port())
        S.seed(self.asks, S.FIXTURE_ASKS, None)
        hook = f'{sys.executable} -B {HOOK}'
        r = subprocess.run(['sh', str(S.BIN), 'say', '고쳤다', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--card', 'c7',
                            '--state', '확인대기', '--asks-dir', str(self.asks), '--notes', str(self.asks / 'notes.jsonl'),
                            '--hook', hook], capture_output=True, text=True, cwd=str(self.root), timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.inbox()), 1)


if __name__ == '__main__':
    unittest.main()
