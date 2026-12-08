// R5 checks (selector, fingerprint, trail, environment, capture). One function runs inside the page — the same in
// Chromium (Playwright) and Firefox (WebDriver BiDi) — and `judge` turns its result into pass / fail per item.
'use strict';

async function inPage() {
  const K = window.kokjip._test;
  const S = window.kokjip._state;
  const out = {};
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const marked = () => [...document.querySelectorAll('[data-mark]')];

  // 3 · selector: no generated ids, stable attribute first, unique
  const sel = {};
  for (const el of marked()) sel[el.dataset.mark] = K.selector(el);
  out.selectors = sel;
  out.sel_unique = Object.entries(sel).every(([m, q]) => { try { const a = document.querySelectorAll(q); return a.length === 1 && a[0].dataset.mark === m; } catch (e) { return false; } });
  out.sel_no_auto_id = Object.values(sel).every((q) => !/ember|:r9:|\\:r9/.test(q));
  out.sel_testid = sel.submit === '[data-testid="order-submit"]';
  out.sel_name = sel.q === 'input[name="q"]';
  out.sel_aria = sel.close === 'button[aria-label="닫기"]';

  // 4 · fingerprint: pins made now must be found again after the page changes
  const pins = marked().map((el) => { const d = K.describe(el); return { mark: el.dataset.mark, selector: d.selector, fp: d.fp }; });
  out.fp_sample = pins.find((p) => p.mark === 'del-pear').fp;
  const ul = document.querySelector('ul.list');
  const li = document.createElement('li'); li.innerHTML = '<span>귤</span> <button>삭제</button>'; ul.prepend(li);   // a row above
  const sec = document.createElement('section'); sec.innerHTML = '<h2>새 구역</h2><p><b>다른 굵은 글</b></p>';
  document.querySelector('main').prepend(sec);                                                                       // a section above
  document.getElementById('ember412').id = 'ember977';                                                                  // generated id changes
  for (const n of [...ul.children]) n.replaceWith(n.cloneNode(true));                                                  // re-render: new nodes
  const lost = [];
  for (const p of pins) { const hit = K.relocate({ selector: p.selector, fp: p.fp }); if (!hit || hit.dataset.mark !== p.mark) lost.push(p.mark + '→' + (hit ? hit.dataset.mark || hit.tagName : 'none')); }
  out.refound = pins.length - lost.length + '/' + pins.length;
  out.lost = lost;

  // the panel's pin mark follows the element after a re-render
  window.kokjip.open();
  S.pins = [];
  K.addPin(document.querySelector('[data-mark="del-apple"]'));
  const old = document.querySelector('[data-mark="del-apple"]');
  old.closest('li').replaceWith(old.closest('li').cloneNode(true));
  K.placeMarks();
  await sleep(50);
  const now = document.querySelector('[data-mark="del-apple"]').getBoundingClientRect();
  const mark = document.querySelector('kokjip-root').shadowRoot.querySelector('[data-mark="0"]').getBoundingClientRect();
  out.mark_follows = Math.abs(parseFloat(mark.left + mark.width / 2) - Math.max(11, now.left)) < 2 && Math.abs(mark.top + mark.height / 2 - Math.max(11, now.top)) < 2;
  out.mark_pos = { mark: [Math.round(mark.left + mark.width / 2), Math.round(mark.top + mark.height / 2)], el: [Math.round(now.left), Math.round(now.top)] };
  window.kokjip.close();
  S.pins = [];

  // 5 · trail: what the page did, with personal data cut
  document.querySelector('[data-mark="submit"]').click();
  const typed = document.getElementById('typed'); typed.value = 'typed-secret-value'; typed.dispatchEvent(new Event('change', { bubbles: true }));
  const pw = document.getElementById('pw'); pw.value = 'hunter2'; pw.dispatchEvent(new Event('change', { bubbles: true }));
  const mail = document.getElementById('mail'); mail.value = 'lee@example.com'; mail.dispatchEvent(new Event('change', { bubbles: true }));
  document.getElementById('maskbtn').click();
  console.error('fail token=abc123secretvalue password=hunter2x key sk_live_51Habcdefghijkl ghp_abcdefghijklmnopqrstuvwxyz0123 AKIAIOSFODNN7EXAMPLE rrn 900101-1234567', { name: '홍길동', addr: '서울시' });
  fetch('/reset/MQ/bx1k3z-5f8d0a9c1e2b3d4f5a6b7c8d9e0f1a2b/').catch(() => {});
  history.pushState({}, '', '/r5.html?coupon=SECRET10#top');
  await sleep(300);
  const tr = K.trail();
  const blob = JSON.stringify(tr);
  out.trail_counts = { errors: tr.errors.length, requests: tr.requests.length, crumbs: tr.crumbs.length };
  out.trail = tr;
  out.trail_has_load_error = tr.errors.some((e) => e.k === 'console' && e.m.includes('<email>') && e.m.includes('<phone>') && e.m.includes('<jwt>'));
  out.trail_has_throw = tr.errors.some((e) => e.k === 'error' && e.m.includes('boom'));
  out.trail_has_reject = tr.errors.some((e) => e.k === 'promise');
  out.trail_requests = tr.requests.map((r) => r.method + ' ' + r.url + ' ' + r.status);
  out.trail_query_cut = tr.requests.some((r) => r.url === '/api/orders/:id?…' && r.status === 404) && tr.requests.some((r) => r.url === '/api/users/:id/profile?…');
  out.trail_no_pii = !/kim@example\.com|lee@example\.com|010-1234-5678|010-9876-5432|eyJhbGci|token=abc|SECRET10|typed-secret-value|hunter2|abc123secret|sk_live_51H|ghp_abc|AKIAIOSF|900101-1234567|bx1k3z|홍길동|서울시|김철수|내부코드/.test(blob);
  out.trail_masked_click = tr.crumbs.filter((c) => c.k === 'click').map((c) => c.el);
  const shipFp = K.describe(document.getElementById('maskbtn')).fp;
  out.fp_ship = shipFp;
  out.fp_no_masked_inside = !/김철수|홍길동|내부코드/.test(JSON.stringify(shipFp));
  history.pushState({}, '', '/u/alice%40ex.com/reset/bx1k3z5f8d0a9c1e2b3d4f');
  out.page_url = K.pageInfo().url;
  history.replaceState({}, '', '/r5.html');
  out.trail_masked_fields = tr.crumbs.filter((c) => c.k === 'change').map((c) => c.el);
  out.trail_nav = tr.crumbs.some((c) => c.k === 'nav' && c.url === '/r5.html?…');
  history.replaceState({}, '', '/r5.html');

  // R2-12 · pins of an earlier report drawn again: found by selector + fingerprint, or at the saved page position
  {
    scrollTo(0, 0);
    const target = document.getElementById('maskbtn');
    const found = window.kokjip.showPins([
      { n: 1, selector: '#maskbtn', fp: K.describe(target).fp, page: { x: 1, y: 1 } },
      { n: 2, selector: '#gone-for-good', fp: null, page: { x: 40, y: 60 } }], 'KJ-111111-ABCDE');
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    const root = document.querySelector('kokjip-root');
    const sr = root && root.shadowRoot;
    const m1 = sr && sr.querySelector('[data-shown="0"]'), m2 = sr && sr.querySelector('[data-shown="1"]');
    const tr0 = target.getBoundingClientRect();
    out.shown_found = found;
    out.shown_marks = m1 && m2 ? [m1.dataset.found, m2.dataset.found] : null;
    out.shown_at_el = !!m1 && Math.abs(parseFloat(m1.style.left) - Math.max(11, tr0.left)) < 2 && Math.abs(parseFloat(m1.style.top) - Math.max(11, tr0.top)) < 2;
    out.shown_at_saved = !!m2 && Math.abs(parseFloat(m2.style.left) - Math.max(11, 40 - scrollX)) < 2 && Math.abs(parseFloat(m2.style.top) - Math.max(11, 60 - scrollY)) < 2;
    out.shown_tip = !!(sr && sr.querySelector('[data-k="hidepins"]'));
    if (sr && sr.querySelector('[data-k="hidepins"]')) sr.querySelector('[data-k="hidepins"]').click();
    await new Promise((ok) => setTimeout(ok, 30));
    out.shown_closed = !!sr && !sr.querySelector('[data-shown]');
    scrollTo(0, 0);
  }

  // 6 · environment one line
  const pi = K.pageInfo();
  out.env = pi.env; out.perf = pi.perf;

  // 7-9 · capture: fonts, video frame, blocked picture → grey, background-image, limits
  scrollTo(0, 0);
  await document.fonts.ready;
  out.font_served = (await fetch('/font.ttf').then((r) => r.ok, () => false));
  const t0 = performance.now();
  let data = '';
  try { data = await K.snap([]); } catch (e) { out.snap_error = String(e && e.message || e); }
  out.snap_ms = Math.round(performance.now() - t0);
  out.info = Object.assign({}, S.snapInfo);
  if (data) {
    const im = new Image(); im.src = data; await im.decode();
    const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const g = c.getContext('2d'); g.drawImage(im, 0, 0);
    const k = im.width / innerWidth;
    const at = (id) => { const r = document.getElementById(id).getBoundingClientRect(); const d = g.getImageData(Math.round((r.left + r.width / 2) * k), Math.round((r.top + r.height / 2) * k), 1, 1).data; return [d[0], d[1], d[2]]; };
    out.px = { vid: at('vid'), same: at('same'), xo: at('xo'), bg: at('bg') };
    out.snap_blank = K.isBlank(c);
  }
  const white = document.createElement('canvas'); white.width = 200; white.height = 100;
  const wg = white.getContext('2d'); wg.fillStyle = '#fff'; wg.fillRect(0, 0, 200, 100);
  out.blank_detects_white = K.isBlank(white);

  // big page: far content is cut to boxes and the capture still finishes inside the limit
  const far = document.getElementById('far');
  let html = ''; for (let i = 0; i < 4000; i++) html += '<div><span>줄 ' + i + '</span></div>';
  far.innerHTML = '<div style="height:2000px"></div>' + html;
  const t1 = performance.now();
  try { await K.snap([]); out.big_ok = true; } catch (e) { out.big_ok = false; out.big_error = String(e && e.message || e); }
  out.big_ms = Math.round(performance.now() - t1);
  out.big_info = Object.assign({}, S.snapInfo);
  return out;
}

