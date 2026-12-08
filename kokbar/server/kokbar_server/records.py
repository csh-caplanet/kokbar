"""기록 — asks.md(문의) · notes.jsonl(답) · asks/(화면 사진) 읽기와 쓰기.

양식은 옛 수신기 serve_ask.py(2026-10-02 판)와 **같다** — Atelier · 9998 기록 화면 · `atl kokbar` 가 손대지 않고 읽는다.
읽는 쪽(parse_asks · read_history · read_notes · guess_kind)은 옛 코드를 그대로 옮겼다. 고치면 옛 판과의 골든 시험이 깨진다.

asks.md 한 항목: `- [ ] YYYY-MM-DD HH:MM · <id>` + 네 칸 들여쓴 본문. 처리하면 `[x]` 로 바꾸고 맨 끝에 `결과: …` 한 줄.
notes.jsonl 한 줄: {"id","ts","kind","ask","card","text"} (+ 사람이 /inbox 에서 남기면 "by":"inbox").
"""
from urllib.parse import urlsplit
import contextlib
import json
import os
import re
import sys
import threading
import time
import uuid

try:
    import fcntl
except ImportError:          # Windows — 잠금 없이 (옛 say.py 도 잠그지 않았다)
    fcntl = None


# ── 문의 종류 (2026-09-29) — 막대 guessKind 와 같은 규칙 ─────────────────
KINDS = ('요청', '답변', '질문', '기타', '업무')   # 업무 (1.0.38) — 화면에 안 묶인 문의. 글로 추정하지 않는다(고를 때만)
SAY_KINDS = ('진행', '완료', '질문', '안 함')   # 안 함 (1.0.39) — 세션이 「이건 안 한다 — 이유」 로 닫는다. 완료처럼 [x] + 결과 줄(「안 함: 이유」)
KIND_LINE = re.compile(r'^종류:[^\n]*$', re.M)
ANSWER_RE = re.compile(r'대답|답변\s?(해|좀|을|달)|답\s?해\s?(줘|주)|알려\s?(줘|주)|설명\s?해\s?(줘|주)')
DO_RE = re.compile(r'(줘|주세요|주라)|해야\s?(돼|되|해|지)|하자|바꿔|맞춰|고쳐|넣어|없애|지워|만들어|추가해|진행해|처리해')
QUESTION_RE = re.compile(r'[?？]\s*$|(야|나|까|니|냐|지|나요|까요|어요|죠)\s*[.。]?\s*$')


def guess_kind(request):
    """요청 글 → 종류 추정. 답변 > 요청(해 달라는 말) > 질문(물음표로 끝남) > 요청. 기타는 추정하지 않는다."""
    t = str(request or '').strip()
    if not t:
        return '요청'
    if ANSWER_RE.search(t):
        return '답변'
    if DO_RE.search(t):
        return '요청'
    last = [l for l in t.splitlines() if l.strip()][-1]
    if QUESTION_RE.search(last.strip()):
        return '질문'
    return '요청'


def split_request(text):
    """문의 글 → (「요청:」 줄 앞 머리, 「요청:」 부터 끝). 종류 줄은 머리에서만 읽고 쓴다."""
    lines = text.split('\n')
    for i, l in enumerate(lines):
        if l.startswith('요청:'):
            return '\n'.join(lines[:i]), '\n'.join(lines[i:])
    return text, ''


def with_kind_line(text, kind):
    """문의 글의 머리에 「종류:」 줄을 둔다 — 있으면 값만 바꾸고, 없으면 「요청:」 줄 바로 앞(없으면 끝)에."""
    head, rest = split_request(text)
    line = f'종류: {kind}'
    head = KIND_LINE.sub(line, head, count=1) if KIND_LINE.search(head) else (head + '\n' + line if head else line)
    return head + ('\n' + rest if rest else '')


# ── 읽기 ─────────────────────────────────────────────
ASK_HEAD = re.compile(r'^- \[( |x|X)\] (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})(?: · (\S+))?\s*$')
ASK_KEYS = {'화면': 'screen', '주소': 'url', '폭': 'width', '열린 창': 'modal', '선택한 글자': 'selected',
            '출처': 'source_line', '보낸 곳': 'from_line'}
# 출처 (1.0.12) — 「출처: <이름> · <호스트:포트>」 = 이 문의(이어 묻기면 처음 문의)가 온 화면 · 「보낸 곳:」 = 실제로 친 화면(다를 때만)
SOURCE_LINE = re.compile(r'^(출처|보낸 곳):[^\n]*$', re.M)
FOLLOW_RE = re.compile(r'^(?:\[카드 [^\]]+\]\s*)?\[(?:이어서|취소|완료|나중에) ([0-9a-f]+)\]')
URL_HOST = re.compile(r'^[a-z][a-z0-9+.-]*://([^/?#\s]+)', re.I)


def origin_host(url):
    """'http://localhost:15127/admin' · 'http://localhost:15127' → 'localhost:15127'. 못 읽으면 ''"""
    m = URL_HOST.match(str(url or '').strip())
    return m.group(1).lower() if m else ''


def port_of(host):
    """'localhost:15127' → '15127' · '[::1]:80' → '80' · 'example.test' → ''"""
    m = re.search(r':(\d{1,5})$', str(host or ''))
    return m.group(1) if m else ''


def source_text(label, origin):
    """기록 줄 값 — 이름이 있으면 '이름 · 호스트:포트', 없으면 '호스트:포트'"""
    return f'{label} · {origin}' if label and label != origin else origin


def split_source(val):
    """'feat-newsletter · localhost:15127' → ('feat-newsletter', 'localhost:15127') · 'localhost:15127' → ('', 'localhost:15127')"""
    label, sep, origin = str(val or '').strip().rpartition(' · ')
    return (label.strip(), origin.strip()) if sep else ('', origin.strip())


def parent_of(request):
    """[이어서 id] · [취소 id] · [완료 id] · [나중에 id] 로 시작하는 요청 → 그 id (없으면 '')"""
    m = FOLLOW_RE.match(str(request or '').lstrip())
    return m.group(1) if m else ''


def with_source_lines(text, source, sent_from=''):
    """문의 글의 머리(「요청:」 줄 앞)에 「출처:」 (+ 다를 때 「보낸 곳:」) 를 둔다. 화면이 보낸 같은 이름 줄은 지우고 수신기 값으로 쓴다."""
    head, rest = split_request(text)
    head = '\n'.join(l for l in head.split('\n') if not SOURCE_LINE.match(l)) if SOURCE_LINE.search(head) else head
    lines = [f'출처: {source}'] + ([f'보낸 곳: {sent_from}'] if sent_from else [])
    head = (head + '\n' if head else '') + '\n'.join(lines)
    return head + ('\n' + rest if rest else '')


