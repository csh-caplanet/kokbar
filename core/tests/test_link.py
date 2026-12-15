"""콕바 ↔ Atelier 연동 일꾼 (atelier/link.py) — 가짜 콕바 수신기(임시 포트 0 · 임시 폴더)로 c-1 ~ c-7.

  c-1 앱 막대 문의 → 수신기 기록 → 「콕바 받은 칸」 카드 kq-<id> (상태 없음 = 새로, kind inbox) + card-links.json
  c-2 Atelier 채팅 /__at/v1/ask → 수신기 POST /ask (cid = Atelier 문의 id, Origin = Atelier) → 짝 · ask.linked
  c-3 세션 답(notes.jsonl) → Atelier 문의 답 · 완료 · note.linked 한 번 / hook 의 토큰 상태 POST · note_id 한 번
  c-4 콕바 꺼진 동안 Atelier 문의 3건 → 대기열 3 → 켜면 수신기가 정확히 3건 (다시 돌아도 3)
  c-5 Atelier 꺼진 동안 hook 이 남긴 link-inbox.jsonl → 켜질 때 note_id 로 한 번 (다시 켜도 다시 안 함)
  c-6 프로젝트 다름 → mismatch · 넘기기 멈춤 · card-links.json 안 씀
  c-7 콕바 꺼진 채 기록이 늘어남 → 파일 감시(읽기만)로 카드 · 답
  + 판 어긋남 · /__at/shot realpath · 카드로 올리기 · 연동 끔
가짜 수신기는 콕바 프로토콜 v1 의 기록 양식(asks.md · notes.jsonl · .run/kokbar.json)을 그대로 쓴다. 고객 데이터는 쓰지 않는다.
"""
import base64
import io
import json
import os
import re
import secrets
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from support import ORIGIN, HubCase, free_port, make_project

PNG = b'\x89PNG\r\n\x1a\n' + b'1' * 40
CAPS = ['ask', 'history', 'notes', 'events', 'activity', 'inbox', 'cards']


