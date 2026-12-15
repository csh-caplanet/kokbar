"""밀어 보내기 — 브라우저용 SSE · long-poll, 세션(Claude Code · Codex)용 평문 줄 스트림 · 한 건 기다리기.

GET /__hub/events           SSE. id = seq. 다시 붙을 때 Last-Event-ID(또는 ?since) 뒤부터 재생. 15초마다 `: ping`.
                            data 는 {seq, type, ts, actor, ref_type, ref_id, board, data} — event: 이름은 쓰지 않는다(onmessage 하나로 받게).
GET /__hub/events/poll      ?since=N&wait=0..25 → {seq, events}. since 가 없으면 지금 seq 만 돌려준다.
GET /__hub/session/stream   ?as=claude&max=초 — 평문. 처리 전 문의를 먼저 `ASK {json}` 로, 그 뒤 새 문의를 한 줄씩.
                            취소는 `CANCEL {"id":…}`. ping 없음. max 가 되면 `END max` 를 쓰고 닫는다. (token)
GET /__hub/session/wait     ?as=codex&timeout=초&claim=1 — 한 건 받으면 {ok, ask} 로 끝. 시간이 다 되면 {ok, ask:null, timeout:true}. (token)
"""
import json
import time

from .store import Conflict, to_local

SESSION_TYPES = ['ask.created', 'ask.cancelled']


def ask_line(a):
    """세션이 읽는 한 건 — 옛 수신기의 ASK {json} 과 같은 칸 + at · card · source(어디서 온 글인지)."""
    return {'id': a['id'], 'kind': a['kind'], 'text': a['text'], 'url': a.get('url', ''),
            'images': [im['path'] for im in a.get('images') or []], 'at': to_local(a['created_at']),
            'card': a.get('card_id') or '', 'status': a['status'], 'source': a.get('source') or ''}


def _int(v, default, lo=None, hi=None):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n


def register(app):
    app.route('GET', '/__hub/events', lambda req: events(req, app), auth='origin_or_token')
    app.route('GET', '/__hub/events/poll', lambda req: poll(req, app), auth='origin_or_token')
    app.route('GET', '/__hub/session/stream', lambda req: session_stream(req, app), auth='token')
    app.route('GET', '/__hub/session/wait', lambda req: session_wait(req, app), auth='token')


def _types(req):
    t = req.query.get('topics') or ''
    return [x.strip() for x in t.split(',') if x.strip()] or None


def events(req, app):
    since = _int(req.headers.get('Last-Event-ID'), None)
    if since is None:
        since = _int(req.query.get('since'), app.bus.seq, lo=0)
    if since > app.bus.seq:   # 기록이 새로 시작됐다(데이터를 비움) — 처음부터
        since = 0
    ping_s = float(app.cfg.section('push').get('ping_s') or 15)
    types = _types(req)
    _slot_take(app)                                # 열린 SSE 가 한도(기본 64)를 넘으면 503 — 스레드 · 소켓이 끝없이 쌓이지 않게 (P08)
    try:
        write = req.stream('text/event-stream; charset=utf-8')
    except BaseException:
        _slot_free(app)
        raise
    try:
        write(f'retry: 3000\n: seq {app.bus.seq}\n\n')
        while not app.stopping:
            evs, cur, gone = _wait_watching(app, req, since, ping_s, types)
            if gone:
                break                              # 상대가 연결을 닫았다 — 다음 핑까지 기다리지 않고 바로 자리를 돌려준다 (낮음 · 게이트 2차)
            if evs:
                write(''.join(f'id: {e["seq"]}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n' for e in evs))
            elif cur > since:
                write(f'id: {cur}\n: skip\n\n')   # 거른 이벤트만 있었다 — 커서만 옮긴다
            else:
                write(': ping\n\n')
            since = cur
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        _slot_free(app)
    return None


WATCH_S = 1.0       # 기다리는 동안 이 간격마다 상대가 연결을 닫았는지 본다 (핑 15초에 쓰기 두 번이 실패해야 알던 것 → 1초 안)


def _peer_closed(req):
    """소켓이 읽을 수 있는데 읽히는 게 없으면(EOF) 상대가 닫은 것. 읽을 게 있거나 알 수 없으면 False"""
    try:
        import select
        import socket
        sock = req.h.connection
        r, _, _ = select.select([sock], [], [], 0)
        if not r:
            return False
        return sock.recv(1, socket.MSG_PEEK) == b''
    except ConnectionError:
        return True                                # RST — 이미 끊겼다
    except (OSError, ValueError, AttributeError):
        return False


def _wait_watching(app, req, since, total, types):
    """app.bus.wait(since, total) 를 WATCH_S 조각으로 나눠 기다리며 연결이 닫혔는지 본다 → (이벤트, 커서, 닫혔나)"""
    end = time.monotonic() + total
    while True:
        left = end - time.monotonic()
        evs, cur = app.bus.wait(since, max(0.0, min(WATCH_S, left)), types=types)
        if evs or cur > since:
            return evs, cur, False
        if _peer_closed(req):
            return evs, cur, True
        if left <= WATCH_S:
            return evs, cur, False


MAX_STREAMS = 64


def _max_streams(app):
    try:
        return max(1, int(app.cfg.section('push').get('max_streams') or MAX_STREAMS))
    except (TypeError, ValueError):
        return MAX_STREAMS


