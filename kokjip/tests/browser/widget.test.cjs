// Browser test: pick → write → paste picture → capture → preview → send → ticket, at 1440 and 375.
// NODE_PATH=<a node_modules folder that has playwright> node tests/browser/widget.test.cjs
// Ports 8794 (kokjip) and 8795 (demo page + fakes); KOKJIP_TEST_PORT / KOKJIP_FAKE_PORT move them. Results: tests/browser/RESULT.json, shots in tests/browser/out/.
'use strict';
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const os = require('os');
const R5 = require('./r5_checks.js');

const HERE = __dirname;
const OUT = path.join(HERE, 'out');
const TOKEN = 'inbox-token-for-tests-0123456789';
const KJ = 'http://127.0.0.1:' + (process.env.KOKJIP_TEST_PORT || '8794');
const FK = 'http://127.0.0.1:' + (process.env.KOKJIP_FAKE_PORT || '8795');
fs.mkdirSync(OUT, { recursive: true });

function png(w, h) {
  const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
  const crc = (b) => { let c = 0xffffffff; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2;
  const rows = []; for (let y = 0; y < h; y++) { rows.push(Buffer.from([0])); rows.push(Buffer.alloc(w * 3, 120)); }
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(Buffer.concat(rows))), chunk('IEND', Buffer.alloc(0))]);
}

async function startServers() {
  const p = spawn('python3', ['-B', path.join(HERE, 'serve.py')], { stdio: ['ignore', 'pipe', 'inherit'] });
  await new Promise((ok, bad) => {
    p.stdout.on('data', (d) => { if (String(d).includes('READY')) ok(); });
    p.on('exit', (c) => bad(new Error('server exited ' + c)));
    setTimeout(() => bad(new Error('server start timeout')), 15000);
  });
  return p;
}

async function api(p) {
  const r = await fetch(KJ + '/inbox/api/' + p, { headers: { Authorization: 'Bearer ' + TOKEN } });
  return r.json();
}

