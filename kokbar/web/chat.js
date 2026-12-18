/* ── 채팅 (원본: chat/chat.js 2026-10-02 판) ──
 * 적은 말은 수신기(POST /ask)로 가서 작업 세션이 받고, 세션의 말(notes)은 3초마다 읽어 띄운다.
 * 오른쪽 아래 알약 · 끌어 옮기기 · 크기 바꾸기(기억, 두 번 누르면 제자리) · 거르기(전체 · 처리 전 · 이 화면) · 카드 문맥 · 그림 붙이기 ·
 * 문의 번호 복사 · 취소 · 읽지 않은 수 · 좁은 화면에서 창 단추 피하기. Ctrl/⌘+` 로 열고 닫는다.
 */
function makeChat(k) {
    const PAGE = location.pathname, SEEN_KEY = 'kokbar-chat-seen:' + PAGE, POS = 'kokbar-chat-pos', PILL = 'kokbar-chat-pill';
    const CARD_RE = /^\[카드 ([^\]\s]+)\]\s*/, SYS_RE = /^\[(이어서|취소|완료|나중에) [0-9a-f]+\]/;
    const L = k.layer;
    const pill = document.createElement('button');
    pill.type = 'button'; pill.className = 'kbc-pill'; pill.setAttribute('part', 'pill'); pill.setAttribute('aria-expanded', 'false');
    pill.innerHTML = '<i class="kbc-dot" aria-hidden="true"></i>채팅<span class="kbc-n"></span>';
    const box = document.createElement('section');
    box.className = 'kbc'; box.setAttribute('part', 'chat'); box.setAttribute('aria-label', k.cfg.chatTitle);
    box.innerHTML = `<div class="kbc-head"><span class="kbc-who" title="끌어서 옮기기 · 두 번 누르면 제자리"><b>${esc(k.cfg.chatTitle)}</b><small data-kbc-sub>수신기 확인 중</small></span>
        <button type="button" data-kbc-max aria-label="크게 · 작게">⤢</button><button type="button" data-kbc-close aria-label="채팅 닫기">✕</button></div>
      <div class="kbc-tabs" role="group" aria-label="대화 거르기"><button type="button" data-f="all">전체</button><button type="button" data-f="open">처리 전</button><button type="button" data-f="page">이 화면</button></div>
      <div class="kbc-log" aria-live="polite"></div>
      <div class="kbc-ctx"><span></span><button type="button" aria-label="붙인 카드 빼기">×</button></div>
      <div class="kbc-in"><div class="kbc-kind" role="group" aria-label="보낼 말의 종류"><button type="button" data-k="요청" aria-pressed="true">요청 — 고쳐 줘</button><button type="button" data-k="질문" aria-pressed="false">질문 — 답만</button><small>Enter 보내기 · Shift+Enter 줄바꿈</small></div>
        <div class="kbc-pics" hidden></div><div class="kbc-in-row"><textarea rows="1" placeholder="세션에 바로 말하기 · 복사한 그림은 ⌘V" aria-label="세션에 보낼 말"></textarea><button type="button" class="kbc-send">보내기</button></div></div>`;
    if ( k.cfg.chatPill || ! k.bar ) L.append(pill, box); else L.append(box);   // 알약은 켠 사이트만 — 아니면 막대 ⋯ 메뉴의 「채팅」(1.0.49)
    kqBind(box);   // 채팅 안의 긴 내 말 접기 (1.0.48)
    const $ = (s) => box.querySelector(s);
    const logEl = $('.kbc-log'), ta = $('textarea'), sendB = $('.kbc-send'), sub = $('[data-kbc-sub]'), ctxEl = $('.kbc-ctx'), picsEl = $('.kbc-pics');
    let laterOpen = false, sending = false, kind = '요청', filt = sessionStorage.getItem('kbc-filter') || 'all', ctx = null, rows = [], lastKey = '', up = null, local = [], pics = [];
    // 처음 여는 브라우저(저장값 없음)는 지금까지 것을 읽은 것으로 보고 그 뒤 새 답만 센다 — 옛 판은 0 에서 세어 전체 건수가 떴다
    let seen = +localStorage.getItem(SEEN_KEY);
    if ( ! seen ) { seen = Date.now(); localStorage.setItem(SEEN_KEY, seen); }

    const barBtn = k.bar?.addButton('<i class="kbc-dot" aria-hidden="true"></i>' + k.bar.icon('chat') + '<span class="kbc-n"></span>', () => toggle(! box.classList.contains('open')), '채팅 — 작업 세션과 채팅 · 카드의 「세션에 보내기」 도 여기로 온다', '채팅');
    barBtn?.classList.add('is-chat');   // 좁은 화면에서는 오른쪽 아래 「채팅」 단추가 같은 일을 해 막대에서 뺀다 (1.0.28)
    if ( barBtn ) barBtn.setAttribute('part', 'chat-btn');
    const each = (sel, fn) => [L, k.bar?.root].forEach((r) => r?.querySelectorAll(sel).forEach(fn));

    const isOpen = () => box.classList.contains('open');
    const markSeen = () => { seen = Date.now(); localStorage.setItem(SEEN_KEY, seen); each('.kbc-n', (n) => n.classList.remove('has')); k.bar?.root.querySelector('.bar')?.classList.remove('chat-new'); };
    const wide = () => innerWidth > 600;
    const toggle = (on) => {
        box.classList.toggle('open', on);
        pill.setAttribute('aria-expanded', on); barBtn?.setAttribute('aria-expanded', on);
        pill.hidden = on && ! wide();
        k.bar?.host.toggleAttribute('data-chat-open', on);
        sessionStorage.setItem('kbc-open', on ? '1' : '');
        if ( on ) { restorePos(); markSeen(); setTimeout(() => ta.focus(), 30); logEl.scrollTop = logEl.scrollHeight; }
        else if ( box.contains(L.activeElement) ) (pill.isConnected ? pill : k.bar?.root.querySelector('[data-more]'))?.focus();
    };
    let pillMoved = false;
    pill.onclick = () => { if ( pillMoved ) { pillMoved = false; return; } toggle(! isOpen()); };
    $('[data-kbc-close]').onclick = () => { toggle(false); pill.hidden = false; };

    // ── 자리 · 크기 — 머리를 끌어 옮기고 모서리로 크기를 바꾼다. 기억하고, 두 번 누르면 제자리
    const clamp = (x, y, w) => [Math.min(Math.max(x, 4 - w + 120), innerWidth - 120), Math.min(Math.max(y, 4), innerHeight - 48)];   // 머리 120px 은 늘 화면 안
    const place = (x, y) => { const r = box.getBoundingClientRect(); [x, y] = clamp(x, y, r.width); Object.assign(box.style, { left: x + 'px', top: y + 'px', right: 'auto', bottom: 'auto' }); };
    const savePos = () => { if ( ! wide() || ! box.style.left ) return; const r = box.getBoundingClientRect(); localStorage.setItem(POS, JSON.stringify({ x: r.left, y: r.top, w: r.width, h: r.height })); };
    const restorePos = () => {
        if ( ! wide() ) return;
        let v = null; try { v = JSON.parse(localStorage.getItem(POS) || 'null'); } catch (e) {}
        if ( ! v ) return;
        box.style.width = Math.min(v.w, innerWidth - 8) + 'px'; box.style.height = Math.min(v.h, innerHeight - 8) + 'px';
        place(v.x, v.y);
    };
    const resetPos = () => { ['left', 'top', 'right', 'bottom', 'width', 'height'].forEach((p) => box.style[p] = ''); localStorage.removeItem(POS); };
    const dragOn = (el, onMove, onEnd, skip) => el.addEventListener('pointerdown', (e) => {
        if ( e.button !== 0 || ! wide() || (skip && skip(e)) ) return;
        const x0 = e.clientX, y0 = e.clientY; let moved = false;
        el.setPointerCapture(e.pointerId);
        const mv = (ev) => { const dx = ev.clientX - x0, dy = ev.clientY - y0; if ( ! moved && Math.hypot(dx, dy) < 4 ) return; if ( ! moved ) { moved = true; onMove.start(); } onMove(dx, dy); };
        const end = () => { el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', end); el.removeEventListener('pointercancel', end); onEnd(moved); };
        el.addEventListener('pointermove', mv); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
    });
    let base = null, pbase = null;
    const moveBox = (dx, dy) => place(base.x + dx, base.y + dy);
    moveBox.start = () => { const r = box.getBoundingClientRect(); base = { x: r.left, y: r.top }; box.classList.add('moving'); };
    dragOn($('.kbc-head'), moveBox, (moved) => { box.classList.remove('moving'); if ( moved ) savePos(); }, (e) => !! e.target.closest('button'));
    $('.kbc-head').addEventListener('dblclick', (e) => { if ( ! e.target.closest('button') ) resetPos(); });
    // 모서리를 끌기 시작하면 오른쪽 아래 기준을 왼쪽 위 기준으로 바꿔 둔다
    box.addEventListener('pointerdown', (e) => { const r = box.getBoundingClientRect(); if ( wide() && e.clientX > r.right - 20 && e.clientY > r.bottom - 20 && ! box.style.left ) place(r.left, r.top); });
    let rsT;
    const ro = new ResizeObserver(() => { if ( ! isOpen() ) return; clearTimeout(rsT); rsT = setTimeout(savePos, 300); });
    ro.observe(box); k.keep(() => ro.disconnect());
    k.on(window, 'resize', () => { if ( box.style.left && wide() ) { const r = box.getBoundingClientRect(); place(r.left, r.top); } });
    const movePill = (dx, dy) => Object.assign(pill.style, { left: Math.min(Math.max(pbase.x + dx, 4), innerWidth - pbase.w - 4) + 'px', top: Math.min(Math.max(pbase.y + dy, 4), innerHeight - pbase.h - 4) + 'px', right: 'auto', bottom: 'auto' });
    movePill.start = () => { const r = pill.getBoundingClientRect(); pbase = { x: r.left, y: r.top, w: r.width, h: r.height }; pill.classList.add('moving'); };
    dragOn(pill, movePill, (moved) => { pill.classList.remove('moving'); pillMoved = moved; if ( moved ) { const r = pill.getBoundingClientRect(); localStorage.setItem(PILL, JSON.stringify({ x: r.left, y: r.top })); } });
    pill.addEventListener('dblclick', () => { ['left', 'top', 'right', 'bottom'].forEach((p) => pill.style[p] = ''); localStorage.removeItem(PILL); });
    try { const v = JSON.parse(localStorage.getItem(PILL) || 'null'); if ( v && wide() ) Object.assign(pill.style, { left: Math.min(v.x, innerWidth - 120) + 'px', top: Math.min(v.y, innerHeight - 50) + 'px', right: 'auto', bottom: 'auto' }); } catch (e) {}

    // 좁은 화면에서 창(모달)이 뜨면 알약이 창의 단추를 덮는다 — 겹치는 단추 위로 비켜난다(--kbc-lift). 끌어 옮긴 알약은 그대로
    const MODALS = 'dialog[open], [role="dialog"], [aria-modal="true"], [class*="modal"]';
    const visible = (el) => { if ( ! el.getClientRects().length ) return false; const cs = getComputedStyle(el); return cs.visibility !== 'hidden' && +cs.opacity > 0; };
    const isModal = (m) => ! ours(m) && visible(m) && (m.tagName === 'DIALOG' || getComputedStyle(m).position === 'fixed');
    let dodgeT = 0, lifted = 0;
    const dodge = () => {
        dodgeT = 0;
        let lift = 0;
        if ( ! wide() && ! pill.hidden && ! pill.style.left ) {
            const r = pill.getBoundingClientRect();
            const b0 = { l: r.left - 6, r: r.right + 6, t: r.top + lifted, b: r.bottom + lifted };   // 안 비켰을 때의 자리
            const hits = [...document.querySelectorAll(MODALS)].filter(isModal)
                .flatMap((m) => [...m.querySelectorAll('button, a[href], [role="button"], input[type="submit"]')]).filter(visible).map((b) => b.getBoundingClientRect());
            for ( let n = 0; n < 12; n++ ) {
                const hit = hits.filter((h) => h.right > b0.l && h.left < b0.r && h.bottom > b0.t - lift - 6 && h.top < b0.b - lift + 6);
                if ( ! hit.length ) break;
                lift = Math.ceil(b0.b - Math.min(...hit.map((h) => h.top)) + 8);
                if ( lift > innerHeight / 2 ) { lift = 0; break; }
            }
        }
        if ( lift !== lifted ) { lifted = lift; pill.style.setProperty('--kbc-lift', lift + 'px'); }
    };
    const dodgeSoon = () => { if ( ! dodgeT ) dodgeT = requestAnimationFrame(dodge); };
    const mo = new MutationObserver(dodgeSoon);
    mo.observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'open', 'hidden', 'style'] });
    k.keep(() => mo.disconnect());
    k.on(window, 'resize', dodgeSoon); k.on(window, 'scroll', dodgeSoon, true);

    $('[data-kbc-max]').onclick = () => {
        const big = box.offsetWidth > Math.min(880, innerWidth * .6);
        if ( big ) box.style.width = box.style.height = '';
        else { box.style.width = 'min(900px,calc(100vw - 24px))'; box.style.height = 'min(88vh,900px)'; }
        if ( box.style.left ) { const r = box.getBoundingClientRect(); place(Math.min(r.left, innerWidth - r.width - 8), Math.min(r.top, innerHeight - r.height - 8)); }
        savePos();
    };
    box.querySelectorAll('.kbc-tabs button').forEach((b) => {
        b.setAttribute('aria-pressed', b.dataset.f === filt);
        b.onclick = () => { filt = b.dataset.f; sessionStorage.setItem('kbc-filter', filt); box.querySelectorAll('.kbc-tabs button').forEach((x) => x.setAttribute('aria-pressed', x === b)); lastKey = ''; draw(); };
    });
    box.querySelectorAll('.kbc-kind button').forEach((b) => b.onclick = () => {
        kind = b.dataset.k;
        box.querySelectorAll('.kbc-kind button').forEach((x) => x.setAttribute('aria-pressed', x === b));
        ta.placeholder = kind === '요청' ? '고칠 것 · 할 일을 적는다' : '궁금한 것을 묻는다 — 고치지 않고 답만';
        ta.focus();
    });
    ctxEl.querySelector('button').onclick = () => attach(null);
    logEl.addEventListener('toggle', (e) => { if ( e.target.classList?.contains('kbc-later') ) laterOpen = e.target.open; }, true);
    logEl.addEventListener('click', (e) => {
        const mk = e.target.closest('[data-mark]');
        if ( mk ) { mk.disabled = true; k.mark(mk.dataset.mark, mk.dataset.ask).then(() => { mk.disabled = false; }); return; }
        const c = e.target.closest('.kbc-card');
        if ( c ) k.emit('card', c.dataset.card);
        const x = e.target.closest('.kbc-cancel');
        if ( x ) send(`[취소 ${x.dataset.cancel}] 요청 취소 — 하던 작업을 멈추고, 이미 고친 게 있으면 되돌려 줘.`, { text: '', kind: '요청', ctx: x.dataset.card ? { id: x.dataset.card } : null });
        // 문의 번호 — 누르면 복사
        const b = e.target.closest('.kbc-id');
        if ( b ) copyText(b.dataset.copy).then((ok) => {
            const back = b.textContent; b.style.minWidth = b.offsetWidth + 'px'; b.classList.toggle('ok', ok); b.textContent = ok ? '복사됨' : '복사 못 함';
            setTimeout(() => { if ( b.isConnected ) { b.classList.remove('ok'); b.textContent = back; b.style.minWidth = ''; } }, 1200);
        });
    });

    // 카드 문맥 — 다음 말에 붙는다 {id, title, url, lines}
    const attach = (c) => {
        ctx = c && c.id ? c : null;
        ctxEl.classList.toggle('has', !! ctx);
        ctxEl.querySelector('span').textContent = ctx ? `📎 ${ctx.id === 'pick' ? '미리보기' : '카드 ' + ctx.id}${ctx.lines ? ` · 짚은 곳 ${ctx.lines.filter((l) => /^\s{2}\S/.test(l) && ! /^\s{5}/.test(l)).length}` : ''} · ${ctx.title || ''}` : '';
    };

    const draw = () => {
        let list = rows;
        if ( filt === 'open' ) {
            const ids = new Set(rows.filter((r) => r.who === 'me' && ! r.done).map((r) => r.key));
            list = rows.filter((r) => r.who === 'me' ? ids.has(r.key) : ids.has(r.askKey));
        } else if ( filt === 'page' ) {
            const ids = new Set(rows.filter((r) => r.who === 'me' && r.page === PAGE).map((r) => r.key));
            list = rows.filter((r) => r.who === 'me' ? ids.has(r.key) : (ids.has(r.askKey) || ! r.ask));
        }
        // Q/A · 마지막 확인 · 질문 단추 · 나중에 묶음 (1.0.6) — 막대 기록과 같은 판단(askInfo)
        const info = k.info || {}, of = (r) => info[r.who === 'me' ? r.key : r.askKey] || {};
        const laterOf = (r) => of(r).mark === '나중에';
        const key = filt + '|' + list.map((r) => r.k + (r.done ? 1 : 0)).join('|') + '|' + local.length + '|' + Math.floor(Date.now() / 60000)
            + '|' + Object.values(info).map((x) => (x.mark || '') + (x.seen || '') + (x.asking ? 1 : 0)).join(',');
        if ( key === lastKey ) return;
        lastKey = key;
        const stick = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 60;
        const lastMe = [...list].reverse().find((r) => r.who === 'me' && ! r.src && ! r.canceled && ! /^\[취소 /.test(r.text));   // 다른 수신기(src)의 문의 · 취소는 기다림 표시에서 뺀다
        const answered = lastMe && (lastMe.done || list.some((r) => r.who === 'ai' && r.askKey === lastMe.key && (r.kind === '완료' || r.kind === '안 함')));
        const heard = lastMe && list.some((r) => r.who === 'ai' && r.askKey === lastMe.key);
        const mins = lastMe ? (Date.now() - when(lastMe.at)) / 60000 : 0;
        const wait = lastMe && ! answered
            ? `<div class="kbc-wait${mins > 10 && ! heard ? ' slow' : ''}">${heard ? '세션이 작업 중' : mins > 10 ? '10분 넘게 답이 없다 — 세션이 다른 일 중일 수 있다' : '세션에 전달됨 · 답을 쓰는 중'}<i>.</i><i>.</i><i>.</i></div>` : '';
        const idb = (id, lead) => id ? `<button type="button" class="kbc-id" data-copy="${esc(id)}" title="문의 번호 ${esc(id)} — 누르면 복사" aria-label="문의 번호 ${esc(id)} 복사">${lead || ''}${esc(id)}</button>` : '';
        const cancel = (r) => r.who === 'me' && ! r.src && ! r.done && ! r.ended && ! r.canceled && ! SYS_RE.test(r.text) ? `<button type="button" class="kbc-cancel" data-cancel="${esc(r.id)}" data-card="${esc(r.card)}" title="이 요청을 취소한다">취소</button>` : '';
        const card = (r) => r.card ? `<button type="button" class="kbc-card" data-card="${esc(r.card)}" title="이 카드로 가기">${esc(r.card)}</button>` : '';
        const qa = (r) => r.who === 'me' ? (SYS_RE.test(r.text) ? '' : '<span class="kbc-qa" title="내 문의">Q</span>') : `<span class="kbc-qa" data-who="A" data-kind="${esc(r.kind || '')}" title="세션 답${r.kind ? ' · ' + esc(r.kind) : ''}">${qaGlyph('A', r.kind)}</span>`;
        const tail = (r) => { if ( r.who !== 'ai' || ! r.ask ) return ''; const x = of(r); if ( x.last?.id !== r.nid ) return '';
            if ( x.doing ) return `<span class="kbc-chk">${x.seen ? chkSpan(x.seen, x.tip) : `<span class="chk stale" title="${esc(x.tip)}">확인 기록 없음</span>`}</span>`;
            if ( ! r.src && (x.asking || x.mark === '나중에') ) return `<span class="qa-acts"><button type="button" data-mark="완료" data-ask="${esc(r.ask)}" title="질문이 풀렸다 — 이대로 닫는다">완료</button>${x.mark === '나중에' ? '' : `<button type="button" class="ghost" data-mark="나중에" data-ask="${esc(r.ask)}" title="나중에 한 번에 본다 — 아래 「나중에」 묶음으로">나중에</button>`}</span>`;
            return ''; };
        const rowH = (r) => `<div class="kbc-row ${r.who}${r.kind ? ' k-' + esc(r.kind) : ''}"><span class="kbc-t">${qa(r)}${r.src ? `<span class="kbc-src" title="${esc(r.src)} 에서 온 것 — 읽기만">${esc(r.src)}</span>` : ''}${r.who === 'me' && r.origin && ! isHere(r) ? `<span class="kbc-src is-other" data-src-tag title="${esc(srcTip(r))} — 이 화면이 아닌 곳의 문의">${esc(srcName(r))}</span>` : ''}${esc(String(r.at).slice(5, 16))}${r.who === 'me'
                ? ` · <span class="kbc-tag">${esc(r.label || '요청')}</span><span class="kbc-tag">${r.done || r.ended ? '처리함' : r.canceled ? '취소함' : r.heard ? '작업 중' : '받음'}</span>${idb(r.id)}${cancel(r)}`
                : (r.kind ? ` · <span class="kbc-k" data-kind="${esc(r.kind)}">${esc(r.kind)}</span>` : '') + idb(r.ask, '↩ ')}</span>${card(r)}${r.who === 'me' ? kqBox(esc(r.text), 'c|' + r.key, 4) : fmtText(r.text, { fold: 5 })}${tail(r)}</div>`;
        const later = list.filter(laterOf);
        logEl.innerHTML = (list.length
            ? list.filter((r) => ! laterOf(r)).map(rowH).join('')
              + (later.length ? `<details class="kbc-later"${laterOpen ? ' open' : ''}><summary>나중에 <b>${new Set(later.map((r) => r.who === 'me' ? r.key : r.askKey)).size}</b></summary>${later.map(rowH).join('')}</details>` : '')
            : '<div class="kbc-row sys">아직 주고받은 말이 없다. 아래에 적어 보내면 작업 세션이 받는다.</div>')
            + local.map((m) => `<div class="kbc-row sys err" role="alert">${esc(m)}</div>`).join('') + wait;
        if ( stick || ! isOpen() ) logEl.scrollTop = logEl.scrollHeight;
        const unread = rows.filter((r) => r.who === 'ai' && when(r.at) > seen).length;
        if ( isOpen() && ! document.hidden ) markSeen();
        else { each('.kbc-n', (n) => { n.textContent = unread; n.classList.toggle('has', unread > 0); }); k.bar?.root.querySelector('.bar')?.classList.toggle('chat-new', unread > 0); }
    };

    // 코어가 기록 · 세션의 말을 읽을 때마다 부른다
    const update = (ok, asks, notes) => {
        if ( ok !== up ) {
            up = ok;
            each('.kbc-dot', (x) => { x.classList.toggle('is-on', ok); x.classList.toggle('is-off', ! ok); });
            sub.textContent = ok ? `받는 중 · ${k.ask.replace(/^https?:\/\//, '')}` : '수신기 꺼짐 — 세션에 「콕바 켜줘」';
        }
        if ( ! ok ) return;
        const canceled = new Set(asks.map((a) => { const m = String(a.request || '').match(/^(?:\[카드 [^\]]+\]\s*)?\[취소 ([0-9a-f]+)\]/); return m ? qk(a.src, m[1]) : ''; }).filter(Boolean));
        const ended = new Set(notes.filter((n) => n.kind === '완료' || n.kind === '안 함').map((n) => qk(n.src, n.ask)));
        // 기록은 최신부터 온다 — 같은 분에 보낸 것도 보낸 순서로 서게 뒤집어 놓고 시간으로 정렬한다
        rows = [
            ...asks.slice().reverse().map((a) => {
                let text = String(a.request || '').trim(), card = '';
                const m = text.match(CARD_RE); if ( m ) { card = m[1]; text = text.slice(m[0].length); }
                let page = ''; try { page = new URL(a.url || '').pathname; } catch (e) {}
                return { k: 'a' + (a.src || '') + a.id, id: a.id, who: 'me', src: a.src || '', at: a.at || '', text: text || '(짚은 곳만 보냄)', done: !! a.done, label: a.kind || '', card, page, url: a.url || '', origin: originOf(a), source: a.source || '', from: a.from || '', from_label: a.from_label || '',
                         key: qk(a.src, a.id), heard: notes.some((n) => qk(n.src, n.ask) === qk(a.src, a.id)), canceled: canceled.has(qk(a.src, a.id)), ended: ended.has(qk(a.src, a.id)) };
            }),
            ...notes.map((n) => ({ k: 'n' + (n.src || '') + n.id, nid: n.id, who: 'ai', src: n.src || '', at: n.ts || '', text: String(n.text || ''), kind: n.kind, ask: n.ask || '', askKey: n.ask ? qk(n.src, n.ask) : '', card: n.card || '' })),
        ].sort((x, y) => when(x.at) - when(y.at));
        draw();
        k.emit('rows', rows);
    };

    // ── 그림 붙이기 — ⌘V · 끌어놓기. 누르면 뺀다. 칸에서 직접 보낼 때만 딸려 간다
    // 임시 저장 (1.0.9) — 쓰는 말은 바로 이 브라우저에, 붙인 그림은 수신기 drafts/ 에. 새로고침하면 되살린다
    const saveText = () => k.draft.text('chat', ta.value, '');
    ta.addEventListener('input', saveText);
    const drawPics = (save = true) => { if ( save ) k.draft.images('chat', pics); picsEl.hidden = pics.length === 0; picsEl.innerHTML = pics.map((src, i) => `<button type="button" data-pic="${i}" title="눌러서 빼기" aria-label="그림 ${i + 1} 빼기"><img src="${src}" alt=""></button>`).join(''); };
    picsEl.onclick = (e) => { const b = e.target.closest('[data-pic]'); if ( b ) { pics.splice(+b.dataset.pic, 1); drawPics(); } };
    const addPics = async (files) => { for ( const f of [...(files || [])].filter((x) => /^image\//.test(x.type)) ) { const s = await toJpeg(f); if ( s ) pics.push(s); } drawPics(); };
    box.addEventListener('paste', (e) => { const fs = pastedImages(e); if ( fs.length ) { e.preventDefault(); addPics(fs); } });
    box.addEventListener('dragover', (e) => { if ( hasFiles(e) ) e.preventDefault(); });
    box.addEventListener('drop', (e) => { if ( e.dataTransfer?.files?.length ) { e.preventDefault(); addPics(e.dataTransfer.files); } });

    // 보내기 — opt.text 가 있으면 바깥(API)에서 보낸 것: 칸의 글 · 그림은 건드리지 않는다
    // 1.0.41 r2 (codex 4) — 막대 보내기와 같은 규칙(rules-send.md): 접수 번호(cid)를 글 · 그림과 묶어 기억하고,
    //   수신기가 답한 오류(http)는 원인만 · 닿았는지 모름(unknown)이면 복사 · 비우기 없이 기억했다가 연결이 되살아나면 같은 cid 로 확인. 안 닿음이 확실할 때(net)만 복사
    let pend = null;
    const sentOk = (o, confirm, res) => {
        if ( pend && pend.cid === o.cid ) pend = null;
        // 확인 뒤에는 글 + 사진 지문이 그대로일 때만 비운다(r3 — 바꾼 사진은 남기고, 다음 보내기는 새 cid)
        if ( o.field && (! confirm || (ta.value === o.sentVal && k.picsKey(pics) === o.sentPics)) ) { ta.value = ''; pics = []; drawPics(false); k.draft.clear('chat'); }
        if ( confirm ) local.push('확인했습니다 — ' + (res?.dup ? '수신기가 이미 받은 것' : '수신기가 받았습니다'));
        attach(null); if ( ! confirm ) local = []; lastKey = '';
        k.afterSend();
        if ( confirm ) draw();
        return true;
    };
    const confirmChat = async () => {
        const o = pend;
        if ( ! o || o.trying || sending ) return;
        o.trying = true;
        try { sentOk(o, true, await k.post(o.body, true)); }
        catch (e) { if ( e?.kind === 'http' ) { pend = null; local.push(k.sendWhy(e, o.field)); lastKey = ''; draw(); } }   // 모름이면 그대로 — 다음에 되살아날 때 · 다시 누를 때
        finally { o.trying = false; }
    };
    k.listen('link', (ok) => { if ( ok && pend ) setTimeout(confirmChat, 0); });
    const send = async (text, opt) => {
        opt = opt || {};
        text = String(text ?? ta.value).trim();
        const c = opt.ctx !== undefined ? opt.ctx : ctx;
        const imgs = opt.images || (opt.text === undefined ? pics.slice() : []);
        if ( ! text && imgs.length ) text = '(그림만 보냄)';
        if ( ! text || sending ) return false;   // 보내는 중 Enter 연타 — 한 번만
        sending = true; sendB.disabled = true;
        const kd = opt.kind || kind, body = k.compose(text, kd, c), field = opt.text === undefined;
        // 같은 글 · 같은 그림이면 같은 접수 번호 — 「모름」 뒤 다시 보내도 수신기가 한 건으로
        const cid = field ? (k.draft.cid('chat', text, true, imgs) || k.cid()) : (pend && ! pend.field && pend.basis === text + '\u0001' + k.picsKey(imgs) ? pend.cid : k.cid());
        const o = { cid, field, sentVal: ta.value, sentPics: k.picsKey(pics), basis: text + '\u0001' + k.picsKey(imgs),
            body: { text: body, url: hrefMask(location.href), images: imgs, kind: kd, draft: field ? 'chat' : '', cid } };
        try {
            return sentOk(o, false, await k.post(o.body));
        } catch (e) {
            if ( e?.kind === 'http' ) { local.push(k.sendWhy(e, field)); lastKey = ''; draw(); return false; }
            if ( e?.kind === 'unknown' ) {
                pend = o;
                local.push(k.sendWhy(e, field));
                lastKey = ''; draw();
                if ( k.linked ) setTimeout(confirmChat, 5000);   // 연결은 살아 있고 확인만 막혔으면 5초 뒤 한 번
                return false;
            }
            if ( pend && pend.cid === cid ) { local.push('앞서 보낸 것이 저장됐는지 아직 모릅니다 — 수신기가 다시 붙으면 같은 접수 번호로 확인합니다 · 글은 칸에 그대로'); lastKey = ''; draw(); return false; }
            // 수신기가 없으면 복사로 대신한다 — 적은 글은 지우지 않는다
            const copied = await copyText(body);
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
    k.on(window, 'keydown', (e) => { if ( (e.ctrlKey || e.metaKey) && e.key === '`' ) { e.preventDefault(); toggle(! isOpen()); } });
    if ( sessionStorage.getItem('kbc-open') ) toggle(true);
    draw();
    k.draft.load('chat').then((d) => {
        if ( ! ta.value && d.text ) ta.value = d.text;
        if ( ! pics.length && d.images.length ) { pics = d.images; drawPics(false); }
    });

    const setDraft = (text) => { ta.value = String(text ?? ''); ta.dispatchEvent(new Event('input', { bubbles: true })); };
    const focus = () => { if ( ! isOpen() ) toggle(true); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); };
    return {
        update, send, attach, setDraft, focus,
        redraw: () => { lastKey = ''; draw(); },
        open: (c) => { if ( c ) attach(c); toggle(true); },
        get isOpen() { return isOpen(); },
        paste: (files) => addPics(files),   // 페이지 어디서든 붙여넣기 · 끌어놓기로 온 그림
        close: () => toggle(false),
        rows: () => rows.slice(),
        get ctx() { return ctx; },
        get linked() { return up; },
        get draft() { return ta.value; },
        destroy: () => { pill.remove(); box.remove(); },
    };
}
