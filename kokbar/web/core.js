/* ── 코어 — 설정 · 연결 확인 · 보내기 · 처리 중 표시 · 공개 API ──
 * window.Kokbar = { version, presets, mount(opts) → 손잡이, get() → 지금 손잡이 }
 *   손잡이 = { active, el, destroy(), open(what), send(text, opt), setDraft(text, where), getDraft(where), focus(where), on(evt, fn) → 끄기 }
 *   what/where: 'ask'(문의 칸 · 기본) · 'chat' · 'history'(open 만). evt: 'rows' · 'card' · 'state' · 'link' · 'sent'
 * 호환: window.KokbarChat (채팅이 켜졌을 때) · window.KokbarSent · document 이벤트 'kokbar-chat:rows' · 'kokbar-chat:card'.
 * 그리는 조건: enabled 가 참 · 페이지 주소가 hosts(기본 localhost · 127.0.0.1 · [::1]) 안. 한 페이지에 하나만 산다.
 */
let current = null, lastReason = 'not-mounted';
const localHost = (h) => h === 'localhost' || h === '127.0.0.1' || h === '[::1]' || h === '::1' || /\.(localhost|test)$/.test(h);

const inert = (reason) => (lastReason = reason, { active: false, reason, el: null, destroy() {}, open() {}, send: async () => false, setDraft() {}, getDraft: () => '', focus() {}, on: () => () => {} });

