"""Retry queue. A report is stored first; every (report, destination) pair is then delivered here.

- pending → ok          once, recorded in events.jsonl
- pending → pending     retryable failure; next try after base * 3^(n-1) seconds (capped), or Retry-After
- pending → failed      permanent failure or max_attempts reached; /inbox can put it back to pending
A pair is never sent by two workers at once (in-flight set). On restart, pending pairs are picked up again.
"""
import concurrent.futures as cf
import sys
import threading
import time
import traceback

from . import dests


class Deliverer:
    def __init__(self, cfg, store, log=None):
        self.cfg, self.store = cfg, store
        self.r = cfg.retry
        self.log = log or (lambda m: sys.stderr.write(m + '\n'))
        self.pool = cf.ThreadPoolExecutor(max_workers=int(self.r['workers']), thread_name_prefix='kokjip-send')
        self.inflight = set()
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.stop_ev = threading.Event()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._loop, name='kokjip-queue', daemon=True)
        self.thread.start()

    def kick(self):
        self.wake.set()

    def stop(self, wait=True):
        self.stop_ev.set()
        self.wake.set()
        if self.thread:
            self.thread.join(5)
        self.pool.shutdown(wait=wait, cancel_futures=True)

    def _loop(self):
        while not self.stop_ev.is_set():
            now = time.time()
            for d in self.store.due(now):
                key = (d['id'], d['dest'])
                with self.lock:
                    if key in self.inflight:
                        continue
                    self.inflight.add(key)
                try:
                    self.pool.submit(self._run, d)
                except RuntimeError:          # pool shut down
                    with self.lock:
                        self.inflight.discard(key)
                    return
            self.wake.wait(0.2)
            self.wake.clear()

    def backoff(self, attempts):
        return min(float(self.r['base_s']) * (3 ** max(attempts - 1, 0)), float(self.r['max_s']))

    def _run(self, d):
        key = (d['id'], d['dest'])
        try:
            if self.stop_ev.is_set():
                return
            with self.store.lock:          # the due() snapshot may be stale: send only if still pending and unchanged
                cur = self.store.deliveries.get(key)
                if not cur or cur['state'] != 'pending' or cur['attempts'] != d['attempts'] or cur['next_at'] > time.time():
                    return
                d = dict(cur)
            self.attempt(d)
        except Exception:                      # noqa: BLE001 — a bug must not kill the worker
            self.log('kokjip: delivery crashed\n' + traceback.format_exc())
        finally:
            with self.lock:
                self.inflight.discard(key)
            self.wake.set()

    def attempt(self, d):
        rid, name = d['id'], d['dest']
        report = self.store.get(rid)
        job = self.store.jobs.get((rid, name))          # client mail / reply line: '<destination>~<kind>~<n>'
        spec = self.cfg.destinations.get(name.split('~', 1)[0] if job is not None else name)
        attempts = d['attempts'] + 1
        if not report or not spec:
            self.store.delivery_event(rid, name, 'failed', attempts=attempts, error='destination removed from config')
            return
        spec = dict(spec)
        if spec['type'] in ('atelier', 'file'):
            spec['_path'] = self.cfg.resolve(spec.get('path', ''))
        ctx = dests.Ctx(report, self.store, self.cfg.base_url(), float(spec.get('timeout_s', self.r['timeout_s'])),
                        progress=d.get('progress'), attempt=attempts, ttl_s=float(self.cfg.server['image_ttl_days']) * 86400,
                        on_progress=lambda kw: self.store.delivery_event(rid, name, 'pending', attempts=d['attempts'],
                                                                          next_at=0.0, progress=kw))
        try:
            result = dests.send_job(spec, ctx, job) if job is not None else dests.send(spec, ctx)
        except dests.DeliveryError as e:
            if e.retry and attempts < int(self.r['max_attempts']) and not self.stop_ev.is_set():
                wait = e.retry_after if e.retry_after is not None else self.backoff(attempts)
                self.store.delivery_event(rid, name, 'pending', attempts=attempts, next_at=time.time() + wait, error=str(e)[:500])
            elif e.retry and self.stop_ev.is_set():
                self.store.delivery_event(rid, name, 'pending', attempts=attempts, next_at=0.0, error=str(e)[:500])
            else:
                self.store.delivery_event(rid, name, 'failed', attempts=attempts, error=str(e)[:500])
            self.log(f'kokjip: {rid} → {name} failed (try {attempts}): {str(e)[:200]}')
            return
        self.store.delivery_event(rid, name, 'ok', attempts=attempts, result=result or {})

    def retry_now(self, rid, name=None):
        n = 0
        for d in self.store.deliveries_of(rid):
            if (name is None or d['dest'] == name) and d['state'] != 'ok':
                self.store.delivery_event(rid, d['dest'], 'pending', attempts=d['attempts'], next_at=0.0, error=d['error'])
                n += 1
        self.kick()
        return n

    def idle(self):
        with self.lock:
            return not self.inflight