def parse_asks(text):
    """asks.md 글을 문의 목록으로 — 적힌 순서(오래된 것부터). 모르는 줄은 raw 에만 남는다."""
    items, cur = [], None
    for line in text.splitlines():
        m = ASK_HEAD.match(line)
        if m:
            cur = {'done': m.group(1) != ' ', 'date': m.group(2), 'time': m.group(3), 'id': m.group(4) or '', 'lines': []}
            items.append(cur)
        elif cur is not None:
            cur['lines'].append(line[4:] if line.startswith('    ') else line.strip())
    return [ask_fields(it) for it in items]


# 업무 머리 줄 (1.0.38) — 막대가 업무 문의 맨 앞([로컬 화면 문의] 바로 다음)에 넣는 정해진 글. 옛 수신기(1.0.37 까지)는 「종류: 업무」 를
#   글로 추정해 「종류: 요청」 으로 바꿔 적지만 이 줄은 남긴다 — 정해진 자리 · 정해진 글 그대로일 때만 업무로 읽는다 (codex · claude 1.0.38 1차)
WORK_LINE = '업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다'


def work_head(lines):
    rows = [ln.strip() for ln in lines if ln.strip()][:2]
    if rows and rows[0].startswith('[') and rows[0].endswith(']'):
        rows = rows[1:]
    return bool(rows) and rows[0] == WORK_LINE


def ask_fields(it):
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
        # 「처리:」 는 2026-09-28 전의 결과 줄 이름이다 — 결과: 와 같이 읽는다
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
            if pin is None or s[:1] in '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳(':
                pin = []
                out['pins'].append(pin)
                s = s.lstrip('①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳').strip() if s[:1] != '(' else s
            pin.append(s)
        elif top and sep and key in ASK_KEYS:
            mode = None
            out[ASK_KEYS[key]] = val.strip()
            if key == '선택한 글자':
                out['selected'] = out['selected'].strip('"')
    out['request'] = '\n'.join(req).strip()
    out['result'] = '\n'.join(x for x in res if x).strip()
    if work_head(lines):
        out['kind'], out['kind_guess'] = '업무', False
    elif out['kind'] not in KINDS:
        out['kind'], out['kind_guess'] = guess_kind(out['request']), True
    out['pins'] = ['\n'.join(p) for p in out['pins']]
    # 출처 (1.0.12) — 줄이 없는 옛 문의는 주소에서. 이어 묻기의 처음 문의 출처 물려받기는 read_history 가 한다
    label, origin = split_source(out.pop('source_line', ''))
    flabel, forigin = split_source(out.pop('from_line', ''))
    out['source_set'] = bool(origin)
    out['origin'] = origin or origin_host(out['url'])
    out['source'] = label
    out['from'] = forigin or out['origin']
    out['from_label'] = flabel
    out['parent'] = parent_of(out['request'])
    out['pin_summary'] = [' · '.join(l for l in p.split('\n') if not l.startswith(('크기:', '요소:', '줄:'))) for p in out['pins']]
    return out


_ask_fields = ask_fields   # 옛 이름


def inherit_sources(items, label_of=None):
    """출처 줄이 없는 옛 이어 묻기는 처음 문의의 출처를 물려받는다(같은 기록 안에서, 사슬은 8단까지).
    label_of(origin) → 이름 이 있으면 이름이 빈 항목을 채운다. 제자리에서 고치고 items 를 돌려준다."""
    by = {(x.get('src', ''), x['id']): x for x in items}

    def root(x, depth=0):
        if x.get('source_set') or not x.get('parent') or depth > 8:
            return x
        p = by.get((x.get('src', ''), x['parent']))
        return root(p, depth + 1) if p else x

    for x in items:
        r = root(x)
        if r is not x:
            x['origin'], x['source'] = r['origin'], r['source']
        if label_of:
            x['source'] = x['source'] or label_of(x['origin'])
            x['from_label'] = x['from_label'] or label_of(x['from'])
    return items


def source_match(x, want):
    """want = 포트('15127') · 호스트:포트 · 이름 중 하나 — 출처(처음 문의 기준)가 맞나"""
    want = str(want or '').strip().lower()
    if not want:
        return True
    o = str(x.get('origin', '')).lower()
    return want in (o, port_of(o), str(x.get('source', '')).lower())


_DETAIL = re.compile(r'^(\d+|[0-9a-f]{12,}|[0-9a-f-]{32,36})$', re.I)


def menu_key(url):
    """주소 → 메뉴 (1.0.24) — 경로에서 쿼리 · # · 상세 칸(숫자 · 긴 16진 · uuid)을 빼고 끝 / 를 뗀다. /production/67?x#y → /production"""
    u = str(url or '').strip()
    if not u:
        return ''
    path = urlsplit(u).path if '://' in u else u.split('?')[0].split('#')[0]
    parts = [x for x in path.split('/') if x and not _DETAIL.match(x)]
    return '/' + '/'.join(parts)


def _squash(t):
    return re.sub(r'\s+', '', str(t or '')).lower()


def _menus(items, label_of=None):
    """이어 묻기는 처음 문의의 메뉴를 따른다(사슬 8단). 제자리에서 menu 를 채운다"""
    by = {(x.get('src', ''), x['id']): x for x in items}
    for x in items:
        r, depth = x, 0
        while r.get('parent') and depth < 8:
            p = by.get((r.get('src', ''), r['parent']))
            if not p:
                break
            r, depth = p, depth + 1
        x['menu'] = menu_key(r.get('url', ''))


def _matches(x, words, said):
    hay = _squash(' '.join([x['request'], x.get('screen', ''), x.get('url', ''), x['id'], x.get('result', ''), said.get((x.get('src', ''), x['id']), '')]))
    return all(w in hay for w in words)


OPEN_MAX = 2000   # open=1 의 상한 (1.0.38, claude 2차 P3) — 넘으면 응답에 truncated: true
CANCEL_RE = re.compile(r'^(?:\[카드 [^\]]+\]\s*)?\[취소 ([0-9a-f]+)\]')


