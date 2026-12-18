"""Atelier 진단 기록(trace) — 「일이 제대로 흘렀나 · 어디서 어긋났나」 (2026-12-11, 명세 .tmp/forge-suite/trace/spec.md 1 · 2 · 5).

활동 기록(콕바 activity)은 「무엇을 눌렀나」, 이쪽은 흐름 · 어긋남. 로컬 전용 — 글 · 예외 메시지 · 쿼리 값은 한 글자도 넣지 않는다.

기록 자리  <data>/trace/YYYY-MM-DD.jsonl  한 줄 한 사건 (콕바 수신기와 같은 줄 꼴, src 만 다르다)
  {"t":ms,"src":"at","ev":"ask.recv","id":…,"cid":…,"ok":true,"st":200,"why":"…","ms":12,"v":"1.0.3","o":"127.0.0.1:5173","n":1}
  src 는 rx(콕바 수신기) · bar(막대) · say(say 명령) · at(Atelier). 칸 허용 목록 밖은 버리고, 모르는 ev 는 줄 자체를 안 쓴다.
하루 5MB — 넘으면 앞부분만 두고 못 쓴 수는 trace/dropped.json {날짜: 수}. 보관 기본 14일(1~365) — 시작 때 · 날 바뀔 때
trace/ 안의 YYYY-MM-DD.jsonl 꼴만 지운다 (다른 파일은 안 건드림).
쓰기가 실패해도 부른 쪽을 막지 않는다(write_errors 만 센다) — 진단 기록 때문에 Atelier 가 멈추면 안 된다.

읽기  data(base, …) → 명세 3절 자료 꼴. with_kokbar(콕바 문의 폴더)를 주면 그 폴더 trace/ 의 같은 날 줄을 합친다 —
같은 문의는 id · cid · kq-<id> · 짝 목록(pairs {콕바 문의 id: Atelier 문의 id})으로 묶는다.
"""
import contextlib
import datetime
import json
import math
import os
import re
import sys
import threading
import time

try:
    import fcntl
except ImportError:      # 윈도우 — O_EXCL 잠금만
    fcntl = None

DAY_MAX = 5 * 1024 * 1024
PAGE_SIZE = 100
BIDS_N = 2000
MAX_EVENTS = 200
STUCK_MS = 30 * 60 * 1000
KEEP_DEFAULT = 14
BAR_SHARE = 0.5              # 막대(bar) · 화면(ui) 줄이 하루 한도에서 쓸 수 있는 몫 — 나머지는 허브(at · rx · say) 몫 (P07)
PRUNE_EVERY = 24 * 3600      # 사건이 없어도 이 간격마다 보관 기간 지난 파일을 지운다 (P07)
LOCK_NAME, XLOCK_NAME = '.lock', '.lock.x'
# 낡음 < 대기 — 죽은 쓰기가 남긴 .lock.x 를 기다리는 쪽이 대기 한도 안에 스스로 깨뜨릴 수 있어야 한다 (L2). 쓰기 하나는 밀리초 단위라 3초면 넉넉하다.
LOCK_WAIT, LOCK_STALE, LOCK_HARD = 5.0, 3.0, 120.0   # LOCK_HARD: 살아 있는 pid 라도 이만큼 지나면 낡은 것(pid 재사용 · 멈춘 프로세스) (N04)
N_MAX, MS_MAX = 100000, 86400000      # Schema 의 n · ms 상한 — 넘으면 그 칸을 뺀다(수신기 Python · Node 와 같은 규칙) (R06)

SRCS = ('rx', 'bar', 'say', 'at', 'ui')
BAR_EVS = ('bar.mount', 'conn.up', 'conn.down', 'send.ok', 'send.fail', 'chat.gap', 'bar.error')
UI_EVS = ('ui.error',)       # 화면(atelier.html)이 /__at/v1/trace 로 보내는 것 — why: choose-fail · chat-send-fail · data-load-fail · retry
# 사건 기록 자리만 (2026-12-11 감독): 고침(A01~A13)은 따로. 새 ev 는 쓰는 곳이 생기면 이미 받을 수 있다.
EXTRA_EVS = ('sync.retry', 'note.link', 'state.set', 'nogo.load', 'nogo.block', 'link.stuck')
EVS = ('serve.start', 'serve.stop', 'ask.recv', 'ask.reject', 'ask.dup', 'forge.recv', 'note.say', 'ask.done', 'ask.stuck',
       'link.state', 'link.send', 'link.drop', 'link.inbox', 'card.source', 'proxy.fail', 'rx.error') + EXTRA_EVS + UI_EVS + BAR_EVS
