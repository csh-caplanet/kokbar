"""토큰 · 계정 기록 (usage) — AI 가 일할 때마다 어느 계정으로 얼마나 썼나. 문의별로 「문의 읽기」(입력) 와 「답변 쓰기」(출력) 를 나눠 남긴다.

훅을 걸지 않는다. 이 맥에 이미 있는 대화 기록을 **읽기만** 한다.
  Claude  <설정 폴더>/projects/<프로젝트>/<세션>.jsonl + <세션>/subagents/**/*.jsonl  (설정 폴더 = CLAUDE_CONFIG_DIR · ~/.claude · Orca 프로필 home)
  Codex   ~/.codex/sessions/**/*.jsonl  (token_count 의 누적값 차이). auth.json 은 열지 않는다
대화 글 · 경로 · 파일 이름 · 이메일 · accountUuid 는 어디에도 남기지 않는다 (계정 = 이메일 `@` 앞부분, 또는 uuid 해시 앞 4자).

    GET  /usage        사람이 보는 화면(usage.html) — 이 컴퓨터에서만
    GET  /usage/data   그 화면의 자료 ?day&days (JSON) — 이 컴퓨터 · 같은 출처만. 읽을 때 뒤에서 수집을 한 번 시작한다 (기다리지 않는다)

기록: <dir>/usage/YYYY-MM-DD.jsonl  한 줄 = 한 세션 · 한 모델 · 한 계정의 한 묶음 (형식 forge.usage v1)
  {t, tool, acct, model, sid, sub?, ask?, n, in, cw, cr, out}   in=새 입력 cw=캐시에 저장 cr=다시 읽음 out=출력
이어 읽기 커서: <dir>/usage/cursor.json (파일마다 offset · inode, 이미 센 message.id, 아직 줄로 내보내지 않은 호출 pending, say 시각)
  문의에 붙이려고 호출은 먼저 pending 에 두었다가 `say --ask` 때 그 문의로, 아니면 SETTLE_MS(6시간) 뒤 문의 없이 줄이 된다 — 화면 · 합계에는 pending 도 든다.
같이 쓰는 프로세스가 있어도 같은 호출을 두 번 세지 않는다 — usage/.lock · .lock.x (trace 와 같은 방식) 를 잡고 커서를 읽고 쓴다.
Node 판(kokbar.mjs)과 같은 알고리즘 · 같은 값. 이 파일은 표준 라이브러리만 쓰고 이 폴더 밖 모듈을 부르지 않는다
(Atelier 가 경로로 불러 쓴다 — 고정 판에는 release.sh 가 server/atelier/usage.py 로 복사한다).
"""
import contextlib
import bisect
import datetime
import errno
import glob
import hashlib
import json
import os
import re
import threading
import time

try:
    import fcntl
except ImportError:   # 윈도우 — .lock.x 만으로 잠근다
    fcntl = None

KEEP_DEFAULT = 90
SETTLE_MS = 6 * 3600 * 1000      # 이 시간이 지나도 문의에 못 붙은 호출은 문의 없이 줄로 남긴다
CHUNK = 4 * 1024 * 1024
DAY_MAX = 5 * 1024 * 1024
LOCK_WAIT, LOCK_STALE, LOCK_HARD = 5.0, 3.0, 120.0
SAY_KEEP_DAYS = 35               # say 이력 날짜 파일을 이 날수가 지난 뒤에야(그리고 아직 못 처리한 가장 이른 호출보다 앞일 때만) 통째로 지운다
BG_BUDGET = 25.0                 # 뒤에서 도는 수집 한 번의 마감(초)
CLI_BUDGET = 120.0
TICK = 60.0                      # 수신기가 켜져 있는 동안 수집 간격(초) — KOKBAR_USAGE_TICK 로 바꾼다(시험)
ASKS_N = 200
SESS_MAX = 5000
DAY_RE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')
FILE_RE = re.compile(r'([0-9]{4}-[0-9]{2}-[0-9]{2})\.jsonl')
TS_RE = re.compile(r'([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,9}))?(Z|[+-][0-9]{2}:[0-9]{2})')
ID_RE = re.compile(r'[A-Za-z0-9_-]{1,64}')
HEX16 = re.compile(r'[0-9a-f]{16}')
ASK_HEAD = re.compile(r'^- \[[ x]\] ([0-9]{4})-([0-9]{2})-([0-9]{2}) ([0-9]{2}):([0-9]{2}) · (\S+)', re.M)
FIELDS = ('t', 'tool', 'acct', 'model', 'sid', 'sub', 'ask', 'n', 'in', 'cw', 'cr', 'out')   # 형식 v1 — usage.md 의 칸 표 · Schema 와 같아야 한다 (시험)
UNKNOWN = '미확인'
NUM_MAX = 10 ** 12


def folder(base):
    return os.path.join(base, 'usage')


def off_env():
    """KOKBAR_USAGE=off · false · no · 0 · none · - 면 끔 (say 명령 · 시험)"""
    return os.environ.get('KOKBAR_USAGE', '').strip().lower() in ('off', 'false', 'no', '0', 'none', '-')


def tick_secs():
    try:
        v = float(os.environ.get('KOKBAR_USAGE_TICK', ''))
        return v if v > 0 else TICK
    except ValueError:
        return TICK


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def num(v):
    """토큰 칸 — 0 이상 정수만, 아니면 0"""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return 0
    if isinstance(v, float):
        if v != v or v in (float('inf'), float('-inf')):
            return 0
        v = int(v)
    return v if 0 <= v <= NUM_MAX else 0


def sha(s, n=16):
    return hashlib.sha1(s.encode('utf-8')).hexdigest()[:n]


def clock_ms():
    """지금(ms) — 시험이 시간을 앞당길 수 있게 KOKBAR_USAGE_NOW(ms)를 따른다"""
    v = os.environ.get('KOKBAR_USAGE_NOW', '').strip()
    if v.isdigit():
        return int(v)
    return int(time.time() * 1000)


