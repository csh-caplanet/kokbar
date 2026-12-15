"""콕바 ↔ Atelier 연동 — 코어가 같이 쓰는 작은 도구 (2026-12-04, 설계 .tmp/forge-suite/a2-link.md).

  · 실행 파일 data/run.json — {tool, version, link, port, pid, project, nonce, started, caps}. 켤 때 쓰고 깨끗이 끝날 때 지운다.
    믿는 조건: pid 가 살아 있고, 그 포트의 ping 이 같은 project · nonce 를 돌려줄 때 (ping 확인은 부르는 쪽 — kb up · link.py).
  · 대기열 늦춤 backoff(n) — 1 · 2 · 4 … 60초.
  · 문의 ↔ 카드 — 콕바 문의(asks.md 한 건) → 카드 kq-<문의 id>. 받은 칸(inbox) 카드는 kind 'inbox' 라 결함 · 결정 수에 안 센다.
  · 짝 합치기 merge_link — 두 저장소(db · store_jsonl)가 같은 규칙으로.
"""
import datetime
import json
import os
import re
from pathlib import Path

from .config import FORGE_ROOT
from .store import Conflict, StoreError, new_id, now_utc

LINK = 1                                     # 연동 판 (정수). 깨는 변경이면 2
CARD_PREFIX = 'kq-'
CARD_TYPES = ('defect', 'decision')
OUTBOX_MAX_WAIT = 60


# ── 판 ──────────────────────────────────────────────────
def atelier_version():
    """atelier/VERSION → CHANGELOG 의 첫 「- X.Y.Z」 → devhub 판."""
    root = FORGE_ROOT / 'atelier'
    try:
        v = (root / 'VERSION').read_text(encoding='utf-8').strip()
        if v:
            return v
    except OSError:
        pass
    try:
        for ln in (root / 'CHANGELOG.md').read_text(encoding='utf-8').splitlines():
            m = re.match(r'^- (\d+\.\d+\.\d+)\b', ln)
            if m:
                return m.group(1)
    except OSError:
        pass
    from . import __version__
    return __version__


# ── 실행 파일 ────────────────────────────────────────────
def run_path(cfg):
    return Path(cfg.data_dir) / 'run.json'