async function runWidth(browser, width) {
  const res = { width, steps: {}, ok: false };
  const ctx = await browser.newContext({ viewport: { width, height: width < 500 ? 740 : 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(FK + '/demo.html?token=secret123&page=2#frag');
  await page.waitForFunction(() => window.kokjip && window.kokjip.version);

  // open with the keyboard: launcher is focusable
  await page.locator('.launch').focus();
  await page.keyboard.press('Enter');
  await page.locator('#kj-panel').waitFor();
  res.steps.open = true;

  // pick 1: the buy button, by mouse; the page's own click handler must not fire
  await page.locator('[data-k="pick"]').click();
  await page.locator('#buy').click();
  await page.locator('[data-k="note-0"]').waitFor();
  res.steps.pick_click = (await page.evaluate(() => window.bought || 0)) === 0;
  await page.locator('[data-k="note-0"]').fill('버튼 색이 너무 진해요');

  // pick 2: the password field, by keyboard (Tab to it, Enter picks)
  await page.locator('[data-k="pick"]').click();
  await page.evaluate(() => document.getElementById('pw').focus());
  await page.keyboard.press('Enter');
  await page.locator('[data-k="note-1"]').waitFor();
  await page.locator('[data-k="note-1"]').fill('비밀번호 칸이 좁아요');
  const pins = await page.evaluate(() => window.kokjip._state.pins.map((p) => ({ sel: p.selector, masked: p.masked, text: p.text, dom: p.dom })));
  res.steps.pins = pins.length === 2 && pins[1].masked && !JSON.stringify(pins).includes('hunter2');
  res.steps.marks = await page.locator('.mark').count();

  // excluded area cannot be picked
  await page.locator('[data-k="pick"]').click();
  await page.locator('#private h2').click();
  res.steps.exclude = (await page.evaluate(() => window.kokjip._state.pins.length)) === 2;
  if (await page.evaluate(() => window.kokjip._state.picking)) await page.keyboard.press('Escape');

  await page.locator('[data-k="msg"]').fill('결제 화면 전체적으로 글자가 작습니다.');

  // paste a picture
  const b64 = png(64, 40).toString('base64');
  await page.evaluate((b64) => {
    const bin = atob(b64); const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    const dt = new DataTransfer(); dt.items.add(new File([u], 'shot.png', { type: 'image/png' }));
    document.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
  }, b64);
  await page.waitForFunction(() => window.kokjip._state.images.length === 1);
  res.steps.paste = true;

  // capture the page (SVG foreignObject)
  await page.locator('[data-k="snap"]').click();
  await page.waitForFunction(() => window.kokjip._state.images.length === 2 || (window.kokjip._state.err || '').length > 0, null, { timeout: 15000 });
  res.steps.snap = await page.evaluate(() => window.kokjip._state.images.length === 2 ? 'ok' : 'fallback-message: ' + window.kokjip._state.err);
  if (res.steps.snap === 'ok') {
    const snap = await page.evaluate(() => window.kokjip._state.images[1]);
    fs.writeFileSync(path.join(OUT, `snap-${width}.jpg`), Buffer.from(snap.split(',')[1], 'base64'));
  }

  // horizontal overflow, by numbers
  const ov = await page.evaluate(() => {
    const de = document.documentElement;
    const panel = document.querySelector('kokjip-root').shadowRoot.querySelector('.panel');
    const r = panel.getBoundingClientRect();
    return { doc: de.scrollWidth > de.clientWidth, docSW: de.scrollWidth, docCW: de.clientWidth,
      panel: panel.scrollWidth > panel.clientWidth, panelSW: panel.scrollWidth, panelCW: panel.clientWidth,
      panelInside: r.left >= 0 && r.right <= innerWidth, panelLeft: Math.round(r.left), panelRight: Math.round(r.right) };
  });
  res.steps.overflow = ov;
  await page.screenshot({ path: path.join(OUT, `edit-${width}.png`) });

  // preview
  await page.locator('[data-k="next"]').click();
  const pv = await page.locator('[data-preview]').innerText();
  res.steps.preview = pv.includes('#buy') && !pv.includes('hunter2') && pv.includes('(가림)');
  await page.screenshot({ path: path.join(OUT, `preview-${width}.png`) });

  // send
  await page.locator('[data-k="send"]').click();
  await page.locator('[data-ticket]').waitFor({ timeout: 15000 });
  const ticket = (await page.locator('[data-ticket]').innerText()).trim();
  res.ticket = ticket;
  res.steps.ticket = /^KJ-\d{6}-[2-9A-HJ-NP-Z]{5}$/.test(ticket);
  await page.screenshot({ path: path.join(OUT, `done-${width}.png`) });

  // server side: what was stored
  const d = await api('reports/' + ticket);
  const blob = JSON.stringify(d.report);
  res.steps.stored = d.ok && d.report.pins.length === 2 && d.report.pins[1].masked && d.images.length === 2 &&
    !blob.includes('hunter2') && !blob.includes('client@example.com 님');
  res.steps.layers = !!(d.report.pins[0].selector && d.report.pins[0].xpath && d.report.pins[0].rect.w && d.report.page.viewport.w === width);
  res.steps.url_masked = !blob.includes('secret123') && d.report.page.url.includes('token=masked') && d.report.page.url.includes('page=2');
  res.url = d.report.page.url;

  // Esc closes the panel and focus goes back to the launcher
  await page.keyboard.press('Escape');
  res.steps.esc = (await page.locator('#kj-panel').count()) === 0 &&
    (await page.evaluate(() => document.querySelector('kokjip-root').shadowRoot.activeElement?.className)) === 'launch';
  // question mode: one pin, one line, no pictures
  await page.locator('.launch').click();
  await page.locator('[data-k="again"]').click();
  await page.locator('[data-k="mode-question"]').click();
  await page.locator('[data-k="pick"]').click();
  await page.locator('.price').click();
  await page.locator('[data-k="msg"]').fill('이 가격 부가세 포함인가요?');
  res.steps.q_no_images = (await page.locator('[data-k="snap"]').count()) === 0;
  await page.locator('[data-k="next"]').click();
  await page.locator('[data-k="send"]').click();
  await page.locator('[data-ticket]').waitFor({ timeout: 15000 });
  const qid = (await page.locator('[data-ticket]').innerText()).trim();
  const q = await api('reports/' + qid);
  res.steps.question = q.ok && q.report.mode === 'question' && q.report.pins.length === 1 && q.images.length === 0 && q.report.pins[0].path.includes('price');
  res.question = q.ok ? { mode: q.report.mode, pins: q.report.pins.map((p) => [p.selector, p.path]), images: q.images.length } : q;

  // inbox page: token → list → detail → big picture, no horizontal overflow
  const ib = await ctx.newPage();
  ib.on('pageerror', (e) => errors.push('inbox: ' + e));
  await ib.goto(KJ + '/inbox');
  await ib.locator('#tok').fill(TOKEN);
  await ib.locator('#loginForm button').click();
  await ib.locator('[data-st="all"]').click();
  await ib.locator(`.item[data-id="${ticket}"]`).click();
  await ib.locator('#detail .shots img').first().waitFor();
  const imgOk = await ib.evaluate(() => [...document.querySelectorAll('#detail .shots img')].every((i) => i.complete && i.naturalWidth > 0));
  await ib.locator('#detail .shots button').first().click();
  const bigShown = await ib.locator('#big').isVisible();
  await ib.keyboard.press('Escape');
  const iov = await ib.evaluate(() => ({ doc: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    detail: (() => { const d = document.getElementById('detail'); return d.scrollWidth > d.clientWidth; })() }));
  await ib.screenshot({ path: path.join(OUT, `inbox-${width}.png`), fullPage: false });
  res.steps.inbox = imgOk && bigShown && !iov.doc && !iov.detail;
  res.steps.inbox_overflow = iov;
  await ib.close();

  // the same inbox behind a path prefix (site.example/kokjip/ → relay): every call must stay under /kokjip/
  const px = await ctx.newPage();
  const seen = [];
  px.on('request', (r) => seen.push(new URL(r.url()).pathname));
  px.on('pageerror', (e) => errors.push('prefix inbox: ' + e));
  await px.goto(FK + '/kokjip/inbox');
  await px.locator('#tok').fill(TOKEN);
  await px.locator('#loginForm button').click();
  await px.locator('[data-st="all"]').click();
  await px.locator(`.item[data-id="${ticket}"]`).click();
  await px.locator('#detail .shots img').first().waitFor({ timeout: 10000 });
  const pxImg = await px.evaluate(() => [...document.querySelectorAll('#detail .shots img')].every((i) => i.complete && i.naturalWidth > 0));
  const leaked = seen.filter((p) => !p.startsWith('/kokjip/'));
  res.steps.prefix_inbox = pxImg && leaked.length === 0 && seen.some((p) => p.startsWith('/kokjip/inbox/api/'));
  res.prefix_requests = { total: seen.length, outside_prefix: leaked };
  await px.close();

  res.errors = errors;
  res.ok = errors.length === 0 && Object.entries(res.steps).every(([k, v]) => v === true || v === 'ok' || typeof v === 'number' ||
    (k === 'overflow' && !v.doc && !v.panel && v.panelInside) || (k === 'inbox_overflow' && !v.doc && !v.detail));
  await ctx.close();
  return res;
}

// Loaded from a CDN with no data-endpoint: must warn in the console and refuse to send (not post to the CDN)
async function runCdn(browser) {
  const res = { width: 'cdn', steps: {}, ok: false };
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  const warnings = [], posts = [], errors = [];
  await page.route('https://cdn.jsdelivr.net/**', (r) => r.fulfill({ path: path.join(HERE, '..', '..', 'widget', 'kokjip.js'), contentType: 'application/javascript' }));
  page.on('console', (m) => { if (m.type() === 'warning') warnings.push(m.text()); });
  page.on('request', (r) => { if (r.method() === 'POST') posts.push(r.url()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(FK + '/cdn.html');
  await page.waitForFunction(() => window.kokjip && window.kokjip.version);
  res.steps.warned = warnings.some((w) => w.includes('data-endpoint'));
  await page.locator('.launch').click();
  await page.locator('[data-k="msg"]').fill('hello');
  await page.locator('[data-k="next"]').click();
  const sendBtn = page.locator('[data-k="send"]');
  if (await sendBtn.count()) await sendBtn.click();
  await page.waitForTimeout(500);
  res.steps.blocked = posts.length === 0;
  res.steps.told_user = /endpoint|설정/.test(await page.evaluate(() => window.kokjip._state.err || ''));
  res.posts = posts; res.warnings = warnings; res.errors = errors;
  res.ok = errors.length === 0 && Object.values(res.steps).every((v) => v === true);
  await ctx.close();
  return res;
}

// R5: selector, fingerprint, trail, environment, capture — the same in-page check in every browser
function r5Result(name, r) {
  const steps = R5.judge(r);
  return { width: name, steps, ok: Object.values(steps).every((v) => v === true || String(v).startsWith('skipped')), detail: r };
}
async function runR5Chromium(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await page.goto(FK + '/r5.html');
  await page.waitForFunction(() => window.kokjip && window.kokjip._test && document.readyState === 'complete');
  await page.waitForTimeout(400);
  const r = await page.evaluate(R5.inPage);
  await page.screenshot({ path: path.join(OUT, 'r5-chromium.png') });
  await ctx.close();
  return r5Result('r5-chromium', r);
}
// Firefox through WebDriver BiDi (Playwright's own Firefox is not installed here). The browser picks a free port itself.
const FIREFOX = process.env.KOKJIP_FIREFOX || ['/Applications/Firefox.app/Contents/MacOS/firefox', '/usr/bin/firefox', 'C:/Program Files/Mozilla Firefox/firefox.exe'].find((f) => fs.existsSync(f));
async function runR5Firefox() {
  if (!FIREFOX) return { width: 'r5-firefox', steps: { firefox: 'skipped (not installed)' }, ok: true };
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'kokjip-ff-'));
  const ff = spawn(FIREFOX, ['--headless', '--remote-debugging-port=0', '--profile', prof, '--no-remote', '--width=1440', '--height=900'], { stdio: ['ignore', 'ignore', 'pipe'] });
  try {
    const wsUrl = await new Promise((ok, bad) => {
      let buf = '';
      ff.stderr.on('data', (d) => { buf += d; const m = /WebDriver BiDi listening on (ws:\/\/\S+)/.exec(buf); if (m) ok(m[1]); });
      ff.on('exit', (c) => bad(new Error('firefox exited ' + c)));
      setTimeout(() => bad(new Error('firefox start timeout')), 30000);
    });
    const ws = new WebSocket(wsUrl + '/session');
    await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
    let id = 0; const wait = new Map();
    ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && wait.has(d.id)) { wait.get(d.id)(d); wait.delete(d.id); } };
    const send = (method, params) => new Promise((ok) => { const i = ++id; wait.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
    await send('session.new', { capabilities: {} });
    const ctx = (await send('browsingContext.getTree', {})).result.contexts[0].context;
    await send('browsingContext.setViewport', { context: ctx, viewport: { width: 1440, height: 900 } });
    await send('browsingContext.navigate', { context: ctx, url: FK + '/r5.html', wait: 'complete' });
    await new Promise((r) => setTimeout(r, 800));
    const ev = await send('script.evaluate', { expression: '(' + R5.inPage.toString() + ')().then(JSON.stringify)', target: { context: ctx }, awaitPromise: true });
    const ver = await send('script.evaluate', { expression: 'navigator.userAgent', target: { context: ctx }, awaitPromise: false });
    await send('session.end', {}).catch(() => {});
    ws.close();
    if (!ev.result || ev.result.type !== 'success') return { width: 'r5-firefox', steps: { evaluate: false }, ok: false, detail: ev };
    const res = r5Result('r5-firefox', JSON.parse(ev.result.result.value));
    res.browser = ver.result && ver.result.result && ver.result.result.value;
    return res;
  } finally {
    ff.kill();
    setTimeout(() => fs.rmSync(prof, { recursive: true, force: true }), 1000);
  }
}

(async () => {
  const srv = await startServers();
  let browser, out = [];
  try {
    browser = await chromium.launch();
    const only = process.env.KOKJIP_ONLY || '';   // "r5" runs just the R5 checks (faster while working on them)
    if (only !== 'r5') {
      for (const w of [1440, 375]) out.push(await runWidth(browser, w));
      out.push(await runCdn(browser));
    }
    out.push(await runR5Chromium(browser));
    out.push(await runR5Firefox());
  } finally {
    if (browser) await browser.close();
    srv.kill('SIGINT');
  }
  fs.writeFileSync(path.join(HERE, process.env.KOKJIP_ONLY ? 'RESULT-' + process.env.KOKJIP_ONLY + '.json' : 'RESULT.json'), JSON.stringify(out, null, 1));
  console.log(JSON.stringify(out, null, 1));
  process.exit(out.every((r) => r.ok) ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
