"""Atelier 서버 고침 (2026-12-04 개선 사냥 W10) — 항목마다 재현 시험.

C1 지운 카드 · X3 장부 ready · X7 긴 제안 키 · X8 codex 프로필 · 설정 본보기 경로 · C9 원천 경고 · C10 say 카드 이어받기 ·
C13 /kokbar.js 중계 안 함 · C18 who 설정 · C19 import {file} · C20 없는 카드 상태 409 · X5 board.meta 사건.
고객 데이터는 쓰지 않는다.
"""
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from support import ORIGIN, make_project
from test_atelier import CARDS, PROP, AtelierCase, Upstream

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'atelier') not in sys.path:
    sys.path.insert(0, str(ROOT / 'atelier'))

import ledger  # noqa: E402
from devhub import actions  # noqa: E402
from devhub.db import SqliteStore  # noqa: E402
from devhub.store import Conflict  # noqa: E402
from devhub.store_jsonl import JsonlStore  # noqa: E402


def touch(p):
    st = os.stat(p)
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))


class StoreRemoved(unittest.TestCase):
    """C1 — 원천에서 지운 카드는 보드에서도 빠지고 card.removed 사건이 난다. 받은 칸 kq- 카드는 원천과 무관해 남는다."""
    def check(self, s):
        s.upsert_cards('b', [{'id': 'a'}, {'id': 'b'}], title='t')
        s.put_card('b', {'id': 'kq-123', 'inbox': True})
        since = s.last_seq()
        changed, total = s.upsert_cards('b', [{'id': 'a'}], title='t')
        self.assertEqual((changed, total), (1, 1))
        self.assertEqual(sorted(c['id'] for c in s.cards('b')), ['a', 'kq-123'])
        evs = [e for e in s.events_since(since) if e['type'] == 'card.removed']
        self.assertEqual([(e['ref_id'], e['data']) for e in evs], [('b', {'board': 'b', 'id': 'b'})])
        self.assertEqual(s.upsert_cards('b', [{'id': 'a'}], title='t'), (0, 1))      # 두 번째는 아무 일 없음

    def test_sqlite(self):
        with tempfile.TemporaryDirectory() as d:
            self.check(SqliteStore(Path(d) / 'hub.db'))

    def test_jsonl(self):
        with tempfile.TemporaryDirectory() as d:
            s = JsonlStore(d)
            self.check(s)
            self.assertEqual(sorted(c['id'] for c in JsonlStore(d).cards('b')), ['a', 'kq-123'])   # 다시 읽어도 빠진 채


class LedgerReady(unittest.TestCase):
    """X3 — 작업 커밋이 원격에 없으면(missing · local) 다 됨이 아니다."""
    def test_commit_missing_not_ready(self):
        it = {'id': 'f#1', 'branch': 'f', 'n': 1, 'title': 't', 'status': '완료', 'commit': 'abc1234', 'url': '', 'note': '',
              'by': 'x', 'created_at': '2026-11-02T00:00:00Z', 'changed_at': '2026-11-02T00:00:00Z', 'updated_at': '2026-11-02T00:00:00Z'}
        runs = [{'id': f'r{k}', 'item': 'f#1', 'kind': k, 'result': 'pass', 'at': '2026-11-03', 'how': '', 'by': 'x', 'evidence': '',
                 'item_status': '완료', 'created_at': '2026-11-04T00:00:00Z'} for k, _ in ledger.KINDS]
        for cp, want in (('missing', False), ('local', False), ('pushed', True)):
            g = {'f': {'push': 'pushed', 'commits': {'abc1234': cp}}}
            row = ledger.summarize([it], runs, g)['branches'][0]['items'][0]
            self.assertEqual(row['ready'], want, cp)

    def test_kind_label_from_who(self):
        s = ledger.summarize([], [], {}, who='kim')
        self.assertEqual(dict((k['k'], k['t']) for k in s['kinds'])['csh'], 'kim 직접')   # 종류 이름(csh)은 그대로 — 옛 기록 호환
        runs, errs = ledger.parse_paste('1 kim 통과', [{'branch': 'f', 'n': 1}], 'f', today='2026-11-04', who='kim')
        self.assertEqual((errs, runs[0]['kind']), ([], 'csh'))