def read_history(folder, limit=None, kind=None, also=(), source=None, label_of=None, path=None, q=None, star=False,
                 open_only=False, ids=None):
    """폴더의 asks.md → {total, open, kinds, sources, items(최신부터)}. also = [(이름, 문의폴더, 답폴더)] 를 src=이름 으로 섞는다(읽기 전용).
    source(1.0.12) — 출처로 거른다(포트 · 호스트:포트 · 이름). sources = {출처 열쇠: {label, origin, total, open}} 는 거르기 전 전체."""
    items = read_asks(folder)
    for label, adir, _ in also:
        items += [dict(x, src=label) for x in read_asks(adir)]
    inherit_sources(items, label_of)
    items.sort(key=lambda x: x['at'], reverse=True)
    gone = {(x.get('src', ''), m.group(1)) for x in items for m in [CANCEL_RE.match(x['request'])] if m} if open_only or ids is not None else set()
    sources = {}
    for x in items:
        key = port_of(x['origin']) or x['origin']
        if not key:
            continue
        s = sources.setdefault(key, {'label': x['source'], 'origin': x['origin'], 'total': 0, 'open': 0})
        s['label'] = s['label'] or x['source']
        s['total'] += 1
        s['open'] += 0 if x['done'] else 1
    if source:
        items = [x for x in items if source_match(x, source)]
    _reads(items, folder, also)
    if star:   # 다시 보기 별표만 (1.0.29) — 막대가 불러온 30건 밖의 별 문의도 탭에 내려고
        items = [x for x in items if x.get('star')]
    _menus(items)
    menus = {}
    for x in items:
        if x['menu']:
            m = menus.setdefault(x['menu'], {'total': 0, 'open': 0})
            m['total'] += 1
            m['open'] += 0 if x['done'] else 1
    if path:
        want = menu_key(path)
        items = [x for x in items if x['menu'] == want]
    words = [_squash(w) for w in str(q or '').split() if w.strip()]
    if words:
        said = {}
        for r in read_note_rows(folder):
            said[('', r.get('ask', ''))] = said.get(('', r.get('ask', '')), '') + ' ' + str(r.get('text', ''))
        for label, _, ndir in also:
            for r in read_note_rows(ndir):
                said[(label, r.get('ask', ''))] = said.get((label, r.get('ask', '')), '') + ' ' + str(r.get('text', ''))
        items = [x for x in items if _matches(x, words, said)]
    kinds = {k: {'total': sum(1 for x in items if x['kind'] == k), 'open': sum(1 for x in items if x['kind'] == k and not x['done'])}
             for k in KINDS}
    if kind in KINDS:
        items = [x for x in items if x['kind'] == kind]
    if open_only:   # 열린 것 전부 (1.0.38) — 끝나지 않고([ ]) 취소하지 않은 것. 상한 OPEN_MAX — 업무 칩 · 완료 알림이 최근 n건 밖의 옛 업무를 놓치지 않게
        items = [x for x in items if not x['done'] and (x.get('src', ''), x['id']) not in gone and not CANCEL_RE.match(x['request'])]
        limit, cut = OPEN_MAX, len(items) > OPEN_MAX
    if ids is not None:   # 고른 문의만 (1.0.38) — 열린 목록에서 빠진 업무가 끝났는지 · 취소인지 보려고
        want = set(ids)
        items = [dict(x, canceled=(x.get('src', ''), x['id']) in gone) for x in items if x['id'] in want]   # canceled — 막대가 열린 id 기억에서 조용히 뺀다 (claude 1.0.38 4차)
        limit = None
    out = {'total': len(items), 'open': sum(1 for x in items if not x['done']), 'kinds': kinds, 'sources': sources, 'menus': menus,
           'items': items[:limit] if limit else items}
    if open_only:   # 막대가 「이 수신기는 open=1 을 안다」 를 알아보는 표 — 칩 숫자의 정본으로 쓴다
        out['open_only'], out['truncated'] = True, cut
    links = read_card_links(folder)
    if links:   # 카드 칩 (link 1, 2026-12-04) — 이 폴더 문의만(--also 는 그 폴더 것이 아니다). 파일이 없으면 바이트 그대로
        for x in out['items']:
            if not x.get('src') and x['id'] and x['id'] in links:
                x['card'] = links[x['id']]
    return out


# ── 카드 짝 (link 1, 2026-12-04) — Atelier 가 <문의 폴더>/card-links.json 을 바꿔치기로 쓴다. 수신기는 읽기만 ──
CARD_LINKS = 'card-links.json'
CARD_KEYS = (('card', 80), ('state', 40), ('title', 200), ('at', 40))


def read_card_links(folder):
    """{문의id: {card, state, title, at}} — 없거나 · 깨졌거나 · 표가 아니면 {}. card 가 빈 글인 칸은 버리고, 다른 칸은 글만(아니면 빈 글) 길이를 자른다"""
    try:
        with open(os.path.join(folder, CARD_LINKS), encoding='utf-8') as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in raw.items():
        if not isinstance(v, dict) or not isinstance(v.get('card'), str) or not v['card'].strip():
            continue
        out[k] = {c: v[c][:n] if isinstance(v.get(c), str) else '' for c, n in CARD_KEYS}
    return out


# ── 업무 사건 피드 (1.0.39) — 끝난 업무를 수신기가 한 번씩 순번을 붙여 쌓는다. 규칙표 docs/work-notify.md ──
EVENTS = 'events.jsonl'
EVENTS_PAGE = 500
HUMAN_BY = ('bar', 'inbox')   # 사람이 막대 · /inbox 에서 남긴 말 (막대 util HUMAN_BY 와 같다)
MARK_DONE_RE = re.compile(r'^(?:\[카드 [^\]]+\]\s*)?\[완료 ([0-9a-f]+)\]')
CTRL_RE = re.compile(r'^(?:\[카드 [^\]]+\]\s*)?\[(완료|나중에|취소) [0-9a-f]+\]')
WHAT_HEAD = re.compile(r'^무엇\s*[:：]\s*')


def work_what(request):
    """업무 한 줄 이름 — 요청 첫 줄에서 「무엇:」 을 떼고 80자"""
    line = next((l.strip() for l in str(request or '').splitlines() if l.strip()), '')
    return WHAT_HEAD.sub('', line)[:80]


def ended_work(folder, have=(), now=None):
    """아직 사건이 없는(have 밖) 끝난 업무 → 사건 칸 목록(asks.md 에 적힌 차례). 규칙은 docs/work-notify.md 1절 표 — 위가 이긴다"""
    items = read_asks(folder)   # 최신부터 — 덮어쓰면 가장 오래된 것이 남는다
    canceled, marks = {}, {}
    for x in items:
        m = CANCEL_RE.match(x['request'])
        if m:
            canceled[m.group(1)] = x['at']
        m = MARK_DONE_RE.match(x['request'])
        if m:
            marks[m.group(1)] = x['at']
    last_end = {}
    for r in read_note_rows(folder):   # 적힌 차례 — 마지막 끝 답이 이긴다(규칙표 1절, codex 1.0.39 게이트 1차). 사건이 생긴 뒤에는 바뀌지 않는다(have)
        a = str(r.get('ask') or '')
        if a and r.get('kind') in ('완료', '안 함'):
            last_end[a] = r
    stamp = now or time.strftime('%Y-%m-%d %H:%M:%S')
    out = []
    for i, x in enumerate(reversed(items)):   # 적힌 차례(오래된 것부터) — 같은 시각이면 이 차례로 seq 를 준다(임의 id 로 가르지 않는다)
        if x['kind'] != '업무' or x['id'] in have or CTRL_RE.match(x['request']):
            continue
        n = last_end.get(x['id'])
        if x['id'] in canceled:
            ev = (canceled[x['id']], '취소', 'human', '')
        elif n is not None:
            by = str(n.get('by') or '')
            ev = (str(n.get('ts') or stamp), n['kind'], 'human' if by in HUMAN_BY else 'session', by)
        elif x['done']:
            ev = (stamp, '완료', 'unknown', '')
        elif x['id'] in marks:
            ev = (marks[x['id']], '완료', 'human', 'mark')
        else:
            continue
        out.append((ev[0], i, {'ts': ev[0], 'ask': x['id'], 'end': ev[1], 'who': ev[2], 'by': ev[3], 'what': work_what(x['request'])}))
    return [e[2] for e in out]   # 한 번에 생긴 사건은 asks.md 에 적힌 차례로 — 시각(분 · 초 섞임)으로 가르면 두 판 · 두 번이 갈린다


