"""콕바 라우트 — 코어(devhub)가 설정 hub.modules 에 "kokbar" 가 있으면 불러 register(app, cfg) 를 부른다.

  GET  /kokbar.js                    막대 + 채팅 한 파일 (hub/dist/kokbar.js, ETag)                  public
  POST /__hub/asks                   문의 한 건 (text/plain 으로 JSON — preflight 없이)            origin
                                     {text, url, images:[dataURL…], kind?} → {ok, id, kind, seq}
  GET  /__hub/asks                   ?status=open|done|claimed|cancelled|all &kind &q &card &limit(30, ≤500) &before
                                     → {ok, total, open, kinds, items} (옛 /history 와 같은 모양)     origin · token
  GET  /__hub/asks/{id}                                                                         origin · token
  POST /__hub/asks/{id}/claim        {as} → 409 이면 다른 세션이 가져갔다                          token
  POST /__hub/asks/{id}/done         {as, result}                                               token
  POST /__hub/asks/{id}/cancel       {no?}                                                      origin · token
  GET  /__hub/replies                ?ask &limit → {ok, notes:[{id, ts, kind, ask, card, text}]} (옛 /__notes 모양)
  POST /__hub/replies                {text, ask?, card?, board?, kind:진행|완료|질문, as, state?}      token
                                     완료 + ask → 그 문의를 끝냄(결과 = text), 질문 + ask → 결과만. card + state → 카드 상태.
  옛 주소 (옛 막대 · 옛 채팅이 그대로 붙게): GET /ping · POST /ask · GET /history

종류 판정은 서버가 한다 (kinds.json — 막대의 칩은 미리보기일 뿐). 글 안의 「종류:」 줄 → 본문 kind → 요청 글로 추정.
"""
import base64
import datetime
import hashlib
import json
from pathlib import Path

from devhub import actions, asks_md
from devhub.http import HttpError, Response, json_response
from devhub.store import CARD_STATES, OPEN_STATUSES, to_local

HERE = Path(__file__).resolve().parent
DIST = HERE / 'dist' / 'kokbar.js'


def register(app, cfg):
    k = Kokbar(app, cfg)
    app.route('GET', '/kokbar.js', k.js, auth='public')
    app.route('POST', '/__hub/asks', k.post_ask, auth='origin')
    app.route('GET', '/__hub/asks', k.list_asks, auth='origin_or_token')
    app.route('GET', '/__hub/asks/{id}', k.get_ask, auth='origin_or_token')
    app.route('POST', '/__hub/asks/{id}/claim', k.claim, auth='token')
    app.route('POST', '/__hub/asks/{id}/done', k.done, auth='token')
    app.route('POST', '/__hub/asks/{id}/cancel', k.cancel, auth='origin_or_token')
    app.route('GET', '/__hub/replies', k.replies, auth='origin_or_token')
    app.route('POST', '/__hub/replies', k.post_reply, auth='token')
    # 옛 수신기(serve_ask.py) 주소 — 옛 막대(data-ask-url)가 그대로 붙는다
    app.route('GET', '/ping', k.legacy_ping, auth='public')
    app.route('POST', '/ask', k.legacy_ask, auth='origin')
    app.route('GET', '/history', k.list_asks, auth='origin')
    return k


