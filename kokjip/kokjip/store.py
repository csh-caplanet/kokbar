"""Files on disk — the only source of truth.

data/
  reports.jsonl      one received report per line (append-only, written before we answer 200)
  events.jsonl       status changes + delivery attempts (append-only)
  img/<yyyy-mm>/<id>-<n>.<ext>
  secret             random key that signs image links (0600) unless KOKJIP_SECRET is set
"""
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

ID_ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'   # no 0/O/1/I — read over the phone
IMAGE_TYPES = {'png': b'\x89PNG\r\n\x1a\n', 'jpg': b'\xff\xd8\xff', 'gif': b'GIF8', 'webp': b'RIFF'}
MIME = {'png': 'image/png', 'jpg': 'image/jpeg', 'gif': 'image/gif', 'webp': 'image/webp'}


class StoreError(Exception):
    pass


def now_iso():
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec='seconds')


def sniff(raw):
    for ext, magic in IMAGE_TYPES.items():
        if raw.startswith(magic) and (ext != 'webp' or raw[8:12] == b'WEBP'):
            return ext
    return None


def decode_data_url(s, max_bytes):
    """data:image/...;base64,.... → (ext, bytes). Content is sniffed; the declared type is ignored."""
    if not isinstance(s, str) or not s.startswith('data:image/') or ';base64,' not in s[:64]:
        raise ValueError('image')
    b64 = s.split(',', 1)[1]
    if len(b64) * 3 // 4 > max_bytes + 4:
        raise OverflowError('image-too-large')
    try:
        raw = base64.b64decode(b64, validate=True)
    except ValueError:
        raise ValueError('image-data')
    if len(raw) > max_bytes:
        raise OverflowError('image-too-large')
    ext = sniff(raw)
    if not ext:
        raise ValueError('image-type')
    return ext, raw