const near = (a, b, tol) => a && a.every((v, i) => Math.abs(v - b[i]) <= tol);

function judge(r) {
  const s = {};
  s.sel_unique = r.sel_unique === true;
  s.sel_no_auto_id = r.sel_no_auto_id === true;
  s.sel_stable_first = r.sel_testid && r.sel_name && r.sel_aria;
  s.fp_refound_all = r.lost && r.lost.length === 0;
  s.fp_no_masked = r.fp_sample && r.fp_sample.text === '삭제' && r.fp_sample.row.includes('배');
  s.mark_follows_rerender = r.mark_follows === true;
  s.trail_errors = r.trail_has_load_error && r.trail_has_throw && r.trail_has_reject;
  s.trail_requests_cut = r.trail_query_cut === true;
  s.trail_no_pii = r.trail_no_pii === true;
  s.trail_masked_fields = Array.isArray(r.trail_masked_fields) && r.trail_masked_fields.length === 3 &&
    r.trail_masked_fields.filter((x) => /가림|masked/.test(x)).length === 2 && !r.trail_masked_fields.some((x) => /typed-secret/.test(x));
  s.trail_nav = r.trail_nav === true;
  s.fp_no_masked_inside = r.fp_no_masked_inside === true;
  s.page_url_path_cut = typeof r.page_url === 'string' && !/alice|bx1k3z/.test(r.page_url);
  s.pins_redrawn = Array.isArray(r.shown_found) && r.shown_found[0] === true && r.shown_found[1] === false &&
    String(r.shown_marks) === '1,0' && r.shown_at_el && r.shown_at_saved && r.shown_tip && r.shown_closed;
  s.env_line = !!(r.env && r.env.tz && typeof r.env.dark === 'boolean' && r.env.lang);
  s.snap_ok = !r.snap_error && r.snap_blank === false && r.snap_ms < 3000;
  s.snap_font = r.font_served ? r.info && r.info.fonts >= 1 && r.info.fontKB > 0 : 'skipped (no local font file)';
  s.snap_video = r.info && r.info.video >= 1 && near(r.px && r.px.vid, [30, 80, 255], 40);
  s.snap_same_img = near(r.px && r.px.same, [230, 30, 30], 30);
  s.snap_blocked_grey = r.info && r.info.blocked >= 1 && near(r.px && r.px.xo, [201, 204, 209], 12);
  s.snap_bg = r.info && r.info.bg >= 1 && near(r.px && r.px.bg, [20, 180, 60], 30);
  s.blank_check = r.blank_detects_white === true;
  s.big_page_limits = r.big_ok === true && r.big_info && r.big_info.pruned > 0 && r.big_ms < 3000;
  return s;
}

module.exports = { inPage, judge };
