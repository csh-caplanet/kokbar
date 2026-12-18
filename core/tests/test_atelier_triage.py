"""Atelier 1.0.4 받은 칸 한 키 처리(Triage) — 수락 · 거절 · 중복 · 미루기. r03.

POST /__at/boards/{b}/cards/{id}/triage {action: accept|reject|dup|snooze, reason?, target?}
저장은 기존 card_state(state · note) 그대로 — 새 칸 · 새 테이블 없음.
  accept → 확인대기 · reject → 완료 「거절[: 이유]」 · dup → 완료 「중복: <id>」 · snooze → 보류 「미룸 @<seq>」
미룬 카드는 data 의 state[id].snooze = 'on', 카드(또는 짝 문의)에 새 활동(card.state 말고)이 생기면 'woke'.
"""
import re
from pathlib import Path

from support import ORIGIN
from test_link import LinkCase

HTML = (Path(__file__).resolve().parents[2] / 'atelier' / 'web' / 'atelier.html').read_text(encoding='utf-8')


class TriageCase(LinkCase):
    def mk(self, text='x'):
        kid = self.fake.add_ask(text)
        self.tick()
        return 'kq-' + kid

    def tri(self, cid, body, origin=ORIGIN):
        return self.req('POST', f'/__at/boards/b1/cards/{cid}/triage', body, origin=origin)

    def st(self, cid):
        return self.hub.store.card_states('b1').get(cid) or {}

    def dstate(self, cid):
        s, _, d = self.req('GET', '/__at/boards/b1/data', origin=ORIGIN)
        self.assertEqual(s, 200)
        return d['state'].get(cid) or {}


class TriageActions(TriageCase):
    def test_accept_moves_to_check(self):
        cid = self.mk()
        s, _, d = self.tri(cid, {'action': 'accept'})
        self.assertEqual(s, 200, d)
        self.assertEqual(self.st(cid)['state'], '확인대기')
        self.assertEqual(d['state']['state'], '확인대기')

    def test_reject_with_and_without_reason(self):
        a, b = self.mk('a'), self.mk('b')
        s, _, d = self.tri(a, {'action': 'reject', 'reason': '범위 밖'})
        self.assertEqual(s, 200, d)
        self.assertEqual((self.st(a)['state'], self.st(a)['note']), ('완료', '거절: 범위 밖'))
        s, _, d = self.tri(b, {'action': 'reject'})
        self.assertEqual(s, 200, d)
        self.assertEqual((self.st(b)['state'], self.st(b)['note']), ('완료', '거절'))

    def test_dup_needs_existing_other_card(self):
        a, b = self.mk('a'), self.mk('b')
        self.assertEqual(self.tri(a, {'action': 'dup'})[0], 400)
        self.assertEqual(self.tri(a, {'action': 'dup', 'target': a})[0], 400)       # 자기 자신
        self.assertEqual(self.tri(a, {'action': 'dup', 'target': 'kq-nope'})[0], 400)
        self.assertEqual(self.st(a), {})
        s, _, d = self.tri(a, {'action': 'dup', 'target': b})
        self.assertEqual(s, 200, d)
        self.assertEqual((self.st(a)['state'], self.st(a)['note']), ('완료', f'중복: {b}'))

    def test_bad_action_400_and_unknown_card_404(self):
        a = self.mk()
        self.assertEqual(self.tri(a, {'action': 'zzz'})[0], 400)
        self.assertEqual(self.tri(a, {})[0], 400)
        self.assertEqual(self.tri('kq-nonexistent01', {'action': 'accept'})[0], 404)
        self.assertNotIn('kq-nonexistent01', self.hub.store.card_states('b1'))

    def test_needs_origin(self):
        a = self.mk()
        s, _, _ = self.req('POST', f'/__at/boards/b1/cards/{a}/triage', {'action': 'accept'})
        self.assertIn(s, (401, 403))
        self.assertEqual(self.st(a), {})

    def test_reason_is_capped(self):
        a = self.mk()
        self.tri(a, {'action': 'reject', 'reason': '가' * 1000})
        self.assertLessEqual(len(self.st(a)['note']), 300)


class TriageSnooze(TriageCase):
    def test_snooze_then_wakes_on_new_activity(self):
        a = self.mk()
        s, _, d = self.tri(a, {'action': 'snooze'})
        self.assertEqual(s, 200, d)
        self.assertEqual(self.st(a)['state'], '보류')
        self.assertTrue(re.fullmatch(r'미룸 @\d+', self.st(a)['note']), self.st(a))
        self.assertEqual(self.dstate(a).get('snooze'), 'on')
        self.assertEqual(self.dstate(a).get('snooze'), 'on')            # 상태 바꿈만으로는 안 깨어난다
        self.hub.store.add_reply('새 말', card_id=a, board='b1', kind='진행', actor='세션')
        self.hub.bus.notify()
        self.assertEqual(self.dstate(a).get('snooze'), 'woke')

    def test_other_card_activity_does_not_wake(self):
        a, b = self.mk('a'), self.mk('b')
        self.tri(a, {'action': 'snooze'})
        self.hub.store.add_reply('다른 카드', card_id=b, board='b1', kind='진행', actor='세션')
        self.hub.bus.notify()
        self.assertEqual(self.dstate(a).get('snooze'), 'on')

    def test_non_snoozed_has_no_snooze_flag(self):
        a = self.mk()
        self.tri(a, {'action': 'accept'})
        self.assertNotIn('snooze', self.dstate(a))

    def test_manual_state_change_ends_snooze(self):
        a = self.mk()
        self.tri(a, {'action': 'snooze'})
        self.req('POST', f'/__at/boards/b1/cards/{a}/state', {'state': '처리중'}, origin=ORIGIN)
        self.assertNotIn('snooze', self.dstate(a))