ERR_EVS = ('ui.error', 'link.stuck', 'rx.error', 'bar.error', 'proxy.fail', 'ask.reject', 'link.drop', 'ask.stuck', 'send.fail', 'conn.down')

ID_RE = re.compile(r'[A-Za-z0-9_-]{1,64}')
WHY_RE = re.compile(r'[a-z0-9.-]{1,40}')
V_RE = re.compile(r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}')     # formats/forge.trace.1.schema.json 의 v 와 같다 (R06)
O_RE = re.compile(r'(?:[A-Za-z0-9.-]{1,80}|\[[0-9A-Fa-f:]{2,45}\])(?::[0-9]{1,5})?')
DIGITS = re.compile(r'[0-9]{5,}')
BID_RE = re.compile(r'[A-Za-z0-9_-]{8,64}')
DAY_RE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')
FILE_RE = re.compile(r'([0-9]{4}-[0-9]{2}-[0-9]{2})\.jsonl')
STEP_KEYS = ('t', 'src', 'ev', 'ok', 'st', 'why', 'ms')
ROW_KEYS = ('t', 'src', 'ev', 'id', 'cid', 'ok', 'st', 'why', 'ms', 'v', 'o', 'n', 'bt')


class BodyError(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def clamp_keep(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 365 else KEEP_DEFAULT


def _int(v, lo, hi):
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else None


def _cnt(v, lo, hi):
    """수신기(kokbar_server.trace.count · Node trCount)와 같은 규칙 — 유한한 숫자(1.0 · 1e3 포함)를 범위 안이면 정수로 자른다 (N01)"""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return int(v) if lo <= v <= hi else None


def why_word(*parts):
    """예외 이름 · 상태 글자 → 이유 낱말 [a-z0-9.-]{1,40} (맞는 게 없으면 '')."""
    s = '-'.join(str(p) for p in parts if p)
    s = re.sub(r'[^a-z0-9.-]+', '-', s.lower()).strip('-')[:40].strip('-')
    return s if WHY_RE.fullmatch(s) and not DIGITS.search(s) else ''


def origin_host(origin):
    """Origin 머리 → host:port (경로 · 쿼리 · 스킴 없음). 꼴이 아니면 ''."""
    s = str(origin or '')
    s = s.split('://', 1)[-1].split('/', 1)[0].split('?', 1)[0]
    return s if len(s) <= 80 and O_RE.fullmatch(s) else ''


def clean_row(e, src=None, t=None):
    """사건 하나 → 남길 줄(dict). ev 를 모르거나 모양이 틀리면 None. 허용 목록 밖 칸은 버린다."""
    if not isinstance(e, dict):
        return None
    ev = e.get('ev')
    if ev not in EVS:
        return None
    src = src or e.get('src')
    if src not in SRCS:
        return None
    tt = t if t is not None else _int(e.get('t'), 0, 10 ** 13)
    if tt is None:
        return None
    row = {'t': tt, 'src': src, 'ev': ev}
    for k in ('id', 'cid'):
        v = e.get(k)
        if isinstance(v, str) and ID_RE.fullmatch(v):
            row[k] = v
    if isinstance(e.get('ok'), bool):
        row['ok'] = e['ok']
    st = _cnt(e.get('st'), 0, 999)
    if st is not None:
        row['st'] = st
    w = e.get('why')
    if isinstance(w, str) and WHY_RE.fullmatch(w) and not DIGITS.search(w):
        row['why'] = w
    ms = _cnt(e.get('ms'), 0, MS_MAX)
    if ms is not None:
        row['ms'] = ms
    v = e.get('v')
    if isinstance(v, str) and V_RE.fullmatch(v):
        row['v'] = v
    o = e.get('o')
    if isinstance(o, str) and len(o) <= 80 and O_RE.fullmatch(o):
        row['o'] = o
    n = _cnt(e.get('n'), 1, N_MAX)
    if n is not None:
        row['n'] = n
    return row


class Recent:
    def __init__(self, n=BIDS_N):
        self.n, self.order, self.seen = n, [], set()

    def __contains__(self, b):
        return b in self.seen

    def add(self, b):
        if b in self.seen:
            return
        self.order.append(b)
        self.seen.add(b)
        if len(self.order) > self.n:
            self.seen.discard(self.order.pop(0))


def folder(base):
    return os.path.join(str(base), 'trace')


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _lock_owner_alive(xp, age):
    """.lock.x 안의 「pid 시각」 — 살아 있는 작성자의 잠금은 낡아 보여도 뺏지 않는다(N04). 적힌 게 없거나 pid 가 죽었거나 LOCK_HARD 를 넘으면 낡은 것"""
    if age > LOCK_HARD:
        return False
    try:
        with open(xp, 'rb') as f:
            head = f.read(64).split()
        pid = int(head[0])
    except (OSError, ValueError, IndexError):
        return False
    return pid > 0 and _pid_alive(pid)


class LockTimeout(OSError):
    pass


@contextlib.contextmanager
def locked(base):
    """용량 검사 · 덧붙이기 · dropped.json 갱신을 프로세스 사이에서 한 번에 한 곳만 — flock(trace/.lock) 다음 O_EXCL(trace/.lock.x, 안에 「pid 시각」).
    죽은 작성자가 남긴 .lock.x(pid 가 없거나 죽음)는 LOCK_STALE 초 뒤 깨고, 살아 있는 작성자의 것은 뺏지 않는다. 대기 한도를 넘으면 LockTimeout"""
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    fd = os.open(os.path.join(d, LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644)
    xp = os.path.join(d, XLOCK_NAME)
    got = False
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_EX)
        end = time.monotonic() + LOCK_WAIT
        while True:
            try:
                xfd = os.open(xp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                try:
                    os.write(xfd, f'{os.getpid()} {int(time.time() * 1000)}\n'.encode())
                finally:
                    os.close(xfd)
                got = True
                break
            except FileExistsError:
                try:
                    age = time.time() - os.stat(xp).st_mtime
                    if age > LOCK_STALE and not _lock_owner_alive(xp, age):
                        os.unlink(xp)
                        continue
                except OSError:
                    continue
                if time.monotonic() > end:
                    raise LockTimeout('trace lock timeout')
                time.sleep(0.005)
        yield
    finally:
        if got:
            try:
                os.unlink(xp)
            except OSError:
                pass
        os.close(fd)


class Trace:
    def __init__(self, base, enabled=True, keep=KEEP_DEFAULT, version='', day_max=DAY_MAX, src='at'):
        self.base = str(base)
        self.enabled = bool(enabled)
        self.keep = clamp_keep(keep)
        self.version = version
        self.day_max = day_max
        self.src = src
        self.write_errors = 0
        self._pending = {}           # 잠금을 못 잡아 버린 줄 수(날짜별) — 다음 잠금 때 dropped.json 에 더한다 (N04)
        self.last_drop_why = ''
        self._lock = threading.Lock()
        self._day = None
        self._bids = Recent()
        self._bar_used = {}          # 날짜 → (파일 번호, 읽은 끝 위치, bar · ui 바이트) — 매번 잠금 안에서 파일 실제 크기와 맞춘다 (R05)
        self._last_prune = time.monotonic()
        if self.enabled:
            self.prune()

    def prune_if_due(self, now=None):
        """사건이 한 줄도 없어도 하루에 한 번은 보관 기간 지난 파일을 지운다 (P07) — 타이머 스레드가 부른다. → 지운 수 (아직이면 -1)"""
        t = now if now is not None else time.monotonic()
        if t - self._last_prune < PRUNE_EVERY:
            return -1
        self._last_prune = t
        return self.prune()

    # ── 지우기 ──
    def prune(self, today=None):
        d = folder(self.base)
        today = today or datetime.date.today()
        try:
            names = os.listdir(d)
        except OSError:
            return 0
        n = 0
        for name in names:
            m = FILE_RE.fullmatch(name)
            if not m:
                continue
            try:
                day = datetime.date.fromisoformat(m.group(1))
            except ValueError:
                continue
            if (today - day).days > self.keep:
                try:
                    os.unlink(os.path.join(d, name))
                    n += 1
                except OSError:
                    pass
        return n

    # ── 쓰기 ──
    def emit(self, ev, src=None, **kw):
        """사건 하나를 남긴다 → 썼으면 True. 끄면 · 모르는 ev 면 · 쓰기 실패면 False (예외를 올리지 않는다)."""
        if not self.enabled:
            return False
        kw['ev'] = ev
        row = clean_row(kw, src=src or self.src, t=int(time.time() * 1000))
        if row is None:
            return False
        return self.write([row]) > 0

    def write(self, rows):
        """줄 목록을 하루 파일에 붙인다 → 쓴 줄 수. 크기 검사 · 덧붙이기 · dropped.json 은 trace/.lock 안에서(콕바 수신기와 같은 잠금)."""
        if not rows:
            return 0
        now = datetime.datetime.now()
        day = now.strftime('%Y-%m-%d')
        with self._lock:
            try:
                if day != self._day:
                    if self._day is not None:
                        self.prune()
                    self._day = day
                    self._bar_used = {}
                with locked(self.base):
                    d = folder(self.base)
                    self._flush_pending(d)
                    path = os.path.join(d, day + '.jsonl')
                    try:
                        size = os.path.getsize(path)
                    except OSError:
                        size = 0
                    bar = self._bar_now(day, path, size)      # 남이 붙인 줄(다른 Trace · 수신기)까지 실제 파일에서 (R05)
                    cap_bar = int(self.day_max * BAR_SHARE)
                    out, lost = [], 0
                    for r in rows:
                        line = json.dumps(r, ensure_ascii=False) + '\n'
                        b = len(line.encode('utf-8'))
                        is_bar = r.get('src') in ('bar', 'ui')
                        # 막대 · 화면이 쏟아도 허브 줄 자리가 남게 — bar · ui 는 하루 한도의 절반까지만 (P07)
                        if size + b <= self.day_max and (not is_bar or bar + b <= cap_bar):
                            out.append(line)
                            size += b
                            bar += b if is_bar else 0
                        else:
                            lost += 1
                    if out:
                        with open(path, 'a', encoding='utf-8') as f:
                            f.write(''.join(out))
                        try:
                            self._bar_used[day] = (os.stat(path).st_ino, size, bar)
                        except OSError:
                            self._bar_used.pop(day, None)
                    if lost:
                        self._count_lost(d, day, lost)
                return len(out)
            except LockTimeout:
                # 잠금을 못 잡았다 — 줄을 버리되 센다(dropped): 다음에 잠금을 잡을 때 dropped.json 에 더한다 (N04)
                self._pending[day] = self._pending.get(day, 0) + len(rows)
                self.last_drop_why = 'lock-timeout'
                return 0
            except OSError as e:
                self.write_errors += 1
                if self.write_errors == 1:
                    sys.stderr.write(f'진단 기록을 못 썼다: {e.__class__.__name__}\n')
                return 0

    def _bar_now(self, day, path, size):
        """그날 bar · ui 줄이 지금까지 쓴 바이트 — 작성자별 캐시를 믿지 않고 잠금 안에서 파일 실제 상태로 맞춘다.
        지난번에 읽은 끝 위치(append 전용)부터 새로 붙은 줄만 더 읽는다. 파일이 줄었거나 바뀌면(번호 다름) 처음부터 다시 (R05)."""
        try:
            ino = os.stat(path).st_ino
        except OSError:
            self._bar_used.pop(day, None)
            return 0
        c_ino, off, bar = self._bar_used.get(day, (None, 0, 0))
        if c_ino != ino or size < off:
            off, bar = 0, 0
        if size > off:
            add, used = self._scan_bar(path, off, size)
            bar += add
            off += used
        self._bar_used[day] = (ino, off, bar)
        return bar

    @staticmethod
    def _scan_bar(path, start=0, end=None):
        """start 부터 end 까지의 완전한 줄 중 bar · ui 줄 바이트 합 → (합, 읽은 바이트)"""
        n = used = 0
        try:
            with open(path, 'rb') as f:
                f.seek(start)
                data = f.read(None if end is None else max(0, end - start))
        except OSError:
            return 0, 0
        for line in data.splitlines(keepends=True):
            if not line.endswith(b'\n'):
                break
            used += len(line)
            flat = line.replace(b'": "', b'":"')
            if b'"src":"bar"' in flat or b'"src":"ui"' in flat:
                n += len(line)
        return n, used

    def _flush_pending(self, d):
        for day in list(self._pending):
            n = self._pending.pop(day)
            self._count_lost(d, day, n)

    def _count_lost(self, d, day, lost):
        p = os.path.join(d, 'dropped.json')
        try:
            with open(p, encoding='utf-8') as f:
                got = json.load(f)
            got = got if isinstance(got, dict) else {}
        except (OSError, ValueError):
            got = {}
        got[day] = (got.get(day) if isinstance(got.get(day), int) else 0) + lost
        tmp = p + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(got, ensure_ascii=False))
        os.replace(tmp, p)

    def ingest(self, body, project, origin=''):
        """막대가 보낸 묶음 → (저장한 줄 수, 버린 사건 수). 같은 bid 는 두 번 안 붙인다. BodyError(400 shape · 409 project · 413 too-many)."""
        if not isinstance(body, dict):
            raise BodyError(400, 'shape')
        p = body.get('project')
        if project and isinstance(p, str) and p and p != project:
            raise BodyError(409, 'project')
        events = body.get('events')
        if not isinstance(events, list):
            raise BodyError(400, 'shape')
        if len(events) > MAX_EVENTS:
            raise BodyError(413, 'too-many')
        bid = body.get('bid') if isinstance(body.get('bid'), str) and BID_RE.fullmatch(body['bid']) else None
        if bid and bid in self._bids:
            return 0, 0
        o = origin_host(origin)
        now = int(time.time() * 1000)
        rows, bad = [], 0
        for e in events:
            if not isinstance(e, dict) or e.get('ev') not in BAR_EVS + UI_EVS:
                bad += 1
                continue
            r = clean_row(dict(e, o=o or None), src='ui' if e['ev'] in UI_EVS else 'bar', t=now)
            if r is None:
                bad += 1
                continue
            bt = _int(e.get('t'), 0, 10 ** 13)
            if bt is not None:
                r['bt'] = bt
            rows.append(r)
        lost = _int(body.get('lost'), 1, 10 ** 9)
        if lost:      # n 이 Schema 상한을 넘으면 칸을 뺀다 — 수신기와 같다
            rows.append(clean_row({'ev': 'bar.error', 'ok': False, 'why': 'lost', 'n': lost, 'o': o or None}, src='bar', t=now))
        saved = self.enabled and self.write(rows) or 0
        if bid and (saved or not rows):
            self._bids.add(bid)
        return saved, bad


# ── 읽기 ────────────────────────────────────────────────
def days(base):
    try:
        names = os.listdir(folder(base))
    except OSError:
        return []
    return sorted((m.group(1) for m in (FILE_RE.fullmatch(n) for n in names) if m), reverse=True)[:60]


def read_rows(base, day):
    """→ (줄 목록, 이유). 이유 '' = 읽음, 'no-trace' = 그날 파일 없음, 'unreadable' = 못 읽음."""
    path = os.path.join(folder(base), day + '.jsonl')
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except FileNotFoundError:
        return [], 'no-trace'
    except OSError:
        return [], 'unreadable'
    out = []
    for line in data.split(b'\n'):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            continue
        r = clean_row(e) if isinstance(e, dict) else None
        if r:
            if isinstance(e.get('bt'), int) and not isinstance(e.get('bt'), bool):
                r['bt'] = e['bt']
            out.append(r)
    return out, ''


def _norm(tok):
    return tok[3:] if tok.startswith('kq-') and len(tok) > 3 else tok


def _is_err(r):
    return r.get('ok') is False or r.get('ev') in ERR_EVS


def _step(r):
    return {k: r.get(k) for k in STEP_KEYS if k in r} | {k: r.get(k, None) for k in ('ok', 'st', 'why', 'ms') if k not in r}


AT_RE = re.compile(r'\d\d:\d0')


def _hm(ms):
    d = datetime.datetime.fromtimestamp(ms // 1000)
    return d.hour * 60 + d.minute


def data(base, day='', id='', errors=False, page=1, n=None, with_kokbar=None, want_kokbar=False, pairs=None, now_ms=None,
         at='', project='', can_merge=False, on=True):
    have = days(base)
    today = datetime.date.today().strftime('%Y-%m-%d')
    if not DAY_RE.fullmatch(day or ''):
        day = today if (today in have or not have) else have[0]
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    rows, read_why = read_rows(base, day)
    kb = {'with': bool(want_kokbar or with_kokbar), 'ok': False, 'why': '', 'rows': 0}
    if kb['with']:
        if not with_kokbar:
            kb['why'] = 'no-kokbar'
        else:
            more, why = read_rows(with_kokbar, day)
            kb.update(ok=not why, why=why, rows=len(more))
            rows = rows + more
    rows.sort(key=lambda r: r['t'])

    # 문의 묶기 — id · cid · kq-<id> · 짝 목록을 한 덩어리로 (union-find)
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    for k, a in (pairs or {}).items():
        if k and a:
            union(_norm(str(k)), _norm(str(a)))
    toks = []
    for r in rows:
        t = [_norm(r[k]) for k in ('id', 'cid') if k in r]
        toks.append(t)
        for x in t[1:]:
            union(t[0], x)
        if t:
            find(t[0])
    groups, order = {}, []
    for r, t in zip(rows, toks):
        if not t:
            continue
        g = find(t[0])
        if g not in groups:
            groups[g] = {'id': '', 'cid': '', 'steps': [], 'rows': []}
            order.append(g)
        gr = groups[g]
        if not gr['id'] and 'id' in r:
            gr['id'] = _norm(r['id'])
        if not gr['cid'] and 'cid' in r:
            gr['cid'] = r['cid']
        gr['rows'].append(r)
    asks, items = [], []
    sm = {'asks': 0, 'done': 0, 'stuck': 0, 'rejects': 0, 'conn_down': 0, 'send_fail': 0, 'mismatch': 0, 'errors': 0}
    group_of = {}
    for g in order:
        gr = groups[g]
        rs = gr['rows']
        evs = {r['ev'] for r in rs}
        done = 'ask.done' in evs or any(r['ev'] == 'note.say' and r.get('why') == 'done' for r in rs)
        answered = done or 'note.say' in evs
        failed = bool(evs & {'ask.reject', 'link.drop'}) or any(r['ev'] in ('send.fail', 'link.send') and r.get('ok') is False for r in rs[-1:])
        first, last = rs[0]['t'], rs[-1]['t']
        if done:
            state = 'done'
        elif answered:
            state = 'answered'
        elif failed:
            state = 'failed'
        elif now_ms - first > STUCK_MS:
            state = 'stuck'
        else:
            state = 'waiting'
        ids = {_norm(r[k]) for r in rs for k in ('id', 'cid') if k in r}
        for x in ids:
            group_of[x] = g
        a = {'id': gr['id'] or gr['cid'], 'cid': gr['cid'], 'steps': [_step(r) for r in rs], 'first': first, 'last': last, 'state': state}
        asks.append(a)
        sm['asks'] += 1
        sm['done'] += state == 'done'
        sm['stuck'] += state == 'stuck'
        if state == 'stuck':
            items.append({'t': first + STUCK_MS, 'src': 'at', 'ev': 'ask.stuck', 'id': a['id'], 'ok': False, 'why': 'no-note'})
    for r in rows:
        ev, why = r['ev'], r.get('why') or ''
        sm['rejects'] += ev == 'ask.reject'
        sm['conn_down'] += ev == 'conn.down' or (ev == 'link.state' and why.startswith('down'))
        sm['send_fail'] += ev in ('send.fail', 'link.drop') or (ev == 'link.send' and r.get('ok') is False)
        sm['mismatch'] += (ev == 'link.state' and why.startswith('mismatch')) or (ev == 'bar.mount' and why.startswith('server-'))
        sm['errors'] += ev in ('rx.error', 'bar.error', 'proxy.fail') or (ev == 'card.source' and r.get('ok') is False)
    sel = None
    if id:
        sel = group_of.get(_norm(id), '\0none')
    for r, t in zip(rows, toks):
        if sel is not None and not (t and find(t[0]) == sel):
            continue
        if errors and not _is_err(r):
            continue
        items.append(r)
    if sel is not None:
        items = [i for i in items if i['ev'] != 'ask.stuck' or group_of.get(_norm(i.get('id', ''))) == sel]
    if errors:
        items = [i for i in items if _is_err(i)]
    if AT_RE.fullmatch(at or ''):
        mid = int(at[:2]) * 60 + int(at[3:])
        items = [i for i in items if abs(_hm(i.get('bt', i['t'])) - mid) <= 10]
    items.sort(key=lambda r: r['t'])
    if isinstance(n, int) and n >= 1:
        del items[n:]
    total = len(items)
    page_count = max(1, -(-total // PAGE_SIZE))
    page = min(max(1, page if isinstance(page, int) else 1), page_count)
    items.reverse()
    items = items[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    asks.reverse()
    lost = 0
    try:
        with open(os.path.join(folder(base), 'dropped.json'), encoding='utf-8') as f:
            got = json.load(f)
        lost = got.get(day) if isinstance(got, dict) and isinstance(got.get(day), int) else 0
    except (OSError, ValueError):
        pass
    strip = [{'at': f'{i // 6:02d}:{i % 6 * 10:02d}', 'conn': 0, 'conn_bad': 0, 'ver': 0, 'ver_bad': 0, 'rej': 0, 'ask': 0} for i in range(144)]
    for r in rows:
        ev, why = r['ev'], r.get('why') or ''
        m = _hm(r.get('bt', r['t']))
        b = strip[m // 10]
        if ev in ('conn.up', 'conn.down', 'link.state', 'send.fail'):
            b['conn'] += 1
            if ev in ('conn.down', 'send.fail') or (ev == 'link.state' and why not in ('up', 'off')):
                b['conn_bad'] += 1
        elif ev in ('serve.start', 'bar.mount'):
            b['ver'] += 1
            b['ver_bad'] += why.startswith('server-')
        elif ev == 'ask.reject':
            b['rej'] += 1
        elif ev in ('ask.recv', 'ask.dup'):
            b['ask'] += 1
    return {'ok': read_why != 'unreadable', 'read': 'unreadable' if read_why == 'unreadable' else '', 'project': project, 'server': '', 'trace': bool(on), 'day': day, 'days': have, 'summary': sm, 'strip': strip,
            'asks': asks, 'items': items, 'total': total, 'page': page, 'page_count': page_count, 'size': PAGE_SIZE,
            'kokbar': kb, 'can_merge': bool(can_merge or with_kokbar), 'merge_why': kb['why'] if kb['with'] and not kb['ok'] else '', 'lost': lost}


def bad_count(d):
    """어긋남 숫자 — 화면 맨 위 칸과 kb trace 가 같은 값."""
    s = d['summary']
    return s['stuck'] + s['rejects'] + s['conn_down'] + s['send_fail'] + s['mismatch'] + s['errors']


def report(d):
    """kb trace 의 글 요약 — AI 세션이 읽는다 (어긋남 숫자 + 문제 문의 목록)."""
    s = d['summary']
    out = [f'진단 기록 {d["day"]} · 문의 {s["asks"]} · 완료 {s["done"]} · 어긋남 {bad_count(d)}'
           f' (멈춤 {s["stuck"]} · 거절 {s["rejects"]} · 끊김 {s["conn_down"]} · 전달 실패 {s["send_fail"]} · 불일치 {s["mismatch"]} · 오류 {s["errors"]})']
    if d.get('read') == 'unreadable':
        out.insert(0, f'읽기 실패 — {d["day"]} 기록 파일을 못 읽었다 (아래 숫자는 믿지 않는다 · 권한 · 디스크를 본다)')
    k = d.get('kokbar') or {}
    if k.get('with'):
        out.append('콕바 기록 합침 · ' + (f'{k["rows"]}줄' if k.get('ok') else f'못 읽음({k.get("why")})'))
    bad = [a for a in d['asks'] if a['state'] in ('failed', 'stuck')]
    for a in bad:
        last = a['steps'][-1]
        out.append(f'  문의 {a["id"]} · {a["state"]} · 단계 {len(a["steps"])} · 마지막 {last.get("src")}/{last.get("ev")}'
                   + (f' ({last["why"]})' if last.get('why') else ''))
    if not bad:
        out.append('  문제 문의 없음')
    if d.get('lost'):
        out.append(f'  한도로 못 쓴 줄 {d["lost"]}')
    return '\n'.join(out)


__all__ = ['Trace', 'BodyError', 'data', 'report', 'bad_count', 'clean_row', 'why_word', 'origin_host', 'clamp_keep', 'ERR_EVS', 'EVS']
