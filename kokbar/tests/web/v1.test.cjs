#!/usr/bin/env node
/* 콕바 1.0 브라우저 시험 — demo/v1.html 을 시험 수신기와 함께 띄워 Playwright 로 눌러 본다.
 *   NODE_PATH=<playwright 가 깔린 node_modules> node tests/web/v1.test.cjs [수신기 포트(8790~8799)]
 * 수신기(serve_ask.py)와 정적 서버(포트+1)를 이 스크립트가 켜고 끈다. 기록 폴더는 /tmp/kokbar-test-v1 (매번 새로).
 * 실제 수신기(9999 · 8889)와 그 기록 폴더는 건드리지 않는다.
 */
const { chromium } = require('playwright');
const { spawn, execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const PORT = +(process.argv[2] || 8790), WEB = PORT + 1;
if ( PORT < 8790 || WEB > 8799 ) throw new Error('포트는 8790~8798');
const ROOT = path.resolve(__dirname, '../..');
const DIR = '/tmp/kokbar-test-v1', SHOTS = DIR + '-shots', ALSO = DIR + '-also';   // ALSO = --also 로 섞는 다른 수신기의 기록
const RECV = path.join(ROOT, 'bin/kokbar');   // 새 수신기 (통합 시험)
const ORIGIN = `http://127.0.0.1:${WEB}`, ASK = `http://127.0.0.1:${PORT}`;
const PAGE = `${ORIGIN}/demo/v1.html?ask=${encodeURIComponent(ASK)}`;

const results = [];
const check = (name, ok, info) => { results.push({ name, ok: !! ok, info }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${info !== undefined ? '  — ' + (typeof info === 'string' ? info : JSON.stringify(info)) : ''}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const busyPort = (p) => { try { return !! execSync(`lsof -ti tcp:${p} -sTCP:LISTEN`).toString().trim(); } catch (e) { return false; } };
const until = async (fn, ms = 6000, step = 150) => { const end = Date.now() + ms; let v; while ( Date.now() < end ) { v = await fn(); if ( v ) return v; await sleep(step); } return v; };

let recv = null, web = null;
const startRecv = async () => {
    recv = spawn(RECV, ['serve', String(PORT), '--mode', 'continuous', '--dir', DIR, '--allow-origin', ORIGIN, '--project', 'kokbar-demo', '--also', 'other=' + ALSO, '--forge-dir', 'off'], { stdio: ['ignore', 'pipe', 'pipe'] });
    await until(async () => { try { return (await fetch(ASK + '/ping')).ok; } catch (e) { return false; } }, 5000);
};
const stopRecv = async () => { if ( recv ) { recv.kill(); recv = null; } await until(async () => ! busyPort(PORT), 3000); };
const asksMd = () => { try { return fs.readFileSync(path.join(DIR, 'asks.md'), 'utf8'); } catch (e) { return ''; } };
const note = (ask, kind, text, dir) => fs.appendFileSync(path.join(dir || DIR, 'notes.jsonl'), JSON.stringify({ id: Math.random().toString(16).slice(2, 10), ts: new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace('T', ' '), kind, ask, text }) + '\n');

(async () => {
    if ( busyPort(PORT) || busyPort(WEB) ) throw new Error(`포트 ${PORT}/${WEB} 를 누가 쓰고 있다`);
    fs.rmSync(DIR, { recursive: true, force: true }); fs.mkdirSync(DIR, { recursive: true }); fs.rmSync(ALSO, { recursive: true, force: true }); fs.mkdirSync(ALSO, { recursive: true }); fs.mkdirSync(SHOTS, { recursive: true });
    web = spawn('python3', ['-m', 'http.server', String(WEB), '--bind', '127.0.0.1', '-d', ROOT], { stdio: 'ignore' });
    await startRecv();

    const browser = await chromium.launch();
    const ctx = await browser.newContext({ viewport: { width: 1400, height: 900 } });
    await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: ORIGIN });
    const page = await ctx.newPage();
    const errors = [];
    let recvOff = false;   // 수신기를 일부러 끈 동안의 연결 거부는 셈하지 않는다
    page.on('console', (m) => { if ( m.type() === 'error' && ! (recvOff && /ERR_CONNECTION_REFUSED/.test(m.text())) ) errors.push(m.text()); });
    page.on('pageerror', (e) => errors.push(String(e)));
    page.on('download', () => {});
    const bar = (s) => page.locator(`kokbar-bar ${s}`);
    const layer = (s) => page.locator(`kokbar-layer ${s}`);
    // 1.0.49 — 복사 · 화면 표시 · 채팅은 ⋯ 메뉴 안 (좁은 화면이면 접힌 콕바 단추부터 펼친다)
    const menuClick = async (sel) => { if ( ! await page.locator('kokbar-bar [data-more]').isVisible() ) { await page.locator('kokbar-bar .badge').click(); await sleep(250); } if ( ! await page.locator('kokbar-bar .more-menu').isVisible() ) await page.locator('kokbar-bar [data-more]').click(); await page.locator(`kokbar-bar .more-menu ${sel}`).click(); };
    const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    const clip = () => page.evaluate(() => navigator.clipboard.readText());

    try {
        await page.goto(PAGE);
        await page.waitForSelector('kokbar-bar', { timeout: 5000 });
        check('막대 뜸 (한 개)', await page.locator('kokbar-bar').count() === 1 && await page.locator('kokbar-layer').count() === 1);
        check('수신기 연결 표시 (is-linked)', await until(() => bar('.bar.is-linked').count()));
        check('버전', await page.evaluate(() => window.Kokbar.version), await page.evaluate(() => window.Kokbar.version));

        // 중복 mount — 같은 스크립트를 한 번 더 붙여도 하나
        await page.evaluate(() => { const s = document.createElement('script'); s.src = '../build/kokbar.js'; Object.assign(s.dataset, { enabled: 'true', project: 'kokbar-demo', askUrl: 'http://127.0.0.1:1' }); document.head.append(s); });
        await sleep(500);
        check('중복 태그 — 막대 하나 · 첫 설정 유지', await page.locator('kokbar-bar').count() === 1 && await page.evaluate(() => window.Kokbar.get().config.askUrl) === ASK);

        // 짚기 2곳
        await bar('[data-pick]').click();
        check('짚기 시작 — 커서 · 안내', await page.evaluate(() => document.documentElement.classList.contains('kokbar-picking')) && await layer('.pick-tag').count() === 1);
        await page.locator('td', { hasText: '김하나' }).click();
        await page.locator('input[name=who]').click();
        check('짚은 표시 2개', await layer('.pin-mark').count() === 2);
        await page.keyboard.press('Escape');
        check('Esc → 문의 칸 열림 · 짚은 곳 2', await bar('.pop').isVisible() && await bar('.pin').count() === 2, await bar('.pin').allInnerTexts());

        // 이미지 붙여넣기
        await page.evaluate(async () => {
            const c = Object.assign(document.createElement('canvas'), { width: 120, height: 80 });
            const g = c.getContext('2d'); g.fillStyle = '#f59e0b'; g.fillRect(0, 0, 120, 80);
            const blob = await new Promise((r) => c.toBlob(r, 'image/png'));
            const dt = new DataTransfer(); dt.items.add(new File([blob], 'x.png', { type: 'image/png' }));
            document.querySelector('kokbar-bar').shadowRoot.querySelector('.pop textarea').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, composed: true }));
        });
        check('이미지 붙여넣기 → 사진 1장', await until(() => bar('.shot').count()) === 1);
        await page.evaluate(async () => {
            const c = Object.assign(document.createElement('canvas'), { width: 60, height: 60 });
            const blob = await new Promise((r) => c.toBlob(r, 'image/png'));
            const dt = new DataTransfer(); dt.items.add(new File([blob], 'y.png', { type: 'image/png' }));
            const pop = document.querySelector('kokbar-bar').shadowRoot.querySelector('.pop');
            pop.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true, composed: true }));
            pop.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true, composed: true }));
        });
        check('끌어놓기 → 사진 2장', await until(async () => await bar('.shot').count() === 2));
        await bar('.shot').last().click();
        check('사진 눌러 빼기 → 1장', await bar('.shot').count() === 1);

        // 종류 — 글로 추정, 칩으로 고정
        await bar('.pop textarea').fill('주문자 칸 글자가 잘리나?');
        check('종류 추정 (질문)', await bar('.pop [data-kind="질문"][aria-checked="true"]').count() === 1);
        for ( const kd of ['업무', '요청', '질문'] )   // 1.0.38 부터 종류 칩은 요청 · 질문 · 업무(기타 없음 — CHANGELOG 1.0.38 1절)
        { await bar(`.pop [data-kind="${kd}"]`).click(); }
        check('종류 칩 3가지 · 「답변」 없음', await bar('.pop [data-kind]').count() === 3 && await bar('.pop [data-kind="답변"]').count() === 0 && await bar('[data-h-kind="답변"]').count() === 0);
        check('종류 칩 누름 · 마지막 고정', await bar('.pop [data-kind][aria-checked="true"]').getAttribute('data-kind') === '질문');
        await page.screenshot({ path: SHOTS + '/1-ask-1400.png' });

        // 보내기 → asks.md
        await bar('[data-send]').click();
        const md1 = await until(() => asksMd().includes('주문자 칸 글자가 잘리나?') && asksMd());
        check('보내기 → asks.md 한 건', !! md1);
        check('asks.md 양식 — 짚은 곳 2 · 종류 질문 · 사진 · 화면', /짚은 곳 \(2\)/.test(md1) && /종류: 질문/.test(md1) && /화면 사진:/.test(md1) && /화면: 주문 목록 \(시험\)/.test(md1));
        check('보낸 뒤 문의 칸 닫힘 · 짚은 표시 지움', ! await bar('.pop').isVisible() && await layer('.pin-mark').count() === 0);
        check('처리 중 표시', await until(() => page.evaluate(() => window.KokbarSent.state === 'busy')) && await bar('[data-label]').innerText() === '처리 중');

        // --also — 다른 수신기에 내 문의와 같은 id 의 문의 · 완료 답이 있어도 내 것에 붙지 않는다
        const myId = await until(() => page.evaluate(() => window.KokbarChat.rows().find((r) => r.who === 'me' && ! r.src)?.id));
        const hm = asksMd().match(/^- \[ \] (\S+ \S+) · /m)[1];
        fs.writeFileSync(path.join(ALSO, 'asks.md'), `\n- [ ] ${hm} · ${myId}\n    [로컬 화면 문의]\n    화면: 다른 화면\n    종류: 요청\n    요청: 다른 수신기 문의\n`);
        note(myId, '완료', '다른 쪽 답', ALSO);
        await until(() => layer('.kbc-row.ai', { hasText: '다른 쪽 답' }).count(), 8000);
        const also = await page.evaluate((id) => { const rows = window.KokbarChat.rows();
            return { state: window.KokbarSent.state, mine: rows.find((r) => r.who === 'me' && ! r.src && r.id === id), other: rows.find((r) => r.who === 'me' && r.src === 'other'), ai: rows.find((r) => r.text === '다른 쪽 답') }; }, myId);
        const myTag = await layer('.kbc-row.me:not(:has(.kbc-src))', { hasText: '주문자 칸 글자가' }).locator('.kbc-tag').nth(1).innerText();
        await bar('[data-history]').click();
        await bar('[data-h-src=""]').click();   // --also 기록은 다른 출처라 「모든 곳」 에서 본다 (1.0.12) — 이 브라우저에 기억되어 아래 「기록」 시험도 같다
        await until(() => bar('.h-item[data-src="other"]').count());
        const histNotes = await page.evaluate((id) => { const r = document.querySelector('kokbar-bar').shadowRoot;
            const mine = r.querySelector(`.h-item[data-ask-id="${id}"]:not([data-src])`), other = r.querySelector(`.h-item[data-ask-id="${id}"][data-src="other"]`);
            return { mine: mine?.querySelector('[data-notes]').textContent || '', other: other?.querySelector('[data-notes]').textContent || '' }; }, myId);
        await page.keyboard.press('Escape');
        check('--also 같은 id 답이 내 문의에 안 붙음', also.state === 'busy' && also.other && also.ai?.src === 'other' && ! also.mine.ended && myTag !== '처리함'
            && ! histNotes.mine.includes('다른 쪽 답') && histNotes.other.includes('다른 쪽 답'), { state: also.state, myTag, histNotes, other: !! also.other, aiSrc: also.ai?.src, mineEnded: also.mine?.ended });

        // 나머지 종류 2가지 (API 로 칸을 채우고 칩을 눌러 보낸다)
        for ( const kd of ['요청', '업무'] ) {   // 기타 → 업무 (1.0.38)
            await page.evaluate((t) => window.Kokbar.get().setDraft(t), `종류 시험 ${kd}`);
            await bar(`.pop [data-kind="${kd}"]`).click();
            await bar('[data-send]').click();
            await until(() => asksMd().includes(`종류 시험 ${kd}`));
        }
        const md = asksMd();
        check('종류 3가지 모두 기록', ['질문', '요청', '업무'].every((kd) => md.includes('종류: ' + kd)), (md.match(/종류: \S+/g) || []));

        // 기록
        await bar('[data-history]').click();
        await until(() => bar('.h-item').count());
        check('기록 보임 (내 것 3 + --also 1)', await bar('.h-item:not([data-src])').count() === 3 && await bar('.h-item[data-src="other"]').count() === 1, await bar('[data-h-count]').innerText());
        const first = bar('.h-item:not([data-src])').filter({ hasText: '주문자 칸' });
        await first.locator(':scope > summary').click();
        check('기록 사진 (/shot/) 불러옴', await until(() => first.locator('img.h-shot').evaluate((i) => i.complete && i.naturalWidth > 0)));
        const id1 = await first.getAttribute('data-ask-id');

        // 채팅 — 세션의 말(notes.jsonl) → 처리 중 → 답 옴
        await page.keyboard.press('Escape');
        note(id1, '진행', '보고 있다 — 주문자 칸 폭을 잰다');
        await menuClick('.is-chat');
        check('채팅 답 보임 (진행)', await until(() => layer('.kbc-row.ai', { hasText: '주문자 칸 폭' }).count()));
        check('답 와도 완료 전이면 처리 중', await page.evaluate(() => window.KokbarSent.state) === 'busy');
        // 나머지 3건도 완료로
        const ids = await page.evaluate(async (a) => (await (await fetch(a + '/history?limit=10')).json()).items.map((x) => x.id), ASK).catch(() => []);
        const hist = await page.evaluate(() => window.KokbarChat.rows().filter((r) => r.who === 'me').map((r) => r.id));
        hist.forEach((id) => note(id, '완료', '고쳤다 — ' + id));
        check('답 옴 표시', await until(() => page.evaluate(() => window.KokbarSent.state === 'done')) && await bar('[data-label]').innerText() === '답 옴');
        check('기록에 세션의 말 붙음', await until(async () => { await bar('[data-history]').click(); await sleep(400); const n = await bar('.answer').count(); await page.keyboard.press('Escape'); return n > 0; }));
        await bar('[data-history]').click();
        const item = bar(`.h-item[data-ask-id="${id1}"]:not([data-src])`);
        await until(() => item.count());
        await item.locator(':scope > summary').click();
        // 이어서 묻기 쓰던 글 — 판을 닫았다 열어도 · 새로고침해도 남는다 (1.0.15, csh 콕바 요청 2026-11-06)
        await item.locator('.fu textarea').fill('쓰다 만 글');
        await page.mouse.click(5, 5); await sleep(300);                     // 판 바깥 누름 → 닫힘
        check('이어서 묻기 — 바깥 누르면 판 닫힘', ! await bar('.history').isVisible());
        await bar('[data-history]').click(); await until(() => item.count());
        check('이어서 묻기 — 다시 열면 쓰던 글 그대로 · 펼쳐 둠', await until(async () => (await item.locator('.fu textarea').inputValue()) === '쓰다 만 글' && await item.evaluate((d) => d.open)),
              await item.locator('.fu textarea').inputValue());
        check('이어서 묻기 — 요약 줄에 「쓰던 글」 표시', await item.locator(':scope > summary [data-fu-draft]:not([hidden])').count() === 1);
        await page.reload(); await page.waitForSelector('kokbar-bar'); await until(() => bar('.bar.is-linked').count());
        await bar('[data-history]').click(); await until(() => item.count());
        check('이어서 묻기 — 새로고침해도 쓰던 글 그대로', await until(async () => (await item.locator('.fu textarea').inputValue()) === '쓰다 만 글'));
        await item.locator('.fu textarea').fill('폭은 몇 px 이었나?');
        await item.locator('.fu textarea').press('Enter');
        check('기록에서 이어 묻기 → [이어서 id]', await until(() => asksMd().includes(`[이어서 ${id1}] 폭은 몇 px 이었나?`)));
        check('이어서 묻기 — 보내면 쓰던 글 지움', await until(() => page.evaluate((id) => ! Object.keys(localStorage).some((k) => k.includes('.fu.') && k.endsWith('.' + id)), id1)));
        await page.keyboard.press('Escape');
        // 이어서 묻기 사진 — 클립보드에서 붙여 같이 보낸다 (csh 콕바 요청 2026-11-10)
        const pasteFu = () => page.evaluate(async (id) => {
            const c = Object.assign(document.createElement('canvas'), { width: 90, height: 50 });
            c.getContext('2d').fillRect(0, 0, 90, 50);
            const blob = await new Promise((r) => c.toBlob(r, 'image/png'));
            const dt = new DataTransfer(); dt.items.add(new File([blob], 'fu.png', { type: 'image/png' }));
            document.querySelector('kokbar-bar').shadowRoot.querySelector(`.h-item[data-ask-id="${id}"]:not([data-src]) .fu textarea`).dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, composed: true, cancelable: true }));
        }, id1);
        const fuShot = item.locator('[data-fu-shots] .shot');
        const openFu = async () => { if ( ! await bar('.history').isVisible() ) await bar('[data-history]').click(); await until(() => item.count()); if ( ! await item.evaluate((d) => d.open) ) await item.locator(':scope > summary').click(); };
        await openFu();
        await pasteFu();
        check('이어서 묻기 사진 — 붙이면 그 칸에 1장', await until(async () => await fuShot.count() === 1));
        check('이어서 묻기 사진 — 메인 문의 칸으로 안 감', await bar('[data-shots] .shot').count() === 0);
        await pasteFu();
        check('이어서 묻기 사진 — 또 붙이면 2장', await until(async () => await fuShot.count() === 2));
        await fuShot.last().click();
        check('이어서 묻기 사진 — 눌러 빼면 1장', await until(async () => await fuShot.count() === 1));
        await page.mouse.click(5, 5); await sleep(700);
        await bar('[data-history]').click(); await until(() => item.count());
        check('이어서 묻기 사진 — 닫았다 열어도 남음 · 펼쳐 둠', await until(async () => await fuShot.count() === 1 && await item.evaluate((d) => d.open)));
        check('이어서 묻기 사진 — 요약 줄 「쓰던 글」 표시', await item.locator(':scope > summary [data-fu-draft]:not([hidden])').count() === 1);
        await page.reload(); await page.waitForSelector('kokbar-bar'); await until(() => bar('.bar.is-linked').count());
        await bar('[data-history]').click(); await until(() => item.count());
        check('이어서 묻기 사진 — 새로고침해도 남음', await until(async () => await fuShot.count() === 1));
        await item.locator('.fu textarea').fill('사진 같이 봐줘');
        await item.locator('.fu textarea').press('Enter');
        check('이어서 묻기 사진 — 글과 사진이 같이 감', await until(() => { const m = asksMd(); const at = m.lastIndexOf(`[이어서 ${id1}] 사진 같이 봐줘`); return at >= 0 && m.slice(at).includes('화면 사진:'); }));
        check('이어서 묻기 사진 — 보낸 뒤 칸 비움', await until(async () => await fuShot.count() === 0));
        check('이어서 묻기 사진 — 보낸 뒤 임시 저장 지움', await until(() => page.evaluate((id) => ! Object.keys(localStorage).some((k) => k.includes('.fuimg.') && k.endsWith('.' + id)), id1)));
        await pasteFu();
        await until(async () => await fuShot.count() === 1);
        await item.locator('.fu textarea').press('Enter');
        check('이어서 묻기 사진 — 글 없이 사진만도 보냄', await until(() => { const m = asksMd(); const at = m.lastIndexOf(`[이어서 ${id1}] (사진 1장)`); return at >= 0 && m.slice(at).includes('화면 사진:'); }));
        await until(async () => await fuShot.count() === 0);
        await page.keyboard.press('Escape');
        // 문의 칸 쓰던 글 — 바깥을 눌러 닫았다 열어도 · 새로고침해도 남는다 (csh 콕바 요청 2026-11-09)
        await bar('[data-ask]').click();
        await bar('.pop textarea').fill('문의 쓰다 만 글');
        await page.mouse.click(5, 5); await sleep(300);
        check('문의 칸 — 바깥 누르면 판 닫힘', ! await bar('.pop').isVisible());
        await bar('[data-ask]').click();
        check('문의 칸 — 다시 열면 쓰던 글 그대로', await bar('.pop textarea').inputValue() === '문의 쓰다 만 글', await bar('.pop textarea').inputValue());
        await page.reload(); await page.waitForSelector('kokbar-bar'); await until(() => bar('.bar.is-linked').count());
        await bar('[data-ask]').click();
        check('문의 칸 — 새로고침해도 쓰던 글 그대로', await until(async () => (await bar('.pop textarea').inputValue()) === '문의 쓰다 만 글'), await bar('.pop textarea').inputValue());
        await bar('.pop textarea').fill('');
        check('문의 칸 — 다 지우면 저장도 지움', await page.evaluate(() => ! Object.keys(localStorage).some((k) => k.endsWith('.ask'))));
        await page.keyboard.press('Escape');
        const fuId = await until(() => page.evaluate(() => window.KokbarChat.rows().find((r) => r.who === 'me' && r.text.startsWith('[이어서'))?.id));
        note(fuId, '완료', '320px 이었다');
        const fuAll = () => page.evaluate(() => window.KokbarChat.rows().filter((r) => r.who === 'me' && r.text.startsWith('[이어서')).map((r) => r.id));
        await until(async () => (await fuAll()).length >= 3);
        (await fuAll()).filter((x) => x !== fuId).forEach((x) => note(x, '완료', '사진 봤다'));   // 사진 시험의 이어 묻기도 답해 둔다
        check('이어 묻기에 답 → 처리 중 풀림', await until(() => page.evaluate(() => window.KokbarSent.state !== 'busy'), 8000));

        // 확인 필요 — 세션이 「진행」 으로 보내도 글이 되묻는 말이면 내 결정을 기다리는 것 (2026-10-28)
        const baseTitle = await page.title();
        await page.evaluate(() => window.Kokbar.get().setDraft('확인 시험 — 버튼 색 바꿔 줘'));
        await bar('[data-send]').click();
        const needId = await until(() => (asksMd().match(/^- \[ \] \S+ \S+ · (\S+)\n(?:    .*\n)*?    요청: 확인 시험/m) || [])[1]);
        note(needId, '진행', '주황으로 바꾸면 다른 단추와 겹칩니다. 이대로 진행할까요?');
        check('확인 필요 — 막대 기록 단추에 숫자', await until(async () => (await bar('[data-history] [data-need]').count()) && (await bar('[data-history] [data-need]').innerText()).trim() === '1', 8000));
        check('확인 필요 — 탭 제목 앞에 표시', await until(async () => (await page.title()).startsWith('(확인 1) ')), await page.title());
        await bar('[data-history]').click();
        await until(() => bar('.h-item').count());
        await bar('[data-h-filter="need"]').click();
        const needRows = await bar('.h-item').evaluateAll((els) => els.map((e) => ({ id: e.dataset.askId, state: e.dataset.state })));
        check('확인 필요 묶음 — 그 문의 하나 · 상태 need', needRows.length === 1 && needRows[0].id === needId && needRows[0].state === 'need', needRows);
        const needIco = await bar(`.h-item[data-ask-id="${needId}"] [data-state-ico]`).evaluate((i) => ({ svg: !! i.querySelector('svg'), label: i.getAttribute('aria-label') }));
        check('상태 아이콘 — SVG · 이름', needIco.svg && /확인/.test(needIco.label || ''), needIco);
        await bar('[data-h-filter=""]').click();
        const allStates = await bar('.h-item').evaluateAll((els) => [...new Set(els.map((e) => e.dataset.state))]);
        check('상태 아이콘 — 상태마다 하나 (need · 완료 등 섞임)', allStates.length >= 2 && allStates.every((s) => ['sent', 'doing', 'need', 'done', 'cancel', 'later'].includes(s)), allStates);
        const icoBg = await bar('.h-item [data-state-ico][data-state]').evaluateAll((els) => Object.fromEntries(els.map((i) => [i.dataset.state, getComputedStyle(i).backgroundColor])));
        check('상태 아이콘 — 상태마다 색이 다름 · 확인 필요는 꽉 찬 색', new Set(Object.values(icoBg)).size === Object.keys(icoBg).length && /^rgb\(/.test(icoBg.need || ''), icoBg);
        await page.screenshot({ path: SHOTS + '/7-states-1400.png' });
        const pg = await bar(`.h-item[data-ask-id="${needId}"] [data-page]`).evaluate((e) => { const b = e.previousElementSibling.getBoundingClientRect(), r = e.getBoundingClientRect(); return { text: e.textContent, below: r.top >= b.bottom - 1, color: getComputedStyle(e).color }; });
        check('어느 페이지 — 제목 아랫줄에 화면 이름 · 경로', pg.below && /주문 목록/.test(pg.text) && /\//.test(pg.text), pg);
        // 문의 번호 — 세션 답에 나오는 id 를 화면에서 찾게 제목 아랫줄에 앞 5글자 (1.0.15)
        const hid = await bar(`.h-item[data-ask-id="${needId}"] [data-h-id]`).evaluate((e) => { const b = e.closest('summary').querySelector('b').getBoundingClientRect(), r = e.getBoundingClientRect(); return { text: e.textContent.trim(), below: r.top >= b.bottom - 1, title: e.title, color: getComputedStyle(e).color } }).catch((e) => ({ err: String(e).slice(0, 80) }));
        check('문의 번호 — 제목 아랫줄에 앞 5글자 · 마우스를 올리면 전체', hid.text === needId.slice(0, 5) && hid.below && (hid.title || '').includes(needId), hid);
        const fuHid = await bar(`.h-item[data-ask-id="${fuId}"] [data-h-id]`).evaluate((e) => e.textContent.trim()).catch(() => '');
        check('이어 묻기 — 원래 문의 번호도 같이', fuHid === `${fuId.slice(0, 5)} ↩ ${id1.slice(0, 5)}`, fuHid);
        const ni = bar(`.h-item[data-ask-id="${needId}"]`);
        await ni.locator(':scope > summary').click();
        await ni.locator('[data-qa] [data-mark="완료"]').click();
        check('확인 필요 — 「완료」 누르면 숫자 · 탭 제목 꺼짐', await until(async () => ! (await bar('[data-history] [data-need]:not([hidden])').count()) && (await page.title()) === baseTitle, 8000), await page.title());
        note(needId, '완료', '그대로 두었다');   // 뒤의 취소 시험이 처리 중 문의 하나만 보게 닫는다
        await until(() => page.evaluate(() => window.KokbarSent.state !== 'busy'), 8000);

        // 기록 판 크기 — 작게 · 보통 · 크게 · 최대, 끌어서도 바꾸고 이 브라우저에 기억한다
        check('기록 판 — 끌어서 크기 바꾸기', await bar('.history').evaluate((h) => getComputedStyle(h).resize) === 'both');
        const w0 = await bar('.history').evaluate((h) => h.getBoundingClientRect().width);
        await bar('[data-h-size="l"]').click();
        const w1 = await bar('.history').evaluate((h) => h.getBoundingClientRect().width);
        check('기록 판 — 「크게」 로 넓어짐', w1 > w0 + 100, { w0, w1 });
        await bar('[data-h-size="max"]').click();
        const mx = await bar('.history').evaluate((h) => { const r = h.getBoundingClientRect(); return { w: r.width, h: r.height, x: r.x }; });
        check('기록 판 — 「최대」 는 화면 거의 전부 · 화면 안', mx.w >= 1400 * 0.9 && mx.x >= 0 && mx.x + mx.w <= 1400, mx);
        await page.reload();
        await page.waitForSelector('kokbar-bar');
        await until(() => bar('.bar.is-linked').count());
        await bar('[data-history]').click();
        check('기록 판 크기 기억 (새로고침 뒤에도 최대)', await bar('[data-h-size="max"][aria-pressed="true"]').count() === 1 && await bar('.history').evaluate((h) => h.getBoundingClientRect().width) >= 1400 * 0.9);
        await bar('[data-h-size="m"]').click();
        await page.keyboard.press('Escape');
        await page.screenshot({ path: SHOTS + '/2-chat-1400.png' });

        // 취소 — 채팅으로 보낸 요청을 취소하면 처리 중이 풀린다
        await page.evaluate(() => window.KokbarChat.setDraft('채팅으로 보낸 요청 — 표 머리 고쳐 줘'));
        check('KokbarChat.draft · setDraft', await page.evaluate(() => window.KokbarChat.draft) === '채팅으로 보낸 요청 — 표 머리 고쳐 줘');
        await layer('.kbc-send').click();
        check('채팅 보내기 → 처리 중', await until(() => page.evaluate(() => window.KokbarSent.state === 'busy')));
        const cancelBtn = layer('.kbc-row.me', { hasText: '표 머리 고쳐' }).locator('.kbc-cancel');
        await until(() => cancelBtn.count());
        await cancelBtn.click();
        check('취소 → asks.md 에 [취소 id]', await until(() => /\[취소 [0-9a-f]{12}\]/.test(asksMd())));
        check('취소 뒤 처리 중 풀림', await until(() => page.evaluate(() => window.KokbarSent.state !== 'busy'), 8000), await page.evaluate(() => window.KokbarSent.state));

        // 전체 복사 — 지금 화면(필터)
        await page.locator('input[name=who]').fill('김');
        await menuClick('[data-copy="all"]');
        const all = await until(async () => { const t = await clip(); return /지금 화면:/.test(t) && t; });
        check('전체 복사 — 지금 화면 · 주소 조건/탭 등', !! all && /제목: 콕바 시험/.test(all), (all || '').split('\n').slice(0, 7).join(' / '));

        // 수신기 끄기 → 끊김 + 클립보드로 보내기
        recvOff = true;
        await stopRecv();
        await page.evaluate(() => window.Kokbar.get().setDraft('수신기 꺼진 뒤 문의'));
        check('수신기 꺼짐 → 끊김 표시', await until(() => bar('.bar.is-unlinked').count(), 5000));
        await page.evaluate(() => navigator.clipboard.writeText(''));
        await bar('[data-send]').click();
        const c2 = await until(async () => { const t = await clip(); return t.includes('수신기 꺼진 뒤 문의') && t; });
        check('끊김일 때 보내기 → 클립보드', !! c2 && /^\[로컬 화면 문의\]/.test(c2));
        check('끊김 동안 asks.md 에 안 들어감', ! asksMd().includes('수신기 꺼진 뒤 문의'));
        await page.screenshot({ path: SHOTS + '/3-unlinked-1400.png' });
        await startRecv();
        check('수신기 다시 켜면 연결 (10초 안)', await until(() => bar('.bar.is-linked').count(), 12000));
        await sleep(3500); recvOff = false;

        check('가로 넘침 0 (1400)', await overflow() === 0, await overflow());

        // 막대 단추 — 전부 아이콘(글자 없음 · SVG · aria-label · data-tip · 28px 이상), 복사는 누르면 ✓ 복사됨
        const icons = () => page.evaluate(() => [...document.querySelector('kokbar-bar').shadowRoot.querySelectorAll('.bar > .btn')].map((b) => { const r = b.getBoundingClientRect();
            return { label: b.getAttribute('aria-label'), tip: b.dataset.tip || '', title: b.title, text: [...b.childNodes].filter((n) => ! n.classList?.contains('kbc-n')).map((n) => n.textContent).join('').trim(), svg: !! b.querySelector('svg'), w: Math.round(r.width), h: Math.round(r.height), shown: r.width > 0 }; }));
        const ic = await icons();
        check('막대 아이콘 단추 (화이트) — 글자 · title 없음 · SVG · 이름표 · 28px 이상', ic.length === 4 && ['기록', '콕 짚기', '문의', '더 보기'].every((w, i) => ic[i].label === w && ic[i].tip.startsWith(w)) && ic.every((x) => ! x.text && ! x.title && x.svg && x.w >= 28 && x.h >= 28), ic);
        await bar('[data-history]').hover();
        const tip = await page.evaluate(() => { const b = document.querySelector('kokbar-bar').shadowRoot.querySelector('[data-history]'), a = getComputedStyle(b, '::after'); return { content: a.content, shown: a.display !== 'none' && a.content !== 'none' }; });
        check('올리면 한글 이름표가 바로 뜸', tip.shown && tip.content.includes('기록'), tip);
        check('주소 복사 단추 없음', await bar('[data-copy="url"]').count() === 0);

        // 다크
        await page.locator('#mode').click();
        await bar('[data-ask]').click();
        const dark = await page.evaluate(() => {
            const h = document.querySelector('kokbar-bar'), pop = h.shadowRoot.querySelector('.pop');
            return { mode: h.dataset.mode, layer: document.querySelector('kokbar-layer').dataset.mode, bg: getComputedStyle(pop).backgroundColor };
        });
        check('다크 따라감', dark.mode === 'dark' && dark.layer === 'dark' && dark.bg === 'rgb(27, 30, 37)', dark);
        const icd = await icons();
        check('복사 아이콘 (다크) 28px 이상 · 보임', icd.every((x) => x.shown && x.w >= 28 && x.h >= 28), icd);
        await page.screenshot({ path: SHOTS + '/4-dark-1400.png' });
        await page.keyboard.press('Escape');
        await page.locator('#mode').click();

        // 375 — 접힌 단추 (채팅은 닫고)
        await page.evaluate(() => window.KokbarChat.close());
        await page.setViewportSize({ width: 375, height: 812 });
        await sleep(300);
        const n1 = await page.evaluate(() => { const h = document.querySelector('kokbar-bar'), r = h.getBoundingClientRect(), cs = getComputedStyle(h);
            const vis = [...h.shadowRoot.querySelectorAll('.bar > .btn')].filter((b) => b.getClientRects().length).length;
            return { pos: cs.position, left: Math.round(r.left), bottom: Math.round(innerHeight - r.bottom), visibleButtons: vis, role: h.shadowRoot.querySelector('.badge').getAttribute('role') }; });
        check('375 — 왼쪽 아래 접힘 · 단추 숨김', n1.pos === 'fixed' && n1.left === 8 && n1.visibleButtons === 0 && n1.role === 'button', n1);
        await bar('.badge').click();
        const n2 = await page.evaluate(() => [...document.querySelector('kokbar-bar').shadowRoot.querySelectorAll('.bar > .btn')].filter((b) => b.getClientRects().length).map((b) => b.getAttribute('aria-label')));
        check('375 — 배지 누르면 기록 · 짚기 · 문의 · ⋯ 펼침', n2.length === 4 && ['콕 짚기', '기록', '더 보기', '문의'].every((w) => n2.some((t) => t.includes(w))), n2);
        const small = await page.evaluate(() => [...document.querySelector('kokbar-bar').shadowRoot.querySelectorAll('.bar > .btn')].map((b) => b.getBoundingClientRect()).filter((r) => r.width && (r.width < 28 || r.height < 28)).length);
        check('375 — 펼친 단추 모두 28px 이상', small === 0, small);
        await bar('[data-history]').click();
        const hb = await until(async () => await bar('.h-item').count() && await bar('.history').boundingBox());
        check('375 — 기록 열림 · 화면 안', hb && hb.x >= 0 && hb.x + hb.width <= 375, hb);
        const ov = await page.evaluate(() => { const r = document.querySelector('kokbar-bar').shadowRoot, b = r.querySelector('.bar').getBoundingClientRect(), h = r.querySelector('.history').getBoundingClientRect(), x = r.querySelector('[data-h-close]').getBoundingClientRect();
            return { histBottom: Math.round(h.bottom), barTop: Math.round(b.top), histTop: Math.round(h.top), closeW: Math.round(x.width), closeH: Math.round(x.height) }; });
        check('375 — 기록 판이 막대를 안 가림 · × 28px 이상', ov.histBottom <= ov.barTop && ov.histTop >= 0 && ov.closeW >= 28 && ov.closeH >= 28, ov);
        await bar('[data-h-close]').click();
        check('375 — × 로 닫힘', ! await bar('.history').isVisible());
        await bar('[data-history]').click();
        await until(() => bar('.history').isVisible());
        await page.evaluate(() => document.querySelector('h1').addEventListener('click', (e) => e.stopPropagation()));   // 누름을 가로채는 화면 흉내
        await page.locator('h1').click({ position: { x: 2, y: 2 } });   // 기록이 많으면 판이 h1 가운데를 덮는다 — 위쪽 끝을 누른다
        check('375 — 판 바깥 누르면 닫힘 (화면이 누름을 가로채도)', ! await bar('.history').isVisible());
        const icn = await icons();
        check('복사 아이콘 (375) 28px 이상', icn.every((x) => x.shown && x.w >= 28 && x.h >= 28), icn);
        await page.screenshot({ path: SHOTS + '/6-narrow-open-375.png' });
        await bar('[data-ask]').click();
        const popBox = await bar('.pop').boundingBox();
        check('375 — 문의 칸 화면 안', popBox && popBox.x >= 0 && popBox.x + popBox.width <= 375, popBox);
        check('가로 넘침 0 (375)', await overflow() === 0, await overflow());
        await page.screenshot({ path: SHOTS + '/5-narrow-375.png' });
        await page.keyboard.press('Escape');
        await page.setViewportSize({ width: 1400, height: 900 });
        check('넓은 화면 — 기록 × 는 그대로 없음', await page.evaluate(() => getComputedStyle(document.querySelector('kokbar-bar').shadowRoot.querySelector('[data-h-close]')).display) === 'none');

        // API — destroy · 다시 mount
        const api = await page.evaluate(async (a) => {
            window.Kokbar.get().destroy();
            const gone = document.querySelectorAll('kokbar-bar, kokbar-layer').length === 0 && ! window.KokbarChat && ! window.KokbarSent;
            const h = window.Kokbar.mount({ askUrl: a, project: 'kokbar-demo', chat: false, context: () => ({ 메뉴: '시험 › 주문' }) });
            const h2 = window.Kokbar.mount({ askUrl: a, project: 'kokbar-demo', chat: false });
            return { gone, one: document.querySelectorAll('kokbar-bar').length === 1, same: window.Kokbar.get() === h2, noChat: ! window.KokbarChat && !! window.KokbarSent, active: h.active };
        }, ASK);
        check('destroy 로 모두 걷힘 · mount 두 번이면 하나', api.gone && api.one && api.same && api.noChat, api);
        // preset — 관리자 앱 preset(*-admin, 필터 줄 — 배포판엔 없어 건너뜀) · atelier(#top 가운데 · /__notes)
        await page.route('**/__notes', (r) => r.fulfill({ contentType: 'application/json', body: '{"ok":true,"notes":[]}' }));   // Atelier 페이지 서버 흉내
        const UA = await page.evaluate(() => Object.keys(window.Kokbar.presets).find((n) => /-admin$/.test(n)) || '');
        const pre = await page.evaluate(async ([a, UA]) => {
            window.Kokbar.mount({ askUrl: a, project: 'kokbar-demo', preset: UA || 'generic', chat: false });
            const ua = ! UA || document.querySelector('kokbar-bar').parentElement === document.body;   // .admin-header 가 없으면 떠 있다
            const slotEl = Object.assign(document.createElement('div'), { id: 'kokbar-slot' });   // #top 보다 문서 뒤에 있어도 먼저 잡아야 한다
            document.querySelector('main').append(slotEl);
            const at = window.Kokbar.mount({ askUrl: a, project: 'kokbar-demo', preset: 'atelier', chat: false });
            const atSlot = document.querySelector('kokbar-bar').parentElement.id;
            return { ua, atSlot, notes: at.config.notesUrl, title: at.config.chatTitle };
        }, [ASK, UA]);
        await menuClick('[data-copy="all"]');
        const atCopy = await until(async () => { const t = await clip(); return /지금 화면/.test(t) && t; });
        check('preset atelier — #kokbar-slot 먼저(문서 순서 아님) · /__notes', pre.ua && pre.atSlot === 'kokbar-slot' && pre.notes === '/__notes' && pre.title === 'Atelier 세션', pre);
        if ( UA ) {
        await page.evaluate(([a, UA]) => window.Kokbar.mount({ askUrl: a, project: 'kokbar-demo', preset: UA, chat: false }), [ASK, UA]);
        await page.evaluate(() => navigator.clipboard.writeText(''));
        await menuClick('[data-copy="all"]');
        const uaCopy = await until(async () => { const t = await clip(); return /필터:/.test(t) && t; });
        check(`preset ${UA} — 전체 복사에 필터 · 표 칸`, !! uaCopy && /필터: 주문자=김/.test(uaCopy) && /표 칸: 번호 \| 주문자/.test(uaCopy), (uaCopy || '').split('\n').filter((l) => /필터|표 칸|목록/.test(l)));
        }
        // 같은 초에 사진 붙은 문의 두 건 — 사진 파일 이름이 겹치지 않아야 한다
        const shotsBefore = fs.readdirSync(path.join(DIR, 'asks')).length;
        const two = await page.evaluate(async (a) => {
            const c = Object.assign(document.createElement('canvas'), { width: 40, height: 40 });
            const img = c.toDataURL('image/jpeg', 0.8);
            const post = (n) => fetch(a + '/ask', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ text: `[로컬 화면 문의]\n화면: 시험\n요청: 같은 초 ${n}`, url: location.href, images: [img], kind: '요청' }) }).then((r) => r.status);
            return Promise.all([post(1), post(2)]);
        }, ASK);
        const md2 = asksMd();
        const paths = ['같은 초 1', '같은 초 2'].map((t) => { const i = md2.indexOf('요청: ' + t); return (md2.slice(i).match(/\n\s+(\/\S+\.jpg)/) || [])[1]; });
        const files = fs.readdirSync(path.join(DIR, 'asks')).length - shotsBefore;
        check('같은 초 사진 2장 — 이름 안 겹침 · 파일 2개', two.every((x) => x === 200) && files === 2 && paths[0] && paths[1] && paths[0] !== paths[1], { two, files, paths });

        // 운영 도메인 — data-hosts 로 넓혀도 안 그린다 (요청은 page.route 가 받아 밖으로 안 나간다)
        const prod = await ctx.newPage();
        prod.on('pageerror', (e) => errors.push(String(e)));
        const js = fs.readFileSync(path.join(ROOT, 'build/kokbar.js'), 'utf8');
        await prod.route('http://uttu.me/**', (r) => r.request().url().endsWith('/kokbar.js')
            ? r.fulfill({ contentType: 'text/javascript; charset=utf-8', body: js })
            : r.fulfill({ contentType: 'text/html; charset=utf-8', body: `<!doctype html><title>운영</title><body><p>운영</p><script src="/kokbar.js" data-enabled="true" data-project="kokbar-demo" data-ask-url="${ASK}" data-hosts="uttu.me,localhost"></script></body>` }));
        await prod.goto('http://uttu.me/admin');
        await sleep(500);
        const pr = await prod.evaluate(() => ({ hosts: document.querySelectorAll('[data-kokbar]').length, reason: window.Kokbar.reason, active: window.Kokbar.active, api: window.Kokbar.mount({ hosts: ['uttu.me'] }).reason }));
        check('운영 도메인 + data-hosts 넓히기 → 안 그림', pr.hosts === 0 && pr.reason === 'host' && pr.active === false && pr.api === 'host', pr);
        await prod.close();
        const legacy = await page.evaluate(() => ({ active: window.Kokbar.active, config: !! window.Kokbar.config, self: typeof window.KokbarSent.self }));
        check('옛 전역 별칭 Kokbar.active · config · KokbarSent.self', legacy.active === true && legacy.config && legacy.self === 'function', legacy);

        const prodLike = await page.evaluate(() => window.Kokbar.mount({ hosts: ['example.com'] }).reason);
        check('허용 호스트 밖이면 안 그림', prodLike === 'host' && await page.locator('kokbar-bar').count() === 0, prodLike);

        // 출처 (1.0.12) — 다른 워크트리(포트 15999)에서 온 문의는 「이 화면」 에서 빠지고, 확인 필요 숫자 = 「확인 필요」 탭의 줄 수.
        //   이 화면의 오래된 확인 필요 문의를 처리한 문의 31건 뒤(최근 30건 밖)에 둔다 — 숫자는 1 인데 목록이 비던 고장(2026-10-28)
        await page.evaluate(() => localStorage.removeItem('kokbar:history-source'));   // 처음 쓰는 브라우저처럼 — 기본은 「이 화면」
        await page.setViewportSize({ width: 1400, height: 900 }); await page.goto(PAGE); await until(() => bar('.bar.is-linked').count());
        const nowAt = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16).replace('T', ' ');
        const otherId = 'eeeeeeeeee01', oldId = 'eeeeeeeeee02';
        let seedMd = `\n- [ ] 2026-01-01 09:00 · ${oldId}\n    화면: 오래된\n    주소: ${ORIGIN}/demo/v1.html\n    종류: 요청\n    요청: 오래된 확인 시험\n`;
        for ( let i = 0; i < 31; i++ ) seedMd += `\n- [x] 2026-01-02 10:${String(i).padStart(2, '0')} · ffffffff${String(i).padStart(4, '0')}\n    화면: 채움\n    주소: ${ORIGIN}/demo/v1.html\n    종류: 요청\n    요청: 채움 ${i}\n    결과: 끝\n`;
        seedMd += `\n- [ ] ${nowAt} · ${otherId}\n    화면: 다른 워크트리\n    주소: http://localhost:15999/x\n    종류: 질문\n    출처: other-wt · localhost:15999\n    요청: 다른 곳 확인 시험\n`;
        fs.appendFileSync(path.join(DIR, 'asks.md'), seedMd);
        note(oldId, '질문', '이쪽으로 할까요?'); note(otherId, '질문', '저쪽으로 할까요?');
        const needN = () => bar('[data-history] [data-need]:not([hidden])').count().then(async (c) => c ? (await bar('[data-history] [data-need]').innerText()).trim() : '0');
        check('출처 — 확인 필요 숫자는 이 화면 것만 (1)', await until(async () => await needN() === '1', 12000), await needN());
        await bar('[data-history]').click();
        await until(() => bar('.h-item').count());
        const s1 = await bar('.h-item').evaluateAll((els) => els.map((e) => ({ id: e.dataset.askId, tag: e.querySelector('[data-src-tag]')?.textContent, here: e.querySelector('[data-src-tag]')?.classList.contains('is-here') })));
        check('출처 — 기본 「이 화면」 · 다른 워크트리 문의 안 보임 · 모든 줄에 출처 표시(이 화면 강조)',
            await bar('[data-h-src="here"].is-on').count() === 1 && ! s1.some((x) => x.id === otherId) && s1.length > 0 && s1.every((x) => x.tag && x.here), s1.slice(0, 3));
        check('출처 — 「모든 곳」 탭에 다른 화면 확인 필요 표시', /1/.test(await bar('[data-other-need]').innerText()));
        await bar('[data-h-filter="need"]').click();
        const nr1 = await bar('.h-item').evaluateAll((els) => els.map((e) => e.dataset.askId));
        check('확인 필요 탭 — 최근 30건 밖의 것도 보임 · 숫자와 같음', nr1.length === 1 && nr1[0] === oldId, nr1);
        await bar('[data-h-src=""]').click();
        await until(async () => (await bar('.h-item').count()) === 2);
        const nr2 = await bar('.h-item').evaluateAll((els) => els.map((e) => ({ id: e.dataset.askId, tag: e.querySelector('[data-src-tag]')?.textContent, here: e.querySelector('[data-src-tag]')?.classList.contains('is-here') })));
        check('출처 — 「모든 곳」 이면 숫자 2 · 확인 필요 줄 2 · 다른 곳은 이름표(흐림)',
            await needN() === '2' && nr2.length === 2 && nr2.some((x) => x.id === otherId && x.tag === 'other-wt' && ! x.here), { n: await needN(), nr2 });
        await bar('[data-h-filter=""]').click(); await bar('[data-h-src="here"]').click();
        note(oldId, '완료', '닫음'); note(otherId, '완료', '닫음');
        await page.keyboard.press('Escape');
        await until(async () => await needN() === '0', 12000);

        // 확인 필요 × 종류 탭 (1.0.19) — csh 제보 「확인 필요 누르고 질문 누르면 아무것도 안 나옴」.
        //   종류 탭은 「내가 보낼 때 고른 종류」 로 거른다(세션 답 종류가 아니다). 탭 숫자 = 그 탭을 눌렀을 때 보이는 줄 수(위 거르기 기준),
        //   비면 왜 비었는지(확인 필요는 있는데 그 종류가 아님) 안내 글이 보여야 한다
        const kq1 = 'dddddddddd01', kq2 = 'dddddddddd02', kq3 = 'dddddddddd03';
        fs.appendFileSync(path.join(DIR, 'asks.md'), [[kq1, '요청', '종류탭 요청 하나'], [kq2, '요청', '종류탭 요청 둘'], [kq3, '질문', '종류탭 질문 셋']]
            .map(([id, kd, rq]) => `\n- [ ] ${nowAt} · ${id}\n    화면: 종류 탭\n    주소: ${ORIGIN}/demo/v1.html\n    종류: ${kd}\n    요청: ${rq}\n`).join('')
            + `\n- [x] ${nowAt} · dddddddddd04\n    화면: 종류 탭\n    주소: ${ORIGIN}/demo/v1.html\n    종류: 질문\n    요청: 종류탭 끝난 질문\n    결과: 끝\n`);   // 처리 전 × 질문 — 전체 수와 처리 전 수가 갈리게
        note(kq1, '질문', '어느 화면 말인가요?'); note(kq2, '진행', '바꾸면 겹칩니다. 이대로 할까요?');   // kq3 은 답 없음 — 확인 필요 아님
        await until(async () => await needN() === '2', 12000);
        await bar('[data-history]').click();
        await until(() => bar('.h-item').count());
        const kindView = async (f, kd) => {
            await bar(`[data-h-filter="${f}"]`).click();
            await bar(`[data-h-kind="${kd}"]`).click();
            await until(async () => ! (await bar('.h-skel').count()), 4000);
            await sleep(300);
            return bar('.history').evaluate((h, kd) => {
                const tab = h.querySelector(`[data-h-kind="${kd}"]`).textContent.trim(), m = tab.match(/(\d+)\s*$/);
                return { rows: h.querySelectorAll('.h-item').length, tab, tabN: m ? +m[1] : 0, empty: h.querySelector('.h-empty')?.textContent || '', count: h.querySelector('[data-h-count]').textContent };
            }, kd);
        };
        const nq = await kindView('need', '질문');
        await page.screenshot({ path: SHOTS + '/8-need-question-1400.png' });
        check('확인 필요 × 질문 — 탭 숫자 = 줄 수 (0)', nq.rows === 0 && nq.tabN === 0, nq);
        check('확인 필요 × 질문 — 빈 까닭 안내 (확인 필요 2건은 다른 종류 · 「모든 종류」)', /2/.test(nq.empty) && /모든 종류/.test(nq.empty) && ! /확인할 것이 없습니다/.test(nq.empty), nq.empty);
        const nr = await kindView('need', '요청');
        check('확인 필요 × 요청 — 줄 2 · 탭 숫자 2', nr.rows === 2 && nr.tabN === 2, nr);
        const na = await kindView('need', '');
        check('확인 필요 × 모든 종류 — 줄 2 · 머리 글도 확인 필요 기준', na.rows === 2 && /확인 필요 2/.test(na.count), na);
        for ( const [f, kd] of [['open', '질문'], ['open', '기타'], ['', '질문'], ['', '기타']] ) {
            const v = await kindView(f, kd);
            check(`${f || '전체'} × ${kd} — 탭 숫자 = 줄 수`, v.rows === v.tabN && (v.rows || v.empty), v);
        }
        await bar('[data-h-kind=""]').click(); await bar('[data-h-filter=""]').click();
        [kq1, kq2, kq3].forEach((x) => note(x, '완료', '닫음'));
        await page.keyboard.press('Escape');
        await until(async () => await needN() === '0', 12000);

        // 보낸 사진 초안이 되살아남 (1.0.20) — csh 제보 「클립보드 사진을 붙여 보내고 다시 열면 그 사진이 그대로 있다」.
        //   ① 보낸 직후 새로고침 — 지우기가 400ms 디바운스에 걸려 아예 안 나갔다 ② 느린 저장(큰 사진)이 오가는 중 보내기 — 늦게 끝난 저장이 지운 것을 덮었다
        //   ③ 이어 묻기 사진도 같은 모양
        const draftDir = (w) => path.join(DIR, 'drafts', `127_0_0_1_${WEB}-${w}`);
        const hasDraft = (w) => fs.existsSync(draftDir(w)) && fs.readdirSync(draftDir(w)).length > 0;
        const pastePic = (sel) => page.evaluate(async (sel) => {
            const c = Object.assign(document.createElement('canvas'), { width: 80, height: 60 });
            c.getContext('2d').fillRect(0, 0, 80, 60);
            const blob = await new Promise((r) => c.toBlob(r, 'image/png'));
            const dt = new DataTransfer(); dt.items.add(new File([blob], 'd.png', { type: 'image/png' }));
            document.querySelector('kokbar-bar').shadowRoot.querySelector(sel).dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, composed: true, cancelable: true }));
        }, sel);
        const idOf = (t) => (asksMd().match(new RegExp(`^- \\[.\\] \\S+ \\S+ · (\\S+)\\n(?:    .*\\n)*?    요청: ${t}`, 'm')) || [])[1];
        const reloadBar = async () => { await page.reload(); await page.waitForSelector('kokbar-bar'); await until(() => bar('.bar.is-linked').count()); };
        // ① 보낸 직후 새로고침
        await page.evaluate(() => window.Kokbar.get().setDraft('초안 시험 하나 — 사진 붙여 보냄'));
        await pastePic('.pop textarea');
        check('초안 ① — 붙인 사진이 수신기 drafts 에 저장됨', await until(() => hasDraft('ask'), 4000));
        await bar('[data-send]').click();
        await until(() => idOf('초안 시험 하나'), 6000);
        await reloadBar();
        await sleep(1500);
        check('초안 ① — 보낸 직후 새로고침해도 사진 초안이 지워짐 (수신기)', ! hasDraft('ask'), fs.existsSync(draftDir('ask')) ? fs.readdirSync(draftDir('ask')) : []);
        check('초안 ① — 다시 연 문의 칸에 사진 없음', await bar('[data-shots] .shot').count() === 0, await bar('[data-shots] .shot').count());
        // ② 느린 저장 중 보내기 — 사진 저장 POST 를 1.5초 붙잡는다(큰 사진 · 느린 디스크 흉내)
        const slow = async (route) => { const b = route.request().postData() || ''; if ( route.request().method() === 'POST' && b.includes('data:image') ) await sleep(1500); await route.continue().catch(() => {}); };
        await page.route(ASK + '/draft', slow);
        await page.evaluate(() => window.Kokbar.get().setDraft('초안 시험 둘 — 느린 저장 중 보냄'));
        await pastePic('.pop textarea');
        await sleep(650);   // 디바운스(400ms)가 지나 저장 POST 가 붙잡힌 채 오가는 중
        await bar('[data-send]').click();
        await until(() => idOf('초안 시험 둘'), 6000);
        await sleep(2500);   // 붙잡힌 저장이 끝날 때까지
        await page.unroute(ASK + '/draft', slow);
        check('초안 ② — 늦게 끝난 저장이 지운 사진을 되살리지 않음 (수신기)', ! hasDraft('ask'), fs.existsSync(draftDir('ask')) ? fs.readdirSync(draftDir('ask')) : []);
        await reloadBar(); await sleep(800);
        check('초안 ② — 새로고침해도 문의 칸에 사진 없음', await bar('[data-shots] .shot').count() === 0, await bar('[data-shots] .shot').count());
        // ③ 이어 묻기 사진 — 보낸 직후 새로고침
        const dId = idOf('초안 시험 둘'), dItem = bar(`.h-item[data-ask-id="${dId}"]:not([data-src])`);
        await bar('[data-history]').click(); await until(() => dItem.count());
        await dItem.locator(':scope > summary').click();
        await pastePic(`.h-item[data-ask-id="${dId}"]:not([data-src]) .fu textarea`);
        check('초안 ③ — 이어 묻기 사진이 수신기 drafts 에 저장됨', await until(() => hasDraft('fu-' + dId), 4000));
        await dItem.locator('[data-fu]').click();
        await until(() => asksMd().includes(`[이어서 ${dId}]`), 6000);
        await reloadBar();
        await sleep(1500);
        check('초안 ③ — 이어 묻기 보낸 직후 새로고침해도 사진 초안이 지워짐', ! hasDraft('fu-' + dId));
        await bar('[data-history]').click(); await until(() => dItem.count());
        if ( ! await dItem.evaluate((d) => d.open) ) await dItem.locator(':scope > summary').click();
        await sleep(800);
        check('초안 ③ — 다시 연 이어 묻기 칸에 사진 없음', await dItem.locator('[data-fu-shots] .shot').count() === 0);
        await page.keyboard.press('Escape');
        [idOf('초안 시험 하나'), dId, idOf(`\\[이어서 ${dId}\\]`)].filter(Boolean).forEach((x) => note(x, '완료', '닫음'));

        // 처음 여는 브라우저 — 지금까지의 답은 읽은 것, 그 뒤 새 답만 센다
        const fresh = await browser.newContext({ viewport: { width: 1400, height: 900 } });
        const fp = await fresh.newPage();
        fp.on('pageerror', (e) => errors.push(String(e)));
        await fp.goto(PAGE);
        await fp.waitForSelector('kokbar-layer');
        await sleep(4000);
        const u0 = await fp.evaluate(() => [...document.querySelector('kokbar-layer').shadowRoot.querySelectorAll('.kbc-n.has')].length + document.querySelector('kokbar-bar').shadowRoot.querySelectorAll('.kbc-n.has').length);
        const before = await fp.evaluate(() => window.KokbarChat.rows().filter((r) => r.who === 'ai').length);
        await sleep(1200);
        note('', '진행', '처음 연 뒤 새 답');
        const u1 = await until(() => fp.evaluate(() => +(document.querySelector('kokbar-bar').shadowRoot.querySelector('.is-chat .kbc-n.has')?.textContent || 0)), 8000);
        check('처음 열면 안 읽음 0 · 새 답만 셈', before > 0 && u0 === 0 && u1 === 1, { before, u0, u1 });
        await fresh.close();

        check('콘솔 오류 0', errors.length === 0, errors.slice(0, 5));
    } catch (e) {
        check('시험 도중 예외', false, String(e && e.stack || e));
        await page.screenshot({ path: SHOTS + '/x-error.png' }).catch(() => {});
    } finally {
        await browser.close();
        await stopRecv();
        web.kill();
        fs.rmSync(ALSO, { recursive: true, force: true });
    }
    const fail = results.filter((r) => ! r.ok).length;
    console.log(`\n${results.length - fail} / ${results.length} 통과 · 캡처 ${SHOTS}`);
    process.exit(fail ? 1 : 0);
})();
