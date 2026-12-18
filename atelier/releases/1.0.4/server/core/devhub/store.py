"""저장소 공통 — 오류 · 시간 · id · 저장소 고르기(open_store) · 두 저장소가 같이 쓰는 계산.

저장소는 두 가지이고 인터페이스가 같다: db.SqliteStore(정본) · store_jsonl.JsonlStore(대체).
**켤 때 한 번만 고른다.** 처음 고른 것을 data/backend 에 적고, 그 뒤로는 서버든 CLI 든 같은 것을 연다.
적힌 저장소가 안 열리면 다른 쪽으로 몰래 넘어가지 않고 StoreError 로 멈춘다 (쓰는 중 전환 금지 — 중복 · 누락 방지).
"""
import datetime
import re
import secrets
from pathlib import Path

ASK_STATUSES = ('open', 'claimed', 'done', 'cancelled')
OPEN_STATUSES = ('open', 'claimed')
CARD_STATES = ('새로', '처리중', '확인대기', '피드백', '완료', '보류')

# 검증 장부 (2026-11-04) — 작업 상태 · 테스트 종류 · 결과. 화면 칸 순서가 이 순서다.
WORK_STATUSES = ('진행', '완료', '보류', '취소')
TEST_KINDS = ('code', 'build', 'playwright', 'chrome', 'ego', 'csh', 'codex')
TEST_RESULTS = ('pass', 'fail', 'partial', 'skip')
_DAY = re.compile(r'^\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?$')
_HEX = re.compile(r'^[0-9a-fA-F]{4,40}$')


def _clip(v, n):
    return str(v if v is not None else '').replace('\r', '').strip()[:n]


_BAD_REF = re.compile(r'[\s~^:?*\[\\\x00-\x1f\x7f]|\.\.|@\{|//')


def work_key(item, old=None):
    """작업의 (브랜치, 번호, id) — 앞뒤 빈칸 · 「01」 을 고르게 하고 git 이 인자로 읽을 이름(- 로 시작 등)을 막는다. 틀리면 ValueError."""
    branch = _clip(item.get('branch', (old or {}).get('branch')), 200)
    if not branch or branch.startswith(('-', '/', '.')) or branch.endswith(('/', '.', '.lock')) or _BAD_REF.search(branch):
        raise ValueError(f'branch 이름이 틀렸다: {branch!r}')
    try:
        n = int(str(item.get('n', (old or {}).get('n'))).strip())
    except (TypeError, ValueError):
        raise ValueError('n 은 숫자') from None
    if not 1 <= n <= 9999:
        raise ValueError('n 은 1~9999')
    return branch, n, f'{branch}#{n}'


def merge_work_item(old, new, now):
    """작업 한 줄 합치기 — 새로 만들 때는 제목이 있어야 한다. 제목 · 커밋이 바뀔 때만 changed_at 을 새로 (옛 테스트 판정용, 처음 넣을 때는 빈 값).
    rev 는 제목 · 커밋이 바뀔 때마다 1 씩 — 같은 초에 바뀌어도 옛 버전을 가른다 (2026-11-04 Codex 지적). 틀린 값은 ValueError."""
    branch, n, _ = work_key(new, old)
    cur = dict(old or {})
    if not old and not _clip(new.get('title'), 300):
        raise ValueError('새 작업에는 title 이 있어야 한다')
    for k, lim in (('title', 300), ('url', 500), ('note', 500)):
        if new.get(k) is not None and (k != 'title' or _clip(new[k], lim)):
            cur[k] = _clip(new[k], lim)
    if new.get('status') is not None:
        st = _clip(new['status'], 10)
        if st not in WORK_STATUSES:
            raise ValueError(f'status 는 {"·".join(WORK_STATUSES)}')
        cur['status'] = st
    if new.get('commit') is not None:
        c = _clip(new['commit'], 40)
        if c and not _HEX.match(c):
            raise ValueError('commit 은 16진수 4~40자')
        cur['commit'] = c.lower()
    if cur.get('url') and not re.match(r'^(https?://[^\s]+|/(?!/)\S*)$', cur['url']):
        raise ValueError('url 은 http(s):// 또는 / 로 시작 (// · javascript: · data: 는 안 된다)')
    cur.update(id=f'{branch}#{n}', branch=branch, n=n)
    cur.setdefault('status', '진행')
    for k in ('title', 'url', 'note', 'commit'):
        cur.setdefault(k, '')
    # 처음 넣은 것은 「바뀜」 이 아니다 — 넣기 전에 한 테스트(나중에 장부에 적는 일이 흔하다)를 옛 버전으로 보지 않게 (2026-11-04 시뮬레이션에서 찾음)
    changed = bool(old) and any(cur.get(k) != old.get(k) for k in ('title', 'commit'))
    cur['created_at'] = (old or {}).get('created_at') or now
    cur['changed_at'] = now if changed else (old or {}).get('changed_at') or ''
    cur['rev'] = int((old or {}).get('rev') or 0) + (1 if changed else 0)
    if not old or any(cur.get(k) != old.get(k) for k in ('title', 'commit', 'status', 'url', 'note')):
        cur['updated_at'] = now
    if new.get('by'):
        cur['by'] = _clip(new['by'], 40)
    return cur


