#!/usr/bin/env python3
"""say hook — 콕바 답의 카드 상태를 Atelier(kb serve) 에 넘긴다. 못 넘기면 link-inbox.jsonl 에 한 줄 남긴다.

    kokbar say "고쳤다" --ask <id> --kind 완료 --card <카드> --state 확인대기 \
        --hook "python3 <forge 폴더>/kokbar/server/hooks/atelier_hub.py [--devtools <프로젝트>/.devtools]"

계약 (kokbar say → hook): 표준입력 JSON 한 개 {"text","ask","kind","card","state","label","ts","note_id","asks_dir","notes"}

.devtools 찾기: --devtools → DEVTOOLS_CONFIG(config.toml 경로) → asks_dir 에서 위로 → 지금 폴더에서 위로.
  `.devtools/config.toml` 이 있는 첫 폴더. 없으면 할 일 없음(조용히 0).
보내기: POST http://127.0.0.1:<port>/__at/boards/{board}/cards/{card}/state
  머리 X-Devtools-Token(.devtools/token) · 본문 {state, note_id, by:"kokbar", ask, note:text[:300]} · 시간 제한 3초.
  port = data/run.json 의 port(그 pid 가 살아 있을 때) · run.json 이 없으면 config 의 port. pid 가 죽었으면 보내지 않는다.
  board = [atelier] board → project → "default" (atelier/routes.py 와 같은 순서).
못 보냄(꺼짐 · 시간 초과 · 401/403/404/5xx · 토큰 없음): .devtools/data/link-inbox.jsonl 에 한 줄 (0600, flock)
  {"note_id","ask","card","state","at","board","note","why"} — Atelier 가 켜질 때 note_id 로 한 번만 적용한다(Atelier 몫).
종료 코드: 0 = 됐다 · 할 일 없음 · inbox 에 남김 (say 를 막지 않는다)
           2 = Atelier 가 상태 값이 틀렸다고 했다(400 state) → say 는 asks.md 를 고치지 않는다 (atelier_card.py 와 같은 뜻)
토큰은 출력 · 기록하지 않는다.
"""
import argparse
import json
import os
import sys
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

try:
    import fcntl
except ImportError:
    fcntl = None

TIMEOUT = 3.0
INBOX = 'link-inbox.jsonl'


def find_devtools(explicit, asks_dir):
    if explicit:
        d = Path(explicit).expanduser()
        if d.name != '.devtools' and (d / '.devtools').is_dir():
            d = d / '.devtools'
        return d if (d / 'config.toml').is_file() else None
    env = os.environ.get('DEVTOOLS_CONFIG')
    if env and Path(env).expanduser().is_file():
        return Path(env).expanduser().parent
    for start in (asks_dir, os.getcwd()):
        if not start:
            continue
        here = Path(start).expanduser().resolve()
        for d in (here, *here.parents):
            if (d / '.devtools' / 'config.toml').is_file():
                return d / '.devtools'
    return None


def pid_alive(pid):
    try:
        pid = int(pid)
        if pid <= 0:
            return False
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (TypeError, ValueError, OverflowError, OSError):
        return False


def data_dir(dev, raw):
    p = Path(str(raw.get('data') or 'data')).expanduser()
    return p if p.is_absolute() else dev / p


