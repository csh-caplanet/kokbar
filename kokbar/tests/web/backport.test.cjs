#!/usr/bin/env node
/* 공개판(oss/kokbar)에서 찾은 막대 결함의 재현 시험 (1.0.18).
 *   NODE_PATH=<playwright 가 깔린 node_modules> node tests/web/backport.test.cjs [수신기 포트(8790~8798)]
 * 수신기(포트)와 정적 서버(포트+1)를 이 스크립트가 켜고 끈다. 기록 폴더는 /tmp/kokbar-test-backport (매번 새로).
 *  1 「더 보기」 뒤 펼쳐 둔 문의 되살리기 — 번들 안 const CSS 가 window.CSS 를 가려 CSS.escape 가 throw 하던 것
 *  2 화면 담기(getDisplayMedia) 사진이 원본 크기로 가던 것 → 긴 변 2400
 *  3 스크린리더 글 「요청 을」 띄어쓰기
 */
const { chromium } = require('playwright');
const { spawn, execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const PORT = +(process.argv[2] || 8794), WEB = PORT + 1;
if ( PORT < 8790 || WEB > 8799 ) throw new Error('포트는 8790~8798 (정적 서버는 +1) — 대장 forge 구간, 띄우기 전에 port-ledger check');
const ROOT = path.resolve(__dirname, '../..');
const DIR = '/tmp/kokbar-test-backport';
const ORIGIN = `http://127.0.0.1:${WEB}`, ASK = `http://127.0.0.1:${PORT}`;
const PAGE = `${ORIGIN}/demo/v1.html?ask=${encodeURIComponent(ASK)}`;

const results = [];
const check = (name, ok, info) => { results.push({ name, ok: !! ok }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${info !== undefined ? '  — ' + JSON.stringify(info) : ''}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const busyPort = (p) => { try { return !! execSync(`lsof -ti tcp:${p} -sTCP:LISTEN`).toString().trim(); } catch (e) { return false; } };
const until = async (fn, ms = 6000, step = 150) => { const end = Date.now() + ms; let v; while ( Date.now() < end ) { v = await fn(); if ( v ) return v; await sleep(step); } return v; };

(async () => {
    if ( busyPort(PORT) || busyPort(WEB) ) throw new Error(`포트 ${PORT}/${WEB} 를 누가 쓰고 있다`);
    fs.rmSync(DIR, { recursive: true, force: true }); fs.mkdirSync(DIR, { recursive: true });
    // 「더 보기」 가 뜨게 40건
    let md = '# 콕바 문의\n';
    for ( let i = 0; i < 40; i++ ) md += `\n- [ ] 2026-11-10 10:${String(i).padStart(2, '0')} · ${(0xabc000000000 + i).toString(16)}\n    화면: 시험\n    주소: ${ORIGIN}/demo/v1.html\n    요청: 시험 문의 ${i}\n`;
    fs.writeFileSync(path.join(DIR, 'asks.md'), md);

    // 3 — 번들 글 (빌드 결과물)
    const bundle = fs.readFileSync(path.join(ROOT, 'build/kokbar.js'), 'utf8');
    check('스크린리더 글 「요청 을」 없음', ! /세션이 요청 \$\{/.test(bundle) && /세션이 요청\$\{/.test(bundle));

    const web = spawn('python3', ['-m', 'http.server', String(WEB), '--bind', '127.0.0.1', '-d', ROOT], { stdio: 'ignore' });
    const recv = spawn(path.join(ROOT, 'bin/kokbar'), ['serve', String(PORT), '--mode', 'continuous', '--dir', DIR, '--forge-dir', 'off', '--allow-origin', ORIGIN, '--project', 'kokbar-demo'], { stdio: ['ignore', 'pipe', 'pipe'] });
    await until(async () => { try { return (await fetch(ASK + '/ping')).ok; } catch (e) { return false; } }, 5000);
    await until(async () => { try { return (await fetch(ORIGIN + '/demo/v1.html')).ok; } catch (e) { return false; } }, 5000);
    const browser = await chromium.launch();
    const errors = [];
    try {
        const ctx = await browser.newContext({ viewport: { width: 1400, height: 900 } });
        const page = await ctx.newPage();
        page.on('pageerror', (e) => errors.push(String(e)));
        const bar = (s) => page.locator(`kokbar-bar ${s}`);
        await page.goto(PAGE);
        await page.waitForSelector('kokbar-bar', { timeout: 5000 });
        await until(() => bar('.bar.is-linked').count());

        // 1 — 기록 판 · 모든 곳 · 첫 문의 펼치기 · 더 보기
        await bar('[data-history]').click();
        await bar('[data-h-src=""]').click();
        await until(() => bar('.h-item').count());
        const first = bar('details.h-item').first();
        const id = await first.getAttribute('data-ask-id');
        await first.locator('summary').click();
        check('펼침', await first.evaluate((d) => d.open));
        const before = errors.length;
        await bar('[data-h-more]').click();
        await until(async () => await bar('details.h-item').count() > 30);
        await sleep(300);
        const reopened = await bar(`details.h-item[data-ask-id="${id}"]`).evaluate((d) => d.open).catch(() => false);
        check('더 보기 뒤 펼친 문의 그대로 · 오류 없음', reopened && errors.length === before, { reopened, errors: errors.slice(before) });
        await page.keyboard.press('Escape');

        // 2 — 화면 담기: 5000×3000 화면을 흉내 낸다
        await page.evaluate(() => {
            const c = Object.assign(document.createElement('canvas'), { width: 5000, height: 3000 });
            const g = c.getContext('2d'); g.fillStyle = '#0ea5e9'; g.fillRect(0, 0, 5000, 3000);
            const stream = c.captureStream(10);
            setInterval(() => { g.fillRect(0, 0, 1, 1); }, 50);
            navigator.mediaDevices.getDisplayMedia = async () => stream;
        });
        await bar('[data-ask]').click();
        await bar('[data-shot]').click();
        const dim = await until(() => bar('[data-shots] img').first().evaluate(async (im) => { await im.decode(); return { w: im.naturalWidth, h: im.naturalHeight }; }).catch(() => null), 8000);
        check('화면 담기 사진 → 긴 변 2400', dim && dim.w === 2400 && dim.h === 1440, dim);

        check('페이지 오류 0', errors.length === 0, errors.slice(0, 3));
    } catch (e) {
        check('시험 도중 예외', false, String(e && e.stack || e));
    } finally {
        await browser.close();
        recv.kill(); web.kill();
        await until(async () => ! busyPort(PORT) && ! busyPort(WEB), 3000);
        fs.rmSync(DIR, { recursive: true, force: true });
    }
    const fail = results.filter((r) => ! r.ok).length;
    console.log(`\n${results.length - fail} / ${results.length} 통과`);
    process.exit(fail ? 1 : 0);
})();
