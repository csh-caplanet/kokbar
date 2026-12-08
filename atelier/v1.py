"""Atelier 가 말하는 콕바 프로토콜 v1 일부 (2026-12-04, 설계 .tmp/forge-suite/a2-link.md 결정 2 · 3).

허브 포크(kokbar/hub/routes.py, 얼림)의 옛 GET /ping · POST /ask · GET /history 와 겹치지 않게 `/__at/v1` 아래에 둔다.
Atelier 채팅 막대(1.0 vendor 고정 판 + preset atelier)는 askUrl = <Atelier 출처>/__at/v1 로 붙인다 — 막대가 askUrl 뒤에 /ping · /ask … 를 붙인다.

  GET  /__at/v1/ping?n=        {ok, tool:"atelier", kokbar_compat:1, v:1, project, server, link:1, caps, activity:false, n?}      public
  POST /__at/v1/ask            text/plain JSON {text, url, images:[dataURL…], kind?, cid?} → {ok, id[, dup]}                      origin
                               같은 cid 는 한 번만(문의 id = cid 에서 만든 12자리). 연동이 켜졌으면 대기열 → 콕바 수신기 POST /ask
  GET  /__at/v1/history        ?limit(30, ≤500)&kind → {ok, total, open, kinds, sources:{}, items:[…최신부터]}                     origin · token
                               항목 = 허브 막대와 같은 칸 + src:'' · kokbar(짝 콕바 문의 id) · link('sent' · 'queued' · '')
  GET  /__at/v1/notes          {ok, notes:[{id, ts, kind, ask, card, text, …}]} — Atelier 저장소의 답 + 짝 있는 콕바 답(ask 를 Atelier id 로, via:'kokbar')  origin · token
  GET  /__at/v1/events?since=  {ok, epoch, last, events:[{seq, ts, ask, end, who, by, what}], more} — 끝난 Atelier 문의(완료 · 취소)    origin · token
  GET  /__at/ping              {ok, tool:"atelier", version, link:1, board, project, nonce, port, caps, kokbar:{state, version, port, compat, why}}  public
                               콕바 수신기(link=auto)가 data/run.json 과 맞대어 이 Atelier 를 믿는다 (nonce)
  GET  /__at/link              연동 상태 전부 {kokbar:{…}, queue, inbox_cards, activity_url, inbox_url, mode, auto_cards}       origin · token
  GET  /__at/kokbar.js         콕바 1.0 막대 고정 판 (Atelier 채팅 막대 — preset atelier, askUrl=<출처>/__at/v1)                        public
                               차례: 찾은 콕바(kokbar.toml)의 releases 중 LINK 있는 판(([serve] version 이 LINK 있으면 그 판, 아니면 가장 높은 판)
                               → Atelier 릴리스의 vendor/kokbar/<판>/kokbar.js → forge(또는 oss) kokbar/build/kokbar.js. 머리 X-Kokbar-Source · X-Kokbar-Version
  GET  /__at/kokbar/ask/{id}   콕바 문의 한 건 {ok, ask:{id,at,screen,url,kind,request,done,result,pins:[글],images:[/__at/shot/…]}, notes, card, kokbar}
                               asks.md · notes.jsonl 읽기만 — 수신기가 꺼져 있어도                                                origin · token
  GET  /__at/shot/{ask}/{n}    콕바 문의(없으면 Atelier 문의)의 n 번째 사진. realpath 가 문의 폴더 asks/ (Atelier 는 data/shots) 밖이면 403  origin · token
모든 응답에 X-Kokbar-Project(퍼센트 인코딩) — 막대가 다른 프로젝트 응답을 가른다.
"""
import hashlib
import json
import os
import re
import sys
from importlib import util as import_util
from pathlib import Path
from urllib.parse import quote, unquote

from devhub import config as config_mod
from devhub import link as core_link
from devhub.http import HttpError, Response, json_response
from devhub.store import Conflict, OPEN_STATUSES, new_id, parse_ts

PREFIX = '/__at/v1'
CID_RE = re.compile(r'[A-Za-z0-9_-]{8,64}')
N_RE = re.compile(r'[A-Za-z0-9]{1,40}')
END = {'ask.done': '완료', 'ask.cancelled': '취소'}


def _hub_kokbar():
    """허브 포크의 Kokbar(문의 받기 · 항목 모양)를 라우트 없이 빌려 쓴다 — 얼린 파일은 고치지 않는다."""
    name = 'atelier_hub_kokbar'
    if name in sys.modules:
        return sys.modules[name]
    path = config_mod.module_path('kokbar')
    spec = import_util.spec_from_file_location(name, path)
    mod = import_util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