def day_of_ms(t):
    return datetime.datetime.fromtimestamp(t // 1000).strftime('%Y-%m-%d')


def parse_ts(s):
    """ISO 시각 → ms (UTC 기준). 못 읽으면 None"""
    if not isinstance(s, str):
        return None
    m = TS_RE.fullmatch(s)
    if not m:
        return None
    y, mo, d, h, mi, se = (int(m.group(i)) for i in range(1, 7))
    try:
        base = datetime.datetime(y, mo, d, h, mi, se, tzinfo=datetime.timezone.utc)
    except ValueError:
        return None
    ms = int(base.timestamp()) * 1000 + int((m.group(7) or '0')[:3].ljust(3, '0'))
    z = m.group(8)
    if z != 'Z':
        off = (int(z[1:3]) * 60 + int(z[4:6])) * 60000
        ms -= off if z[0] == '+' else -off
    return ms


# ── 잠금 (trace.locked 와 같은 방식 — usage/.lock flock + usage/.lock.x O_EXCL) ────────────
class LockTimeout(OSError):
    pass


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


def _owner_alive(xp, age):
    if age > LOCK_HARD:
        return False
    try:
        with open(xp, 'rb') as f:
            head = f.read(64).split()
        pid = int(head[0])
    except (OSError, ValueError, IndexError):
        return False
    return pid > 0 and _pid_alive(pid)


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
    return age > LOCK_STALE and not _owner_alive(xp, age)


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
                if _owner_alive(claim, age):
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
    wait = LOCK_WAIT if wait is None else wait
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    fd = os.open(os.path.join(d, '.lock'), os.O_RDWR | os.O_CREAT, 0o644)
    xp = os.path.join(d, '.lock.x')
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
                    raise LockTimeout('usage lock timeout')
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
                raise LockTimeout('usage lock timeout')
            time.sleep(0.005)
        yield
    finally:
        if got:
            try:
                os.unlink(xp)
            except OSError:
                pass
        os.close(fd)


# ── 계정 이름 (이메일 앞부분만) ────────────────────────────────────────────────
def home_dir():
    return os.path.expanduser('~')


def claude_roots():
    """대화 기록을 찾을 Claude 설정 폴더들 — CLAUDE_CONFIG_DIR · ~/.claude · Orca 프로필 home. 같은 실제 폴더는 한 번"""
    h = home_dir()
    cand = []
    if os.environ.get('CLAUDE_CONFIG_DIR'):
        cand.append(os.environ['CLAUDE_CONFIG_DIR'])
    cand.append(os.path.join(h, '.claude'))
    for p in sorted(glob.glob(os.path.join(glob.escape(h), 'Library', 'Application Support', 'orca', 'claude-profiles', '*', 'home'))):
        cand.append(p)
    out, seen = [], set()
    for c in cand:
        r = os.path.realpath(c)
        if r not in seen and os.path.isdir(os.path.join(r, 'projects')):
            seen.add(r)
            out.append(r)
    return out


def profile_files():
    """이름을 알아낼 .claude.json 들 — ~/.claude.json · CLAUDE_CONFIG_DIR/.claude.json · Orca 프로필 home/.claude.json"""
    h = home_dir()
    cand = [os.path.join(h, '.claude.json')]
    if os.environ.get('CLAUDE_CONFIG_DIR'):
        cand.append(os.path.join(os.environ['CLAUDE_CONFIG_DIR'], '.claude.json'))
    cand += sorted(glob.glob(os.path.join(glob.escape(h), 'Library', 'Application Support', 'orca', 'claude-profiles', '*', 'home', '.claude.json')))
    out, seen = [], set()
    for c in cand:
        r = os.path.realpath(c)
        if r not in seen and os.path.isfile(r):
            seen.add(r)
            out.append(r)
    return out


def local_part(email):
    if not isinstance(email, str) or '@' not in email:
        return ''
    s = re.sub(r'[^A-Za-z0-9._+-]', '', email.split('@', 1)[0])[:40]
    return s


def read_profile(path):
    """.claude.json 한 개 → [[uuid 해시16, 이름]] — accountUuid 와 이메일 앞부분만 꺼낸다 (나머지는 보관하지 않는다)"""
    with open(path, 'rb') as f:
        d = json.loads(f.read())
    o = d.get('oauthAccount') if isinstance(d, dict) else None
    if not isinstance(o, dict):
        return []
    u, name = o.get('accountUuid'), local_part(o.get('emailAddress'))
    if isinstance(u, str) and u and name:
        return [[sha(u), name]]
    return []


def refresh_profiles(st):
    """커서의 profiles(경로 해시 → [mtime, size, 항목]) 를 최신으로 — 바뀐 파일만 다시 읽는다. accts{해시16: 이름} 에 합친다"""
    prof = st['profiles']
    live = set()
    for p in profile_files():
        k = sha(p)
        live.add(k)
        try:
            s = os.stat(p)
        except OSError:
            continue
        sig = [int(s.st_mtime * 1000), s.st_size]
        cur = prof.get(k)
        if cur and cur[:2] == sig:
            ent = cur[2]
        else:
            try:
                ent = read_profile(p)
            except (OSError, ValueError):
                ent = cur[2] if cur else []
            prof[k] = sig + [ent]
            st['dirty'] = True
        for h, n in ent:
            if st['accts'].get(h) != n:
                st['accts'][h] = n
                st['dirty'] = True
    for k in [k for k in prof if k not in live]:
        del prof[k]
        st['dirty'] = True


def display_names(accts):
    """{해시16: 이름} → 같은 이름이 둘이면 `이름#해시앞4자` 로 가른 {해시16: 표시}"""
    cnt = {}
    for n in accts.values():
        cnt[n] = cnt.get(n, 0) + 1
    return {h: (n + '#' + h[:4] if cnt[n] > 1 else n) for h, n in accts.items()}


def acct_name(a, names, tool='claude'):
    """줄 · pending 의 계정 칸(안정된 키 = 고유번호 해시16) → 보여 줄 이름. 프로필에서 찾고 없으면 claude-<앞 4자> · codex-<앞 4자>, 빈 값이면 미확인"""
    if not a:
        return UNKNOWN
    return names.get(a) or ('codex-' if tool == 'codex' else 'claude-') + a[:4]


def load_aliases(base):
    try:
        with open(os.path.join(folder(base), 'accounts.json'), encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str) and v.strip()} if isinstance(d, dict) else {}


# ── 커서 ────────────────────────────────────────────────────────────────────
def new_state():
    return {'v': 1, 'files': {}, 'seen': {}, 'pending': [], 'owners': {}, 'accts': {}, 'profiles': {}, 'lost': {},
            'bad': 0, 'err': 0, 'at': 0, 'done': False, 'batch': 0, 'unread': 0, 'rok': 0, 'dirty': False}


