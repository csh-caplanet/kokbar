"""HTTP 서버 — 프로젝트마다 한 프로세스 · 한 포트. 콕바 · Atelier 는 여기에 라우트 모듈로 끼운다.

안전장치 (모든 요청):
  1. 127.0.0.1 에만 묶는다.
  2. Host 검사 — 127.0.0.1:<포트> · localhost:<포트> · [::1]:<포트> 밖은 403 (DNS 리바인딩 차단).
  3. Origin 이 붙어 오면 허용 목록(설정 kokbar.origins + 자기 자신) 안이어야 한다 — 밖이면 public 라우트 말고는 403.
  4. 라우트마다 auth: public(누구나) · origin(허용 출처 브라우저) · token(CLI — X-Devtools-Token) · origin_or_token.
     기록을 읽는 GET 도 origin 이상이다 (문의 글에 화면 주소 · 요청 전문이 있다).

라우트 모듈 규약 (atelier 등):
  모듈 파일에 register(app, cfg) 하나. 그 안에서 app.route(메서드, 패턴, 함수, auth=...) 로 붙인다.
  함수는 req(Request) 를 받아 Response 를 돌려주거나, req.stream(...) 으로 직접 흘리고 None 을 돌려준다.
  패턴의 {이름} 은 req.params['이름'] 으로 온다({이름*} 은 / 를 포함한 나머지 전부). 쓰기 뒤에는 app.bus.notify() 를 부른다.
  맞는 라우트가 없을 때 받을 함수는 app.set_fallback(fn) 하나 (Atelier 프록시). /__ 로 시작하는 주소 · /kokbar.js 는 넘기지 않는다.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import signal
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import util as import_util
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import kinds as kinds_mod
from . import link as link_mod
from .bus import Bus
from .config import module_path
from .store import Conflict, NotFound, StoreError, open_store

AUTHS = ('public', 'origin', 'token', 'origin_or_token')
NO_FALLBACK = ('/kokbar.js',)   # 막대 스크립트는 앱(프록시)에 넘기지 않는다 — 콕바 모듈이 꺼져 있으면 404 (2026-12-04 C13)


class HttpError(Exception):
    def __init__(self, status, reason, extra=None):
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.extra = extra or {}


class Response:
    def __init__(self, status=200, body=b'', ctype='application/json; charset=utf-8', headers=None):
        self.status = status
        self.body = body.encode('utf-8') if isinstance(body, str) else body
        self.ctype = ctype
        self.headers = headers or {}


def json_response(obj, status=200, headers=None):
    return Response(status, json.dumps(obj, ensure_ascii=False), 'application/json; charset=utf-8', headers)


# ── 캐시 (서버 메모리) ─────────────────────────────────────
class Cache:
    """파일은 (mtime, 크기) 가 같으면 메모리에서, 값은 version(보통 버스 seq)이 같으면 메모리에서 준다."""

    def __init__(self, max_items=256):
        self._d = {}
        self._lock = threading.Lock()
        self.max_items = max_items

    def _put(self, key, val):
        with self._lock:
            if len(self._d) >= self.max_items:
                self._d.pop(next(iter(self._d)))
            self._d[key] = val

    def file(self, path):
        p = Path(path)
        st = p.stat()
        ver = (st.st_mtime_ns, st.st_size)
        hit = self._d.get(('file', str(p)))
        if hit and hit[0] == ver:
            return hit[1], hit[2]
        body = p.read_bytes()
        etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
        self._put(('file', str(p)), (ver, etag, body))
        return etag, body

    def memo(self, key, version, producer):
        hit = self._d.get(('memo', key))
        if hit and hit[0] == version:
            return hit[1], hit[2]
        body = producer()
        body = body.encode('utf-8') if isinstance(body, str) else body
        etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
        self._put(('memo', key), (version, etag, body))
        return etag, body


# ── 요청 ─────────────────────────────────────────────────
class Request:
    def __init__(self, h, app, params, query):
        self.h = h
        self.app = app
        self.method = h.command
        self.path = urlsplit(h.path).path
        self.params = params
        self.query = query
        self.headers = h.headers
        self._body = None

    @property
    def origin(self):
        return self.headers.get('Origin') or ''

    def body(self):
        if self._body is None:
            try:
                n = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                raise HttpError(400, 'length')
            if n > self.app.max_body:
                raise HttpError(413, 'too-large')
            self._body = self.h.rfile.read(n) if n else b''
        return self._body

    def json(self):
        raw = self.body()
        try:
            v = json.loads(raw or b'{}')
        except ValueError:
            raise HttpError(400, 'json')
        if not isinstance(v, dict):
            raise HttpError(400, 'shape')
        return v

    def cached(self, etag, body, ctype):
        """ETag/304 — 브라우저는 매번 묻고(no-cache), 같으면 본문 없이 304."""
        hdr = {'ETag': etag, 'Cache-Control': 'no-cache'}
        inm = self.headers.get('If-None-Match', '')
        if etag in [x.strip() for x in inm.split(',')]:
            return Response(304, b'', ctype, hdr)
        return Response(200, body, ctype, hdr)

    def stream(self, ctype, extra=None):
        """흘려 보내기 시작 — 헤더를 쓰고 쓰기 함수를 돌려준다. 끊기면 BrokenPipeError / ConnectionResetError."""
        h = self.h
        h.send_response(200)
        h.send_header('Content-Type', ctype)
        h.send_header('Cache-Control', 'no-store')
        h.send_header('X-Accel-Buffering', 'no')
        for k, v in (extra or {}).items():
            h.send_header(k, v)
        h.cors_headers()
        h.end_headers()
        h.close_connection = True

        def write(text):
            h.wfile.write(text.encode('utf-8') if isinstance(text, str) else text)
            h.wfile.flush()
        return write


class Route:
    def __init__(self, method, pattern, fn, auth, module):
        if auth not in AUTHS:
            raise ValueError(f'auth 는 {AUTHS} 중 하나: {auth}')
        self.method = method.upper()
        self.pattern = pattern
        rx = re.sub(r'\\\{(\w+)\\\*\\\}', r'(?P<\1>.+)', re.escape(pattern))   # {이름*} = 나머지 경로 전부 (/ 포함)
        self.rx = re.compile('^' + re.sub(r'\\\{(\w+)\\\}', r'(?P<\1>[^/]+)', rx) + '$')
        self.fn = fn
        self.auth = auth
        self.module = module


# ── 앱 ───────────────────────────────────────────────────
class App:
    def __init__(self, cfg, store, bus, out=None):
        self.cfg = cfg
        self.store = store
        self.bus = bus
        self.out = out or sys.stdout
        self.routes = []
        self.cache = Cache()
        self.token = ensure_token(cfg)
        self.kinds = kinds_mod.load(cfg.kinds_path)
        self.max_body = int(float(cfg.section('kokbar').get('max_body_mb') or 20) * 1024 * 1024)
        self.stopping = False
        self.modules = {}
        self.fallback = None
        self._module = 'core'
        # 연동 (2026-12-04) — 실행 파일 · ping 에 싣는 값. 모듈이 register 안에서 caps 에 더한다 (예: atelier v1 → 'ask')
        self.nonce = secrets.token_hex(12)
        self.caps = ['events']
        self.run = None                           # 켜진 뒤 data/run.json 에 쓴 값
        self.set_ports([cfg.port])
        from . import sse
        self.route('GET', '/__hub/ping', self._ping, auth='public')
        self.route('GET', '/__hub/stats', self._stats, auth='origin_or_token')
        sse.register(self)

    def set_ports(self, ports):
        self.ports = [p for p in ports if p]
        self.hosts = {f'{h}:{p}' for p in self.ports for h in ('127.0.0.1', 'localhost', '[::1]')}
        own = [o for p in self.ports for o in self.cfg.own_origins(p)]
        self.origins = tuple(dict.fromkeys(self.cfg.origins + own))

    def route(self, method, pattern, fn, auth='origin'):
        self.routes.append(Route(method, pattern, fn, auth, self._module))

    def set_fallback(self, fn, auth='public'):
        """맞는 라우트가 없을 때 받을 함수 하나 (Atelier 의 프록시). /__ 로 시작하는 주소는 넘기지 않는다(허브 내부)."""
        self.fallback = Route('*', '/{path*}', fn, auth, self._module)

    def load_modules(self):
        """설정 hub.modules (+ atelier.enabled) 의 모듈을 불러 register(app, cfg) 를 부른다.
        이름 → config.module_path (kokbar → kokbar/hub/routes.py, 그 밖 <forge 폴더>/<이름>/routes.py) · '.py' 로 끝나면 .devtools 기준 경로(프로젝트 adapters.py 등)."""
        names = list(self.cfg.modules)
        adapter = self.cfg.section('atelier').get('adapter') or self.cfg.section('hub').get('adapter')
        if adapter:
            names.append(str(adapter))
        for name in names:
            path = self.cfg.resolve(name) if name.endswith('.py') else module_path(name)
            if not path.is_file():
                raise RuntimeError(f'라우트 모듈이 없다: {name} ({path})')
            spec = import_util.spec_from_file_location(f'devtools_mod_{Path(name).stem}_{len(self.modules)}', path)
            mod = import_util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, 'register'):
                raise RuntimeError(f'{path} 에 register(app, cfg) 가 없다')
            self._module = name
            try:
                mod.register(self, self.cfg)
            finally:
                self._module = 'core'
            self.modules[name] = mod
        if 'atelier' in self.modules and 'cards' not in self.caps:
            self.caps.append('cards')
        self._wrap_legacy_ping()

    def _wrap_legacy_ping(self):
        """허브 포크의 옛 /ping (kokbar/hub/routes.py, 얼림) 응답에 role · server 를 덧붙인다 —
        콕바 1.0 막대 · Atelier 가 「이 포트는 콕바 수신기가 아니라 Atelier 허브」 를 가른다 (a2-link.md 3번)."""
        for r in self.routes:
            if r.method == 'GET' and r.pattern == '/ping' and not getattr(r.fn, '_role_wrapped', False):
                inner = r.fn

                def fn(req, inner=inner):
                    resp = inner(req)
                    if resp is None or resp.status != 200 or 'json' not in resp.ctype:
                        return resp
                    try:
                        d = json.loads(resp.body)
                    except ValueError:
                        return resp
                    if isinstance(d, dict):
                        d.update(role='atelier-hub', server='devhub')
                        return json_response(d, resp.status, resp.headers)
                    return resp
                fn._role_wrapped = True
                r.fn = fn

    def run_info(self, port):
        return {'tool': 'atelier', 'version': link_mod.atelier_version(), 'link': link_mod.LINK, 'port': port, 'pid': os.getpid(),
                'project': self.cfg.project, 'nonce': self.nonce, 'started': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                'caps': list(self.caps), 'board': str(self.cfg.section('atelier').get('board') or self.cfg.project or 'default'),
                'modules': list(self.modules)}

    def match(self, method, path):
        allowed = False
        for r in self.routes:
            m = r.rx.match(path)
            if not m:
                continue
            if r.method == method or (method == 'HEAD' and r.method == 'GET'):
                return r, m.groupdict()
            allowed = True
        if self.fallback and not path.startswith('/__') and path not in NO_FALLBACK:
            return self.fallback, {'path': path.lstrip('/')}
        raise HttpError(405 if allowed else 404, 'method' if allowed else 'no-route')

    def log(self, line):
        try:
            self.out.write(line + '\n')
            self.out.flush()
        except (OSError, ValueError):
            pass

    # ── 코어 라우트 ─────────────────────────────────────
    def _ping(self, req):
        push = self.cfg.section('push')
        return json_response({'ok': True, 'tool': 'kokbar', 'hub': 'devhub', 'v': 2, 'project': self.cfg.project,
                              'link': link_mod.LINK, 'nonce': self.nonce, 'caps': list(self.caps),
                              'seq': self.bus.seq, 'store': self.store.backend, 'modules': list(self.modules),
                              'push': {'transport': push.get('transport'), 'poll_ms': push.get('poll_ms')}})

    def _stats(self, req):
        by = req.query.get('by') or 'day'
        if by not in ('day', 'kind', 'status'):
            raise HttpError(400, 'by')
        return json_response({'ok': True, 'by': by, 'rows': self.store.stats(by), 'counts': self.store.ask_counts(self.kinds.kinds)})


def ensure_token(cfg):
    """.devtools/token — 없으면 만든다(0600). CLI 가 X-Devtools-Token 으로 보낸다."""
    p = Path(cfg.token_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as f:
                f.write(secrets.token_hex(24) + '\n')
        except FileExistsError:
            pass
    if p.stat().st_mode & 0o077:
        os.chmod(p, 0o600)
    return p.read_text().strip()


# ── 요청 처리기 ──────────────────────────────────────────
def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'devhub/1'
        protocol_version = 'HTTP/1.0'

        def log_message(self, fmt, *args):
            pass

        def _origin_ok(self):
            o = self.headers.get('Origin')
            return bool(o) and o in app.origins

        def cors_headers(self):
            if self._origin_ok():
                self.send_header('Access-Control-Allow-Origin', self.headers['Origin'])
                self.send_header('Access-Control-Expose-Headers', 'ETag')
                self.send_header('Vary', 'Origin')

        def _send(self, resp):
            self.send_response(resp.status)
            self.cors_headers()
            if resp.status != 304:
                self.send_header('Content-Type', resp.ctype)
                self.send_header('Content-Length', str(len(resp.body)))
            for k, v in resp.headers.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != 'HEAD' and resp.status != 304:
                self.wfile.write(resp.body)

        def _err(self, status, reason, extra=None):
            self._send(json_response(dict({'ok': False, 'reason': reason}, **(extra or {})), status))

        def do_OPTIONS(self):
            if self.headers.get('Host', '') not in app.hosts or not self._origin_ok():
                return self._err(403, 'origin')
            self.send_response(204)
            self.cors_headers()
            self.send_header('Access-Control-Allow-Methods', 'GET, POST')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, Last-Event-ID')
            self.send_header('Access-Control-Max-Age', '600')
            if self.headers.get('Access-Control-Request-Private-Network'):
                self.send_header('Access-Control-Allow-Private-Network', 'true')
            self.end_headers()

        def do_GET(self):
            self._dispatch()

        def do_HEAD(self):
            self._dispatch()

        def do_POST(self):
            self._dispatch()

        def do_PUT(self):
            self._dispatch()

        def do_PATCH(self):
            self._dispatch()

        def do_DELETE(self):
            self._dispatch()

        def _dispatch(self):
            try:
                if self.headers.get('Host', '') not in app.hosts:
                    return self._err(403, 'host')
                u = urlsplit(self.path)
                query = {k: v[-1] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
                route, params = app.match(self.command, u.path)
                origin = self.headers.get('Origin')
                origin_ok = self._origin_ok()
                same = self.headers.get('Sec-Fetch-Site') == 'same-origin'
                tok = self.headers.get('X-Devtools-Token', '')
                token_ok = bool(tok) and hmac.compare_digest(tok, app.token)
                if route.auth != 'public':
                    if origin and not origin_ok:
                        return self._err(403, 'origin')
                    if route.auth == 'token' and not token_ok:
                        return self._err(401, 'token')
                    if route.auth == 'origin' and not (origin_ok or same):
                        return self._err(403, 'origin')
                    if route.auth == 'origin_or_token' and not (origin_ok or same or token_ok):
                        return self._err(403, 'origin')
                resp = route.fn(Request(self, app, params, query))
                if resp is not None:
                    self._send(resp)
            except HttpError as e:
                self._safe_err(e.status, e.reason, e.extra)
            except Conflict as e:
                a = e.ask or {}
                extra = dict({'status': a.get('status'), 'by': a.get('claimed_by')}, **(getattr(e, 'extra', None) or {}))
                self._safe_err(409, getattr(e, 'reason', 'conflict'), dict(extra, message=str(e)))
            except NotFound as e:
                self._safe_err(404, 'not-found', {'message': str(e)})
            except StoreError as e:
                sys.stderr.write(f'저장 실패: {e}\n')
                self._safe_err(503, 'store', {'message': str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:   # noqa: BLE001
                traceback.print_exc()
                self._safe_err(500, 'server')

        def _safe_err(self, status, reason, extra=None):
            try:
                self._err(status, reason, extra)
            except (OSError, ValueError):
                pass

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64


class PortBusy(Exception):
    pass


class Hub:
    """저장소 · 버스 · 앱 · 서버를 한 번에 켠다. serve 명령과 시험이 같이 쓴다."""

    def __init__(self, cfg, port=None, out=None, export=True, announce=True, run_file=True):
        self.cfg = cfg
        self.run_file = link_mod.run_path(cfg) if run_file else None
        self.port = cfg.port if port is None else port
        self.out = out or sys.stdout
        self.store = open_store(cfg)
        self.bus = Bus(self.store)
        self.app = App(cfg, self.store, self.bus, self.out)
        self.app.load_modules()
        self.servers = []
        self.exporter = None
        if export and cfg.md_export:
            from .export_md import MdExporter
            self.exporter = MdExporter(self.store, cfg.md_export, project=cfg.project)
            self.bus.listeners.append(self.exporter.on_change)
        if announce:
            self.bus.listeners.append(self._announce)

    def _announce(self, old, new):
        """새 문의를 stdout 에 `ASK {json}` 한 줄로 (옛 수신기와 같은 규격) + data/asks.log 에도."""
        from .sse import ask_line
        lines = []
        for ev in self.store.events_since(old, max(1, new - old), types=['ask.created']):
            a = self.store.get_ask(ev['ref_id'])
            if a:
                lines.append('ASK ' + json.dumps(ask_line(a), ensure_ascii=False))
        if not lines:
            return
        for ln in lines:
            self.app.log(ln)
        try:
            with open(Path(self.cfg.data_dir) / 'asks.log', 'a', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
        except OSError as e:
            sys.stderr.write(f'asks.log 에 쓰지 못했다: {e}\n')

    def bind(self):
        ports = [self.port]
        legacy = int(self.cfg.section('kokbar').get('legacy_port') or 0)
        if legacy:
            ports.append(legacy)
        bound = []
        try:
            for p in ports:
                srv = Server(('127.0.0.1', p), make_handler(self.app))
                self.servers.append(srv)
                bound.append(srv.server_address[1])
        except OSError as e:
            for s in self.servers:
                s.server_close()
            self.servers = []
            raise PortBusy(f'포트 {p} 를 잡지 못했다 ({e.strerror}) — 이미 켜진 허브가 있는지 kb doctor 로 본다')
        self.port = bound[0]
        self.app.set_ports(bound)
        return bound

    def _write_run(self):
        """data/run.json — 포트를 잡은 뒤에 쓴다 (a2-link.md 3번). 못 쓰면 경고만 (허브는 돈다)."""
        if not self.run_file:
            return
        self.app.run = self.app.run_info(self.port)
        try:
            link_mod.write_run(self.run_file, self.app.run)
        except OSError as e:
            sys.stderr.write(f'실행 파일을 쓰지 못했다 ({self.run_file}): {e}\n')

    def _remove_run(self):
        if self.run_file and self.app.run:
            link_mod.remove_run(self.run_file, self.app.nonce)

    def start(self):
        """뒤에서 돈다 (시험용). serve_forever() 는 앞에서."""
        if not self.servers:
            self.bind()
        self.bus.start()
        for s in self.servers:
            threading.Thread(target=s.serve_forever, kwargs={'poll_interval': 0.2}, daemon=True).start()
        self._write_run()
        return self

    def stop(self):
        self.app.stopping = True
        self.bus.close()
        for s in self.servers:
            s.shutdown()
            s.server_close()
        if self.exporter:
            self.exporter.close()
        self._remove_run()
        time.sleep(0.05)   # 깨운 흘림 스레드들이 빠져나갈 틈
        self.store.close()

    def serve_forever(self):
        bound = self.bind() if not self.servers else [s.server_address[1] for s in self.servers]
        self.bus.start()
        for s in self.servers[1:]:
            threading.Thread(target=s.serve_forever, daemon=True).start()
        if self.exporter:
            self.exporter.poke()
        self._write_run()
        c = self.cfg
        self.app.log(f'READY http://127.0.0.1:{bound[0]} · 프로젝트 {c.project or "-"} · 저장 {self.store.backend} · '
                     f'모듈 {", ".join(self.app.modules) or "-"} · 허용 {", ".join(c.origins) or "(자기 자신만)"}'
                     + (f' · 옛 포트 {bound[1]}' if len(bound) > 1 else ''))
        for w in c.warnings:
            self.app.log('WARN ' + w)

        def stop(signum, frame):
            threading.Thread(target=self.servers[0].shutdown, daemon=True).start()
        signal.signal(signal.SIGTERM, stop)
        try:
            self.servers[0].serve_forever(poll_interval=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            self.app.stopping = True
            self.bus.close()
            for s in self.servers:
                s.server_close()
            if self.exporter:
                self.exporter.close()
            self._remove_run()
            self.app.log('STOP')
