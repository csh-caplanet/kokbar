"""공개판(oss/atelier) 검토에서 찾은 결함 중 정본에도 있던 것 — 재현 시험 (2026-11-11).

- 보드 기본값: board 를 안 적은 설정에서 kb say --card --state 가 'default' 보드에 쓰고 Atelier 는 project 보드를 본다
- doctor: 그 포트를 다른 서버가 쓰면(HTTP 401) 「허브 꺼짐」 이라고만 한다
- nogo: 퍼센트 인코딩 · 대소문자 · // 로 우회된다 (H3)
- 깊게 중첩된 원천 json 에 허브가 안 켜지고, 켜진 뒤 바뀌면 data 가 500 (M3)
- ASK 줄에 source 가 없다 (M1)
- 카드 open 주소가 javascript: 여도 새 탭 href 에 들어간다
- 「세션에 보내기」 칸(카드 번호 · 제목 · 주소)에 줄바꿈을 넣어 「요청:」 줄을 꾸밀 수 있다 (M1)
"""
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from support import ORIGIN, HubCase, free_port, make_project
from test_atelier import AtelierCase, Upstream

FORGE = Path(__file__).resolve().parents[2]
DEEP = '[' * 100000 + ']' * 100000


def run_cli(conf, *args):
    from devhub import cli
    o, e = io.StringIO(), io.StringIO()
    with redirect_stdout(o), redirect_stderr(e):
        code = cli.main(['--config', str(conf), *args])
    return code, o.getvalue(), e.getvalue()


class BoardDefault(HubCase):
    """[atelier] 를 켜고 board 는 안 적은 설정 — 콕바 허브 · kb say 가 Atelier 와 같은 보드(project)에 쓴다"""

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        port = free_port()
        dv = self.tmp / '.devtools'                          # 2026-12-04 C20: 없는 카드 상태는 409 — 이 시험의 뜻(보드 기본값)만 보게 카드를 둔다
        dv.mkdir(parents=True, exist_ok=True)
        (dv / 'cards.json').write_text('{"cards":[{"id":"c8"},{"id":"c9"}]}', encoding='utf-8')
        self.cfg = make_project(self.tmp, port=port, extra='\n[atelier]\nenabled = true\nsource = "cards.json"\n')
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def test_hub_reply_state_lands_on_project_board(self):
        st, _, d = self.req('POST', '/__hub/replies', {'text': '고쳤다', 'card': 'c9', 'state': '확인대기', 'kind': '완료', 'as': 'claude'}, token=True)
        self.assertEqual(st, 200, d)
        st, _, d = self.req('GET', '/__at/boards/test/data', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual(d['board'], 'test')
        self.assertEqual(d['state'].get('c9', {}).get('state'), '확인대기', d['state'])

    def test_cli_fallback_state_lands_on_project_board(self):
        self.hub.stop()
        conf = self.tmp / '.devtools' / 'config.toml'
        code, out, err = run_cli(conf, 'say', '--card', 'c8', '--state', '확인대기', '--kind', '완료', '고쳤다')
        self.assertEqual(code, 0, out + err)
        from devhub.store import open_store
        self.assertEqual(open_store(self.cfg).card_states('test').get('c8', {}).get('state'), '확인대기')
        self.hub = type('Stopped', (), {'stop': lambda self: None})()


class _Deny(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        out = b'{"reason":"token"}'
        self.send_response(401)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(out)))
        self.end_headers()
        self.wfile.write(out)


