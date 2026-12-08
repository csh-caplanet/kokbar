"""저장소 — SQLite · JSONL 이 같은 인터페이스로 같은 결과를 내는지. JSONL 은 여러 프로세스 공유 · 쓰기 실패도 본다."""
import os
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401 — core 를 sys.path 에 넣는다
from devhub import store as store_mod
from devhub.db import SqliteStore
from devhub.store import Conflict, NotFound, StoreError
from devhub.store_jsonl import JsonlStore


def ask(i, **kw):
    return dict({'id': f'a{i}', 'text': f'[로컬 화면 문의]\n종류: 요청\n요청: 버튼색 바꿔줘 {i}', 'request': f'버튼색 바꿔줘 {i}',
                 'created_at': f'2026-09-30T00:00:0{i}Z'}, **kw)


class StoreContract:
    """두 저장소가 같이 통과해야 하는 약속."""

    def open(self):
        raise NotImplementedError

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.s = self.open()

    def tearDown(self):
        self.s.close()
        self._tmp.cleanup()

    def test_create_get_list(self):
        for i in range(3):
            row, seq = self.s.create_ask(ask(i))
            self.assertEqual(seq, i + 1)
        self.assertEqual(self.s.get_ask('a1')['request'], '버튼색 바꿔줘 1')
        self.assertEqual([a['id'] for a in self.s.list_asks()], ['a2', 'a1', 'a0'])   # 최신부터
        self.assertEqual(len(self.s.list_asks(limit=2)), 2)
        self.assertEqual(len(self.s.list_asks(q='바꿔줘 1')), 1)
        with self.assertRaises(Conflict):
            self.s.create_ask(ask(1))
        self.assertIsNone(self.s.get_ask('없음'))

    def test_claim_conflict_and_done(self):
        self.s.create_ask(ask(1))
        a, seq = self.s.claim('a1', 'claude')
        self.assertEqual((a['status'], a['claimed_by']), ('claimed', 'claude'))
        self.assertIsNotNone(seq)
        self.assertIsNone(self.s.claim('a1', 'claude')[1])      # 이미 내 것 — 이벤트 없음
        with self.assertRaises(Conflict):
            self.s.claim('a1', 'codex')
        with self.assertRaises(NotFound):
            self.s.claim('없음', 'codex')
        self.assertEqual([x['id'] for x in self.s.pending_asks('claude')], ['a1'])
        self.assertEqual(self.s.pending_asks('codex'), [])
        a, _ = self.s.set_result('a1', 'claude', '고침 → x.css', done=True)
        self.assertEqual((a['status'], a['result']), ('done', '고침 → x.css'))
        with self.assertRaises(Conflict):
            self.s.claim('a1', 'claude')

    def test_replies_events_cancel(self):
        self.s.create_ask(ask(1))
        rep, seq = self.s.add_reply('보는 중', ask_id='a1', kind='진행')
        self.assertEqual(self.s.list_replies(ask='a1')[0]['text'], '보는 중')
        a, _ = self.s.cancel('a1', '사람', 'no=1')
        self.assertEqual(a['status'], 'cancelled')
        types = [e['type'] for e in self.s.events_since(0)]
        self.assertEqual(types, ['ask.created', 'reply', 'ask.cancelled'])
        self.assertEqual([e['seq'] for e in self.s.events_since(1)], [2, 3])
        self.assertEqual(self.s.events_since(0, types=['reply'])[0]['data']['reply']['id'], rep['id'])
        self.assertEqual(self.s.last_seq(), 3)

    def test_counts_stats_cards(self):
        self.s.create_ask(ask(1))
        self.s.create_ask(ask(2, kind='질문'))
        self.s.set_result('a2', 's', '답', done=True)
        c = self.s.ask_counts(('요청', '질문'))
        self.assertEqual((c['total'], c['open']), (2, 1))
        self.assertEqual(c['kinds']['질문'], {'total': 1, 'open': 0})
        self.assertEqual({r['key']: r['total'] for r in self.s.stats('kind')}, {'요청': 1, '질문': 1})
        self.s.set_card_state('b', 'c1', '처리중', '세션', '보는 중')
        self.assertEqual(self.s.card_states('b')['c1']['state'], '처리중')
        ch, total = self.s.upsert_cards('b', [{'id': 'c1', 't': 1}, {'id': 'c2', 't': 2}])
        self.assertEqual((ch, total), (2, 2))
        self.assertEqual(self.s.upsert_cards('b', [{'id': 'c1', 't': 1}, {'id': 'c2', 't': 3}])[0], 1)   # 바뀐 카드만
        self.s.set_proposal('b', 'c1', {'q': '?', 'options': [{'key': 'A'}, {'key': 'B'}]}, by='세션')
        self.s.choose_proposal('b', 'c1', 'B', '사람')
        self.s.add_vote('b', 'c1', 'codex', 'B', '짧다')
        p = self.s.proposals('b')['c1']
        self.assertEqual((p['chosen'], len(p['votes'])), ('B', 1))

    def test_reopen_keeps_everything(self):
        self.s.create_ask(ask(1))
        self.s.claim('a1', 'claude')
        self.s.add_reply('끝', ask_id='a1', kind='완료')
        self.s.consumer_seen('claude', 2)
        self.s.close()
        self.s = self.open()
        self.assertEqual(self.s.get_ask('a1')['claimed_by'], 'claude')
        self.assertEqual(len(self.s.list_replies()), 1)
        self.assertEqual(self.s.last_seq(), 3)
        self.assertEqual(self.s.consumers()['claude']['last_seq'], 2)

    def test_import_batch_idempotent(self):
        payload = {'asks': [ask(1, status='done', result='옛 결과')], 'replies': [{'id': 'r1', 'ts': '2026-09-30T00:00:00Z', 'ask_id': 'a1', 'text': '말'}],
                   'states': [{'board': 'b', 'card_id': 'c1', 'state': '완료', 'by': '사람', 'at': '2026-09-30T00:00:00Z', 'note': ''}],
                   'proposals': [{'board': 'b', 'card_id': 'c1', 'json': {'options': [{'key': 'A'}]}, 'chosen': 'A', 'by': 's', 'at': 'x'}],
                   'votes': [{'board': 'b', 'card_id': 'c1', 'voter': 'codex', 'pick': 'A', 'why': '', 'at': 'x'}],
                   'cancels': [{'id': 'a1', 'at': 'x'}]}
        n = self.s.import_batch(payload, 'src')
        self.assertEqual(n, {'asks': 1, 'replies': 1, 'states': 1, 'proposals': 1, 'votes': 1, 'cancels': 0})   # 끝난 문의는 취소 안 함
        self.assertEqual(self.s.import_batch(payload, 'src'), dict.fromkeys(n, 0))
        self.assertEqual(self.s.get_ask('a1')['result'], '옛 결과')

    def test_import_batch_same_reply_id_twice_in_one_batch(self):
        """한 묶음 안에 같은 id 의 말이 두 번 — 두 저장소 모두 한 번만 넣는다 (공개판 시험 자료로 드러남)"""
        rep = {'id': 'r1', 'ts': '2026-09-30T00:00:00Z', 'ask_id': 'a1', 'text': '말'}
        n = self.s.import_batch({'asks': [ask(1)], 'replies': [rep, dict(rep)]}, 'src')
        self.assertEqual(n['replies'], 1)
        self.assertEqual(len(self.s.list_replies()), 1)
        self.assertEqual(len(self.open().list_replies()), 1)


    # ── 연동 (2026-12-04 W5) — link_outbox 대기열 · ask_links 짝 · 카드 한 장 넣기 ──
    def test_outbox_add_due_retry_done(self):
        t0 = '2026-12-04T00:00:00Z'
        row, seq = self.s.outbox_add('kokbar.ask', {'cid': 'x1', 'text': '안녕'}, id='ob1', now=t0)
        self.assertIsNotNone(seq)
        self.assertEqual((row['id'], row['kind'], row['tries'], row['done'], row['next_at']), ('ob1', 'kokbar.ask', 0, False, t0))
        self.assertEqual(row['body'], {'cid': 'x1', 'text': '안녕'})
        again, seq2 = self.s.outbox_add('kokbar.ask', {'cid': 'x1'}, id='ob1', now=t0)   # 같은 id 는 한 번만
        self.assertIsNone(seq2)
        self.assertEqual(again['body']['text'], '안녕')
        self.s.outbox_add('kokbar.ask', {'cid': 'x2'}, id='ob2', now=t0)
        self.assertEqual([r['id'] for r in self.s.outbox_due(now=t0)], ['ob1', 'ob2'])
        self.assertEqual(self.s.outbox_count(), 2)
        # 실패 → 1 · 2 · 4 … 60초 뒤로
        waits = []
        for _ in range(8):
            r, _ = self.s.outbox_fail('ob1', '연결 거부', now=t0)
            waits.append(r['next_at'])
        self.assertEqual(waits[:3], ['2026-12-04T00:00:01Z', '2026-12-04T00:00:02Z', '2026-12-04T00:00:04Z'])
        self.assertEqual(waits[-1], '2026-12-04T00:01:00Z')
        r = self.s.outbox_get('ob1')
        self.assertEqual((r['tries'], r['last_error']), (8, '연결 거부'))
        self.assertEqual([x['id'] for x in self.s.outbox_due(now=t0)], ['ob2'])
        self.assertEqual([x['id'] for x in self.s.outbox_due(now='2026-12-04T00:01:00Z')], ['ob1', 'ob2'])
        d, seq3 = self.s.outbox_done('ob2', now=t0)
        self.assertTrue(d['done'])
        self.assertIsNotNone(seq3)
        self.assertIsNone(self.s.outbox_done('ob2')[1])                    # 이미 끝남 — 이벤트 없음
        self.assertEqual(self.s.outbox_count(), 1)
        self.assertEqual([x['id'] for x in self.s.outbox_list()], ['ob1'])
        self.assertEqual([x['id'] for x in self.s.outbox_list(include_done=True)], ['ob1', 'ob2'])
        with self.assertRaises(NotFound):
            self.s.outbox_fail('없음')
        types = [e['type'] for e in self.s.events_since(0)]
        self.assertEqual(types[:2], ['outbox.add', 'outbox.add'])
        self.assertEqual(types.count('outbox.retry'), 8)
        self.assertEqual(types[-1], 'outbox.done')
        self.s.close()
        self.s = self.open()                                                # 다시 열어도 같다
        self.assertEqual(self.s.outbox_get('ob1')['tries'], 8)
        self.assertTrue(self.s.outbox_get('ob2')['done'])

    def test_ask_links(self):
        row, seq = self.s.link_ask('b', atelier='at1')
        self.assertIsNotNone(seq)
        self.assertEqual((row['atelier_ask'], row['kokbar_ask'], row['card_id']), ('at1', None, None))
        row2, seq2 = self.s.link_ask('b', atelier='at1', kokbar='kb1')       # 짝 채우기
        self.assertEqual((row2['id'], row2['kokbar_ask']), (row['id'], 'kb1'))
        self.assertIsNotNone(seq2)
        self.assertIsNone(self.s.link_ask('b', kokbar='kb1', atelier='at1')[1])   # 바뀐 것 없음
        self.s.link_ask('b', kokbar='kb1', card='kq-kb1')
        self.assertEqual(self.s.ask_link('b', card='kq-kb1')['atelier_ask'], 'at1')
        self.assertEqual(self.s.ask_link('b', kokbar='kb1')['card_id'], 'kq-kb1')
        self.assertIsNone(self.s.ask_link('다른보드', kokbar='kb1'))
        self.s.link_ask('b', kokbar='kb2', card='kq-kb2')
        with self.assertRaises(Conflict):                                    # 이미 다른 짝이 있는 두 id 를 묶지 않는다
            self.s.link_ask('b', atelier='at1', kokbar='kb2')
        with self.assertRaises(Conflict):
            self.s.link_ask('b', atelier='at1', kokbar='kb9')                # at1 의 짝은 이미 kb1
        with self.assertRaises(StoreError):
            self.s.link_ask('b', card='c')                                   # 문의 id 하나는 있어야 한다
        self.assertEqual([(x['atelier_ask'], x['kokbar_ask']) for x in self.s.ask_links('b')], [('at1', 'kb1'), (None, 'kb2')])
        ev = [e for e in self.s.events_since(0) if e['type'] == 'ask.linked']
        self.assertEqual(len(ev), 4)
        self.assertEqual(ev[-1]['data']['link']['kokbar_ask'], 'kb2')
        self.s.close()
        self.s = self.open()
        self.assertEqual(len(self.s.ask_links('b')), 2)

    def test_put_card_one(self):
        self.s.upsert_cards('b', [{'id': 'c1', 't': 1}], title='보드', source_path='/x/data.json')
        changed, seq = self.s.put_card('b', {'id': 'kq-a1', 'title': '문의'}, by='kb')
        self.assertTrue(changed)
        self.assertIsNotNone(seq)
        self.assertEqual(self.s.put_card('b', {'id': 'kq-a1', 'title': '문의'})[0], False)   # 같으면 그대로
        self.assertEqual(self.s.put_card('b', {'id': 'kq-a1', 'title': '고친 문의'})[0], True)
        self.assertEqual([c['id'] for c in self.s.cards('b')], ['c1', 'kq-a1'])
        self.assertEqual(self.s.cards('b')[1]['title'], '고친 문의')
        with self.assertRaises(StoreError):
            self.s.put_card('b', {'title': 'id 없음'})


