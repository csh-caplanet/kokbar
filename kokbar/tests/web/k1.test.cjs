#!/usr/bin/env node
/* 콕바 K1 (r49) — 허용 안 된 화면 주소(origin)에서 막대가 원인 없이 「연결 끊김」 + 30초에 ping 53번이던 것.
 *   NODE_PATH=<playwright 가 깔린 node_modules> node tests/web/k1.test.cjs [수신기 포트(8790~8798)]
 * 수신기(--allow-origin 은 127.0.0.1:<포트+1> 만)와 정적 서버(포트+1)를 이 스크립트가 켜고 끈다. 화면은 일부러 http://localhost:<포트+1> 로 연다(허용 목록에 없는 주소).
 *  1 끊긴 30초 동안 /ping 이 12번 이하 (1 → 2 → 4 → 8 → 15초 …)
 *  2 연결 로그에 원인 「허용 목록」 이 있고, 같은 줄이 연달아 쌓이지 않고 ×n 으로 합쳐진다
 *  3 연결 안내(data-link-note)에 「kokbar.toml allow-origin」 안내와 수신기 /trace 링크
 *  4 같은 화면을 허용 주소로 열면 연결됨 · 안내에 원인 없음
 *  5 수신기를 끄면(허용 주소 화면) 원인은 「수신기가 응답하지 않음」 — 허용 목록 안내는 안 나온다
 *  6 /history 가 500 인 수신기 — 연결은 그대로 「연결됨」 이고 기록 안내 문구에 「500」 (「꺼져 있어」 아님)
 */
const { chromium } = require('playwright');
const { spawn, execSync } = require('child_process');
const fs = require('fs');
const http = require('http');
const path = require('path');

