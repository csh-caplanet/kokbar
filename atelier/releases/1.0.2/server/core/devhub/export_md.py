"""asks.md 만들기 — DB 에서 만들어 내는 사람용 파일. 정본은 DB 다.

옛 asks.md 와 같은 양식이라 옛 도구(asks_history.py · parse_asks)도 그대로 읽는다:
    - [ ] 2026-09-30 09:38 · <id>
        [로컬 화면 문의]
        …
        결과: <세션이 남긴 한 줄>
처리 전 = `[ ]`, 끝남 · 취소 = `[x]`. 손으로 고친 것은 다음에 덮인다 — 처리 표시는 `kb done` 으로 한다.
"""
import os
import threading
from pathlib import Path

from .store import to_local

HEADER = ('<!-- 만들어지는 파일 — kb done 으로 고친다. 손으로 고치면 다음 문의 때 덮인다. 정본은 .devtools/data 의 DB -->\n'
          '# 콕바 문의 기록{title}\n\n'
          '> 만들어지는 파일 — kb done 으로 고친다. 처리 전 {open} · 전체 {total}\n')


def render(store, project=''):
    rows = store.list_asks()          # 최신부터
    rows.reverse()                    # 파일은 오래된 것부터 (옛 asks.md 와 같다)
    open_n = sum(1 for a in rows if a['status'] in ('open', 'claimed'))
    out = [HEADER.format(title=f' ({project})' if project else '', open=open_n, total=len(rows))]
    for a in rows:
        mark = 'x' if a['status'] in ('done', 'cancelled') else ' '
        out.append(f'\n- [{mark}] {to_local(a["created_at"])} · {a["id"]}\n')
        body = a['text'].splitlines()
        if a['status'] == 'cancelled' and not a.get('result'):
            body.append('결과: (취소)')
        elif a.get('result'):
            body.append('결과: ' + ' '.join(a['result'].split('\n')))
        out.append(''.join('    ' + ln + '\n' for ln in body))
    return ''.join(out)


def write(store, path, project=''):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = render(store, project)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(path)
    return path


class MdExporter:
    """문의가 바뀌면 1초 뒤에 한 번 다시 쓴다(디바운스) — 몰려 와도 한 번."""

    def __init__(self, store, path, delay=1.0, project=''):
        self.store = store
        self.path = Path(path)
        self.delay = delay
        self.project = project
        self.writes = 0
        self._timer = None
        self.closed = False
        self._lock = threading.Lock()

    def on_change(self, old, new):
        self.poke()

    def poke(self):
        with self._lock:
            if self._timer is None and not self.closed:
                self._timer = threading.Timer(self.delay, self._fire)
                self._timer.daemon = True
                self._timer.start()

    def _fire(self):
        with self._lock:
            self._timer = None
        self.flush()

    def close(self):
        """남은 예약을 거두고 마지막으로 한 번 쓴다 (서버를 끌 때)."""
        with self._lock:
            t, self._timer = self._timer, None
            self.closed = True
        if t:
            t.cancel()
        self.flush()

    def flush(self):
        try:
            write(self.store, self.path, self.project)
            self.writes += 1
        except Exception as e:   # noqa: BLE001 — md 는 보조다. 문의 받기는 멈추지 않는다
            import sys
            sys.stderr.write(f'asks.md 를 쓰지 못했다: {e!r}\n')
