"""Atelier 검증 장부 — 브랜치(worktree) 마다 「작업 n번 · 끝났나 · 어떤 테스트를 언제 어떻게 했나 · 푸시됐나」 를 한눈에.

저장은 코어 저장소(put_work_item · add_test_run · work_items · test_runs)가 하고, 여기서는 계산만 한다.
  - parse_paste : csh 가 준 결과 글(「11/3  1,2 통과 375 에서 저장 확인」) → 테스트 기록 목록 + 못 읽은 줄
  - summarize   : 작업 · 기록 · git 상태 → 브랜치별 표 (칸마다 최신 결과 · 옛 버전 · 미완료 때 테스트)
  - git_state   : 브랜치마다 원격 추적 · 앞섬 · worktree · 작업 커밋이 원격에 있나 (읽기만)

판정 규칙 (2026-11-04)
  - 칸 = 그 종류의 가장 최근 기록. 같은 시각이면 나중에 적은 것.
  - 옛 버전(stale) = 테스트한 때가 작업의 제목 · 커밋이 마지막으로 바뀐 때보다 앞, 또는 기록할 때의 작업 판(rev)이 지금보다 낮다.
    날만 준 기록은 「그날 끝」 과 「적은 때」 중 이른 쪽. 처음 넣은 것 · 상태만 바뀐 것은 바뀜이 아니다.
  - 미완료 때 테스트(undone) = 기록할 때 작업 상태가 「완료」 가 아니었다. 기록은 받되 작업은 완료로 치지 않는다.
  - 통과(passed) = 최신 결과가 pass 이고 옛 버전이 아닌 종류. 다 됨(ready) = 완료 + 일곱 종류 모두 통과 + 브랜치 푸시됨
    + (작업 커밋을 적었으면) 그 커밋이 원격에 있음 (2026-12-04 X3 — missing · local 이면 다 됨 아님).
  - 「직접」 종류의 키는 옛 기록 호환으로 'csh' 그대로, 보이는 이름은 설정 [atelier] who (기본 me) 로 「<who> 직접」.
"""
import datetime as dt
import re
import subprocess
from pathlib import Path

from devhub.store import TEST_KINDS, TEST_RESULTS, parse_ts

KINDS = (('code', '코드'), ('build', '빌드'), ('playwright', 'Playwright'), ('chrome', 'Chrome'), ('ego', 'ego'),
         ('csh', 'csh 직접'), ('codex', 'codex'))
assert tuple(k for k, _ in KINDS) == TEST_KINDS
RESULTS = {'pass': '통과', 'fail': '실패', 'partial': '일부', 'skip': '못 함'}
assert tuple(RESULTS) == TEST_RESULTS
PUSH = {'pushed': '푸시됨', 'ahead': '안 올린 커밋', 'behind': '원격이 앞섬', 'diverged': '갈라짐', 'none': '원격 없음',
        'missing': '브랜치 없음', 'unknown': '모름'}

# ── 결과 글 해석 ─────────────────────────────────────────
RESULT_WORDS = [
    ('fail', ('안됨', '안돼', '실패', '오류', '에러', 'fail', 'ng', 'x', '✗', '❌', '×')),
    ('skip', ('못함', '못했음', '건너뜀', '스킵', 'skip', '보류')),
    ('partial', ('일부', '부분', '반만', '△', 'partial')),
    ('pass', ('통과', '성공', '잘됨', '됨', '확인', 'ok', 'o', 'pass', '✓', '✔', '✅', '⭕')),
]
KIND_WORDS = {
    'code': ('코드', '단위', 'unit', 'unittest', 'code', 'test'), 'build': ('빌드', 'build'),
    'playwright': ('playwright', 'pw', '플레이라이트'), 'chrome': ('chrome', '크롬'), 'ego': ('ego', '이고'),
    'codex': ('codex', '코덱스'), 'csh': ('직접', '수동', '손', 'csh'),
}
ALL_WORDS = ('전부', '모두', '전체', 'all')
MAX_RUNS = 2000                                          # 붙여넣기 한 번에 만드는 기록 상한
MAX_TEXT = 20000                                         # 붙여넣기 글 길이 상한 (넘으면 자르지 않고 거절)
_DATE = re.compile(r'^(?:(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})[/.](\d{1,2})\.?)(?:\s+(\d{1,2}):(\d{2}))?(?=\s|$)')
_NUMS = re.compile(r'^(\d+(?:\s*[-~]\s*\d+)?(?:\s*[,，]\s*\d+(?:\s*[-~]\s*\d+)?)*)\s*번?(?=\s|$)')


