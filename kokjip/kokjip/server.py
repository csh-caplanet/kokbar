"""HTTP relay: widget → kokjip serve → destinations.

Routes
  GET  /kokjip.js                      the widget (public)
  OPTIONS/POST /api/reports            a report from an allowed origin + public key
  GET  /i/<yyyy-mm>/<file>?s=<sig>     an image, only with a valid signature
  GET  /inbox                          inbox page (static; data needs the token)
  GET  /inbox/api/reports              list   (Authorization: Bearer <token>)
  GET  /inbox/api/reports/<id>         one report
  POST /inbox/api/reports/<id>/status  {status: new|seen|done}
  POST /inbox/api/reports/<id>/retry   {dest?}
  GET  /s/<id>?e=&s=                   the client's status page (signed link, R2-2)
  POST /s/<id>/reply                   the client's answer / 「아직 안 됨」 (form from that page, R2-3)
  GET  /s/<id>/pins?e=&s=              pins of a report for the widget to draw again (own signature, R2-12)
  GET|POST /inbox/api/public-status    Atelier public-status rows in (token) · GET gives the cursor
  GET  /health
"""
import collections
import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import math
import os
import socket
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, intake, status as status_page
from .config import PUBLIC_STATES
from .config import is_loopback
from .queue import Deliverer
from .store import MIME, Store, StoreError

HERE = os.path.dirname(os.path.abspath(__file__))
WIDGET = os.path.join(os.path.dirname(HERE), 'widget', 'kokjip.js')
INBOX = os.path.join(HERE, 'inbox.html')
STATUSES = ('new', 'seen', 'done')
MIN_TOKEN = 24


