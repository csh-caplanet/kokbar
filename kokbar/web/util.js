/* ── 작은 도구 — 막대 · 채팅이 같이 쓴다 ── */
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// 자르기는 코드 포인트로 (1.0.43 r48 F213) — .slice 가 이모지(서로게이트 쌍)를 반으로 잘라 Python 수신기가 asks.md 를 못 썼다
const cpCut = (t, n) => {
    t = String(t ?? '');
    if ( t.length <= n ) return t;
    let i = 0;
    for ( let c = 0; c < n && i < t.length; c++ ) { const x = t.charCodeAt(i); i += x >= 0xd800 && x < 0xdc00 && i + 1 < t.length && (t.charCodeAt(i + 1) & 0xfc00) === 0xdc00 ? 2 : 1; }
    return t.slice(0, i);
};
const short = (t, n) => { t = String(t ?? '').replace(/\s+/g, ' ').trim(); const c = cpCut(t, n); return c.length < t.length ? c + '…' : t; };
// 주소 가림 (1.0.43 r48 F212 · review2 S1 · S2) — 문의 「주소:」 줄 · 기록 url · ASK 줄 · 핀 같은 페이지 판정.
//   쿼리 이름을 %xx 풀고 소문자로 바꾼 「이름 전체」 가 HREF_SECRET 에 있을 때만 값을 *** (keyword · product_code · hotel_id · code 같은 일반 쿼리는 그대로 —
//   전에는 이름에 key · code · auth 가 들어가기만 해도 가려 다른 검색 · 상품이 같은 페이지가 됐다). 해시는 「a=b&c=d」 꼴 · 해시 라우트의 「?」 뒤만 같은 규칙.
//   경로 · ?ask= 는 그대로 — 세션이 그 주소를 다시 열어야 한다. 표는 r48/impl/r2.md 「S1 · S2 비밀 이름」
const HREF_SECRET = new Set(['token', 'access_token', 'refresh_token', 'id_token', 'auth_token', 'csrf_token', 'xsrf_token', 'password', 'passwd', 'pwd', 'pw', 'pass', 'secret', 'client_secret',
    'api_key', 'apikey', 'key', 'auth', 'authorization', 'sig', 'signature', 'session', 'sessionid', 'session_id', 'sid', 'jwt', 'otp', 'email', 'phone', 'tel']);   // mobile 은 뺀다 — ?mobile=0 · 1 화면 옵션 (r48 review3)
