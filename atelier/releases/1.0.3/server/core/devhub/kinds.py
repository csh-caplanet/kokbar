"""문의 종류 판정 — 규칙 정본은 kokbar/kinds.json 한 곳. 파일을 못 읽으면 같은 내용의 내장 규칙을 쓴다."""
import json
import re
from pathlib import Path

from .config import FORGE_ROOT

BUILTIN = {
    'kinds': ['요청', '답변', '질문', '기타'],
    'default': '요청',
    'rules': [
        {'kind': '답변', 're': r'대답|답변\s?(해|좀|을|달)|답\s?해\s?(줘|주)|알려\s?(줘|주)|설명\s?해\s?(줘|주)'},
        {'kind': '요청', 're': r'(줘|주세요|주라)|해야\s?(돼|되|해|지)|하자|바꿔|맞춰|고쳐|넣어|없애|지워|만들어|추가해|진행해|처리해'},
        {'kind': '질문', 're': r'[?？]\s*$|(야|나|까|니|냐|지|나요|까요|어요|죠)\s*[.。]?\s*$', 'last_line': True},
    ],
    'reply_kinds': ['진행', '완료', '질문'],
}


class Kinds:
    def __init__(self, spec, source=''):
        self.spec = spec
        self.source = source
        self.kinds = tuple(spec['kinds'])
        self.default = spec.get('default', self.kinds[0])
        self.reply_kinds = tuple(spec.get('reply_kinds') or BUILTIN['reply_kinds'])
        self.rules = [(r['kind'], re.compile(r['re']), bool(r.get('last_line'))) for r in spec['rules']]

    def guess(self, request):
        """요청 글 → 종류 추정. 「기타」 는 추정으로 나오지 않는다(사람이 고를 때만)."""
        t = str(request or '').strip()
        if not t:
            return self.default
        last = [l for l in t.splitlines() if l.strip()][-1].strip()
        for kind, rx, last_line in self.rules:
            if rx.search(last if last_line else t):
                return kind
        return self.default


_cache = {}


def load(path=None):
    p = Path(path) if path else FORGE_ROOT / 'kokbar' / 'kinds.json'
    key = str(p)
    try:
        mtime = p.stat().st_mtime_ns
    except OSError:
        mtime = None
    hit = _cache.get(key)
    if hit and hit[0] == mtime:
        return hit[1]
    if mtime is None:
        k = Kinds(BUILTIN, 'builtin')
    else:
        with open(p, encoding='utf-8') as f:
            k = Kinds(json.load(f), key)
    _cache[key] = (mtime, k)
    return k