def sync_events(folder, now=None):
    """events.jsonl 을 지금 기록에 맞춘다(끝난 업무마다 사건 한 번) → (epoch, 사건 목록). 첫 줄이 epoch 머리가 아니면 새로 만든다"""
    path = os.path.join(folder, EVENTS)
    with locked(path, 'a+') as f:
        f.seek(0)
        raw = f.read()
        lines = raw.split('\n')   # 줄 바꿈만 — what 안의 \u2028 등은 json 이 풀지 않는다
        epoch, rows = None, []
        try:
            head = json.loads(lines[0]) if lines[0] else None
        except ValueError:
            head = None
        if isinstance(head, dict) and isinstance(head.get('epoch'), str) and 'seq' not in head:
            epoch = head['epoch']
            for line in lines[1:]:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and isinstance(row.get('seq'), int) and not isinstance(row.get('seq'), bool):
                    rows.append(row)
        # 끝에 개행 없는 줄(쓰다 끊김) — 다음 덧붙임이 그 줄에 붙어 사건이 사라지지 않게 먼저 줄을 끊는다.
        #   깨진 꼬리는 읽을 때 건너뛰고, 온전한 줄이면 그 사건은 산다 (codex 1.0.39 게이트 1차)
        write = '\n' if raw and not raw.endswith('\n') else ''
        if epoch is None:
            epoch = uuid.uuid4().hex[:12]
            f.seek(0)
            f.truncate()
            write = json.dumps({'epoch': epoch, 'v': 1}, ensure_ascii=False) + '\n'
        last = max((r['seq'] for r in rows), default=0)
        for ev in ended_work(folder, {str(r.get('ask')) for r in rows}, now):
            last += 1
            row = {'seq': last, **ev}
            rows.append(row)
            write += json.dumps(row, ensure_ascii=False) + '\n'
        if write:
            f.write(write)
    return epoch, rows


def read_events(folder, since=None, limit=EVENTS_PAGE, now=None):
    """GET /events — since 가 없으면 사건 없이 last 만, 있으면 seq > since 를 limit 개까지(more = 더 있다)"""
    epoch, rows = sync_events(folder, now)
    last = max((r['seq'] for r in rows), default=0)
    ev = [r for r in rows if r['seq'] > since] if since is not None else []
    return {'ok': True, 'epoch': epoch, 'last': last, 'events': ev[:limit], 'more': len(ev) > limit}


def ask_chain(folder, ask_id, src='', also=(), depth=8):
    """이어 묻기 사슬 (1.0.21) — 그 문의의 앞선 문의들을 처음 → 바로 앞 순으로. 없는 문의면 None.
    각 항목에 answer = 마지막 세션 답 {kind, text, ts} (답 줄이 없으면 결과:, 둘 다 없으면 None) · notes = 답 수.
    기록 판은 최근 몇십 건만 받아 오니 부모가 목록 밖이어도 여기서 찾는다. 순환 · 깊이 depth 를 넘으면 거기서 멈춘다."""
    items = [dict(x, src='') for x in read_asks(folder)]
    notes = [dict(r, src='') for r in read_note_rows(folder)]
    for label, adir, ndir in also:
        items += [dict(x, src=label) for x in read_asks(adir)]
        notes += [dict(r, src=label) for r in read_note_rows(ndir)]
    by = {(x['src'], x['id']): x for x in items}
    cur = by.get((src or '', ask_id))
    if not cur:
        return None
    said = {}
    for r in notes:
        if r.get('ask'):
            said.setdefault((r.get('src', ''), r['ask']), []).append(r)
    chain, seen = [], {cur['id']}
    while cur.get('parent') and len(chain) < depth:
        p = by.get((cur['src'], cur['parent']))
        if not p or p['id'] in seen:
            break
        seen.add(p['id'])
        rows = sorted(said.get((p['src'], p['id']), []), key=lambda r: str(r.get('ts', '')))
        last = rows[-1] if rows else None
        answer = ({'kind': str(last.get('kind', '')), 'text': str(last.get('text', '')), 'ts': str(last.get('ts', ''))} if last
                  else {'kind': '완료', 'text': p['result'], 'ts': ''} if p['result'] else None)
        chain.append({k: p[k] for k in ('id', 'src', 'at', 'screen', 'url', 'kind', 'request', 'done', 'images')}
                     | {'answer': answer, 'notes': len(rows)})
        cur = p
    chain.reverse()
    return chain


def read_asks(folder):
    """asks.md → 최신부터 문의 목록 (없으면 빈 목록)"""
    try:
        with open(os.path.join(folder, 'asks.md'), encoding='utf-8') as f:
            items = parse_asks(f.read())
    except FileNotFoundError:
        items = []
    items.reverse()
    return items


_read_asks = read_asks


def read_notes(folder, limit=500, also=()):
    """폴더의 notes.jsonl 을 적힌 순서로. 깨진 줄은 건너뛴다. also 의 답폴더를 src=이름 으로 섞어 시간순."""
    out = read_note_rows(folder)
    for label, _, ndir in also:
        out += [dict(r, src=label) for r in read_note_rows(ndir)]
    if also:
        out.sort(key=lambda r: str(r.get('ts', '')))
    return out[-limit:]


def read_note_rows(folder):
    out = []
    path = folder if str(folder).endswith('.jsonl') else os.path.join(folder, 'notes.jsonl')
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    out.append(row)
    except FileNotFoundError:
        pass
    return out


_read_note_rows = read_note_rows


# ── 읽음 (1.0.25) — 세션이 문의를 가져간 때. wait · read · say 가 적고 /history 가 read 칸으로 낸다 ──
READS = 'reads.json'


def read_marks(folder):
    """<폴더>/reads.json → {문의 id: 처음 읽은 때}. 없거나 깨졌으면 빈 것"""
    try:
        with open(os.path.join(folder, READS), encoding='utf-8') as f:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_SH)   # 쓰는 쪽이 비우고 다시 쓰는 동안 빈 파일을 읽지 않게
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in d.items()} if isinstance(d, dict) else {}


HOLD = 'reads.hold.json'   # kokbar_watch 가 남긴 읽음 중 아직 답을 못 낸 것 {id: 찍은 값} — 취소되면 이것만 되돌린다 (1.0.39 게이트 3차)


def _hold_load(folder):
    try:
        with open(os.path.join(folder, HOLD), encoding='utf-8') as f:
            h = json.load(f)
    except (OSError, ValueError):
        return None
    return h if isinstance(h, dict) else {}


