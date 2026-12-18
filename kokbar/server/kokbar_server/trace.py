"""진단 기록 (trace) — 일이 제대로 흘렀나 · 어디서 어긋났나. 활동 기록(activity.py, 「무엇을 눌렀나」)과 따로 파일 · 따로 화면.

    POST /trace        {project?, bid?, events:[…최대 200], lost?} (text/plain, 64KB) — 허용 origin. 끄면 404 off
    GET  /trace        사람이 보는 화면(trace.html) — 이 컴퓨터에서만
    GET  /trace/data   그 화면의 자료 ?day&id&errors=1&at=HH:MM&page&n  (JSON) — 이 컴퓨터 · 같은 출처만

기록: <dir>/trace/YYYY-MM-DD.jsonl 한 줄 한 사건 {t, src, ev, id?, cid?, ok?, st?, why?, ms?, v?, o?, n?, bt?}.
받는 칸은 허용 목록뿐 — 글 · 입력값 · 쿼리 · 이메일 · 5자리 이상 숫자(id · cid · t · ms · st · n · bt 칸 밖)는 서버가 버린다.
하루 파일 5MB (넘으면 앞부분만, 못 쓴 수는 trace/dropped.json {날짜: 수}). 보관 기본 14일 — trace/ 안의 YYYY-MM-DD.jsonl 만 지운다.
화면 HTML 은 trace.html 한 파일 — 자료 주소는 location.pathname + '/data' (Atelier 가 /__at/trace 에서도 같은 파일을 쓴다). Node 판(kokbar.mjs)과 같은 바이트.
"""
import contextlib
import datetime
import errno
import glob
import json
import math
import os
import re
import sys
import threading
import time

try:
    import fcntl
except ImportError:   # 윈도우 — 아래 .lock.x 만으로 잠근다
    fcntl = None

from . import __version__

MAX_BODY = 64 * 1024
MAX_EVENTS = 200
DAY_MAX = 5 * 1024 * 1024
LOCK_NAME = '.lock'    # trace/.lock — 프로세스 간 잠금 파일 (본문 파일은 rename 하지 않는다)
XLOCK_NAME = '.lock.x'   # flock 이 없는 판(Node)과 맞추는 O_EXCL 잠금 — Node 판은 이것만 쓴다
LOCK_WAIT = 5.0           # 잠금을 기다리는 마감 — flock(LOCK_NB 로 짧게 되풀이) · .lock.x 둘이 한 마감을 나눠 쓴다 (G3K02)
INLINE_WAIT = 0.3         # 수신기가 문의를 받는 길에서 trace 잠금을 기다리는 시간 — 넘으면 뒤에서 쓰게 넘기고 문의는 그대로 간다 (G3K02)
QUEUE_MAX = 2000
PENDING_PREFIX = 'dropped.pending-'   # 잠금을 못 잡았을 때 센 수를 남기는 별도 파일 (dropped.json 에 합치기 전) (G3K04)
# 낡음(3초) < 대기(5초) — 죽은 쓰기가 남긴 .lock.x 를 기다리는 쪽이 한도 안에 깬다 (L2)
LOCK_STALE = 3.0
LOCK_HARD = 120.0           # 살아 있는 pid 라도 이만큼 지나면 낡은 것(pid 재사용 · 멈춘 프로세스) (N04)
PAGE_SIZE = 100
BIDS_N = 2000
KEEP_DEFAULT = 14
ASKS_N = 200
STUCK_MS = 30 * 60 * 1000
BID_RE = re.compile(r'[A-Za-z0-9_-]{8,64}')
ID_RE = re.compile(r'[A-Za-z0-9_-]{1,64}')
WHY_RE = re.compile(r'[a-z0-9.-]{1,40}')
VER_RE = re.compile(r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}')
HOST_RE = re.compile(r'[A-Za-z0-9.:\[\]-]{1,80}')
DAY_RE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')
AT_RE = re.compile(r'([01][0-9]|2[0-3]):[0-5][0-9]')
FILE_RE = re.compile(r'([0-9]{4}-[0-9]{2}-[0-9]{2})\.jsonl')
DIGITS = re.compile(r'[0-9]{5,}')
FIELDS = ('t', 'src', 'ev', 'id', 'cid', 'ok', 'st', 'why', 'ms', 'v', 'o', 'n', 'bt')   # 형식 v1 — 문서 trace.md 의 칸 표와 같아야 한다 (시험)
SRCS = ('rx', 'bar', 'say', 'at', 'ui')
CLICK_BTNS = ('history', 'pick', 'ask', 'more', 'copy', 'marks', 'chat', 'work', 'kokbar')
BAR_EVS = ('bar.mount', 'conn.up', 'conn.down', 'send.ok', 'send.fail', 'chat.gap', 'bar.error', 'bar.click')
EVENTS = ('serve.start', 'serve.stop', 'ask.recv', 'ask.reject', 'ask.dup', 'forge.recv', 'note.say', 'ask.done', 'ask.stuck', 'link.state', 'rx.error',
          'bar.mount', 'conn.up', 'conn.down', 'send.ok', 'send.fail', 'chat.gap', 'bar.error', 'bar.click',
          'link.send', 'link.drop', 'link.inbox', 'card.source', 'proxy.fail',
          'sync.retry', 'recovered', 'note.link', 'state.set', 'nogo.load', 'nogo.block', 'link.stuck', 'ui.error')   # 형식 v1 — trace.md 의 ev 표와 같은 차례
