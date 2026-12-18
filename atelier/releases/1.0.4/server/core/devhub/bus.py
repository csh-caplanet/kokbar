"""이벤트 통로 — 저장소의 seq 를 따라가며 기다리는 쪽(SSE · long-poll · 세션 스트림)을 깨운다.

이벤트 자체는 저장소 원장(events)에 있다. 버스는 「마지막 seq」 하나와 Condition 만 들고 있다.
- 같은 프로세스에서 쓴 뒤에는 notify() 를 부른다 (바로 깨움).
- 다른 프로세스(kb say 가 DB 로 직접 쓴 경우)가 쓴 것은 감시 스레드가 poll_s 마다 last_seq() 를 봐서 잡는다.
"""
import threading
import time


class Bus:
    def __init__(self, store, poll_s=0.5):
        self.store = store
        self.poll_s = poll_s
        self.cond = threading.Condition()
        self.seq = store.last_seq()
        self.closed = False
        self.listeners = []     # fn(old_seq, new_seq) — md 내보내기 · stdout ASK 줄 등
        self._thread = None

    def notify(self):
        try:
            new = self.store.last_seq()
        except Exception:   # noqa: BLE001 — 감시는 다음 차례에 다시 본다
            return
        with self.cond:
            if new == self.seq:
                return
            old, self.seq = self.seq, new
            self.cond.notify_all()
        for fn in list(self.listeners):
            try:
                fn(old, new)
            except Exception as e:   # noqa: BLE001
                import sys
                sys.stderr.write(f'버스 구독자 오류: {e!r}\n')

    def start(self):
        def loop():
            while not self.closed:
                time.sleep(self.poll_s)
                self.notify()
        self._thread = threading.Thread(target=loop, name='bus-watch', daemon=True)
        self._thread.start()

    def close(self):
        self.closed = True
        with self.cond:
            self.cond.notify_all()

    def wait(self, since, timeout, types=None, limit=500):
        """since 뒤의 이벤트를 기다린다 → (이벤트 목록, 새 커서). 시간이 다 되면 ([], 커서).
        types 를 주면 맞는 것만 돌려주되 커서는 본 곳까지 옮긴다."""
        since = int(since)
        end = time.monotonic() + max(0.0, float(timeout))
        while True:
            with self.cond:
                while self.seq <= since and not self.closed:
                    left = end - time.monotonic()
                    if left <= 0:
                        break
                    self.cond.wait(min(left, 1.0))
            if self.seq <= since:
                return [], since
            evs = self.store.events_since(since, limit)
            if not evs:
                return [], since
            since = evs[-1]['seq']
            if types:
                from .db import _type_match
                evs = [e for e in evs if _type_match(e['type'], types)]
            if evs or self.closed or time.monotonic() >= end:
                return evs, since


def poll_waiter(store, interval=1.0):
    """서버 없이 저장소를 훑으며 기다린다 (kb watch · wait 의 DB 직접 모드). Bus.wait 와 같은 모양."""
    from .db import _type_match

    def wait(since, timeout, types=None):
        end = time.monotonic() + max(0.0, float(timeout))
        while True:
            evs = store.events_since(since)
            if evs:
                since = evs[-1]['seq']
                if types:
                    evs = [e for e in evs if _type_match(e['type'], types)]
                if evs:
                    return evs, since
                continue
            left = end - time.monotonic()
            if left <= 0:
                return [], since
            time.sleep(min(interval, left))
    return wait