def _hold_save(folder, h):
    p = os.path.join(folder, HOLD)
    if h:
        with open(p, 'w', encoding='utf-8') as f:
            f.write(json.dumps(h, ensure_ascii=False, indent=0))
    else:
        try:
            os.remove(p)
        except OSError:
            pass


def mark_read(folder, ids, now=None, hold=False):
    """처음 읽은 때만 남긴다(다시 읽어도 안 바꿈). 새로 적은 id 목록을 돌려준다.
    hold=True(kokbar_watch) 면 새로 적은 것을 「아직 답 전」 으로도 남긴다. 다른 쪽(hold 없이)이 같은 id 를 읽으면 그 표를 지운다 — 남이 읽은 것은 되돌리지 않게.
    표 파일(reads.hold.json)은 reads.json 잠금 안에서만 읽고 쓴다"""
    ids = [str(i) for i in ids if i]
    if not ids:
        return []
    now = now or time.strftime('%Y-%m-%d %H:%M:%S')
    path = os.path.join(folder, READS)
    with locked(path, 'a+') as f:
        f.seek(0)
        try:
            d = json.loads(f.read() or '{}')
        except ValueError:
            d = {}
        if not isinstance(d, dict):
            d = {}
        h = _hold_load(folder)
        if h and not hold and any(i in h for i in ids):
            _hold_save(folder, {k: v for k, v in h.items() if k not in ids})
        new = [i for i in ids if i not in d]
        if not new:
            return []
        for i in new:
            d[i] = now
        f.seek(0)
        f.truncate()
        f.write(json.dumps(d, ensure_ascii=False, indent=0))
        if hold:
            _hold_save(folder, {**(h or {}), **{i: now for i in new}})
    return new


def unmark_read(folder, marks):
    """취소된 kokbar_watch 가 남긴 읽음을 되돌린다 — marks {id: 그 watch 가 찍은 값} 중 아직 답 전 표에 같은 값으로 있고 reads.json 값도 같은 것만.
    그사이 남이 읽었으면(표가 지워짐) 손대지 않는다. 지운 id 목록"""
    marks = {str(k): str(v) for k, v in dict(marks or {}).items() if k}
    if not marks:
        return []
    path = os.path.join(folder, READS)
    with locked(path, 'a+') as f:
        f.seek(0)
        try:
            d = json.loads(f.read() or '{}')
        except ValueError:
            return []
        if not isinstance(d, dict):
            return []
        h = _hold_load(folder) or {}
        gone = [i for i, v in marks.items() if h.get(i) == v and d.get(i) == v]
        if any(i in h for i in marks):
            _hold_save(folder, {k: v for k, v in h.items() if k not in marks})
        if not gone:
            return []
        for i in gone:
            del d[i]
        f.seek(0)
        f.truncate()
        f.write(json.dumps(d, ensure_ascii=False, indent=0))
    return gone


def release_hold(folder, marks):
    """watch 가 답을 냈다 — 그 읽음은 확정(표에서만 뺀다)"""
    ids = [str(k) for k in dict(marks or {})]
    if not ids:
        return
    with locked(os.path.join(folder, READS), 'a+'):
        h = _hold_load(folder)
        if h and any(i in h for i in ids):
            _hold_save(folder, {k: v for k, v in h.items() if k not in ids})


def _reads(items, folder, also=()):
    marks = {'': read_marks(folder)}
    stars = {'': star_marks(folder)}
    for label, adir, _ in also:
        marks[label] = read_marks(adir)
        stars[label] = star_marks(adir)
    for x in items:
        t = marks.get(x.get('src', ''), {}).get(x['id'])
        if t:
            x['read'] = t
        if star_of(stars.get(x.get('src', ''), {}), x):
            x['star'] = True


# ── 다시 보기 별표 (1.0.29) — csh 가 다시 꼭 볼 문의만. 「이어서」 문의는 앞 문의의 별을 물려받는다 ──
STARS = 'stars.json'


def star_marks(folder):
    """<폴더>/stars.json → {문의 id: True | False}. False 는 물려받은 별을 끈 것. 없거나 깨졌으면 빈 것"""
    try:
        with open(os.path.join(folder, STARS), encoding='utf-8') as f:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_SH)
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {str(k): bool(v) for k, v in d.items()} if isinstance(d, dict) else {}


def set_star(folder, ask_id, on):
    path = os.path.join(folder, STARS)
    with locked(path, 'a+') as f:
        f.seek(0)
        try:
            d = json.loads(f.read() or '{}')
        except ValueError:
            d = {}
        if not isinstance(d, dict):
            d = {}
        d[str(ask_id)] = bool(on)
        f.seek(0)
        f.truncate()
        f.write(json.dumps(d, ensure_ascii=False, indent=0))


def star_of(stars, item, depth=0):
    """자기 값이 있으면 그것, 없으면 「이어서」 앞 문의의 값(다섯 단계까지)"""
    if item['id'] in stars:
        return stars[item['id']]
    parent = item.get('parent') or parent_of(item.get('request', ''))
    if parent and depth < 5:
        return star_of(stars, {'id': parent}, depth + 1)
    return False


CIDS = 'cids.json'
CID_RE = re.compile(r'[A-Za-z0-9_-]{8,64}')   # fullmatch — 끝 줄바꿈도 받지 않는다(Node 판과 같게)
CID_KEEP = 500


def valid_cid(cid):
    """막대가 보낸 문의 한 건의 이름표 (1.0.37) — 꼴이 틀리면 없는 것으로 본다"""
    return isinstance(cid, str) and bool(CID_RE.fullmatch(cid))


CID_LOCK = 'cids.lock'   # 기록 폴더 안의 잠금 폴더 — 세대 파일 g<n> · g<n>.free
CID_LOCK_LONG = 30.0     # 초 — 이만큼 넘게 잡힌 세대는 주인 pid 의 명령 줄을 물어 콕바가 아니면 pid 재사용으로 본다 · 내용을 못 읽는 세대도 이만큼 묵어야 넘겨받는다
REQ_BUDGET = 12.0        # 초 — 문의 요청 하나의 마감(시작 + 12초). 모든 대기(write_lock · cid 잠금 · 주인 명령 조회)가 여기까지만 — 막대 fetch 15초 안 (codex 4차 P2)


class LockBusy(TimeoutError):
    """요청 마감까지 cid 잠금을 못 잡았다 → 503 busy"""


class CidLockLost(RuntimeError):
    """저장하는 사이 내 세대를 남이 넘겨받았고 cid 표에도 없다 → 500"""
CID_LOCK_TMP_OLD = 600.0
_GEN = re.compile(r'^g(\d+)$')


def _pid_alive(pid):
    if not pid > 0:
        return False
    if os.name == 'nt':
        return True    # Windows 의 os.kill(pid, 0) 은 살아 있나 보기가 아니다 — 30초 뒤 명령 줄로 가른다
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True    # 권한 없음 = 살아 있는 남
    return True