def make_test_run(item, run, by, now):
    """테스트 기록 한 건 — at 은 사람이 준 날(로컬 'YYYY-MM-DD' 또는 'YYYY-MM-DD HH:MM'), 없으면 지금. 틀린 값은 ValueError."""
    kind, result = _clip(run.get('kind'), 20), _clip(run.get('result'), 10)
    if kind not in TEST_KINDS:
        raise ValueError(f'kind 는 {"·".join(TEST_KINDS)}')
    if result not in TEST_RESULTS:
        raise ValueError(f'result 는 {"·".join(TEST_RESULTS)}')
    at = _clip(run.get('at'), 16) or to_local(now)
    if not _DAY.match(at):
        raise ValueError('at 은 YYYY-MM-DD 또는 YYYY-MM-DD HH:MM')
    try:
        datetime.datetime.strptime(at, '%Y-%m-%d %H:%M' if ' ' in at else '%Y-%m-%d')
    except ValueError:
        raise ValueError('at 날짜가 틀렸다') from None
    return {'id': new_id(), 'item': item['id'], 'branch': item['branch'], 'n': item['n'], 'kind': kind, 'result': result,
            'at': at, 'how': _clip(run.get('how'), 1000), 'evidence': _clip(run.get('evidence'), 500),
            'by': _clip(run.get('by') or by, 40) or by, 'item_status': item.get('status') or '진행',
            'item_rev': int(item.get('rev') or 0), 'created_at': now}


class StoreError(Exception):
    """저장 실패 — 조용히 넘기지 않는다. HTTP 는 503, CLI 는 종료 코드 1."""


class NotFound(StoreError):
    pass


class Conflict(StoreError):
    """claim 경합 — 다른 세션이 이미 가져갔거나 끝난 문의. HTTP 409."""

    def __init__(self, msg, ask=None):
        super().__init__(msg)
        self.ask = ask


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def parse_ts(ts):
    """UTC ISO('…Z') 또는 옛 로컬 시각('YYYY-MM-DD HH:MM[:SS]') → aware datetime."""
    s = str(ts or '').strip()
    if not s:
        return None
    try:
        if s.endswith('Z'):
            return datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
        d = datetime.datetime.fromisoformat(s.replace(' ', 'T'))
        return d if d.tzinfo else d.astimezone()   # 시간대 없는 값은 이 컴퓨터의 로컬 시각으로 본다
    except ValueError:
        return None


def local_to_utc(s):
    d = parse_ts(s)
    return d.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if d else now_utc()


def to_local(ts, fmt='%Y-%m-%d %H:%M'):
    d = parse_ts(ts)
    return d.astimezone().strftime(fmt) if d else ''


def new_id(n=12):
    return secrets.token_hex(8)[:n]


def ask_row(**kw):
    """문의 한 행의 기본 모양 — 두 저장소가 같은 모양을 돌려준다."""
    row = {
        'id': '', 'created_at': now_utc(), 'kind': '요청', 'kind_guess': False, 'status': 'open', 'text': '',
        'request': '', 'url': '', 'screen': '', 'width': '', 'selected': '', 'pins': [], 'board': None,
        'card_id': None, 'claimed_by': None, 'claimed_at': None, 'done_at': None, 'result': '', 'source': 'kokbar',
        'images': [],
    }
    row.update({k: v for k, v in kw.items() if k in row})
    return row


def status_filter(status):
    if not status or status == 'all':
        return None
    if status == 'open':
        return OPEN_STATUSES
    if status in ASK_STATUSES:
        return (status,)
    return ()


class Common:
    """두 저장소가 같이 쓰는 계산 — all_asks() 만 있으면 된다."""

    def ask_counts(self, kinds=()):
        rows = self.all_asks()
        out = {'total': len(rows), 'open': sum(1 for r in rows if r['status'] in OPEN_STATUSES), 'kinds': {}}
        for k in kinds or sorted({r['kind'] for r in rows}):
            mine = [r for r in rows if r['kind'] == k]
            out['kinds'][k] = {'total': len(mine), 'open': sum(1 for r in mine if r['status'] in OPEN_STATUSES)}
        return out

    def stats(self, by='day'):
        rows = self.all_asks()
        groups = {}
        for r in rows:
            if by == 'kind':
                key = r['kind']
            elif by == 'status':
                key = r['status']
            else:
                key = to_local(r['created_at'], '%Y-%m-%d')
            g = groups.setdefault(key, {'key': key, 'total': 0, 'open': 0, 'done': 0, 'cancelled': 0})
            g['total'] += 1
            if r['status'] in OPEN_STATUSES:
                g['open'] += 1
            elif r['status'] == 'done':
                g['done'] += 1
            else:
                g['cancelled'] += 1
        return sorted(groups.values(), key=lambda g: g['key'])


def open_store(cfg, backend=None):
    """설정대로 저장소를 연다. data/backend 에 적힌 것이 있으면 그것만 연다."""
    data = Path(cfg.data_dir)
    data.mkdir(parents=True, exist_ok=True)
    marker = data / 'backend'
    want = backend or cfg.section('store').get('backend') or 'auto'
    recorded = marker.read_text().strip() if marker.exists() else ''
    if recorded:
        if want != 'auto' and want != recorded:
            raise StoreError(f'이 기록은 {recorded} 로 쓰였다 — 설정은 {want}. 몰래 바꾸지 않는다. '
                             f'되돌리거나, 옮기려면 data/ 를 비우고 kb migrate 로 다시 넣는다')
        return _open(recorded, data)
    last = None
    for name in (['sqlite', 'jsonl'] if want == 'auto' else [want]):
        try:
            st = _open(name, data)
            st.self_test()
        except Exception as e:   # noqa: BLE001 — 다음 저장소로 (처음 한 번만)
            last = e
            continue
        marker.write_text(name + '\n')
        return st
    raise StoreError(f'저장소를 열지 못했다: {last!r}')


def _open(name, data):
    if name == 'sqlite':
        from .db import SqliteStore
        return SqliteStore(data / 'hub.db')
    if name == 'jsonl':
        from .store_jsonl import JsonlStore
        return JsonlStore(data)
    raise StoreError(f'모르는 저장소: {name}')
