"""시험 도우미 — 임시 프로젝트(.devtools) · 빈 포트(기본 8792~8795) · 허브 켜기 · HTTP 요청.

지금 돌고 있는 다른 서버(8771 · 8906 등)는 건드리지 않는다. 포트는 8792~8795(DEVHUB_TEST_PORTS) 안에서 빈 것만 쓴다.
"""
import http.client
import io
import json
import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path

CORE = Path(__file__).resolve().parents[1]
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

from devhub import config  # noqa: E402

os.environ.setdefault('KOKBAR_USAGE', 'off')   # kb say 가 이 컴퓨터의 실제 대화 기록을 훑지 않게 (test_usage.py 만 켠다 · HOME 도 임시로 돌린다)

_lo, _hi = (int(x) for x in os.environ.get('DEVHUB_TEST_PORTS', '8792-8795').split('-'))
PORTS = range(_lo, _hi + 1)   # 8790 · 8791 · 8796 · 8797 은 다른 프로그램이 쓴다
ORIGIN = 'http://127.0.0.1:8799'   # 시험용 허용 출처 (실제로 뜨는 서버는 없다)
EVIL = 'http://evil.example'


def free_port():
    for p in PORTS:
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 방금 닫은 시험 포트(TIME_WAIT)도 다시 쓴다
        try:
            s.bind(('127.0.0.1', p))
            return p
        except OSError:
            continue
        finally:
            s.close()
    raise unittest.SkipTest(f'{_lo}~{_hi} 에 빈 포트가 없다')


def make_project(tmp, backend='auto', port=None, origins=(ORIGIN,), extra=''):
    if port is None:   # 허브를 안 켜는 시험도 빈 포트로 — 8790 · 8797 은 다른 프로그램이 받아 501 을 돌려준다
        port = free_port()
    d = Path(tmp) / '.devtools'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'config.toml').write_text(
        f'project = "test"\nport = {port}\n\n[kokbar]\norigins = {json.dumps(list(origins))}\n\n'
        f'[store]\nbackend = "{backend}"\nmd_export = "data/asks.md"\n\n[push]\nping_s = 1\n{extra}',
        encoding='utf-8')
    return config.load(explicit=d / 'config.toml')


class HubCase(unittest.TestCase):
    backend = 'auto'

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port)
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def tearDown(self):
        self.hub.stop()
        self._tmp.cleanup()

    def conn(self, timeout=10):
        return http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)

    def req(self, method, path, body=None, origin=None, token=False, headers=None, host=None):
        h = {'Host': host or f'127.0.0.1:{self.port}'}
        if origin:
            h['Origin'] = origin
        if token:
            h['X-Devtools-Token'] = self.token if token is True else token
        if body is not None and not isinstance(body, (bytes, str)):
            body = json.dumps(body, ensure_ascii=False).encode()
            h['Content-Type'] = 'text/plain'
        h.update(headers or {})
        c = self.conn()
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            data = json.loads(raw) if raw and 'json' in (r.getheader('Content-Type') or '') else raw
        except ValueError:
            data = raw
        return r.status, r, data

    def post_ask(self, text='요청: 버튼 색 바꿔줘', **kw):
        body = dict({'text': '[로컬 화면 문의]\n화면: 시험\n주소: http://127.0.0.1:8799/x\n' + text, 'url': 'http://127.0.0.1:8799/x'}, **kw)
        st, _, data = self.req('POST', '/__hub/asks', body, origin=ORIGIN)
        self.assertEqual(st, 200, data)
        return data