class TriageReview1(TriageCase):
    """codex 1차 검토(review1)에서 재현된 것 — 일반 카드 거절 · 대상 id 글자 그대로 · 200자 넘는 id · 다른 보드 사건."""

    def test_triage_rejects_non_inbox(self):
        a = self.mk()
        self.assertEqual(self.req('POST', f'/__at/boards/b1/cards/{a}/promote', {'type': 'defect'}, origin=ORIGIN)[0], 200)
        s, _, d = self.tri(a, {'action': 'reject'})
        self.assertEqual(s, 400, d)
        self.assertNotEqual(self.st(a).get('state'), '완료')

    def test_dup_preserves_literal_target(self):
        a = self.mk()
        self.hub.store.put_card('b1', {'id': 'A%41', 'title': 'x', 'inbox': True}, 'test')
        self.hub.store.put_card('b1', {'id': 'AA', 'title': 'y', 'inbox': True}, 'test')
        s, _, d = self.tri(a, {'action': 'dup', 'target': 'A%41'})
        self.assertEqual(s, 200, d)
        self.assertEqual(self.st(a)['note'], '중복: A%41')

    def test_triage_rejects_overlong_ids(self):
        a = self.mk()
        long_id = 'L' * 200
        self.hub.store.put_card('b1', {'id': long_id, 'title': 'x', 'inbox': True}, 'test')
        self.assertEqual(self.tri(a, {'action': 'dup', 'target': long_id + 'Z'})[0], 400)
        self.assertEqual(self.tri(long_id + 'Z', {'action': 'accept'})[0], 404)
        self.assertNotIn(long_id, self.hub.store.card_states('b1'))

    def test_other_board_does_not_wake(self):
        a = self.mk()
        self.tri(a, {'action': 'snooze'})
        self.hub.store.add_reply('다른 보드', card_id=a, board='b2', kind='진행', actor='세션')
        self.hub.bus.notify()
        self.assertEqual(self.dstate(a).get('snooze'), 'on')

    def test_wake_on_linked_atelier_ask_reply(self):
        a = self.mk()
        self.hub.store.link_ask('b1', atelier='at-ask-1', card=a, by='test')
        self.tri(a, {'action': 'snooze'})
        self.hub.store.add_reply('답', ask_id='at-ask-1', board='b1', kind='진행', actor='세션')
        self.hub.bus.notify()
        self.assertEqual(self.dstate(a).get('snooze'), 'woke')


class TriageReview2(TriageCase):
    """codex 2차 검토(review2)에서 재현된 것."""

    def test_dup_rejects_existing_overlong_target(self):
        a = self.mk()
        big = 'T' * 201
        self.hub.store.put_card('b1', {'id': big, 'title': 'x', 'inbox': True}, 'test')
        self.assertEqual(self.tri(a, {'action': 'dup', 'target': big})[0], 400)
        self.assertEqual(self.st(a), {})

    def test_foreign_ask_without_event_board_does_not_wake(self):
        a = self.mk()
        self.hub.store.create_ask({'id': 'foreign-1', 'created_at': '2026-12-16T00:00:00Z', 'text': 'x', 'board': 'b2', 'card_id': a})
        self.tri(a, {'action': 'snooze'})
        self.hub.store.add_reply('보드 없는 답', ask_id='foreign-1', kind='진행', actor='세션')
        self.hub.bus.notify()
        self.assertEqual(self.dstate(a).get('snooze'), 'on')


class TriageScreen(TriageCase):
    """atelier.html 정적 점검 — 키 · 안내 · 입력칸 가드 (동작은 Playwright 회귀표)."""

    def test_keys_declared_and_not_colliding(self):
        m = re.search(r"const TRIAGE_KEYS = \{([^}]*)\}", HTML)
        self.assertTrue(m, 'TRIAGE_KEYS 없음')
        keys = re.findall(r"(\w+):\s*'(\w)'", m.group(1))
        self.assertEqual(sorted(a for a, _ in keys), ['accept', 'dup', 'reject', 'snooze'])
        used = {'j', 'k', 'o', 'c', 'p', 'v', '/'}                      # 이미 있는 단축키
        self.assertFalse(used & {k for _, k in keys})
        self.assertEqual(len({k for _, k in keys}), 4)

    def test_keydown_guards(self):
        self.assertIn('e.repeat', HTML)          # 키를 길게 누르면 다음 카드까지 처리된다 (review1 P1)
        self.assertIn('e.isComposing', HTML)     # 조합 입력(IME) 중 · Escape
        self.assertNotIn('ae === document.body', HTML)   # 초점이 body 로 풀렸을 때 옛 cur 카드를 처리하지 않는다 (review2 P2)
        # 1.0.4 에서 뺀 길(다음 판): snzRefetch · keepFocus
        self.assertNotIn('snzRefetch', HTML)
        self.assertNotIn('keepFocus', HTML)

    def test_hint_and_guard(self):
        self.assertIn('data-triage-hint', HTML)
        self.assertIn("closest('input,textarea,select,[contenteditable]')", HTML)
