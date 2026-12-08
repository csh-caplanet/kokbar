/*!
 * 콕바 (kokbar) — 앱 화면 위에 뜨는 LOCAL · 콕 짚기 · 문의 막대. 의존성 없음.
 * 정본: <forge 폴더>/kokbar/src/bar.js (옛 관리자 앱 dist/kokbar.js 에서 그 앱 하드코딩을 data-* 로 뺀 것).
 * dist/kokbar.js 는 build.py 가 transport.js + bar.js + chat.js 를 붙여 만든다 — dist 를 손으로 고치지 않는다.
 *
 * 붙이는 법 — **개발 환경에서만** 이 태그를 내보낸다. 설정은 data-* 로만 준다.
 *   <script src="http://127.0.0.1:8790/kokbar.js" defer
 *           data-enabled="true"                 이것이 없으면 아무것도 하지 않는다 (기본 꺼짐)
 *           data-project="my-app"               허브 설정 project 와 같은 이름. 다르면 연결로 보지 않는다
 *           data-hub="http://127.0.0.1:8790"    허브 주소. 없으면 이 script 의 src 출처
 *           data-ask-url="http://localhost:8902" (옛 방식) 옛 수신기 serve_ask.py 로 보낸다 — 주면 허브 대신 /ping /ask /history
 *           data-history-url="…"                「기록」 의 「전체 보기」 주소. 없으면 목록만
 *           data-mount=".app-header"            막대를 가운데에 둘 요소. 없거나 못 찾으면 화면 위에 떠 있다
 *           data-screen="회원 관리"              화면 이름. 없으면 보낼 때의 document.title
 *           data-hosts="localhost,127.0.0.1"    켜질 호스트. 기본 localhost · 127.0.0.1 · [::1]
 *           data-label="LOCAL"                  배지 글자
 *           data-dark="[data-mode=dark]"        다크 판정 — <html> 에 맞는 선택자, 또는 auto(시스템 설정)
 *           data-modal=".modal.show header :is(h1, h2, h3, span)"   열린 창 제목을 찾을 선택자 (비우면 안 찾음)
 *           data-section=".card, section, .modal .content, form"   짚은 곳의 「구역」 을 찾을 선택자
 *           data-field="label, .field"          짚은 곳의 「칸」 을 찾을 선택자
 *           data-toast="Component.Toast"        앱의 알림 객체 경로(.show({type, content}) 를 가진 것). 없으면 자체 알림
 *           data-transport="auto"               auto(sse → longpoll → poll) · sse · longpoll · poll
 *           data-poll-ms="3000"
 *           data-theme="off"                    막대 자체 색을 끄고 앱의 CSS 변수를 따른다
 *           data-nonce="…"></script>            CSP style-src nonce
 *   알림 함수는 window.KOKBAR_TOAST = function (type, text) {…} 로도 준다 (data-toast 보다 먼저).
 *
 * 안전장치 (둘 다 통과해야 DOM · 이벤트 · 통신을 만든다): data-enabled="true" · location.hostname 이 hosts 안.
 * 이것은 보조 장치다 — 운영 HTML · 번들에서 이 태그를 빼는 것이 먼저다.
 */