def _command_of(pid, timeout=10):
    """그 pid 의 명령 줄 — 모르면 None (Node 판 commandOf 와 같다)"""
    import subprocess
    cmd = (['powershell', '-NoProfile', '-Command', f'(Get-CimInstance Win32_Process -Filter "ProcessId={pid}").CommandLine']
           if os.name == 'nt' else ['ps', '-o', 'command=', '-p', str(pid)])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    t = (r.stdout or '').strip()
    return t if r.returncode == 0 and t else None


def _gens(d):
    return sorted(int(m.group(1)) for m in (_GEN.match(n) for n in os.listdir(d)) if m)


def _gen_open(d, n, deadline=None):
    """g<n> 을 넘겨받아도 되나 — 풀렸거나(.free) · 주인이 죽었거나 · pid 가 콕바 아닌 프로그램에 재사용됐을 때만.
    주인 pid 가 살아 있는 콕바면 아무리 묵어도 넘겨받지 않는다(멈췄다 깨어난 주인과 겹치지 않게, codex 4차 P1).
    deadline(monotonic) 이 있으면 명령 줄 조회도 그 안에서만"""
    f = os.path.join(d, f'g{n}')
    if os.path.exists(f + '.free'):
        return True
    try:
        with open(f, encoding='utf-8') as fh:
            pid = int((fh.read(200).split() or ['0'])[0])
        age = time.time() - os.stat(f).st_mtime
    except FileNotFoundError:
        return False   # 방금 치운 옛 세대 — 다시 본다
    except ValueError:
        pid = 0
        try:
            age = time.time() - os.stat(f).st_mtime
        except FileNotFoundError:
            return False
    if not pid > 0:
        return age > CID_LOCK_LONG   # 내용을 못 읽으면(쓰는 도중 · 깨짐) 바로 넘겨받지 않는다 (사내 LLM 3차 P2)
    if not _pid_alive(pid):
        return True
    if age > CID_LOCK_LONG:
        left = None if deadline is None else deadline - time.monotonic()
        if left is not None and left < 0.5:
            return False
        cmd = _command_of(pid, 10 if left is None else min(10, left))
        if cmd is not None and 'kokbar' not in cmd.lower():
            return True
    return False


def _gen_acquire(d, wait=None, deadline=None):
    """세대 잠금 (Node 판 lockAcquire 와 같은 규칙 · 같은 파일 — 두 판이 서로를 막는다). 남의 파일을 지우거나 빼앗지 않는다:
    맨 위 세대가 넘겨받을 수 있으면 다음 번호 g<n+1> 을 link 로 만든다(이미 있으면 진 것 — 한 번호는 한 사람만).
    만든 뒤 다시 보아 내 번호가 맨 위일 때만 잡은 것. 지우는 것은 맨 위보다 둘 이상 낮은 옛 세대(아무도 쥐지 않음)와 내 것뿐.
    잡은 세대 번호를 돌려준다. 풀 때는 g<n>.free 를 만든다"""
    os.makedirs(d, exist_ok=True)
    me = f'{os.getpid()} {uuid.uuid4().hex}'
    tmp = os.path.join(d, 'tmp-' + me.split()[1])
    if deadline is not None:
        limit, wait = deadline, max(0.0, deadline - time.monotonic())
    else:
        if wait is None:
            try:
                wait = max(1.0, float(os.environ.get('KOKBAR_LOCK_TIMEOUT') or 120))
            except ValueError:
                wait = 120.0
        limit = time.monotonic() + wait

    def try_link(target):
        while True:
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(me)
            try:
                os.link(tmp, target)
                return True
            except FileExistsError:
                return False
            except FileNotFoundError:
                continue
            finally:
                try:
                    os.unlink(tmp)
                except FileNotFoundError:
                    pass
    k = 0
    while True:
        gens = _gens(d)
        top = gens[-1] if gens else 0
        if (deadline is not None or k > 0) and time.monotonic() > limit:   # 마감이 이미 지났으면 비어 있어도 잡지 않는다 (codex 5차 P2)
            raise (LockBusy if deadline is not None else TimeoutError)(f'잠금을 {wait:g}초 동안 못 잡았다 — {os.path.join(d, f"g{top}")} 의 주인이 아직 살아 있다. '
                               f'그 프로세스가 콕바가 아니면 이 파일 옆에 g{top}.free 를 만들면 풀린다')
        k += 1
        if top == 0 or _gen_open(d, top, deadline):
            if deadline is not None and time.monotonic() > limit:
                continue   # 주인 확인에 시간이 걸려 마감이 지났다 — 맨 위에서 LockBusy
            mine = top + 1
            if try_link(os.path.join(d, f'g{mine}')):
                now = _gens(d)
                if now[-1] == mine:
                    for g in now:
                        if g < mine - 1:
                            for x in (f'g{g}', f'g{g}.free'):
                                try:
                                    os.unlink(os.path.join(d, x))
                                except FileNotFoundError:
                                    pass
                    for x in os.listdir(d):   # 죽은 사람이 남긴 임시 파일 — 산 사람은 몇 ms 만 둔다
                        if x.startswith('tmp-'):
                            try:
                                if time.time() - os.stat(os.path.join(d, x)).st_mtime > CID_LOCK_TMP_OLD:
                                    os.unlink(os.path.join(d, x))
                            except FileNotFoundError:
                                pass
                    return mine
                try:   # 이미 치운 옛 번호를 다시 만든 것(오래된 시야) — 내 것만 거두고 다시
                    os.unlink(os.path.join(d, f'g{mine}'))
                except FileNotFoundError:
                    pass
            continue
        time.sleep(min(25, 2 + k) / 1000)


class _Gen:
    def __init__(self, d, n):
        self.d, self.n = d, n

    def mine(self):
        """내 세대가 아직 맨 위이고 풀리지 않았나"""
        gens = _gens(self.d)
        return bool(gens) and gens[-1] == self.n and not os.path.exists(os.path.join(self.d, f'g{self.n}.free'))


@contextlib.contextmanager
def cid_lock(folder, deadline=None):
    """기록 폴더의 cids.lock/ — cid 조회 → 문의 저장 → cid 기록을 한 덩어리로 (1.0.37, codex 검토 1~4차).
    세대 잠금이라 「비교한 뒤 지우기」 가 없다 — 죽은 잠금도 지우지 않고 다음 번호로 넘겨받는다. 잡은 세대(_Gen)를 내준다"""
    d = os.path.join(folder, CID_LOCK)
    n = _gen_acquire(d, deadline=deadline)
    try:
        yield _Gen(d, n)
    finally:
        with open(os.path.join(d, f'g{n}.free'), 'w', encoding='utf-8'):
            pass


def _lost(folder, cid, ask_id, where):
    sys.stderr.write(f'cid 잠금 세대를 {where} 남에게 넘겼다 — {cid} ({ask_id}) 를 쓰지 않고 cid 표를 다시 본다\n')
    prev = cid_ask(folder, cid)
    if prev:
        return {'id': prev, 'dup': True}
    raise CidLockLost(f'{cid}: 저장하는 사이 cids.lock 을 잃었고 cid 표에도 없다')


