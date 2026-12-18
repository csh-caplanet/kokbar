"""Atelier 라우트 — 코어(devhub)가 설정 `[atelier] enabled = true` 를 보면 불러 register(app, cfg) 를 부른다.

  GET  /  · /atelier.html                  화면 한 파일 (web/atelier.html — 보드 이름을 넣어 준다, ETag)          public
  GET  /favicon.svg · /favicon.ico          Atelier 파비콘 (프록시로 넘기면 앱 아이콘이 뜬다)                     public
  GET  /__at/boards/{b}/data                카드 + 상태 + 제안(투표) + 취소 + seq + 원천의 나머지 칸 (메모리 캐시 + ETag)  origin · token
  POST /__at/boards/{b}/cards/{id}/state    {state, note?}   — 사람이 바꾼 상태                                     origin · token
                                            토큰(콕바 hook atelier_hub.py)이면 {state, note_id, by:"kokbar", ask, note} — 같은 note_id 는 한 번만(dup:true),
                                            원천에 없는 kq-<콕바 문의> 카드는 받은 칸 카드를 만든 뒤 적용. 틀린 상태 400 {reason · error:"state"}
  POST /__at/boards/{b}/cards/{id}/promote  {type: defect|decision} — 받은 칸 카드 kq-… 를 결함 · 결정 카드로 (「카드로 올리기」)   origin · token
  콕바 연동 · v1 (2026-12-04) — atelier/v1.py 머리말: /__at/v1/{ping,ask,history,notes,events} · /__at/ping · /__at/link · /__at/shot/{ask}/{n}
                                연동 일꾼 atelier/link.py (서버 안 스레드, [atelier.link])
  POST /__at/boards/{b}/cards/{id}/choose   {key}            — 제안에서 안 고름 → 고른 안 + 상태 「처리중」          origin
  POST /__at/boards/{b}/cards/{id}/cancel   {ask, no?}       — 그 카드에서 보낸 문의 취소                           origin
  POST /__at/boards/{b}/proposals           {card, proposal:{q, note, options:[{key,title,body,pros,cons,files,rec}]}, by?}  token
  POST /__at/boards/{b}/votes               {card, votes:[{who, pick, why}]}                                       token
  POST /__at/boards/{b}/import              {file?}          — 원천(json)을 다시 읽어 해시가 바뀐 카드만 card.data     token
                                            file 은 [atelier] source 가 없을 때만(있으면 그 파일만, 다른 파일 400 source). 보드 제목은 설정 title
  GET  /ledger                              검증 장부 화면 (web/ledger.html)                                           public
  GET  /__at/boards/{b}/ledger              브랜치별 작업 · 테스트 칸 · git 푸시 상태 (ledger.summarize, ETag)            origin · token
  POST /__at/boards/{b}/ledger/items        {branch, n, title?, status?, commit?, url?, note?}  — 작업 넣기 · 고치기     origin · token
  POST /__at/boards/{b}/ledger/tests        {item, kind, result, at?, how?, evidence?, by?}   — 테스트 한 건         origin · token
  POST /__at/boards/{b}/ledger/paste        {branch, text, today?, save?, by?}  — 결과 글 해석 (save 면 저장)      origin · token
  진단 기록 (2026-12-11) — atelier/trace.py 머리말
  GET  /__at/trace                          진단 기록 화면 (콕바 trace.html 이 맞으면 그것, 아니면 web/trace.html)        public
  GET  /__at/trace/data                     ?day&id&errors=1&page&n&with=kokbar → {day, days, summary, asks, items, total, page, page_count, kokbar}  origin · token
  GET  /__at/usage                          토큰 · 계정 기록 화면 (콕바 usage.html — 수집 코드는 베끼지 않고 경로로 불러 쓴다)       public
  GET  /__at/usage/data                     ?day&days → forge.usage 자료 {usage, totals, accts, by_day, asks, …}                  origin · token
                                            설정 `[atelier] usage = false` 면 읽지 않는다 · 모듈이 없으면 usage=false(why=no-module) — 오류 없음. usage_keep = 보관 일수
  POST /__at/v1/trace                       막대가 보낸 진단 사건 (v1.py)                                              origin
                                            설정 `[atelier] trace = false` 면 쓰지도 받지도 않는다 (404). trace_keep = 보관 일수
  그 밖의 주소                               설정 `[atelier] proxy` 로 같은 출처 중계 (/__ 로 시작하는 주소는 빼고)

카드 원천 `[atelier] source` (json): {"cards":[{id,…}], 나머지 칸…} · [{id,…}] · {id:{…}} 셋 다 받는다.
  파일 mtime 이 바뀌면 1초 안에 다시 읽어(감시 스레드 + data 요청 때) 해시가 바뀐 카드만 card.data 이벤트를 낸다.
  원천에서 빠진 카드는 지우고 card.removed {board, id} (받은 칸 kq- 카드는 남김). 카드 밖 칸만 바뀌면 board.meta
  {board, changed:[칸], values?:{칸: 새 값}} (values 는 16KB 이하일 때만 — 없으면 data 를 다시 받는다).
  원천이 없거나 못 읽으면 켤 때부터 WARN 한 줄 + data 의 ui.source {path, ok, error}.
  cards 밖의 칸(보고서 숫자 · 메뉴 · 실패 칸 …)은 DB 에 넣지 않고 메모리에 들고 data 의 extra 로 준다.

프록시 (`[atelier] proxy = "http://localhost:15123"`) — 미리보기 iframe 을 같은 출처로 띄워 그 안을 짚으려고:
  - 대상은 이 컴퓨터(localhost · 127.0.0.1 · ::1)만. 다른 호스트면 켜지 않는다.
  - 본문(글 · js · json · xml)과 Location 의 대상 주소를 지워 같은 출처를 지킨다. X-Frame-Options · CSP · Cache-Control 은 뺀다.
  - nogo 패턴(설정 `[atelier] nogo = [...]` 정규식 목록, 또는 json 파일 경로 — 파일이면 목록 또는 {"nogo":[…]})에 맞는 GET/HEAD 는 403.
    열기만 해도 DB 를 쓰는 GET 을 미리보기가 열지 않게.
  - 다른 사이트에서 온 요청(Sec-Fetch-Site: cross-site · same-site)은 403. GET 밖의 메서드는 자기 출처(Origin)에서 온 것만.
  - X-Devtools-Token 은 대상에 넘기지 않는다.
"""
import hashlib
import hmac
import http.client
import json
import posixpath
import re
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

from devhub import usage_load
from devhub.http import HttpError, Response, json_response
from devhub.store import CARD_STATES, Conflict, StoreError, to_local

HERE = Path(__file__).resolve().parent
WEB = HERE / 'web'
LOOPBACK = ('localhost', '127.0.0.1', '::1', '[::1]')
HOP = {'connection', 'keep-alive', 'transfer-encoding', 'te', 'trailer', 'upgrade', 'proxy-authorization',
       'proxy-authenticate', 'host', 'content-length', 'accept-encoding', 'x-devtools-token'}
DROP_RESP = HOP | {'x-frame-options', 'content-security-policy', 'content-security-policy-report-only', 'cache-control'}
TEXTISH = re.compile(r'text/|javascript|json|xml', re.I)
ASK_ID = re.compile(r'^[\w-]{4,60}$')
KEY_MAX = 40                                            # 제안 안 key · 의견 pick 길이 — 올릴 때 · 고를 때 · 의견 모두 같은 값 (2026-12-04 X7)


def _load_ledger():
    """같은 폴더의 ledger.py — 라우트 모듈은 파일 경로로 불려 오므로 sys.path 를 건드리지 않고 불러온다."""
    from importlib import util
    name = 'atelier_ledger'
    if name in sys.modules:
        return sys.modules[name]
    spec = util.spec_from_file_location(name, HERE / 'ledger.py')
    mod = util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ledger_mod = _load_ledger()


def _load_here(name, file):
    from importlib import util
    if name in sys.modules:
        return sys.modules[name]
    spec = util.spec_from_file_location(name, HERE / file)
    mod = util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


