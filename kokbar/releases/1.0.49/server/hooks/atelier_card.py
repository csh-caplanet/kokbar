#!/usr/bin/env python3
"""say hook 견본 — Atelier 카드 상태 (옛 workbench/say.py 의 --card/--state 부분을 그대로 옮긴 것).

    kokbar say "고쳤다" --ask <id> --kind 완료 --card <카드> --state 확인대기 \
        --asks-dir <workbench>/asks --notes <workbench>/notes.jsonl \
        --hook "python3 <콕바 폴더>/server/hooks/atelier_card.py --dir <workbench>"

계약 (kokbar say → hook):
  표준입력  JSON 한 개 {"text","ask","kind","card","state","label","ts","note_id","asks_dir","notes"}
  하는 일   card 와 state 가 둘 다 있으면 <dir>/state.json 의 그 카드를 {state, by:'세션', at, note:text[:300]} 로 바꾼다.
            <dir>/state.lock 에 배타 flock 을 걸고, 임시 파일에 쓴 뒤 바꿔치기 한다 (옛 say.py 와 같은 잠금 · 같은 파일).
  종료 코드 0 = 됐다(또는 할 일 없음) · 2 = 상태 값이 틀렸다 → say 는 asks.md 를 고치지 않고 2 로 끝난다.
  --states 로 허용 상태를 바꿀 수 있다 (atlas-kit: 새로,처리중,확인대기,끝,보류).

workbench/say.py 를 얇은 껍데기로 바꿀 때 (그 프로젝트 쪽 — 이 파일은 고치지 않는다. 인자는 옛 say.py 와 같다):
    import os, sys
    W = os.path.dirname(os.path.abspath(__file__))
    K = os.path.expanduser(os.environ.get('KOKBAR_HOME', '<콕바 폴더>'))   # git clone 한 자리의 kokbar/
    os.execvp('sh', ['sh', K + '/bin/kokbar', 'say', *sys.argv[1:], '--asks-dir', W + '/asks', '--notes', W + '/notes.jsonl',
                     '--hook', f'python3 {K}/server/hooks/atelier_card.py --dir {W}'])
"""
import argparse
import json
import os
import sys
import time

try:
    import fcntl
except ImportError:
    fcntl = None

STATES = ('새로', '처리중', '확인대기', '피드백', '완료', '보류')


def main(argv=None):
    p = argparse.ArgumentParser(description='Atelier 카드 상태 hook')
    p.add_argument('--dir', required=True, help='state.json · state.lock 이 있는 작업대 폴더')
    p.add_argument('--states', default=','.join(STATES), help='허용 상태 (콤마)')
    a = p.parse_args(argv)
    states = tuple(s.strip() for s in a.states.split(',') if s.strip())
    try:
        ev = json.loads(sys.stdin.read() or '{}')
    except ValueError:
        sys.stderr.write('hook 입력이 JSON 이 아니다\n')
        return 1
    card, state, text = ev.get('card') or '', ev.get('state') or '', ev.get('text') or ''
    if not (card and state):
        return 0
    if state not in states:
        sys.stderr.write('state 는 ' + ' · '.join(states) + '\n')
        return 2
    w = os.path.expanduser(a.dir)
    now = ev.get('ts') or time.strftime('%Y-%m-%d %H:%M:%S')
    lk = open(os.path.join(w, 'state.lock'), 'w')
    try:
        if fcntl:
            fcntl.flock(lk, fcntl.LOCK_EX)
        p = os.path.join(w, 'state.json')
        s = {}
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                s = json.load(f)
        s[card] = {'state': state, 'by': '세션', 'at': now, 'note': text[:300]}
        tmp = os.path.join(w, f'state.json.{os.getpid()}.{time.time_ns()}.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(s, ensure_ascii=False, indent=0))
        os.replace(tmp, p)
    finally:
        lk.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