def _word(tok, table):
    t = tok.lower().strip('.,:;!?()[]')
    for key, words in table:
        if t in words:
            return key
    return None


def _date(m, today):
    if m.group(1):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        y, mo, d = today.year, int(m.group(4)), int(m.group(5))
    day = dt.date(y, mo, d)
    if not m.group(1) and day > today + dt.timedelta(days=1):
        day = day.replace(year=y - 1)                      # 「12/30」 을 11월에 받으면 지난해
    at = day.isoformat()
    if m.group(6):
        hh, mm = int(m.group(6)), int(m.group(7))
        if hh > 23 or mm > 59:
            raise ValueError('시각이 틀렸다')
        at += f' {hh:02d}:{mm:02d}'
    return at


def kinds(who='me'):
    """(키, 보이는 이름) — 'csh' 키는 옛 기록 호환, 이름만 설정 who 로."""
    return tuple((k, f'{who} 직접' if k == 'csh' else t) for k, t in KINDS)


def parse_paste(text, items, branch, today=None, who=None):
    """결과 글 → (기록 목록, 못 읽은 줄 [{line, text, reason}]). 한 줄 = [날짜] 번호들 [종류] 결과 [어떻게].
    날짜만 있는 줄은 그 아래 줄들의 기본 날. 종류를 안 쓰면 csh 직접. 번호는 그 브랜치의 작업 번호."""
    today = dt.date.fromisoformat(today) if isinstance(today, str) else (today or dt.date.today())
    words = dict(KIND_WORDS)
    if who:
        words['csh'] = words['csh'] + (str(who).lower(),)
    nums = sorted(int(i['n']) for i in items if i.get('branch') == branch)
    have = set(nums)
    runs, errs = [], []
    day = today.isoformat()
    for no, raw in enumerate(str(text or '').splitlines(), 1):
        line = raw.strip().lstrip('-*•·').strip()
        if not line or line.startswith('#'):
            continue
        at = day
        m = _DATE.match(line)
        if m:
            try:
                at = _date(m, today)
            except ValueError as e:
                errs.append({'line': no, 'text': raw, 'reason': f'날짜를 못 읽었다 ({e})'})
                continue
            line = line[m.end():].strip()
            if not line:
                day = at                                     # 날짜만 있는 줄 — 아래 줄들의 날
                continue
            if not (_NUMS.match(line) or line.split()[0] in ALL_WORDS):
                errs.append({'line': no, 'text': raw, 'reason': '날짜 뒤에 작업 번호가 없다 (날짜만 쓰거나 「11/3 1 통과」 처럼)'})
                continue
        targets = None
        first = line.split()[0] if line.split() else ''
        if first in ALL_WORDS:
            targets = list(nums)
            line = line[len(first):].strip()
        else:
            mn = _NUMS.match(line)
            if mn:
                targets, too_big = [], False
                for part in re.split(r'\s*[,，]\s*', mn.group(1)):
                    pm = re.fullmatch(r'(\d+)\s*(?:[-~]\s*(\d+))?', part)
                    lo, hi = sorted((int(pm.group(1)), int(pm.group(2) or pm.group(1))))
                    if hi > 9999:                            # 「1-1000000000」 을 펼치지 않는다 (2026-11-04 Codex 지적)
                        too_big = '작업 번호는 1~9999'
                        break
                    if len(runs) + len(targets) + (hi - lo + 1) > MAX_RUNS:   # 펼치기 전에 센다 (Codex 3차)
                        too_big = f'한 번에 {MAX_RUNS}건까지 — 나눠서 붙여 넣기'
                        break
                    targets += list(range(lo, hi + 1))
                if too_big:
                    errs.append({'line': no, 'text': raw, 'reason': too_big})
                    continue
                line = line[mn.end():].strip()
        if not targets:
            errs.append({'line': no, 'text': raw, 'reason': '작업 번호가 없다 (예: 1 통과 · 2,3 실패 · 전부 ok)'})
            continue
        if len(runs) + len(targets) > MAX_RUNS:              # 한 번에 만드는 기록 수 상한 (2026-11-04 Codex 재검토)
            errs.append({'line': no, 'text': raw, 'reason': f'한 번에 {MAX_RUNS}건까지 — 나눠서 붙여 넣기'})
            continue
        missing = [n for n in targets if n not in have]
        if missing:
            errs.append({'line': no, 'text': raw, 'reason': f'{branch} 에 없는 작업 번호: {", ".join(map(str, missing))}'})
            continue
        kind = result = None
        toks = line.split()
        used = 0
        while used < len(toks) and used < 4:                 # 앞 낱말들에서 종류 · 결과를 찾는다 (종류 → 결과 순, 「안 됨」 · 「못 함」 은 두 낱말)
            tok = toks[used]
            two = tok + toks[used + 1] if tok in ('안', '못') and used + 1 < len(toks) else None
            k = None if kind else _word(tok, words.items())
            r = None if result else (_word(two, RESULT_WORDS) if two else None) or _word(tok, RESULT_WORDS)
            if k:
                kind = k
                used += 1
            elif r:
                result = r
                used += 2 if two and _word(two, RESULT_WORDS) else 1
                break                                        # 종류는 결과 앞에만 — 뒤는 「어떻게」
            else:
                break
        if not result:
            errs.append({'line': no, 'text': raw, 'reason': '결과 낱말이 없다 (통과 · 실패 · 일부 · 못 함 · ok · x)'})
            continue
        how = ' '.join(toks[used:])
        for n in targets:
            runs.append({'item': f'{branch}#{n}', 'kind': kind or 'csh', 'result': result, 'at': at, 'how': how,
                         'line': no})
    return runs, errs