def _slot_take(app):
    from .http import HttpError
    lock = app.__dict__.setdefault('_sse_lock', __import__('threading').Lock())
    with lock:
        n = app.__dict__.get('sse_open', 0)
        if n >= _max_streams(app):
            raise HttpError(503, 'sse-cap', {'message': f'열린 실시간 연결이 한도({_max_streams(app)})에 찼다 — 안 쓰는 탭을 닫고 다시', 'open': n})
        app.sse_open = n + 1


def _slot_free(app):
    with app.__dict__['_sse_lock']:
        app.sse_open = max(0, app.__dict__.get('sse_open', 1) - 1)


def poll(req, app):
    from .http import json_response
    if 'since' not in req.query:
        return json_response({'ok': True, 'seq': app.bus.seq, 'events': []})
    since = _int(req.query.get('since'), 0, lo=0)
    if since > app.bus.seq:
        since = 0
    wait = _int(req.query.get('wait'), 0, lo=0, hi=25)
    types = _types(req)
    if wait <= 0:
        evs, cur = app.bus.wait(since, 0, types=types)
        return json_response({'ok': True, 'seq': cur, 'events': evs})
    _slot_take(app)                    # 기다리는 long-poll 도 SSE 와 같은 한도(같은 세기)를 쓴다 — 스레드가 쌓이지 않게 (L3)
    try:
        evs, cur = app.bus.wait(since, wait, types=types)
    finally:
        _slot_free(app)
    return json_response({'ok': True, 'seq': cur, 'events': evs})


def _consumer(req, app):
    name = (req.query.get('as') or '').strip()
    if not name:
        from .http import HttpError
        raise HttpError(400, 'as')
    return name[:40]


def session_lines(store, name, wait, max_s, once=False, stopping=lambda: False):
    """세션 줄 스트림 본체 — HTTP(버스로 기다림)와 kb watch 의 DB 직접 모드(파일을 훑으며 기다림)가 같이 쓴다.
    처리 전(open, 또는 내가 가져간 claimed) 문의를 먼저 한 줄씩, 그 뒤 새 문의 · 취소를 기다린다. 끝은 `END max|once`."""
    end = time.monotonic() + max_s
    cursor = store.last_seq()      # 먼저 커서를 잡고 → 처리 전 목록 (그 사이에 온 것은 아래에서 다시 본다)
    sent = set()
    for a in store.pending_asks(name):
        yield 'ASK ' + json.dumps(ask_line(a), ensure_ascii=False)
        sent.add(a['id'])
        if once:
            yield 'END once'
            return
    while not stopping():
        left = end - time.monotonic()
        if left <= 0:
            break
        evs, cursor = wait(cursor, min(left, 30), SESSION_TYPES)
        for e in evs:
            if e['type'] == 'ask.created' and e['ref_id'] not in sent:
                a = store.get_ask(e['ref_id'])
                if not a or (a['status'] == 'claimed' and a['claimed_by'] != name) or a['status'] in ('done', 'cancelled'):
                    continue
                yield 'ASK ' + json.dumps(ask_line(a), ensure_ascii=False)
                sent.add(a['id'])
                if once:
                    store.consumer_seen(name, cursor)
                    yield 'END once'
                    return
            elif e['type'] == 'ask.cancelled':
                yield 'CANCEL ' + json.dumps({'id': e['ref_id']})
        if evs:
            store.consumer_seen(name, cursor)
    yield 'END max'


def session_stream(req, app):
    name = _consumer(req, app)
    max_s = _int(req.query.get('max'), int(app.cfg.section('session').get('watch_max_minutes') or 28) * 60, lo=1, hi=24 * 3600)
    once = req.query.get('once') in ('1', 'true')
    write = req.stream('text/plain; charset=utf-8')
    try:
        for line in session_lines(app.store, name, lambda c, t, types: app.bus.wait(c, t, types=types), max_s, once,
                                  stopping=lambda: app.stopping):
            write(line + '\n')
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    return None


def session_wait(req, app):
    from .http import json_response
    name = _consumer(req, app)
    timeout = _int(req.query.get('timeout'), 25 * 60, lo=0, hi=6 * 3600)
    claim = req.query.get('claim') in ('1', 'true')
    cursor = app.bus.seq   # 커서를 먼저 잡고 → 확인 (그 사이에 온 문의는 wait 가 바로 돌려준다)
    a = next_for(app.store, name, claim)
    if not a:
        end = time.monotonic() + timeout
        while not a and not app.stopping:
            left = end - time.monotonic()
            if left <= 0:
                break
            evs, cursor = app.bus.wait(cursor, min(left, 30), types=['ask.created', 'ask.cancelled', 'ask.claimed'])
            if evs:
                a = next_for(app.store, name, claim)
    if a:
        app.store.consumer_seen(name, app.bus.seq)
        return json_response({'ok': True, 'ask': ask_line(a)})
    return json_response({'ok': True, 'ask': None, 'timeout': True})


def next_for(store, name, claim):
    """이 세션이 받을 다음 한 건 (처리 전 · 남이 안 가져간 것). claim 이면 가져간다 — 경합에 지면 다음 것."""
    for a in store.pending_asks(name):
        if not claim:
            return a
        try:
            got, _ = store.claim(a['id'], name)
            return got
        except Conflict:
            continue
    return None