(function (global) {
    'use strict';

    const script = document.currentScript;
    const d = script ? script.dataset : {};

    const srcOrigin = (function () { try { return new URL(script.src).origin; } catch (e) { return ''; } })();
    const CFG = {
        enabled: d.enabled === 'true',
        project: d.project || '',
        hub: String(d.hub || srcOrigin || 'http://127.0.0.1:8790').replace(/\/+$/, ''),
        legacyUrl: d.askUrl ? String(d.askUrl).replace(/\/+$/, '') : '',
        historyUrl: d.historyUrl || '',
        label: d.label || 'LOCAL',
        dark: d.dark || '[data-mode=dark]',
        modal: d.modal !== undefined ? d.modal : '.modal.show header :is(h1, h2, h3, span)',
        section: d.section || '.card, section, .modal .content, form',
        field: d.field || 'label, .field, .admin-editor-row',
        toastPath: d.toast || '',
        transport: d.transport || 'auto',
        pollMs: +(d.pollMs || 3000),
        mount: d.mount || null,
        screen: d.screen || null,
        hosts: (d.hosts || 'localhost,127.0.0.1,[::1]').split(',').map(function (h) { return h.trim(); }).filter(Boolean),
        theme: d.theme !== 'off',
        nonce: d.nonce || script?.nonce || '',
        toast: typeof global.KOKBAR_TOAST === 'function' ? global.KOKBAR_TOAST : null,
    };

    if ( ! script )
    {
        global.Kokbar = { active: false, reason: 'no-script-tag' };   // 모듈 · eval 로는 설정을 못 읽는다
        return;
    }
    if ( ! CFG.enabled )
    {
        global.Kokbar = { active: false, reason: 'disabled', config: CFG };
        return;
    }
    // 운영 · 개발서버 주소에서는 막대도 수신 확인도 없다
    if ( ! CFG.hosts.includes(location.hostname) )
    {
        global.Kokbar = { active: false, reason: 'host', config: CFG };
        return;
    }

    let pingMatches = function (info) {
        // 프로젝트를 정했으면 수신기도 같은 이름이어야 한다 — 이름 없는 수신기도 연결로 보지 않는다
        return !! info && info.tool === 'kokbar' && ( ! CFG.project || info.project === CFG.project );
    };

    const CSS = ".admin-local-bar{position:absolute;left:50%;top:50%;transform:translate(-50%, -50%);display:flex;align-items:center;gap:.3rem;padding:.25rem .3rem .25rem .35rem;border:1px dashed color-mix(in srgb, #f59e0b 60%, var(--color-border));border-radius:999px;background-color:color-mix(in srgb, #f59e0b 8%, var(--color-surface));font-size:.78rem;z-index:2147482980}.admin-local-badge{display:inline-flex;align-items:center;gap:.35rem;padding:.15rem .55rem;border-radius:999px;background-color:#b45309;color:#fff;font-weight:700;letter-spacing:.06em;transition:background-color .25s ease}.admin-local-badge i{width:6px;height:6px;border-radius:50%;background-color:#fff;animation:admin-local-blink 2s ease-in-out infinite}.admin-local-bar.is-linked .admin-local-badge{background-color:var(--primary, #4318ff);box-shadow:0 0 0 3px color-mix(in srgb, var(--primary, #4318ff) 22%, transparent)}.admin-local-bar.is-unlinked .admin-local-badge{background-color:#c53030}.admin-local-bar.is-unlinked .admin-local-badge i{animation:none;opacity:.6}@keyframes admin-local-blink{50%{opacity:.35}}@media(prefers-reduced-motion: reduce){.admin-local-badge i{animation:none}}.admin-local-btn{padding:.2rem .6rem;border:0;border-radius:999px;background:none;color:var(--color-text);font:inherit;cursor:pointer;white-space:nowrap}.admin-local-btn:hover{background-color:color-mix(in srgb, #f59e0b 18%, var(--color-surface))}.admin-local-btn.is-ask{font-weight:600;color:#b45309}.admin-local-btn.is-done{color:var(--green-500, #01b574)}.admin-local-pop{position:absolute;top:calc(100% + .5rem);left:50%;transform:translateX(-50%);width:min(26rem,90vw);padding:.7rem;border:1px solid var(--h-line-2);border-radius:14px;background-color:var(--color-surface);box-shadow:0 18px 44px rgba(27,37,89,.22)}.admin-local-pop textarea{width:100%;box-sizing:border-box;resize:vertical;font-size:.86rem}.admin-local-pop-foot{display:flex;align-items:center;justify-content:space-between;gap:.6rem;margin-top:.5rem}.admin-local-pop-foot small{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--color-muted-text)}@media(max-width: 1100px){.admin-local-bar .admin-local-btn:not(.is-ask){display:none}}@media(max-width: 768px){.admin-local-bar{display:none}}.admin-local-dot{display:inline-block;width:7px;height:7px;margin-right:.35rem;border-radius:50%;background-color:var(--gray-300);vertical-align:1px}.admin-local-dot.is-on{background-color:var(--primary, #4318ff);box-shadow:0 0 0 3px color-mix(in srgb, var(--primary, #4318ff) 22%, transparent)}.admin-local-pop-acts{display:flex;gap:.3rem;flex:none}.admin-local-pinned{margin-top:.5rem;padding:.45rem .6rem;border-radius:10px;background-color:color-mix(in srgb, #f59e0b 10%, var(--color-surface));font-size:.76rem;line-height:1.45;color:var(--color-text);white-space:pre-wrap;word-break:break-all}.admin-pick-box{position:fixed;z-index:2147483000;pointer-events:none;border:2px solid #f59e0b;border-radius:6px;background-color:rgba(245,158,11,.12);transition:all .06s}.admin-pick-tag{position:fixed;z-index:2147483001;pointer-events:none;padding:.15rem .45rem;border-radius:6px;background-color:#b45309;color:#fff;font-size:11px;font-family:ui-monospace,Menlo,monospace;white-space:nowrap}body.admin-picking,body.admin-picking *{cursor:crosshair !important}.admin-pin-mark{position:fixed;z-index:2147482990;pointer-events:none;box-sizing:border-box;border:2px solid #b45309;border-radius:6px;background-color:rgba(245,158,11,.1)}.admin-pin-mark::before{content:attr(data-no);position:absolute;left:-10px;top:-10px;min-width:20px;height:20px;padding:0 3px;box-sizing:border-box;border-radius:999px;background-color:#b45309;color:#fff;font:700 12px/20px ui-monospace,Menlo,monospace;text-align:center;box-shadow:0 1px 4px rgba(0,0,0,.25)}.admin-local-btn.is-picking{background-color:#b45309;color:#fff;font-weight:600}.admin-local-pinned{display:flex;flex-direction:column;gap:.3rem;white-space:normal}.admin-local-pinned[hidden]{display:none}.admin-local-pin{display:flex;align-items:flex-start;gap:.4rem}.admin-local-pin b{flex:none;color:#b45309}.admin-local-pin span{flex:1;min-width:0}.admin-local-pin button{flex:none;padding:0 .3rem;border:0;background:none;color:var(--color-muted-text);font-size:1rem;line-height:1;cursor:pointer}.admin-local-pin button:hover{color:var(--red-500)}.admin-local-shots{display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.5rem}.admin-local-shots[hidden]{display:none}.admin-local-shot{position:relative;width:5.5rem;height:3.5rem;padding:0;border:1px solid var(--h-line-2);border-radius:8px;overflow:hidden;background:var(--h-sunken);cursor:pointer}.admin-local-shot img{width:100%;height:100%;object-fit:cover;display:block}.admin-local-shot::after{content:\"×\";position:absolute;top:2px;right:4px;color:#fff;font-size:14px;text-shadow:0 0 3px rgba(0,0,0,.6)}.admin-local-shot:hover{border-color:var(--red-500)}.admin-local-history{position:absolute;top:calc(100% + .5rem);left:50%;transform:translateX(-50%);width:min(30rem,90vw);padding:.6rem;border:1px solid var(--h-line-2);border-radius:14px;background-color:var(--color-surface);box-shadow:0 18px 44px rgba(27,37,89,.22);color:var(--color-text);font-size:.8rem;text-align:left}.admin-local-history-head{display:flex;align-items:center;gap:.5rem;padding:0 .2rem .45rem}.admin-local-history-head small{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--color-muted-text)}.admin-local-history-tabs{display:flex;flex:none;gap:.2rem}.admin-local-history-tabs button{padding:.1rem .5rem;border:1px solid var(--color-border);border-radius:999px;background:none;color:var(--color-muted-text);font:inherit;cursor:pointer}.admin-local-history-tabs button.is-on{border-color:#f59e0b;color:#b45309;font-weight:600}.admin-local-history-tabs.is-kinds{flex-wrap:wrap;padding:0 0 .4rem}.admin-local-kinds{display:flex;flex-wrap:wrap;gap:.3rem;margin:0 0 .45rem}.admin-local-kinds button{padding:.15rem .65rem;border:1px solid var(--color-border);border-radius:999px;background:none;color:var(--color-muted-text);font:inherit;font-size:.8125rem;cursor:pointer}.admin-local-kinds button.is-on{border-color:#f59e0b;background-color:color-mix(in srgb, #f59e0b 12%, transparent);color:#b45309;font-weight:600}.admin-local-kinds button.is-on[data-local-kind=답변]{border-color:var(--primary-500);background-color:color-mix(in srgb, var(--primary-500) 12%, transparent);color:var(--primary-500)}.admin-local-kinds button.is-on[data-local-kind=질문]{border-color:#0284c7;background-color:color-mix(in srgb, #0284c7 12%, transparent);color:#0369a1}.admin-local-kinds button.is-on[data-local-kind=기타]{border-color:var(--color-muted-text);color:var(--color-text)}.admin-local-kind-tag{flex:none;margin-top:.1rem;padding:0 .4rem;border:1px solid #f59e0b;border-radius:999px;color:#b45309;font-size:.6875rem;font-style:normal;font-weight:600;line-height:1.5}.admin-local-kind-tag[data-kind=답변]{border-color:var(--primary-500);color:var(--primary-500)}.admin-local-kind-tag[data-kind=질문]{border-color:#0284c7;color:#0369a1}.admin-local-kind-tag[data-kind=기타]{border-color:var(--color-border);color:var(--color-muted-text)}html[data-mode=dark] .admin-local-kinds button.is-on{color:#fbbf24}html[data-mode=dark] .admin-local-kinds button.is-on[data-local-kind=답변]{color:var(--primary-300, #a78bff)}html[data-mode=dark] .admin-local-kinds button.is-on[data-local-kind=질문],html[data-mode=dark] .admin-local-kind-tag[data-kind=질문]{color:#7dd3fc}html[data-mode=dark] .admin-local-kind-tag{color:#fbbf24}html[data-mode=dark] .admin-local-kind-tag[data-kind=답변]{color:var(--primary-300, #a78bff)}.admin-local-history-list{max-height:min(60vh,28rem);overflow-y:auto;border-top:1px solid var(--color-border)}.admin-local-history-empty{margin:0;padding:.8rem .3rem;color:var(--color-muted-text)}.admin-local-history-item{border-bottom:1px solid var(--color-border)}.admin-local-history-item>summary{display:flex;align-items:flex-start;gap:.45rem;padding:.45rem .3rem;list-style:none;cursor:pointer}.admin-local-history-item>summary::-webkit-details-marker{display:none}.admin-local-history-item>summary:hover{background-color:color-mix(in srgb, #f59e0b 8%, var(--color-surface))}.admin-local-history-item>summary i{flex:none;width:7px;height:7px;margin-top:.4rem;border-radius:50%;background-color:#f59e0b}.admin-local-history-item>summary span{min-width:0}.admin-local-history-item>summary b,.admin-local-history-item>summary small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.admin-local-history-item>summary b{font-weight:600}.admin-local-history-item>summary small{color:var(--color-muted-text);font-size:.72rem}.admin-local-history-item.is-done>summary i{background-color:var(--green-500, #01b574)}.admin-local-history-item.is-done>summary b{font-weight:400;color:var(--color-muted-text)}.admin-local-history-answer{margin:0 0 .45rem;padding:.45rem .6rem;border-left:3px solid var(--green-500, #01b574);border-radius:8px;background-color:color-mix(in srgb, var(--green-500, #01b574) 10%, transparent);color:var(--color-text);white-space:pre-wrap;overflow-wrap:anywhere}.admin-local-history-answer b{display:block;margin-bottom:.15rem;font-size:.72rem}.admin-local-history-body{padding:.1rem .3rem .6rem 1.1rem}.admin-local-history-body p{margin:0 0 .3rem;overflow-wrap:anywhere}.admin-local-history-body a{color:var(--primary, #4318ff)}.admin-local-history-body pre{margin:0 0 .35rem;padding:.4rem .5rem;border-radius:8px;background-color:var(--h-sunken);font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}.admin-local-history-body ol{margin:0 0 .35rem;padding:0;list-style:none;color:var(--color-muted-text);overflow-wrap:anywhere}.admin-local-history-go,.admin-local-history-all{font-weight:600;text-decoration:none}.admin-local-history-all{display:block;padding:.5rem .3rem 0;color:var(--primary, #4318ff)}.admin-local-history-all[hidden]{display:none}";
    const HTML = "<div class=\"admin-local-bar\" id=\"admin-local-bar\">\n    <span class=\"admin-local-badge\" title=\"로컬 스택 (APP_ENV=local) — 개발 · 운영에는 이 막대가 없습니다\">\n        <i aria-hidden=\"true\"></i>LOCAL\n    </span>\n    <button type=\"button\" class=\"admin-local-btn\" data-local-copy=\"url\" title=\"지금 주소를 복사\">주소 복사</button>\n    <button type=\"button\" class=\"admin-local-btn\" data-local-copy=\"all\" title=\"화면 이름 · 주소 · 폭 · 선택한 글자를 문의 양식으로 복사\">전체 복사</button>\n    <button type=\"button\" class=\"admin-local-btn\" data-local-pick title=\"화면을 눌러 짚습니다 — 여러 곳 가능 · Esc 로 끝내고 문의\">📌 콕 짚기</button>\n    <button type=\"button\" class=\"admin-local-btn\" data-local-history aria-expanded=\"false\" title=\"지금까지 보낸 문의 — 어느 화면에서 무엇을 물었나\">기록</button>\n    <button type=\"button\" class=\"admin-local-btn is-ask\" data-local-ask aria-expanded=\"false\"><i class=\"admin-local-dot\" title=\"세션 수신 확인 중\"></i>문의</button>\n    <div class=\"admin-local-history\" data-local-history-pop hidden>\n        <div class=\"admin-local-history-head\">\n            <b>문의 기록</b>\n            <small data-local-history-count></small>\n            <span class=\"admin-local-history-tabs\">\n                <button type=\"button\" class=\"is-on\" data-local-history-filter=\"\">전체</button>\n                <button type=\"button\" data-local-history-filter=\"open\">처리 전</button>\n            </span>\n        </div>\n        <div class=\"admin-local-history-tabs is-kinds\">\n            <button type=\"button\" class=\"is-on\" data-local-history-kind=\"\">모든 종류</button>\n            <button type=\"button\" data-local-history-kind=\"요청\">요청</button>\n            <button type=\"button\" data-local-history-kind=\"답변\">답변</button>\n            <button type=\"button\" data-local-history-kind=\"질문\">질문</button>\n            <button type=\"button\" data-local-history-kind=\"기타\">기타</button>\n        </div>\n        <div class=\"admin-local-history-list\" data-local-history-list></div>\n        <a class=\"admin-local-history-all\" data-local-history-all href=\"#\" target=\"_blank\" rel=\"noopener\">전체 보기 — 검색 · 화면별 · 사진 ↗</a>\n    </div>\n    <div class=\"admin-local-pop\" hidden>\n        <div class=\"admin-local-kinds\" role=\"radiogroup\" aria-label=\"문의 종류\">\n            <button type=\"button\" class=\"is-on\" role=\"radio\" aria-checked=\"true\" data-local-kind=\"요청\" title=\"고쳐 달라 · 해 달라\">요청</button>\n            <button type=\"button\" role=\"radio\" aria-checked=\"false\" data-local-kind=\"답변\" title=\"기록에 대답을 남겨 달라\">답변</button>\n            <button type=\"button\" role=\"radio\" aria-checked=\"false\" data-local-kind=\"질문\" title=\"그냥 물어본다\">질문</button>\n            <button type=\"button\" role=\"radio\" aria-checked=\"false\" data-local-kind=\"기타\" title=\"그 밖의 것\">기타</button>\n        </div>\n        <textarea rows=\"4\" placeholder=\"고칠 점을 적으세요 — 화면 이름 · 주소 · 선택한 글자는 자동으로 붙습니다 · Ctrl+Enter 로 보내기\"></textarea>\n        <div class=\"admin-local-pinned\" data-local-pinned hidden></div>\n        <div class=\"admin-local-shots\" data-local-shots hidden></div>\n        <div class=\"admin-local-pop-foot\">\n            <small data-local-picked></small>\n            <span class=\"admin-local-pop-acts\">\n                <button type=\"button\" class=\"btn sm\" data-local-shot title=\"지금 화면을 사진으로 담아 문의에 붙입니다 — 브라우저가 「이 탭 공유」를 물으면 허용\">📸 화면 담기</button>\n                <button type=\"button\" class=\"btn sm\" data-local-copy=\"ask\">복사</button>\n                <button type=\"button\" class=\"btn sm primary\" data-local-send>보내기</button>\n            </span>\n        </div>\n    </div>\n</div>";

    // 자체 테마 — 호스트 서비스에 같은 이름의 CSS 변수가 없어도 막대가 제 모양을 갖게 막대 안에만 준다.
    // data-theme="off" 면 호스트의 변수(--color-surface 등)를 그대로 따른다.
    const THEME = '#admin-local-bar.kokbar-theme{--color-border:#e5e7eb;--color-surface:#fff;--color-text:#1f2937;--color-muted-text:#6b7280;--h-line-2:#e5e7eb;--h-sunken:#f3f4f6;--primary:#4318ff;--red-500:#ee5d50;--green-500:#01b574;--gray-300:#d1d5db;font-family:system-ui,-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;color:var(--color-text);line-height:1.4}'
        + '#admin-local-bar.kokbar-theme *{box-sizing:border-box}'
        + '#admin-local-bar.kokbar-theme .btn{display:inline-flex;align-items:center;gap:.25rem;padding:.3rem .65rem;border:1px solid var(--color-border);border-radius:8px;background:var(--color-surface);color:var(--color-text);font:inherit;font-size:.8rem;cursor:pointer;white-space:nowrap}'
        + '#admin-local-bar.kokbar-theme .btn:hover{border-color:#f59e0b}'
        + '#admin-local-bar.kokbar-theme .btn.primary{background:var(--primary);border-color:var(--primary);color:#fff}'
        + '#admin-local-bar.kokbar-theme textarea{padding:.5rem .6rem;border:1px solid var(--color-border);border-radius:8px;background:var(--color-surface);color:var(--color-text);font:inherit}';
    // 붙일 자리가 없을 때 — 화면 위 가운데에 떠 있다
    const FLOAT = '#admin-local-bar.kokbar-floating{position:fixed;top:10px;left:50%;transform:translateX(-50%);z-index:2147482000;box-shadow:0 6px 20px rgba(0,0,0,.12)}'
        + '.kokbar-toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:2147483100;max-width:min(32rem,92vw);padding:.6rem 1rem;border-radius:10px;background:#1f2937;color:#fff;font:13px/1.45 system-ui,-apple-system,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.25)}'
        + '.kokbar-toast.is-error{background:#b91c1c}.kokbar-toast.is-warning{background:#b45309}.kokbar-toast.is-success{background:#047857}';

    let builtinToast = function (type, content) {
        let el = Object.assign(document.createElement('div'), { className: 'kokbar-toast is-' + type, textContent: content });
        el.setAttribute('role', 'status');
        document.body.appendChild(el);
        setTimeout(function () { el.remove(); }, 3200);
    };

    let mount = function () {
        if ( document.getElementById('admin-local-bar') )
            return false;   // 이미 있다 (관리자 앱처럼 서버가 그린 곳 · 두 번 불림)

        let style = document.createElement('style');
        style.id = 'kokbar-style';
        if ( CFG.nonce )
            style.nonce = CFG.nonce;
        style.textContent = CSS + (CFG.theme ? THEME : '') + FLOAT;
        document.head.appendChild(style);

        let wrap = document.createElement('div');
        wrap.innerHTML = HTML;
        let bar = wrap.firstElementChild;
        if ( CFG.theme )
            bar.classList.add('kokbar-theme');
        if ( CFG.screen )
            bar.dataset.screen = CFG.screen;
        let badge = bar.querySelector('.admin-local-badge');
        if ( badge )
        {
            badge.lastChild.textContent = CFG.label;
            badge.title = '로컬 개발 화면 — 개발서버 · 운영에는 이 막대가 없습니다';
        }

        let host = CFG.mount ? document.querySelector(CFG.mount) : null;
        if ( host )
        {
            // 막대는 붙인 요소의 가운데에 absolute 로 놓인다 — 기준이 되게 한다
            if ( getComputedStyle(host).position === 'static' )
                host.style.position = 'relative';
            host.appendChild(bar);
        }
        else
        {
            bar.classList.add('kokbar-floating');
            document.body.appendChild(bar);
        }
        return true;
    };

    let start = function () {
        if ( ! mount() )
        {
            // 이미 켜진 콕바가 있다 — 그 상태를 덮지 않는다
            if ( ! global.Kokbar?.active )
                global.Kokbar = { active: false, reason: 'exists', config: CFG };
            return;
        }

        let toast = function (type, content) {
            if ( typeof CFG.toast === 'function' )
                return CFG.toast(type, content);
            // data-toast="Component.Toast" — 앱이 가진 알림 객체를 경로로 찾는다
            let appToast = CFG.toastPath ? CFG.toastPath.split('.').reduce(function (o, k) { return o?.[k]; }, global) : null;
            if ( appToast && typeof appToast.show === 'function' )
                return appToast.show({ type: type, content: content });
            builtinToast(type, content);
        };

        let escapeHtml = function (value) {
            return String(value ?? '')
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        };


        // ── 복사 ──────────────────────────────────────────────────────────
        // `navigator.clipboard` 는 https · localhost 에서만 산다. 개발서버가 http 라 예전 방식으로 한 번 더 받는다.
        let copyText = async function (value) {
            try
            {
                if ( navigator.clipboard && global.isSecureContext )
                {
                    await navigator.clipboard.writeText(value);
                    return true;
                }
            }
            catch (e) {}

            let area = document.createElement('textarea');
            area.value = value;
            area.setAttribute('readonly', '');
            area.style.cssText = 'position:fixed;top:-1000px;opacity:0;';
            document.body.appendChild(area);
            area.select();
            let ok = false;
            try { ok = document.execCommand('copy'); } catch (e) {}
            area.remove();
            return ok;
        };

        // ── 로컬 막대 ─────────────────────────────────────────────────────
        // `layout/admin/local-bar.blade.php` (로컬에서만 그려진다). 고칠 점을 작업 세션에 바로 붙여 넣게
        // 화면 정보를 문의 양식으로 복사한다. **선택한 글자**도 같이 담는다 — 단추를 누르는 순간 선택이 풀리지
        // 않게 mousedown 에서 미리 잡아 둔다.
        let localPicked = '';

        document.addEventListener('mousedown', function (e) {
            if ( ! e.target.closest?.('#admin-local-bar') )
                return;
            let selection = global.getSelection?.();
            // 막대 안의 글자(「LOCAL」 등)를 고른 것은 화면 선택이 아니다
            if ( selection?.anchorNode && document.getElementById('admin-local-bar')?.contains(selection.anchorNode) )
                return;
            let sel = String(selection ?? '').trim();
            if ( sel )
                localPicked = sel.slice(0, 500);
        }, true);

        // 허브 주소 — data-ask-url(옛 수신기)을 주면 옛 주소로, 아니면 허브의 /__hub/*
        const EP = CFG.legacyUrl
            ? { ping: CFG.legacyUrl + '/ping', ask: CFG.legacyUrl + '/ask', history: CFG.legacyUrl + '/history' }
            : { ping: CFG.hub + '/__hub/ping', ask: CFG.hub + '/__hub/asks', history: CFG.hub + '/__hub/asks' };

        // 문의 종류 — 규칙 정본은 kokbar/kinds.json (build.py 가 아래 자리에 넣는다). **판정은 서버가 한다** —
        // 여기서는 칩을 미리 맞춰 보이는 데만 쓴다. 기타는 사람이 고를 때만.
        const KINDS = /*__KOKBAR_KINDS__*/{ kinds: ['요청', '답변', '질문', '기타'], default: '요청', rules: [] };
        const ASK_KINDS = KINDS.kinds;
        const KIND_RULES = KINDS.rules.map(function (r) { return { kind: r.kind, re: new RegExp(r.re), last: !! r.last_line }; });
        let guessKind = function (t) {
            t = String(t ?? '').trim();
            if ( ! t )
                return KINDS.default;
            let last = t.split('\n').filter(function (l) { return l.trim(); }).pop().trim();
            for ( let r of KIND_RULES )
                if ( r.re.test(r.last ? last : t) )
                    return r.kind;
            return KINDS.default;
        };
        let askKind = '요청';
        let askKindLocked = false;   // 사람이 칩을 누르면 그 뒤로는 추정이 덮지 않는다 — 보내기 · 복사에 성공하면 푼다
        let paintKind = function () {
            document.querySelectorAll('#admin-local-bar [data-local-kind]').forEach(function (b) {
                let on = b.getAttribute('data-local-kind') === askKind;
                b.classList.toggle('is-on', on);
                b.setAttribute('aria-checked', on ? 'true' : 'false');
            });
        };

        // 찍은 요소를 사람이 읽을 수 있게 — 어느 구역 · 어느 칸(라벨 / 표 머리글) · 글자 · 크기 · 선택자
        let describeElement = function (el) {
            let short = function (t, n) { t = String(t ?? '').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n) + '…' : t; };
            let lines = [];

            let section = el.closest(CFG.section)?.querySelector(':scope > header :is(h1, h2, h3, h4), :scope > header, h3');
            if ( section )
                lines.push(`구역: ${short(section.textContent, 40)}`);

            let label = el.closest(CFG.field)?.querySelector(':scope > span:first-child, :scope > label, .admin-form-label');
            if ( label && label !== el )
                lines.push(`칸: ${short(label.textContent, 30)}`);

            let td = el.closest('td, th');
            if ( td )
            {
                let table = td.closest('table');
                let idx = Array.from(td.parentElement.children).indexOf(td);
                let head = table?.querySelectorAll('thead th')[idx];
                let rowNo = td.closest('tbody') ? Array.from(td.closest('tbody').children).indexOf(td.parentElement) + 1 : 0;
                lines.push(`표: ${head ? `「${short(head.textContent, 20)}」 칸` : `${idx + 1}번째 칸`}${rowNo ? ` · ${rowNo}번째 줄` : ' · 머리글'}`);
            }

            let text = short(el.innerText || el.value || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt'), 60);
            if ( text )
                lines.push(`글자: "${text}"`);

            let r = el.getBoundingClientRect();
            let cs = getComputedStyle(el);
            lines.push(`크기: ${Math.round(r.width)}×${Math.round(r.height)}px · 위치 x${Math.round(r.left)} y${Math.round(r.top)} · 글자 ${cs.fontSize}`);

            // 선택자 — 가장 가까운 id 부터 네 단계까지
            let path = [];
            for (let n = el; n && n !== document.body && path.length < 5; n = n.parentElement)
            {
                if ( n.id ) { path.unshift('#' + n.id); break; }
                let cls = Array.from(n.classList).filter(function (c) { return ! /^(active|show|hover|focus|is-)/.test(c); }).slice(0, 2).join('.');
                path.unshift(n.tagName.toLowerCase() + (cls ? '.' + cls : ''));
            }
            lines.push(`요소: ${path.join(' > ')}`);

            return lines.join('\n');
        };

        let isDark = function () {
            if ( CFG.dark === 'auto' )
                return !! global.matchMedia?.('(prefers-color-scheme: dark)').matches;
            try { return document.documentElement.matches(CFG.dark); } catch (e) { return false; }
        };

        let localContext = function (memo) {
            let bar = document.getElementById('admin-local-bar');
            let lines = [
                '[로컬 화면 문의]',
                `화면: ${bar?.dataset.screen ?? document.title}`,
                `주소: ${location.href}`,
                `폭: ${global.innerWidth}px · ${isDark() ? '다크' : '라이트'}`,
            ];
            let modal = CFG.modal ? document.querySelector(CFG.modal) : null;
            if ( modal )
                lines.push(`열린 창: ${modal.textContent.trim()}`);
            if ( localPicked )
                lines.push(`선택한 글자: "${localPicked}"`);
            if ( pins.length )
                lines.push(`짚은 곳 (${pins.length}):\n` + pins.map(function (p, i) {
                    return p.desc.split('\n').map(function (l, j) { return (j === 0 ? `  ${pinNo(i)} ` : '     ') + l; }).join('\n');
                }).join('\n'));
            if ( memo !== undefined )
            {
                if ( ! askKindLocked )
                    askKind = guessKind(memo);
                lines.push('종류: ' + askKind);
            }
            lines.push('요청: ' + (memo ? memo.trim() : ''));
            return lines.join('\n');
        };

        // 콕 짚기 — 손을 올린 요소에 주황 테두리, 누를 때마다 **한 곳씩 더한다** (2026-09-23 요청 — 여러 곳을 한 번에).
        // 짚은 곳에는 번호 표(①②③)가 붙고, 같은 곳을 다시 누르면 빠진다. Enter · 막대의 「다 짚음」 으로 끝내면
        // 문의 칸이 열린다. Esc 는 이번에 짚은 것을 모두 버린다.
        let picking = false;
        let pickBox = null;
        let pickTag = null;
        let pins = [];            // [{ el, desc, mark }]

        let pinNo = function (i) { return '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳'[i] ?? `(${i + 1})`; };

        // 번호 표는 화면에 고정(fixed)이라 스크롤하면 요소를 따라 다시 놓는다
        let placeMarks = function () {
            pins.forEach(function (p, i) {
                let r = p.el.getBoundingClientRect();
                p.mark.dataset.no = pinNo(i);
                Object.assign(p.mark.style, { left: r.left - 2 + 'px', top: r.top - 2 + 'px', width: r.width + 4 + 'px', height: r.height + 4 + 'px' });
            });
        };
        document.addEventListener('scroll', function () { if ( pins.length ) placeMarks(); }, true);
        global.addEventListener('resize', function () { if ( pins.length ) placeMarks(); });

        let clearPins = function () {
            pins.forEach(function (p) { p.mark.remove(); });
            pins = [];
        };

        let togglePin = function (el) {
            let at = pins.findIndex(function (p) { return p.el === el; });
            if ( at !== -1 )
            {
                pins[at].mark.remove();
                pins.splice(at, 1);
            }
            else
            {
                let mark = Object.assign(document.createElement('div'), { className: 'admin-pin-mark' });
                document.body.append(mark);
                pins.push({ el: el, desc: describeElement(el), mark: mark });
            }
            placeMarks();
            syncPickButton();
        };

        let syncPickButton = function () {
            let btn = document.querySelector('#admin-local-bar [data-local-pick]');
            if ( ! btn )
                return;
            btn.textContent = picking ? `✔ 다 짚음${pins.length ? ` (${pins.length})` : ''}` : `📌 콕 짚기${pins.length ? ` (${pins.length})` : ''}`;
            btn.classList.toggle('is-picking', picking);
        };

        let renderPins = function () {
            let box = document.querySelector('#admin-local-bar [data-local-pinned]');
            if ( ! box )
                return;
            box.hidden = pins.length === 0;
            box.innerHTML = pins.map(function (p, i) {
                return `<div class="admin-local-pin"><b>${pinNo(i)}</b><span>${escapeHtml(p.desc.split('\n').filter(function (l) { return ! l.startsWith('요소:') && ! l.startsWith('크기:'); }).join(' · '))}</span><button type="button" data-pin-remove="${i}" aria-label="빼기" title="빼기">×</button></div>`;
            }).join('');
        };

        let stopPicking = function (openAsk) {
            picking = false;
            document.body.classList.remove('admin-picking');
            pickBox?.remove();
            pickTag?.remove();
            pickBox = pickTag = null;
            syncPickButton();

            if ( ! openAsk || pins.length === 0 )
                return;
            let bar = document.getElementById('admin-local-bar');
            renderPins();
            bar.querySelector('.admin-local-pop').hidden = false;
            checkAskServer();
            bar.querySelector('.admin-local-pop textarea').focus();
        };

        let startPicking = function () {
            picking = true;
            document.body.classList.add('admin-picking');
            pickBox = Object.assign(document.createElement('div'), { className: 'admin-pick-box' });
            pickTag = Object.assign(document.createElement('div'), { className: 'admin-pick-tag', textContent: '짚을 곳을 누르세요 — 여러 곳 가능 · 다시 누르면 뺌 · Esc(Enter) 로 끝내고 문의' });
            document.body.append(pickBox, pickTag);
            syncPickButton();
        };

        document.addEventListener('mousemove', function (e) {
            if ( ! picking )
                return;
            let el = document.elementFromPoint(e.clientX, e.clientY);
            if ( ! el || el === pickBox || el.classList.contains('admin-pin-mark') || el.closest('#admin-local-bar') )
                return;
            let r = el.getBoundingClientRect();
            Object.assign(pickBox.style, { left: r.left - 2 + 'px', top: r.top - 2 + 'px', width: r.width + 4 + 'px', height: r.height + 4 + 'px' });
            let cls = Array.from(el.classList).slice(0, 2).join('.');
            let already = pins.some(function (p) { return p.el === el; });
            pickTag.textContent = (already ? '다시 누르면 뺌 · ' : '') + el.tagName.toLowerCase() + (cls ? '.' + cls : '') + ` ${Math.round(r.width)}×${Math.round(r.height)}`;
            Object.assign(pickTag.style, { left: Math.max(4, r.left) + 'px', top: Math.max(4, r.top - 24) + 'px' });
        });

        document.addEventListener('keydown', function (e) {
            if ( ! picking )
                return;
            // Esc · Enter 모두 「다 짚음」 — 짚은 곳을 남기고 문의 칸을 연다 (2026-09-23 요청: Esc 로 버리니 문의를 못 했다).
            // 짚은 것을 버리려면 문의 칸 목록의 × 로 뺀다.
            if ( e.key === 'Escape' || e.key === 'Enter' )
            {
                e.preventDefault();
                e.stopPropagation();
                stopPicking(true);
            }
        }, true);

        // 짚는 클릭은 화면의 원래 동작(링크 이동 · 저장 단추)을 막는다 — 캡처 단계에서 먼저 가로챈다.
        // 번호 표는 `pointer-events: none` 이라 그 아래 요소가 잡힌다.
        document.addEventListener('click', function (e) {
            if ( ! picking || e.target.closest('#admin-local-bar') )
                return;
            e.preventDefault();
            e.stopPropagation();
            e.stopImmediatePropagation();

            pickBox.style.display = 'none';
            let el = document.elementFromPoint(e.clientX, e.clientY) ?? e.target;
            pickBox.style.display = '';
            togglePin(el);
        }, true);

        // 문의 칸의 짚은 곳 목록에서 하나 빼기
        document.addEventListener('click', function (e) {
            let rm = e.target.closest?.('#admin-local-bar [data-pin-remove]');
            if ( ! rm )
                return;
            e.stopPropagation();
            let i = Number(rm.getAttribute('data-pin-remove'));
            pins[i]?.mark.remove();
            pins.splice(i, 1);
            placeMarks();
            renderPins();
            syncPickButton();
        }, true);

        // 작업 세션이 수신기를 켜 두었나 — 화면을 열 때 한 번, 그 뒤로는 10초마다 본다 (2026-09-28 요청).
        // 결과는 막대 전체에 is-linked / is-unlinked 로 남겨 LOCAL 배지 색이 바뀐다 — 파랑 = 세션 연결, 빨강 = 끊김.
        // 수신기는 한 건 받으면 끝나므로(세션이 처리하고 다시 켠다) 주기 확인이 있어야 색이 실제와 맞는다.
        let askServerOn = false;
        let pingOk = false;
        let paintLink = function () {
            let bar = document.getElementById('admin-local-bar');
            let dot = bar?.querySelector('.admin-local-dot');
            dot?.classList.toggle('is-on', askServerOn);
            if ( dot )
                dot.title = askServerOn ? '허브가 받는 중 — 「보내기」로 바로 전달' : '허브 꺼짐 — 「보내기」는 복사로 대신합니다';
            if ( bar )
            {
                bar.classList.toggle('is-linked', askServerOn);
                bar.classList.toggle('is-unlinked', ! askServerOn);
            }
        };
        let checkAskServer = async function () {
            let bar = document.getElementById('admin-local-bar');
            let dot = bar?.querySelector('.admin-local-dot');
            try
            {
                // 3초 안에 답이 없으면 끊긴 것으로 본다 (2026-09-28 Codex 검토 — 멈춘 수신기에 매달리지 않게)
                let res = await fetch(EP.ping, { cache: 'no-store', signal: AbortSignal.timeout(3000) });
                // 콕바 수신기이고 같은 프로젝트일 때만 연결로 본다 — 다른 프로젝트가 8902 를 잡고 있어도 파랑이 되지 않게
                askServerOn = res.ok && pingMatches(await res.json().catch(function () { return null; }));
                pingOk = askServerOn;
            }
            catch (e) { askServerOn = false; }
            dot?.classList.toggle('is-on', askServerOn);
            if ( dot )
                dot.title = askServerOn ? '작업 세션이 받는 중 — 「보내기」로 바로 전달' : '세션 수신기 꺼짐 — 「보내기」는 복사로 대신합니다';
            if ( bar )
            {
                bar.classList.toggle('is-linked', askServerOn);
                bar.classList.toggle('is-unlinked', ! askServerOn);
                let badge = bar.querySelector('.admin-local-badge');
                if ( badge )
                    badge.title = askServerOn
                        ? '로컬 · 허브 연결됨 — 「문의」가 세션으로 바로 갑니다'
                        : '로컬 · 허브 끊김 — 「문의」는 클립보드 복사로 대신합니다';
            }
            return askServerOn;
        };

        // 화면을 열 때 바로 보고, 탭이 보이는 동안 10초마다 다시 본다 (숨긴 탭에서는 쉰다)
        if ( document.getElementById('admin-local-bar') )
        {
            checkAskServer();
            setInterval(function () {
                if ( document.visibilityState === 'visible' && ( ! T || T.status === 'off' || ! pingOk ) )
                    checkAskServer();
            }, 10000);
            document.addEventListener('visibilitychange', function () {
                if ( document.visibilityState === 'visible' )
                    checkAskServer();
            });
        }

        // 화면 담기 — 브라우저 화면 공유(getDisplayMedia)로 지금 탭을 한 장 찍는다. 라이브러리 없이 된다.
        // 찍는 동안에는 문의 칸을 감춘다 — 사진에 칸이 끼지 않게. 짚은 번호 표는 그대로 찍힌다(어디를 말하는지 보이게).
        let shots = [];

        let renderShots = function () {
            let box = document.querySelector('#admin-local-bar [data-local-shots]');
            if ( ! box )
                return;
            box.hidden = shots.length === 0;
            box.innerHTML = shots.map(function (src, i) {
                return `<button type="button" class="admin-local-shot" data-shot-remove="${i}" title="눌러서 빼기"><img src="${src}" alt="화면 ${i + 1}"></button>`;
            }).join('');
        };

        let captureShot = async function (bar) {
            if ( ! navigator.mediaDevices?.getDisplayMedia )
            {
                toast('warning', '이 브라우저는 화면 담기를 지원하지 않습니다');
                return;
            }

            let pop = bar.querySelector('.admin-local-pop');
            let stream;
            try
            {
                stream = await navigator.mediaDevices.getDisplayMedia({ video: { displaySurface: 'browser' }, audio: false, preferCurrentTab: true, selfBrowserSurface: 'include' });
            }
            catch (err)
            {
                return;   // 공유를 취소했다
            }

            pop.hidden = true;
            try
            {
                let video = document.createElement('video');
                video.srcObject = stream;
                video.muted = true;
                await video.play();
                // 문의 칸이 사라진 뒤의 화면이 들어오도록 두 번 그릴 틈을 준다
                await new Promise(function (r) { setTimeout(r, 350); });

                let canvas = document.createElement('canvas');
                canvas.width = video.videoWidth;
                canvas.height = video.videoHeight;
                canvas.getContext('2d').drawImage(video, 0, 0);
                shots.push(canvas.toDataURL('image/jpeg', 0.85));
            }
            finally
            {
                stream.getTracks().forEach(function (t) { t.stop(); });
                pop.hidden = false;
            }
            renderShots();
        };

        document.addEventListener('click', function (e) {
            let rm = e.target.closest?.('#admin-local-bar [data-shot-remove]');
            if ( ! rm )
                return;
            e.stopPropagation();
            shots.splice(Number(rm.getAttribute('data-shot-remove')), 1);
            renderShots();
        }, true);

        // 사진은 클립보드에 글과 함께 못 넣는다 — 파일로 내려받아 두면 채팅에 끌어다 놓을 수 있다
        let downloadShots = function () {
            shots.forEach(function (src, i) {
                let a = Object.assign(document.createElement('a'), { href: src, download: `admin-ask-${Date.now()}-${i + 1}.jpg` });
                document.body.appendChild(a);
                a.click();
                a.remove();
            });
        };

        let resetAsk = function (bar) {
            shots = [];
            renderShots();
            let pop = bar.querySelector('.admin-local-pop');
            pop.querySelector('textarea').value = '';
            pop.hidden = true;
            bar.querySelector('[data-local-pinned]').hidden = true;
            localPicked = '';
            clearPins();
            syncPickButton();
            askKind = '요청';
            askKindLocked = false;
            paintKind();
        };

        // 종류 칩 — 누르면 고정, 글을 쓰는 동안은 고정 전까지 추정으로 따라간다
        document.addEventListener('click', function (e) {
            let chip = e.target.closest?.('#admin-local-bar [data-local-kind]');
            if ( ! chip )
                return;
            askKind = chip.getAttribute('data-local-kind');
            askKindLocked = true;
            paintKind();
        });
        document.addEventListener('input', function (e) {
            if ( askKindLocked || ! e.target.matches?.('#admin-local-bar .admin-local-pop textarea') )
                return;
            askKind = guessKind(e.target.value);
            paintKind();
        });

        // 「보내기」 — 수신기가 받으면 전달, 아니면 복사(+사진 내려받기). 복사도 못 하면 적은 것을 그대로 둔다.
        let localSending = false;
        let sendAsk = async function (bar, pop) {
            let text = localContext(pop.querySelector('textarea').value);
            await checkAskServer();
            if ( askServerOn )
            {
                try
                {
                    // text/plain — 사전 요청(preflight) 없이 간다
                    let res = await fetch(EP.ask, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ text: text, url: location.href, images: shots, kind: askKind }), signal: AbortSignal.timeout(15000) });
                    if ( res.ok )
                    {
                        let out = await res.json().catch(function () { return {}; });
                        if ( out.id )
                            rememberAsk(out.id);
                        toast('success', '작업 세션으로 보냈습니다');
                        resetAsk(bar);
                        if ( CFG.legacyUrl )
                        {
                            // 옛 수신기는 한 건 받으면 끝난다(세션이 처리하고 다시 켠다) — 회색으로 둔다
                            askServerOn = false;
                            paintLink();
                        }
                        return;
                    }
                }
                catch (err) {}
            }
            // 복사에 실패하면 적은 글 · 사진 · 짚은 곳을 그대로 둔다 (2026-09-28 Codex 지적 — 지우면 다시 적어야 한다)
            if ( ! await copyText(text) )
            {
                toast('error', '세션이 받는 중이 아니고 복사도 하지 못했습니다 — 내용은 그대로 두었습니다');
                return;
            }
            toast('info', shots.length ? '세션이 받는 중이 아니라 글은 복사, 사진은 내려받았습니다 — 작업 세션에 붙여 넣으세요' : '세션이 받는 중이 아니라 복사했습니다 — 작업 세션에 붙여 넣으세요');
            downloadShots();
            resetAsk(bar);
            return;
        };

        // 「기록」 — 지금까지 보낸 문의 (2026-09-28 요청 — 어느 화면에서 무엇을 물었나).
        // 수신기의 GET /history 로 최근 30건을 받아 막대 아래에 펼친다. 하나를 누르면 요청 전문 · 짚은 곳이 펼쳐진다.
        // 「전체 보기」 는 판 서버(8901)의 asks.html — 검색 · 처리 여부 · 화면별 거르개 · 사진. 수신기가 꺼져 있으면(한 건 받고
        // 세션이 다시 켜기 전) 목록을 못 받으므로 바로 그 페이지를 새 창으로 연다. 창은 누른 순간에 열어야 막히지 않는다.
        const HISTORY_PAGE = CFG.historyUrl;
        let historyItems = [];
        let historyFilter = '';
        let historyKind = '';   // 종류 거르개 — 수신기가 거른 뒤 최근 30건을 준다(거르기 전 30건 안에서 고르지 않는다)

        let renderHistory = function (bar, data) {
            let list = bar.querySelector('[data-local-history-list]');
            let rows = historyItems.filter(function (it) { return historyFilter !== 'open' || ! it.done; });
            if ( data )
            {
                bar.querySelector('[data-local-history-count]').textContent = `${historyKind ? historyKind + ' · ' : ''}최근 ${data.items.length} / 전체 ${data.total}건 · 처리 전 ${data.open}`;
                bar.querySelectorAll('[data-local-history-kind]').forEach(function (b) {
                    let k = b.getAttribute('data-local-history-kind');
                    let n = k ? data.kinds?.[k] : null;
                    b.textContent = (k || '모든 종류') + (n ? ` ${n.total}` : '');
                    b.title = n ? `${k} ${n.total}건 · 처리 전 ${n.open}` : '';
                });
            }
            if ( ! rows.length )
            {
                list.innerHTML = `<p class="admin-local-history-empty">${historyFilter === 'open' ? '처리 전 문의가 없습니다' : '아직 문의가 없습니다'}</p>`;
                return;
            }
            list.innerHTML = rows.map(function (it) {
                let head = String(it.request || '').split('\n').find(function (l) { return l.trim(); }) || '(요청 글 없음)';
                let url = /^https?:\/\//.test(it.url) ? `<a href="${escapeHtml(it.url)}" target="_blank" rel="noopener">${escapeHtml(it.url)}</a>` : escapeHtml(it.url || '—');
                let pins = (it.pin_summary || []).map(function (p, i) { return `<li>${pinNo(i)} ${escapeHtml(p)}</li>`; }).join('');
                let more = HISTORY_PAGE ? `<a class="admin-local-history-go" href="${HISTORY_PAGE}#ask-${encodeURIComponent(it.id)}" target="_blank" rel="noopener">이 문의 크게 보기${it.images.length ? ` · 사진 ${it.images.length}` : ''} ↗</a>` : '';
                let kind = it.kind || '요청';
                // 세션의 답(asks.md 의 「결과:」) — 기록에서 질문과 답을 같이 본다 (2026-09-30 요청)
                let answer = it.result ? `<p class="admin-local-history-answer"><b>답</b>${escapeHtml(it.result)}</p>` : '';
                return `<details class="admin-local-history-item${it.done ? ' is-done' : ''}" data-ask-id="${escapeHtml(it.id)}">`
                    + `<summary><i title="${it.done ? '처리함' : '처리 전'}"></i><em class="admin-local-kind-tag" data-kind="${escapeHtml(kind)}" title="${it.kind_guess ? '종류 줄이 없는 옛 문의 — 글로 추정' : '보낼 때 고른 종류'}">${escapeHtml(kind)}${it.kind_guess ? '?' : ''}</em><span><b>${escapeHtml(head)}</b><small>${escapeHtml(it.at)} · ${escapeHtml(it.screen || '화면 이름 없음')}${it.result ? ' · 답 있음' : ''}</small></span></summary>`
                    + `<div class="admin-local-history-body">${answer}<p>${url}</p><pre>${escapeHtml(it.request || '—')}</pre>${pins ? `<ol>${pins}</ol>` : ''}${more}</div>`
                    + '</details>';
            }).join('');
        };

        let historySeq = 0;   // 종류를 빨리 바꾸면 늦게 온 앞 응답이 덮는다 — 마지막 요청의 답만 쓴다 (2026-09-29 Codex 지적)
        let openHistory = async function (bar, panel) {
            let seq = ++historySeq;
            let list = bar.querySelector('[data-local-history-list]');
            panel.hidden = false;
            bar.querySelector('[data-local-history]').setAttribute('aria-expanded', 'true');
            list.innerHTML = '<p class="admin-local-history-empty">불러오는 중…</p>';
            try
            {
                let res = await fetch(EP.history + '?limit=30' + (historyKind ? '&kind=' + encodeURIComponent(historyKind) : ''), { cache: 'no-store', signal: AbortSignal.timeout(3000) });
                if ( ! res.ok )
                    throw new Error(res.status);
                let data = await res.json();
                if ( seq !== historySeq )
                    return;
                historyItems = data.items || [];
                renderHistory(bar, data);
            }
            catch (err)
            {
                if ( seq !== historySeq )
                    return;
                historyItems = [];
                bar.querySelector('[data-local-history-count]').textContent = '';
                list.innerHTML = '<p class="admin-local-history-empty">허브가 꺼져 있어 목록을 못 받았습니다 — kb serve 로 켭니다</p>';
            }
        };

        document.addEventListener('click', function (e) {
            let bar = e.target.closest?.('#admin-local-bar');
            let panel = document.querySelector('#admin-local-bar [data-local-history-pop]');
            if ( ! panel )
                return;
            if ( ! bar )
            {
                // 바깥을 누르면 닫는다
                if ( ! panel.hidden )
                {
                    panel.hidden = true;
                    document.querySelector('#admin-local-bar [data-local-history]')?.setAttribute('aria-expanded', 'false');
                }
                return;
            }

            let kindTab = e.target.closest('[data-local-history-kind]');
            if ( kindTab )
            {
                historyKind = kindTab.getAttribute('data-local-history-kind');
                panel.querySelectorAll('[data-local-history-kind]').forEach(function (b) { b.classList.toggle('is-on', b === kindTab); });
                openHistory(bar, panel);
                return;
            }

            let tab = e.target.closest('[data-local-history-filter]');
            if ( tab )
            {
                historyFilter = tab.getAttribute('data-local-history-filter');
                panel.querySelectorAll('[data-local-history-filter]').forEach(function (b) { b.classList.toggle('is-on', b === tab); });
                renderHistory(bar);
                return;
            }

            if ( ! e.target.closest('[data-local-history]') )
            {
                // 다른 단추(문의 · 콕 짚기 등)를 누르면 기록은 닫는다 — 창이 둘 겹치지 않게
                if ( ! e.target.closest('[data-local-history-pop]') )
                    panel.hidden = true;
                return;
            }

            bar.querySelector('.admin-local-pop').hidden = true;
            let all = panel.querySelector('[data-local-history-all]');
            all.hidden = ! HISTORY_PAGE;
            all.href = HISTORY_PAGE || '#';
            if ( ! panel.hidden )
            {
                panel.hidden = true;
                e.target.closest('[data-local-history]').setAttribute('aria-expanded', 'false');
                return;
            }
            // 수신기가 꺼진 것을 이미 알면 목록 대신 전체 페이지를 연다 (누른 순간이라 팝업 차단에 걸리지 않는다)
            if ( ! askServerOn && HISTORY_PAGE && bar.classList.contains('is-unlinked') )
            {
                global.open(HISTORY_PAGE, '_blank', 'noopener');
                return;
            }
            openHistory(bar, panel);
        });

        // 문의 칸에서 Ctrl+Enter(맥은 ⌘+Enter 도) 는 「보내기」 (2026-09-28 콕바 문의) — 손을 마우스로 옮기지 않아도 된다
        document.addEventListener('keydown', function (e) {
            if ( e.key !== 'Enter' || ! (e.ctrlKey || e.metaKey) )
                return;
            if ( ! e.target.closest?.('#admin-local-bar .admin-local-pop') )
                return;
            e.preventDefault();
            document.querySelector('#admin-local-bar [data-local-send]')?.click();
        });

        document.addEventListener('click', async function (e) {
            let bar = e.target.closest?.('#admin-local-bar');
            if ( ! bar )
            {
                // 바깥을 누르면 문의 칸을 닫는다
                document.querySelector('#admin-local-bar .admin-local-pop:not([hidden])')?.setAttribute('hidden', '');
                return;
            }

            let pop = bar.querySelector('.admin-local-pop');

            if ( e.target.closest('[data-local-pick]') )
            {
                pop.hidden = true;
                picking ? stopPicking(true) : startPicking();
                return;
            }

            if ( e.target.closest('[data-local-shot]') )
            {
                captureShot(bar);
                return;
            }

            if ( e.target.closest('[data-local-send]') )
            {
                // 보내는 중에 또 누르면 무시한다 — 같은 문의가 두 번 가지 않게 (2026-09-28 Codex 검토)
                if ( localSending )
                    return;
                localSending = true;
                try { await sendAsk(bar, pop); } finally { localSending = false; }
                return;
            }

            // 짚는 중에 「문의」를 누르면 짚기를 끝내고 짚은 곳을 담은 문의 칸을 연다
            if ( e.target.closest('[data-local-ask]') && picking )
            {
                stopPicking(true);
                if ( pins.length === 0 )
                {
                    pop.hidden = false;
                    checkAskServer();
                    pop.querySelector('textarea').focus();
                }
                return;
            }

            if ( e.target.closest('[data-local-ask]') )
            {
                renderPins();
                let open = pop.hidden;
                pop.hidden = ! open;
                e.target.setAttribute('aria-expanded', open ? 'true' : 'false');
                bar.querySelector('[data-local-picked]').textContent = localPicked ? `선택한 글자: "${localPicked.slice(0, 40)}"` : '글자를 선택해 두면 같이 붙습니다';
                if ( open )
                {
                    checkAskServer();
                    pop.querySelector('textarea').focus();
                }
                return;
            }

            let btn = e.target.closest('[data-local-copy]');
            if ( ! btn )
                return;

            let kind = btn.getAttribute('data-local-copy');
            let text = kind === 'url' ? location.href
                : kind === 'ask' ? localContext(pop.querySelector('textarea').value)
                : localContext();

            if ( ! await copyText(text) )
            {
                toast('error', '복사하지 못했습니다');
                return;
            }

            toast('success', kind === 'url' ? '주소를 복사했습니다'
                : kind === 'ask' && shots.length ? '문의 양식은 복사, 사진은 내려받았습니다 — 작업 세션에 붙여 넣으세요'
                : '문의 양식을 복사했습니다 — 작업 세션에 붙여 넣으세요');
            if ( kind === 'ask' )
            {
                downloadShots();   // 복사만으로는 사진이 버려진다 (2026-09-28 Codex 지적)
                resetAsk(bar);
            }
            localPicked = '';
        });

        // ── 허브 이벤트 (SSE → long-poll → 폴링) ───────────────────────
        // 세션의 답이 새로고침 없이 뜨고, 「기록」 이 열려 있으면 바뀐 것만 다시 받는다.
        let T = null;
        let myAsks = (function () { try { return JSON.parse(global.sessionStorage.getItem('kokbar-mine') || '[]'); } catch (e) { return []; } })();
        function rememberAsk(id) {
            myAsks = myAsks.concat([id]).slice(-50);
            try { global.sessionStorage.setItem('kokbar-mine', JSON.stringify(myAsks)); } catch (e) {}
        }
        let listeners = new Set();
        let historyTimer = null;
        let pendingReload = false;
        let typing = function () {
            let a = document.activeElement;
            return !! a && (a.matches?.('textarea, input, [contenteditable]') && String(a.value ?? a.textContent ?? '').trim() !== '');
        };
        let onEvent = function (ev) {
            let data = ev.data || {};
            if ( ev.type === 'reply' && myAsks.includes(data.reply?.ask_id) )
                toast(data.reply.kind === '질문' ? 'warning' : 'info', '세션: ' + String(data.reply.text || '').slice(0, 120));
            else if ( ev.type === 'ask.done' && myAsks.includes(data.id) && ! data.result )
                toast('success', '세션이 문의를 처리했습니다');
            else if ( ev.type === 'reload' )
            {
                // 막대 파일이 바뀌었다 — 적는 중이면 미룬다
                if ( typing() ) pendingReload = true;
                else location.reload();
            }
            if ( /^(ask|reply|import)/.test(ev.type) )
            {
                let panel = document.querySelector('#admin-local-bar [data-local-history-pop]');
                let bar = document.getElementById('admin-local-bar');
                if ( panel && ! panel.hidden && bar )
                {
                    clearTimeout(historyTimer);
                    historyTimer = setTimeout(function () { openHistory(bar, panel); }, 200);
                }
            }
            listeners.forEach(function (fn) { try { fn(ev); } catch (e) {} });
        };
        document.addEventListener('focusout', function () { if ( pendingReload && ! typing() ) location.reload(); });
        if ( ! CFG.legacyUrl && global.KokbarTransport )
        {
            T = global.KokbarTransport.create(CFG.hub, { transport: CFG.transport, pollMs: CFG.pollMs });
            T.on(onEvent);
            T.onStatus(function (st) {
                askServerOn = pingOk && st !== 'off';
                paintLink();
                if ( st === 'off' ) checkAskServer();
            });
        }
        global.Kokbar = {
            active: true, config: CFG, transport: T, endpoints: EP,
            on: function (fn) { listeners.add(fn); return function () { listeners.delete(fn); }; },
            guessKind: guessKind,
        };

    };

    // head 에서 불려도 body 가 생긴 뒤에 시작한다
    if ( document.readyState === 'loading' )
        document.addEventListener('DOMContentLoaded', start, { once: true });
    else
        start();

})(globalThis);