def load_state(base):
    """→ (상태, 이유). 이유 '' = 읽음 · 'none' = 아직 없음 · 'unreadable' = 있는데 못 읽음"""
    st = new_state()
    p = os.path.join(folder(base), 'cursor.json')
    try:
        with open(p, 'rb') as f:
            d = json.loads(f.read())
    except FileNotFoundError:
        return st, 'none'
    except (OSError, ValueError):
        return st, 'unreadable'
    if not isinstance(d, dict) or d.get('v') != 1:
        return st, 'unreadable'
    for k in ('files', 'seen', 'owners', 'accts', 'profiles', 'lost'):
        if isinstance(d.get(k), dict):
            st[k] = d[k]
    if isinstance(d.get('pending'), list):
        st['pending'] = d['pending']
    for k in ('bad', 'err', 'at', 'batch', 'unread', 'rok'):
        if _int(d.get(k)) is not None:
            st[k] = d[k]
    st['done'] = bool(d.get('done'))
    return st, ''


def save_state(base, st):
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    out = {k: st[k] for k in ('v', 'files', 'seen', 'pending', 'owners', 'accts', 'profiles', 'lost', 'bad', 'err', 'at', 'done', 'batch', 'unread', 'rok')}
    tmp = os.path.join(d, f'cursor.json.tmp-{os.getpid()}')
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    os.replace(tmp, os.path.join(d, 'cursor.json'))


# ── 줄 만들기 · 쓰기 ─────────────────────────────────────────────────────────
def line_of(r):
    return json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n'


def lost_counts(st):
    return {d: n for d, n in st['lost'].items() if isinstance(d, str) and _int(n) and n > 0}


def crash(point):
    """시험용 — KOKBAR_USAGE_CRASH=<지점> 이면 그 지점에서 죽은 것처럼 예외를 던진다 (뒷정리를 하지 않는다). 운영에서는 쓰지 않는다"""
    if os.environ.get('KOKBAR_USAGE_CRASH') == point:
        raise OSError('시험용 중단 ' + point)


def plan_rows(base, st, entries):
    """pending 항목들 → {날짜: [줄 바이트]} 와 (날짜 → 쓰기 전 크기). 묶음 = (날짜, 도구, 계정키, 모델, 세션, 일꾼, 문의). 하루 한도를 넘는 줄은 st['lost'] 에 센다"""
    groups = {}
    for e in entries:
        ts, tool, acct, model, sid, sub, c, i, w, r, o = e[:11]
        ask = e[11] if len(e) > 11 else ''
        key = (day_of_ms(ts), tool, acct, model, sid, 1 if sub else 0, ask)
        g = groups.get(key)
        if g is None:
            g = groups[key] = [0, 0, 0, 0, 0, 0]
        g[0] = max(g[0], ts)
        g[1] += c
        g[2] += i
        g[3] += w
        g[4] += r
        g[5] += o
    byday = {}
    for key in sorted(groups):
        day, tool, acct, model, sid, sub, ask = key
        g = groups[key]
        row = {'t': g[0], 'tool': tool, 'acct': acct, 'model': model, 'sid': sid}
        if sub:
            row['sub'] = True
        if ask:
            row['ask'] = ask
        row.update({'n': g[1], 'in': g[2], 'cw': g[3], 'cr': g[4], 'out': g[5]})
        byday.setdefault(day, []).append(row)
    d = folder(base)
    plan, sizes = {}, {}
    for day, rows in sorted(byday.items()):
        path = os.path.join(d, day + '.jsonl')
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        sizes[day] = size
        out, lost = [], 0
        for r in rows:
            b = line_of(r).encode('utf-8')
            if not lost and size + len(b) <= DAY_MAX:
                out.append(b)
                size += len(b)
            else:
                lost += 1
        if out:
            plan[day] = b''.join(out)
        if lost:
            st['lost'][day] = (_int(st['lost'].get(day)) or 0) + lost
            st['dirty'] = True
    return plan, {day: sizes[day] for day in plan}


def write_all(fd, data):
    while data:
        data = data[os.write(fd, data):]


def write_json_atomic(path, obj):
    tmp = f'{path}.tmp-{os.getpid()}'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(obj, ensure_ascii=False, separators=(',', ':')))
    os.replace(tmp, path)


