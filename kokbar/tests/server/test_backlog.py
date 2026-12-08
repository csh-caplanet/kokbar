"""동시 연결 — 막대 여러 탭 · 화면이 한꺼번에 붙어도 수신기가 연결을 끊지 않는다 (1.0.32 — Python 판 대기열 5 → 128)."""
import concurrent.futures as cf
import shutil
import socket
import tempfile
import unittest
import urllib.request
from pathlib import Path

import support as S

P = S.free_port() if hasattr(S, 'free_port') else 8797


class Backlog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix='kb-backlog-'))
        S.seed(cls.d)
        cls.p, _ = S.spawn(S.new_cmd(P, cls.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'backlog'), P)

    @classmethod
    def tearDownClass(cls):
        cls.p.terminate(); cls.p.wait(10)
        shutil.rmtree(cls.d, ignore_errors=True)

    def test_many_connections_at_once(self):
        # 60 개를 먼저 다 연결해 둔 뒤 요청을 보낸다 — 대기열이 작으면 일부가 연결 거부 · 끊김
        socks = []
        try:
            for _ in range(60):
                s = socket.create_connection(('127.0.0.1', P), timeout=10)
                socks.append(s)
            for s in socks:
                s.sendall(b'GET /ping HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n')
            got = 0
            for s in socks:
                data = b''
                while True:
                    c = s.recv(4096)
                    if not c:
                        break
                    data += c
                got += data.startswith(b'HTTP/1.0 200') or data.startswith(b'HTTP/1.1 200')
            self.assertEqual(got, 60)
        finally:
            for s in socks:
                s.close()


if __name__ == '__main__':
    unittest.main()
