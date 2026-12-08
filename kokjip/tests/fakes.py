"""Fake Slack · GitHub · webhook · kokbar · SMTP on ONE port (8795), so tests use only 8794 (kokjip) and 8795.

The port tells HTTP from SMTP by who talks first: an HTTP client sends a request line at once; an SMTP
client waits for the server greeting. If nothing arrives within 0.25 s the connection is treated as SMTP.

Behaviour per route can be scripted: hub.plan('slack', ['500', 'timeout', 'slow', 'ok']) — one entry is
used per request, the last entry repeats. Everything received is kept in hub.calls[route].
Nothing here talks to the internet.
"""
import base64
import email
import email.policy
import json
import re
import select
import socket
import socketserver
import os
import threading
import time
from http.server import BaseHTTPRequestHandler

PORT = int(os.environ.get('KOKJIP_FAKE_PORT', '8795'))
KJ_PORT = int(os.environ.get('KOKJIP_TEST_PORT', '8794'))
DEMO_PAGE = b''   # set by browser tests


class Hub:
    def __init__(self):
        self.lock = threading.Lock()
        self.calls = {}
        self.plans = {}
        self.slow_s = 0.4
        self.timeout_s = 3.0
        self.pages = {}
        self.branches = set()         # fake GitHub: branches besides main

    def plan(self, route, steps):
        with self.lock:
            self.plans[route] = list(steps)

    def next_step(self, route):
        with self.lock:
            p = self.plans.get(route) or ['ok']
            return p.pop(0) if len(p) > 1 else p[0]

    def record(self, route, item):
        with self.lock:
            self.calls.setdefault(route, []).append(item)

    def got(self, route):
        with self.lock:
            return list(self.calls.get(route, []))

    def reset(self):
        with self.lock:
            self.calls.clear()
            self.plans.clear()
            self.branches = set()


class HTTPHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def _reply(self, code, body=b'{}', ctype='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def proxy(self, method):
        """/kokjip/<rest> → kokjip on 8794 /<rest> (the 'same host, path prefix' setup from docs/self-host.md)."""
        import http.client
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n) if n else None
        c = http.client.HTTPConnection('127.0.0.1', KJ_PORT, timeout=10)
        hd = {k: v for k, v in self.headers.items() if k.lower() not in ('connection', 'content-length')}
        hd['X-Forwarded-For'] = self.client_address[0]
        c.request(method, self.path[len('/kokjip'):] or '/', body=body, headers=hd)
        r = c.getresponse()
        data = r.read()
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in ('connection', 'content-length', 'transfer-encoding'):
                self.send_header(k, v)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        c.close()

    def do_GET(self):
        hub = self.server.hub
        if self.path.startswith('/kokjip/'):
            return self.proxy('GET')
        hub.record('get', {'path': self.path, 'headers': {k.lower(): v for k, v in self.headers.items()}})
        if self.path.startswith('/github/repos/') and '/issues' in self.path and '/contents/' not in self.path:
            items = [dict(json.loads(c['body']), number=i + 1, html_url=f'https://github.example.com/issues/{i + 1}')
                     for i, c in enumerate(hub.got('github'))]
            self._reply(200, json.dumps(list(reversed(items))).encode())
            return
        m = re.match(r'^/github/repos/[^/]+/[^/]+(/git/ref/heads/(.+))?$', self.path.split('?')[0])
        if m and not m.group(1):
            self._reply(200, json.dumps({'default_branch': 'main'}).encode())
            return
        if m:
            name = m.group(2)
            if name == 'main' or name in hub.branches:
                self._reply(200, json.dumps({'ref': f'refs/heads/{name}', 'object': {'sha': 'f' * 40}}).encode())
            else:
                self._reply(404, b'{"message":"Not Found"}')
            return
        page = hub.pages.get(self.path.split('?')[0])
        if page is not None:
            body, ctype = page if isinstance(page, tuple) else (page, 'text/html; charset=utf-8')
            self._reply(200, body, ctype)
            return
        if self.path.startswith('/github/repos/') and '/contents/' in self.path:
            path = self.path.split('/contents/', 1)[1].split('?')[0]
            self._reply(200, json.dumps({'html_url': f'https://github.example.com/blob/main/{path}'}).encode())
            return
        self._reply(404)

    def do_POST(self):
        if self.path.startswith('/kokjip/'):
            return self.proxy('POST')
        self.handle_write('POST')

    def do_PUT(self):
        self.handle_write('PUT')

    def handle_write(self, method):
        hub = self.server.hub
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n)
        p = self.path
        route = ('slack' if p.startswith('/slack') else 'github-upload' if '/contents/' in p else
                 'github-ref' if p.startswith('/github') and p.endswith('/git/refs') else
                 'github' if p.startswith('/github') else 'webhook' if p.startswith('/webhook') else
                 'kokbar' if p.startswith('/kokbar') else 'other')
        step = hub.next_step('github' if route in ('github-upload', 'github-ref') else route)
        if step == 'timeout':
            time.sleep(hub.timeout_s)
            try:
                self._reply(504)
            except OSError:
                pass
            return
        if step == 'slow':
            time.sleep(hub.slow_s)
        late = step == 'late'          # the work is done, but the answer comes after the client gave up
        if step.isdigit() and step != '200':
            self._reply(int(step), b'{"message":"fake error"}')
            return
        if route == 'kokbar' and self.headers.get('Origin') != 'http://localhost:3000':
            self._reply(403)
            return
        hub.record(route, {'method': method, 'path': p, 'headers': {k.lower(): v for k, v in self.headers.items()}, 'body': body})
        if late:
            time.sleep(hub.timeout_s)
        if route == 'github-ref':
            name = json.loads(body)['ref'].split('refs/heads/', 1)[1]
            if name in hub.branches:
                self._reply(422, b'{"message":"Reference already exists"}')
                return
            hub.branches.add(name)
            self._reply(201, body)
            return
        if route == 'github':
            num = len(hub.got('github'))
            self._reply(201, json.dumps({'html_url': f'https://github.example.com/issues/{num}', 'number': num}).encode())
        elif route == 'github-upload':
            path = p.split('/contents/', 1)[1]
            self._reply(201, json.dumps({'content': {'html_url': f'https://github.example.com/blob/main/{path}'}}).encode())
        elif route == 'slack':
            self._reply(200, b'ok', 'text/plain')
        else:
            self._reply(200, b'{"ok":true}')


