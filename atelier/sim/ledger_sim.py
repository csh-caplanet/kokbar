"""검증 장부 시뮬레이션 — 씨앗마다 크기가 다른 장부(빈 것 ~ 브랜치 15 × 작업 40)를 만들어 끝까지 맞는지 본다.

씨앗 하나 =
  1. 임시 git 저장소 + 원격(bare): 브랜치마다 푸시됨 · 앞섬 · 원격 없음 · 원격이 앞섬 · 없는 브랜치, 일부는 worktree
  2. 임시 .devtools (씨앗 짝수 sqlite · 홀수 jsonl) 에 허브를 켜고 HTTP 로만 쓴다 — 작업 · 테스트(옛 날짜 · 오늘) · 작업 고침(커밋 · 제목 · 상태) · 붙여넣기
  3. 대조: 서버 요약(/ledger) ↔ 이 파일이 따로 계산한 기대값 (칸 최신 결과 · 옛 버전 · 미완료 때 · 통과 · 다 됨 · 브랜치 수 · 푸시 · 커밋 푸시)
  4. 붙여넣기: 만든 글의 기대 기록 ↔ 서버 해석 (못 읽을 줄 수까지)
  5. 허브를 껐다 다시 켜서(같은 data) 요약이 같은지 · ETag 304
  6. 브라우저(chrome-headless-shell, ?selfcheck=1&view=all) 1440 · 375 — 그린 DOM 의 줄 수 · 칸 결과 수 · 옛 · 미완료 · 다 됨 · 제목 글자 그대로 · 가로 넘침 없음
판정은 실제 결과(서버 JSON · 다시 켠 뒤 JSON · 그린 DOM 수치)로만 한다.

  python3 atelier/sim/ledger_sim.py                 # 50회 (일꾼 8, 포트 8790~8799 중 빈 것)
  python3 atelier/sim/ledger_sim.py --seeds 7 --keep  # 한 씨앗만, 임시 폴더 남김
결과: atelier/sim/out/<날짜>/report.json · report.txt
"""
import argparse
import datetime as dt
import html
import json
import multiprocessing as mp
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

FORGE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FORGE / 'core'))
HEADLESS = Path.home() / 'Library/Caches/ms-playwright/chromium_headless_shell-1252/chrome-headless-shell-mac-arm64/chrome-headless-shell'
if not HEADLESS.exists():   # 판 번호가 바뀌면 깔려 있는 가장 새 것 (2026-12-04 — 1252 가 지워져 브라우저 칸이 전부 NG 였다)
    _hs = sorted(Path.home().glob('Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-mac-arm64/chrome-headless-shell'),
                 key=lambda q: int(q.parts[-3].rsplit('-', 1)[-1]) if q.parts[-3].rsplit('-', 1)[-1].isdigit() else 0)
    HEADLESS = _hs[-1] if _hs else HEADLESS