class VoteProfile(unittest.TestCase):
    """X8 — codex 프로필은 설정으로. 기본은 -p 없이."""
    def test_default_no_profile(self):
        import vote
        calls = []

        class R:
            stdout = '{"pick":"A","why":"x"}'
        vote.ask_codex(PROP, 'p', run=lambda cmd, **kw: calls.append(cmd) or R())
        self.assertNotIn('-p', calls[0])
        vote.ask_codex(PROP, 'p', profile='work', run=lambda cmd, **kw: calls.append(cmd) or R())
        self.assertEqual(calls[1][2:4], ['-p', 'work'])

    def test_template_no_fixed_home_path(self):
        from devhub import cli
        from devhub.config import FORGE_ROOT
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            cli.main(['init', '--dir', d, '--project', 'x', '--port', '8799'])
            text = (Path(d) / '.devtools' / 'config.toml').read_text(encoding='utf-8')
        self.assertNotIn('~/Projects/forge', text)   # oss-gate: ok
        # 2026-12-11 hunt2 F6: 커밋 대상 파일에 이 맥의 절대 경로를 넣지 않는다 (예전 기대값 assertIn 을 뒤집음)
        self.assertNotIn(str(FORGE_ROOT), text)


class W10Hub(AtelierCase):
    def poll(self, since, wait=5):
        _, _, got = self.req('GET', f'/__hub/events/poll?since={since}&wait={wait}', origin=ORIGIN)
        return got['events']

    def write_src(self, d):
        self.src.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
        touch(self.src)

    # C1 (허브) — 지운 카드가 data 에서 빠진다
    def test_removed_card_leaves_board(self):
        since = self.hub.bus.seq
        d = json.loads(json.dumps(CARDS))
        d['cards'] = d['cards'][:2]
        self.write_src(d)
        evs = self.poll(since)
        self.assertIn(('card.removed', 'c3'), [(e['type'], e['ref_id']) for e in evs])
        _, _, dd = self.data()
        self.assertEqual([c['id'] for c in dd['cards']], ['c1', 'c2'])

    # X5 — 카드 밖 칸만 바뀌어도 board.meta 사건
    def test_extra_only_change_emits_board_meta(self):
        since = self.hub.bus.seq
        d = json.loads(json.dumps(CARDS))
        d['verdict'] = 'GO'
        self.write_src(d)
        evs = self.poll(since)
        meta = [e for e in evs if e['type'] == 'board.meta']
        self.assertEqual(len(meta), 1, evs)
        self.assertEqual(meta[0]['board'], 'b1')
        self.assertEqual(meta[0]['data']['changed'], ['verdict'])
        self.assertEqual(meta[0]['data']['values'], {'verdict': 'GO'})
        big = dict(d, menu=['x' * 100] * 300)                # 큰 값은 values 를 빼고 칸 이름만
        since = self.hub.bus.seq
        self.write_src(big)
        meta = [e for e in self.poll(since) if e['type'] == 'board.meta']
        self.assertEqual((meta[0]['data']['changed'], 'values' in meta[0]['data']), (['menu'], False))

    # X7 — 4자가 넘는 키도 고를 수 있다
    def test_long_key_choose(self):
        prop = {'q': 'q', 'options': [{'key': 'option-a', 'title': 'A'}, {'key': 'option-b', 'title': 'B'}]}
        st, _, d = self.req('POST', '/__at/boards/b1/proposals', {'card': 'c1', 'proposal': prop}, token=True)
        self.assertEqual(st, 200, d)
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/choose', {'key': 'option-a'}, origin=ORIGIN)
        self.assertEqual((st, d.get('chosen')), (200, 'option-a'), d)
        st, _, d = self.req('POST', '/__at/boards/b1/votes', {'card': 'c1', 'votes': [{'who': 'Codex', 'pick': 'option-b'}]}, token=True)
        self.assertEqual(st, 200)
        self.assertEqual(self.hub.store.proposals('b1')['c1']['votes'][-1]['pick'], 'option-b')

    # C10 — --ask 만 주고 --state 면 문의의 카드를 이어받는다. 카드가 없으면 말없이 넘기지 않는다
    def test_say_state_inherits_ask_card(self):
        aid = self.post_ask('요청: [카드 c1] 고쳐줘')['id']
        self.assertEqual(self.hub.store.get_ask(aid)['card_id'], 'c1')
        st, _, d = self.req('POST', '/__hub/replies', {'text': '고침', 'ask': aid, 'state': '확인대기'}, token=True)
        self.assertEqual(st, 200, d)
        self.assertEqual(self.hub.store.card_states('b1')['c1']['state'], '확인대기')
        aid2 = self.post_ask('요청: 카드 없는 문의')['id']
        st, _, d = self.req('POST', '/__hub/replies', {'text': 'x', 'ask': aid2, 'state': '완료'}, token=True)
        self.assertEqual((st, d['reason']), (400, 'card'))

    # C20 — 없는 카드 상태는 409 (kq- · ops: 는 예외)
    def test_say_unknown_card_409(self):
        st, _, d = self.req('POST', '/__hub/replies', {'text': 'x', 'card': 'nope', 'state': '완료'}, token=True)
        self.assertEqual((st, d.get('reason')), (409, 'card'), d)
        self.assertNotIn('nope', self.hub.store.card_states('b1'))
        with self.assertRaises(Conflict):
            actions.say(self.hub.store, 'x', card='nope', board='b1', state='완료')
        actions.say(self.hub.store, 'x', card='ops:deploy', board='b1', state='완료')
        actions.say(self.hub.store, 'x', card='c2', board='b1', state='완료')

    # C9 — 원천이 처음부터 없으면 켤 때 경고 + data 에 이유
    def test_missing_source_warns_at_start(self):
        self.hub.stop()
        self.hub.stop = lambda: None
        from devhub import config
        from devhub.http import Hub
        cfg = config.load(explicit=self.cfg.path, overrides={'atelier': {'source': 'nope.json'}})
        out = io.StringIO()
        hub = Hub(cfg, port=self.port, out=out).start()
        try:
            self.assertIn('카드 원천이 없다', out.getvalue())
            self.hub, self.port = hub, hub.port
            _, _, dd = self.data()
            self.assertEqual(dd['ui']['source']['ok'], False)
            self.assertIn('nope.json', dd['ui']['source']['path'])
        finally:
            hub.stop()

    # C13 — Atelier 만 + proxy 면 /kokbar.js 를 앱으로 넘기지 않는다
    def test_kokbar_js_not_proxied(self):
        self.hub.stop()
        self.hub.stop = lambda: None
        from devhub import config
        from devhub.http import Hub
        cfg = config.load(explicit=self.cfg.path, overrides={'hub': {'modules': []}})
        hub = Hub(cfg, port=self.port, out=io.StringIO()).start()
        try:
            self.assertNotIn('kokbar', hub.app.modules)
            Upstream.seen = []
            st, _, _ = self.req('GET', '/kokbar.js')
            self.assertEqual(st, 404)
            self.assertEqual(Upstream.seen, [])
        finally:
            hub.stop()

    # C18 — 사람 이름 기본값은 설정 [atelier] who (기본 me)
    def test_who_default(self):
        st, _, d = self.req('POST', '/__at/boards/b1/ledger/items', {'branch': 'f', 'n': 1, 'title': 't'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        self.assertEqual(d['item']['by'], 'me')
        _, _, s = self.req('GET', '/__at/boards/b1/ledger', origin=ORIGIN)
        self.assertEqual({k['k']: k['t'] for k in s['kinds']}['csh'], 'me 직접')

    # C19 — import {file} 은 원천이 아닌 파일을 섞지 않고, 보드 제목을 덮지 않는다
    def test_import_other_file_rejected(self):
        other = self.tmp / '.devtools' / 'other.json'
        other.write_text(json.dumps({'cards': [{'id': 'x9'}]}), encoding='utf-8')
        st, _, d = self.req('POST', '/__at/boards/b1/import', {'file': 'other.json'}, token=True)
        self.assertEqual((st, d.get('reason')), (400, 'source'), d)
        self.assertNotIn('x9', [c['id'] for c in self.hub.store.cards('b1')])
        st, _, d = self.req('POST', '/__at/boards/b1/import', {'file': 'cards.json'}, token=True)   # 원천 그 파일이면 받는다
        self.assertEqual(st, 200, d)

    def test_import_file_keeps_title_when_no_source(self):
        from devhub.db import SqliteStore as _S   # noqa: F401
        at = self.hub.app.atelier
        at.source = None
        at.s = dict(at.s, title='내 보드')
        other = self.tmp / '.devtools' / 'other.json'
        other.write_text(json.dumps({'cards': [{'id': 'x9'}]}), encoding='utf-8')
        st, _, d = self.req('POST', '/__at/boards/b1/import', {'file': 'other.json'}, token=True)
        self.assertEqual(st, 200, d)
        self.assertEqual([c['id'] for c in self.hub.store.cards('b1')], ['x9'])      # 원천이 없으면 그 파일이 보드
        if hasattr(self.hub.store, '_conn'):
            r = self.hub.store._conn().execute('SELECT title FROM boards WHERE id=?', ('b1',)).fetchone()
            self.assertEqual(r['title'], '내 보드')


if __name__ == '__main__':
    unittest.main()
