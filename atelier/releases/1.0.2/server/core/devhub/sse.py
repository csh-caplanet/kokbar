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
    write = req.stream('text/event-stream; charset=utf-8')
    try:
        write(f'retry: 3000\n: seq {app.bus.seq}\n\n')
        while not app.stopping:
            evs, cur = app.bus.wait(since, ping_s, types=types)
            if evs:
                write(''.join(f'id: {e["seq"]}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n' for e in evs))
            elif cur > since:
                write(f'id: {cur}\n: skip\n\n')   # 거른 이벤트만 있었다 — 커서만 옮긴다
            else:
                write(': ping\n\n')
            since = cur
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    return None


def poll(req, app):
    from .http import json_response
    if 'since' not in req.query:
        return json_response({'ok': True, 'seq': app.bus.seq, 'events': []})
    since = _int(req.query.get('since'), 0, lo=0)
    if since > app.bus.seq:
        since = 0
    wait = _int(req.query.get('wait'), 0, lo=0, hi=25)
    evs, cur = app.bus.wait(since, wait, types=_types(req))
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
    a = next_for(app.store, name, claim)
    if not a:
        end = time.monotonic() + timeout
        cursor = app.bus.seq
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