class Store:
    def __init__(self, folder, secret=''):
        self.dir = folder
        os.makedirs(os.path.join(folder, 'img'), mode=0o700, exist_ok=True)
        os.chmod(folder, 0o700)
        os.chmod(os.path.join(folder, 'img'), 0o700)
        self.lock = threading.RLock()
        self.reports = {}        # id -> report
        self.order = []          # ids, oldest first
        self.status = {}         # id -> {'status', 'at', 'by'}
        self.deliveries = {}     # (id, dest) -> state dict
        self.public = {}         # id -> [{'public', 'seq', 'at', 'bundle'}] — what the client sees (Atelier public status)
        self.public_seq = 0      # highest Atelier public-status seq read so far (the import cursor)
        self.replies = {}        # id -> [{'at', 'text', 'reopen'}] — the client's own answers on the status page
        self.jobs = {}           # (id, delivery name) -> job data, for deliveries that are not the report itself
        self.secret = (secret or self._file_secret()).encode()
        self._load()

    # --- paths
    @property
    def reports_path(self):
        return os.path.join(self.dir, 'reports.jsonl')

    @property
    def events_path(self):
        return os.path.join(self.dir, 'events.jsonl')

    def _file_secret(self):
        p = os.path.join(self.dir, 'secret')
        if not os.path.exists(p):
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as f:
                f.write(secrets.token_urlsafe(32))
        with open(p) as f:
            return f.read().strip()

    # --- load
    def _lines(self, path):
        if not os.path.exists(path):
            return
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except ValueError:
                    continue     # a torn last line after a crash — skip it, never stop reading

    def _cut_torn_tail(self, path):
        """A crash can leave a last line without its newline. Cut it off (kept in <file>.torn) before appending,
        otherwise the next record would be glued to it and lost on the following start."""
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return
        with open(path, 'rb+') as f:
            f.seek(-1, os.SEEK_END)
            if f.read(1) == b'\n':
                return
            size = f.seek(0, os.SEEK_END)
            back = min(size, 1024 * 1024)
            f.seek(size - back)
            tail = f.read(back)
            cut = tail.rfind(b'\n')
            keep = size - back + cut + 1 if cut >= 0 else (0 if back == size else None)
            if keep is None:          # one enormous unterminated line: end it instead of cutting
                f.write(b'\n')
                return
            f.seek(keep)
            torn = f.read()
            f.truncate(keep)
            f.flush()
            os.fsync(f.fileno())
        with open(path + '.torn', 'ab') as t:
            t.write(torn + b'\n')

    def _load(self):
        self._cut_torn_tail(self.reports_path)
        self._cut_torn_tail(self.events_path)
        for r in self._lines(self.reports_path):
            if r.get('id') and r['id'] not in self.reports:
                self.reports[r['id']] = r
                self.order.append(r['id'])
        for e in self._lines(self.events_path):
            self._apply(e)

    def _apply(self, e):
        rid = e.get('id')
        if e.get('t') == 'status':
            self.status[rid] = {'status': e['status'], 'at': e.get('at'), 'by': e.get('by', '')}
        elif e.get('t') == 'public':
            if e.get('id'):
                self.public.setdefault(rid, []).append({k: e.get(k) for k in ('public', 'seq', 'at', 'bundle')})
            self.public_seq = max(self.public_seq, int(e.get('seq') or 0))
        elif e.get('t') == 'reply':
            self.replies.setdefault(rid, []).append({k: e.get(k) for k in ('at', 'text', 'reopen', 'n')})
        elif e.get('t') == 'job':
            self.jobs[(rid, e['name'])] = e.get('data') or {}
        elif e.get('t') == 'delivery':
            key = (rid, e['dest'])
            st = self.deliveries.setdefault(key, {'id': rid, 'dest': e['dest'], 'state': 'pending', 'attempts': 0,
                                                  'next_at': 0.0, 'error': '', 'result': {}, 'progress': {}})
            st['state'] = e['state']
            st['attempts'] = e.get('attempts', st['attempts'])
            st['next_at'] = e.get('next_at', st['next_at'])
            st['error'] = e.get('error', '')
            if e.get('result'):
                st['result'] = e['result']
            if e.get('progress'):
                st['progress'] = dict(st['progress'], **e['progress'])
            st['at'] = e.get('at')

    def _append(self, path, obj):
        try:
            line = (json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')
        except ValueError as e:
            raise StoreError(f'not strict JSON: {e}')
        try:
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                view = memoryview(line)
                while view:                    # os.write may write less than asked (signals, full disks, pipes)
                    n = os.write(fd, view)
                    if n <= 0:
                        raise OSError('write returned 0')
                    view = view[n:]
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError as e:
            raise StoreError(str(e))

    # --- ids
    def new_id(self):
        day = dt.datetime.now().strftime('%y%m%d')
        while True:
            rid = f'KJ-{day}-' + ''.join(secrets.choice(ID_ALPHABET) for _ in range(5))
            if rid not in self.reports:
                return rid

    # --- images
    def save_images(self, rid, images):
        """images: [(ext, bytes)] → relative paths. Written before the report line."""
        month = rid[3:7]
        sub = os.path.join('img', '20' + month[:2] + '-' + month[2:4])
        os.makedirs(os.path.join(self.dir, sub), mode=0o700, exist_ok=True)
        out = []
        for n, (ext, raw) in enumerate(images, 1):
            rel = os.path.join(sub, f'{rid}-{n}.{ext}')
            tmp = os.path.join(self.dir, rel + '.tmp')
            try:
                with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'wb') as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, os.path.join(self.dir, rel))
            except OSError as e:
                raise StoreError(str(e))
            out.append(rel.replace(os.sep, '/'))
        return out

    def image_path(self, rel):
        """Resolve a stored relative image path, refusing anything outside data/img."""
        root = os.path.realpath(os.path.join(self.dir, 'img'))
        p = os.path.realpath(os.path.join(self.dir, rel))
        if not p.startswith(root + os.sep) or not os.path.isfile(p):
            return None
        return p

    def sign(self, rel, exp=None):
        """exp=None: the old form (path only). Otherwise the expiry (unix seconds, 0 = never) is signed too."""
        msg = rel if exp is None else f'{rel}|{int(exp)}'
        return hmac.new(self.secret, msg.encode(), hashlib.sha256).hexdigest()[:32]

    def check_sig(self, rel, sig, exp=None):
        return hmac.compare_digest(self.sign(rel, exp), sig or '')

    def image_url(self, base, rel, exp=None):
        """rel starts with img/. exp=None gives the old link without expiry (kept for accept_legacy_image_links)."""
        q = f's={self.sign(rel)}' if exp is None else f'e={int(exp)}&s={self.sign(rel, exp)}'
        return f'{base}/i/{rel[4:]}?{q}'

    def link(self, base, rel, ttl_s):
        """A link that stops working ttl_s seconds from now (ttl_s 0 = never)."""
        return self.image_url(base, rel, int(time.time() + ttl_s) if ttl_s else 0)

    def check_link(self, rel, q, accept_legacy, now=None):
        """→ (status, reason, seconds left or None). 200 ok · 404 bad signature · 410 expired / legacy refused."""
        sig, e = q.get('s', ''), q.get('e')
        if e is None:
            if not self.check_sig(rel, sig):
                return 404, 'not-found', None
            return (200, 'ok', None) if accept_legacy else (410, 'legacy-link', None)
        if not e.isdigit() or len(e) > 12 or not self.check_sig(rel, sig, int(e)):
            return 404, 'not-found', None
        exp = int(e)
        if exp == 0:
            return 200, 'ok', None
        left = exp - (now or time.time())
        return (200, 'ok', left) if left > 0 else (410, 'expired', None)

    # --- the client's status page (/s/<id>) and the pins link: two signatures, so the pins link (it sits in the
    # address of the client's own page, where any script on that page can read it) cannot be used to reply
    def status_sig(self, rid, exp, what='status'):
        return self.sign(f'{what}/{rid}', exp)

    def status_query(self, rid, ttl_s, what='status'):
        exp = int(time.time() + ttl_s) if ttl_s else 0
        return exp, self.status_sig(rid, exp, what)

    def check_status(self, rid, e, sig, what='status', now=None):
        """→ 200 · 404 (bad signature / unknown) · 410 (expired)"""
        if rid not in self.reports or not isinstance(e, str) or not e.isdigit() or len(e) > 12:
            return 404
        if not hmac.compare_digest(self.status_sig(rid, int(e), what), sig or ''):
            return 404
        return 200 if int(e) == 0 or int(e) > (now or time.time()) else 410

    def add_public(self, rid, public, seq, at, bundle):
        """rid '' = a row that only moves the cursor (unknown report, bad state)."""
        with self.lock:
            e = {'t': 'public', 'id': rid, 'public': public, 'seq': int(seq), 'at': at, 'bundle': bundle}
            self._append(self.events_path, e)
            self._apply(e)

    def public_of(self, rid):
        h = self.public.get(rid)
        return h[-1]['public'] if h else 'received'

    def add_reply(self, rid, text, reopen):
        with self.lock:
            n = len(self.replies.get(rid, [])) + 1        # numbered under the lock: two replies at once get 1 and 2
            e = {'t': 'reply', 'id': rid, 'at': now_iso(), 'text': text, 'reopen': bool(reopen), 'n': n}
            self._append(self.events_path, e)
            self._apply(e)
            return e

    def add_job(self, rid, name, data):
        """A delivery that is not the report itself (client mail, a reply line). Same retry queue."""
        with self.lock:
            if (rid, name) in self.deliveries:
                return False
            e = {'t': 'job', 'id': rid, 'name': name, 'data': data, 'at': now_iso()}
            self._append(self.events_path, e)
            self._apply(e)
            self.delivery_event(rid, name, 'pending', attempts=0, next_at=0.0)
            return True

    # --- reports
    def add_report(self, report, dests):
        """Write the report line, then queue one delivery per destination."""
        with self.lock:
            report['dests'] = list(dests)      # so a crash between the writes can be repaired per destination
            self._append(self.reports_path, report)
            self.reports[report['id']] = report
            self.order.append(report['id'])
            for d in dests:
                self.delivery_event(report['id'], d, 'pending', attempts=0, next_at=0.0)

    def orphans(self):
        """Reports with no delivery record at all (crash between the two writes). Old reports without `dests`."""
        with self.lock:
            have = {r for r, _ in self.deliveries}
            return [rid for rid in self.order if rid not in have]

    def missing(self):
        """(report, destination) pairs the report was meant for that have no delivery record yet."""
        with self.lock:
            return [(rid, d) for rid in self.order for d in (self.reports[rid].get('dests') or [])
                    if (rid, d) not in self.deliveries]

    def get(self, rid):
        return self.reports.get(rid)

    def set_status(self, rid, status, by=''):
        with self.lock:
            e = {'t': 'status', 'id': rid, 'status': status, 'by': by, 'at': now_iso()}
            self._append(self.events_path, e)
            self._apply(e)

    def status_of(self, rid):
        return self.status.get(rid, {}).get('status', 'new')

    def delivery_event(self, rid, dest, state, **kw):
        with self.lock:
            e = {'t': 'delivery', 'id': rid, 'dest': dest, 'state': state, 'at': now_iso(), **kw}
            self._append(self.events_path, e)
            self._apply(e)

    def deliveries_of(self, rid):
        with self.lock:
            return [dict(v) for (r, _), v in self.deliveries.items() if r == rid]

    def due(self, now):
        with self.lock:
            return [dict(v) for v in self.deliveries.values() if v['state'] == 'pending' and v['next_at'] <= now]

    def counts(self):
        c = {}
        with self.lock:
            for v in self.deliveries.values():
                c[v['state']] = c.get(v['state'], 0) + 1
        return c
