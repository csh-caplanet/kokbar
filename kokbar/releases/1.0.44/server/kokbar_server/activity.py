"""활동 기록 (1.0.43) — 로컬 시험 중 어느 요소를 많이 누르는지 · 활동량. 막대가 모아 보내고(POST /activity) 수신기가 하루 파일에 남긴다.

    POST /activity        {project?, events:[…최대 1000], dropped?} (text/plain, 256KB) — 허용 origin. 끄면 404 off
    GET  /activity        사람이 보는 화면 — 많이 누른 요소 · 10분 활동량 · 낱건 (이 컴퓨터에서만)
    GET  /activity/data   그 화면의 자료 ?day=YYYY-MM-DD&path=<페이지>&page=N&n=<첫 쪽 total — 「더 보기」 기준점>

기록: <dir>/activity/YYYY-MM-DD.jsonl 한 줄 한 사건 {rt(받은 시각), t, k, page, el?, x?, y?, n?, o(보낸 화면)}.
하루 파일은 20MB 를 넘기지 않는다 — 들어가는 앞부분만 쓰고, 못 쓴 것은 <dir>/activity/dropped.json {날짜: {full: 못 쓴 사건 수, bar: 못 쓴 막대 넘침 수}} 에 센다.
묶음 id(bid)가 있으면 최근 2000개를 기억해 같은 묶음을 두 번 붙이지 않는다(저장 뒤 응답만 끊겨 막대가 다시 보낸 것).
받는 칸은 허용 목록뿐 — 입력값 · 글자 · 쿼리 값은 막대가 안 보내고, 와도 여기서 버린다. Node 판(kokbar.mjs)과 같은 바이트.
"""
import datetime
import json
import math
import os
import re

from . import __version__

MAX_BODY = 256 * 1024
MAX_EVENTS = 1000
DAY_MAX = 20 * 1024 * 1024
PAGE_SIZE = 100
TOP_N = 50
PATHS_N = 100
BIDS_N = 2000
BID_RE = re.compile(r'[A-Za-z0-9_-]{8,64}')
KINDS = ('click', 'route', 'key', 'scroll', 'visible', 'hidden')
COUNTED = ('key', 'scroll')          # n(횟수)을 싣는 사건
DAY_RE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')
FILE_RE = re.compile(r'([0-9]{4}-[0-9]{2}-[0-9]{2})\.jsonl')
CTRL = re.compile('[\x00-\x1f\x7f\ud800-\udfff]')
EMAIL = re.compile(r'[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]+')
DIGITS = re.compile(r'[0-9]{5,}')
TAG_BAD = re.compile(r'[^A-Za-z0-9-]')


def folder(base):
    return os.path.join(base, 'activity')


def day_of(now):
    return now.strftime('%Y-%m-%d')


def clean(v, n):
    """글 칸 — 제어 글자 · 홀로 선 서로게이트를 빼고, 이메일 · 5자리 넘는 숫자는 *** (막대 가림 규칙의 뒷받침), n 글자까지"""
    if not isinstance(v, str):
        return ''
    v = DIGITS.sub('***', EMAIL.sub('***@***', CTRL.sub('', v)[:n + 200]))   # 가리기 전에 자른다 — 이메일 꼴이 「a…a@」 에서 제곱으로 느리다 (r48 R10)
    return v[:n]


def clean_page(v):
    """경로 — / 로 시작하는 것만. 해시는 버리고 쿼리는 키 이름만"""
    if not isinstance(v, str) or not v.startswith('/'):
        return ''
    v = v.partition('#')[0]
    path, q, query = v.partition('?')
    if q:
        keys = []
        for x in query.split('&'):
            x = x.partition('=')[0]
            if x and x not in keys:   # 겹친 키는 한 번 (막대 actPage 와 같다, r48 R12)
                keys.append(x)
        v = path + ('?' + '&'.join(keys) if keys else '')
    return clean(v, 300)