const PORT = +(process.argv[2] || 8790), WEB = PORT + 1, STUB = PORT + 2;
if ( PORT < 8790 || STUB > 8799 ) throw new Error('포트는 8790~8797');
const ROOT = path.resolve(__dirname, '../..');
const DIR = '/tmp/kokbar-test-k1';
const ORIGIN = `http://127.0.0.1:${WEB}`, ASK = `http://127.0.0.1:${PORT}`;
const PAGE = (host, ask = ASK) => `http://${host}:${WEB}/demo/v1.html?project=k1&ask=${encodeURIComponent(ask)}`;
const results = [];
const check = (name, ok, info) => { results.push({ name, ok: !! ok, info }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${info !== undefined ? '  — ' + (typeof info === 'string' ? info : JSON.stringify(info)) : ''}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const busyPort = (p) => { try { return !! execSync(`lsof -ti tcp:${p} -sTCP:LISTEN`).toString().trim(); } catch (e) { return false; } };
const until = async (fn, ms = 6000, step = 150) => { const end = Date.now() + ms; let v; while ( Date.now() < end ) { v = await fn(); if ( v ) return v; await sleep(step); } return v; };
let recv = null, web = null, stub = null;
const startRecv = async () => {
    recv = spawn(path.join(ROOT, 'bin/kokbar'), ['serve', String(PORT), '--mode', 'continuous', '--dir', DIR, '--allow-origin', ORIGIN, '--project', 'k1', '--forge-dir', 'off'], { stdio: ['ignore', 'ignore', 'ignore'] });
    await until(async () => { try { return (await fetch(ASK + '/ping')).ok; } catch (e) { return false; } }, 5000);
};
const stopRecv = async () => { if ( recv ) { recv.kill(); recv = null; } await until(async () => ! busyPort(PORT), 3000); };
// /history 만 500 · HTML 인 수신기 흉내 (STUB 포트) — /ping 은 진짜처럼 답한다
const startStub = () => new Promise((res) => {
    stub = http.createServer((q, r) => {
        const h = { 'Access-Control-Allow-Origin': ORIGIN, 'Access-Control-Expose-Headers': 'X-Kokbar-Project', 'X-Kokbar-Project': 'k1' };
        const u = new URL(q.url, 'http://x');
        if ( u.pathname === '/ping' ) { r.writeHead(200, { ...h, 'Content-Type': 'application/json' }); r.end(JSON.stringify({ ok: true, tool: 'kokbar', v: 1, project: 'k1', server: '1.0.45', n: u.searchParams.get('n'), caps: ['ask', 'history', 'notes'] })); return; }
        if ( u.pathname === '/history' ) { r.writeHead(500, { ...h, 'Content-Type': 'text/html' }); r.end('<html>Internal Server Error</html>'); return; }
        r.writeHead(404, h); r.end('{}');
    }).listen(STUB, '127.0.0.1', res);
});
const grab = (page) => page.evaluate(async () => {
    const root = document.querySelector('kokbar-bar')?.shadowRoot;
    if ( ! root ) return { st: 'none', link: [], note: null, noteA: [] };
    if ( root.querySelector('#k-pop')?.hidden ) root.querySelector('[data-ask]')?.click();
    if ( root.querySelector('#k-logs')?.hidden ) root.querySelector('[data-logs]')?.click();
    root.querySelector('[data-lg-kind="link"]')?.click();
    await new Promise((r) => setTimeout(r, 400));
    const note = root.querySelector('[data-link-note]');
    const link = [...root.querySelectorAll('[data-lg-list] li')].map((l) => l.querySelector('span').textContent);
    return { st: (root.querySelector('[data-link]') || {}).dataset?.link, why: link.filter((t) => /^연결 끊김/.test(t)).slice(-1)[0] || '', link, note: note ? note.textContent : null, noteA: note ? [...note.querySelectorAll('a')].map((a) => [a.getAttribute('href'), a.textContent]) : [] };
});

(async () => {
    if ( busyPort(PORT) || busyPort(WEB) || busyPort(STUB) ) throw new Error(`포트 ${PORT}/${WEB}/${STUB} 를 누가 쓰고 있다`);
    fs.rmSync(DIR, { recursive: true, force: true }); fs.mkdirSync(DIR, { recursive: true });
    web = spawn('python3', ['-m', 'http.server', String(WEB), '--bind', '127.0.0.1', '-d', ROOT], { stdio: 'ignore' });
    await startRecv();
    const br = await chromium.launch();
    try {
        // 1 · 2 · 3 허용 안 된 주소(localhost)
        {
            const page = await br.newPage({ viewport: { width: 1400, height: 900 } });
            const pings = [];
            page.on('request', (r) => { if ( r.url().startsWith(ASK + '/ping') ) pings.push(Date.now()); });
            await page.goto(PAGE('localhost'));
            await sleep(30000);
            const g = await grab(page);
            check('1 허용 안 된 화면 — 끊긴 30초에 /ping 12번 이하', pings.length <= 12, { pings: pings.length, gaps: pings.slice(1).map((t, i) => Math.round((t - pings[i]) / 1000)).join(',') });
            const dup = g.link.filter((t, i) => i && t === g.link[i - 1]).length;
            check('2 연결 로그에 원인(허용 목록)이 있고 같은 줄이 연달아 안 쌓인다', g.st === 'down' && /허용 목록/.test(g.why) && g.link.some((t) => /허용 목록/.test(t)) && dup === 0 && g.link.length <= 12, { st: g.st, why: g.why, n: g.link.length, dup, last: g.link.slice(-3) });
            check('3 연결 안내에 allow-origin 안내와 수신기 /trace 링크', /kokbar\.toml allow-origin/.test(g.note || '') && g.noteA.some(([h]) => h === ASK + '/trace'), { note: g.note, a: g.noteA });
            await page.close();
        }
        // 4 허용 주소
        {
            const page = await br.newPage({ viewport: { width: 1400, height: 900 } });
            await page.goto(PAGE('127.0.0.1'));
            await until(async () => (await grab(page)).st === 'up', 8000);
            const g = await grab(page);
            check('4 허용 주소 — 연결됨 · 안내 없음', g.st === 'up' && ! /허용 목록/.test(g.note || ''), { st: g.st, note: g.note });
            // 5 수신기 끄기
            await stopRecv();
            await until(async () => (await grab(page)).st === 'down', 15000);
            const d = await grab(page);
            check('5 수신기가 꺼진 때 — 원인 「응답하지 않음」 · 허용 목록 안내 없음', d.st === 'down' && /응답하지 않음/.test(d.why) && ! /허용 목록/.test((d.note || '') + d.why), { st: d.st, why: d.why, note: d.note });
            await page.close();
        }
        // 6 /history 500
        {
            await startStub();
            const page = await br.newPage({ viewport: { width: 1400, height: 900 } });
            await page.goto(PAGE('127.0.0.1', `http://127.0.0.1:${STUB}`));
            await until(async () => (await grab(page)).st === 'up', 8000);
            await sleep(3500);   // 처음 읽기(pull)
            const txt = await page.evaluate(async () => {
                const root = document.querySelector('kokbar-bar').shadowRoot;
                root.querySelector('[data-history]')?.click();
                await new Promise((r) => setTimeout(r, 1500));
                const empty = root.querySelector('.h-empty')?.textContent || '';
                if ( root.querySelector('#k-logs').hidden ) root.querySelector('[data-logs]')?.click();
                root.querySelector('[data-lg-kind="link"]')?.click();
                await new Promise((r) => setTimeout(r, 400));
                return { empty, logs: [...root.querySelectorAll('[data-lg-list] li span')].map((l) => l.textContent) };
            });
            const g = await grab(page);
            check('6 /history 500 — 연결은 그대로 · 기록 안내에 500 (꺼져 있어 아님) · 연결 로그에 읽기 실패 사유', g.st === 'up' && /500/.test(txt.empty) && ! /꺼져/.test(txt.empty) && txt.logs.some((t) => /history/.test(t) && /500/.test(t)), { st: g.st, empty: txt.empty, logs: txt.logs.slice(-4) });
            await page.close();
        }
    } finally {
        await br.close(); await stopRecv(); if ( stub ) stub.close(); web.kill();
    }
    const bad = results.filter((r) => ! r.ok);
    console.log(bad.length ? `실패 ${bad.length}건` : 'OK');
    process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.error(e); try { web.kill(); recv && recv.kill(); } catch (x) {} process.exit(2); });