function mount(opts) {
    opts = opts || {};
    if ( current ) current.destroy();   // 하나만 남긴다 — 나중 설정이 이긴다(HMR 에서 다시 불려도 안전)
    if ( opts.enabled === false ) return inert('disabled');
    // 운영 · 개발서버 주소에서는 아무것도 안 한다. 허용 호스트는 고정이고 opts.hosts 로는 좁히기만 된다
    if ( ! localHost(location.hostname) || (opts.hosts && ! opts.hosts.includes(location.hostname)) ) return inert('host');
    if ( ! document.body ) return inert('no-body');

    const P = Object.assign({}, PRESETS.generic, PRESETS[opts.preset] || {});
    const askUrl = String(opts.askUrl || P.askUrl?.() || opts.origin || SCRIPT_ORIGIN || '').replace(/\/+$/, '');
    const cfg = {
        project: opts.project || '',
        askUrl,
        notesUrl: opts.chatNotes || (typeof P.notesUrl === 'function' ? P.notesUrl(askUrl) : P.notesUrl) || (askUrl ? askUrl + '/notes' : ''),   // preset 이 askUrl 로 정할 수 있다 (atelier, link 1)
        historyUrl: opts.historyUrl || P.historyUrl?.() || '',
        // 진행 중 항목의 감독 확인 기록(1.0.6) — {"ask:<id>": {at, alive, seen, why}}. 없으면 답 시각만 쓴다
        checkedUrl: opts.checkedUrl || (typeof P.checkedUrl === 'function' ? P.checkedUrl(askUrl) : P.checkedUrl) || '',
        chat: opts.chat !== false && opts.chat !== 'off',
        chatPill: opts.chatPill !== undefined ? opts.chatPill === true || opts.chatPill === 'on' : P.chatPill === true,   // 오른쪽 아래 떠 있는 「채팅」 알약 — 1.0.49 부터 기본 꺼짐(막대 ⋯ 메뉴의 「채팅」으로 연다). data-chat-pill="on" 으로 켠다
        chatTitle: opts.chatTitle || P.chatTitle || '세션 채팅',
        label: opts.label || P.label,
        mount: opts.mount !== undefined ? opts.mount : P.mount,
        align: opts.align || P.align || 'center',   // 막대 자리 left · center · right (1.0.8) — 사람이 「!」 에서 고른 값(이 브라우저)이 먼저
        nonce: opts.nonce || '',
        lite: typeof P.lite === 'function' ? !! P.lite(askUrl) : !! P.lite,   // Atelier v1 막대 — LITE_OFF 주소를 안 부른다 (link 1)
        globalPaste: opts.globalPaste !== false && opts.globalPaste !== 'off',   // 페이지 어디서든 ⌘V · 끌어놓기 (data-global-paste="off" 로 끈다)
    };
    const offs = [], handlers = {};
    const k = { cfg, P, ask: askUrl, notes: [], asks: [], checked: {}, info: {}, linked: null, hosts: [] };
    k.lite = () => cfg.lite || k.host === 'atelier';   // 받는 쪽이 Atelier v1 — preset 이 정했거나 /ping 이 tool atelier
    k.keep = (fn) => offs.push(fn);
    k.on = (t, type, fn, o) => { t.addEventListener(type, fn, o); offs.push(() => t.removeEventListener(type, fn, o)); };
    // 안쪽에서 듣기 (1.0.41 r2) — 밖 API on() 과 같은 handlers
    k.listen = (evt, fn) => { (handlers[evt] = handlers[evt] || []).push(fn); offs.push(() => { handlers[evt] = (handlers[evt] || []).filter((f) => f !== fn); }); };
    k.emit = (evt, detail) => {
        (handlers[evt] || []).slice().forEach((fn) => { try { fn(detail); } catch (e) { console.error(e); } });
        if ( evt === 'rows' || evt === 'card' ) document.dispatchEvent(new CustomEvent('kokbar-chat:' + evt, { detail }));
    };

    // 화이트 · 다크 — html[data-mode] 가 있으면 그것, 없으면 prefers-color-scheme
    const dark = matchMedia('(prefers-color-scheme: dark)');
    const syncMode = () => {
        const m = document.documentElement.dataset.mode;
        k.mode = m === 'dark' || (! m && dark.matches) ? 'dark' : 'light';
        k.hosts.forEach((h) => h.setAttribute('data-mode', k.mode));
    };
    k.makeHost = (tag, kind) => {
        const h = document.createElement(tag);
        h.setAttribute('data-kokbar', kind);
        h.setAttribute('data-kokbar-version', VERSION);
        Object.entries(Object.assign({}, P.vars, opts.vars)).forEach(([n, v]) => h.style.setProperty(n, v));
        const r = h.attachShadow({ mode: 'open' });
        const st = document.createElement('style');
        if ( cfg.nonce ) st.nonce = cfg.nonce;
        st.textContent = CSS;
        r.append(st);
        k.hosts.push(h);
        syncMode();
        return [h, r];
    };
    syncMode();
    k.on(dark, 'change', syncMode);
    const mo = new MutationObserver(syncMode);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-mode'] });
    k.keep(() => mo.disconnect());

    // 겉층(짚기 표시 · 알림 · 채팅) 과 짚는 동안의 십자 커서 — 페이지에 넣는 CSS 는 이 한 줄뿐이다
    const [layerHost, layer] = k.makeHost('kokbar-layer', 'layer');
    k.layer = layer; k.layerHost = layerHost;
    document.body.append(layerHost);
    const cursor = document.createElement('style');
    if ( cfg.nonce ) cursor.nonce = cfg.nonce;
    cursor.textContent = 'html.kokbar-picking,html.kokbar-picking *{cursor:crosshair!important}';
    document.head.append(cursor);
    const srEl = Object.assign(document.createElement('span'), { className: 'sr' });
    srEl.setAttribute('role', 'status');
    layer.append(srEl);
    k.sr = (t) => { if ( srEl.textContent !== t ) srEl.textContent = t; };

    k.toast = (type, text) => {
        if ( typeof opts.toast === 'function' ) return opts.toast(type, text);
        if ( typeof globalThis.KOKBAR_TOAST === 'function' ) return globalThis.KOKBAR_TOAST(type, text);
        if ( P.toast?.(type, text) ) return;
        const el = Object.assign(document.createElement('div'), { className: 'toast is-' + type, textContent: text });
        el.setAttribute('role', type === 'error' ? 'alert' : 'status');
        layer.append(el);
        setTimeout(() => el.remove(), 3200);
    };

    // 로그 (1.0.39, csh 「로그 보기 · 내려받기」) — 종류마다 최근 200건(이 탭 메모리). 민감값은 *** (mask 와 같은 규칙). 문의에 자동으로 붙는 최근 5건(k.evidence)과 따로
    const LOG_N = 200, LOG_LEN = 600;
    const LOG_KINDS = { error: '콘솔 오류', warn: '콘솔 경고', req: '실패한 요청', script: '스크립트 오류', link: '콕바 연결' };
    const logs = Object.fromEntries(Object.keys(LOG_KINDS).map((x) => [x, []]));
    let logSeq = 0;
    const logPush = (kind, text, done) => { const a = logs[kind]; if ( ! a ) return;
    const tx = done ? cpCut(text, LOG_LEN) : maskLog(text), last = a[a.length - 1];
    // 연결 로그는 같은 줄이 연달아 오면 한 줄로 — 「ping 실패 · … (×12)」 (1.0.46 K1, 끊긴 동안 40줄이 쌓였다)
    if ( kind === 'link' && last && last.raw === tx ) { last.c = (last.c || 1) + 1; last.text = cpCut(tx, LOG_LEN - 8) + ' (×' + last.c + ')'; last.t = Date.now(); try { k.emit('log', kind); k.bar_onLog?.(); } catch (e) {} return; }
    a.push({ n: ++logSeq, t: Date.now(), kind, text: tx, raw: kind === 'link' ? tx : undefined });   // done — 이미 가린 줄(요청 줄은 주소만 가려 둔다. 다시 가리면 쿼리 규칙이 「→ 404」 까지 먹는다)
    if ( a.length > LOG_N ) a.shift(); try { k.emit('log', kind); k.bar_onLog?.(); } catch (e) {} };
    k.logKinds = LOG_KINDS;
    k.log = logPush;
    // kind '' = 전부 · since(ms 시각) 뒤만 — 오래된 것부터
    k.logs = (kind = '', since = 0) => (kind ? logs[kind] || [] : Object.values(logs).flat()).filter((x) => x.t >= since).sort((a, b) => a.n - b.n);
    const stamp = (t) => { const d = new Date(t), z = (n, w = 2) => String(n).padStart(w, '0'); return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}:${z(d.getSeconds())}.${z(d.getMilliseconds(), 3)}`; };
    k.logStamp = stamp;
    // 내려받기 · 붙이기 글 — 머리(화면 주소 · 막대 · 수신기 버전 · 브라우저) + 줄
    k.logText = (rows, head = true) => [
        ...(head ? ['콕바 로그', '만든 때: ' + stamp(Date.now()), '화면 주소: ' + maskLog(location.origin + location.pathname), '막대: ' + VERSION, '수신기: ' + (k.server || '(모름)') + (k.ask ? ' · ' + k.ask : ''), '브라우저: ' + maskLog(navigator.userAgent), '줄 수: ' + rows.length, ''] : []),
        ...rows.map((x) => `${stamp(x.t)} [${LOG_KINDS[x.kind]}] ${x.text}`),
    ].join('\n');

    // 스크립트 오류 — 최근 5건을 「전체 복사」 에 싣는다
    const errors = [];
    const remember = (t) => { logPush('script', t); errors.push(cpCut(String(t ?? '').replace(/\s+/g, ' ').trim(), 160)); if ( errors.length > 5 ) errors.shift(); };
    k.on(window, 'error', (e) => { if ( /kokbar[^/]*\.js/.test(String(e.filename || '')) ) k.trErr?.(e.error, 'script'); if ( e.message ) remember(`${e.message}${e.filename ? ` (${e.filename.split('/').pop()}:${e.lineno})` : ''}`); });
    k.on(window, 'unhandledrejection', (e) => { if ( /kokbar[^\s/]*\.js/.test(String(e.reason?.stack || '')) ) k.trErr?.(e.reason, 'promise'); remember('Promise 거부: ' + (e.reason?.message ?? e.reason)); });
    // 실패한 요청 · 콘솔 오류 (1.0.29 — Marker.io 의 콘솔 · 네트워크 기록, claude · codex · gemini 합의) — 최근 5건씩, 민감값은 *** 로
    const reqs = [], cons = [], reqTimes = [];   // reqTimes (1.0.41) — 실패한 요청 시각 최근 5개, 보내기에 fails 로 (서버 로그 꼬리)
    const SECRET_Q = /([?&](?:[\w-]*(?:token|key|secret|pass(?:word)?|auth|session|sig|code|email|phone|tel)[\w-]*))=([^&#]*)/gi;
    const SECRET_K = /token|secret|pass(?:word|wd)?|pwd|auth|session|cookie|sig(?:nature)?|api[_-]?key|access[_-]?key|private|credential|email|phone|tel/i;
    // Authorization 값은 스킴(Bearer · Basic …) 뒤 토큰까지 전부 (codex 1.0.39 게이트 1차 — 전에는 「Authorization: *** 토큰」 으로 스킴만 가렸다)
    const AUTH_V = /(authorization"?\s*[:=]\s*"?)(?:(?:Bearer|Basic|Digest|Token|Negotiate|NTLM|DPoP|HOBA|Mutual|AWS4-HMAC-SHA256)\s+)?[^\s"',;&}]+/gi;
    const mask = (t) => cpCut(String(t ?? '').replace(SECRET_Q, '$1=***')
        .replace(AUTH_V, '$1***').replace(/((?:api[_-]?)?(?:token|secret|password|passwd|pwd|apikey|api_key|access_key|session(?:id)?|cookie|authorization))("?\s*[:=]\s*"?)[^\s"',;&}]+/gi, '$1$2***').replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '***@***')
        .replace(/\b01[016789]-?\d{3,4}-?\d{4}\b/g, '***').replace(/(Bearer\s+)[\w.~+/=-]+/gi, '$1***').replace(/\s+/g, ' ').trim(), 160);   // 자르기는 코드 포인트 (r48 F213)
    const maskLog = (t) => maskAll(t);
    // 동작 기록 조각 (codex 1.0.39 게이트 1차) — 경로 · aria-label 에 섞인 이메일(mask) · 긴 토큰 꼴(20자 넘고 글자 · 숫자 섞임) · 4자리 넘는 숫자열(인증번호 · 회원번호)
    //   토큰 꼴은 하이픈 없는 [A-Za-z0-9_] 20자 넘게(글자 · 숫자 섞임) · UUID 꼴만 — newsletter-builder-v2 같은 평범한 slug 는 남긴다 (claude 1.0.39 게이트 2차)
    //   %xx 는 이어진 조각마다 따로 푼다 — %ZZ 같은 깨진 조각이 섞여도 %40 이메일이 남지 않게, aria-label 도 같이 (codex 1.0.39 게이트 2차)
    //   덩어리가 안 풀리면(%FF · 끊긴 UTF-8) 앞에서부터 한 글자(UTF-8 4바이트까지)씩 — 안 풀리는 %xx 하나만 그대로 두고 다음으로 (codex 1.0.39 게이트 3차)
    const pctRun = (m) => { const t = m.match(/%[0-9A-Fa-f]{2}/g); let out = '', i = 0; while ( i < t.length ) { let j = Math.min(t.length, i + 4); for ( ; j > i; j-- ) { try { out += decodeURIComponent(t.slice(i, j).join('')); break; } catch (e) {} } if ( j === i ) out += t[i++]; else i = j; } return out; };
    const pctDecode = (t) => String(t ?? '').replace(/(?:%[0-9A-Fa-f]{2})+/g, (m) => { try { return decodeURIComponent(m); } catch (e) { return pctRun(m); } });
    const maskBits = (t) => mask(pctDecode(t)).replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi, '***')
        .replace(/[A-Za-z0-9_]{20,}/g, (m) => /\d/.test(m) && /[a-z]/i.test(m) ? '***' : m).replace(/\d{5,}/g, '***');
    const maskPath = (p) => maskBits(p);   // mask 와 같은 규칙, 길이만 600자
    function maskAll(t) { return cpCut(String(t ?? '').replace(SECRET_Q, '$1=***')
        .replace(AUTH_V, '$1***').replace(/((?:api[_-]?)?(?:token|secret|password|passwd|pwd|apikey|api_key|access_key|session(?:id)?|cookie|authorization))("?\s*[:=]\s*"?)[^\s"',;&}]+/gi, '$1$2***').replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '***@***')
        .replace(/\b01[016789]-?\d{3,4}-?\d{4}\b/g, '***').replace(/(Bearer\s+)[\w.~+/=-]+/gi, '$1***').replace(/\s+/g, ' ').trim(), LOG_LEN); }
    const push5 = (a, t) => { a.push(t); if ( a.length > 5 ) a.shift(); };
    const shortUrl = (u) => { try { const x = new URL(String(u), location.href); return x.origin === location.origin ? x.pathname + x.search : x.origin + x.pathname + x.search; } catch (e) { return String(u); } };
    const failed = (m, u, st, t0) => { if ( k.ask && String(new URL(String(u), location.href)).startsWith(k.ask) ) return; const line = `${m} ${mask(shortUrl(u))} → ${st} · ${Math.round(performance.now() - t0)}ms`; push5(reqs, line); push5(reqTimes, Date.now()); logPush('req', line, true); };
    {
        const of = window.fetch;
        // 머리 없는 GET 확인 묶기 (1.0.42 r45 F211) — 같은 프로젝트 옛 수신기(1.0.40)면 읽기마다 /ping 이 붙어 5배였다.
        //   이 읽기를 보낸 뒤에 보낸 ping 만 다시 쓴다 — 돌고 있는 것(같은 때 읽기 여럿)은 같이 기다리고, 끝난 것(막대의 늘 하는 ping 포함)이 맞다고 했으면 묻지 않는다.
        //   먼저 보낸 ping 은 몇 초 안이라도 다시 묻는다(r45 catalog-16 C — 내 수신기를 끄고 틈 없이 다른 프로젝트 옛 수신기가 뜨면 끊김이 안 잡혀 「몇 초 안」 이 남의 응답을 믿었다).
        //   그 뒤 끊김(lostAt) · 다른 프로젝트를 봤으면 다시 묻는다. 실패는 다시 쓰지 않는다
        //   앞뒤는 시각이 아니라 보낸 차례(k.sendSeq — 같은 밀리초도 가린다)로 본다
        let sameRun = null, sameSeq = 0;
        const sameProject = (q) => {
            if ( (k.pingOkSeq || 0) > q && ! k.wrongProject && (k.lostAt || 0) < (k.pingOkAt || 0) ) return Promise.resolve(true);
            if ( sameRun && sameSeq > q ) return sameRun;
            sameSeq = k.sendSeq = (k.sendSeq || 0) + 1;
            const run = Promise.resolve().then(() => k.ping(sameSeq, true)).then((ok) => { if ( sameRun === run ) sameRun = null; return ok; }, (e) => { if ( sameRun === run ) sameRun = null; throw e; });
            sameRun = run;
            return run;
        };
        const wf = function (input, init) {
            const t0 = performance.now(), u = typeof input === 'string' || input instanceof URL ? input : input?.url, m = String(init?.method || input?.method || 'GET').toUpperCase();
            // 막대 자신의 수신기 왕복 (1.0.39) — 연결 표시의 근거. 시작 시각으로 앞뒤를 가린다(늦게 온 옛 성공이 새 끊김을 덮지 않게)
            let mine = false;
            try { mine = !! k.ask && String(new URL(String(u), location.href)).startsWith(k.ask + '/'); } catch (e) {}
            const s0 = Date.now(), q = m === 'GET' && mine ? (k.sendSeq = (k.sendSeq || 0) + 1) : 0;
            // 다른 프로젝트 수신기 (1.0.41, F152) — 그 수신기에는 /ping 말고 보내지 않고, 응답 머리 X-Kokbar-Project 가 이 막대의 project 와 다르면 그 응답을 쓰지 않는다
            //   (기록 · 숫자 · 업무 피드 기억이 남의 것으로 바뀌지 않게). AbortError 꼴로 던져 연결 표시 · 실패한 요청 기록에 안 섞는다
            const ping = mine && /\/ping(?:[?#]|$)/.test(String(u));
            const other = () => Object.assign(new Error('다른 프로젝트 수신기'), { name: 'AbortError', kokbarWrong: true });
            if ( mine && ! ping && k.wrongProject ) return Promise.reject(other());
            const done = (r) => { if ( mine ) k.linkSeen?.(s0, r, m, u); if ( ! r.ok && r.type !== 'opaque' ) try { failed(m, u, r.status, t0); } catch (e) {} return r; };
            return of.apply(this, arguments).then((r) => {
                if ( mine && ! ping && cfg.project ) { const h = r.headers?.get?.('X-Kokbar-Project'); let p = null; try { p = h === null || h === undefined ? null : decodeURIComponent(h); } catch (e) { p = h; } if ( p !== null && p !== cfg.project ) { k.wrongSeen?.(p, s0); throw other(); }
                    // 머리 없는 응답 (1.0.42, F204) — 옛 수신기(1.0.40 까지)는 X-Kokbar-Project 를 안 준다. 읽기(GET)는 받은 뒤 /ping 의 project 로 같은 프로젝트인지 보고 쓴다
                    //   (같은 포트에 다른 프로젝트의 옛 수신기가 뜨면 빈 기록이 내 숫자 · 확인 필요를 지웠다). 확인이 안 되면 다른 프로젝트 꼴로 던져 받은 것을 안 쓴다
                    if ( p === null && m === 'GET' && r.ok && k.ping ) return sameProject(q).then((ok) => { if ( ! ok ) throw other(); return done(r); }); }
                return done(r); },
                (e) => { if ( mine ) k.linkLost?.(s0, e, m, u); if ( e?.name !== 'AbortError' ) try { failed(m, u, '연결 실패', t0); } catch (x) {} throw e; });
        };
        k.rawFetch = of;   // 막대 자신의 요청(소스맵)은 이것으로 — 증거에 안 섞이게 (1.0.31)
        if ( typeof of === 'function' ) { window.fetch = wf; k.keep(() => { if ( window.fetch === wf ) window.fetch = of; }); }
        const X = window.XMLHttpRequest?.prototype;
        if ( X ) {
            const oo = X.open, os = X.send;
            X.open = function (m, u) { this.__kb = { m: String(m || 'GET').toUpperCase(), u }; return oo.apply(this, arguments); };
            X.send = function () {
                const info = this.__kb; if ( info ) { info.t0 = performance.now(); this.addEventListener('loadend', () => { try { if ( ! this.status || this.status >= 400 ) failed(info.m, info.u, this.status || '연결 실패', info.t0); } catch (e) {} }, { once: true }); }
                return os.apply(this, arguments);
            };
            k.keep(() => { X.open = oo; X.send = os; });
        }
        const ce = console.error;
        const conText = (a) => a.map((x) => x instanceof Error ? x.message : typeof x === 'object' && x ? (() => { try { return JSON.stringify(x, (key, v) => key && SECRET_K.test(key) ? '***' : v); } catch (e) { return '(객체)'; } })() : String(x)).join(' ');
        const wc = function (...a) { try { const t = conText(a); push5(cons, mask(t)); logPush('error', t); } catch (e) {} return ce.apply(this, a); };
        console.error = wc; k.keep(() => { if ( console.error === wc ) console.error = ce; });
        const cw = console.warn;
        const ww = function (...a) { try { logPush('warn', conText(a)); } catch (e) {} return cw.apply(this, a); };
        console.warn = ww; k.keep(() => { if ( console.warn === ww ) console.warn = cw; });
    }
    // 먼저 받기 이어받기 (1.0.30) — <head> 의 early.js 가 막대보다 먼저 모은 것. 한 번만, 그 뒤 early 는 멈춘다(막대 감싸기가 맡는다)
    const early = window.__kokbarEarly;
    if ( early ) {
        const first = ! early.done;
        early.done = true;
        const take = ([m, u, st, ms]) => { try { if ( ! (k.ask && String(new URL(String(u), location.href)).startsWith(k.ask)) ) { const line = `${m} ${mask(shortUrl(u))} → ${st} · ${ms}ms`; push5(reqs, line); push5(reqTimes, Date.now()); logPush('req', line, true); } } catch (e) {} };
        early.on = take;   // 이어받을 때 아직 안 끝난 요청 — 끝나면 early 가 넘긴다
        k.keep(() => { if ( early.on === take ) early.on = null; });
        if ( first ) try {   // 처음 붙을 때만 쌓인 것을 옮기고 비운다. 다시 붙을 때(destroy → mount)는 늦게 끝나는 요청만 이어받는다 (codex 1.0.30)
            (early.reqs || []).forEach(take);
            (early.cons || []).forEach((t) => { push5(cons, mask(t)); logPush('error', t); });
            (early.errs || []).forEach(remember);
            early.reqs = []; early.cons = []; early.errs = [];
        } catch (e) {}
    }
    k.evidence = () => [
        ...(reqs.length ? ['실패한 요청 (최근):\n' + reqs.map((t) => '  - ' + t).join('\n')] : []),
        ...(cons.length ? ['콘솔 오류 (최근):\n' + cons.map((t) => '  - ' + t).join('\n')] : []),
        ...(errors.length ? ['스크립트 오류 (최근):\n' + errors.map((t) => '  - ' + mask(t)).join('\n')] : []),
    ];

    // 문의 직전 동작 (1.0.39, Jam 「재현 단계를 안 써도 된다」 — 글 줄로만, 이 컴퓨터 안에서) — 최근 클릭 · 이동 · 제출 20개
    //   남기는 것은 허용 목록뿐: 태그 · type(input) · role · aria-label 앞 20자(민감값 가림) · 경로(쿼리 · 해시는 뺀다). 입력값 · 글자 내용 · 비밀번호 칸 이름표는 남기지 않는다
    //   켬/끔: mount({ actions: false }) · data-actions="off" · preset actions:false (기본 켬). 업무에는 안 붙인다(bar.js context)
    const acts = [], ACT_N = 20;
    const actOn = opts.actions !== undefined ? opts.actions !== false && opts.actions !== 'off' : P.actions !== false;
    k.actionsOn = actOn;
    const ACT_SEL = 'a,button,summary,select,textarea,input,label,[role],[aria-label]';
    const SECRET_FIELD = /pass|pwd|secret|token|otp|pin|card|cvc|cvv|ssn|주민|비밀/i;
    const actEl = (el) => {
        el = el?.closest?.(ACT_SEL) || el;
        if ( ! el?.tagName ) return '';
        const tag = el.tagName.toLowerCase(), type = tag === 'input' ? String(el.type || 'text').toLowerCase() : '';
        const role = String(el.getAttribute('role') || '').replace(/[^\w-]/g, '').slice(0, 20);
        const secret = type === 'password' || SECRET_FIELD.test(String(el.getAttribute('name') || '') + ' ' + String(el.getAttribute('autocomplete') || '') + ' ' + String(el.id || ''));
        let lab = secret ? '' : String(el.getAttribute('aria-label') || '');
        if ( SECRET_K.test(lab) ) lab = '';
        lab = cpCut(maskBits(lab).replace(/["\\]/g, ''), 20);
        return tag + (type && type !== 'text' ? `[type=${type.replace(/[^\w-]/g, '')}]` : '') + (role ? `[role=${role}]` : '') + (lab ? `[aria-label="${lab}"]` : '');
    };
    const clock = () => { const d = new Date(); return [d.getHours(), d.getMinutes(), d.getSeconds()].map((n) => String(n).padStart(2, '0')).join(':'); };
    let actAt = location.pathname;
    const pushAct = (t) => { acts.push(`${clock()} ${t}`); if ( acts.length > ACT_N ) acts.shift(); };
    const moved = (how) => { const p = location.pathname; if ( p === actAt ) return; actAt = p; pushAct(`이동 ${maskPath(p)}${how ? ' (' + how + ')' : ''}`); };
    // 주소 바뀜 알림 (1.0.39) — pushState · replaceState · popstate · hashchange 를 한 곳에서. 동작 기록 · 화면 핀(bar.js)이 같이 쓴다
    const routeFns = [];
    k.onRoute = (fn) => { routeFns.push(fn); };
    const routed = (how) => { routeFns.forEach((f) => { try { f(how); } catch (e) {} }); };
    k.on(window, 'popstate', () => routed('popstate'));
    k.on(window, 'hashchange', () => routed('hashchange'));
    {
        const H = window.history, ps = H?.pushState, rs = H?.replaceState;
        if ( typeof ps === 'function' && typeof rs === 'function' ) {
            const wp = function () { const r = ps.apply(this, arguments); routed('push'); return r; };
            const wr = function () { const r = rs.apply(this, arguments); routed('replace'); return r; };
            H.pushState = wp; H.replaceState = wr;
            k.keep(() => { if ( H.pushState === wp ) H.pushState = ps; if ( H.replaceState === wr ) H.replaceState = rs; });
        }
    }
    if ( actOn ) {
        // 짚는 중 누름은 막대가 막는다(화면은 아무것도 안 함) — 남기지 않는다. Alt+누르기는 화면으로 가므로 남긴다 (1.0.41, F110)
        k.on(document, 'click', (e) => { const t = e.composedPath?.()[0] || e.target; if ( ours(t) || ours(e.target) ) return; if ( document.documentElement?.classList?.contains('kokbar-picking') && ! e.altKey ) return; const d = ign(t) ? '(가림)' : actEl(t); if ( d ) pushAct(`클릭 ${d} · ${maskPath(location.pathname)}`); }, { capture: true, passive: true });
        k.on(document, 'submit', (e) => { if ( ours(e.target) ) return; pushAct(`제출 ${ign(e.target) ? '(가림)' : actEl(e.target) || 'form'} · ${maskPath(location.pathname)}`); }, { capture: true, passive: true });
        k.onRoute((how) => moved(how === 'popstate' ? '뒤로 · 앞으로' : ''));
    }
    k.actions = () => actOn && acts.length ? [`최근 동작 (${acts.length}, 오래된 것부터):\n` + acts.map((t) => '  - ' + t).join('\n')] : [];

    // 문의 글의 머리 · 페이지가 주는 자리 정보(opts.context 또는 window.KOKBAR_CHAT_CONTEXT — 줄 배열이나 {이름: 값})
    k.screen = () => String(opts.screen || P.screen() || '').replace(/^\(확인 \d+\) /, '');   // 막대가 탭 제목에 붙인 「(확인 N)」 은 화면 이름이 아니다 (1.0.30)
    k.extra = (c) => {
        const fn = typeof opts.context === 'function' ? opts.context : globalThis.KOKBAR_CHAT_CONTEXT;
        if ( typeof fn !== 'function' ) return [];
        try { const v = fn(c); return Array.isArray(v) ? v.map(String) : v && typeof v === 'object' ? Object.entries(v).map(([a, b]) => `${a}: ${b}`) : []; } catch (e) { return []; }
    };
    k.head = (c) => ['[로컬 화면 문의]', `화면: ${k.screen()}`, `주소: ${hrefMask(location.href)}`, `폭: ${innerWidth}px · ${k.mode === 'dark' ? '다크' : '라이트'}`, ...k.extra(c)];
    k.modal = () => { try { return P.modal() || ''; } catch (e) { return ''; } };
    k.snapshot = () => {
        let lines = [];
        try { lines = P.snapshot() || []; } catch (e) {}
        return lines;   // 스크립트 오류는 k.evidence 로 (1.0.29)
    };
    // 채팅 · API 로 보내는 글 — 카드 문맥이 있으면 「카드:」 줄과 요청 앞 [카드 id]
    // 업무 (1.0.38) — 막대의 업무 보내기(bar.js context)와 같은 머리: 첫 줄 · 업무 줄 · 화면 · 주소. 이어 묻기 · 「안 됨」 이 업무로 잡히게 (claude 1.0.38 12차)
    k.compose = (text, kind, c) => kind === '업무' && ! c ? (() => { const h = k.head(); return [h[0], WORK_LINE, ...h.slice(1, 3), '종류: 업무', '요청: ' + text].join('\n'); })() : [...k.head(c),
        ...(c ? [`카드: ${c.id} · ${c.title || ''}`, ...(c.url ? [`카드 주소: ${c.url}`] : []), ...(c.lines || [])] : []),
        `종류: ${kind}`,
        `요청: ${c && /^[\w-]+$/.test(c.id) && ! ['pick', 'ops'].includes(c.id) ? `[카드 ${c.id}] ` : ''}${text}`].join('\n');

    // 진단 기록 (trace, 1.0.46) — 「일이 제대로 흘렀나 · 어디서 어긋났나」: bar.mount · conn.up/down · send.ok/fail · chat.gap · bar.error 를 링 버퍼(200)에 쌓아 10초마다 · 탭 숨김 · pagehide 때 수신기 POST /trace.
    //   /ping caps 에 trace 가 있을 때만(없으면 쌓지도 않는다). 끊겨 있는 동안은 들고 있다가 conn.up 뒤에 — 넘치면 오래된 것부터 버리고 lost. 같은 bid 로 다시 보내면 수신기가 두 번 붙이지 않는다.
    //   글 · 입력 값 · 주소 · 예외 메시지는 싣지 않는다(예외는 이름만). Atelier v1(lite)도 caps 에 trace 가 있으면 <askUrl>/trace 로 — 활동 기록과 달리 LITE_OFF 에 없다. 끄기: mount({ trace: false }) · data-trace="off" · preset trace:false
    const trOff = opts.trace !== undefined ? opts.trace === false || opts.trace === 'off' : P.trace === false;
    const tb = trBuf();
    let trFly = false, trHalt = false, trMountEv = null;
    k.traceServer = null;   // null = 아직 모름(ping 전) · false = 안 보냄(옛 수신기 · caps 에 trace 없음 · 끔) · true = 보냄
    k.trBuf = tb;
    const trWant = () => ! trOff && k.traceServer !== false;
    const trReset = () => { tb.q.length = 0; tb.lost = 0; tb.pend = null; trMountEv = null; };
    k.trace = (ev, f) => { if ( trWant() ) trPush(tb, { bt: Date.now(), ev, ...f }); };
    const trWord = (t, max) => String(t ?? '').toLowerCase().replace(/[^a-z0-9.-]/g, '').slice(0, max || 40);
    // 막대 자기 코드 예외 — 이름만(메시지 · 스택은 싣지 않는다)
    k.trErr = (e, why) => k.trace('bar.error', { ok: false, why: trWord(e?.name) || why || 'error' });
    // 보내기 결과 — err 가 없으면 send.ok, 있으면 send.fail(HTTP 면 st · 수신기 이유 낱말, 아니면 kind)
    k.trSend = (cid, ms, err) => err
        ? k.trace('send.fail', { cid, ok: false, ...(err.status ? { st: err.status } : {}), why: trWord(err.reason) || trWord(err.kind) || 'error', ms })
        : k.trace('send.ok', { cid, ok: true, st: 200, ms });
    // 연결 바뀜 — st: up · down · wrong · wait(처음 · 기록 안 함). 이유 낱말: project · nonce · timeout · offline · send · refused
    k.trConn = (st, why, cause) => {
        if ( st === 'up' ) return k.trace('conn.up', { ok: true });
        if ( st === 'wrong' ) return k.trace('conn.down', { ok: false, why: 'project' });
        if ( st !== 'down' ) return;
        const w = String(why || '');
        k.trace('conn.down', { ok: false, why: cause === 'origin' ? 'origin' : cause === 'timeout' ? 'timeout' : /옛 응답/.test(w) ? 'nonce' : /네트워크/.test(w) ? 'offline' : /보내기 실패/.test(w) ? 'send' : 'refused' });
    };
    // /ping 이 성공할 때마다 — caps 에 trace 가 있나. 처음이면 bar.mount 에 수신기 판이 다른 때만 why=server-<판>
    k.trPing = (i) => {
        const caps = Array.isArray(i?.caps) ? i.caps : typeof i?.caps === 'string' ? i.caps.split(',').map((x) => x.trim()) : [];
        if ( trMountEv ) { const sv = trWord(i?.server, 32); if ( sv && sv !== trWord(VERSION, 32) ) trMountEv.why = 'server-' + sv; trMountEv = null; }
        k.traceServer = ! trOff && ! trHalt && caps.includes('trace');
        if ( ! k.traceServer ) trReset();
    };
    // mode: false = 10초 묶음 · 'hide' = 탭 숨김(keepalive) · 'leave' = pagehide(keepalive, 날아가는 묶음도 같은 본문으로 다시 — 수신기가 bid 로 거른다)
    k.trFlush = (mode) => {
        if ( ! k.ask || k.traceServer !== true || k.wrongProject || ! k.linked ) return Promise.resolve(false);
        const leave = mode === 'leave';
        if ( trFly && ! leave ) return Promise.resolve(false);
        const batch = trNext(tb);
        if ( ! batch ) return Promise.resolve(false);
        const body = JSON.stringify({ project: cfg.project || undefined, bid: batch.bid, events: batch.events, lost: batch.lost || undefined });
        const url = k.ask + '/trace';
        if ( leave ) { try { fetch(url, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body, keepalive: true }).catch(() => {}); } catch (e) {} return Promise.resolve(true); }
        trFly = true;
        return fetch(url, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body, keepalive: !! mode, ...(mode ? {} : { signal: AbortSignal.timeout(8000) }) })
            .then(async (r) => {
                if ( r.ok ) { trDone(tb, batch); return true; }
                const why = (await r.json().catch(() => ({})))?.reason;
                if ( r.status === 404 && why === 'off' ) { trDone(tb, batch); k.traceServer = false; trReset(); return false; }   // 수신기가 껐다 — 다시 켜질 때까지 모으지 않는다
                if ( r.status === 409 ) { trDone(tb, batch); trHalt = true; k.traceServer = false; trReset(); return false; }   // 다른 프로젝트 — 이 화면에서는 더 보내지 않는다
                if ( r.status < 500 ) trDone(tb, batch);   // 그 밖 4xx 는 다시 보내도 같다 — 버린다. 5xx · 끊김은 남겨 같은 bid 로 다시
                return false;
            }, () => false)
            .finally(() => { trFly = false; if ( ! tb.pend && tb.q.length >= 100 && ! mode ) setTimeout(() => k.trFlush(false), 300); });
    };
    if ( ! trOff ) {
        k.trace('bar.mount', { ok: true, v: VERSION }); trMountEv = tb.q[tb.q.length - 1] || null;
        k.on(document, 'visibilitychange', () => { if ( document.visibilityState === 'hidden' ) k.trFlush('hide'); });
        k.on(window, 'pagehide', () => k.trFlush('leave'));
        const trT = setInterval(() => k.trFlush(false), 10000);
        k.keep(() => clearInterval(trT));
    }

    // 활동 기록 (1.0.43, csh 「클릭 · 활동량 기록 로그 보기」) — 누른 요소 · 이동 · 키 · 스크롤 횟수 · 탭 보임을 모아 10초마다 · pagehide 때 수신기 POST /activity.
    //   모으는 칸 · 안 모으는 칸은 util.js 활동 기록 절. 수신기 /ping 의 activity 가 true 일 때만 보낸다(false 면 버퍼를 비우고 그만 모음).
    //   끊기면 최대 ACT_MAX(500)건까지 들고 있다가 다음에 — 넘치면 오래된 것부터 버리고 버린 수를 묶음에 적는다. 끄기: mount({ activity: false }) · data-activity="off" · preset activity:false
    //   pagehide 는 fetch keepalive(브라우저 한도 64KB) — 60KB 안만, 남은 것은 버린 수로 같은 묶음에(페이지가 닫힌다). 탭 숨김은 버리지 않는다
    const actOff = opts.activity !== undefined ? opts.activity === false || opts.activity === 'off' : P.activity === false;
    const ab = actBuf();
    let actFly = false, actFlyKeep = 0;   // actFlyKeep — 날아가는 keepalive 본문 바이트(떠날 때 64KiB 한도를 같이 쓴다)
    k.activityServer = null;   // null = 아직 모름(ping 전 · 옛 수신기는 false 로 바뀐다)
    k.actBuf = ab;
    k.actReset = () => { ab.q.length = 0; ab.dropped = 0; ab.pend = null; };
    const actWant = () => ! actOff && k.activityServer !== false;
    const actAdd = (ev) => { if ( actWant() ) actPush(ab, ev); };
    // mode: false = 10초 묶음 · 'hide' = 탭 숨김(keepalive, 나머지는 버퍼에 — r48 R5) · 'leave' = pagehide(keepalive, 못 실은 것은 버린 수로 — R4)
    //   묶음마다 bid — 성공을 못 본 묶음은 같은 bid 로 다시 보내고 수신기가 두 번 붙이지 않는다 (R3). 묶음은 keepalive 한도(64KB) 안 60KB
    k.actFlush = (mode) => {
        if ( ! k.ask || k.activityServer !== true || k.wrongProject || k.lite?.() ) return Promise.resolve(false);
        const leave = mode === 'leave';
        if ( actFly && ! leave ) return Promise.resolve(false);
        const bodyOf = (x) => JSON.stringify({ project: cfg.project || undefined, bid: x.bid, events: x.events, dropped: x.dropped || undefined });   // 같은 묶음이면 같은 본문
        if ( leave ) {   // 다시 보낼 묶음은 처음 그대로 · 새 사건은 새 bid 로 따로, 둘 다 keepalive. 날아가는 keepalive 바이트까지 합쳐 60000 안 (r48 S3)
            //   보통(keepalive 아님) 묶음이 날아가는 중이면 페이지와 같이 끊길 수 있다 — 그 묶음도 같은 본문으로 다시(수신기가 bid 로 거른다)
            const list = actLeave(ab, 60000, actBid, actFlyKeep > 0, actFlyKeep, (x) => actBytes(bodyOf(x)));
            list.forEach((x) => { try { fetch(k.ask + '/activity', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: bodyOf(x), keepalive: true }).catch(() => {}); } catch (e) {} });
            return Promise.resolve(list.length > 0);
        }
        const batch = actNext(ab, 1000, 60000);
        if ( ! batch ) return Promise.resolve(false);
        actFly = true;
        const body = bodyOf(batch);
        actFlyKeep = mode ? actBytes(body) : 0;
        return fetch(k.ask + '/activity', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body, keepalive: !! mode, ...(mode ? {} : { signal: AbortSignal.timeout(8000) }) })
            .then(async (r) => {
                if ( r.ok ) { actDone(ab, batch); return true; }
                const why = (await r.json().catch(() => ({})))?.reason;
                if ( r.status === 404 && why === 'off' ) { k.activityServer = false; k.actReset(); return false; }   // 수신기가 껐다 — 다시 켜질 때까지 모으지 않는다
                if ( r.status < 500 ) actDone(ab, batch);   // 4xx(모양 · 프로젝트 · 크기)는 다시 보내도 같다 — 버린다. 5xx · 끊김은 남겨 같은 bid 로 다시
                return false;
            }, () => false)
            .finally(() => {
                actFly = false; actFlyKeep = 0;
                if ( ! ab.pend && ab.q.length >= 100 && ! mode ) setTimeout(() => k.actFlush(false), 300);   // 끊긴 동안 쌓인 것 — 60KB 묶음을 이어서
            });
    };
    if ( ! actOff ) {
        k.on(document, 'click', (e) => {
            if ( document.documentElement?.classList?.contains('kokbar-picking') && ! e.altKey ) return;   // 짚는 중 누름은 화면에 안 간다
            try { const ev = actClick(e, innerWidth, innerHeight, location.href, Date.now()); if ( ev ) actAdd(ev); } catch (x) {}
        }, { capture: true, passive: true });
        k.on(document, 'keydown', (e) => { const t = e.composedPath?.()[0] || e.target; if ( ours(t) || ours(e.target) ) return; actAdd({ t: Date.now(), k: 'key', page: actPage(location.href), n: 1 }); }, { capture: true, passive: true });
        let scrollAt = 0;
        k.on(window, 'scroll', (e) => { const now = Date.now(); if ( now - scrollAt < 1000 || ours(e.target) ) return; scrollAt = now; actAdd({ t: now, k: 'scroll', page: actPage(location.href), n: 1 }); }, { capture: true, passive: true });
        k.on(document, 'visibilitychange', () => { actAdd({ t: Date.now(), k: document.visibilityState === 'hidden' ? 'hidden' : 'visible', page: actPage(location.href) }); if ( document.visibilityState === 'hidden' ) k.actFlush('hide'); });
        k.onRoute(() => actAdd({ t: Date.now(), k: 'route', page: actPage(location.href) }));
        k.on(window, 'pagehide', () => k.actFlush('leave'));
        const actT = setInterval(() => k.actFlush(false), 10000);
        k.keep(() => clearInterval(actT));
    }

    // ── 수신기 — text/plain 이라 사전 요청(preflight) 없이 간다
    // 접수 번호 cid (1.0.37) — 보낼 때마다 하나. 수신기는 같은 cid 를 두 번 저장하지 않고 앞 id 를 돌려준다(dup).
    //   응답이 끊기면(저장은 됐을 수도) 수신기가 살아 있을 때 같은 cid 로 한 번 더 — 그래도 안 되면 부른 쪽이 복사로 넘어간다 (codex 1.0.37 A1)
    // 사진 지문 (1.0.41 r2) — FNV-1a 32비트. 접수 번호 묶음 · 같은 글 연속 판정에 쓴다(사진이 바뀌면 다른 문의)
    k.fp = (str) => { let h = 0x811c9dc5; const t = String(str || ''); for ( let i = 0; i < t.length; i++ ) { h ^= t.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16).padStart(8, '0'); };
    k.picsKey = (images) => (images || []).length + ':' + (images || []).map((x) => k.fp(x)).join(',');
    k.cid = () => 'c' + (globalThis.crypto?.randomUUID ? crypto.randomUUID().replace(/-/g, '') : Date.now().toString(36) + Math.random().toString(36).slice(2, 14));
    // 보내기 결과 (1.0.41, 규칙표 .tmp/kokbar-lab/r42/impl/rules-send.md) — 던지는 오류의 kind:
    //   http    수신기가 답했다(저장 안 됨) — status · reason. 연결 표시는 그대로(왕복은 됐다), 부른 쪽은 원인을 안내하고 글을 그대로 둔다 (F160)
    //   unknown 닿았는지 모름(시간 초과 · 응답 끊김 뒤 확인도 못 함) — cid. 복사하지 않는다(늦게 저장되면 붙여 넣은 것과 두 건, F150). 같은 cid 로 나중에 확인한다
    //   net     안 닿음이 확실하거나 cid 를 모르는 옛 수신기 — 부른 쪽이 복사로 넘어간다(1.0.40 그대로)
    // 시간: 첫 보내기 15초(수신기 한 요청 마감 REQ_BUDGET 12초 + 올리기 여유) · 확인 보내기 8초(같은 cid 의 dup 답 — 사진을 쓰지 않아 짧다). 1.0.40 은 15 + 3 + 15초
    const SEND_MS = 15000, CONFIRM_MS = 8000;
    const sendErr = (kind, msg, extra) => Object.assign(new Error(msg), { kind }, extra || {});
    k.sendErr = sendErr;
    const postTo = async (path, body, confirm) => {
        if ( ! k.ask ) throw sendErr('net', '수신기 주소 없음');
        const go = (ms) => fetch(k.ask + path, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify(body), signal: AbortSignal.timeout(ms) });
        const cidOk = (v) => !! body.cid && vcmp(v || '0', '1.0.37') >= 0;
        let r, retried = !! confirm;
        // 다시 보내기는 cid 를 아는 수신기(1.0.37+)에만 — 옛 수신기는 같은 문의를 또 저장한다 (claude 1.0.37 P2)
        // 보낸 그때의 수신기 판으로 정한다 — 그사이 새 판으로 바뀌어도 옛 판이 받은 것은 cid 기록이 없다 (codex 1.0.37 4차)
        const v0 = k.server || '0';
        try { r = await go(confirm ? CONFIRM_MS : SEND_MS); } catch (e) {
            if ( confirm ) throw sendErr('unknown', '확인하지 못함', { cid: body.cid, cause: e });
            if ( ! cidOk(v0) ) throw sendErr('net', e?.message || '보내지 못함', { cause: e });
            if ( ! await k.ping() || ! cidOk(k.server) ) throw sendErr('unknown', '보냈는지 모름', { cid: body.cid, cause: e });
            retried = true;
            try { r = await go(CONFIRM_MS); } catch (e2) { throw sendErr('unknown', '보냈는지 모름', { cid: body.cid, cause: e2 }); }
        }
        if ( ! r.ok ) {
            const j = await r.json().catch(() => ({}));
            // 확인 보내기의 5xx(바쁨 등)는 앞 보내기가 아직 저장 중일 수 있다 — 모름. 4xx 는 같은 글이라 앞 것도 같은 이유로 안 받혔다
            if ( retried && r.status >= 500 ) throw sendErr('unknown', '보냈는지 모름', { cid: body.cid, status: r.status });
            throw sendErr('http', 'HTTP ' + r.status, { status: r.status, reason: String(j?.reason || '') });
        }
        return r.json().catch(() => ({}));
    };
    // 실패 안내 한 줄 — 막대 · 채팅 · API 보내기가 같이 쓴다 (F160). kept = 글이 칸에 남아 있나
    k.sendWhy = (e, kept) => {
        const keep = kept ? ' · 글은 칸에 그대로' : '';
        if ( e?.kind === 'unknown' ) return '보냈는지 확인하지 못했습니다 — 수신기가 다시 붙으면 같은 접수 번호로 확인합니다(두 번 저장되지 않음)' + keep;
        if ( e?.kind !== 'http' ) return '';
        const s = e.status, why = e.reason ? ' ' + e.reason : '';
        if ( s === 413 ) return '사진이 너무 큽니다(수신기 한도 20MB) — 사진 몇 장을 빼고 다시 보내세요' + keep;
        if ( s === 400 && /^image/.test(e.reason) ) return `사진을 수신기가 읽지 못했습니다(400${why}) — 그 사진을 빼고 다시 보내세요` + keep;
        if ( s === 400 ) return `수신기가 문의 모양을 받지 않았습니다(400${why})` + keep;
        if ( s === 403 ) return '수신기가 이 화면 주소를 받지 않습니다(403) — 수신기 --allow-origin 을 보세요' + keep;
        if ( s === 503 ) return `수신기가 바쁩니다(503${why}) — 잠시 뒤 다시 보내세요` + keep;
        if ( s >= 500 ) return `수신기가 저장하지 못했습니다(HTTP ${s}${why}) — 수신기 터미널 로그(stderr)를 보세요` + keep;
        return `수신기가 받지 않았습니다(HTTP ${s}${why})` + keep;
    };
    k.post = async (body, confirm) => {
        // draft_seq (1.0.20) — 수신기가 문의를 받으면 그 자리(draft: ask · chat, 이어 묻기는 fu-<id>)의 사진 초안을 지우고 이보다 옛 저장은 버린다
        const t0 = Date.now();   // 보내기 직전 시각 — 응답이 늦어도 이어 묻기 시각이 완료보다 뒤로 밀리지 않게 (codex 1.0.37 7차)
        // fails (1.0.41 서버 로그 꼬리) — 최근 실패한 요청 시각(ms). 수신기가 설정된 서버 로그에서 그 시각 근처 줄을 붙인다
        const cid = body.cid || k.cid(), res = await postTo('/ask', { ...body, cid, draft_seq: k.draft.seq(), ...(reqTimes.length ? { fails: reqTimes.slice() } : {}) }, confirm).catch((e) => { k.trSend?.(cid, Date.now() - t0, e); throw e; });
        k.trSend?.(cid, Date.now() - t0, null);   // 진단 기록 — send.ok / send.fail
        // 이어 묻기를 보낸 때를 초까지 적어 둔다 — 기록 시각은 분까지라 같은 분의 세션 완료와 앞뒤를 못 가린다 (codex 1.0.37 6차)
        { const f = String(body.text || '').match(/\[이어서 ([0-9a-f]+)\]/); if ( f ) try { localStorage.setItem('kokbar:fu-at:' + f[1], String(t0)); } catch (e) {} }
        k.emit('sent', body);
        return res;
    };
    // 콕바 자체 문의(「!」) — forge 세션이 받는다. 같은 모양으로 POST /forge
    k.postForge = (body, confirm) => postTo('/forge', { ...body, cid: body.cid || k.cid() }, confirm);
    // 임시 저장 (1.0.9) — 쓰는 글 · 고른 종류는 이 브라우저(localStorage)에 바로, 붙인 사진은 수신기의 drafts/ 폴더에.
    // 새로고침 · 다른 화면으로 가도 같은 사이트면 돌아온다. 보내기에 성공하면 지운다. 옛 수신기(404)면 사진만 못 남긴다
    const dKey = (w) => `kokbar.draft.${cfg.project || '-'}.${w}`, dTimer = {};
    const dFail = {}, setFail = (w, why) => { if ( (dFail[w] || '') === why ) return; dFail[w] = why; k.bar?.paintDraftFail?.(w, why); };
    let dSeq = 0;
    k.draft = {
        load: async (w) => {
            let d = {};
            try { d = JSON.parse(localStorage.getItem(dKey(w)) || '{}') || {}; } catch (e) {}
            let images = [];
            if ( k.ask && ! k.lite?.() ) try { images = (await getJSON(k.ask + '/draft?w=' + w, 3000)).images || []; } catch (e) {}
            return { text: typeof d.text === 'string' ? d.text : '', kind: d.kind || '', images };
        },
        text: (w, text, kind) => {
            try { if ( String(text || '').trim() ) localStorage.setItem(dKey(w), JSON.stringify({ text, kind: kind || '', at: Date.now() })); else localStorage.removeItem(dKey(w)); } catch (e) {}
        },
        // 사진 초안 (1.0.20) — 쓸 때마다 커지는 seq(밀리초 시각, 새로고침해도 커진다)를 실어 수신기가 늦게 도착한 옛 저장을 버린다.
        //   지우기(빈 목록)는 기다리지 않고 바로 · keepalive — 보낸 직후 새로고침 · 이동해도 나간다 (csh 제보: 보낸 사진이 다시 열면 그대로)
        images: (w, images) => {
            clearTimeout(dTimer[w]);
            const seq = k.draft.seq(), put = (keepalive) => k.ask && ! k.lite?.() && fetch(k.ask + '/draft', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ w, images, seq }), keepalive, ...(keepalive ? {} : { signal: AbortSignal.timeout(15000) }) })
                // 사진 저장 실패를 숨기지 않는다 (1.0.37, codex A3) — 413(너무 큼) · 그 밖 HTTP · 끊김을 막대에 「사진 임시 저장 실패」 로
                .then((r) => setFail(w, images.length && ! r.ok ? (r.status === 413 ? '사진이 너무 큽니다' : 'HTTP ' + r.status) : ''), () => setFail(w, images.length ? '수신기에 닿지 않음' : ''));
            if ( ! images.length ) return void put(true);
            dTimer[w] = setTimeout(() => put(false), 400);
        },
        seq: () => (dSeq = Math.max(Date.now(), dSeq + 1)),
        fail: (w) => dFail[w] || '',
        // 보내는 글의 접수 번호 (1.0.41, F150 · F162) — 보낼 때 글 · 사진 지문과 같이 적어 둔다. 새로고침 · 시간 초과 뒤 같은 것을 다시 보내면 같은 cid(수신기가 dup 으로 돌려준다).
        //   글이나 사진(지문 · 장수)이 바뀌면 새 cid(고친 것은 새 문의 — r2, codex 3). 사진만 보내도 기억한다(r2, codex 2). 하루 지나면 버린다(수신기 cids.json 은 최근 500건)
        //   restoring (1.0.42, F203) — 새로고침 뒤 되살릴 때. 수신기는 문의를 받으면 사진 초안을 지우므로 되살린 사진이 0장이면 사진 지문은 보지 않는다(글이 같으면 같은 cid).
        //   되살린 사진이 있는데 지문이 다르면 다른 문의
        cid: (w, text, make, images, restoring) => {
            const key = dKey(w) + '.cid', t = String(text || '').trim(), pk = k.picsKey(images);
            try { const c = JSON.parse(localStorage.getItem(key) || 'null'); if ( c && c.text === t && ((c.pics || '0:') === pk || (restoring && ! (images || []).length)) && typeof c.cid === 'string' && Date.now() - (c.at || 0) < 864e5 ) return c.cid; } catch (e) {}
            if ( ! make || ! (t || (images || []).length) ) return '';
            const cid = k.cid();
            try { localStorage.setItem(key, JSON.stringify({ cid, text: t, pics: pk, at: Date.now() })); } catch (e) {}
            return cid;
        },
        clear: (w) => { k.draft.text(w, ''); k.draft.images(w, []); try { localStorage.removeItem(dKey(w) + '.cid'); } catch (e) {} },
    };
    // 사람이 「완료」 — 수신기가 asks.md 를 [x] 로, notes 에 완료 한 줄. 옛 수신기(404)면 「[완료 id]」 알림으로 대신한다
    k.done = async (id) => {
        if ( k.lite?.() ) return k.mark('완료', id);   // Atelier v1 에는 /done 이 없다 — 알림으로
        try {
            const r = await fetch(k.ask + '/done', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ ask: id }), signal: AbortSignal.timeout(8000) });
            if ( (r.status === 403 || r.status === 404) && ! (await r.json().catch(() => ({}))).reason ) return k.mark('완료', id);   // 옛 수신기는 모르는 POST 를 403
            if ( ! r.ok ) { k.toast('error', '완료로 닫지 못했습니다 (HTTP ' + r.status + ')'); return false; }
            await k.pull(); return true;
        } catch (e) { k.toast('error', '세션 수신기가 꺼져 있어 완료로 닫지 못했습니다'); return false; }
    };
    // Atelier 연동 (link 1, 2026-12-04) — 수신기 /ping atelier 로 기록 줄 카드 칩을 켠다. atelier:true 를 한 번이라도 본 수신기만
    //   이 브라우저(localStorage)에 마지막으로 켜진 때 · 주소(/about links.atelier)를 남긴다 — 꺼진 뒤 · 새로고침 뒤에도 칩이 「(Atelier 꺼짐 · HH:MM 기준)」 으로 남게.
    //   옛 수신기 · atelier:false 만 본 수신기면 k.atl 은 null 그대로(저장 · 요청 · UI 없음, 모드 a)
    const atlKey = ATL_KEY(askUrl, cfg.project);
    k.atl = null;
    try { const s = JSON.parse(localStorage.getItem(atlKey) || 'null'); if ( s && s.up > 0 ) k.atl = { on: false, up: +s.up, url: String(s.url || '') }; } catch (e) {}
    const atlSave = () => { k.atlSaved = Date.now(); try { localStorage.setItem(atlKey, JSON.stringify({ up: k.atl.up, url: k.atl.url })); } catch (e) {} };
    k.atlPing = (on) => {
        if ( ! on && ! k.atl ) return;
        const was = k.atl ? k.atl.on : null, now = Date.now();
        if ( on ) {
            const a = k.atl || (k.atl = { on: true, up: now, url: '' });
            a.on = true; a.up = now;
            if ( (was !== true || ! a.url) && ! k.atlAbout ) {   // 켜질 때마다 주소를 다시 — Atelier 가 다른 포트로 다시 켜졌을 수 있다
                k.atlAbout = getJSON(k.ask + '/about', 3000).then((x) => { const u = String(x?.links?.atelier || ''); if ( u && u !== a.url ) { a.url = u; atlSave(); k.bar_onAtelier?.(); } }).catch(() => {}).finally(() => { k.atlAbout = null; });
            }
            if ( was !== true || now - (k.atlSaved || 0) > 30000 ) atlSave();
        } else { k.atl.on = false; }
        if ( was !== k.atl.on ) { logPush('link', 'Atelier ' + (k.atl.on ? '켜짐' : '꺼짐')); k.bar_onAtelier?.(); }
    };
    // ── 연결 표시 (1.0.39, csh 「연결 안 될 때가 있는데 연결됐다는 표시는 난다」)
    //   전(1.0.38): 근거가 10초마다 한 번 /ping 뿐 — 그 사이 수신기가 죽어도 초록, 보내기(/ask)가 끊겨 복사로 넘어가도 초록,
    //   늦게 온 옛 ping 성공이 새 실패를 덮을 수 있었다(순번 없음), 처리 중(청록) 색이 끊김(빨강)을 덮었다.
    //   이제: 「최근 LINK_FRESH 안에 수신기와 실제 왕복 성공」 + 마지막 /ping 이 이 프로젝트 수신기였을 때만 연결.
    //   막대의 모든 수신기 요청(fetch 감싸개)이 근거 — 성공은 linkAt, 실패는 lostAt(둘 다 요청 시작 시각). 늦게 온 옛 성공은 lostAt 보다 앞이라 덮지 못한다.
    //   보내기 실패(/ask · /forge)는 바로 끊김. 다른 요청 실패는 바로 /ping 으로 확인해 그것도 실패하면 끊김(기록만 막힌 때 깜빡이지 않게).
    //   끊기면 1 → 2 → 4초(5초까지)마다 다시 시도. 1초 시계가 멈췄다 깨어나면(잠자기 · 탭 멈춤) 바로 확인한다
    const LINK_FRESH = 12000, LINK_IDLE = 4000;
    k.linkAt = 0; k.lostAt = 0; k.pingOkAt = 0; k.pingOkSeq = 0; k.pingOk = false; k.linkWhy = ''; k.wrongProject = '';
    // 끊김 뒤에는 /ping 성공만 되살린다 — 보내기만 막힌 때 같은 때 받은 다른 성공(사진 초안 저장 등)이 끊김을 바로 지우지 않게
    let needPing = false;
    let shownWhy = '', backoffMs = 0, probeAt = 0, probeCause = '', probeRun = null;
    const WHY_ORIGIN = '이 화면 주소가 허용 목록에 없음 — kokbar.toml allow-origin', WHY_DOWN = '수신기가 응답하지 않음';
    k.whyOrigin = WHY_ORIGIN;
    let pingN = 0, pingSent = 0, pingLive = 0, retryT = 0, retryN = 0, lastTick = Date.now();
    const linkState = () => k.pingOk && k.linkAt > k.lostAt && Date.now() - k.linkAt < LINK_FRESH ? 'up' : k.wrongProject ? 'wrong' : k.linked === null && ! k.lostAt ? 'wait' : 'down';
    const paintLinkNow = () => {
        const st = linkState(), ok = st === 'up';
        if ( st === k.linkSt ) { if ( st === 'down' && shownWhy !== k.linkWhy ) { shownWhy = k.linkWhy; k.bar?.paintLink(false, st, k.wrongProject); } return ok; }   // 끊김 이유가 뒤늦게 밝혀지면 안내만 다시 그린다
        const was = k.linkSt; k.linkSt = st; shownWhy = k.linkWhy;
        if ( st === 'wait' ) return ok;
        logPush('link', st === 'up' ? (was === 'down' || was === 'wrong' ? '다시 연결됨' : '연결됨') + (k.server ? ' · 수신기 ' + k.server : '') : st === 'wrong' ? '다른 프로젝트 수신기: ' + k.wrongProject : '연결 끊김 · ' + (k.linkWhy || '응답 없음'));
        k.trConn?.(st, k.linkWhy, k.pingCause);   // 진단 기록 — conn.up / conn.down
        if ( ok !== k.linked || was === 'wrong' || st === 'wrong' ) { k.linked = ok; k.bar?.paintLink(ok, st, k.wrongProject); k.emit('link', ok); }
        if ( ok ) setTimeout(() => k.trFlush?.(false), 0);   // 끊겨 있는 동안 들고 있던 기록을 다시 연결되면 바로
        if ( ok && (was === 'wrong' || was === 'down') ) setTimeout(() => k.pull?.(), 0);   // 다른 프로젝트 · 끊김에서 돌아오면 바로 읽는다(30초 주기를 기다리지 않게, 1.0.42 F204)
        if ( ! ok ) { if ( was === 'up' ) k.sr(st === 'wrong' ? '콕바 — 다른 프로젝트의 수신기입니다' : '콕바 연결 끊김 · 다시 시도 중'); k.lostRetry(); }
        else { retryN = 0; clearTimeout(retryT); retryT = 0; }
        return ok;
    };
    k.lostRetry = () => {
        if ( retryT || ! k.ask ) return;
        const ms = backoffMs = Math.min(15000, 1000 * 2 ** Math.min(retryN++, 4));   // 1 → 2 → 4 → 8 → 15초 — 끊긴 동안 계속 늘어난다(1.0.46 K1: 30초에 53번 묻던 것)
        retryT = setTimeout(() => { retryT = 0; if ( document.visibilityState === 'visible' ) k.ping(); else k.lostRetry(); }, ms);
    };
    k.linkSeen = (s0, r, m, u) => {
        if ( ! r.ok ) return;   // 4xx · 5xx — 닿기는 했지만 왕복 성공은 아니다(옛 수신기의 404 · 바쁨 503). 표시는 그대로
        if ( needPing ) return;
        if ( s0 > k.linkAt ) k.linkAt = s0;
        if ( s0 > k.lostAt ) paintLinkNow();
    };
    k.linkLost = (s0, e, m, u) => {
        if ( e?.name === 'AbortError' ) return;   // 막대가 스스로 멈춘 요청
        const send = m === 'POST' && /\/(?:ask|forge)(?:[?#]|$)/.test(String(u));
        // 보내기 실패(네트워크 오류 · 시간 초과)는 그사이 다른 성공이 있었어도 끊김 — 사람은 복사로 넘어간다 (claude 1.0.39 게이트 1차)
        if ( send ) return k.sendFailed();
        if ( k.linkAt > s0 ) return;   // 이 요청을 보낸 뒤 이미 다른 성공이 있었다 — 옛 실패
        if ( ! /\/ping(?:[?#]|$)/.test(String(u)) ) { k.ping(); return; }   // 확인부터 — /ping 도 실패하면 그때 끊김 (끊긴 뒤에는 늘어나는 간격이 막는다)
        if ( pingLive ) return;   // 돌고 있는 확인(k.ping)이 원인까지 밝혀 끊김을 그린다
        k.lostAt = Math.max(k.lostAt, s0 + 1); k.linkWhy = '응답 없음'; needPing = true;
        paintLinkNow();
    };
    // 보내기가 HTTP 오류로 실패해도(바쁨 503 등) 끊김으로 — 「연결됨」 인 채 복사로 넘어가지 않게. 확인 ping 이 붙으면 곧 돌아온다
    k.sendFailed = () => { logPush('link', '보내기 실패'); k.lostAt = Math.max(k.lostAt, Date.now()); k.linkWhy = '보내기 실패'; needPing = true; paintLinkNow(); };
    // 응답 머리가 다른 프로젝트 (1.0.41, F152) — ping 을 기다리지 않고 바로 「다른 프로젝트」. 다음 ping 이 이 프로젝트면 풀린다
    k.wrongSeen = (p, s0) => { k.pingOk = false; k.wrongProject = String(p || '(이름 없음)'); k.lostAt = Math.max(k.lostAt, s0 + 1); k.linkWhy = '다른 프로젝트'; needPing = true; paintLinkNow(); };
    // 연결 확인 — 3초 안에 답이 없으면 끊김. 프로젝트를 정했으면 수신기도 같은 이름이어야 한다. 늦게 온 옛 확인은 표시를 안 바꾼다(순번)
    k.ping = async (seq, force) => {
        if ( ! force && k.lostAt && ! k.pingOk && backoffMs && Date.now() - pingSent < backoffMs ) { k.lostRetry(); return false; }   // 끊긴 동안 넘쳐 묻지 않는다 — 정해진 간격이 지나야(사람이 한 일 · 시계 깨어남은 force)
        const n = ++pingN, s0 = Date.now(), q0 = typeof seq === "number" ? seq : (k.sendSeq = (k.sendSeq || 0) + 1);   // 보낸 차례 — 머리 없는 GET 확인 묶기(F211)
        pingSent = s0;
        let ok = false, wrong = '', fake = false;
        // 되돌림 번호 (1.0.42, F154) — 요청마다 새 번호를 싣고, 수신기가 본문 n 으로 그대로 돌려줘야 진짜 응답. 서비스 워커 캐시 · 프록시가 준 옛 응답은 번호가 다르거나
        //   (1.0.42+ 인데) 없다 — 연결 아님(끊김), 다른 프로젝트로도 안 본다. 1.0.41 까지 수신기는 번호를 모르므로 전처럼 믿는다
        const nonce = Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
        if ( k.ask ) try {
            pingLive++;
            const i = await getJSON(k.ask + '/ping?n=' + nonce, 3000);
            fake = !! i && (i.n !== undefined ? i.n !== nonce : vcmp(String(i.server || '0'), '1.0.42') >= 0);
            const tool = fake ? '' : pingTool(i);
            ok = !! tool && (! cfg.project || i.project === cfg.project);
            if ( ok ) { probeCause = ''; probeAt = 0; k.host = tool; k.server = String(i.server || ''); k.activityServer = i.activity === true && ! k.lite?.(); if ( ! k.activityServer ) k.actReset?.(); k.atlPing?.(i.atelier === true); k.pingCause = ''; k.trPing?.(i); }   // 활동 기록 (1.0.43) — 옛 수신기 · --activity off 면 안 보내고 쌓지도 않는다
            else if ( ! fake ) wrong = tool ? String(i.project || '(이름 없음)') : '(콕바 아님)';
        } catch (e) {
            k.pingCause = e?.name === 'TimeoutError' || e?.name === 'AbortError' ? 'timeout' : '';
            // 닿는데 브라우저가 막은 것(허용 안 된 주소) vs 수신기가 없는 것 — CORS 실패는 둘 다 TypeError 라 읽기 없는 요청(no-cors)으로 한 번 더 본다. 10초에 한 번만
            if ( e?.name === 'TypeError' ) {
                if ( Date.now() - probeAt > 10000 ) {
                    probeAt = Date.now();
                    probeRun = (async () => { try { await (k.rawFetch || window.fetch).call(window, k.ask + '/trace?probe=1', { mode: 'no-cors', cache: 'no-store', signal: AbortSignal.timeout(2000) }); probeCause = 'origin'; } catch (x) { probeCause = 'down'; } })();
                }
                await probeRun;   // 같은 때 도는 다른 확인도 같은 결과를 기다린다
                k.pingCause = probeCause;
            }
        } finally { if ( k.ask ) pingLive--; }
        if ( n !== pingN ) return ok;
        if ( ! ok || ! k.pingOk ) logPush('link', ok ? 'ping 성공 · ' + (Date.now() - s0) + 'ms' : 'ping 실패' + (wrong ? ' · 다른 프로젝트 ' + wrong : fake ? ' · 옛 응답(서비스 워커 캐시 등 — 수신기가 답한 것이 아님)' : ' · ' + (k.pingCause === 'origin' ? WHY_ORIGIN : k.pingCause === 'down' ? WHY_DOWN : '응답 없음')));   // 성공은 끊김 뒤 첫 번만(4초마다 쌓이지 않게)
        k.pingOk = ok; k.wrongProject = wrong;
        if ( ! ok ) { k.lostAt = Math.max(k.lostAt, s0 + 1); k.linkWhy = wrong ? '다른 프로젝트' : fake ? '옛 응답(서비스 워커 캐시 등)' : k.pingCause === 'origin' ? WHY_ORIGIN : k.pingCause === 'down' ? WHY_DOWN : '응답 없음'; needPing = true; }
        else if ( s0 > k.lostAt ) { needPing = false; if ( s0 > k.linkAt ) k.linkAt = s0; k.pingOkAt = Math.max(k.pingOkAt || 0, s0); k.pingOkSeq = Math.max(k.pingOkSeq || 0, q0); }   // 끊김보다 뒤에 보낸 확인만 되살린다 · 머리 없는 GET 확인 묶기(F211)가 이 때를 쓴다
        if ( ! paintLinkNow() ) k.lostRetry();   // 끊긴 동안은 실패마다 다음 시도를 잡는다(1 → 2 → 4 → 5초)
        return ok;
    };
    // 1초 시계 — 오래 조용하면 ping, 신선함이 지나면 끊김으로, 시계가 멈췄다 깨어나면(잠자기) 바로 확인
    k.linkTick = () => {
        const now = Date.now(), gap = now - lastTick; lastTick = now;
        if ( document.visibilityState !== 'visible' ) return;
        if ( gap > 3000 ) k.ping(undefined, true); else if ( (! pingLive && ((k.linkSt === 'up' && now - k.linkAt > LINK_IDLE) || now - pingSent > 10000)) ) k.ping();
        paintLinkNow();
    };
    k.on(window, 'offline', () => { k.lostAt = Date.now(); k.linkWhy = '네트워크 끊김'; needPing = true; paintLinkNow(); });
    k.on(window, 'online', () => k.ping(undefined, true));
    k.on(window, 'pageshow', (e) => { if ( e.persisted ) k.ping(undefined, true); });   // 뒤로 가기 캐시에서 돌아옴 — 멈춰 있던 동안의 표시를 믿지 않는다

    // ── 보낸 뒤 표시 — 처리 중(내 문의 중 답 · 완료가 없고 30분 안) → 답 옴(6초) → 평소. 빨강은 수신기가 응답하지 않을 때만
    const sent = { state: '', pending: 0, was: new Set(), doneT: 0 };
    const paintSent = (state, n) => {
        sent.state = state; sent.pending = n || 0;
        k.bar?.paintSent(state, n);
        [layer, k.bar?.root].forEach((r) => r?.querySelectorAll('.kbc-dot').forEach((x) => x.classList.toggle('is-busy', state === 'busy')));
        k.bar?.root.querySelector('.bar')?.classList.toggle('chat-busy', state === 'busy');   // 1.0.49 — 채팅은 ⋯ 안이라 ⋯ 단추에 처리 중 고리
        k.sr(state === 'busy' ? `세션이 요청${n > 1 ? ' ' + n + '건을' : '을'} 받아 처리하는 중` : state === 'done' ? '세션의 답이 왔다' : '');
        k.emit('state', state);
    };
    const track = (ok, asks, notes) => {
        if ( ! ok ) { clearTimeout(sent.doneT); sent.doneT = 0; sent.was.clear(); return paintSent(''); }
        const CANCEL = /^(?:\[카드 [^\]]+\]\s*)?\[취소 ([0-9a-f]+)\]/, canceled = new Set(), last = {}, ended = new Set();
        asks.forEach((a) => { const m = ! a.src && String(a.request || '').match(CANCEL); if ( m ) canceled.add(m[1]); });   // 내 수신기의 취소만
        notes.forEach((n) => { if ( ! n.ask || n.src ) return; last[n.ask] = Math.max(last[n.ask] || 0, when(n.ts)); if ( n.kind === '완료' || n.kind === '안 함' ) ended.add(n.ask); });
        const now = Date.now(), pend = new Set();
        let finished = false;
        asks.forEach((a) => {
            if ( a.src || CTRL_RE.test(String(a.request || '')) || canceled.has(a.id) ) return;   // 다른 수신기의 문의 · 취소 · 완료 · 나중에 알림 · 취소한 것은 세지 않는다
            if ( a.done || ended.has(a.id) ) { if ( sent.was.has(a.id) ) finished = true; return; }
            if ( now - Math.max(when(a.at), last[a.id] || 0) < 30 * 60000 ) pend.add(a.id);
        });
        sent.was = pend;
        if ( pend.size ) { clearTimeout(sent.doneT); sent.doneT = 0; return paintSent('busy', pend.size); }
        if ( finished ) { clearTimeout(sent.doneT); sent.doneT = setTimeout(() => { sent.doneT = 0; paintSent(''); }, 6000); return paintSent('done'); }
        if ( ! sent.doneT && sent.state ) paintSent('');
    };

    // ── 기록 · 세션의 말 읽기 — 채팅이 켜졌으면 3초마다, 꺼졌으면 처리 중인 것이 있을 때만 5초마다
    k.pullNotes = async () => {
        // notesOk — 이번 차례 받기가 됐는지. 업무 완료 알림은 이것이 참일 때만 열린 id 를 지운다 (codex 1.0.38 3차 P1)
        //   notesAt — 받기를 시작한 시각(성공했을 때만). 업무가 done 으로 보인 뒤에 시작한 받기인지 본다 (codex 1.0.38 4차)
        //   notesTry — 받기를 시작한 시각(성공 · 실패 모두). 막대가 실패한 받기를 한 번씩 세어 물러선다 (claude 1.0.38 8차 P3)
        if ( cfg.notesUrl ) { const t0 = Date.now(); k.notesTry = t0; try { const j = await getJSON(cfg.notesUrl); k.notes = Array.isArray(j?.notes) ? j.notes : []; k.notesOk = Array.isArray(j?.notes); if ( k.notesOk ) k.notesAt = t0; } catch (e) { if ( e?.kokbarWrong ) return k.notes; k.notes = []; k.notesOk = false; if ( k.linked ) k.trace?.('chat.gap', { ok: false, why: 'notes' }); } }   // 다른 프로젝트 수신기면 받은 것을 그대로 둔다 (1.0.41, F152)
        k.info = askInfo(k.asks, k.notes, k.checked);
        // 진행 중 문의가 있을 때만 확인 기록을 읽는다(없는 페이지에 헛걸음 · 404 를 남기지 않게). 못 읽으면 비운다 — 옛 확인을 붙들고 있지 않는다
        if ( cfg.checkedUrl && Object.values(k.info).some((x) => x.doing) ) {
            try { k.checked = await getJSON(cfg.checkedUrl, 3000) || {}; } catch (e) { k.checked = {}; }
            k.info = askInfo(k.asks, k.notes, k.checked);
        }
        return k.notes;
    };
    let pulling = false;
    k.pull = async () => {
        if ( document.hidden || pulling || ! k.ask || k.wrongProject ) return;   // 다른 프로젝트 수신기 — 읽지 않고 보이던 것을 그대로 (1.0.41, F152)
        pulling = true;
        try {
            let ok = false, asks = [];
            try { asks = (await getJSON(k.ask + '/history?limit=' + (cfg.chat ? 500 : 60))).items || []; ok = true; k.asks = asks; } catch (e) { if ( e?.kokbarWrong ) return; if ( k.linked ) k.trace?.('chat.gap', { ok: false, why: 'history' }); }
            const notes = await k.pullNotes();
            track(ok, asks, notes);
            k.bar?.decorate();
            k.chat?.update(ok, asks, notes);
            if ( ! ok && k.linked ) k.ping();
        } finally { pulling = false; }
    };
    // 질문 답에 「완료」 · 「나중에」 (1.0.6) — 수신기에 한 줄로 보낸다. 감독이 받고, 목록은 다음 읽기에 그 표시를 본다
    k.mark = async (what, id) => {
        const ok = await k.send(`[${what} ${id}] ${MARK_TEXT[what]}`, { kind: '요청', ctx: null });
        if ( ok ) { k.asks = [{ id: 'local' + Date.now(), at: new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace('T', ' '), request: `[${what} ${id}]` }, ...k.asks]; k.info = askInfo(k.asks, k.notes, k.checked); k.bar?.decorate(); k.chat?.redraw?.(); }
        return ok;
    };
    k.afterSend = () => { if ( ! sent.state ) paintSent('busy', 1); k.pull(); k.ping(); };
    // API · 기록의 이어 묻기 · 취소가 쓰는 보내기 — 채팅이 있으면 채팅으로(대화에 남는다), 없으면 바로 보내고 실패하면 복사
    k.send = async (text, opt) => {
        opt = Object.assign({ kind: '요청' }, opt);
        if ( k.chat ) return k.chat.send(text, Object.assign({ text }, opt));
        const body = k.compose(String(text ?? '').trim(), opt.kind, opt.ctx || null);
        const images = opt.images || [];
        try { await k.post({ text: body, url: hrefMask(location.href), images, kind: opt.kind }); k.afterSend(); return true; }
        catch (e) {
            // 모름 — 복사하면 늦게 저장된 것과 두 건이 된다 (F150). 원인 있는 실패(HTTP)는 원인을 말하고 글은 복사해 둔다(이 길은 글을 둘 칸이 없다, F160)
            if ( e?.kind === 'unknown' ) { k.toast('warning', k.sendWhy(e)); return false; }
            const why = k.sendWhy(e), ok = await copyText(body);
            k.toast('warning', why ? why + (ok ? ' · 글은 복사했습니다' : '') : ok ? `세션이 받는 중이 아니라 ${images.length ? '글만 복사했습니다, 사진은 칸에 남아 있습니다' : '복사했습니다'} — 작업 세션에 붙여 넣으세요` : '보내지도 복사하지도 못했습니다');
            return false;
        }
    };

    // ── 그리기 — 도중에 실패하면 붙인 것을 걷고 아무것도 안 한 상태로 돌아간다
    try {
        if ( opts.bar !== false && (! P.bar || P.bar()) ) k.bar = makeBar(k);
        if ( cfg.chat && ! (globalThis.KokbarChat && ! globalThis.KokbarChat.__kokbar) ) k.chat = makeChat(k);
    } catch (e) {
        offs.splice(0).forEach((f) => f());
        k.bar?.destroy(); k.chat?.destroy(); layerHost.remove(); cursor.remove();
        console.error('콕바를 그리지 못했다', e);
        return inert('error');
    }

    // ── 페이지 어디서든 그림 붙이기 (1.0.4) — 채팅이 열려 있으면 채팅에, 아니면 문의 칸에.
    //    페이지 자신의 입력칸에 포커스가 있으면 가로채지 않는다. 콕바 안쪽은 각자 처리하므로 건너뛴다. 이미지가 아니면 아무것도 안 한다.
    if ( cfg.globalPaste && (k.bar || k.chat) ) {
        const dest = () => (k.chat && (k.chat.isOpen || ! k.bar)) ? 'chat' : 'ask';
        const give = (files) => (dest() === 'chat' ? k.chat : k.bar).paste(files);
        const editable = (el) => !! el && (el.isContentEditable || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT'
            || (el.tagName === 'INPUT' && ! /^(button|submit|reset|checkbox|radio|file|image|range|color)$/i.test(el.type)));
        k.on(document, 'paste', (e) => {
            if ( e.defaultPrevented || ours(e.target) || ours(e.composedPath?.()[0]) ) return;
            if ( editable(e.composedPath?.()[0] || e.target) || editable(document.activeElement) ) return;
            const fs = pastedImages(e);
            if ( fs.length ) { e.preventDefault(); give(fs); }
        });
        const veil = Object.assign(document.createElement('div'), { className: 'k-drop' });
        veil.hidden = true; layer.append(veil);
        let veilT = 0;
        const hideVeil = () => { clearTimeout(veilT); veil.hidden = true; };
        // 끄는 것이 그림 파일일 수 있을 때만 — 종류를 알려 주는 항목이 그림이 아니면 무시한다 (텍스트 · 링크 · 다른 파일)
        const maybeImage = (e) => hasFiles(e) && ! [...(e.dataTransfer.items || [])].some((it) => it.kind === 'file' && it.type && ! /^image\//.test(it.type));
        k.on(document, 'dragover', (e) => {
            if ( e.defaultPrevented || ours(e.target) || ! maybeImage(e) ) return;
            e.preventDefault();
            veil.textContent = dest() === 'chat' ? '여기에 놓으면 채팅에 붙입니다' : '여기에 놓으면 질문에 붙입니다';
            veil.hidden = false;
            clearTimeout(veilT); veilT = setTimeout(hideVeil, 200);   // dragover 가 멈추면(떠남 · 취소) 덮개를 걷는다
        });
        k.on(document, 'dragleave', (e) => { if ( ! e.relatedTarget ) hideVeil(); });
        k.on(document, 'dragend', hideVeil);
        k.on(document, 'drop', (e) => {
            hideVeil();
            if ( e.defaultPrevented || ours(e.target) || ! maybeImage(e) ) return;
            const fs = [...e.dataTransfer.files].filter((f) => /^image\//.test(f.type));
            if ( fs.length ) { e.preventDefault(); give(fs); }
        });
        k.keep(hideVeil);
    }

    const timers = [setInterval(() => k.linkTick(), 1000),
        setInterval(() => { if ( cfg.chat || sent.was.size || sent.doneT ) k.pull(); }, cfg.chat ? 3000 : 5000),
        // 채팅이 꺼져 있고 처리 중인 것도 없을 때 — 「확인 필요」(처리하는 쪽이 되물음)를 놓치지 않게 30초마다 한 번 (2026-10-28)
        setInterval(() => { if ( ! cfg.chat && ! sent.was.size && ! sent.doneT ) k.pull(); }, 30000)];
    k.keep(() => timers.forEach(clearInterval));
    k.on(document, 'visibilitychange', () => { if ( document.visibilityState === 'visible' ) { k.ping(); k.pull(); } });
    k.ping().then(() => k.pull());

    // ── 호환 전역 (2026-10-02 판 이름 그대로)
    // self() — 옛 판에서 「채팅 없이 기록을 스스로 읽기」 시작. 1.0 은 코어가 늘 읽으므로 한 번 읽기만 한다
    const sentApi = { get state() { return sent.state; }, get pending() { return sent.pending; }, refresh: () => k.pull(), update: track, self: () => { k.pull(); }, __kokbar: true };
    globalThis.KokbarSent = sentApi;
    let chatApi = null;
    if ( k.chat ) {
        const c = k.chat;
        chatApi = { open: c.open, close: c.close, attach: c.attach, send: (text, opt) => c.send(text, Object.assign({ text }, opt || {})), rows: c.rows,
            setDraft: c.setDraft, focus: c.focus, get ctx() { return c.ctx; }, get linked() { return c.linked; }, get draft() { return c.draft; }, __kokbar: true };
        globalThis.KokbarChat = chatApi;
    }

    const pick = (where) => where === 'chat' ? k.chat : k.bar;
    const handle = {
        active: true, version: VERSION, config: cfg,
        el: k.bar?.host || null,
        open: (what, c) => what === 'chat' ? k.chat?.open(c) : k.bar?.open(what),
        send: (text, opt) => k.send(text, opt),
        setDraft: (text, where) => pick(where)?.setDraft(text),
        getDraft: (where) => where === 'chat' ? k.chat?.draft ?? '' : k.bar?.getDraft() ?? '',
        focus: (where) => pick(where)?.focus(),
        on: (evt, fn) => { (handlers[evt] = handlers[evt] || []).push(fn); return () => { handlers[evt] = handlers[evt].filter((f) => f !== fn); }; },
        destroy: () => {
            if ( current !== handle ) return;
            current = null; lastReason = 'destroyed';
            offs.splice(0).forEach((f) => f());
            clearTimeout(sent.doneT);
            clearTimeout(retryT);
            k.bar?.destroy(); k.chat?.destroy();
            layerHost.remove(); cursor.remove();
            document.documentElement.classList.remove('kokbar-picking');
            if ( globalThis.KokbarSent === sentApi ) delete globalThis.KokbarSent;
            if ( chatApi && globalThis.KokbarChat === chatApi ) delete globalThis.KokbarChat;
        },
    };
    current = handle; lastReason = '';
    return handle;
}

// ── 스크립트 태그 — data-enabled="true" 일 때만. 이미 하나 붙어 있으면(중계 페이지에 두 번 붙음) 새로 붙이지 않는다
const fromTag = (s) => {
    const d = s.dataset;
    if ( d.enabled !== 'true' ) { if ( ! current ) lastReason = 'disabled'; return; }
    if ( current ) return;
    let origin = '';
    try { origin = s.src ? new URL(s.src, location.href).origin : ''; } catch (e) {}
    const o = { project: d.project, preset: d.preset, askUrl: d.askUrl, origin, chat: d.chat !== 'off', chatPill: d.chatPill, globalPaste: d.globalPaste, chatNotes: d.chatNotes, chatTitle: d.chatTitle,
        historyUrl: d.historyUrl, checkedUrl: d.checkedUrl, screen: d.screen, mount: d.mount, align: d.align, label: d.label, nonce: d.nonce || s.nonce, actions: d.actions, activity: d.activity, trace: d.trace,
        hosts: d.hosts ? d.hosts.split(',').map((h) => h.trim()).filter(Boolean) : undefined };
    Object.keys(o).forEach((key) => o[key] === undefined && delete o[key]);
    const go = () => mount(o);
    if ( document.readyState === 'loading' ) document.addEventListener('DOMContentLoaded', go, { once: true }); else go();
};
