/* ── 콕바 채팅 ─────────────────────────────────────────────────────────────────
 * 정본: <forge 폴더>/kokbar/src/chat.js (옛 관리자 앱 chat/chat.js 를 허브에 맞춘 것).
 * 막대에 「채팅」 을 더한다. 사용자가 적은 말은 허브(POST /__hub/asks)로 가서 작업 세션(Claude Code · Codex)이 받고,
 * 세션의 답(kb say → /__hub/replies)은 허브 이벤트(SSE)로 바로 뜬다. 통로가 끊기면 30초(옛 방식은 3초)마다 다시 읽는다.
 * build.py 가 transport.js · bar.js 뒤에 이 파일을 붙여 dist/kokbar.js 한 파일로 만든다 — 같은 <script> 태그에서 돈다.
 *
 *   data-chat="off"          채팅만 끈다
 *   data-chat-title="…"      채팅 창 제목
 *   data-chat-notes="/__notes" (옛 방식 data-ask-url 일 때만) 세션의 말을 읽을 주소
 * 페이지 쪽 API — window.KokbarChat: open() · close() · attach({id, title, url}) · send(text, {kind, ctx}) · rows()
 *   이벤트: document 에 'kokbar-chat:rows' (detail = rows) · 'kokbar-chat:card' (detail = 카드 id)
 *   window.KOKBAR_CHAT_CONTEXT(ctx) 가 줄 배열을 돌려주면 보낼 글 머리에 붙인다 (예: 「메뉴: 어드민 › 게시판」)
 */
