"""say — 세션(또는 사람)이 콕바 채팅에 말을 남기고, 완료 · 질문이면 asks.md 의 그 문의에 「결과:」 를 붙인다.

옛 say.py 다섯 벌(어드민 · Atelier · atlas-kit · 키트 live)을 하나로 합친 것:

    kokbar say "무엇을 했나" [--ask <문의 id>] [--kind 진행|완료|질문|안 함] [--dir 기록폴더]
               [--asks-dir 문의폴더] [--notes 답파일|답폴더] [--label 문의|요청|지시]
               [--card <카드 id>] [--state <상태>] [--hook "<명령>"] [--need]

- --need = 내 결정을 기다린다는 표시(notes 의 "need": true). 막대 · 기록에 「확인 필요」 로 따로 뜬다. 「질문」 도 확인 필요로 본다 (2026-10-28).
- 진행 = 채팅에만. 완료 + --ask = asks.md 의 그 문의를 `[x]` + 「결과:」 한 줄. 질문 + --ask = 「결과:」 만(답을 기다림).
- 안 함 (1.0.39) = 「이건 안 한다 — 이유」 로 닫는다. 완료처럼 `[x]` + 「결과: 안 함: 이유」. 막대에는 회색 「안 함」.
- --img [전=|후=]파일 (1.0.39, 여러 번 · 4장 · 한 장 5MB · PNG/JPEG) = 답에 사진. 기록 폴더 asks/ 에 복사, notes 의 images 에 이름 · 꼬리표. 막대 기록 판 답 상자에 썸네일.
- 문의 폴더와 답 자리는 따로 줄 수 있다 (Atelier: 문의 workbench/asks/asks.md · 답 workbench/notes.jsonl).
- --label = 그 문의의 사람이 붙인 이름 (답 자리 옆 labels.json — 옛 키트 live/say.py).
- --hook = 프로젝트 특유 동작(Atelier 카드 상태 등). 셸로 띄우고 표준입력에 JSON 한 개:
  {"text","ask","kind","card","state","label","ts","note_id","asks_dir","notes"}. 0 이 아니면 거기서 멈추고 그 코드로 끝난다.
  순서는 옛 Atelier say.py 와 같다: 답 한 줄 → hook(카드 상태) → asks.md.
- 문의 폴더에 asks_history.py 가 있으면(관리자 앱 기록) asks.html 을 다시 만든다.
"""
import json
import os
import subprocess
import sys

from . import records, trace
from .records import SAY_KINDS


class SayError(Exception):
    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


def notes_path(notes, asks_dir):
    if not notes:
        return os.path.join(asks_dir, 'notes.jsonl')
    notes = os.path.expanduser(notes)
    if notes.endswith('.jsonl'):
        return notes
    return os.path.join(notes, 'notes.jsonl')


def say(text, ask='', kind='진행', asks_dir='.', notes='', card='', state='', label='', hook='', by='', need=False, images=(), trace_on=True):
    """한 번 말한다. {'row', 'marked', 'hook'} 를 돌려준다. 잘못이면 SayError."""
    text = (text or '').strip()
    kind = kind or '진행'
    if kind not in SAY_KINDS:
        raise SayError('--kind 는 진행 · 완료 · 질문 · 안 함')
    if not text and not state and not label:
        raise SayError('사용법: kokbar say "말" [--ask id] [--kind 진행|완료|질문] [--card id --state 상태] [--label 이름]')
    if images and not text:
        raise SayError('사진(--img)은 답 글과 같이 — 무엇을 보여 주는지 한 줄을 적는다')
    asks_dir = os.path.expanduser(asks_dir or '.')
    npath = notes_path(notes, asks_dir)
    out = {'row': None, 'marked': None, 'hook': None}
    if text:
        row = records.note_row(text, kind, ask, card, by, need)
        if images:   # 세션 답 사진 (1.0.39) — 하나라도 잘못이면 답도 남기지 않는다
            try:
                row['images'] = records.answer_images(images, asks_dir, row['id'])
            except ValueError as e:
                raise SayError(f'--img: {e}')
        records.append_note(npath, row)
        out['row'] = row
    if ask and label:
        lf = os.path.join(os.path.dirname(os.path.abspath(npath)), 'labels.json')
        with records.locked(lf, 'a+') as f:
            f.seek(0)
            try:
                labels = json.loads(f.read() or '{}')
            except ValueError:
                labels = {}
            labels[ask] = label
            f.seek(0)
            f.truncate()
            json.dump(labels, f, ensure_ascii=False, indent=0)
    if hook:
        payload = {'text': text, 'ask': ask, 'kind': kind, 'card': card, 'state': state, 'label': label,
                   'ts': out['row']['ts'] if out['row'] else '', 'note_id': out['row']['id'] if out['row'] else '',
                   'asks_dir': os.path.abspath(asks_dir), 'notes': os.path.abspath(npath)}
        r = subprocess.run(hook, shell=True, input=json.dumps(payload, ensure_ascii=False).encode(), timeout=60)
        out['hook'] = r.returncode
        if r.returncode:
            raise SayError(f'hook 이 {r.returncode} 로 끝났다 — asks.md 는 고치지 않았다', r.returncode)
    if ask and kind in ('완료', '질문', '안 함') and text:   # 안 함 (1.0.39) — 완료처럼 닫고 결과 줄 앞에 「안 함:」
        out['marked'] = records.set_result(os.path.join(asks_dir, 'asks.md'), ask, ('안 함: ' + text) if kind == '안 함' else text, done=(kind != '질문'))
    page = os.path.join(asks_dir, 'asks_history.py')
    if os.path.isfile(page):
        try:
            subprocess.run([sys.executable, page, '--dir', os.path.abspath(asks_dir)], cwd=os.path.abspath(asks_dir),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        except Exception:   # noqa: BLE001
            pass
    if trace_on and ask:   # 진단 기록 (1.0.46) — 수신기 없이도 파일에 직접. 수신기가 부를 땐 trace_on=False (수신기가 자기 줄을 남긴다)
        if text:
            trace.emit_file(asks_dir, 'note.say', 'say', id=trace.ident(ask), ok=True, why=trace.SAY_WORD.get(kind, 'progress'))
        if out['marked'] and kind in ('완료', '안 함'):
            trace.emit_file(asks_dir, 'ask.done', 'say', id=trace.ident(ask), ok=True)
    return out
