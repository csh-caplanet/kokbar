/* ── 콕바 통로 (transport) ───────────────────────────────────────────────────────
 * 허브(devhub)의 이벤트를 받는다: SSE → long-poll → 폴링 순으로 내려간다. 셋 다 같은 seq 를 따라가고 적용 코드는 하나다.
 *   SSE        GET /__hub/events?since=N        (끊겨도 브라우저가 Last-Event-ID 로 다시 붙어 빠진 것을 받는다)
 *   long-poll  GET /__hub/events/poll?since=N&wait=25
 *   폴링       GET /__hub/events/poll?since=N    (poll_ms 마다, 탭이 보일 때만)
 * 브라우저 연결 6개 제한 때문에 **탭 묶음당 SSE 하나**: Web Locks 로 대표 탭 하나만 연결하고, 받은 이벤트는
 * BroadcastChannel 로 다른 탭에 나눈다. 대표 탭이 닫히면 다음 탭이 이어받는다(마지막 seq 는 localStorage).
 * iframe 안의 콕바는 SSE 를 켜지 않는다 — 같은 출처 부모가 나눠 주는 것을 듣고, 없으면 느린 폴링.
 *
 * window.KokbarTransport.create(hub, {transport:'auto'|'sse'|'longpoll'|'poll', pollMs}) →
 *   { on(fn(ev)), onStatus(fn(status)), status, seq, leader, stop() }
 *   ev = {seq, type, ts, actor, ref_type, ref_id, board, data}. status = 'sse'|'longpoll'|'poll'|'follower'|'off'
 */
