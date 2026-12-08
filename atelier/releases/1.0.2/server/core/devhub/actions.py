"""세션 쪽 동작 — HTTP 라우트(kokbar/routes.py)와 CLI 의 DB 직접 쓰기가 같은 코드를 쓴다."""
from .store import CARD_STATES, Conflict, NotFound

FREE_CARD_PREFIXES = ('ops:', 'kq-')   # 원천에 없어도 상태를 받는 카드 — 운영 칸 · 콕바 받은 칸(만들어진다)


class ActionError(Exception):
    def __init__(self, reason, extra=None):
        super().__init__(reason)
        self.reason = reason
        self.extra = extra or {}


def say(store, text, ask=None, card=None, board=None, kind='진행', who='세션', state=None,
        reply_kinds=('진행', '완료', '질문'), states=CARD_STATES):
    """세션의 말 한 줄 (+ 완료면 문의 끝냄 · 질문이면 결과만 · card+state 면 카드 상태). 쓴 seq 목록을 돌려준다."""
    text = str(text or '').strip()
    if kind not in reply_kinds:
        raise ActionError('kind', {'allowed': list(reply_kinds)})
    if not text and not state:
        raise ActionError('empty')
    if state and state not in states:
        raise ActionError('state', {'allowed': list(states)})
    a = store.get_ask(ask) if ask else None
    if ask and not a:
        raise NotFound(f'문의가 없다: {ask}')
    if state and not card:
        card = (a or {}).get('card_id') or None              # --ask 만 주면 그 문의의 카드를 이어받는다 (2026-12-04 C10)
        if not card:
            raise ActionError('card', {'message': '상태를 바꿀 카드가 없다 — --card 를 주거나 카드에서 온 문의(--ask)로'})
    if card and state and not card.startswith(FREE_CARD_PREFIXES) \
            and card not in {str(c.get('id')) for c in store.cards(board or 'default')}:
        e = Conflict(f'없는 카드: {card} (보드 {board or "default"})')   # 보이지 않는 상태가 쌓이지 않게 (2026-12-04 C20) → 409 card
        e.reason, e.extra = 'card', {'card': card, 'board': board or 'default'}
        raise e
    out = {'ok': True, 'seqs': []}
    if card and state:
        out['card'] = card
    if text:
        rep, seq = store.add_reply(text, ask_id=ask, card_id=card, board=board, kind=kind, actor=who)
        out['id'] = rep['id']
        out['seqs'].append(seq)
        if ask and kind in ('완료', '질문'):
            _, seq = store.set_result(ask, who, text, done=kind == '완료')
            out['seqs'].append(seq)
    if card and state:
        out['seqs'].append(store.set_card_state(board or 'default', card, state, who, text[:300]))
    return out