(function (global) {
    'use strict';

    const script = document.currentScript;
    const d = script ? script.dataset : {};
    const K = global.Kokbar || {};
    if ( ! script || d.chat === 'off' || d.enabled !== 'true' ) return;
    if ( K.reason === 'host' || K.reason === 'disabled' ) return;
    if ( global.KokbarChat ) return;

    const C = K.config || {};
    const LEGACY = C.legacyUrl || '';
    const HUB = LEGACY ? '' : (C.hub || '');
    const ASK_POST = LEGACY ? LEGACY + '/ask' : HUB + '/__hub/asks';
    const HISTORY = LEGACY ? LEGACY + '/history' : HUB + '/__hub/asks';
    const NOTES = LEGACY ? (d.chatNotes || '') : HUB + '/__hub/replies?limit=500';
    const ASK = LEGACY || HUB;
    const TITLE = d.chatTitle || '세션 채팅';
    const PAGE = location.pathname;
    const SEEN_KEY = 'kokbar-chat-seen:' + PAGE;

    const CSS = `
.kbc-pill{position:fixed;right:16px;bottom:16px;z-index:2147482500;display:inline-flex;align-items:center;gap:.45rem;min-height:44px;padding:0 1rem;border-radius:999px;
  border:1px solid color-mix(in srgb,#f59e0b 55%,transparent);background:var(--kbc-surface);color:var(--kbc-text);font:600 13px/1 system-ui,-apple-system,"Apple SD Gothic Neo",sans-serif;cursor:pointer;box-shadow:0 10px 28px rgba(0,0,0,.18)}
.kbc-pill .kbc-dot,.kbc-bar-btn .kbc-dot{width:8px;height:8px;border-radius:50%;background:#9ca3af;flex:none}
.kbc-dot.is-on{background:#059669} .kbc-dot.is-off{background:#dc2626}
.kbc-n{display:none;min-width:1.35em;height:1.35em;padding:0 .3em;border-radius:999px;background:#b45309;color:#fff;font-size:11px;place-items:center}
.kbc-n.has{display:inline-grid}
.kbc{--kbc-surface:var(--color-surface,#fff);--kbc-text:var(--color-text,#1f2937);--kbc-muted:var(--color-muted-text,#4b5563);--kbc-line:var(--color-border,#e5e7eb);--kbc-sunken:var(--h-sunken,#f3f4f6);--kbc-me:#fff7ed;--kbc-me-ink:#7c2d12;--kbc-accent:#b45309;
  position:fixed;right:16px;bottom:72px;z-index:2147482600;width:min(460px,calc(100vw - 24px));height:min(72vh,640px);display:none;flex-direction:column;
  border:1px solid var(--kbc-line);border-radius:16px;background:var(--kbc-surface);color:var(--kbc-text);box-shadow:0 24px 60px rgba(0,0,0,.25);overflow:hidden;
  font:14px/1.55 system-ui,-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}
.kbc-pill{--kbc-surface:var(--color-surface,#fff);--kbc-text:var(--color-text,#1f2937)}
html[data-mode=dark] .kbc,html[data-mode=dark] .kbc-pill{--kbc-surface:var(--color-surface,#1b1e25);--kbc-text:var(--color-text,#e6e3dc);--kbc-muted:var(--color-muted-text,#a3a7b1);--kbc-line:var(--color-border,#2b2f3a);--kbc-sunken:var(--h-sunken,#14161b);--kbc-me:#2e2611;--kbc-me-ink:#fcd9a8;--kbc-accent:#fbbf24}
.kbc.open{display:flex}
.kbc *{box-sizing:border-box}
.kbc-head{display:flex;align-items:center;gap:.6rem;padding:.6rem .8rem;border-bottom:1px solid var(--kbc-line);cursor:move;user-select:none;touch-action:none}
.kbc-head button{cursor:pointer}
.kbc.moving{box-shadow:0 30px 70px rgba(0,0,0,.35);opacity:.97} .kbc.moving *{user-select:none}
.kbc{resize:both;min-width:320px;min-height:300px;max-width:calc(100vw - 8px);max-height:calc(100vh - 8px)}
.kbc-pill{touch-action:none} .kbc-pill.moving{cursor:grabbing;opacity:.9}
.kbc-head b{font-size:14px} .kbc-head small{display:block;color:var(--kbc-muted);font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:30ch}
.kbc-head .kbc-who{min-width:0;flex:1}
.kbc-head button,.kbc-tabs button,.kbc-kind button{background:none;border:1px solid transparent;color:var(--kbc-muted);font:inherit;font-size:12.5px;border-radius:8px;cursor:pointer;min-height:32px;min-width:32px;padding:0 .55rem}
.kbc-head button:hover,.kbc-tabs button:hover{border-color:var(--kbc-line)}
.kbc-tabs{display:flex;gap:.25rem;padding:.35rem .7rem;border-bottom:1px solid var(--kbc-line);background:var(--kbc-sunken)}
.kbc-tabs button[aria-pressed=true],.kbc-kind button[aria-pressed=true]{background:var(--kbc-surface);border-color:var(--kbc-line);color:var(--kbc-text);font-weight:600}
.kbc-log{flex:1;overflow:auto;padding:.8rem;display:flex;flex-direction:column;gap:.55rem;background:var(--kbc-sunken)}
.kbc-row{max-width:88%;padding:.5rem .7rem;border-radius:12px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13.5px}
.kbc-row .kbc-t{display:block;color:var(--kbc-muted);font-size:11px;margin-bottom:.15rem}
.kbc-row.me{align-self:flex-end;background:var(--kbc-me);color:var(--kbc-me-ink);border-bottom-right-radius:4px}
.kbc-row.ai{align-self:flex-start;background:var(--kbc-surface);border:1px solid var(--kbc-line);border-bottom-left-radius:4px}
.kbc-row.ai.k-완료{border-left:3px solid #059669} .kbc-row.ai.k-질문{border-left:3px solid #dc2626}
.kbc-row.sys{align-self:center;background:none;color:var(--kbc-muted);font-size:12px;padding:.2rem}
.kbc-tag{display:inline-block;margin-right:.35rem;padding:0 .4em;border:1px solid currentColor;border-radius:999px;font-size:10.5px;line-height:1.5;vertical-align:1px;opacity:.85}
.kbc-card{display:inline-block;margin-right:.35rem;padding:0 .45em;border-radius:6px;background:rgba(180,83,9,.12);font:600 11.5px ui-monospace,Menlo,monospace;cursor:pointer;border:0;color:inherit}
.kbc-wait{align-self:flex-start;color:#047857;font-size:12.5px} html[data-mode=dark] .kbc-wait{color:#6ee7b7}
.kbc-wait.slow{color:#b91c1c} html[data-mode=dark] .kbc-wait.slow{color:#fca5a5}
.kbc-wait i{font-style:normal;animation:kbc-dot 1.2s infinite} .kbc-wait i:nth-child(2){animation-delay:.2s} .kbc-wait i:nth-child(3){animation-delay:.4s}
@keyframes kbc-dot{0%,80%,100%{opacity:.2}40%{opacity:1}} @media (prefers-reduced-motion:reduce){.kbc-wait i{animation:none}}
.kbc-ctx{display:none;align-items:center;gap:.4rem;margin:0 .7rem;padding:.35rem .6rem;border-radius:10px;background:var(--kbc-me);color:var(--kbc-me-ink);font-size:12.5px}
.kbc-ctx.has{display:flex} .kbc-ctx span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kbc-ctx button{background:none;border:0;color:inherit;cursor:pointer;min-width:28px;min-height:28px;font-size:15px}
.kbc-in{display:flex;flex-direction:column;gap:.4rem;padding:.55rem .7rem .7rem;border-top:1px solid var(--kbc-line)}
.kbc-in-row{display:flex;gap:.45rem;align-items:flex-end}
.kbc-in textarea{flex:1;min-height:44px;max-height:160px;resize:none;field-sizing:content;padding:.55rem .65rem;border:1px solid var(--kbc-line);border-radius:10px;background:var(--kbc-surface);color:var(--kbc-text);font:inherit;font-size:14px;outline:none}
.kbc-in textarea:focus{border-color:#f59e0b;box-shadow:0 0 0 3px rgba(245,158,11,.2)}
.kbc-send{min-height:44px;padding:0 1rem;border:0;border-radius:10px;background:#b45309;color:#fff;font:600 13px system-ui,sans-serif;cursor:pointer}
.kbc-send:disabled{opacity:.55;cursor:default}
.kbc-kind{display:flex;gap:.2rem;align-items:center;font-size:12px;color:var(--kbc-muted)}
.kbc-kind small{margin-left:auto;font-size:11.5px}
.kbc-bar-btn{display:inline-flex;align-items:center;gap:.35rem}
.kbc-fu{display:flex;gap:.35rem;margin-top:.45rem} .kbc-fu textarea{flex:1;min-height:32px;max-height:120px;resize:vertical;field-sizing:content;padding:.35rem .5rem;border:1px solid var(--color-border,#e5e7eb);border-radius:8px;background:var(--color-surface,#fff);color:var(--color-text,#1f2937);font:inherit;font-size:.8rem}
.kbc-fu button{padding:0 .7rem;border:0;border-radius:8px;background:#b45309;color:#fff;font:600 .78rem system-ui,sans-serif;cursor:pointer}
@media (max-width:600px){.kbc{right:0 !important;left:0 !important;top:auto !important;bottom:0 !important;width:100vw !important;height:86vh !important;border-radius:16px 16px 0 0;resize:none}.kbc-head{cursor:default}.kbc-pill{right:12px;bottom:12px}.kbc-kind small{display:none}}
`;

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const when = (t) => Date.parse(String(t || '').replace(' ', 'T')) || 0;
    const CARD_RE = /^\[카드 ([^\]\s]+)\]\s*/;

    let style = document.createElement('style');
    style.textContent = CSS;
    if ( script.nonce ) style.nonce = script.nonce;
    document.head.appendChild(style);

    const pill = document.createElement('button');
    pill.type = 'button'; pill.className = 'kbc-pill'; pill.setAttribute('aria-expanded', 'false');
    pill.innerHTML = '<i class="kbc-dot"></i>채팅<span class="kbc-n"></span>';

    const box = document.createElement('section');
    box.className = 'kbc'; box.setAttribute('aria-label', TITLE);
    box.innerHTML = `<div class="kbc-head"><span class="kbc-who" title="끌어서 옮기기 · 두 번 누르면 제자리"><b>${esc(TITLE)}</b><small data-kbc-sub>수신기 확인 중</small></span>
        <button type="button" data-kbc-max aria-label="크게 · 작게">⤢</button><button type="button" data-kbc-close aria-label="채팅 닫기">✕</button></div>
      <div class="kbc-tabs" role="group" aria-label="대화 거르기"><button type="button" data-f="all" aria-pressed="true">전체</button><button type="button" data-f="open" aria-pressed="false">처리 전</button><button type="button" data-f="page" aria-pressed="false">이 화면</button></div>
      <div class="kbc-log" aria-live="polite"></div>
      <div class="kbc-ctx" data-kbc-ctx><span></span><button type="button" aria-label="붙인 카드 빼기">×</button></div>
      <div class="kbc-in"><div class="kbc-kind" role="group" aria-label="보낼 말의 종류"><button type="button" data-k="요청" aria-pressed="true">요청 — 고쳐 줘</button><button type="button" data-k="질문" aria-pressed="false">질문 — 답만</button><small>Enter 보내기 · Shift+Enter 줄바꿈</small></div>
        <div class="kbc-in-row"><textarea rows="1" placeholder="세션에 바로 말하기" aria-label="세션에 보낼 말"></textarea><button type="button" class="kbc-send">보내기</button></div></div>`;

    const $ = (s) => box.querySelector(s);
    const logEl = $('.kbc-log'), ta = $('textarea'), sendB = $('.kbc-send'), sub = $('[data-kbc-sub]'), ctxEl = $('[data-kbc-ctx]');
    // 콕바 「기록」 칸 — 문의마다 세션의 말을 붙인다(수신기의 「결과:」 는 마지막 완료 답 하나뿐이라 진행 · 질문 답이 안 보였다, 2026-09-30)
    let lastNotes = [];
    const decorateHistory = () => {
        document.querySelectorAll('#admin-local-bar [data-ask-id]').forEach((d) => {
            const mine = lastNotes.filter((n) => n.ask === d.dataset.askId);
            const key = mine.map((n) => n.id).join(',');
            // 이어서 묻기 칸 — 이 문의에 붙는다([이어서 <id>]) (2026-09-30 요청)
            if ( ! d.querySelector('.kbc-fu') ) {
                const fu = document.createElement('div'); fu.className = 'kbc-fu';
                fu.innerHTML = '<textarea rows="1" placeholder="이어서 묻기 — 이 문의에 붙는다 · Enter 보내기" aria-label="이어서 묻기"></textarea><button type="button">보내기</button>';
                const ta = fu.querySelector('textarea');
                const go = async () => { const v = ta.value.trim(); if ( ! v ) return ta.focus(); ta.disabled = true;
                    const ok = await send(`[이어서 ${d.dataset.askId}] ${v}`, { text: v, kind: '질문', ctx: null }); ta.disabled = false; if ( ok ) ta.value = ''; };
                fu.querySelector('button').onclick = go;
                ta.addEventListener('keydown', (e) => { if ( e.key === 'Enter' && ! e.shiftKey && ! e.isComposing ) { e.preventDefault(); go(); } });
                d.querySelector('.admin-local-history-body')?.append(fu);
            }
            if ( d.dataset.kbcNotes === key ) return;
            d.dataset.kbcNotes = key;
            d.querySelector('.kbc-hnotes')?.remove();
            if ( ! mine.length ) return;
            d.querySelector('.admin-local-history-answer')?.remove();   // 같은 답을 두 번 보이지 않게
            const box = document.createElement('div'); box.className = 'kbc-hnotes';
            box.innerHTML = mine.map((n) => `<p class="admin-local-history-answer"><b>세션 · ${esc(n.kind || '')} · ${esc(String(n.ts || '').slice(5, 16))}</b>${esc(n.text)}</p>`).join('');
            d.querySelector('.admin-local-history-body')?.prepend(box);
            const sm = d.querySelector('summary small'); if ( sm && ! /답 \d/.test(sm.textContent) ) sm.textContent = sm.textContent.replace(' · 답 있음', '') + ` · 답 ${mine.length}`;
        });
    };
    new MutationObserver(() => decorateHistory()).observe(document.documentElement, { childList: true, subtree: true });
    let sending = false, kind = '요청', filt = sessionStorage.getItem('kbc-filter') || 'all', ctx = null, rows = [], lastKey = '', up = null, local = [];
    let seen = +(localStorage.getItem(SEEN_KEY) || 0);

    const barBtn = () => {
        const bar = document.getElementById('admin-local-bar');
        if ( ! bar || bar.querySelector('[data-kbc-open]') ) return;
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'admin-local-btn kbc-bar-btn'; b.dataset.kbcOpen = '';
        b.innerHTML = '<i class="kbc-dot"></i>채팅<span class="kbc-n"></span>';
        b.title = '작업 세션과 채팅 — 카드의 「세션에 보내기」 도 여기로 온다';
        b.onclick = () => toggle(! box.classList.contains('open'));
        bar.insertBefore(b, bar.querySelector('[data-local-ask]'));
    };

    const markSeen = () => { seen = Date.now(); localStorage.setItem(SEEN_KEY, seen); document.querySelectorAll('.kbc-n').forEach((n) => n.classList.remove('has')); };
    const toggle = (on) => {
        box.classList.toggle('open', on); pill.setAttribute('aria-expanded', on); pill.hidden = on && innerWidth <= 600;
        sessionStorage.setItem('kbc-open', on ? '1' : '');
        if ( on ) { restorePos(); markSeen(); setTimeout(() => ta.focus(), 30); logEl.scrollTop = logEl.scrollHeight; }
    };
    pill.onclick = () => { if ( pillMoved ) { pillMoved = false; return; } toggle(! box.classList.contains('open')); };
    $('[data-kbc-close]').onclick = () => { toggle(false); pill.hidden = false; };
    // ── 자리 · 크기 — 머리를 끌어 옮기고 오른쪽 아래 모서리로 크기를 바꾼다. 기억하고, 두 번 누르면 제자리 (2026-09-30) ──
    const POS = 'kokbar-chat-pos', PILL = 'kokbar-chat-pill';
    const wide = () => innerWidth > 600;
    const clamp = (x, y, w, h) => [Math.min(Math.max(x, 4 - w + 120), innerWidth - 120), Math.min(Math.max(y, 4), innerHeight - 48)];   // 머리 120px 은 늘 화면 안
    const place = (x, y) => { const r = box.getBoundingClientRect(); [x, y] = clamp(x, y, r.width, r.height); Object.assign(box.style, { left: x + 'px', top: y + 'px', right: 'auto', bottom: 'auto' }); };
    const savePos = () => { if ( ! wide() || ! box.style.left ) return; const r = box.getBoundingClientRect(); localStorage.setItem(POS, JSON.stringify({ x: r.left, y: r.top, w: r.width, h: r.height })); };
    const restorePos = () => {
        if ( ! wide() ) return;
        let v = null; try { v = JSON.parse(localStorage.getItem(POS) || 'null'); } catch (e) {}
        if ( ! v ) return;
        box.style.width = Math.min(v.w, innerWidth - 8) + 'px'; box.style.height = Math.min(v.h, innerHeight - 8) + 'px';
        place(v.x, v.y);
    };
    const resetPos = () => { ['left', 'top', 'right', 'bottom', 'width', 'height'].forEach((k) => box.style[k] = ''); localStorage.removeItem(POS); };
    const dragOn = (el, onMove, onEnd, skip) => el.addEventListener('pointerdown', (e) => {
        if ( e.button !== 0 || ! wide() || (skip && skip(e)) ) return;
        const x0 = e.clientX, y0 = e.clientY; let moved = false;
        el.setPointerCapture(e.pointerId);
        const mv = (ev) => { const dx = ev.clientX - x0, dy = ev.clientY - y0; if ( ! moved && Math.hypot(dx, dy) < 4 ) return; if ( ! moved ) { moved = true; onMove.start?.(); } onMove(dx, dy); };
        const up = () => { el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up); onEnd(moved); };
        el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
    });
    let base = null;
    const moveBox = (dx, dy) => place(base.x + dx, base.y + dy);
    moveBox.start = () => { const r = box.getBoundingClientRect(); base = { x: r.left, y: r.top }; box.classList.add('moving'); };
    dragOn($('.kbc-head'), moveBox, (moved) => { box.classList.remove('moving'); if ( moved ) savePos(); }, (e) => !! e.target.closest('button'));
    $('.kbc-head').addEventListener('dblclick', (e) => { if ( ! e.target.closest('button') ) resetPos(); });
    // 크기를 바꾸면(모서리 끌기) 기억한다 — 오른쪽 아래 기준이면 왼쪽 위 기준으로 바꿔 둔다
    box.addEventListener('pointerdown', (e) => { const r = box.getBoundingClientRect(); if ( wide() && e.clientX > r.right - 20 && e.clientY > r.bottom - 20 && ! box.style.left ) place(r.left, r.top); });
    let rsT; new ResizeObserver(() => { if ( ! box.classList.contains('open') ) return; clearTimeout(rsT); rsT = setTimeout(savePos, 300); }).observe(box);
    addEventListener('resize', () => { if ( box.style.left && wide() ) { const r = box.getBoundingClientRect(); place(r.left, r.top); } });
    // 알약도 옮길 수 있다 (누르기와 끌기는 4px 로 가른다)
    let pbase = null, pillMoved = false;
    const movePill = (dx, dy) => { const x = Math.min(Math.max(pbase.x + dx, 4), innerWidth - pbase.w - 4), y = Math.min(Math.max(pbase.y + dy, 4), innerHeight - pbase.h - 4); Object.assign(pill.style, { left: x + 'px', top: y + 'px', right: 'auto', bottom: 'auto' }); };
    movePill.start = () => { const r = pill.getBoundingClientRect(); pbase = { x: r.left, y: r.top, w: r.width, h: r.height }; pill.classList.add('moving'); };
    dragOn(pill, movePill, (moved) => { pill.classList.remove('moving'); pillMoved = moved; if ( moved ) { const r = pill.getBoundingClientRect(); localStorage.setItem(PILL, JSON.stringify({ x: r.left, y: r.top })); } });
    pill.addEventListener('dblclick', () => { ['left', 'top', 'right', 'bottom'].forEach((k) => pill.style[k] = ''); localStorage.removeItem(PILL); });
    try { const v = JSON.parse(localStorage.getItem(PILL) || 'null'); if ( v && wide() ) Object.assign(pill.style, { left: Math.min(v.x, innerWidth - 120) + 'px', top: Math.min(v.y, innerHeight - 50) + 'px', right: 'auto', bottom: 'auto' }); } catch (e) {}

    $('[data-kbc-max]').onclick = () => {
        const big = box.offsetWidth > Math.min(880, innerWidth * .6);
        if ( big ) { box.style.width = box.style.height = ''; } else { box.style.width = 'min(900px,calc(100vw - 24px))'; box.style.height = 'min(88vh,900px)'; }
        if ( box.style.left ) { const r = box.getBoundingClientRect(); place(Math.min(r.left, innerWidth - r.width - 8), Math.min(r.top, innerHeight - r.height - 8)); }
        savePos();
    };
    box.querySelectorAll('.kbc-tabs button').forEach((b) => {
        b.setAttribute('aria-pressed', b.dataset.f === filt);
        b.onclick = () => { filt = b.dataset.f; sessionStorage.setItem('kbc-filter', filt); box.querySelectorAll('.kbc-tabs button').forEach((x) => x.setAttribute('aria-pressed', x === b)); lastKey = ''; draw(); };
    });
    box.querySelectorAll('.kbc-kind button').forEach((b) => b.onclick = () => {
        kind = b.dataset.k; box.querySelectorAll('.kbc-kind button').forEach((x) => x.setAttribute('aria-pressed', x === b));
        ta.placeholder = kind === '요청' ? '고칠 것 · 할 일을 적는다' : '궁금한 것을 묻는다 — 고치지 않고 답만'; ta.focus();
    });
    ctxEl.querySelector('button').onclick = () => attach(null);
    logEl.addEventListener('click', (e) => {
        const c = e.target.closest('.kbc-card');
        if ( c ) document.dispatchEvent(new CustomEvent('kokbar-chat:card', { detail: c.dataset.card }));
    });

    const attach = (c) => {
        ctx = c && c.id ? c : null;
        ctxEl.classList.toggle('has', !! ctx);
        ctxEl.querySelector('span').textContent = ctx ? `📎 ${ctx.id === 'pick' ? '미리보기' : '카드 ' + ctx.id}${ctx.lines ? ` · 짚은 곳 ${ctx.lines.filter((l) => /^\s{2}\S/.test(l) && !/^\s{5}/.test(l)).length}` : ''} · ${ctx.title || ''}` : '';
    };

    const draw = () => {
        let list = rows;
        if ( filt === 'open' ) {
            const ids = new Set(rows.filter((r) => r.who === 'me' && ! r.done).map((r) => r.id));
            list = rows.filter((r) => r.who === 'me' ? ids.has(r.id) : ids.has(r.ask));
        } else if ( filt === 'page' ) {
            const ids = new Set(rows.filter((r) => r.who === 'me' && r.page === PAGE).map((r) => r.id));
            list = rows.filter((r) => r.who === 'me' ? ids.has(r.id) : (ids.has(r.ask) || ! r.ask));
        }
        const key = filt + '|' + list.map((r) => r.k + (r.done ? 1 : 0)).join('|') + '|' + local.length + '|' + Math.floor(Date.now() / 60000);
        if ( key === lastKey ) return;
        lastKey = key;
        const stick = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 60;
        const lastMe = [...list].reverse().find((r) => r.who === 'me');
        const answered = lastMe && (lastMe.done || list.some((r) => r.who === 'ai' && r.ask === lastMe.id && r.kind === '완료'));
        const heard = lastMe && list.some((r) => r.who === 'ai' && r.ask === lastMe.id);
        const mins = lastMe ? (Date.now() - when(lastMe.at)) / 60000 : 0;
        const wait = lastMe && ! answered
            ? `<div class="kbc-wait${mins > 10 && ! heard ? ' slow' : ''}">${heard ? '세션이 작업 중' : mins > 10 ? '10분 넘게 답이 없다 — 세션이 다른 일 중일 수 있다' : '세션에 전달됨 · 답을 쓰는 중'}<i>.</i><i>.</i><i>.</i></div>` : '';
        const card = (r) => r.card ? `<button type="button" class="kbc-card" data-card="${esc(r.card)}" title="이 카드로 가기">${esc(r.card)}</button>` : '';
        logEl.innerHTML = (list.length
            ? list.map((r) => `<div class="kbc-row ${r.who}${r.kind ? ' k-' + esc(r.kind) : ''}"><span class="kbc-t">${esc(String(r.at).slice(5, 16))}${r.who === 'me' ? ` · <span class="kbc-tag">${esc(r.label || '요청')}</span><span class="kbc-tag">${r.done ? '처리함' : r.heard ? '작업 중' : '받음'}</span>` : r.kind ? ` · ${esc(r.kind)}` : ''}</span>${card(r)}${esc(r.text)}</div>`).join('')
            : '<div class="kbc-row sys">아직 주고받은 말이 없다. 아래에 적어 보내면 작업 세션이 받는다.</div>')
            + local.map((m) => `<div class="kbc-row sys">${esc(m)}</div>`).join('') + wait;
        if ( stick || ! box.classList.contains('open') ) logEl.scrollTop = logEl.scrollHeight;
        const unread = rows.filter((r) => r.who === 'ai' && when(r.at) > seen).length;
        if ( box.classList.contains('open') && ! document.hidden ) markSeen();
        else document.querySelectorAll('.kbc-n').forEach((n) => { n.textContent = unread; n.classList.toggle('has', unread > 0); });
    };

    const pull = async () => {
        if ( document.hidden ) return;
        let asks = [], notes = [], ok = false;
        try { const r = await fetch(HISTORY + '?limit=500', { cache: 'no-cache' }); if ( r.ok ) { ok = true; asks = (await r.json()).items || []; } } catch (e) {}
        if ( NOTES ) try { notes = (await (await fetch(NOTES, { cache: 'no-cache' })).json()).notes || []; } catch (e) {}
        lastNotes = notes; decorateHistory();
        if ( ok !== up ) {
            up = ok;
            document.querySelectorAll('.kbc-dot').forEach((x) => x.className = 'kbc-dot ' + (ok ? 'is-on' : 'is-off'));
            sub.textContent = ok ? `받는 중 · ${ASK.replace(/^https?:\/\//, '')}${K.transport ? ' · ' + K.transport.status : ''}` : '허브 꺼짐 — kb serve 로 켠다';
        }
        rows = [
            ...asks.map((a) => {
                let text = String(a.request || '').trim(), card = '';
                const m = text.match(CARD_RE); if ( m ) { card = m[1]; text = text.slice(m[0].length); }
                let page = ''; try { page = new URL(a.url || '').pathname; } catch (e) {}
                return { k: 'a' + a.id, id: a.id, who: 'me', at: a.at || '', text: text || '(짚은 곳만 보냄)', done: !! a.done, label: a.kind || '', card, page, url: a.url || '',
                         heard: notes.some((n) => n.ask === a.id) };
            }),
            ...notes.map((n) => { let text = String(n.text || ''), card = n.card || ''; return { k: 'n' + n.id, who: 'ai', at: n.ts || '', text, kind: n.kind, ask: n.ask || '', card }; }),
        ].sort((x, y) => when(x.at) - when(y.at));
        draw();
        document.dispatchEvent(new CustomEvent('kokbar-chat:rows', { detail: rows }));
    };

    // 한 줄 칸(카드 번호 · 제목 · 주소 · 짚은 곳 줄)의 줄바꿈 문자 → 공백. 칸 글에 줄바꿈을 넣어 「요청:」 줄을 꾸미지 못하게 (공개판 검토 M1)
    const oneLine = (s) => String(s ?? '').replace(/(?:\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029])+/g, ' ');
    const send = async (text, opt) => {
        opt = opt || {};
        text = String(text ?? ta.value).trim();
        const c = opt.ctx !== undefined ? opt.ctx : ctx;
        const k = opt.kind || kind;
        if ( ! text || sending ) return false;   // 보내는 중 Enter 연타 — 한 번만 (Codex 지적 4)
        sending = true; sendB.disabled = true;
        const body = [
            '[로컬 화면 문의]',
            `화면: ${document.title}`,
            `주소: ${location.href}`,
            `폭: ${innerWidth}px · ${document.documentElement.dataset.mode === 'dark' ? '다크' : '라이트'}`,
            // 페이지가 주는 자리 정보(예: Hangar 의 「메뉴: 어드민 › 게시판관리」) — window.KOKBAR_CHAT_CONTEXT() 가 줄 배열을 돌려준다
            ...(typeof global.KOKBAR_CHAT_CONTEXT === 'function' ? (() => { try { return global.KOKBAR_CHAT_CONTEXT(c) || []; } catch (e) { return []; } })() : []),
            ...(c ? [`카드: ${oneLine(c.id)} · ${oneLine(c.title || '')}`, ...(c.url ? [`카드 주소: ${oneLine(c.url)}`] : []), ...(c.lines || [])] : []),   // lines 는 화면이 만든 여러 줄 묶음(짚은 곳) — 글자 칸은 거기서 이미 한 줄로 접는다
            `종류: ${k}`,
            `요청: ${c && /^[\w-]+$/.test(c.id) && ! ['pick', 'ops'].includes(c.id) ? `[카드 ${c.id}] ` : ''}${text}`,
        ].join('\n');
        try {
            const r = await fetch(ASK_POST, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ text: body, url: location.href, images: [], kind: k }) });
            if ( ! r.ok ) throw new Error('HTTP ' + r.status);
            if ( opt.text === undefined ) ta.value = '';
            attach(null); local = []; lastKey = ''; await pull();
            return true;
        } catch (e) {
            // 수신기가 없으면 복사로 대신한다 — 적은 글은 지우지 않는다
            let copied = false;
            try { await navigator.clipboard.writeText(body); copied = true; } catch (x) {}
            local.push(`보내지 못했다 (${e.message}) — ${copied ? '문의 글을 복사했다. 세션에 붙여 넣는다' : '적은 글은 그대로 두었다'}`);
            lastKey = ''; draw();
            return false;
        } finally { sending = false; sendB.disabled = false; }
    };

    sendB.onclick = () => send();
    ta.addEventListener('keydown', (e) => {
        if ( e.key === 'Enter' && ! e.shiftKey && ! e.isComposing ) { e.preventDefault(); send(); }
        if ( e.key === 'Escape' ) toggle(false);
    });
    addEventListener('keydown', (e) => { if ( (e.ctrlKey || e.metaKey) && e.key === '`' ) { e.preventDefault(); toggle(! box.classList.contains('open')); } });
    document.addEventListener('visibilitychange', () => { if ( ! document.hidden ) pull(); });

    const start = () => {
        document.body.append(pill, box);
        barBtn(); setTimeout(barBtn, 400); setTimeout(barBtn, 1500);   // 막대가 늦게 붙는 화면
        if ( sessionStorage.getItem('kbc-open') ) toggle(true);
        pull();
        // 허브 이벤트가 오면 모아서 한 번 다시 읽는다 (ETag 라 안 바뀐 것은 304). 통로가 없거나 끊기면 주기적으로.
        let pt = null;
        const soon = () => { clearTimeout(pt); pt = setTimeout(pull, 150); };
        if ( K.on ) K.on((ev) => { if ( /^(ask|reply|import)/.test(ev.type) ) soon(); });
        if ( K.transport ) K.transport.onStatus((st) => { up = null; soon(); });
        setInterval(() => { if ( ! K.transport || K.transport.status === 'off' ) pull(); }, K.transport ? 30000 : 3000);
    };
    if ( document.readyState === 'loading' ) document.addEventListener('DOMContentLoaded', start); else start();

    global.KokbarChat = {
        open: (c) => { if ( c ) attach(c); toggle(true); },
        get ctx() { return ctx; },
        close: () => toggle(false),
        attach, send: (text, opt) => send(text, Object.assign({ text }, opt || {})),
        rows: () => rows.slice(),
        get linked() { return up; },
    };
})(globalThis);