def num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def ratio(v):
    """0~1 비율 — 소수 셋째 자리까지. 밖이면 None"""
    v = num(v)
    if v is None or v < 0 or v > 1:
        return None
    q = math.floor(v * 1000 + 0.5)
    return q // 1000 if q % 1000 == 0 else q / 1000


def count(v, lo, hi):
    v = num(v)
    return int(v) if v is not None and lo <= v <= hi else None


def event(e, rt, origin):
    """막대가 보낸 사건 하나 → 남길 줄(dict). 모양이 틀리면 None"""
    if not isinstance(e, dict) or e.get('k') not in KINDS:
        return None
    t = count(e.get('t'), 0, 10 ** 13)
    if t is None:
        return None
    k = e['k']
    row = {'rt': rt, 't': t, 'k': k, 'page': clean_page(e.get('page'))}
    if k == 'click':
        el = e.get('el') if isinstance(e.get('el'), dict) else {}
        row['el'] = {'tag': TAG_BAD.sub('', clean(el.get('tag'), 40)).lower()[:20], 'id': clean(el.get('id'), 60), 'role': clean(el.get('role'), 30),
                     'name': clean(el.get('name'), 40), 'sel': clean(el.get('sel'), 200)}
        x, y = ratio(e.get('x')), ratio(e.get('y'))
        if x is not None and y is not None:
            row['x'], row['y'] = x, y
    if k in COUNTED:
        row['n'] = count(e.get('n'), 1, 100000) or 1
    row['o'] = origin
    return row


class BodyError(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def rows_of(body, project, now, origin):
    """본문 → (남길 줄 목록, 사건 수, 버린 사건 수). BodyError(409 project · 400 shape · 413 too-many)"""
    if not isinstance(body, dict):
        raise BodyError(400, 'shape')
    p = body.get('project')
    if project and isinstance(p, str) and p and p != project:
        raise BodyError(409, 'project')
    events = body.get('events')
    if not isinstance(events, list):
        raise BodyError(400, 'shape')
    if len(events) > MAX_EVENTS:
        raise BodyError(413, 'too-many')
    rt = now.strftime('%Y-%m-%d %H:%M:%S')
    rows, bad = [], 0
    for e in events:
        r = event(e, rt, origin)
        if r is None:
            bad += 1
        else:
            rows.append(r)
    good = len(rows)
    dropped = count(body.get('dropped'), 1, 10 ** 9)
    if dropped:   # 막대가 끊긴 동안 500 건을 넘겨 버린 수
        rows.append({'rt': rt, 'k': 'dropped', 'n': dropped, 'o': origin})
    return rows, good, bad


def bid_of(body):
    """묶음 id — 막대가 묶음마다 붙인다. 꼴이 아니면 None(거르지 않고 저장)"""
    b = body.get('bid') if isinstance(body, dict) else None
    return b if isinstance(b, str) and BID_RE.fullmatch(b) else None


class Recent:
    """최근 받은 묶음 id BIDS_N 개 — 넘치면 오래된 것부터 잊는다"""

    def __init__(self, n=BIDS_N):
        self.n, self.order, self.seen = n, [], set()

    def __contains__(self, b):
        return b in self.seen

    def add(self, b):
        if b in self.seen:
            return
        self.order.append(b)
        self.seen.add(b)
        if len(self.order) > self.n:
            self.seen.discard(self.order.pop(0))


def count_lost(base, day, full, bar):
    """dropped.json {날짜: {full, bar}} 에 더한다 — 하루 20MB 를 넘어 못 쓴 사건 수 · 막대 넘침 수"""
    d = folder(base)
    dp = os.path.join(d, 'dropped.json')
    try:
        with open(dp, encoding='utf-8') as f:
            got = json.load(f)
        got = got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        got = {}
    cur = got.get(day) if isinstance(got.get(day), dict) else {}
    got[day] = {'full': (_int(cur.get('full')) or 0) + full, 'bar': (_int(cur.get('bar')) or 0) + bar}
    tmp = dp + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(got, ensure_ascii=False))
    os.replace(tmp, dp)


