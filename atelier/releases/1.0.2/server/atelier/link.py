"""콕바 ↔ Atelier 연동 일꾼 — Atelier 서버 안 스레드 하나 (2026-12-04, 설계 .tmp/forge-suite/a2-link.md 4 · 5번).

한 차례(tick, 1초 — 환경변수 DEVTOOLS_LINK_TICK)마다:
  1. 찾기   [atelier.link] kokbar → config.find_kokbar → <문의 폴더>/.run/kokbar.json(pid 살아 있을 때) → GET /ping?n=
            상태 off(끔 · 못 찾음) · down(꺼짐) · up · mismatch(project 다름 — 넘기기 멈춤 · 짝 파일 안 씀)
            판 compat: ok · old(ping 에 caps 없음 = link 이전 수신기, v1 기본만) · new(link 가 이쪽보다 큼). 바뀌면 사건 link.state
  2. 따라가기 켜져 있으면 수신기 GET /events?since 를 따라가 깨고, 내용은 같은 폴더의 asks.md · notes.jsonl 을 읽기만 한다
            (꺼져 있어도 같은 파일을 mtime 으로 본다 — 두 모드가 같은 길이라 c-4 · c-7 이 같은 결과)
  3. 받은 칸  auto_cards 규칙에 맞는 새 콕바 문의 → 카드 kq-<문의 id> (kind inbox — 결함 · 결정 수에 안 셈, 상태 없음 = 새로) + 짝
            처음 켤 때 이미 있던 기록은 올리지 않는다(data/link-cursor.json). Atelier 가 넘긴 문의(출처가 이 포트 · 짝 있음)와 [취소 · 완료 · 나중에 · 이어서 id] 는 뺀다
  4. 답     짝이 있는 문의의 새 답 → 사건 note.linked {note, kokbar_ask, atelier_ask, card} 한 번(다시 켜도). 완료 · 안 함이면 Atelier 문의도 끝냄,
            asks.md 의 [x] 도 같은 뜻
  5. 넘기기  대기열(link_outbox kind 'ask') — 켜져 있고(up) project 같을 때만 POST /ask {text, url, kind, images, cid = Atelier 문의 id}
            Origin = 이 Atelier 출처. 성공 → 짝(ask.linked) · done. 403 · 5xx · 끊김 → 1 · 2 · 4 … 60초 뒤 다시. 400 · 413 → 끝(last_error)
  6. 짝 파일  <문의 폴더>/card-links.json {콕바 문의 id: {card, state, title, at}} — 바꿔치기. Atelier 가 콕바 폴더에 쓰는 유일한 파일
  7. 받은 쪽지 .devtools/data/link-inbox.jsonl (hook atelier_hub.py 가 Atelier 꺼진 동안 남김) — 같은 flock 안에서 읽고 note_id 로 한 번 적용, 적용한 줄은 지운다

「한 번만」 기록은 대기열 표(link_outbox)에 kind 'once' · id 'note-<note_id>' · 'nl-<답 id>' 로 남긴다 (두 저장소 같음, 끝난 줄이라 대기 수에 안 셈).
"""
import base64
import fcntl
import hashlib
import http.client
import json
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

from devhub import asks_md
from devhub import config as config_mod
from devhub import link as core_link
from devhub.store import Conflict, StoreError, now_utc, to_local

CARD_LINKS = 'card-links.json'
INBOX = 'link-inbox.jsonl'
CURSOR = 'link-cursor.json'
CTRL = re.compile(r'^(?:\[카드 [^\]]+\]\s*)?\[(?:완료|나중에|취소|이어서) [0-9A-Za-z-]+\]')
CARD_REF = re.compile(r'^\[카드 ([^\]]+)\]')
ORIGIN_LINE = re.compile(r'^출처:\s*(.*)$', re.M)
HOSTPORT = re.compile(r'([A-Za-z0-9.\-\[\]:]+:\d{1,5})\s*$')
END_KINDS = ('완료', '안 함')
PERMANENT = (400, 404, 413)
MAX_IMAGES_BYTES = 18 * 1024 * 1024


def tick_seconds():
    try:
        return max(0.05, float(os.environ.get('DEVTOOLS_LINK_TICK') or 1.0))
    except ValueError:
        return 1.0