def smtp_session(sock, hub):
    f = sock.makefile('rb')
    w = lambda s: sock.sendall((s + '\r\n').encode())  # noqa: E731
    step = hub.next_step('smtp')
    if step == 'timeout':
        time.sleep(hub.timeout_s)
        return
    if step.isdigit() and step != '200':
        w('421 4.3.0 fake: service not available')     # a temporary SMTP failure, like a busy relay
        return
    if step == 'slow':
        time.sleep(hub.slow_s)
    w('220 fake.smtp.example.com ESMTP')
    mail_from, rcpts = '', []
    while True:
        line = f.readline()
        if not line:
            return
        cmd = line.decode(errors='replace').strip()
        up = cmd.upper()
        if up.startswith('EHLO') or up.startswith('HELO'):
            sock.sendall(b'250-fake.smtp.example.com\r\n250-AUTH PLAIN LOGIN\r\n250 8BITMIME\r\n')
        elif up.startswith('AUTH'):
            w('235 2.7.0 ok')
        elif up.startswith('MAIL FROM'):
            mail_from = cmd[10:]
            w('250 ok')
        elif up.startswith('RCPT TO'):
            rcpts.append(cmd[8:])
            w('250 ok')
        elif up == 'DATA':
            w('354 go')
            data = []
            while True:
                ln = f.readline()
                if not ln or ln in (b'.\r\n', b'.\n'):
                    break
                data.append(ln[1:] if ln.startswith(b'..') else ln)
            raw = b''.join(data)
            msg = email.message_from_bytes(raw, policy=email.policy.default)
            hub.record('smtp', {'from': mail_from, 'to': rcpts, 'raw': raw, 'msg': msg})
            w('250 queued')
        elif up == 'QUIT':
            w('221 bye')
            return
        elif up == 'RSET' or up == 'NOOP':
            w('250 ok')
        else:
            w('502 not implemented')


class MuxHandler(socketserver.BaseRequestHandler):
    def handle(self):
        sock = self.request
        r, _, _ = select.select([sock], [], [], 0.25)
        if r:
            HTTPHandler(sock, self.client_address, self.server)
        else:
            try:
                smtp_session(sock, self.server.hub)
            except OSError:
                pass


class MuxServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start(port=PORT):
    hub = Hub()
    srv = MuxServer(('127.0.0.1', port), MuxHandler)
    srv.hub = hub
    threading.Thread(target=srv.serve_forever, kwargs={'poll_interval': 0.1}, daemon=True).start()
    return srv, hub


def stop(srv):
    srv.shutdown()
    srv.server_close()


def png_data_url(w=4, h=3, color=(200, 160, 90)):
    """A tiny real PNG as a data URL (no image libraries)."""
    import struct
    import zlib
    raw = b''.join(b'\x00' + bytes(color) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    return 'data:image/png;base64,' + base64.b64encode(png).decode()


def sock_free(port):
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', port))
        return True
    except OSError:
        return False
    finally:
        s.close()
