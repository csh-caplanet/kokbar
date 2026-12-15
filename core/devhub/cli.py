"""kb — devhub 명령. `<forge 폴더>/bin/kb <명령>` (PYTHONPATH=core, python3 -m devhub.cli).

  kb init [--project P] [--origin URL]… [--port N]    지금 폴더에 .devtools/ 를 만들고 앱에 붙일 script 한 줄을 보여 준다
  kb serve [--port N]                                   허브를 켠다 (포트를 못 잡으면 종료 코드 2)
  kb up [--timeout 초]                                  Atelier(kb serve) + 같은 프로젝트 콕바(kokbar.toml 이 있으면 kokbar serve)를 서로 따로 뒤에서 켠다
  kb down                                               실행 파일(data/run.json · <문의 폴더>/.run/kokbar.json)의 pid 만 끈다
  kb card from-ask <콕바 문의 id> [--type defect|decision]   콕바 문의 → 카드 kq-<id> (짝도 남긴다)
  kb watch --as claude [--max 분] [--once]              세션 줄 스트림 — 한 줄 = 한 건 (Monitor 에 건다)
  kb wait --as codex [--timeout 25m] [--claim]           한 건 받으면 끝 (Codex 용). 없으면 TIMEOUT · 종료 코드 1
  kb claim <id> --as claude                             가져가기 — 남이 먼저 가져갔으면 종료 코드 3
  kb say "말" [--ask id] [--kind 진행|완료|질문] [--card c --state s]
  kb done <id> [--result "…"]
  kb import [--board B] [--file data.json]              카드 목록 넣기 (바뀐 카드만 card.data). 허브가 켜져 있으면 허브가 원천을 다시 읽는다
  kb propose <카드> --file prop.json [--by 세션]         제안 올리기 ({q, note, options:[{key,title,body,pros,cons,files,rec}]})
  kb vote <카드…> [--claude "A: 이유"] [--codex]          제안에 AI 의견 (codex exec -p test -s read-only, stdin=/dev/null)
  kb export                                             asks.md 를 지금 다시 만든다
  kb stats [--by day|kind|status]
  kb doctor                                             설정 · 토큰 · 저장소 · 포트 · 빌드 점검
  kb migrate --from <폴더> [--dry-run] [--board B]      옛 asks.md · notes.jsonl · state.json · cancels.json · proposals.json → DB

say · wait · claim · done · watch 는 HTTP 로 허브에 묻고, 허브가 꺼져 있거나 닿지 않으면(Codex 샌드박스 등) DB 를 직접 읽고 쓴다.
설정 찾기: --config → DEVTOOLS_CONFIG → 위로 .devtools/config.toml → 기본값.
"""
import argparse
import datetime
import fnmatch
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import config as config_mod

EXIT_OK, EXIT_ERR, EXIT_PORT, EXIT_CONFLICT, EXIT_NOTFOUND = 0, 1, 2, 3, 4


def err(msg):
    sys.stderr.write(msg.rstrip('\n') + '\n')


# ── 허브에 묻기 ──────────────────────────────────────────
class Unreachable(Exception):
    pass


class Client:
    def __init__(self, cfg):
        self.cfg = cfg
        self.base = f'http://127.0.0.1:{cfg.port}'
        try:
            self.token = Path(cfg.token_path).read_text().strip()
        except OSError:
            self.token = ''

    def _req(self, method, path, body=None):
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        return urllib.request.Request(self.base + path, data=data, method=method,
                                      headers={'X-Devtools-Token': self.token, 'Content-Type': 'application/json'})

    def call(self, method, path, body=None, timeout=10):
        """(상태, JSON). 허브가 없거나 · 다른 허브(토큰 불일치)거나 · 그 라우트가 없으면 Unreachable."""
        try:
            with urllib.request.urlopen(self._req(method, path, body), timeout=timeout) as r:
                return r.status, json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e:
            try:
                out = json.loads(e.read() or b'{}')
            except ValueError:
                out = {}
            if e.code == 401 or (e.code == 404 and out.get('reason') == 'no-route') or e.code == 503:
                raise Unreachable(f'HTTP {e.code} {out.get("reason", "")}')
            return e.code, out
        except (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError) as e:
            raise Unreachable(str(getattr(e, 'reason', e)))

    def open_stream(self, path, timeout):
        try:
            r = urllib.request.urlopen(self._req('GET', path), timeout=timeout)
        except urllib.error.HTTPError as e:
            raise Unreachable(f'HTTP {e.code}')
        except (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError) as e:
            raise Unreachable(str(getattr(e, 'reason', e)))
        return r


def fallback_note(why):
    err(f'(허브에 닿지 않는다 — {why} → DB 직접)')


def open_store(cfg):
    from .store import open_store as _open
    return _open(cfg)


def parse_duration(s, default):
    if s is None:
        return default
    m = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*([smh]?)\s*', str(s))
    if not m:
        raise SystemExit(f'시간 형식: 90s · 25m · 1h (받은 값 {s!r})')
    n = float(m.group(1))
    return int(n * {'': 1, 's': 1, 'm': 60, 'h': 3600}[m.group(2)])


# ── 명령 ────────────────────────────────────────────────
CONFIG_TEMPLATE = '''# devhub 설정 — kb init 이 만들었다. 키 설명: forge 의 atelier/README.md
# 경로 값은 이 .devtools/ 폴더 기준이다.
project = "{project}"
port    = {port}
data    = "data"

[hub]
modules = ["kokbar"]          # 코어가 불러올 라우트 모듈 (atelier 는 아래 [atelier] enabled 로)

[kokbar]
origins = [{origins}]         # 막대를 띄울 앱 주소 — 스킴 · 호스트 · 포트까지 그대로
legacy_port = 0               # 옛 /ping /ask /history 를 따로 받을 포트 (0 = 끔)
max_body_mb = 20

[store]
backend   = "auto"            # auto = sqlite → jsonl (처음 켤 때 한 번 고른다)
md_export = "data/asks.md"    # 만들어지는 파일 — 손으로 고치지 않는다

[push]
transport = "auto"            # auto = sse → longpoll → poll
poll_ms   = 3000

[session]
consumers = ["claude", "codex"]
watch_max_minutes = 28

# [atelier]
# enabled = true
# board   = "release-…"
# who     = "me"             # 화면에서 사람이 한 일 · 장부 「직접」 종류에 붙는 이름
# codex_profile = ""         # kb vote --codex 가 쓸 codex 프로필 (비우면 -p 없이)
'''


GITIGNORE_NEED = ('data/', 'token', '__pycache__/')
GITIGNORE_HEAD = '# 기록 · 토큰은 저장소에 올리지 않는다 (config.toml 만 올려도 된다)\n'


def _gi_pattern(line):
    """.gitignore 한 줄 → (부정인가, 패턴) — 앞 슬래시 · 뒤 슬래시를 뗀 비교용. 주석 · 빈 줄은 (False, '')"""
    t = line.strip()
    if not t or t.startswith('#'):
        return False, ''
    neg = t.startswith('!')
    return neg, (t[1:] if neg else t).strip().lstrip('/').rstrip('/')


def _gi_probe(name):
    """need 줄 하나가 막아야 하는 경로 하나 — git check-ignore 로 확인할 모의 경로"""
    if name.endswith('/'):
        return name + 'x'
    return name.replace('*', 'x')