def _drop_shots(ask):
    """잠금을 잃거나 마감에 걸려 쓰지 않은 문의의 사진 — 이번에 쓴 파일만 지운다 (claude P3)"""
    for path in [*((ask or {}).get('images') or ()), *([ask['server_log']] if (ask or {}).get('server_log') else [])]:   # 서버 로그 꼬리 txt (1.0.41) 도
        try:
            os.unlink(path)
        except OSError:
            pass


def save_once(folder, cid, prepare, commit, deadline=None, after=None):
    """같은 cid 는 한 번만 저장 (1.0.37). prepare() → 문의 dict(사진만 쓰고 asks.md 에는 안 씀), commit(ask) → asks.md 에 씀,
    after(ask) → 별표 · 초안 지우기 같은 덧일(실패해도 stderr 만 — 문의는 이미 저장됐다).
    cid 가 있으면 cids.lock 안에서: 표에 있으면 dup · asks.md 에 쓰기 직전과 cid 기록 직전에 내 세대가 맨 위인지 다시 보고,
    아니면 쓰지 않고 표를 다시 읽어 dup 또는 CidLockLost (codex 4차 P1). 모든 잠금은 deadline 까지만 — 넘으면 LockBusy (5차 P2).
    asks.md 에 쓰기 전에 그만두면(잃음 · 마감 · 오류) 이번에 쓴 사진을 지운다. cid 기록 실패는 stderr 만"""
    ask, done = None, False
    with request_deadline(deadline):
        try:
            if not cid:
                ask = prepare()
                commit(ask)
                done = True
            else:
                with cid_lock(folder, deadline) as g:
                    prev = cid_ask(folder, cid)
                    if prev:
                        return {'id': prev, 'dup': True}
                    ask = prepare()
                    if not g.mine():
                        return _lost(folder, cid, ask['id'], 'asks.md 에 쓰기 전에')
                    commit(ask)
                    done = True
                    if not g.mine():
                        return _lost(folder, cid, ask['id'], 'cid 기록 전에')
                    try:
                        remember_cid(folder, cid, ask['id'])
                    except OSError as e:
                        sys.stderr.write(f'cid 이력을 쓰지 못했다(같은 cid 를 다시 보내면 또 저장된다) {cid} → {ask["id"]}: {e!r}\n')
        finally:
            if not done:
                _drop_shots(ask)
        if after:
            try:
                after(ask)
            except (OSError, LockBusy) as e:
                sys.stderr.write(f'문의 {ask["id"]} 는 저장했지만 덧일(별표 · 초안 지우기)을 못 했다: {e!r}\n')
    return ask


def _cid_rows(folder):
    """cids.json → [[cid, id], …]. 깨져 있으면 덮어쓰지 않게 cids.json.bad-<시각> 으로 옮겨 두고 stderr 에 한 줄"""
    path = os.path.join(folder, CIDS)
    try:
        with open(path, encoding='utf-8') as f:
            raw = f.read()
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as e:
        sys.stderr.write(f'cid 이력 {path} 을 읽지 못했다 — 이번 문의는 중복을 못 막는다: {e!r}\n')
        return []
    if not raw.strip():
        return []
    try:
        rows = json.loads(raw)
        if not isinstance(rows, list):
            raise ValueError('list 가 아님')
    except ValueError:
        bad = f'{path}.bad-{time.strftime("%Y%m%d-%H%M%S")}'
        n = 1
        while os.path.exists(bad):
            n += 1
            bad = f'{path}.bad-{time.strftime("%Y%m%d-%H%M%S")}-{n}'
        os.rename(path, bad)
        sys.stderr.write(f'cid 이력 {path} 이 깨져 {os.path.basename(bad)} 로 옮겨 두고 새로 시작한다\n')
        return []
    return [r for r in rows if isinstance(r, list) and len(r) == 2 and all(isinstance(x, str) for x in r)]


def cid_ask(folder, cid):
    """<폴더>/cids.json 에서 cid 로 이미 저장한 문의 id. 없으면 None (cid_lock 안에서 부른다)"""
    return next((a for c, a in reversed(_cid_rows(folder)) if c == cid), None)


def remember_cid(folder, cid, ask_id):
    """cid → 문의 id 를 남긴다. 최근 CID_KEEP 개만. 임시 파일에 쓰고 rename — 반쯤 쓴 파일이 남지 않게 (cid_lock 안에서 부른다)"""
    path = os.path.join(folder, CIDS)
    rows = [r for r in _cid_rows(folder) if r[0] != cid]
    rows.append([cid, str(ask_id)])
    tmp = f'{path}.tmp-{uuid.uuid4().hex[:12]}'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(rows[-CID_KEEP:], ensure_ascii=False))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ── 쓰기 ─────────────────────────────────────────────
_REQ = threading.local()


@contextlib.contextmanager
def request_deadline(deadline):
    """이 스레드의 요청 마감(monotonic) — 그 안의 파일 잠금(locked)은 마감까지만 기다리고 LockBusy (codex 5차 P2)"""
    before = getattr(_REQ, 'deadline', None)
    _REQ.deadline = deadline
    try:
        yield
    finally:
        _REQ.deadline = before


@contextlib.contextmanager
def locked(path, mode):
    """파일을 열고 배타 잠금(flock). 따로 잠금 파일을 만들지 않는다 — 기록 폴더에 새 파일이 생기지 않게.
    요청 마감(request_deadline) 안이면 LOCK_NB 를 되풀이해 마감까지만 기다린다 — 마감이 이미 지났으면 잡기 전에 LockBusy"""
    deadline = getattr(_REQ, 'deadline', None)
    if deadline is not None and time.monotonic() >= deadline:
        raise LockBusy(f'{path}: 요청 마감이 지났다')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    f = open(path, mode, encoding='utf-8')
    try:
        if fcntl and deadline is None:
            fcntl.flock(f, fcntl.LOCK_EX)
        elif fcntl:
            while True:
                if time.monotonic() >= deadline:   # 매 시도 직전 — 자다 깨어 마감이 지났으면 비어 있어도 잡지 않는다 (codex 6차 P2)
                    raise LockBusy(f'{path} 파일 잠금을 요청 마감 안에 못 잡았다 — 다른 프로세스가 쥐고 있다')
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(0.01)
        yield f
    finally:
        f.close()


def new_ask_id():
    return uuid.uuid4().hex[:12]