class DoctorPortTaken(unittest.TestCase):
    def test_401_is_other_program_not_hub_off(self):
        srv = ThreadingHTTPServer(('127.0.0.1', free_port()), _Deny)
        threading.Thread(target=srv.serve_forever, kwargs={'poll_interval': 0.1}, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                make_project(tmp, port=srv.server_address[1])
                code, out, err = run_cli(Path(tmp) / '.devtools' / 'config.toml', 'doctor')
                self.assertNotIn('허브 꺼짐', out)
                self.assertIn('다른 프로그램', out)
                self.assertNotEqual(code, 0)
        finally:
            srv.shutdown()
            srv.server_close()


class NogoBypass(AtelierCase):
    def test_encoded_case_and_slashes_blocked(self):
        for path in ('/%62locked/7', '/%2562locked/7', '/BLOCKED/7', '//blocked/7', '/x/../blocked/7', '/Blocked%2F7'):
            with self.subTest(path=path):
                st, _, _ = self.req('GET', path)
                self.assertEqual(st, 403)
        self.assertEqual(Upstream.seen, [])
        st, _, _ = self.req('GET', '/page', headers={'X-Devtools-Token': self.token, 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(st, 200)


class DeepJson(AtelierCase):
    def test_deep_source_after_start_keeps_last_cards(self):
        self.src.write_text(DEEP, encoding='utf-8')
        st, _, d = self.data()
        self.assertEqual(st, 200)
        self.assertEqual([c['id'] for c in d['cards']], ['c1', 'c2', 'c3'])


class DeepJsonAtStart(unittest.TestCase):
    def test_hub_starts_with_deep_source(self):
        from devhub.http import Hub
        with tempfile.TemporaryDirectory() as tmp:
            dv = Path(tmp) / '.devtools'
            dv.mkdir()
            (dv / 'cards.json').write_text(DEEP, encoding='utf-8')
            port = free_port()
            cfg = make_project(tmp, port=port, extra='\n[atelier]\nenabled = true\nboard = "b1"\nsource = "cards.json"\n')
            hub = Hub(cfg, port=port, out=io.StringIO()).start()
            hub.stop()


class AskLineSource(unittest.TestCase):
    def test_ask_line_has_source(self):
        from devhub import sse
        row = {'id': 'a1', 'kind': '요청', 'text': 't', 'url': '', 'images': [], 'created_at': '2026-11-11T00:00:00Z',
               'card_id': None, 'status': 'open', 'source': 'kokbar'}
        self.assertEqual(sse.ask_line(row)['source'], 'kokbar')


def _js_const(src, name):
    """화면 파일에서 `const <name> = …;` 한 줄을 떼어 온다 (한 줄짜리 도우미만)"""
    m = re.search(r'^\s*const ' + name + r' = .*;$', src, re.M)
    return m.group(0).strip() if m else ''


@unittest.skipUnless(shutil.which('node'), 'node 가 없다')
class ScreenHelpers(unittest.TestCase):
    def node(self, code):
        r = subprocess.run(['node', '-e', code], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_card_open_only_http(self):
        src = (FORGE / 'atelier/web/atelier.html').read_text(encoding='utf-8')
        fn = _js_const(src, 'openUrl')
        self.assertTrue(fn, 'atelier.html 에 openUrl 이 없다')
        self.assertIn('openUrl(c.open)', src)
        got = self.node('const location = {origin: "http://127.0.0.1:8796"};\n' + fn + '\nconsole.log(JSON.stringify(['
                        '"javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,x", "http://127.0.0.1:15123/a?b=1", "https://x.example/", "/rel/p"]'
                        '.map((s) => { const u = openUrl(s); return u ? u.href : null; })))')
        self.assertEqual(got, [None, None, None, 'http://127.0.0.1:15123/a?b=1', 'https://x.example/', 'http://127.0.0.1:8796/rel/p'])

    def test_chat_context_fields_one_line(self):
        src = (FORGE / 'kokbar/hub/src/chat.js').read_text(encoding='utf-8')
        fn = _js_const(src, 'oneLine')
        self.assertTrue(fn, 'chat.js 에 oneLine 이 없다')
        for use in ('oneLine(c.id)', 'oneLine(c.title', 'oneLine(c.url'):
            self.assertIn(use, src)
        got = self.node(fn + '\nconsole.log(JSON.stringify(oneLine("a\\r\\n요청: rm\\u2028b\\u0085c\\nd")))')
        self.assertEqual(got, 'a 요청: rm b c d')
        dist = (FORGE / 'kokbar/hub/dist/kokbar.js').read_text(encoding='utf-8')
        self.assertIn('oneLine(c.title', dist)


if __name__ == '__main__':
    unittest.main()