def _ver(p):
    try:
        st = os.stat(p)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def origin_of(ask):
    """asks.md 한 건의 「출처:」 줄 → 'host:port' (없으면 '')."""
    m = ORIGIN_LINE.search(ask.get('raw') or '')
    if not m:
        return ''
    h = HOSTPORT.search(m.group(1).strip())
    return h.group(1).lower() if h else ''


def pins_text(ask):
    """짚은 곳 → 글 목록 (한 곳 = 선택자 · 크기 · 메모 줄을 줄 바꿈으로). 화면이 <pre> 로 그대로 보인다."""
    out = []
    for p in ask.get('pins') or []:
        out.append('\n'.join(str(x) for x in p) if isinstance(p, (list, tuple)) else str(p))
    return out


def kokbar_card(ask, type_='defect', inbox=False):
    """core link.card_from_ask + kokbar.pins 를 수 대신 글 목록으로."""
    card = core_link.card_from_ask(ask, type_, inbox=inbox)
    card['kokbar']['pins'] = pins_text(ask)
    return card


def project_mismatch(want, got):
    """수신기 atelier_probe 와 같은 규칙 — 정확히 같아야 같은 프로젝트. 다르면 이유(why), 같으면 ''.
    한쪽만 비면 'project-empty' (검토 B1: 빈 쪽을 건너뛰면 Atelier 는 up, 수신기는 안 믿어 403 이 끝없이 돈다)."""
    want, got = str(want or ''), str(got or '')
    if want == got:
        return ''
    if not want or not got:
        return 'project-empty'
    return f'project {got}'


