"""JSONL 저장소 (대체) — SQLite 를 못 쓸 때 **켤 때만** 고른다. 인터페이스는 db.SqliteStore 와 같다.

data/events.jsonl 한 파일이 원장이자 정본이다: 한 줄 = 이벤트 하나 {seq, ts, type, actor, ref_type, ref_id, board, data}.
조회 상태(문의 · 말 · 카드 상태 …)는 원장을 읽어 메모리에 다시 쌓는다(event sourcing).
쓰기는 flock(LOCK_EX) 안에서 「남이 쓴 줄 먼저 읽기 → 검사 → 줄 추가 → fsync」. 여러 프로세스(serve · kb say)가 같이 써도 된다.
쓰기가 실패하면 StoreError — 다른 저장소로 넘기지 않는다.
세션 커서만은 원장에 넣지 않고 data/consumers.json 에 둔다(자주 바뀌고 기록할 값이 아니다).
"""
import contextlib
import fcntl
import hashlib
import json
import os
import sys
import threading
from pathlib import Path

from . import link as link_mod
from .store import (Common, Conflict, NotFound, StoreError, ask_row, make_test_run, merge_work_item, work_key, new_id, now_utc,
                    status_filter)


def _dumps(v):
    return json.dumps(v, ensure_ascii=False, separators=(',', ':'))