ERR_EVS = ('rx.error', 'bar.error', 'ask.reject', 'ask.stuck', 'conn.down', 'send.fail', 'chat.gap', 'link.drop', 'proxy.fail')
RECV_EVS = ('ask.recv', 'forge.recv')
SAY_WORD = {'진행': 'progress', '완료': 'done', '질문': 'question', '안 함': 'answer'}


def folder(base):
    return os.path.join(base, 'trace')


def off_env():
    """KOKBAR_TRACE=off · false · no · 0 · none · - 면 끔 (say 명령 · 훅이 수신기 없이 쓸 때)"""
    return os.environ.get('KOKBAR_TRACE', '').strip().lower() in ('off', 'false', 'no', '0', 'none', '-')


def num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def count(v, lo, hi):
    v = num(v)
    return int(v) if v is not None and lo <= v <= hi else None


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def ident(v):
    return v if isinstance(v, str) and ID_RE.fullmatch(v) else None


def build(t, src, ev, d):
    """한 줄(dict, 칸 차례 고정) — 모르는 ev · src 면 None. 칸은 허용 목록뿐, 틀린 칸은 뺀다"""
    if src not in SRCS or ev not in EVENTS:
        return None
    r = {'t': t, 'src': src, 'ev': ev}
    if ev == 'bar.click':   # 단추 클릭 — 단추 이름(why)만 남긴다. id · 그 밖 칸은 받지 않는다 (1.0.49)
        w = d.get('why')
        if isinstance(w, str) and w in CLICK_BTNS:
            r['why'] = w
        v = count(d.get('bt'), 0, 10 ** 13)
        if v is not None:
            r['bt'] = v
        return r
    v = ident(d.get('id'))
    if v:
        r['id'] = v
    v = ident(d.get('cid'))
    if v:
        r['cid'] = v
    if isinstance(d.get('ok'), bool):
        r['ok'] = d['ok']
    v = count(d.get('st'), 0, 999)
    if v is not None:
        r['st'] = v
    w = d.get('why')
    if isinstance(w, str) and WHY_RE.fullmatch(w) and not DIGITS.search(w):
        r['why'] = w
    v = count(d.get('ms'), 0, 86400000)
    if v is not None:
        r['ms'] = v
    w = d.get('v')
    if isinstance(w, str) and VER_RE.fullmatch(w):
        r['v'] = w
    w = d.get('o')
    if isinstance(w, str) and HOST_RE.fullmatch(w):
        r['o'] = w
    v = count(d.get('n'), 1, 100000)
    if v is not None:
        r['n'] = v
    v = count(d.get('bt'), 0, 10 ** 13)
    if v is not None:
        r['bt'] = v
    return r


def line_of(r):
    return json.dumps(r, ensure_ascii=False) + '\n'


