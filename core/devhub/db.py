"""SQLite 저장소 (정본) — WAL · busy_timeout · 스레드마다 연결 하나.

모든 변경 = events 한 줄 + 조회 표 갱신을 BEGIN IMMEDIATE 한 트랜잭션으로. 실패하면 StoreError 로 올린다.
스키마는 schema.sql. 버전은 meta.schema_version (SCHEMA_VERSION 보다 새 DB 면 열지 않는다).
WAL 파일(hub.db-wal · -shm)이 생기므로 data/ 를 iCloud · Dropbox 같은 동기화 폴더에 두지 않는다. 백업은 backup() (VACUUM INTO).
"""
import json
import sqlite3
import threading
from pathlib import Path

from . import link as link_mod
from .store import (OPEN_STATUSES, Common, Conflict, NotFound, StoreError, ask_row, make_test_run, merge_work_item, work_key, new_id,
                    now_utc, status_filter)

SCHEMA_VERSION = 3
SCHEMA = Path(__file__).with_name('schema.sql')
MIGRATIONS = {   # {옛 버전: "그 버전 → 다음 버전 SQL"} — 스키마를 바꿀 때 채운다
    1: "",        # 1 → 2: 검증 장부 표(work_items · test_runs). schema.sql 의 CREATE IF NOT EXISTS 가 먼저 만든다
    2: "",        # 2 → 3: 연동 표(link_outbox · ask_links, 2026-12-04). 위와 같이 schema.sql 이 먼저 만든다 (있는 표는 그대로)
}

ASK_COLS = ('id', 'created_at', 'kind', 'kind_guess', 'status', 'text', 'request', 'url', 'screen', 'width',
            'selected', 'pins', 'board', 'card_id', 'claimed_by', 'claimed_at', 'done_at', 'result', 'source')


def _dumps(v):
    return json.dumps(v, ensure_ascii=False, separators=(',', ':'))


