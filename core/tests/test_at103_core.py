"""Atelier 1.0.3 — A202(FTS 다시 채우기) · A203(session_wait 커서 차례)."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

import support  # noqa: F401  (경로 설정)
from devhub import sse
from devhub.bus import Bus
from devhub.db import SqliteStore


class At103(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = SqliteStore(self.root / 'hub.db')

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_A202_fts_backfills_existing_asks(self):
        if not self.store.fts:
            self.skipTest('no trigram')
        self.store._conn().execute('DROP TABLE asks_fts')
        self.store.fts = False
        self.store.create_ask({'id': 'older001', 'text': '이전 문의 검색검증', 'request': '검색검증'})
        self.store.close()
        self.store = SqliteStore(self.root / 'hub.db')
        self.assertTrue(self.store.fts)
        self.assertEqual([r['id'] for r in self.store.list_asks(q='검색검증')], ['older001'])

    def test_A202_no_refill_when_table_exists(self):
        if not self.store.fts:
            self.skipTest('no trigram')
        self.store.create_ask({'id': 'a0000001', 'text': '검색검증 하나', 'request': 'x'})
        self.store.close()
        self.store = SqliteStore(self.root / 'hub.db')
        n = self.store._conn().execute('SELECT count(*) FROM asks_fts').fetchone()[0]
        self.assertEqual(n, 1)   # 중복으로 채우지 않는다

    def _old_db(self):
        if not self.store.fts:
            self.skipTest('no trigram')
        self.store._conn().execute('DROP TABLE asks_fts')
        self.store.fts = False
        self.store.create_ask({'id': 'older001', 'text': '이전 문의 검색검증', 'request': '검색검증'})
        self.store.close()

    def test_A202_failed_fill_reopen_retries(self):
        """채우기가 실패하면 표도 남기지 않는다 — 다음에 열 때 다시 채운다 (codex 1.0.3 검토 1)"""
        import sqlite3
        self._old_db()
        real = SqliteStore._conn
        def conn(st):
            c = real(st)
            class C:
                def __getattr__(s, k): return getattr(c, k)
                def execute(s, q, *a):
                    if q.startswith('INSERT INTO asks_fts') and 'SELECT' in q:
                        raise sqlite3.OperationalError('database or disk is full')
                    return c.execute(q, *a)
            return C()
        with mock.patch.object(SqliteStore, '_conn', conn):
            try:
                SqliteStore(self.root / 'hub.db').close()
            except Exception:
                pass
        self.store = SqliteStore(self.root / 'hub.db')
        self.assertEqual([r['id'] for r in self.store.list_asks(q='검색검증')], ['older001'])

    def test_A202_two_connections_backfill_once(self):
        """두 연결이 동시에 처음 열어도 문의마다 색인 한 줄 (codex 1.0.3 검토 2) — 앞 연결이 표가 없다고 본 직후 다른 연결이 연다"""
        import sqlite3
        import threading
        self._old_db()
        real = sqlite3.Connection.execute
        other = []

        def ex(c, q, *a):
            r = real(c, q, *a)
            if q.startswith("SELECT 1 FROM sqlite_master WHERE name='asks_fts'") and not other:
                t = threading.Thread(target=lambda: SqliteStore(self.root / 'hub.db').close())
                other.append(t)
                t.start()
                t.join(0.5)   # 다른 연결이 끼어들 틈 — 고친 뒤에는 잠금에서 기다린다
            return r

        class Conn(sqlite3.Connection):
            execute = ex
        real_connect = sqlite3.connect
        with mock.patch('sqlite3.connect', lambda *a, **k: real_connect(*a, factory=Conn, **k)):
            self.store = SqliteStore(self.root / 'hub.db')
        other[0].join(10)
        n = self.store._conn().execute("SELECT count(*) FROM asks_fts WHERE id='older001'").fetchone()[0]
        self.assertEqual(n, 1)

    def test_A203_wait_rechecks_after_cursor_snapshot(self):
        bus = Bus(self.store)
        app = NS(store=self.store, bus=bus, stopping=False)
        original = sse.next_for
        calls = 0

        def arrival(store, name, claim):
            nonlocal calls
            calls += 1
            r = original(store, name, claim)
            if calls == 1:
                store.create_ask({'id': 'duringwait', 'text': '요청: 확인', 'request': '확인'})
                bus.notify()
            return r
        t = time.monotonic()
        with mock.patch.object(sse, 'next_for', arrival):
            resp = sse.session_wait(NS(query={'as': 'codex', 'timeout': '1'}), app)
        self.assertIsNotNone(json.loads(resp.body)['ask'])


if __name__ == '__main__':
    unittest.main()