def write_run(path, info):
    """바꿔치기로 쓴다 (0600) — 읽는 쪽이 반쪽 파일을 보지 않게."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
        f.write('\n')
    os.replace(tmp, path)


def remove_run(path, nonce):
    """내가 쓴 것(같은 nonce)일 때만 지운다. 지웠으면 True."""
    path = Path(path)
    try:
        cur = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    if not isinstance(cur, dict) or cur.get('nonce') != nonce:
        return False
    try:
        path.unlink()
        return True
    except OSError:
        return False


def pid_alive(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def read_run(path):
    """실행 파일 → dict (pid 가 살아 있을 때만). 없거나 · 깨졌거나 · pid 가 죽었으면 None. ping 확인은 따로."""
    try:
        info = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or not pid_alive(info.get('pid')):
        return None
    return info


# ── 대기열 ──────────────────────────────────────────────
def backoff(tries):
    """tries 번째 실패 뒤 기다릴 초 — 1 · 2 · 4 … 60."""
    return min(OUTBOX_MAX_WAIT, 2 ** max(0, int(tries) - 1))


def add_seconds(ts, s):
    d = datetime.datetime.strptime(ts, '%Y-%m-%dT%H:%M:%SZ')
    return (d + datetime.timedelta(seconds=s)).strftime('%Y-%m-%dT%H:%M:%SZ')


def outbox_row(kind, body, id=None, now=None):
    now = now or now_utc()
    if not kind:
        raise StoreError('대기열 kind 가 비었다')
    return {'id': str(id or new_id()), 'kind': str(kind), 'body': body if isinstance(body, dict) else {'value': body},
            'tries': 0, 'next_at': now, 'done': False, 'created_at': now, 'done_at': None, 'last_error': ''}


def outbox_failed(row, error='', now=None):
    now = now or now_utc()
    tries = int(row['tries']) + 1
    return dict(row, tries=tries, next_at=add_seconds(now, backoff(tries)), last_error=str(error or '')[:500])


# ── 문의 짝 ─────────────────────────────────────────────
def merge_link(rows, board, atelier=None, kokbar=None, card=None, now=None):
    """rows = 이 보드의 짝 목록. → (새 줄 또는 None(바뀐 것 없음), 이미 있던 줄 또는 None).
    두 id 가 서로 다른 줄에 있거나, 이미 다른 짝이 있으면 Conflict."""
    atelier, kokbar, card = (str(x) if x else None for x in (atelier, kokbar, card))
    if not atelier and not kokbar:
        raise StoreError('짝에는 atelier 또는 kokbar 문의 id 가 있어야 한다')
    hit_a = next((r for r in rows if atelier and r['atelier_ask'] == atelier), None)
    hit_k = next((r for r in rows if kokbar and r['kokbar_ask'] == kokbar), None)
    if hit_a and hit_k and hit_a['id'] != hit_k['id']:
        raise Conflict(f'두 문의가 이미 서로 다른 짝에 있다: {atelier} · {kokbar}')
    old = hit_a or hit_k
    now = now or now_utc()
    if not old:
        return {'id': new_id(), 'board': board, 'atelier_ask': atelier, 'kokbar_ask': kokbar, 'card_id': card,
                'created_at': now, 'updated_at': now}, None
    for k, v in (('atelier_ask', atelier), ('kokbar_ask', kokbar)):
        if v and old[k] and old[k] != v:
            raise Conflict(f'{old[k]} 는 이미 다른 짝이 있다 ({k} {old[k]} ≠ {v})')
    new = dict(old)
    if atelier:
        new['atelier_ask'] = atelier
    if kokbar:
        new['kokbar_ask'] = kokbar
    if card:
        new['card_id'] = card
    if new == old:
        return None, old
    new['updated_at'] = now
    return new, old


def find_link(rows, atelier=None, kokbar=None, card=None):
    for r in rows:
        if (atelier and r['atelier_ask'] == atelier) or (kokbar and r['kokbar_ask'] == kokbar) or (card and r['card_id'] == card):
            return dict(r)
    return None


# ── 콕바 문의 → 카드 ─────────────────────────────────────
def card_id_for(ask_id):
    return CARD_PREFIX + str(ask_id)


def read_kokbar_ask(folder, ask_id):
    """콕바 문의 폴더의 asks.md 에서 한 건 (읽기만). 없으면 None."""
    from . import asks_md
    p = Path(folder) / 'asks.md'
    try:
        text = p.read_text(encoding='utf-8')
    except OSError:
        return None
    for a in asks_md.parse_asks(text):
        if a['id'] == ask_id:
            return a
    return None


_META_LINE = re.compile(r'^(화면|주소|종류|출처|너비|모달|선택|짚은 곳|화면 사진|결과|카드)\s*:')


def _free_text(ask):
    """asks.md 한 건의 raw 에서 양식 줄(화면: · 주소: · 짚은 곳: …)과 그 들여쓴 이어짐을 빼고 남은 글."""
    out, skip = [], False
    for ln in str(ask.get('raw') or '').splitlines():
        if _META_LINE.match(ln):
            skip = True
            continue
        if skip and ln[:1] in (' ', '\t'):
            continue
        skip = False
        out.append(ln)
    return '\n'.join(out).strip()


def card_from_ask(ask, type_='defect', inbox=False):
    """콕바 문의 한 건(asks_md.parse_asks 의 한 항목) → Atelier 카드.
    inbox=True  — 「콕바 받은 칸」 카드: kind 'inbox' · type 'inbox' (결함 · 결정 수에 안 센다, 상태는 없음 = 새로)
    inbox=False — 「카드로 올리기」: type defect(kind real · status open) 또는 decision(kind real · status ask = 결정 필요)."""
    if not inbox and type_ not in CARD_TYPES:
        raise ValueError(f'type 은 {" · ".join(CARD_TYPES)}')
    req = (ask.get('request') or '').strip() or _free_text(ask)      # 「요청:」 줄이 없는 글도 첫 줄 · 본문을 살린다 (A18)
    first = next((ln.strip() for ln in req.splitlines() if ln.strip()), '') or ask.get('screen') or ask['id']
    card = {
        'id': card_id_for(ask['id']),
        'title': first[:120],
        'cat': 'kokbar',
        'group': '콕바 받은 칸' if inbox else '콕바 문의',
        'sub': ask.get('screen') or '',
        'kind': 'inbox' if inbox else 'real',
        'type': 'inbox' if inbox else type_,
        'inbox': bool(inbox),
        'status': 'ask' if (not inbox and type_ == 'decision') else 'open',
        'location': ask.get('url') or '',
        'body': req,
        'kokbar': {
            'ask': ask['id'], 'at': ask.get('at') or '', 'url': ask.get('url') or '', 'screen': ask.get('screen') or '',
            'kind': ask.get('kind') or '', 'done': bool(ask.get('done')), 'images': len(ask.get('images') or []),
            'pins': len(ask.get('pins') or []),
        },
    }
    return card


__all__ = ['LINK', 'CARD_PREFIX', 'CARD_TYPES', 'atelier_version', 'run_path', 'write_run', 'remove_run', 'read_run', 'pid_alive',
           'backoff', 'outbox_row', 'outbox_failed', 'merge_link', 'find_link', 'card_id_for', 'read_kokbar_ask', 'card_from_ask']
