"""제안에 AI 의견을 붙인다 — 각자 고른 안과 이유 한 줄. `kb vote <카드…> [--claude "A: 이유"] [--codex]` 가 부른다.

  --claude "A: 이유"  Claude(지금 세션)가 직접 적는 의견
  --codex             codex exec [-p <설정 [atelier] codex_profile>] -s read-only (stdin 은 /dev/null — 입력을 기다리며 멈추지 않게).
                      프로필을 비우면 -p 없이 codex 기본 설정으로 (2026-12-04 X8 — 전에는 이 맥의 test 프로필 고정).
                      실패하거나 형식 밖이면 「응답 없음」 으로 적는다.
넘기는 것은 제안 글(세션이 쓴 요약)뿐이다 — 덤프 · 로그 원문 · 고객 데이터는 넘기지 않는다. 로컬 모델(ollama)은 쓰지 않는다.
"""
import json
import re
import subprocess


def prompt(p, project=''):
    opts = '\n'.join(f"{o.get('key')}. {o.get('title', '')} — {o.get('body', '')} (좋은 점: {o.get('pros') or '-'} / 위험: {o.get('cons') or '-'})"
                     for o in p.get('options') or [])
    return (f"{project or '이 프로젝트'} 배포 전 결함 처리에서 고를 안이다. 한국어로 판단한다.\n질문: {p.get('q', '')}\n배경: {p.get('note', '')}\n"
            f"안:\n{opts}\n\n가장 나은 안 하나를 고르고 이유를 한 문장(80자 이내)으로. "
            '오직 JSON 한 줄로만 답한다: {"pick":"A","why":"…"}')


def parse(text):
    m = re.search(r'\{[^{}]*"pick"[^{}]*\}', text or '', re.S)
    if not m:
        return None
    try:
        j = json.loads(m.group(0))
    except ValueError:
        return None
    return {'pick': str(j.get('pick', '?')).strip()[:2], 'why': str(j.get('why', '')).strip()[:160]}


def claude(arg):
    """'A: 이유' → {pick, why}"""
    k, _, why = str(arg).partition(':')
    return {'who': 'Claude', 'pick': k.strip()[:2] or '?', 'why': why.strip()[:160]}


def ask_codex(p, project='', cwd=None, timeout=420, run=subprocess.run, profile=None):
    cmd = ['codex', 'exec'] + (['-p', str(profile)] if profile else []) + ['-s', 'read-only', '--skip-git-repo-check']
    if cwd:
        cmd += ['-C', str(cwd)]
    try:
        r = run(cmd + [prompt(p, project)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        out = r.stdout.split('\ncodex\n')[-1] if '\ncodex\n' in r.stdout else r.stdout
        v = parse(out)
        if v:
            return dict(v, who='Codex')
        last = (out.strip().splitlines() or [''])[-1][:80]
        return {'who': 'Codex', 'pick': '?', 'why': '응답 없음(형식 밖) — ' + last}
    except (OSError, subprocess.SubprocessError) as e:
        return {'who': 'Codex', 'pick': '?', 'why': f'응답 없음 — {e.__class__.__name__}'}