const hrefName = (k) => { let x = k.replace(/\+/g, ' '); try { x = decodeURIComponent(x); } catch (e) { x = x.replace(/(?:%[0-9A-Fa-f]{2})+/g, (m) => actPctRun(m)); } return x.trim().toLowerCase(); };
const hrefQuery = (q) => q.split('&').map((seg) => { const i = seg.indexOf('='); return i > 0 && HREF_SECRET.has(hrefName(seg.slice(0, i))) ? seg.slice(0, i) + '=***' : seg; }).join('&');
const hrefMask = (h) => {
    h = String(h ?? '');
    const hi = h.indexOf('#');
    let main = hi < 0 ? h : h.slice(0, hi), hash = hi < 0 ? null : h.slice(hi + 1);
    const qi = main.indexOf('?');
    if ( qi >= 0 ) main = main.slice(0, qi + 1) + hrefQuery(main.slice(qi + 1));
    if ( hash !== null ) {
        const hq = hash.indexOf('?');
        if ( hq >= 0 ) hash = hash.slice(0, hq + 1) + hrefQuery(hash.slice(hq + 1));
        else if ( /^[^/=&]+=[^&]*(?:&[^=&]*=[^&]*)*$/.test(hash) ) hash = hrefQuery(hash);
    }
    return main + (hash === null ? '' : '#' + hash);
};
// 같은 페이지 열쇠 (화면 표시 핀, 1.0.34 · 1.0.39 · r48 S1) — 경로 + 쿼리(차례 무관, ?ask= 빼고, 비밀 값만 가림) + 해시. 다른 일반 쿼리 · 해시는 다른 페이지
const pageKey = (href, base) => {
    let u; try { u = new URL(hrefMask(href), base); } catch (e) { return ''; }
    u.searchParams.delete('ask');
    const q = new URLSearchParams([...u.searchParams].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)).toString();   // 다시 인코딩 — ?a=1%26b%3D2 와 ?a=1&b=2 가 갈린다 (codex 1.0.34)
    const route = u.hash.length > 1 ? u.hash : '';   // 해시도 화면이다 (1.0.39)
    return u.origin + u.pathname + (q ? '?' + q : '') + route;
};
const when = (t) => Date.parse(String(t || '').replace(' ', 'T')) || 0;
const shown = (el) => !! el && el.getClientRects().length > 0;
const pinNo = (i) => '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳'[i] ?? `(${i + 1})`;
// 문의 · 답을 묶는 열쇠 — --also 로 섞인 다른 수신기(src)의 같은 id 와 헷갈리지 않게 (출처, id) 로 묶는다
const qk = (src, id) => (src || '') + '\u0000' + (id || '');
const ours = (el) => !! el?.closest?.('[data-kokbar]');
// 가림 (1.0.47, React Grab data-react-grab-ignore 벤치마크) — 앱 쪽 요소에 data-kokbar-ignore 가 있으면 그 요소와 그 아래는 짚을 수 없고(강조 · 핀 · 영역 · 여러 곳),
//   다른 곳을 짚어 문의에 담는 글(구역 · 칸 · 표 머리 · 글자 · 영역 안 글 · 선택한 글자 · 열린 창 · 최근 동작 라벨)에서도 「(가림)」 으로 바뀐다. 값이 뭐든(빈 값 · "false" 도) 속성이 있으면 가림
const IGN = '[data-kokbar-ignore]', MASKED = '(가림)';
const ign = (n) => { const el = n && n.nodeType === 3 ? n.parentElement : n; return !! el?.closest?.(IGN); };
// 요소의 글(textContent) — 요소 자신이 가림 안이면 통째로 「(가림)」, 안에 낀 가림 조각은 그 자리만 「(가림)」
const textSafe = (el) => {
    if ( ! el ) return '';
    if ( ign(el) ) return MASKED;
    if ( ! el.querySelector?.(IGN) ) return el.textContent ?? '';
    const c = el.cloneNode(true);
    c.querySelectorAll(IGN).forEach((x) => x.replaceWith(MASKED));
    return c.textContent ?? '';
};
// 출처 (1.0.12) — 문의가 온 화면. 수신기가 origin(호스트:포트, 이어 묻기는 처음 문의의 것) · source(이름표) 를 준다.
// 옛 수신기면 주소(url)의 호스트:포트로 본다. 같은 포트면 같은 화면으로 친다(localhost · 127.0.0.1 · 사내망 주소가 섞여도)
const portOf = (h) => (String(h || '').match(/:(\d{1,5})$/) || [])[1] || '';
const hostOf = (u) => (String(u || '').match(/^[a-z][a-z0-9+.-]*:\/\/([^/?#\s]+)/i) || [])[1]?.toLowerCase() || '';
const originOf = (it) => String(it?.origin || hostOf(it?.url) || '');
const srcKey = (o) => portOf(o) || String(o || '');
const hereKey = () => location.port || location.hostname;
// 메뉴 (1.0.24) — 주소 경로에서 쿼리 · # · 상세 칸(숫자 · 긴 16진 · uuid)을 뺀 것. 수신기 records.menu_key 와 같은 규칙
const DETAIL_RE = /^(\d+|[0-9a-f]{12,}|[0-9a-f-]{32,36})$/i;
const foldPath = (p) => '/' + String(p || '').split(/[?#]/)[0].split('/').filter((x) => x && ! DETAIL_RE.test(x)).join('/');
const menuOfUrl = (u) => { if ( ! u ) return ''; try { return foldPath(new URL(u, location.href).pathname); } catch (e) { return ''; } };
const menuNow = () => foldPath(location.pathname);
const menuOf = (it) => it?.menu ?? menuOfUrl(it?.url);
const isHere = (it) => !! originOf(it) && srcKey(originOf(it)) === hereKey();
// 어느 페이지 — 주소의 경로만 (쿼리 · 해시 뺌). 기록 줄의 제목 아랫줄에 화면 이름과 같이 보인다
const pagePath = (it) => (String(it?.url || '').match(/^[a-z][a-z0-9+.-]*:\/\/[^/?#\s]+(\/[^?#\s]*)?/i) || [])[1] || '';
const srcName = (it) => it?.source || originOf(it) || '출처 모름';
const srcTip = (it) => {
    const o = originOf(it), f = it?.from && it.from !== o ? it.from : '';
    return `출처 ${o || '모름'}${it?.source && it.source !== o ? ' · ' + it.source : ''}${f ? ` — 이어 묻기는 ${f}${it.from_label ? ' · ' + it.from_label : ''} 에서 쳤다(처음 문의의 세션이 받는다)` : ''}`;
};

// navigator.clipboard 는 https · localhost 에서만 산다 — 안 되면 숨긴 칸을 골라 복사한다
const copyText = async (s) => {
    try { if ( navigator.clipboard?.writeText && globalThis.isSecureContext ) { await navigator.clipboard.writeText(s); return true; } } catch (e) {}
    const x = document.createElement('textarea');
    x.value = s; x.readOnly = true; x.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
    document.body.append(x); x.select();
    let ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
    x.remove();
    return ok;
};

const getJSON = async (url, ms) => {
    const r = await fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(ms || 5000) });
    if ( ! r.ok ) throw new Error('HTTP ' + r.status);
    return r.json();
};

// 그림 → 긴 변 2400px 이하 JPEG data URL. 한 장이 3MB 를 넘으면 질을 낮춰 다시(수신기 한도 20MB 에 여러 장이 들어가게).
// 붙여넣기 · 끌어놓기(toJpeg)와 화면 담기(getDisplayMedia)가 같이 쓴다 (1.0.18 — 화면 담기는 원본 크기로 갔다)
const SHOT_MAX = 2400, SHOT_BYTES = 3 * 1024 * 1024;
const shrink = (src, w, h) => {
    const s = Math.min(1, SHOT_MAX / Math.max(w, h));
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(w * s)); c.height = Math.max(1, Math.round(h * s));
    c.getContext('2d').drawImage(src, 0, 0, c.width, c.height);
    let q = 0.85, out = c.toDataURL('image/jpeg', q);
    while ( out.length * 0.75 > SHOT_BYTES && q > 0.45 ) { q -= 0.15; out = c.toDataURL('image/jpeg', q); }
    return out;
};
// 그림 파일 → shrink. 못 읽으면 null
const toJpeg = async (file) => {
    const url = URL.createObjectURL(file);
    try {
        const im = new Image(); im.src = url; await im.decode();
        return shrink(im, im.naturalWidth, im.naturalHeight);
    } catch (e) { return null; } finally { URL.revokeObjectURL(url); }
};
const pastedImages = (e) => [...(e.clipboardData?.items || [])].filter((it) => it.kind === 'file' && /^image\//.test(it.type)).map((it) => it.getAsFile()).filter(Boolean);
const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes('Files');

// 문의 종류 — 수신기 serve_ask.py guess_kind 와 같은 규칙이다(한쪽을 고치면 다른 쪽도).
// 답해 달라는 말 · 물음으로 끝남 = 질문 > 해 달라는 말 = 요청 > 요청.
// 「답변」 은 뜻이 애매해 고르는 칸에서 뺐다 (2026-10-28) — 옛 기록의 「종류: 답변」 은 그대로 보인다
// 1.0.33 (csh 2026-11-24) — 문의 칸에서 「기타」 를 뺐다. 수신기는 옛 기록 · 다른 판의 「기타」 를 그대로 받는다
const KINDS = ['요청', '질문', '업무'];
const KIND_TIP = { 요청: '고쳐 달라 · 해 달라', 질문: '답만 듣는다', 업무: '화면에 안 묶인 일(백엔드 · 배치 · 연동) — 짚은 곳 없이 보내고, 기록 「업무」 탭에서 어느 화면에서든 진행을 본다' };
// 업무 (1.0.38, csh 2026-11-25 「인스타로 들어와 추적되게(백엔드에서 돎) 같은 건 어디 짚기도 애매하다」) — 화면에 안 묶인 문의.
//   글로 추정하지 않는다(고를 때만). 옛 수신기(1.0.37 까지)는 모르는 종류를 글로 추정해 「종류:」 줄을 바꾸므로, 글 머리의 「업무:」 줄(raw 에 그대로 남는다)로도 가른다
const WORK_LINE = '업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다';
const WORK_TPL = '무엇: \n다 됐다는 기준: \n확인할 곳: ';
// 머리 줄은 정해진 자리(맨 앞 [..] 줄 바로 다음) · 정해진 글(WORK_LINE) 그대로일 때만 — 「업무: 영업」 같은 보통 줄은 업무가 아니다 (claude 1.0.38 1차 P2, 수신기 records.work_head 와 같다)
//   공백은 수신기(Python str.strip)와 같은 집합 — JS trim 과 달리 \x1c-\x1f · \x85 를 넣고 BOM(\ufeff)은 뺀다 (퍼징 1.0.38 P3)
const PY_WS = '\\t\\n\\x0b\\x0c\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
const PY_STRIP = new RegExp(`^[${PY_WS}]+|[${PY_WS}]+$`, 'gu');
const pyStrip = (t) => String(t).replace(PY_STRIP, '');
const isWorkHead = (raw) => { let r = String(raw || '').split('\n').map(pyStrip).filter(Boolean).slice(0, 2); if ( r.length && r[0].startsWith('[') && r[0].endsWith(']') ) r = r.slice(1); return r[0] === WORK_LINE; };
// 업무 틀을 안 고친 글 — 「무엇:」 · 「다 됐다는 기준:」 · 「확인할 곳:」 머리만 있고 글이 없다. 폭 없는 공백 · 방향 표시는 글로 치지 않는다 (사내 LLM · 퍼징 1.0.38)
const tplOnly = (v) => ! String(v || '').replace(/[\u200b-\u200f\u2060\ufeff]/g, '').split('\n').map((l) => l.replace(/^\s*(무엇|다 됐다는 기준|확인할 곳)\s*[:：]/, '').trim()).join('');
const isWork = (it) => !! it && (it.kind === '업무' || isWorkHead(it.raw));
// 단계 — 세션 답 첫머리 「1/3」 꼴(20단계까지). 없으면 null
const stepOf = (t) => { const m = String(t || '').match(/^\s*(\d{1,2})\s*\/\s*(\d{1,2})(?!\d)/); if ( ! m ) return null; const n = +m[1], of = +m[2]; return of > 0 && of <= 20 && n >= 1 && n <= of ? { n, of } : null; };   // 0/m · n>m 은 단계가 아니다 (사내 LLM 1.0.38)
// 확인할 곳 — 「확인할 곳: <경로>」 줄의 값(빈 줄은 없음). 단추는 같은 출처 경로(/ 로 시작, // · /\ 아님)일 때만 — 그 밖(다른 출처 · javascript: 등)은 글자로만
const placeOf = (t) => (String(t || '').match(/^[^\S\n]*확인할 곳[^\S\n]*[:：][^\S\n]*(\S[^\n]*?)[^\S\n]*$/m) || [])[1] || '';   // 공백은 \s(전각 · em space 도, 퍼징 1.0.38)
const placeHref = (v) => {
    const p = String(v || '').split(/\s+/)[0];
    if ( ! /^\/(?![\/\\])/.test(p) ) return '';
    // 경로만 돌려주면 /a/..//evil 이 //evil(바깥)로 열린다 — 확인한 URL 의 절대 주소를 쓰고, 그 주소를 다시 읽어 출처를 한 번 더 본다 (codex · claude 1.0.38 1차 P1)
    try {
        const u = new URL(p, location.origin);
        if ( u.origin !== location.origin || ! /^https?:$/.test(u.protocol) ) return '';
        const w = new URL(u.href);
        return w.origin === location.origin && w.href.startsWith(location.origin + '/') ? w.href : '';
    } catch (e) { return ''; }
};
// 업무가 열렸나 — 진행 정보(askInfo 의 state)가 있으면 그것, 없으면 그 문의의 done · 취소. 업무 탭 정렬 · 「열림 n」 이 같이 쓴다 (claude 1.0.38 6차)
const wkIsOpen = (a, x) => ! ['done', 'cancel'].includes(x?.state || (a?.canceled ? 'cancel' : a?.done ? 'done' : 'sent'));
// 업무 완료 알림 판정 (1.0.38) — 순수 함수. s = 이 브라우저에 남긴 기억 { since, ids, open, seen, known, _seen }(없으면 처음). 돌려주는 s 를 write 가 참일 때 저장한다
//   o = { wk, info, openIds(수신기 열린 id 집합 | null), gone, byId, notesOk, nAt(notes 받기 시작 시각), now, stamp(nowStr), humanBy }
//   규칙 한 길 (codex · claude 1.0.38 7차): 처음 본 업무는 열렸든 끝났든 open(판정 대기)에 넣는다 — known 은 「open 에 넣었다」 표시일 뿐.
//   open 에서 빼는 것은 ① 끝난 것으로 처음 본 뒤(seen) 받기 시작한 notes(nAt > seen)로 판정했을 때(사람이 닫음 → 조용히, 그 밖 → 알림 한 번) ② 받았는데 없음 ③ 취소.
//   처음 켠 때(기억 없음) 이미 끝나 있던 업무 · 켠 시각(since) 전에 끝난 업무는 알리지 않는다
const workNotice = (s0, o) => {
    const first = ! s0, s = s0 || { since: o.stamp, ids: [] };
    if ( ! s.seen || typeof s.seen !== 'object' ) s.seen = {};
    if ( ! s.late || typeof s.late !== 'object' ) s.late = {};   // 처음 본 때 이미 끝나 있던 것 — 최신 notes 의 마지막 시각이 켠 시각 뒤일 때만 알린다 (codex 1.0.38 8차)
    const { wk, info, openIds, gone, byId, notesOk, nAt, now, humanBy } = o;
    if ( ! Array.isArray(s.known) ) s.known = first ? [] : [...new Set([...(s.ids || []), ...(s.open || [])])];
    const known = new Set(s.known), told = new Set(s.ids), pend = [...(s.open || [])], inPend = new Set(pend), add = [];
    for ( const it of wk ) {
        if ( known.has(it.id) || inPend.has(it.id) ) continue;
        add.push(it.id);
        const x = info[qk('', it.id)], ended = ! wkIsOpen(it, x);
        if ( ended && (first || told.has(it.id)) ) continue;   // 처음 켠 때 끝나 있던 것 · 이미 알린 것 — 기억만
        if ( ended ) s.late[it.id] = 1;   // 켜기 전에 끝났는지는 최신 notes 로 정한다 — 지금 notes 는 옛것일 수 있다
        pend.push(it.id); inPend.add(it.id);
    }
    const tell = [], old = [], drop = new Set();
    let nudge = false;
    if ( openIds ) for ( const id of pend ) {
        if ( openIds.has(id) ) { delete s.seen[id]; continue; }
        const it = byId.get(id) || wk.find((a) => a.id === id), x = info[qk('', id)];
        if ( gone.has(id) || it?.canceled || x?.state === 'cancel' ) { drop.add(id); continue; }
        if ( ! it || ! (x || s.late[id]) || ! (x?.state === 'done' || it.done) ) continue;   // 늦게 본 끝난 것은 진행 정보가 없어도(note 없음) 판정한다
        const seen = s.seen[id] || (s.seen[id] = now);
        if ( ! notesOk || nAt <= seen ) { nudge = true; continue; }
        drop.add(id);
        if ( told.has(id) || (x?.last && humanBy.has(x.last.by)) ) continue;
        if ( s.late[id] && ! (x?.last && String(x.last.ts) >= s.since) ) continue;   // 열린 채 본 적 없고 켜기 전에 끝났거나(note 없음 포함) — 조용히. 시각은 초 단위라 켠 초와 같으면 알린다(놓치기보다 한 번 더 알리는 쪽, codex 1.0.38 9차)
        (x?.last ? tell : old).push(it);
    }
    const all = tell;
    // 이미 알린 업무는 열린 기억에 다시 넣지 않는다 — 수신기는 끝난 업무를 다시 열지 않으니, 옛 탭 · 옛 응답의 열린 목록에 있어도 끝난 것 (codex 1.0.38 11차)
    const keep = (id) => ! drop.has(id) && ! told.has(id);
    const open = openIds ? [...new Set([...openIds, ...pend].filter(keep))] : pend.filter(keep);
    drop.forEach((id) => { delete s.seen[id]; delete s.late[id]; });
    const seenNow = JSON.stringify([s.seen, s.late]);
    const write = !! (all.length || old.length || first || add.length || JSON.stringify(open) !== JSON.stringify(s.open || []) || seenNow !== s._seen);
    if ( write ) {
        // 처음 본 기억 · 알린 기억은 크게(50000) — 넘치면 지금 받은 업무(wk)에 없는 오래된 것부터 뺀다(다시 받아 올 일이 없는 것). 밀린 것이 다시 후보가 되어 또 알리지 않게 (codex 1.0.38 10 · 11차)
        const cap = (a) => {
            if ( a.length <= 50000 ) return a;
            const live = new Set(wk.map((it) => it.id)), over = a.length - 50000;
            let cut = 0;
            a = a.filter((id) => cut >= over || live.has(id) || ! ++cut);
            return a.length > 50000 ? a.slice(-50000) : a;
        };
        if ( add.length ) s.known = cap([...s.known, ...add]);
        s.ids = cap([...s.ids, ...all.map((it) => it.id), ...old.map((it) => it.id)]);
        s.open = open;
        s._seen = seenNow;
    }
    return { s, all, old, write, nudge };
};
// 업무 사건 피드 판정 (1.0.39) — 순수 함수. 규칙표 docs/work-notify.md 2절. 수신기 GET /events 가 끝난 업무를 정하고 막대는 seq 하나만 기억한다
//   s0 = 이 브라우저 기억 {epoch, seq} | null, j = 피드 응답 {epoch, last, events, more}
//   돌려줌 { s(새 기억), write, tell(알릴 사건 — 사람이 닫음 · 취소는 뺌), again(more — 바로 한 번 더) }
const feedNotice = (s0, j) => {
    const ok = s0 && typeof s0.epoch === 'string' && Number.isInteger(s0.seq) && s0.epoch === j.epoch && j.last >= s0.seq;
    if ( ! ok ) return { s: { epoch: j.epoch, seq: j.last }, write: true, tell: [], again: false };   // 처음 · 피드를 새로 만듦 · 파일이 줄었다 — 조용히 지금 끝으로
    let seq = s0.seq;
    const tell = [];
    for ( const e of (j.events || []).slice().sort((a, b) => a.seq - b.seq) ) {
        if ( ! Number.isInteger(e?.seq) || e.seq <= seq ) continue;   // 이미 본 것
        seq = e.seq;
        if ( e.who !== 'human' && e.end !== '취소' ) tell.push(e);
    }
    return { s: { epoch: s0.epoch, seq }, write: seq !== s0.seq, tell, again: !! j.more && seq !== s0.seq };
};
const guessKind = (t) => {
    t = String(t ?? '').trim();
    if ( ! t ) return '요청';
    if ( /대답|답변\s?(해|좀|을|달)|답\s?해\s?(줘|주)|알려\s?(줘|주)|설명\s?해\s?(줘|주)/.test(t) ) return '질문';
    if ( /(줘|주세요|주라)|해야\s?(돼|되|해|지)|하자|바꿔|맞춰|고쳐|넣어|없애|지워|만들어|추가해|진행해|처리해/.test(t) ) return '요청';
    const last = t.split('\n').filter((l) => l.trim()).pop();
    return /[?？]\s*$|(야|나|까|니|냐|지|나요|까요|어요|죠)\s*[.。]?\s*$/.test(last.trim()) ? '질문' : '요청';
};

// ── 마지막 확인 · Q/A · 질문 처리 (1.0.6, 2026-10-08) — 막대 · 채팅이 같이 쓴다
// 진행 중(마지막 답이 「진행」 이고 안 닫힘)인 문의에 「마지막 확인 HH:MM (N분 전)」. 값 = 마지막 답 · 감독의 10분 확인(checked) 중 늦은 것.
// 확인 기록은 맡은 일꾼이 살아 있을 때만 오르므로, 감독이 꺼지면 10분 뒤 흐린 경고 「N분째 소식 없음」 이 된다
const STALE = 10 * 60000;
const hhmm = (t) => { const d = new Date(t); return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); };
const chkText = (t) => { const m = Math.max(0, Math.floor((Date.now() - t) / 60000)); return Date.now() - t > STALE ? `${m}분째 소식 없음 · ${hhmm(t)}` : `마지막 확인 ${hhmm(t)} (${m ? m + '분 전' : '방금'})`; };
const chkSpan = (t, tip) => t ? `<span class="chk${Date.now() - t > STALE ? ' stale' : ''}" data-t="${t}" title="${esc(tip || '')}">${chkText(t)}</span>` : '';
const tickChk = (root) => root?.querySelectorAll('.chk[data-t]').forEach((x) => { const t = +x.dataset.t; x.textContent = chkText(t); x.classList.toggle('stale', Date.now() - t > STALE); });
const CHK_TIP = '마지막 확인 — 세션의 마지막 답 · 감독의 10분 확인(맡은 일꾼이 살아 있을 때만) 중 가장 늦은 것';
// 사용자가 질문 답에 누르는 「완료」 · 「나중에」 — 수신기에 [완료 id] · [나중에 id] 한 줄로 간다(감독이 받는다). 대화 줄로는 세지 않는다
const MARK_RE = /^(?:\[카드 [^\]]+\]\s*)?\[(완료|나중에) ([0-9a-f]+)\]/;
const CTRL_RE = /^(?:\[카드 [^\]]+\]\s*)?\[(완료|나중에|취소) [0-9a-f]+\]/;
const MARK_TEXT = { 완료: '질문 답 확인 — 이대로 닫는다', 나중에: '질문은 나중에 한 번에 본다 — 나중에 묶음으로' };
// 문의마다 상태 하나 — asks(수신기 기록) · notes(세션의 말) · checked 로. 열쇠는 qk(src, id)
// 기록 · 채팅의 동그라미 글자 — 마지막 말이 세션의 「완료」 면 A 대신 ✓
const qaGlyph = (who, kind) => who === 'A' && kind === '완료' ? '✓' : who === 'A' && kind === '안 함' ? '–' : who || 'Q';   // 안 함 (1.0.39) — 세션이 하지 않기로 닫음
// 판 비교 '1.0.5' < '1.0.6' → 음수
const vcmp = (a, b) => { const x = String(a).split('.').map(Number), y = String(b).split('.').map(Number); for ( let i = 0; i < 3; i++ ) if ( (x[i] || 0) !== (y[i] || 0) ) return (x[i] || 0) - (y[i] || 0); return 0; };
// 처리하는 쪽(세션 · 사람)이 내 결정을 묻는 말 — 「질문」 으로 보냈거나, 「진행」 이라도 마지막 줄이 되묻는 말로 끝나면 (2026-10-28)
const ASKING_RE = /([?？]|까요|할까|될까|을까|ㄹ까|어떨까|괜찮을까|좋을까|정해\s?주세요|골라\s?주세요|알려\s?주세요|확인해\s?주세요)\s*[.。!]?\s*$/;
const asksBack = (n) => !! n && (n.need === true || n.kind === '질문' || (n.kind === '진행' && ASKING_RE.test(String(n.text || '').split('\n').filter((l) => l.trim()).pop() || '')));
// 문의 하나의 상태 — 겹치지 않게 하나만. 앞의 것이 이긴다: 취소 > 완료 > 확인 필요 > 나중에 > 진행 > 보냄
const STATES = {
    cancel: '취소함',
    done: '완료',
    need: '확인 필요 — 처리하는 쪽이 내 결정을 기다림',
    later: '나중에 — 질문을 미뤄 둠',
    doing: '진행 중 — 받아서 처리하는 중',
    read: '읽음 — 세션이 가져감 · 아직 답 없음',
    sent: '안 읽음 — 세션이 가져간 기록 없음',
};
const askState = (x) => x.cancel ? 'cancel' : x.done || x.mark === '완료' || (x.kind === '완료' || x.kind === '안 함') && x.who === 'A' ? 'done' : x.asking ? 'need' : x.mark === '나중에' ? 'later' : x.last ? 'doing' : x.read ? 'read' : 'sent';   // 읽음 (1.0.25) — 수신기 /history 의 read 칸
const askInfo = (asks, notes, checked) => {
    const m = {}, at = (x) => when(x);
    const get = (src, id) => m[qk(src, id)] || (m[qk(src, id)] = { last: null, user: 0, mark: '', markAt: 0 });
    asks.forEach((a) => {
        const t = String(a.request || ''), mk = t.match(MARK_RE), fu = t.match(/^(?:\[카드 [^\]]+\]\s*)?\[이어서 ([0-9a-f]+)\]/);
        if ( mk ) { const x = get(a.src, mk[2]); if ( at(a.at) >= x.markAt ) { x.mark = mk[1]; x.markAt = at(a.at); } return; }
        if ( CTRL_RE.test(t) ) { const c = t.match(/\[취소 ([0-9a-f]+)\]/); if ( c ) get(a.src, c[1]).cancel = true; return; }
        const x = get(a.src, a.id); x.user = Math.max(x.user, at(a.at)); x.done = !! a.done; x.result = a.result; if ( a.read ) x.read = a.read;
        if ( fu ) { const y = get(a.src, fu[1]); y.user = Math.max(y.user, at(a.at)); y.fu = Math.max(y.fu || 0, at(a.at)); }   // fu — 이어 묻기만의 시각 (1.0.37 다시 열기 판정)
    });
    notes.forEach((n) => { if ( ! n.ask ) return; const x = get(n.src, n.ask); if ( ! x.last || at(n.ts) >= at(x.last.ts) ) x.last = n; });
    Object.entries(m).forEach(([key, x]) => {
        const lt = x.last ? at(x.last.ts) : 0;
        x.who = lt && lt >= x.user ? 'A' : x.user ? 'Q' : (x.result ? 'A' : 'Q');
        x.kind = x.last ? x.last.kind : x.result ? '완료' : '';
        if ( x.mark && lt >= x.markAt + 60000 ) x.mark = '';   // 나중에 · 완료를 누른 뒤 세션이 또 답하면 다시 꺼낸다 — 문의 시각은 분까지라 같은 분 안의 답은 누르기 전 것으로 본다
        x.doing = x.last?.kind === '진행' && ! x.done;
        const c = (checked || {})['ask:' + key.split('\u0000')[1]];   // 문의 id 는 수신기마다 겹치지 않는 16진수
        x.seen = x.doing ? Math.max(lt, when(c?.at)) : 0;
        x.tip = CHK_TIP + (c ? ` · 감독 확인 ${String(c.seen || '').slice(11, 16)} ${c.alive ? '일꾼 살아 있음' : '— ' + (c.why || '일꾼 없음')}` : ' · 감독 확인 기록 없음');
        x.asking = asksBack(x.last) && ! x.done && ! x.cancel && ! x.mark && lt >= x.user;
        x.skip = x.last?.kind === '안 함' && x.who === 'A' && ! x.cancel;   // 안 함 (1.0.39) — 상태는 done(끝남), 보이는 이름만 「안 함」
        x.state = askState(x);
    });
    return m;
};

// ── 활동 기록 (1.0.43) — 로컬 시험 중 누른 요소 · 활동량. core.js 가 사건을 받아 이 버퍼에 쌓고 10초마다 수신기 POST /activity 로 보낸다
//   모으는 것은 허용 목록뿐: 태그 · id · role · 이름(aria-label 또는 보이는 글 40자, 가림 규칙) · 짧은 CSS 경로 · 경로(쿼리는 키 이름만) · 누른 자리 비율.
//   모으지 않는 것: input · textarea · select 의 값 · 입력 글자 · 비밀번호 칸과 그 이름표 · contenteditable 안 글 · 쿠키 · 스토리지 · 쿼리 값. 콕바 자기 UI 안 클릭
const ACT_MAX = 500;   // 끊긴 동안 들고 있는 최대 건수 — 넘으면 오래된 것부터 버리고 버린 수를 묶음에 적는다
const ACT_TAGS = /^(a|button|summary|select|textarea|input|label|option)$/;
const ACT_SECRET = /pass|pwd|secret|token|otp|pin|card|cvc|cvv|ssn|주민|비밀/i;
// %xx 풀기 — 깨진 조각(%ZZ · %FF)이 섞여도 풀리는 조각은 푼다(core.js pctRun 과 같은 꼴, r48 R1)
const actPctRun = (m) => { const t = m.match(/%[0-9A-Fa-f]{2}/g); let out = '', i = 0; while ( i < t.length ) { let j = Math.min(t.length, i + 4); for ( ; j > i; j-- ) { try { out += decodeURIComponent(t.slice(i, j).join('')); break; } catch (e) {} } if ( j === i ) out += t[i++]; else i = j; } return out; };
const actPct = (t) => String(t ?? '').replace(/(?:%[0-9A-Fa-f]{2})+/g, (m) => { try { return decodeURIComponent(m); } catch (e) { return actPctRun(m); } });
// 가림 — 막대 동작 기록(core.js maskBits)과 같은 꼴: %xx 풀고 · Authorization · 비밀 이름=값(password= · token= · api_key: …) · 이메일 · 휴대전화 · Bearer · uuid ·
//   긴 토큰(20자 넘고 글자 · 숫자 섞임) · 5자리 넘는 숫자 (r48 R1 — 전에는 비밀 이름=값 · %40 이메일이 남았다).
//   먼저 1000 코드 포인트로 자른다 — 이메일 꼴 정규식이 「a…a@」 에서 제곱으로 느리다 (r48 R10, 3만 자 0.4초)
const ACT_AUTH = /(authorization"?\s*[:=]\s*"?)(?:(?:Bearer|Basic|Digest|Token|Negotiate|NTLM|DPoP|HOBA|Mutual|AWS4-HMAC-SHA256)\s+)?[^\s"',;&}]+/gi;
const ACT_KV = /((?:api[_-]?)?(?:token|secret|password|passwd|pwd|pass|apikey|api_key|access_key|session(?:id)?|cookie|authorization|otp))("?\s*[:=]\s*"?)[^\s"',;&}]+/gi;
const actMask = (t) => actPct(cpCut(t, 1000)).replace(ACT_AUTH, '$1***').replace(ACT_KV, '$1$2***').replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '***@***').replace(/\b01[016789]-?\d{3,4}-?\d{4}\b/g, '***')
    .replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi, '***').replace(/[A-Za-z0-9_]{20,}/g, (m) => /\d/.test(m) && /[a-z]/i.test(m) ? '***' : m)
    .replace(/(Bearer\s+)[\w.~+/=-]+/gi, '$1***').replace(/\d{5,}/g, '***').replace(/\s+/g, ' ').trim();
// 경로 — 쿼리는 키 이름만(값 버림), 해시 버림
const actPage = (href, base) => {
    let u;
    try { u = new URL(String(href ?? ''), base || (typeof location !== 'undefined' ? location.href : undefined)); } catch (e) { return ''; }
    const keys = [];
    String(u.search || '').replace(/^\?/, '').split('&').forEach((x) => { const k = x.split('=')[0]; if ( k && ! keys.includes(k) ) keys.push(k); });
    return cpCut(actMask(u.pathname) + (keys.length ? '?' + keys.map((k) => actMask(k.replace(/\+/g, ' '))).join('&') : ''), 300);
};
const actAttr = (el, n) => String(el?.getAttribute?.(n) ?? '');
const actClass = (el) => typeof el?.className === 'string' ? el.className : actAttr(el, 'class');
const actSecretField = (el) => !! el && (String(el.type || '').toLowerCase() === 'password' || ACT_SECRET.test(actAttr(el, 'name') + ' ' + actAttr(el, 'autocomplete') + ' ' + String(el.id || '')));
const actEditable = (el) => { const t = String(el?.tagName || '').toLowerCase(); return t === 'input' || t === 'textarea' || t === 'select' || !! el?.isContentEditable; };
const actPart = (el) => {
    const tag = String(el.tagName || '').toLowerCase(), id = String(el.id || ''), cls = actClass(el).split(/\s+/).find((c) => /^[A-Za-z][\w-]{0,30}$/.test(c));
    return tag + (/^[A-Za-z][\w-]{0,40}$/.test(id) && actMask(id) === id ? '#' + id : cls && actMask(cls) === cls ? '.' + cls : '');
};
// 짧은 CSS 경로 — 요소 + 위로 둘까지, id 가 있는 조상에서 멈춘다
const actSel = (el) => {
    const parts = [actPart(el)];
    for ( let x = el.parentElement; x && parts.length < 3 && ! /^(body|html)$/i.test(x.tagName || ''); x = x.parentElement ) { parts.unshift(actPart(x)); if ( /^[A-Za-z][\w-]{0,40}$/.test(String(x.id || '')) ) break; }
    return cpCut(parts.join(' > '), 200);
};
// 누른 요소 묘사 — 안쪽 아이콘을 눌러도 감싼 단추 · 링크로 올라간다 (위로 8단까지)
const actDescribe = (t) => {
    let el = t;
    for ( let x = t, i = 0; x && i < 8; x = x.parentElement, i++ ) {
        const tag = String(x.tagName || '').toLowerCase();
        if ( ACT_TAGS.test(tag) || ['role', 'aria-label', 'onclick', 'tabindex'].some((n) => x.hasAttribute?.(n)) ) { el = x; break; }
    }
    if ( ! el?.tagName ) return null;
    const tag = String(el.tagName).toLowerCase();
    const ctl = tag === 'label' ? el.control || null : null;
    const secret = actSecretField(el) || actSecretField(ctl);
    const inEdit = !! el.isContentEditable || !! t?.isContentEditable;
    // 입력 칸 · 입력 칸을 품은 칸은 aria-label 만(값 · 글자는 안 본다). 비밀 칸과 그 이름표 · 편집 중 글은 이름 없음
    const holdsInput = ! actEditable(el) && !! el.querySelector?.('input,textarea,select,[contenteditable]');
    // 목록(select · datalist)의 option 글은 고른 값이다 — 이름 없음 (r48 R2, 목록형 select · multiple 은 option 에 click 이 간다)
    const inList = /^(option|optgroup|datalist)$/.test(tag) || !! el.closest?.('select,datalist');
    let name = '';
    if ( ! secret && ! inEdit && ! inList ) name = actAttr(el, 'aria-label') || (actEditable(el) || holdsInput ? '' : actAttr(el, 'title') || String(textSafe(el) || ''));
    if ( ACT_SECRET.test(actAttr(el, 'aria-label')) && actEditable(el) ) name = '';
    const hid = ign(el) || ign(t);   // 가림 요소는 이름 · id · 경로를 남기지 않는다 (1.0.47)
    if ( hid ) name = MASKED;
    return { tag: tag.replace(/[^a-z0-9-]/g, '').slice(0, 20), id: hid ? '' : cpCut(actMask(el.id || ''), 60), role: actAttr(el, 'role').replace(/[^\w-]/g, '').slice(0, 30),
        name: cpCut(actMask(cpCut(name, 200)), 40), sel: hid ? MASKED : actSel(el) };
};
const act3 = (v) => Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000;
// 클릭 한 건 — 콕바 자기 UI(막대 · 판 · 짚기 겹층 host 안)면 null
const actClick = (e, vw, vh, href, now) => {
    const t = e?.composedPath?.()[0] || e?.target;
    if ( ! t || ours(t) || ours(e.target) ) return null;
    const el = actDescribe(t);
    if ( ! el ) return null;
    return { t: now, k: 'click', page: actPage(href), el, x: act3((e.clientX || 0) / (vw || 1)), y: act3((e.clientY || 0) / (vh || 1)) };
};
const actBuf = () => ({ q: [], dropped: 0, pend: null });   // pend — 보냈지만 성공을 못 본 묶음 {bid, events, dropped} (r48 R3)
// 한도는 남은 묶음까지 합쳐 센다 — 버리는 것은 버퍼의 오래된 것부터(남은 묶음은 그대로 다시 보낸다)
const actTrim = (b, max) => { const over = Math.min(b.q.length, b.q.length + (b.pend?.events.length || 0) - max); if ( over > 0 ) { b.q.splice(0, over); b.dropped += over; } };
// 쌓기 — 키 · 스크롤은 같은 페이지 5초 안이면 앞 건의 n 에 더한다(글자는 없다, 횟수만)
const actPush = (b, ev, max = ACT_MAX) => {
    const last = b.q[b.q.length - 1];
    if ( (ev.k === 'key' || ev.k === 'scroll') && last && last.k === ev.k && last.page === ev.page && ev.t - last.t < 5000 ) { last.n = (last.n || 1) + (ev.n || 1); return; }
    b.q.push(ev); actTrim(b, max);
};
const actBytes = (s) => { let n = 0; for ( let i = 0; i < s.length; i++ ) { const c = s.charCodeAt(i); n += c < 0x80 ? 1 : c < 0x800 ? 2 : c >= 0xd800 && c < 0xe000 ? 2 : 3; } return n; };
// 묶음 꺼내기 — 최대 maxN 건 · maxBytes(UTF-8) 안. 버린 수는 묶음에 싣고 0 으로
const actTake = (b, maxN = 1000, maxBytes = 200000) => {
    let n = 0, size = 40;
    while ( n < b.q.length && n < maxN ) { const s = actBytes(JSON.stringify(b.q[n])) + 1; if ( n && size + s > maxBytes ) break; size += s; n++; }
    const dropped = b.dropped; b.dropped = 0;
    return { events: b.q.splice(0, n), dropped };
};
// 묶음 id — 수신기가 최근 것을 기억해 같은 묶음을 두 번 붙이지 않는다 ([A-Za-z0-9_-]{8,64})
const actBid = () => 'b' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
// 다음 묶음 (r48 R3 · R5) — 성공을 못 본 묶음(pend)이 있으면 같은 bid · 같은 사건 그대로 다시, 없으면 새로 꺼내 pend 로. 보낼 것 없으면 null.
//   10초 묶음 · 탭 숨김(keepalive) 둘 다 이것 — 나머지는 버퍼에 남는다. 버림은 떠날 때(actLeave)만
const actNext = (b, maxN, maxBytes, bid = actBid) => {
    // 600바이트는 떠날 때 버린 수 본문 자리 — 이 묶음을 다시 보내며 버린 수도 같이 실을 수 있게 (r48 review3)
    if ( ! b.pend ) { const t = actTake(b, maxN, maxBytes - 600); if ( ! t.events.length && ! t.dropped ) return null; b.pend = { bid: bid(), events: t.events, dropped: t.dropped }; }
    return b.pend;
};
// 그 묶음은 끝 — 수신기가 받았거나(2xx) 다시 보내도 같은 4xx
const actDone = (b, batch) => { if ( b.pend === batch ) b.pend = null; };
// 떠날 때(pagehide, r48 R4) → 보낼 묶음 목록. 못 실은 것은 새 묶음의 dropped 에 더한다(전에는 꺼낸 뒤에 더해 0 으로 갔다).
//   다시 보낼 묶음(pend)은 처음 보낸 그대로(같은 bid · 같은 사건 · 같은 dropped) — 수신기가 이미 받았으면 그것만 걸러진다.
//   버퍼의 새 사건은 새 bid 로 따로, 두 묶음 합쳐 maxBytes 안 (r48 r2 감독 — 전에는 pend 의 bid 로 합쳐 보내 이미 받은 묶음이면 버퍼 몫까지 잃었다).
//   pend 가 keepalive 로 날아가는 중(fly)이면 그것은 두고 버퍼만 — 그 바이트(flyBytes)는 브라우저 keepalive 한도(64KiB)를 같이 쓰니 빼고 담는다 (r48 review2 S3).
//   sizeOf(묶음) = 그 묶음의 본문 바이트(부르는 쪽 머리 — project 등 포함). 모든 본문 합 ≤ maxBytes
const actLeave = (b, maxBytes, bid = actBid, fly = false, flyBytes = 0, sizeOf = (x) => actBytes(JSON.stringify(x)) + 200) => {
    const out = [];
    let room = maxBytes - (fly ? flyBytes : 0);
    // 새 묶음(사건 0 · 버린 수만이어도) 자리를 먼저 잡아 둔다 — 버린 수 본문이 남은 공간을 넘으면 브라우저가 거절한다 (r48 review3)
    const base = sizeOf({ bid: 'b'.repeat(24), events: [], dropped: 999999999 });
    let carry = 0;
    if ( b.pend && ! fly ) {
        const ps = sizeOf(b.pend);
        // 다시 보낼 묶음이 먼저(사건이 남는다) — 버린 수 본문 자리까지 안 되면 버린 수 본문은 아래에서 빠진다(actNext 가 600바이트를 남겨 보통은 들어간다)
        if ( ps <= room ) { out.push(b.pend); room -= ps; } else carry = b.pend.events.length + (b.pend.dropped || 0);
        b.pend = null;
    }
    let n = 0, size = base;
    while ( n < b.q.length && n < 1000 ) { const sz = actBytes(JSON.stringify(b.q[n])) + 1; if ( size + sz > room ) break; size += sz; n++; }
    const events = b.q.splice(0, n), dropped = b.dropped + b.q.length + carry;
    b.q.length = 0; b.dropped = 0;
    if ( (events.length || dropped) && size <= room ) out.push({ bid: bid(), events, dropped });
    return out;
};
// 되돌리기 — 보내기에 실패한 묶음을 앞에 다시. 그사이 쌓인 것과 합쳐 넘치면 오래된 것부터 버린다
const actPutBack = (b, batch, max = ACT_MAX) => { b.q.unshift(...(batch?.events || [])); b.dropped += batch?.dropped || 0; actTrim(b, max); };
// ── Atelier 연동 (link 1, 2026-12-04) — 수신기 /ping atelier · /about links.atelier · /history 항목 card {card, state, title, at} (W1 계약)
//   atl = { on: 지금 /ping atelier, up: 이 브라우저가 켜진 것을 마지막으로 본 때(ms), url: links.atelier } — 옛 수신기 · atelier:false 만 본 수신기는 null(연동 UI 0, 모드 a)
const ATL_KEY = (ask, project) => 'kokbar-atelier:' + (project || '') + '@' + (ask || '');
// 카드 주소 — 이 컴퓨터 주소(127.0.0.1 · localhost, 경로 없음)일 때만 <주소>/#card=<id>. 아니면 ''(칩은 글로만)
const cardHref = (base, id) => {
    const b = String(base || '').replace(/\/+$/, '');
    return id && /^https?:\/\/(?:127\.0\.0\.1|localhost)(?::\d{1,5})?$/i.test(b) ? b + '/#card=' + encodeURIComponent(String(id)) : '';
};
const atlShow = (atl) => !! atl && (atl.on === true || atl.up > 0);
// 기록 줄 카드 칩 — 「카드 · <상태>」, Atelier 꺼짐이면 마지막 상태 + 「(Atelier 꺼짐 · HH:MM 기준)」(HH:MM = 마지막으로 켜진 것을 본 때)
const cardChip = (card, atl) => {
    if ( ! atlShow(atl) || ! card || typeof card !== 'object' || ! card.card || typeof card.card !== 'string' ) return '';
    const off = atl.on !== true, st = String(card.state || '') || '상태 없음', href = cardHref(atl.url, card.card);
    const offTxt = off ? ` (Atelier 꺼짐 · ${atl.up > 0 ? hhmm(atl.up) : String(card.at || '').slice(11, 16) || '시각 모름'} 기준)` : '';
    const tip = `Atelier 카드 ${card.card}${card.title ? ' — ' + card.title : ''}${off ? ' · Atelier 가 꺼져 마지막으로 본 상태' : ''}${href ? ' · 누르면 Atelier 에서 새 탭으로' : ''}`;
    const inner = `카드 · ${esc(st)}${off ? `<i>${esc(offTxt)}</i>` : ''}`;
    const at = ` class="h-card${off ? ' is-off' : ''}" data-card-chip="${esc(card.card)}" title="${esc(tip)}"`;
    return href ? `<a${at} href="${esc(href)}" target="_blank" rel="noopener">${inner}</a>` : `<span${at}>${inner}</span>`;
};
// ── 진단 기록 (trace, 1.0.46) — 「일이 제대로 흘렀나 · 어디서 어긋났나」. 막대 사건(bar.mount · conn.up/down · send.ok/fail · chat.gap · bar.error)을 링 버퍼에 쌓아 core.js 가
//   수신기 POST /trace 로 보낸다. 칸 허용 목록뿐 — 글 · 입력 값 · 주소 · 예외 메시지는 싣지 않는다(예외는 이름만). 활동 기록(위)과 따로 · 같은 박자.
const TR_MAX = 200;   // 링 버퍼 — 보낼 묶음(pend)까지 합쳐 센다. 넘치면 오래된 것부터 버리고 lost 로 셈
const TR_EV = /^(?:bar\.mount|conn\.up|conn\.down|send\.ok|send\.fail|chat\.gap|bar\.error|bar\.click)$/;
const trInt = (v) => typeof v === 'number' && Number.isInteger(v) && v >= 0 && v < 1e15;
// 허용 칸만 · 모양이 틀린 칸은 뺀다(why 는 [a-z0-9.-]{1,40}, cid 는 영숫자 _- 1~64, v 는 [0-9a-z.-]{1,20}). 모르는 ev · 시각 없음은 null
const trClean = (e) => {
    if ( ! e || typeof e !== 'object' || ! TR_EV.test(String(e.ev)) || ! trInt(e.bt) ) return null;
    const o = { bt: e.bt, ev: e.ev };
    if ( typeof e.cid === 'string' && /^[A-Za-z0-9_-]{1,64}$/.test(e.cid) ) o.cid = e.cid;
    if ( typeof e.ok === 'boolean' ) o.ok = e.ok;
    if ( trInt(e.st) ) o.st = e.st;
    if ( typeof e.why === 'string' && /^[a-z0-9.-]{1,40}$/.test(e.why) ) o.why = e.why;
    if ( trInt(e.ms) ) o.ms = e.ms;
    if ( typeof e.v === 'string' && /^[0-9a-z.-]{1,20}$/.test(e.v) ) o.v = e.v;
    if ( trInt(e.n) && e.n > 1 ) o.n = e.n;
    return o;
};
const trBuf = () => ({ q: [], lost: 0, pend: null });
// 쌓기 — 연결 사건·채팅 끊김은 바로 앞 건과 같은 ev · why · ok 이면 앞 건의 n 에 더한다(같은 상태 반복). 보내기 결과는 cid 마다 따로
const trPush = (b, ev, max = TR_MAX) => {
    const e = trClean(ev);
    if ( ! e ) return;
    const last = b.q[b.q.length - 1];
    if ( last && /^(?:conn\.up|conn\.down|chat\.gap)$/.test(e.ev) && last.ev === e.ev && last.why === e.why && last.ok === e.ok ) { last.n = (last.n || 1) + (e.n || 1); return; }
    b.q.push(e);
    const over = Math.min(b.q.length, b.q.length + (b.pend?.events.length || 0) - max);
    if ( over > 0 ) { b.q.splice(0, over); b.lost += over; }
};
// 다음 묶음 — 성공을 못 본 묶음(pend)이 있으면 같은 bid · 같은 사건 그대로, 없으면 새로(최대 200건 · lost 싣고 0 으로). 보낼 것 없으면 null
const trNext = (b, bid = actBid) => {
    if ( ! b.pend ) { if ( ! b.q.length && ! b.lost ) return null; b.pend = { bid: bid(), events: b.q.splice(0, TR_MAX), lost: b.lost }; b.lost = 0; }
    return b.pend;
};
const trDone = (b, batch) => { if ( b.pend === batch ) b.pend = null; };
// preset atelier 의 세션 말 주소 — 페이지와 같은 출처의 수신기(forge Atelier v1 이 /notes 를 말한다)면 askUrl + /notes,
//   다른 출처(관리자 앱 작업대 8888 → 수신기 8889 — 답 폴더가 따로라 페이지 서버가 /__notes 로 내준다)면 옛 계약 그대로 /__notes
const atlNotes = (askUrl, origin) => { const a = String(askUrl || '').replace(/\/+$/, ''); let o = ''; try { o = a ? new URL(a).origin : ''; } catch (e) {} return o && o === origin ? a + '/notes' : '/__notes'; };
// 막대 연결 판정 (link 1, W4 계약) — 콕바 수신기(tool kokbar) 또는 Atelier v1(<Atelier>/__at/v1/ping 의 tool atelier · kokbar_compat 1). 그 밖은 ''(연결 아님)
const pingTool = (i) => ! i || typeof i !== 'object' ? '' : i.tool === 'kokbar' ? 'kokbar' : i.tool === 'atelier' && i.kokbar_compat === 1 ? 'atelier' : '';
// Atelier v1 에 없는 주소 — Atelier 막대(preset atelier 같은 출처 · Atelier ping)는 부르지 않는다: 사진 초안 · 사람 완료(→ [완료 id] 알림) · 활동 기록 · 이어 물은 사슬
const LITE_OFF = ['/draft', '/done', '/activity', '/context'];
// ── 긴 내 질문 접기 (1.0.48, csh 「내가 질문한 거 길 수도 있으니 아코디언으로 접게」) ──
//   본문은 한 벌만 두고 CSS line-clamp(--kq-lines 줄)로 자른다 — 넘칠 때(scrollHeight > clientHeight)만 단추가 보인다.
//   글자 수 · 줄 수 · 띄어쓰기 없는 긴 글 · URL 이 모두 「높이」 하나로 판정된다. 닫힌 판이 열리거나 폭이 바뀌면 ResizeObserver 가 다시 잰다.
//   펼친 열쇠는 이 페이지 메모리에만(KQ_OPEN) — 기록 · 채팅이 다시 그려져도 유지, 새로고침하면 접힘
const KQ_OPEN = new Set();
let kqSeq = 0;
const kqBox = (inner, key, lines) => {
    key = String(key ?? '').replace(/[\u0000\ufffd]/g, '|');   // qk 의 구분 글자 NUL 은 HTML 속성에서 U+FFFD 로 바뀐다 — 열쇠가 어긋나지 않게 미리 바꾼다
    const open = KQ_OPEN.has(key), id = 'kq-' + (++kqSeq);
    return `<div class="kq${open ? ' is-open' : ''}" data-kq="${esc(key)}" style="--kq-lines:${+lines || 5}"><div class="kq-body" id="${id}">${inner}</div>`
        + `<button type="button" class="kq-btn" data-kq-btn hidden aria-expanded="${open}" aria-controls="${id}" aria-label="질문 전문 ${open ? '접기' : '펼치기'}">${open ? '접기 ▴' : '펼치기 ▾'}</button></div>`;
};
const kqToggle = (btn) => {
    const box = btn.closest('.kq'), on = box.classList.toggle('is-open', ! box.classList.contains('is-open'));
    if ( on ) { KQ_OPEN.add(box.dataset.kq); if ( KQ_OPEN.size > 300 ) KQ_OPEN.delete(KQ_OPEN.values().next().value); } else KQ_OPEN.delete(box.dataset.kq);
    btn.setAttribute('aria-expanded', String(on)); btn.setAttribute('aria-label', '질문 전문 ' + (on ? '접기' : '펼치기')); btn.textContent = on ? '접기 ▴' : '펼치기 ▾';
    return on;
};
// 넘침을 재서 단추를 보이거나 숨긴다
const kqFit = (box) => {
    const body = box.querySelector('.kq-body'), btn = box.querySelector('[data-kq-btn]');
    if ( ! body || ! btn || ! body.offsetParent && ! body.getClientRects().length ) return;
    const open = box.classList.contains('is-open');
    if ( open ) box.classList.remove('is-open');   // 펼쳐 둔 채 다시 그려진 것도 잠깐 접어(같은 틱 · 그리기 전) 넘침을 잰다 — 안 그러면 접을 단추가 사라진다
    box.dataset.over = body.scrollHeight > body.clientHeight + 1 ? '1' : '';
    if ( open ) box.classList.add('is-open');
    btn.hidden = ! box.dataset.over;
};
// 접힌 동안 잘려 안 보이는 링크로는 Tab 이 가지 않게(포커스가 가면 본문이 스크롤된다) — 보이는 줄의 링크는 그대로 · 펼치면 모두 되돌린다
const kqTab = (box) => {
    const body = box.querySelector('.kq-body'), hide = box.dataset.over && ! box.classList.contains('is-open'), bottom = hide ? body.getBoundingClientRect().bottom + 1 : 0;
    box.querySelectorAll('.kq-body a').forEach((a) => { if ( hide && a.getBoundingClientRect().bottom > bottom ) a.setAttribute('tabindex', '-1'); else a.removeAttribute('tabindex'); });
};
// root(그림자 뿌리 · 채팅 상자) 한 곳에 붙인다 — 누름(위임) · 새로 그려진 본문 찾기(MutationObserver) · 폭 · 열림이 바뀌면 다시 재기(ResizeObserver)
//   · 떨어져 나간 본문은 관찰을 풀고 · 키보드로 누른 단추가 다시 그려지면 포커스를 되돌린다(채팅이 새 답마다 innerHTML 을 바꾼다)
const kqBind = (root) => {
    if ( ! root || root._kq ) return;
    root._kq = true;
    const seen = new Set();
    let focusKey = '', focusNth = 0;   // 같은 열쇠가 여럿(같은 앞선 질문을 두 문의가 이음)이면 몇 번째였는지도
    const same = (k) => [...root.querySelectorAll('.kq')].filter((x) => x.dataset.kq === k);
    const ro = typeof ResizeObserver === 'function' ? new ResizeObserver((es) => es.forEach((e) => { const b = e.target.closest('.kq'); if ( b ) { kqFit(b); kqTab(b); } })) : null;
    const scan = () => {
        for ( const body of seen ) if ( ! body.isConnected ) { ro?.unobserve(body); seen.delete(body); }
        root.querySelectorAll('.kq:not([data-kq-on])').forEach((b) => { b.dataset.kqOn = '1'; const body = b.querySelector('.kq-body'); if ( body ) { seen.add(body); ro?.observe(body); } kqFit(b); kqTab(b); });
        if ( focusKey && ! root.getRootNode().activeElement ) {
            const c = same(focusKey), b = (c.length === 1 ? c[0] : null)?.querySelector('[data-kq-btn]');   // 같은 열쇠가 여럿이면 엉뚱한 곳으로 가느니 되돌리지 않는다
            if ( b && ! b.hidden ) b.focus({ preventScroll: true });
        }
    };
    let t = 0;
    new MutationObserver(() => { if ( ! t ) t = requestAnimationFrame(() => { t = 0; scan(); }); }).observe(root, { childList: true, subtree: true });
    root.addEventListener('click', (e) => { const b = e.target.closest?.('[data-kq-btn]'); if ( b ) { e.stopImmediatePropagation(); kqToggle(b); kqTab(b.closest('.kq')); focus(root.getRootNode().activeElement === b ? b : null); } });
    const focus = (b) => { focusKey = b ? b.closest('.kq').dataset.kq : ''; focusNth = b ? same(focusKey).indexOf(b.closest('.kq')) : 0; };
    root.addEventListener('focusin', (e) => focus(e.target.closest?.('[data-kq-btn]')));
    // 단추에서 포커스가 나가면(다른 곳으로 · blur · 바깥 누름) 되돌릴 포커스를 버린다. 다시 그리느라 떨어진 단추는 같은 틱에 연결이 끊겨 남는다 — 한 틱 뒤에 보고 정한다
    root.addEventListener('focusout', (e) => { const b = e.target; if ( ! b.closest?.('[data-kq-btn]') ) return; setTimeout(() => { if ( b.isConnected && ! root.getRootNode().activeElement?.closest?.('[data-kq-btn]') ) focus(null); }, 0); });
    scan();
};
