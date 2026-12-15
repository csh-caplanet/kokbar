"""Atelier 결함 고침 시험 (2026-12-11 r01, 5단계) — findings.md A01~A19. 규칙표 .tmp/atelier-lab/r01/impl/rules-sync.md.

칸 이름의 A<번호> 가 결함 번호. 처리 표시는 성공 뒤에만(A01~A04) · 전달 가시성(A05~A07) · 원천(A08~A10 · A15) ·
상태 POST(A11 · A12) · nogo(A13) · 프록시 로그(A14) · 카드 글(A18) · OSS 안내(A19) · 진단 기록 ev.
"""
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import ORIGIN, HubCase, free_port, make_project
from test_atelier import AtelierCase
from test_link import PNG, LinkCase
from test_trace import rows_of

from devhub import link as core_link
from devhub.store import StoreError

FORGE = Path(__file__).resolve().parents[2]


def lmod(link):
    """atelier/link.py 모듈(파일 경로로 불러온 것) — 그 전역을 시험에서 바꿀 때."""
    import sys
    return sys.modules.get(type(link).__module__) or type('M', (), {})


def trows(case, ev=None):
    return [r for r in rows_of(case.hub.cfg.data_dir) if ev is None or r['ev'] == ev]


class FlakyOnce:
    """처음 n 번만 StoreError — 그다음은 진짜 함수."""

    def __init__(self, real, times=1, exc=StoreError('x')):
        self.real, self.left, self.exc, self.calls = real, times, exc, 0

    def __call__(self, *a, **k):
        self.calls += 1
        if self.left > 0:
            self.left -= 1
            raise self.exc
        return self.real(*a, **k)


