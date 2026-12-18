#!/usr/bin/env python3
"""Claude Code UserPromptSubmit 훅 — 아직 안 가져간 콕바 문의를 세션에 알린다.

    python3 <forge 폴더>/kokbar/server/hooks/claude_prompt_asks.py --dir <기록 폴더>   (또는 env KOKBAR_DIR)

- 표준입력 = 훅 JSON (읽기만, 쓰지 않는다)
- <폴더>/asks.md 의 처리 전 문의 중 reads.json 에 없는 것(안 가져간 것)을 최신부터 5건까지
  {"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"…"}} 로 낸다
- 알린 id 는 <폴더>/.hook-told.json 에 세션별로 적는다 {세션 id: {문의 id: 그 뒤 지난 프롬프트 수}}.
  같은 세션에는 바로 다시 알리지 않지만, 아직 안 가져갔으면 RETELL 프롬프트 뒤 다시 알린다. 새 세션에는 다시 알린다 (1.0.30)
- 알림을 다 쓴 뒤에 「알렸음」 을 적는다 — 쓰다 실패하면 다음에 다시 알린다
- 알릴 것이 없으면 아무것도 내지 않는다. 무슨 일이 있어도 종료 코드 0 (사용자 입력을 막지 않는다)
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

MAX = 5
RETELL = 3   # 같은 세션에서 안 가져간 문의를 다시 알리기까지 프롬프트 수
TOLD = '.hook-told.json'


def short(text, n=60):
    line = next((l.strip() for l in str(text or '').splitlines() if l.strip()), '')
    return line if len(line) <= n else line[:n - 1] + '…'


def folder_arg(argv):
    for i, a in enumerate(argv):
        if a == '--dir' and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith('--dir='):
            return a[6:]
    return os.environ.get('KOKBAR_DIR', '')


def run(argv):
    try:
        hook_in = json.loads(sys.stdin.read() or '{}')
    except Exception:   # noqa: BLE001
        hook_in = {}
    sid = str((hook_in or {}).get('session_id') or '-') if isinstance(hook_in, dict) else '-'
    folder = os.path.abspath(os.path.expanduser(folder_arg(argv) or ''))
    if not folder_arg(argv) or not os.path.isfile(os.path.join(folder, 'asks.md')):
        return
    from kokbar_server import records
    reads = records.read_marks(folder)
    with records.locked(os.path.join(folder, TOLD), 'a+') as f:
        f.seek(0)
        try:
            told = json.loads(f.read() or '{}')
        except ValueError:
            told = {}
        if isinstance(told, list):   # 1.0.29 꼴 — 세션 구분 없는 목록
            told = {'-': {str(x): 0 for x in told}}
        if not isinstance(told, dict):
            told = {}
        mine = {str(a): int(b) if isinstance(b, int) else 0 for a, b in (told.get(sid) or {}).items()} if isinstance(told.get(sid), dict) else {}
        pending = [x for x in records.read_asks(folder) if not x['done'] and x['id'] not in reads]
        live = {x['id'] for x in pending}
        mine = {a: n + 1 for a, n in mine.items() if a in live}   # 가져갔거나 끝난 것은 잊는다
        # 한 번도 안 알린 것 먼저, 그다음 다시 알릴 때가 된 것 — 다시 알림이 새 문의를 밀어내지 않게 (codex 1.0.30)
        new = ([x for x in pending if x['id'] not in mine] + [x for x in pending if x['id'] in mine and mine[x['id']] >= RETELL])[:MAX]
        if new:
            again = [x for x in new if x['id'] in mine]
            lines = [f'콕바 새 문의 {len(new)}건 (아직 안 가져감):']
            lines += [f'- {x["id"]} · {x["screen"] or "-"} · {short(x["request"])}{" (다시 알림)" if x in again else ""}' for x in new]
            lines.append('kokbar_get 으로 가져가고 kokbar_reply 로 답한다.')
            sys.stdout.write(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                                                'additionalContext': '\n'.join(lines)}}, ensure_ascii=False))
            sys.stdout.flush()
            for x in new:
                mine[x['id']] = 0
        told.pop(sid, None)   # 방금 쓴 세션을 맨 뒤로 — 50개 자를 때 오래 안 쓴 세션부터 버린다 (claude 1.0.31)
        told[sid] = mine
        if len(told) > 50:   # 오래된 세션은 버린다
            told = dict(list(told.items())[-50:])
        f.seek(0)
        f.truncate()
        f.write(json.dumps(told, ensure_ascii=False))

if __name__ == '__main__':
    try:
        run(sys.argv[1:])
    except Exception:   # noqa: BLE001 — 사용자 입력을 막지 않는다
        pass
    sys.exit(0)
