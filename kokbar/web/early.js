/*! 콕바 먼저 받기 (1.0.30 부터) — 앱보다 먼저 실패한 요청 · 콘솔 오류 · 스크립트 오류를 모아 둔다. 막대(kokbar.js)가 뜨면 이어받는다.
 * SPA(React · Next · Svelte · Vue)는 막대가 앱 마운트 뒤에 붙어 화면이 처음 뜰 때 난 것을 놓친다 (kokbar-lab 2026-11-23).
 * <head> 맨 앞, 앱 스크립트보다 먼저: <script src="http://127.0.0.1:<수신기>/v/<버전>/early.js"></script>  (defer · async 없이)
 * 이 파일은 forge/kokbar/web/early.js — build.py 가 build/early.js 로 옮긴다. 손으로 고치지 않는다.
 */
(function () {
    'use strict';
    if ( window.__kokbarEarly ) return;
    // 막대와 같은 고정 허용 호스트에서만 — 운영 주소에 잘못 남아도 아무것도 감싸지 않는다 (codex 1.0.31)
    if ( ! /^(localhost|127\.0\.0\.1|\[::1\]|.+\.localhost|.+\.test)$/.test(location.hostname) ) return;
    var E = window.__kokbarEarly = { v: 1, reqs: [], cons: [], errs: [], done: false };
    var KEY = /token|secret|pass(?:word|wd)?|pwd|auth|session|cookie|sig(?:nature)?|api[_-]?key|access[_-]?key|private|credential|email|phone|tel/i;
    // 가리기 — 막대(core.js mask)와 같은 규칙. 막대가 이어받기 전에도 원문을 쌓아 두지 않는다 (codex 1.0.30)
    var SQ = /([?&](?:[\w-]*(?:token|key|secret|pass(?:word)?|auth|session|sig|code|email|phone|tel)[\w-]*))=([^&#]*)/gi;
    var mask = function (t) { return String(t == null ? '' : t).replace(SQ, '$1=***')
        .replace(/(authorization"?\s*[:=]\s*"?)(?:(?:Bearer|Basic|Digest|Token|Negotiate|NTLM|DPoP|HOBA|Mutual|AWS4-HMAC-SHA256)\s+)?[^\s"',;&}]+/gi, '$1***').replace(/((?:api[_-]?)?(?:token|secret|password|passwd|pwd|apikey|api_key|access_key|session(?:id)?|cookie|authorization))("?\s*[:=]\s*"?)[^\s"',;&}]+/gi, '$1$2***').replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '***@***')
        .replace(/\b01[016789]-?\d{3,4}-?\d{4}\b/g, '***').replace(/(Bearer\s+)[\w.~+/=-]+/gi, '$1***').replace(/\s+/g, ' ').trim().slice(0, 160); };
    var push = function (a, v) { if ( E.done ) return; a.push(v); if ( a.length > 5 ) a.shift(); };
    // 막대가 이어받기 전에 시작해 뒤에 끝난 요청은 막대에게 넘긴다(막대 감싸기는 이미 나간 요청을 모른다). 이어받은 뒤 시작한 것은 막대가 센다
    var req = function (early, v) { if ( ! early ) return; v[1] = mask(v[1]); if ( E.done ) { if ( typeof E.on === 'function' ) try { E.on(v); } catch (e) {} return; } push(E.reqs, v); };
    var now = function () { return performance.now(); };
    var str = function (x) {
        if ( x instanceof Error ) return x.message;
        if ( x && typeof x === 'object' ) { try { return JSON.stringify(x, function (k, v) { return k && KEY.test(k) ? '***' : v; }); } catch (e) { return '(객체)'; } }
        return String(x);
    };
    var ce = console.error;
    console.error = function () {
        var a = Array.prototype.slice.call(arguments);
        try { push(E.cons, mask(a.map(str).join(' '))); } catch (e) {}
        return ce.apply(this, a);
    };
    var of = window.fetch;
    if ( typeof of === 'function' ) {
        window.fetch = function (input, init) {
            var t0 = now(), mine = ! E.done, u = typeof input === 'string' || input instanceof URL ? String(input) : input && input.url;
            var m = String((init && init.method) || (input && input.method) || 'GET').toUpperCase();
            return of.apply(this, arguments).then(function (r) { if ( ! r.ok && r.type !== 'opaque' ) req(mine, [m, u, r.status, Math.round(now() - t0)]); return r; },
                function (e) { if ( ! e || e.name !== 'AbortError' ) req(mine, [m, u, '연결 실패', Math.round(now() - t0)]); throw e; });
        };
    }
    var X = window.XMLHttpRequest && window.XMLHttpRequest.prototype;
    if ( X ) {
        var oo = X.open, os = X.send;
        X.open = function (m, u) { this.__kbe = { m: String(m || 'GET').toUpperCase(), u: u }; return oo.apply(this, arguments); };
        X.send = function () {
            var x = this, info = x.__kbe;
            if ( info ) { info.t0 = now(); var mine = ! E.done; x.addEventListener('loadend', function () { if ( ! x.status || x.status >= 400 ) req(mine, [info.m, info.u, x.status || '연결 실패', Math.round(now() - info.t0)]); }, { once: true }); }
            return os.apply(this, arguments);
        };
    }
    window.addEventListener('error', function (e) { if ( e.message ) push(E.errs, mask(e.message + (e.filename ? ' (' + e.filename.split('/').pop() + ':' + e.lineno + ')' : ''))); });
    window.addEventListener('unhandledrejection', function (e) { push(E.errs, mask('Promise 거부: ' + str(e.reason && e.reason.message || e.reason))); });
})();