trace_mod = _load_here('atelier_trace', 'trace.py')
link_mod = _load_here('atelier_link', 'link.py')
v1_mod = _load_here('atelier_v1', 'v1.py')


def register(app, cfg):
    at = Atelier(app, cfg)
    for p in ('/', '/atelier.html'):
        app.route('GET', p, at.page, auth='public')
    for p in ('/favicon.svg', '/favicon.ico'):
        app.route('GET', p, at.favicon, auth='public')
    app.route('GET', '/__at/boards/{b}/data', at.data, auth='origin_or_token')
    app.route('POST', '/__at/boards/{b}/cards/{id}/state', at.post_state, auth='origin_or_token')
    app.route('POST', '/__at/boards/{b}/cards/{id}/triage', at.post_triage, auth='origin')
    app.route('POST', '/__at/boards/{b}/cards/{id}/promote', at.post_promote, auth='origin_or_token')
    app.route('POST', '/__at/boards/{b}/cards/{id}/choose', at.post_choose, auth='origin')
    app.route('POST', '/__at/boards/{b}/cards/{id}/cancel', at.post_cancel, auth='origin')
    app.route('POST', '/__at/boards/{b}/proposals', at.post_proposal, auth='token')
    app.route('POST', '/__at/boards/{b}/votes', at.post_votes, auth='token')
    app.route('POST', '/__at/boards/{b}/import', at.post_import, auth='token')
    app.route('GET', '/ledger', at.ledger_page, auth='public')
    app.route('GET', '/__at/boards/{b}/ledger', at.ledger_data, auth='origin_or_token')
    app.route('POST', '/__at/boards/{b}/ledger/items', at.ledger_item, auth='origin_or_token')
    app.route('POST', '/__at/boards/{b}/ledger/tests', at.ledger_test, auth='origin_or_token')
    app.route('POST', '/__at/boards/{b}/ledger/paste', at.ledger_paste, auth='origin_or_token')
    app.route('GET', '/__at/trace', at.trace_page, auth='public')
    app.route('GET', '/__at/trace/data', at.trace_data, auth='origin_or_token')
    app.route('GET', '/__at/usage', at.usage_page, auth='public')
    app.route('GET', '/__at/usage/data', at.usage_data, auth='origin_or_token')
    if at.proxy:
        app.set_fallback(at.proxy_request)
    at.link = link_mod.Link(at)
    at.v1 = v1_mod.register(app, at)
    at.sync_source()
    at.nogo()                                              # 파일이 처음부터 없으면 시작할 때 경고 (A13)
    at.start_watch()
    at.link.start()
    app.atelier = at
    at.trace_serve_events()
    at.usage_start()
    return at