# ── 요약 ─────────────────────────────────────────────────
def _local_dt(at):
    return dt.datetime.strptime(at, '%Y-%m-%d %H:%M' if ' ' in at else '%Y-%m-%d')


def tested_at(run):
    """기록의 「테스트한 때」 (UTC aware). 날만 있으면 그날 끝과 적은 때 중 이른 쪽."""
    at = str(run.get('at') or '')
    created = parse_ts(run.get('created_at'))
    try:
        local = _local_dt(at)
    except ValueError:
        return created
    if ' ' not in at:
        local = local.replace(hour=23, minute=59, second=59)
    t = local.astimezone(dt.timezone.utc)                # 로컬 시각으로 읽어 UTC 로
    return min(t, created) if (created and ' ' not in at) else t


def _cell(hist, item):
    hist = sorted(hist, key=lambda r: (tested_at(r) or dt.datetime.min.replace(tzinfo=dt.timezone.utc), r.get('created_at') or ''))
    last = hist[-1]
    changed = parse_ts(item.get('changed_at'))
    t = tested_at(last)
    return {'result': last['result'], 'at': last['at'], 'by': last.get('by') or '', 'how': last.get('how') or '',
            'evidence': last.get('evidence') or '',
            'stale': bool(changed and t and t < changed) or int(last.get('item_rev') or 0) < int(item.get('rev') or 0),
            'undone': last.get('item_status') != '완료',
            'history': [{k: r.get(k, '') for k in ('id', 'kind', 'result', 'at', 'by', 'how', 'evidence', 'item_status', 'created_at')}
                        for r in reversed(hist)]}


def summarize(items, runs, git, who='me'):
    """→ {'kinds', 'results', 'push', 'branches': [{branch, git, counts, items:[…]}]} — 브랜치는 작업 있는 것 + worktree."""
    by_item = {}
    for r in runs:
        by_item.setdefault(r['item'], []).append(r)
    branches = {}
    for it in sorted(items, key=lambda i: (i['branch'], int(i['n']))):
        branches.setdefault(it['branch'], []).append(it)
    for b, g in (git or {}).items():
        if g.get('worktree'):
            branches.setdefault(b, [])
    out = []
    for b in sorted(branches, key=lambda x: (x not in ('main', 'master'), x)):
        g = dict((git or {}).get(b) or {'push': 'unknown'})
        commits = g.pop('commits', {}) or {}
        rows, counts = [], {'items': 0, 'done': 0, 'ready': 0, 'failing': 0, 'untested': 0, 'stale': 0}
        for it in branches[b]:
            hist = {}
            for r in by_item.get(it['id'], []):
                hist.setdefault(r['kind'], []).append(r)
            cells = {k: _cell(h, it) for k, h in hist.items()}
            passed = [k for k, _ in KINDS if k in cells and cells[k]['result'] == 'pass' and not cells[k]['stale']]
            nxt = next((k for k, _ in KINDS if k not in passed), None)
            done = it.get('status') == '완료'
            failing = any(c['result'] == 'fail' and not c['stale'] for c in cells.values())
            stale = any(c['stale'] for c in cells.values())
            cp = commits.get(it.get('commit')) if it.get('commit') else ''
            ready = done and len(passed) == len(KINDS) and g.get('push') == 'pushed' and (not it.get('commit') or cp == 'pushed')
            rows.append(dict(it, cells=cells, passed=passed, next=nxt, done=done, failing=failing, stale=stale, ready=ready,
                             commit_push=cp or ('' if not it.get('commit') else 'unknown'), tests=sum(len(h) for h in hist.values())))
            if it.get('status') == '취소':
                continue
            counts['items'] += 1
            counts['done'] += done
            counts['ready'] += ready
            counts['failing'] += failing
            counts['untested'] += not cells
            counts['stale'] += stale
        out.append({'branch': b, 'git': g, 'counts': counts, 'items': rows})
    return {'kinds': [{'k': k, 't': t} for k, t in kinds(who)], 'results': RESULTS, 'push': PUSH, 'branches': out}