def save(base, rows, good, now):
    """하루 파일에 붙인다 → 못 쓴 사건 수. 20MB 를 넘기지 않게 들어가는 앞부분만 쓰고(r48 R7), 못 쓴 사건 · 막대 넘침 수는 dropped.json 에(R9).
    부르는 쪽이 잠금을 잡는다"""
    if not rows:
        return 0
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    day = day_of(now)
    path = os.path.join(d, day + '.jsonl')
    try:
        size = os.path.getsize(path)
    except OSError:
        size = 0
    out, lost, lost_bar = [], 0, 0
    for r in rows:
        line = json.dumps(r, ensure_ascii=False) + '\n'
        b = len(line.encode('utf-8'))
        if not (lost or lost_bar) and size + b <= DAY_MAX:
            out.append(line)
            size += b
        elif r.get('k') == 'dropped':
            lost_bar += r['n']
        else:
            lost += 1
    if out:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(''.join(out))
    if lost or lost_bar:
        count_lost(base, day, lost, lost_bar)
    return lost


def days(base):
    try:
        names = os.listdir(folder(base))
    except OSError:
        return []
    return sorted((m.group(1) for m in (FILE_RE.fullmatch(n) for n in names) if m), reverse=True)[:60]


def read_rows(base, day):
    path = os.path.join(folder(base), day + '.jsonl')
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return []
    out = []
    for line in data.split(b'\n'):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def hhmm(r, day):
    """10분 칸에 쓸 (시, 분) — 막대 시각 t 가 그날이면 그것, 아니면 받은 시각 rt"""
    t = _int(r.get('t'))
    if t is not None and 0 <= t <= 10 ** 13:
        d = datetime.datetime.fromtimestamp(t // 1000)
        if d.strftime('%Y-%m-%d') == day:
            return d.hour, d.minute
    rt = r.get('rt') if isinstance(r.get('rt'), str) else ''
    try:
        return int(rt[11:13]), int(rt[14:16])
    except ValueError:
        return None


def data(rx, day='', path='', page=1, n=None):
    base = rx.dir
    have = days(base)
    today = day_of(datetime.datetime.now())
    if not DAY_RE.fullmatch(day or ''):
        day = today if (today in have or not have) else have[0]
    rows = read_rows(base, day)
    totals = {'events': 0, 'click': 0, 'key': 0, 'scroll': 0, 'route': 0, 'visible': 0, 'hidden': 0}
    buckets = [{'at': f'{i // 6:02d}:{i % 6 * 10:02d}', 'click': 0, 'key': 0, 'scroll': 0, 'route': 0, 'minutes': 0} for i in range(144)]
    minutes = [set() for _ in range(144)]
    paths, top, items, bar_dropped = {}, {}, [], 0
    for r in rows:
        k = r.get('k')
        if k == 'dropped':   # 막대 넘침 — 페이지로 걸러도 그날 전체 (r48 R11). 낱건에는 거르지 않을 때만
            bar_dropped += _int(r.get('n')) or 0
            if not path:
                items.append(r)
            continue
        pg = r.get('page') if isinstance(r.get('page'), str) else ''
        if path and pg != path:
            continue
        items.append(r)
        if k not in KINDS:
            continue
        amount = (_int(r.get('n')) or 1) if k in COUNTED else 1
        totals['events'] += 1
        totals[k] += amount
        paths[pg] = paths.get(pg, 0) + 1
        hm = hhmm(r, day)
        if hm and 0 <= hm[0] < 24 and 0 <= hm[1] < 60:
            b = hm[0] * 6 + hm[1] // 10
            if k in buckets[b]:
                buckets[b][k] += amount
            minutes[b].add(hm[0] * 60 + hm[1])
        if k == 'click':
            el = r.get('el') if isinstance(r.get('el'), dict) else {}
            s = lambda name: el.get(name) if isinstance(el.get(name), str) else ''
            key = (pg, s('sel'), s('name'), s('tag'))
            rt = r.get('rt') if isinstance(r.get('rt'), str) else ''
            x = top.get(key)
            if x is None:
                top[key] = {'name': s('name'), 'sel': s('sel'), 'tag': s('tag'), 'role': s('role'), 'id': s('id'), 'page': pg, 'n': 1, 'last': rt}
            else:
                x['n'] += 1
                if rt > x['last']:
                    x['last'] = rt
    for b, m in zip(buckets, minutes):
        b['minutes'] = len(m)
    tops = sorted(top.values(), key=lambda e: e['sel'])
    tops.sort(key=lambda e: e['last'], reverse=True)
    tops.sort(key=lambda e: e['n'], reverse=True)
    plist = sorted(({'page': p, 'n': n} for p, n in paths.items()), key=lambda e: e['page'])
    plist.sort(key=lambda e: e['n'], reverse=True)
    if n is not None and n >= 1:   # 「더 보기」 — 첫 쪽 때의 앞 n 줄만(그 뒤 온 사건이 쪽을 밀지 않게, r48 R8)
        del items[n:]
    total = len(items)
    page_count = max(1, -(-total // PAGE_SIZE))
    page = min(max(1, page), page_count)
    items.reverse()
    full = 0
    try:
        with open(os.path.join(folder(base), 'dropped.json'), encoding='utf-8') as f:
            got = json.load(f)
        got = got.get(day) if isinstance(got, dict) else None
        if isinstance(got, dict):
            full = _int(got.get('full')) or 0
            bar_dropped += _int(got.get('bar')) or 0
    except (OSError, ValueError):
        full = 0
    return {'ok': True, 'project': rx.project, 'server': __version__, 'activity': bool(rx.activity), 'day': day, 'days': have, 'path': path,
            'paths': plist[:PATHS_N], 'totals': totals, 'dropped': {'full': full, 'bar': bar_dropped}, 'top': tops[:TOP_N], 'buckets': buckets,
            'total': total, 'page': page, 'page_count': page_count, 'size': PAGE_SIZE,
            'items': items[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]}


def page(rx):
    import html
    title = f'콕바 활동 기록 — {rx.project}' if rx.project else '콕바 활동 기록'
    return PAGE.replace('__TITLE__', html.escape(title)).replace('__VERSION__', __version__)


PAGE = r'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="icon" href="data:,">
<style>
:root { --bg:#14161b; --surface:#1b1e25; --ink:#e6e3dc; --mute:#8b8f9a; --accent:#c8a15a; --line:#2b2f3a; --c1:#c8a15a; --c2:#6fae7c; --c3:#6f8fbf; color-scheme: dark; }
@media (prefers-color-scheme: light) { :root { --bg:#f6f4ef; --surface:#ffffff; --ink:#1d1f24; --mute:#6b6f7a; --accent:#9a7432; --line:#e2ddd2; --c1:#9a7432; --c2:#3f7d4d; --c3:#3d5f94; color-scheme: light; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 300 15px/1.6 "IBM Plex Sans KR", -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif; }
header { position: sticky; top: 0; z-index: 1; display: flex; gap: 10px; align-items: center; flex-wrap: wrap; padding: 12px 20px; background: var(--surface); border-bottom: 1px solid var(--line); }
h1 { margin: 0; font: 600 18px/1.3 "Hahmlet", "AppleMyungjo", serif; min-width: 0; overflow-wrap: anywhere; }
h2 { margin: 0 0 8px; font: 600 15px/1.3 "Hahmlet", "AppleMyungjo", serif; }
.mute { color: var(--mute); font-size: 13px; }
.tools { margin-left: auto; display: flex; gap: 8px; flex-wrap: wrap; min-width: 0; }
select, button { background: transparent; color: var(--ink); border: 1px solid var(--line); border-radius: 8px; padding: 5px 10px; font: inherit; font-size: 14px; cursor: pointer; max-width: 100%; }
select:focus-visible, button:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
main { max-width: 1200px; margin: 0 auto; padding: 16px; display: grid; gap: 14px; }
section { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; min-width: 0; }
.off { border-color: var(--accent); color: var(--accent); }
table { width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 14px; }
th, td { text-align: left; padding: 5px 6px; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; vertical-align: top; }
th { color: var(--mute); font-weight: 400; font-size: 12px; }
td.n, th.n { width: 56px; text-align: right; }
th.last { width: 84px; }
.sel { display: block; color: var(--mute); font: 12px/1.4 ui-monospace, Menlo, monospace; }
.chart { display: flex; align-items: flex-end; gap: 1px; height: 140px; border-bottom: 1px solid var(--line); }
.col { flex: 1 1 0; min-width: 0; display: flex; flex-direction: column-reverse; height: 100%; }
.col i { display: block; width: 100%; }
.col .c1 { background: var(--c1); } .col .c2 { background: var(--c2); } .col .c3 { background: var(--c3); }
.axis { display: flex; justify-content: space-between; color: var(--mute); font-size: 11px; }
.legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 13px; color: var(--mute); margin-top: 6px; }
.legend b { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: -1px; }
details { border-bottom: 1px solid var(--line); }
details summary { cursor: pointer; padding: 5px 2px; font-size: 14px; overflow-wrap: anywhere; }
pre { margin: 0 0 8px; white-space: pre-wrap; overflow-wrap: anywhere; font: 12px/1.5 ui-monospace, Menlo, monospace; color: var(--mute); }
.more { margin-top: 8px; }
@media (max-width: 768px) { header { padding: 10px 12px; } main { padding: 10px; } .tools { margin-left: 0; } th.last, td.last { display: none; } }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <span class="mute" id="state"></span>
  <div class="tools">
    <label class="mute">날짜 <select id="day" aria-label="날짜"></select></label>
    <label class="mute">페이지 <select id="path" aria-label="페이지 거르기"><option value="">전부</option></select></label>
    <button type="button" id="reload">새로 읽기</button>
  </div>
</header>
<main>
  <section id="act-top" aria-labelledby="h-top"><h2 id="h-top">많이 누른 요소</h2><div id="top"></div></section>
  <section id="act-time" aria-labelledby="h-time"><h2 id="h-time">활동량 — 10분마다</h2><div id="time"></div></section>
  <section id="act-list" aria-labelledby="h-list"><h2 id="h-list">낱건 — 최신부터</h2><div id="list"></div><button type="button" class="more" id="more" hidden>더 보기</button></section>
</main>
<script>
(function () {
  'use strict';
  var st = { day: '', path: '', page: 1, n: 0, data: null };
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  var KIND = { click: '클릭', route: '이동', key: '키', scroll: '스크롤', visible: '탭 보임', hidden: '탭 숨김', dropped: '버림' };
  function q(page) { return '/activity/data?day=' + encodeURIComponent(st.day) + '&path=' + encodeURIComponent(st.path) + '&page=' + page + (page > 1 && st.n ? '&n=' + st.n : ''); }   // n — 첫 쪽 때의 total(그 뒤 온 사건이 쪽을 밀지 않게)
  function opts(sel, list, cur, first) {
    sel.innerHTML = (first ? '<option value="">' + esc(first) + '</option>' : '') + list.map(function (x) { var v = typeof x === 'string' ? x : x.page; return '<option value="' + esc(v) + '"' + (v === cur ? ' selected' : '') + '>' + esc(typeof x === 'string' ? x : (x.page || '(경로 없음)') + ' · ' + x.n) + '</option>'; }).join('');
  }
  function top(d) {
    if (!d.top.length) return '<p class="mute">누른 기록이 없다.</p>';
    return '<table><thead><tr><th>요소</th><th>페이지</th><th class="n">횟수</th><th class="last">마지막</th></tr></thead><tbody>' + d.top.map(function (x) {
      return '<tr><td>' + esc(x.name || '(이름 없음)') + ' <span class="mute">' + esc(x.tag) + (x.role ? ' · ' + esc(x.role) : '') + '</span><span class="sel">' + esc(x.sel) + '</span></td><td>' + esc(x.page) + '</td><td class="n">' + x.n + '</td><td class="last mute">' + esc(String(x.last).slice(11, 19)) + '</td></tr>';
    }).join('') + '</tbody></table>';
  }
  function time(d) {
    var max = 1, mins = 0;
    d.buckets.forEach(function (b) { max = Math.max(max, b.click + b.key + b.scroll); mins += b.minutes; });
    var cols = d.buckets.map(function (b) {
      var h = function (n) { return (n / max * 100).toFixed(2) + '%'; };
      return '<div class="col" title="' + esc(b.at + ' — 클릭 ' + b.click + ' · 키 ' + b.key + ' · 스크롤 ' + b.scroll + ' · 이동 ' + b.route + ' · 활동한 분 ' + b.minutes) + '"><i class="c1" style="height:' + h(b.click) + '"></i><i class="c2" style="height:' + h(b.key) + '"></i><i class="c3" style="height:' + h(b.scroll) + '"></i></div>';
    }).join('');
    var t = d.totals;
    return '<div class="chart" role="img" aria-label="10분 칸 144개 활동량 막대">' + cols + '</div><div class="axis"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>' +
      '<div class="legend"><span><b style="background:var(--c1)"></b>클릭 ' + t.click + '</span><span><b style="background:var(--c2)"></b>키 ' + t.key + '</span><span><b style="background:var(--c3)"></b>스크롤 ' + t.scroll + '</span><span>이동 ' + t.route + '</span><span>활동한 분 ' + mins + '</span></div>';
  }
  function row(x) {
    var what = x.k === 'click' && x.el ? (x.el.name || x.el.sel || x.el.tag) : x.k === 'dropped' ? x.n + '건 (막대가 끊긴 동안 넘침)' : (x.n ? x.n + '회' : '');
    return '<details><summary><span class="mute">' + esc(String(x.rt || '').slice(11, 19)) + '</span> ' + esc(KIND[x.k] || x.k) + ' · ' + esc(what) + ' <span class="mute">' + esc(x.page || '') + '</span></summary><pre>' + esc(JSON.stringify(x, null, 1)) + '</pre></details>';
  }
  function render(d, append) {
    st.data = d; st.day = d.day; st.page = d.page;
    if (!append) st.n = d.total;
    var dl = d.days.indexOf(d.day) < 0 ? [d.day].concat(d.days) : d.days;
    opts($('day'), dl, d.day);
    opts($('path'), d.paths, d.path, '전부');
    $('state').className = d.activity ? 'mute' : 'mute off';
    $('state').textContent = (d.activity ? '받는 중' : '꺼짐 (--activity off)') + ' · 사건 ' + d.totals.events + (d.dropped.full ? ' · 하루 20MB 넘어 버림 ' + d.dropped.full : '') + (d.dropped.bar ? ' · 막대 넘침 ' + d.dropped.bar : '') + ' · 서버 __VERSION__';
    $('top').innerHTML = top(d);
    $('time').innerHTML = time(d);
    var html = d.items.map(row).join('');
    if (append) $('list').insertAdjacentHTML('beforeend', html); else $('list').innerHTML = html || '<p class="mute">사건이 없다.</p>';
    $('more').hidden = d.page >= d.page_count;
  }
  function load(page, append) {
    return fetch(q(page || 1), { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { render(d, append); })
      .catch(function (e) { $('state').textContent = '읽지 못했다 — ' + e.message; });
  }
  $('day').addEventListener('change', function () { st.day = this.value; st.path = ''; load(1); });
  $('path').addEventListener('change', function () { st.path = this.value; load(1); });
  $('reload').addEventListener('click', function () { load(1); });
  $('more').addEventListener('click', function () { load(st.page + 1, true); });
  load(1);
})();
</script>
</body>
</html>
'''