def save_shots(folder, decoded, now, ask_id=''):
    """[(확장자, 바이트)] → folder/asks/<날짜시각>-<문의 id>-<번호>.<확장자> 경로 목록.
    같은 초에 문의가 둘 와도 덮어쓰지 않게 문의 id 를 넣고 배타 생성(O_EXCL)한다 — 그래도 겹치면 -2, -3 … 을 붙인다.
    (옛 수신기는 <날짜시각>-<번호> 라 같은 초 두 문의가 서로 덮어썼다. 읽는 쪽은 asks.md 의 경로를 그대로 쓴다)"""
    shots = []
    shot_dir = os.path.join(folder, 'asks')
    stamp = now.strftime('%Y%m%d-%H%M%S') + (f'-{ask_id}' if ask_id else '')
    for i, (ext, raw) in enumerate(decoded):
        os.makedirs(shot_dir, exist_ok=True)
        n = 1
        while True:
            name = f'{stamp}-{i + 1}.{ext}' if n == 1 else f'{stamp}-{i + 1}-{n}.{ext}'
            path = os.path.join(shot_dir, name)
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                break
            except FileExistsError:
                n += 1
        with os.fdopen(fd, 'wb') as f:
            f.write(raw)
        shots.append(path)
    return shots


RESERVED_HEADS = ('화면 사진:', '결과:', '처리:', '서버 로그:', '서버 로그 없음:')   # 서버 로그 (1.0.41) — 글이 붙인 로그 줄을 흉내 내지 못하게


def defang(text):
    """브라우저가 보낸 글에서 수신기만 쓰는 머리 줄(화면 사진: · 결과: · 처리:)을 한 칸 밀어 둔다 — 글이 사진 목록 · 결과로 읽히지 않게 (1.0.18)"""
    return '\n'.join(' ' + l if l.startswith(RESERVED_HEADS) else l for l in clean_text(text).split('\n'))


def append_ask(folder, ask_id, text, now):
    """asks.md 끝에 `- [ ]` 한 항목 (옛 수신기와 같은 바이트)"""
    with locked(os.path.join(folder, 'asks.md'), 'a') as f:
        f.write(f'\n- [ ] {now.strftime("%Y-%m-%d %H:%M")} · {ask_id}\n'
                + '\n'.join('    ' + line for line in text.splitlines()) + '\n')


# 줄 바꿈으로 읽히는 문자 전부 — str.splitlines() 가 자르는 것과 같다 (1.0.18: CR · U+2028 로 asks.md 에 가짜 항목을 만들 수 있었다)
LINE_BREAKS = re.compile(r'\r\n|[\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029]')


def clean_text(text):
    """기록에 쓰는 여러 줄 글 — 모든 줄 바꿈 문자를 \\n 하나로 (notes.jsonl · 막대 표시용)"""
    return LINE_BREAKS.sub('\n', str(text or ''))


def one_line(text):
    """asks.md 한 줄에 들어갈 글 — 줄 바꿈 문자 전부를 공백으로 (결과: 줄)"""
    return re.sub(r'(?:\r\n|[\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029])+', ' ', str(text or ''))


def note_row(text, kind='진행', ask='', card='', by='', need=False):
    row = {'id': uuid.uuid4().hex[:16], 'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'kind': one_line(kind), 'ask': one_line(ask), 'card': one_line(card), 'text': clean_text(text)}
    if by:
        row['by'] = by
    if need:
        row['need'] = True   # 처리하는 쪽이 내 결정을 기다린다 (2026-10-28) — 막대의 「확인 필요」
    return row


# 세션 답 사진 (1.0.39) — say --img · MCP kokbar_reply images. 기록 폴더 asks/ 에 두고(/shot/ 이 같은 Referer 검사로 내준다) note 에 이름만
ANSWER_IMG_MAX = 5 * 1024 * 1024
ANSWER_IMG_N = 4
ANSWER_IMG_TAG = re.compile(r'^(전|후)=(.+)$', re.S)


def answer_images(specs, asks_dir, note_id):
    """[전=|후=]파일 목록 → asks/ 에 복사하고 [{'name', 'tag'?}] 를 돌려준다. 하나라도 잘못이면 아무것도 쓰지 않고 ValueError"""
    specs = [str(x) for x in (specs or [])]
    if len(specs) > ANSWER_IMG_N:
        raise ValueError(f'사진은 {ANSWER_IMG_N}장까지')
    got = []
    for spec in specs:
        m = ANSWER_IMG_TAG.match(spec)
        tag, path = (m.group(1), m.group(2)) if m else ('', spec)
        path = os.path.expanduser(path)
        try:
            with open(path, 'rb') as f:
                data = f.read(ANSWER_IMG_MAX + 1)
        except OSError:
            raise ValueError(f'사진을 못 읽었다: {path}')
        if len(data) > ANSWER_IMG_MAX:
            raise ValueError(f'사진이 너무 크다(5MB 넘음): {path}')
        ext = 'png' if data[:8] == b'\x89PNG\r\n\x1a\n' else 'jpg' if data[:3] == b'\xff\xd8\xff' else ''
        if not ext:
            raise ValueError(f'사진은 PNG · JPEG 만: {path}')
        got.append((tag, ext, data))
    out = []
    if got:
        folder = os.path.join(asks_dir, 'asks')
        os.makedirs(folder, exist_ok=True)
        stamp = time.strftime('%Y%m%d-%H%M%S')
        for i, (tag, ext, data) in enumerate(got, 1):
            name = f'say-{stamp}-{note_id[:12]}-{i}.{ext}'
            with open(os.path.join(folder, name), 'wb') as f:
                f.write(data)
            out.append({'name': name, 'tag': tag} if tag else {'name': name})
    return out


# 「진행」 인데 되묻는 말로 끝나는 답 — say 가 --need 를 권한다. 막대 util.js ASKING_RE 와 같은 규칙
ASKING_RE = re.compile(r'([?？]|까요|할까|될까|을까|어떨까|괜찮을까|좋을까|정해\s?주세요|골라\s?주세요|알려\s?주세요|확인해\s?주세요)\s*[.。!]?\s*$')


def asks_back(text):
    lines = [l for l in (text or '').splitlines() if l.strip()]
    return bool(lines) and bool(ASKING_RE.search(lines[-1].strip()))


def append_note(notes_path, row):
    with locked(notes_path, 'a') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')


def set_result(asks_md, ask_id, text, done):
    """asks.md 의 그 문의 끝에 「결과: <text>」 한 줄(있던 결과 줄은 바꾼다). done 이면 `[ ]` → `[x]`.
    찾았으면 True. 옛 어드민 say.py 와 같은 바이트(항목 뒤 빈 줄 하나)로 쓴다."""
    if not os.path.isfile(asks_md):
        return False
    with locked(asks_md, 'r+') as f:
        blocks = re.split(r'(?m)^(?=- \[[ x]\] )', f.read())
        hit = False
        for i, b in enumerate(blocks):
            if re.match(r'- \[[ x]\] \S+ \S+ · ' + re.escape(ask_id) + r'\b', b):
                hit = True
                b = re.sub(r'(?m)^\s+결과:.*\n?', '', b)
                b = b.rstrip('\n') + '\n    결과: ' + one_line(text) + '\n\n'
                if done:
                    b = b.replace('- [ ] ', '- [x] ', 1)
                blocks[i] = b
        if hit:
            f.seek(0)
            f.write(''.join(blocks))
            f.truncate()
    return hit