# ── git (읽기만) ─────────────────────────────────────────
def _git(repo, *args, timeout=3):
    try:
        p = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, timeout=timeout,
                           env={'GIT_OPTIONAL_LOCKS': '0', 'PATH': '/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin', 'HOME': str(Path.home())})
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def worktrees(repo):
    """{브랜치: worktree 경로} — 본 저장소 자리도 넣는다."""
    out, path = {}, None
    for line in (_git(repo, 'worktree', 'list', '--porcelain') or '').splitlines():
        if line.startswith('worktree '):
            path = line[9:]
        elif line.startswith('branch refs/heads/') and path:
            out[line[18:]] = path
    return out


def git_state(repo, branches, commits=None):
    """{브랜치: {push, ahead, behind, upstream, head, subject, date, worktree, dirty, commits:{해시: pushed|local|missing}}}.
    저장소가 아니면 전부 unknown. 원격에 묻지 않는다(fetch 없음) — 마지막으로 받아 둔 원격 추적 기준."""
    commits = commits or {}
    if _git(repo, 'rev-parse', '--git-dir') is None:
        return {b: {'push': 'unknown', 'commits': {c: 'unknown' for c in commits.get(b, [])}} for b in branches}
    wts = worktrees(repo)
    out = {}
    for b in sorted(set(branches) | set(wts)):
        g = {'worktree': wts.get(b, ''), 'commits': {}}
        head = _git(repo, 'rev-parse', '--verify', '-q', f'refs/heads/{b}')
        if not head:
            g['push'] = 'missing'
            g['commits'] = {c: 'missing' for c in commits.get(b, [])}
            out[b] = g
            continue
        g['head'] = head[:12]
        info = (_git(repo, 'log', '-1', '--format=%s%x1f%cI', head) or '\x1f').split('\x1f')
        g['subject'], g['date'] = info[0][:200], info[1][:25]
        up = _git(repo, 'rev-parse', '--abbrev-ref', '--symbolic-full-name', f'{b}@{{upstream}}')
        if not up:
            g['push'] = 'none'
        else:
            g['upstream'] = up
            lr = (_git(repo, 'rev-list', '--left-right', '--count', f'{b}...{b}@{{upstream}}') or '0\t0').split()
            ahead, behind = int(lr[0]), int(lr[1])
            g['ahead'], g['behind'] = ahead, behind
            g['push'] = 'pushed' if not ahead and not behind else 'ahead' if not behind else 'behind' if not ahead else 'diverged'
        if g['worktree']:
            st = _git(g['worktree'], 'status', '--porcelain')
            g['dirty'] = len([x for x in (st or '').splitlines() if x.strip()])
        for c in commits.get(b, []):
            if _git(repo, 'cat-file', '-e', f'{c}^{{commit}}') is None:
                g['commits'][c] = 'missing'
            elif up and _git(repo, 'merge-base', '--is-ancestor', c, f'{b}@{{upstream}}') is not None:
                g['commits'][c] = 'pushed'
            elif _git(repo, 'merge-base', '--is-ancestor', c, head) is not None:
                g['commits'][c] = 'local'
            else:
                g['commits'][c] = 'missing'
        out[b] = g
    return out