class SqliteStoreTest(StoreContract, unittest.TestCase):
    def open(self):
        return SqliteStore(self.dir / 'hub.db')

    def test_wal_and_schema(self):
        c = self.s._conn()
        self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0], 'wal')
        self.assertEqual(c.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], '3')   # 3: 연동 표 (2026-12-04)
        self.assertEqual(self.s.integrity(), 'ok')


    def test_migrate_2_to_3(self):
        """스키마 2 DB(연동 표 없음)를 열면 3 으로 올리고 표를 만든다 — 기존 기록은 그대로"""
        self.s.create_ask(ask(1))
        c = self.s._conn()
        c.execute('DROP TABLE link_outbox')
        c.execute('DROP TABLE ask_links')
        c.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
        self.s.close()
        self.s = self.open()
        c = self.s._conn()
        self.assertEqual(c.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], '3')
        self.assertEqual(self.s.get_ask('a1')['id'], 'a1')
        self.s.outbox_add('k', {}, id='o')
        self.s.link_ask('b', kokbar='k1')
        self.assertEqual(self.s.outbox_count(), 1)


class JsonlStoreTest(StoreContract, unittest.TestCase):
    def open(self):
        return JsonlStore(self.dir)

    def test_two_instances_share_file(self):
        other = JsonlStore(self.dir)          # 다른 프로세스 흉내 — 같은 파일
        other.create_ask(ask(1))
        self.assertEqual(self.s.get_ask('a1')['id'], 'a1')
        self.s.claim('a1', 'claude')
        with self.assertRaises(Conflict):     # 남이 쓴 것을 읽고 나서 검사한다
            other.claim('a1', 'codex')
        self.assertEqual(self.s.last_seq(), other.last_seq())

    def test_torn_tail_then_write_then_restart(self):
        """원장 끝 줄이 쓰다 만 채(쓰던 프로세스가 죽음) — 그 뒤 기록이 남고 다시 켜진다 (공개판 4차 확인 C-2, 정본에서도 재현)"""
        self.s.set_card_state('b', 'c1', '처리중', 'w')
        with self.s.path.open('ab') as f:
            f.write(b'{"seq":2,"type":"ask.cre')                 # 잘린 줄 (열린 저장소가 있는 채)
        self.s.set_card_state('b', 'c2', '완료', 'w')               # 이미 열려 있던 저장소가 쓴다
        s2 = JsonlStore(self.dir)                                  # 재시작
        self.assertEqual(s2.card_states('b')['c2']['state'], '완료')
        with self.s.path.open('ab') as f:
            f.write(b'{"seq":9,"ty')                              # 또 잘림 → 이번에는 열 때 치운다
        s3 = JsonlStore(self.dir)
        s3.set_card_state('b', 'c3', '보류', 'w')
        s4 = JsonlStore(self.dir)
        self.assertEqual({k: v['state'] for k, v in s4.card_states('b').items()}, {'c1': '처리중', 'c2': '완료', 'c3': '보류'})
        self.assertEqual(s4.last_seq(), 3)
        self.assertIn(b'"type":"ask.cre', (self.dir / 'events.jsonl.torn').read_bytes())
        self.assertTrue(self.s.path.read_bytes().endswith(b'\n'))

    def test_broken_last_line_skipped_on_read(self):
        """옛 결함이 남긴 깨진 마지막 줄(잘린 줄 + 다음 기록) — 건너뛰고 열리며, 그 뒤 기록도 남는다"""
        self.s.set_card_state('b', 'c1', '처리중', 'w')
        with self.s.path.open('ab') as f:
            f.write(b'{"seq":2,"type":"ask.cre{"seq":2}\n')
        s = JsonlStore(self.dir)
        self.assertEqual(s.card_states('b')['c1']['state'], '처리중')
        s.set_card_state('b', 'c2', '완료', 'w')
        self.assertEqual(JsonlStore(self.dir).card_states('b')['c2']['state'], '완료')

    def test_broken_middle_line_is_store_error(self):
        """가운데 줄이 깨진 원장은 말없이 넘기지 않는다 — StoreError"""
        self.s.set_card_state('b', 'c1', '처리중', 'w')
        good = self.s.path.read_bytes()
        with self.s.path.open('ab') as f:
            f.write(b'{"seq":2,"ty\n' + good.replace(b'"seq": 1', b'"seq": 3').replace(b'"seq":1', b'"seq":3'))
        with self.assertRaises(StoreError):
            JsonlStore(self.dir)

    def test_write_failure_is_error(self):
        os.chmod(self.s.path, 0o444)
        try:
            with self.assertRaises(StoreError):
                self.s.create_ask(ask(1))
        finally:
            os.chmod(self.s.path, 0o644)


class OpenStoreTest(unittest.TestCase):
    def test_backend_chosen_once(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = support.make_project(t, 'auto')
            s = store_mod.open_store(cfg)
            self.assertEqual(s.backend, 'sqlite')
            s.close()
            self.assertEqual((Path(cfg.data_dir) / 'backend').read_text().strip(), 'sqlite')
            cfg2 = support.make_project(t, 'jsonl')            # 쓰는 중에 설정만 바꿔도 몰래 넘어가지 않는다
            with self.assertRaises(StoreError):
                store_mod.open_store(cfg2)

    def test_jsonl_when_configured(self):
        with tempfile.TemporaryDirectory() as t:
            s = store_mod.open_store(support.make_project(t, 'jsonl'))
            self.assertEqual(s.backend, 'jsonl')


if __name__ == '__main__':
    unittest.main()