# ── 카드 원천 · 제안 · 투표 (HTTP 와 kb 명령의 DB 직접 쓰기가 같이 쓴다) ────────────────
def load_source(path):
    """원천 json → (카드 목록, 나머지 칸). 모양이 틀리면 ValueError."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    extra = {}
    if isinstance(data, dict) and isinstance(data.get('cards'), list):
        cards = data['cards']
        extra = {k: v for k, v in data.items() if k != 'cards'}
    elif isinstance(data, list):
        cards = data
    elif isinstance(data, dict) and all(isinstance(v, dict) for v in data.values()):
        cards = [dict(v, id=k) for k, v in data.items()]
    else:
        raise ValueError('카드 목록을 못 찾았다 — {"cards":[{id,…}]} 또는 [{id,…}] 또는 {id: {…}}')
    for i, c in enumerate(cards, 1):
        if not (isinstance(c, dict) and str(c.get('id') or '').strip()):
            t = str(c.get('title') or '')[:40] if isinstance(c, dict) else ''
            raise ValueError(f'{i}번째 카드' + (f'(제목 {t})' if t else '') + ' 에 id 없음')
    return [dict(c, id=str(c['id'])) for c in cards], extra


def import_source(store, board, path, title=''):
    cards, _ = load_source(path)
    return store.upsert_cards(board, cards, title=title or board, source_path=str(path))


def check_proposal(obj):
    if not isinstance(obj, dict):
        raise ValueError('제안은 객체여야 한다')
    opts = obj.get('options')
    if not isinstance(opts, list) or not opts or not all(isinstance(o, dict) and str(o.get('key') or '').strip() for o in opts):
        raise ValueError('options 는 [{key, title, body, …}] 목록이어야 한다')
    keys = [str(o['key']) for o in opts]
    if any(len(k) > KEY_MAX for k in keys):
        raise ValueError(f'안 key 는 {KEY_MAX}자까지')
    if len(set(keys)) != len(keys):
        raise ValueError('안 key 가 겹친다')
    return obj


def put_proposal(store, board, card, obj, by='세션'):
    """제안을 올린다. 이미 고른 안이 새 안에도 있으면 그대로 둔다. claude_pick · claude_why 는 Claude 의견(투표)으로 옮긴다.
    → 쓴 seq 목록."""
    obj = dict(check_proposal(obj))
    pick, why = obj.pop('claude_pick', None), obj.pop('claude_why', '')
    for k in ('chosen', 'by', 'at', 'votes'):
        obj.pop(k, None)
    old = store.proposals(board).get(card) or {}
    keys = [str(o['key']) for o in obj['options']]
    chosen = old.get('chosen') if old.get('chosen') in keys else None
    seqs = [store.set_proposal(board, card, obj, by=by, chosen=chosen)]
    if pick:
        seqs.append(store.add_vote(board, card, 'Claude', str(pick)[:KEY_MAX], str(why or '')[:300]))
    return seqs


def put_votes(store, board, card, votes):
    if card not in store.proposals(board):
        raise LookupError(f'제안이 없다: {card}')
    seqs = []
    for v in votes:
        who = str(v.get('who') or '').strip()[:40]
        if not who:
            raise ValueError('who 가 없다')
        seqs.append(store.add_vote(board, card, who, str(v.get('pick') or '?')[:KEY_MAX], str(v.get('why') or '')[:300]))
    return seqs


def latest_votes(votes):
    """같은 사람이 여러 번 단 의견은 마지막 것만 (옛 vote.py 가 덮어쓰던 것과 같게)."""
    last = {}
    for v in votes or []:
        last[v['who']] = v
    order = {'Claude': 0, 'Codex': 1}
    return sorted(last.values(), key=lambda v: (order.get(v['who'], 9), v.get('at') or ''))


# ── 라우트 본체 ───────────────────────────────────────────
class Atelier:
    NOGO_BLOCK_EVERY = 300                                 # nogo.block 을 묶어 남기는 간격(초)

    def __init__(self, app, cfg):
        self.app = app
        self.cfg = cfg
        self.store = app.store
        s = cfg.section('atelier')
        self.s = s
        self.board = str(s.get('board') or cfg.project or 'default')
        self.who = str(s.get('who') or 'me')[:40]          # 화면에서 사람이 한 일의 이름 · 장부 「직접」 종류 이름 (2026-12-04 C18, 기본 me)
        self.trace = trace_mod.Trace(cfg.data_dir, enabled=s.get('trace', True) is not False, keep=s.get('trace_keep'),
                                     version=_version())
        self._src_err = None                               # 원천을 못 읽은 이유 (data 의 ui.source 로 화면에)
        self.states = tuple(s.get('states') or CARD_STATES)
        self.source = cfg.resolve(s['source']) if s.get('source') else None
        self._src_ver = None
        self._extra = {}
        self._lock = threading.Lock()
        self._nogo = ([], None)
        self._nogo_st = None                               # nogo 파일 상태(ok · missing · kept-last · bad-json) — 바뀔 때만 경고
        self._nogo_loaded = False
        self._nogo_file_bad = ''
        self._nogo_rx_bad = ''
        self._block_n, self._block_t = 0, 0.0
        self._src_warn = ''                                # 읽기는 됐지만 어긋난 것 (id 겹침 · 갑자기 빈 목록) — 화면에 경고로
        self._src_retry = False                            # 원천 상태 알림 저장이 실패해 다시 할 것 (P04)
        self._src_notify_warned = False
        self._meta_pending = None                          # board.meta(카드 밖 칸) 알림이 실패해 다시 할 것
        self._src_last = None                              # 화면에 알린 마지막 (오류, 경고)
        self._cards_n = None                               # 마지막으로 읽은 카드 수
        self.repo = ledger_repo(cfg)
        self._git = (0.0, None, None)
        self.proxy = None
        if s.get('proxy'):
            u = urlsplit(str(s['proxy']))
            if u.scheme not in ('http', 'https') or (u.hostname or '') not in LOOPBACK:
                raise RuntimeError(f'[atelier] proxy 는 이 컴퓨터 주소만 — {s["proxy"]!r}')
            self.proxy = u
            self.up_origin = f'{u.scheme}://{u.netloc}'
            alt = {'localhost': '127.0.0.1', '127.0.0.1': 'localhost'}.get(u.hostname)
            self.up_origins = [self.up_origin] + ([f'{u.scheme}://{alt}:{u.port}' if u.port else f'{u.scheme}://{alt}'] if alt else [])

    # ── 원천 감시 ──────────────────────────────────────
    def sync_source(self, force=False):
        """원천 파일이 바뀌었으면 다시 읽는다 → 바뀐 카드 수 (안 바뀌었으면 0)."""
        if not self.source:
            return 0
        try:
            st = self.source.stat()
        except OSError:
            err = f'카드 원천이 없다: {self.source}'
            if self._src_err != err or force:               # 처음 켤 때도 한 번 (2026-12-04 C9), 그 뒤는 바뀔 때만
                self.app.log(f'WARN {err}')
            if self._src_err != err:
                self.trace.emit('card.source', ok=False, why='missing')
            self._src_err = err
            self._src_ver = None
            self._src_notify()
            return 0
        ver = (st.st_mtime_ns, st.st_size)
        if ver == self._src_ver and not force:
            self._retry_notices()
            return 0
        with self._lock:
            if ver == self._src_ver and not force:
                return 0
            try:
                cards, extra = load_source(self.source)
                changed, total = self.store.upsert_cards(self.board, cards, title=str(self.s.get('title') or self.board),
                                                         source_path=str(self.source))
            except (OSError, ValueError, RecursionError, TypeError) as e:
                # 쓰는 중인 파일 · 아주 깊은 JSON(RecursionError — 전에는 허브가 안 켜지고 data 가 500) — 지난 카드를 그대로 두고 다음 차례에 다시
                err = f'카드 원천을 못 읽었다 ({e.__class__.__name__}: {str(e)[:200]})'
                if self._src_err != err:
                    self.app.log(f'WARN {err} — 다음에 다시')
                    self.trace.emit('card.source', ok=False, why=trace_mod.why_word(e.__class__.__name__) or 'error')
                self._src_err = err
                self._src_notify()
                return 0
            first = self._src_ver is None and not self._extra
            meta_changed = sorted(k for k in set(extra) | set(self._extra) if extra.get(k) != self._extra.get(k))
            self._extra = extra
            self._src_ver = ver
            prev_n = self._cards_n
            self.trace_cards_shape(cards, prev_n)
            self._src_warn = self._source_warning(cards, prev_n)
            self._cards_n = len(cards)
            if self._src_err is not None:
                self.trace.emit('card.source', ok=True, why='recovered')
            self._src_err = None
            self._src_notify()
            if meta_changed and not first:                  # 카드 밖 칸(판정 · 숫자 · 실패 칸)만 바뀌어도 화면이 알게 (2026-12-04 X5)
                try:
                    self.store.emit('board.meta', 'import', meta_event(self.board, meta_changed, extra), 'board', self.board, self.board)
                except StoreError as e:                     # 카드는 이미 저장됐다 — 알림만 다음 차례에 다시 (P04)
                    self._meta_pending = list(meta_changed)
                    self.app.log(f'WARN 카드 밖 칸 알림을 저장하지 못했다 ({e.__class__.__name__}) — 다음 주기에 다시')
                    self.trace.emit('sync.retry', ok=False, why='meta-notify')
        if changed or (meta_changed and not first):
            self.app.bus.notify()
        if changed:
            self.app.log(f'IMPORT 카드 {total}장 중 {changed}장 바뀜 · 보드 {self.board}')
        return changed

    def _retry_notices(self):
        """저장소 오류로 못 낸 화면 알림(원천 상태 · 카드 밖 칸)을 다시 낸다 (P04)."""
        if self._src_retry:
            self._src_notify()
        if self._meta_pending:
            try:
                self.store.emit('board.meta', 'import', meta_event(self.board, self._meta_pending, self._extra), 'board', self.board, self.board)
            except StoreError:
                return
            self._meta_pending = None
            self.trace.emit('sync.retry', ok=True, why='recovered')
            self.app.bus.notify()

    def start_watch(self, every=1.0):
        if not self.source:
            return

        def loop():
            while not self.app.stopping:
                time.sleep(every)
                if self.app.stopping:
                    break
                try:
                    self.sync_source()
                except Exception as e:   # noqa: BLE001 — 감시는 멈추지 않는다
                    sys.stderr.write(f'atelier 원천 감시 오류: {e!r}\n')
        threading.Thread(target=loop, name='atelier-source', daemon=True).start()

    # ── 진단 기록 (2026-12-11) ──────────────────────────
    def trace_serve_events(self):
        """serve.start 를 남기고, 끌 때(bus.close — Hub.stop · serve_forever 가 둘 다 부른다) serve.stop 을 한 번 남긴다."""
        if not self.trace.enabled:
            return
        port = (self.app.ports or [self.cfg.port])[0]
        self.trace.emit('serve.start', ok=True, v=_version(), o=f'127.0.0.1:{port}', why='hub')
        bus, inner = self.app.bus, self.app.bus.close
        done = []

        def close():
            if not done:
                done.append(1)
                self.trace.emit('serve.stop', ok=True, v=_version(), o=f'127.0.0.1:{port}', why='hub')
                lk = getattr(self, 'link', None)
                if lk:
                    lk.poke()
            return inner()
        bus.close = close
        self._prune_thread = threading.Thread(target=self._prune_loop, daemon=True, name='trace-prune')   # 이 허브의 것 — 시험이 이것으로 본다 (L1)
        self._prune_thread.start()

    PRUNE_TICK = 30        # 초 — 하루 한 번(trace.PRUNE_EVERY)이 됐는지 보는 간격

    def _prune_loop(self):
        """사건이 없어도 보관 기간 지난 기록 파일을 지운다 (P07) — 쓰기가 없으면 prune 이 안 불리던 결함."""
        while not self.app.stopping:
            try:
                self.trace.prune_if_due()
            except Exception as e:   # noqa: BLE001 — 청소가 허브를 멈추면 안 된다
                self.app.log(f'WARN 진단 기록 청소 실패: {e.__class__.__name__}')
            end = time.monotonic() + self.PRUNE_TICK
            while not self.app.stopping and time.monotonic() < end:
                time.sleep(min(0.5, self.PRUNE_TICK))

    def _source_warning(self, cards, prev_n):
        """읽기는 됐는데 어긋난 것 → 화면 경고 글 (A08 · A10). 적용은 하되 눈에 띄게."""
        ids = [str(c.get('id')) for c in cards if isinstance(c, dict)]
        seen, dup = set(), []
        for i in ids:
            if i in seen and i not in dup:
                dup.append(i)
            seen.add(i)
        warns = []
        if dup:
            warns.append(f'id 가 겹친 카드 {len(ids) - len(set(ids))}장이 한 장으로 합쳐졌다 (예: ' + ', '.join(d[:40] for d in dup[:3]) + ')')
        if not cards and prev_n:
            warns.append(f'카드 원천이 빈 목록이 됐다 (직전 {prev_n}장) — 파일을 확인')
        w = ' · '.join(warns)
        if w and w != self._src_warn:
            self.app.log(f'WARN 카드 원천: {w}')
        return w

    def _src_notify(self):
        """오류 · 경고가 바뀌면 열린 화면이 알게 한다 — board.meta(values 없음 → 화면이 data 를 다시 받는다) (A15). 처음 한 번은 조용히."""
        cur = (self._src_err, self._src_warn)
        if self._src_last is None:
            self._src_last = cur
            return
        if cur == self._src_last:
            return
        try:
            self.store.emit('board.meta', 'import', {'board': self.board, 'changed': ['ui.source']}, 'board', self.board, self.board)
            self.app.bus.notify()
        except StoreError as e:
            # 알림을 못 냈다 — 「알렸다」 표시(_src_last)를 하지 않아 다음 감시 차례에 다시 한다 (P04)
            self._src_retry = True
            if not self._src_notify_warned:
                self._src_notify_warned = True
                self.app.log(f'WARN 카드 원천 상태 알림을 저장하지 못했다 ({e.__class__.__name__}) — 다음 주기에 다시')
                self.trace.emit('sync.retry', ok=False, why='src-notify')
            return
        if self._src_notify_warned:
            self.trace.emit('sync.retry', ok=True, why='recovered')
        self._src_notify_warned = False
        self._src_retry = False
        self._src_last = cur

    def ops_ids(self):
        ops = self._extra.get('ops') if isinstance(self._extra, dict) else None
        out = set()
        for o in ops if isinstance(ops, list) else []:
            if isinstance(o, dict) and o.get('title'):
                out.add('ops:' + str(o['title']))
        return out

    def trace_cards_shape(self, cards, prev_n=None):
        """읽기는 됐는데 어긋난 것 (A08~A10) — card.source why=empty · no-id · dup-id, n = 장수 · 겹친 수. 카드 글은 싣지 않는다."""
        if not self.trace.enabled or not isinstance(cards, list):
            return
        ids = [c.get('id') for c in cards if isinstance(c, dict)]
        key = (len(cards), sum(1 for i in ids if not i), len(ids) - len(set(ids)))
        if key == getattr(self, '_shape_seen', None):
            return
        self._shape_seen = key
        if not cards:
            self.trace.emit('card.source', ok=False, why='empty', n=prev_n or None)
            return
        if key[1]:
            self.trace.emit('card.source', ok=False, why='no-id', n=key[1])
        if key[2]:
            self.trace.emit('card.source', ok=False, why='dup-id', n=key[2])

    # ── 토큰 · 계정 기록 (usage) ────────────────────────────────────────────────
    def usage_start(self):
        """60초마다 대화 기록을 이어 읽는 일꾼. 끄면 · 모듈이 없으면 아무것도 안 한다 (오류도 없다)"""
        self.usage_mod, self.usage_path = usage_load.load()
        self.usage_on = bool(self.usage_mod) and self.s.get('usage', True) is not False
        self._usage_stop = threading.Event()
        self.usage_thread = None
        if not self.usage_on:
            return
        bus, inner = self.app.bus, self.app.bus.close
        stop = self._usage_stop

        def close():
            stop.set()
            return inner()
        bus.close = close
        self.usage_thread = threading.Thread(target=self.usage_mod.loop, args=(str(self.cfg.data_dir), str(self.cfg.root), stop),
                                             kwargs={'keep': self.usage_keep()}, daemon=True, name='atelier-usage')
        self.usage_thread.start()

    def usage_keep(self):
        try:
            v = int(self.s.get('usage_keep') or 0)
        except (TypeError, ValueError):
            v = 0
        return v if 1 <= v <= 3650 else getattr(self.usage_mod, 'KEEP_DEFAULT', 90)

    def usage_page(self, req):
        raw = usage_load.html(self.usage_path)
        if raw is None:
            raw = '<!doctype html><meta charset="utf-8"><title>토큰 · 계정 기록</title><p>토큰 · 계정 기록: 꺼짐 (화면 파일 없음)</p>'.encode()
        return req.cached('"' + hashlib.sha256(raw).hexdigest()[:20] + '"', raw, 'text/html; charset=utf-8')

    def usage_data(self, req):
        q = req.query

        def num(v):
            try:
                return int(v)
            except (TypeError, ValueError):
                return 0
        if not self.usage_on:
            d = {'ok': True, 'read': '', 'project': self.cfg.project or '', 'server': _version(), 'usage': False,
                 'why': 'no-module' if not self.usage_mod else 'off', 'totals': {k: 0 for k in ('in', 'cw', 'cr', 'out', 'n')},
                 'accts': [], 'models': [], 'by_day': [], 'asks': [], 'asks_total': 0, 'days': [], 'window': [], 'span': 0, 'pending': 0,
                 'collect': {'at': 0, 'done': False, 'bad': 0, 'err': 0, 'none': True}, 'bad_rows': 0, 'lost': 0}
        else:
            self.usage_mod.kick(str(self.cfg.data_dir), str(self.cfg.root), keep=self.usage_keep())
            d = self.usage_mod.data(str(self.cfg.data_dir), project=self.cfg.project or '', on=True, day=q.get('day') or '',
                                    days_n=num(q.get('days')), version=_version())
        r = json_response(d)
        r.headers['Cache-Control'] = 'no-store'
        return r

    def trace_gate(self):
        if not self.trace.enabled:
            raise HttpError(404, 'off')

    def trace_url(self):
        if not self.trace.enabled:
            return ''
        return f'http://127.0.0.1:{(self.app.ports or [self.cfg.port])[0]}/__at/trace'

    def trace_page(self, req):
        self.trace_gate()
        shared = trace_mod_html()
        if shared is not None:
            body = inject_toggle(shared)
            return req.cached('"' + hashlib.sha256(body).hexdigest()[:20] + '"', body, 'text/html; charset=utf-8')
        etag, raw = self.app.cache.file(WEB / 'trace.html')
        return req.cached(etag, raw, 'text/html; charset=utf-8')

    def trace_data(self, req):
        self.trace_gate()
        q = req.query
        day = q.get('day') or ''
        want = q.get('with') == 'kokbar'
        kdir, mismatch = None, False
        lk = getattr(self, 'link', None)
        if want and lk and lk.kb.get('dir'):
            if lk.kb.get('state') == 'mismatch':
                mismatch = True
            else:
                kdir = lk.kb['dir']
        pairs = {}
        if want:
            try:
                pairs = {ln['kokbar_ask']: ln['atelier_ask'] for ln in self.store.ask_links(self.board) if ln.get('kokbar_ask') and ln.get('atelier_ask')}
            except Exception:   # noqa: BLE001 — 짝 목록을 못 읽어도 id 로는 묶인다
                pairs = {}

        def num(v, default=None):
            try:
                return int(v)
            except (TypeError, ValueError):
                return default
        d = trace_mod.data(self.cfg.data_dir, day=day, id=q.get('id') or '', errors=q.get('errors') in ('1', 'true'),
                           page=num(q.get('page'), 1), n=num(q.get('n')), with_kokbar=kdir, want_kokbar=want, pairs=pairs,
                           at=q.get('at') or '', project=self.cfg.project, can_merge=bool(lk and lk.kb.get('dir')), on=self.trace.enabled)
        d['server'] = _version()
        if mismatch:
            d['kokbar']['why'] = 'mismatch'
            d['merge_why'] = 'mismatch'
        r = json_response(d)
        r.headers['Cache-Control'] = 'no-store'
        return r

    # ── nogo ───────────────────────────────────────────
    def nogo(self):
        v = self.s.get('nogo')
        if v is None or (isinstance(v, (list, str)) and not v):   # 없음 · [] · "" 만 「규칙 없음」 — false · 0 · {} 는 잘못된 설정 (A204)
            return []
        if isinstance(v, list):
            pats = [x for x in v if isinstance(x, str)]
            self._nogo_rx_check(pats)
            if len(pats) != len(v):                      # 문자열이 아닌 항목 = 잘못된 설정 — str() 로 바꿔 쓰지 않고 프록시를 닫는다 (A204)
                self._nogo_rx_bad = 'bad-shape'
                self._nogo_note('bad-shape')
            return pats
        if not isinstance(v, str):
            self._nogo_file_bad = 'bad-shape'
            self._nogo_note('bad-shape')
            return []
        p = self.cfg.resolve(v)
        try:
            stt = p.stat()
            ver = (stt.st_mtime_ns, stt.st_size)
        except OSError:
            # 파일이 없다 — 지난 규칙을 그대로 쓴다. 한 번도 못 읽었으면 막는 규칙이 없는 것이니 프록시를 닫는다 (P01)
            self._nogo_file_bad = '' if self._nogo_loaded else 'missing'
            self._nogo_note('kept-last' if self._nogo_loaded else 'missing')
            return self._nogo[0]
        if self._nogo[1] != ver:
            try:
                d = json.loads(p.read_text(encoding='utf-8'))
                pats = d.get('nogo') if isinstance(d, dict) else d      # 목록 또는 {"nogo": [...]}(다른 칸은 있어도 된다) 만 (R04)
                if not isinstance(pats, list) or not all(isinstance(x, str) for x in pats):
                    raise ValueError('nogo-shape')               # 모양이 틀린 것 = 잘못된 설정 — 빈 규칙으로 읽지 않는다
                self._nogo = (list(pats), ver)
                self._nogo_loaded = True
                self._nogo_file_bad = ''
                self._nogo_note('ok')
            except (OSError, ValueError, RecursionError, TypeError, AttributeError):
                self._nogo = (self._nogo[0], ver)             # 같은 깨진 파일을 되풀이해 읽지 않는다 — 고치면 ver 이 바뀐다
                self._nogo_file_bad = '' if self._nogo_loaded else 'bad-json'
                self._nogo_note('bad-json')
        self._nogo_rx_check(self._nogo[0])
        return self._nogo[0]

    def _nogo_rx_check(self, pats):
        bad = [r for r in pats if not _rx_ok(r)]
        self._nogo_rx_bad = 'bad-regex' if bad else ''
        if bad:
            self._nogo_note('bad-regex')

    def nogo_problem(self):
        """nogo 규칙을 믿을 수 없는 이유 — '' 이면 정상. missing · bad-json(한 번도 못 읽음) · bad-regex(맞출 수 없는 규칙).
        이 값이 있으면 프록시는 모든 요청을 403 으로 닫는다(fail-closed) (P01)."""
        self.nogo()
        return self._nogo_file_bad or self._nogo_rx_bad

    def _nogo_note(self, st):
        """nogo 파일 상태가 바뀔 때만 로그 · 진단 기록 한 번 (nogo.load: ok · missing · kept-last · bad-json)."""
        if st == self._nogo_st:
            return
        self._nogo_st = st
        n = len(self._nogo[0])
        if st == 'ok':
            self.trace.emit('nogo.load', ok=True, why='ok', n=n)
            return
        msg = {'missing': 'nogo 파일이 없다 — 막는 주소가 없는 채로 돈다 (프록시가 모든 GET 을 그대로 보낸다)',
               'kept-last': f'nogo 파일이 사라졌다 — 마지막으로 읽은 규칙 {n}개를 그대로 쓴다',
               'bad-json': (f'nogo 파일을 못 읽었다(JSON 이 깨짐) — 마지막으로 읽은 규칙 {n}개를 그대로 쓴다' if self._nogo_loaded
                            else 'nogo 파일을 못 읽었다(JSON 이 깨짐) — 규칙이 없어 프록시를 닫는다(모든 요청 403)'),
               'bad-shape': 'nogo 설정이 문자열 목록(또는 json 파일 경로)이 아니다 — 프록시를 닫는다(모든 요청 403). 규칙을 고친다',
               'bad-regex': 'nogo 에 맞출 수 없는 정규식이 있다 — 프록시를 닫는다(모든 요청 403). 규칙을 고친다'}[st]
        if st == 'missing':
            msg += ' — 프록시를 닫는다(모든 요청 403)'
        self.app.log(f'WARN {msg}')
        self.trace.emit('nogo.load', ok=False, why=st, n=n)

    def nogo_blocked(self):
        """nogo 에 걸려 막았다 — 경로는 안 남기고 NOGO_BLOCK_EVERY 초 묶음마다 막은 수만 (nogo.block)."""
        self._block_n += 1
        now = time.monotonic()
        if now - self._block_t >= self.NOGO_BLOCK_EVERY:
            self.trace.emit('nogo.block', ok=False, st=403, n=self._block_n)
            self._block_n, self._block_t = 0, now

    def is_nogo(self, path):
        """원래 경로 · 퍼센트 인코딩을 (여러 번) 푼 경로 · // 와 . .. 를 정리한 경로 — 어느 쪽이든 걸리면 막는다.
        대소문자도 가리지 않는다 (공개판 검토 H3 · L-a: /%61dmin/… · /ADMIN/… 이 대상까지 갔다)"""
        pats = self.nogo()
        if not pats:
            return False
        variants = nogo_variants(path)
        for r in pats:
            try:
                rx = re.compile(r, re.IGNORECASE)
            except re.error:
                return True       # 맞출 수 없는 규칙은 건너뛰지 않고 막는 쪽으로 (P01)
            if any(rx.search(v) for v in variants):
                return True
        return False

    # ── 화면 ───────────────────────────────────────────
    def page(self, req):
        f = WEB / 'atelier.html'
        etag, raw = self.app.cache.file(f)

        def produce():
            return raw.replace(b'"__AT_BOARD__"', json.dumps(self.board).encode())
        etag, body = self.app.cache.memo(('at-page', etag), self.board, produce)
        return req.cached(etag, body, 'text/html; charset=utf-8')

    def favicon(self, req):
        etag, body = self.app.cache.file(WEB / 'favicon.svg')
        return req.cached(etag, body, 'image/svg+xml')

    def _board(self, req):
        b = unquote(req.params['b'])
        if b != self.board:
            raise HttpError(404, 'board', {'board': self.board})
        return b

    def features(self):
        """어댑터가 붙인 주소 — 화면이 있는 것만 보인다 (보낸 편지함 · 캡처 · 보고서 · 메뉴)."""
        out = []
        for r in self.app.routes:
            if r.method == 'GET' and (r.pattern.startswith('/__x/') or r.module.endswith('.py')):
                out.append(re.sub(r'\{\w+\*?\}.*$', '', r.pattern))
        return sorted(set(out))

    def ui(self):
        s = self.s
        return {'states': list(self.states), 'title': str(s.get('title') or ''),
                'proxy': self.up_origin if self.proxy else '', 'labels': dict(s.get('labels') or {}),
                'scopes': list(s.get('scopes') or []), 'features': self.features(),
                'source': {'path': str(self.source or ''), 'ok': bool(self.source) and self._src_err is None,
                           'error': self._src_err or '', 'warn': self._src_warn or ''}}

    def data(self, req):
        b = self._board(req)
        self.sync_source()
        nogo = self.nogo()

        def produce():
            seq = self.app.bus.seq
            states = {cid: {'state': st['state'], 'by': st.get('by') or '', 'at': _local(st.get('at')), 'note': st.get('note') or ''}
                      for cid, st in self.store.card_states(b).items()}
            for cid, st in states.items():
                sn = self.snooze_of(b, cid, st)
                if sn:
                    st['snooze'] = sn
            props = {}
            for cid, p in self.store.proposals(b).items():
                p['votes'] = [dict(v, at=_local(v.get('at'))[5:16]) for v in latest_votes(p.get('votes'))]
                p['at'] = _local(p.get('at'))[:16]
                props[cid] = p
            cancels = {a['id']: {'at': to_local(a.get('done_at'), '%Y-%m-%d %H:%M:%S')}
                       for a in self.store.list_asks(status='cancelled')}
            return json.dumps({'ok': True, 'project': self.cfg.project, 'board': b, 'seq': seq,
                               'cards': self.store.cards(b), 'state': states, 'props': props, 'cancels': cancels,
                               'nogo': nogo, 'extra': self._extra, 'ui': self.ui()}, ensure_ascii=False)
        etag, body = self.app.cache.memo(('at-data', b), (self.app.bus.seq, self._src_ver, tuple(nogo), self._src_err, self._src_warn), produce)
        return req.cached(etag, body, 'application/json; charset=utf-8')

    # ── 검증 장부 (2026-11-04) ──────────────────────────
    def ledger_page(self, req):
        etag, raw = self.app.cache.file(WEB / 'ledger.html')
        etag, body = self.app.cache.memo(('ledger-page', etag), self.board,
                                         lambda: raw.replace(b'"__AT_BOARD__"', json.dumps(self.board).encode()))
        return req.cached(etag, body, 'text/html; charset=utf-8')

    def git_snapshot(self, items, max_age=3.0):
        """git 상태는 3초 동안 다시 쓴다 (작업 · 커밋 목록이 같을 때)."""
        branches = sorted({i['branch'] for i in items})
        commits = {}
        for i in items:
            if i.get('commit'):
                commits.setdefault(i['branch'], []).append(i['commit'])
        key = json.dumps([branches, commits], sort_keys=True)
        t, k, g = self._git
        if g is not None and k == key and time.time() - t < max_age:
            return g
        g = ledger_mod.git_state(self.repo, branches, commits) if self.repo else \
            {b: {'push': 'unknown'} for b in branches}
        self._git = (time.time(), key, g)
        return g

    def ledger_summary(self, b):
        items = self.store.work_items(b)
        s = ledger_mod.summarize(items, self.store.test_runs(b), self.git_snapshot(items), who=self.who)
        s.update(ok=True, board=b, project=self.cfg.project, repo=str(self.repo or ''), title=str(self.s.get('title') or ''),
                 seq=self.app.bus.seq, proxy=self.up_origin if self.proxy else '')
        return s

    def ledger_data(self, req):
        b = self._board(req)
        body = json.dumps(self.ledger_summary(b), ensure_ascii=False, sort_keys=True)
        import hashlib
        return req.cached('"lg-' + hashlib.sha256(body.encode()).hexdigest()[:16] + '"', body.encode(), 'application/json; charset=utf-8')

    def _who(self, req, body):
        return str(body.get('by') or (self.who if req.origin else 'claude'))[:40]

    def ledger_item(self, req):
        b = self._board(req)
        body = req.json()
        try:
            item, seq = self.store.put_work_item(b, {k: body.get(k) for k in ('branch', 'n', 'title', 'status', 'commit', 'url', 'note')},
                                                 self._who(req, body))
        except ValueError as e:
            raise HttpError(400, 'item', {'message': str(e)})
        self.app.bus.notify()
        return json_response({'ok': True, 'seq': seq, 'item': item})

    def ledger_test(self, req):
        b = self._board(req)
        body = req.json()
        try:
            rec, seq = self.store.add_test_run(b, {k: body.get(k) for k in ('item', 'kind', 'result', 'at', 'how', 'evidence', 'by')},
                                               self._who(req, body))
        except ValueError as e:
            raise HttpError(400, 'test', {'message': str(e)})
        self.app.bus.notify()
        return json_response({'ok': True, 'seq': seq, 'run': rec})

    def ledger_paste(self, req):
        b = self._board(req)
        body = req.json()
        branch = str(body.get('branch') or '').strip()
        if not branch:
            raise HttpError(400, 'branch')
        try:
            text = str(body.get('text') or '')
            if len(text) > ledger_mod.MAX_TEXT:                  # 자르지 않고 거절 — 잘린 뒤쪽 오류를 놓치지 않게 (2026-11-04 Codex 재검토)
                raise HttpError(413, 'too-long', {'saved': 0, 'message': f'글이 {ledger_mod.MAX_TEXT}자를 넘는다 — 나눠서 붙여 넣기'})
            runs, errs = ledger_mod.parse_paste(text, self.store.work_items(b), branch,
                                                today=body.get('today') or None, who=self.who)
        except ValueError as e:
            raise HttpError(400, 'today', {'message': str(e)})
        out = {'ok': True, 'runs': runs, 'errors': errs, 'saved': 0, 'saved_runs': []}
        if body.get('save') and errs:                       # 못 읽은 줄이 있으면 하나도 저장하지 않는다 (2026-11-04 Codex 지적)
            raise HttpError(409, 'paste-errors', {'runs': runs, 'errors': errs, 'saved': 0,
                                                  'message': f'못 읽은 줄 {len(errs)}개 — 고치거나 지우고 다시 저장'})
        if body.get('save') and runs:
            who = self._who(req, body)
            for r in runs:
                out['saved_runs'].append(self.store.add_test_run(b, dict(r, by=who), who)[0])
                out['saved'] += 1
            self.app.bus.notify()
        return json_response(out)

    # ── 사람이 바꾸기 (origin) ──────────────────────────
    def _card(self, req, b):
        cid = unquote(req.params['id'])[:200]
        if not cid.startswith('ops:') and cid not in {str(c.get('id')) for c in self.store.cards(b)}:
            raise HttpError(404, 'card', {'card': cid})
        return cid

    def post_state(self, req):
        b = self._board(req)
        cid = unquote(req.params['id'])[:200]
        body = req.json()
        raw_state = body.get('state')
        state = str(raw_state or '')
        if not raw_state or state not in self.states:             # state 칸이 없으면 「새로」 로 되돌리지 않고 거절한다 (A12)
            self.trace.emit('state.set', ok=False, st=400, why='no-state' if not raw_state else 'rejected')
            raise HttpError(400, 'state', {'allowed': list(self.states), 'error': 'state'})
        tok = req.headers.get('X-Devtools-Token', '')
        by_token = bool(tok) and hmac.compare_digest(tok, self.app.token) and not req.origin
        by = str(body.get('by') or 'kokbar')[:40] if by_token else '사람'
        note = str(body.get('note') or '')[:300]
        note_id = str(body.get('note_id') or '')[:80]
        try:
            if not (cid.startswith('ops:') or cid.startswith(link_mod.core_link.CARD_PREFIX)):
                self._card(req, b)                               # 원천에 없으면 404 (kq- 는 콕바 기록에 있을 때만 받은 칸 카드를 만든다)
            seq, dup = self.link.apply_state(cid, state, by, note, note_id, str(body.get('ask') or ''))
        except (LookupError, HttpError) as e:
            if isinstance(e, HttpError) and e.status != 404:
                raise
            self.trace.emit('state.set', ok=False, st=404, why='phantom')   # 없는 카드 — 유령 카드를 만들지 않는다 (A11)
            raise HttpError(404, 'card', {'card': cid})
        self.trace.emit('state.set', ok=True, st=200, why='dup' if dup else 'ok')
        st = self.store.card_states(b).get(cid) or {}
        return json_response({'ok': True, 'seq': seq, 'dup': dup,
                              'state': {'state': st.get('state') or state, 'by': st.get('by') or by, 'at': _local(st.get('at')),
                                        'note': st.get('note') if dup else note}})

    # ── 받은 칸 한 키 처리 (1.0.4) — 저장은 card_state 의 state · note 그대로 ──
    SNOOZE_RE = re.compile(r'^미룸 @(\d+)$')

    def snooze_of(self, b, cid, st):
        """미룬 카드면 'on'(조용함) · 'woke'(미룬 뒤 카드 · 짝 문의에 새 활동 — card.state 는 활동이 아니다) · 아니면 ''."""
        m = st['state'] == '보류' and self.SNOOZE_RE.match(st.get('note') or '')
        if not m:
            return ''
        ids = {cid}
        for ln in self.store.ask_links(b):
            if ln.get('card_id') == cid:
                ids.update(x for x in (ln.get('kokbar_ask'), ln.get('atelier_ask')) if x)
        ids.update(a['id'] for a in self.store.list_asks(card=cid) if a.get('board') in (None, '', b))
        since = int(m.group(1))
        while True:
            evs = self.store.events_since(since, limit=500)
            if any(e.get('ref_id') in ids and e.get('type') != 'card.state' and e.get('board') in (None, '', b) for e in evs):
                return 'woke'
            if len(evs) < 500:
                return 'on'
            since = evs[-1]['seq']

    TRIAGE = {'accept': '확인대기', 'reject': '완료', 'dup': '완료', 'snooze': '보류'}

    def post_triage(self, req):
        b = self._board(req)
        cid = unquote(req.params['id'])
        body = req.json()
        action = str(body.get('action') or '')
        if action not in self.TRIAGE or self.TRIAGE[action] not in self.states:
            self.trace.emit('triage.set', ok=False, st=400, why='action')
            raise HttpError(400, 'action', {'allowed': list(self.TRIAGE), 'error': 'action'})
        if action == 'accept':
            note = '수락'
        elif action == 'reject':
            reason = ' '.join(str(body.get('reason') or '').split())[:200]
            note = '거절: ' + reason if reason else '거절'
        elif action == 'dup':
            target = str(body.get('target') or '').strip()
            if len(target) > 200:
                self.trace.emit('triage.set', ok=False, st=400, why='target')
                raise HttpError(400, 'target', {'error': 'target'})
            if not target or target == cid or target not in {str(c.get('id')) for c in self.store.cards(b)}:
                self.trace.emit('triage.set', ok=False, st=400, why='target')
                raise HttpError(400, 'target', {'error': 'target'})
            note = '중복: ' + target
        else:
            note = f'미룸 @{self.store.last_seq()}'
        card = next((c for c in self.store.cards(b) if str(c.get('id')) == cid), None) if len(cid) <= 200 else None
        if not card:
            self.trace.emit('triage.set', ok=False, st=404, why='phantom')
            raise HttpError(404, 'card', {'card': cid[:200]})
        if not card.get('inbox'):                                  # 받은 칸 카드만 — 결함 · 결정으로 올린 카드는 상태 목록으로
            self.trace.emit('triage.set', ok=False, st=400, why='not-inbox')
            raise HttpError(400, 'not-inbox', {'error': 'not-inbox'})
        try:
            seq, _ = self.link.apply_state(cid, self.TRIAGE[action], '사람', note[:300])
        except (LookupError, HttpError) as e:
            if isinstance(e, HttpError) and e.status != 404:
                raise
            self.trace.emit('triage.set', ok=False, st=404, why='phantom')
            raise HttpError(404, 'card', {'card': cid})
        self.trace.emit('triage.set', ok=True, st=200, why=action)
        st = self.store.card_states(b).get(cid) or {}
        sn = self.snooze_of(b, cid, st) if st else ''
        return json_response({'ok': True, 'seq': seq, 'state': dict(
            {'state': st.get('state'), 'by': st.get('by') or '사람', 'at': _local(st.get('at')), 'note': st.get('note') or ''},
            **({'snooze': sn} if sn else {}))})

    def post_promote(self, req):
        """받은 칸 카드 kq-<문의> → 결함 · 결정 카드 (kb card from-ask 와 같은 모양)."""
        b = self._board(req)
        cid = unquote(req.params['id'])[:200]
        type_ = str(req.json().get('type') or 'defect')
        if type_ not in link_mod.core_link.CARD_TYPES:
            raise HttpError(400, 'type', {'allowed': list(link_mod.core_link.CARD_TYPES)})
        if not cid.startswith(link_mod.core_link.CARD_PREFIX):
            raise HttpError(400, 'card', {'message': '받은 칸 카드(kq-…)만'})
        kid = cid[len(link_mod.core_link.CARD_PREFIX):]
        lk = self.link
        a = next((x for x in lk.asks if x['id'] == kid), None) if lk.kb.get('dir') else None
        if not a and lk.kb.get('dir') and lk.kb.get('state') != 'mismatch':
            a = link_mod.core_link.read_kokbar_ask(lk.kb['dir'], kid)
        cur = next((c for c in self.store.cards(b) if str(c.get('id')) == cid), None)
        if a:
            card = link_mod.kokbar_card(a, type_)
        elif cur:
            card = dict(cur, kind='real', type=type_, inbox=False, group='콕바 문의', status='ask' if type_ == 'decision' else 'open')
        else:
            raise HttpError(404, 'card', {'card': cid})
        _, seq = self.store.put_card(b, card, '사람' if req.origin else 'kb')
        if not self.link.save_pair(kid, cid):            # 짝은 이미 있을 수 있다(Conflict=됐다). 저장소 오류는 삼키지 않는다 (P04)
            self.app.bus.notify()
            raise HttpError(503, 'pair-save', {'message': '카드는 만들었지만 문의와 짝을 못 저장했다 — 다시 누르면 이어서 한다', 'card': cid})
        self.app.bus.notify()
        return json_response({'ok': True, 'seq': seq, 'card': card})

    def post_choose(self, req):
        b = self._board(req)
        cid = self._card(req, b)
        key = str(req.json().get('key') or '')[:KEY_MAX]
        p = self.store.proposals(b).get(cid)
        if not p:
            raise HttpError(404, 'proposal')
        if key not in [str(o.get('key')) for o in p.get('options') or []]:
            raise HttpError(400, 'key')
        seqs = [self.store.choose_proposal(b, cid, key, '사람'),
                self.store.set_card_state(b, cid, '처리중', '사람', f'제안 {key} 로 진행')]
        self.app.bus.notify()
        return json_response({'ok': True, 'seqs': seqs, 'chosen': key})

    def post_cancel(self, req):
        self._board(req)
        body = req.json()
        aid = str(body.get('ask') or '')
        if not ASK_ID.match(aid):
            raise HttpError(400, 'ask')
        no = body.get('no')
        a, seq = self.store.cancel(aid, '사람', f'no={no}' if no not in (None, '') else '')
        self.app.bus.notify()
        return json_response({'ok': True, 'seq': seq, 'at': to_local(a.get('done_at'), '%Y-%m-%d %H:%M:%S')})

    # ── 세션 쪽 (token) ─────────────────────────────────
    def post_proposal(self, req):
        b = self._board(req)
        body = req.json()
        card = str(body.get('card') or '')
        if card not in {str(c.get('id')) for c in self.store.cards(b)}:
            raise HttpError(404, 'card', {'card': card})
        try:
            seqs = put_proposal(self.store, b, card, body.get('proposal'), by=str(body.get('by') or '세션')[:40])
        except ValueError as e:
            raise HttpError(400, 'proposal', {'message': str(e)})
        self.app.bus.notify()
        return json_response({'ok': True, 'seqs': seqs})

    def post_votes(self, req):
        b = self._board(req)
        body = req.json()
        votes = body.get('votes')
        if not isinstance(votes, list) or not votes:
            raise HttpError(400, 'votes')
        try:
            seqs = put_votes(self.store, b, str(body.get('card') or ''), votes)
        except LookupError as e:
            raise HttpError(404, 'proposal', {'message': str(e)})
        except ValueError as e:
            raise HttpError(400, 'votes', {'message': str(e)})
        self.app.bus.notify()
        return json_response({'ok': True, 'seqs': seqs})

    def post_import(self, req):
        b = self._board(req)
        f = req.json().get('file')
        title = str(self.s.get('title') or b)
        if f and self.source and _same_file(self.cfg.resolve(f), self.source):
            f = None                                         # 원천 그 파일 — 그냥 다시 읽기
        if f and self.source:
            # 원천이 따로 있으면 다른 파일을 섞지 않는다 (2026-12-04 C19 — 원천 감시가 곧 덮고, 지운 카드 규칙과도 어긋난다)
            raise HttpError(400, 'source', {'message': f'[atelier] source({self.source.name}) 가 있다 — 다른 파일은 넣지 않는다'})
        if f:
            try:
                changed, total = import_source(self.store, b, self.cfg.resolve(f), title=title)
            except (OSError, ValueError) as e:
                raise HttpError(400, 'source', {'message': str(e)})
            self.app.bus.notify()
        else:
            if not self.source:
                raise HttpError(400, 'source', {'message': '[atelier] source 가 없다'})
            changed = self.sync_source(force=True)
            total = len(self.store.cards(b))
        return json_response({'ok': True, 'changed': changed, 'total': total, 'board': b})

    # ── 프록시 ─────────────────────────────────────────
    def own_origins(self, req):
        host = req.headers.get('Host', '')
        return {f'http://{host}'} | set(o for p in self.app.ports for o in self.cfg.own_origins(p))

    def proxy_request(self, req):
        h = req.h
        method = req.method
        path_q = h.path
        path = req.path
        site = (req.headers.get('Sec-Fetch-Site') or '').lower()
        if site in ('cross-site', 'same-site'):
            raise HttpError(403, 'cross-site')
        prob = self.nogo_problem()
        if prob:      # nogo 를 믿을 수 없으면 프록시 전체를 닫는다 (P01)
            self.nogo_blocked()
            raise HttpError(403, 'nogo-' + prob, {'message': f'nogo 규칙을 쓸 수 없다({prob}) — kb doctor 로 확인'})
        if method not in ('GET', 'HEAD'):
            if req.origin not in self.own_origins(req):
                raise HttpError(403, 'origin')
        elif self.is_nogo(path) or self.is_nogo(path_q):   # 푼 경로 · 대상에 그대로 가는 원래 경로 둘 다
            body = (f'<!doctype html><meta charset="utf-8"><body style="font:15px system-ui;padding:40px;color:#b42318">'
                    f'Atelier 가 막은 주소 — {_html(path)}<br>열기만 해도 DB 를 쓰는 GET 이다 (nogo). 확인이 필요하면 앱에서 직접 연다.</body>')
            self.nogo_blocked()
            return Response(403, body, 'text/html; charset=utf-8')
        body = req.body() if method not in ('GET', 'HEAD') else None
        mine = self.own_origins(req)
        hd = {}
        for k, v in req.headers.items():
            lk = k.lower()
            if lk in HOP:
                continue
            if lk in ('origin', 'referer'):
                for o in mine:
                    v = v.replace(o, self.up_origin)
            hd[k] = v
        hd['Host'] = self.proxy.netloc
        hd['Accept-Encoding'] = 'identity'
        u = self.proxy
        conn_cls = http.client.HTTPSConnection if u.scheme == 'https' else http.client.HTTPConnection
        try:
            c = conn_cls(u.hostname, u.port, timeout=60)
            c.request(method, path_q, body=body, headers=hd)
            r = c.getresponse()
            data = r.read()
            c.close()
        except (OSError, http.client.HTTPException) as e:
            self.trace.emit('proxy.fail', ok=False, st=502, why='refused' if isinstance(e, ConnectionRefusedError) else (trace_mod.why_word(e.__class__.__name__) or 'error'))
            self.app.log(f'PROXY 502 {e.__class__.__name__}')        # 경로 · 값은 안 적는다 (A14)
            return Response(502, f'앱({self.up_origin})에 닿지 못했다: {e.__class__.__name__}', 'text/plain; charset=utf-8')
        if r.status >= 500:
            self.trace.emit('proxy.fail', ok=False, st=r.status, why='upstream')
        ctype = r.getheader('Content-Type', '') or 'application/octet-stream'
        if TEXTISH.search(ctype):
            for o in self.up_origins:
                data = data.replace(o.encode(), b'').replace(o.replace('/', '\\/').encode(), b'')
        h.send_response(r.status)
        for k, v in r.getheaders():
            lk = k.lower()
            if lk in DROP_RESP:
                continue
            if lk == 'location':
                for o in self.up_origins:
                    v = v.replace(o, '')
            h.send_header(k, v)
        h.send_header('Content-Length', str(len(data)))
        h.end_headers()
        if method != 'HEAD':
            h.wfile.write(data)
        return None


def _rx_ok(r):
    try:
        re.compile(r, re.IGNORECASE)
        return True
    except (re.error, RecursionError, OverflowError):
        return False


def nogo_variants(path):
    """nogo 에 맞춰 볼 경로들 — 원래 · 퍼센트 인코딩을 세 번까지 푼 것 · 각각 // 를 합치고 . .. 를 정리한 것 (공개판에서 옮김)."""
    path = str(path or '').split('?', 1)[0].split('#', 1)[0]
    out, cur = [path], path
    for _ in range(3):
        nxt = unquote(cur)
        if nxt == cur:
            break
        out.append(nxt)
        cur = nxt
    more = []
    for v in out:
        v2 = re.sub(r'/{2,}', '/', v.replace('\\', '/'))
        n = posixpath.normpath(v2) if v2 else v2
        if v2.endswith('/') and not n.endswith('/'):
            n += '/'
        more += [v2, n if n.startswith('/') else '/' + n]
    return list(dict.fromkeys(out + more))


