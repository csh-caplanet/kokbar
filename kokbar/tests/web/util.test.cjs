#!/usr/bin/env node
/* 막대 util.js 단위 시험 (1.0.38 퍼징 P3) — 설치 없음. node tests/web/util.test.cjs
 *  1 isWorkHead — 수신기 records.work_head 와 같은 표(tests/server/work_head_cases.json)로 같은 답
 *  2 placeOf — 「확인할 곳:」 뒤 공백이 전각 · em space 여도 값
 *  3 tplOnly — 폭 없는 공백 · 방향 표시는 글로 치지 않는다
 *  6 feedNotice (1.0.39) — 사건 피드 무작위(사건 순서 수천 개 · 탭 둘 · 받기 실패 · 쪽 나눔). 성질: 알림 한 번 · 사람 닫음 · 취소는 안 알림 · 끝난 업무는 결국 알림
 *  7 활동 기록 (1.0.43) — 요소 묘사 · 쿼리 값 버림 · 입력값 안 모음 · 가림 규칙 · 콕바 자기 UI 제외 · 버퍼 500 넘침(오래된 것부터 버리고 수를 셈) · 묶음 꺼내기 · 되돌리기
 *  9 review2 (1.0.43 r48) — S1 · S2 주소 가림은 비밀 이름 「전체」 만(%xx · 대소문자 풀고) · 일반 쿼리 · 해시는 그대로 · pageKey 가 다른 일반 쿼리를 다르게 · S3 떠날 때 날아가는 keepalive 바이트를 빼고 담음
 * 10 Atelier 연동 (link 1, 2026-12-04) — cardHref(이 컴퓨터 주소만 · #card=) · atlShow(한 번도 못 본 수신기면 UI 0) · cardChip(카드 · 상태 · 꺼짐 「(Atelier 꺼짐 · HH:MM 기준)」 · 가림) · atlNotes(preset atelier 세션 말 주소) · pingTool(Atelier v1 /ping 도 연결 — kokbar_compat 1) · LITE_OFF(Atelier 막대가 안 부르는 주소)
 *  8 review1 · 사냥 (1.0.43 r48) — R1 이름의 비밀 이름=값 · %40 이메일 · R2 목록 option 글 · R10 큰 칸 글 먼저 자름 · R3 · R4 · R5 묶음(bid · 떠날 때 버린 수 · 숨김은 남김) · F213 코드 포인트 자르기 · F212 주소 가림
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '../..');
const src = fs.readFileSync(path.join(ROOT, 'web/util.js'), 'utf8');
const ctx = vm.createContext({ location: { origin: 'http://127.0.0.1:8794' }, URL, URLSearchParams, console, setTimeout, clearTimeout, AbortSignal, fetch: () => { throw new Error('no fetch'); } });
vm.runInContext(src + '\n;globalThis.__u = { isWorkHead, placeOf, placeHref, tplOnly: typeof tplOnly === "function" ? tplOnly : null, WORK_TPL, workNotice: typeof workNotice === "function" ? workNotice : null, feedNotice: typeof feedNotice === "function" ? feedNotice : null, wkIsOpen: typeof wkIsOpen === "function" ? wkIsOpen : null, qk, cardHref: typeof cardHref === "function" ? cardHref : null, cardChip: typeof cardChip === "function" ? cardChip : null, atlShow: typeof atlShow === "function" ? atlShow : null, atlNotes: typeof atlNotes === "function" ? atlNotes : null, pingTool: typeof pingTool === "function" ? pingTool : null, LITE_OFF: typeof LITE_OFF === "undefined" ? null : LITE_OFF, hhmm, ign: typeof ign === "function" ? ign : null, textSafe: typeof textSafe === "function" ? textSafe : null, MASKED: typeof MASKED === "undefined" ? null : MASKED, kqBox: typeof kqBox === "function" ? kqBox : null, kqToggle: typeof kqToggle === "function" ? kqToggle : null, KQ_OPEN: typeof KQ_OPEN === "undefined" ? null : KQ_OPEN };', ctx);
const u = ctx.__u;

let bad = 0;
const check = (name, ok, info) => { if ( ! ok ) bad += 1; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : '  — ' + JSON.stringify(info)}`); };

for ( const c of JSON.parse(fs.readFileSync(path.join(ROOT, 'tests/server/work_head_cases.json'), 'utf8')) ) {
    const got = u.isWorkHead(c.text);
    check(`1 isWorkHead ${c.name}`, got === c.work, { got, want: c.work });
}
for ( const [sp, nm] of [[' ', 'space'], ['　', 'ideographic'], [' ', 'em'], ['\t', 'tab'], ['　　', 'two ideographic']] ) {
    const v = u.placeOf(`무엇: x\n확인할 곳:${sp}/admin/a`);
    check(`2 placeOf ${nm}`, v === '/admin/a', v);
    check(`2 placeHref ${nm}`, u.placeHref(v) === 'http://127.0.0.1:8794/admin/a', u.placeHref(v));
}
check('3 tplOnly 있음', typeof u.tplOnly === 'function', typeof u.tplOnly);
if ( u.tplOnly ) {
    check('3 틀 그대로', u.tplOnly(u.WORK_TPL) === true);
    for ( const [z, nm] of [['​', 'ZWSP'], ['‌', 'ZWNJ'], ['‍', 'ZWJ'], ['‎', 'LRM'], ['‏', 'RLM'], ['⁠', 'WJ'], ['﻿', 'BOM'], ['​‏⁠', '섞음']] ) {
        check(`3 tplOnly ${nm}`, u.tplOnly('무엇: ' + z + '\n다 됐다는 기준: \n확인할 곳: ') === true);
    }
    check('3 글 있음', u.tplOnly('무엇: 정산 배치\n다 됐다는 기준: \n확인할 곳: ') === false);
}

// 4 업무 완료 알림 후보 (codex 1.0.38 6차) — 알린 기억(ids)을 2000 개로 잘라도 같은 완료를 다시 알리지 않는다
check('4 workNotice 있음', typeof u.workNotice === 'function');
if ( u.workNotice ) {
    const HUMAN = new Set(['bar', 'inbox']), N = 2001;
    const wk = [], info = {};
    for ( let i = 0; i < N; i++ ) {
        const id = 'a' + String(i).padStart(11, '0');
        wk.push({ id, at: '2026-11-26 10:00', done: true });
        info[u.qk('', id)] = { state: 'done', last: { kind: '완료', ts: '2026-11-26 10:00:30', by: '' } };
    }
    const base = { info, openIds: new Set(), gone: new Set(), byId: new Map(), notesOk: true, nAt: 1000, humanBy: HUMAN };
    // 처음 켠 뒤 생긴 업무 2001 건이 한 차례 사이에 열렸다 닫혔다 — 처음 본 차례는 판정 대기(옛 notes), 다음 차례 최신 notes 로 2001 건 알림
    let s = { since: '2026-11-26 09:59:00', ids: [], known: [], open: [] };
    const r0 = u.workNotice(s, { ...base, wk, now: 2000, nAt: 1000, stamp: '2026-11-26 10:01:00' });
    check('4 처음 본 차례는 대기', r0.all.length === 0 && r0.s.open.length === N, { all: r0.all.length, open: r0.s.open.length });
    const r1 = u.workNotice(JSON.parse(JSON.stringify(r0.s)), { ...base, wk, now: 3000, nAt: 2500, stamp: '2026-11-26 10:01:10' });
    check('4 다음 차례 2001건', r1.all.length === N, r1.all.length);
    // 알린 기억(ids)은 2000 개로 잘렸다 — 새 업무 하나가 더 와도 옛 완료는 다시 후보가 아니다
    const nid = 'b00000000001'; info[u.qk('', nid)] = { state: 'done', last: { kind: '완료', ts: '2026-11-26 10:01:40', by: '' } };
    const wk2 = [...wk, { id: nid, at: '2026-11-26 10:01', done: true }];
    const r2 = u.workNotice(JSON.parse(JSON.stringify(r1.s)), { ...base, wk: wk2, now: 4000, nAt: 3500, stamp: '2026-11-26 10:02:00' });
    const r3 = u.workNotice(JSON.parse(JSON.stringify(r2.s)), { ...base, wk: wk2, now: 5000, nAt: 4500, stamp: '2026-11-26 10:02:10' });
    check('4 그 뒤 두 차례 알림은 새 것 하나뿐', r2.all.length + r3.all.length === 1 && [...r2.all, ...r3.all][0].id === nid, [...r2.all, ...r3.all].map((x) => x.id).slice(0, 3));
    const r4 = u.workNotice(JSON.parse(JSON.stringify(r3.s)), { ...base, wk: wk2, now: 6000, nAt: 5500, stamp: '2026-11-26 10:05:00' });
    check('4 다시 부르면 0', r4.all.length === 0 && r4.old.length === 0, r4.all.length);
    // 열린 id 기억에 있던 것 — done 뒤 notes 로 판정해 한 번, 알린 뒤 열린 id 에서 빠진다
    const oid = 'c00000000001'; info[u.qk('', oid)] = { state: 'done', last: { kind: '진행', ts: '2026-11-26 09:00:00', by: '' } };
    const s4 = { since: '2026-11-26 08:00:00', ids: [], known: [], open: [oid], seen: { [oid]: 500 } };
    const r4o = u.workNotice(s4, { ...base, wk: [{ id: oid, at: '2026-11-26 08:30', done: true }], now: 2000, nAt: 1000, stamp: '2026-11-26 10:06:00' });
    check('4 열린 id 기억의 완료 한 번', r4o.all.length === 1 && ! r4o.s.open.includes(oid), { n: r4o.all.length, open: r4o.s.open });
    const r5 = u.workNotice(JSON.parse(JSON.stringify(r4o.s)), { ...base, wk: [{ id: oid, at: '2026-11-26 08:30', done: true }], now: 3000, nAt: 2500, stamp: '2026-11-26 10:07:00' });
    check('4 다시 부르면 0', r5.all.length === 0, r5.all.length);
}
// 4b 처음 본 업무가 열린 채 수신기 열린 목록(openIds)이 없을 때(켠 직후 · 받기 실패) — 열린 id 기억에도 넣어 완료를 놓치지 않는다 (claude 1.0.38 7차, review7/claude/race.cjs)
if ( u.workNotice ) {
    const H = new Set(['bar', 'inbox']), b = { gone: new Set(), byId: new Map(), notesOk: true, nAt: 5000, humanBy: H };
    let r = u.workNotice(null, { ...b, wk: [], info: {}, openIds: new Set(), now: 1000, stamp: '2026-11-26 10:00:00' });
    let st = JSON.parse(JSON.stringify(r.s));
    const X = { id: 'ab12', at: '2026-11-26 10:01' };
    r = u.workNotice(st, { ...b, wk: [X], info: { [u.qk('', X.id)]: { state: 'sent', last: null } }, openIds: null, now: 2000, stamp: '2026-11-26 10:01:00' });
    st = JSON.parse(JSON.stringify(r.s));
    check('4b 처음 본 열린 업무가 열린 id 기억에', (st.open || []).includes(X.id), st.open);
    const Xd = { ...X, done: true };
    r = u.workNotice(st, { ...b, wk: [Xd], info: { [u.qk('', X.id)]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:03:00' } } }, openIds: new Set(), byId: new Map([[X.id, Xd]]), now: 6000, nAt: 7000, stamp: '2026-11-26 10:04:00' });
    check('4b 그 업무 완료 알림 한 번', r.all.length + r.old.length === 1, { all: r.all.length, old: r.old.length });
}
// 4c 두 조회 사이 새 업무가 생기고 바로 완료 · 그때 notes 는 옛 것 — 다음 차례 최신 notes 로 알림 한 번 (codex 1.0.38 7차)
if ( u.workNotice ) {
    const H = new Set(['bar', 'inbox']), b = { gone: new Set(), notesOk: true, humanBy: H };
    let r = u.workNotice(null, { ...b, wk: [], info: {}, openIds: new Set(), byId: new Map(), now: 1000, nAt: 900, stamp: '2026-11-26 10:00:00' });
    const Y = { id: 'cd34', at: '2026-11-26 10:01', done: true }, yi = u.qk('', Y.id);
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: { [yi]: { state: 'done', last: { kind: '진행', by: 'claude', ts: '2026-11-26 10:01:10' } } }, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 2000, nAt: 1500, stamp: '2026-11-26 10:01:20' });
    check('4c 옛 notes 차례에는 알리지 않고 대기', r.all.length === 0 && r.s.open.includes(Y.id), { all: r.all.length, open: r.s.open });
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:01:30' } } }, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 3000, nAt: 2500, stamp: '2026-11-26 10:01:40' });
    check('4c 최신 notes 로 알림 한 번', r.all.length === 1, r.all.length);
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:01:30' } } }, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 4000, nAt: 3500, stamp: '2026-11-26 10:02:00' });
    check('4c 그 뒤 0', r.all.length === 0, r.all.length);
    // 처음 켠 때 이미 끝나 있던 업무는 알리지 않는다
    const Z = { id: 'ef56', at: '2026-11-26 09:00', done: true };
    let q = u.workNotice(null, { ...b, wk: [Z], info: { [u.qk('', Z.id)]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 09:10:00' } } }, openIds: new Set(), byId: new Map([[Z.id, Z]]), now: 1000, nAt: 900, stamp: '2026-11-26 10:00:00' });
    q = u.workNotice(JSON.parse(JSON.stringify(q.s)), { ...b, wk: [Z], info: { [u.qk('', Z.id)]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 09:10:00' } } }, openIds: new Set(), byId: new Map([[Z.id, Z]]), now: 2000, nAt: 1500, stamp: '2026-11-26 10:00:10' });
    check('4c 켜기 전 끝난 업무는 알리지 않는다', q.all.length === 0 && q.old.length === 0, q.all.length);
}
// 4d 켠 시각과 같은 초에 생겨 진행 — 처음 본 때 이미 끝났고 notes 는 옛 진행(ts <= since). 최신 notes 의 완료로 알림 한 번 (codex 1.0.38 8차)
if ( u.workNotice ) {
    const H = new Set(['bar', 'inbox']), b = { gone: new Set(), notesOk: true, humanBy: H };
    let r = u.workNotice(null, { ...b, wk: [], info: {}, openIds: new Set(), byId: new Map(), now: 1000, nAt: 900, stamp: '2026-11-26 10:00:00' });
    const Y = { id: 'gh78', at: '2026-11-26 10:00', done: true }, yi = u.qk('', Y.id);
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: { [yi]: { state: 'done', last: { kind: '진행', by: 'claude', ts: '2026-11-26 10:00:00' } } }, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 2000, nAt: 1500, stamp: '2026-11-26 10:00:05' });
    check('4d 옛 진행 note 차례에는 대기', r.all.length === 0 && r.s.open.includes(Y.id), { all: r.all.length, open: r.s.open });
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:01' } } }, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 3000, nAt: 2500, stamp: '2026-11-26 10:00:10' });
    check('4d 최신 완료 note 로 알림 한 번', r.all.length === 1, r.all.length);
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:01' } } }, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 4000, nAt: 3500, stamp: '2026-11-26 10:00:20' });
    check('4d 그 뒤 0', r.all.length === 0 && r.old.length === 0, r.all.length);
    // 켠 뒤 처음 보였지만 최신 notes 로도 켜기 전에 끝난 업무(업무 탭에서 옛 기록을 받아 옴) — 알리지 않는다
    const W = { id: 'ij90', at: '2026-11-26 08:00', done: true }, wi = u.qk('', W.id);
    let q = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y, W], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:01' } }, [wi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 08:10:00' } } }, openIds: new Set(), byId: new Map([[W.id, W]]), now: 5000, nAt: 4500, stamp: '2026-11-26 10:01:00' });
    q = u.workNotice(JSON.parse(JSON.stringify(q.s)), { ...b, wk: [Y, W], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:01' } }, [wi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 08:10:00' } } }, openIds: new Set(), byId: new Map([[W.id, W]]), now: 6000, nAt: 5500, stamp: '2026-11-26 10:01:10' });
    check('4d 켜기 전 끝난 옛 업무는 알리지 않는다', q.all.length === 0 && q.old.length === 0 && ! q.s.open.includes(W.id), { all: q.all.length, old: q.old.length, open: q.s.open });
    // 켠 뒤 처음 보였고 note 가 없는 끝난 업무(500줄 밖 옛 기록) — 열린 채 본 적이 없으니 알리지 않는다
    const V = { id: 'kl12', at: '2026-11-01 08:00', done: true };
    let v = u.workNotice(JSON.parse(JSON.stringify(q.s)), { ...b, wk: [Y, W, V], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:01' } }, [wi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 08:10:00' } } }, openIds: new Set(), byId: new Map([[V.id, V]]), now: 7000, nAt: 6500, stamp: '2026-11-26 10:02:00' });
    v = u.workNotice(JSON.parse(JSON.stringify(v.s)), { ...b, wk: [Y, W, V], info: { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:01' } }, [wi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 08:10:00' } } }, openIds: new Set(), byId: new Map([[V.id, V]]), now: 8000, nAt: 7500, stamp: '2026-11-26 10:02:10' });
    check('4d note 없는 옛 완료(열린 채 본 적 없음)는 알리지 않는다', v.all.length === 0 && v.old.length === 0 && ! v.s.open.includes(V.id), { all: v.all.length, old: v.old.length });
}
// 4e 켠 초와 같은 초에 생겨 끝난 업무 — 시각이 초 단위라 since 와 같아도 알린다 (codex 1.0.38 9차)
if ( u.workNotice ) {
    const H = new Set(['bar', 'inbox']), b = { gone: new Set(), notesOk: true, humanBy: H };
    let r = u.workNotice(null, { ...b, wk: [], info: {}, openIds: new Set(), byId: new Map(), now: 1000, nAt: 900, stamp: '2026-11-26 10:00:00' });
    const Y = { id: 'mn34', at: '2026-11-26 10:00', done: true }, yi = u.qk('', Y.id), inf = { [yi]: { state: 'done', last: { kind: '완료', by: 'claude', ts: '2026-11-26 10:00:00' } } };
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: inf, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 2000, nAt: 1500, stamp: '2026-11-26 10:00:02' });
    const r2 = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, wk: [Y], info: inf, openIds: new Set(), byId: new Map([[Y.id, Y]]), now: 3000, nAt: 2500, stamp: '2026-11-26 10:00:04' });
    check('4e 켠 초와 같은 초 완료도 알림 한 번', r.all.length + r2.all.length === 1, [r.all.length, r2.all.length]);
}
// 4f 끝난 업무 5001 건 — 처음 본 기억(known) 상한 5000 · 알린 기억 2000 에서 밀린 것이 다시 후보가 되어 또 알리지 않는다. 다섯 차례 알림 0 · 5001 · 0 · 0 · 0 (codex 1.0.38 10차)
if ( u.workNotice ) {
    const N = 5001, wk = [], info = {};
    for ( let i = 0; i < N; i++ ) {
        const id = 'f' + String(i).padStart(11, '0');
        wk.push({ id, at: '2026-11-26 10:00', done: true });
        info[u.qk('', id)] = { state: 'done', last: { kind: '완료', ts: '2026-11-26 10:00:30', by: '' } };
    }
    const b = { wk, info, openIds: new Set(), gone: new Set(), byId: new Map(wk.map((a) => [a.id, a])), notesOk: true, humanBy: new Set(['bar', 'inbox']) };
    let s = { since: '2026-11-26 09:59:00', ids: [], known: [], open: [] };
    const got = [];
    for ( let i = 0; i < 5; i++ ) {
        const r = u.workNotice(JSON.parse(JSON.stringify(s)), { ...b, now: 2000 + i * 1000, nAt: 1500 + i * 1000, stamp: '2026-11-26 10:01:0' + i });
        got.push(r.all.length + r.old.length);
        s = r.s;
    }
    check('4f 5001건 다섯 차례 알림 0 · 5001 · 0 · 0 · 0', JSON.stringify(got) === JSON.stringify([0, N, 0, 0, 0]), got);
}
// 4g 2001 건 알린 뒤 옛 탭의 열린 목록(openIds, 이미 끝난 id 들)이 다시 들어와도 — 알린 기억 2000 에서 밀린 것을 또 알리지 않는다. 0 · 0 · 0 (codex 1.0.38 11차)
if ( u.workNotice ) {
    const N = 2001, wk = [], info = {};
    for ( let i = 0; i < N; i++ ) {
        const id = 'g' + String(i).padStart(11, '0');
        wk.push({ id, at: '2026-11-26 10:00', done: true });
        info[u.qk('', id)] = { state: 'done', last: { kind: '완료', ts: '2026-11-26 10:00:30', by: '' } };
    }
    const b = { wk, info, gone: new Set(), byId: new Map(wk.map((a) => [a.id, a])), notesOk: true, humanBy: new Set(['bar', 'inbox']) };
    let s = { since: '2026-11-26 09:59:00', ids: [], known: [], open: [] };
    let r = u.workNotice(s, { ...b, openIds: new Set(), now: 2000, nAt: 1500, stamp: '2026-11-26 10:01:00' });
    r = u.workNotice(JSON.parse(JSON.stringify(r.s)), { ...b, openIds: new Set(), now: 3000, nAt: 2500, stamp: '2026-11-26 10:01:01' });
    check('4g 먼저 2001 건 알림', r.all.length === N, r.all.length);
    const stale = new Set(wk.map((a) => a.id)), got = [];
    s = r.s;
    for ( let i = 0; i < 3; i++ ) {
        r = u.workNotice(JSON.parse(JSON.stringify(s)), { ...b, openIds: i === 0 ? stale : new Set(), now: 4000 + i * 1000, nAt: 3500 + i * 1000, stamp: '2026-11-26 10:01:1' + i });
        got.push(r.all.length + r.old.length); s = r.s;
    }
    check('4g 옛 openIds 뒤 세 차례 알림 0 · 0 · 0', JSON.stringify(got) === '[0,0,0]', got);
}
// 5 업무 탭 「열림 n」 과 정렬이 같은 판정 (claude 1.0.38 6차)
check('5 wkIsOpen 있음', typeof u.wkIsOpen === 'function');
if ( u.wkIsOpen ) {
    check('5 진행 정보가 이긴다(끝남)', u.wkIsOpen({ done: false }, { state: 'done' }) === false);
    check('5 진행 정보가 이긴다(열림)', u.wkIsOpen({ done: true }, { state: 'doing' }) === true);
    check('5 진행 정보 없으면 done', u.wkIsOpen({ done: true }, undefined) === false);
    check('5 진행 정보 없으면 열림', u.wkIsOpen({ done: false }, undefined) === true);
    check('5 취소', u.wkIsOpen({ done: false, canceled: true }, undefined) === false && u.wkIsOpen({ done: false }, { state: 'cancel' }) === false);
}

// 6 feedNotice — 사건 피드 무작위 (1.0.39, docs/work-notify.md)
check('6 feedNotice 있음', typeof u.feedNotice === 'function');
if ( u.feedNotice ) {
    // 수신기 흉내: 업무가 끝날 때마다 사건 하나(seq 1 부터). 쪽 크기 PAGE · more
    let seed = Number(process.env.KB_SEED || 39);
    const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
    const pickOf = (a) => a[Math.floor(rnd() * a.length)];
    let runs = 0, steps = 0, bad6 = [];
    for ( let run = 0; run < 60; run++ ) {
        runs++;
        const PAGE = 1 + Math.floor(rnd() * 5), epoch = 'e' + run;
        const feed = [];                    // 사건
        let open = 0;                       // 열린 업무 수(이름만)
        const store = { v: null };          // 탭 둘이 같이 쓰는 localStorage
        const tabs = [{ mem: null, failStore: false }, { mem: null, failStore: run % 7 === 3 }];   // 둘째 탭은 가끔 저장이 안 된다
        const told = new Map();             // ask → [탭 번호…]
        const firstAt = [null, null];       // 탭마다 처음 피드를 본 때의 last — 그 뒤 사건만 알릴 몫
        const read = (t) => t.mem ? { ...t.mem } : (store.v ? { ...store.v } : null);
        const write = (t, s) => { if ( t.failStore ) t.mem = s; else { store.v = s; t.mem = null; } };
        const serve = (since) => {
            const last = feed.length;
            if ( since === null ) return { epoch, last, events: [], more: false };
            const ev = feed.filter((e) => e.seq > since);
            return { epoch, last, events: ev.slice(0, PAGE), more: ev.length > PAGE };
        };
        const turn = (ti) => {   // 한 탭의 한 차례 (Web Locks 안 — 차례가 겹치지 않는다)
            const t = tabs[ti];
            for ( let r = 0; r < 50; r++ ) {
                const s0 = read(t);
                if ( rnd() < 0.15 ) return;   // 받기 실패 · 시간 초과
                const j = JSON.parse(JSON.stringify(serve(s0 ? s0.seq : null)));
                const res = u.feedNotice(s0, j);
                if ( firstAt[ti] === null ) firstAt[ti] = j.last;
                if ( res.write ) write(t, res.s);
                res.tell.forEach((e) => told.set(e.ask, [...(told.get(e.ask) || []), ti]));
                if ( ! res.again ) return;
            }
        };
        for ( let i = 0; i < 80; i++ ) {
            steps++;
            const x = rnd();
            if ( x < 0.25 ) open++;
            else if ( x < 0.55 && open ) { open--; const who = pickOf(['session', 'session', 'unknown', 'human']), end = who === 'human' && rnd() < 0.4 ? '취소' : pickOf(['완료', '완료', '안 함']); feed.push({ seq: feed.length + 1, ts: 't' + i, ask: 'w' + run + '-' + feed.length, end, who, by: who === 'human' ? 'bar' : '', what: 'x' }); }
            else turn(rnd() < 0.5 ? 0 : 1);
        }
        // 끝에 받기가 되는 차례를 넉넉히 — 끝난 업무는 결국 알린다
        for ( let i = 0; i < 40; i++ ) turn(i % 2);
        const seenBy = Math.min(...firstAt.map((v) => v === null ? Infinity : v));
        for ( const e of feed ) {
            const got = told.get(e.ask) || [];
            const quiet = e.who === 'human' || e.end === '취소';
            if ( quiet && got.length ) bad6.push(['사람 닫음 · 취소를 알림', run, e]);
            if ( ! quiet && e.seq > seenBy && got.length === 0 ) bad6.push(['끝난 업무를 끝내 안 알림', run, e, firstAt]);
            const per = [0, 1].map((ti) => got.filter((x) => x === ti).length);
            if ( per.some((n) => n > 1) ) bad6.push(['한 탭에서 두 번', run, e, got]);
            if ( ! tabs[1].failStore && got.length > 1 ) bad6.push(['탭 둘이 같은 완료를 두 번', run, e, got]);
        }
    }
    check(`6 피드 무작위 ${runs}판 · 사건 순서 ${steps}개 — 알림 한 번 · 사람 닫음 안 알림 · 결국 알림`, bad6.length === 0 && steps >= 3000, bad6.slice(0, 3));
    // 6b 처음 · 다른 epoch · 파일이 줄었다 → 조용히
    const r1 = u.feedNotice(null, { epoch: 'a', last: 5, events: [{ seq: 5, who: 'session', end: '완료', ask: 'x' }], more: false });
    check('6b 처음은 조용히 지금 끝으로', r1.tell.length === 0 && r1.s.seq === 5 && r1.write, r1);
    const r2 = u.feedNotice({ epoch: 'a', seq: 5 }, { epoch: 'b', last: 2, events: [{ seq: 1, who: 'session', end: '완료', ask: 'x' }] });
    check('6b 다른 epoch 은 조용히', r2.tell.length === 0 && r2.s.epoch === 'b' && r2.s.seq === 2, r2);
    const r3 = u.feedNotice({ epoch: 'a', seq: 9 }, { epoch: 'a', last: 4, events: [] });
    check('6b 줄어든 피드는 조용히 last 로', r3.tell.length === 0 && r3.s.seq === 4, r3);
    const r4 = u.feedNotice({ epoch: 'a', seq: 1 }, { epoch: 'a', last: 4, events: [{ seq: 2, who: 'session', end: '안 함', ask: 'p' }, { seq: 3, who: 'human', end: '완료', ask: 'q' }, { seq: 4, who: 'unknown', end: '완료', ask: 'r' }], more: true });
    check('6b 안 함 · unknown 은 알리고 사람은 안 알림 · more 면 다시', JSON.stringify(r4.tell.map((e) => e.ask)) === '["p","r"]' && r4.s.seq === 4 && r4.again, r4);
}
// 7 활동 기록 (1.0.43) — 막대 util.js 의 순수 함수. 가짜 요소(tagName · id · getAttribute · parentElement · textContent · closest('[data-kokbar]'))로 본다
{
    const A = vm.runInContext('({ actMask: typeof actMask === "function" ? actMask : null, actPage: typeof actPage === "function" ? actPage : null, actDescribe: typeof actDescribe === "function" ? actDescribe : null, actClick: typeof actClick === "function" ? actClick : null, actBuf: typeof actBuf === "function" ? actBuf : null, actPush: typeof actPush === "function" ? actPush : null, actTake: typeof actTake === "function" ? actTake : null, actPutBack: typeof actPutBack === "function" ? actPutBack : null, ACT_MAX: typeof ACT_MAX === "number" ? ACT_MAX : null })', ctx);
    check('7 활동 함수 있음', Object.values(A).every((f) => f !== null), Object.keys(A).filter((x) => A[x] === null));
    // 가짜 요소 — tag, attrs, text, kids(자식), props(type · value · isContentEditable …)
    const mk = (tag, attrs = {}, text = '', kids = [], props = {}) => {
        const el = { tagName: tag.toUpperCase(), id: attrs.id || '', className: attrs.class || '', parentElement: null, children: kids, ...props,
            getAttribute: (n) => (n in attrs ? String(attrs[n]) : null), hasAttribute: (n) => n in attrs,
            get textContent() { return text + kids.map((c) => c.textContent).join(''); },
            closest(sel) { for ( let x = this; x; x = x.parentElement ) { if ( sel === '[data-kokbar]' ? x.hasAttribute('data-kokbar') : sel === '[data-kokbar-ignore]' ? x.hasAttribute('data-kokbar-ignore') : false ) return x; } return null; },
            querySelector(sel) { const walk = (n) => { for ( const c of n.children ) { const t = c.tagName.toLowerCase(); if ( /input|textarea|select/.test(t) || c.isContentEditable ) return c; const r = walk(c); if ( r ) return r; } return null; }; return sel ? walk(this) : null; } };
        kids.forEach((c) => { c.parentElement = el; });
        return el;
    };
    if ( Object.values(A).every((f) => f !== null) ) {
        // 가림 규칙 — 막대 동작 기록(maskBits)과 같은 꼴: 이메일 · 휴대전화 · uuid · 긴 토큰 · 5자리 넘는 숫자
        check('7 가림 이메일 · 전화 · 숫자', A.actMask('메일 kim@ex.co 전화 010-1234-5678 회원 1234567 2024') === '메일 ***@*** 전화 *** 회원 *** 2024', A.actMask('메일 kim@ex.co 전화 010-1234-5678 회원 1234567 2024'));
        check('7 가림 uuid · 토큰', A.actMask('a 123e4567-e89b-12d3-a456-426614174000 b abcDEF1234567890xyzQ1 newsletter-builder-v2') === 'a *** b *** newsletter-builder-v2', A.actMask('a 123e4567-e89b-12d3-a456-426614174000 b abcDEF1234567890xyzQ1 newsletter-builder-v2'));
        // 쿼리 값 · 해시 버림 — 키 이름만, 경로의 긴 숫자 · %40 이메일도 가림
        const pg = A.actPage('http://127.0.0.1:8794/admin/user/1234567?q=비밀&token=abc123&page=2&q=x#section');
        check('7 쿼리 값 버림', pg === '/admin/user/***?q&token&page', pg);
        check('7 경로 %40 이메일 가림', A.actPage('http://h/u/kim%40ex.co/a') === '/u/***@***/a', A.actPage('http://h/u/kim%40ex.co/a'));
        check('7 쿼리 없으면 경로만', A.actPage('http://h/a/b?') === '/a/b' && A.actPage('nonsense url', 'http://h/') === '/nonsense url', [A.actPage('http://h/a/b?'), A.actPage('nonsense url', 'http://h/')]);
        // 요소 묘사 — 단추 안 아이콘을 눌러도 단추, 이름은 aria-label > 보이는 글 40자
        const icon = mk('svg');
        const btn = mk('button', { id: 'save-btn', class: 'btn primary' }, '  저장   하기  ', [icon]);
        const main = mk('main', { id: 'app' }, '', [btn]);
        const d = A.actDescribe(icon);
        check('7 묘사 단추', d && d.tag === 'button' && d.id === 'save-btn' && d.name === '저장 하기' && d.sel === 'main#app > button#save-btn', d);
        const lab = mk('a', { 'aria-label': '회원 1234567 보기', role: 'link' }, '긴 글 '.repeat(30));
        mk('nav', {}, '', [lab]);
        const dl = A.actDescribe(lab);
        check('7 묘사 aria-label · 가림 · role', dl.name === '회원 *** 보기' && dl.role === 'link', dl);
        const igb = mk('button', { 'data-kokbar-ignore': '', id: 'ASECRET' }, 'ASECRET');
        check('11 활동 기록 — 가림 단추는 이름이 (가림)', A.actDescribe(igb).name === '(가림)' && ! JSON.stringify(A.actDescribe(igb)).includes('ASECRET'), A.actDescribe(igb));
        const long = mk('div', { role: 'button' }, '가'.repeat(80));
        check('7 이름 40자', A.actDescribe(long).name.length === 40, A.actDescribe(long).name.length);
        // 입력값 안 모음 — input · textarea · select 의 value · 글자, contenteditable 안 글, 비밀번호 칸 이름표
        const inp = mk('input', { type: 'text', name: 'q', placeholder: '찾기' }, '', [], { type: 'text', value: '내가 친 글 SECRET1' });
        const ta = mk('textarea', { 'aria-label': '메모' }, '기본 글 SECRET2', [], { value: '쓴 글 SECRET3' });
        const sel = mk('select', {}, '선택지 SECRET4', [], { value: 'SECRET5' });
        const ce = mk('p', {}, '편집 중 글 SECRET6', [], { isContentEditable: true });
        mk('div', { contenteditable: 'true' }, '', [ce], { isContentEditable: true });
        const pw = mk('input', { type: 'password', 'aria-label': '비밀번호 SECRET7', id: 'pw' }, '', [], { type: 'password', value: 'SECRET8' });
        const pwLab = mk('label', { for: 'pw' }, '비밀번호 SECRET9', [], { control: pw });
        const wrap = mk('div', { role: 'button' }, '감싼 칸 ', [mk('textarea', {}, 'SECRET10', [], { value: 'SECRET11' })]);
        const got = [inp, ta, sel, ce, pw, pwLab, wrap].map((x) => A.actDescribe(x));
        const all = JSON.stringify(got);
        check('7 입력값 · 글자 안 모음', ! /SECRET/.test(all), all);
        check('7 입력 칸은 aria-label 만', got[1].name === '메모' && got[0].name === '' && got[0].tag === 'input', got.slice(0, 2));
        // 콕바 자기 UI 제외 — 막대 host(data-kokbar) 안 · 이벤트 target 이 host 면 null
        const host = mk('kokbar-bar', { 'data-kokbar': 'bar' }, '', [mk('button', {}, '보내기')]);
        const inner = host.children[0];
        const ev = (t, target) => ({ composedPath: () => [t], target: target || t, clientX: 720, clientY: 450 });
        check('7 콕바 UI 제외', A.actClick(ev(inner), 1440, 900, 'http://h/a', 5) === null && A.actClick(ev(mk('span'), host), 1440, 900, 'http://h/a', 5) === null);
        const c1 = A.actClick(ev(icon), 1440, 900, 'http://h/admin?id=7#x', 1234);
        check('7 클릭 한 건', c1 && c1.k === 'click' && c1.t === 1234 && c1.page === '/admin?id' && c1.x === 0.5 && c1.y === 0.5 && c1.el.name === '저장 하기', c1);
        check('7 클릭 칸은 허용 목록뿐', JSON.stringify(Object.keys(c1)) === '["t","k","page","el","x","y"]' && JSON.stringify(Object.keys(c1.el)) === '["tag","id","role","name","sel"]', [Object.keys(c1), Object.keys(c1.el)]);
        const cx = A.actClick({ composedPath: () => [icon], target: icon, clientX: 1, clientY: 2 }, 3, 7, 'http://h/', 1);
        check('7 x · y 소수 셋', cx.x === 0.333 && cx.y === 0.286, [cx.x, cx.y]);
        // 버퍼 — 500 넘으면 오래된 것부터 버리고 dropped 를 센다. 키 · 스크롤은 같은 페이지 5초 안이면 n 을 더한다
        check('7 ACT_MAX 500', A.ACT_MAX === 500, A.ACT_MAX);
        const b = A.actBuf();
        for ( let i = 0; i < 520; i++ ) A.actPush(b, { t: i * 10000, k: 'click', page: '/p', el: { tag: 'a', id: '', role: '', name: String(i), sel: 'a' } });
        check('7 버퍼 500 넘침', b.q.length === 500 && b.dropped === 20 && b.q[0].el.name === '20' && b.q[499].el.name === '519', [b.q.length, b.dropped, b.q[0].el.name]);
        const kb = A.actBuf();
        A.actPush(kb, { t: 1000, k: 'key', page: '/p', n: 1 }); A.actPush(kb, { t: 3000, k: 'key', page: '/p', n: 1 }); A.actPush(kb, { t: 9000, k: 'key', page: '/p', n: 1 });
        A.actPush(kb, { t: 9100, k: 'key', page: '/q', n: 1 }); A.actPush(kb, { t: 9200, k: 'scroll', page: '/q', n: 1 });
        check('7 키 묶기', JSON.stringify(kb.q.map((x) => [x.k, x.page, x.n])) === '[["key","/p",2],["key","/p",1],["key","/q",1],["scroll","/q",1]]', kb.q);
        // 묶음 꺼내기 — 최대 건수 · 바이트, 남은 것은 버퍼에. dropped 는 묶음에 실리고 0 으로
        const t1 = A.actTake(b, 1000, 1e9);
        check('7 꺼내기 전부', t1.events.length === 500 && t1.dropped === 20 && b.q.length === 0 && b.dropped === 0, [t1.events.length, t1.dropped, b.q.length]);
        // 되돌리기(보내기 실패) — 앞에 다시 넣고, 그사이 쌓인 것과 합쳐 500 을 넘으면 오래된 것부터 버린다
        for ( let i = 0; i < 30; i++ ) A.actPush(b, { t: 9e9 + i * 10000, k: 'route', page: '/n' + i });
        A.actPutBack(b, t1);
        check('7 되돌리기 · 넘침', b.q.length === 500 && b.dropped === 20 + 30 && b.q[499].page === '/n29' && b.q[0].el.name === '50', [b.q.length, b.dropped, b.q[0].el?.name]);
        const t2 = A.actTake(b, 1000, 4000);
        check('7 바이트 한도', t2.events.length > 0 && JSON.stringify(t2.events).length <= 4000 && b.q.length === 500 - t2.events.length, [t2.events.length, JSON.stringify(t2.events).length]);
        const t3 = A.actTake(b, 7, 1e9);
        check('7 건수 한도', t3.events.length === 7 && t3.dropped === 0, [t3.events.length, t3.dropped]);
    }
}
// 8 review1 · 사냥 (1.0.43 r48) — 실패를 먼저 본 칸(r48/impl/failfirst-r2-client.log)
{
    const has = (n) => vm.runInContext(`typeof ${n} !== 'undefined'`, ctx);
    const names = ['actMask', 'actDescribe', 'actNext', 'actDone', 'actLeave', 'actBuf', 'actPush', 'actTrim', 'cpCut', 'hrefMask', 'short'];
    const miss = names.filter((n) => ! has(n));
    check('8 함수 있음', ! miss.length, miss);
    const A = {};
    names.filter(has).forEach((n) => { A[n] = vm.runInContext(n, ctx); });
    const lone = (t) => /[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/.test(t);
    const mk = (tag, attrs = {}, text = '', kids = [], props = {}) => {
        const el = { tagName: tag.toUpperCase(), id: attrs.id || '', className: attrs.class || '', parentElement: null, children: kids, ...props,
            getAttribute: (n) => (n in attrs ? String(attrs[n]) : null), hasAttribute: (n) => n in attrs,
            get textContent() { return text + kids.map((c) => c.textContent).join(''); },
            closest(sel) { const list = sel.split(',').map((x) => x.trim()); for ( let x = this; x; x = x.parentElement ) { if ( list.some((q) => q === '[data-kokbar]' ? x.hasAttribute('data-kokbar') : x.tagName.toLowerCase() === q) ) return x; } return null; },
            querySelector(sel) { const walk = (n) => { for ( const c of n.children ) { const t = c.tagName.toLowerCase(); if ( /input|textarea|select/.test(t) || c.isContentEditable ) return c; const r = walk(c); if ( r ) return r; } return null; }; return sel ? walk(this) : null; } };
        kids.forEach((c) => { c.parentElement = el; });
        return el;
    };
    if ( A.actMask && A.actDescribe ) {
        // R1 — aria-label 의 password= · token= · %40 이메일 (codex review1 재현)
        const b1 = mk('button', { 'aria-label': 'password=Hunter2 token=abc a%40b.co' }, '');
        const n1 = A.actDescribe(b1).name;
        check('8 R1 이름의 비밀 이름=값 · %40 이메일 가림', ! /Hunter2|abc|a@b\.co|a%40b/.test(n1), n1);
        const n1b = A.actMask('Authorization: Bearer SYNTHETICtok9 api_key: "k-SYN" secret=xyz 저장');
        check('8 R1 Authorization · Bearer · api_key · secret 가림, 평범한 글은 남김', ! /SYNTHETIC|k-SYN|xyz/.test(n1b) && /저장$/.test(n1b), n1b);
        check('8 R1 깨진 %xx 조각이 섞여도 %40 이메일 가림', ! /a@b\.co|a%40b/.test(A.actMask('x %ZZ a%40b.co %FF')), A.actMask('x %ZZ a%40b.co %FF'));
        // R2 — 목록형 select · multiple 의 option 글, datalist 안 글
        const o1 = mk('option', { value: 'v1' }, '김영희 고객');
        const s1 = mk('select', { id: 's', size: '4' }, '', [o1, mk('option', {}, '비밀 메모 A')]);
        mk('form', {}, '', [s1]);
        const dl = mk('datalist', { id: 'dl' }, '', [mk('option', {}, '박철수')]);
        const got2 = [A.actDescribe(o1), A.actDescribe(s1.children[1]), A.actDescribe(dl.children[0])];
        check('8 R2 option · datalist 안 글 안 모음', got2.every((x) => x && x.name === '') && got2[0].tag === 'option', got2);
        // R10 — 큰 칸 글을 누르면 가리기 전에 자른다 (gemini — 재 봄: 이메일 꼴 정규식이 「a…a@」 에서 제곱으로 느려 3만 자 0.4초 · 100만 자 수 분)
        const big = mk('div', { role: 'button' }, 'a'.repeat(30000) + '@ ' + ('가나다 kim@ex.co 1234567 ').repeat(40000));
        const t0 = Date.now();
        const d10 = A.actDescribe(big);
        const ms = Date.now() - t0;
        check('8 R10 큰 칸 글(a×3만 + @ · 1MB) — 50ms 안 · 이름 40자', ms < 50 && [...d10.name].length <= 40, { ms, len: d10.name.length });
    }
    if ( A.actNext && A.actLeave && A.actDone ) {
        const long = (i) => ({ t: i, k: 'click', page: '/p', el: { tag: 'button', id: '', role: '', name: '가'.repeat(40), sel: 'main#app > section.list > button.' + 'x'.repeat(60) + i } });
        let seq = 0;
        const bid = () => 'bidtest' + String(++seq).padStart(4, '0');
        // R3 — 실패한 묶음은 같은 bid 그대로 다시 (응답만 끊겨도 수신기가 한 번만 남긴다)
        const b = A.actBuf();
        for ( let i = 0; i < 3; i++ ) A.actPush(b, long(i));
        const x1 = A.actNext(b, 1000, 60000, bid);
        A.actPush(b, long(9));
        const x2 = A.actNext(b, 1000, 60000, bid);
        check('8 R3 실패한 묶음은 같은 bid · 같은 사건으로 다시', x1 && x2 === x1 && x1.bid === 'bidtest0001' && x1.events.length === 3 && b.q.length === 1, [x1?.bid, x2?.bid, x1?.events.length, b.q.length]);
        A.actDone(b, x1);
        const x3 = A.actNext(b, 1000, 60000, bid);
        check('8 R3 보낸 뒤에는 새 bid', x3 && x3.bid === 'bidtest0002' && x3.events.length === 1, x3);
        A.actDone(b, x3);
        check('8 R3 bid 꼴 [A-Za-z0-9_-]{8,64}', /^[A-Za-z0-9_-]{8,64}$/.test(vm.runInContext('actBid()', ctx)), vm.runInContext('typeof actBid === "function" ? actBid() : null', ctx));
        // R4 — 떠날 때(pagehide) 500건: 보낸 수 + 버린 수(같은 묶음에 실림) = 500
        const c = A.actBuf();
        for ( let i = 0; i < 500; i++ ) A.actPush(c, long(i));
        const lvs = A.actLeave(c, 60000, bid, false), lv = Array.isArray(lvs) ? lvs[0] : lvs;
        check('8 R4 떠날 때 events + dropped = 500 · 버퍼 빔', Array.isArray(lvs) && lvs.length === 1 && lv && lv.events.length + lv.dropped === 500 && lv.events.length > 0 && JSON.stringify(lv).length <= 61000 && c.q.length === 0 && c.dropped === 0, [lv?.events.length, lv?.dropped, c.q.length]);
        // R5 — 탭 숨김은 보통 묶음(60KB)만 보내고 나머지는 버퍼에 남긴다 — 버림은 떠날 때만
        const e = A.actBuf();
        for ( let i = 0; i < 500; i++ ) A.actPush(e, long(i));
        const h1 = A.actNext(e, 1000, 60000, bid);
        check('8 R5 숨김 묶음은 60KB 안 · 나머지는 버퍼에 그대로 · 버린 수 0', h1.events.length + e.q.length === 500 && h1.dropped === 0 && e.dropped === 0 && JSON.stringify(h1.events).length <= 60000, [h1.events.length, e.q.length, e.dropped]);
        // 남은 묶음(pend)이 있을 때 떠나면 — (r48 r2 감독 지적) 남은 묶음은 처음 보낸 그대로(같은 bid · 같은 사건 · 같은 dropped), 버퍼의 새 사건은 새 bid 로 따로.
        //   둘이 60KB 안에 다 못 들어가면 새 쪽을 버린 수로. 전에는 그 bid 로 합쳐 보내 수신기가 이미 받은 묶음이면 버퍼 몫까지 거르고 잃었다
        const h1copy = JSON.stringify(h1);
        const lv2 = A.actLeave(e, 60000, bid, false);
        const two = Array.isArray(lv2) ? lv2 : [lv2];
        const size2 = two.reduce((a, x) => a + JSON.stringify(x).length, 0);
        check('8 떠날 때 남은 묶음은 처음 그대로 · 새 사건은 새 bid 로 따로', two.length === 2 && JSON.stringify(two[0]) === h1copy && two[1].bid !== h1.bid, two.map((x) => [x.bid, x.events.length, x.dropped]));
        check('8 떠날 때 둘 합쳐 60KB 안 · 보낸 수 + 버린 수 = 500', two.length === 2 && size2 <= 61000 && two[0].events.length + two[1].events.length + two[1].dropped === 500, [size2, two.map((x) => [x.events.length, x.dropped])]);
        const m = A.actBuf();
        for ( let i = 0; i < 3; i++ ) A.actPush(m, long(i));
        const pm = A.actNext(m, 1000, 60000, bid), pmCopy = JSON.stringify(pm);
        A.actPush(m, long(50)); A.actPush(m, long(51));
        const lvm = A.actLeave(m, 60000, bid, false);
        check('8 떠날 때(작음) — 남은 묶음 그대로 + 새 묶음 2건 · 버림 0', Array.isArray(lvm) && lvm.length === 2 && JSON.stringify(lvm[0]) === pmCopy && lvm[1].events.length === 2 && ! lvm[1].dropped && m.pend === null && m.q.length === 0, Array.isArray(lvm) ? lvm.map((x) => [x.bid, x.events.length]) : lvm);
        const f = A.actBuf();
        for ( let i = 0; i < 5; i++ ) A.actPush(f, long(i));
        const p5 = A.actNext(f, 1000, 60000, bid);
        A.actPush(f, long(7));
        const lv3s = A.actLeave(f, 60000, bid, true), lv3 = Array.isArray(lv3s) ? lv3s[0] : lv3s;
        check('8 날아가는 중인 묶음은 건드리지 않고 버퍼만 새 bid', Array.isArray(lv3s) && lv3s.length === 1 && lv3.bid !== p5.bid && lv3.events.length === 1 && f.pend === p5, [lv3.bid, p5.bid, lv3.events.length]);
        // 500 한도는 남은 묶음까지 합쳐 센다
        const g = A.actBuf();
        for ( let i = 0; i < 300; i++ ) A.actPush(g, { t: i, k: 'route', page: '/r' + i });
        A.actNext(g, 1000, 1e9, bid);
        for ( let i = 0; i < 300; i++ ) A.actPush(g, { t: 1000 + i, k: 'route', page: '/s' + i });
        check('8 한도 500 = 남은 묶음 + 버퍼', g.pend.events.length + g.q.length === 500 && g.dropped === 100, [g.pend.events.length, g.q.length, g.dropped]);
    }
    if ( A.cpCut && A.short ) {
        // F213 — 이모지(서로게이트 쌍)를 반으로 자르지 않는다. 자르기는 코드 포인트로
        const em = 'ab' + '😀'.repeat(30);
        check('8 F213 cpCut 코드 포인트 · 홀로 선 서로게이트 없음', [...A.cpCut(em, 5)].length === 5 && ! lone(A.cpCut(em, 5)) && A.cpCut('abc', 5) === 'abc', A.cpCut(em, 5));
        const sh = A.short('가' + '😀'.repeat(200), 79);
        check('8 F213 short — 홀로 선 서로게이트 없음', ! lone(sh) && sh.endsWith('…'), sh.slice(-4));
        const nm = A.actMask('x' + '😀'.repeat(60));
        const d = A.actDescribe(mk('button', {}, 'x' + '😀'.repeat(60)));
        check('8 F213 활동 이름 40 코드 포인트 · 홀로 선 것 없음', ! lone(d.name) && [...d.name].length === 40, [d.name.length]);
        void nm;
    }
    if ( A.hrefMask ) {
        // F212 — 문의 「주소:」 · 기록 url · ASK 줄: 비밀 이름 쿼리 값과 해시 토큰만 가림. 경로 · 일반 쿼리 · ?ask= 는 그대로
        const h = 'http://127.0.0.1:8794/hunt/hunt.html?ask=http://127.0.0.1:8793&chat=off&token=Zq81Lm2Xv93Nb7RtQwEr&email=hong%40example.test&phone=01012345678&id=7#access_token=Zq81hashTokenValue99&state=x';
        const m = A.hrefMask(h);
        check('8 F212 비밀 이름 쿼리 값 · 해시 토큰 가림', ! /Zq81|hong|01012345678/.test(m), m);
        check('8 F212 경로 · 일반 쿼리 · ?ask= 는 그대로', m.startsWith('http://127.0.0.1:8794/hunt/hunt.html?ask=http://127.0.0.1:8793&chat=off&token=***') && /&id=7#access_token=\*\*\*&state=x$/.test(m), m);
        check('8 F212 해시 라우트 · kokbar-pins 는 그대로', A.hrefMask('http://h/a#/users/12?tab=2') === 'http://h/a#/users/12?tab=2' && A.hrefMask('http://h/a#kokbar-pins=ab12') === 'http://h/a#kokbar-pins=ab12', [A.hrefMask('http://h/a#/users/12?tab=2')]);
        // (r48 review2 S1 로 바뀜) 통째로 긴 해시는 #chart2024summary-sales 같은 화면 이름과 못 가른다 — key=값 꼴이 아니면 그대로
        check('8 F212 해시가 key=값 꼴이 아니면 그대로(긴 글자여도)', A.hrefMask('http://h/cb#eyJhbGciOiJIUzI1NiJ9abc123DEF456') === 'http://h/cb#eyJhbGciOiJIUzI1NiJ9abc123DEF456', A.hrefMask('http://h/cb#eyJhbGciOiJIUzI1NiJ9abc123DEF456'));
    }
}
// 9 review2 (1.0.43 r48) — 실패를 먼저 본 칸(r48/impl/failfirst-r3-S1S2.log · failfirst-r3-S3.log)
{
    const has = (n) => vm.runInContext(`typeof ${n} !== 'undefined'`, ctx);
    const get = (n) => (has(n) ? vm.runInContext(n, ctx) : null);
    const hrefMask = get('hrefMask'), pageKey = get('pageKey'), actBuf = get('actBuf'), actPush = get('actPush'), actNext = get('actNext'), actLeave = get('actLeave'), actBytes = get('actBytes');
    check('9 pageKey 있음', !! pageKey, null);
    if ( hrefMask ) {
        // S1 — 이름에 key · code · tel · auth · sig 가 들어가기만 한 일반 쿼리 · 해시는 그대로 (claude review2/claude/href.cjs 6꼴)
        const keep = ['/admin/members?keyword=kim', '/hotels?hotel_id=3', '/issues?assignee=kim', '/shop?country_code=KR', '/report#chart2024summary-sales', '/list?category=a&monkey=1',
            '/p?product_code=shirtA', '/p?code=abc', '/p?hotkey=1&author=me&design=x', '/a#/users/12?tab=2', '/a#kokbar-pins=ab12', '/a#tab=info&page=2'];
        const bad1 = keep.filter((x) => hrefMask('http://h' + x) !== 'http://h' + x);
        check('9 S1 일반 쿼리 · 해시 그대로', ! bad1.length, bad1.map((x) => hrefMask('http://h' + x)));
        // S2 — 이름 전체가 비밀 이름(%xx · 대소문자 풀고)이면 값만 ***
        const want = [
            ['/p?%74oken=TOPSECRET', '/p?%74oken=***'], ['/p?TOKEN=TOPSECRET&a=1', '/p?TOKEN=***&a=1'], ['/p?access_token=TOPSECRET', '/p?access_token=***'],
            ['/p?Api_Key=TOPSECRET', '/p?Api_Key=***'], ['/p?key=TOPSECRET', '/p?key=***'], ['/p?sig=TOPSECRET&x=y', '/p?sig=***&x=y'], ['/p?password=TOPSECRET', '/p?password=***'],
            ['/p?email=hong%40ex.test&phone=01012345678', '/p?email=***&phone=***'], ['/cb#access_token=TOPSECRET&state=x', '/cb#access_token=***&state=x'],
            ['/a#/route?token=TOPSECRET&tab=2', '/a#/route?token=***&tab=2'], ['/p?ask=http://127.0.0.1:8793&token=TOPSECRET', '/p?ask=http://127.0.0.1:8793&token=***'],
        ];
        const bad2 = want.filter(([a, b]) => hrefMask('http://h' + a) !== 'http://h' + b);
        // review3 — mobile 은 화면 옵션(?mobile=0 · 1)이라 비밀 이름이 아니다. email · phone · tel 은 둔다
        check('9 S1 review3 — mobile 은 그대로', hrefMask('http://h/p?mobile=1&tel=01012345678') === 'http://h/p?mobile=1&tel=***', hrefMask('http://h/p?mobile=1&tel=01012345678'));
        check('9 S2 비밀 이름 전체 · %xx · 대소문자 — 값만 가림', ! bad2.length, bad2.map(([a]) => hrefMask('http://h' + a)));
    }
    if ( pageKey ) {
        const pairs = [['/admin/members?keyword=kim', '/admin/members?keyword=lee'], ['/p?product_code=shirtA', '/p?product_code=shirtB'], ['/hotels?hotel_id=3', '/hotels?hotel_id=4'],
            ['/report#chart2024summary-sales', '/report#chart2025summary-sales']];
        const same = pairs.filter(([a, b]) => pageKey('http://h' + a, 'http://h/') === pageKey('http://h' + b, 'http://h/'));
        check('9 S1 review3 pageKey — ?mobile=0 · ?mobile=1 은 다른 페이지', pageKey('http://h/p?mobile=0', 'http://h/') !== pageKey('http://h/p?mobile=1', 'http://h/'), pageKey('http://h/p?mobile=0', 'http://h/'));
        check('9 S1 pageKey — 다른 일반 쿼리 · 해시는 다른 페이지', ! same.length, same);
        check('9 pageKey — 비밀 값만 다르면 같은 페이지 · ?ask 빼고 · 쿼리 차례 무관', pageKey('http://h/p?token=A&b=1', 'http://h/') === pageKey('http://h/p?b=1&token=B', 'http://h/')
            && pageKey('http://h/p?ask=http://x&b=1', 'http://h/') === pageKey('http://h/p?b=1', 'http://h/'), [pageKey('http://h/p?token=A&b=1', 'http://h/'), pageKey('http://h/p?b=1&token=B', 'http://h/')]);
    }
    if ( actLeave && actNext ) {
        // S3 — 숨김 keepalive 가 날아가는 중에 떠나면 그 바이트를 빼고 담는다. 두 본문 합 ≤ 60000, 보낸 수 + 버린 수 = 500 (claude review2/claude/ka.cjs)
        const b = actBuf();
        for ( let i = 0; i < 500; i++ ) actPush(b, { t: i, k: 'click', page: '/p' + i, el: { tag: 'button', id: '', role: '', name: '가'.repeat(40), sel: 'main#a' + 'x'.repeat(150) + ' > button.save' } });
        const body = (x) => JSON.stringify({ project: 'demo-app', bid: x.bid, events: x.events, dropped: x.dropped || undefined });
        const hide = actNext(b, 1000, 60000);
        const hb = actBytes(body(hide));
        const leave = actLeave(b, 60000, () => 'bLEAVE0001', true, hb);
        const lb = leave.reduce((a, x) => a + actBytes(body(x)), 0);
        const n = hide.events.length + leave.reduce((a, x) => a + x.events.length + (x.dropped || 0), 0);
        check('9 S3 날아가는 숨김 묶음 + 떠남 묶음 합 ≤ 60000 · 보낸 + 버린 = 500', hb + lb <= 60000 && n === 500 && leave.length === 1, { hb, lb, n, leave: leave.map((x) => [x.events.length, x.dropped]) });
        // 남은 공간이 사건 하나도 안 되면 — 버린 수만 실은 작은 묶음
        const c = actBuf();
        for ( let i = 0; i < 10; i++ ) actPush(c, { t: i, k: 'route', page: '/q' + i });
        const lc = actLeave(c, 60000, () => 'bLEAVE0002', true, 59990);
        // (r48 review3 로 바뀜) 버린 수만 실은 본문도 남은 공간에 들어갈 때만 — 10바이트 남으면 아무것도 안 보낸다(넘치면 브라우저가 거절)
        check('9 S3 공간 없음(10바이트) — 본문 없음', Array.isArray(lc) && lc.length === 0, lc);
        // review3 codex 재현 — 날던 59,998바이트 + 새 141건 → 합 ≤ 60000
        const body3 = (x) => JSON.stringify({ project: 'demo-app', bid: x.bid, events: x.events, dropped: x.dropped || undefined });
        const d3 = actBuf();
        for ( let i = 0; i < 141; i++ ) actPush(d3, { t: i, k: 'route', page: '/z' + i });
        const l3 = actLeave(d3, 60000, () => 'bLEAVE0003', true, 59998, (x) => actBytes(body3(x)));
        const s3 = 59998 + l3.reduce((a, x) => a + actBytes(body3(x)), 0);
        check('9 S3 review3 — 날던 59,998 + 새 141건 → 합 ≤ 60000', s3 <= 60000, { s3, l3: l3.map((x) => [x.events.length, x.dropped]) });
        // 버린 수 본문이 들어갈 자리가 있으면 사건은 못 실어도 버린 수는 보낸다
        const d4 = actBuf();
        for ( let i = 0; i < 141; i++ ) actPush(d4, { t: i, k: 'click', page: '/z' + i, el: { tag: 'a', id: '', role: '', name: 'x'.repeat(40), sel: 'a.' + 'y'.repeat(150) } });
        const l4 = actLeave(d4, 60000, () => 'bLEAVE0004', true, 59850, (x) => actBytes(body3(x)));
        const s4 = 59850 + l4.reduce((a, x) => a + actBytes(body3(x)), 0);
        check('9 S3 버린 수 본문만 들어갈 자리 — 사건 0 · 버린 수 141 · 합 ≤ 60000', l4.length === 1 && l4[0].events.length === 0 && l4[0].dropped === 141 && s4 <= 60000, { s4, l4: l4.map((x) => [x.events.length, x.dropped]) });
        // 다시 보낼 묶음(pend)도 버린 수 본문 자리를 남기고 담는다 — 안 들어가면 그 사건은 버린 수로
        const d5 = actBuf();
        for ( let i = 0; i < 400; i++ ) actPush(d5, { t: i, k: 'click', page: '/w' + i, el: { tag: 'a', id: '', role: '', name: 'x'.repeat(40), sel: 'a.' + 'y'.repeat(100) } });
        const p5 = actNext(d5, 1000, 60000);
        const l5 = actLeave(d5, 60000, () => 'bLEAVE0005', false, 0, (x) => actBytes(body3(x)));
        const s5 = l5.reduce((a, x) => a + actBytes(body3(x)), 0), n5 = l5.reduce((a, x) => a + x.events.length + (x.dropped || 0), 0);
        check('9 S3 다시 보낼 묶음 + 버린 수 본문 합 ≤ 60000 · 보낸 + 버린 = 400', s5 <= 60000 && n5 === 400 && l5[0] === p5, { s5, n5, l5: l5.map((x) => [x.events.length, x.dropped]) });
    }
}
// ── 10 Atelier 연동 (link 1, 2026-12-04) — 수신기 /ping atelier · /about links.atelier · /history 항목 card (W1 계약)
{
    for ( const n of ['cardHref', 'cardChip', 'atlShow', 'atlNotes'] ) check(`10 ${n} 있음`, typeof u[n] === 'function', typeof u[n]);
    if ( u.cardHref && u.cardChip && u.atlShow && u.atlNotes ) {
        // cardHref — 이 컴퓨터 주소(127.0.0.1 · localhost)만, 끝 / 정리, id 는 인코딩
        check('10 cardHref 기본', u.cardHref('http://127.0.0.1:8888', 'kq-a1b2') === 'http://127.0.0.1:8888/#card=kq-a1b2', u.cardHref('http://127.0.0.1:8888', 'kq-a1b2'));
        check('10 cardHref 끝 / · localhost', u.cardHref('http://localhost:4301/', 'c 1&x') === 'http://localhost:4301/#card=c%201%26x', u.cardHref('http://localhost:4301/', 'c 1&x'));
        for ( const [b, nm] of [['', '빈 주소'], ['https://evil.example', '바깥 주소'], ['javascript:alert(1)', 'javascript:'], ['http://127.0.0.1.evil.example:80', '127 로 시작하는 바깥'], ['http://127.0.0.1:8888/x', '경로 붙음']] ) {
            check(`10 cardHref 막음 — ${nm}`, u.cardHref(b, 'kq-1') === '', u.cardHref(b, 'kq-1'));
        }
        check('10 cardHref id 없음', u.cardHref('http://127.0.0.1:8888', '') === '');
        // atlShow — 지금 켜짐 또는 이 브라우저가 켜진 것을 본 적 있음(up). 옛 수신기 · atelier:false 만 봤으면 false
        check('10 atlShow null(옛 수신기 · 한 번도 못 봄)', u.atlShow(null) === false);
        check('10 atlShow 꺼짐 · 본 적 없음', u.atlShow({ on: false, up: 0, url: '' }) === false);
        check('10 atlShow 켜짐', u.atlShow({ on: true, up: 1, url: '' }) === true);
        check('10 atlShow 꺼짐 · 본 적 있음', u.atlShow({ on: false, up: 1733300000000, url: '' }) === true);
        const up = new Date(2026, 11, 4, 9, 5).getTime();
        const card = { card: 'kq-a1b2', state: '진행', title: '버튼 색', at: '2026-12-04T09:04:00' };
        // cardChip — 보일 때만, 카드 · 상태, 주소 있으면 새 탭 링크
        check('10 cardChip 못 본 수신기 → 빈 글', u.cardChip(card, null) === '' && u.cardChip(card, { on: false, up: 0, url: '' }) === '');
        check('10 cardChip card 없음 → 빈 글', u.cardChip(undefined, { on: true, up, url: 'http://127.0.0.1:8888' }) === '' && u.cardChip({ card: '', state: '새로' }, { on: true, up, url: '' }) === '' && u.cardChip('kq-1', { on: true, up, url: '' }) === '');
        const on = u.cardChip(card, { on: true, up, url: 'http://127.0.0.1:8888' });
        check('10 cardChip 켜짐 — 카드 · 진행', /카드 · 진행/.test(on) && ! /꺼짐/.test(on), on);
        check('10 cardChip 켜짐 — 링크 새 탭', /<a [^>]*href="http:\/\/127\.0\.0\.1:8888\/#card=kq-a1b2"/.test(on) && /target="_blank"/.test(on) && /rel="noopener"/.test(on) && /data-card-chip="kq-a1b2"/.test(on), on);
        const off = u.cardChip(card, { on: false, up, url: 'http://127.0.0.1:8888' });
        check('10 cardChip 꺼짐 — 「(Atelier 꺼짐 · 09:05 기준)」', off.includes('카드 · 진행') && off.includes('(Atelier 꺼짐 · 09:05 기준)') && /is-off/.test(off), off);
        const noUrl = u.cardChip(card, { on: true, up, url: '' });
        check('10 cardChip 주소 모름 — 링크 아닌 글', ! /<a /.test(noUrl) && /카드 · 진행/.test(noUrl) && /data-card-chip/.test(noUrl), noUrl);
        const bad = u.cardChip({ card: 'kq-"><img src=x onerror=alert(1)>', state: '<b>새로</b>', title: '"x"' }, { on: true, up, url: 'http://127.0.0.1:8888' });
        check('10 cardChip 가림 — 태그 · 따옴표', ! /<img|<b>/.test(bad) && bad.includes('&lt;b&gt;새로'), bad);
        check('10 cardChip 상태 빈 칸 → 「상태 없음」', u.cardChip({ card: 'kq-1', state: '' }, { on: true, up, url: '' }).includes('카드 · 상태 없음'));
        // atlNotes — preset atelier 의 세션 말 주소. 같은 출처(Atelier v1) → askUrl + /notes, 다른 출처(관리자 앱 작업대 8888 → 수신기 8889) → /__notes(옛 계약)
        check('10 atlNotes 같은 출처 → askUrl/notes', u.atlNotes('http://127.0.0.1:8888', 'http://127.0.0.1:8888') === 'http://127.0.0.1:8888/notes');
        check('10 atlNotes 다른 출처 → /__notes', u.atlNotes('http://localhost:8889', 'http://localhost:8888') === '/__notes');
        check('10 atlNotes askUrl 없음 → /__notes', u.atlNotes('', 'http://127.0.0.1:8888') === '/__notes');
        // pingTool — 막대 연결 판정. 콕바 수신기 · Atelier v1(<Atelier>/__at/v1/ping, kokbar_compat 1)만. W4 계약
        check('10 pingTool 있음', typeof u.pingTool === 'function');
        if ( u.pingTool ) {
            check('10 pingTool kokbar', u.pingTool({ tool: 'kokbar', v: 1 }) === 'kokbar');
            check('10 pingTool atelier v1', u.pingTool({ tool: 'atelier', kokbar_compat: 1, v: 1 }) === 'atelier');
            for ( const [i, nm] of [[{ tool: 'atelier' }, 'atelier compat 없음(/__at/ping)'], [{ tool: 'atelier', kokbar_compat: 2 }, 'compat 2'], [{ tool: 'atelier', kokbar_compat: '1' }, 'compat 글'], [{ tool: 'other' }, '다른 도구'], [null, 'null'], [{}, '빈']] ) {
                check(`10 pingTool 막음 — ${nm}`, u.pingTool(i) === '', u.pingTool(i));
            }
        }
        check('10 LITE_OFF = /draft · /done · /activity · /context', Array.isArray(u.LITE_OFF) && ['/draft', '/done', '/activity', '/context'].every((x) => u.LITE_OFF.includes(x)), u.LITE_OFF);
    }
}
// 14 진단 기록 (trace, 1.0.46 명세 4절) — 막대 사건 버퍼: 칸 허용 목록 · 같은 상태 묶기(n) · 링 버퍼 200(오래된 것부터 버리고 lost) · 묶음 bid
{
    const names = ['TR_MAX', 'trBuf', 'trPush', 'trClean', 'trNext', 'trDone'];
    const has = (n) => vm.runInContext(`typeof ${n} !== 'undefined'`, ctx);
    const miss = names.filter((n) => ! has(n));
    check('14 함수 있음', ! miss.length, miss);
    if ( ! miss.length ) {
        const T = {}; names.forEach((n) => { T[n] = vm.runInContext(n, ctx); });
        check('14 TR_MAX = 200', T.TR_MAX === 200, T.TR_MAX);
        const c = T.trClean({ bt: 1765432100123, ev: 'send.fail', cid: 'c-ab_1', ok: false, st: 503, why: 'busy', ms: 12, v: '1.0.45', n: 2, text: '문의 글', url: 'http://x/?q=1', email: 'a@b.co' });
        check('14 trClean 허용 칸만', c && Object.keys(c).sort().join() === 'bt,cid,ev,ms,n,ok,st,v,why', c);
        check('14 trClean 모르는 ev 는 버림', T.trClean({ bt: 1, ev: 'ask.recv', ok: true }) === null && T.trClean({ bt: 1, ev: 'x' }) === null && T.trClean(null) === null);
        const w = T.trClean({ bt: 1, ev: 'send.fail', cid: 'bad id!', why: 'Network Error: user@x.com', st: '503', ms: -1, n: 1.5, v: 'x'.repeat(30) });
        check('14 trClean 모양 틀린 칸은 뺀다(cid · why · 숫자 · v)', w && ! ('cid' in w) && ! ('why' in w) && ! ('st' in w) && ! ('ms' in w) && ! ('n' in w) && ! ('v' in w), w);
        const b = T.trBuf();
        T.trPush(b, { bt: 1, ev: 'conn.down', ok: false, why: 'refused' }); T.trPush(b, { bt: 2, ev: 'conn.down', ok: false, why: 'refused' }); T.trPush(b, { bt: 3, ev: 'conn.down', ok: false, why: 'refused' });
        check('14 같은 상태 반복은 n 으로 묶음', b.q.length === 1 && b.q[0].n === 3, b.q);
        T.trPush(b, { bt: 4, ev: 'conn.down', ok: false, why: 'timeout' }); T.trPush(b, { bt: 5, ev: 'conn.up', ok: true }); T.trPush(b, { bt: 6, ev: 'conn.down', ok: false, why: 'timeout' });
        check('14 이유가 다르거나 사이에 다른 사건이 끼면 따로', b.q.length === 4 && ! b.q[3].n, b.q);
        T.trPush(b, { bt: 7, ev: 'send.ok', cid: 'c1', ok: true, st: 200 }); T.trPush(b, { bt: 8, ev: 'send.ok', cid: 'c2', ok: true, st: 200 });
        check('14 send.ok 는 묶지 않는다(cid 마다)', b.q.filter((x) => x.ev === 'send.ok').length === 2);
        const o = T.trBuf();
        for ( let i = 0; i < 250; i++ ) T.trPush(o, { bt: i, ev: 'send.ok', cid: 'c' + i, ok: true });
        check('14 링 버퍼 200 — 오래된 것부터 버리고 lost', o.q.length === 200 && o.lost === 50 && o.q[0].cid === 'c50' && o.q[199].cid === 'c249', [o.q.length, o.lost, o.q[0]?.cid]);
        const t1 = T.trNext(o, () => 'bid1');
        check('14 trNext — 200건 · lost 싣고 0 으로', t1 && t1.bid === 'bid1' && t1.events.length === 200 && t1.lost === 50 && o.lost === 0 && ! o.q.length, [t1?.events.length, t1?.lost]);
        const t2 = T.trNext(o, () => 'bid2');
        check('14 성공을 못 본 묶음은 같은 bid · 같은 사건으로 다시', t2 === t1 && t2.bid === 'bid1');
        T.trPush(o, { bt: 999, ev: 'send.ok', cid: 'cX', ok: true });
        check('14 남은 묶음까지 합쳐 200 한도 — 새 건은 버퍼에서 밀려나 lost 로 셈', o.q.length === 0 && o.lost === 1, [o.q.length, o.lost]);
        T.trDone(o, t1);
        check('14 빈 버퍼는 null', T.trNext(T.trBuf(), () => 'x') === null);
        check('14 trDone 뒤에는 새 묶음(lost 1 실림)', (() => { const n = T.trNext(o, () => 'bid3'); return n && n.bid === 'bid3' && n.lost === 1; })());
    }
}
// 11 data-kokbar-ignore (1.0.47) — ign(요소 · 글 조각 · 그 아래) · textSafe(가림 조각은 「(가림)」 으로, 요소 자신이 가림 안이면 통째로)
{
    const mk = (hidden, kids) => { const el = { nodeType: 1, textContent: kids.map((c) => c.textContent ?? c).join(''), closest: (s) => (s === '[data-kokbar-ignore]' && hidden ? el : null), querySelector: (s) => (s === '[data-kokbar-ignore]' ? kids.find((c) => c.hidden) || null : null), cloneNode: () => ({ textContent: kids.map((c) => (c.hidden ? '(가림)' : c.textContent ?? c)).join(''), querySelectorAll: () => ({ forEach: () => {} }) }) }; return el; };
    const plain = { nodeType: 1, textContent: '공개', closest: () => null, querySelector: () => null };
    check('11 ign — 가림 안 요소 true · 공개 요소 false · null false', typeof u.ign === 'function' && u.ign(mk(true, [])) === true && u.ign(plain) === false && u.ign(null) === false);
    check('11 ign — 글 조각(nodeType 3)은 부모로 본다', typeof u.ign === 'function' && u.ign({ nodeType: 3, parentElement: mk(true, []) }) === true && u.ign({ nodeType: 3, parentElement: plain }) === false);
    check('11 textSafe — 공개 요소는 글 그대로 · 가림 안은 (가림)', typeof u.textSafe === 'function' && u.textSafe(plain) === '공개' && u.textSafe(mk(true, [])) === '(가림)' && u.MASKED === '(가림)');
}
// 12 긴 질문 접기 (1.0.48) — kqBox(글 · 열쇠 · 줄 수) 한 벌 · 단추 · 열쇠 기억(KQ_OPEN) · 이스케이프
{
    const h = typeof u.kqBox === 'function' ? u.kqBox('<p>질문</p>', 'k"<1', 5) : '';
    check('12 kqBox — 본문 한 벌 · 단추(aria-expanded=false · aria-controls) · 줄 수 변수 · 열쇠 이스케이프', /class="kq"/.test(h) && (h.match(/<p>질문<\/p>/g) || []).length === 1 && /<button[^>]+data-kq-btn[^>]+aria-expanded="false"[^>]+hidden|<button[^>]+hidden[^>]+aria-expanded="false"/.test(h) && /aria-controls="kq-\d+"/.test(h) && /--kq-lines:5/.test(h) && ! /data-kq="k"</.test(h) && /data-kq="k&quot;&lt;1"/.test(h), h);
    if ( u.KQ_OPEN ) u.KQ_OPEN.add('열림');
    const o = typeof u.kqBox === 'function' ? u.kqBox('x', '열림', 3) : '';
    check('12 kqBox — 펼쳐 둔 열쇠는 is-open · aria-expanded=true 로 다시 그려진다', /class="kq is-open"/.test(o) && /aria-expanded="true"/.test(o), o);
    const nul = typeof u.kqBox === 'function' ? u.kqBox('x', 'a\u0000b', 3) : '';
    check('12 kqBox — 열쇠의 NUL(qk 구분 글자)은 속성에서 깨지지 않게 바꾼다', /data-kq="a\|b"/.test(nul), nul);
    const el = { classList: { _s: new Set(), toggle(c, on) { on ? this._s.add(c) : this._s.delete(c); return on; }, contains(c) { return this._s.has(c); } }, dataset: { kq: 'z' }, setAttribute(a, v) { this[a] = v; } };
    const btn = { setAttribute(a, v) { this[a] = v; }, textContent: '', closest: () => el };
    if ( typeof u.kqToggle === 'function' ) { u.kqToggle(btn); }
    check('12 kqToggle — 열면 열쇠 기억 · 다시 누르면 지움 · aria-expanded 따라감', typeof u.kqToggle === 'function' && u.KQ_OPEN.has('z') && btn['aria-expanded'] === 'true' && (u.kqToggle(btn), ! u.KQ_OPEN.has('z') && btn['aria-expanded'] === 'false'));
}
console.log(bad ? `FAILED (${bad})` : 'OK');
process.exit(bad ? 1 : 0);