class Kokbar:
    def __init__(self, app, cfg):
        self.app = app
        self.cfg = cfg
        self.store = app.store
        self.board = str(cfg.section('atelier').get('board') or cfg.project or 'default')   # Atelier 와 같은 규칙 — 안 적으면 project 보드
        self.states = tuple(cfg.section('atelier').get('states') or CARD_STATES)

    # ── 막대 파일 ───────────────────────────────────────
    def js(self, req):
        if not DIST.is_file():
            raise HttpError(404, 'build', {'message': 'kokbar/hub/dist/kokbar.js 가 없다 — python3 kokbar/hub/build.py'})
        etag, body = self.app.cache.file(DIST)
        return req.cached(etag, body, 'text/javascript; charset=utf-8')

    # ── 문의 받기 ───────────────────────────────────────
    def intake(self, body):
        kinds = self.app.kinds
        text = str(body.get('text', '')).strip()
        if not text:
            raise HttpError(400, 'empty')
        images = body.get('images') or []
        if not isinstance(images, list) or not all(isinstance(x, str) and x.startswith('data:image/') for x in images):
            raise HttpError(400, 'images')
        decoded = []
        for data_url in images:
            head, _, data = data_url.partition(',')
            try:
                decoded.append(('png' if 'image/png' in head else 'jpg', base64.b64decode(data, validate=True)))
            except ValueError:
                raise HttpError(400, 'image-data')
        # 종류 — 읽을 때와 같은 해석으로 (받은 글을 그대로 파서에 넣어 본다)
        probe = asks_md.fields_from_text(text, kinds)
        kind = body['kind'] if probe['kind_guess'] and body.get('kind') in kinds.kinds else probe['kind']
        text = asks_md.with_kind_line(text, kind)
        shots = []
        now = datetime.datetime.now()
        for i, (ext, raw) in enumerate(decoded):
            sha = hashlib.sha256(raw).hexdigest()
            d = Path(self.cfg.data_dir) / 'shots' / now.strftime('%Y') / now.strftime('%m')
            d.mkdir(parents=True, exist_ok=True)
            p = d / f'{sha[:32]}.{ext}'
            if not p.exists():
                p.write_bytes(raw)
            shots.append({'n': i + 1, 'path': str(p), 'mime': f'image/{"png" if ext == "png" else "jpeg"}', 'bytes': len(raw), 'sha256': sha})
        if shots:
            text += '\n화면 사진:\n' + '\n'.join('  ' + s['path'] for s in shots)
        f = asks_md.fields_from_text(text, kinds)
        return {
            'text': text, 'kind': kind, 'kind_guess': False, 'request': f['request'], 'url': str(body.get('url', '') or f['url']),
            'screen': f['screen'], 'width': f['width'], 'selected': f['selected'], 'pins': f['pins'],
            'board': self.board, 'card_id': f['card'] or None, 'images': shots, 'source': 'kokbar',
        }

    def post_ask(self, req):
        row, seq = self.store.create_ask(self.intake(req.json()), actor='browser')
        self.app.bus.notify()
        return json_response({'ok': True, 'id': row['id'], 'kind': row['kind'], 'seq': seq})

    # ── 기록 읽기 ───────────────────────────────────────
    def item(self, row):
        f = asks_md.fields_from_text(row['text'], self.app.kinds)
        at = to_local(row['created_at'])
        f.update(id=row['id'], done=row['status'] in ('done', 'cancelled'), status=row['status'], at=at,
                 date=at[:10], time=at[11:16], created_at=row['created_at'], kind=row['kind'], kind_guess=row['kind_guess'],
                 result=row['result'], images=[im['path'] for im in row.get('images') or []],
                 claimed_by=row.get('claimed_by'), card=row.get('card_id') or f['card'])
        return f

    def list_asks(self, req):
        q = req.query
        kinds = self.app.kinds.kinds
        try:
            limit = max(1, min(500, int(q.get('limit') or 30)))
        except ValueError:
            limit = 30
        kind = q.get('kind') if q.get('kind') in kinds else None
        key = ('asks', q.get('status') or '', kind, q.get('q') or '', q.get('card') or '', limit, q.get('before') or '')

        def produce():
            rows = self.store.list_asks(status=q.get('status') or None, kind=kind, q=q.get('q') or None,
                                        card=q.get('card') or None, before=q.get('before') or None)
            counts = self.store.ask_counts(kinds)
            return json.dumps({'ok': True, 'total': len(rows), 'open': sum(1 for r in rows if r['status'] in OPEN_STATUSES),
                               'kinds': counts['kinds'], 'seq': self.app.bus.seq,
                               'items': [self.item(r) for r in rows[:limit]]}, ensure_ascii=False)
        etag, body = self.app.cache.memo(key, self.app.bus.seq, produce)
        return req.cached(etag, body, 'application/json; charset=utf-8')

    def get_ask(self, req):
        a = self.store.get_ask(req.params['id'])
        if not a:
            raise HttpError(404, 'not-found')
        return json_response({'ok': True, 'ask': self.item(a),
                              'replies': [self.note(r) for r in self.store.list_replies(ask=a['id'])]})

    # ── 세션 쪽 (token) ─────────────────────────────────
    def claim(self, req):
        who = str(req.json().get('as') or '').strip()[:40]
        if not who:
            raise HttpError(400, 'as')
        a, seq = self.store.claim(req.params['id'], who)
        self.app.bus.notify()
        return json_response({'ok': True, 'ask': self.item(a), 'seq': seq})

    def done(self, req):
        b = req.json()
        a, seq = self.store.set_result(req.params['id'], str(b.get('as') or '세션')[:40], str(b.get('result') or '').strip(), done=True)
        self.app.bus.notify()
        return json_response({'ok': True, 'ask': self.item(a), 'seq': seq})

    def cancel(self, req):
        b = req.json()
        a, seq = self.store.cancel(req.params['id'], str(b.get('as') or '사람')[:40], f'no={b["no"]}' if b.get('no') is not None else '')
        self.app.bus.notify()
        return json_response({'ok': True, 'ask': self.item(a), 'seq': seq})

    # ── 세션의 말 ───────────────────────────────────────
    @staticmethod
    def note(r):
        return {'id': r['id'], 'ts': to_local(r['ts'], '%Y-%m-%d %H:%M:%S'), 'kind': r['kind'], 'ask': r.get('ask_id') or '',
                'card': r.get('card_id') or '', 'text': r['text'], 'actor': r.get('actor') or ''}

    def replies(self, req):
        q = req.query
        try:
            limit = max(1, min(2000, int(q.get('limit') or 500)))
        except ValueError:
            limit = 500
        key = ('replies', q.get('ask') or '', limit)

        def produce():
            return json.dumps({'ok': True, 'seq': self.app.bus.seq,
                               'notes': [self.note(r) for r in self.store.list_replies(ask=q.get('ask') or None, limit=limit)]},
                              ensure_ascii=False)
        etag, body = self.app.cache.memo(key, self.app.bus.seq, produce)
        return req.cached(etag, body, 'application/json; charset=utf-8')

    def post_reply(self, req):
        b = req.json()
        try:
            out = actions.say(self.store, b.get('text'), ask=b.get('ask') or None, card=b.get('card') or None,
                              board=b.get('board') or self.board, kind=b.get('kind') or '진행',
                              who=str(b.get('as') or '세션')[:40], state=b.get('state') or None,
                              reply_kinds=self.app.kinds.reply_kinds, states=self.states)
        except actions.ActionError as e:
            raise HttpError(400, e.reason, e.extra)
        self.app.bus.notify()
        return json_response(out)

    # ── 옛 주소 ─────────────────────────────────────────
    def legacy_ping(self, req):
        return json_response({'ok': True, 'tool': 'kokbar', 'v': 1, 'project': self.cfg.project})

    def legacy_ask(self, req):
        row, _ = self.store.create_ask(self.intake(req.json()), actor='browser')
        self.app.bus.notify()
        return json_response({'ok': True, 'id': row['id']})


__all__ = ['register', 'Response']
