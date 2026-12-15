#!/usr/bin/env node
/* 막대 core.js 단위 시험 (1.0.39 릴리스 게이트 1차 지적) — 설치 없음. node tests/web/core.test.cjs
 * core.js 의 조각(가림 · 로그 · 동작 기록 · 연결 표시)을 node vm 에 그대로 올려 실제 함수를 돌린다. 값은 가짜(demo@example.invalid · SYNTHETIC_*)만.
 *  1 가림 — Authorization: Bearer · Basic 은 스킴 뒤 토큰까지 전부 (console.warn 로그 · 로그 내려받기 글 · 문의 붙이기 경로)
 *  2 동작 기록 — 경로 · aria-label 의 이메일 · 4자리 넘는 숫자열 · 긴 토큰 꼴은 가린다 (클릭 · 제출 · 이동)
 *  6 연결 표시 — 보내기(/ask)가 네트워크 오류 · 시간 초과로 끊기면, 그사이 다른 성공이 있었어도 끊김
 *  7 보내기 결과 (1.0.41 규칙표 r42/impl/rules-send.md) — http(원인 · 연결 그대로) · unknown(모름 — 같은 cid) · net(옛 수신기) · 확인 보내기 · 안내 글
 *  8 (1.0.42 F154) ping 되돌림 번호 — 서비스 워커 캐시 · 가짜 응답(번호가 다르거나 1.0.42+ 인데 번호 없음)은 연결 아님 · 다른 프로젝트로도 안 봄
 *  9 (1.0.42 F204) 머리 없는 응답(옛 수신기) — 읽기(GET)는 그 뒤 /ping 으로 같은 프로젝트인지 보고, 아니면 다른 프로젝트 꼴(kokbarWrong)로 던진다
 * 10 (1.0.42 F203) 되살린 초안의 접수 번호 — 수신기가 사진 초안을 지웠어도(사진 0장) 같은 글이면 같은 cid, 다른 사진이면 새 cid
 * 13 (1.0.43 r48 review2 S3) 숨김 keepalive 가 날아가는 중 떠남 — 두 본문 합 ≤ 60000 · 보낸 + 버린 = 쌓인 수. 보통(keepalive 아님) 묶음이 날아가는 중 떠나면 그 묶음을 같은 본문으로 다시
 * 12 (1.0.43 r48 review1) 활동 묶음 보내기 — R3 끊긴 뒤 같은 bid · 같은 사건으로 다시 · R4 떠날 때 보낸 수 + 버린 수 = 쌓인 수 · R5 탭 숨김은 버리지 않음 · F212 문의 머리 「주소:」 가림
 * 11 (1.0.42 r45 F211) 머리 없는 GET 확인 묶기 — 동시 읽기는 ping 하나, 그 읽기를 보낸 뒤에 보낸 ping 만 다시 씀(먼저 보낸 것은 몇 초 안이라도 다시 — catalog-16 C), 끊김 · 실패 뒤에는 다시 확인
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '../..');
const util = fs.readFileSync(path.join(ROOT, 'web/util.js'), 'utf8');
const src = fs.readFileSync(path.join(ROOT, 'web/core.js'), 'utf8');
const cut = (a, b) => { const i = src.indexOf(a), j = src.indexOf(b, i + 1); if ( i < 0 || j < 0 ) throw new Error(`core.js 조각 표시를 못 찾음: ${a} … ${b}`); return src.slice(i, j); };

let bad = 0;
const check = (name, ok, info) => { if ( ! ok ) bad += 1; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : '  — ' + JSON.stringify(info)}`); };

// 공통 판 — k 와 바깥 이름(location · navigator · window · document)을 가짜로
const board = (pathname) => {
    const events = {}, docEvents = {};
    const k = { emit: () => {}, keep: () => {}, on: (obj, t, fn) => { (obj === 'doc' ? docEvents : events)[t] = fn; } };
    const location = { origin: 'http://127.0.0.1:8794', pathname, href: 'http://127.0.0.1:8794' + pathname };
    const con = { error: () => {}, warn: () => {} };
    const document = 'doc';
    const window = { history: {}, fetch: undefined };
    const ctx = vm.createContext({ k, location, navigator: { userAgent: 'test' }, console: con, window, document, opts: {}, P: {}, VERSION: 't', Date, URL, Error, JSON, Math, String, Object, Array, performance: { now: () => 0 }, setTimeout, clearTimeout });
    vm.runInContext(util, ctx);
    return { k, ctx, con, events, docEvents, location };
};

// ── 1 가림
{
    const b = board('/admin');
    const logs = cut('    const LOG_N', '    // 스크립트 오류');
    const masks = cut('    const reqs = [], cons = [], reqTimes = [];', '    const push5');
    const wrap = cut('        const ce = console.error', '    // 먼저 받기');
    vm.runInContext(masks + logs + 'const push5 = (a, t) => { a.push(t); if ( a.length > 5 ) a.shift(); };\n{\n' + wrap + '\nglobalThis.__m = { mask, maskAll, cons };', b.ctx);
    const { k, con } = b, m = b.ctx.__m;
    con.warn('Authorization: Bearer SYNTHETIC_ONLY');
    con.warn('Authorization: Basic U1lOVEhFVElDX0JBU0U2NA==');
    con.warn('{"authorization":"Bearer SYNTHETIC_JSON"} next');
    con.error('Authorization: Bearer SYNTHETIC_ERR');
    const warns = k.logs('warn').map((x) => x.text), errs = k.logs('error').map((x) => x.text);
    const leak = (a) => a.some((t) => /SYNTHETIC|U1lOVEhF|Bearer|Basic/.test(t));
    check('1 console.warn 로그 — Bearer · Basic 토큰과 스킴까지 가림', ! leak(warns) && warns[0] === 'Authorization: ***' && warns[1] === 'Authorization: ***', warns);
    check('1 JSON 꼴 authorization 값 전체 가림 · 뒤 글은 남김', /next$/.test(warns[2]) && ! /SYNTHETIC/.test(warns[2]), warns[2]);
    check('1 console.error 로그 · 문의 붙이는 5건(cons) 가림', ! leak(errs) && ! leak(m.cons), { errs, cons: m.cons });
    const txt = k.logText(k.logs(''), true);
    check('1 로그 내려받기 · 문의 붙이기 글(logText)에 토큰 없음', ! /SYNTHETIC|U1lOVEhF/.test(txt), txt);
    check('1 mask(160) · maskAll(600) 같은 규칙', m.mask('Authorization: Basic SYNTHETIC_B') === 'Authorization: ***' && m.maskAll('authorization=Bearer SYNTHETIC_Q') === 'authorization=***', [m.mask('Authorization: Basic SYNTHETIC_B'), m.maskAll('authorization=Bearer SYNTHETIC_Q')]);
    check('1 Bearer 만 홀로 — 토큰 가림(전처럼)', m.mask('token Bearer SYNTHETIC_ALONE x') === 'token Bearer *** x', m.mask('token Bearer SYNTHETIC_ALONE x'));
    check('1 평범한 글은 그대로', m.mask('Basic settings saved for 2026') === 'Basic settings saved for 2026', m.mask('Basic settings saved for 2026'));
}

// ── 1e early.js(막대보다 먼저 받기)의 가림도 같은 규칙
{
    const e = fs.readFileSync(process.env.KB_EARLY || path.join(ROOT, 'web/early.js'), 'utf8');
    const sq = e.match(/var SQ = [^\n]*\n/)[0], mk = e.match(/var mask = function[\s\S]*?\};/)[0];
    const c = vm.createContext({});
    vm.runInContext(sq + mk + '\nglobalThis.mask = mask;', c);
    const a = c.mask('Authorization: Bearer SYNTHETIC_E'), b2 = c.mask('x Authorization: Basic QUJDREVGR0g= y');
    check('1e early.js — Authorization 값 전부 가림', a === 'Authorization: ***' && b2 === 'x Authorization: *** y', [a, b2]);
}

// ── 2 동작 기록
{
    const b = board('/members/demo@example.invalid/edit');
    const masks = cut('    const reqs = [], cons = [], reqTimes = [];', '    const push5');
    const acts = cut('    const acts = [], ACT_N', '    // 문의 글의 머리');
    vm.runInContext(masks + acts, b.ctx);
    const { k, events, docEvents, location } = b;
    const el = (tag, attrs) => ({ tagName: tag, closest(s) { return /data-kokbar/.test(s) ? null : this; }, getAttribute: (n) => attrs[n] ?? null, id: attrs.id || '', type: attrs.type });
    const click = (e) => docEvents.click({ target: e, composedPath: () => [e] });
    click(el('BUTTON', { 'aria-label': '인증번호 123456 복사' }));
    click(el('A', { 'aria-label': 'demo@example.invalid 에게 메일' }));
    click(el('BUTTON', { 'aria-label': '키 sk9fA3kd8Qm2Lx7Pq4Zr 보기' }));
    click(el('BUTTON', { 'aria-label': '저장 2026' }));
    docEvents.submit({ target: el('FORM', {}) });
    location.pathname = '/orders/1234567/tok/abcDEF123456ghiJKL789mno/view';
    b.ctx.history = b.ctx.window.history;
    events.popstate?.();
    location.pathname = '/users/demo%40example.invalid';
    events.hashchange?.();
    const out = k.actions().join('\n');
    check('2 경로의 이메일 가림 (클릭 · 제출)', ! /demo@example\.invalid/.test(out) && /\/members\/\*\*\*/.test(out), out);
    check('2 aria-label 의 인증번호(4자리 넘는 숫자) 가림', ! /123456/.test(out) && /인증번호 \*\*\*/.test(out), out);
    const labs = (out.match(/aria-label="[^"]*"/g) || []).join(' ');
    check('2 aria-label 의 이메일 가림', labs && ! /demo@|example\.invalid/.test(labs), labs);
    check('2 aria-label 의 긴 토큰 꼴 가림', ! /sk9fA3kd8Qm2/.test(out), out);
    check('2 짧은 숫자(4자리)는 남김', /저장 2026/.test(out), out);
    check('2 이동 경로의 긴 숫자 · 긴 토큰 · 인코딩된 이메일 가림', ! /1234567|abcDEF123456ghiJKL789mno|demo%40|demo@/.test(out) && /이동 \/orders\/\*\*\*\/tok\/\*\*\*\/view/.test(out), out);
}