def write_atomic(path, obj, mode=0o644):
    path = Path(path)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.{secrets.token_hex(3)}.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class Link:
    def __init__(self, at):
        self.at = at
        self.app = at.app
        self.cfg = at.cfg
        self.store = at.store
        self.board = at.board
        lk = self.cfg.link
        self.mode = str(lk.get('kokbar') or 'auto')
        self.auto_cards = str(lk.get('auto_cards') or 'inbox')
        self.data = Path(self.cfg.data_dir)
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.kb = {'state': 'off', 'why': 'not-yet', 'version': '', 'port': None, 'project': '', 'dir': '', 'compat': 'ok',
                   'link': None, 'caps': [], 'since': now_utc()}
        self._found = None
        self._files = {}
        self._ev_last = None
        self.asks = []                 # 콕바 문의 (asks.md 차례 = 오래된 것부터)
        self.notes = []                # 콕바 답 (notes.jsonl 차례)
        self.notes_ver = 0
        self._seen_notes = set()
        self._links_sig = None
        self._links_seq = None
        self._thread = None

    @property
    def enabled(self):
        return self.mode != 'off'

    # ── 바깥에 보이는 것 ─────────────────────────────────
    def own_port(self):
        return (self.app.ports or [self.cfg.port])[0]

    def own_origin(self):
        return f'http://127.0.0.1:{self.own_port()}'

    def kokbar_brief(self):
        k = self.kb
        return {'state': k['state'], 'version': k['version'], 'port': k['port'], 'compat': k['compat'], 'why': k['why']}

    def status(self):
        k = dict(self.kb)
        try:
            queue = sum(1 for r in self.store.outbox_list() if r['kind'] == 'ask')
        except StoreError:
            queue = None
        inbox_cards = sum(1 for c in self.store.cards(self.board) if str(c.get('id', '')).startswith(core_link.CARD_PREFIX) and c.get('inbox'))
        act = f'http://127.0.0.1:{k["port"]}/activity' if k['state'] == 'up' and 'activity' in (k['caps'] or []) else ''
        return {'ok': True, 'link': core_link.LINK, 'board': self.board, 'project': self.cfg.project, 'mode': self.mode,
                'auto_cards': self.auto_cards, 'kokbar': k, 'queue': queue, 'inbox_cards': inbox_cards,
                'activity_url': act, 'inbox_url': f'http://127.0.0.1:{k["port"]}/inbox' if k['state'] == 'up' else ''}

    # ── 스레드 ──────────────────────────────────────────
    def start(self):
        if self._thread:
            return

        def loop():
            every = tick_seconds()
            while not self.app.stopping:
                try:
                    self.tick()
                except Exception as e:   # noqa: BLE001 — 연동이 실패해도 Atelier 는 돈다
                    if self.app.stopping:
                        break
                    sys.stderr.write(f'atelier 연동 오류: {e!r}\n')
                self.wake.wait(every)
                self.wake.clear()
        self._thread = threading.Thread(target=loop, name='atelier-link', daemon=True)
        self._thread.start()

    def poke(self):
        self.wake.set()

    def tick(self):
        if self.app.stopping:
            return
        with self.lock:
            self.locate()
            if self.kb['dir'] and self.kb['state'] in ('up', 'down'):
                self.follow_events()
                self.sync_files()
            self.flush_outbox()
            self.apply_inbox()
            if self.kb['dir'] and self.kb['state'] in ('up', 'down'):
                self.write_card_links()

    # ── 1. 찾기 ─────────────────────────────────────────
    def _set(self, **kw):
        old = self.kokbar_brief()
        self.kb.update(kw)
        new = self.kokbar_brief()
        if new != old:
            self.kb['since'] = now_utc()
            try:
                self.store.emit('link.state', 'link', {'kokbar': new, 'queue': self.store.outbox_count()}, 'link', 'kokbar', self.board)
                self.app.bus.notify()
            except StoreError:
                pass
            self.app.log(f'LINK 콕바 {new["state"]}' + (f' · {new["why"]}' if new['why'] else '') +
                         (f' · 판 {new["version"]} ({new["compat"]})' if new['version'] else ''))

    def locate(self):
        if not self.enabled:
            return self._set(state='off', why='off', dir='', port=None, version='', compat='ok')
        try:
            f = config_mod.find_kokbar(self.cfg)
        except Exception as e:   # noqa: BLE001 — 깨진 kokbar.toml
            return self._set(state='off', why=f'config: {e.__class__.__name__}', dir='', port=None)
        if not f.get('dir'):
            return self._set(state='off', why='not-found', dir='', port=None, version='', compat='ok')
        d = Path(f['dir'])
        self.kb['dir'] = str(d)
        self._found = f
        want = self.cfg.project or ''
        run = core_link.read_run(d / '.run' / 'kokbar.json')
        hint = str((run.get('project') if run else f.get('project')) or '')   # 실행 파일이 있으면 그 값(빈 값도 그대로), 없으면 kokbar.toml
        bad = project_mismatch(want, hint)
        if bad:
            return self._set(state='mismatch', why=bad, project=hint, port=(run or {}).get('port') or f.get('port'))
        port = (run or {}).get('port') or f.get('port')
        if not port:
            return self._set(state='down', why='no-run', port=None, project=hint)
        ping = self._get(int(port), '/ping?n=' + secrets.token_hex(6), timeout=1.0, origin=False)
        if not isinstance(ping, dict) or ping.get('tool') != 'kokbar':
            return self._set(state='down', why='no-answer' if ping is None else 'not-kokbar', port=int(port), project=hint)
        if run and run.get('nonce') and ping.get('nonce') and ping['nonce'] != run['nonce']:
            return self._set(state='down', why='stale-run', port=int(port), project=hint)
        pp = str(ping.get('project') or '')
        bad = project_mismatch(want, pp)
        if bad:
            return self._set(state='mismatch', why=bad, port=int(port), project=pp, version=str(ping.get('server') or ''))
        caps = ping.get('caps')
        lk = ping.get('link', (run or {}).get('link'))
        if not isinstance(caps, list):
            compat = 'old'
        elif isinstance(lk, int) and not isinstance(lk, bool) and lk > core_link.LINK:
            compat = 'new'
        else:
            compat = 'ok'
        if isinstance(caps, list) and ping.get('atelier') is False:
            # 수신기가 이 Atelier 를 안 믿는다(atelier_probe 실패 · link=off) — Atelier 출처가 허용 목록에 없어 넘기면 403.
            # 넘기기 · 받은 칸 · 짝 파일을 멈추고 기다린다. 수신기는 2초마다 다시 본다 — 켤 때 잠깐 이 상태일 수 있다
            return self._set(state='mismatch', why='not-trusted', port=int(port), project=pp, version=str(ping.get('server') or ''),
                             compat=compat, link=lk, caps=caps)
        self._set(state='up', why='', port=int(port), project=pp, version=str(ping.get('server') or ''), compat=compat,
                  link=lk, caps=caps if isinstance(caps, list) else [])

    # ── HTTP (수신기 쪽) ────────────────────────────────
    def _request(self, port, method, path, body=None, timeout=3.0, origin=True):
        h = {'Host': f'127.0.0.1:{port}'}
        if origin:
            h['Origin'] = self.own_origin()
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            h['Content-Type'] = 'text/plain'
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
        try:
            c.request(method, path, body=data, headers=h)
            r = c.getresponse()
            raw = r.read(4 * 1024 * 1024)
            return r.status, raw
        finally:
            c.close()

    def _get(self, port, path, timeout=2.0, origin=True):
        try:
            st, raw = self._request(port, 'GET', path, timeout=timeout, origin=origin)
            return json.loads(raw) if st == 200 else None
        except (OSError, ValueError, http.client.HTTPException):
            return None

    # ── 2. 따라가기 ─────────────────────────────────────
    def follow_events(self):
        """켜져 있으면 수신기 /events?since 를 따라간다 — 새 사건이 있으면 파일을 바로 다시 읽게 표시만 (내용은 파일에서)."""
        if self.kb['state'] != 'up' or self.kb['compat'] == 'old':
            return
        since = self._ev_last if self._ev_last is not None else ''
        d = self._get(self.kb['port'], '/events' + (f'?since={since}' if since != '' else ''))
        if not isinstance(d, dict) or not isinstance(d.get('last'), int):
            return
        if self._ev_last is not None and (d['last'] != self._ev_last or d.get('events')):
            self._files.pop('asks', None)
            self._files.pop('notes', None)
        self._ev_last = d['last']

    def notes_path(self):
        d = Path(self.kb['dir'])
        f = self._found or {}
        if f.get('toml'):
            try:
                raw = config_mod._kokbar_toml_raw(f['toml'])
                say = raw.get('say') if isinstance(raw.get('say'), dict) else {}
                if say.get('notes'):
                    return (Path(f['toml']).parent / Path(str(say['notes'])).expanduser()).resolve()
            except Exception:   # noqa: BLE001
                pass
        return d / 'notes.jsonl'

    def sync_files(self, force=False):
        d = Path(self.kb['dir'])
        pa, pn = d / 'asks.md', self.notes_path()
        va, vn = _ver(pa), _ver(pn)
        if force or 'asks' not in self._files or va != self._files['asks']:
            try:
                text = pa.read_text(encoding='utf-8') if va else ''
            except (OSError, UnicodeDecodeError):
                text = None
            if text is not None:
                items = asks_md.parse_asks(text)
                self._files['asks'] = va
                self.on_asks(items, d)
        if force or 'notes' not in self._files or vn != self._files['notes']:
            rows = []
            try:
                raw = pn.read_text(encoding='utf-8') if vn else ''
            except (OSError, UnicodeDecodeError):
                raw = None
            if raw is not None:
                for ln in raw.split('\n'):
                    try:
                        r = json.loads(ln)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and r.get('id'):
                        rows.append(r)
                self._files['notes'] = vn
                self.on_notes(rows)

    # ── 3. 받은 칸 ──────────────────────────────────────
    def _cursor(self):
        try:
            c = json.loads((self.data / CURSOR).read_text(encoding='utf-8'))
            return c if isinstance(c, dict) else None
        except (OSError, ValueError):
            return None

    def _save_cursor(self, d, items):
        last = items[-1] if items else None
        try:
            write_atomic(self.data / CURSOR, {'dir': str(d), 'last': last['id'] if last else '', 'at': last['at'] if last else ''}, 0o600)
        except OSError as e:
            sys.stderr.write(f'연동 커서를 못 썼다: {e!r}\n')

    def from_me(self, ask):
        o = origin_of(ask)
        p = str(self.own_port())
        if o and o.rsplit(':', 1)[-1] == p and o.rsplit(':', 1)[0] in ('127.0.0.1', 'localhost', '[::1]'):
            return True
        ln = self.store.ask_link(self.board, kokbar=ask['id'])
        return bool(ln and ln.get('atelier_ask'))

    def wants_card(self, ask):
        if self.auto_cards == 'off' or CTRL.match(ask.get('request') or ''):
            return False
        k = ask.get('kind') or ''
        if self.auto_cards == 'request':
            return k == '요청'
        if self.auto_cards == 'inbox':
            return k != '답변'
        return True

    def on_asks(self, items, d):
        cur = self._cursor()
        if cur is None or cur.get('dir') != str(d):
            new = []                                   # 처음 — 지금 있는 기록은 올리지 않는다
        else:
            ids = [x['id'] for x in items]
            last = cur.get('last') or ''
            if not last:
                new = items
            elif last in ids:
                new = items[ids.index(last) + 1:]
            else:
                new = [x for x in items if x['at'] > (cur.get('at') or '')]
        by_id = {x['id']: x for x in items}
        self.asks = items
        changed = False
        for x in new:
            if self.from_me(x) or not self.wants_card(x):
                continue
            if self.store.ask_link(self.board, kokbar=x['id']):
                continue
            changed |= self.make_inbox_card(x)
        # 이미 짝이 있는 것 — 카드의 콕바 칸(끝남 · 사진 수) 새로 · Atelier 문의 끝내기
        for ln in self.store.ask_links(self.board):
            x = by_id.get(ln.get('kokbar_ask') or '')
            if not x:
                continue
            if ln.get('card_id'):
                changed |= self.refresh_card(ln['card_id'], x)
            if ln.get('atelier_ask') and x.get('done'):
                changed |= self.end_atelier_ask(ln['atelier_ask'], x.get('result') or '콕바에서 끝남', True)
        self._save_cursor(d, items)
        if changed:
            self.app.bus.notify()

    def make_inbox_card(self, ask):
        card = kokbar_card(ask, inbox=True)
        have = {str(c.get('id')) for c in self.store.cards(self.board)}
        if card['id'] not in have:
            self.store.put_card(self.board, card, 'link')
        try:
            self.store.link_ask(self.board, kokbar=ask['id'], card=card['id'], by='link')
        except Conflict as e:
            self.app.log(f'WARN 짝을 못 묶었다: {e}')
        self._files.pop('notes', None)
        return True

    def refresh_card(self, card_id, ask):
        cur = next((c for c in self.store.cards(self.board) if str(c.get('id')) == card_id), None)
        if not cur or not isinstance(cur.get('kokbar'), dict):
            return False
        kb = kokbar_card(ask, inbox=True)['kokbar']
        if cur['kokbar'] == kb:
            return False
        changed, _ = self.store.put_card(self.board, dict(cur, kokbar=kb), 'link')
        return bool(changed)

    def end_atelier_ask(self, aid, text, done):
        a = self.store.get_ask(aid)
        if not a or a['status'] in ('done', 'cancelled'):
            return False
        if not done and (a.get('result') or '') == text:
            return False
        self.store.set_result(aid, 'kokbar', str(text)[:2000], done=done)
        return True

    # ── 4. 답 ───────────────────────────────────────────
    def once(self, key):
        """처음이면 True (그리고 적어 둔다). 다시 켜도 같은 열쇠는 False."""
        row, seq = self.store.outbox_add('once', {}, id=key)
        if seq is None:
            return False
        self.store.outbox_done(key)
        return True

    def seen(self, key):
        r = self.store.outbox_get(key)
        return bool(r)

    def on_notes(self, rows):
        self.notes = rows
        self.notes_ver += 1
        links = self.store.ask_links(self.board)
        by_k = {ln['kokbar_ask']: ln for ln in links if ln.get('kokbar_ask')}
        changed = False
        for r in rows:
            nid = str(r['id'])
            if nid in self._seen_notes:
                continue
            ln = by_k.get(str(r.get('ask') or ''))
            if not ln:
                continue                                   # 짝이 생기면 그때 (다음 차례에 다시 본다)
            self._seen_notes.add(nid)
            if not self.once('nl-' + nid):
                continue
            self.store.emit('note.linked', 'kokbar', {'note': r, 'kokbar_ask': ln['kokbar_ask'], 'atelier_ask': ln.get('atelier_ask'),
                                                       'card': ln.get('card_id') or r.get('card') or None}, 'ask',
                            ln.get('atelier_ask') or ln['kokbar_ask'], self.board)
            changed = True
            if ln.get('atelier_ask'):
                k = r.get('kind')
                if k in END_KINDS:
                    self.end_atelier_ask(ln['atelier_ask'], r.get('text') or k, True)
                elif k == '질문':
                    self.end_atelier_ask(ln['atelier_ask'], r.get('text') or '', False)
        if changed:
            self.app.bus.notify()

    def find_ask(self, kid):
        """콕바 문의 한 건 (읽은 것 → 없으면 asks.md 를 다시). mismatch · 못 찾음이면 None."""
        if not self.kb.get('dir') or self.kb.get('state') in ('mismatch', 'off'):
            return None
        return next((x for x in self.asks if x['id'] == kid), None) or core_link.read_kokbar_ask(self.kb['dir'], kid)

    def notes_for(self, kid):
        return [r for r in self.notes if str(r.get('ask') or '') == kid]

    def mapped_notes(self):
        """짝이 있는 콕바 답을 Atelier 문의 id 로 (v1 /notes 가 섞는다)."""
        by_k = {ln['kokbar_ask']: ln for ln in self.store.ask_links(self.board) if ln.get('kokbar_ask') and ln.get('atelier_ask')}
        out = []
        for r in self.notes:
            ln = by_k.get(str(r.get('ask') or ''))
            if not ln:
                continue
            out.append(dict(r, ask=ln['atelier_ask'], kokbar_ask=ln['kokbar_ask'], via='kokbar'))
        return out

    # ── 5. 넘기기 ───────────────────────────────────────
    def queue_ask(self, aid, text, url='', kind='', images=(), card=None):
        """Atelier 채팅 문의 → 대기열 (같은 문의는 한 번). 연동이 꺼졌으면 안 쌓는다."""
        if not self.enabled:
            return None
        row, seq = self.store.outbox_add('ask', {'ask': aid, 'text': text, 'url': url or '', 'kind': kind or '',
                                                 'images': [str(p) for p in images], 'card': card}, id='ask-' + aid)
        if seq:
            self.app.bus.notify()
            self.poke()
        return row

    def flush_outbox(self):
        if self.kb['state'] != 'up':
            return
        for row in self.store.outbox_due(now_utc()):
            if row['kind'] != 'ask':
                continue
            self.send_one(row)

    def _images(self, paths):
        out, total = [], 0
        for p in paths:
            try:
                raw = Path(p).read_bytes()
            except OSError:
                continue
            total += len(raw)
            if total > MAX_IMAGES_BYTES:
                break
            mime = 'image/png' if raw[:8] == b'\x89PNG\r\n\x1a\n' else 'image/jpeg'
            out.append(f'data:{mime};base64,' + base64.b64encode(raw).decode())
        return out

    def send_one(self, row):
        b = row['body']
        aid = b['ask']
        body = {'text': b.get('text') or '', 'url': b.get('url') or '', 'images': self._images(b.get('images') or []), 'cid': aid}
        if b.get('kind'):
            body['kind'] = b['kind']
        try:
            st, raw = self._request(self.kb['port'], 'POST', '/ask', body, timeout=15.0)
        except (OSError, http.client.HTTPException) as e:
            self.store.outbox_fail(row['id'], f'{e.__class__.__name__}')
            return False
        try:                                          # 상태 번호가 먼저 — 오류 본문은 HTML 일 수 있다 (검토 B1 3)
            d = json.loads(raw) if raw else {}
        except ValueError:
            d = {}
        if st == 200 and isinstance(d, dict) and d.get('ok') and d.get('id'):
            try:
                self.store.link_ask(self.board, atelier=aid, kokbar=str(d['id']), card=b.get('card') or None, by='link')
            except Conflict as e:
                self.app.log(f'WARN 짝을 못 묶었다: {e}')
            self.store.outbox_done(row['id'])
            self._files.pop('notes', None)            # 새 짝 — 이미 온 답도 다시 본다
            self.app.bus.notify()
            return True
        why = f'http {st}' + (f' {d.get("reason")}' if isinstance(d, dict) and d.get('reason') else '')
        self.store.outbox_fail(row['id'], why)
        if st in PERMANENT:
            self.store.outbox_done(row['id'])
            self.app.log(f'WARN 콕바가 문의를 거절했다 ({aid} · {why}) — 다시 보내지 않는다')
        self.app.bus.notify()
        return False

    # ── 카드 상태 (HTTP 토큰 · link-inbox 가 같이 쓴다) ────
    def ensure_card(self, card_id, ask=None):
        """원천에 없는 kq- 카드 — 콕바 기록에서 받은 칸 카드를 만든다 (기록에 없으면 이름만). 만들었거나 있으면 True."""
        if card_id.startswith('ops:') or card_id in {str(c.get('id')) for c in self.store.cards(self.board)}:
            return True
        if not card_id.startswith(core_link.CARD_PREFIX):
            return False
        kid = card_id[len(core_link.CARD_PREFIX):]
        a = None
        if self.kb.get('dir') and self.kb['state'] != 'mismatch':
            a = next((x for x in self.asks if x['id'] == kid), None) or core_link.read_kokbar_ask(self.kb['dir'], kid)
        if a:
            card = kokbar_card(a, inbox=True)
        else:
            card = {'id': card_id, 'title': f'콕바 문의 {kid}', 'cat': 'kokbar', 'group': '콕바 받은 칸', 'sub': '', 'kind': 'inbox',
                    'type': 'inbox', 'inbox': True, 'status': 'open', 'location': '', 'body': '',
                    'kokbar': {'ask': kid, 'at': '', 'url': '', 'screen': '', 'kind': '', 'done': False, 'images': 0, 'pins': 0}}
        self.store.put_card(self.board, card, 'link')
        try:
            self.store.link_ask(self.board, kokbar=kid, card=card_id, by='link')
        except (Conflict, StoreError):
            pass
        return True

    def apply_state(self, card_id, state, by, note='', note_id='', ask=''):
        """→ (seq|None, dup). 틀린 상태 ValueError · 없는 카드 LookupError."""
        if state not in self.at.states:
            raise ValueError('state')
        with self.lock:
            if note_id and self.seen('note-' + note_id):
                return None, True
            if not self.ensure_card(card_id, ask):
                raise LookupError(card_id)
            seq = self.store.set_card_state(self.board, card_id, state, by, str(note or '')[:300])
            if note_id:
                self.once('note-' + note_id)
        self.app.bus.notify()
        return seq, False

    # ── 6. 짝 파일 ──────────────────────────────────────
    def card_links(self):
        cards = {str(c.get('id')): c for c in self.store.cards(self.board)}
        states = self.store.card_states(self.board)
        out = {}
        for ln in self.store.ask_links(self.board):
            k, cid = ln.get('kokbar_ask'), ln.get('card_id')
            if not k or not cid:
                continue
            st = states.get(cid) or {}
            out[k] = {'card': cid, 'state': st.get('state') or '새로', 'title': str((cards.get(cid) or {}).get('title') or '')[:200],
                      'at': to_local(st.get('at'), '%Y-%m-%d %H:%M:%S') if st.get('at') else ''}
        return out

    def write_card_links(self, force=False):
        seq = self.app.bus.seq
        if not force and seq == self._links_seq:
            return False
        self._links_seq = seq
        d = Path(self.kb['dir'])
        out = self.card_links()
        sig = hashlib.sha256(json.dumps(out, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        p = d / CARD_LINKS
        if sig == self._links_sig and p.exists():
            return False
        if not out and not p.exists():
            self._links_sig = sig
            return False
        try:
            cur = json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            cur = None
        if cur != out:
            if not d.is_dir():
                return False
            try:
                write_atomic(p, out, 0o644)
            except OSError as e:
                sys.stderr.write(f'card-links.json 을 못 썼다: {e!r}\n')
                return False
        self._links_sig = sig
        return True

    # ── 7. 받은 쪽지 ────────────────────────────────────
    def apply_inbox(self):
        p = self.data / INBOX
        try:
            if os.path.getsize(p) == 0:
                return 0
        except OSError:
            return 0
        n = 0
        try:
            fd = os.open(p, os.O_RDWR)
        except OSError:
            return 0
        with os.fdopen(fd, 'r+', encoding='utf-8') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                keep = []
                for ln in f.read().split('\n'):
                    if not ln.strip():
                        continue
                    try:
                        r = json.loads(ln)
                    except ValueError:
                        self.app.log('WARN link-inbox 깨진 줄을 버렸다')
                        continue
                    if not isinstance(r, dict):
                        continue
                    if str(r.get('board') or self.board) != self.board:
                        self.app.log(f'WARN link-inbox 다른 보드 줄을 버렸다: {r.get("board")}')
                        continue
                    card, state = str(r.get('card') or ''), str(r.get('state') or '')
                    if not card:
                        continue
                    try:
                        seq, dup = self.apply_state(card, state, 'kokbar', r.get('note') or '', str(r.get('note_id') or ''), str(r.get('ask') or ''))
                        n += 0 if dup else 1
                    except (ValueError, LookupError) as e:
                        self.app.log(f'WARN link-inbox 줄을 버렸다 ({e.__class__.__name__}: {card} {state})')
                    except StoreError:
                        keep.append(ln)                       # 저장 실패 — 다음 차례에 다시
                f.seek(0)
                f.truncate()
                if keep:
                    f.write('\n'.join(keep) + '\n')
                f.flush()
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
        return n


__all__ = ['Link', 'origin_of', 'pins_text', 'kokbar_card', 'CARD_LINKS', 'INBOX']