HERE = Path(__file__).resolve().parent
VER_RE = re.compile(r'\d+\.\d+\.\d+')


def _versions(folder, need_link=False):
    """folder/<X.Y.Z>/kokbar.js 가 있는 판 (낮은 것부터). need_link 면 LINK 파일(연동을 아는 판)이 있는 것만."""
    try:
        names = [d.name for d in Path(folder).iterdir() if VER_RE.fullmatch(d.name)]
    except OSError:
        return []
    ok = [n for n in names if (Path(folder) / n / 'kokbar.js').is_file() and (not need_link or (Path(folder) / n / 'LINK').is_file())]
    return sorted(ok, key=lambda n: tuple(int(x) for x in n.split('.')))


def _pins(ask):
    mod = sys.modules.get('atelier_link')
    if mod:
        return mod.pins_text(ask)
    return ['\n'.join(map(str, p)) if isinstance(p, (list, tuple)) else str(p) for p in ask.get('pins') or []]


def ask_id_for(cid):
    return hashlib.sha256(('atelier-cid:' + cid).encode()).hexdigest()[:12]


class V1:
    def __init__(self, at):
        self.at = at
        self.app = at.app
        self.cfg = at.cfg
        self.store = at.store
        self.board = at.board
        self.kb = _hub_kokbar().Kokbar(self.app, self.cfg)
        self.kb.board = self.board
        self.epoch = hashlib.sha256(str(Path(self.cfg.data_dir).resolve()).encode()).hexdigest()[:12]

    @property
    def link(self):
        return getattr(self.at, 'link', None)

    def _hdr(self, resp):
        resp.headers['X-Kokbar-Project'] = quote(self.cfg.project or '', safe='')
        return resp

    def _json(self, obj, status=200):
        return self._hdr(json_response(obj, status))

    # ── ping ───────────────────────────────────────────
    def ping(self, req):
        d = {'ok': True, 'tool': 'atelier', 'kokbar_compat': 1, 'v': 1, 'project': self.cfg.project, 'server': core_link.atelier_version(),
             'link': core_link.LINK, 'caps': ['ask', 'history', 'notes', 'events'], 'activity': False}
        n = req.query.get('n') or ''
        if N_RE.fullmatch(n):
            d['n'] = n
        r = self._json(d)
        r.headers['Cache-Control'] = 'no-store'
        return r

    def at_ping(self, req):
        lk = self.link
        kb = lk.kokbar_brief() if lk else {'state': 'off', 'version': '', 'port': None, 'compat': 'ok', 'why': 'off'}
        r = json_response({'ok': True, 'tool': 'atelier', 'version': core_link.atelier_version(), 'link': core_link.LINK,
                           'board': self.board, 'project': self.cfg.project, 'nonce': self.app.nonce,
                           'port': (self.app.ports or [None])[0], 'caps': list(self.app.caps), 'kokbar': kb})
        r.headers['Cache-Control'] = 'no-store'
        return r

    def link_status(self, req):
        lk = self.link
        if not lk:
            return json_response({'ok': True, 'kokbar': {'state': 'off'}, 'queue': 0})
        return json_response(lk.status())

    # ── 문의 ───────────────────────────────────────────
    def ask(self, req):
        body = req.json()
        if not isinstance(body.get('text', ''), str):
            raise HttpError(400, 'empty')
        cid = body.get('cid') if isinstance(body.get('cid'), str) and CID_RE.fullmatch(body['cid']) else None
        aid = ask_id_for(cid) if cid else new_id()
        if cid and self.store.get_ask(aid):
            return self._json({'ok': True, 'id': aid, 'dup': True})
        orig = str(body.get('text') or '').strip()
        row = self.kb.intake(body)
        row.update(id=aid, source='atelier', board=self.board)
        try:
            row, _ = self.store.create_ask(row, actor='atelier')
        except Conflict:
            return self._json({'ok': True, 'id': aid, 'dup': True})
        lk = self.link
        if lk:
            lk.queue_ask(aid, orig, url=row.get('url') or '', kind=str(body.get('kind') or '') if body.get('kind') else '',
                         images=[im['path'] for im in row.get('images') or []], card=row.get('card_id'))
        self.app.bus.notify()
        return self._json({'ok': True, 'id': aid})

    def _pairs(self):
        out = {}
        for ln in self.store.ask_links(self.board):
            if ln.get('atelier_ask'):
                out[ln['atelier_ask']] = ln.get('kokbar_ask') or ''
        return out

    def history(self, req):
        q = req.query
        try:
            limit = max(1, min(500, int(q.get('limit') or 30)))
        except ValueError:
            limit = 30
        kinds = self.app.kinds.kinds
        kind = q.get('kind') if q.get('kind') in kinds else None

        def produce():
            rows = self.store.list_asks(kind=kind)
            pairs = self._pairs()
            queued = {r['body'].get('ask') for r in self.store.outbox_list() if r['kind'] == 'ask'}
            items = []
            for r in rows[:limit]:
                it = self.kb.item(r)
                k = pairs.get(r['id']) or ''
                it.update(src='', kokbar=k, link='sent' if k else ('queued' if r['id'] in queued else ''))
                items.append(it)
            counts = self.store.ask_counts(kinds)
            return json.dumps({'ok': True, 'total': len(rows), 'open': sum(1 for r in rows if r['status'] in OPEN_STATUSES),
                               'kinds': counts['kinds'], 'sources': {}, 'seq': self.app.bus.seq, 'items': items}, ensure_ascii=False)
        etag, body = self.app.cache.memo(('v1-history', kind, limit), self.app.bus.seq, produce)
        return self._hdr(req.cached(etag, body, 'application/json; charset=utf-8'))

    def notes(self, req):
        lk = self.link

        def produce():
            own = [self.kb.note(r) for r in self.store.list_replies(limit=500)]
            mine = lk.mapped_notes() if lk else []
            rows = sorted(own + mine, key=lambda n: str(n.get('ts') or ''))[-500:]
            return json.dumps({'ok': True, 'notes': rows}, ensure_ascii=False)
        ver = (self.app.bus.seq, lk.notes_ver if lk else 0)
        etag, body = self.app.cache.memo(('v1-notes',), ver, produce)
        return self._hdr(req.cached(etag, body, 'application/json; charset=utf-8'))

    def events(self, req):
        s = req.query.get('since') or ''
        since = int(s) if re.fullmatch(r'[0-9]{1,12}', s) else None
        last_all = self.store.last_seq()
        out, more, cur = [], False, since
        if since is not None:
            while cur < last_all:
                chunk = self.store.events_since(cur, 500)
                if not chunk:
                    break
                for e in chunk:
                    cur = e['seq']
                    if e['type'] not in END:
                        continue
                    if len(out) >= 500:
                        more = True
                        break
                    out.append(self._event(e))
                if more:
                    break
        return self._json({'ok': True, 'epoch': self.epoch, 'last': last_all, 'events': out, 'more': more})

    def _event(self, e):
        d = e.get('data') or {}
        aid = d.get('id') or e.get('ref_id') or ''
        a = self.store.get_ask(aid) or {}
        actor = e.get('actor') or ''
        who = 'human' if actor in ('사람', 'browser', 'inbox') else 'session'
        dt = parse_ts(e.get('ts'))
        ts = dt.astimezone().strftime('%Y-%m-%d %H:%M:%S') if dt else str(e.get('ts') or '')
        req = (a.get('request') or '').strip()
        what = next((ln.strip() for ln in req.splitlines() if ln.strip()), '')[:80]
        return {'seq': e['seq'], 'ts': ts, 'ask': aid, 'end': END[e['type']], 'who': who, 'by': actor, 'what': what}

    # ── 막대 파일 ──────────────────────────────────────
    def kokbar_js_path(self):
        """→ (경로, 출처 이름, 판) 또는 None."""
        lk = self.link
        found = None
        if lk and lk.enabled:
            try:
                found = config_mod.find_kokbar(self.cfg)
            except Exception:   # noqa: BLE001 — 깨진 kokbar.toml 이면 다음 차례
                found = None
        if found and found.get('dir'):
            rel, pin = config_mod.FORGE_ROOT / 'kokbar' / 'releases', ''
            if found.get('toml'):
                try:
                    raw = config_mod._kokbar_toml_raw(found['toml'])
                except Exception:   # noqa: BLE001
                    raw = {}
                serve = raw.get('serve') if isinstance(raw.get('serve'), dict) else {}
                r = serve.get('releases') or raw.get('releases')
                if isinstance(r, str) and r:
                    rel = (Path(found['toml']).parent / Path(r).expanduser()).resolve()
                pin = str(serve.get('version') or raw.get('version') or '')
            vers = _versions(rel, need_link=True)
            v = pin if pin in vers else (vers[-1] if vers else '')
            if v:
                return rel / v / 'kokbar.js', 'release', v
        for vendor in (HERE.parents[1] / 'vendor' / 'kokbar', HERE.parent / 'vendor' / 'kokbar', HERE / 'vendor' / 'kokbar'):   # 릴리스 <판>/vendor · server/vendor · atelier/vendor
            vers = _versions(vendor)
            if vers:
                return vendor / vers[-1] / 'kokbar.js', 'vendor', vers[-1]
        for root in (HERE.parent, config_mod.FORGE_ROOT):
            p = root / 'kokbar' / 'build' / 'kokbar.js'
            if p.is_file():
                try:
                    v = (root / 'kokbar' / 'web' / 'VERSION').read_text(encoding='utf-8').strip()
                except OSError:
                    v = ''
                return p, 'build', v
        return None

    def kokbar_js(self, req):
        hit = self.kokbar_js_path()
        if not hit:
            raise HttpError(404, 'no-bar', {'message': '콕바 막대 파일이 없다 — 콕바 releases · vendor/kokbar · kokbar/build 어디에도'})
        path, src, ver = hit
        etag, body = self.app.cache.file(path)
        r = req.cached(etag, body, 'text/javascript; charset=utf-8')
        r.headers['X-Kokbar-Source'] = src
        r.headers['X-Kokbar-Version'] = ver
        return r

    # ── 콕바 문의 한 건 (파일 읽기만) ───────────────────
    def kokbar_ask(self, req):
        kid = unquote(req.params['id'])
        lk = self.link
        if not re.fullmatch(r'[\w-]{4,60}', kid) or not lk:
            raise HttpError(404, 'not-found')
        with lk.lock:
            a = lk.find_ask(kid)
            notes = lk.notes_for(kid)
        if not a:
            raise HttpError(404, 'not-found')
        ln = self.store.ask_link(self.board, kokbar=kid) or {}
        ask = {k: a.get(k) for k in ('id', 'at', 'screen', 'url', 'kind', 'request', 'done', 'result')}
        ask.update(pins=_pins(a), images=[f'/__at/shot/{quote(kid)}/{i + 1}' for i in range(len(a.get('images') or []))])
        return json_response({'ok': True, 'ask': ask, 'notes': notes, 'card': ln.get('card_id') or '',
                              'atelier_ask': ln.get('atelier_ask') or '', 'kokbar': lk.kokbar_brief()})

    # ── 사진 ───────────────────────────────────────────
    def shot(self, req):
        aid = unquote(req.params['ask'])
        n = req.params['n']
        if not re.fullmatch(r'[\w-]{4,60}', aid) or not re.fullmatch(r'[0-9]{1,3}', n):
            raise HttpError(404, 'not-found')
        n = int(n)
        paths, root = None, None
        lk = self.link
        if lk and lk.kb.get('dir') and lk.kb.get('state') != 'mismatch':
            a = next((x for x in lk.asks if x['id'] == aid), None) or core_link.read_kokbar_ask(lk.kb['dir'], aid)
            if a:
                paths, root = list(a.get('images') or []), Path(lk.kb['dir']) / 'asks'
        if paths is None:
            a = self.store.get_ask(aid)
            if a:
                paths, root = [im['path'] for im in a.get('images') or []], Path(self.cfg.data_dir) / 'shots'
        if paths is None or not 1 <= n <= len(paths):
            raise HttpError(404, 'not-found')
        real_root = os.path.realpath(root)
        real = os.path.realpath(paths[n - 1])
        if not real.startswith(real_root + os.sep):
            raise HttpError(403, 'outside')
        try:
            raw = Path(real).read_bytes()
        except OSError:
            raise HttpError(404, 'not-found')
        ctype = 'image/png' if raw[:8] == b'\x89PNG\r\n\x1a\n' else 'image/jpeg'
        etag = '"' + hashlib.sha256(raw).hexdigest()[:20] + '"'
        r = req.cached(etag, raw, ctype)
        r.headers['Cache-Control'] = 'private, max-age=3600'
        r.headers['X-Content-Type-Options'] = 'nosniff'
        return r


def register(app, at):
    v = V1(at)
    app.route('GET', PREFIX + '/ping', v.ping, auth='public')
    app.route('POST', PREFIX + '/ask', v.ask, auth='origin')
    app.route('GET', PREFIX + '/history', v.history, auth='origin_or_token')
    app.route('GET', PREFIX + '/notes', v.notes, auth='origin_or_token')
    app.route('GET', PREFIX + '/events', v.events, auth='origin_or_token')
    app.route('GET', '/__at/ping', v.at_ping, auth='public')
    app.route('GET', '/__at/link', v.link_status, auth='origin_or_token')
    app.route('GET', '/__at/shot/{ask}/{n}', v.shot, auth='origin_or_token')
    app.route('GET', '/__at/kokbar.js', v.kokbar_js, auth='public')
    app.route('GET', '/__at/kokbar/ask/{id}', v.kokbar_ask, auth='origin_or_token')
    for c in ('ask', 'history', 'notes', 'link'):
        if c not in app.caps:
            app.caps.append(c)
    return v


__all__ = ['register', 'V1', 'PREFIX', 'ask_id_for']