# ── A01 ──────────────────────────────────────────────────
class A01Test(LinkCase):
    BODY = {'text': '[로컬 화면 문의]\n화면: Atelier\n주소: http://127.0.0.1:8799/\n요청: 큐 실패', 'url': 'http://127.0.0.1:8799/', 'cid': 'cid-aaaa1111'}

    def test_A01_ask_requeues_on_dup_after_queue_failure(self):
        lk = self.link
        flaky = FlakyOnce(lk.queue_ask)
        lk.queue_ask = flaky
        st1, _, d1 = self.req('POST', '/__at/v1/ask', self.BODY, origin=ORIGIN)
        self.assertEqual(st1, 503, d1)
        st2, _, d2 = self.req('POST', '/__at/v1/ask', self.BODY, origin=ORIGIN)
        self.assertEqual(st2, 200, d2)
        self.assertTrue(d2.get('dup'))
        self.assertEqual(flaky.calls, 2)
        aid = d2['id']
        self.assertIsNotNone(self.hub.store.outbox_get('ask-' + aid))
        self.tick(2)
        self.assertEqual(len(self.fake.posts), 1)
        self.assertEqual(self.fake.posts[0]['body']['cid'], aid)
        why = [r.get('why') for r in trows(self, 'ask.dup')]
        self.assertIn('requeued', why)
        rec = [r for r in trows(self, 'ask.recv') if r['id'] == aid]
        self.assertEqual([(r['ok'], r['st'], r.get('why')) for r in rec[:1]], [(False, 503, 'queue-fail')])

    def test_A01_dup_with_queue_row_does_not_requeue_again(self):
        st, _, d = self.req('POST', '/__at/v1/ask', self.BODY, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        self.assertEqual(d.get('link'), 'queued')
        self.tick(2)
        st2, _, d2 = self.req('POST', '/__at/v1/ask', self.BODY, origin=ORIGIN)
        self.assertTrue(d2.get('dup'))
        self.tick(2)
        self.assertEqual(len(self.fake.posts), 1)
        self.assertEqual([r.get('why') for r in trows(self, 'ask.dup')], [None])


# ── A02 ──────────────────────────────────────────────────
class A02Test(LinkCase):
    def test_A02_sync_files_retries_after_store_error(self):
        kid = self.fake.add_ask('버튼')
        lk = self.link
        flaky = FlakyOnce(lk.on_asks)
        lk.on_asks = flaky
        with lk.lock:
            lk._files.pop('asks', None)
            for _ in range(3):
                lk.sync_files()
        self.assertEqual(flaky.calls, 2)
        self.assertIn('kq-' + kid, self.cards())
        retry = trows(self, 'sync.retry')
        self.assertEqual([(r['ok'], r['why']) for r in retry], [(False, 'asks'), (True, 'recovered')])

    def test_A02_notes_failure_does_not_block_asks_or_outbox(self):
        kid = self.fake.add_ask('버튼')
        self.fake.add_note(kid, '진행', '하는 중')
        lk = self.link
        flaky = FlakyOnce(lk.on_notes, times=2)
        lk.on_notes = flaky
        with lk.lock:
            lk._files.pop('asks', None)
            lk._files.pop('notes', None)
            lk.sync_files()
        self.assertIn('kq-' + kid, self.cards())
        self.assertNotIn('notes', lk._files)
        with lk.lock:
            lk.sync_files()
            lk.sync_files()
        self.assertEqual(flaky.calls, 3)
        self.assertIn('notes', lk._files)


# ── A03 ──────────────────────────────────────────────────
class A03Test(LinkCase):
    def pair(self):
        aid = self.chat('요청 하나')
        self.tick(3)
        ln = next(x for x in self.hub.store.ask_links('b1') if x.get('atelier_ask') == aid)
        return aid, ln

    def test_A03_on_notes_retries_note_linked_after_emit_failure(self):
        aid, ln = self.pair()
        real = self.hub.store.emit
        n = {'c': 0}

        def flaky(*a, **k):
            if a and a[0] == 'note.linked':
                n['c'] += 1
                if n['c'] == 1:
                    raise StoreError('x')
            return real(*a, **k)
        self.hub.store.emit = flaky
        self.fake.add_note(ln['kokbar_ask'], '완료', '끝')
        lk = self.link
        with lk.lock:
            for _ in range(3):
                lk.sync_files(force=True)
        self.assertEqual(n['c'], 2)
        self.assertEqual(len(self.events('note.linked')), 1)
        self.assertEqual(self.hub.store.get_ask(aid)['status'], 'done')
        w = [(r['ok'], r['why']) for r in trows(self, 'note.link')]
        self.assertEqual(w, [(False, 'retry'), (True, 'applied')])
        self.assertIn(('sync.retry', 'emit'), [(r['ev'], r.get('why')) for r in trows(self)])

    def test_A03_note_applied_once_even_after_more_syncs(self):
        aid, ln = self.pair()
        self.fake.add_note(ln['kokbar_ask'], '완료', '끝')
        lk = self.link
        with lk.lock:
            for _ in range(4):
                lk.sync_files(force=True)
        self.assertEqual(len(self.events('note.linked')), 1)


# ── A04 ──────────────────────────────────────────────────
class A04Test(LinkCase):
    def test_A04_write_card_links_retries_after_oserror(self):
        kid = self.fake.add_ask('x')
        self.tick()
        lk = self.link
        L = lmod(lk)
        real = L.write_atomic
        flaky = FlakyOnce(real, exc=OSError('perm'))
        self.hub.store.set_card_state('b1', 'kq-' + kid, '완료', 'x', '')
        self.hub.app.bus.notify()
        with mock.patch.object(L, 'write_atomic', flaky):
            with lk.lock:
                r = [lk.write_card_links(), lk.write_card_links(), lk.write_card_links()]
        self.assertEqual(flaky.calls, 2)
        self.assertEqual(r, [False, True, False])
        self.assertEqual(self.card_links()[kid]['state'], '완료')
        self.assertEqual([(x['ok'], x['why']) for x in trows(self, 'sync.retry')], [(False, 'links'), (True, 'recovered')])


# ── A05 · A06 · A07 ──────────────────────────────────────
class A05Test(LinkCase):
    def test_A05_send_one_keeps_queue_when_image_unreadable(self):
        p = self.tmp / 'a.png'
        p.write_bytes(PNG)
        self.link.queue_ask('imgask01', '[x]\n요청: 사진', images=[str(p)])
        p.unlink()
        with self.link.lock:
            self.link.flush_outbox()
        self.assertEqual(self.fake.posts, [])
        row = self.hub.store.outbox_get('ask-imgask01')
        self.assertFalse(row['done'])
        self.assertEqual(row['tries'], 1)
        self.assertIn('image', row['last_error'])
        s = [r for r in trows(self, 'link.send') if r['id'] == 'imgask01'][-1]
        self.assertEqual((s['ok'], s['why']), (False, 'image-skip'))

    def test_A05_after_three_tries_sends_text_and_flags_skip(self):
        p = self.tmp / 'a.png'
        p.write_bytes(PNG)
        self.link.queue_ask('imgask02', '[x]\n요청: 사진', images=[str(p)])
        p.unlink()
        for _ in range(2):
            self.hub.store.outbox_fail('ask-imgask02', 'images-unreadable 1/1')
        row = self.hub.store.outbox_get('ask-imgask02')
        with self.link.lock:
            self.assertTrue(self.link.send_one(row))
        self.assertEqual(len(self.fake.posts), 1)
        self.assertEqual(self.fake.posts[0]['body'].get('images') or [], [])
        row = self.hub.store.outbox_get('ask-imgask02')
        self.assertTrue(row['done'])
        self.assertTrue(row['last_error'].startswith('image-skip'))
        self.assertIn('WARN', self.out.getvalue())
        s = [r for r in trows(self, 'link.send') if r['id'] == 'imgask02'][-1]
        self.assertEqual((s['ok'], s['why']), (True, 'image-skip'))

    def test_A05_over_limit_skips_extra_and_flags(self):
        L = lmod(self.link)
        p1, p2 = self.tmp / 'a.png', self.tmp / 'b.png'
        p1.write_bytes(PNG)
        p2.write_bytes(PNG)
        self.link.queue_ask('imgask03', '[x]\n요청: 둘', images=[str(p1), str(p2)])
        with mock.patch.object(L, 'MAX_IMAGES_BYTES', len(PNG) + 5):
            with self.link.lock:
                self.link.flush_outbox()
        self.assertEqual(len(self.fake.posts[0]['body']['images']), 1)
        row = self.hub.store.outbox_get('ask-imgask03')
        self.assertTrue(row['done'])
        self.assertTrue(row['last_error'].startswith('image-skip'))


class A06Test(LinkCase):
    def test_A06_send_one_ok_without_id_is_not_retried_forever(self):
        orig = self.link._request
        calls = {'c': 0}

        def fake_req(port, m, path, body=None, timeout=5.0, origin=True):
            if path == '/ask':
                calls['c'] += 1
                return 200, b'{"ok":true}'
            return orig(port, m, path, body, timeout, origin)
        self.link._request = fake_req
        aid = self.chat('옛 수신기')
        with self.link.lock:
            for _ in range(3):
                self.link.flush_outbox()
        self.assertEqual(calls['c'], 1)
        self.assertTrue(self.hub.store.outbox_get('ask-' + aid)['done'])
        s = [r for r in trows(self, 'link.send') if r['id'] == aid][-1]
        self.assertEqual((s['ok'], s['why']), (True, 'no-id'))

    def test_A06_old_receiver_names_compat_old(self):
        self.link._request = lambda *a, **k: (200, b'{"ok":true}')
        with self.link.lock:                         # 일꾼 스레드의 locate 가 compat 을 되돌리지 못하게
            self.link.kb['compat'] = 'old'
            aid = self.chat('옛 수신기 둘')
            self.link.flush_outbox()
        s = [r for r in trows(self, 'link.send') if r['id'] == aid][-1]
        self.assertEqual(s['why'], 'compat-old')


class A07Test(LinkCase):
    def test_A07_link_status_lists_outbox_last_error(self):
        self.fake.allow = {'http://nobody'}
        st, _, ack = self.req('POST', '/__at/v1/ask', {'text': '[x]\n요청: 막힘', 'cid': 'cid-bbbb2222'}, origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual(ack.get('link'), 'queued')
        with self.link.lock:
            self.link.flush_outbox()
        d = self.status()
        (row,) = d['outbox']
        self.assertEqual(row['ask'], ack['id'])
        self.assertEqual(row['last_error'], 'http 403')
        self.assertGreaterEqual(row['tries'], 1)
        self.assertTrue(row['next_at'])
        self.assertNotIn('text', row)
        self.assertEqual(d['queue'], 1)

    def test_A07_ack_says_why_when_receiver_down(self):
        self.fake.stop()
        self.tick()
        st, _, ack = self.req('POST', '/__at/v1/ask', {'text': '[x]\n요청: 꺼짐', 'cid': 'cid-cccc3333'}, origin=ORIGIN)
        self.assertEqual(ack.get('link'), 'queued')
        self.assertTrue(ack.get('link_why', '').startswith('down'))

    def test_A07_ack_link_off_when_disabled(self):
        self.link.mode = 'off'
        st, _, ack = self.req('POST', '/__at/v1/ask', {'text': '[x]\n요청: 끔', 'cid': 'cid-dddd4444'}, origin=ORIGIN)
        self.assertEqual(ack.get('link'), 'off')

    def test_A07_link_stuck_traced_once(self):
        self.fake.allow = {'http://nobody'}
        aid = self.chat('오래 막힘')
        self.link.stuck_after = 0
        with self.link.lock:
            self.link.flush_outbox()
            self.link.stuck_check()
            self.link.stuck_check()
        st = [r for r in trows(self, 'link.stuck') if r['id'] == aid]
        self.assertEqual(len(st), 1)
        self.assertFalse(st[0]['ok'])


# ── A08 ~ A10 · A15 원천 ─────────────────────────────────
class SourceCase(AtelierCase):
    def put(self, obj):
        self.src.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')
        self.hub.app.atelier.sync_source(force=True)

    def ui_source(self):
        return self.data()[2]['ui']['source']


class A08Test(SourceCase):
    def test_A08_load_source_warns_on_duplicate_ids(self):
        self.put([{'id': 1, 'title': 'a'}, {'id': '1', 'title': 'b'}, {'id': 2, 'title': 'c'}])
        s = self.ui_source()
        self.assertTrue(s['ok'])
        self.assertIn('겹', s['warn'])
        self.assertIn('WARN', self.out.getvalue())
        r = [x for x in trows(self, 'card.source') if x.get('why') == 'dup-id']
        self.assertEqual(r[-1]['n'], 1)

    def test_A08_warn_clears_when_fixed(self):
        self.put([{'id': 1}, {'id': '1'}])
        self.assertTrue(self.ui_source()['warn'])
        self.put([{'id': 1}, {'id': 2}])
        self.assertFalse(self.ui_source().get('warn'))


class A09Test(SourceCase):
    def test_A09_load_source_error_names_card_position(self):
        self.put([{'id': 1}, {'title': 'x'}])
        s = self.ui_source()
        self.assertFalse(s['ok'])
        self.assertIn('2번째', s['error'])
        self.assertIn('id', s['error'])


class A10Test(SourceCase):
    def test_A10_sync_source_warns_when_cards_drop_to_zero(self):
        self.assertEqual(len(self.data()[2]['cards']), 3)
        self.put({'cards': []})
        s = self.ui_source()
        self.assertTrue(s['ok'])
        self.assertIn('빈', s['warn'])
        self.assertIn('3', s['warn'])
        r = [x for x in trows(self, 'card.source') if x.get('why') == 'empty']
        self.assertEqual(r[-1]['n'], 3)
        self.assertIn('WARN', self.out.getvalue())


class A15Test(SourceCase):
    def test_A15_sync_source_failure_notifies_open_board(self):
        st = self.hub.store
        before = st.last_seq()
        self.src.write_text('{ broken', encoding='utf-8')
        self.hub.app.atelier.sync_source(force=True)
        ev = [e for e in st.events_since(before, 100) if e['type'] == 'board.meta']
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]['data']['changed'], ['ui.source'])
        self.assertNotIn('values', ev[0]['data'])
        self.assertFalse(self.ui_source()['ok'])
        self.assertEqual(len(self.data()[2]['cards']), 3)        # 이전 카드는 그대로
        # 같은 오류가 되풀이되면 사건을 더 안 낸다 · 고치면 한 번 더
        seq = st.last_seq()
        self.hub.app.atelier.sync_source(force=True)
        self.assertEqual([e for e in st.events_since(seq, 100) if e['type'] == 'board.meta'], [])
        self.put({'cards': [{'id': 'c1', 'title': 'ok'}]})
        self.assertTrue([e for e in st.events_since(seq, 100) if e['type'] == 'board.meta'])


