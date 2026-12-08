"""문의 글 양식 — 옛 serve_ask.py 의 parse_asks · _ask_fields · with_kind_line 을 옮긴 것 (규칙 그대로).

문의 한 건의 글(text)은 이런 줄로 된다 (막대가 만든다):
    [로컬 화면 문의] / 화면: / 주소: / 폭: / 열린 창: / 선택한 글자: / 짚은 곳 (n): / 종류: / 요청: … / 화면 사진: / 결과:
asks.md 한 항목: `- [ ] YYYY-MM-DD HH:MM · <id>` + 네 칸 들여쓴 본문. 처리하면 `[x]` + 맨 끝 `결과: …`.
"""
import re

from . import kinds as kinds_mod

KIND_LINE = re.compile(r'^종류:[^\n]*$', re.M)
ASK_HEAD = re.compile(r'^- \[( |x|X)\] (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})(?: · (\S+))?\s*$')
ASK_KEYS = {'화면': 'screen', '주소': 'url', '폭': 'width', '열린 창': 'modal', '선택한 글자': 'selected'}
CARD_RE = re.compile(r'^\[카드 ([^\]\s]+)\]\s*')
PIN_NO = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳'


def split_request(text):
    """(「요청:」 줄 앞 머리, 「요청:」 부터 끝). 종류 줄은 머리에서만 읽고 쓴다."""
    lines = text.split('\n')
    for i, l in enumerate(lines):
        if l.startswith('요청:'):
            return '\n'.join(lines[:i]), '\n'.join(lines[i:])
    return text, ''


def with_kind_line(text, kind):
    head, rest = split_request(text)
    line = f'종류: {kind}'
    head = KIND_LINE.sub(line, head, count=1) if KIND_LINE.search(head) else (head + '\n' + line if head else line)
    return head + ('\n' + rest if rest else '')


def parse_asks(text, kinds=None):
    """asks.md 글 → 문의 목록 (적힌 순서). 모르는 줄은 raw 에만 남는다."""
    items, cur = [], None
    for line in text.splitlines():
        m = ASK_HEAD.match(line)
        if m:
            cur = {'done': m.group(1) != ' ', 'date': m.group(2), 'time': m.group(3), 'id': m.group(4) or '', 'lines': []}
            items.append(cur)
        elif cur is not None:
            cur['lines'].append(line[4:] if line.startswith('    ') else line.strip())
    return [ask_fields(it, kinds) for it in items]


def fields_from_text(text, kinds=None):
    """문의 글 하나 → 칸들 (asks.md 머리 없이)."""
    return ask_fields({'done': False, 'date': '', 'time': '', 'id': '-', 'lines': str(text).split('\n')}, kinds)


def ask_fields(it, kinds=None):
    kinds = kinds or kinds_mod.load()
    it = dict(it)
    lines = it.pop('lines')
    while lines and not lines[-1].strip():
        lines.pop()
    out = dict(it, at=f"{it['date']} {it['time']}", screen='', url='', width='', modal='', selected='',
               pins=[], request='', result='', images=[], raw='\n'.join(lines), kind='', kind_guess=False)
    if not out['id']:   # 옛 항목 — 날짜시각으로 가른다
        out['id'] = 'at-' + it['date'].replace('-', '') + '-' + it['time'].replace(':', '')
    mode, req, res, pin, kind_seen = None, [], [], None, False
    for ln in lines:
        top = not ln.startswith(' ')
        key, sep, val = ln.partition(':')
        if mode == 'request' and not (top and ln.startswith(('화면 사진:', '결과:', '처리:'))):
            req.append(ln)
            continue
        if mode == 'result' and ln.strip():
            res.append(ln.strip())
            continue
        if top and ln.startswith(('결과:', '처리:')):
            mode = 'result'
            res.append(ln[3:].strip())
        elif top and ln.startswith('종류:') and not req and not kind_seen:
            mode, kind_seen = None, True
            out['kind'] = val.strip()
        elif top and ln.startswith('요청:'):
            mode = 'request'
            req.append(ln[3:].lstrip())
        elif top and ln.startswith('화면 사진:'):
            mode = 'images'
        elif top and (ln.startswith('짚은 곳') or ln.startswith('찍은 곳')):
            mode, pin = 'pins', None
        elif mode == 'images' and ln.strip():
            out['images'].append(ln.strip())
        elif mode == 'pins' and ln.strip():
            s = ln.strip()
            if pin is None or s[:1] in PIN_NO + '(':
                pin = []
                out['pins'].append(pin)
                s = s.lstrip(PIN_NO).strip() if s[:1] != '(' else s
            pin.append(s)
        elif top and sep and key in ASK_KEYS:
            mode = None
            out[ASK_KEYS[key]] = val.strip()
            if key == '선택한 글자':
                out['selected'] = out['selected'].strip('"')
    out['request'] = '\n'.join(req).strip()
    out['result'] = '\n'.join(x for x in res if x).strip()
    if out['kind'] not in kinds.kinds:
        out['kind'], out['kind_guess'] = kinds.guess(out['request']), True
    out['pins'] = ['\n'.join(p) for p in out['pins']]
    out['pin_summary'] = [' · '.join(l for l in p.split('\n') if not l.startswith(('크기:', '요소:'))) for p in out['pins']]
    m = CARD_RE.match(out['request'])
    out['card'] = m.group(1) if m else ''
    return out