def _git_check_ignored(base, rels):
    """base 안의 상대 경로들을 실제 `git check-ignore` 로 본다 → 'skip-nogit' | 'skip-norepo' | 못 막힌 경로 목록."""
    import subprocess
    try:
        r = subprocess.run(['git', '-C', str(base), 'rev-parse', '--is-inside-work-tree'], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return 'skip-nogit'
    if r.returncode != 0:
        return 'skip-norepo'
    bad = []
    for rel in rels:
        try:
            c = subprocess.run(['git', '-C', str(base), 'check-ignore', '-q', '--', rel], capture_output=True, timeout=10).returncode
        except (OSError, subprocess.SubprocessError):
            return 'skip-nogit'
        if c != 0:
            bad.append(rel)
    return bad


def ensure_gitignore(gi, need=GITIGNORE_NEED, head=GITIGNORE_HEAD):
    """gi 에 need 의 줄이 없으면 덧붙인다(있는 줄 · 순서는 그대로). 파일이 없으면 만든다. 덧붙인 줄 목록을 돌려준다 (P03).
    need 줄이 있어도 그 뒤에 `!token` 같은 부정 줄이 있으면 효과가 없다 — 경고하고 맨 끝에 다시 쓴다. 끝으로 실제
    `git check-ignore` 로 막혔는지 확인한다(git 이 없으면 건너뛰고 한 줄 적는다) (R03)."""
    gi = Path(gi)
    old = gi.read_text(encoding='utf-8') if gi.exists() else head
    have = old.splitlines()
    parsed = [_gi_pattern(ln) for ln in have]
    add, shadow = [], []
    for n in need:
        key = n.rstrip('/')
        pos = [i for i, (neg, p) in enumerate(parsed) if not neg and p == key]
        neg = [i for i, (ng, p) in enumerate(parsed) if ng and p and (p == key or fnmatch.fnmatch(key, p))]
        last_pos = pos[-1] if pos else -1
        if neg and neg[-1] > last_pos:
            shadow.append((n, have[neg[-1]].strip()))
            add.append(n)
        elif not pos:
            add.append(n)
    for n, ln in shadow:
        print(f'경고: {gi} 의 `{ln}` 가 `{n}` 제외를 되돌린다 — 맨 끝에 `{n}` 을 다시 넣는다', file=sys.stderr)
    if add:
        if old and not old.endswith('\n'):
            old += '\n'
        gi.write_text(old + '\n'.join(add) + '\n', encoding='utf-8')
    res = _git_check_ignored(gi.parent, [_gi_probe(n) for n in need])
    if res == 'skip-nogit':
        print('git 이 없어 저장소 제외 확인(git check-ignore)을 건너뛴다', file=sys.stderr)
    elif isinstance(res, list) and res:
        print(f'경고: {gi.parent} 의 {" · ".join(res)} 가 아직 저장소에 올라갈 수 있다 — 다른 .gitignore 규칙(예: 부정 줄)이 덮는다. git check-ignore -v 로 찾는다', file=sys.stderr)
    return add


# 콕바 수신기가 문의 폴더에 만드는 이름만 (2026-12-11 G1 — 코드에서 확인: records.py · receiver.py · activity.py · trace.py · drafts.py · say.py).
# `*` 로 막지 않는다 — kokbar.toml 이 vendor 폴더와 같으면 <판>/kokbar.js 까지 무시돼 새 판이 스테이징에서 조용히 빠졌다.
KOKBAR_NEED = ('asks/', 'asks.md', 'notes.jsonl', 'cids.json', 'cids.json.tmp-*', 'cids.json.bad-*', 'cids.lock/', 'reads.json', 'reads.hold.json', 'stars.json',
               'labels.json', 'events.jsonl', 'card-links.json', 'receiver.log', '.run/', 'trace/', 'activity/', 'drafts/', 'usage/')
KOKBAR_GI_HEAD = '# 콕바 문의 · 사진 · 실행 기록은 저장소에 올리지 않는다 (kokbar.toml · 받은 판 폴더(vendor)는 올려도 된다)\n'
KOKBAR_GI_OLD_HEAD = '# 콕바 문의 · 사진 · 실행 기록은 저장소에 올리지 않는다 (kokbar.toml 만 올려도 된다)'


KOKBAR_GI_OLD_LINES = ('*', '!.gitignore', '!kokbar.toml')       # 예전 생성 판이 쓴 줄 (머리 주석 다음)


def _migrate_old_kokbar_gi(gi):
    """옛 `*` 판 .gitignore → 파일을 지우지 않는다. 머리 주석과 예전 생성 줄(`*` · `!.gitignore` · `!kokbar.toml`)만 빼고, 그 밖의 줄은
    (사용자가 더한 `private/` 같은 것) 그대로 둔다. 생성 구역은 새 머리 주석(KOKBAR_GI_HEAD)으로 구분한다 (N03)."""
    lines = gi.read_text(encoding='utf-8').splitlines()
    keep = []
    for i, ln in enumerate(lines):
        if i == 0 and ln.startswith(KOKBAR_GI_OLD_HEAD):
            continue
        if ln.strip() in KOKBAR_GI_OLD_LINES:
            continue
        keep.append(ln)
    while keep and not keep[0].strip():
        keep.pop(0)
    while keep and not keep[-1].strip():
        keep.pop()
    body = ('\n'.join(keep) + '\n\n' if keep else '') + KOKBAR_GI_HEAD      # 사용자 줄 먼저, 그 뒤가 생성 구역(머리 주석 아래로 필요한 줄이 붙는다)
    gi.write_text(body, encoding='utf-8')


def kokbar_dir_gitignore(cfg):
    """kb up 이 만드는 콕바 문의 폴더(kq/ 등)가 프로젝트 안쪽이면 그 안에 .gitignore 를 두거나 모자란 줄을 보완한다. 바꾼 경로 또는 None (P03 · R03 · G1)."""
    try:
        k = config_mod.find_kokbar(cfg) or {}
    except Exception:   # noqa: BLE001
        return None
    kd = k.get('dir') if k.get('toml') else None      # kb up 이 직접 만드는 폴더만 (문의 폴더를 바로 준 경우는 읽기만)
    if not kd:
        return None
    root = Path(cfg.root).resolve()
    kd = Path(kd).resolve()
    if kd == root or root not in kd.parents:
        return None
    kd.mkdir(parents=True, exist_ok=True)
    gi = kd / '.gitignore'
    if gi.exists() and gi.read_text(encoding='utf-8').startswith(KOKBAR_GI_OLD_HEAD):
        _migrate_old_kokbar_gi(gi)                     # 우리가 예전에 쓴 `*` 판 — 생성 줄만 새 것으로 바꾸고 사용자가 더한 줄은 둔다 (G1 · N03)
    added = ensure_gitignore(gi, need=KOKBAR_NEED, head=KOKBAR_GI_HEAD)
    return gi if added else None


def cmd_init(a):
    root = Path(a.dir or os.getcwd()).resolve()
    d = root / '.devtools'
    project = a.project or re.sub(r'[^a-z0-9_-]+', '-', root.name.lower()).strip('-') or 'app'
    port = a.port or 8790
    cfgp = d / 'config.toml'
    # 파일을 만들기 전에 값부터 본다 — 잘못된 포트 · 출처로 반쯤 만든 폴더를 남기지 않는다 (P05)
    if not isinstance(port, int) or not 1 <= port <= 65535:
        print(f'포트 {port!r} 는 쓸 수 없다 — 1~65535 사이 숫자로 (예: kb init --port 8790)', file=sys.stderr)
        return EXIT_ERR
    for o in a.origin or []:
        pu = urllib.parse.urlparse(o)
        if pu.scheme not in ('http', 'https') or not pu.hostname:
            print(f'--origin {o!r} 는 주소 모양이 아니다 — http://localhost:3000 처럼 스킴 · 호스트 · 포트 그대로', file=sys.stderr)
            return EXIT_ERR
    d.mkdir(parents=True, exist_ok=True)
    (d / 'data').mkdir(parents=True, exist_ok=True)
    if cfgp.exists() and not a.force:
        print(f'있다 — 그대로 둔다: {cfgp} (덮으려면 --force)')
    else:
        origins = ', '.join(json.dumps(o.rstrip('/')) for o in (a.origin or []))
        cfgp.write_text(CONFIG_TEMPLATE.format(project=project, port=port, origins=origins), encoding='utf-8')
        print(f'만듦: {cfgp}')
    gi = d / '.gitignore'
    existed = gi.exists()
    added = ensure_gitignore(gi)
    if added:
        print(('덧붙임: ' if existed else '만듦: ') + f'{gi} ({" · ".join(added)})')
    try:
        cfg = config_mod.load(explicit=cfgp)
    except config_mod.ConfigError as e:
        print(f'설정이 맞지 않는다 — {e}\n  고칠 곳: {cfgp}', file=sys.stderr)
        return EXIT_ERR
    made = kokbar_dir_gitignore(cfg)
    if made:
        print(f'만듦: {made} (콕바 문의 폴더는 저장소에 올리지 않는다)')
    from .http import ensure_token
    ensure_token(cfg)
    print(f'토큰: {cfg.token_path} (0600)')
    print('\n앱의 개발 화면에만 붙인다 — 운영 HTML 에는 넣지 않는다:')
    print(f'<script src="http://127.0.0.1:{cfg.port}/kokbar.js" defer data-enabled="true" data-project="{cfg.project}"></script>')
    if not cfg.origins:
        print(f'\n※ 허용 출처가 비어 있다 — {cfgp} 의 kokbar.origins 에 앱 주소를 넣는다')
    print(f'켜기: kb serve   (포트 {cfg.port})')
    return EXIT_OK


def cmd_serve(a, cfg):
    from .http import Hub, PortBusy
    try:
        hub = Hub(cfg, port=a.port)
        hub.bind()
    except PortBusy as e:
        err(str(e))
        return EXIT_PORT
    except RuntimeError as e:      # 라우트 모듈 없음 · proxy 가 이 컴퓨터 주소가 아님 등 — 설정 문제를 한 줄로 (P05)
        err(f'허브를 켜지 못했다 — {e}')
        return EXIT_ERR
    hub.serve_forever()
    return EXIT_OK


def cmd_watch(a, cfg):
    max_s = int(a.max * 60) if a.max else int(cfg.section('session').get('watch_max_minutes') or 28) * 60
    q = urllib.parse.urlencode({'as': a.as_, 'max': max_s, **({'once': 1} if a.once else {})})
    try:
        r = Client(cfg).open_stream('/__hub/session/stream?' + q, timeout=max_s + 60)
    except Unreachable as e:
        fallback_note(str(e))
        from .bus import poll_waiter
        from .sse import session_lines
        store = open_store(cfg)
        for line in session_lines(store, a.as_, poll_waiter(store), max_s, a.once):
            print(line, flush=True)
        return EXIT_OK
    with r:
        for raw in r:
            print(raw.decode('utf-8').rstrip('\n'), flush=True)
    return EXIT_OK


def cmd_wait(a, cfg):
    timeout = parse_duration(a.timeout, 25 * 60)
    q = urllib.parse.urlencode({'as': a.as_, 'timeout': timeout, **({'claim': 1} if a.claim else {})})
    try:
        code, out = Client(cfg).call('GET', '/__hub/session/wait?' + q, timeout=timeout + 30)
        if code != 200:
            err(f'허브 오류 {code}: {out}')
            return EXIT_ERR
        ask = out.get('ask')
    except Unreachable as e:
        fallback_note(str(e))
        from .bus import poll_waiter
        from .sse import ask_line, next_for
        store = open_store(cfg)
        wait = poll_waiter(store)
        end = time.monotonic() + timeout
        cursor = store.last_seq()
        a_ = next_for(store, a.as_, a.claim)
        while not a_ and time.monotonic() < end:
            _, cursor = wait(cursor, min(30, end - time.monotonic()))
            a_ = next_for(store, a.as_, a.claim)
        ask = ask_line(a_) if a_ else None
    if not ask:
        print('TIMEOUT', flush=True)
        return EXIT_ERR
    print('ASK ' + json.dumps(ask, ensure_ascii=False), flush=True)
    return EXIT_OK


def _board(cfg, b=None):
    return b or cfg.section('atelier').get('board') or None


def _trace_cli(cfg, ev, aid, why, src='say'):
    """kb say · done 이 남긴 사건을 진단 기록에 (허브가 꺼져 있어도 된다). 글은 싣지 않는다. 못 써도 명령은 계속."""
    try:
        s = cfg.section('atelier')
        if s.get('trace') is False:
            return
        _atelier('trace').Trace(cfg.data_dir, enabled=True, keep=s.get('trace_keep')).emit(ev, src=src, id=aid, ok=True, why=why)
    except Exception:   # noqa: BLE001 — 진단 기록이 명령을 막지 않는다
        pass


def _usage_cli_say(cfg, ask):
    """kb say 가 끝난 뒤 — say 이력 한 줄만 남긴다(수집은 하지 않는다 — 수신기 · 화면 · kb usage 가 호출 시각으로 붙인다). 실패해도 조용히"""
    try:
        if cfg.section('atelier').get('usage') is False:
            return
        from . import usage_load
        mod, _ = usage_load.load()
        if mod is None or mod.off_env():
            return
        ms = 0
        if ask:
            try:
                row = open_store(cfg).get_ask(ask)
                ms = int(datetime.datetime.fromisoformat(str(row['created_at']).replace('Z', '+00:00')).timestamp() * 1000)
            except Exception:   # noqa: BLE001 — 문의 시각을 모르면 이 세션의 지난 say 이후로
                ms = 0
        mod.note_say(str(cfg.data_dir), ask or '', ms)
    except Exception:   # noqa: BLE001 — 기록이 say 를 막지 않는다
        pass


def cmd_usage(a, cfg):
    """토큰 · 계정 기록 보기 — 허브 없이 대화 기록을 바로 읽는다"""
    from . import usage_load
    mod, _ = usage_load.load()
    if mod is None:
        err('토큰 · 계정 기록: 꺼짐 — 콕바 usage.py 를 찾지 못했다 (DEVTOOLS_USAGE_PY 로 경로를 줄 수 있다)')
        return EXIT_OK
    on = not (mod.off_env() or cfg.section('atelier').get('usage') is False)
    keep = int(cfg.section('atelier').get('usage_keep') or 0) or mod.KEEP_DEFAULT
    base, root = str(cfg.data_dir), str(cfg.root)
    if on and not a.no_collect:
        mod.collect(base, root, budget=mod.CLI_BUDGET, wait=mod.LOCK_WAIT, keep=keep)
    d = mod.data(base, project=cfg.project or '', on=on, day=a.day or '', days_n=a.days or 0)
    print(json.dumps(d, ensure_ascii=False) if a.json else mod.render_text(d))
    return EXIT_OK


def cmd_say(a, cfg):
    text = ' '.join(a.text).strip()
    body = {'text': text, 'ask': a.ask, 'card': a.card, 'state': a.state, 'kind': a.kind, 'as': a.as_,
            'board': _board(cfg, a.board) or cfg.project or 'default'}   # Atelier 와 같은 보드 (허브가 꺼졌을 때도)
    try:
        code, out = Client(cfg).call('POST', '/__hub/replies', body)
        if code == 404:
            err(f'없는 문의: {a.ask}')
            return EXIT_NOTFOUND
        if code == 409:
            err(f'없는 카드: {out.get("card") or a.card} — 보드 {body["board"]} 에 없어 상태를 남기지 않았다')
            return EXIT_NOTFOUND
        if code != 200:
            err(f'못 남겼다 ({code}): {out}')
            return EXIT_ERR
    except Unreachable as e:
        fallback_note(str(e))
        from . import actions, kinds
        from .store import CARD_STATES, Conflict, NotFound
        store = open_store(cfg)
        try:
            out = actions.say(store, text, ask=a.ask, card=a.card, board=body['board'], kind=a.kind, who=a.as_, state=a.state,
                              reply_kinds=kinds.load(cfg.kinds_path).reply_kinds,
                              states=tuple(cfg.section('atelier').get('states') or CARD_STATES))
        except actions.ActionError as x:
            err(f'못 남겼다: {x.reason} {x.extra or ""}')
            return EXIT_ERR
        except NotFound as x:
            err(str(x))
            return EXIT_NOTFOUND
        except Conflict as x:
            err(f'{x} — 상태를 남기지 않았다')
            return EXIT_NOTFOUND
    _usage_cli_say(cfg, a.ask)
    if a.ask:
        _trace_cli(cfg, 'note.say', a.ask, {'진행': 'progress', '완료': 'done', '질문': 'question'}.get(a.kind, 'answer'), src='say')
        if a.kind == '완료':
            _trace_cli(cfg, 'ask.done', a.ask, 'say')
    print(f'남김 {a.kind}' + (f' · 문의 {a.ask}' if a.ask else '') + (f' · 카드 {out.get("card") or a.card}→{a.state}' if (out.get('card') or a.card) and a.state else '')
          + f' · seq {",".join(str(s) for s in out.get("seqs", []) if s)}')
    return EXIT_OK


def cmd_trace(a, cfg):
    """진단 기록 보기 — 허브 없이 파일을 바로 읽는다."""
    tr = _atelier('trace')
    kdir, mismatch = None, ''
    if a.with_kokbar:
        k = config_mod.find_kokbar(cfg)
        kdir = k.get('dir')
        run = _kokbar_run(k) if kdir else None
        want = cfg.project or ''
        for label, got in (('kokbar.toml', k.get('project')), ('실행 파일', (run or {}).get('project'))):
            if label == '실행 파일' and run is None:
                continue                                    # 꺼져 있으면 실행 파일이 없다 — toml 만 본다
            if kdir and got != want and (got or want):      # 짝(같은 프로젝트)이 아닌 콕바 기록은 섞지 않는다 (P07)
                mismatch = f'{label} 의 프로젝트 {got or "-"!r} 가 이 프로젝트 {want or "-"!r} 와 다르다'
                break
        if mismatch:
            kdir = None
    d = tr.data(cfg.data_dir, day=a.day or '', id=a.id or '', errors=a.errors, page=a.page, with_kokbar=kdir, want_kokbar=bool(a.with_kokbar))
    if mismatch:
        d['kokbar']['why'] = 'mismatch'
        d['merge_why'] = 'mismatch'
        err(f'콕바 기록을 합치지 않는다 — {mismatch}')
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
    else:
        print(tr.report(d))
    return EXIT_ERR if d.get('read') == 'unreadable' else EXIT_OK


def cmd_claim(a, cfg):
    try:
        code, out = Client(cfg).call('POST', f'/__hub/asks/{urllib.parse.quote(a.id)}/claim', {'as': a.as_})
    except Unreachable as e:
        fallback_note(str(e))
        from .store import Conflict, NotFound
        try:
            ask, _ = open_store(cfg).claim(a.id, a.as_)
            code, out = 200, {'ask': ask}
        except Conflict as x:
            code, out = 409, {'by': (x.ask or {}).get('claimed_by'), 'status': (x.ask or {}).get('status')}
        except NotFound:
            code, out = 404, {}
    if code == 409:
        err(f'이미 다른 쪽이 가져갔다 — {out.get("by") or out.get("status")}')
        return EXIT_CONFLICT
    if code == 404:
        err(f'없는 문의: {a.id}')
        return EXIT_NOTFOUND
    if code != 200:
        err(f'못 가져왔다 ({code}): {out}')
        return EXIT_ERR
    print(f'가져감 {a.id} · {a.as_}')
    return EXIT_OK


def cmd_done(a, cfg):
    result = ' '.join(a.result or []).strip()
    try:
        code, out = Client(cfg).call('POST', f'/__hub/asks/{urllib.parse.quote(a.id)}/done', {'as': a.as_, 'result': result})
    except Unreachable as e:
        fallback_note(str(e))
        from .store import NotFound
        try:
            open_store(cfg).set_result(a.id, a.as_, result, done=True)
            code = 200
        except NotFound:
            code = 404
    if code == 404:
        err(f'없는 문의: {a.id}')
        return EXIT_NOTFOUND
    if code != 200:
        err(f'못 끝냈다 ({code})')
        return EXIT_ERR
    _trace_cli(cfg, 'ask.done', a.id, 'done', src='say')
    print(f'끝냄 {a.id}' + (f' · 결과: {result[:80]}' if result else ''))
    return EXIT_OK


def _atelier(name='routes'):
    """<forge 폴더>/atelier/<name>.py 를 불러온다 (DB 직접 쓰기 · 의견 묻기에 Atelier 코드를 같이 쓴다)."""
    from importlib import util
    path = config_mod.FORGE_ROOT / 'atelier' / f'{name}.py'
    spec = util.spec_from_file_location(f'atelier_{name}', path)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _at_path(board, tail):
    return f'/__at/boards/{urllib.parse.quote(board, safe="")}/{tail}'


def cmd_import(a, cfg):
    src = a.file or cfg.section('atelier').get('source')
    if not src:
        err('--file 을 주거나 설정 [atelier] source 를 채운다')
        return EXIT_ERR
    board = _board(cfg, a.board) or cfg.project or 'default'
    own = cfg.section('atelier').get('source')
    if a.file and own and cfg.resolve(a.file).resolve() != cfg.resolve(own).resolve():
        err(f'[atelier] source({own}) 가 있다 — 다른 파일은 넣지 않는다 (원천을 바꾸려면 설정을 고친다)')
        return EXIT_ERR
    try:
        code, out = Client(cfg).call('POST', _at_path(board, 'import'), {'file': a.file} if a.file else {}, timeout=60)
        if code != 200:
            err(f'못 넣었다 ({code}): {out.get("reason")} {out.get("message", "")}')
            return EXIT_ERR
        changed, total = out['changed'], out['total']
    except Unreachable as e:
        fallback_note(str(e))
        try:
            changed, total = _atelier().import_source(open_store(cfg), board, cfg.resolve(src),
                                                      title=str(cfg.section('atelier').get('title') or board))
        except (OSError, ValueError) as x:
            err(f'못 넣었다: {x}')
            return EXIT_ERR
    print(f'카드 {total}장 중 {changed}장 바뀜 · 보드 {board}')
    return EXIT_OK


def cmd_propose(a, cfg):
    try:
        obj = json.loads(Path(a.file).expanduser().read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        err(f'제안 파일을 못 읽었다: {e}')
        return EXIT_ERR
    if isinstance(obj, dict) and a.card in obj and isinstance(obj[a.card], dict) and 'options' not in obj:
        obj = obj[a.card]                                    # {카드: 제안} 묶음 파일(옛 proposals-batch)이면 그 카드 것만
    board = _board(cfg, a.board) or cfg.project or 'default'
    try:
        code, out = Client(cfg).call('POST', _at_path(board, 'proposals'), {'card': a.card, 'proposal': obj, 'by': a.by})
        if code == 404:
            err(f'없는 카드 · 보드: {a.card} · {board} ({out.get("reason")})')
            return EXIT_NOTFOUND
        if code != 200:
            err(f'못 올렸다 ({code}): {out.get("reason")} {out.get("message", "")}')
            return EXIT_ERR
        seqs = out.get('seqs', [])
    except Unreachable as e:
        fallback_note(str(e))
        store = open_store(cfg)
        if a.card not in {str(c.get('id')) for c in store.cards(board)}:
            err(f'없는 카드: {a.card} · 보드 {board}')
            return EXIT_NOTFOUND
        try:
            seqs = _atelier().put_proposal(store, board, a.card, obj, by=a.by)
        except ValueError as x:
            err(f'제안 모양이 틀렸다: {x}')
            return EXIT_ERR
    print(f'제안 올림 · 카드 {a.card} · 안 {len(obj.get("options") or [])}개 · seq {",".join(str(s) for s in seqs)}')
    return EXIT_OK


def cmd_vote(a, cfg):
    if not a.claude and not a.codex:
        err('--claude "A: 이유" 또는 --codex 중 하나는 준다')
        return EXIT_ERR
    board = _board(cfg, a.board) or cfg.project or 'default'
    vote = _atelier('vote')
    props = open_store(cfg).proposals(board)            # 읽기만 (허브가 켜져 있어도 WAL 이라 같이 읽는다)
    bad = 0
    for card in a.cards:
        p = props.get(card)
        if not p:
            err(f'제안 없음: {card}')
            bad += 1
            continue
        votes = ([vote.claude(a.claude)] if a.claude else []) + \
                ([vote.ask_codex(p, cfg.project, cwd=cfg.root, profile=cfg.section('atelier').get('codex_profile') or None)] if a.codex else [])
        try:
            code, out = Client(cfg).call('POST', _at_path(board, 'votes'), {'card': card, 'votes': votes})
            if code != 200:
                err(f'못 적었다 ({code}): {out.get("reason")}')
                bad += 1
                continue
        except Unreachable as e:
            fallback_note(str(e))
            _atelier().put_votes(open_store(cfg), board, card, votes)
        for v in votes:
            print(f'{card} {v["who"]} {v["pick"]} — {v["why"]}')
    return EXIT_ERR if bad else EXIT_OK


# ── 검증 장부 (2026-11-04) ───────────────────────────────
def _ledger_call(cfg, board, tail, body, direct):
    """허브로 먼저, 닿지 않으면 DB 직접 (direct(store) → dict). → (상태, dict)"""
    try:
        if body is None:
            return Client(cfg).call('GET', _at_path(board, tail))
        return Client(cfg).call('POST', _at_path(board, tail), body)
    except Unreachable as e:
        fallback_note(str(e))
        from .store import NotFound
        try:
            return 200, direct(open_store(cfg))
        except NotFound as x:
            return 404, {'reason': 'notfound', 'message': str(x)}
        except ValueError as x:
            return 400, {'reason': 'bad', 'message': str(x)}


def _ledger_board(cfg, a):
    return _board(cfg, getattr(a, 'board', None)) or cfg.project or 'default'


def _bad(code, out):
    err(f'못 했다 ({code}): {out.get("reason", "")} {out.get("message", "")}'.rstrip())
    return EXIT_NOTFOUND if code == 404 else EXIT_ERR


def cmd_work(a, cfg):
    board = _ledger_board(cfg, a)
    body = {'branch': a.branch, 'n': a.n, 'title': ' '.join(a.title) or None, 'status': a.status, 'commit': a.commit,
            'url': a.url, 'note': a.note, 'by': a.as_}
    body = {k: v for k, v in body.items() if v is not None}
    code, out = _ledger_call(cfg, board, 'ledger/items', body,
                             lambda st: {'item': st.put_work_item(board, body, a.as_)[0]})
    if code != 200:
        return _bad(code, out)
    it = out['item']
    print(f'작업 {it["id"]} · {it["status"]} · {it["title"]}')
    return EXIT_OK


def cmd_test(a, cfg):
    board = _ledger_board(cfg, a)
    body = {'item': f'{a.branch}#{a.n}', 'kind': a.kind, 'result': a.result, 'at': a.at, 'how': ' '.join(a.how or []) or None,
            'evidence': a.evidence, 'by': a.as_}
    body = {k: v for k, v in body.items() if v is not None}
    code, out = _ledger_call(cfg, board, 'ledger/tests', body,
                             lambda st: {'run': st.add_test_run(board, body, a.as_)[0]})
    if code != 200:
        return _bad(code, out)
    r = out['run']
    print(f'테스트 {r["item"]} · {r["kind"]} {r["result"]} · {r["at"]}' + ('' if r['item_status'] == '완료' else ' · 작업 미완료 때 기록'))
    return EXIT_OK


def _who(cfg):
    """사람 이름 — 설정 [atelier] who (기본 me). 장부 「직접」 종류 · test-paste 의 기본 --as (2026-12-04 C18)"""
    return str(cfg.section('atelier').get('who') or 'me')[:40]


def cmd_test_paste(a, cfg):
    if not a.as_:
        a.as_ = _who(cfg)
    board = _ledger_board(cfg, a)
    text = Path(a.file).expanduser().read_text(encoding='utf-8') if a.file else sys.stdin.read()
    body = {'branch': a.branch, 'text': text, 'save': bool(a.save), 'by': a.as_}
    if a.today:
        body['today'] = a.today

    def direct(st):
        lg = _atelier('ledger')
        if len(text) > lg.MAX_TEXT:
            raise ValueError(f'글이 {lg.MAX_TEXT}자를 넘는다 — 나눠서 넣기')
        runs, errs = lg.parse_paste(text, st.work_items(board), a.branch, today=a.today or None, who=_who(cfg))
        saved = 0
        if a.save and errs:
            return {'runs': runs, 'errors': errs, 'saved': 0, 'blocked': True}
        if a.save:
            for r in runs:
                st.add_test_run(board, dict(r, by=a.as_), a.as_)
                saved += 1
        return {'runs': runs, 'errors': errs, 'saved': saved}
    code, out = _ledger_call(cfg, board, 'ledger/paste', body, direct)
    blocked = code == 409 or out.get('blocked')
    if code not in (200, 409):
        return _bad(code, out)
    for r in out['runs']:
        print(f'  {r["item"]} · {r["kind"]} {r["result"]} · {r["at"]}' + (f' · {r["how"]}' if r['how'] else ''))
    for e in out['errors']:
        print(f'  못 읽음 {e["line"]}줄: {e["text"].strip()} — {e["reason"]}')
    print(f'{len(out["runs"])}건 읽음 · 못 읽은 줄 {len(out["errors"])} · '
          + ('저장 안 함 — 못 읽은 줄을 고치거나 지우고 다시' if blocked else f'저장 {out["saved"]}건' if a.save else '저장 안 함 (--save)'))
    return EXIT_ERR if out['errors'] else EXIT_OK


def cmd_ledger(a, cfg):
    board = _ledger_board(cfg, a)

    def direct(st):
        lg, rt = _atelier('ledger'), _atelier('routes')
        items = st.work_items(board)
        commits = {}
        for i in items:
            if i.get('commit'):
                commits.setdefault(i['branch'], []).append(i['commit'])
        repo = rt.ledger_repo(cfg)
        g = lg.git_state(repo, sorted({i['branch'] for i in items}), commits) if repo else {}
        return dict(lg.summarize(items, st.test_runs(board), g, who=_who(cfg)), board=board)
    code, out = _ledger_call(cfg, board, 'ledger', None, direct)
    if code != 200:
        return _bad(code, out)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return EXIT_OK
    marks = {'pass': 'O', 'fail': 'X', 'partial': '△', 'skip': '-'}
    for b in out['branches']:
        if a.branch and b['branch'] != a.branch:
            continue
        c, g = b['counts'], b['git']
        print(f'{b["branch"]}  작업 {c["done"]}/{c["items"]} 완료 · 다 됨 {c["ready"]} · 실패 {c["failing"]} · {out["push"].get(g.get("push"), g.get("push"))}'
              + (f' {g.get("ahead")}' if g.get('push') == 'ahead' else ''))
        for it in b['items']:
            cells = ' '.join(f'{k["k"]}:' + (marks[it['cells'][k['k']]['result']] + ('*' if it['cells'][k['k']]['stale'] else '')
                                              if k['k'] in it['cells'] else '.') for k in out['kinds'])
            print(f'  {it["n"]:>3} [{it["status"]}] {it["title"][:40]}  {cells}')
    return EXIT_OK


# ── 연동 (2026-12-04) — kb card from-ask · kb up · kb down ─────────
def cmd_card(a, cfg):
    from . import link
    k = config_mod.find_kokbar(cfg)
    if k['mode'] == 'off':
        err('콕바 연동이 꺼져 있다 — [atelier.link] kokbar = "off"')
        return EXIT_ERR
    if not k['dir']:
        err('콕바 문의 폴더를 못 찾았다 — 프로젝트 폴더 위로 kokbar.toml 이 없다 ([atelier.link] kokbar 에 경로를 준다)')
        return EXIT_ERR
    ask = link.read_kokbar_ask(k['dir'], a.ask_id)
    if not ask:
        err(f'없는 콕바 문의: {a.ask_id} ({Path(k["dir"]) / "asks.md"})')
        return EXIT_NOTFOUND
    try:
        card = link.card_from_ask(ask, a.type)
    except ValueError as e:
        err(str(e))
        return EXIT_ERR
    board = _board(cfg, a.board) or cfg.project or 'default'
    store = open_store(cfg)
    changed, seq = store.put_card(board, card, by=a.as_)
    store.link_ask(board, kokbar=a.ask_id, card=card['id'], by=a.as_)
    name = {'defect': '결함', 'decision': '결정'}[a.type]
    print(f'카드 {card["id"]} · {name} · 보드 {board} · ' + (f'올림 seq {seq}' if changed else '그대로 (이미 같은 카드)')
          + f' · {card["title"][:60]}')
    return EXIT_OK


def _get_json(url, timeout=1.5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read() or b'{}')
    except (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError, ValueError, OSError):
        return None


def _proc_cmd(pid):
    import subprocess
    try:
        return subprocess.run(['ps', '-p', str(int(pid)), '-o', 'command='], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        return ''


def _hub_alive(cfg):
    """켜진 이 프로젝트의 허브 → 실행 파일 값 (pid 살아 있고 ping 의 project · nonce 가 맞을 때). 없으면 None."""
    from . import link
    info = link.read_run(link.run_path(cfg))
    if not info:
        return None
    d = _get_json(f'http://127.0.0.1:{int(info.get("port") or 0)}/__hub/ping')
    if d and d.get('nonce') == info.get('nonce') and d.get('project') == cfg.project:
        return info
    return None


def _kokbar_run(k):
    from . import link
    return link.read_run(Path(k['dir']) / '.run' / 'kokbar.json') if k.get('dir') else None


def _kokbar_alive(k, project):
    """켜진 같은 프로젝트의 콕바 → {pid, port} (pid 는 모르면 None). 그 포트에 다른 프로젝트가 있으면 {'mismatch': 이름}."""
    info = _kokbar_run(k)
    port = (info or {}).get('port') or k.get('port')
    if not port:
        return None
    d = _get_json(f'http://127.0.0.1:{int(port)}/ping')
    if not d:
        return None
    if d.get('tool') != 'kokbar' or d.get('role') == 'atelier-hub':
        return {'mismatch': f'{d.get("tool")}/{d.get("role") or "-"}', 'port': port}
    want = k.get('project') or project
    if want and d.get('project') and d.get('project') != want:
        return {'mismatch': d.get('project'), 'port': port}
    if info and info.get('nonce') and d.get('nonce') and d['nonce'] != info['nonce']:
        info = None
    return {'pid': (info or {}).get('pid'), 'port': port}


def _spawn(cmd, cwd, log, env=None):
    """서로 독립인 뒤 프로세스 — 새 세션(start_new_session) · 표준입력 닫음 · 출력은 로그 파일. → (Popen, 로그 시작 자리)"""
    import subprocess
    log.parent.mkdir(parents=True, exist_ok=True)
    f = open(log, 'ab')
    f.write(f'\n== {time.strftime("%Y-%m-%d %H:%M:%S")} kb up: {" ".join(str(c) for c in cmd)}\n'.encode())
    f.flush()
    off = f.tell()
    try:
        p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                             start_new_session=True, close_fds=True, env=env)
    finally:
        f.close()
    return p, off


def _log_since(log, off):
    try:
        with open(log, 'rb') as f:
            f.seek(off)
            return f.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def _wait_ready(proc, log, off, check, deadline):
    """READY 줄 + check() 가 참이 될 때까지. → (True, 값) 또는 (False, 까닭)"""
    while time.monotonic() < deadline:
        text = _log_since(log, off)
        if 'READY' in text:
            v = check()
            if v:
                return True, v
        if proc.poll() is not None:
            tail = ' / '.join(ln for ln in text.strip().splitlines()[-3:])
            return False, f'종료 코드 {proc.returncode}' + (f' — {tail}' if tail else '')
        time.sleep(0.1)
    return False, f'{int(deadline - time.monotonic() + 0.5)}초 안에 READY 가 안 왔다 — 로그 {log}'


def _read_up(path):
    try:
        d = json.loads(Path(path).read_text(encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_up(path, d):
    from . import link
    if d:
        link.write_run(path, d)
    else:
        try:
            Path(path).unlink()
        except OSError:
            pass


def cmd_up(a, cfg):
    from . import link
    k = config_mod.find_kokbar(cfg)
    data = Path(cfg.data_dir)
    logs = data / 'logs'
    up_p = data / 'up.json'
    up = _read_up(up_p)
    deadline = time.monotonic() + float(a.timeout)
    started = {}
    # 1) 띄우기 — 둘을 먼저 다 띄우고 그다음 기다린다 (서로 기다리지 않는다)
    hub = _hub_alive(cfg)
    if not hub:
        if cfg.port == k.get('port'):
            err(f'Atelier 와 콕바가 같은 포트 {cfg.port} 를 쓴다 — 한쪽 설정을 바꾼다')
            return EXIT_ERR
        cmd = [config_mod.FORGE_ROOT / 'bin' / 'kb'] + (['--config', cfg.path] if cfg.path else []) + ['serve']
        started['atelier'] = _spawn(cmd, cfg.root, logs / 'atelier.log') + (logs / 'atelier.log',)
    kb = None
    if k['mode'] != 'off' and k['toml']:
        kb = _kokbar_alive(k, cfg.project)
        if kb and kb.get('mismatch'):
            err(f'콕바 포트 {kb["port"]} 에 다른 것이 있다 ({kb["mismatch"]}) — 켜지 않는다')
            kb = {'error': True}
        elif not kb:
            made = kokbar_dir_gitignore(cfg)
            if made:
                err(f'만듦: {made} (콕바 문의 폴더는 저장소에 올리지 않는다)')
            cmd = [config_mod.FORGE_ROOT / 'kokbar' / 'bin' / 'kokbar', 'serve']
            data_toml = config_mod._kokbar_toml_raw(k['toml'])
            if not (data_toml.get('serve') or {}).get('mode') and not data_toml.get('mode'):
                cmd += ['--mode', 'continuous']                    # kb up 은 오래 켜 둔다 (콕바 기본은 once)
            env = dict(os.environ, KOKBAR_CONFIG=str(k['toml']))
            started['kokbar'] = _spawn(cmd, k['toml'].parent, logs / 'kokbar.log', env) + (logs / 'kokbar.log',)
    # 2) 기다리기
    lines, bad = [], 0
    if hub:
        lines.append(f'Atelier  이미 켜짐 · http://127.0.0.1:{hub["port"]}/ · pid {hub["pid"]} · 프로젝트 {cfg.project or "-"}')
    else:
        proc, off, log = started['atelier']
        ok, v = _wait_ready(proc, log, off, lambda: (lambda i: i if i and i.get('pid') == proc.pid else None)(_hub_alive(cfg)), deadline)
        if ok:
            up['atelier'] = {'pid': proc.pid, 'port': v['port'], 'started': v.get('started')}
            lines.append(f'Atelier  http://127.0.0.1:{v["port"]}/ · pid {proc.pid} · 프로젝트 {cfg.project or "-"} · 로그 {log}')
        else:
            bad += 1
            err(f'Atelier 를 켜지 못했다 — {v}')
    if k['mode'] == 'off':
        lines.append('콕바     연동 끔 ([atelier.link] kokbar = "off") · Atelier 만')
    elif not k['toml']:
        lines.append('콕바     kokbar.toml 없음 · Atelier 만' + (f' (문의 폴더 {k["dir"]} 는 읽기만)' if k['dir'] else ''))
    elif kb and kb.get('error'):
        bad += 1
    elif kb:
        lines.append(f'콕바     이미 켜짐 · http://127.0.0.1:{kb["port"]} · pid {kb["pid"] or "?"} · 문의 폴더 {k["dir"]}')
    else:
        proc, off, log = started['kokbar']

        def kb_ready():
            v = _kokbar_alive(k, cfg.project)
            return v if v and not v.get('mismatch') else None
        ok, v = _wait_ready(proc, log, off, kb_ready, deadline)
        if ok:
            run = _kokbar_run(k)
            up['kokbar'] = {'pid': proc.pid, 'port': v['port'], 'dir': str(k['dir'])}
            lines.append(f'콕바     http://127.0.0.1:{v["port"]} · pid {proc.pid} · 문의 폴더 {k["dir"]} · 로그 {log}'
                         + ('' if run and run.get('pid') == proc.pid else ' · 실행 파일 없음(옛 수신기)'))
        else:
            bad += 1
            err(f'콕바를 켜지 못했다 — {v}')
    _write_up(up_p, up)
    for ln in lines:
        print(ln)
    return EXIT_ERR if bad else EXIT_OK


def _stop_pid(pid, wait=5.0):
    """SIGTERM → 기다림 → 그래도 살아 있으면 SIGKILL. 꺼졌으면 True."""
    import signal
    from . import link

    def gone():
        try:                                   # 내 자식이면(시험) 거둔다 — 좀비는 kill 0 에 살아 있다고 나온다
            if os.waitpid(pid, os.WNOHANG)[0] == pid:
                return True
        except ChildProcessError:
            pass
        except OSError:
            pass
        return not link.pid_alive(pid)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if gone():
            return True
        time.sleep(0.05)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        return True
    time.sleep(0.2)
    return gone()


def _kokbar_not_mine(k, run, cfg):
    """kb down 이 이 콕바를 꺼도 되나 — 안 되면 이유 한 줄, 되면 ''. 같은 kokbar.toml 을 위로 올라가며 찾는 다른 프로젝트의 콕바를
    끄지 않으려고: 프로젝트 이름(toml · 실행 파일) · ping nonce · pid 의 프로세스 이름을 본다 (P02)."""
    want = cfg.project or ''
    for label, got in (('kokbar.toml', k.get('project')), ('실행 파일', (run or {}).get('project'))):
        if got and want and got != want:
            return f'{label} 의 프로젝트 {got!r} 가 이 프로젝트 {want!r} 와 다르다 (다른 프로젝트의 콕바)'
        if got and not want:
            return f'{label} 의 프로젝트 {got!r} 인데 이 프로젝트는 이름이 없다'
    if run and run.get('pid'):
        port = run.get('port')
        d = _get_json(f'http://127.0.0.1:{int(port)}/ping') if port else None
        if d:
            if d.get('tool') != 'kokbar' or d.get('role') == 'atelier-hub':
                return f'실행 파일의 포트 {port} 에 콕바가 아닌 것({d.get("tool")})이 있다'
            if run.get('nonce') and d.get('nonce') and d['nonce'] != run['nonce']:
                return f'실행 파일의 nonce 가 지금 포트 {port} 의 것과 다르다 (오래된 실행 파일)'
            if d.get('project') and want and d['project'] != want:
                return f'포트 {port} 의 콕바 프로젝트 {d["project"]!r} 가 다르다'
            # ping 이 맞아도 그 pid 가 이 수신기라는 증거가 따로 있어야 한다 — 실행 파일의 nonce 가 ping 의 nonce 와 같거나,
            # 아니면 pid 의 명령줄이 콕바. 둘 다 아니면 pid 가 다른 프로세스로 재사용된 것일 수 있다 (R02)
            same_nonce = bool(run.get('nonce')) and d.get('nonce') == run.get('nonce')
            if not same_nonce and 'kokbar' not in _proc_cmd(run['pid']):
                return f'실행 파일의 pid {run["pid"]} 가 이 수신기라는 증거가 없다 (nonce 없음 · 명령줄이 콕바가 아님 — pid 재사용일 수 있다)'
        elif 'kokbar' not in _proc_cmd(run['pid']):
            return f'실행 파일의 pid {run["pid"]} 가 콕바가 아니다 (pid 가 다른 프로세스로 재사용됐을 수 있다)'
    return ''


def cmd_down(a, cfg):
    from . import link
    k = config_mod.find_kokbar(cfg)
    data = Path(cfg.data_dir)
    up_p = data / 'up.json'
    up = _read_up(up_p)
    lines, bad = [], 0
    # Atelier — 실행 파일의 pid 만. ping 이 nonce 를 맞추거나(켜진 허브) 답이 없어도 그 pid 가 devhub 이면
    run_p = link.run_path(cfg)
    info = link.read_run(run_p)
    if info:
        d = _get_json(f'http://127.0.0.1:{int(info.get("port") or 0)}/__hub/ping')
        mine = (d and d.get('nonce') == info.get('nonce')) or (not d and 'devhub' in _proc_cmd(info['pid']))
        if not mine:
            lines.append(f'Atelier  실행 파일의 pid {info["pid"]} 가 이 허브가 아니다 — 끄지 않는다 ({run_p})')
            bad += 1
        elif _stop_pid(int(info['pid'])):
            link.remove_run(run_p, info.get('nonce'))
            lines.append(f'Atelier  끔 · pid {info["pid"]}')
        else:
            lines.append(f'Atelier  pid {info["pid"]} 이 안 꺼졌다')
            bad += 1
    else:
        lines.append('Atelier  꺼져 있다')
    up.pop('atelier', None)
    # 콕바 — 실행 파일 · 없으면 kb up 이 띄운 pid (그 pid 가 아직 kokbar 일 때만)
    if k['mode'] == 'off' or not k['dir']:
        lines.append('콕바     연동 없음 · 그대로 둔다')
    else:
        run = _kokbar_run(k)
        pid = (run or {}).get('pid')
        how = '실행 파일'
        why_not = _kokbar_not_mine(k, run, cfg)
        if why_not:      # 다른 프로젝트의 콕바이거나 pid 가 다른 프로세스 — 끄지 않는다 (P02)
            lines.append(f'콕바     {why_not} — 끄지 않는다')
            up.pop('kokbar', None)
            _write_up(up_p, up)
            for ln in lines:
                print(ln)
            return EXIT_ERR if bad else EXIT_OK
        if not pid:
            rec = up.get('kokbar') or {}
            if rec.get('pid') and link.pid_alive(rec['pid']) and 'kokbar' in _proc_cmd(rec['pid']):
                pid, how = rec['pid'], 'kb up 기록'
        if pid:
            if _stop_pid(int(pid)):
                lines.append(f'콕바     끔 · pid {pid} ({how})')
            else:
                lines.append(f'콕바     pid {pid} 이 안 꺼졌다')
                bad += 1
        else:
            lines.append('콕바     꺼져 있다 (또는 kb up 밖에서 켠 수신기 — 실행 파일이 없으면 끄지 않는다)')
        up.pop('kokbar', None)
    _write_up(up_p, up)
    for ln in lines:
        print(ln)
    return EXIT_ERR if bad else EXIT_OK


def cmd_export(a, cfg):
    from .export_md import write
    path = cfg.md_export or (Path(cfg.data_dir) / 'asks.md')
    print(write(open_store(cfg), path, cfg.project))
    return EXIT_OK


def cmd_stats(a, cfg):
    store = open_store(cfg)
    rows = store.stats(a.by)
    name = {'day': '날짜', 'kind': '종류', 'status': '상태'}[a.by]
    print(f'{name:<12} 전체  처리전  끝남  취소')
    for r in rows:
        print(f'{r["key"]:<12} {r["total"]:>4}  {r["open"]:>5}  {r["done"]:>4}  {r["cancelled"]:>4}')
    c = store.ask_counts()
    print(f'합계 {c["total"]} · 처리 전 {c["open"]}')
    return EXIT_OK


def cmd_migrate(a, cfg):
    from . import kinds, migrate
    src = Path(a.src).expanduser()
    if not src.is_dir():
        err(f'폴더가 없다: {src}')
        return EXIT_ERR
    store = open_store(cfg)
    rep = migrate.run(store, cfg, src, dry_run=a.dry_run, board=a.board, kinds=kinds.load(cfg.kinds_path))
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return EXIT_OK
    c = rep['counts']
    print(f'원본: {rep["source"]}')
    print(f'파일: {" · ".join(rep["files"].values()) or "(없음)"} · 보드 {rep["board"]}')
    print(f'문의 {c["asks"]} (끝남 {c["asks_done"]} · 처리 전 {c["asks_open"]}) · 이미 DB 에 {c.get("asks_already", 0)}')
    print(f'세션의 말 {c["replies"]} · 이미 DB 에 {c.get("replies_already", 0)}')
    print(f'카드 상태 {c["states"]} · 취소 {c["cancels"]} · 제안 {c["proposals"]} (고름 {c["proposals_chosen"]}) · 투표 {c["votes"]}')
    if c.get('cards'):
        print(f'카드(data.json) {c["cards"]}')
    if rep['dry_run']:
        print('(--dry-run — 아무것도 쓰지 않았다)')
    elif 'inserted' in rep:
        n = rep['inserted']
        print(f'사본: {rep["copy"]}')
        print('넣음: ' + ' · '.join(f'{k} {v}' for k, v in n.items()))
    return EXIT_OK


def gitignore_report(cfg):
    """doctor 용 — token · data · 콕바 문의 폴더가 git 에 올라가지 않는지 `git check-ignore` 로 본다. [(ok, 메시지)] (P03)."""
    import subprocess
    root = Path(cfg.root).resolve()
    try:
        r = subprocess.run(['git', '-C', str(root), 'rev-parse', '--is-inside-work-tree'], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return [(True, 'git 이 없다 — 저장소 제외 점검을 건너뜀')]
    if r.returncode != 0:
        return [(True, f'{root} 는 git 저장소가 아니다 — 저장소 제외 점검을 건너뜀')]
    probes = [('token', Path(cfg.token_path)), ('data/', Path(cfg.data_dir) / 'hub.db')]
    try:
        k = config_mod.find_kokbar(cfg) or {}
    except Exception:   # noqa: BLE001
        k = {}
    kd = Path(k['dir']).resolve() if k.get('toml') and k.get('dir') else None
    if kd and kd != root and root in kd.parents:
        probes.append((f'콕바 문의 폴더 {kd.name}/', kd / 'asks.md'))
    out = []
    for name, path in probes:
        try:
            c = subprocess.run(['git', '-C', str(root), 'check-ignore', '-q', str(path)], capture_output=True, timeout=10).returncode
        except (OSError, subprocess.SubprocessError):
            c = 2
        out.append((c == 0, f'git 제외 {name}' + ('' if c == 0 else f' — 저장소에 올라갈 수 있다. .gitignore 에 넣는다 (kb init 이 덧붙인다)')))
    return out


def nogo_rules_problem(cfg):
    """nogo 규칙을 허브 없이 읽어 본다 — 문제 설명 한 줄, 없으면 ''. (P01) 파일이 없거나 JSON 이 깨졌거나 맞출 수 없는 정규식이 있으면."""
    import re
    v = cfg.section('atelier').get('nogo')
    if not v:
        return ''
    if isinstance(v, list):
        pats = [str(x) for x in v]
    else:
        p = cfg.resolve(v)
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
            pats = d.get('nogo') if isinstance(d, dict) else d
            if not isinstance(pats, list) or not all(isinstance(x, str) for x in pats):
                return f'파일 모양이 틀리다({p}: 목록 또는 {{"nogo": [문자열…]}} 만) — 프록시가 모든 요청을 403 으로 닫는다'
        except FileNotFoundError:
            return f'파일이 없다({p}) — 프록시가 모든 요청을 403 으로 닫는다'
        except (OSError, ValueError, TypeError, AttributeError) as e:
            return f'파일을 못 읽었다({p}: {type(e).__name__}) — 프록시가 모든 요청을 403 으로 닫는다'
    for r in pats:
        try:
            re.compile(r, re.IGNORECASE)
        except (re.error, RecursionError, OverflowError) as e:
            return f'정규식 {r!r} 을 맞출 수 없다({e}) — 프록시가 모든 요청을 403 으로 닫는다'
    return ''


def cmd_doctor(a, cfg):
    bad = 0

    def line(ok, msg):
        nonlocal bad
        bad += 0 if ok else 1
        print(('  ok  ' if ok else '  !!  ') + msg)

    print(f'설정: {cfg.path or "(없음 — 기본값)"} · 프로젝트 {cfg.project or "-"} · 포트 {cfg.port}')
    for w in cfg.warnings:
        line(False, w)
    tp = Path(cfg.token_path)
    if tp.exists():
        line(not (tp.stat().st_mode & 0o077), f'토큰 {tp} 권한 {oct(tp.stat().st_mode & 0o777)}')
    else:
        line(False, f'토큰 없음 — kb init 또는 kb serve 가 만든다 ({tp})')
    dd = str(Path(cfg.data_dir))
    line(not any(x in dd for x in ('Mobile Documents', 'Dropbox', 'Google Drive', 'OneDrive')),
         f'기록 폴더 {dd} (동기화 폴더에 두면 WAL 이 깨질 수 있다)')
    try:
        store = open_store(cfg)
        extra = ''
        if store.backend == 'sqlite':
            from .db import SCHEMA_VERSION
            ver = store._conn().execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]
            extra = f' · 스키마 {ver}/{SCHEMA_VERSION} · 검색 {"trigram" if store.fts else "LIKE"}'
        c = store.ask_counts()
        line(store.integrity() == 'ok', f'저장소 {store.backend}{extra} · seq {store.last_seq()} · 문의 {c["total"]} (처리 전 {c["open"]})')
    except Exception as e:   # noqa: BLE001
        line(False, f'저장소를 못 열었다: {e}')
    try:
        code, out = Client(cfg).call('GET', '/__hub/ping', timeout=2)
        mine = out.get('hub') == 'devhub' and out.get('project') == cfg.project
        line(mine, f'허브 켜짐 · seq {out.get("seq")} · 저장 {out.get("store")}' if mine
             else f'포트 {cfg.port} 를 다른 것이 쓴다: {out}')
    except Unreachable as e:
        if str(e).startswith('HTTP'):                   # 무언가 답은 하는데 이 허브가 아니다 (토큰 불일치 · 다른 서버)
            line(False, f'포트 {cfg.port} 를 다른 프로그램이 쓴다 ({e}) — 설정 port 를 바꾼다. serve 는 종료 코드 2 로 끝난다')
        else:
            print(f'  --  허브 꺼짐 ({e}) — say · wait 는 DB 직접으로 돈다')
    try:
        from . import kinds
        k = kinds.load(cfg.kinds_path)
        line(k.source != 'builtin', f'종류 규칙 {k.source} · {", ".join(k.kinds)}')
    except Exception as e:   # noqa: BLE001
        line(False, f'종류 규칙을 못 읽었다: {e}')
    root = config_mod.FORGE_ROOT
    for m in cfg.modules:
        p = cfg.resolve(m) if m.endswith('.py') else config_mod.module_path(m)
        line(p.is_file(), f'모듈 {m}: {p}')
    adapter = cfg.section('atelier').get('adapter') or cfg.section('hub').get('adapter')
    if adapter:
        p = cfg.resolve(adapter)
        line(p.is_file(), f'어댑터 {adapter}: {p}')
    src = cfg.section('atelier').get('source') if cfg.section('atelier').get('enabled') else None
    if src:
        line(cfg.resolve(src).is_file(), f'카드 원천 {cfg.resolve(src)}')
    ng = cfg.section('atelier').get('nogo') if cfg.section('atelier').get('enabled') else None
    if ng and isinstance(ng, str):
        ngp = cfg.resolve(ng)
        line(ngp.is_file(), f'nogo 파일 {ngp}' + ('' if ngp.is_file() else ' — 없으면 막는 주소가 없다 (프록시가 그대로 지나간다)'))
    if cfg.section('atelier').get('enabled') and cfg.section('atelier').get('nogo'):
        why = nogo_rules_problem(cfg)
        line(not why, 'nogo 규칙 ' + (why or '읽기 · 정규식 모두 통과'))
    px = cfg.section('atelier').get('proxy') if cfg.section('atelier').get('enabled') else None
    if px:
        from urllib.parse import urlparse
        host = (urlparse(str(px)).hostname or '')
        line(host in ('localhost', '127.0.0.1', '::1'), f'proxy {px}' + ('' if host in ('localhost', '127.0.0.1', '::1') else ' — 이 컴퓨터 주소만 받는다(허브가 켜지지 않는다)'))
    for gi_line in gitignore_report(cfg):
        line(*gi_line)
    dist = root / 'kokbar' / 'hub' / 'dist' / 'kokbar.js'
    if 'kokbar' in cfg.modules:
        srcs = list((root / 'kokbar' / 'hub' / 'src').glob('*.js')) + [root / 'kokbar' / 'kinds.json']
        newest = max((p.stat().st_mtime for p in srcs if p.exists()), default=0)
        line(dist.exists() and dist.stat().st_mtime >= newest,
             f'막대 파일 {dist}' + ('' if dist.exists() and dist.stat().st_mtime >= newest else ' — python3 kokbar/hub/build.py 다시'))
    return EXIT_ERR if bad else EXIT_OK


# ── 인자 ────────────────────────────────────────────────
def build_parser():
    p = argparse.ArgumentParser(prog='kb', description='devhub — 콕바 · Atelier 허브 명령')
    p.add_argument('--config', help='설정 파일 (없으면 DEVTOOLS_CONFIG → 위로 .devtools/config.toml)')
    sub = p.add_subparsers(dest='cmd', required=True, metavar='명령')
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--config', default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    def add(name, help_):
        return sub.add_parser(name, help=help_, parents=[common])

    s = add('init', '지금 폴더에 .devtools/ 만들기')
    s.add_argument('--project')
    s.add_argument('--origin', action='append', help='막대를 띄울 앱 주소 (여러 번)')
    s.add_argument('--port', type=int)
    s.add_argument('--dir', help='프로젝트 폴더 (기본: 지금 폴더)')
    s.add_argument('--force', action='store_true', help='config.toml 을 덮어쓴다')

    s = add('serve', '허브 켜기')
    s.add_argument('--port', type=int)

    s = add('up', 'Atelier + 같은 프로젝트 콕바를 뒤에서 켜기')
    s.add_argument('--timeout', type=float, default=15, help='READY 를 기다릴 초 (기본 15)')

    add('down', 'kb up 으로 켠 것 끄기 (실행 파일의 pid 만)')

    s = add('usage', '토큰 · 계정 기록 보기 (대화 기록을 읽는다, 허브 없이도)')
    s.add_argument('--day', help='YYYY-MM-DD (기본 오늘까지)')
    s.add_argument('--days', type=int, default=0, help='오늘까지 며칠 (기본 7)')
    s.add_argument('--no-collect', action='store_true', help='새로 읽지 않고 쌓인 기록만')
    s.add_argument('--json', action='store_true')
    s = add('trace', '진단 기록 보기 (허브 없이도)')
    s.add_argument('--day', help='YYYY-MM-DD (기본 오늘)')
    s.add_argument('--id', help='문의 · 카드 id 하나만')
    s.add_argument('--errors', action='store_true', help='실패 · 오류만')
    s.add_argument('--page', type=int, default=1)
    s.add_argument('--with', dest='with_kokbar', action='store_true', help='콕바 쪽 기록도 같이')
    s.add_argument('--json', action='store_true')

    as_default = os.environ.get('KB_AS', 'claude')
    s = add('card', '카드 — from-ask <콕바 문의 id>')
    s.add_argument('action', choices=('from-ask',))
    s.add_argument('ask_id')
    s.add_argument('--type', choices=('defect', 'decision'), default='defect')
    s.add_argument('--board')
    s.add_argument('--as', dest='as_', default=as_default)

    s = add('watch', '세션 줄 스트림 (Monitor 용)')
    s.add_argument('--as', dest='as_', default=as_default)
    s.add_argument('--max', type=float, help='분 (기본 설정 session.watch_max_minutes)')
    s.add_argument('--once', action='store_true', help='한 건 받으면 끝')

    s = add('wait', '한 건 받고 끝 (Codex 용)')
    s.add_argument('--as', dest='as_', default=os.environ.get('KB_AS', 'codex'))
    s.add_argument('--timeout', default='25m')
    s.add_argument('--claim', action='store_true', help='받으면서 가져간다 (다른 세션과 겹치지 않게)')

    s = add('claim', '문의 가져가기')
    s.add_argument('id')
    s.add_argument('--as', dest='as_', default=as_default)

    s = add('say', '세션의 말 남기기')
    s.add_argument('text', nargs='*')
    s.add_argument('--ask')
    s.add_argument('--kind', default='진행')
    s.add_argument('--card')
    s.add_argument('--state')
    s.add_argument('--board')
    s.add_argument('--as', dest='as_', default=as_default)

    s = add('done', '문의 끝내기')
    s.add_argument('id')
    s.add_argument('--result', nargs='*')
    s.add_argument('--as', dest='as_', default=as_default)

    s = add('import', '카드 목록 넣기')
    s.add_argument('--board')
    s.add_argument('--file')

    s = add('propose', '제안 올리기')
    s.add_argument('card')
    s.add_argument('--file', required=True)
    s.add_argument('--board')
    s.add_argument('--by', default='세션')

    s = add('vote', '제안에 AI 의견')
    s.add_argument('cards', nargs='+')
    s.add_argument('--claude', help='"A: 이유"')
    s.add_argument('--codex', action='store_true')
    s.add_argument('--board')

    s = add('work', '검증 장부 — 작업 넣기 · 고치기')
    s.add_argument('branch')
    s.add_argument('n', type=int)
    s.add_argument('title', nargs='*')
    s.add_argument('--status', choices=('진행', '완료', '보류', '취소'))
    s.add_argument('--commit')
    s.add_argument('--url', help='미리보기로 열 화면 주소')
    s.add_argument('--note')
    s.add_argument('--board')
    s.add_argument('--as', dest='as_', default=as_default)

    s = add('test', '검증 장부 — 테스트 한 건 기록')
    s.add_argument('branch')
    s.add_argument('n', type=int)
    s.add_argument('--kind', required=True, choices=('code', 'build', 'playwright', 'chrome', 'ego', 'csh', 'codex'))
    s.add_argument('--result', required=True, choices=('pass', 'fail', 'partial', 'skip'))
    s.add_argument('--at', help='테스트한 날 YYYY-MM-DD 또는 "YYYY-MM-DD HH:MM" (기본 지금)')
    s.add_argument('--how', nargs='*', help='어떻게 했나')
    s.add_argument('--evidence', help='로그 · 캡처 경로')
    s.add_argument('--board')
    s.add_argument('--as', dest='as_', default=as_default)

    s = add('test-paste', '검증 장부 — 사람이 직접 한 테스트 결과 글 해석 (stdin · --file)')
    s.add_argument('branch')
    s.add_argument('--file')
    s.add_argument('--save', action='store_true', help='읽은 것을 저장 (없으면 보기만)')
    s.add_argument('--today', help='기준 날 YYYY-MM-DD')
    s.add_argument('--board')
    s.add_argument('--as', dest='as_', default=None, help='기본 설정 [atelier] who (없으면 me)')

    s = add('ledger', '검증 장부 보기')
    s.add_argument('--branch')
    s.add_argument('--json', action='store_true')
    s.add_argument('--board')

    add('export', 'asks.md 다시 만들기')

    s = add('stats', '집계')
    s.add_argument('--by', choices=('day', 'kind', 'status'), default='day')

    add('doctor', '점검')

    s = add('migrate', '옛 파일 → DB')
    s.add_argument('--from', dest='src', required=True)
    s.add_argument('--dry-run', action='store_true')
    s.add_argument('--board')
    s.add_argument('--json', action='store_true')
    return p


COMMANDS = {
    'serve': cmd_serve, 'trace': cmd_trace, 'usage': cmd_usage, 'up': cmd_up, 'down': cmd_down, 'card': cmd_card, 'watch': cmd_watch, 'wait': cmd_wait, 'say': cmd_say, 'claim': cmd_claim, 'done': cmd_done,
    'import': cmd_import, 'propose': cmd_propose, 'vote': cmd_vote,
    'work': cmd_work, 'test': cmd_test, 'test-paste': cmd_test_paste, 'ledger': cmd_ledger, 'export': cmd_export, 'stats': cmd_stats, 'doctor': cmd_doctor, 'migrate': cmd_migrate,
}


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.cmd == 'init':
        return cmd_init(a)
    try:
        cfg = config_mod.load(explicit=getattr(a, 'config', None))
    except config_mod.ConfigError as e:
        err(f'설정 오류: {e}')
        return EXIT_ERR
    from .store import StoreError
    if a.cmd in ('serve', 'up') and not cfg.path:     # 설정이 없는데 기본값으로 켜면 엉뚱한 폴더에 .devtools/data 가 생긴다 (P05)
        err(f'설정 파일(.devtools/config.toml)을 못 찾았다 ({os.getcwd()} 와 위 폴더) — 먼저 `kb init` 을 하거나 --config 로 알려 준다')
        return EXIT_ERR
    try:
        return COMMANDS[a.cmd](a, cfg)
    except StoreError as e:
        err(f'저장소 오류: {e}')
        return EXIT_ERR
    except KeyboardInterrupt:
        return EXIT_ERR


if __name__ == '__main__':
    sys.exit(main())