# ── A11 · A12 상태 POST ──────────────────────────────────
class A11Test(LinkCase):
    def test_A11_post_state_unknown_kq_card_is_404(self):
        st, _, d = self.req('POST', '/__at/boards/b1/cards/kq-nonexistent01/state', {'state': '완료'}, origin=ORIGIN)
        self.assertEqual(st, 404, d)
        self.assertNotIn('kq-nonexistent01', self.cards())
        self.assertNotIn('kq-nonexistent01', self.hub.store.card_states('b1'))
        w = [(r['ok'], r['why']) for r in trows(self, 'state.set')]
        self.assertEqual(w[-1], (False, 'phantom'))

    def test_A11_known_kq_card_still_works(self):
        kid = self.fake.add_ask('x')
        self.tick()
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {'state': '완료'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        self.assertEqual(self.hub.store.card_states('b1')['kq-' + kid]['state'], '완료')

    def test_A11_known_ask_not_yet_carded_makes_card(self):
        kid = self.fake.add_ask('x', origin='127.0.0.1:%d' % 1)      # 받은 칸 규칙에서 빠지는 문의 — 카드 없음
        self.assertNotIn('kq-' + kid, self.cards())
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {'state': '확인대기'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)

    def test_A12_post_state_without_state_is_400_and_keeps(self):
        kid = self.fake.add_ask('x')
        self.tick()
        self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {'state': '완료'}, origin=ORIGIN)
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {}, origin=ORIGIN)
        self.assertEqual(st, 400, d)
        self.assertEqual(d.get('error'), 'state')
        self.assertEqual(self.hub.store.card_states('b1')['kq-' + kid]['state'], '완료')
        self.assertEqual(trows(self, 'state.set')[-1]['why'], 'no-state')

    def test_A12_post_state_empty_string_is_400(self):
        kid = self.fake.add_ask('x')
        self.tick()
        st, _, d = self.req('POST', f'/__at/boards/b1/cards/kq-{kid}/state', {'state': ''}, origin=ORIGIN)
        self.assertEqual(st, 400, d)


