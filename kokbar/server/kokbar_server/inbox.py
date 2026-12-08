"""/inbox — AI 없이 사람이 받은 문의를 읽고 답 · 완료를 누르는 화면 (이 컴퓨터 전용).

자료는 /inbox/data(JSON), 쓰기는 POST /inbox/say → say.say(by='inbox'). --also 로 섞인 다른 수신기 항목은 읽기만.
바깥 요청 없음(글꼴 · 아이콘 CDN 없음). 색은 forge 키트 토큰 — 기본 다크, 시스템이 밝은 모드면 밝은 판.
"""
import html
import json
from pathlib import Path

from . import __version__, records


def data(rx, limit=200):
    h = records.read_history(rx.dir, limit, None, rx.also, label_of=getattr(rx, 'label_of', None))
    notes = records.read_notes(rx.dir, limit=10 ** 6, also=rx.also)   # 오래된 문의의 답도 — 최근 500 만 읽으면 빠진다
    by_ask = {}
    for n in notes:
        if n.get('ask'):   # 답은 (출처, 문의 id) 로 묶는다 — --also 의 같은 id 가 섞이지 않게
            by_ask.setdefault((n.get('src', ''), n['ask']), []).append(n)
    items = []
    for it in h['items']:
        items.append({'id': it['id'], 'at': it['at'], 'done': it['done'], 'kind': it['kind'], 'src': it.get('src', ''),
                      'readonly': bool(it.get('src')), 'screen': it['screen'],
                      'source': it.get('source') or it.get('origin', ''), 'origin': it.get('origin', ''), 'url': it['url'], 'request': it['request'],
                      'result': it['result'], 'pins': it['pin_summary'],
                      'images': [p.rsplit('/', 1)[-1] for p in it['images']],
                      'notes': [{'ts': n.get('ts', ''), 'kind': n.get('kind', ''), 'text': n.get('text', ''), 'by': n.get('by', '')}
                                for n in by_ask.get((it.get('src', ''), it['id']), [])]})
    return {'ok': True, 'project': rx.project, 'server': __version__, 'total': h['total'], 'open': h['open'], 'items': items}