KINDS = ('code', 'build', 'playwright', 'chrome', 'ego', 'csh', 'codex')
RESULTS = ('pass', 'fail', 'partial', 'skip')
TODAY = dt.date.today()
GITENV = dict(os.environ, GIT_AUTHOR_NAME='sim', GIT_AUTHOR_EMAIL='sim@local', GIT_COMMITTER_NAME='sim',
              GIT_COMMITTER_EMAIL='sim@local', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
TITLES = ['저장 단추', '목록 정렬', '모바일 메뉴 접힘', '<script>alert(1)</script> 막기', '따옴표 "확인" & \'작은\'',
          '아주 긴 제목 ' + '길다 ' * 60, '회원 목록 375 넘침', '엑셀 내려받기', '검색어 하이라이트', 'a/b/c 경로 # 해시']
HOWS = ['375 에서 저장 → 새로고침 유지', '1440 에서 표 정렬', '모바일 메뉴 열림', '엑셀 파일 열어 봄', '로그 오류 없음',
        '', '새 창에서 다시 열어 봄', '<b>굵게</b> 글자 그대로']
WORDS = {'pass': ['통과', 'ok', '성공', '✓'], 'fail': ['실패', '안 됨', 'x', 'ng'], 'partial': ['일부', '△'], 'skip': ['못 함', '건너뜀']}
KWORDS = {'csh': ['', '직접'], 'chrome': ['크롬', 'chrome'], 'build': ['빌드'], 'playwright': ['pw', 'playwright'],
          'ego': ['ego'], 'codex': ['codex', '코덱스'], 'code': ['코드']}


# ── git ──────────────────────────────────────────────────
def git(cwd, *a):
    return subprocess.run(['git', '-C', str(cwd), *a], capture_output=True, text=True, check=True, env=GITENV).stdout.strip()


def make_git(tmp, plan, rng):
    """plan: {브랜치: 종류}. → (repo, {브랜치: {'commits': [(해시, 'pushed'|'local')], 'push': 기대}}, worktree 브랜치들)"""
    remote, repo = tmp / 'remote.git', tmp / 'repo'
    subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True, env=GITENV)
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True, env=GITENV)
    git(repo, 'remote', 'add', 'origin', str(remote))
    (repo / 'f.txt').write_text('0')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'base')
    git(repo, 'push', '-qu', 'origin', 'main')
    info = {'main': {'commits': [(git(repo, 'rev-parse', 'HEAD'), 'pushed')], 'push': 'pushed'}}
    for b, kind in plan.items():
        if kind == 'missing' or b == 'main':
            continue
        git(repo, 'switch', '-qc', b, 'main')
        commits = []

        def commit(tag):
            (repo / 'f.txt').write_text(f'{b} {tag} {rng.random()}')
            git(repo, 'commit', '-qam', f'{b} {tag}')
            return git(repo, 'rev-parse', 'HEAD')
        for i in range(rng.randint(1, 3)):
            commits.append([commit(i), 'local'])
        if kind in ('pushed', 'ahead', 'behind'):
            git(repo, 'push', '-qu', 'origin', b)
            for c in commits:
                c[1] = 'pushed'
        if kind == 'ahead':
            for i in range(rng.randint(1, 3)):
                commits.append([commit(f'more{i}'), 'local'])
        git(repo, 'switch', '-q', 'main')
        if kind == 'behind':
            git(repo, 'branch', '-f', b, f'{b}~1')                 # 로컬을 하나 뒤로 — 원격이 앞섬. 끝 커밋은 원격에만
        info[b] = {'commits': [tuple(c) for c in commits], 'push': kind}
    wts = []
    for b, kind in plan.items():
        if kind != 'missing' and b != 'main' and rng.random() < 0.3:
            git(repo, 'worktree', 'add', '-q', str(tmp / ('wt-' + b.replace('/', '-'))), b)
            wts.append(b)
    return repo, info, wts


# ── HTTP ─────────────────────────────────────────────────
class Api:
    def __init__(self, port, token, board):
        self.base, self.token, self.board = f'http://127.0.0.1:{port}', token, board

    def call(self, method, path, body=None, headers=None):
        h = {'X-Devtools-Token': self.token, 'Content-Type': 'application/json'}
        h.update(headers or {})
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else {}), dict(r.headers)
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw or b'{}'), dict(e.headers)
            except ValueError:
                return e.code, {}, dict(e.headers)

    def ledger(self, tail='', body=None):
        return self.call('POST' if body is not None else 'GET', f'/__at/boards/{self.board}/ledger{tail}', body)


def start_hub(tmp, port, backend, repo):
    from devhub import config
    from devhub.http import Hub
    import io
    d = tmp / 'proj' / '.devtools'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'config.toml').write_text(
        f'project = "sim"\nport = {port}\n\n[kokbar]\norigins = ["http://127.0.0.1:{port}"]\n\n[store]\nbackend = "{backend}"\n'
        f'md_export = "data/asks.md"\n\n[atelier]\nenabled = true\nboard = "sim"\ntitle = "시뮬레이션"\nrepo = "{repo}"\n',
        encoding='utf-8')
    cfg = config.load(explicit=d / 'config.toml')
    hub = Hub(cfg, port=port, out=io.StringIO()).start()
    return hub