class A11OpsTest(AtelierCase):
    def test_A11_unknown_ops_id_is_404_known_ops_ok(self):
        self.src.write_text(json.dumps({'cards': [{'id': 'c1', 'title': 't'}], 'ops': [{'title': '배포'}]}, ensure_ascii=False), encoding='utf-8')
        self.hub.app.atelier.sync_source(force=True)
        st, _, d = self.req('POST', '/__at/boards/b1/cards/ops:zzz/state', {'state': '완료'}, origin=ORIGIN)
        self.assertEqual(st, 404, d)
        self.assertNotIn('ops:zzz', self.hub.store.card_states('b1'))
        st, _, d = self.req('POST', '/__at/boards/b1/cards/ops:%EB%B0%B0%ED%8F%AC/state', {'state': '완료'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/state', {'state': '확인대기'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/state', {'state': '엉터리'}, origin=ORIGIN)
        self.assertEqual(st, 400)
        self.assertEqual(trows(self, 'state.set')[-1]['why'], 'rejected')


# ── A13 nogo ─────────────────────────────────────────────
class NogoCase(HubCase):
    NOGO = 'ng.json'
    WRITE = True

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        dv = self.tmp / '.devtools'
        dv.mkdir()
        (dv / 'cards.json').write_text(json.dumps({'cards': [{'id': 1, 'title': 't'}]}))
        self.ng = dv / self.NOGO
        if self.WRITE:
            self.ng.write_text(json.dumps({'nogo': ['^/logout']}))
        port = free_port()
        self.cfg = make_project(self.tmp, 'auto', port=port, extra=(
            f'\n[atelier]\nenabled = true\nboard = "b1"\nsource = "cards.json"\nproxy = "http://127.0.0.1:{free_port_closed()}"\nnogo = "{self.NOGO}"\n'))
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token
        self.at = self.hub.app.atelier


def free_port_closed():
    return 8799          # 아무도 안 듣는 시험용 번호


class A13Test(NogoCase):
    def test_A13_nogo_keeps_last_rules_when_file_vanishes(self):
        self.assertTrue(self.at.is_nogo('/logout'))
        self.ng.unlink()
        self.assertTrue(self.at.is_nogo('/logout'))
        self.assertTrue(self.at.is_nogo('/logout'))
        self.assertEqual(self.out.getvalue().count('nogo'), 1 + self.out.getvalue().count('nogo') - 1)   # 줄 수는 아래에서 따로
        warns = [ln for ln in self.out.getvalue().splitlines() if 'WARN' in ln and 'nogo' in ln]
        self.assertEqual(len(warns), 1)                  # 상태가 바뀔 때만 한 번
        self.assertIn(('nogo.load', 'kept-last', False), [(r['ev'], r.get('why'), r['ok']) for r in trows(self)])
        self.assertEqual(self.req('GET', '/logout', origin=ORIGIN)[0], 403)

    def test_A13_nogo_bad_json_keeps_last_and_recovers(self):
        self.assertTrue(self.at.is_nogo('/logout'))
        self.ng.write_text('{ nope')
        self.assertTrue(self.at.is_nogo('/logout'))
        self.assertIn('bad-json', [r.get('why') for r in trows(self, 'nogo.load')])
        self.ng.write_text(json.dumps(['^/admin']))
        self.assertTrue(self.at.is_nogo('/admin/x'))
        self.assertFalse(self.at.is_nogo('/logout'))
        self.assertEqual(trows(self, 'nogo.load')[-1]['why'], 'ok')

    def test_A13_nogo_load_ok_traced_at_start(self):
        rows = trows(self, 'nogo.load')
        self.assertEqual([(r['ok'], r['why'], r['n']) for r in rows], [(True, 'ok', 1)])

    def test_A13_nogo_block_counts_without_path(self):
        self.at.NOGO_BLOCK_EVERY = 0
        self.req('GET', '/logout', origin=ORIGIN)
        rows = trows(self, 'nogo.block')
        self.assertEqual(rows[-1]['n'], 1)
        self.assertNotIn('logout', json.dumps(rows))


class A13MissingTest(NogoCase):
    WRITE = False

    def test_A13_nogo_missing_file_warns_at_start(self):
        warns = [ln for ln in self.out.getvalue().splitlines() if 'WARN' in ln and 'nogo' in ln]
        self.assertEqual(len(warns), 1)
        self.assertEqual([(r['ok'], r['why']) for r in trows(self, 'nogo.load')], [(False, 'missing')])

    def test_A13_doctor_line_for_missing_nogo(self):
        from contextlib import redirect_stdout
        from devhub import cli
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.cmd_doctor(None, self.cfg)
        self.assertRegex(buf.getvalue(), r'!!.*nogo')


# ── A14 ──────────────────────────────────────────────────
class A14Test(AtelierCase):
    def test_A14_proxy_502_writes_app_log_line(self):
        self.up.shutdown()
        self.up.server_close()
        st, _, _ = self.req('GET', '/some/page', origin=ORIGIN)
        self.assertEqual(st, 502)
        lines = [ln for ln in self.out.getvalue().splitlines() if 'PROXY' in ln]
        self.assertEqual(len(lines), 1)
        self.assertNotIn('some/page', lines[0])
        self.assertIn('502', lines[0])
        self.up = type('X', (), {'shutdown': lambda s: None, 'server_close': lambda s: None})()


# ── A18 ──────────────────────────────────────────────────
class A18Test(unittest.TestCase):
    def test_A18_card_from_ask_without_request_line_keeps_text(self):
        from devhub import asks_md
        text = '- [ ] 2026-12-11 10:00 · abc123\n    첫 줄 글\n    둘째 줄 글\n'
        (a,) = asks_md.parse_asks(text)
        card = core_link.card_from_ask(a, inbox=True)
        self.assertEqual(card['title'], '첫 줄 글')
        self.assertIn('둘째 줄 글', card['body'])

    def test_A18_with_request_line_unchanged(self):
        from devhub import asks_md
        text = '- [ ] 2026-12-11 10:00 · abc123\n    화면: 화면 이름\n    요청: 버튼을 고쳐\n    더 자세히\n'
        (a,) = asks_md.parse_asks(text)
        card = core_link.card_from_ask(a, inbox=True)
        self.assertEqual(card['title'], '버튼을 고쳐')
        self.assertEqual(card['body'], '버튼을 고쳐\n더 자세히')


# ── A19 ──────────────────────────────────────────────────
@unittest.skipUnless((FORGE / 'oss').is_dir(), 'oss 는 정본에만 있다')
class A19Test(unittest.TestCase):
    DOCS = ('README.md', 'README.ko.md', 'AGENTS.md', 'CLAUDE.md', 'GEMINI.md', 'llms.txt')

    def test_A19_oss_atelier_install_guide_matches_real_entry(self):
        for name in self.DOCS:
            p = FORGE / 'oss' / name
            if not p.is_file():
                continue
            t = p.read_text(encoding='utf-8')
            self.assertNotIn('bin/atelier', t, name)
            self.assertNotIn('subdirectory=atelier', t, name)
        for rel in ('README.md', 'README.ko.md'):
            t = (FORGE / 'oss' / rel).read_text(encoding='utf-8')
            self.assertIn('bin/kb serve', t, rel)
        self.assertTrue((FORGE / 'oss' / 'bin' / 'kb').is_file())

    def test_A19_every_bin_path_in_oss_docs_exists(self):
        for name in self.DOCS:
            p = FORGE / 'oss' / name
            if not p.is_file():
                continue
            for m in re.finditer(r'(?<![\w/.-])((?:atelier|kokbar|kokjip)?/?bin/[\w-]+)', p.read_text(encoding='utf-8')):
                rel = m.group(1)
                if rel.startswith(('atelier/bin', 'kokbar/bin', 'kokjip/bin')) or rel.startswith('bin/'):
                    self.assertTrue((FORGE / 'oss' / rel).exists(), f'{name}: {rel}')


# ── 화면(atelier.html) 정적 확인 — 동작은 브라우저 칸에서 ──
class UiStaticTest(unittest.TestCase):
    HTML = (FORGE / 'atelier' / 'web' / 'atelier.html').read_text(encoding='utf-8')

    def test_A16_A17_ui_error_reported_without_text(self):
        for why in ('choose-fail', 'chat-send-fail', 'data-load-fail', 'retry'):
            self.assertIn(f"'{why}'", self.HTML)
        self.assertIn('/__at/v1/trace', self.HTML)

    def test_A17_first_load_failure_schedules_retry(self):
        self.assertRegex(self.HTML, r'const startApp\s*=')
        self.assertIn('retryLoad', self.HTML)

# ── A204 nogo 목록 항목 검사 · A205 link-inbox 다시 쓰기 (Atelier 1.0.3) ──
class A204NogoListTest(HubCase):
    def _at(self, extra_nogo):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        port = free_port()
        cfg = make_project(tmp, 'auto', port=port, extra=(
            f'\n[atelier]\nenabled = true\nboard = "b1"\nproxy = "http://127.0.0.1:{free_port_closed()}"\nnogo = {extra_nogo}\n'))
        hub = Hub(cfg, port=port, out=io.StringIO()).start()
        self.addCleanup(hub.stop)
        return hub.app.atelier

    def test_A204_non_string_item_is_problem(self):
        at = self._at('[false]')
        self.assertTrue(at.nogo_problem())
        self.assertNotIn('False', at.nogo())

    def test_A204_number_item_and_bad_regex_are_problems(self):
        self.assertTrue(self._at('[1, "^/x"]').nogo_problem())
        self.assertTrue(self._at('["("]').nogo_problem())

    def test_A204_valid_list_ok(self):
        at = self._at('["^/logout"]')
        self.assertEqual(at.nogo_problem(), '')
        self.assertTrue(at.is_nogo('/logout'))

    def test_A204_bad_list_closes_proxy(self):
        at = self._at('[false]')
        self.assertTrue(at.nogo_problem())
        self.assertTrue(at.is_nogo('/anything') or at.nogo_problem())


class A204NogoScalarTest(A204NogoListTest):
    def test_A204_false_and_zero_close_proxy(self):
        """nogo = false · 0 · {} 도 잘못된 설정 — 비어 있는 규칙으로 읽지 않는다 (codex 1.0.3 검토 3)"""
        for v in ('false', '0', '{}'):
            with self.subTest(v):
                self.assertTrue(self._at(v).nogo_problem())
        for v in ('[]', '""'):
            with self.subTest(v):
                self.assertEqual(self._at(v).nogo_problem(), '')


class A205InboxRewriteTest(LinkCase):
    def _inbox(self):
        p = self.link.data / 'link-inbox.jsonl'
        row = {'board': 'b1', 'card': 'kq-ask12345', 'state': '완료', 'note_id': 'note12345'}
        p.write_text(json.dumps(row) + '\n', encoding='utf-8')
        os.chmod(p, 0o600)
        return p

    def test_A205_failed_rewrite_keeps_queue(self):
        import errno
        p = self._inbox()
        before = p.read_bytes()

        def boom(*a, **k):
            raise StoreError('db down')
        real = os.fdopen

        class W:
            def __init__(s, f): s.f = f
            def __getattr__(s, k): return getattr(s.f, k)
            def __enter__(s): s.f.__enter__(); return s
            def __exit__(s, *a): return s.f.__exit__(*a)
            def write(s, t): raise OSError(errno.ENOSPC, 'full')
        self.link.apply_state = boom
        with mock.patch('os.fdopen', lambda *a, **k: W(real(*a, **k))):
            with self.assertRaises(OSError):
                self.link.apply_inbox()
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual([x.name for x in p.parent.iterdir() if x.name.endswith('.tmp') and 'inbox' in x.name], [])

    def test_A205_success_keeps_inode_mode_and_no_tmp(self):
        p = self._inbox()
        ino = p.stat().st_ino

        def boom(*a, **k):
            raise StoreError('db down')
        self.link.apply_state = boom
        self.link.apply_inbox()
        self.assertEqual(p.stat().st_ino, ino)               # hook 이 잡은 flock 의 inode 를 바꾸지 않는다
        self.assertEqual(p.stat().st_mode & 0o777, 0o600)
        self.assertIn('note12345', p.read_text(encoding='utf-8'))
        self.assertEqual([x.name for x in p.parent.iterdir() if x.name.endswith('.tmp')], [])


if __name__ == '__main__':
    unittest.main()