class FakeKokbar:
    """가짜 콕바 수신기 — /ping · POST /ask(cid 한 번) · /history · /notes · /events. 기록은 프로토콜 v1 양식."""

    def __init__(self, folder, project='test', caps=CAPS, link=None, server='1.0.43', nonce=True):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.project, self.caps, self.link, self.server = project, caps, link, server
        self.nonce = secrets.token_hex(6) if nonce else None
        self.allow = None          # None = 누구나, 집합이면 그 Origin 만 (밖은 403)
        self.atelier = True        # /ping atelier — 수신기가 이 Atelier 를 믿나 (W1 atelier_probe)
        self.ask_status = None     # POST /ask 를 이 상태 번호의 HTML 오류로 (JSON 아님)
        self.posts = []
        self.cids = {}
        self.ev_last = 0
        self.port = 0
        self.srv = None

    # ── 기록 (수신기가 쓰는 것과 같은 양식) ──
    def add_ask(self, request, kind='요청', origin='localhost:15123', images=(), ask_id=None, done=False, pins=()):
        ask_id = ask_id or secrets.token_hex(6)
        shots = []
        for i, raw in enumerate(images):
            (self.folder / 'asks').mkdir(exist_ok=True)
            p = self.folder / 'asks' / f'20261204-120000-{ask_id}-{i + 1}.png'
            p.write_bytes(raw)
            shots.append(str(p))
        lines = [f'- [{"x" if done else " "}] 2026-12-04 12:00 · {ask_id}', '    화면: 시험 화면', '    주소: http://localhost:15123/x',
                 f'    종류: {kind}', f'    출처: {origin}']
        if pins:
            lines.append('    짚은 곳:')
            for i, pin in enumerate(pins):
                lines.append(f'      {"①②③④⑤"[i]} {pin[0]}')
                lines += [f'        {x}' for x in pin[1:]]
        lines.append(f'    요청: {request}')
        if shots:
            lines += ['    화면 사진:'] + [f'      {p}' for p in shots]
        with open(self.folder / 'asks.md', 'a', encoding='utf-8') as f:
            f.write('\n' + '\n'.join(lines) + '\n')
        return ask_id

    def add_note(self, ask, kind, text, card=''):
        row = {'id': secrets.token_hex(8), 'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'kind': kind, 'ask': ask, 'card': card, 'text': text}
        with open(self.folder / 'notes.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
        return row['id']

    def ask_ids(self):
        try:
            return re.findall(r'^- \[[ x]\] [\d-]+ [\d:]+ · (\w+)', (self.folder / 'asks.md').read_text(encoding='utf-8'), re.M)
        except OSError:
            return []

    def ping_obj(self):
        d = {'ok': True, 'tool': 'kokbar', 'v': 1, 'project': self.project, 'server': self.server, 'activity': True}
        if self.caps is not None:
            d.update(caps=self.caps, atelier=self.atelier)
        if self.link is not None:
            d['link'] = self.link
        if self.nonce:
            d['nonce'] = self.nonce
        return d

    # ── 켜기 · 끄기 ──
    def start(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, status, obj):
                body = json.dumps(obj, ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _allowed(self):
                return fake.allow is None or self.headers.get('Origin', '') in fake.allow

            def do_GET(self):
                u = urlsplit(self.path)
                q = {k: v[-1] for k, v in parse_qs(u.query).items()}
                if u.path == '/ping':
                    d = fake.ping_obj()
                    if re.fullmatch(r'[A-Za-z0-9]{1,40}', q.get('n', '')):
                        d['n'] = q['n']
                    return self._json(200, d)
                if not self._allowed():
                    return self._json(403, {'ok': False})
                if u.path == '/events':
                    return self._json(200, {'ok': True, 'epoch': 'e1', 'last': fake.ev_last, 'events': [], 'more': False})
                if u.path == '/notes':
                    return self._json(200, {'ok': True, 'notes': []})
                if u.path == '/history':
                    return self._json(200, {'ok': True, 'total': 0, 'open': 0, 'kinds': {}, 'sources': {}, 'items': []})
                return self._json(404, {'ok': False})

            def do_POST(self):
                n = int(self.headers.get('Content-Length') or 0)
                raw = self.rfile.read(n)
                if self.path != '/ask':
                    return self._json(404, {'ok': False})
                if fake.ask_status:
                    fake.posts.append({'origin': self.headers.get('Origin', ''), 'body': None, 'status': fake.ask_status})
                    return self.send_error(fake.ask_status)      # 수신기 403 처럼 HTML 본문
                if not self._allowed():
                    return self._json(403, {'ok': False})
                body = json.loads(raw)
                fake.posts.append({'origin': self.headers.get('Origin', ''), 'body': body})
                cid = body.get('cid')
                if cid and cid in fake.cids:
                    return self._json(200, {'ok': True, 'id': fake.cids[cid], 'dup': True})
                text = body['text']
                req = text.split('요청:', 1)[1].strip() if '요청:' in text else text
                imgs = [base64.b64decode(x.split(',', 1)[1]) for x in body.get('images') or []]
                origin = self.headers.get('Origin', '').split('://', 1)[-1]
                aid = fake.add_ask(req, kind=body.get('kind') or '요청', origin=origin, images=imgs)
                if cid:
                    fake.cids[cid] = aid
                return self._json(200, {'ok': True, 'id': aid})

        self.srv = ThreadingHTTPServer(('127.0.0.1', self.port), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True).start()
        run = {'tool': 'kokbar', 'version': self.server, 'link': self.link or 1, 'port': self.port, 'pid': os.getpid(),
               'project': self.project, 'nonce': self.nonce or '', 'started': '2026-12-04T12:00:00', 'caps': self.caps or []}
        (self.folder / '.run').mkdir(exist_ok=True)
        (self.folder / '.run' / 'kokbar.json').write_text(json.dumps(run), encoding='utf-8')
        return self

    def stop(self):
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
            self.srv = None
        try:
            (self.folder / '.run' / 'kokbar.json').unlink()
        except OSError:
            pass


class LinkCase(HubCase):
    auto_cards = 'inbox'
    kb_project = 'test'
    start_fake = True

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.kbdir = self.tmp / 'kb'
        (self.tmp / 'kokbar.toml').write_text(f'project = "{self.kb_project}"\ndir = "kb"\n[serve]\nlink = "auto"\n', encoding='utf-8')
        self.fake = FakeKokbar(self.kbdir, project=self.kb_project)
        if self.start_fake:
            self.fake.start()
        self.hub = None
        self.start_hub()

    def start_hub(self):
        from devhub.http import Hub
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=(
            f'\n[atelier]\nenabled = true\nboard = "b1"\n\n[atelier.link]\nkokbar = "auto"\nauto_cards = "{self.auto_cards}"\n'))
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token
        self.link = self.hub.app.atelier.link
        self.link.tick()

    def stop_hub(self):
        self.hub.stop()
        self.hub = None

    def tearDown(self):
        if self.hub:
            self.hub.stop()
        self.fake.stop()
        self._tmp.cleanup()

    # 도우미
    def tick(self, n=1):
        for _ in range(n):
            self.link.tick()

    def chat(self, text, cid=None):
        body = {'text': f'[로컬 화면 문의]\n화면: Atelier\n주소: http://127.0.0.1:{self.port}/\n요청: {text}', 'url': f'http://127.0.0.1:{self.port}/'}
        if cid:
            body['cid'] = cid
        st, _, d = self.req('POST', '/__at/v1/ask', body, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        return d['id']

    def cards(self):
        return {c['id']: c for c in self.hub.store.cards('b1')}

    def events(self, type_):
        return [e for e in self.hub.store.events_since(0, 100000) if e['type'] == type_]

    def card_links(self):
        try:
            return json.loads((self.kbdir / 'card-links.json').read_text(encoding='utf-8'))
        except OSError:
            return None

    def status(self):
        st, _, d = self.req('GET', '/__at/link', origin=ORIGIN)
        self.assertEqual(st, 200, d)
        return d


class LinkTest(LinkCase):
    # ── c-1 ──
    def test_c1_app_ask_becomes_inbox_card(self):
        self.assertEqual(self.status()['kokbar']['state'], 'up')
        kid = self.fake.add_ask('버튼 색이 다르다')
        self.tick()
        c = self.cards().get('kq-' + kid)
        self.assertIsNotNone(c, self.cards())
        self.assertEqual((c['kind'], c['type'], c['inbox'], c['cat']), ('inbox', 'inbox', True, 'kokbar'))
        self.assertEqual(c['kokbar']['ask'], kid)
        self.assertNotIn('kq-' + kid, self.hub.store.card_states('b1'))           # 상태 없음 = 새로
        self.assertEqual(self.hub.store.ask_link('b1', kokbar=kid)['card_id'], 'kq-' + kid)
        self.assertEqual(len(self.events('ask.linked')), 1)
        links = self.card_links()
        self.assertEqual(links[kid]['card'], 'kq-' + kid)
        self.assertEqual(links[kid]['state'], '새로')
        self.assertEqual(links[kid]['title'], '버튼 색이 다르다')
        # 다시 돌아도 한 장 · 사건 한 번
        self.tick(2)
        self.assertEqual(len(self.events('ask.linked')), 1)
        self.assertEqual(sum(1 for k in self.cards() if k.startswith('kq-')), 1)
        # 카드 상태가 바뀌면 card-links.json 도 (바꿔치기)
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {'state': '처리중'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        self.tick()
        self.assertEqual(self.card_links()[kid]['state'], '처리중')
        self.assertFalse([p for p in self.kbdir.iterdir() if p.name.startswith('.card-links')])   # 임시 파일 안 남김
        # 결함 · 결정 수에 안 센다 — kind inbox
        st, _, data = self.req('GET', '/__at/boards/b1/data', origin=ORIGIN)
        self.assertEqual([c['kind'] for c in data['cards'] if c['id'].startswith('kq-')], ['inbox'])

    def test_c1_filters(self):
        skip = [self.fake.add_ask('[취소 abcdef123456] 그만', kind='요청'),
                self.fake.add_ask('네 그렇게 해 주세요', kind='답변'),
                self.fake.add_ask('Atelier 에서 보낸 것', origin=f'127.0.0.1:{self.port}')]
        keep = [self.fake.add_ask('이게 맞나요?', kind='질문'), self.fake.add_ask('고쳐 줘', kind='요청')]
        self.tick()
        have = {k[3:] for k in self.cards() if k.startswith('kq-')}
        self.assertEqual(have, set(keep))
        self.assertFalse(have & set(skip))

    def test_c1_baseline_old_asks_not_carded(self):
        """연동이 처음 켜지기 전 기록은 카드로 안 올린다 (수백 건 쌓인 폴더)."""
        self.stop_hub()
        import shutil
        shutil.rmtree(self.tmp / '.devtools')
        old = self.fake.add_ask('예전 문의')
        self.start_hub()
        new = self.fake.add_ask('새 문의')
        self.tick()
        have = {k[3:] for k in self.cards() if k.startswith('kq-')}
        self.assertEqual(have, {new})
        self.assertNotIn(old, have)

    # ── c-2 ──
    def test_c2_chat_forwards_to_receiver(self):
        aid = self.chat('카드 화면이 느리다', cid='cid-forward-0001')
        self.assertEqual(self.status()['queue'], 1)
        self.tick()
        self.assertEqual(len(self.fake.posts), 1)
        p = self.fake.posts[0]
        self.assertEqual(p['body']['cid'], aid)
        self.assertEqual(p['origin'], f'http://127.0.0.1:{self.port}')
        self.assertIn('카드 화면이 느리다', p['body']['text'])
        kid = self.fake.ask_ids()[-1]
        ln = self.hub.store.ask_link('b1', atelier=aid)
        self.assertEqual(ln['kokbar_ask'], kid)
        self.assertEqual(self.status()['queue'], 0)
        self.assertTrue(any(e['data']['link']['atelier_ask'] == aid for e in self.events('ask.linked')))
        # 넘긴 문의는 받은 칸 카드로 다시 안 올린다
        self.tick(2)
        self.assertNotIn('kq-' + kid, self.cards())
        # 같은 cid 다시 = dup, 대기열 안 늘어남
        st, _, d = self.req('POST', '/__at/v1/ask', {'text': '요청: 카드 화면이 느리다', 'cid': 'cid-forward-0001'}, origin=ORIGIN)
        self.assertEqual((d['id'], d.get('dup')), (aid, True))
        self.tick()
        self.assertEqual(len(self.fake.posts), 1)
        # /history 에 짝이 보인다
        st, _, h = self.req('GET', '/__at/v1/history', origin=ORIGIN)
        it = next(x for x in h['items'] if x['id'] == aid)
        self.assertEqual((it['kokbar'], it['link']), (kid, 'sent'))

    def test_c2_images_forwarded(self):
        img = 'data:image/png;base64,' + base64.b64encode(PNG).decode()
        st, _, d = self.req('POST', '/__at/v1/ask', {'text': '요청: 사진 봐 줘', 'images': [img], 'cid': 'cid-image-0001'}, origin=ORIGIN)
        self.tick()
        self.assertEqual(len(self.fake.posts[0]['body']['images']), 1)
        self.assertTrue(self.fake.posts[0]['body']['images'][0].startswith('data:image/png;base64,'))

    # ── c-3 ──
    def test_c3_reply_comes_back(self):
        aid = self.chat('이 카드 봐 줘', cid='cid-reply-00001')
        self.tick()
        kid = self.hub.store.ask_link('b1', atelier=aid)['kokbar_ask']
        st, _, ev0 = self.req('GET', '/__at/v1/events', origin=ORIGIN)
        self.fake.add_note(kid, '진행', '보는 중')
        self.fake.add_note(kid, '완료', '고쳤다')
        self.tick()
        st, _, d = self.req('GET', '/__at/v1/notes', origin=ORIGIN)
        mine = [(n['ask'], n['kind'], n['text']) for n in d['notes']]
        self.assertEqual(mine, [(aid, '진행', '보는 중'), (aid, '완료', '고쳤다')])
        self.assertEqual(self.hub.store.get_ask(aid)['status'], 'done')
        self.assertEqual(len(self.events('note.linked')), 2)
        st, _, ev = self.req('GET', f'/__at/v1/events?since={ev0["last"]}', origin=ORIGIN)
        self.assertEqual([(e['ask'], e['end']) for e in ev['events']], [(aid, '완료')])
        self.tick(2)
        self.assertEqual(len(self.events('note.linked')), 2)                    # 한 번만
        # 다시 켜도 한 번만
        self.stop_hub()
        self.start_hub()
        self.tick()
        self.assertEqual(len(self.events('note.linked')), 2)

    def test_c3_hook_token_state_once(self):
        kid = self.fake.add_ask('색 바꿔 줘')
        self.tick()
        body = {'state': '처리중', 'note_id': 'n-0001', 'by': 'kokbar', 'ask': kid, 'note': '시작'}
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', body, token=True)
        self.assertEqual(st, 200, d)
        self.assertEqual(d['state']['by'], 'kokbar')
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', dict(body, state='완료'), token=True)
        self.assertEqual((st, d.get('dup')), (200, True))
        self.assertEqual(self.hub.store.card_states('b1')['kq-' + kid]['state'], '처리중')
        self.assertEqual(len([e for e in self.events('card.state') if e['ref_id'] == 'kq-' + kid]), 1)
        # 틀린 상태 → 400 error state (hook 이 2 로 끝낸다)
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {'state': '없는 상태', 'note_id': 'n-0002'}, token=True)
        self.assertEqual((st, d.get('error')), (400, 'state'))
        # 콕바 기록에도 원천에도 없는 kq- 카드 — 유령 카드를 만들지 않고 404 (2026-12-11 A11. 옛 기대는 「만든 뒤 적용」 이었다)
        kid2 = 'feedbeef0001'
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid2}/state', {'state': '확인대기', 'note_id': 'n-0003', 'ask': kid2}, token=True)
        self.assertEqual(st, 404, d)
        self.assertNotIn('kq-' + kid2, self.cards())
        self.assertNotIn('kq-' + kid2, self.hub.store.card_states('b1'))
        # 콕바 기록에 있는 문의면 받은 칸 카드를 만든 뒤 적용
        kid3 = self.fake.add_ask('기록에는 있는 문의')
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid3}/state', {'state': '확인대기', 'note_id': 'n-0004', 'ask': kid3}, token=True)
        self.assertEqual(st, 200, d)
        self.assertEqual(self.hub.store.card_states('b1')['kq-' + kid3]['state'], '확인대기')
        # kq- 가 아닌 없는 카드는 그대로 404
        self.assertEqual(self.req('POST', '/__at/boards/b1/cards/zz/state', {'state': '확인대기'}, token=True)[0], 404)
        # 토큰 · 출처 없음 = 403
        self.assertEqual(self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', body)[0], 403)

    # ── c-4 ──
    def test_c4_queue_while_kokbar_down_exactly_three(self):
        self.fake.stop()
        self.tick()
        self.assertEqual(self.status()['kokbar']['state'], 'down')
        ids = [self.chat(f'꺼진 동안 {i}', cid=f'cid-down-000{i}') for i in range(3)]
        self.tick(3)
        self.assertEqual(self.status()['queue'], 3)
        self.assertEqual(self.fake.posts, [])
        self.fake.start()
        self.tick()
        self.assertEqual(self.status()['kokbar']['state'], 'up')
        self.assertEqual(len(self.fake.posts), 3)
        self.assertEqual(len(self.fake.ask_ids()), 3)
        self.assertEqual(self.status()['queue'], 0)
        self.assertEqual({self.hub.store.ask_link('b1', atelier=a)['kokbar_ask'] for a in ids}, set(self.fake.ask_ids()))
        self.tick(3)
        self.assertEqual(len(self.fake.ask_ids()), 3)

    def test_c4_retry_backoff_on_refusal(self):
        self.fake.allow = set()                 # 수신기가 아직 Atelier 출처를 허용 안 함 → 403
        aid = self.chat('거절되면 다시', cid='cid-retry-00001')
        self.tick()
        row = self.hub.store.outbox_list()[0]
        self.assertEqual(row['tries'], 1)
        self.assertTrue(row['last_error'])
        self.fake.allow = None
        self.tick()                              # 1초 늦춤 안 — 아직 안 보냄
        self.assertEqual(self.hub.store.outbox_count(), 1)
        time.sleep(1.2)
        self.tick()
        self.assertEqual(self.hub.store.outbox_count(), 0)
        self.assertEqual(self.hub.store.ask_link('b1', atelier=aid)['kokbar_ask'], self.fake.ask_ids()[-1])

    # ── c-5 ──
    def test_c5_link_inbox_once(self):
        kid = self.fake.add_ask('꺼진 동안 상태')
        self.tick()
        self.stop_hub()
        inbox = self.tmp / '.devtools' / 'data' / 'link-inbox.jsonl'
        lines = [{'note_id': 'nb-1', 'ask': kid, 'card': f'kq-{kid}', 'state': '처리중', 'at': '2026-12-04T12:00:00+09:00', 'board': 'b1', 'note': '하는 중', 'why': 'down'},
                 {'note_id': 'nb-1', 'ask': kid, 'card': f'kq-{kid}', 'state': '처리중', 'at': '2026-12-04T12:00:00+09:00', 'board': 'b1', 'note': '하는 중', 'why': 'down'},
                 {'note_id': 'nb-2', 'ask': 'cafe00000001', 'card': 'kq-cafe00000001', 'state': '확인대기', 'at': '2026-12-04T12:01:00+09:00', 'board': 'b1', 'note': '', 'why': 'down'}]
        inbox.write_text('\n'.join(json.dumps(x, ensure_ascii=False) for x in lines) + '\n{깨진 줄\n', encoding='utf-8')
        os.chmod(inbox, 0o600)
        self.start_hub()
        self.tick()
        st = self.hub.store.card_states('b1')
        self.assertEqual(st['kq-' + kid]['state'], '처리중')
        self.assertEqual(st['kq-' + kid]['by'], 'kokbar')
        self.assertEqual(st['kq-cafe00000001']['state'], '확인대기')
        self.assertEqual(len(self.events('card.state')), 2)
        self.assertEqual(inbox.read_text(encoding='utf-8'), '')                  # 다 적용한 줄은 지운다
        # 같은 note_id 가 다시 와도 (다시 켜도) 한 번만
        self.stop_hub()
        inbox.write_text(json.dumps(dict(lines[0], state='완료')) + '\n', encoding='utf-8')
        self.start_hub()
        self.tick()
        self.assertEqual(self.hub.store.card_states('b1')['kq-' + kid]['state'], '처리중')
        self.assertEqual(len(self.events('card.state')), 2)

    # ── c-7 ──
    def test_c7_files_watched_while_kokbar_down(self):
        self.fake.stop()
        self.tick()
        kid = self.fake.add_ask('수신기 꺼진 채 기록된 문의')
        self.tick()
        self.assertEqual(self.status()['kokbar']['state'], 'down')
        self.assertIn('kq-' + kid, self.cards())
        self.fake.add_note(kid, '진행', '꺼진 동안 답', card='kq-' + kid)
        self.tick()
        notes = [e for e in self.events('note.linked')]
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]['data']['card'], 'kq-' + kid)
        self.assertEqual(self.card_links()[kid]['card'], 'kq-' + kid)          # 꺼져 있어도 짝 파일은 쓴다 (켜지면 읽는다)

    # ── 판 · 사진 · 올리기 ──
    def test_version_skew(self):
        self.fake.caps = None                   # link 이전 수신기 — caps 없음
        self.tick()
        k = self.status()['kokbar']
        self.assertEqual((k['state'], k['compat']), ('up', 'old'))
        self.chat('옛 수신기에도 기본은 간다', cid='cid-old-000001')
        self.tick()
        self.assertEqual(len(self.fake.posts), 1)
        self.fake.caps, self.fake.link = CAPS, 2
        self.tick()
        self.assertEqual(self.status()['kokbar']['compat'], 'new')
        st, _, d = self.req('GET', '/__at/ping')
        self.assertEqual(d['kokbar']['compat'], 'new')
        self.assertEqual(d['kokbar']['version'], '1.0.43')
        self.assertEqual(d['kokbar']['port'], self.fake.port)
        self.assertTrue(self.events('link.state'))

    def test_shot(self):
        kid = self.fake.add_ask('사진', images=[PNG, PNG + b'2'])
        self.tick()
        st, r, body = self.req('GET', f'/__at/shot/{kid}/1', origin=ORIGIN)
        self.assertEqual((st, body), (200, PNG))
        self.assertEqual(r.getheader('Content-Type'), 'image/png')
        self.assertEqual(self.req('GET', f'/__at/shot/{kid}/2', headers={'Sec-Fetch-Site': 'same-origin'})[0], 200)
        self.assertEqual(self.req('GET', f'/__at/shot/{kid}/3', origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', f'/__at/shot/{kid}/x', origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', '/__at/shot/nope00000000/1', origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', f'/__at/shot/{kid}/1')[0], 403)
        # 폴더 밖 — 기록의 경로가 asks/ 밖이거나 asks/ 안 링크가 밖을 가리키면 403
        secret = self.tmp / 'secret.png'
        secret.write_bytes(PNG)
        out_id = 'beef00000001'
        link = self.kbdir / 'asks' / 'link.png'
        os.symlink(secret, link)
        with open(self.kbdir / 'asks.md', 'a', encoding='utf-8') as f:
            f.write(f'\n- [ ] 2026-12-04 12:00 · {out_id}\n    종류: 요청\n    요청: 밖\n    화면 사진:\n      {secret}\n      {link}\n'
                    f'      {self.kbdir}/asks/../../secret.png\n')
        for n in (1, 2, 3):
            self.assertEqual(self.req('GET', f'/__at/shot/{out_id}/{n}', origin=ORIGIN)[0], 403, n)

    def test_promote_inbox_card(self):
        kid = self.fake.add_ask('결함으로 올릴 것')
        self.tick()
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/promote', {'type': 'decision'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        c = self.cards()['kq-' + kid]
        self.assertEqual((c['kind'], c['type'], c['status']), ('real', 'decision', 'ask'))
        self.tick(2)                                                               # 다시 돌아도 받은 칸으로 안 되돌린다
        self.assertEqual(self.cards()['kq-' + kid]['type'], 'decision')
        self.assertEqual(self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/promote', {'type': 'x'}, origin=ORIGIN)[0], 400)

    def test_pins_text_and_ask_detail(self):
        """받은 칸 카드의 kokbar.pins = 짚은 곳 글 목록 · GET /__at/kokbar/ask/{id} (파일만 — 수신기 꺼져도)"""
        kid = self.fake.add_ask('여기 색', pins=[['button.save (120×32)', '메모: 색이 다르다'], ['div.top (300×40)']], images=[PNG])
        self.tick()
        c = self.cards()['kq-' + kid]
        self.assertEqual(c['kokbar']['pins'], ['button.save (120×32)\n메모: 색이 다르다', 'div.top (300×40)'])
        self.fake.add_note(kid, '진행', '보는 중', card='kq-' + kid)
        self.fake.stop()
        self.tick()
        st, _, d = self.req('GET', f'/__at/kokbar/ask/{kid}', origin=ORIGIN)
        self.assertEqual(st, 200, d)
        a = d['ask']
        self.assertEqual((a['id'], a['request'], a['kind']), (kid, '여기 색', '요청'))
        self.assertEqual(a['pins'], c['kokbar']['pins'])
        self.assertEqual(a['images'], [f'/__at/shot/{kid}/1'])
        self.assertEqual([(n['kind'], n['text']) for n in d['notes']], [('진행', '보는 중')])
        self.assertEqual(d['kokbar']['state'], 'down')
        self.assertEqual(self.req('GET', '/__at/kokbar/ask/nope00000000', origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', f'/__at/kokbar/ask/{kid}')[0], 403)

    def test_b1_receiver_does_not_trust_atelier(self):
        """B1 — 수신기 /ping atelier:false(Atelier 출처를 허용 목록에 안 넣음) → up 이 아니라 mismatch · 넘기기 · 받은 칸 · 짝 파일 멈춤"""
        self.fake.atelier = False
        self.tick()
        k = self.status()['kokbar']
        self.assertEqual((k['state'], k['why']), ('mismatch', 'not-trusted'))
        aid = self.chat('믿기 전에는 안 간다', cid='cid-trust-00001')
        kid = self.fake.add_ask('믿기 전 앱 문의')
        self.tick(2)
        self.assertEqual(self.fake.posts, [])
        self.assertEqual(self.hub.store.outbox_list()[0]['tries'], 0)
        self.assertNotIn('kq-' + kid, self.cards())
        self.assertIsNone(self.card_links())
        self.fake.atelier = True
        self.tick()
        self.assertEqual(self.status()['kokbar']['state'], 'up')
        self.assertEqual(self.hub.store.ask_link('b1', atelier=aid)['kokbar_ask'], self.fake.ask_ids()[-1])

    def test_b1_html_error_status_kept(self):
        """B1 (3) — 수신기 오류 본문이 HTML(JSON 아님)이어도 상태 번호로 판정: 400 · 404 = 끝, 403 = 다시(믿기 전 틈)"""
        self.fake.ask_status = 400
        self.chat('영구 거절', cid='cid-html-400001')
        self.tick()
        row = self.hub.store.outbox_list(include_done=True)
        row = [r for r in row if r['kind'] == 'ask'][0]
        self.assertTrue(row['done'])
        self.assertEqual(row['last_error'], 'http 400')
        self.fake.ask_status = 403
        self.chat('잠깐 거절', cid='cid-html-403001')
        self.tick()
        row = [r for r in self.hub.store.outbox_list() if r['kind'] == 'ask'][0]
        self.assertEqual((row['done'], row['tries'], row['last_error']), (False, 1, 'http 403'))

    def test_ask_done_in_kokbar_mirrors(self):
        aid = self.chat('끝나면 같이 끝', cid='cid-mirror-0001')
        self.tick()
        kid = self.hub.store.ask_link('b1', atelier=aid)['kokbar_ask']
        text = (self.kbdir / 'asks.md').read_text(encoding='utf-8').replace(f'- [ ] 2026-12-04 12:00 · {kid}', f'- [x] 2026-12-04 12:00 · {kid}')
        (self.kbdir / 'asks.md').write_text(text + '    결과: 막대에서 완료\n', encoding='utf-8')
        self.tick()
        self.assertEqual(self.hub.store.get_ask(aid)['status'], 'done')


class LinkMismatchTest(LinkCase):
    kb_project = 'other'

    def test_c6_project_mismatch_stops_forwarding(self):
        k = self.status()['kokbar']
        self.assertEqual(k['state'], 'mismatch')
        self.chat('다른 프로젝트로 가면 안 된다', cid='cid-mismatch-01')
        self.fake.add_ask('다른 프로젝트 문의')
        self.tick(2)
        self.assertEqual(self.fake.posts, [])
        self.assertEqual(self.status()['queue'], 1)
        self.assertIsNone(self.card_links())
        self.assertFalse([c for c in self.cards() if c.startswith('kq-')])
        st, _, d = self.req('GET', '/__at/ping')
        self.assertEqual(d['kokbar']['state'], 'mismatch')


class LinkEmptyProjectTest(LinkCase):
    """B1 — 수신기 project 가 비고 Atelier 는 있음 → mismatch (수신기 atelier_probe 는 정확히 같아야 믿는다)"""
    kb_project = ''

    def test_empty_project_is_mismatch(self):
        k = self.status()['kokbar']
        self.assertEqual((k['state'], k['why']), ('mismatch', 'project-empty'))
        self.chat('빈 project 로 가면 안 된다', cid='cid-empty-proj01')
        self.fake.add_ask('빈 project 수신기 문의')
        self.tick(2)
        self.assertEqual(self.fake.posts, [])
        self.assertEqual(self.hub.store.outbox_list()[0]['tries'], 0)
        self.assertIsNone(self.card_links())
        self.assertFalse([c for c in self.cards() if c.startswith('kq-')])

    def test_empty_project_down_is_mismatch(self):
        self.fake.stop()                                         # 실행 파일 없음 — kokbar.toml 의 빈 project 로 판정
        self.tick()
        self.assertEqual(self.status()['kokbar']['state'], 'mismatch')


class LinkEmptyProjectJsonl(LinkEmptyProjectTest):
    backend = 'jsonl'


class LinkRequestOnlyTest(LinkCase):
    auto_cards = 'request'

    def test_request_only(self):
        q = self.fake.add_ask('이게 뭔가요?', kind='질문')
        r = self.fake.add_ask('고쳐 주세요', kind='요청')
        self.tick()
        have = {k[3:] for k in self.cards() if k.startswith('kq-')}
        self.assertEqual(have, {r})
        self.assertNotIn(q, have)


class LinkOffCardsTest(LinkCase):
    auto_cards = 'off'

    def test_no_auto_cards(self):
        self.fake.add_ask('고쳐 주세요')
        self.tick()
        self.assertFalse([c for c in self.cards() if c.startswith('kq-')])


class LinkJsonl(LinkTest):
    backend = 'jsonl'


class LinkSqlite(LinkTest):
    backend = 'sqlite'


class LinkMismatchJsonl(LinkMismatchTest):
    backend = 'jsonl'


class LinkMismatchSqlite(LinkMismatchTest):
    backend = 'sqlite'


del LinkTest, LinkMismatchTest

if __name__ == '__main__':
    unittest.main()
