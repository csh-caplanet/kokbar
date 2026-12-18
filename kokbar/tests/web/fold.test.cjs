#!/usr/bin/env node
/* 긴 내 질문 접기 (1.0.48) 브라우저 시험 — 375 · 1440 · 2560 폭.
 *   NODE_PATH=<playwright 가 깔린 node_modules> node tests/web/fold.test.cjs [수신기 포트(8790~8798)] [캡처 폴더]
 * 수신기(포트)와 정적 서버(포트+1)를 이 스크립트가 켜고 끈다. 기록 폴더는 /tmp/kokbar-test-fold (매번 새로).
 * 문의 다섯: 짧은 글 · 30줄 · 한 줄 2,000자(띄어쓰기 없음) · 긴 URL · 이어 묻기(앞선 질문)
 * 잰 것: 기록 판 · 채팅에서 짧은 글은 단추 없음 / 긴 글은 접혀(clientHeight < scrollHeight) 단추 · 펼치기 · 접기 · 키보드(Enter · Space) ·
 *        다시 그려져도(재조회) 펼침 기억 · 가로 넘침(scrollWidth > clientWidth) 0
 */
const { chromium } = require('playwright');
const { spawn, execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const PORT = +(process.argv[2] || 8796), WEB = PORT + 1;
const SHOTS = process.argv[3] || '';
if ( PORT < 8790 || WEB > 8799 ) throw new Error('포트는 8790~8798 (정적 서버는 +1) — 대장 forge 구간');
const ROOT = path.resolve(__dirname, '../..');
const DIR = '/tmp/kokbar-test-fold';
const ORIGIN = `http://127.0.0.1:${WEB}`, ASK = `http://127.0.0.1:${PORT}`;
const PAGE = `${ORIGIN}/demo/v1.html?ask=${encodeURIComponent(ASK)}`;

let bad = 0;
const rows = [];
const check = (name, ok, info) => { if ( ! ok ) bad += 1; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${info !== undefined ? '  — ' + JSON.stringify(info) : ''}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const busyPort = (p) => { try { return !! execSync(`lsof -ti tcp:${p} -sTCP:LISTEN`).toString().trim(); } catch (e) { return false; } };
const until = async (fn, ms = 6000, step = 150) => { const end = Date.now() + ms; let v; while ( Date.now() < end ) { v = await fn(); if ( v ) return v; await sleep(step); } return v; };

const TEXTS = {
    short: '짧은 질문 하나입니다',
    lines30: Array.from({ length: 30 }, (_, i) => `줄 ${i + 1} — 긴 질문의 한 줄입니다`).join('\n'),
    bullets: Array.from({ length: 15 }, (_, i) => `- 불릿 항목 ${i + 1} 입니다`).join('\n'),
    links: Array.from({ length: 14 }, (_, i) => i === 0 ? '첫줄 링크 https://first.example/a' : i === 12 ? '열두번째 링크 https://twelfth.example/b' : `링크 시험 줄 ${i + 1}`).join('\n'),
    long2000: 'ㄱ'.repeat(2000),
    url: '주소 ' + 'https://example.com/' + 'a/'.repeat(400) + 'end.html?x=' + 'y'.repeat(600),
};

(async () => {
    if ( busyPort(PORT) || busyPort(WEB) ) throw new Error(`포트 ${PORT}/${WEB} 를 누가 쓰고 있다`);
    fs.rmSync(DIR, { recursive: true, force: true }); fs.mkdirSync(DIR, { recursive: true });
    if ( SHOTS ) fs.mkdirSync(SHOTS, { recursive: true });
    const web = spawn('python3', ['-m', 'http.server', String(WEB), '--bind', '127.0.0.1', '-d', ROOT], { stdio: 'ignore' });
    const recv = spawn(path.join(ROOT, 'bin/kokbar'), ['serve', String(PORT), '--mode', 'continuous', '--dir', DIR, '--forge-dir', 'off', '--allow-origin', ORIGIN, '--project', 'kokbar-demo'], { stdio: ['ignore', 'pipe', 'pipe'] });
    await until(async () => { try { return (await fetch(ASK + '/ping')).ok; } catch (e) { return false; } }, 5000);
    await until(async () => { try { return (await fetch(ORIGIN + '/demo/v1.html')).ok; } catch (e) { return false; } }, 5000);
    const browser = await chromium.launch();
    const errors = [];
    try {
        for ( const W of [375, 1440, 2560] ) {
            const ctx = await browser.newContext({ viewport: { width: W, height: W === 375 ? 800 : 1000 } });
            const page = await ctx.newPage();
            page.on('pageerror', (e) => errors.push(String(e)));
            const bar = (s, o) => page.locator(`kokbar-bar ${s}`, o);
            const layer = (s, o) => page.locator(`kokbar-layer ${s}`, o);
            await page.goto(PAGE);
            await page.waitForSelector('kokbar-bar', { timeout: 5000 });
            await until(() => bar('.bar.is-linked').count());
            const tag = `${W} `;
            if ( W === 375 ) await page.evaluate(() => { document.querySelector('kokbar-bar').shadowRoot.querySelector('.badge')?.click(); });
            // 문의 심기 — 처음 한 번만(수신기 자료는 폭마다 같다)
            const post = (text) => page.evaluate(async ([a, t]) => (await fetch(a + '/ask', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ text: t, url: location.href, kind: '요청' }) })).status, [ASK, `[로컬 화면 문의]\n화면: 시험\n요청: ${text}`]);
            if ( W === 375 ) {
                for ( const k of ['short', 'lines30', 'bullets', 'links', 'long2000', 'url'] ) check('문의 보내기 ' + k, await post(TEXTS[k]) === 200);
            }
            await sleep(500);
            // ── 기록 판
            await bar('[data-history]').click();
            await bar('[data-h-src=""]').click();
            await until(async () => await bar('details.h-item').count() >= 6, 8000);
            const n = await bar('details.h-item').count();
            check(tag + '기록 문의 6건', n >= 6, n);
            for ( let i = 0; i < n; i++ ) { const d = bar('details.h-item').nth(i); if ( ! await d.evaluate((e) => e.open) ) await d.locator('summary').click(); }
            await sleep(500);
            const info = await bar('details.h-item').evaluateAll((ds) => ds.map((d) => { const q = d.querySelector('.kq'); const b = q?.querySelector('[data-kq-btn]'), body = q?.querySelector('.kq-body');
                return { req: (d.querySelector('.h-req')?.textContent || '').slice(0, 12), has: !! q, btnVisible: !! b && ! b.hidden && b.offsetParent !== null, clipped: body ? body.scrollHeight > body.clientHeight + 1 : null, h: body?.clientHeight }; }));
            const by = (pre) => info.find((x) => x.req.startsWith(pre));
            const sh = by('짧은 질문'), l30 = by('줄 1 —'), l2k = by('ㄱㄱㄱ'), url = by('주소 https'), bul = by('불릿 항목');
            check(tag + '기록 짧은 글 — 접는 칸은 있어도 단추 없음 · 안 잘림', sh && sh.has && ! sh.btnVisible && sh.clipped === false, sh);
            check(tag + '기록 30줄 · 글머리 15줄 · 2000자 · URL — 접혀 있고 단추 보임', [l30, l2k, url, bul].every((x) => x && x.has && x.btnVisible && x.clipped), { l30, l2k, url, bul });
            const item = (pre) => bar('details.h-item', { hasText: pre }).first();
            const kqOf = (pre) => item(pre).locator('.kq').first();
            for ( const [name, pre] of [['30줄', '줄 1 —'], ['2000자', 'ㄱㄱㄱ'], ['URL', '주소 https'], ['글머리', '불릿 항목']] ) {
                const q = kqOf(pre), btn = q.locator('[data-kq-btn]'), body = q.locator('.kq-body');
                const hClosed = await body.evaluate((e) => e.clientHeight);
                check(`${tag}기록 ${name} 접힘 aria-expanded=false`, await btn.getAttribute('aria-expanded') === 'false' && ! await q.evaluate((e) => e.classList.contains('is-open')));
                await btn.click();
                const o = await body.evaluate((e) => ({ c: e.clientHeight, s: e.scrollHeight }));
                check(`${tag}기록 ${name} 펼침 — 전문 높이 · aria-expanded=true`, await btn.getAttribute('aria-expanded') === 'true' && o.c > hClosed && o.s <= o.c + 1, { hClosed, o });
                await btn.click();
                check(`${tag}기록 ${name} 다시 접힘`, await btn.getAttribute('aria-expanded') === 'false' && await body.evaluate((e) => e.clientHeight) === hClosed);
            }
            // 키보드 — Tab 으로 닿는 단추에서 Enter · Space
            {
                const q = kqOf('줄 1 —'), btn = q.locator('[data-kq-btn]');
                await btn.focus(); await page.keyboard.press('Enter');
                const a = await btn.getAttribute('aria-expanded');
                await page.keyboard.press('Space');
                const b2 = await btn.getAttribute('aria-expanded');
                check(tag + '기록 키보드 Enter 펼침 · Space 접힘 · 포커스 단추에 남음', a === 'true' && b2 === 'false' && await btn.evaluate((e) => e.getRootNode().activeElement === e), { a, b2 });
                // 펼침 기억 — 다시 그려져도(목록 재조회) 유지
                await btn.click();
                await bar('[data-history]').click(); await sleep(300); await bar('[data-history]').click();
                await until(async () => await bar('details.h-item').count() >= 4, 6000);
                const it2 = item('줄 1 —');
                if ( ! await it2.evaluate((e) => e.open) ) await it2.locator('summary').click();
                await sleep(400);
                const mem = await kqOf('줄 1 —').evaluate((e) => [e.className, e.dataset.kq, e.querySelector('[data-kq-btn]').getAttribute('aria-expanded')]);
                check(tag + '기록 펼침 기억 — 판을 닫았다 열어도 유지', mem[0].includes('is-open'), mem);
                await kqOf('줄 1 —').locator('[data-kq-btn]').click();
            }
            // 접힌 URL 의 링크는 Tab 이 안 간다(tabindex -1) · 펼치면 간다
            {
                const it3 = item('주소 https'); if ( ! await it3.evaluate((e) => e.open) ) await it3.locator('summary').click();
                const q = kqOf('주소 https'), a = q.locator('.kq-body a').first();
                const t1 = await a.getAttribute('tabindex');
                await q.locator('[data-kq-btn]').click();
                const t2 = await a.getAttribute('tabindex');
                await q.locator('[data-kq-btn]').click();
                check(tag + '접힌 동안 링크 tabindex=-1 · 펼치면 없음', t1 === '-1' && t2 === null, { t1, t2 });
            }
            {
                const it4 = item('첫줄 링크'); if ( ! await it4.evaluate((e) => e.open) ) await it4.locator('summary').click();
                const as = it4.locator('.kq-body a');
                const first = await as.first().getAttribute('tabindex'), last = await as.last().getAttribute('tabindex');
                check(tag + '접힌 본문 — 보이는 첫 링크는 Tab 가능 · 잘린 12번째 링크는 건너뜀', await as.count() === 2 && first === null && last === '-1', { first, last });
            }
            // 가로 넘침
            const ov = await bar('.history').evaluate((h) => { const bad = []; for ( const e of h.querySelectorAll('.history, .h-list, .h-item, .h-body, .h-req, .kq, .kq-body, .kq-btn') ) if ( e.scrollWidth > e.clientWidth + 1 ) bad.push(e.className + ':' + e.scrollWidth + '>' + e.clientWidth); return bad; });
            check(tag + '기록 가로 넘침 0', ov.length === 0, ov.slice(0, 4));
            if ( SHOTS ) await page.screenshot({ path: path.join(SHOTS, `history-${W}-closed.png`) });
            const btn30 = kqOf('줄 1 —').locator('[data-kq-btn]'); await btn30.click();
            if ( SHOTS ) await page.screenshot({ path: path.join(SHOTS, `history-${W}-open.png`) });
            await btn30.click();
            if ( W === 375 ) { const bb = await btn30.boundingBox(); check(tag + '단추 터치 높이 44px 이상', bb && bb.height >= 43.5, bb); }
            await page.keyboard.press('Escape');

            // ── 채팅
            if ( ! await page.locator('kokbar-bar [data-more]').isVisible() ) { await page.locator('kokbar-bar .badge').click(); await sleep(250); }
            await page.locator('kokbar-bar [data-more]').click(); await page.locator('kokbar-bar .more-menu .is-chat').click();
            await until(() => layer('.kbc-row.me').count(), 6000);
            await sleep(400);
            const ci = await layer('.kbc-row.me').evaluateAll((rs) => rs.map((r) => { const q = r.querySelector('.kq'), b = q?.querySelector('[data-kq-btn]'), body = q?.querySelector('.kq-body');
                return { t: (body?.textContent || r.textContent || '').trim().slice(0, 8), has: !! q, btnVisible: !! b && ! b.hidden && b.offsetParent !== null, clipped: body ? body.scrollHeight > body.clientHeight + 1 : null }; }));
            const cby = (pre) => ci.find((x) => x.t.startsWith(pre));
            check(tag + '채팅 짧은 글 단추 없음', cby('짧은 질문') && ! cby('짧은 질문').btnVisible && cby('짧은 질문').clipped === false, ci);
            check(tag + '채팅 30줄 · 2000자 · URL 접힘 + 단추', [cby('줄 1 —'), cby('ㄱㄱㄱ'), cby('주소 http')].every((x) => x && x.btnVisible && x.clipped), ci);
            const crow = layer('.kbc-row.me', { hasText: '줄 1 —' }).first(), cbtn = crow.locator('[data-kq-btn]'), cbody = crow.locator('.kq-body');
            const ch0 = await cbody.evaluate((e) => e.clientHeight);
            await cbtn.click();
            const ch1 = await cbody.evaluate((e) => ({ c: e.clientHeight, s: e.scrollHeight }));
            check(tag + '채팅 펼침 · 접기', ch1.c > ch0 && ch1.s <= ch1.c + 1 && await cbtn.getAttribute('aria-expanded') === 'true', { ch0, ch1 });
            if ( SHOTS ) await page.screenshot({ path: path.join(SHOTS, `chat-${W}-open.png`) });
            // 키보드로 펼친 채 새 답 · 새 문의가 와서 채팅이 다시 그려져도 펼침과 포커스가 남는다
            await cbtn.focus();   // 지금 펼쳐진 상태
            const rowsBefore = await layer('.kbc-row.me').count();
            await post('채팅 다시 그리기 ' + W);
            await until(async () => await layer('.kbc-row.me').count() > rowsBefore, 8000);
            await sleep(600);
            const foc = await page.evaluate(() => { const r = document.querySelector('kokbar-layer').shadowRoot, a = r.activeElement; const q = a?.closest?.('.kq'); return { tag: a?.tagName || '', open: q?.classList.contains('is-open'), key: q?.dataset.kq || '' }; });
            check(tag + '채팅 다시 그려져도 펼침 · 단추 포커스 유지', foc.tag === 'BUTTON' && foc.open === true && /^c\|/.test(foc.key), foc);
            // 단추에서 blur 한 뒤 다시 그려지면 포커스를 되가져가지 않는다
            await cbtn.evaluate((e) => e.blur());
            await sleep(100);
            const rb2 = await layer('.kbc-row.me').count();
            await post('채팅 blur 뒤 ' + W);
            await until(async () => await layer('.kbc-row.me').count() > rb2, 8000);
            await sleep(600);
            const foc2 = await page.evaluate(() => { const a = document.querySelector('kokbar-layer').shadowRoot.activeElement; return a?.tagName || ''; });
            check(tag + '채팅 blur 뒤 다시 그려져도 포커스 안 뺏음', foc2 !== 'BUTTON', foc2);
            await cbtn.click();
            check(tag + '채팅 다시 접힘', await cbody.evaluate((e) => e.clientHeight) === ch0);
            if ( SHOTS ) await page.screenshot({ path: path.join(SHOTS, `chat-${W}-closed.png`) });
            const cov = await layer('.kbc').evaluate((h) => { const bad = []; for ( const e of h.querySelectorAll('.kbc, .kbc-log, .kbc-row, .kq, .kq-body') ) if ( e.scrollWidth > e.clientWidth + 1 ) bad.push(e.className + ':' + e.scrollWidth + '>' + e.clientWidth); return bad; });
            check(tag + '채팅 가로 넘침 0', cov.length === 0, cov.slice(0, 4));
            await ctx.close();
        }
        check('페이지 오류 0', errors.length === 0, errors.slice(0, 3));
    } catch (e) {
        check("시험 도중 예외", false, String(e && e.stack || e).replace(/\u001b\[\d+m/g, ""));
    } finally {
        await browser.close();
        recv.kill(); web.kill();
        await until(async () => ! busyPort(PORT) && ! busyPort(WEB), 3000);
        fs.rmSync(DIR, { recursive: true, force: true });
    }
    console.log(bad ? `FAILED (${bad})` : 'OK');
    process.exit(bad ? 1 : 0);
})();