class SqliteStore(Common):
    backend = 'sqlite'

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._conns = {}
        self._clock = threading.Lock()
        self._wlock = threading.Lock()
        self.fts = False
        try:
            self._init(self._conn())
        except sqlite3.Error as e:
            raise StoreError(f'SQLite 를 열지 못했다 ({self.path}): {e}')

    # ── 연결 ────────────────────────────────────────────
    def _conn(self):
        """이 스레드의 연결. HTTP 는 요청마다 스레드가 새로 생기므로 스레드가 끝나면 연결도 닫힌다(_Holder)."""
        h = getattr(self._local, 'h', None)
        if h is None:
            c = sqlite3.connect(str(self.path), timeout=5, isolation_level=None, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute('PRAGMA journal_mode=WAL')
            c.execute('PRAGMA synchronous=NORMAL')
            c.execute('PRAGMA busy_timeout=5000')
            c.execute('PRAGMA foreign_keys=ON')
            h = self._local.h = _Holder(self, c)
            with self._clock:
                self._conns[id(c)] = c
        return h.c

    def _init(self, c):
        with self._wlock:
            c.execute('BEGIN IMMEDIATE')
            try:
                for stmt in _split_sql(SCHEMA.read_text(encoding='utf-8')):
                    c.execute(stmt)
                row = c.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
                try:
                    ver = int(row['value']) if row else 0
                except (TypeError, ValueError):
                    raise StoreError(f'DB 의 schema_version 값이 숫자가 아니다 ({row["value"]!r}) — hub.db 가 깨졌다. 백업에서 되돌리거나 data/ 를 옮겨 둔다')
                if ver > SCHEMA_VERSION:
                    raise StoreError(f'DB 스키마({ver})가 이 코드({SCHEMA_VERSION})보다 새것이다 — 코드를 올린다')
                while 0 < ver < SCHEMA_VERSION:
                    for stmt in _split_sql(MIGRATIONS[ver]):
                        c.execute(stmt)
                    ver += 1
                c.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))
                c.execute('COMMIT')
            except BaseException:
                c.execute('ROLLBACK')
                raise
        try:   # 한국어 검색(trigram). 없는 빌드면 LIKE 로 찾는다
            with self._wlock:   # 확인 · 만들기 · 채우기를 한 트랜잭션으로 — 실패하면 표도 남기지 않아 다음에 다시 채우고, 두 연결이 같이 열어도 한 번만 채운다 (A202)
                c.execute('BEGIN IMMEDIATE')
                try:
                    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='asks_fts'").fetchone():
                        c.execute("CREATE VIRTUAL TABLE asks_fts USING fts5(id UNINDEXED, text, result, tokenize='trigram')")
                        c.execute('INSERT INTO asks_fts(id, text, result) SELECT id, text, result FROM asks')
                    c.execute('COMMIT')
                except BaseException:
                    c.execute('ROLLBACK')
                    raise
            self.fts = True
        except sqlite3.Error:
            self.fts = False

    def close(self):
        with self._clock:
            conns, self._conns = list(self._conns.values()), {}
        for c in conns:
            try:
                c.close()
            except sqlite3.Error:
                pass
        self._local = threading.local()

    def _tx(self, fn):
        c = self._conn()
        with self._wlock:
            try:
                c.execute('BEGIN IMMEDIATE')
            except sqlite3.Error as e:
                raise StoreError(f'쓰기를 시작하지 못했다: {e}')
            try:
                out = fn(c)
                c.execute('COMMIT')
                return out
            except StoreError:
                c.execute('ROLLBACK')
                raise
            except sqlite3.Error as e:
                c.execute('ROLLBACK')
                raise StoreError(f'쓰지 못했다: {e}')
            except BaseException:
                c.execute('ROLLBACK')
                raise

    def _event(self, c, type_, actor='', data=None, ref_type=None, ref_id=None, board=None, ts=None):
        cur = c.execute('INSERT INTO events(ts, board, type, actor, ref_type, ref_id, data) VALUES(?,?,?,?,?,?,?)',
                        (ts or now_utc(), board, type_, actor or '', ref_type, ref_id, _dumps(data or {})))
        return cur.lastrowid

    def self_test(self):
        self._tx(lambda c: c.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('opened_at', ?)", (now_utc(),)))

    def integrity(self):
        return self._conn().execute('PRAGMA quick_check').fetchone()[0]

    def backup(self, dest):
        self._conn().execute('VACUUM INTO ?', (str(dest),))

    # ── 원장 ────────────────────────────────────────────
    def last_seq(self):
        return self._conn().execute('SELECT coalesce(max(seq), 0) FROM events').fetchone()[0]

    def events_since(self, seq, limit=500, types=None):
        rows = self._conn().execute('SELECT * FROM events WHERE seq > ? ORDER BY seq LIMIT ?', (int(seq), int(limit))).fetchall()
        out = [_event_dict(r) for r in rows]
        if types:
            out = [e for e in out if _type_match(e['type'], types)]
        return out

    def emit(self, type_, actor='', data=None, ref_type=None, ref_id=None, board=None):
        return self._tx(lambda c: self._event(c, type_, actor, data, ref_type, ref_id, board))

    # ── 문의 ────────────────────────────────────────────
    def _ask(self, c, ask_id):
        r = c.execute('SELECT * FROM asks WHERE id = ?', (ask_id,)).fetchone()
        if not r:
            return None
        d = _ask_dict(r)
        d['images'] = [dict(x) for x in c.execute('SELECT n, path, mime, bytes, sha256 FROM ask_images WHERE ask_id = ? ORDER BY n', (ask_id,))]
        return d

    def _insert_ask(self, c, row):
        c.execute(f'INSERT INTO asks({",".join(ASK_COLS)}) VALUES({",".join("?" * len(ASK_COLS))})',
                  tuple(_ask_val(k, row[k]) for k in ASK_COLS))
        for i, im in enumerate(row.get('images') or []):
            c.execute('INSERT INTO ask_images(ask_id, n, path, mime, bytes, sha256) VALUES(?,?,?,?,?,?)',
                      (row['id'], im.get('n', i + 1), im['path'], im.get('mime', ''), im.get('bytes', 0), im.get('sha256', '')))
        if self.fts:
            c.execute('INSERT INTO asks_fts(id, text, result) VALUES(?,?,?)', (row['id'], row['text'], row['result']))

    def _fts_result(self, c, ask_id, result):
        if self.fts:
            c.execute('UPDATE asks_fts SET result = ? WHERE id = ?', (result, ask_id))

    def create_ask(self, row, actor='browser'):
        row = ask_row(**row)
        if not row['id']:
            row['id'] = new_id()

        def go(c):
            if c.execute('SELECT 1 FROM asks WHERE id = ?', (row['id'],)).fetchone():
                raise Conflict(f'같은 id 의 문의가 있다: {row["id"]}')
            self._insert_ask(c, row)
            seq = self._event(c, 'ask.created', actor, {'ask': row}, 'ask', row['id'], row['board'], row['created_at'])
            return row, seq
        return self._tx(go)

    def get_ask(self, ask_id):
        return self._ask(self._conn(), ask_id)

    def list_asks(self, status=None, kind=None, q=None, card=None, limit=None, before=None):
        where, args = [], []
        sts = status_filter(status)
        if sts is not None:
            if not sts:
                return []
            where.append(f'status IN ({",".join("?" * len(sts))})')
            args += list(sts)
        if kind:
            where.append('kind = ?')
            args.append(kind)
        if card:
            where.append('card_id = ?')
            args.append(card)
        if before:
            where.append('created_at < ?')
            args.append(before)
        if q:
            if self.fts and len(q) >= 3:
                where.append('id IN (SELECT id FROM asks_fts WHERE asks_fts MATCH ?)')
                args.append('"' + q.replace('"', '""') + '"')
            else:
                where.append("(text LIKE ? ESCAPE '\\' OR result LIKE ? ESCAPE '\\')")
                like = '%' + q.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
                args += [like, like]
        sql = 'SELECT * FROM asks' + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY created_at DESC, rowid DESC'
        if limit:
            sql += f' LIMIT {int(limit)}'
        c = self._conn()
        rows = [_ask_dict(r) for r in c.execute(sql, args)]
        imgs = {}
        if rows:
            ids = [r['id'] for r in rows]
            for i in range(0, len(ids), 500):
                part = ids[i:i + 500]
                for x in c.execute(f'SELECT * FROM ask_images WHERE ask_id IN ({",".join("?" * len(part))}) ORDER BY n', part):
                    imgs.setdefault(x['ask_id'], []).append({k: x[k] for k in ('n', 'path', 'mime', 'bytes', 'sha256')})
        for r in rows:
            r['images'] = imgs.get(r['id'], [])
        return rows

    def all_asks(self):
        return [dict(r) for r in self._conn().execute('SELECT id, kind, status, created_at FROM asks')]

    def known_ids(self, what='asks'):
        table = {'asks': 'asks', 'replies': 'replies'}[what]
        return {r[0] for r in self._conn().execute(f'SELECT id FROM {table}')}

    def pending_asks(self, consumer):
        rows = self._conn().execute(
            "SELECT id FROM asks WHERE status = 'open' OR (status = 'claimed' AND claimed_by = ?) ORDER BY created_at, rowid",
            (consumer,)).fetchall()
        return [self.get_ask(r[0]) for r in rows]

    def claim(self, ask_id, actor):
        def go(c):
            a = self._ask(c, ask_id)
            if not a:
                raise NotFound(f'문의가 없다: {ask_id}')
            if a['status'] == 'claimed' and a['claimed_by'] == actor:
                return a, None   # 이미 내 것 — 다시 알리지 않는다
            if a['status'] != 'open':
                raise Conflict(f'이미 {a["claimed_by"] or a["status"]}', a)
            at = now_utc()
            c.execute("UPDATE asks SET status='claimed', claimed_by=?, claimed_at=? WHERE id=?", (actor, at, ask_id))
            seq = self._event(c, 'ask.claimed', actor, {'id': ask_id, 'by': actor, 'at': at}, 'ask', ask_id, a['board'])
            a.update(status='claimed', claimed_by=actor, claimed_at=at)
            return a, seq
        return self._tx(go)

    def set_result(self, ask_id, actor, result, done=True):
        def go(c):
            a = self._ask(c, ask_id)
            if not a:
                raise NotFound(f'문의가 없다: {ask_id}')
            at = now_utc()
            if done:
                c.execute("UPDATE asks SET status='done', done_at=?, result=? WHERE id=?", (at, result, ask_id))
                a.update(status='done', done_at=at, result=result)
            else:
                c.execute('UPDATE asks SET result=? WHERE id=?', (result, ask_id))
                a.update(result=result)
            self._fts_result(c, ask_id, result)
            seq = self._event(c, 'ask.done' if done else 'ask.result', actor,
                              {'id': ask_id, 'result': result, 'at': at, 'by': actor}, 'ask', ask_id, a['board'])
            return a, seq
        return self._tx(go)

    def cancel(self, ask_id, actor, note=''):
        def go(c):
            a = self._ask(c, ask_id)
            if not a:
                raise NotFound(f'문의가 없다: {ask_id}')
            if a['status'] == 'cancelled':
                return a, None
            at = now_utc()
            c.execute("UPDATE asks SET status='cancelled', done_at=? WHERE id=?", (at, ask_id))
            seq = self._event(c, 'ask.cancelled', actor, {'id': ask_id, 'at': at, 'note': note or ''}, 'ask', ask_id, a['board'])
            a.update(status='cancelled', done_at=at)
            return a, seq
        return self._tx(go)

    # ── 세션의 말 ────────────────────────────────────────
    def add_reply(self, text, ask_id=None, card_id=None, board=None, kind='진행', actor='세션'):
        rep = {'id': new_id(16), 'ts': now_utc(), 'ask_id': ask_id or None, 'card_id': card_id or None,
               'board': board, 'kind': kind, 'actor': actor, 'text': text}

        def go(c):
            _insert_reply(c, rep)
            return rep, self._event(c, 'reply', actor, {'reply': rep}, 'ask' if ask_id else 'card', ask_id or card_id, board)
        return self._tx(go)

    def list_replies(self, ask=None, limit=500):
        c = self._conn()
        if ask:
            rows = c.execute('SELECT * FROM replies WHERE ask_id = ? ORDER BY ts DESC, rowid DESC LIMIT ?', (ask, int(limit)))
        else:
            rows = c.execute('SELECT * FROM replies ORDER BY ts DESC, rowid DESC LIMIT ?', (int(limit),))
        return [dict(r) for r in rows][::-1]

    # ── 카드 · 상태 · 제안 (Atelier 가 쓴다) ──────────────
    def set_card_state(self, board, card_id, state, by, note=''):
        st = {'board': board, 'card_id': card_id, 'state': state, 'by': by, 'at': now_utc(), 'note': note or ''}

        def go(c):
            _put_state(c, st)
            return self._event(c, 'card.state', by, st, 'card', card_id, board)
        return self._tx(go)

    def card_states(self, board):
        return {r['card_id']: dict(r) for r in self._conn().execute('SELECT * FROM card_state WHERE board = ?', (board,))}

    def set_proposal(self, board, card_id, obj, by='', chosen=None, at=None):
        p = {'board': board, 'card_id': card_id, 'json': obj, 'chosen': chosen, 'by': by, 'at': at or now_utc()}

        def go(c):
            _put_proposal(c, p)
            return self._event(c, 'proposal.set', by, p, 'card', card_id, board)
        return self._tx(go)

    def choose_proposal(self, board, card_id, key, by):
        def go(c):
            r = c.execute('SELECT json FROM proposals WHERE board=? AND card_id=?', (board, card_id)).fetchone()
            if not r:
                raise NotFound(f'제안이 없다: {card_id}')
            keys = [o.get('key') for o in (json.loads(r['json']).get('options') or [])]
            if key not in keys:
                raise StoreError(f'없는 안: {key}')
            at = now_utc()
            c.execute('UPDATE proposals SET chosen=?, by=?, at=? WHERE board=? AND card_id=?', (key, by, at, board, card_id))
            return self._event(c, 'proposal.chosen', by, {'board': board, 'card_id': card_id, 'key': key, 'by': by, 'at': at},
                               'card', card_id, board)
        return self._tx(go)

    def add_vote(self, board, card_id, voter, pick, why='', at=None):
        v = {'board': board, 'card_id': card_id, 'voter': voter, 'pick': pick, 'why': why or '', 'at': at or now_utc()}

        def go(c):
            _put_vote(c, v)
            return self._event(c, 'vote', voter, v, 'card', card_id, board)
        return self._tx(go)

    def proposals(self, board):
        c = self._conn()
        out = {}
        for r in c.execute('SELECT * FROM proposals WHERE board = ?', (board,)):
            out[r['card_id']] = dict(json.loads(r['json']), chosen=r['chosen'], by=r['by'], at=r['at'], votes=[])
        for v in c.execute('SELECT * FROM votes WHERE board = ? ORDER BY at', (board,)):
            if v['card_id'] in out:
                out[v['card_id']]['votes'].append({'who': v['voter'], 'pick': v['pick'], 'why': v['why'], 'at': v['at']})
        return out

    def upsert_cards(self, board, cards, title='', source_path=''):
        """카드 목록을 넣는다 — 해시가 바뀐 카드만 card.data 이벤트, 원천에서 빠진 카드는 지우고 card.removed {board, id}.
        받은 칸 카드(kq-…, put_card 로 넣는 것)는 원천과 무관해 지우지 않는다. (바뀐 수 + 지운 수, 전체 수)"""
        import hashlib

        def go(c):
            have = {r['id']: r['hash'] for r in c.execute('SELECT id, hash FROM cards WHERE board = ?', (board,))}
            changed = 0
            at = now_utc()
            for card in cards:
                cid = str(card.get('id'))
                js = _dumps(card)
                h = hashlib.sha256(js.encode()).hexdigest()[:16]
                if have.get(cid) == h:
                    continue
                c.execute('INSERT OR REPLACE INTO cards(board, id, hash, json, updated_at) VALUES(?,?,?,?,?)', (board, cid, h, js, at))
                self._event(c, 'card.data', 'import', {'board': board, 'id': cid, 'hash': h, 'card': card}, 'card', cid, board)
                changed += 1
            for cid in _removed_ids(have, cards):
                c.execute('DELETE FROM cards WHERE board = ? AND id = ?', (board, cid))
                self._event(c, 'card.removed', 'import', {'board': board, 'id': cid}, 'card', cid, board)
                changed += 1
            c.execute('INSERT OR REPLACE INTO boards(id, title, source_path, etag, imported_at) VALUES(?,?,?,?,?)',
                      (board, title, str(source_path), str(len(cards)), at))
            return changed
        return self._tx(go), len(cards)

    def cards(self, board):
        return [json.loads(r['json']) for r in self._conn().execute('SELECT json FROM cards WHERE board = ? ORDER BY rowid', (board,))]

    # ── 검증 장부 (2026-11-04) ───────────────────────────
    def put_work_item(self, board, item, by):
        """작업 한 줄 넣기 · 고치기 → (합친 작업, seq). 틀린 값은 ValueError."""
        def go(c):
            key = work_key(item)[2]
            r = c.execute('SELECT json FROM work_items WHERE board=? AND id=?', (board, key)).fetchone()
            old = json.loads(r['json']) if r else None
            cur = merge_work_item(old, dict(item, by=item.get('by') or by), now_utc())
            c.execute('INSERT OR REPLACE INTO work_items(board, id, branch, n, json, updated_at) VALUES(?,?,?,?,?,?)',
                      (board, cur['id'], cur['branch'], cur['n'], _dumps(cur), cur['updated_at']))
            return cur, self._event(c, 'work.item', by, {'board': board, 'item': cur}, 'work', cur['id'], board)
        return self._tx(go)

    def add_test_run(self, board, run, by):
        """테스트 한 건 → (기록, seq). 작업이 없으면 NotFound, 틀린 값은 ValueError."""
        def go(c):
            r = c.execute('SELECT json FROM work_items WHERE board=? AND id=?', (board, str(run.get('item') or ''))).fetchone()
            if not r:
                raise NotFound(f"작업이 없다: {run.get('item')}")
            rec = make_test_run(json.loads(r['json']), run, by, now_utc())
            c.execute('INSERT INTO test_runs(id, board, item_id, kind, result, json, created_at) VALUES(?,?,?,?,?,?,?)',
                      (rec['id'], board, rec['item'], rec['kind'], rec['result'], _dumps(rec), rec['created_at']))
            return rec, self._event(c, 'work.test', by, {'board': board, 'run': rec}, 'work', rec['item'], board)
        return self._tx(go)

    def work_items(self, board):
        return [json.loads(r['json']) for r in self._conn().execute(
            'SELECT json FROM work_items WHERE board=? ORDER BY branch, n', (board,))]

    def test_runs(self, board):
        return [json.loads(r['json']) for r in self._conn().execute(
            'SELECT json FROM test_runs WHERE board=? ORDER BY created_at, rowid', (board,))]

    # ── 연동 (2026-12-04) — 대기열 · 문의 짝 · 카드 한 장 ──────
    def _outbox(self, c, oid):
        r = c.execute('SELECT * FROM link_outbox WHERE id = ?', (oid,)).fetchone()
        return _outbox_dict(r) if r else None

    def outbox_add(self, kind, body, id=None, now=None):
        """대기열에 한 줄 → (줄, seq). 같은 id 가 있으면 그대로 두고 (있던 줄, None)."""
        row = link_mod.outbox_row(kind, body, id, now)

        def go(c):
            old = self._outbox(c, row['id'])
            if old:
                return old, None
            c.execute('INSERT INTO link_outbox(id, kind, body, tries, next_at, done, created_at, done_at, last_error) VALUES(?,?,?,?,?,?,?,?,?)',
                      (row['id'], row['kind'], _dumps(row['body']), 0, row['next_at'], 0, row['created_at'], None, ''))
            return row, self._event(c, 'outbox.add', 'link', {'row': row}, 'outbox', row['id'], ts=row['created_at'])
        return self._tx(go)

    def outbox_fail(self, oid, error='', now=None):
        def go(c):
            old = self._outbox(c, oid)
            if not old:
                raise NotFound(f'대기열에 없다: {oid}')
            row = link_mod.outbox_failed(old, error, now)
            c.execute('UPDATE link_outbox SET tries=?, next_at=?, last_error=? WHERE id=?', (row['tries'], row['next_at'], row['last_error'], oid))
            return row, self._event(c, 'outbox.retry', 'link', {'id': oid, 'tries': row['tries'], 'next_at': row['next_at'],
                                                                 'last_error': row['last_error']}, 'outbox', oid)
        return self._tx(go)

    def outbox_done(self, oid, now=None):
        def go(c):
            old = self._outbox(c, oid)
            if not old:
                raise NotFound(f'대기열에 없다: {oid}')
            if old['done']:
                return old, None
            at = now or now_utc()
            c.execute('UPDATE link_outbox SET done=1, done_at=? WHERE id=?', (at, oid))
            return dict(old, done=True, done_at=at), self._event(c, 'outbox.done', 'link', {'id': oid, 'at': at}, 'outbox', oid)
        return self._tx(go)

    def outbox_get(self, oid):
        return self._outbox(self._conn(), oid)

    def outbox_due(self, now=None, limit=50):
        rows = self._conn().execute('SELECT * FROM link_outbox WHERE done = 0 AND next_at <= ? ORDER BY created_at, rowid LIMIT ?',
                                    (now or now_utc(), int(limit)))
        return [_outbox_dict(r) for r in rows]

    def outbox_list(self, include_done=False):
        sql = 'SELECT * FROM link_outbox' + ('' if include_done else ' WHERE done = 0') + ' ORDER BY created_at, rowid'
        return [_outbox_dict(r) for r in self._conn().execute(sql)]

    def outbox_count(self):
        return self._conn().execute('SELECT count(*) FROM link_outbox WHERE done = 0').fetchone()[0]

    def _links(self, c, board):
        return [dict(r) for r in c.execute('SELECT * FROM ask_links WHERE board = ? ORDER BY created_at, rowid', (board,))]

    def link_ask(self, board, atelier=None, kokbar=None, card=None, by='link'):
        """Atelier 문의 ↔ 콕바 문의 ↔ 카드 짝 → (줄, seq). 바뀐 것이 없으면 (줄, None). 엇갈리면 Conflict."""
        def go(c):
            new, old = link_mod.merge_link(self._links(c, board), board, atelier, kokbar, card)
            if new is None:
                return old, None
            c.execute('INSERT OR REPLACE INTO ask_links(id, board, atelier_ask, kokbar_ask, card_id, created_at, updated_at) VALUES(?,?,?,?,?,?,?)',
                      (new['id'], board, new['atelier_ask'], new['kokbar_ask'], new['card_id'], new['created_at'], new['updated_at']))
            return new, self._event(c, 'ask.linked', by, {'link': new}, 'ask', new['atelier_ask'] or new['kokbar_ask'], board)
        return self._tx(go)

    def ask_link(self, board, atelier=None, kokbar=None, card=None):
        return link_mod.find_link(self._links(self._conn(), board), atelier, kokbar, card)

    def ask_links(self, board):
        return self._links(self._conn(), board)

    def put_card(self, board, card, by='kb'):
        """카드 한 장 넣기 · 고치기 (보드 원천 표시는 건드리지 않는다) → (바뀜, seq|None)."""
        import hashlib
        cid = str(card.get('id') or '')
        if not cid:
            raise StoreError('카드에 id 가 없다')
        js = _dumps(card)
        h = hashlib.sha256(js.encode()).hexdigest()[:16]

        def go(c):
            r = c.execute('SELECT hash FROM cards WHERE board=? AND id=?', (board, cid)).fetchone()
            if r and r['hash'] == h:
                return False, None
            c.execute('INSERT OR REPLACE INTO cards(board, id, hash, json, updated_at) VALUES(?,?,?,?,?)', (board, cid, h, js, now_utc()))
            return True, self._event(c, 'card.data', by, {'board': board, 'id': cid, 'hash': h, 'card': card}, 'card', cid, board)
        return self._tx(go)

    # ── 세션 커서 ────────────────────────────────────────
    def consumer_seen(self, name, seq):
        self._tx(lambda c: c.execute(
            'INSERT INTO consumers(name, last_seq, last_seen) VALUES(?,?,?) '
            'ON CONFLICT(name) DO UPDATE SET last_seq = max(last_seq, excluded.last_seq), last_seen = excluded.last_seen',
            (name, int(seq), now_utc())))

    def consumers(self):
        return {r['name']: dict(r) for r in self._conn().execute('SELECT * FROM consumers')}

    # ── 옛 파일 가져오기 (migrate.py) ─────────────────────
    def import_batch(self, payload, source, actor='migrate'):
        """한 트랜잭션으로 넣는다. 이미 있는 것은 건너뛴다(여러 번 돌려도 같다). 넣은 수를 돌려준다."""
        def go(c):
            n = {'asks': 0, 'replies': 0, 'states': 0, 'proposals': 0, 'votes': 0, 'cancels': 0}
            for row in payload.get('asks', []):
                row = ask_row(**row)
                if c.execute('SELECT 1 FROM asks WHERE id = ?', (row['id'],)).fetchone():
                    continue
                self._insert_ask(c, row)
                self._event(c, 'ask.imported', actor, {'ask': row}, 'ask', row['id'], row['board'])
                n['asks'] += 1
            for rep in payload.get('replies', []):
                if c.execute('SELECT 1 FROM replies WHERE id = ?', (rep['id'],)).fetchone():
                    continue
                _insert_reply(c, rep)
                self._event(c, 'reply.imported', actor, {'reply': rep}, 'ask', rep.get('ask_id'), rep.get('board'))
                n['replies'] += 1
            for st in payload.get('states', []):
                r = c.execute('SELECT state, at, note FROM card_state WHERE board=? AND card_id=?', (st['board'], st['card_id'])).fetchone()
                if r and (r['state'], r['at'], r['note']) == (st['state'], st['at'], st['note']):
                    continue
                _put_state(c, st)
                self._event(c, 'card.state', actor, dict(st, imported=True), 'card', st['card_id'], st['board'])
                n['states'] += 1
            for p in payload.get('proposals', []):
                r = c.execute('SELECT json, chosen FROM proposals WHERE board=? AND card_id=?', (p['board'], p['card_id'])).fetchone()
                if r and json.loads(r['json']) == p['json'] and r['chosen'] == p['chosen']:
                    continue
                _put_proposal(c, p)
                self._event(c, 'proposal.set', actor, dict(p, imported=True), 'card', p['card_id'], p['board'])
                n['proposals'] += 1
            for v in payload.get('votes', []):
                if c.execute('SELECT 1 FROM votes WHERE board=? AND card_id=? AND voter=? AND at=?',
                             (v['board'], v['card_id'], v['voter'], v['at'])).fetchone():
                    continue
                _put_vote(c, v)
                self._event(c, 'vote', actor, dict(v, imported=True), 'card', v['card_id'], v['board'])
                n['votes'] += 1
            for x in payload.get('cancels', []):
                a = c.execute('SELECT status, board FROM asks WHERE id = ?', (x['id'],)).fetchone()
                if not a or a['status'] in ('cancelled', 'done'):
                    continue
                c.execute("UPDATE asks SET status='cancelled', done_at=? WHERE id=?", (x['at'], x['id']))
                self._event(c, 'ask.cancelled', actor, {'id': x['id'], 'at': x['at'], 'note': x.get('note', ''), 'imported': True},
                            'ask', x['id'], a['board'])
                n['cancels'] += 1
            self._event(c, 'import', actor, {'source': str(source), 'counts': n})
            return n
        return self._tx(go)


class _Holder:
    """스레드 지역 연결 지킴이 — 스레드가 끝나 지역 값이 버려지면 연결을 닫는다."""

    def __init__(self, store, c):
        self.store = store
        self.c = c

    def __del__(self):
        try:
            with self.store._clock:
                self.store._conns.pop(id(self.c), None)
            self.c.close()
        except Exception:   # noqa: BLE001
            pass


# ── 표 쓰기 도우미 ───────────────────────────────────────
def _insert_reply(c, rep):
    c.execute('INSERT INTO replies(id, ts, ask_id, card_id, board, kind, actor, text) VALUES(?,?,?,?,?,?,?,?)',
              (rep['id'], rep['ts'], rep.get('ask_id'), rep.get('card_id'), rep.get('board'), rep.get('kind') or '진행',
               rep.get('actor'), rep['text']))


def _put_state(c, st):
    c.execute('INSERT OR REPLACE INTO card_state(board, card_id, state, by, at, note) VALUES(?,?,?,?,?,?)',
              (st['board'], st['card_id'], st['state'], st.get('by'), st.get('at'), st.get('note') or ''))


def _put_proposal(c, p):
    c.execute('INSERT OR REPLACE INTO proposals(board, card_id, json, chosen, by, at) VALUES(?,?,?,?,?,?)',
              (p['board'], p['card_id'], _dumps(p['json']), p.get('chosen'), p.get('by'), p.get('at')))


def _put_vote(c, v):
    # 같은 사람 · 같은 초의 의견은 나중 것이 이긴다 (가져오기는 있는지 먼저 보므로 덮지 않는다)
    c.execute('INSERT OR REPLACE INTO votes(board, card_id, voter, pick, why, at) VALUES(?,?,?,?,?,?)',
              (v['board'], v['card_id'], v['voter'], v.get('pick'), v.get('why') or '', v['at']))


def _ask_val(k, v):
    if k == 'pins':
        return _dumps(v or [])
    if k == 'kind_guess':
        return 1 if v else 0
    return v


def _ask_dict(r):
    d = dict(r)
    d['pins'] = json.loads(d.get('pins') or '[]')
    d['kind_guess'] = bool(d.get('kind_guess'))
    return d


def _outbox_dict(r):
    d = dict(r)
    d['body'] = json.loads(d.get('body') or '{}')
    d['done'] = bool(d.get('done'))
    return d


def _removed_ids(have, cards):
    """원천에서 빠진 카드 id — 받은 칸 카드(kq-…)는 원천에 없는 게 정상이라 뺀다. store_jsonl 과 같은 규칙."""
    keep = {str(c.get('id')) for c in cards}
    return [cid for cid in have if cid not in keep and not cid.startswith(link_mod.CARD_PREFIX)]


def _event_dict(r):
    d = dict(r)
    d['data'] = json.loads(d['data'] or '{}')
    return d


def _type_match(t, types):
    return any(t == x or (x.endswith('.') and t.startswith(x)) or t.startswith(x + '.') for x in types)


def _split_sql(sql):
    """세미콜론으로 문장을 가른다 (주석 줄 제거). 이 스키마에는 트리거 본문이 없어 이것으로 충분하다."""
    body = '\n'.join(l for l in sql.splitlines() if not l.strip().startswith('--'))
    return [s.strip() for s in body.split(';') if s.strip()]


__all__ = ['SqliteStore', 'SCHEMA_VERSION', 'OPEN_STATUSES']