// ── 2b (게이트 2차) — 깨진 인코딩이 섞여도 조각별로 풀어 가림 · aria-label 도 풀어 봄 · 평범한 slug 는 남김
{
    const b = board('/members/demo%40example.invalid/%ZZ');
    const masks = cut('    const reqs = [], cons = [], reqTimes = [];', '    const push5');
    const acts = cut('    const acts = [], ACT_N', '    // 문의 글의 머리');
    vm.runInContext(masks + acts + '\nglobalThis.__p = { maskPath, maskBits };', b.ctx);
    const { k, docEvents, events, location } = b;
    const el = (tag, attrs) => ({ tagName: tag, closest(s) { return /data-kokbar/.test(s) ? null : this; }, getAttribute: (n) => attrs[n] ?? null, id: attrs.id || '', type: attrs.type });
    docEvents.click({ target: el('BUTTON', { 'aria-label': 'a%40b.invalid' }), composedPath() { return [this.target]; } });
    const out = k.actions().join('\n');
    check('2b 깨진 %ZZ 가 섞인 경로의 %40 이메일 가림', ! /demo%40|demo@|example\.invalid/.test(out), out);
    check('2b aria-label 의 %40 이메일 가림', ! /a%40b|b\.invalid/.test(out), out);
    const P = b.ctx.__p.maskPath;
    for ( const ok of ['/admin/newsletter-builder-v2/edit', '/admin/products/edit-product-variant-2024', '/report/2026-11-26-weekly-summary'] ) check(`2b 평범한 slug 남김 ${ok}`, P(ok) === ok, P(ok));
    for ( const [bad, leak] of [['/t/sk9fA3kd8Qm2Lx7Pq4Zr/x', 'sk9fA3kd8Qm2'], ['/o/123456', '123456'], ['/u/demo@example.invalid', 'demo@'], ['/s/550e8400-e29b-41d4-a716-446655440000', '550e8400'], ['/k/abc_DEF_123_ghi_456_jkl', 'abc_DEF_123']] ) check(`2b 가림 유지 ${bad}`, ! P(bad).includes(leak), P(bad));
    // 2c (게이트 3차) — 덩어리 디코딩이 실패해도 풀리는 만큼 풀어 @ 를 드러낸다
    for ( const bad of ['/u/%64%65%6D%6F%40%65%78%61%6D%70%6C%65%2E%69%6E%76%61%6C%69%64%FF', '/u/demo%FF%40ex.invalid', '/u/%E0%A4%40x.invalid'] ) {
        const v = P(bad);
        check(`2c 깨진 꼬리 · 중간 섞여도 이메일 가림 ${bad}`, ! /example|ex\.invalid|x\.invalid|%40/.test(v) && /\*\*\*@\*\*\*/.test(v), v);
    }
    location.pathname = '/x'; void events;
}