class BodyError(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def rows_of(body, project, t, origin):
    """막대가 보낸 본문 → (남길 줄, 받은 수, 버린 수). 막대 사건(BAR_EVS)만 받고 src 는 bar 로 못박는다. BodyError(409 project · 400 shape · 413 too-many)"""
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
    rows, bad = [], 0
    for e in events:
        if not isinstance(e, dict) or e.get('ev') not in BAR_EVS:
            bad += 1
            continue
        d = dict(e)
        d['bt'] = e['bt'] if 'bt' in e else e.get('t')   # 막대 시각(막대는 bt, 옛 본문은 t) — 줄의 t 는 받은 시각 (G3K01)
        d['o'] = origin
        rows.append(build(t, 'bar', e['ev'], d))
    good = len(rows)
    lost = count(body.get('lost'), 1, 10 ** 9)
    if lost:   # 막대 링 버퍼가 넘쳐 버린 수
        rows.append(build(t, 'bar', 'bar.error', {'ok': False, 'why': 'lost', 'n': lost, 'o': origin}))
    return rows, good, bad


def bid_of(body):
    b = body.get('bid') if isinstance(body, dict) else None
    return b if isinstance(b, str) and BID_RE.fullmatch(b) else None


class Recent:
    """최근 받은 묶음 id BIDS_N 개 — 넘치면 오래된 것부터 잊는다"""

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


def day_of_ms(t):
    return datetime.datetime.fromtimestamp(t // 1000).strftime('%Y-%m-%d')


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


_NO_LINK = {getattr(errno, n) for n in ('EPERM', 'ENOTSUP', 'EOPNOTSUPP', 'ENOSYS', 'EMLINK', 'EINVAL') if hasattr(errno, n)}


def _lock_id(xp):
    """잠금 한 벌의 이름 — 「pid 시각」 + inode. 새로 잡은 잠금은 이름이 다르다. 없으면 None"""
    try:
        with open(xp, 'rb') as f:
            w = b'-'.join(f.read(64).split()[:2]).decode('latin-1')
        return re.sub(r'[^0-9-]', '', w)[:40] + f'-{os.stat(xp).st_ino}'
    except OSError:
        return None


def _lock_stale(xp):
    age = time.time() - os.stat(xp).st_mtime
    return age > LOCK_STALE and not _lock_owner_alive(xp, age)


def _make_lock(p):
    """잠금 · 깨는 표를 「pid 시각」 이 든 채로 한 번에 만든다(임시 파일 → link) — 만들고 쓰기 전에 멈춘 빈 파일이 낡은 것으로 보이지 않게 (R46-2). 이미 있으면 False"""
    if os.path.exists(p):
        return False
    who = f'{os.getpid()} {int(time.time() * 1000)}\n'
    tmp = f'{p}.tmp-{os.getpid()}-{os.urandom(4).hex()}'
    try:
        with open(tmp, 'w', encoding='ascii') as f:
            f.write(who)
        try:
            os.link(tmp, p)
        except FileExistsError:
            return False
        except OSError as e:
            if e.errno not in _NO_LINK:
                raise
            try:
                with open(p, 'x', encoding='ascii') as f:   # 하드 링크가 없는 디스크
                    f.write(who)
            except FileExistsError:
                return False
        return True
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def break_stale(xp):
    """낡은 .lock.x 깨기 (R46-1) — 「보고 → 지우기」 사이에 남이 새로 잡은 잠금을 지우지 않게, 깨는 표(.lock.x.break-<이름>-<n>)를 쥔 한 프로세스만 다시 보고 지운다.
    표를 쥔 쪽이 죽었으면 다음 번호 표로 잇는다. 표는 그 잠금이 사라진 뒤에만 치운다. 돌려주는 값 = 잠금을 바로 다시 잡아 볼 만한가. Node 판(breakStale)과 같은 이름 · 같은 차례"""
    ident = _lock_id(xp)
    if ident is None:
        return not os.path.lexists(xp)   # 있는데 못 읽으면 깨지 않고 마감까지 기다린다 (R46-4)
    try:
        if not _lock_stale(xp):
            return False
        for n in range(1, 51):
            claim = f'{xp}.break-{ident}-{n}'
            if not _make_lock(claim):
                try:
                    age = time.time() - os.stat(claim).st_mtime
                except OSError:
                    return True
                if _lock_owner_alive(claim, age):
                    return False
                continue
            same = _lock_id(xp) == ident
            if same and not _lock_stale(xp):
                os.unlink(claim)
                return False
            if same:
                os.unlink(xp)
            for i in range(1, n + 1):
                try:
                    os.unlink(f'{xp}.break-{ident}-{i}')
                except OSError:
                    pass
            return True
        return False
    except FileNotFoundError:
        return not os.path.exists(xp)   # 보는 사이 주인이 놓았다 → 다시 잡기 (R46-3)
    except OSError:
        return False


@contextlib.contextmanager
def locked(base, wait=None):
    """용량 검사 · 덧붙이기 · dropped.json 갱신을 프로세스 사이에서 한 번에 한 곳만 — flock(trace/.lock) 다음 O_EXCL(trace/.lock.x, 안에 「pid 시각」).
    죽은 작성자가 남긴 .lock.x(pid 가 없거나 죽음)는 LOCK_STALE 초 뒤 깨고, 살아 있는 작성자의 것은 뺏지 않는다.
    flock 도 LOCK_NB 로 짧게 되풀이해 마감(wait, 기본 LOCK_WAIT 초)을 둔다 — 넘으면 LockTimeout (G3K02)"""
    wait = LOCK_WAIT if wait is None else wait
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    fd = os.open(os.path.join(d, LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644)
    xp = os.path.join(d, XLOCK_NAME)
    got = False
    try:
        end = time.monotonic() + wait
        if fcntl:
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as e:
                    if e.errno not in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES):
                        raise
                if time.monotonic() > end:
                    raise LockTimeout('trace lock timeout')
                time.sleep(0.005)
        spins = 0   # 쉬지 않고 바로 다시 잡기는 100번까지 — 그다음은 마감을 본다 (R46-4)
        while True:
            if _make_lock(xp):
                got = True
                break
            try:
                age = time.time() - os.stat(xp).st_mtime
            except OSError:
                age = 0
                spins += 1
                if spins <= 100:
                    continue
            if age > LOCK_STALE and spins < 100:
                spins += 1
                if break_stale(xp):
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


def count_lost(base, day, n):
    """dropped.json {날짜: 못 쓴 수} 에 더한다. 부르는 쪽이 잠금(locked)을 잡는다"""
    dp = os.path.join(folder(base), 'dropped.json')
    try:
        with open(dp, encoding='utf-8') as f:
            got = json.load(f)
        got = got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        got = {}
    got[day] = (_int(got.get(day)) or 0) + n
    tmp = dp + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(got, ensure_ascii=False))
    os.replace(tmp, dp)


def _save(base, rows, t, wait=None):
    """하루 파일에 붙인다 → 못 쓴 줄 수. 5MB 를 넘기지 않게 들어가는 앞부분만 쓴다. 잠금 마감을 넘기면 LockTimeout.
    잠금 안에서 크기를 보고, 들어갈 줄을 O_APPEND 한 번 쓰기로 덧붙인다 (say 명령 · 수신기가 같이 써도 줄이 안 섞이고 검사가 맞는다)"""
    day = day_of_ms(t)
    path = os.path.join(folder(base), day + '.jsonl')
    with locked(base, wait):
        _flush_pending(base)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        out, lost = [], 0
        for r in rows:
            line = line_of(r).encode('utf-8')
            if not lost and size + len(line) <= DAY_MAX:
                out.append(line)
                size += len(line)
            else:
                lost += 1
        if out:
            data = b''.join(out)
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                while data:
                    data = data[os.write(fd, data):]
            finally:
                os.close(fd)
        if lost:
            count_lost(base, day, lost)
    return lost


def note_lost(base, day, n):
    """잠금을 못 잡아 버린 줄 수를 센다 — 프로세스가 끝나도 남게 별도 파일(dropped.pending-*.json, 임시 파일 → rename 으로 한 번에)에 적는다.
    다음에 잠금을 잡는 쪽이 dropped.json 에 합친다. 파일도 못 쓰면 메모리에 (수신기가 계속 살아 있으면 다음 잠금 때 더한다) (N04 · G3K04)"""
    LAST_DROP['why'] = 'lock-timeout'
    try:
        os.makedirs(folder(base), exist_ok=True)
        name = f'{PENDING_PREFIX}{os.getpid()}-{time.time_ns()}-{os.urandom(3).hex()}.json'
        p = os.path.join(folder(base), name)
        with open(p + '.tmp', 'w', encoding='utf-8') as f:
            f.write(json.dumps({day: n}))
        os.replace(p + '.tmp', p)
    except OSError:
        with _PENDING_LOCK:
            k = (os.path.abspath(str(base)), day)
            _PENDING[k] = _PENDING.get(k, 0) + n


def save(base, rows, t, wait=None):
    """_save 에 「잠금 마감을 넘기면 줄을 버리고 센다」 를 더한 것 → 못 쓴 줄 수"""
    if not rows:
        return 0
    try:
        return _save(base, rows, t, wait)
    except LockTimeout:
        note_lost(base, day_of_ms(t), len(rows))
        return len(rows)


_PENDING, _PENDING_LOCK = {}, threading.Lock()
LAST_DROP = {'why': ''}      # 마지막으로 줄을 버린 이유 (lock-timeout) — 진단용


def _flush_pending(base):
    """잠금 안에서 — 잠금을 못 잡아 버린 줄 수(별도 파일 · 메모리)를 dropped.json 에 더한다"""
    b = os.path.abspath(str(base))
    with _PENDING_LOCK:
        mine = {k: v for k, v in _PENDING.items() if k[0] == b}
        for k in mine:
            del _PENDING[k]
    for (_, day), n in mine.items():
        count_lost(base, day, n)
    for p in sorted(glob.glob(os.path.join(glob.escape(folder(base)), PENDING_PREFIX + '*.json'))):
        try:
            with open(p, encoding='utf-8') as f:
                got = json.load(f)
            for day, n in (got.items() if isinstance(got, dict) else ()):
                if isinstance(day, str) and DAY_RE.fullmatch(day) and _int(n) and n > 0:
                    count_lost(base, day, n)
            os.unlink(p)
        except FileNotFoundError:
            pass
        except ValueError:
            try:
                os.unlink(p)    # 깨진 파일은 세지 못한다 — 남겨 두면 매번 걸린다
            except OSError:
                pass


def lost_counts(base):
    """{날짜: 못 쓴 수} — dropped.json + 아직 합치지 않은 별도 파일"""
    out = {}
    paths = [os.path.join(folder(base), 'dropped.json')] + sorted(glob.glob(os.path.join(glob.escape(folder(base)), PENDING_PREFIX + '*.json')))
    for p in paths:
        try:
            with open(p, encoding='utf-8') as f:
                got = json.load(f)
        except (OSError, ValueError):
            continue
        for day, n in (got.items() if isinstance(got, dict) else ()):
            if isinstance(day, str) and _int(n) and n > 0:
                out[day] = out.get(day, 0) + n
    return out


def purge(base, today, keep):
    """keep 일보다 오래된 YYYY-MM-DD.jsonl 만 지운다 (다른 파일 · 폴더는 손대지 않는다). 지운 수"""
    try:
        names = os.listdir(folder(base))
    except OSError:
        return 0
    cut = (today - datetime.timedelta(days=keep)).strftime('%Y-%m-%d')
    n = 0
    for name in names:
        m = FILE_RE.fullmatch(name)
        if m and m.group(1) < cut:
            try:
                os.remove(os.path.join(folder(base), name))
                n += 1
            except OSError:
                pass
    return n


class Tracer:
    """수신기 자신이 쓰는 사건 — 켜졌을 때만. 날이 바뀌면(처음 포함) 오래된 파일을 지운다"""

    def __init__(self, base, on=True, keep=KEEP_DEFAULT):
        self.base, self.on, self.keep = base, bool(on), keep
        self.lock = threading.Lock()
        self.bids = Recent()
        self.day = ''
        self.warned = False
        self.rejects = {}   # 허용 안 된 origin → [마지막으로 쓴 시각(초), 묶인 수, host:port]
        self.inflight = set()   # 쓰는 중인 묶음 id
        self.q, self.qlock, self.worker = [], threading.Lock(), None   # 잠금이 막혀 뒤로 미룬 줄 (G3K02)

    def reject_origin(self, origin, host, now=None):
        """허용 안 된 origin 의 요청 — 같은 origin 은 1분에 한 줄, 그 사이는 n 으로 묶는다"""
        if not self.on:
            return
        now = time.time() if now is None else now
        with self.lock:
            ent = self.rejects.get(origin)
            if ent and now - ent[0] < 60:
                ent[1] += 1
                return
            if len(self.rejects) >= 200:
                self.rejects.clear()
            n = (ent[1] if ent else 0) + 1
            self.rejects[origin] = [now, 0, host]
        self.emit('ask.reject', ok=False, st=403, why='origin', o=host, n=n if n > 1 else None)

    def flush_rejects(self):
        """끝날 때 — 묶어 두고 못 쓴 수를 한 줄씩"""
        with self.lock:
            left = [(v[2], v[1]) for v in self.rejects.values() if v[1]]
            self.rejects.clear()
        for host, n in left:
            self.emit('ask.reject', ok=False, st=403, why='origin', o=host, n=n)

    def roll(self, now):
        day = now.strftime('%Y-%m-%d')
        if day != self.day:
            self.day = day
            purge(self.base, now.date(), self.keep)

    def write(self, rows, now=None):
        """줄들을 붙인다 → 못 쓴 수. 못 쓰면 OSError. 잠금은 마감(LOCK_WAIT)까지만 기다린다"""
        now = now or datetime.datetime.now()
        with self.lock:
            self.roll(now)
        return save(self.base, rows, int(now.timestamp() * 1000))

    def accept(self, rows, bid, now):
        """POST 로 받은 묶음 — 같은 bid 는 한 번만. 못 쓴 수를 돌려주고, 이미 받았으면 None.
        파일 잠금을 기다리는 동안 self.lock 을 쥐지 않는다 (다른 사건 기록 · 문의가 같이 멈추지 않게)"""
        with self.lock:
            if bid and (bid in self.bids or bid in self.inflight):
                return None
            self.roll(now)
            if bid:
                self.inflight.add(bid)
        try:
            lost = save(self.base, rows, int(now.timestamp() * 1000))
        except BaseException:
            with self.lock:
                self.inflight.discard(bid)
            raise
        with self.lock:
            self.inflight.discard(bid)
            if bid:
                self.bids.add(bid)
        return lost

    def emit(self, ev, src='rx', **f):
        """한 줄 — 문의를 받는 길에서도 부르므로 잠금이 막혀 있어도 INLINE_WAIT 만 기다린다. 못 잡으면 뒤에서 쓰고(마감 LOCK_WAIT),
        그래도 못 쓰면 버리되 센다 — 문의 응답에는 영향이 없다 (G3K02)"""
        if not self.on:
            return
        now = datetime.datetime.now()
        t = int(now.timestamp() * 1000)
        r = build(t, src, ev, f)
        if r is None:
            return
        try:
            with self.lock:
                self.roll(now)
            with self.qlock:
                busy = bool(self.q) or self.worker is not None
            if not busy:
                try:
                    _save(self.base, [r], t, INLINE_WAIT)
                    return
                except LockTimeout:
                    pass
            self.defer(r, t)
        except OSError as e:
            if not self.warned:
                self.warned = True
                sys.stderr.write(f'진단 기록을 쓰지 못했다: {e.__class__.__name__}\n')

    def defer(self, r, t):
        """뒤에서 쓸 줄 — 한 줄 쓰는 스레드가 모아서 한 번 잠금으로 쓴다. 쌓이는 한도(QUEUE_MAX)를 넘으면 버리고 센다"""
        with self.qlock:
            if len(self.q) >= QUEUE_MAX:
                over = True
            else:
                over = False
                self.q.append((r, t))
                if self.worker is None:
                    self.worker = threading.Thread(target=self._drain, name='kokbar-trace', daemon=True)
                    self.worker.start()
        if over:
            note_lost(self.base, day_of_ms(t), 1)

    def _drain(self):
        while True:
            with self.qlock:
                if not self.q:
                    self.worker = None
                    return
                batch, self.q = self.q, []
            days = {}
            for r, t in batch:
                days.setdefault(day_of_ms(t), []).append((r, t))
            for items in days.values():
                try:
                    save(self.base, [r for r, _ in items], items[0][1])
                except OSError as e:
                    if not self.warned:
                        self.warned = True
                        sys.stderr.write(f'진단 기록을 쓰지 못했다: {e.__class__.__name__}\n')

    def finish(self, timeout=LOCK_WAIT + 1):
        """끝날 때 — 뒤에서 쓰던 줄이 있으면 마감까지 기다린다. 아직 쓰기 시작도 못 한 줄은 새 묶음을 더 기다리지 않고
        바로 세어 남긴다(daemon 스레드가 종료와 함께 죽어도 줄이 기록도 계수도 없이 사라지지 않게 — G4K03).
        쓰는 중인 묶음 하나는 그 마감(LOCK_WAIT)까지 기다리고, 그것도 넘으면 그 묶음은 쓰는 쪽이 버리고 센다"""
        with self.qlock:
            left, self.q = self.q, []
        days = {}
        for r, t in left:
            days.setdefault(day_of_ms(t), []).append((r, t))
        w = self.worker
        if w is not None:
            w.join(timeout)
        for items in days.values():
            try:
                save(self.base, [r for r, _ in items], items[0][1], 0)   # 잠금이 비어 있으면 쓰고, 아니면 버리고 센다 (기다리지 않는다)
            except OSError:
                note_lost(self.base, day_of_ms(items[0][1]), len(items))


def emit_file(base, ev, src, **f):
    """수신기 없이(say 명령 · 훅) 한 줄 붙인다 — KOKBAR_TRACE=off 면 안 쓴다. 못 써도 말하기는 그대로"""
    if off_env():
        return
    now = datetime.datetime.now()
    r = build(int(now.timestamp() * 1000), src, ev, f)
    if r is None:
        return
    try:
        save(base, [r], int(now.timestamp() * 1000))
    except OSError:
        pass


# ── 읽기 · 자료 ──────────────────────────────────────
def days(base):
    try:
        names = os.listdir(folder(base))
    except OSError:
        return []
    return sorted((m.group(1) for m in (FILE_RE.fullmatch(n) for n in names) if m), reverse=True)[:60]


def read_rows(base, day):
    """→ (줄 목록, 이유). 이유 '' = 읽음, 'no-trace' = 그날 파일 없음, 'unreadable' = 못 읽음 (Atelier 와 같은 낱말)"""
    try:
        with open(os.path.join(folder(base), day + '.jsonl'), 'rb') as f:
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
            d = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(d, dict):
            continue
        t = count(d.get('t'), 0, 10 ** 13)
        if t is None:
            continue
        r = build(t, d.get('src'), d.get('ev'), d)
        if r is not None:
            out.append(r)
    return out, ''


def eff(r):
    return r.get('bt', r['t'])


_HM = {}


def hm_of(ms):
    """(시, 분) — 줄마다 시각 변환을 하면 하루 한도(65k줄)에서 느리다. 분 단위로 한 번만 바꾸고 기억한다 (G3K06)"""
    k = ms // 60000
    v = _HM.get(k)
    if v is None:
        if len(_HM) > 5000:
            _HM.clear()
        d = datetime.datetime.fromtimestamp(k * 60)
        v = _HM[k] = (d.hour, d.minute)
    return v


def step_of(r):
    s = {'t': eff(r), 'src': r['src'], 'ev': r['ev']}
    for k in ('ok', 'st', 'why', 'ms'):
        if k in r:
            s[k] = r[k]
    return s


def sorted_by(list_, key, reverse=False):
    """안정 정렬 — 같으면 원래 차례 (Node 판과 같게)"""
    idx = sorted(range(len(list_)), key=lambda i: ((-key(list_[i]) if reverse else key(list_[i])), i))
    return [list_[i] for i in idx]


def state_of(steps, now):
    evs = [s['ev'] for s in steps]
    if 'ask.done' in evs:
        return 'done'
    if 'note.say' in evs:
        return 'answered'
    got = any(s['ev'] in RECV_EVS and s.get('ok') is not False for s in steps)
    if not got and any(s.get('ok') is False for s in steps):
        return 'failed'
    if got and now - steps[0]['t'] > STUCK_MS:
        return 'stuck'
    return 'waiting'


def lane_of(r):
    ev = r['ev']
    if ev in ('conn.up', 'conn.down', 'link.state', 'send.fail'):
        return 'conn', ev in ('conn.down', 'send.fail') or (ev == 'link.state' and (r.get('why') or '') not in ('up', 'off'))
    if ev in ('serve.start', 'bar.mount'):
        return 'ver', (r.get('why') or '').startswith('server-')
    if ev == 'ask.reject':
        return 'rej', True
    return None, False


def data(base, project='', on=True, day='', id='', errors=False, at='', page=1, n=None, now=None):
    now = now if now is not None else int(time.time() * 1000)
    have = days(base)
    today = datetime.datetime.fromtimestamp(now // 1000).strftime('%Y-%m-%d')
    if not DAY_RE.fullmatch(day or ''):
        day = today if (today in have or not have) else have[0]
    rows, read_why = read_rows(base, day)
    id = id if ID_RE.fullmatch(id or '') else ''
    at = at if AT_RE.fullmatch(at or '') else ''
    cid2id = {}
    for r in rows:
        if 'id' in r and 'cid' in r:
            cid2id.setdefault(r['cid'], r['id'])

    def key(r):
        if 'id' in r:
            return r['id']
        if 'cid' in r:
            return cid2id.get(r['cid'], 'c:' + r['cid'])
        return None

    groups = {}
    for r in rows:
        k = key(r)
        if k is None:
            continue
        g = groups.get(k)
        if g is None:
            g = groups[k] = {'id': '' if k.startswith('c:') else k, 'cid': '', 'rows': []}
        if 'cid' in r and not g['cid']:
            g['cid'] = r['cid']
        g['rows'].append(r)
    summary = {'asks': 0, 'done': 0, 'stuck': 0, 'rejects': 0, 'conn_down': 0, 'send_fail': 0, 'mismatch': 0, 'errors': 0, 'origin': 0}
    strip = [{'at': f'{i // 6:02d}:{i % 6 * 10:02d}', 'conn': 0, 'conn_bad': 0, 'ver': 0, 'ver_bad': 0, 'rej': 0, 'ask': 0} for i in range(144)]
    for r in rows:
        ev = r['ev']
        amount = r.get('n', 1)
        if ev == 'ask.reject':
            summary['rejects'] += 1
            if r.get('why') == 'origin':
                summary['origin'] += amount
        elif ev == 'conn.down':
            summary['conn_down'] += amount
        elif ev == 'send.fail':
            summary['send_fail'] += amount
        elif ev in ('rx.error', 'bar.error'):
            summary['errors'] += 1
        if (ev == 'link.state' and (r.get('why') or '').startswith('mismatch')) or (ev == 'bar.mount' and (r.get('why') or '').startswith('server-')):
            summary['mismatch'] += 1
        h, m = hm_of(eff(r))
        b = strip[h * 6 + m // 10]
        lane, bad = lane_of(r)
        if lane:
            b[lane] += 1
            if bad and lane != 'rej':
                b[lane + '_bad'] += 1
        elif ev in RECV_EVS:
            b['ask'] += 1
    asks, stuck_rows = [], []
    for k, g in groups.items():
        steps = [step_of(r) for r in sorted_by(g['rows'], eff)]
        st = state_of(steps, now)
        summary['asks'] += 1
        if st == 'done':
            summary['done'] += 1
        last = steps[-1]['t']
        if st == 'stuck':
            summary['stuck'] += 1
            steps.append({'t': now, 'src': 'rx', 'ev': 'ask.stuck', 'ok': False, 'why': 'no-note'})
            row = {'t': now, 'src': 'rx', 'ev': 'ask.stuck'}
            if g['id']:
                row['id'] = g['id']
            if g['cid']:
                row['cid'] = g['cid']
            row['ok'] = False
            row['why'] = 'no-note'
            stuck_rows.append((k, row))
        g['entry'] = {'id': g['id'], 'cid': g['cid'], 'steps': steps, 'first': steps[0]['t'], 'last': last, 'state': st}
    want = None
    if id:
        want = {k for k, g in groups.items() if id in (k, g['id'], g['cid'])}
    for k, g in groups.items():
        e = g['entry']
        if want is not None and k not in want:
            continue
        if errors and e['state'] not in ('failed', 'stuck'):
            continue
        asks.append(e)
    asks = sorted_by(asks, lambda e: e['last'], True)[:ASKS_N]
    items = []
    for r in rows:
        if want is not None and key(r) not in want:
            continue
        items.append(r)
    for k, row in stuck_rows:
        if want is None or k in want:
            items.append(row)
    if errors:
        items = [r for r in items if r.get('ok') is False or r['ev'] in ERR_EVS]
    if at:
        mid = int(at[:2]) * 60 + int(at[3:])
        def near(r):
            h, m = hm_of(eff(r))
            return abs(h * 60 + m - mid) <= 10
        items = [r for r in items if near(r)]
    if n is not None and n >= 1:
        del items[n:]
    total = len(items)
    page_count = max(1, -(-total // PAGE_SIZE))
    page = min(max(1, page), page_count)
    items.reverse()
    return {'ok': read_why != 'unreadable', 'read': 'unreadable' if read_why == 'unreadable' else '', 'project': project, 'server': __version__, 'trace': bool(on), 'day': day, 'days': have, 'summary': summary,
            'strip': strip, 'asks': asks, 'total': total, 'page': page, 'page_count': page_count, 'size': PAGE_SIZE,
            'items': items[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]}


def page():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trace.html'), encoding='utf-8') as f:
        return f.read()


def total_bad(d):
    s = d['summary']
    return s['stuck'] + s['rejects'] + s['conn_down'] + s['send_fail'] + s['mismatch'] + s['errors'] + sum(1 for a in d['asks'] if a['state'] == 'failed')


def render_text(d):
    """kokbar trace 의 사람 글 — AI 세션이 읽는 요약. Node 판과 같은 글"""
    s = d['summary']
    failed = sum(1 for a in d['asks'] if a['state'] == 'failed')
    out = [f"콕바 진단 기록 — {d['day']}" + ('' if d['trace'] else ' (꺼짐)')]
    if d.get('read') == 'unreadable':
        out.append(f"읽기 실패 — {d['day']} 기록 파일을 못 읽었다 (아래 숫자는 믿지 않는다 · 권한 · 디스크를 본다)")
    out.append(f"어긋남 {total_bad(d)}건: 멈춘 문의 {s['stuck']} · 못 받은 문의 {failed} · 거절 {s['rejects']} · 연결 끊김 {s['conn_down']} · 보내기 실패 {s['send_fail']} · 판 어긋남 {s['mismatch']} · 오류 {s['errors']}")
    out.append(f"문의 {s['asks']} · 완료 {s['done']}")
    bad = [a for a in d['asks'] if a['state'] in ('failed', 'stuck')]
    if bad:
        out.append(f'문제 문의 ({len(bad)}):')
        for a in bad:
            flow = ' > '.join(x['ev'] + ('(' + x['why'] + ')' if x.get('why') else '') for x in a['steps'])
            out.append(f"  {a['id'] or a['cid']} {a['state']} {hms(a['first'])} {flow}")
    errs = [r for r in d['items'] if r.get('ok') is False or r['ev'] in ERR_EVS][:20]
    if errs:
        out.append('최근 어긋난 낱건:')
        for r in errs:
            out.append(f"  {hms(eff(r))} {r['src']} {r['ev']}" + ''.join(f' {k}={r[k]}' for k in ('id', 'cid', 'st', 'why', 'n') if k in r))
    if s['origin']:
        out.append(f"허용 안 된 화면에서 온 요청 {s['origin']}건 — kokbar.toml allow-origin 에 넣으세요")
    if not d['summary']['asks'] and not d['items']:
        out.append('기록 없음')
    return '\n'.join(out) + '\n'


def hms(ms):
    return datetime.datetime.fromtimestamp(ms // 1000).strftime('%H:%M:%S')


def folder_size(base):
    n = 0
    try:
        for name in os.listdir(folder(base)):
            try:
                n += os.path.getsize(os.path.join(folder(base), name))
            except OSError:
                pass
    except OSError:
        pass
    return n