def rate_ip(ip):
    """Bucket for rate limits: IPv4 as is, IPv6 by /64 (one customer line usually owns a whole /64)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if a.version == 6:
        if a.ipv4_mapped:
            return str(a.ipv4_mapped)
        return str(ipaddress.ip_network(f'{a}/64', strict=False))
    return str(a)


def strict_json(raw):
    """json.loads that refuses NaN / Infinity (they are not JSON and break browsers and webhook receivers)."""
    def bad(c):
        raise ValueError(f'non-finite number {c}')

    def num_int(v):                     # no number in a report needs more than 15 digits; 400 digits would stall int()
        if len(v.lstrip('-')) > 15:
            raise ValueError('integer too long')
        return int(v)

    def num_float(v):
        if len(v) > 40:
            raise ValueError('number too long')
        f = float(v)
        if not math.isfinite(f):        # 1e999 → inf
            raise ValueError('non-finite number')
        return f
    return json.loads(raw, parse_constant=bad, parse_int=num_int, parse_float=num_float)


class Limiter:
    """Sliding windows in memory. Keys: ('k', ip, key) and ('ip', ip)."""
    def __init__(self):
        self.hits = collections.defaultdict(collections.deque)
        self.lock = threading.Lock()
        self.last_sweep = time.time()

    def allow(self, rules, now=None):
        """rules: [(bucket, limit, window_s)]. All must pass; a refused request is not counted."""
        now = now or time.time()
        with self.lock:
            for bucket, limit, window in rules:
                q = self.hits[bucket]
                while q and q[0] <= now - window:
                    q.popleft()
                if limit and len(q) >= limit:
                    return int(q[0] + window - now) + 1
            for bucket, _, _ in rules:
                self.hits[bucket].append(now)
            if now - self.last_sweep > 300:
                for k in [k for k, q in self.hits.items() if not q or q[-1] < now - 3600]:
                    del self.hits[k]
                self.last_sweep = now
        return 0

    def blocked(self, bucket, limit, window, now=None):
        """Seconds to wait if the bucket is already full; does not count anything."""
        now = now or time.time()
        with self.lock:
            q = self.hits.get(bucket)
            while q and q[0] <= now - window:
                q.popleft()
            return int(q[0] + window - now) + 1 if q and len(q) >= limit else 0


class App:
    def __init__(self, cfg, log=None):
        self.cfg = cfg
        self.log = log or (lambda m: sys.stderr.write(m + '\n'))
        secret = os.environ.get(cfg.server['secret_env'], '') if cfg.server['secret_env'] else ''
        self.store = Store(cfg.data_dir, secret)
        self.deliverer = Deliverer(cfg, self.store, self.log)
        self.limiter = Limiter()
        self.hosts = cfg.allowed_hosts()
        self.origins = set(cfg.all_origins())
        self.stats = collections.Counter()
        tok_env = cfg.server['inbox_token_env']
        self.inbox_token = os.environ.get(tok_env, '') if tok_env else ''
        if self.inbox_token and len(self.inbox_token) < MIN_TOKEN:
            self.log(f'kokjip: {tok_env} is shorter than {MIN_TOKEN} characters — /inbox stays OFF until it is longer')
            self.inbox_token = ''
        self._widget = None
        self.requeue_orphans()
        self._watch = None
        self.stopping = threading.Event()

    # --- R2: client status
    def status_ttl(self):
        return float(self.cfg.server['status_ttl_days']) * 86400

    def status_url(self, rid):
        e, sig = self.store.status_query(rid, self.status_ttl())
        return f'{self.cfg.base_url()}/s/{rid}?e={e}&s={sig}'

    def pins_href(self, r):
        url = (r.get('page') or {}).get('url') or ''
        if not url or not r.get('pins'):
            return ''
        e, sig = self.store.status_query(r['id'], self.status_ttl(), 'pins')
        return url.split('#', 1)[0] + f"#kokjip-pins={r['id']}.{e}.{sig}"

    def import_public(self, rows):
        """Atelier public-status.jsonl rows (card-format.md). Rows at or below the cursor are skipped; a row for an
        unknown report or with an unknown status only moves the cursor. Returns (imported, skipped)."""
        good = []
        for row in rows if isinstance(rows, list) else []:
            seq = row.get('seq') if isinstance(row, dict) else None
            if isinstance(seq, int) and not isinstance(seq, bool) and 0 < seq < 10 ** 15:
                good.append(row)
        imported = skipped = 0
        with self.store.lock:
            for row in sorted(good, key=lambda r: r['seq']):
                if row['seq'] <= self.store.public_seq:
                    continue
                rid = str(row.get('report') or '')
                if not rid and str(row.get('card') or '').lower().startswith('kj-'):
                    rid = str(row['card'])[3:]
                r = self.store.get(rid)
                public = row.get('public')
                at = intake.s(row.get('at'), 40)
                bundle = intake.s(row.get('bundle'), 80)
                if not r or public not in PUBLIC_STATES:
                    self.store.add_public('', '', row['seq'], at, '')
                    skipped += 1
                    continue
                before = self.store.public_of(rid) if self.store.public.get(rid) else None
                self.store.add_public(rid, public, row['seq'], at, bundle)
                imported += 1
                if public != before:
                    self.notify(r, public, row['seq'])
        if imported:
            self.deliverer.kick()
        return imported, skipped

    def notify(self, r, public, seq):
        project = self.cfg.project_for(r.get('key', ''))
        n = project and project.get('notify')
        if not n or public not in n['on'] or not (r.get('contact') or {}).get('email'):
            return
        url = self.status_url(r['id']) if project.get('status_page') else ''
        self.store.add_job(r['id'], f"{n['dest']}~notify~{seq}",
                           {'kind': 'notify', 'public': public, 'lang': project.get('lang', 'ko'), 'url': url})

    def watch_public_file(self):
        path = self.cfg.server.get('public_status_file') or ''
        if not path:
            return
        path = self.cfg.resolve(path)

        def loop():
            seen = None
            while not self.stopping.wait(1.0):
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                sig = (st.st_mtime_ns, st.st_size)
                if sig == seen:
                    continue
                seen = sig
                rows = []
                try:
                    with open(path, encoding='utf-8') as f:
                        for line in f:
                            try:
                                v = strict_json(line.encode()) if line.strip() else None
                            except ValueError:
                                continue
                            if isinstance(v, dict) and isinstance(v.get('seq'), int) and v['seq'] > self.store.public_seq:
                                rows.append(v)
                    if rows:
                        self.import_public(rows)
                except Exception as e:  # noqa: BLE001 — a bad file must not stop the relay
                    self.log(f'kokjip: public status file: {e}')
        self._watch = threading.Thread(target=loop, name='kokjip-public-status', daemon=True)
        self._watch.start()

    def requeue_orphans(self):
        """A crash between writing the report and its delivery records leaves some or all of them out: queue those again.
        Reports list their destinations (`dests`); older ones without the list are requeued only when they have none."""
        for rid, d in self.store.missing():
            if d in self.cfg.destinations:
                self.store.delivery_event(rid, d, 'pending', attempts=0, next_at=0.0)
        for rid in self.store.orphans():
            r = self.store.get(rid)
            if r.get('dests') is not None:
                continue
            project = self.cfg.project_for(r.get('key', ''))
            if not project:
                continue
            for d in project['send_to']:
                if r.get('mode') in self.cfg.destinations[d]['modes']:
                    self.store.delivery_event(rid, d, 'pending', attempts=0, next_at=0.0)

    def widget(self):
        st = os.stat(WIDGET)
        if not self._widget or self._widget[0] != st.st_mtime:
            with open(WIDGET, 'rb') as f:
                raw = f.read()
            self._widget = (st.st_mtime, raw, '"' + hashlib.sha256(raw).hexdigest()[:20] + '"')
        return self._widget[1], self._widget[2]

    INBOX_LINK_S = 12 * 3600       # fresh on every inbox request, independent of image_ttl_days

    def image_ttl_s(self):
        return float(self.cfg.server['image_ttl_days']) * 86400

    def image_urls(self, report, base=''):
        """Links for /inbox: made fresh on each authorised request, so the token holder can always see the picture."""
        return [self.store.link(base, rel, self.INBOX_LINK_S) for rel in report.get('images', [])]


class Handler(BaseHTTPRequestHandler):
    timeout = 15                 # replaced per connection by server.read_timeout_s in setup()
    server_version = 'kokjip'
    sys_version = ''
    protocol_version = 'HTTP/1.1'

    @property
    def app(self):
        return self.server.app

    def setup(self):
        # every read on this connection (request line, headers, body) gives up after read_timeout_s
        self.timeout = float(self.server.app.cfg.server['read_timeout_s'])
        super().setup()

    def handle_one_request(self):
        # request line + headers must all arrive within header_deadline_s (each read alone may take read_timeout_s;
        # a client sending one byte every 14 s would otherwise hold the thread for ever). The watchdog cuts the socket.
        self.server.watch_start(self.connection, float(self.app.cfg.server['header_deadline_s']))
        self._client_slot = None
        try:
            super().handle_one_request()
        except (TimeoutError, socket.timeout, OSError):
            self.close_connection = True
        finally:
            self.server.watch_stop(self.connection)
            if self._client_slot:
                self.server.release_client(self._client_slot)
                self._client_slot = None

    def parse_request(self):
        ok = super().parse_request()
        self.server.watch_stop(self.connection)
        if not ok:
            return False
        s = self.app.cfg.server
        if s['trust_proxy'] and self.client_address[0] in s['trusted_proxies']:
            # behind the proxy every connection comes from the proxy: count requests in progress per real client
            ip = rate_ip(self.client_ip())
            if not self.server.take_client(ip):
                self.close_connection = True
                self.app.stats['busy'] += 1
                self.send(503, b'{"ok":false,"reason":"busy"}', headers=(('Retry-After', '5'),))
                return False
            self._client_slot = ip
        return True

    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------------------- helpers
    def client_ip(self):
        peer = self.client_address[0]
        s = self.app.cfg.server
        if s['trust_proxy'] and peer in s['trusted_proxies']:
            chain = [x.strip() for x in self.headers.get('X-Forwarded-For', '').split(',') if x.strip()]
            for ip in reversed(chain):
                if ip not in s['trusted_proxies']:
                    return ip
        return peer

    def send(self, code, body=b'', ctype='application/json; charset=utf-8', headers=(), cors=None):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        if cors:
            self.send_header('Access-Control-Allow-Origin', cors)
            self.send_header('Vary', 'Origin')
        for k, v in headers:
            self.send_header(k, v)
        if self.close_connection:
            self.send_header('Connection', 'close')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def json(self, code, obj, cors=None, headers=()):
        self.send(code, json.dumps(obj, ensure_ascii=False, allow_nan=False).encode(), cors=cors, headers=headers)

    def host_ok(self):
        h = (self.headers.get('Host') or '').lower()
        if h in self.app.hosts:
            return True
        self.send(421, b'{"ok":false,"reason":"host"}')
        return False

    def read_json(self, limit):
        if self.headers.get('Transfer-Encoding', '').lower() == 'chunked':
            raise intake.Refused(411, 'length-required')
        try:
            n = int(self.headers.get('Content-Length', ''))
        except ValueError:
            raise intake.Refused(411, 'length-required')
        if n < 0:
            raise intake.Refused(400, 'length')
        if n > limit:
            # Read and drop the body (up to a cap) so the client sees a clean 413 instead of a reset connection
            self.close_connection = True
            left = min(n, max(limit * 2, 32 * 1024 * 1024))
            self.connection.settimeout(10)
            until = time.monotonic() + float(self.app.cfg.server['body_deadline_s'])
            try:
                while left > 0 and time.monotonic() < until:
                    chunk = self.rfile.read(min(left, 256 * 1024))
                    if not chunk:
                        break
                    left -= len(chunk)
            except OSError:
                pass
            raise intake.Refused(413, 'too-large')
        deadline = time.monotonic() + float(self.app.cfg.server['body_deadline_s'])
        parts, left = [], n
        try:
            while left > 0:
                if time.monotonic() > deadline:
                    raise TimeoutError
                chunk = self.rfile.read1(min(left, 256 * 1024))
                if not chunk:
                    raise intake.Refused(400, 'short-body')
                parts.append(chunk)
                left -= len(chunk)
        except (TimeoutError, socket.timeout):
            self.close_connection = True
            raise intake.Refused(408, 'timeout')
        try:
            return strict_json(b''.join(parts) or b'{}')
        except ValueError:
            raise intake.Refused(400, 'json')

    def path_parts(self):
        u = urllib.parse.urlsplit(self.path)
        return u.path, dict(urllib.parse.parse_qsl(u.query))

    # ------------------------------------------------------------- routes
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.host_ok():
            return
        path, q = self.path_parts()
        if path == '/kokjip.js':
            raw, etag = self.app.widget()
            if self.headers.get('If-None-Match') == etag:
                self.send(304, b'', headers=[('ETag', etag)])
                return
            self.send(200, raw, 'application/javascript; charset=utf-8',
                      [('ETag', etag), ('Cache-Control', 'public, max-age=300'), ('Cross-Origin-Resource-Policy', 'cross-origin')])
        elif path == '/health':
            self.json(200, {'ok': True, 'tool': 'kokjip', 'v': __version__})
        elif path.startswith('/i/'):
            self.image(path, q)
        elif path in ('/inbox', '/inbox/'):
            if not self.app.inbox_token:
                self.send(503, 'inbox is off — set the inbox token env var'.encode(), 'text/plain; charset=utf-8')
                return
            with open(INBOX, 'rb') as f:
                self.send(200, f.read(), 'text/html; charset=utf-8', [
                    ('Content-Security-Policy', "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; "
                                                "script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"),
                    ('X-Frame-Options', 'DENY'), ('Cache-Control', 'no-store')])
        elif path.startswith('/inbox/api/'):
            self.inbox_api('GET', path, q)
        elif path.startswith('/s/'):
            self.status_get(path, q)
        elif path == '/':
            self.send(200, b'kokjip relay. Widget: /kokjip.js  Inbox: /inbox\n', 'text/plain; charset=utf-8')
        else:
            self.send(404, b'{"ok":false,"reason":"not-found"}')

    def do_OPTIONS(self):
        if not self.host_ok():
            return
        path, _ = self.path_parts()
        origin = self.headers.get('Origin', '')
        if path != '/api/reports' or origin not in self.app.origins:
            self.send(403, b'{"ok":false,"reason":"origin"}')
            return
        self.send(204, b'', headers=[('Access-Control-Allow-Methods', 'POST'),
                                     ('Access-Control-Allow-Headers', 'Content-Type'),
                                     ('Access-Control-Max-Age', '600')], cors=origin)

    def do_POST(self):
        self.close_connection = True      # a refused request may leave its body unread — never reuse the connection
        if not self.host_ok():
            return
        path, q = self.path_parts()
        if path == '/api/reports':
            self.report()
        elif path.startswith('/inbox/api/'):
            self.inbox_api('POST', path, q)
        elif path.startswith('/s/') and path.endswith('/reply'):
            self.status_reply(path, q)
        else:
            self.send(404, b'{"ok":false,"reason":"not-found"}')

    # ------------------------------------------------------------- report intake
    def report(self):
        app, lim = self.app, self.app.cfg.limits
        origin = self.headers.get('Origin', '')
        cors = origin if origin in app.origins else None
        ip = rate_ip(self.client_ip())
        try:
            if not cors:
                raise intake.Refused(403, 'origin')
            wait = app.limiter.allow([(('ip', ip), int(lim['ip_per_minute']), 60)])
            if wait:
                app.stats['rate'] += 1
                self.json(429, {'ok': False, 'reason': 'rate'}, cors, [('Retry-After', str(wait))])
                return
            body = self.read_json(int(lim['max_body_mb'] * 1024 * 1024))
            if not isinstance(body, dict):
                raise intake.Refused(400, 'shape')
            project = app.cfg.project_for(str(body.get('key', '')))
            if not project:
                raise intake.Refused(403, 'key')
            if origin not in project['origins']:
                raise intake.Refused(403, 'origin')
            today = dt.date.today().isoformat()          # the relay's own date; both ends are whole days
            if project['accept_until'] and today > project['accept_until']:
                self.json(403, {'ok': False, 'reason': 'closed', 'until': project['accept_until']}, cors)
                app.stats['closed'] += 1
                return
            if project['accept_from'] and today < project['accept_from']:
                self.json(403, {'ok': False, 'reason': 'not-open', 'from': project['accept_from']}, cors)
                app.stats['not-open'] += 1
                return
            wait = app.limiter.allow([(('k', ip, project['key']), int(lim['per_minute']), 60),
                                      (('kh', ip, project['key']), int(lim['per_hour']), 3600)])
            if wait:
                app.stats['rate'] += 1
                self.json(429, {'ok': False, 'reason': 'rate'}, cors, [('Retry-After', str(wait))])
                return
            if str(body.get('website') or '').strip():          # honeypot: look normal, keep nothing
                app.stats['honeypot'] += 1
                self.json(200, {'ok': True, 'id': app.store.new_id()}, cors)
                return
            if project.get('turnstile_secret_env'):
                from .turnstile import verify
                if not verify(app.cfg, project, str(body.get('turnstile') or ''), ip):
                    raise intake.Refused(403, 'captcha')
            report, images = intake.clean(body, project, origin, lim)
            with app.store.lock:
                rid = app.store.new_id()
                report = dict(id=rid, **report)
                report['images'] = app.store.save_images(rid, images)
                dests = [d for d in project['send_to'] if report['mode'] in app.cfg.destinations[d]['modes']]
                app.store.add_report(report, dests)
            app.stats['ok'] += 1
            app.deliverer.kick()
            out = {'ok': True, 'id': rid}
            if project.get('status_page'):
                out['status_url'] = app.status_url(rid)
            self.json(200, out, cors)
        except intake.Refused as e:
            app.stats[e.reason] += 1
            self.json(e.code, {'ok': False, 'reason': e.reason}, cors)
        except StoreError as e:
            app.log(f'kokjip: could not store a report: {e}')
            self.json(503, {'ok': False, 'reason': 'store'}, cors)

    # ------------------------------------------------------------- images
    def image(self, path, q):
        rel = 'img/' + urllib.parse.unquote(path[3:])
        if '..' in rel or '\x00' in rel:
            self.send(404, b'{"ok":false,"reason":"not-found"}')
            return
        code, reason, left = self.app.store.check_link(rel, q, bool(self.app.cfg.server['accept_legacy_image_links']))
        if code != 200:
            self.json(code, {'ok': False, 'reason': reason}, headers=[('Cache-Control', 'no-store')])
            return
        p = self.app.store.image_path(rel)
        if not p:
            self.send(404, b'{"ok":false,"reason":"not-found"}')
            return
        with open(p, 'rb') as f:
            raw = f.read()
        ext = p.rsplit('.', 1)[-1]
        self.send(200, raw, MIME.get(ext, 'application/octet-stream'),
                  [('Cache-Control', f'private, max-age={int(min(left, 30 * 86400)) if left else 30 * 86400}'),
                   ('Content-Security-Policy', "default-src 'none'"),
                   ('Cross-Origin-Resource-Policy', 'cross-origin')])

    # ------------------------------------------------------------- inbox
    def authed(self):
        app = self.app
        if not app.inbox_token:
            self.send(503, b'{"ok":false,"reason":"inbox-off"}')
            return False
        ip = rate_ip(self.client_ip())
        wait = app.limiter.blocked(('auth', ip), 10, 60)       # checked BEFORE the token, so 429 says nothing about it
        if wait:
            self.json(429, {'ok': False, 'reason': 'rate'}, headers=[('Retry-After', str(wait))])
            return False
        got = self.headers.get('Authorization', '')
        if got.startswith('Bearer ') and hmac.compare_digest(got[7:].encode(), app.inbox_token.encode()):
            return True
        app.limiter.allow([(('auth', ip), 0, 60)])               # count the failure
        self.json(401, {'ok': False, 'reason': 'token'})
        return False

    def summary(self, r):
        dl = self.app.store.deliveries_of(r['id'])
        return {'id': r['id'], 'at': r['at'], 'project': r['project'], 'mode': r['mode'],
                'status': self.app.store.status_of(r['id']), 'title': (r['message'] or next(
                    (p['note'] for p in r['pins'] if p['note']), ''))[:140],
                'url': r['page']['url'], 'pins': len(r['pins']), 'images': len(r.get('images', [])),
                'deliveries': {d['dest']: d['state'] for d in dl}}

    def inbox_api(self, method, path, q):
        if not self.authed():
            return
        store = self.app.store
        parts = path.strip('/').split('/')          # inbox api reports [id] [action]
        if parts == ['inbox', 'api', 'public-status']:
            if method == 'GET':
                self.json(200, {'ok': True, 'since': store.public_seq})
                return
            try:
                body = self.read_json(8 * 1024 * 1024)
            except intake.Refused as e:
                self.json(e.code, {'ok': False, 'reason': e.reason})
                return
            rows = body.get('rows') if isinstance(body, dict) else None
            if not isinstance(rows, list) or len(rows) > 5000:
                self.json(400, {'ok': False, 'reason': 'rows'})
                return
            n, skipped = self.app.import_public(rows)
            self.json(200, {'ok': True, 'imported': n, 'skipped': skipped, 'since': store.public_seq})
            return
        if parts[:3] != ['inbox', 'api', 'reports']:
            self.send(404, b'{"ok":false}')
            return
        if method == 'GET' and len(parts) == 3:
            st, date, text = q.get('status', 'all'), q.get('date', ''), q.get('q', '').lower()
            out = []
            for rid in reversed(store.order):
                r = store.reports[rid]
                if st != 'all' and store.status_of(rid) != st:
                    continue
                if date and not r['at'].startswith(date):
                    continue
                if text and text not in json.dumps(r, ensure_ascii=False).lower():
                    continue
                out.append(self.summary(r))
                if len(out) >= 500:
                    break
            counts = collections.Counter(store.status_of(rid) for rid in store.order)
            self.json(200, {'ok': True, 'reports': out, 'counts': dict(counts), 'queue': store.counts()})
            return
        rid = urllib.parse.unquote(parts[3]) if len(parts) > 3 else ''
        r = store.get(rid)
        if not r:
            self.send(404, b'{"ok":false,"reason":"not-found"}')
            return
        if method == 'GET' and len(parts) == 4:
            self.json(200, {'ok': True, 'report': dict(r, key=None), 'status': store.status_of(rid),
                            'images': self.app.image_urls(r), 'deliveries': store.deliveries_of(rid)})
            return
        if method == 'POST' and len(parts) == 5:
            try:
                body = self.read_json(64 * 1024)
            except intake.Refused as e:
                self.json(e.code, {'ok': False, 'reason': e.reason})
                return
            if parts[4] == 'status' and body.get('status') in STATUSES:
                store.set_status(rid, body['status'], 'inbox')
                self.json(200, {'ok': True})
                return
            if parts[4] == 'retry':
                n = self.app.deliverer.retry_now(rid, body.get('dest'))
                self.json(200, {'ok': True, 'queued': n})
                return
        self.send(400, b'{"ok":false,"reason":"bad-request"}')

    # ------------------------------------------------------------- client status page (R2-2 · 3 · 12)
    def status_get(self, path, q):
        app = self.app
        parts = path.strip('/').split('/')                # s <id> [pins]
        rid = parts[1] if len(parts) > 1 else ''
        r = app.store.get(rid)
        project = app.cfg.project_for(r.get('key', '')) if r else None
        if not r or not project or not project.get('status_page') or len(parts) > 3:
            self.send(404, b'{"ok":false,"reason":"not-found"}')
            return
        if len(parts) == 3 and parts[2] == 'pins':
            origin = self.headers.get('Origin', '')
            cors = origin if origin in project['origins'] else None
            code = app.store.check_status(rid, q.get('e'), q.get('s'), 'pins')
            if code != 200:
                self.json(code, {'ok': False, 'reason': 'link'}, cors, [('Cache-Control', 'no-store')])
                return
            pins = [{k: p.get(k) for k in ('n', 'selector', 'xpath', 'fp', 'rect', 'page', 'note')} for p in r['pins']]
            self.json(200, {'ok': True, 'id': rid, 'pins': pins}, cors, [('Cache-Control', 'no-store')])
            return
        if len(parts) != 2:
            self.send(404, b'{"ok":false,"reason":"not-found"}')
            return
        code = app.store.check_status(rid, q.get('e'), q.get('s'))
        if code != 200:
            msg = 'This link has expired.' if code == 410 else 'Not found.'
            self.send(code, msg.encode(), 'text/plain; charset=utf-8', [('Cache-Control', 'no-store')])
            return
        body = status_page.page(r, app.store.public.get(rid, []), app.store.replies.get(rid, []), project.get('lang', 'ko'),
                                q['e'], q['s'], app.pins_href(r), sent=q.get('sent') == '1')
        self.send(200, body.encode(), 'text/html; charset=utf-8', [
            ('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                                        "frame-ancestors 'none'; base-uri 'none'"),
            ('X-Frame-Options', 'DENY'), ('Cache-Control', 'no-store'), ('Referrer-Policy', 'same-origin'),   # no-referrer makes browsers post the form with Origin: null
            ('X-Content-Type-Options', 'nosniff')])

    def status_reply(self, path, q=None):
        app = self.app
        q = q or {}
        parts = path.strip('/').split('/')                # s <id> reply
        rid = parts[1] if len(parts) == 3 else ''
        r = app.store.get(rid)
        project = app.cfg.project_for(r.get('key', '')) if r else None
        if not r or not project or not project.get('status_page'):
            self.send(404, b'{"ok":false,"reason":"not-found"}')
            return
        # only the status page itself posts this form (browsers always send Origin on a POST form)
        origin = self.headers.get('Origin', '')
        if urllib.parse.urlsplit(origin).netloc.lower() not in app.hosts:
            self.send(403, b'{"ok":false,"reason":"origin"}')
            return
        try:
            n = int(self.headers.get('Content-Length', ''))
        except ValueError:
            self.send(411, b'{"ok":false,"reason":"length-required"}')
            return
        if n < 0 or n > 16 * 1024:
            self.send(413, b'{"ok":false,"reason":"too-large"}')
            return
        # the signed link must be in the form address (the status page puts it there): a missing, wrong or old link is
        # refused before any body is read, so an unsigned request cannot hold a slot while it trickles a body
        code = app.store.check_status(rid, q.get('e'), q.get('s'))
        if code != 200:
            self.close_connection = True
            self.send(code if code == 410 else 404, b'{"ok":false,"reason":"link"}')
            return
        # the whole body within a deadline (not only each read): a trickled body cannot keep the slot
        until = time.monotonic() + min(10.0, float(app.cfg.server['body_deadline_s']))
        parts, left = [], n
        try:
            while left > 0:
                wait = until - time.monotonic()
                if wait <= 0:
                    raise TimeoutError
                self.connection.settimeout(wait)
                chunk = self.rfile.read1(left)
                if not chunk:
                    return
                parts.append(chunk)
                left -= len(chunk)
        except (TimeoutError, socket.timeout, OSError):
            self.close_connection = True
            try:
                self.send(408, b'{"ok":false,"reason":"timeout"}')
            except OSError:
                pass
            return
        raw = b''.join(parts)
        form = dict(urllib.parse.parse_qsl(raw.decode('utf-8', 'replace'), keep_blank_values=True))
        form['e'], form['s'] = q['e'], q['s']          # only the address counts; e / s in the body are ignored
        text = form.get('text', '')
        if len(text) > 2000:
            self.send(413, b'{"ok":false,"reason":"too-long"}')
            return
        text = intake.pii(intake.s(text, 2000))
        if not text:
            self.send(400, b'{"ok":false,"reason":"empty"}')
            return
        ip = rate_ip(self.client_ip())
        wait = app.limiter.allow([(('reply', rid), 20, 3600), (('reply-ip', ip), 60, 3600)])
        if wait:
            self.send(429, b'{"ok":false,"reason":"rate"}', headers=[('Retry-After', str(wait))])
            return
        reopen = form.get('reopen') == '1'
        try:
            e = app.store.add_reply(rid, text, reopen)
            if reopen and app.store.status_of(rid) != 'new':
                app.store.set_status(rid, 'new', 'client')
            k = e['n']
            for d in r.get('dests') or []:
                spec = app.cfg.destinations.get(d)
                if spec and spec['type'] == 'file':
                    app.store.add_job(rid, f'{d}~reply~{k}', {'kind': 'reply', 'at': e['at'], 'text': text, 'reopen': reopen, 'n': k})
        except StoreError:
            self.send(503, b'{"ok":false,"reason":"store"}')
            return
        app.deliverer.kick()
        loc = f"/s/{rid}?e={form['e']}&s={form['s']}&sent=1"
        self.send(303, b'', headers=[('Location', loc), ('Cache-Control', 'no-store')])


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def __init__(self, app):
        host = app.cfg.server['host']
        self.address_family = socket.AF_INET6 if ':' in host else socket.AF_INET
        super().__init__((host, int(app.cfg.server['port'])), Handler)
        self.app = app
        self.slots = threading.BoundedSemaphore(int(app.cfg.server['max_connections']))
        self.per_ip = collections.Counter()
        self.per_client = collections.Counter()
        self.per_ip_lock = threading.Lock()
        self.watched = {}
        self.watch_lock = threading.Lock()
        threading.Thread(target=self._watchdog, name='kokjip-watchdog', daemon=True).start()

    # --- header deadline: one thread for all connections
    def watch_start(self, sock, seconds):
        with self.watch_lock:
            self.watched[sock] = time.monotonic() + seconds

    def watch_stop(self, sock):
        with self.watch_lock:
            self.watched.pop(sock, None)

    def _watchdog(self):
        while True:
            time.sleep(0.25)
            now = time.monotonic()
            with self.watch_lock:
                late = [sk for sk, end in self.watched.items() if end < now]
                for sk in late:
                    self.watched.pop(sk, None)
            for sk in late:
                try:
                    sk.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    # --- requests in progress per real client behind a trusted proxy
    def take_client(self, ip):
        with self.per_ip_lock:
            if self.per_client[ip] >= int(self.app.cfg.server['max_connections_per_ip']):
                return False
            self.per_client[ip] += 1
            return True

    def release_client(self, ip):
        with self.per_ip_lock:
            self.per_client[ip] -= 1
            if self.per_client[ip] <= 0:
                del self.per_client[ip]

    def handle_error(self, request, client_address):
        # a client that hangs up or stalls is normal on the internet — only real bugs get a traceback
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError, socket.timeout)):
            return
        super().handle_error(request, client_address)

    def process_request(self, request, client_address):
        """At most max_connections at once (and max_connections_per_ip per direct peer that is not our proxy).
        Over the cap: a short 503 and close — never a thread per waiting socket."""
        s = self.app.cfg.server
        peer = client_address[0]
        capped_peer = peer not in s['trusted_proxies']
        with self.per_ip_lock:
            over_ip = capped_peer and self.per_ip[peer] >= int(s['max_connections_per_ip'])
            if not over_ip:
                self.per_ip[peer] += 1
        if over_ip or not self.slots.acquire(blocking=False):
            if not over_ip:
                with self.per_ip_lock:
                    self.per_ip[peer] -= 1
            self.app.stats['busy'] += 1
            try:
                request.settimeout(1)
                request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\n'
                                b'Retry-After: 5\r\nConnection: close\r\nContent-Length: 30\r\n\r\n'
                                b'{"ok":false,"reason":"busy"} \n')
            except OSError:
                pass
            self.shutdown_request(request)
            return
        t = threading.Thread(target=self._run, args=(request, client_address, peer), daemon=True)
        t.start()

    def _run(self, request, client_address, peer):
        try:
            self.process_request_thread(request, client_address)
        finally:
            self.slots.release()
            with self.per_ip_lock:
                self.per_ip[peer] -= 1
                if self.per_ip[peer] <= 0:
                    del self.per_ip[peer]


def start(cfg, log=None):
    """Build and start in background threads. Returns (server, app). Call stop(server) to end."""
    app = App(cfg, log)
    srv = Server(app)
    app.deliverer.start()
    app.watch_public_file()
    threading.Thread(target=srv.serve_forever, kwargs={'poll_interval': 0.1}, name='kokjip-http', daemon=True).start()
    return srv, app


def stop(srv):
    srv.app.stopping.set()
    srv.shutdown()
    srv.server_close()
    srv.app.deliverer.stop(wait=True)


def serve(cfg):
    host = cfg.server['host']
    if not is_loopback(host):
        sys.stderr.write(f'WARNING: kokjip is listening on {host} — reachable from other machines. '
                         'Prefer 127.0.0.1 behind a reverse proxy (docs/self-host.md).\n')
    import signal

    def on_term(*_):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)     # a second SIGTERM must not break the graceful stop
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, on_term)
    srv, app = start(cfg)
    if not app.inbox_token:
        sys.stderr.write(f"note: /inbox is off — set {cfg.server['inbox_token_env']} to turn it on\n")
    print(f"READY http://{host}:{cfg.server['port']}  widget /kokjip.js  inbox /inbox", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    finally:
        print('stopping — waiting for deliveries in flight', flush=True)
        stop(srv)