def target(dev, raw):
    """(port 또는 None, 이유). None 이면 보내지 않는다."""
    run = data_dir(dev, raw) / 'run.json'
    if run.is_file():
        try:
            r = json.loads(run.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            r = None
        if isinstance(r, dict):
            if not pid_alive(r.get('pid')):
                return None, 'down'
            proj = str(raw.get('project') or '')
            if proj and r.get('project') and str(r.get('project')) != proj:
                return None, 'mismatch'
            try:
                return int(r['port']), ''
            except (KeyError, TypeError, ValueError):
                pass
    try:
        return int(raw.get('port')), ''
    except (TypeError, ValueError):
        return None, 'no-port'


def read_token(dev):
    try:
        return (dev / 'token').read_text(encoding='utf-8').strip()
    except OSError:
        return ''


def post(port, board, card, body, token):
    """'' = 됐다 · 'state' = 상태 값 틀림 · 그 밖 = inbox 이유"""
    url = f'http://127.0.0.1:{port}/__at/boards/{quote(board, safe="")}/cards/{quote(card, safe="")}/state'
    req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode('utf-8'), method='POST',
                                 headers={'Content-Type': 'application/json', 'X-Devtools-Token': token})
    deadline = time.monotonic() + TIMEOUT
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            r.read(65536)
            return '' if 200 <= r.status < 300 else f'http-{r.status}'
    except urllib.error.HTTPError as e:
        if e.code == 400:
            try:
                if json.loads(e.read(65536) or b'{}').get('error') == 'state':
                    return 'state'
            except ValueError:
                pass
        return f'http-{e.code}'
    except (TimeoutError, OSError) as e:   # URLError · ConnectionRefused · socket.timeout 는 모두 OSError
        reason = getattr(e, 'reason', e)
        if isinstance(reason, TimeoutError) or 'timed out' in str(reason) or time.monotonic() >= deadline:
            return 'timeout'
        return 'down'


def append_inbox(path, row):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        os.write(fd, (json.dumps(row, ensure_ascii=False) + '\n').encode('utf-8'))
    finally:
        os.close(fd)   # 닫으면 flock 도 풀린다


def main(argv=None):
    p = argparse.ArgumentParser(description='Atelier 카드 상태 hook (토큰 HTTP · 실패면 link-inbox)')
    p.add_argument('--devtools', default='', help='.devtools 폴더(또는 그 프로젝트 폴더) — 없으면 위로 찾는다')
    a = p.parse_args(argv)
    try:
        ev = json.loads(sys.stdin.read() or '{}')
        if not isinstance(ev, dict):
            raise ValueError
    except ValueError:
        sys.stderr.write('atelier_hub: hook 입력이 JSON 이 아니다 — 건너뜀\n')
        return 0
    card, state = str(ev.get('card') or ''), str(ev.get('state') or '')
    if not (card and state):
        return 0
    dev = find_devtools(a.devtools, ev.get('asks_dir') or '')
    if not dev:
        return 0
    try:
        with open(dev / 'config.toml', 'rb') as f:
            raw = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        sys.stderr.write(f'atelier_hub: config.toml 을 못 읽었다 ({type(e).__name__}) — 건너뜀\n')
        return 0
    at = raw.get('atelier') if isinstance(raw.get('atelier'), dict) else {}
    board = str(at.get('board') or raw.get('project') or 'default')
    ask, text = str(ev.get('ask') or ''), str(ev.get('text') or '')
    note_id = str(ev.get('note_id') or '') or f'kh-{time.time_ns():x}-{os.getpid()}'
    body = {'state': state, 'note_id': note_id, 'by': 'kokbar', 'ask': ask, 'note': text[:300]}

    port, why = target(dev, raw)
    token = read_token(dev) if port else ''
    if port and not token:
        why = 'no-token'
    if port and token:
        why = post(port, board, card, body, token)
        if why == '':
            return 0
        if why == 'state':
            sys.stderr.write(f'atelier_hub: Atelier 가 상태 「{state}」 를 받지 않는다\n')
            return 2
    row = {'note_id': note_id, 'ask': ask, 'card': card, 'state': state,
           'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'board': board, 'note': text[:300], 'why': why}
    try:
        append_inbox(data_dir(dev, raw) / INBOX, row)
    except OSError as e:
        sys.stderr.write(f'atelier_hub: link-inbox 에 못 남겼다 ({type(e).__name__}) — 카드 상태는 Atelier 에서 손으로\n')
        return 0
    sys.stderr.write(f'atelier_hub: Atelier 에 못 넘겨({why}) link-inbox 에 남겼다 — 켜지면 적용\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