def commit_rows(base, st, entries):
    """내보낼 항목 → 날짜 파일. 쓰기 전에 의도(묶음 번호 · 파일별 쓰기 전 크기)를 남기고, 쓰고, 커서(묶음 번호 포함)를 저장한 뒤 의도를 지운다.
    어디서 죽어도 다음 수집의 recover 가 의도 · 커서 묶음 번호를 맞춰 보고 되돌리거나 확정한다 → 한 번만 센다. 잠금 안에서만"""
    if not entries:
        return
    plan, sizes = plan_rows(base, st, entries)
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    if plan:
        batch = st['batch'] + 1
        crash('before-intent')
        write_json_atomic(os.path.join(d, 'intent.json'), {'b': batch, 'sizes': sizes})
        crash('after-intent')
        for day in sorted(plan):
            fd = os.open(os.path.join(d, day + '.jsonl'), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                data = plan[day]
                if os.environ.get('KOKBAR_USAGE_CRASH') == 'partial':
                    write_all(fd, data[:max(1, len(data) // 2)])
                    crash('partial')
                write_all(fd, data)
            finally:
                os.close(fd)
            crash('written')
        st['batch'] = batch
    st['dirty'] = True
    crash('before-cursor')
    save_state(base, st)
    st['dirty'] = False
    crash('after-cursor')
    try:
        os.unlink(os.path.join(d, 'intent.json'))
    except OSError:
        pass


class IntentError(Exception):
    """usage/intent.json 이 있는데 못 읽거나 깨졌다 — 되돌릴 근거를 잃지 않게 지우지 않고 이번 수집을 멈춘다"""


def read_intent(base):
    """→ (이유, 의도). 이유 'none' = 파일 없음 · 'ok' · 'unreadable' = 있는데 못 읽음 · 깨짐(JSON · 모양)"""
    ip = os.path.join(folder(base), 'intent.json')
    try:
        with open(ip, 'rb') as f:
            it = json.loads(f.read())
    except FileNotFoundError:
        return 'none', None
    except (OSError, ValueError):
        return 'unreadable', None
    if not (isinstance(it, dict) and _int(it.get('b')) is not None and isinstance(it.get('sizes'), dict)):
        return 'unreadable', None
    if not all(DAY_RE.fullmatch(d) and _int(n) is not None and n >= 0 for d, n in it['sizes'].items()):   # 되돌릴 크기를 모르면 멈춘다 (G7U02)
        return 'unreadable', None
    return 'ok', it


def recover(base, st, why):
    """이전 수집이 쓰는 도중 죽었으면 — 의도가 있고 커서가 그 묶음을 확정하지 않았으면 날짜 파일을 쓰기 전 크기로 되돌린다. 확정했으면 의도만 지운다.
    의도를 못 읽거나 깨졌으면(없는 것과 다르다) 지우지 않고 IntentError — 얼마나 썼는지 모르니 지금 다시 세면 두 번 센다"""
    ip = os.path.join(folder(base), 'intent.json')
    state, it = read_intent(base)
    if state == 'none':
        return
    if state == 'unreadable':
        raise IntentError(ip)
    if why != 'unreadable' and it['b'] > st['batch']:
        for day, size in it['sizes'].items():
            path = os.path.join(folder(base), day + '.jsonl')
            try:
                if os.path.getsize(path) > size:
                    if size == 0:
                        os.unlink(path)
                    else:
                        os.truncate(path, size)
            except OSError:
                pass
    try:
        os.unlink(ip)
    except OSError:
        pass


def purge(base, today, keep):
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


# ── 읽기: 한 줄씩 ────────────────────────────────────────────────────────────
class Ctx:
    def __init__(self, st, cutoff_ms, root):
        self.st, self.cutoff, self.root = st, cutoff_ms, root
        self.calls = 0
        self.bad = 0
        self.unread = 0     # 읽어야 하는데 못 연 원본 파일(폴더) 수
        self.skip = False   # 못 읽는 커서를 버렸을 때 — 이미 센 줄을 다시 세지 않게 지금 끝까지는 건너뛴다


def new_file(kind, sid, sub, par, inproj):
    return {'off': 0, 'ino': 0, 'k': kind, 'sid': sid, 'sub': 1 if sub else 0, 'par': par, 'cur': '', 'inproj': inproj, 'lastts': 0, 'model': '', 'cx': [0, 0, 0, 0]}


def in_root(cwd, root):
    return isinstance(cwd, str) and (cwd == root or cwd.startswith(root + os.sep))


def owner_at(owners, ts):
    """부모 세션의 계정 변화표 [[ts, 해시]] 에서 ts 이하 중 마지막 — 없으면 ''"""
    cur = ''
    for t, h in owners:
        if t <= ts:
            cur = h
        else:
            break
    return cur


def add_call(ctx, ts, tool, acct, model, sid, sub, c, i, w, r, o):
    ctx.st['pending'].append([ts, tool, acct, model, sid, 1 if sub else 0, c, i, w, r, o])
    ctx.st['dirty'] = True
    ctx.calls += c


def claude_line(ctx, fs, line):
    owner = b'"accountUuid"' in line and len(line) < 4000
    if b'"usage"' not in line and not owner:
        return
    try:
        d = json.loads(line)
    except ValueError:
        ctx.bad += 1
        return
    if not isinstance(d, dict):
        return
    t = d.get('type')
    if t == 'session-owner':
        u = d.get('accountUuid')
        if isinstance(u, str) and u:
            h = sha(u)
            fs['cur'] = h
            tl = ctx.st['owners'].setdefault(fs['sid'], [])
            if not fs['sub'] and (not tl or tl[-1][1] != h):
                tl.append([fs['lastts'], h])
                ctx.st['dirty'] = True
        return
    if t != 'assistant':
        return
    if fs['inproj'] < 0:
        fs['inproj'] = 1 if in_root(d.get('cwd'), ctx.root) else 0
    if fs['inproj'] != 1:
        return
    m = d.get('message')
    u = m.get('usage') if isinstance(m, dict) else None
    ts = parse_ts(d.get('timestamp'))
    if not isinstance(u, dict) or ts is None:
        return
    if ts > fs['lastts']:
        fs['lastts'] = ts
    if ts < ctx.cutoff:
        return
    model = m.get('model')
    if not isinstance(model, str) or not model or model.startswith('<'):
        return
    vals = [num(u.get('input_tokens')), num(u.get('cache_creation_input_tokens')), num(u.get('cache_read_input_tokens')), num(u.get('output_tokens'))]
    mid = m.get('id') if isinstance(m.get('id'), str) and m.get('id') else (d.get('uuid') if isinstance(d.get('uuid'), str) and d.get('uuid') else '')
    c = 1
    if mid:
        k = sha(mid, 12)
        old = ctx.st['seen'].get(k)
        if old is None:
            ctx.st['seen'][k] = vals + [ts // 86400000]
        else:
            delta = [max(0, vals[x] - old[x]) for x in range(4)]
            if not any(delta):
                return
            for x in range(4):
                if delta[x]:
                    old[x] = vals[x]
            vals, c = delta, 0
        ctx.st['dirty'] = True
    if not any(vals):
        return
    sub = fs['sub'] or d.get('isSidechain') is True
    acct = fs['cur'] or (owner_at(ctx.st['owners'].get(fs['par'], []), ts) if fs['sub'] else '')
    add_call(ctx, ts, 'claude', acct, model, fs['sid'], sub, c, *vals)


def codex_line(ctx, fs, line):
    if b'"session_meta"' in line:
        kind = 'meta'
    elif b'"turn_context"' in line:
        kind = 'turn'
    elif b'"total_token_usage"' in line:
        kind = 'tok'
    else:
        return
    try:
        d = json.loads(line)
    except ValueError:
        ctx.bad += 1
        return
    if not isinstance(d, dict):
        return
    p = d.get('payload')
    p = p if isinstance(p, dict) else {}
    t = d.get('type')
    if kind == 'meta' and t == 'session_meta':
        if fs['inproj'] < 0:
            fs['inproj'] = 1 if in_root(p.get('cwd'), ctx.root) else 0
        a = p.get('creator_account_id')
        if isinstance(a, str) and a:
            fs['cur'] = sha(a)   # 고유번호 원문은 남기지 않는다 — 안정된 짧은 키만
    elif kind == 'turn' and t == 'turn_context':
        if isinstance(p.get('model'), str) and p['model']:
            fs['model'] = p['model']
    elif kind == 'tok' and t == 'event_msg' and p.get('type') == 'token_count':
        if fs['inproj'] != 1:
            return
        info = p.get('info')
        tu = info.get('total_token_usage') if isinstance(info, dict) else None
        ts = parse_ts(d.get('timestamp'))
        if not isinstance(tu, dict) or ts is None:
            return
        inp, cached, cw, out = num(tu.get('input_tokens')), num(tu.get('cached_input_tokens')), num(tu.get('cache_write_input_tokens')), num(tu.get('output_tokens'))
        cur = [max(0, inp - cached - cw), cw, cached, out]   # in · cw · cr · out (OpenAI 쪽 input 은 캐시를 포함한다고 보고 뺀다)
        cx = fs['cx']
        delta = [max(0, cur[x] - cx[x]) for x in range(4)]
        for x in range(4):
            if cur[x] > cx[x]:
                cx[x] = cur[x]
        ctx.st['dirty'] = True
        if ts < ctx.cutoff or not any(delta):
            return
        add_call(ctx, ts, 'codex', fs['cur'], fs['model'] or 'unknown', fs['sid'], False, 1, *delta)


def scan_file(ctx, path, fs, deadline):
    """파일 하나를 이어 읽는다 → (끝까지 읽었나). offset 은 마지막으로 끝낸 줄 다음까지만 — 끝이 잘린 줄은 다음에"""
    try:
        s = os.stat(path)
    except OSError:
        return True
    if fs['ino'] != s.st_ino or s.st_size < fs['off']:
        keep = fs['cx']
        fs.update(new_file(fs['k'], fs['sid'], fs['sub'], fs['par'], fs['inproj']))
        fs['cx'] = keep
        fs['ino'] = s.st_ino
        ctx.st['dirty'] = True
    if ctx.skip and fs['off'] == 0 and not fs.get('seen_once'):
        fs['off'] = s.st_size
        fs['seen_once'] = 1
        ctx.st['dirty'] = True
        return True
    if s.st_size == fs['off']:
        return True
    handler = claude_line if fs['k'] == 'c' else codex_line
    try:
        f = open(path, 'rb')
    except OSError:
        ctx.st['err'] += 1
        ctx.unread += 1
        ctx.st['dirty'] = True
        return True
    with f:
        f.seek(fs['off'])
        carry = b''
        while True:
            if time.monotonic() > deadline:
                return False
            data = f.read(CHUNK)
            if not data:
                break
            data = carry + data
            j = data.rfind(b'\n')
            if j < 0:
                carry = data
                continue
            for line in data[:j].split(b'\n'):
                if line:
                    handler(ctx, fs, line)
            fs['off'] += j + 1
            carry = data[j + 1:]
            ctx.st['dirty'] = True
    return True


def enc_dir(root):
    """Claude 가 프로젝트 폴더 이름을 만드는 법 — 영숫자가 아닌 글자는 모두 -"""
    return re.sub(r'[^A-Za-z0-9]', '-', root)


def claude_files(root, errs=None):
    """→ [(경로, 종류, sid, 일꾼, 부모 sid, inproj 초기값)] 메인 세션 먼저, 일꾼 나중"""
    main, subs = [], []
    e = enc_dir(root)
    for cr in claude_roots():
        pd = os.path.join(cr, 'projects')
        try:
            names = sorted(os.listdir(pd))
        except OSError:
            if errs is not None:
                errs.append(pd)
            continue
        for name in names:
            if name != e and not name.startswith(e + '-'):
                continue
            ini = 1 if name == e else -1
            d = os.path.join(pd, name)
            try:
                ents = sorted(os.listdir(d))
            except OSError:
                if errs is not None:
                    errs.append(d)
                continue
            for n in ents:
                p = os.path.join(d, n)
                if n.endswith('.jsonl') and os.path.isfile(p):
                    main.append((p, 'c', n[:-6][:8], 0, n[:-6][:8], ini))
                elif os.path.isdir(os.path.join(p, 'subagents')):
                    for dp, _dn, fn in sorted(os.walk(os.path.join(p, 'subagents'))):
                        for x in sorted(fn):
                            if x.endswith('.jsonl'):
                                subs.append((os.path.join(dp, x), 'c', n[:8], 1, n[:8], ini))
    return main + subs


def codex_files(now_ms, keep, errs=None):
    """폴더 날짜가 아니라 파일 수정 시각으로 고른다 — 오래전에 시작해 오늘 다시 연 세션도 읽는다"""
    base = os.path.join(home_dir(), '.codex', 'sessions')
    out = []
    cut = (now_ms - (keep + 1) * 86400000) / 1000.0
    if not os.path.isdir(base):
        return out
    for y in _ls(base, errs):
        for m in _ls(os.path.join(base, y), errs):
            for d in _ls(os.path.join(base, y, m), errs):
                dd = os.path.join(base, y, m, d)
                for n in _ls(dd, errs):
                    if not n.endswith('.jsonl'):
                        continue
                    p = os.path.join(dd, n)
                    try:
                        if os.stat(p).st_mtime < cut:
                            continue
                    except OSError:
                        continue
                    mm = re.search(r'-([0-9a-f]{8})-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.jsonl$', n)
                    sid = mm.group(1) if mm else sha(n, 8)
                    out.append((p, 'x', sid, 0, sid, -1))
    return out


def _ls(p, errs=None):
    try:
        return sorted(os.listdir(p))
    except OSError:
        if errs is not None:
            errs.append(p)
        return []


# ── 수집 ────────────────────────────────────────────────────────────────────
def ask_ms_of(asks_dir, ask):
    """asks.md 머리 `- [ ] YYYY-MM-DD HH:MM · <id>` 에서 그 문의가 생긴 분(지역 시각) → ms. 없으면 0"""
    try:
        with open(os.path.join(asks_dir, 'asks.md'), encoding='utf-8') as f:
            text = f.read()
    except (OSError, ValueError):
        return 0
    for m in ASK_HEAD.finditer(text):
        if m.group(6) == ask:
            try:
                return int(datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))).timestamp() * 1000)
            except ValueError:
                return 0
    return 0


def session_env():
    """지금 세션 id 앞 8자 — Claude 는 CLAUDE_CODE_SESSION_ID. Codex 변수는 확인하지 못해 CODEX_THREAD_ID · CODEX_SESSION_ID 를 있으면 쓴다(미확인)"""
    for k in ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'CODEX_SESSION_ID'):
        v = os.environ.get(k, '').strip()
        if v:
            return v[:8]
    return ''


def says_dir(base):
    return os.path.join(folder(base), 'says')


def record_say(base, sid, ask, ask_ms, now_ms):
    """say 이력 한 줄 — {s: 세션 앞 8자, a: 문의, m: 문의가 생긴 시각, t: say 시각}. 날짜별 파일(usage/says/YYYY-MM-DD.jsonl)에 O_APPEND 한 번 —
    잠금 · 커서 · 수집이 없고, 다시 쓰거나 rename 하는 곳도 없어 수집과 동시에 해도 안 사라진다"""
    d = says_dir(base)
    os.makedirs(d, exist_ok=True)
    line = (json.dumps({'s': sid, 'a': ask, 'm': ask_ms, 't': now_ms}, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
    fd = os.open(os.path.join(d, day_of_ms(now_ms) + '.jsonl'), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        write_all(fd, line)
    finally:
        os.close(fd)


def load_says(base, from_ts):
    """from_ts 가 든 날(의 하루 전)부터의 say 이력 → {세션: ([say 시각], [문의가 생긴 시각], [문의])} (시각 순). 없는 폴더는 빈 것, 못 읽으면 OSError"""
    d = says_dir(base)
    try:
        names = sorted(n for n in os.listdir(d) if FILE_RE.fullmatch(n))
    except FileNotFoundError:
        return {}
    first = day_of_ms(from_ts - 86400000)
    rows = []
    for n in names:
        if n[:10] < first:
            continue
        try:
            with open(os.path.join(d, n), 'rb') as f:
                data = f.read()
        except FileNotFoundError:
            continue
        j = data.rfind(b'\n')
        for line in data[:j].split(b'\n') if j >= 0 else ():
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if isinstance(x, dict) and isinstance(x.get('s'), str) and isinstance(x.get('a'), str) and _int(x.get('t')) is not None:
                rows.append((x['t'], _int(x.get('m')) or 0, x['s'], x['a']))
    rows.sort(key=lambda r: r[0])
    idx = {}
    for t, m, sid, a in rows:
        e = idx.setdefault(sid, ([], [], []))
        e[0].append(t)
        e[1].append(m)
        e[2].append(a)
    return idx


def ask_of(idx, sid, ts):
    """세션 sid 의 호출 시각 ts 가 붙을 문의 — ts 이후 첫 say 가 그 호출을 맡는다(시작 = max(그 세션의 바로 앞 say 시각, 문의가 생긴 시각) < ts <= say 시각). 없으면 ''.
    언제 읽어도 같은 결과"""
    e = idx.get(sid)
    if not e:
        return ''
    i = bisect.bisect_left(e[0], ts)
    if i >= len(e[0]):
        return ''
    start = max(e[0][i - 1] if i else 0, e[1][i])
    return e[2][i] if ts > start else ''


def purge_says(base, now_ms, earliest_ms):
    """35일이 지났고 그 날짜가 아직 처리 못 한 가장 이른 호출(earliest_ms, 없으면 None)의 날보다 앞인 이력 파일을 통째로 지운다. 다시 쓰지 않는다"""
    try:
        names = os.listdir(says_dir(base))
    except OSError:
        return 0
    cut = day_of_ms(now_ms - SAY_KEEP_DAYS * 86400000)
    if earliest_ms is not None:
        cut = min(cut, day_of_ms(earliest_ms))
    n = 0
    for name in names:
        if FILE_RE.fullmatch(name) and name[:10] < cut:
            try:
                os.remove(os.path.join(says_dir(base), name))
                n += 1
            except OSError:
                pass
    return n


def run_collect(base, root, st, budget, now_ms, keep, skip=False):
    """수집 한 번 (잠금 안에서). 커서 st 를 갱신한다 → Ctx"""
    deadline = time.monotonic() + budget
    ctx = Ctx(st, now_ms - keep * 86400000, root)
    ctx.skip = skip
    refresh_profiles(st)
    errs = []
    files = claude_files(root, errs) + codex_files(now_ms, keep, errs)
    live = set()
    done = True
    seen_files = 0
    for path, kind, sid, sub, par, ini in files:
        k = sha(path)
        live.add(k)
        fs = st['files'].get(k)
        if fs is None:
            fs = st['files'][k] = new_file(kind, sid, sub, par, ini)
            st['dirty'] = True
        seen_files += 1
        if not scan_file(ctx, path, fs, deadline):
            done = False
            break
    if done:
        for k in [k for k in st['files'] if k not in live]:
            del st['files'][k]
            st['dirty'] = True
        ctx.unread += len(errs)
        un, ok = ctx.unread, max(0, seen_files - ctx.unread)
        if st['unread'] != un or st['rok'] != ok:
            st['unread'], st['rok'] = un, ok
            st['dirty'] = True
    st['bad'] += ctx.bad
    if ctx.bad:
        st['dirty'] = True
    cut_day = (now_ms - keep * 86400000) // 86400000
    old = [k for k, v in st['seen'].items() if len(v) > 4 and v[4] < cut_day]
    for k in old:
        del st['seen'][k]
    if old:
        st['dirty'] = True
    st['done'] = done
    st['at'] = now_ms
    return ctx


def flush_pending(st, now_ms, idx):
    """pending 중 (1) say 이력에 맞는 호출은 그 문의를 붙여, (2) SETTLE_MS 지난 것은 문의 없이 내보낼 목록으로 → 내보낼 항목들. st['pending'] 에서는 뺀다.
    실제 쓰기는 commit_rows"""
    keep, out = [], []
    for e in st['pending']:
        ts = e[0]
        ask = ask_of(idx, e[4], ts)
        if ask:
            out.append(e[:11] + [ask])
        elif now_ms - ts > SETTLE_MS:
            out.append(e[:11])
        else:
            keep.append(e)
    if out:
        st['pending'] = keep
        st['dirty'] = True
    return out


def pending_says(base, st):
    if not st['pending']:
        return {}
    return load_says(base, min(e[0] for e in st['pending']))


def collect(base, root, budget=BG_BUDGET, wait=None, now_ms=None, keep=KEEP_DEFAULT):
    """대화 기록을 이어 읽어 pending 에 더하고, say 이력에 맞는 호출은 그 문의에 붙여 내보낸다. 수신기 · 화면 · usage 명령만 부른다 — say 는 부르지 않는다.
    어떤 실패도 부른 쪽에는 예외로 가지 않는다 → {'ok', 'busy'?, 'calls', 'bad', 'done', 'error'?}"""
    if off_env():
        return {'ok': True, 'off': True, 'calls': 0, 'bad': 0, 'done': True}
    now_ms = clock_ms() if now_ms is None else now_ms
    try:
        with locked(base, LOCK_WAIT if wait is None else wait):
            st, why = load_state(base)
            if why == 'unreadable':
                st = new_state()      # 못 읽는 커서는 버린다 — 이미 센 줄을 다시 세지 않도록 지금 있는 기록은 건너뛰고 앞으로 생길 것부터 센다
                st['err'] += 1
            recover(base, st, why)
            ctx = run_collect(base, root, st, budget, now_ms, keep, skip=(why == 'unreadable'))
            out = flush_pending(st, now_ms, pending_says(base, st))
            purge(base, datetime.datetime.fromtimestamp(now_ms / 1000).date(), keep)
            commit_rows(base, st, out)
            if st['dirty'] or why:
                save_state(base, st)
            if st['done'] and st['unread'] == 0:   # 끝까지 읽었고 원본 읽기도 다 됐을 때만 — 아니면 아직 붙일 호출이 있을 수 있다
                purge_says(base, now_ms, min((e[0] for e in st['pending']), default=None))
            return {'ok': True, 'calls': ctx.calls, 'bad': ctx.bad, 'done': st['done']}
    except LockTimeout:
        return {'ok': True, 'busy': True, 'calls': 0, 'bad': 0, 'done': False}
    except IntentError:
        return {'ok': False, 'error': 'IntentUnreadable', 'calls': 0, 'bad': 0, 'done': False}
    except Exception as e:   # noqa: BLE001 — 기록이 say · 수신기를 막지 않는다
        return {'ok': False, 'error': e.__class__.__name__, 'calls': 0, 'bad': 0, 'done': False}


def note_say(base, ask, ask_ms=0, sid=None, now_ms=None):
    """kokbar say · kb say 가 끝난 뒤 — say 이력 한 줄만 남긴다. 수집은 하지 않는다(수신기 · 화면 · usage 명령이 호출 시각으로 붙인다). 어떤 실패도 조용히"""
    try:
        if off_env():
            return False
        ident = ID_RE.fullmatch(ask or '') and ask or ''
        sid = session_env() if sid is None else sid
        if not (ident and sid):
            return False
        record_say(base, sid, ident, ask_ms, clock_ms() if now_ms is None else now_ms)
        return True
    except Exception:   # noqa: BLE001
        return False


def on_say(asks_dir, root, ask, base=None):
    """cli 의 say 끝 — 문의 시각(asks.md)을 읽어 이력만 남긴다"""
    try:
        ident = ID_RE.fullmatch(ask or '') and ask or ''
        return note_say(base or asks_dir, ident, ask_ms_of(asks_dir, ident) if ident else 0)
    except Exception:   # noqa: BLE001
        return False


_BG = {}
_BG_LOCK = threading.Lock()


def kick(base, root, budget=BG_BUDGET, keep=KEEP_DEFAULT):
    """뒤에서 수집 한 번 — 이미 돌고 있으면 건너뛴다. 기다리지 않는다"""
    if off_env():
        return False
    k = os.path.abspath(str(base))
    with _BG_LOCK:
        t = _BG.get(k)
        if t is not None and t.is_alive():
            return False
        t = threading.Thread(target=lambda: collect(base, root, budget=budget, wait=LOCK_WAIT, keep=keep), name='kokbar-usage', daemon=True)
        _BG[k] = t
        t.start()
    return True


def loop(base, root, stop, keep=KEEP_DEFAULT):
    """수신기가 켜져 있는 동안 TICK 초마다 — stop(Event) 이 켜지면 끝"""
    while not stop.is_set():
        collect(base, root, budget=BG_BUDGET, wait=LOCK_WAIT, keep=keep)
        if stop.wait(tick_secs()):
            return


# ── 읽기 · 자료 ──────────────────────────────────────────────────────────────
def days(base):
    try:
        names = os.listdir(folder(base))
    except OSError:
        return []
    return sorted((m.group(1) for m in (FILE_RE.fullmatch(n) for n in names) if m), reverse=True)[:120]


def read_rows(base, day):
    """→ (줄 목록, 이유). '' 읽음 · 'no-usage' 그날 파일 없음 · 'unreadable' 못 읽음. 깨진 줄은 건너뛰고 센다"""
    try:
        with open(os.path.join(folder(base), day + '.jsonl'), 'rb') as f:
            data = f.read()
    except FileNotFoundError:
        return [], 'no-usage', 0
    except OSError:
        return [], 'unreadable', 0
    out, bad = [], 0
    for line in data.split(b'\n'):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            bad += 1
            continue
        r = clean_row(d)
        if r is None:
            bad += 1
        else:
            out.append(r)
    return out, '', bad


def clean_row(d):
    if not isinstance(d, dict):
        return None
    t, tool = _int(d.get('t')), d.get('tool')
    if t is None or tool not in ('claude', 'codex') or not isinstance(d.get('acct'), str) or not isinstance(d.get('model'), str) or not isinstance(d.get('sid'), str):
        return None
    ask = d.get('ask')
    return {'t': t, 'tool': tool, 'acct': d['acct'], 'model': d['model'], 'sid': d['sid'], 'sub': d.get('sub') is True, 'ask': ask if isinstance(ask, str) else '',
            'n': num(d.get('n')), 'in': num(d.get('in')), 'cw': num(d.get('cw')), 'cr': num(d.get('cr')), 'out': num(d.get('out'))}


def _add(acc, r):
    for k in ('n', 'in', 'cw', 'cr', 'out'):
        acc[k] += r[k]


def _zero(**kw):
    z = dict(kw)
    z.update({'n': 0, 'in': 0, 'cw': 0, 'cr': 0, 'out': 0})
    return z


def _total(a):
    return a['in'] + a['cw'] + a['cr'] + a['out']


def _sorted(vals, name):
    return sorted(vals, key=lambda a: (-_total(a), a[name]))


def _real_day(day):
    """달력에 있는 날짜인가 — 2026-02-30 처럼 없는 날짜는 틀린 글자와 같이 본다(오늘)"""
    if not DAY_RE.fullmatch(day or '') or day < '1970':
        return False
    try:
        datetime.datetime.strptime(day, '%Y-%m-%d')
    except ValueError:
        return False
    return True


def data(base, project='', on=True, day='', days_n=0, version='', now=None, aliases=None):
    """/usage/data · kokbar usage --json 의 자료. 날짜 하나(day) 또는 오늘(day)까지 days_n 일(기본 7). pending 도 든다"""
    now = now if now is not None else clock_ms()
    have = days(base)
    today = day_of_ms(now)
    valid = _real_day(day)
    one = valid and not days_n
    end = day if valid else today
    n = 1 if one else (days_n if 1 <= days_n <= 120 else 7)
    endd = datetime.datetime.strptime(end, '%Y-%m-%d').date()
    window = [(endd - datetime.timedelta(days=i)).strftime('%Y-%m-%d') for i in range(n)]
    st, why = load_state(base)
    read_why = 'unreadable' if why == 'unreadable' else ''
    rows, bad = [], 0
    for dd in window:
        rs, w, b = read_rows(base, dd)
        if w == 'unreadable':
            read_why = 'unreadable'
        rows += rs
        bad += b
    if not read_why and st['unread'] > 0:   # 원본 파일을 못 열었다 — 하나도 못 읽었으면 실패, 일부면 일부 빠짐
        read_why = 'unreadable' if st['rok'] == 0 else 'partial'
    intent_bad = read_intent(base)[0] == 'unreadable'   # 의도 기록을 못 읽거나 깨졌다 — 수집이 멈춰 있다
    if intent_bad:
        read_why = 'unreadable'
    try:
        idx = pending_says(base, st)   # 아직 못 붙인 호출이 붙을 문의 (읽기만 한다)
    except OSError:
        idx = {}
    names = display_names(st['accts'])
    for e in st['pending']:
        if len(e) >= 11 and day_of_ms(e[0]) in window:
            rows.append({'t': e[0], 'tool': e[1], 'acct': e[2], 'model': e[3], 'sid': e[4], 'sub': bool(e[5]), 'ask': ask_of(idx, e[4], e[0]),
                         'n': e[6], 'in': e[7], 'cw': e[8], 'cr': e[9], 'out': e[10]})
    al = load_aliases(base) if aliases is None else aliases
    tot = _zero()
    by_acct, by_model, by_day, by_ask = {}, {}, {}, {}
    sess_ask = {}
    for r in rows:
        nm = acct_name(r['acct'], names, r['tool'])
        a = al.get(nm, al.get(r['acct'], nm))
        _add(tot, r)
        _add(by_acct.setdefault((r['tool'], a), _zero(tool=r['tool'], acct=a)), r)
        _add(by_model.setdefault((r['tool'], r['model']), _zero(tool=r['tool'], model=r['model'])), r)
        _add(by_day.setdefault(day_of_ms(r['t']), _zero(day=day_of_ms(r['t']))), r)
        _add(by_ask.setdefault(r['ask'], _zero(ask=r['ask'])), r)
        sess_ask.setdefault(r['ask'], set()).add(r['sid'])
    asks = _sorted([dict(v, sessions=len(sess_ask[k])) for k, v in by_ask.items()], 'ask')
    res = {'ok': read_why != 'unreadable', 'read': read_why, 'unread': st['unread'], 'intent': 'unreadable' if intent_bad else '', 'project': project, 'server': version, 'usage': bool(on), 'day': end, 'span': n,
           'days': have, 'window': window, 'totals': tot,
           'accts': _sorted(list(by_acct.values()), 'acct'), 'models': _sorted(list(by_model.values()), 'model'),
           'by_day': sorted(by_day.values(), key=lambda a: a['day'], reverse=True), 'asks': asks[:ASKS_N], 'asks_total': len(asks),
           'pending': len(st['pending']), 'collect': {'at': st['at'], 'done': st['done'], 'bad': st['bad'], 'err': st['err'], 'none': why == 'none'},
           'bad_rows': bad, 'lost': sum(lost_counts(st).get(d, 0) for d in window)}
    return res


def page():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'usage.html'), encoding='utf-8') as f:
        return f.read()


def render_text(d):
    """kokbar usage 의 사람 글 — Node 판과 같은 글"""
    t = d['totals']
    out = [f"토큰 · 계정 기록 — {d['window'][-1]} ~ {d['window'][0]}" if d['span'] > 1 else f"토큰 · 계정 기록 — {d['day']}"]
    if not d['usage']:
        out[0] += ' (꺼짐)'
    if d.get('intent') == 'unreadable':
        out.append('읽기 실패 — 수집 의도 기록(usage/intent.json)을 못 읽거나 깨져서 수집을 멈췄다 (두 번 세지 않으려고 지우지 않았다 · 권한을 보고, 안 되면 usage 폴더를 지워 처음부터 다시 센다)')
    elif d.get('read') == 'unreadable':
        out.append(f"읽기 실패 — 대화 기록 파일 {d.get('unread', 0)}개를 못 읽었다 (아래 숫자는 믿지 않는다 · 권한 · 디스크를 본다)" if d.get('unread') else '읽기 실패 — 기록 파일을 못 읽었다 (아래 숫자는 믿지 않는다 · 권한 · 디스크를 본다)')
    elif d.get('read') == 'partial':
        out.append(f"일부 빠짐 — 대화 기록 파일 {d.get('unread', 0)}개를 못 읽었다 (아래 숫자는 그만큼 모자란다 · 권한을 본다)")
    out.append(f"문의 읽기 {fmt(t['in'] + t['cw'])} · 답변 쓰기 {fmt(t['out'])} · 다시 읽음 {fmt(t['cr'])} · 호출 {t['n']}")
    c = d['collect']
    if c['none']:
        out.append('아직 수집한 적 없다')
    elif not c['done']:
        out.append('수집이 아직 끝나지 않았다 — 다시 열면 이어서 읽는다')
    if c['bad'] or d['bad_rows']:
        out.append(f"깨진 줄 {c['bad'] + d['bad_rows']}개는 건너뛰었다")
    if d['lost']:
        out.append(f"하루 한도를 넘어 못 쓴 줄 {d['lost']}개")
    for title, key, rows in (('계정별', 'acct', d['accts']), ('모델별', 'model', d['models']), ('날짜별', 'day', d['by_day'])):
        if rows:
            out.append(f'{title}:')
            for a in rows:
                out.append(f"  {a[key]} — 읽기 {fmt(a['in'] + a['cw'])} · 쓰기 {fmt(a['out'])} · 다시 읽음 {fmt(a['cr'])} · {a['n']}회")
    if d['asks']:
        out.append('문의별 (어림값 — 한 세션이 여러 일을 섞으면 섞인다):')
        for a in d['asks'][:20]:
            out.append(f"  {a['ask'] or '문의 없음'} — 읽기 {fmt(a['in'] + a['cw'])} · 쓰기 {fmt(a['out'])} · 다시 읽음 {fmt(a['cr'])} · {a['n']}회")
    if not t['n'] and not d['asks'] and d.get('read') != 'unreadable':
        out.append('기록 없음')
    return '\n'.join(out) + '\n'


def fmt(n):
    return f'{n:,}'