META_VALUES_MAX = 16_000


def meta_event(board, changed, extra):
    """board.meta 사건 본문 — {board, changed:[칸], values:{칸: 새 값}}. 새 값이 크면(16KB 넘음) values 를 빼고
    화면이 /__at/boards/{b}/data 를 다시 받는다 (원장에 큰 메뉴 · 보고서가 쌓이지 않게)."""
    out = {'board': board, 'changed': list(changed)}
    vals = {k: extra.get(k) for k in changed}
    if len(json.dumps(vals, ensure_ascii=False)) <= META_VALUES_MAX:
        out['values'] = vals
    return out


def _same_file(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def _local(ts):
    """UTC(…Z) → 로컬 「YYYY-MM-DD HH:MM:SS」. 옛 값(로컬 · 연도 없음)은 그대로."""
    return to_local(ts, '%Y-%m-%d %H:%M:%S') or str(ts or '')


def _html(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


__all__ = ['register', 'load_source', 'import_source', 'put_proposal', 'put_votes', 'latest_votes']


def _version():
    try:
        return (HERE / 'VERSION').read_text(encoding='utf-8').strip()
    except OSError:
        return ''


SHARED_FIT = re.compile(rb"location\.pathname")


def trace_mod_html():
    """콕바 일꾼이 만든 trace.html 이 있고 자료 주소를 `location.pathname` 기준으로 잡으면 그 바이트 (아니면 None → Atelier 자체 화면).
    환경변수 DEVTOOLS_TRACE_HTML 이 있으면 그 파일 (시험용)."""
    import os
    p = os.environ.get('DEVTOOLS_TRACE_HTML')
    path = Path(p) if p else HERE.parent / 'kokbar' / 'server' / 'kokbar_server' / 'trace.html'
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    return raw if SHARED_FIT.search(raw) else None


TOGGLE = """<script>(function(){var on=new URLSearchParams(location.search).get('with')==='kokbar',f=window.fetch;
if(f)window.fetch=function(u,o){if(on&&typeof u==='string'&&u.indexOf('/__at/trace/data')>=0&&u.indexOf('with=')<0)u+=(u.indexOf('?')<0?'?':'&')+'with=kokbar';return f.call(this,u,o)};
addEventListener('DOMContentLoaded',function(){var l=document.createElement('label'),c=document.createElement('input');
l.style.cssText='position:fixed;right:8px;bottom:8px;z-index:9;background:#fff;border:1px solid #ccc;border-radius:6px;padding:4px 8px;font:13px system-ui;color:#222';
c.type='checkbox';c.checked=on;c.onchange=function(){var q=new URLSearchParams(location.search);if(c.checked)q.set('with','kokbar');else q.delete('with');location.search=q.toString()};
l.appendChild(c);l.appendChild(document.createTextNode(' 콕바 기록 같이 보기'));document.body.appendChild(l)})})();</script>""".encode('utf-8')


def inject_toggle(raw):
    if '콕바 기록 같이 보기'.encode() in raw:               # 화면에 이미 토글이 있으면 덧붙이지 않는다
        return raw
    m = re.search(rb'<head[^>]*>', raw, re.I)
    if m:
        return raw[:m.end()] + TOGGLE + raw[m.end():]
    m = re.search(rb'<html[^>]*>', raw, re.I) or re.search(rb'<!doctype[^>]*>', raw, re.I)
    return raw[:m.end()] + TOGGLE + raw[m.end():] if m else TOGGLE + raw


def ledger_repo(cfg):
    """검증 장부가 볼 git 저장소 — [atelier] repo (.devtools 기준), 없으면 .devtools 의 윗 폴더."""
    s = cfg.section('atelier')
    p = cfg.resolve(s["repo"]) if s.get("repo") else cfg.root
    return Path(p) if p else None