class JsonlStore(Common):
    backend = 'jsonl'
    fts = False

    def __init__(self, data_dir):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / 'events.jsonl'
        self.cons_path = self.dir / 'consumers.json'
        self._lock = threading.RLock()
        self._offset = 0
        self._seq = 0
        self._events = []
        self._tail_warned = False
        self.asks, self.replies, self.states, self.props, self.votes, self.cards_ = {}, {}, {}, {}, {}, {}
        self.work, self.runs = {}, {}
        self.outbox, self.links = {}, {}          # 연동 (2026-12-04): 대기열 {id: 줄} · 문의 짝 {id: 줄}
        try:
            self.path.touch(exist_ok=True)
        except OSError as e:
            raise StoreError(f'원장 파일을 만들지 못했다 ({self.path}): {e}')
        self._read()
        try:
            if self.path.stat().st_size != self._offset:   # 열 때 꼬리(쓰다 만 줄 · 깨진 마지막 줄)가 남아 있으면 치운다
                with self._lock, self._flock(True) as f:
                    self._refresh(f)
                    self._repair(f)
        except OSError as e:
            raise StoreError(f'원장 파일을 보지 못했다 ({self.path}): {e}')

    # ── 파일 ────────────────────────────────────────────
    @contextlib.contextmanager
    def _flock(self, exclusive):
        try:
            f = open(self.path, 'a+b' if exclusive else 'rb')
        except OSError as e:
            raise StoreError(f'원장 파일을 열지 못했다 ({self.path}): {e}')
        try:
            fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            yield f
        finally:
            try:
                fcntl.flock(f, fcntl.LOCK_UN)
            finally:
                f.close()

    def _refresh(self, f):
        """다른 프로세스가 더한 줄을 읽어 상태에 붙인다.
        줄바꿈 없는 꼬리 · 깨진 마지막 줄은 읽지 않고(_offset 을 그 앞에 둔다) 경고한다 — 쓰기 전에 _repair 가 .torn 으로 옮긴다.
        쓰기는 늘 배타 잠금 안에서 한 번에 하므로, 잠금을 잡은 쪽이 보는 줄바꿈 없는 꼬리는 쓰다 죽은 흔적이다.
        (공개판에서 옮김 — 전에는 잘린 줄 뒤에 다음 기록을 붙여 그 기록을 잃고, 다시 켜면 JSONDecodeError 로 안 열렸다)"""
        f.seek(self._offset)
        chunk = f.read()
        if not chunk:
            return
        end = chunk.rfind(b'\n')
        if end < 0:
            self._warn_tail(len(chunk))
            return
        lines = chunk[:end + 1].split(b'\n')[:-1]
        used = 0
        for i, raw in enumerate(lines):
            if raw.strip():
                try:
                    ev = json.loads(raw)
                    seq = int(ev['seq'])
                except (ValueError, KeyError, TypeError):
                    if i == len(lines) - 1:              # 마지막 줄만 깨짐 — 쓰다 죽은 줄에 다음 기록이 붙은 옛 흔적
                        self._warn_tail(len(chunk) - used)
                        break
                    raise StoreError(f'원장 {self.path} 가운데 줄이 깨졌다 (바이트 {self._offset + used}) — 손으로 고쳐야 한다')
                self._apply(ev)
                self._seq = seq
                self._events.append(ev)
            used += len(raw) + 1
        self._offset += used
        if used == end + 1 and len(chunk) > used:
            self._warn_tail(len(chunk) - used)

    def _warn_tail(self, n):
        if not self._tail_warned:
            self._tail_warned = True
            sys.stderr.write(f'WARN 원장 {self.path} 끝 {n}바이트가 온전한 줄이 아니다 — 읽지 않는다 (다음 쓰기 때 .torn 으로 옮긴다)\n')

    def _repair(self, f):
        """배타 잠금 안. 파일 크기와 _offset 이 맞는지 보고, 남는 꼬리(쓰다 만 줄 · 깨진 마지막 줄)를 <원장>.torn 으로 옮긴 뒤 자른다."""
        size = f.seek(0, os.SEEK_END)
        if size == self._offset:
            return
        if size < self._offset:
            raise StoreError(f'원장 {self.path} 가 읽은 자리({self._offset})보다 짧아졌다({size}) — 누가 잘랐다. 허브를 다시 켠다')
        f.seek(self._offset)
        tail = f.read()
        try:
            with open(str(self.path) + '.torn', 'ab') as t:
                t.write(f'# {now_utc()} offset {self._offset} · {len(tail)} bytes\n'.encode() + tail + b'\n')
                t.flush()
                os.fsync(t.fileno())
            f.truncate(self._offset)
            f.flush()
            os.fsync(f.fileno())
        except OSError as e:
            raise StoreError(f'원장 끝의 깨진 꼬리를 옮기지 못했다: {e}')
        sys.stderr.write(f'WARN 원장 {self.path} 끝 {len(tail)}바이트를 {self.path.name}.torn 으로 옮겼다\n')
        self._tail_warned = False

    def _read(self):
        with self._lock, self._flock(False) as f:
            self._refresh(f)

    def _commit(self, build):
        """build(self) → [(type, actor, data, ref_type, ref_id, board), …] (검사 실패면 예외). 줄 번호(seq) 목록을 돌려준다."""
        with self._lock, self._flock(True) as f:
            self._refresh(f)
            self._repair(f)                              # 크기 = _offset 이 아니면 꼬리를 옮기고 자른 뒤에 붙인다
            specs = build()
            if not specs:
                return []
            evs, lines = [], []
            seq = self._seq
            for (type_, actor, data, ref_type, ref_id, board) in specs:
                seq += 1
                ev = {'seq': seq, 'ts': now_utc(), 'type': type_, 'actor': actor or '', 'ref_type': ref_type,
                      'ref_id': ref_id, 'board': board, 'data': data or {}}
                evs.append(ev)
                lines.append(_dumps(ev))
            blob = ('\n'.join(lines) + '\n').encode('utf-8')
            try:
                f.seek(0, os.SEEK_END)
                f.write(blob)
                f.flush()
                os.fsync(f.fileno())
            except OSError as e:
                raise StoreError(f'원장에 쓰지 못했다: {e}')
            self._offset += len(blob)
            for ev in evs:
                self._apply(ev)
                self._seq = ev['seq']
                self._events.append(ev)
            return [ev['seq'] for ev in evs]

    # ── 원장 → 상태 ──────────────────────────────────────
    def _apply(self, ev):
        t, d = ev['type'], ev.get('data') or {}
        if t in ('ask.created', 'ask.imported'):
            a = d['ask']
            if a['id'] not in self.asks:
                self.asks[a['id']] = dict(a)
        elif t == 'ask.claimed':
            a = self.asks.get(d['id'])
            if a:
                a.update(status='claimed', claimed_by=d['by'], claimed_at=d['at'])
        elif t == 'ask.done':
            a = self.asks.get(d['id'])
            if a:
                a.update(status='done', done_at=d['at'], result=d.get('result', ''))
        elif t == 'ask.result':
            a = self.asks.get(d['id'])
            if a:
                a.update(result=d.get('result', ''))
        elif t == 'ask.cancelled':
            a = self.asks.get(d['id'])
            if a:
                a.update(status='cancelled', done_at=d['at'])
        elif t in ('reply', 'reply.imported'):
            r = d['reply']
            self.replies.setdefault(r['id'], dict(r))
        elif t == 'card.state':
            self.states[(d['board'], d['card_id'])] = {k: d.get(k) for k in ('board', 'card_id', 'state', 'by', 'at', 'note')}
        elif t == 'proposal.set':
            self.props[(d['board'], d['card_id'])] = {k: d.get(k) for k in ('board', 'card_id', 'json', 'chosen', 'by', 'at')}
        elif t == 'proposal.chosen':
            p = self.props.get((d['board'], d['card_id']))
            if p:
                p.update(chosen=d['key'], by=d['by'], at=d['at'])
        elif t == 'vote':
            self.votes[(d['board'], d['card_id'], d['voter'], d['at'])] = {k: d.get(k) for k in ('board', 'card_id', 'voter', 'pick', 'why', 'at')}   # 나중 것이 이긴다 (db.py 와 같게)
        elif t == 'card.data':
            self.cards_[(d['board'], d['id'])] = {'hash': d['hash'], 'card': d['card']}
        elif t == 'card.removed':
            self.cards_.pop((d['board'], d['id']), None)
        elif t == 'work.item':
            self.work[(d['board'], d['item']['id'])] = dict(d['item'])
        elif t == 'work.test':
            self.runs[d['run']['id']] = dict(d['run'], board=d['board'])
        elif t == 'outbox.add':
            self.outbox.setdefault(d['row']['id'], dict(d['row']))
        elif t == 'outbox.retry':
            o = self.outbox.get(d['id'])
            if o:
                o.update(tries=d['tries'], next_at=d['next_at'], last_error=d.get('last_error', ''))
        elif t == 'outbox.done':
            o = self.outbox.get(d['id'])
            if o:
                o.update(done=True, done_at=d['at'])
        elif t == 'ask.linked':
            self.links[d['link']['id']] = dict(d['link'])

    # ── 공통 ────────────────────────────────────────────
    def self_test(self):
        with self._lock, self._flock(True):
            pass

    def integrity(self):
        self._read()
        return 'ok'

    def close(self):
        pass

    def last_seq(self):
        self._read()
        return self._seq

    def events_since(self, seq, limit=500, types=None):
        self._read()
        from .db import _type_match
        # seq 는 1부터 빈틈없이 이어진다 → 목록 위치로 바로 찾는다
        out = [dict(e) for e in self._events[int(seq):int(seq) + int(limit)]]
        return [e for e in out if _type_match(e['type'], types)] if types else out

    def emit(self, type_, actor='', data=None, ref_type=None, ref_id=None, board=None):
        return self._commit(lambda: [(type_, actor, data, ref_type, ref_id, board)])[0]

    # ── 문의 ────────────────────────────────────────────
    def _copy(self, a):
        d = dict(a)
        d['images'] = [dict(x) for x in a.get('images') or []]
        d['pins'] = list(a.get('pins') or [])
        return d

    def create_ask(self, row, actor='browser'):
        row = ask_row(**row)
        if not row['id']:
            row['id'] = new_id()

        def build():
            if row['id'] in self.asks:
                raise Conflict(f'같은 id 의 문의가 있다: {row["id"]}')
            return [('ask.created', actor, {'ask': row}, 'ask', row['id'], row['board'])]
        seq = self._commit(build)[0]
        return self._copy(self.asks[row['id']]), seq

    def get_ask(self, ask_id):
        self._read()
        a = self.asks.get(ask_id)
        return self._copy(a) if a else None

    def list_asks(self, status=None, kind=None, q=None, card=None, limit=None, before=None):
        self._read()
        sts = status_filter(status)
        rows = list(self.asks.values())
        if sts is not None:
            rows = [a for a in rows if a['status'] in sts]
        if kind:
            rows = [a for a in rows if a['kind'] == kind]
        if card:
            rows = [a for a in rows if a.get('card_id') == card]
        if before:
            rows = [a for a in rows if a['created_at'] < before]
        if q:
            ql = q.lower()
            rows = [a for a in rows if ql in a['text'].lower() or ql in (a.get('result') or '').lower()]
        order = {k: i for i, k in enumerate(self.asks)}
        rows.sort(key=lambda a: (a['created_at'], order[a['id']]), reverse=True)
        if limit:
            rows = rows[:int(limit)]
        return [self._copy(a) for a in rows]

    def all_asks(self):
        self._read()
        return [{k: a[k] for k in ('id', 'kind', 'status', 'created_at')} for a in self.asks.values()]

    def known_ids(self, what='asks'):
        self._read()
        return set(self.asks if what == 'asks' else self.replies)

    def pending_asks(self, consumer):
        self._read()
        rows = [a for a in self.asks.values()
                if a['status'] == 'open' or (a['status'] == 'claimed' and a.get('claimed_by') == consumer)]
        order = {k: i for i, k in enumerate(self.asks)}
        rows.sort(key=lambda a: (a['created_at'], order[a['id']]))
        return [self._copy(a) for a in rows]

    def claim(self, ask_id, actor):
        at = now_utc()
        mine = []

        def build():
            a = self.asks.get(ask_id)
            if not a:
                raise NotFound(f'문의가 없다: {ask_id}')
            if a['status'] == 'claimed' and a.get('claimed_by') == actor:
                mine.append(True)
                return []
            if a['status'] != 'open':
                raise Conflict(f'이미 {a.get("claimed_by") or a["status"]}', self._copy(a))
            return [('ask.claimed', actor, {'id': ask_id, 'by': actor, 'at': at}, 'ask', ask_id, a.get('board'))]
        seqs = self._commit(build)
        return self._copy(self.asks[ask_id]), (seqs[0] if seqs else None)

    def set_result(self, ask_id, actor, result, done=True):
        def build():
            a = self.asks.get(ask_id)
            if not a:
                raise NotFound(f'문의가 없다: {ask_id}')
            return [('ask.done' if done else 'ask.result', actor, {'id': ask_id, 'result': result, 'at': now_utc(), 'by': actor},
                     'ask', ask_id, a.get('board'))]
        seq = self._commit(build)[0]
        return self._copy(self.asks[ask_id]), seq

    def cancel(self, ask_id, actor, note=''):
        def build():
            a = self.asks.get(ask_id)
            if not a:
                raise NotFound(f'문의가 없다: {ask_id}')
            if a['status'] == 'cancelled':
                return []
            return [('ask.cancelled', actor, {'id': ask_id, 'at': now_utc(), 'note': note or ''}, 'ask', ask_id, a.get('board'))]
        seqs = self._commit(build)
        return self._copy(self.asks[ask_id]), (seqs[0] if seqs else None)

    # ── 세션의 말 ────────────────────────────────────────
    def add_reply(self, text, ask_id=None, card_id=None, board=None, kind='진행', actor='세션'):
        rep = {'id': new_id(16), 'ts': now_utc(), 'ask_id': ask_id or None, 'card_id': card_id or None,
               'board': board, 'kind': kind, 'actor': actor, 'text': text}
        seq = self._commit(lambda: [('reply', actor, {'reply': rep}, 'ask' if ask_id else 'card', ask_id or card_id, board)])[0]
        return dict(rep), seq

    def list_replies(self, ask=None, limit=500):
        self._read()
        rows = [r for r in self.replies.values() if not ask or r.get('ask_id') == ask]
        order = {k: i for i, k in enumerate(self.replies)}
        rows.sort(key=lambda r: (r['ts'], order[r['id']]))
        return [dict(r) for r in rows[-int(limit):]]

    # ── 카드 · 상태 · 제안 ───────────────────────────────
    def set_card_state(self, board, card_id, state, by, note=''):
        st = {'board': board, 'card_id': card_id, 'state': state, 'by': by, 'at': now_utc(), 'note': note or ''}
        return self._commit(lambda: [('card.state', by, st, 'card', card_id, board)])[0]

    def card_states(self, board):
        self._read()
        return {c: dict(v) for (b, c), v in self.states.items() if b == board}

    def set_proposal(self, board, card_id, obj, by='', chosen=None, at=None):
        p = {'board': board, 'card_id': card_id, 'json': obj, 'chosen': chosen, 'by': by, 'at': at or now_utc()}
        return self._commit(lambda: [('proposal.set', by, p, 'card', card_id, board)])[0]

    def choose_proposal(self, board, card_id, key, by):
        def build():
            p = self.props.get((board, card_id))
            if not p:
                raise NotFound(f'제안이 없다: {card_id}')
            if key not in [o.get('key') for o in (p['json'].get('options') or [])]:
                raise StoreError(f'없는 안: {key}')
            return [('proposal.chosen', by, {'board': board, 'card_id': card_id, 'key': key, 'by': by, 'at': now_utc()},
                     'card', card_id, board)]
        return self._commit(build)[0]

    def add_vote(self, board, card_id, voter, pick, why='', at=None):
        v = {'board': board, 'card_id': card_id, 'voter': voter, 'pick': pick, 'why': why or '', 'at': at or now_utc()}
        return self._commit(lambda: [('vote', voter, v, 'card', card_id, board)])[0]

    def proposals(self, board):
        self._read()
        out = {}
        for (b, c), p in self.props.items():
            if b == board:
                out[c] = dict(p['json'], chosen=p['chosen'], by=p['by'], at=p['at'], votes=[])
        for (b, c, _, _), v in sorted(self.votes.items(), key=lambda kv: kv[1]['at'] or ''):
            if b == board and c in out:
                out[c]['votes'].append({'who': v['voter'], 'pick': v['pick'], 'why': v['why'], 'at': v['at']})
        return out

    def upsert_cards(self, board, cards, title='', source_path=''):
        def build():
            specs = []
            for card in cards:
                cid = str(card.get('id'))
                h = hashlib.sha256(_dumps(card).encode()).hexdigest()[:16]
                if (self.cards_.get((board, cid)) or {}).get('hash') == h:
                    continue
                specs.append(('card.data', 'import', {'board': board, 'id': cid, 'hash': h, 'card': card}, 'card', cid, board))
            keep = {str(c.get('id')) for c in cards}           # 원천에서 빠진 카드 → card.removed (받은 칸 kq- 는 남긴다, db.py 와 같은 규칙)
            for (b, cid) in list(self.cards_):
                if b == board and cid not in keep and not cid.startswith(link_mod.CARD_PREFIX):
                    specs.append(('card.removed', 'import', {'board': board, 'id': cid}, 'card', cid, board))
            return specs
        return len(self._commit(build)), len(cards)

    def cards(self, board):
        self._read()
        return [v['card'] for (b, _), v in self.cards_.items() if b == board]

    # ── 검증 장부 (2026-11-04) ───────────────────────────
    def put_work_item(self, board, item, by):
        out = {}

        def build():
            key = work_key(item)[2]
            cur = merge_work_item(self.work.get((board, key)), dict(item, by=item.get('by') or by), now_utc())
            out['item'] = cur
            return [('work.item', by, {'board': board, 'item': cur}, 'work', cur['id'], board)]
        seq = self._commit(build)[0]
        return dict(out['item']), seq

    def add_test_run(self, board, run, by):
        out = {}

        def build():
            it = self.work.get((board, str(run.get('item') or '')))
            if not it:
                raise NotFound(f"작업이 없다: {run.get('item')}")
            out['run'] = make_test_run(it, run, by, now_utc())
            return [('work.test', by, {'board': board, 'run': out['run']}, 'work', out['run']['item'], board)]
        seq = self._commit(build)[0]
        return dict(out['run']), seq

    def work_items(self, board):
        self._read()
        return sorted((dict(v) for (b, _), v in self.work.items() if b == board), key=lambda v: (v['branch'], v['n']))

    def test_runs(self, board):
        self._read()
        order = {k: i for i, k in enumerate(self.runs)}
        rows = [r for r in self.runs.values() if r['board'] == board]
        rows.sort(key=lambda r: (r['created_at'], order[r['id']]))
        return [{k: v for k, v in r.items() if k != 'board'} for r in rows]

    # ── 연동 (2026-12-04) — 대기열 · 문의 짝 · 카드 한 장 ──────
    def _ob(self, o):
        return dict(o, body=json.loads(_dumps(o['body'])))

    def outbox_add(self, kind, body, id=None, now=None):
        row = link_mod.outbox_row(kind, body, id, now)
        seen = []

        def build():
            if row['id'] in self.outbox:
                seen.append(True)
                return []
            return [('outbox.add', 'link', {'row': row}, 'outbox', row['id'], None)]
        seqs = self._commit(build)
        return self._ob(self.outbox[row['id']]), (None if seen else seqs[0])

    def outbox_fail(self, oid, error='', now=None):
        def build():
            o = self.outbox.get(oid)
            if not o:
                raise NotFound(f'대기열에 없다: {oid}')
            r = link_mod.outbox_failed(o, error, now)
            return [('outbox.retry', 'link', {'id': oid, 'tries': r['tries'], 'next_at': r['next_at'], 'last_error': r['last_error']},
                     'outbox', oid, None)]
        seq = self._commit(build)[0]
        return self._ob(self.outbox[oid]), seq

    def outbox_done(self, oid, now=None):
        def build():
            o = self.outbox.get(oid)
            if not o:
                raise NotFound(f'대기열에 없다: {oid}')
            if o['done']:
                return []
            return [('outbox.done', 'link', {'id': oid, 'at': now or now_utc()}, 'outbox', oid, None)]
        seqs = self._commit(build)
        return self._ob(self.outbox[oid]), (seqs[0] if seqs else None)

    def outbox_get(self, oid):
        self._read()
        o = self.outbox.get(oid)
        return self._ob(o) if o else None

    def outbox_due(self, now=None, limit=50):
        self._read()
        now = now or now_utc()
        return [self._ob(o) for o in self.outbox.values() if not o['done'] and o['next_at'] <= now][:int(limit)]

    def outbox_list(self, include_done=False):
        self._read()
        return [self._ob(o) for o in self.outbox.values() if include_done or not o['done']]

    def outbox_count(self):
        self._read()
        return sum(1 for o in self.outbox.values() if not o['done'])

    def _links_of(self, board):
        return [dict(r) for r in self.links.values() if r['board'] == board]

    def link_ask(self, board, atelier=None, kokbar=None, card=None, by='link'):
        out = {}

        def build():
            new, old = link_mod.merge_link(self._links_of(board), board, atelier, kokbar, card)
            out['row'] = new or old
            if new is None:
                return []
            return [('ask.linked', by, {'link': new}, 'ask', new['atelier_ask'] or new['kokbar_ask'], board)]
        seqs = self._commit(build)
        return dict(out['row']), (seqs[0] if seqs else None)

    def ask_link(self, board, atelier=None, kokbar=None, card=None):
        self._read()
        return link_mod.find_link(self._links_of(board), atelier, kokbar, card)

    def ask_links(self, board):
        self._read()
        return self._links_of(board)

    def put_card(self, board, card, by='kb'):
        cid = str(card.get('id') or '')
        if not cid:
            raise StoreError('카드에 id 가 없다')
        h = hashlib.sha256(_dumps(card).encode()).hexdigest()[:16]

        def build():
            if (self.cards_.get((board, cid)) or {}).get('hash') == h:
                return []
            return [('card.data', by, {'board': board, 'id': cid, 'hash': h, 'card': card}, 'card', cid, board)]
        seqs = self._commit(build)
        return bool(seqs), (seqs[0] if seqs else None)

    # ── 세션 커서 ────────────────────────────────────────
    def consumer_seen(self, name, seq):
        lock = self.dir / 'consumers.lock'
        try:
            with open(lock, 'a') as lk:
                fcntl.flock(lk, fcntl.LOCK_EX)
                cur = self.consumers()
                prev = cur.get(name, {}).get('last_seq', 0)
                cur[name] = {'name': name, 'last_seq': max(int(seq), prev), 'last_seen': now_utc()}
                tmp = self.cons_path.with_suffix(f'.{os.getpid()}.tmp')
                tmp.write_text(_dumps(cur), encoding='utf-8')
                tmp.replace(self.cons_path)
        except OSError as e:
            raise StoreError(f'세션 커서를 쓰지 못했다: {e}')

    def consumers(self):
        try:
            return json.loads(self.cons_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    # ── 옛 파일 가져오기 ─────────────────────────────────
    def import_batch(self, payload, source, actor='migrate'):
        n = {'asks': 0, 'replies': 0, 'states': 0, 'proposals': 0, 'votes': 0, 'cancels': 0}

        def build():
            specs, seen_asks = [], set()
            for row in payload.get('asks', []):
                row = ask_row(**row)
                if row['id'] in self.asks or row['id'] in seen_asks:
                    continue
                seen_asks.add(row['id'])
                specs.append(('ask.imported', actor, {'ask': row}, 'ask', row['id'], row['board']))
                n['asks'] += 1
            seen_reps = set()                         # 한 묶음 안의 같은 id 도 한 번만 (db.py 와 같게)
            for rep in payload.get('replies', []):
                if rep['id'] in self.replies or rep['id'] in seen_reps:
                    continue
                seen_reps.add(rep['id'])
                specs.append(('reply.imported', actor, {'reply': rep}, 'ask', rep.get('ask_id'), rep.get('board')))
                n['replies'] += 1
            for st in payload.get('states', []):
                cur = self.states.get((st['board'], st['card_id']))
                if cur and (cur['state'], cur['at'], cur['note']) == (st['state'], st['at'], st['note']):
                    continue
                specs.append(('card.state', actor, dict(st, imported=True), 'card', st['card_id'], st['board']))
                n['states'] += 1
            for p in payload.get('proposals', []):
                cur = self.props.get((p['board'], p['card_id']))
                if cur and cur['json'] == p['json'] and cur['chosen'] == p['chosen']:
                    continue
                specs.append(('proposal.set', actor, dict(p, imported=True), 'card', p['card_id'], p['board']))
                n['proposals'] += 1
            for v in payload.get('votes', []):
                if (v['board'], v['card_id'], v['voter'], v['at']) in self.votes:
                    continue
                specs.append(('vote', actor, dict(v, imported=True), 'card', v['card_id'], v['board']))
                n['votes'] += 1
            for x in payload.get('cancels', []):
                a = self.asks.get(x['id'])
                st = a['status'] if a else ('open' if x['id'] in seen_asks else None)
                if st is None or st in ('cancelled', 'done'):
                    continue
                if not a:   # 이번에 같이 넣는 문의 — 끝난 것인지 payload 에서 본다
                    src = next(r for r in payload['asks'] if r['id'] == x['id'])
                    if src.get('status') in ('cancelled', 'done'):
                        continue
                specs.append(('ask.cancelled', actor, {'id': x['id'], 'at': x['at'], 'note': x.get('note', ''), 'imported': True},
                              'ask', x['id'], None))
                n['cancels'] += 1
            specs.append(('import', actor, {'source': str(source), 'counts': n}, None, None, None))
            return specs
        self._commit(build)
        return n