# ── 기대값 (서버 코드와 따로 계산) ───────────────────────────
def t_of(run):
    created = dt.datetime.strptime(run['created_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
    at = run['at']
    if ' ' in at:
        return dt.datetime.strptime(at, '%Y-%m-%d %H:%M').astimezone(dt.timezone.utc)
    eod = dt.datetime.strptime(at + ' 23:59:59', '%Y-%m-%d %H:%M:%S').astimezone(dt.timezone.utc)
    return min(eod, created)


def expect(items, runs, gitinfo, wts):
    """→ {브랜치: {'push', 'counts', 'items': {id: {...}}}}"""
    out = {}
    branches = {i['branch'] for i in items.values()} | set(wts) | {'main'}
    for b in branches:
        g = gitinfo.get(b)
        push = 'missing' if g is None else g['push']
        out[b] = {'push': push, 'items': {}, 'counts': {'items': 0, 'done': 0, 'ready': 0, 'failing': 0, 'untested': 0, 'stale': 0}}
    for iid, it in items.items():
        b = it['branch']
        changed = dt.datetime.strptime(it['changed_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc) if it['changed_at'] else None
        mine = [r for r in runs if r['item'] == iid]
        cells = {}
        for k in KINDS:
            h = [r for r in mine if r['kind'] == k]
            if not h:
                continue
            h = sorted(h, key=lambda r: (t_of(r), r['created_at']))
            last = h[-1]
            cells[k] = {'result': last['result'], 'at': last['at'],
                        'stale': (bool(changed) and t_of(last) < changed) or last['item_rev'] < it['rev'],
                        'undone': last['item_status'] != '완료', 'n': len(h), 'how': last['how']}
        passed = [k for k in KINDS if k in cells and cells[k]['result'] == 'pass' and not cells[k]['stale']]
        done = it['status'] == '완료'
        failing = any(c['result'] == 'fail' and not c['stale'] for c in cells.values())
        stale = any(c['stale'] for c in cells.values())
        ready = done and len(passed) == 7 and out[b]['push'] == 'pushed'
        cp = ''
        if it.get('commit'):
            g = gitinfo.get(b)
            known = {c: s for c, s in (g or {}).get('commits', [])}
            if g is None:
                cp = 'missing'
            elif it['commit'] in known:
                st = known[it['commit']]
                if g['push'] == 'behind' and it['commit'] == g['commits'][-1][0]:
                    st = 'pushed'                                  # 원격에만 있는 끝 커밋
                cp = st if g['push'] != 'none' else 'local'
            elif it['commit'] == gitinfo['main']['commits'][0][0]:
                cp = 'pushed' if g['push'] != 'none' else 'local'   # main 의 첫 커밋은 모든 브랜치 조상
            else:
                cp = 'missing'
        if it.get('commit') and cp != 'pushed':
            ready = False                                          # 2026-12-04 X3: 작업 커밋이 원격에 없으면 다 됨 아님
        out[b]['items'][iid] = {'cells': cells, 'passed': passed, 'done': done, 'ready': ready, 'commit_push': cp,
                                'title': it['title'], 'status': it['status'], 'tests': len(mine)}
        if it['status'] == '취소':
            continue
        c = out[b]['counts']
        c['items'] += 1
        c['done'] += done
        c['ready'] += ready
        c['failing'] += failing
        c['untested'] += not cells
        c['stale'] += stale
    return out


def compare(exp, got, where, problems):
    gb = {b['branch']: b for b in got['branches']}
    if set(gb) != set(exp):
        problems.append(f'{where}: 브랜치 다름 기대 {sorted(exp)} · 받음 {sorted(gb)}')
        return
    for b, e in exp.items():
        g = gb[b]
        if g['git'].get('push') != e['push']:
            problems.append(f'{where}: {b} 푸시 기대 {e["push"]} · 받음 {g["git"].get("push")}')
        if g['counts'] != e['counts']:
            problems.append(f'{where}: {b} 세기 기대 {e["counts"]} · 받음 {g["counts"]}')
        gi = {i['id']: i for i in g['items']}
        if set(gi) != set(e['items']):
            problems.append(f'{where}: {b} 작업 목록 다름')
            continue
        for iid, ei in e['items'].items():
            x = gi[iid]
            for k in ('passed', 'done', 'ready', 'commit_push', 'title', 'status', 'tests'):
                if x[k] != ei[k]:
                    problems.append(f'{where}: {iid} {k} 기대 {ei[k]!r} · 받음 {x[k]!r}')
            if set(x['cells']) != set(ei['cells']):
                problems.append(f'{where}: {iid} 칸 종류 기대 {sorted(ei["cells"])} · 받음 {sorted(x["cells"])}')
                continue
            for k, ec in ei['cells'].items():
                xc = x['cells'][k]
                for f in ('result', 'at', 'stale', 'undone', 'how'):
                    if xc[f] != ec[f]:
                        problems.append(f'{where}: {iid} {k}.{f} 기대 {ec[f]!r} · 받음 {xc[f]!r}')
                if len(xc['history']) != ec['n']:
                    problems.append(f'{where}: {iid} {k} 기록 수 기대 {ec["n"]} · 받음 {len(xc["history"])}')


# ── 붙여넣기 글 만들기 ────────────────────────────────────
def make_paste(rng, branch, nums):
    """→ (글, 기대 기록 [(n, kind, result, at, how)], 못 읽을 줄 수, 못 읽을 줄을 뺀 글)"""
    lines, want, bad, bads = [], [], 0, []
    day = TODAY.isoformat()
    for _ in range(rng.randint(1, 8)):
        r = rng.random()
        if r < 0.15:
            d = TODAY - dt.timedelta(days=rng.randint(0, 20))
            lines.append(f'{d.month}/{d.day}')
            day = d.isoformat()
            continue
        if r < 0.25:
            lines.append(f'{max(nums) + rng.randint(1, 5)} 통과')               # 없는 번호
            bad += 1
            bads.append(len(lines) - 1)
            continue
        if r < 0.3:
            lines.append(rng.choice([f'{rng.choice(nums)} 그냥 봤음',            # 결과 낱말 없음
                                     f'{TODAY.month}/{TODAY.day} 검사 메모',      # 날짜 뒤 번호 없음
                                     '1-1000000000 통과']))                       # 너무 큰 범위
            bad += 1
            bads.append(len(lines) - 1)
            continue
        pick = sorted(rng.sample(nums, k=min(len(nums), rng.randint(1, 3))))
        form = rng.random()
        if form < 0.15 and len(nums) > 1:
            text_n, ns = '전부', list(nums)
        elif form < 0.35 and len(pick) > 1 and pick == list(range(pick[0], pick[-1] + 1)):
            text_n, ns = f'{pick[0]}-{pick[-1]}', pick
        else:
            text_n, ns = ','.join(map(str, pick)), pick
        kind = rng.choice(KINDS)
        kw = rng.choice(KWORDS[kind])
        res = rng.choice(RESULTS)
        rw = rng.choice(WORDS[res])
        how = rng.choice(HOWS)
        at = day
        prefix = ''
        if rng.random() < 0.2:
            d = TODAY - dt.timedelta(days=rng.randint(0, 10))
            prefix = f'{d.isoformat()} '
            at = d.isoformat()
            if rng.random() < 0.5:
                hh, mm = rng.randint(0, 23), rng.randint(0, 59)
                prefix = f'{d.month}/{d.day} {hh}:{mm:02d} '
                at = f'{d.isoformat()} {hh:02d}:{mm:02d}'
        lines.append(f'{prefix}{text_n} {kw + " " if kw else ""}{rw}{" " + how if how else ""}'.replace('  ', ' '))
        for n in ns:
            want.append((n, kind, res, at, how))
    clean = '\n'.join(x for i, x in enumerate(lines) if i not in bads)
    return '\n'.join(lines), want, bad, clean


# ── 브라우저 ─────────────────────────────────────────────
def browser(port, width, out_dir, tag):
    url = f'http://127.0.0.1:{port}/ledger?selfcheck=1&view=all'
    prof = tempfile.mkdtemp(prefix='lgsim-chrome-')
    try:
        p = subprocess.run([str(HEADLESS), '--headless', '--disable-gpu', '--no-first-run', f'--user-data-dir={prof}',
                            f'--window-size={width},900', '--virtual-time-budget=8000', '--dump-dom', url],
                           capture_output=True, text=True, timeout=60)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    dom = p.stdout
    i, j = dom.find('<pre id="selfcheck">'), dom.find('</pre>', dom.find('<pre id="selfcheck">'))
    raw = html.unescape(dom[i + len('<pre id="selfcheck">'):j]) if i >= 0 else ''
    if not raw.strip():
        (out_dir / f'{tag}-{width}.html').write_text(dom, encoding='utf-8')
        return None
    return json.loads(raw)


def check_dom(sc, exp, width, problems):
    where = f'브라우저 {width}'
    if sc is None:
        problems.append(f'{where}: selfcheck 가 비었다 (화면이 안 그려짐)')
        return
    items = [i for b in exp.values() for i in b['items'].values()]
    cells = {r: 0 for r in ('pass', 'fail', 'partial', 'skip', 'none')}
    stale = undone = 0
    for it in items:
        for k in KINDS:
            c = it['cells'].get(k)
            cells[c['result'] if c else 'none'] += 1
            stale += bool(c and c['stale'])
            undone += bool(c and c['undone'])
    want = {'branches': len(exp), 'side': len(exp), 'items': len(items), 'cells': cells, 'stale': stale, 'undoneCells': undone,
            'notDone': sum(1 for i in items if i['status'] != '완료'), 'ready': sum(1 for i in items if i['ready']),
            'overflow': False, 'scripts': 0}
    for k, v in want.items():
        if sc.get(k) != v:
            problems.append(f'{where}: {k} 기대 {v} · 받음 {sc.get(k)}' + (f' · 넓은 것 {sc.get("wide")}' if k == 'overflow' else ''))
    titles = {iid: i['title'] for b in exp.values() for iid, i in b['items'].items()}
    for iid, t in titles.items():
        if sc['titles'].get(iid) != t:
            problems.append(f'{where}: {iid} 제목 글자 다름')
    for b, e in exp.items():
        if sc['push'].get(b) != e['push']:
            problems.append(f'{where}: {b} 푸시 표시 기대 {e["push"]} · 받음 {sc["push"].get(b)}')


# ── 씨앗 하나 ────────────────────────────────────────────
SIZES = {0: (0, 0, 0), 1: (1, 3, 3), 2: (4, 8, 6), 3: (7, 15, 9), 4: (12, 30, 15)}


def one(seed, port, keep=False):
    rng = random.Random(seed)
    size = 'huge' if seed % 25 == 24 else ['empty', 'tiny', 'small', 'medium', 'large'][seed % 5]
    nb, ni, nt = (15, 40, 20) if size == 'huge' else SIZES[seed % 5]
    backend = 'sqlite' if seed % 2 == 0 else 'jsonl'
    tmp = Path(tempfile.mkdtemp(prefix=f'lgsim-{seed}-'))
    out_dir = FORGE / 'atelier/sim/out' / TODAY.isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    problems, stat = [], {'seed': seed, 'size': size, 'backend': backend}
    t0 = time.time()
    hub = None
    try:
        names = [f'feat/s{seed}-{i}' if i % 3 else f'fix/s{seed}-{i}' for i in range(nb)]
        if nb and rng.random() < 0.5:
            names[0] = 'main'
        plan = {b: rng.choice(['pushed', 'ahead', 'none', 'behind', 'missing']) for b in names}
        if 'main' in plan:
            plan['main'] = 'pushed'
        repo, gitinfo, wts = make_git(tmp, plan, rng)
        hub = start_hub(tmp, port, backend, repo)
        api = Api(port, hub.app.token, 'sim')
        items, runs = {}, []

        def put(body):
            st, d, _ = api.ledger('/items', body)
            if st != 200:
                problems.append(f'작업 넣기 {st} {d}')
                return None
            items[d['item']['id']] = d['item']
            return d['item']

        def test(iid, kind, result, at=None, how=''):
            body = {'item': iid, 'kind': kind, 'result': result, 'how': how}
            if at:
                body['at'] = at
            st, d, _ = api.ledger('/tests', body)
            if st != 200:
                problems.append(f'테스트 넣기 {st} {d}')
                return
            runs.append(d['run'])

        for b in names:
            for n in range(1, (rng.randint(0, ni) if ni else 0) + 1):
                g = gitinfo.get(b)
                commit = None
                r = rng.random()
                if r < 0.5 and g:
                    commit = rng.choice(g['commits'])[0]
                elif r < 0.6:
                    commit = ''.join(rng.choice('0123456789abcdef') for _ in range(12))
                body = {'branch': b, 'n': n, 'title': rng.choice(TITLES) + f' {n}', 'status': rng.choice(['진행', '완료', '완료', '보류', '취소'])}
                if commit:
                    body['commit'] = commit
                if rng.random() < 0.3:
                    body['url'] = rng.choice(['/', 'http://127.0.0.1:9/', f'http://127.0.0.1:{port}/ledger'])
                it = put(body)
                if not it:
                    continue
                for _ in range(rng.randint(0, nt)):                 # 옛 날짜 테스트
                    d = TODAY - dt.timedelta(days=rng.randint(1, 30))
                    at = d.isoformat() if rng.random() < 0.5 else f'{d.isoformat()} {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}'
                    test(it['id'], rng.choice(KINDS), rng.choice(RESULTS), at, rng.choice(HOWS))
                if rng.random() < 0.15:                              # 같은 초에 테스트 → 제목 고침 (판 rev 로 옛 버전)
                    test(it['id'], rng.choice(KINDS), 'pass', None, '바로 고치기 전')
                    put({'branch': b, 'n': f'0{n}', 'title': it['title'] + ' 바로 고침'})   # 「0n」 도 같은 작업
                if rng.random() < 0.35:                              # 작업이 바뀜 — 커밋 · 제목 → 옛 테스트는 옛 버전
                    ch = {'branch': b, 'n': n}
                    if rng.random() < 0.5:
                        ch['title'] = rng.choice(TITLES) + f' {n} 고침'
                    else:
                        ch['commit'] = ''.join(rng.choice('0123456789abcdef') for _ in range(10))
                    put(ch)
                if rng.random() < 0.3:                               # 상태만 바뀜 — 옛 버전으로 보지 않는다
                    put({'branch': b, 'n': n, 'status': rng.choice(['진행', '완료'])})
                for _ in range(rng.randint(0, max(1, nt // 2))):    # 오늘 테스트 (날만 · 지금 시각)
                    at = TODAY.isoformat() if rng.random() < 0.6 else None
                    test(it['id'], rng.choice(KINDS), rng.choice(RESULTS), at, rng.choice(HOWS))
                if size in ('small', 'medium') and rng.random() < 0.15:  # 일곱 종류 모두 통과 — 다 됨 후보
                    put({'branch': b, 'n': n, 'status': '완료'})
                    for k in KINDS:
                        test(it['id'], k, 'pass', None, '전부 통과 시험')
        # 붙여넣기 — 작업이 있는 브랜치마다 하나
        pastes = 0
        for b in sorted({i['branch'] for i in items.values()}):
            nums = sorted(i['n'] for i in items.values() if i['branch'] == b)
            text, want, bad, clean = make_paste(rng, b, nums)
            st, d, _ = api.ledger('/paste', {'branch': b, 'text': text, 'today': TODAY.isoformat()})
            got = [(int(r['item'].rsplit('#', 1)[1]), r['kind'], r['result'], r['at'], r['how']) for r in d.get('runs', [])]
            if st != 200 or got != want or len(d.get('errors', [])) != bad:
                problems.append(f'붙여넣기 {b}: 기대 {want} 못읽음 {bad} · 받음 {got} 못읽음 {d.get("errors")} · 글 {text!r}')
                continue
            if bad:                                              # 못 읽은 줄이 있으면 저장을 막아야 한다
                st, d, _ = api.ledger('/paste', {'branch': b, 'text': text, 'today': TODAY.isoformat(), 'save': True})
                if st != 409 or d.get('saved') != 0:
                    problems.append(f'붙여넣기 {b}: 못 읽은 줄이 있는데 저장을 막지 않음 ({st} {d.get("saved")})')
            st, d, _ = api.ledger('/paste', {'branch': b, 'text': clean, 'today': TODAY.isoformat(), 'save': True, 'by': 'csh'})
            if d.get('saved') != len(want):
                problems.append(f'붙여넣기 저장 {b}: {d.get("saved")} ≠ {len(want)}')
            runs.extend(d.get('saved_runs', []))
            pastes += len(want)
        exp = expect(items, runs, gitinfo, wts)
        st, got, h = api.ledger()
        if st != 200:
            problems.append(f'요약 {st}')
        else:
            compare(exp, got, '요약', problems)
            st2, _, _ = api.call('GET', '/__at/boards/sim/ledger', headers={'If-None-Match': h.get('ETag', '')})
            if st2 != 304:
                problems.append(f'ETag 다시 받기 {st2} (304 기대)')
        # 다시 켜기 — 같은 data
        hub.stop()
        hub = start_hub(tmp, port, backend, repo)
        api = Api(port, hub.app.token, 'sim')
        st, got2, _ = api.ledger()
        if st == 200:
            compare(exp, got2, '다시 켠 뒤', problems)
        else:
            problems.append(f'다시 켠 뒤 요약 {st}')
        allc = [c for b in exp.values() for i in b['items'].values() for c in i['cells'].values()]
        stat.update(branches=len(exp), items=len(items), runs=len(runs), paste_runs=pastes,
                    stale=sum(c['stale'] for c in allc), undone=sum(c['undone'] for c in allc),
                    ready=sum(i['ready'] for b in exp.values() for i in b['items'].values()),
                    commit_push={k: sum(1 for b in exp.values() for i in b['items'].values() if i['commit_push'] == k)
                                 for k in ('pushed', 'local', 'missing')},
                    push={k: sum(1 for b in exp.values() if b['push'] == k) for k in ('pushed', 'ahead', 'none', 'behind', 'missing')})
        # 브라우저
        if HEADLESS.exists():
            for w in (1440, 375):
                check_dom(browser(port, w, out_dir, f'seed{seed}'), exp, w, problems)
        else:
            problems.append('chrome-headless-shell 이 없다 — 브라우저 확인 못 함')
    except Exception:
        problems.append('예외: ' + traceback.format_exc()[-1500:])
    finally:
        if hub:
            try:
                hub.stop()
            except Exception:
                pass
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
    stat.update(ok=not problems, problems=problems[:40], problem_count=len(problems), secs=round(time.time() - t0, 1),
                tmp=str(tmp) if keep else '')
    return stat


_PORT = None


def _init(q):
    global _PORT
    _PORT = q.get()


def _run(seed):
    return one(seed, _PORT)


def free_ports():
    """8790~8799 중 지금 비어 있는 것 (다른 프로그램이 쓰는 포트는 건너뛴다)."""
    import socket
    out = []
    for p in range(8790, 8800):
        x = socket.socket()
        try:
            x.bind(('127.0.0.1', p))
            out.append(p)
        except OSError:
            pass
        finally:
            x.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', default='0-49', help='0-49 · 7 · 1,5,9')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--keep', action='store_true')
    a = ap.parse_args()
    seeds = []
    for part in a.seeds.split(','):
        lo, _, hi = part.partition('-')
        seeds += list(range(int(lo), int(hi or lo) + 1))
    t0 = time.time()
    ports = free_ports()
    if not ports:
        print('8790~8799 에 빈 포트가 없다')
        return 2
    if len(seeds) == 1 or a.keep:
        res = [one(s, ports[0], keep=a.keep) for s in seeds]
    else:
        ctx = mp.get_context('spawn')                        # 대기열과 일꾼을 같은 방식으로 (섞으면 멈춘다 — 2026-11-04)
        q = ctx.Queue()
        n = min(a.workers, len(ports), len(seeds))
        for p in ports[:n]:
            q.put(p)
        with ctx.Pool(n, initializer=_init, initargs=(q,)) as pool:
            res = pool.map(_run, seeds, chunksize=1)
    out_dir = FORGE / 'atelier/sim/out' / TODAY.isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    ok = sum(r['ok'] for r in res)
    tot = {k: sum(r.get(k, 0) for r in res) for k in ('branches', 'items', 'runs', 'paste_runs', 'stale', 'undone', 'ready')}
    cp = {k: sum(r.get('commit_push', {}).get(k, 0) for r in res) for k in ('pushed', 'local', 'missing')}
    ps = {k: sum(r.get('push', {}).get(k, 0) for r in res) for k in ('pushed', 'ahead', 'none', 'behind', 'missing')}
    lines = [f'검증 장부 시뮬레이션 {TODAY} · {len(res)}회 · 통과 {ok} · 실패 {len(res) - ok} · {round(time.time() - t0)}초',
             f'합계 브랜치 {tot["branches"]} · 작업 {tot["items"]} · 테스트 기록 {tot["runs"]} (붙여넣기 {tot["paste_runs"]})',
             f'겪은 경우 — 옛 버전 칸 {tot["stale"]} · 미완료 때 칸 {tot["undone"]} · 다 됨 {tot["ready"]} · 커밋 {cp} · 브랜치 푸시 {ps}', '']
    for r in res:
        lines.append(f'{"OK " if r["ok"] else "NG "} seed {r["seed"]:>2} {r["size"]:<6} {r["backend"]:<6} 브랜치 {r.get("branches", "?"):>3} '
                     f'작업 {r.get("items", "?"):>4} 기록 {r.get("runs", "?"):>5} · {r["secs"]}s')
        for p in r['problems'][:6]:
            lines.append('      ' + p[:400])
    (out_dir / 'report.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    (out_dir / 'report.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines[:4]))
    for line in lines[4:]:
        if line.startswith('NG') or line.startswith('      '):
            print(line)
    print(f'보고: {out_dir / "report.txt"}')
    return 0 if ok == len(res) else 1


if __name__ == '__main__':
    sys.exit(main())