(function (global) {
    'use strict';
    if ( global.KokbarTransport ) return;

    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const store = {
        get: (k) => { try { return global.localStorage.getItem(k); } catch (e) { return null; } },
        set: (k, v) => { try { global.localStorage.setItem(k, v); } catch (e) {} },
    };

    const create = (hub, opts) => {
        opts = opts || {};
        hub = String(hub).replace(/\/+$/, '');
        const want = opts.transport || 'auto';
        const pollMs = Math.max(1000, +opts.pollMs || 3000);
        const KEY = 'kokbar:' + hub;
        const SEQ = 'kokbar-seq:' + hub;
        const inFrame = (() => { try { return global.top !== global; } catch (e) { return true; } })();
        const bc = typeof global.BroadcastChannel === 'function' ? new global.BroadcastChannel(KEY) : null;
        const handlers = new Set(), statusHandlers = new Set();
        let seq = +(store.get(SEQ) || 0) || 0;
        let status = 'off', leader = false, stopped = false, es = null, leaderStatus = 'off', fromBcAt = 0;

        const setStatus = (s) => {
            if ( s === status ) return;
            status = s;
            if ( leader && bc ) bc.postMessage({ t: 'st', s: s });
            statusHandlers.forEach((fn) => { try { fn(s); } catch (e) {} });
        };
        const deliver = (ev, fromBc) => {
            if ( ! ev || typeof ev.seq !== 'number' || ev.seq <= seq ) return;
            seq = ev.seq;
            if ( leader || ! bc ) store.set(SEQ, String(seq));
            if ( leader && bc && ! fromBc ) bc.postMessage({ t: 'ev', ev: ev });
            handlers.forEach((fn) => { try { fn(ev); } catch (e) { console.error('[kokbar]', e); } });
        };
        const cursor = (n) => { if ( typeof n === 'number' && n > seq ) { seq = n; if ( leader || ! bc ) store.set(SEQ, String(seq)); } };

        if ( bc ) bc.onmessage = (m) => {
            const d = m.data || {};
            if ( d.t === 'ev' ) { fromBcAt = Date.now(); deliver(d.ev, true); }
            else if ( d.t === 'st' ) { leaderStatus = d.s; if ( ! leader ) setStatus(d.s === 'off' ? 'off' : 'follower'); }
            else if ( d.t === 'hello' && leader ) bc.postMessage({ t: 'st', s: status });
        };

        // 처음 붙을 때 — 저장된 seq 가 없거나 허브 seq 보다 크면(기록을 비웠다) 지금부터 받는다 (지난 기록을 다 재생하지 않게)
        const sync = async () => {
            try {
                const r = await fetch(hub + '/__hub/events/poll', { cache: 'no-store', signal: AbortSignal.timeout(4000) });
                const j = await r.json();
                if ( ! seq || seq > j.seq ) { seq = j.seq; store.set(SEQ, String(seq)); }
                return true;
            } catch (e) { return false; }
        };

        const pollOnce = async (wait) => {
            const r = await fetch(`${hub}/__hub/events/poll?since=${seq}&wait=${wait}`, { cache: 'no-store', signal: AbortSignal.timeout((wait + 10) * 1000) });
            if ( ! r.ok ) throw new Error('HTTP ' + r.status);
            const j = await r.json();
            (j.events || []).forEach((ev) => deliver(ev));
            cursor(j.seq);
            return (j.events || []).length;
        };

        const runPoll = async () => {
            let lastUp = Date.now();
            while ( ! stopped ) {
                if ( document.visibilityState === 'visible' && ! (inFrame && Date.now() - fromBcAt < pollMs * 2) ) {
                    try { await pollOnce(0); setStatus('poll'); }
                    catch (e) { setStatus('off'); }
                }
                await sleep(pollMs);
                // 자동이면 1분마다 위로 올라가 본다
                if ( want === 'auto' && ! inFrame && Date.now() - lastUp > 60000 ) { lastUp = Date.now(); return runLongPoll(); }
            }
        };

        const runLongPoll = async () => {
            let fails = 0;
            const since = Date.now();
            while ( ! stopped ) {
                try { setStatus('longpoll'); await pollOnce(25); fails = 0; }
                catch (e) {
                    fails += 1;
                    if ( fails >= 3 && want !== 'longpoll' ) return runPoll();
                    setStatus('off');
                    await sleep(2000 * fails);
                }
                if ( want === 'auto' && global.EventSource && Date.now() - since > 60000 ) return runSse();
            }
        };

        const runSse = () => {
            if ( ! global.EventSource ) return runLongPoll();
            let opened = false, fails = 0;
            es = new global.EventSource(`${hub}/__hub/events?since=${seq}`);
            es.onopen = () => { opened = true; fails = 0; setStatus('sse'); };
            es.onmessage = (m) => { try { deliver(JSON.parse(m.data)); } catch (e) {} };
            es.onerror = () => {
                fails += 1;
                // 한 번도 못 열었거나 연달아 끊기면 long-poll 로 내려간다 (브라우저의 자동 재접속을 멈춘다)
                if ( (! opened && fails >= 2) || fails >= 5 || es.readyState === 2 ) {
                    es.close(); es = null;
                    if ( ! stopped ) (want === 'sse' ? sleep(3000).then(runSse) : runLongPoll());
                } else setStatus('off');
            };
        };

        const connect = async () => {
            await sync();
            if ( stopped ) return;
            if ( inFrame || want === 'poll' ) return runPoll();
            if ( want === 'longpoll' ) return runLongPoll();
            return runSse();
        };

        const becomeLeader = () => { leader = true; connect(); };

        if ( inFrame ) connect();
        else if ( bc && global.navigator && navigator.locks && navigator.locks.request ) {
            setStatus('follower');
            bc.postMessage({ t: 'hello' });
            // 대표 탭 자리를 잡으면 연결한다. 이 탭이 닫히면 잠금이 풀려 다음 탭이 이어받는다.
            navigator.locks.request(KEY, () => new Promise(() => becomeLeader())).catch(() => becomeLeader());
            // 대표가 없는 채로 오래 조용하면(잠금이 막힌 브라우저 등) 폴링으로 스스로 받는다
            setTimeout(() => { if ( ! leader && leaderStatus === 'off' && status === 'follower' ) setStatus('off'); }, 5000);
        }
        else becomeLeader();

        return {
            on: (fn) => { handlers.add(fn); return () => handlers.delete(fn); },
            onStatus: (fn) => { statusHandlers.add(fn); return () => statusHandlers.delete(fn); },
            get status() { return status; },
            get seq() { return seq; },
            get leader() { return leader; },
            stop: () => { stopped = true; if ( es ) es.close(); if ( bc ) bc.close(); },
        };
    };

    global.KokbarTransport = { create: create };
})(globalThis);