// ── 6 연결 표시 — 보내기 끊김
{
    const b = board('/admin');
    const link = cut('    const LINK_FRESH', '    // 연결 확인');
    let pinged = 0;
    Object.assign(b.k, { ask: 'http://127.0.0.1:8793', linked: null, bar: { paintLink: () => {} }, sr: () => {}, ping: async () => { pinged++; return true; } });
    b.ctx.document = { visibilityState: 'visible' }; vm.runInContext('const logPush = () => {};\n' + link + '\nglobalThis.__l = { linkState };', b.ctx);
    const { k } = b, now = Date.now();
    k.pingOk = true; k.linkAt = now - 100; k.linkSeen(now - 100, { ok: true });
    check('6 처음 — 연결됨', b.ctx.__l.linkState() === 'up', b.ctx.__l.linkState());
    // /ask 는 5초 전에 나갔고, 그사이 /history 가 0.1초 전에 성공 → /ask 가 시간 초과로 throw
    const te = Object.assign(new Error('timeout'), { name: 'TimeoutError' });
    k.linkLost(now - 5000, te, 'POST', k.ask + '/ask');
    check('6 /ask 시간 초과 — 그사이 성공이 있어도 끊김 · 보내기 실패', b.ctx.__l.linkState() === 'down' && k.linkWhy === '보내기 실패', { st: b.ctx.__l.linkState(), why: k.linkWhy, linkAt: k.linkAt, lostAt: k.lostAt });
    // 늦게 온 그보다 앞선 GET 성공은 되살리지 않는다
    k.linkSeen(now - 50, { ok: true });
    check('6 끊김 뒤 옛 GET 성공은 되살리지 않음', b.ctx.__l.linkState() === 'down', b.ctx.__l.linkState());
    // 보내기 아닌 GET 실패 · 옛 실패는 전처럼 무시(확인 ping 만)
    const b2 = board('/admin');
    Object.assign(b2.k, { ask: 'http://127.0.0.1:8793', linked: null, bar: { paintLink: () => {} }, sr: () => {}, ping: async () => { pinged++; return true; } });
    b2.ctx.document = { visibilityState: 'visible' }; vm.runInContext('const logPush = () => {};\n' + link + '\nglobalThis.__l = { linkState };', b2.ctx);
    b2.k.pingOk = true; b2.k.linkAt = now - 100; b2.k.linkSeen(now - 100, { ok: true });
    b2.k.linkLost(now - 5000, new TypeError('Failed to fetch'), 'GET', b2.k.ask + '/history');
    check('6 옛 GET 실패는 끊김으로 안 바꿈', b2.ctx.__l.linkState() === 'up', b2.ctx.__l.linkState());
    b2.k.linkLost(now - 5000, Object.assign(new Error('a'), { name: 'AbortError' }), 'POST', b2.k.ask + '/ask');
    check('6 막대가 스스로 멈춘 보내기(AbortError)는 그대로', b2.ctx.__l.linkState() === 'up', b2.ctx.__l.linkState());
}

// ── 7 보내기 결과 (F150 · F160)
{
    const chunk = cut('    const SEND_MS', '    k.post = async');
    const run = async (resps, o = {}) => {
        const b = board('/admin'), calls = [];
        let failedN = 0, pings = 0;
        Object.assign(b.k, { ask: 'http://127.0.0.1:8793', server: o.server || '1.0.41', sendFailed: () => { failedN++; }, ping: async () => { pings++; if ( o.newServer ) b.k.server = o.newServer; return o.ping !== false; } });
        b.ctx.AbortSignal = { timeout: (ms) => ({ ms }) };
        b.ctx.fetch = async (u, init) => { calls.push(init.signal.ms); const r = resps.shift(); if ( r instanceof Error ) throw r; return { ok: r.status < 300, status: r.status, json: async () => r.body || {} }; };
        vm.runInContext(chunk + '\nglobalThis.__s = { postTo };', b.ctx);
        let res = null, err = null;
        try { res = await b.ctx.__s.postTo('/ask', { text: 'x', cid: o.nocid ? undefined : 'cSYNTHETIC0001' }, o.confirm); } catch (e) { err = e; }
        return { res, err, calls, failedN, pings, k: b.k };
    };
    const te = () => Object.assign(new Error('timeout'), { name: 'TimeoutError' });
    (async () => {
        let r = await run([{ status: 413, body: { ok: false, reason: 'too-large' } }]);
        check('7 413 — kind http · status · reason, 끊김으로 안 바꿈(sendFailed 0)', r.err?.kind === 'http' && r.err.status === 413 && r.err.reason === 'too-large' && r.failedN === 0, { kind: r.err?.kind, st: r.err?.status, f: r.failedN });
        check('7 413 안내 — 20MB · 사진 빼기 · 칸 그대로', /20MB/.test(r.k.sendWhy(r.err, true)) && /칸에 그대로/.test(r.k.sendWhy(r.err, true)), r.k.sendWhy(r.err, true));
        r = await run([{ status: 500, body: { reason: 'save' } }]);
        check('7 500 — http · 안내에 수신기 로그', r.err?.kind === 'http' && /로그/.test(r.k.sendWhy(r.err)) && ! /세션이 받는 중/.test(r.k.sendWhy(r.err)), r.k.sendWhy(r.err));
        r = await run([{ status: 400, body: { reason: 'images' } }]);
        check('7 400 images — 사진 안내', /사진/.test(r.k.sendWhy(r.err)), r.k.sendWhy(r.err));
        r = await run([{ status: 503, body: { reason: 'busy' } }]);
        check('7 503 — 바쁨 안내', /바쁩/.test(r.k.sendWhy(r.err)), r.k.sendWhy(r.err));
        r = await run([te()], { ping: false });
        check('7 시간 초과 + ping 실패 — unknown · 같은 cid · 첫 15초', r.err?.kind === 'unknown' && r.err.cid === 'cSYNTHETIC0001' && r.calls.join() === '15000', { kind: r.err?.kind, calls: r.calls });
        check('7 unknown 안내 — 확인 · 두 번 저장 안 됨', /확인/.test(r.k.sendWhy(r.err)) && /두 번/.test(r.k.sendWhy(r.err)), r.k.sendWhy(r.err));
        r = await run([te(), { status: 200, body: { ok: true, id: 'a1', dup: true } }]);
        check('7 시간 초과 + ping 성공 — 같은 cid 로 확인 8초 → dup 성공', r.res?.dup === true && r.calls.join() === '15000,8000', { res: r.res, calls: r.calls });
        r = await run([new TypeError('Failed to fetch'), { status: 503, body: { reason: 'busy' } }]);
        check('7 끊김 뒤 확인이 503 — 앞 것이 저장 중일 수 있어 unknown', r.err?.kind === 'unknown', r.err?.kind);
        r = await run([new TypeError('Failed to fetch'), { status: 413, body: { reason: 'too-large' } }]);
        check('7 끊김 뒤 확인이 413 — 같은 글이라 http', r.err?.kind === 'http' && r.err.status === 413, r.err?.kind);
        r = await run([te()], { server: '1.0.36' });
        check('7 옛 수신기(cid 모름) — net(복사 길), 다시 안 보냄', r.err?.kind === 'net' && r.calls.length === 1 && r.pings === 0, { kind: r.err?.kind, calls: r.calls });
        r = await run([te()], { nocid: true });
        check('7 cid 없는 본문 — net', r.err?.kind === 'net', r.err?.kind);
        r = await run([te()], { confirm: true });
        check('7 확인 보내기(confirm) 실패 — unknown · 한 번만 · 8초', r.err?.kind === 'unknown' && r.calls.join() === '8000' && r.pings === 0, { kind: r.err?.kind, calls: r.calls });
        r = await run([{ status: 200, body: { ok: true, id: 'a2' } }]);
        check('7 성공 — 본문 그대로', r.res?.id === 'a2', r.res);
        await more();
        console.log(bad ? `FAILED (${bad})` : 'OK');
        process.exit(bad ? 1 : 0);
    })();
}