def page(rx):
    title = f'콕바 받은 문의 — {rx.project}' if rx.project else '콕바 받은 문의'
    boot = json.dumps(data(rx), ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')   # <!--<script · </script> 로 칸이 깨지지 않게 (1.0.18)
    fmt = (Path(__file__).with_name('fmt.js')).read_text(encoding='utf-8')
    return PAGE.replace('__FMT__', fmt).replace('__TITLE__', html.escape(title)).replace('__BOOT__', boot).replace('__VERSION__', __version__)


PAGE = r'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="icon" href="data:,">
<style>
:root { --bg:#14161b; --surface:#1b1e25; --ink:#e6e3dc; --mute:#8b8f9a; --accent:#c8a15a; --line:#2b2f3a; --ok:#6fae7c; color-scheme: dark; }
@media (prefers-color-scheme: light) { :root { --bg:#f6f4ef; --surface:#ffffff; --ink:#1d1f24; --mute:#6b6f7a; --accent:#9a7432; --line:#e2ddd2; --ok:#3f7d4d; color-scheme: light; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 300 15px/1.6 "IBM Plex Sans KR", -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif; }
header { position: sticky; top: 0; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 14px 20px; background: var(--surface); border-bottom: 1px solid var(--line); }
h1 { margin: 0; font: 600 18px/1.3 "Hahmlet", "AppleMyungjo", serif; }
.count { color: var(--mute); }
.tools { margin-left: auto; display: flex; gap: 8px; }
main { max-width: 1100px; margin: 0 auto; padding: 16px; display: grid; gap: 10px; }
details { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; }
details[data-done="1"] { opacity: .7; }
summary { cursor: pointer; padding: 10px 14px; display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; list-style: none; }
summary::-webkit-details-marker { display: none; }
summary:focus-visible, button:focus-visible, textarea:focus-visible, select:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.chip { font-size: 12px; padding: 1px 8px; border: 1px solid var(--line); border-radius: 99px; color: var(--mute); white-space: nowrap; }
.chip.open { color: var(--accent); border-color: var(--accent); }
.chip.done { color: var(--ok); border-color: var(--ok); }
.first { flex: 1 1 320px; min-width: 0; overflow-wrap: anywhere; }
.body { padding: 0 14px 14px; display: grid; gap: 8px; }
.meta { color: var(--mute); font-size: 13px; overflow-wrap: anywhere; }
pre { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; }
.fx { display: grid; gap: 6px; overflow-wrap: anywhere; }
.fx p, .fx-l { margin: 0; }
.fx-h { margin: 6px 0 0; font-size: 13px; font-weight: 600; line-height: 1.4; color: var(--accent); }
.fx-l { padding-left: 18px; display: grid; gap: 3px; }
.fx-l li::marker { color: var(--mute); }
.fx-n { display: inline-block; min-width: 1.6em; color: var(--accent); font-weight: 600; }
.fx-k { font-weight: 600; margin-right: 4px; }
.fx-k::after { content: ' —'; color: var(--mute); font-weight: 300; }
.fx-k:last-child::after { content: ''; }
.fx-rec { display: inline-block; padding: 0 7px; border: 1px solid var(--accent); border-radius: 99px; color: var(--accent); font-size: 12px; line-height: 1.6; }
.fx code { font: 12.5px/1.5 ui-monospace, Menlo, monospace; padding: 0 4px; border: 1px solid var(--line); border-radius: 4px; }
.fx a { color: var(--accent); overflow-wrap: anywhere; }
.fx-more > summary { cursor: pointer; color: var(--accent); font-size: 13px; }
.pins > summary { cursor: pointer; }
.pins ol { margin: 6px 0 0; padding-left: 20px; display: grid; gap: 4px; }
.pins > summary, details[data-id] { scroll-margin-top: 84px; }
.notes { border-left: 2px solid var(--line); padding-left: 10px; display: grid; gap: 4px; font-size: 14px; }
.shots img { max-width: 240px; max-height: 160px; border: 1px solid var(--line); border-radius: 6px; margin-right: 6px; }
form { display: grid; gap: 6px; }
textarea { width: 100%; min-height: 64px; resize: vertical; background: var(--bg); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; padding: 8px; font: inherit; }
.row { display: flex; gap: 6px; flex-wrap: wrap; }
button, select { background: transparent; color: var(--ink); border: 1px solid var(--line); border-radius: 8px; padding: 6px 12px; font: inherit; cursor: pointer; }
button.primary { border-color: var(--accent); color: var(--accent); }
.ro { color: var(--mute); font-size: 13px; }
.msg { color: var(--mute); font-size: 13px; min-height: 1em; }
@media (max-width: 768px) { header { padding: 10px 12px; } main { padding: 10px; } .tools { margin-left: 0; } }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <span class="count" id="count"></span>
  <div class="tools">
    <label class="count"><input type="checkbox" id="onlyOpen" checked> 처리 전만</label>
    <button type="button" id="reload">새로 읽기</button>
  </div>
</header>
<p class="count" id="live" role="status" aria-live="polite" style="max-width:1100px;margin:6px auto 0;padding:0 16px"></p>
<main id="list"></main>
<script>
__FMT__
(function () {
  'use strict';
  var state = __BOOT__;
  var list = document.getElementById('list');
  var openIds = {};
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function first(t) { var l = String(t || '').split('\n').filter(function (x) { return x.trim(); })[0] || '(빈 요청)'; return l.length > 90 ? l.slice(0, 90) + '…' : l; }
  // 문의 열쇠 — --also 출처끼리 id 가 겹쳐도 섞이지 않게 「출처/id」 (이 수신기 것은 id 그대로)
  function keyOf(it) { return (it.src ? it.src + '/' : '') + it.id; }
  function render() {
    var only = document.getElementById('onlyOpen').checked;
    document.getElementById('count').textContent = '처리 전 ' + state.open + ' · 전체 ' + state.total + ' · 서버 __VERSION__';
    var html = state.items.filter(function (it) { return !only || !it.done; }).map(function (it) {
      var notes = it.notes.map(function (n) { return '<div><span class="chip">' + esc(n.kind) + (n.by ? ' · ' + esc(n.by) : '') + '</span> ' + esc(n.ts) + '</div>' + fmtText(n.text, { fold: 6 }); }).join('');
      var shots = it.images.map(function (n) { return '<a href="/shot/' + encodeURIComponent(n) + '" target="_blank" rel="noopener"><img alt="화면 사진 ' + esc(n) + '" src="/shot/' + encodeURIComponent(n) + '"></a>'; }).join('');
      var form = it.readonly
        ? '<p class="ro">' + esc(it.src) + ' 기록 — 여기서는 읽기만 한다</p>'
        : '<form data-ask="' + esc(it.id) + '"><label class="meta" for="t-' + esc(it.id) + '">답</label>' +
          '<textarea id="t-' + esc(it.id) + '" name="text" placeholder="무엇을 했나 · 무엇을 묻나"></textarea>' +
          '<div class="row"><button type="submit" name="kind" value="진행">답 남기기</button>' +
          '<button type="submit" name="kind" value="질문">되묻기</button>' +
          '<button type="submit" name="kind" value="완료" class="primary">완료</button></div><div class="msg" role="status"></div></form>';
      var key = keyOf(it);
      return '<details id="ask-' + esc(key) + '" data-id="' + esc(key) + '" data-done="' + (it.done ? 1 : 0) + '"' + (openIds[key] ? ' open' : '') + '>' +
        '<summary><span class="chip ' + (it.done ? 'done">완료' : 'open">처리 전') + '</span><span class="chip">' + esc(it.kind) + '</span>' +
        (it.src ? '<span class="chip">' + esc(it.src) + '</span>' : '') +
        (it.source ? '<span class="chip" title="출처 ' + esc(it.origin) + '">' + esc(it.source) + '</span>' : '') +
        '<span class="first">' + esc(first(it.request)) + '</span><span class="meta">' + esc(it.at) + ' · ' + esc(it.id) + '</span></summary>' +
        '<div class="body"><div class="meta">' + esc(it.screen) + (it.url ? ' · ' + esc(it.url) : '') + '</div>' +
        fmtText(it.request) +
        (it.pins.length ? '<details class="pins"><summary class="meta">짚은 곳 ' + it.pins.length + ' — ' + it.pins.map(function (p) { return esc(String(p).split("\n")[0]); }).join(' · ') + '</summary><ol>' + it.pins.map(function (p) { return '<li><pre>' + esc(p) + '</pre></li>'; }).join('') + '</ol></details>' : '') +
        (shots ? '<div class="shots">' + shots + '</div>' : '') +
        (it.result ? '<div><span class="chip done">결과</span>' + fmtText(it.result) + '</div>' : '') +
        (notes ? '<div class="notes">' + notes + '</div>' : '') + form + '</div></details>';
    }).join('');
    // 5초마다 다시 그려도 안쪽에서 펼친 것(더 보기 · 짚은 곳)은 그대로 둔다
    var inner = {};
    list.querySelectorAll('details[data-id]').forEach(function (d) { d.querySelectorAll('details').forEach(function (x, i) { if (x.open) inner[d.dataset.id + ':' + i] = 1; }); });
    list.innerHTML = html || '<p class="meta">문의가 없다.</p>';
    list.querySelectorAll('details[data-id]').forEach(function (d) { d.querySelectorAll('details').forEach(function (x, i) { if (inner[d.dataset.id + ':' + i]) x.open = true; }); });
  }
  // 막대의 「크게 보기」 — 주소 끝 #ask-<id> 면 그 문의를 펼쳐 보여 준다
  function jump() {
    if (location.hash.indexOf('#ask-') !== 0) return;
    var id; try { id = decodeURIComponent(location.hash.slice(5)); } catch (e) { return; }
    if (!id) return;
    openIds[id] = true;
    if (state.items.some(function (it) { return keyOf(it) === id && it.done; })) document.getElementById('onlyOpen').checked = false;
    render();
    var d = document.getElementById('ask-' + id); if (d) d.scrollIntoView({ block: 'start' });
  }
  window.addEventListener('hashchange', jump);
  // 5초 새로 읽기 — 겹쳐 부르지 않고, 답을 쓰는 중이면(칸에 글 · 포커스) 다 읽은 뒤에도 그리지 않고 미룬다
  var busy = false, pending = null;
  function typing() { var a = document.activeElement; return (a && a.matches && a.matches('textarea')) || Array.prototype.some.call(list.querySelectorAll('textarea'), function (t) { return t.value.trim(); }); }
  function apply(d) {
    if (JSON.stringify(d) === JSON.stringify(state)) return;
    if (typing()) { pending = d; return; }
    var before = state.total; state = d; pending = null; render();
    if (d.total !== before) document.getElementById('live').textContent = '새 문의 ' + (d.total - before) + '건';
  }
  function reload() {
    if (busy) return Promise.resolve();
    busy = true;
    return fetch('/inbox/data', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(apply)
      .catch(function (e) { document.getElementById('live').textContent = '새로 읽지 못했다 — ' + e.message; })
      .then(function () { busy = false; });
  }
  list.addEventListener('focusout', function () { setTimeout(function () { if (pending && !typing()) apply(pending); }, 0); });
  list.addEventListener('toggle', function (e) { if (e.target.tagName === 'DETAILS' && e.target.dataset.id) openIds[e.target.dataset.id] = e.target.open; }, true);
  list.addEventListener('submit', function (e) {
    e.preventDefault();
    var f = e.target, kind = e.submitter ? e.submitter.value : '진행', text = f.text.value.trim(), msg = f.querySelector('.msg');
    if (!text) { msg.textContent = '답을 적는다'; f.text.focus(); return; }
    msg.textContent = '보내는 중…';
    fetch('/inbox/say', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ask: f.dataset.ask, text: text, kind: kind }) })
      .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.reason || r.status); }); })
      .then(function () { f.text.value = ''; f.text.blur(); pending = null; return reload(); }).catch(function (err) { msg.textContent = '못 보냈다 — ' + err.message; });
  });
  document.getElementById('reload').addEventListener('click', reload);
  document.getElementById('onlyOpen').addEventListener('change', render);
  setInterval(function () { if (!document.hidden) reload(); }, 5000);
  render(); jump();
})();
</script>
</body>
</html>
'''