async function more() {
    // ── 8 ping 되돌림 번호 (F154)
    {
        const chunk = cut('    const LINK_FRESH', '    // 1초 시계');
        const run = async (reply) => {
            const b = board('/admin'), urls = [];
            Object.assign(b.k, { ask: 'http://127.0.0.1:8793', linked: null, bar: { paintLink: () => {} }, sr: () => {}, lostRetry: () => {}, pull: () => {} });
            b.ctx.document = { visibilityState: 'visible' };
            b.ctx.AbortSignal = { timeout: () => ({}) };
            b.ctx.fetch = async (u) => { urls.push(u); const n = new URL(u).searchParams.get('n'); return { ok: true, status: 200, json: async () => reply(n) }; };
            vm.runInContext('const cfg = { project: "p" }; const logPush = () => {};\n' + chunk + '\nglobalThis.__p = { linkState };', b.ctx);
            const ok = await b.k.ping();
            return { ok, urls, k: b.k, st: b.ctx.__p.linkState() };
        };
        const base = { ok: true, tool: 'kokbar', v: 1, project: 'p' };
        let r = await run((n) => ({ ...base, server: '1.0.42', n }));
        check('8 되돌림 번호 맞음 — 연결', r.ok === true && /\/ping\?n=[A-Za-z0-9]{8,40}$/.test(r.urls[0]) && r.st === 'up', { ok: r.ok, u: r.urls, st: r.st });
        r = await run(() => ({ ...base, server: '1.0.42', n: 'oldCachedNonce1' }));
        check('8 번호가 다름(캐시된 옛 응답) — 연결 아님 · 다른 프로젝트 아님', r.ok === false && r.k.wrongProject === '' && r.st === 'down' && /캐시|가짜|옛 응답/.test(r.k.linkWhy), { ok: r.ok, w: r.k.wrongProject, st: r.st, why: r.k.linkWhy });
        r = await run(() => ({ ...base, server: '1.0.42' }));
        check('8 1.0.42+ 인데 번호 없음 — 연결 아님', r.ok === false && r.k.wrongProject === '', { ok: r.ok, w: r.k.wrongProject });
        r = await run(() => ({ ...base, server: '1.0.41' }));
        check('8 옛 수신기(1.0.41, 번호 모름) — 전처럼 연결', r.ok === true && r.st === 'up', { ok: r.ok, st: r.st });
        r = await run(() => ({ ...base, project: 'someone-else', server: '1.0.40' }));
        check('8 옛 수신기 · 다른 프로젝트 — wrong', r.ok === false && r.k.wrongProject === 'someone-else' && r.st === 'wrong', { ok: r.ok, w: r.k.wrongProject, st: r.st });
        r = await run(() => ({ ...base, project: 'someone-else', server: '1.0.42', n: 'stale0000' }));
        check('8 캐시된 남의 응답 — 다른 프로젝트로 안 봄(진짜 응답만 믿는다)', r.ok === false && r.k.wrongProject === '', { ok: r.ok, w: r.k.wrongProject });
    }
    // ── 9 머리 없는 응답 (F204)
    {
        const chunk = cut('        const of = window.fetch;', '        k.rawFetch = of;');
        const run = async (pingOk, hdr, method = 'GET') => {
            const b = board('/admin');
            let pings = 0, seen = 0;
            Object.assign(b.k, { ask: 'http://127.0.0.1:8793', wrongProject: '', ping: async () => { pings++; if ( ! pingOk ) b.k.wrongProject = 'someone-else'; return pingOk; }, linkSeen: () => { seen++; }, linkLost: () => {} });
            b.ctx.window.fetch = async () => ({ ok: true, status: 200, type: 'cors', headers: { get: (n) => (n === 'X-Kokbar-Project' ? hdr : null) } });
            vm.runInContext('const cfg = { project: "p" }; const failed = () => {};\n' + chunk + '\nglobalThis.__w = wf;', b.ctx);
            let res = null, err = null;
            try { res = await b.ctx.__w.call(b.ctx.window, b.k.ask + '/history?limit=60', { method }); } catch (e) { err = e; }
            return { res, err, pings, seen };
        };
        let r = await run(false, null);
        check('9 머리 없음 + ping 이 다른 프로젝트 — 응답 안 씀(kokbarWrong)', !! r.err?.kokbarWrong && r.pings === 1, { err: r.err?.message, p: r.pings });
        r = await run(true, null);
        check('9 머리 없음 + ping 이 이 프로젝트 — 응답 씀', !! r.res && ! r.err && r.pings === 1 && r.seen === 1, { err: r.err?.message, p: r.pings, s: r.seen });
        r = await run(true, 'p');
        check('9 머리 맞음 — ping 더 안 함', !! r.res && r.pings === 0, { p: r.pings });
        r = await run(true, null, 'POST');
        check('9 머리 없는 POST(보내기) — ping 더 안 함(전처럼)', !! r.res && r.pings === 0, { p: r.pings });
    }
    // ── 11 머리 없는 GET 확인 묶기 (F211)
    {
        const chunk = cut('        const of = window.fetch;', '        k.rawFetch = of;');
        const b = board('/admin');
        let T = 1_000_000, pings = 0, pingOk = true, hold = null;
        Object.assign(b.k, { ask: 'http://127.0.0.1:8793', wrongProject: '', lostAt: 0, sendSeq: 0, pingOkSeq: 0, linkSeen: () => {}, linkLost: () => {},
            ping: (seq) => { pings++; const ok = pingOk, s0 = T, q0 = seq || ++b.k.sendSeq; const fin = () => { if ( ok ) { b.k.pingOkAt = s0; b.k.pingOkSeq = Math.max(b.k.pingOkSeq || 0, q0); } return ok; }; return hold ? hold.then(fin) : Promise.resolve().then(fin); } });   // 진짜 k.ping 처럼 보낸 때 · 차례를 적는다
        b.ctx.Date = { now: () => T };
        let fetchHold = null;
        b.ctx.window.fetch = async () => { if ( fetchHold ) await fetchHold; return { ok: true, status: 200, type: 'cors', headers: { get: () => null } }; };
        vm.runInContext('const cfg = { project: "p" }; const failed = () => {};\n' + chunk + '\nglobalThis.__w = wf;', b.ctx);
        const get = () => b.ctx.__w.call(b.ctx.window, b.k.ask + '/history?limit=60', { method: 'GET' }).then(() => 'ok', (e) => (e.kokbarWrong ? 'wrong' : 'err'));
        let release; hold = new Promise((r) => { release = r; });
        const many = [get(), get(), get(), get(), get()];
        await new Promise((r) => setTimeout(r, 10)); release(); hold = null;
        const res = await Promise.all(many);
        check('11 동시 읽기 다섯 — ping 하나 · 다 씀', pings === 1 && res.every((x) => x === 'ok'), { pings, res });
        // r45 catalog-16 C 로 고침 — 「몇 초 안이면 안 함」 은 내 수신기를 끄고 틈 없이 다른 프로젝트 옛 수신기가 뜨면(lostAt 없음) 그 응답을 믿었다(F204 되돌아감).
        //   기준: 이 읽기를 보낸 뒤에 보낸 ping 만 다시 쓴다(동시 읽기 · 막대의 늘 하는 ping 이 겹칠 때). 먼저 보낸 ping 은 몇 초 안이라도 다시 확인
        T += 2000; await get(); await get();
        check('11 맞다고 확인된 ping 이 이 읽기보다 먼저 보낸 것 — 몇 초 안이라도 다시 확인(catalog-16 C)', pings === 3, { pings });
        T += 100; hold = new Promise((r) => { release = r; });
        const g1 = get(); await new Promise((r) => setTimeout(r, 5)); T += 10; const g2 = get(); await new Promise((r) => setTimeout(r, 5)); release(); hold = null;
        const r12 = await Promise.all([g1, g2]);
        check('11 앞 읽기의 확인이 돌고 있을 때 뒤에 보낸 읽기 — 같이 기다리지 않고 따로 확인', pings === 5 && r12.every((x) => x === 'ok'), { pings, r12 });
        T += 100; let relF; fetchHold = new Promise((r) => { relF = r; });
        const g3 = get(); await new Promise((r) => setTimeout(r, 5)); T += 10; b.k.pingOkAt = T; b.k.pingOkSeq = ++b.k.sendSeq; relF(); fetchHold = null;
        const r3 = await g3;
        check('11 읽기를 보낸 뒤 보낸 ping(막대의 늘 하는 ping)이 맞다고 했으면 — 다시 안 물음', pings === 5 && r3 === 'ok', { pings, r3 });
        b.k.lostAt = T + 1; T += 100; await get();
        check('11 끊김 뒤 — 다시 확인', pings === 6, { pings });
        pingOk = false; T += 6000; let r1 = await get();
        pingOk = true; b.k.wrongProject = ''; T += 100; let r2 = await get();
        check('11 확인 실패(다른 프로젝트) — 그 응답 안 씀, 실패는 다시 쓰지 않음', r1 === 'wrong' && r2 === 'ok' && pings === 8, { r1, r2, pings });
    }
    // ── 10 되살린 초안의 접수 번호 (F203)
    {
        const chunk = cut('    k.fp = (str)', '    // 보내기 결과');
        const draft = cut('    const dKey = (w)', '    // 사람이 「완료」');
        const b = board('/admin');
        const store = {};
        b.ctx.localStorage = { getItem: (x) => (x in store ? store[x] : null), setItem: (x, v) => { store[x] = String(v); }, removeItem: (x) => { delete store[x]; } };
        b.ctx.crypto = { randomUUID: () => 'aaaaaaaa-bbbb-cccc-dddd-' + String(Object.keys(store).length).padStart(12, '0') };
        vm.runInContext('const cfg = { project: "p" };\n' + chunk + draft, b.ctx);
        const k = b.k, pic = ['data:image/jpeg;base64,SYNTHETIC1'];
        const c0 = k.draft.cid('ask', '사진 문의', true, pic);
        check('10 보낼 때 cid 기억', /^c/.test(c0), c0);
        check('10 되살림 — 수신기가 사진 초안을 지움(0장)이어도 같은 글이면 같은 cid', k.draft.cid('ask', '사진 문의', false, [], true) === c0, k.draft.cid('ask', '사진 문의', false, [], true));
        check('10 되살림 — 사진 초안이 그대로면 같은 cid', k.draft.cid('ask', '사진 문의', false, pic, true) === c0, '');
        check('10 되살림 — 다른 사진이면 cid 없음(새 문의)', k.draft.cid('ask', '사진 문의', false, ['data:image/jpeg;base64,OTHER'], true) === '', '');
        check('10 되살림 아님(보낼 때) — 사진 0장이면 전처럼 다른 것', k.draft.cid('ask', '사진 문의', false, []) === '', '');
        check('10 되살림 — 글이 다르면 cid 없음', k.draft.cid('ask', '고친 글', false, [], true) === '', '');
    }
    // ── 12 활동 묶음 보내기 (1.0.43 r48 review1 R3 · R4 · R5) — core.js 활동 절을 그대로 올리고 fetch 를 가짜로
    {
        const chunk = cut('    // 활동 기록 (1.0.43', '    // ── 수신기 — text/plain');
        const b = board('/admin');
        const sent = [];
        let mode = 'ok';
        b.ctx.fetch = (u, o) => { sent.push({ u, keep: !! o.keepalive, body: JSON.parse(o.body) }); return mode === 'net' ? Promise.reject(new TypeError('Failed to fetch')) : Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true }) }); };
        b.ctx.AbortSignal = { timeout: () => undefined };
        Object.assign(b.ctx, { cfg: { project: 'p' }, setInterval, clearInterval, ours: () => false, innerWidth: 1440, innerHeight: 900 });
        b.ctx.opts = { activity: false };   // 듣개는 안 단다 — 묶음 보내기만 본다
        let ok = true;
        try { vm.runInContext(chunk, b.ctx); } catch (e) { ok = false; check('12 활동 절 올리기', false, String(e)); }
        const k = b.k;
        if ( ok && k.actFlush && k.actBuf ) {
            k.ask = 'http://127.0.0.1:8793'; k.activityServer = true;
            const long = (i) => ({ t: i, k: 'click', page: '/p', el: { tag: 'button', id: '', role: '', name: '가'.repeat(40), sel: 'main#app > section.list > button.' + 'x'.repeat(60) + i } });
            const aPush = vm.runInContext('actPush', b.ctx), push = (n, from = 0) => { for ( let i = 0; i < n; i++ ) aPush(k.actBuf, long(from + i)); };
            // R3 — 수신기는 받았는데 응답이 끊김 → 다음 10초 묶음은 같은 bid · 같은 사건
            push(3);
            mode = 'net'; await k.actFlush(false);
            push(1, 10);
            mode = 'ok'; await k.actFlush(false);
            const [a1, a2] = sent.slice(-2);
            check('12 R3 끊긴 뒤 같은 bid · 같은 사건으로 다시', a1 && a2 && a1.body.bid && a1.body.bid === a2.body.bid && JSON.stringify(a1.body.events) === JSON.stringify(a2.body.events) && a2.body.events.length === 3, [a1?.body.bid, a2?.body.bid, a2?.body.events.length]);
            await k.actFlush(false);
            const a3 = sent[sent.length - 1];
            check('12 R3 받은 뒤에는 새 bid 로 나머지', a3.body.bid !== a1.body.bid && a3.body.events.length === 1, [a3.body.bid, a3.body.events.length]);
            await new Promise((r) => setTimeout(r, 400));
            // R5 — 탭 숨김: keepalive 60KB 안만 보내고 나머지는 버퍼에(버린 수 0)
            sent.length = 0;
            push(500, 100);
            await k.actFlush('hide');
            const h = sent[0];
            check('12 R5 숨김 — keepalive · 60KB 안 · 나머지는 버퍼에 · 버린 수 0', h && h.keep && JSON.stringify(h.body).length <= 61000 && h.body.events.length + k.actBuf.q.length === 500 && ! h.body.dropped && k.actBuf.dropped === 0, [h?.body.events.length, k.actBuf.q.length, k.actBuf.dropped]);
            // R4 — 떠날 때: 보낸 수 + 버린 수(같은 묶음의 dropped) = 쌓인 수
            k.actReset(); sent.length = 0;
            push(500, 1000);
            await k.actFlush('leave');
            const l = sent[0];
            check('12 R4 떠날 때 events + dropped = 500 · keepalive · 60KB 안', l && l.keep && l.body.events.length + (l.body.dropped || 0) === 500 && l.body.dropped > 0 && JSON.stringify(l.body).length <= 61000, [l?.body.events.length, l?.body.dropped]);
            // 날아가는 중에 떠나도 보낸다(날아가는 묶음은 두고 버퍼만)
            k.actReset(); sent.length = 0;
            let rel; b.ctx.fetch = (u, o) => { sent.push({ keep: !! o.keepalive, body: JSON.parse(o.body) }); return sent.length === 1 ? new Promise((r) => { rel = r; }) : Promise.resolve({ ok: true, status: 200, json: async () => ({}) }); };
            push(2, 2000);
            const fly = k.actFlush(false);
            push(1, 3000);
            await k.actFlush('leave');
            // (r48 review2 S3 로 바뀜) 보통 묶음(keepalive 아님)이 날아가는 중이면 페이지와 같이 끊길 수 있어 같은 본문으로 다시 + 버퍼는 새 bid
            check('12 날아가는 중 떠남 — 날던 보통 묶음은 같은 본문 다시 · 버퍼만 새 bid 로', sent.length === 3 && sent[1].body.bid === sent[0].body.bid && sent[2].body.bid !== sent[0].body.bid && sent[2].body.events.length === 1, sent.map((x) => [x.body.bid, x.body.events.length]));
            rel({ ok: true, status: 200, json: async () => ({}) }); await fly;
            // 다시 보낼 묶음이 있을 때 떠남 (r48 r2 감독) — 그 묶음은 처음 본문 그대로(같은 bid · 사건), 새 사건은 새 bid 로 따로 두 요청
            k.actReset(); sent.length = 0;
            b.ctx.fetch = (u, o) => { sent.push({ keep: !! o.keepalive, raw: o.body, body: JSON.parse(o.body) }); return sent.length === 1 ? Promise.reject(new TypeError('Failed to fetch')) : Promise.resolve({ ok: true, status: 200, json: async () => ({}) }); };
            push(3, 4000);
            await k.actFlush(false);
            push(2, 5000);
            await k.actFlush('leave');
            check('12 다시 보낼 묶음이 있을 때 떠남 — 처음 본문 그대로 + 새 bid 묶음', sent.length === 3 && sent[1].raw === sent[0].raw && sent[1].keep && sent[2].body.bid !== sent[0].body.bid && sent[2].body.events.length === 2, sent.map((x) => [x.body.bid, x.body.events.length]));
        } else check('12 actFlush · actBuf 있음', false, Object.keys(k));
    }
    // ── 12 F212 문의 머리 「주소:」 — 비밀 이름 쿼리 값 · 해시 토큰 가림
    {
        const b = board('/hunt.html');
        b.location.href = 'http://127.0.0.1:8794/hunt.html?ask=http://127.0.0.1:8793&token=Zq81Lm2Xv93Nb7RtQwEr&email=hong%40example.test&id=7#access_token=Zq81hash';
        const head = cut('    k.head = (c)', '    k.modal = ()');
        Object.assign(b.ctx, { innerWidth: 1440, P: { screen: () => '화면' } });
        b.k.screen = () => '화면'; b.k.extra = () => [];
        vm.runInContext(head, b.ctx);
        const addr = b.k.head().find((x) => x.startsWith('주소:'));
        check('12 F212 「주소:」 줄 — token · email · 해시 토큰 가림, ?ask · id 그대로', addr && ! /Zq81|hong/.test(addr) && /\?ask=http:\/\/127\.0\.0\.1:8793&token=\*\*\*&email=\*\*\*&id=7#access_token=\*\*\*$/.test(addr), addr);
    }
    // ── 13 S3 (r48 review2) — 날아가는 keepalive 바이트를 빼고 떠남 묶음을 담는다
    {
        const chunk = cut('    // 활동 기록 (1.0.43', '    // ── 수신기 — text/plain');
        const b = board('/admin');
        const sent = [];
        const hold = [];
        b.ctx.fetch = (u, o) => { sent.push({ keep: !! o.keepalive, raw: o.body, body: JSON.parse(o.body) }); return new Promise((r) => hold.push(r)); };
        b.ctx.AbortSignal = { timeout: () => undefined };
        Object.assign(b.ctx, { cfg: { project: 'demo-app' }, setInterval, clearInterval, ours: () => false, innerWidth: 1440, innerHeight: 900, opts: { activity: false } });
        vm.runInContext(chunk, b.ctx);
        const k = b.k, aPush = vm.runInContext('actPush', b.ctx), bytes = (t) => Buffer.byteLength(t, 'utf8');
        k.ask = 'http://127.0.0.1:8793'; k.activityServer = true;
        for ( let i = 0; i < 500; i++ ) aPush(k.actBuf, { t: i, k: 'click', page: '/p' + i, el: { tag: 'button', id: '', role: '', name: '가'.repeat(40), sel: 'main#a' + 'x'.repeat(150) + ' > button.save' } });
        k.actFlush('hide');
        await k.actFlush('leave');
        const total = sent.reduce((a, x) => a + bytes(x.raw), 0);
        const n = sent.reduce((a, x) => a + x.body.events.length + (x.body.dropped || 0), 0);
        check('13 S3 숨김 날아가는 중 떠남 — 두 본문 합 ≤ 60000 · 보낸 + 버린 = 500', sent.length === 2 && total <= 60000 && n === 500 && sent.every((x) => x.keep), { total, n, reqs: sent.map((x) => [bytes(x.raw), x.body.events.length, x.body.dropped]) });
        hold.forEach((r) => r({ ok: true, status: 200, json: async () => ({}) }));
        await new Promise((r) => setTimeout(r, 400));
        // 보통 10초 묶음(keepalive 아님)이 날아가는 중 떠남 — 그 요청은 페이지와 같이 끊길 수 있으니 같은 본문으로 다시(keepalive), 수신기가 bid 로 거른다
        k.actReset(); sent.length = 0; hold.length = 0;
        for ( let i = 0; i < 3; i++ ) aPush(k.actBuf, { t: i, k: 'route', page: '/r' + i });
        k.actFlush(false);
        aPush(k.actBuf, { t: 9, k: 'route', page: '/r9' });
        await k.actFlush('leave');
        check('13 보통 묶음 날아가는 중 떠남 — 같은 본문 다시 + 새 bid', sent.length === 3 && ! sent[0].keep && sent[1].raw === sent[0].raw && sent[1].keep && sent[2].body.bid !== sent[0].body.bid && sent[2].body.events.length === 1, sent.map((x) => [x.keep, x.body.bid, x.body.events.length]));
        hold.forEach((r) => r({ ok: true, status: 200, json: async () => ({}) }));
    }
    // ── 14 진단 기록(trace, 1.0.46 명세 4절) — core.js 진단 절을 그대로 올리고 fetch 를 가짜로
    {
        const chunk = cut('    // 진단 기록 (', '    // 활동 기록 (1.0.43');
        const mk = (o, P) => {
            const b = board('/admin');
            const sent = [], rec = { mode: 'ok', status: 200, reason: '' };
            b.ctx.fetch = (u, x) => { sent.push({ u, keep: !! x.keepalive, ct: x.headers?.['Content-Type'], raw: x.body, body: JSON.parse(x.body) }); return rec.mode === 'net' ? Promise.reject(new TypeError('Failed to fetch')) : Promise.resolve({ ok: rec.status < 400, status: rec.status, json: async () => (rec.status < 400 ? { ok: true, saved: 1, bad: 0 } : { ok: false, reason: rec.reason }) }); };
            b.ctx.AbortSignal = { timeout: () => undefined };
            Object.assign(b.ctx, { cfg: { project: 'p' }, setInterval: () => 0, clearInterval, ours: () => false, VERSION: '1.0.45', opts: o || {}, P: P || {} });
            vm.runInContext(chunk, b.ctx);
            b.k.ask = 'http://127.0.0.1:8793'; b.k.linked = true;
            return Object.assign(b, { sent, rec });
        };
        const caps = (c, server) => ({ ok: true, tool: 'kokbar', caps: c, server: server || '1.0.45' });
        // 1 caps 에 trace 가 없으면 안 보낸다 · 쌓지도 않는다
        let a = mk(); a.k.trPing(caps(['ask', 'history']));
        a.k.trace('send.ok', { cid: 'c1', st: 200, ms: 5 }); await a.k.trFlush(false);
        check('14 caps 에 trace 없음 — 안 보냄 · 안 쌓음', a.sent.length === 0 && a.k.trBuf.q.length === 0 && a.k.traceServer === false, [a.sent.length, a.k.trBuf.q.length]);
        // 2 있으면 보낸다 — 꼴 · 허용 칸 · 글 안 실음
        a = mk(); a.k.trPing(caps(['ask', 'trace']));
        a.k.trace('send.fail', { cid: 'c2', ok: false, st: 503, why: 'busy', ms: 9, text: '비밀 문의 글', url: 'http://x/?token=abc' });
        await a.k.trFlush(false);
        const s0 = a.sent[0], e0 = s0?.body.events.find((x) => x.ev === 'send.fail');
        check('14 POST <ask>/trace text/plain · {project,bid,events}', s0 && s0.u === 'http://127.0.0.1:8793/trace' && s0.ct === 'text/plain' && s0.body.project === 'p' && /^[A-Za-z0-9_-]{8,64}$/.test(s0.body.bid) && Array.isArray(s0.body.events), s0);
        check('14 사건 칸 — 허용 목록만(글 · 주소 없음)', e0 && e0.cid === 'c2' && e0.st === 503 && e0.why === 'busy' && e0.ok === false && ! /비밀|token|text|url/.test(JSON.stringify(s0.body)), e0);
        check('14 caps 가 글(쉼표)이어도 trace 를 찾는다', (() => { const x = mk(); x.k.trPing(caps('ask,trace')); return x.k.traceServer === true; })());
        // 3 mount — 수신기 판이 다르면 why=server-<판>
        a = mk(); a.k.trPing(caps(['trace'], '1.0.43')); await a.k.trFlush(false);
        const m = a.sent[0]?.body.events.find((x) => x.ev === 'bar.mount');
        check('14 bar.mount — v=막대판 · 수신기판이 다르면 why=server-<판>', m && m.v === '1.0.45' && m.why === 'server-1.0.43', m);
        a = mk(); a.k.trPing(caps(['trace'], '1.0.45')); await a.k.trFlush(false);
        check('14 bar.mount — 같은 판이면 why 없음', ! ('why' in (a.sent[0]?.body.events.find((x) => x.ev === 'bar.mount') || { why: 1 })));
        // 4 끊겨 있는 동안 들고 있다가 conn.up 뒤 보냄
        a = mk(); a.k.trPing(caps(['trace'])); await a.k.trFlush(false); a.sent.length = 0;
        a.k.linked = false; a.k.trConn('down', '응답 없음'); a.k.trace('chat.gap', { ok: false, why: 'notes' });
        await a.k.trFlush(false); await a.k.trFlush('hide');
        check('14 끊긴 동안은 안 보낸다(들고 있음)', a.sent.length === 0 && a.k.trBuf.q.length === 2, [a.sent.length, a.k.trBuf.q.length]);
        a.k.linked = true; a.k.trConn('up', ''); await a.k.trFlush(false);
        const evs = (a.sent[0]?.body.events || []).map((x) => x.ev);
        check('14 conn.up 뒤 한꺼번에 — conn.down · chat.gap · conn.up', evs.join() === 'conn.down,chat.gap,conn.up', evs);
        // 5 conn.down 연속은 n · 이유 낱말
        a = mk(); a.k.trPing(caps(['trace'])); a.k.trBuf.q.length = 0;
        a.k.trConn('down', '응답 없음', 'timeout'); a.k.trConn('down', '응답 없음', 'timeout'); a.k.trConn('down', '응답 없음', 'timeout'); a.k.trConn('wrong', '다른 프로젝트'); a.k.trConn('down', '옛 응답(서비스 워커 캐시 등)'); a.k.trConn('wait', '');
        const cd = a.k.trBuf.q.filter((x) => x.ev === 'conn.down');
        check('14 conn.down — 같은 이유 연속은 n=3 · 이유 낱말(timeout · project · nonce)', cd.length === 3 && cd[0].n === 3 && cd[0].why === 'timeout' && cd[1].why === 'project' && cd[2].why === 'nonce', cd);
        // 6 링 버퍼 200 · lost · 64KB 안
        a = mk(); a.k.trPing(caps(['trace'])); a.k.trBuf.q.length = 0;
        for ( let i = 0; i < 260; i++ ) a.k.trace('send.ok', { cid: 'c' + i, ok: true, st: 200, ms: i });
        await a.k.trFlush(false);
        const s6 = a.sent[0];
        check('14 200건 넘치면 오래된 것부터 버리고 lost', s6 && s6.body.events.length === 200 && s6.body.lost === 60 && s6.body.events[0].cid === 'c60' && s6.raw.length < 65536, [s6?.body.events.length, s6?.body.lost, s6?.raw.length]);
        // 7 끊긴 뒤 다시 — 같은 bid · 같은 사건, 받은 뒤엔 새 bid
        a = mk(); a.k.trPing(caps(['trace'])); await a.k.trFlush(false); a.sent.length = 0;
        a.k.trace('send.ok', { cid: 'c1', ok: true, st: 200 });
        a.rec.mode = 'net'; await a.k.trFlush(false); a.k.trace('send.ok', { cid: 'c2', ok: true, st: 200 });
        a.rec.mode = 'ok'; await a.k.trFlush(false); await a.k.trFlush(false);
        const [r1, r2, r3] = a.sent;
        check('14 응답 끊김 — 같은 bid · 같은 사건으로 다시, 받은 뒤 새 bid 로 나머지', r1 && r2 && r3 && r1.body.bid === r2.body.bid && JSON.stringify(r1.body.events) === JSON.stringify(r2.body.events) && r3.body.bid !== r1.body.bid && r3.body.events.length === 1, a.sent.map((x) => [x.body.bid, x.body.events.length]));
        // 8 404 off → 그만 보냄 · 409 → 이 묶음 버리고 그만
        a = mk(); a.k.trPing(caps(['trace'])); a.rec.status = 404; a.rec.reason = 'off'; await a.k.trFlush(false);
        a.k.trace('send.ok', { cid: 'c1', ok: true });
        check('14 404 off — 그만 보냄 · 버퍼 비움 · 더 안 쌓음', a.k.traceServer === false && a.k.trBuf.q.length === 0 && ! a.k.trBuf.pend, [a.k.traceServer, a.k.trBuf.q.length]);
        a = mk(); a.k.trPing(caps(['trace'])); a.rec.status = 409; a.rec.reason = 'project'; await a.k.trFlush(false);
        check('14 409 project — 묶음 버리고 그만 보냄', a.k.traceServer === false && ! a.k.trBuf.pend, [a.k.traceServer]);
        // 9 끄기 — opts.trace=false · 'off' · preset trace:false
        for ( const [o, p, nm] of [[{ trace: false }, {}, 'mount({trace:false})'], [{ trace: 'off' }, {}, 'data-trace=off'], [{}, { trace: false }, 'preset trace:false']] ) { const x = mk(o, p); x.k.trPing(caps(['trace'])); x.k.trace('send.ok', { cid: 'c1', ok: true }); await x.k.trFlush(false); check('14 끄기 ' + nm, x.sent.length === 0 && x.k.traceServer === false && x.k.trBuf.q.length === 0, [x.sent.length]); }
        // 10 lite(Atelier preset) — 같은 출처 v1 이 caps 에 trace 를 실으면 <askUrl>/trace (활동 기록과 달리)
        a = mk(); a.k.lite = () => true; a.k.ask = 'http://127.0.0.1:8888/__at/v1'; a.k.trPing({ ok: true, tool: 'atelier', kokbar_compat: 1, caps: ['ask', 'trace'] }); await a.k.trFlush(false);
        check('14 lite — caps 에 trace 가 있으면 <askUrl>/trace 로', a.sent[0]?.u === 'http://127.0.0.1:8888/__at/v1/trace', a.sent.map((x) => x.u));
        a = mk(); a.k.lite = () => true; a.k.trPing({ ok: true, tool: 'atelier', kokbar_compat: 1, caps: ['ask'] }); await a.k.trFlush(false);
        check('14 lite — caps 에 trace 없으면 안 보냄', a.sent.length === 0);
        // 11 떠날 때 keepalive · 예외는 이름만
        a = mk(); a.k.trPing(caps(['trace'])); a.k.trErr(new TypeError('비밀 메시지 user@example.com')); await a.k.trFlush('leave');
        const s11 = a.sent[0], be = s11?.body.events.find((x) => x.ev === 'bar.error');
        check('14 떠날 때 keepalive · bar.error 는 이름만(메시지 없음)', s11 && s11.keep && be && be.why === 'typeerror' && ! /비밀|example/.test(s11.raw), [s11?.keep, be]);
        // 12 send 결과 — 성공 · 실패(HTTP · unknown) · 글 안 실음
        a = mk(); a.k.trPing(caps(['trace'])); a.k.trBuf.q.length = 0;
        a.k.trSend('c1', 12, null); a.k.trSend('c2', 30, Object.assign(new Error('HTTP 503'), { kind: 'http', status: 503, reason: 'busy' })); a.k.trSend('c3', 15000, Object.assign(new Error('x@y.zz'), { kind: 'unknown' }));
        const q12 = a.k.trBuf.q;
        check('14 send.ok · send.fail(st · why) · unknown', q12.length === 3 && q12[0].ev === 'send.ok' && q12[0].ok === true && q12[0].ms === 12 && q12[1].ev === 'send.fail' && q12[1].st === 503 && q12[1].why === 'busy' && q12[2].why === 'unknown' && ! JSON.stringify(q12).includes('@'), q12);
    }
}
