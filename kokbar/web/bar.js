/* ── 막대 — 주소 · 전체 복사 · 콕 짚기 · 기록 · 문의 (원본: adminUi.js 「로컬 막대」 · local-bar.blade.php 2026-10-02 판) ──
 * 문의 칸: 종류 4가지 · 짚은 곳 목록(× 로 빼기) · 화면 담기 · 그림 붙여넣기 · 끌어놓기 · 복사(사진은 내려받기) · 보내기(Ctrl/⌘+Enter).
 * 수신기가 꺼져 있으면 「보내기」 는 클립보드 복사로 대신한다. 기록: 최근 30건씩 · 종류 · 처리 전 거르기 · 사진 · 세션의 말 · 이어 묻기 · 취소.
 */
// 아이콘 — 인라인 SVG(바깥 파일 · CDN 없음). 색은 글자색을 따른다
const svg = (d) => `<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const ICON = {
    link: svg('<path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.07 0l-3 3a5 5 0 0 0 7.07 7.07l1.5-1.5"/>'),
    copy: svg('<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>'),
    done: svg('<path d="M20 6 9 17l-5-5"/>'),
    pin: svg('<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>'),
    history: svg('<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>'),
    ask: svg('<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M12 7v6"/><path d="M9 10h6"/>'),
    chat: svg('<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22z"/>'),
    marks: svg('<path d="M20 10c0 4.99-5.54 10.19-7.4 11.8a1 1 0 0 1-1.2 0C9.54 20.19 4 14.99 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>'),
    find: svg('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'),
    shot: svg('<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z"/><circle cx="12" cy="13" r="3"/>'),
    // 문의 상태 — 상태 하나에 아이콘 하나, 색 말고 모양으로도 갈린다 (2026-10-28 Codex 와 정함)
    st_sent: svg('<circle cx="12" cy="12" r="8"/>'),
    st_read: svg('<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/>'),
    st_doing: svg('<path d="M20.5 12a8.5 8.5 0 1 1-2.6-6.1"/><path d="M20.5 3.5v5h-5"/>'),
    st_need: svg('<path d="M12 2.5 21.5 12 12 21.5 2.5 12z"/><path d="M10 10a2 2 0 1 1 2.8 1.8c-.5.3-.8.7-.8 1.2"/><path d="M12 16h.01"/>'),
    st_done: svg('<circle cx="12" cy="12" r="9"/><path d="m8 12.5 2.8 2.8L16.5 9"/>'),
    st_cancel: svg('<circle cx="12" cy="12" r="9"/><path d="m5.6 5.6 12.8 12.8"/>'),
    st_later: svg('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>'),
    more: svg('<circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/>'),
    send: svg('<path d="M14.54 21.69a.5.5 0 0 0 .94-.03l6.5-19a.5.5 0 0 0-.64-.64l-19 6.5a.5.5 0 0 0-.03.94l7.93 3.18a2 2 0 0 1 1.11 1.11z"/><path d="m21.85 2.15-10.94 10.94"/>'),
};
// 아이콘 단추의 이름 — 마우스를 올리거나 Tab 으로 오면 바로 뜬다(data-tip, CSS). title 은 늦게 떠서 쓰지 않는다
const TIP = {
    all: '전체 복사 — 화면 이름 · 주소 · 지금 화면 상황까지 문의 양식으로',
    pick: '콕 짚기 — 화면을 눌러 짚습니다 · 여러 곳 가능 · Esc 로 끝내고 문의',
    picking: '다 짚음 — 눌러서 끝내고 문의',
    history: '기록 — 지금까지 보낸 문의',
    marks: '화면 표시 — 이 화면에서 물은 곳을 핀으로 · 눌러서 고르기',
    ask: '문의',
    shot: '화면 담기 — 지금 화면을 사진으로 붙입니다 · 브라우저가 「이 탭 공유」를 물으면 허용',
    copyAsk: '복사 — 문의 양식을 클립보드로',
    send: '보내기 (Ctrl+Enter)',
    more: '더 보기 — 복사 · 화면 표시 · 채팅',
    info: '콕바 정보 · 콕바에 문의 — 버전 · 연결 폴더를 보고, 적은 글은 이 화면 세션이 아니라 forge 세션으로 갑니다',
};
// 기록 판 크기 — 이 브라우저에 기억한다. 모서리를 끌면 「직접」 크기로 남는다 (2026-10-28)
const H_SIZES = [['s', '작게', '작게 — 목록만 훑기'], ['m', '보통', '보통 — 처음 크기'], ['l', '크게', '크게 — 글 · 사진을 넓게'], ['max', '최대', '최대 — 화면 거의 전부']];
const H_SIZE_KEY = 'kokbar:history-size';
const FU_RE = /^(?:\[카드 [^\]]+\]\s*)?\[이어서 ([0-9a-f]+)\]/;   // 이어 묻기 — 원래 문의 번호
const H_SRC_KEY = 'kokbar:history-source2';   // 1.0.24 부터 'menu'(이 메뉴 · 기본) 가 더해져 새 열쇠로 — 옛 값은 이 메뉴가 없던 때 고른 것
const SEEN_KEY = 'kokbar:seen-answers';   // 새 답 (1.0.24) — 수신기마다 {since, ids: {문의: 마지막으로 본 답 시각}}   // 기록 판의 출처 거르기 — 'here'(이 화면 · 기본) | ''(모든 곳) (1.0.12)
const ico = (tip, label) => `aria-label="${label || tip.split(' — ')[0]}" data-tip="${tip}"`;

function makeBar(k) {
    const [host, root] = k.makeHost('kokbar-bar', 'bar');
    const tpl = document.createElement('template');
    tpl.innerHTML = `<div class="bar" part="bar">
  <span class="badge" part="badge"><i aria-hidden="true"></i><span data-label>${esc(k.cfg.label)}</span><b class="dn" aria-hidden="true"></b></span>
  <button type="button" class="btn ico" data-history aria-expanded="false" aria-controls="k-history" ${ico(TIP.history)}>${ICON.history}<i class="ring" aria-hidden="true"></i><b class="pend" aria-hidden="true"></b><b class="dn" aria-hidden="true"></b><b class="need" data-need hidden></b></button>
  <button type="button" class="btn icx wk-chip" data-wk-chip hidden aria-label="열린 업무" title="열린 업무 — 완료 · 취소 아닌 업무 문의. 눌러서 기록 「업무」 탭">업무 <b data-wk-n></b></button>
  <button type="button" class="btn ico" data-pick ${ico(TIP.pick)}>${ICON.pin}</button>
  <button type="button" class="btn icx is-ask" data-ask aria-expanded="false" aria-controls="k-pop" ${ico(TIP.ask)}><i class="dot" aria-hidden="true"></i>${ICON.ask}</button>
  <button type="button" class="btn ico" data-more aria-haspopup="menu" aria-expanded="false" aria-controls="k-more" ${ico(TIP.more)}>${ICON.more}<i class="ring" aria-hidden="true"></i><b class="dn" aria-hidden="true"></b></button>
  <div class="more-menu" id="k-more" part="more" role="menu" aria-label="더 보기" hidden>
    <button type="button" class="btn mi" role="menuitem" tabindex="-1" data-copy="all" ${ico(TIP.all)}>${ICON.copy}<span class="ml">복사</span></button>
    <button type="button" class="btn mi" role="menuitem" tabindex="-1" data-marks data-on="true" aria-expanded="false" aria-controls="k-marks" ${ico(TIP.marks)}>${ICON.marks}<span class="ml">화면 표시</span><b class="mk-n" data-mk-n hidden></b></button>
  </div>
  <div class="mk-menu" id="k-marks" part="marks" role="dialog" aria-label="화면 표시" hidden>
    <b>이 화면에서 물은 곳</b>
    <div class="mk-modes" role="group" aria-label="보일 것"><button type="button" aria-pressed="false" data-mk-mode="open" title="처리 전 · 진행 · 확인 필요 + ★ 다시 보기">처리 중 + ★</button><button type="button" aria-pressed="false" data-mk-mode="all" title="완료한 문의까지(취소는 빼고)">완료까지</button><button type="button" aria-pressed="false" data-mk-mode="off" title="핀을 숨긴다 — 이 프로젝트에서 기억">끔</button></div>
    <small data-mk-info></small>
    <ol class="mk-list" data-mk-list hidden></ol>
  </div>
  <div class="history" id="k-history" part="history" role="region" aria-label="문의 기록" hidden>
    <div class="h-head"><b>문의 기록</b><small data-h-count></small><button type="button" class="h-find" data-h-find aria-expanded="false" aria-controls="k-hq" aria-label="기록 찾기" title="찾기 — 글 · 답 · 번호 · 화면">${ICON.find}</button><button type="button" class="h-close" data-h-close aria-label="기록 닫기" title="닫기">×</button>
      <span class="sizes" role="group" aria-label="판 크기">${H_SIZES.map(([v, t, tip]) => `<button type="button" data-h-size="${v}" aria-pressed="false" title="${tip}">${t}</button>`).join('')}</span>
      <span class="tabs is-src" role="group" aria-label="출처"><button type="button" data-h-src="menu" title="이 메뉴(이 화면 · 같은 경로, 상세 · # · 쿼리는 접음)에서 물은 문의 전부 — 다른 메뉴 · 공통 이야기를 여기서 물었어도 든다">이 메뉴<small data-menu-name></small></button><button type="button" data-h-src="here" title="이 화면(같은 포트)에서 시작한 문의만 — 이어 묻기는 처음 문의의 화면으로 친다">이 화면<small data-here-name></small></button><button type="button" data-h-src="" title="모든 화면 · 워크트리의 문의">모든 곳<b data-other-need></b></button><small class="src-note" data-src-note hidden></small></span>
      <span class="tabs"><button type="button" class="is-on" data-h-filter="">전체</button><button type="button" class="is-need" data-h-filter="need" title="${esc(STATES.need)}">확인 필요<b data-need-n></b></button><button type="button" data-h-filter="open">처리 전</button><button type="button" class="is-unread" data-h-filter="unread" title="세션이 아직 가져가지 않은 문의 — 보냈는데 읽은 기록이 없다">안 읽음<b data-unread-n></b></button><button type="button" class="is-new is-star" data-h-filter="star" title="별을 단 문의만 — 다시 꼭 볼 것. 별을 끌 때까지 남는다 · 「새 답」 = 펼쳐 본 뒤 온 세션 답 (1.0.29)">★ 다시 보기<b data-new-n></b></button></span>
      <input type="search" class="h-q" id="k-hq" data-h-q hidden placeholder="찾기 — 글 · 답 · 번호 · 화면 (띄어쓰기 무시)" aria-label="기록 찾기"></div>
    <div class="tabs is-kinds">${['', ...KINDS].map((x) => `<button type="button"${x ? '' : ' class="is-on"'} data-h-kind="${x}">${x || '모든 종류'}</button>`).join('')}</div>
    <div class="h-list" data-h-list></div>
    <button type="button" class="h-more" data-h-more hidden>더 보기</button>
    <a class="h-all" data-h-all href="#" target="_blank" rel="noopener" hidden>전체 보기 — 검색 · 화면별 · 사진 ↗</a>
  </div>
  <div class="logs" id="k-logs" part="logs" role="region" aria-label="로그" hidden>
    <div class="h-head"><b>로그</b><small data-lg-count></small><button type="button" class="h-close" data-lg-close aria-label="로그 닫기" title="닫기">×</button></div>
    <div class="tabs" role="group" aria-label="종류">${[['', '전부'], ['error', '콘솔 오류'], ['warn', '경고'], ['req', '실패한 요청'], ['script', '스크립트 오류'], ['link', '콕바 연결']].map(([v, t]) => `<button type="button" data-lg-kind="${v}" aria-pressed="${v === ''}">${t}</button>`).join('')}</div>
    <div class="tabs" role="group" aria-label="시각">${[['0', '모두'], ['300000', '최근 5분'], ['3600000', '최근 1시간']].map(([v, t]) => `<button type="button" data-lg-time="${v}" aria-pressed="${v === '0'}">${t}</button>`).join('')}</div>
    <ol class="lg-list" data-lg-list></ol>
    <p class="lg-none" data-lg-none hidden>아직 기록이 없습니다 — 이 탭에서 난 오류 · 경고 · 실패한 요청 · 연결 기록이 여기 모입니다</p>
    <div class="lg-acts"><a class="pb act-link" data-act-link href="#" target="_blank" rel="noopener" hidden title="활동 기록 — 이 수신기가 받은 누른 요소 · 10분 활동량 · 낱건 (새 탭)">활동 기록 ↗</a><a class="pb act-link" data-trace-link href="#" target="_blank" rel="noopener" hidden title="진단 기록 — 보내기 · 연결이 제대로 흘렀는지 · 어긋난 곳 (새 탭)">진단 기록 ↗</a><button type="button" class="pb" data-lg-dl>txt 내려받기</button><button type="button" class="pb primary" data-lg-attach>문의에 붙이기</button></div>
  </div>
  <div class="pop" id="k-pop" part="pop" role="dialog" aria-label="문의 적기" hidden>
    <div class="krow"><div class="kinds" role="radiogroup" aria-label="문의 종류">${KINDS.map((x) => `<button type="button" role="radio" data-kind="${x}" title="${KIND_TIP[x]}">${x}</button>`).join('')}</div><small class="ver" title="콕바 버전 — 빌드에 박힌 값">v${esc(VERSION)}</small><button type="button" class="klog" data-logs aria-expanded="false" aria-controls="k-logs" title="로그 — 콘솔 오류 · 경고 · 실패한 요청 · 스크립트 오류 · 콕바 연결 기록(이 탭, 종류마다 최근 200건)">로그</button><button type="button" class="kinfo" data-info aria-pressed="false" ${ico(TIP.info, '콕바 정보')}>!</button></div>
    <div class="about" data-about hidden></div>
    <div class="need-band" data-need-band hidden></div>
    <p class="wk-note" data-wk-note role="status" hidden>업무는 화면에 안 묶입니다 — 짚은 곳은 빼고 보냅니다</p>
    <textarea rows="4" aria-label="문의 내용" placeholder="고칠 점을 적으세요 — 화면 이름 · 주소 · 선택한 글자는 자동으로 붙습니다 · 복사한 그림은 ⌘V 로 붙습니다 (페이지 어디서든 가능) · Ctrl+Enter 로 보내기"></textarea>
    <div class="pinned" data-pinned hidden></div>
    <div class="lg-att" data-lg-att hidden><span data-lg-att-t></span><button type="button" data-lg-att-x aria-label="붙인 로그 빼기" title="붙인 로그 빼기">×</button></div>
    <div class="shots" data-shots hidden></div>
    <p class="dup" data-dup role="status" hidden></p>
    <p class="lk-note" data-link-note role="status" hidden></p>
    <div class="foot"><small data-picked></small><small class="drafted" data-drafted hidden title="쓰는 글과 붙인 사진은 바로 저장됩니다 — 새로고침해도 남고, 보내면 지워집니다">임시 저장됨</small><span class="acts">
      <button type="button" class="pb star" data-ask-star aria-pressed="false" title="다시 보기 — 별을 달아 보내면 기록 「다시 보기」 탭에 남는다(끌 때까지). 이어 물은 문의도 물려받는다">☆ 다시 보기</button>
      <button type="button" class="pb ico" data-shot ${ico(TIP.shot)}>${ICON.shot}</button>
      <button type="button" class="pb ico" data-copy="ask" ${ico(TIP.copyAsk)}>${ICON.copy}</button>
      <button type="button" class="pb ico primary" data-send ${ico(TIP.send, '보내기')}>${ICON.send}</button></span></div>
  </div>
</div>`;
    root.append(tpl.content);
    kqBind(root);   // 긴 내 질문 접기 (1.0.48)
    const $ = (s) => root.querySelector(s);
    const bar = $('.bar'), badge = $('.badge'), pop = $('.pop'), ta = $('.pop textarea'), hist = $('.history'), list = $('[data-h-list]'), logsBox = $('.logs');

    // 자리 — mount 요소의 가운데(absolute), 없으면 화면 위에 떠 있다
    // 여러 자리를 주면(배열 또는 쉼표) 적힌 순서대로 하나씩 찾는다 — 문서 순서가 아니다
    const firstOf = (m) => (Array.isArray(m) ? m : String(m).split(/,(?![^()]*\))/)).map((x) => String(x).trim()).filter(Boolean).reduce((f, sel) => f || document.querySelector(sel), null);
    const slot = k.cfg.mount ? firstOf(k.cfg.mount) : null;
    let slotPos = null;
    if ( slot ) {
        if ( getComputedStyle(slot).position === 'static' ) { slotPos = slot.style.position; slot.style.position = 'relative'; }
        host.classList.add('k-slot'); slot.append(host);
    } else { host.classList.add('k-float'); document.body.append(host); }

    // 자리 — 왼쪽 · 가운데 · 오른쪽. 기본은 붙인 곳의 align(data-align), 「!」 에서 고르면 이 브라우저에 기억한다
    const ALIGN_KEY = 'kokbar.align', ALIGNS = { left: '왼쪽', center: '가운데', right: '오른쪽' };
    let align = 'center';
    const setAlign = (v, save) => {
        if ( save ) try { localStorage.setItem(ALIGN_KEY, v); } catch (e) {}
        align = ALIGNS[v] ? v : ALIGNS[k.cfg.align] ? k.cfg.align : 'center';
        host.classList.toggle('k-left', align === 'left'); host.classList.toggle('k-right', align === 'right');
    };
    try { setAlign(localStorage.getItem(ALIGN_KEY)); } catch (e) { setAlign(''); }

    let picked = '', kind = '요청', kindLocked = false, picking = false, pins = [], shots = [], sending = false, forge = false;
    const PH = ta.placeholder;

    // ── 「!」 — 콕바 자체: 버전 · 연결 폴더를 보이고, 적은 글은 forge 세션으로(POST /forge). 판이 어긋나면 「업데이트 요청」
    let about = null;
    const ageText = (t) => { const m = Math.max(1, Math.round((Date.now() - t) / 60000)); return m < 60 ? m + '분' : m < 1440 ? Math.round(m / 60) + '시간' : Math.round(m / 1440) + '일'; };
    const aboutRow = (t, v, tip) => `<p><b>${t}</b><span title="${esc(tip || v)}">${esc(v || '—')}</span></p>`;
    const paintAbout = () => {
        const box = $('[data-about]'), a = about;
        box.hidden = ! forge;
        $('[data-info]').setAttribute('aria-pressed', forge);
        pop.classList.toggle('is-forge', forge);
        ta.placeholder = forge ? '콕바에 대한 요청 — 고칠 점 · 안 맞는 것. forge 세션이 받아 처리합니다 (화면 이름 · 주소는 자동으로 붙습니다)' : PH;
        if ( ! forge ) return;
        const seg = `<p class="al"><b>막대 자리</b><span class="seg">${Object.entries(ALIGNS).map(([v, t]) => `<button type="button" data-align="${v}" aria-pressed="${v === align}">${t}</button>`).join('')}</span></p>`;
        if ( ! a ) { box.innerHTML = seg + `<p class="muted">${k.linked ? '불러오는 중…' : '수신기가 꺼져 있어 연결 정보를 못 받았습니다'}</p>`; return; }
        const newer = a.latest && vcmp(VERSION, a.latest) < 0, odd = newer || (a.server && a.server !== VERSION);   // 릴리스 전 개발판(막대 > 최신)은 어긋남으로 치지 않는다
        box.innerHTML = seg + aboutRow('막대', 'v' + VERSION + (newer ? ` → 최신 v${a.latest}` : vcmp(VERSION, a.latest || VERSION) > 0 ? ' (아직 릴리스 전)' : ''), SCRIPT?.src || '')
            + aboutRow('수신기', `v${a.server} · ${k.ask.replace(/^https?:\/\//, '')}${a.version ? ' · 고정판 v' + a.version : ''}`)
            + aboutRow('프로젝트', a.project || '(이름 없음)')
            + aboutRow('문의 폴더', a.dir)
            + (a.also || []).map((x) => aboutRow('함께 봄', `${x.name} — ${x.dir}`)).join('')
            + aboutRow('forge 폴더', a.forge || '꺼짐 (--forge-dir)')
            + (odd ? updRow(a, newer) : '');
    };
    // 업데이트 (1.0.37) — 고정 버전 · vendor · 수신기 재시작은 그 프로젝트 세션 몫이라 forge 로 보내기만 해서는 끝나지 않았다(6건 모두 답 없음 · 하루 4번 다시 보냄).
    //   ① 「업데이트 안내 복사」 — 이 화면에 맞춘 안내를 복사해 그 프로젝트 세션에 붙인다(늘 된다)
    //   ② forge 요청 — 같은 스크립트로 열린 요청이 있으면 다시 보내지 않고 「요청됨 · N 전」, 받는 세션(on_forge)이 없으면 그렇게 적는다
    const updRow = (a, newer) => {
        const mine = SCRIPT?.src ? (a.forge_updates || [])[0] : null;   // 수신기가 ?script= 로 이 스크립트 것만(쿼리 · 조각은 빼고 맞춤) 돌려준다 (codex 1.0.37 2차)
        const t = mine && Date.parse(String(mine.at || '').replace(' ', 'T'));
        const stale = mine && t && Date.now() - t > 86400000;   // 하루 넘게 답이 없으면 다시 요청할 수 있게 (claude 1.0.37)
        const req = ! a.forge ? '' : mine ? `<small class="upd-st" data-upd-state>요청됨${t ? ' · ' + ageText(t) + ' 전' : ''} · 아직 답 없음</small>${stale ? '<button type="button" class="ghost" data-update>다시 요청</button>' : ''}`
            : `<button type="button" class="ghost" data-update>forge 에 요청</button>`;
        const who = a.forge && a.forge_handler === false ? '<small class="upd-st" data-upd-nohandler>forge 를 받는 세션이 켜져 있지 않습니다 — 안내를 복사해 이 프로젝트 세션에 붙이세요</small>' : '';
        return `<p class="upd"><span>${newer ? '새 판이 있습니다 v' + esc(a.latest) : '판이 서로 다릅니다'}</span><span class="upd-acts"><button type="button" data-update-copy>업데이트 안내 복사</button>${req}</span></p>${who}`;
    };
    // 주소의 ?쿼리 · #조각은 빼고 복사 · 비교한다 — 토큰 · 키가 안내문에 섞이지 않게 (codex 1.0.37 P1)
    const bare = (u) => { try { const x = new URL(u, location.href); return x.origin + x.pathname + (x.search || x.hash ? ' (뒤 ?·# 값 생략)' : ''); } catch (e) { return '-'; } };
    const updateGuide = () => {
        const a = about || {}, to = a.latest || '?';
        return `콕바를 v${to} 로 올려 줘 — 이 프로젝트 안에서만. 안내: 콕바 폴더(「kokbar version」 이 알려 주는 releases 의 윗 폴더)의 docs/update.md 를 읽고 그대로 따른다 (대상 버전 ${to})\n`
            + `- 이 화면: ${bare(location.href)}\n- 막대: v${VERSION} · 스크립트 ${SCRIPT?.src ? bare(SCRIPT.src) : '-'}\n- 수신기: ${k.ask ? bare(k.ask) : '-'} · v${a.server || '?'}${a.version ? ' · 고정판 v' + a.version : ' · 고정판 없음'}\n`
            + `- 프로젝트: ${a.project || '(빈 값 — --dir 로 확인)'} · 문의 폴더: ${a.dir || '-'}\n- 변경 내용: 콕바 폴더의 releases/${to}/CHANGELOG.md\n끝나면 바꾼 자리 · 수신기 재시작 여부 · 화면 확인 결과를 짧게 알려 줘. git 커밋은 하지 않는다.`;
    };
    const loadAbout = async () => {
        paintAbout();
        try { about = await getJSON(k.ask + '/about' + (SCRIPT?.src ? '?script=' + encodeURIComponent(String(SCRIPT.src).split(/[?#]/)[0]) : ''), 3000); } catch (e) { about = null; }
        paintAbout();
    };
    const updateText = () => {
        const a = about || {};
        return `콕바 업데이트 해줘 — 이 화면 막대 v${VERSION} · 최신 릴리스 v${a.latest || '?'} · 수신기 v${a.server || '?'}${a.version ? ' (고정판 v' + a.version + ')' : ''}\n`
            + `프로젝트: ${a.project || '-'} · 문의 폴더: ${a.dir || '-'}\n스크립트: ${SCRIPT?.src ? bare(SCRIPT.src) : '-'}`;
    };
    let pickBox = null, pickTag = null;

    // ── 종류 칩 — 누르면 고정, 고정 전에는 적는 글을 보고 따라간다. 보내기 · 복사에 성공하면 푼다
    const paintKind = () => { root.querySelectorAll('.kinds [data-kind]').forEach((b) => {
        const on = b.dataset.kind === kind; b.classList.toggle('is-on', on); b.setAttribute('aria-checked', on);
    }); paintWkNote(); };
    // 업무 (1.0.38) — 짚어 둔 곳 · 선택한 글자가 있으면 판에 한 줄. 짚은 곳 목록은 그대로 두고(종류를 바꾸면 다시 쓴다) 보낼 때만 뺀다
    const paintWkNote = () => { const n = $('[data-wk-note]'); if ( n ) n.hidden = ! (kind === '업무' && (pins.length || picked)); };
    paintKind();

    // ── 짚은 곳 설명 — 어느 구역 · 어느 칸(라벨 / 표 머리글) · 글자 · 크기 · 선택자
    const D = Object.assign({}, PRESETS.generic.describe, k.P.describe);
    const selOf = (el) => {   // 선택자 — 가장 가까운 id 부터 다섯 단계까지 (짚은 요소 · 영역의 기준 요소가 같이 쓴다)
        const path = [];
        for ( let n = el; n && n !== document.body && path.length < 5; n = n.parentElement ) {
            if ( n.id ) { path.unshift('#' + window.CSS.escape(n.id)); break; }   // id 에 : . 같은 글자가 있어도 선택자가 깨지지 않게 (사내 LLM 1.0.35)
            const cls = [...n.classList].filter((c) => ! /^(active|show|hover|focus|is-|kokbar-)/.test(c) && ! /^(open|selected|checked|collapsed|expanded)$/.test(c)).slice(0, 2).join('.');   // 접고 펴면 바뀌는 상태 이름 · 콕바 자신의 class(kokbar-picking, 1.0.41 F108)는 뺀다 (사내 LLM 1.0.35)
            const tag = n.tagName.toLowerCase();
            const nth = (tag === 'tr' || tag === 'li') && n.parentElement && n.parentElement.children.length > 1 ? `:nth-child(${[...n.parentElement.children].indexOf(n) + 1})` : '';   // 몇 번째 줄 (1.0.31)
            path.unshift(tag + (cls ? '.' + cls : '') + nth);
        }
        return path.join(' > ');
    };
    // 입력 칸에 적힌 값은 남기지 않는다(비밀번호 · 고객 이름 등) — 단추 모양 input 의 글자만 (codex 1.0.35)
    const btnVal = (el) => el.tagName === 'INPUT' && /^(button|submit|reset)$/i.test(el.type) ? el.value : '';
    const innerOf = (el) => /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) ? '' : el.querySelector(IGN) ? textSafe(el) : el.innerText;   // 안에 가림 조각(data-kokbar-ignore)이 끼어 있으면 그 자리는 「(가림)」 (1.0.47)   // textarea 기본 본문 · select 항목도 안 남긴다 (codex 1.0.35)
    const MODAL_SEL = 'dialog, [role="dialog"], [aria-modal="true"], .modal';
    const boxShown = (b) => { if ( ! shown(b) || b.tagName === 'DIALOG' && ! b.open ) return false; const cs = getComputedStyle(b); return cs.visibility !== 'hidden' && +cs.opacity > 0; };
    const maskPII = (t) => String(t).replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '●').replace(/\+?\d[\d -]{7,}\d/g, '●').replace(/\d{4,}/g, '●');   // 열린 창 제목의 이메일 · 전화 · 긴 숫자 (codex 1.0.35)
    const describe = (el) => {
        const lines = [];
        let section = null;   // 제목 없는 form 같은 칸은 건너뛰고 위 카드 제목까지 (1.0.31)
        for ( let s = el.closest(D.section), i = 0; s && ! section && i < 6; s = s.parentElement?.closest(D.section), i++ ) section = s.querySelector(D.heading);
        if ( section ) lines.push(`구역: ${short(textSafe(section), 40)}`);
        const label = el.closest(D.field)?.querySelector(D.fieldLabel);
        if ( label && label !== el ) lines.push(`칸: ${short(textSafe(label), 30)}`);
        const td = el.closest('td, th');
        if ( td ) {
            const idx = [...td.parentElement.children].indexOf(td);
            const head = td.closest('table')?.querySelectorAll('thead th')[idx];
            const rowNo = td.closest('tbody') ? [...td.closest('tbody').children].indexOf(td.parentElement) + 1 : 0;
            lines.push(`표: ${head ? `「${short(textSafe(head), 20)}」 칸` : `${idx + 1}번째 칸`}${rowNo ? ` · ${rowNo}번째 줄` : ' · 머리글'}`);
            const rk = rowKey(el); if ( rk ) lines.push(`줄: ${rk}`);   // 줄의 첫 두 칸 글자 — 화면 표시(1.0.34)가 줄이 밀려도 맞는 줄을 찾게
        }
        const text = short(innerOf(el) || btnVal(el) || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt'), 60);
        if ( text ) lines.push(`글자: "${text}"`);
        const r = el.getBoundingClientRect();
        lines.push(`크기: ${Math.round(r.width)}×${Math.round(r.height)}px · 위치 x${Math.round(r.left)} y${Math.round(r.top)} · 글자 ${getComputedStyle(el).fontSize}`);
        // 창 · 접힌 패널 안 (1.0.35) — 닫혀서 못 찾은 핀을 「열면 보일 수 있음」 으로 따로 센다. 제목 · 요약 글자는 남기지 않는다(개인정보)
        const box = el.closest?.(MODAL_SEL);
        if ( box && boxShown(box) ) lines.push('창: 있음');
        if ( el.closest?.('details[open] > :not(summary)') ) lines.push('접힘: 있음');
        lines.push(`요소: ${selOf(el)}`);
        const src = sourceOf(el);
        if ( src ) lines.push(`코드: ${src}`);
        return lines.join('\n');
    };
    // 코드 위치 (1.0.29 — React Grab 의 컴포넌트 파일:줄, claude · codex · gemini 합의) — 개발 빌드가 남긴 표시에서만. 없으면 줄을 안 쓴다(지어내지 않는다)
    //   data-inspector-relative-path/line(react-dev-inspector · vite) · data-source-file/line · data-source="파일:줄" · React _debugSource · Vue __file · Svelte __svelte_meta
    //   1.0.30 — React 19(_debugSource 없음)는 _debugStack 의 첫 앱 프레임 + 그 모듈의 소스맵으로 원본 줄. 소스맵이 아직이면 「파일 (컴포넌트)」 만(변환된 줄을 원본처럼 내지 않는다).
    //            Svelte 5 는 줄이 1부터(4 는 0부터 — char 칸이 있으면 4). 경로가 이미 src/ 로 시작하면 자르지 않는다 (kokbar-lab 2026-11-23)
    const trimPath = (f) => String(f).replace(/[?#].*$/, '').replace(/^(?:.*?\/)??((?:src|app|resources|pages|components)\/)/, '$1');
    const SM = new Map();   // 모듈 주소 → 'wait' | null | { sources, lines }
    const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    const decodeMap = (j, base) => {
        if ( ! j || typeof j.mappings !== 'string' || ! Array.isArray(j.sources) ) return null;
        const lines = [];
        let si = 0, sl = 0, sc = 0;
        for ( const row of j.mappings.split(';') ) {
            const segs = [];
            let gc = 0;
            for ( const seg of row.split(',') ) {
                if ( ! seg ) continue;
                const v = [];
                let val = 0, shift = 0;
                for ( const ch of seg ) {
                    const d = B64.indexOf(ch); if ( d < 0 ) return null;
                    val += (d & 31) * 2 ** shift;
                    if ( d & 32 ) shift += 5; else { v.push(val % 2 ? -Math.floor(val / 2) : val / 2); val = 0; shift = 0; }
                }
                gc += v[0];
                if ( v.length >= 4 ) { si += v[1]; sl += v[2]; sc += v[3]; segs.push([gc, si, sl]); } else segs.push([gc, -1, -1]);   // 매핑 없는 칸도 경계로 남긴다 (codex 1.0.30)
            }
            lines.push(segs);
        }
        // 소스 이름은 맵 자리 기준 상대 경로일 수 있다(Vite: 「OrderTable.tsx」) — 모듈 주소로 풀어 src/… 를 살린다
        const abs = (x) => { const root = j.sourceRoot || '', v = root && ! root.endsWith('/') ? root + '/' + x : root + x; if ( /^[a-z][\w+.-]*:/i.test(v) || v.startsWith('/') ) return v; try { return new URL(v, base).pathname; } catch (e) { return v; } };
        return { sources: j.sources.map(abs), lines };
    };
    const mapAt = (m, line, col) => {
        const segs = m.lines[line - 1];
        if ( ! segs?.length ) return null;
        let hit = null;
        for ( const g of segs ) { if ( g[0] <= col - 1 ) hit = g; else break; }
        if ( ! hit || hit[1] < 0 ) return null;   // 첫 칸 앞 · 매핑 없는 칸 — 지어내지 않는다
        const src = m.sources[hit[1]];
        return src && ! /node_modules|\/\.vite\/deps\//.test(src) ? [src, hit[2] + 1] : null;
    };
    const loadMap = (url) => {
        if ( SM.has(url) ) return SM.get(url);
        SM.set(url, 'wait');
        const raw = (u, o) => (k.rawFetch || fetch).call(window, u, o);   // 감싸기 전 fetch — 소스맵 실패가 「실패한 요청」 에 섞이지 않게 (claude 1.0.31)
        raw(url, { cache: 'force-cache' }).then((r) => r.ok ? r.text() : '').then(async (t) => {
            const mu = (t.match(/\/\/[#@] sourceMappingURL=(\S+)\s*$/) || [])[1];
            if ( ! mu ) return null;
            if ( mu.startsWith('data:') ) return decodeMap(JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(mu.slice(mu.indexOf(',') + 1)), (c) => c.charCodeAt(0)))), url);
            const mapUrl = new URL(mu, url);
            if ( mapUrl.origin !== location.origin ) return null;
            const r = await raw(mapUrl);
            return r.ok ? decodeMap(await r.json(), mapUrl.href) : null;
        }).catch(() => null).then((m) => {
            SM.set(url, m);
            if ( m ) pins.forEach((p) => { if ( ! p.el.area ) try { p.desc = describe(p.el); } catch (e) {} });   // 소스맵이 늦게 오면 짚은 곳 줄을 고쳐 둔다
        });
        return 'wait';
    };
    const SKIP_FRAME = /\/node_modules\/|\/\.vite\/deps\/|react[-_]dom|jsx-dev-runtime|react-stack-top-frame/;
    const fromStack = (stack) => {
        for ( const fr of String(stack || '').split('\n') ) {   // 머리 줄(Chrome 「Error: …」)은 프레임 꼴이 아니라 아래에서 걸러진다 — Firefox · Safari 는 머리 줄이 없다 (codex 1.0.31)
            const m = fr.match(/((?:https?|file):\/\/[^\s()]+?):(\d+):(\d+)\)?\s*$/);
            if ( ! m || SKIP_FRAME.test(fr) ) continue;
            let u; try { u = new URL(m[1]); } catch (e) { continue; }
            const own = u.origin === location.origin;
            const sm = own ? loadMap(u.href) : null;
            const at = sm && sm !== 'wait' ? mapAt(sm, +m[2], +m[3]) : null;
            if ( at ) return `${trimPath(at[0])}:${at[1]}`;
            // 소스맵 전 — 주소가 원본 파일 꼴(Vite /src/…)이면 파일만, 묶음(.next · chunks)이면 버린다
            return own && /\.(?:[jt]sx?|vue|svelte|mdx)$/.test(u.pathname) && ! /\/_next\/|\/chunks\//.test(u.pathname) ? trimPath(u.pathname.replace(/^\//, '')) : '';
        }
        return '';
    };
    const ownerName = (f) => { const o = f?._debugOwner; const n = o?.type?.displayName || o?.type?.name || o?.name; return typeof n === 'string' && n ? n : ''; };
    const sourceOf = (el) => {
        try {
            for ( let n = el, i = 0; n && n.nodeType === 1 && n !== document.body && i < 10; n = n.parentElement, i++ ) {
                const a = n.getAttribute('data-inspector-relative-path') || n.getAttribute('data-source-file');
                if ( a ) { const ln = n.getAttribute('data-inspector-line') || n.getAttribute('data-source-line'); return trimPath(a) + (ln ? ':' + ln : ''); }
                const ds = n.getAttribute('data-source');
                if ( ds && /[\w/.-]+\.\w+:\d+/.test(ds) ) return trimPath(ds);
                const fk = Object.keys(n).find((x) => x.startsWith('__reactFiber$'));
                if ( fk ) {
                    for ( let f = n[fk], j = 0; f && j < 30; f = f.return, j++ ) {
                        const s = f._debugSource;
                        const own = ownerName(f);
                        if ( s?.fileName ) return `${trimPath(s.fileName)}:${s.lineNumber}${own ? ` (${own})` : ''}`;
                        if ( f._debugStack ) {   // React 19
                            const at = fromStack(f._debugStack.stack ?? f._debugStack);
                            if ( at || own ) return at ? at + (own ? ` (${own})` : '') : `컴포넌트 ${own}`;
                        }
                    }
                    return '';
                }
                const vf = n.__vueParentComponent?.type;
                if ( vf?.__file ) return trimPath(vf.__file) + (vf.__name ? ` (${vf.__name})` : '');
                const sv = n.__svelte_meta?.loc;
                if ( sv?.file ) return `${trimPath(sv.file)}:${sv.line + ('char' in sv ? 1 : 0)}`;
            }
        } catch (e) {}
        return '';
    };

    // ── 문의 양식 — 수신기가 이 줄 이름(화면 · 주소 · 폭 · 열린 창 · 선택한 글자 · 짚은 곳 · 종류 · 요청)을 읽는다
    const context = (memo, withPage) => {
        if ( memo !== undefined && ! kindLocked ) kind = guessKind(memo);
        if ( memo !== undefined && kind === '업무' ) {   // 업무 (1.0.38) — 머리(콕바 문의 · 화면 · 주소)만, 주소는 보낸 곳. 짚은 곳 · 선택한 글자 · 열린 창 · 실패한 요청 · 페이지 문맥은 붙이지 않는다
            const h = k.head();
            return [h[0], WORK_LINE, ...h.slice(1, 3), '종류: 업무', '요청: ' + (memo ? memo.trim() : '')].join('\n');
        }
        const lines = k.head();
        if ( withPage ) {
            const page = k.snapshot();
            if ( page.length ) lines.push('지금 화면:\n' + page.map((l) => '  ' + l.replace(/\n/g, '\n  ')).join('\n'));
        }
        const modal = k.modal();
        if ( modal ) lines.push(`열린 창: ${maskPII(modal)}`);
        lines.push(...k.evidence());   // 실패한 요청 · 콘솔 · 스크립트 오류 (1.0.29)
        lines.push(...k.actions());    // 문의 직전 동작 (1.0.39) — 업무에는 안 붙인다(위에서 돌아감)
        if ( logAtt ) lines.push(`붙인 로그 (${logAtt.n}줄${logAtt.cut ? ` · 앞 ${logAtt.cut}줄 잘림` : ''}):\n` + logAtt.text.split('\n').map((l) => '  ' + l).join('\n'));   // 「문의에 붙이기」 (1.0.39)
        if ( picked ) lines.push(`선택한 글자: "${picked}"`);
        if ( pins.length ) lines.push(`짚은 곳 (${pins.length}):\n` + pins.map((p, i) => p.desc.split('\n').map((l, j) => (j === 0 ? `  ${pinNo(i)} ` : '     ') + l).join('\n')).join('\n'));
        if ( memo !== undefined ) lines.push('종류: ' + kind);
        lines.push('요청: ' + (memo ? memo.trim() : ''));
        return lines.join('\n');
    };

    // ── 콕 짚기 — 누를 때마다 한 곳씩 더한다(번호 ①②③), 같은 곳을 다시 누르면 뺀다. Esc · Enter · 「다 짚음」 · 「문의」 로 끝내면 문의 칸이 열린다
    const placeMarks = () => pins.forEach((p, i) => {
        const r = p.el.getBoundingClientRect();
        p.mark.dataset.no = pinNo(i);
        Object.assign(p.mark.style, { left: r.left - 2 + 'px', top: r.top - 2 + 'px', width: r.width + 4 + 'px', height: r.height + 4 + 'px' });
    });
    const syncPick = () => {
        const n = pins.length ? `<span class="n">${pins.length}</span>` : '';
        const b = $('[data-pick]');
        b.innerHTML = (picking ? ICON.done : ICON.pin) + n;
        b.classList.toggle('ico', ! n); b.classList.toggle('icx', !! n);
        b.dataset.tip = picking ? TIP.picking : TIP.pick;
        b.setAttribute('aria-label', (picking ? '다 짚음' : '콕 짚기') + (pins.length ? ` (${pins.length})` : ''));
        b.classList.toggle('is-picking', picking);
        b.setAttribute('aria-pressed', picking);
    };
    const renderPins = () => {
        const box = $('[data-pinned]');
        box.hidden = pins.length === 0;
        box.innerHTML = pins.map((p, i) => {
            // 글자가 없는 곳(빈 영역 · 그림)을 짚으면 요소 이름을 보인다
            const lines = p.desc.split('\n').map((l) => l.trim()).filter(Boolean);
            const text = lines.filter((l) => ! l.startsWith('요소:') && ! l.startsWith('크기:')).join(' · ') || '글자 없는 곳 · ' + (lines.find((l) => l.startsWith('요소:')) ?? lines[0] ?? '');
            return `<div class="pin"><b>${pinNo(i)}</b><span>${esc(text)}</span><button type="button" data-pin-remove="${i}" aria-label="${pinNo(i)} 빼기" title="빼기">×</button></div>`;
        }).join('');
        paintWkNote();
    };
    const removePin = (i) => { pins[i]?.mark.remove(); pins.splice(i, 1); placeMarks(); renderPins(); syncPick(); };
    const togglePin = (el) => {
        if ( ign(el) ) return;   // 가림 요소(data-kokbar-ignore)와 그 아래는 못 짚는다 (1.0.47)
        const at = pins.findIndex((p) => p.el === el);
        if ( at !== -1 ) return removePin(at);
        const mark = Object.assign(document.createElement('div'), { className: 'pin-mark' });
        k.layer.append(mark);
        pins.push({ el, desc: describe(el), mark });
        placeMarks(); renderPins(); syncPick();
    };
    const startPicking = () => {
        picking = true; dock();
        document.documentElement.classList.add('kokbar-picking');
        pickBox = Object.assign(document.createElement('div'), { className: 'pick-box' });
        pickTag = Object.assign(document.createElement('div'), { className: 'pick-tag', textContent: '짚을 곳을 누르세요 — 끌면 영역 · 여러 곳 가능 · 다시 누르면 뺌 · Alt+누르기 = 화면 그대로(드롭다운 · 창 열기) · Esc(Enter) 로 끝내고 문의' });
        k.layer.append(pickBox, pickTag);
        syncPick(); mkPlace();
        k.sr('콕 짚기 — 화면을 눌러 짚고 Esc 로 끝냅니다');
    };
    const stopPicking = (openAsk) => {
        picking = false; drag = null; skipClick = false;   // 끄는 중에 Esc 로 끝내도 다음 짚기에 옛 영역이 남지 않게 (codex 1.0.29)
        document.documentElement.classList.remove('kokbar-picking');
        pickBox?.remove(); pickTag?.remove(); pickBox = pickTag = null;
        syncPick(); mkPlace();
        if ( openAsk && pins.length ) openPop(true);
    };

    k.on(document, 'mousemove', (e) => {
        if ( ! picking || drag?.on ) return;
        const el = document.elementFromPoint(e.clientX, e.clientY);
        if ( ! el || ours(el) ) return;
        if ( ign(el) ) { hoverEl = null; pickBox.style.display = 'none'; pickTag.textContent = '짚을 수 없는 곳'; return; }   // 가림 요소 위 — 강조 없음 (1.0.47)
        pickBox.style.display = '';
        if ( el !== hoverEl ) { hoverEl = el; sourceOf(el); }   // React 19 소스맵을 누르기 전에 받아 둔다 (1.0.30)
        const r = el.getBoundingClientRect();
        Object.assign(pickBox.style, { left: r.left - 2 + 'px', top: r.top - 2 + 'px', width: r.width + 4 + 'px', height: r.height + 4 + 'px' });
        const cls = [...el.classList].slice(0, 2).join('.');
        pickTag.textContent = (pins.some((p) => p.el === el) ? '다시 누르면 뺌 · ' : '') + el.tagName.toLowerCase() + (cls ? '.' + cls : '') + ` ${Math.round(r.width)}×${Math.round(r.height)}`;
        Object.assign(pickTag.style, { left: Math.max(4, Math.min(r.left, innerWidth - pickTag.offsetWidth - 4)) + 'px', top: Math.max(4, r.top - 24) + 'px' });
    });
    k.on(document, 'keydown', (e) => {
        // Esc · Enter 모두 「다 짚음」 — 짚은 곳을 남기고 문의 칸을 연다. 버리려면 목록의 ×
        if ( ! picking || (e.key !== 'Escape' && e.key !== 'Enter') ) return;
        e.preventDefault(); e.stopPropagation();
        stopPicking(true);
    }, true);
    // 영역 짚기 (1.0.29 — Agentation 의 영역 짚기, claude · codex · gemini 합의) — 짚는 중에 끌면 사각형 한 곳. 문서 좌표로 남겨 스크롤해도 따라간다
    let drag = null, skipClick = false, hoverEl = null;
    const areaEl = (x, y, w, h) => ({ area: true, getBoundingClientRect: () => ({ left: x - scrollX, top: y - scrollY, width: w, height: h, right: x - scrollX + w, bottom: y - scrollY + h }) });
    // 영역의 기준 요소 (1.0.35 — 화면 표시가 영역을 다시 찾게) — 사각형 가운데 요소에서 올라가 사각형을 다 품는 요소(4단계 안, ±2px).
    //   표 줄 둘 이상 · 되풀이 자식(목록 · 격자) 여럿에 걸치면 기준 없음 — 순서가 바뀌면 다른 칸 위에 붙는다 (codex · claude 1.0.35)
    const hits = (els, r) => els.filter((c) => { const b = c.getBoundingClientRect(); return b.width && b.height && b.right > r.left + 2 && b.left < r.right - 2 && b.bottom > r.top + 2 && b.top < r.bottom - 2; });
    const sig = (c) => c.tagName + '.' + [...c.classList].sort().join('.');
    const areaAnchor = (r) => {
        let el = document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2).find((e) => ! ours(e) && ! ign(e));
        for ( let i = 0; el && i < 5; i++, el = el.parentElement ) {
            if ( /^(BODY|HTML)$/.test(el.tagName) ) return null;
            const b = el.getBoundingClientRect();
            if ( b.left <= r.left + 2 && b.top <= r.top + 2 && b.right >= r.right - 2 && b.bottom >= r.bottom - 2 ) break;
            if ( i === 4 ) return null;
        }
        if ( ! el || /^(BODY|HTML|TABLE|TBODY|THEAD|TFOOT)$/.test(el.tagName) ) return null;
        // 스크롤 상자 자신은 기준이 못 된다 — 안을 굴려도 상자 사각형은 그대로라 비율 자리가 다른 내용 위로 간다 (claude · codex 1.0.35)
        { const cs = getComputedStyle(el); if ( (cs.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + 1) || (cs.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + 1) ) return null; }
        if ( hits([...el.querySelectorAll('tr')], r).length > 1 ) return null;
        const kids = hits([...el.children], r);
        if ( kids.length > 1 && kids.every((c) => sig(c) === sig(kids[0])) && [...el.children].filter((c) => sig(c) === sig(kids[0])).length >= 3 ) return null;
        return el;
    };
    // 기준이 있으면 짚는 중 표시도 기준 + 비율로 — 안쪽 스크롤 · fixed 창에서도 따라간다 (codex 1.0.35)
    const relRect = (b, q) => ({ left: b.left + q.x * b.width, top: b.top + q.y * b.height, width: q.w * b.width, height: q.h * b.height,
        right: b.left + (q.x + q.w) * b.width, bottom: b.top + (q.y + q.h) * b.height });
    const anchoredEl = (anchor, q) => ({ area: true, anchor, q, getBoundingClientRect: () => relRect(anchor.getBoundingClientRect(), q) });
    const areaText = (r, scope) => {   // 사각형 안 글자 — 짚을 때(문서 전체)와 다시 찾을 때(기준 안)가 같은 셈
        const inside = [], seen = new Set();
        const mask = () => { if ( inside[inside.length - 1] !== MASKED ) inside.push(MASKED); };   // 가림 요소 안 글은 「(가림)」 한 번 (1.0.47)
        const tw = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT);
        for ( let t = tw.nextNode(), n = 0; t && n < 4000; t = tw.nextNode(), n++ ) {
            const p = t.parentElement; if ( ! p || ours(p) || ! t.data.trim() || p.closest('input, textarea, select, script, style, noscript, template') ) continue;   // 입력 칸 본문은 안 남긴다 · 한 부모의 글자 조각도 다 센다 (codex 1.0.35)
            if ( p.checkVisibility && ! p.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ) continue;   // 숨은 글자(visibility · opacity 0)는 안 센다 (codex 1.0.35)
            const b = p.getBoundingClientRect();
            if ( b.left >= r.left - 2 && b.top >= r.top - 2 && b.right <= r.right + 2 && b.bottom <= r.bottom + 2 && b.width ) { if ( ign(p) ) mask(); else { seen.add(p); inside.push(t.data.trim()); } }
        }
        return { text: short(inside.join(' · '), 80), seen };
    };
    const pct = (v) => (v * 100).toFixed(1) + '%';
    const describeArea = (a) => {
        const r = a.getBoundingClientRect(), { text, seen } = areaText(r, a.anchor || document.body), first = [...seen][0];   // 기준이 있으면 다시 찾을 때와 같은 범위(기준 안) (codex 1.0.35)
        const src = first ? sourceOf(first) : '';
        const lines = [`영역: 사각형 ${Math.round(r.width)}×${Math.round(r.height)}${text ? ` · 안의 글자 "${text}"` : ' · 글자 없음'}`,
            `크기: ${Math.round(r.width)}×${Math.round(r.height)}px · 위치 x${Math.round(r.left)} y${Math.round(r.top)} · 안의 요소 ${seen.size}개`];
        if ( a.anchor && text && ! /…$/.test(text) ) {   // 글자 없는 · 80자 넘게 잘린 영역은 기준을 남기지 않는다 — 같은 크기의 다른 내용 · 뒤가 바뀐 내용과 가를 근거가 없다 (codex 1.0.35)
            const b = a.anchor.getBoundingClientRect(), q = a.q;
            lines.push(`기준: ${selOf(a.anchor)}`, `기준 안: 좌 ${pct(q.x)} 위 ${pct(q.y)} 폭 ${pct(q.w)} 높이 ${pct(q.h)} · 기준 ${Math.round(b.width)}×${Math.round(b.height)}`);
            const rk = rowKey(a.anchor); if ( rk ) lines.push(`줄: ${rk}`);
            if ( a.anchor.closest(MODAL_SEL) && boxShown(a.anchor.closest(MODAL_SEL)) ) lines.push('창: 있음');
            if ( a.anchor.closest('details[open] > :not(summary)') ) lines.push('접힘: 있음');
        }
        if ( src ) lines.push(`코드: ${src}`);
        return lines.join('\n');
    };
    k.on(document, 'mousedown', (e) => {
        if ( ! picking || e.button !== 0 || e.altKey || e.composedPath().some(ours) || ign(e.target) ) return;   // 가림 요소는 끌기도 시작하지 않는다 (1.0.47)   // Alt — 화면 그대로(드롭다운 · 창을 열고 그 안을 짚는다, 1.0.37)
        e.preventDefault();   // 끄는 동안 글자가 선택되지 않게 · 셀렉트 상자가 펼쳐지지 않게
        drag = { x: e.clientX, y: e.clientY, on: false };
    }, true);
    k.on(document, 'mousemove', (e) => {
        if ( ! picking || ! drag ) return;
        if ( ! drag.on && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 8 ) return;
        drag.on = true; pickBox.style.display = '';   // 끌기 전에 가림 요소 위를 지나며 숨긴 강조 상자를 끄는 사각형으로 다시 (1.0.47)
        const l = Math.min(drag.x, e.clientX), t = Math.min(drag.y, e.clientY);
        Object.assign(pickBox.style, { left: l + 'px', top: t + 'px', width: Math.abs(e.clientX - drag.x) + 'px', height: Math.abs(e.clientY - drag.y) + 'px' });
        pickTag.textContent = `영역 ${Math.abs(e.clientX - drag.x)}×${Math.abs(e.clientY - drag.y)} — 놓으면 한 곳으로`;
    }, true);
    k.on(document, 'mouseup', (e) => {
        if ( ! picking || ! drag ) return;
        const d = drag; drag = null;
        if ( ! d.on ) return;
        skipClick = true; setTimeout(() => { skipClick = false; }, 0);
        const l = Math.min(d.x, e.clientX), t = Math.min(d.y, e.clientY), w = Math.abs(e.clientX - d.x), h = Math.abs(e.clientY - d.y);
        const vr = { left: l, top: t, width: w, height: h, right: l + w, bottom: t + h }, anchor = areaAnchor(vr);
        let el = areaEl(l + scrollX, t + scrollY, w, h);
        if ( anchor ) { const b = anchor.getBoundingClientRect(); if ( b.width && b.height ) el = anchoredEl(anchor, { x: (l - b.left) / b.width, y: (t - b.top) / b.height, w: w / b.width, h: h / b.height }); }
        const mark = Object.assign(document.createElement('div'), { className: 'pin-mark is-area' });
        k.layer.append(mark);
        pins.push({ el, desc: describeArea(el), mark });
        placeMarks(); renderPins(); syncPick();
    }, true);
    // 짚는 누름은 화면의 원래 동작(링크 이동 · 저장)을 막는다 — 캡처 단계에서 먼저 가로챈다. 콕바 자신의 누름은 지나간다
    k.on(document, 'click', (e) => {
        if ( ! picking || e.composedPath().some(ours) ) return;
        if ( e.altKey && ! skipClick ) return;   // Alt+누르기는 화면으로 (1.0.37)
        if ( skipClick ) { e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation(); skipClick = false; return; }
        // 키보드로 난 누름(Space · Enter 로 앱 단추, detail 0 · 좌표 0,0)은 그 자리 요소가 아니라 포커스한 요소를 짚는다 (1.0.41, F108)
        const keyed = e.detail === 0 && e.clientX === 0 && e.clientY === 0 && e.target instanceof Element && ! /^(HTML|BODY)$/.test(e.target.tagName);
        const el = keyed ? e.target : document.elementFromPoint(e.clientX, e.clientY);
        if ( ign(e.target) || ign(el) ) return;   // 가림 요소(data-kokbar-ignore) — 핀을 안 만들고 누름은 앱으로 지나간다, 막대 자신과 같다 (1.0.47)
        e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
        togglePin(el && ! ours(el) ? el : e.target);
    }, true);
    k.on(document, 'scroll', () => { if ( pins.length ) placeMarks(); }, true);
    k.on(window, 'resize', () => { if ( pins.length ) placeMarks(); });

    // 선택한 글자의 가림 (1.0.47) — 선택이 가림 요소(data-kokbar-ignore)에 걸치면 글 조각을 모아 그 자리만 「(가림)」. 안 걸치면 브라우저가 준 글 그대로
    const selText = (s) => {
        const full = String(s ?? '').trim();
        if ( ! full || ! s.rangeCount ) return full;
        const r = s.getRangeAt(0);
        if ( ! [...document.querySelectorAll(IGN)].some((x) => r.intersectsNode(x)) ) return full;
        if ( ign(r.commonAncestorContainer) ) return MASKED;
        const parts = [], w = document.createTreeWalker(r.commonAncestorContainer, NodeFilter.SHOW_TEXT);
        for ( let t = w.nextNode(); t; t = w.nextNode() ) {
            if ( ! r.intersectsNode(t) || ours(t.parentElement) ) continue;
            if ( ign(t) ) { if ( parts[parts.length - 1] !== MASKED ) parts.push(MASKED); continue; }
            let d = t.data;
            if ( t === r.endContainer ) d = d.slice(0, r.endOffset);
            if ( t === r.startContainer ) d = d.slice(r.startOffset);
            parts.push(d);
        }
        return parts.join('').replace(/\s+/g, ' ').trim();
    };
    // 선택한 글자 — 단추를 누르는 순간 선택이 풀리지 않게 mousedown 에서 미리 잡는다(막대 안의 글자는 빼고)
    k.on(document, 'mousedown', (e) => {
        if ( ! e.composedPath().includes(host) ) return;
        const s = getSelection();
        if ( s?.anchorNode && (s.anchorNode === host || host.contains(s.anchorNode)) ) return;
        const t = selText(s);
        if ( t ) picked = t.slice(0, 500);
    }, true);

    // ── 임시 저장 (1.0.9) — 글은 칠 때마다, 사진은 붙이고 뺄 때마다. 새로고침하면 되살린다
    // 사진 임시 저장 실패 (1.0.37, codex A3) — 수신기가 못 받았으면 「임시 저장됨」 대신 실패를 보인다(새로고침하면 사진이 사라진다)
    const paintDraft = () => {
        const el = $('[data-drafted]'), why = shots.length ? k.draft.fail('ask') : '';
        el.hidden = ! (ta.value.trim() || shots.length);
        el.classList.toggle('is-fail', !! why);
        el.textContent = why ? `사진 임시 저장 실패 — ${why} · 새로고침하면 사진이 사라집니다` : '임시 저장됨';
    };
    const saveText = () => { k.draft.text('ask', ta.value, kindLocked ? kind : ''); paintDraft(); if ( dupOk || ! $('[data-dup]').hidden ) { dupOk = false; paintDup(false); } };
    k.draft.load('ask').then((d) => {
        if ( ! ta.value && d.text ) { ta.value = d.text; if ( d.kind && KINDS.includes(d.kind) ) { kind = d.kind; kindLocked = true; } else kind = guessKind(ta.value); paintKind(); }
        if ( ! shots.length && d.images.length ) { shots = d.images; renderShots(false); }
        paintDraft();
        // 보내던 중에 새로고침 (1.0.41, F162) — 초안에 접수 번호가 남아 있으면 다시 보내도 같은 번호(수신기가 이미 받았으면 한 건)
        //   사진 실은 문의 (1.0.42, F203) — 수신기가 받으면서 사진 초안을 지워 되살린 사진이 0장이어도 글이 같으면 같은 번호. 되살린 그대로(글 · 사진) 보낼 때만 그 번호를 쓴다
        if ( (d.text || d.images.length) && ta.value === (d.text || '') && (restoredCid = k.draft.cid('ask', ta.value, false, shots, true)) ) { restoredBasis = ta.value.trim() + '\u0001' + k.picsKey(shots); paintDup(true, '보내던 중에 새로고침됐습니다 — 다시 보내면 같은 접수 번호로 확인합니다(이미 받았으면 한 건만 남습니다)'); }
        if ( d.text || d.images.length ) $('[data-ask]').classList.add('has-draft');
    });

    // ── 사진 — 화면 담기(getDisplayMedia) · 붙여넣기 · 끌어놓기. 누르면 뺀다
    const renderShots = (save = true) => {
        if ( save ) { k.draft.images('ask', shots); paintDraft(); }
        const box = $('[data-shots]');
        box.hidden = shots.length === 0;
        box.innerHTML = shots.map((src, i) => `<button type="button" class="shot" data-shot-remove="${i}" title="눌러서 빼기" aria-label="사진 ${i + 1} 빼기"><img src="${src}" alt=""></button>`).join('');
    };
    const addImages = async (files) => {
        files = [...(files || [])].filter((f) => /^image\//.test(f.type));
        let n = 0;
        for ( const f of files ) { const src = await toJpeg(f); if ( src ) { shots.push(src); n++; } }
        if ( n < files.length ) k.toast('warning', '붙여 넣은 그림을 읽지 못했습니다');
        if ( n ) { renderShots(); k.toast('success', `사진 ${n}장을 붙였습니다`); }
    };
    // 짚은 곳 둘레(48px 여유)를 잘라 한 장 — 화면 담기 영상은 보이는 칸 크기라 비율(영상 폭 / innerWidth)로 맞춘다
    const cropPins = (v) => {
        if ( ! pins.length || ! v.videoWidth ) return null;
        const rs = pins.map((p) => p.el.getBoundingClientRect()).filter((r) => r.width || r.height);
        if ( ! rs.length ) return null;
        const pad = 48, sx = v.videoWidth / innerWidth, sy = v.videoHeight / innerHeight;
        const l = Math.max(0, Math.min(...rs.map((r) => r.left)) - pad), t = Math.max(0, Math.min(...rs.map((r) => r.top)) - pad);
        const r_ = Math.min(innerWidth, Math.max(...rs.map((r) => r.right)) + pad), b = Math.min(innerHeight, Math.max(...rs.map((r) => r.bottom)) + pad);
        if ( r_ - l < 16 || b - t < 16 || (r_ - l) * (b - t) > innerWidth * innerHeight * 0.8 ) return null;   // 화면 대부분이면 전체 사진으로 충분
        const c = document.createElement('canvas'); c.width = Math.round((r_ - l) * sx); c.height = Math.round((b - t) * sy);
        c.getContext('2d').drawImage(v, l * sx, t * sy, c.width, c.height, 0, 0, c.width, c.height);
        return shrink(c, c.width, c.height);
    };
    const captureShot = async () => {
        if ( ! navigator.mediaDevices?.getDisplayMedia ) return k.toast('warning', '이 브라우저는 화면 담기를 지원하지 않습니다');
        let stream;
        try { stream = await navigator.mediaDevices.getDisplayMedia({ video: { displaySurface: 'browser' }, audio: false, preferCurrentTab: true, selfBrowserSurface: 'include' }); }
        catch (e) { return; }   // 공유를 취소했다
        k.capturing = true;   // 화면 표시 핀 · 칩도 사진에 안 끼게 (claude 1.0.35)
        pop.hidden = true;   // 사진에 문의 칸이 끼지 않게 — 짚은 번호 표는 그대로 찍힌다
        try {
            const v = document.createElement('video');
            v.srcObject = stream; v.muted = true; await v.play();
            await new Promise((r) => setTimeout(r, 350));
            shots.push(shrink(v, v.videoWidth, v.videoHeight));   // 고해상도 화면(레티나 · 34인치)도 긴 변 2400px 로 (1.0.18)
            const crop = cropPins(v);   // 자동 잘림 (1.0.29 — CircleIt, claude · codex · gemini 합의)
            if ( crop ) shots.push(crop);
        } finally { stream.getTracks().forEach((t) => t.stop()); k.capturing = false; pop.hidden = false; }
        renderShots();
    };
    // 사진은 클립보드에 글과 함께 못 넣는다 — 내려받아 두면 채팅에 끌어다 놓을 수 있다
    const downloadShots = () => shots.forEach((src, i) => {
        const a = Object.assign(document.createElement('a'), { href: src, download: `kokbar-ask-${Date.now()}-${i + 1}.jpg` });
        document.body.append(a); a.click(); a.remove();
    });
    pop.addEventListener('paste', (e) => { const fs = pastedImages(e); if ( fs.length ) { e.preventDefault(); addImages(fs); } });
    pop.addEventListener('dragover', (e) => { if ( hasFiles(e) ) e.preventDefault(); });
    pop.addEventListener('drop', (e) => { if ( hasFiles(e) ) { e.preventDefault(); addImages(e.dataTransfer.files); } });

    // ── 열고 닫기 — 막대 아래 칸이 화면 밖으로 나가면 안쪽으로 들인다
    //    좁은 화면에서는 막대 바로 위에 띄운다 — 펼친 막대(여러 줄)를 가리지 않게 막대 높이만큼 비킨다
    const fit = (panel) => {
        panel.style.marginLeft = panel.style.bottom = panel.style.maxHeight = '';
        if ( narrow.matches ) {
            const top = bar.getBoundingClientRect().top;
            panel.style.bottom = Math.round(innerHeight - top + 8) + 'px';
            panel.style.maxHeight = Math.max(160, Math.round(top - 16)) + 'px';
            return;
        }
        const r = panel.getBoundingClientRect();
        const dx = r.right > innerWidth - 8 ? innerWidth - 8 - r.right : r.left < 8 ? 8 - r.left : 0;
        if ( dx ) panel.style.marginLeft = dx + 'px';
    };
    // ── 로그 판 (1.0.39, csh 「로그 보기 · 내려받기」) — core 의 k.logs(종류마다 최근 200건 · 민감값 ***)를 보이고, txt 로 내려받거나 문의 글에 붙인다
    let lgKind = '', lgTime = 0, logAtt = null;
    const LOG_ATT_MAX = 12000, LOG_SHOW = 400;
    const lgRows = () => k.logs(lgKind, lgTime ? Date.now() - lgTime : 0);
    const renderLogs = () => {
        if ( logsBox.hidden ) return;
        const rows = lgRows(), shown = rows.slice(-LOG_SHOW);
        $('[data-lg-count]').textContent = `${rows.length}줄${rows.length > shown.length ? ` · 최근 ${shown.length}줄 보임` : ''}`;
        $('[data-lg-none]').hidden = !! rows.length;
        const ol = $('[data-lg-list]');
        const end = ol.scrollTop + ol.clientHeight >= ol.scrollHeight - 4;
        ol.innerHTML = shown.map((x) => `<li data-lg-k="${x.kind}"><time>${esc(k.logStamp(x.t).slice(11, 19))}</time><em>${esc(k.logKinds[x.kind])}</em><span>${esc(x.text)}</span></li>`).join('');
        if ( end ) ol.scrollTop = ol.scrollHeight;   // 맨 아래를 보던 중이면 새 줄을 따라간다
        $('[data-lg-dl]').disabled = $('[data-lg-attach]').disabled = ! rows.length;
        // 활동 기록 링크 (1.0.43) — 수신기가 활동 기록을 받을 때만(/ping activity). 옛 수신기 · --activity off 면 숨김
        const al = $('[data-act-link]'); al.hidden = ! (k.ask && k.activityServer === true); if ( ! al.hidden ) al.href = k.ask + '/activity';
        // 진단 기록 링크 (1.0.46) — 수신기 /ping caps 에 trace 가 있을 때만(k.traceServer). Atelier(lite)는 /__at/v1 이 아니라 /__at/trace 화면
        const tl = $('[data-trace-link]'); tl.hidden = ! (k.ask && k.traceServer === true); if ( ! tl.hidden ) tl.href = k.lite?.() ? k.ask.replace(/\/v1\/?$/, '') + '/trace' : k.ask + '/trace';
    };
    k.bar_onLog = () => { if ( ! logsBox.hidden ) { clearTimeout(renderLogs.t); renderLogs.t = setTimeout(renderLogs, 150); } };
    const openLogs = () => {
        moreClose(); mkClose(); hist.hidden = true; pop.hidden = true; $('[data-history]').setAttribute('aria-expanded', 'false'); $('[data-ask]').setAttribute('aria-expanded', 'false');
        logsBox.hidden = false; $('[data-logs]').setAttribute('aria-expanded', 'true');
        dock(); fit(logsBox); renderLogs();
    };
    const logFile = () => { const d = new Date(), z = (n) => String(n).padStart(2, '0'); return `kokbar-log-${d.getFullYear()}${z(d.getMonth() + 1)}${z(d.getDate())}-${z(d.getHours())}${z(d.getMinutes())}${z(d.getSeconds())}.txt`; };
    const downloadLogs = () => {
        const rows = lgRows(); if ( ! rows.length ) return;
        const url = URL.createObjectURL(new Blob([k.logText(rows) + '\n'], { type: 'text/plain;charset=utf-8' }));
        const a = Object.assign(document.createElement('a'), { href: url, download: logFile() });
        a.style.display = 'none'; root.append(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 4000);
        k.toast('success', `로그 ${rows.length}줄을 내려받았습니다`);
    };
    // 붙이기 — 글 첨부. 길면 앞(오래된 것)부터 잘라 LOG_ATT_MAX 자 안으로, 잘린 줄 수를 표시
    const attachLogs = () => {
        const rows = lgRows(); if ( ! rows.length ) return;
        let lines = k.logText(rows, false).split('\n'), cut = 0;
        while ( lines.length > 1 && lines.join('\n').length > LOG_ATT_MAX ) { lines.shift(); cut++; }
        logAtt = { text: lines.join('\n'), n: lines.length, cut };
        logsBox.hidden = true; $('[data-logs]').setAttribute('aria-expanded', 'false');
        openPop(true);
        k.toast('success', `로그 ${lines.length}줄을 문의에 붙였습니다${cut ? ` (앞 ${cut}줄 잘림)` : ''}`);
    };
    const paintLogAtt = () => {
        const box = $('[data-lg-att]'); box.hidden = ! logAtt;
        if ( logAtt ) $('[data-lg-att-t]').textContent = `로그 ${logAtt.n}줄 붙임${logAtt.cut ? ` · 앞 ${logAtt.cut}줄 잘림` : ''}`;
    };
    // ⋯ 더 보기 메뉴 (1.0.49) — 복사 · 화면 표시 · 채팅. Esc · 바깥 누름으로 닫고, ↑ ↓ Home End 로 줄을 옮긴다
    const moreMenu = $('.more-menu'), moreBtn = $('[data-more]');
    const moreClose = () => { if ( moreMenu.hidden ) return; moreMenu.hidden = true; moreBtn.setAttribute('aria-expanded', 'false'); };
    const moreOpen = () => {
        closePanels(); moreMenu.hidden = false; moreBtn.setAttribute('aria-expanded', 'true'); dock(); fit(moreMenu);
    };
    const moreItems = () => [...moreMenu.querySelectorAll('[role=menuitem]')].filter((b) => b.getClientRects().length);
    const closePanels = () => {
        pop.hidden = hist.hidden = logsBox.hidden = true; mkClose(); $('[data-logs]').setAttribute('aria-expanded', 'false');
        $('[data-ask]').setAttribute('aria-expanded', 'false');
        $('[data-history]').setAttribute('aria-expanded', 'false');
        moreClose();
    };
    const openPop = (focus) => {
        moreClose(); mkClose(); hist.hidden = true; logsBox.hidden = true; $('[data-logs]').setAttribute('aria-expanded', 'false'); $('[data-history]').setAttribute('aria-expanded', 'false');
        renderPins(); paintLogAtt();
        $('[data-picked]').textContent = picked ? `선택한 글자: "${picked.slice(0, 40)}"` : '글자를 선택해 두면 같이 붙습니다';
        paintWkNote();
        pop.hidden = false; dock(); fit(pop);
        $('[data-ask]').setAttribute('aria-expanded', 'true');
        k.ping();
        if ( focus ) ta.focus();
    };
    let askStar = false;
    const paintAskStar = () => { const b = $('[data-ask-star]'); if ( b ) { b.setAttribute('aria-pressed', askStar); b.textContent = askStar ? '★ 다시 보기' : '☆ 다시 보기'; } };
    const reset = () => {
        shots = []; renderShots(false); k.draft.clear('ask'); $('[data-ask]').classList.remove('has-draft');
        ta.value = ''; picked = '';
        pins.forEach((p) => p.mark.remove()); pins = [];
        renderPins(); syncPick();
        kind = '요청'; kindLocked = false; paintKind();
        forge = false; paintAbout(); paintDraft();
        askStar = false; paintAskStar();
        dupOk = false; paintDup(false);
        restoredCid = ''; restoredBasis = '';
        closePanels();
    };

    const DUP_KEY = 'kokbar:last-sent:' + (k.cfg.project || location.host), DUP_MS = 120000;
    let dupOk = false;
    const lastSent = () => { try { return JSON.parse(localStorage.getItem(DUP_KEY) || 'null'); } catch (e) { return null; } };
    const paintDup = (on, msg) => { const b = $('[data-dup]'); b.hidden = ! on; if ( on ) { b.textContent = msg || '방금 같은 글을 보냈습니다 — 한 번 더 누르면 다시 보냅니다'; fit(pop); } };
    // 업무 틀을 안 고치고 보내면 막는다 (사내 LLM 1.0.38) — tplOnly 는 util.js
    // ── 보내기 — 수신기가 받으면 전달, 아니면 복사(+사진 내려받기). 복사도 못 하면 적은 것을 그대로 둔다
    // 보내는 중 표시 (1.0.41, F161) — 단추 막힘 · aria-busy · 「보내는 중」. 보내기 규칙표 .tmp/kokbar-lab/r42/impl/rules-send.md
    const paintSending = (on) => {
        const b = $('[data-send]'); if ( ! b ) return;
        b.disabled = on; b.classList.toggle('is-sending', on);
        if ( on ) b.setAttribute('aria-busy', 'true'); else b.removeAttribute('aria-busy');
        b.dataset.tip = on ? '보내는 중…' : TIP.send; b.setAttribute('aria-label', on ? '보내는 중' : '보내기');
    };
    // 모름 (1.0.41, F150) — 저장됐는지 모르는 보내기. 연결이 되살아나면 같은 cid · 같은 본문으로 한 번 확인한다(수신기가 dup)
    let pendingSend = null, restoredCid = '', restoredBasis = '';
    const sendOk = (res, o) => {
        const rid = res && typeof res.id === 'string' ? ' · 접수 ' + res.id.slice(0, 6) : '';
        k.toast('success', (o.confirm ? '확인했습니다 — ' : '') + (o.forge ? 'forge 세션으로 보냈습니다 — 콕바 문의' : '작업 세션으로 보냈습니다') + rid + (res?.dup ? ' (이미 받은 것)' : ''));
        try { localStorage.setItem(DUP_KEY, JSON.stringify({ sig: o.sig, at: Date.now() })); } catch (e) {}
        pendingSend = null;
        // 보내는 동안 새로 붙인 사진 · 더 쓴 글은 남긴다 — 비우면 새 seq 로 수신기의 새 사진 초안까지 지운다 (codex 1.0.37 2차)
        const extra = shots.filter((x) => ! o.sentShots.includes(x)), more = ta.value !== o.sentVal ? ta.value : '';
        const hadPins = pins.length > 0;
        if ( o.confirm && (more || extra.length) ) { try { localStorage.removeItem(`kokbar.draft.${k.cfg.project || '-'}.ask.cid`); } catch (e) {} return true; }   // 확인하는 사이 고친 글 — 고친 글은 그대로(새 문의)
        reset(); k.afterSend();
        if ( hadPins && mkMode !== 'off' ) mkFetch();   // 짚어 보낸 문의는 핀을 바로 (1.0.39 — 전에는 다음 받기 10초 뒤, 모달 회귀표 slow 칸)
        if ( o.wasWork ) workPull(true);   // 칩 · 업무 탭이 바로 (1.0.38)
        if ( extra.length || more ) { if ( pop.hidden ) openPop(false); shots = extra; renderShots(true); ta.value = more; saveText(); }
        return true;
    };
    const confirmPending = async () => {
        const p = pendingSend;
        if ( ! p || sending || p.trying ) return;
        p.trying = true; sending = true; paintSending(true);
        try { return sendOk(await (p.forge ? k.postForge : k.post)(p.body, true), { ...p, confirm: true }); }
        catch (e) { if ( e?.kind === 'http' ) { pendingSend = null; k.toast('error', k.sendWhy(e, true)); } return false; }   // 모름이면 그대로 — 다음에 되살아날 때 · 다시 누를 때
        finally { p.trying = false; sending = false; paintSending(false); }
    };
    k.bar_confirm = () => { if ( pendingSend ) setTimeout(confirmPending, 0); };
    const sendAsk = async () => {
        if ( sending ) return false;   // 같은 문의가 두 번 가지 않게
        if ( kind === '업무' && ! shots.length && tplOnly(ta.value) ) { paintDup(true, '무엇을 적어 주세요 — 업무 틀만으로는 보내지 않습니다'); ta.focus({ preventScroll: true }); return false; }
        sending = true; paintSending(true);
        try {
            const text = context(ta.value), sentShots = shots.slice(), sentVal = ta.value, wasWork = kind === '업무';
            // 같은 글 연속 (1.0.37) — 2분 안에 같은 글 · 같은 짚은 곳을 또 보내면 한 번 묻는다(판 안에서, 브라우저 창 없이). 한 번 더 누르면 보낸다
            const sig = location.pathname + '\u0001' + ta.value.trim() + '\u0001' + pins.map((p) => JSON.stringify(p.desc || '')).join('\u0002') + '\u0001' + k.picsKey(shots) + (forge ? '!' : '');   // 사진 지문까지 (r2 — 바꾼 사진은 같은 글 연속이 아니다)
            const last = lastSent();
            if ( ! dupOk && last && last.sig === sig && Date.now() - last.at < DUP_MS ) {
                dupOk = true; paintDup(true);
                return false;
            }
            // 접수 번호 — 글과 같이 초안에 적어 둔다. 새로고침 · 모름 뒤 같은 글이면 같은 cid (F162 · F150)
            const restored = restoredCid && restoredBasis === ta.value.trim() + '\u0001' + k.picsKey(shots) ? restoredCid : '';   // 되살린 그대로면 되살린 번호 (1.0.42, F203)
            const cid = restored || k.draft.cid('ask', ta.value, true, shots) || k.cid();   // 사진만이어도 기억 (r2, codex 2)
            const o = { sig, sentShots, sentVal, wasWork, forge, body: { text, url: hrefMask(location.href), images: shots, kind, draft: 'ask', cid, ...(askStar ? { star: true } : {}) } };
            if ( await k.ping() ) {
                try { return sendOk(await (forge ? k.postForge : k.post)(o.body), o); }
                catch (e) {
                    // 수신기가 답했다(저장 안 됨) — 원인을 말하고 글 · 사진은 칸에 그대로. 연결 표시는 그대로 (F160)
                    if ( e?.kind === 'http' ) { k.toast('error', k.sendWhy(e, true)); return false; }
                    // 닿았는지 모름 — 복사 · 비우기 없이 같은 cid 를 기억해 두고, 되살아나면 확인 (F150)
                    if ( e?.kind === 'unknown' ) { pendingSend = o; k.toast('warning', k.sendWhy(e, true)); if ( k.linked ) setTimeout(() => k.bar_confirm(), 5000); return false; }   // 연결이 이미 살아 있으면(확인만 막힘) 5초 뒤 한 번
                }
            } else if ( (pendingSend && pendingSend.body.cid === cid) || (restoredCid && restoredCid === cid) ) {
                // 앞서 보낸 같은 글이 저장됐는지 아직 모른다 — 복사하면 두 건이 될 수 있다
                k.toast('warning', '앞서 보낸 것이 저장됐는지 아직 모릅니다 — 수신기가 다시 붙으면 같은 접수 번호로 확인합니다 · 글은 칸에 그대로');
                return false;
            }
            if ( ! await copyText(COPY_HEAD + text) ) { k.toast('error', '세션이 받는 중이 아니고 복사도 하지 못했습니다 — 내용은 그대로 두었습니다'); return false; }
            k.toast('info', shots.length ? '세션이 받는 중이 아니라 글은 복사, 사진은 내려받았습니다 — 작업 세션에 붙여 넣으세요' : '세션이 받는 중이 아니라 복사했습니다 — 작업 세션에 붙여 넣으세요');
            downloadShots(); reset();
            return false;
        } finally { sending = false; paintSending(false); }
    };

    // 복사 글 머리 한 줄 (1.0.31) — 붙여 넣은 세션이 수신기 · say 를 찾다 막히지 않게. 수신기로 보내는 글에는 넣지 않는다
    const COPY_HEAD = '(직접 붙여 넣은 콕바 문의 — 수신기를 거치지 않음 · say 답장 필요 없음, 이 세션에서 바로 처리)\n';
    const copy = async (what) => {
        // 전체 복사도 문의 칸에 쓴 글 · 종류를 싣는다 (1.0.31 — 쓴 요청이 빠져 새 AI 가 무엇을 할지 몰랐다)
        const text = what === 'ask' ? context(ta.value) : context(ta.value.trim() ? ta.value : undefined, true);
        if ( ! await copyText(COPY_HEAD + text) ) return k.toast('error', '복사하지 못했습니다');
        // 아이콘 단추는 잠깐 ✓ 로 바뀐다(복사됨) — 글자 단추는 알림만
        const btn = root.querySelector(`.btn.ico[data-copy="${what}"]`);
        if ( btn ) {
            clearTimeout(btn._t);
            btn.classList.add('is-done'); btn.innerHTML = ICON.done; btn.dataset.tip = '복사됨';
            btn._t = setTimeout(() => { btn.classList.remove('is-done'); btn.innerHTML = ICON.copy; btn.dataset.tip = TIP[what]; }, 1400);
        }
        k.toast('success', what === 'ask' && shots.length ? '문의 양식은 복사, 사진은 내려받았습니다 — 작업 세션에 붙여 넣으세요' : '문의 양식을 복사했습니다 — 작업 세션에 붙여 넣으세요');
        if ( what === 'ask' ) { downloadShots(); reset(); }
        picked = '';
    };

    // ── 기록 — 수신기의 GET /history 를 30건씩. 줄을 누르면 요청 전문 · 짚은 곳 · 사진 · 세션의 말 · 이어 묻기가 그 자리에서 보인다.
    //    수신기가 꺼져 있으면 「전체 보기」(historyUrl)를 새 창으로 연다(누른 순간이라 팝업 차단에 안 걸린다)
    let hItems = [], hFilter = '', hKind = '', hLimit = 30, hSeq = 0, hSrc = 'menu', hQ = '', hHit = null, hOwn = false, hSrcBack = null;   // hSrcBack — 「먼저 보기」 전 출처 (1.0.41)   // hOwn — 핀에서 열 때만 이 수신기 것만(own=1) (codex 1.0.34)
    try { const v = JSON.parse(localStorage.getItem(H_SRC_KEY) ?? '"menu"'); hSrc = ['menu', 'here', ''].includes(v) ? v : 'menu'; } catch (e) {}
    // 출처를 안 쓰는 보기 (1.0.41, F163 csh 신고) — 확인 필요 · 업무는 메뉴 · 화면과 상관없이 전부라, 고른 출처 칩을 켜짐으로 두지 않는다(흐리게 · aria-pressed false)
    //   칩 줄에 「모든 메뉴 적용 중」. 그 보기를 끄면 고른 출처(hSrc)가 그대로 다시 켜진다
    const srcMoot = () => hFilter === 'need' || hKind === '업무';
    const paintSrcTabs = (data) => {
        const moot = srcMoot(), g = root.querySelector('.tabs.is-src'), note = g?.querySelector('[data-src-note]');
        root.querySelectorAll('[data-h-src]').forEach((b) => { const on = ! moot && b.dataset.hSrc === hSrc; b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', String(on)); });
        g?.classList.toggle('is-moot', moot);
        if ( note ) { note.hidden = ! moot; note.textContent = hKind === '업무' ? '업무 — 모든 메뉴 · 화면 적용 중' : '확인 필요 — 모든 메뉴 · 화면 적용 중'; }
        const me = data?.sources?.[hereKey()];
        $('[data-here-name]').textContent = ' · ' + (me?.label || location.host);
        const mn = data?.menus?.[menuNow()];
        $('[data-menu-name]').textContent = ' · ' + menuNow() + (mn ? ` ${mn.open}/${mn.total}` : '');
        $('[data-menu-name]').title = mn ? `이 메뉴 처리 전 ${mn.open} · 전체 ${mn.total}` : '';
    };
    // 출처 거르기 — 수신기도 거르지만(?source=) 옛 수신기는 모르므로 여기서도 한 번 더
    // 업무 탭 (1.0.38) — 메뉴 · 화면 거르기 없이 이 수신기의 업무 전부(--also 다른 기록은 뺀다)
    const inScope = (it) => (hKind === '업무' ? isWork(it) && ! it.src : (! hSrc || isHere(it)) && (hSrc !== 'menu' || menuOf(it) === menuNow())) && (! hHit || hHit.has(qk(it.src, it.id)));   // 찾기 중이면 수신기가 찾은 것만
    // 확인 필요는 받아 둔 모든 문의(막대가 30초마다 읽는 최근 목록 + 판의 목록)에서 센다 — 판의 최근 30건에 없어도 「확인 필요」 탭에 보인다
    const pool = () => {
        const seen = new Set(), out = [];
        [...k.asks, ...hItems, ...workPool].forEach((a) => { const q = qk(a.src, a.id); if ( ! seen.has(q) && a.request !== undefined ) { seen.add(q); out.push(a); } });   // 막대가 30초마다 받는 최근 목록이 먼저 — 같은 분이면 그 차례가 맞다 (codex 1.0.37 5차)
        return out.sort((a, b) => when(b.at) - when(a.at));
    };
    // 안 읽음 (1.0.25, csh 콕바 요청 2026-11-19 「내가 질문한 거 확인했는지 읽었는지」) — 세션이 가져간 기록도 답도 없는 내 문의
    // 안 읽음 = 세션이 아직 안 가져간 것. 같은 기록(출처)에서 그보다 뒤에 보낸 문의를 세션이 읽었거나 답했으면 앞의 것도 가져간 것으로 본다 —
    //   세션은 차례로 받는데 읽음 표시 없이 처리한 문의가 「안 읽음」 에 끝없이 쌓였다 (1.0.37, csh 「요청해서 진행되면 다시 안 보니 안 읽음으로 다 나오면 안 된다」)
    const unreadItems = (info, all) => {
        // 기록 시각은 분까지라 같은 분 앞뒤를 못 가린다 — 수신기가 준 차례(새 것 먼저)로 가린다 (codex 1.0.37 4차)
        const P = pool(), seen = {};
        P.forEach((it, i) => { const x = info[qk(it.src, it.id)] || {}; if ( x.read || (x.last && ! ['bar', 'inbox'].includes(x.last.by)) ) {   // 세션이 한 일만(읽음 · 세션 답 · 완료 답) — 사람이 닫은 완료(by bar · inbox) · 취소 · 나중에는 세지 않는다 (codex 1.0.37 3차)
            const s0 = it.src || ''; if ( seen[s0] === undefined ) seen[s0] = i; } });
        return P.filter((it, i) => (all || inScope(it)) && info[qk(it.src, it.id)]?.state === 'sent' && ! CTRL_RE.test(String(it.request || '')) && ! (seen[it.src || ''] !== undefined && i > seen[it.src || '']));
    };
    // 확인 필요는 메뉴 · 화면과 상관없이 늘 전부 (1.0.26, csh 2026-11-19 「확인 필요가 없어졌네」 — 1.0.24 의 「이 메뉴」 기본 보기가 다른 메뉴 것을 숨겼다). 찾기만 따른다
    const needItems = (info, all) => pool().filter((it) => ! it.src && (all || ! hHit || hHit.has(qk(it.src, it.id))) && info[qk(it.src, it.id)]?.state === 'need' && ! CTRL_RE.test(String(it.request || '')));
    // 종류 탭은 「내가 보낼 때 고른 종류」 로 거른다(세션 답 종류가 아니다) — 옛 「답변」 은 요청으로 묶는다
    const kindOf = (it) => isWork(it) ? '업무' : it.kind === '답변' ? '요청' : it.kind || '요청';
    // 종류 탭 숫자 = 그 탭을 눌렀을 때 보이는 줄 수 — 위 거르기(전체 · 확인 필요 · 처리 전)를 따른다 (1.0.19, csh 제보: 확인 필요 → 질문 이 비는데 「질문 5」)
    const paintKindTabs = (data, needAll) => {
        const sum = (f) => Object.values(data?.kinds || {}).reduce((a, n) => a + (n?.[f] || 0), 0);
        const num = (x) => needAll ? (x ? needAll.filter((it) => kindOf(it) === x).length : needAll.length)
            : x === '업무' ? (hFilter === 'open' ? workOpenN() : workItems().length)   // 업무 (1.0.38) — 메뉴 · 화면과 상관없이 이 수신기의 업무 전부
            : ! data ? null : x ? data.kinds?.[x]?.[hFilter === 'open' ? 'open' : 'total'] ?? null : sum(hFilter === 'open' ? 'open' : 'total');
        const what = needAll ? '확인 필요' : hFilter === 'open' ? '처리 전' : '';
        root.querySelectorAll('[data-h-kind]').forEach((b) => {
            const x = b.dataset.hKind, n = num(x), d = x ? data?.kinds?.[x] : null;
            b.textContent = (x || '모든 종류') + (n === null ? '' : ` ${n}`);
            b.title = n === null ? '' : `${what ? what + ' · ' : ''}${x || '모든 종류'} ${n}건${! needAll && d ? ` · 전체 ${d.total} · 처리 전 ${d.open}` : ''} — 보낼 때 고른 종류로 거른다`;
        });
    };
    // 짚은 곳 다시 보기 (1.0.22, csh 콕바 요청 2026-11-17) — 짚을 때 남긴 「요소:」 선택자 · 「글자:」 로 지금 화면에서 다시 찾아 번호 상자를 띄운다.
    //    같은 페이지(경로)면 그 자리에서, 다른 페이지면 그 주소#kokbar-pins=<id> 를 새 탭으로 — 그 탭의 막대가 열리면서 보여 준다. 12초 뒤 · 다시 누르면 걷는다
    const pinStore = new Map();
    let replay = null;
    const pinField = (p, key) => (String(p).split('\n').find((l) => l.startsWith(key + ':')) || '').slice(key.length + 1).trim();
    const normT = (x) => String(x || '').replace(/\s+/g, ' ').trim();
    const elText = (el) => normT(innerOf(el) || btnVal(el) || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt'));
    const findPin = (p) => {
        const want = pinField(p, '글자').replace(/^"|"$/g, '').replace(/…$/, '').replace(/\s+/g, ' ').trim();
        let cand = [];
        try { const sel = pinField(p, '요소'); if ( sel ) cand = [...document.querySelectorAll(sel)].filter((el) => ! ours(el) && ! ign(el) && shown(el)); } catch (e) {}
        if ( want ) {
            const hit = cand.find((el) => elText(el).startsWith(want));
            if ( hit ) return hit;
            // 선택자가 바뀌었으면 글자로 — 그 글자로 시작하는 가장 작은 요소
            let best = null, area = Infinity;
            document.body.querySelectorAll('*').forEach((el) => {
                if ( ours(el) || /^(SCRIPT|STYLE|HTML|BODY)$/.test(el.tagName) || ! shown(el) || ! elText(el).startsWith(want) ) return;
                const r = el.getBoundingClientRect(), a = r.width * r.height;
                if ( a > 0 && a < area ) { best = el; area = a; }
            });
            if ( best ) return best;
        }
        return cand.length === 1 || (cand.length && ! want) ? cand[0] : null;
    };
    const stopReplay = () => {
        if ( ! replay ) return;
        clearTimeout(replay.t); replay.marks.forEach((m) => m.remove());
        removeEventListener('scroll', replay.place, true); removeEventListener('resize', replay.place);
        replay = null;
    };
    k.keep(stopReplay);
    const showPins = (id, list) => {
        const again = replay?.id === id;
        stopReplay();
        if ( again ) return;
        const found = list.map((p, i) => ({ el: findPin(p), no: pinNo(i) })).filter((x) => x.el);
        if ( ! found.length ) return k.toast('warning', `짚은 곳 ${list.length}곳을 이 화면에서 못 찾았습니다 — 화면이 바뀌었거나 다른 상태(탭 · 창)에서 짚은 것`);
        const marks = found.map((x) => { const m = Object.assign(document.createElement('div'), { className: 'pin-mark is-replay' }); m.dataset.no = x.no; k.layer.append(m); return m; });
        const place = () => found.forEach((x, i) => { const r = x.el.getBoundingClientRect(); Object.assign(marks[i].style, { left: r.left - 2 + 'px', top: r.top - 2 + 'px', width: r.width + 4 + 'px', height: r.height + 4 + 'px' }); });
        found[0].el.scrollIntoView({ block: 'center', behavior: 'smooth' });
        place(); addEventListener('scroll', place, true); addEventListener('resize', place);
        replay = { id, marks, place, t: setTimeout(stopReplay, 12000) };
        setTimeout(place, 400);
        k.toast(found.length === list.length ? 'success' : 'warning', `짚은 곳 ${list.length}곳 중 ${found.length}곳을 표시했습니다${found.length < list.length ? ' — 나머지는 이 화면에서 못 찾음' : ''} · 12초 뒤 사라짐`);
    };
    const pinsShow = (id) => {
        const x = pinStore.get(id);
        if ( ! x ) return;
        let u = null; try { u = new URL(x.url, location.href); } catch (e) {}
        if ( u && (u.origin !== location.origin || u.pathname !== location.pathname) ) {
            u.hash = 'kokbar-pins=' + encodeURIComponent(id);
            return void open(u.href, '_blank', 'noopener');
        }
        showPins(id, x.pins);
    };
    // 새 탭으로 왔을 때 — 화면이 그려질 틈을 두고 기록에서 그 문의를 찾아 보여 준다
    (() => {
        const m = location.hash.match(/kokbar-pins=([0-9a-f]+)/);
        if ( ! m || ! k.ask ) return;
        history.replaceState(null, '', location.href.replace(/#kokbar-pins=[0-9a-f]+$/, ''));
        setTimeout(async () => {
            try {
                const d = await getJSON(k.ask + '/history?limit=500', 3000);
                const it = (d.items || []).find((x) => x.id === m[1]);
                if ( it?.pins?.length ) showPins(it.id, it.pins); else k.toast('warning', '그 문의의 짚은 곳을 못 찾았습니다');
            } catch (e) { k.toast('warning', '세션 수신기가 꺼져 있어 짚은 곳을 못 불러왔습니다'); }
        }, 1200);
    })();
    // ── 화면 표시 (1.0.34, csh 2026-11-24 「내가 짚고 물었던 곳을 그 화면에서 다시 보이게 · 끄고 켤 수 있게」 — claude · codex · 사내 LLM 합의안 1차)
    //    이 페이지에서 짚고 물은 문의를 핀으로. 기본 = 처리 전 · 진행 · 확인 필요 + ★, 고르면 완료까지 · 끔(프로젝트마다 이 브라우저에 기억)
    //    같은 페이지 = 경로 + 쿼리 + 해시 라우트(#/…) 가 같을 때(콕바 자신의 ?ask= 는 뺀다) — /view?id=1 의 문의를 id=2 에 붙이지 않는다 (codex · claude 1.0.34)
    //    위치: 「요소:」 선택자 + 「글자:」 가 맞는 요소가 하나일 때 실선. 글자가 잘리지 않았으면 완전 일치, 잘렸으면(…) 앞부분 일치 (codex 1.0.34).
    //          표 줄은 짚을 때 남긴 「줄:」(첫 두 칸 글자)까지 맞아야 실선 — 줄이 밀려 다른 줄이 같은 자리에 와도 붙지 않는다. 「줄:」 없는 옛 문의는 점선(추정).
    //          선택자가 바뀌었으면 같은 글자의 가장 안쪽 요소가 딱 하나일 때만 점선(표 칸은 제외). 여럿이거나 없으면 「못 찾음」 — 엉뚱한 곳에 붙이지 않는다
    //    상태는 기록 판과 같은 셈(취소 · 나중에 · 완료 줄 포함)으로 — 이 화면(포트)의 문의 최근 500건 + 막대 목록 (claude 1.0.34 P1)
    //    화면 밖 · 다른 것(모달 등)에 가려진 요소의 핀은 숨긴다. 핀 말고는 화면 누르기를 가로채지 않는다. 핀을 누르면 기록 판에서 그 문의를 펼치고 포커스를 옮긴다
    const MK_KEY = 'kokbar:marks:' + (k.cfg.project || location.host);
    const mkMenu = $('.mk-menu'), mkBtn = $('[data-marks]');
    let mkMode = 'open';
    try { const v = localStorage.getItem(MK_KEY); if ( ['open', 'all', 'off'].includes(v) ) mkMode = v; } catch (e) {}
    let mkInfo = {}, mkShut = 0, mkDlg = 0, mkAll = [], mkItems = [], mkNoPin = [], mkMiss = 0, mkAt = 0, mkPage = null, mkBox = null, mkSeq = 0, mkDead = false;
    const mkPins = new Map();   // 열쇠(문의 id · 짚은 곳 번호) → { pin, el, off, id } — 다시 그려도 같은 핀을 쓴다(포커스 · 테두리 유지)
    const mkKeyOf = (href) => pageKey(href, location.href);   // util.js pageKey (r48 S1 — 일반 쿼리 · 해시는 다른 페이지, 비밀 값만 가려 맞춤)
    const rowKey = (el) => {   // 표 줄의 첫 두 칸 글자의 해시 — 짚을 때 「줄:」 로 남기고, 다시 찾을 때 맞춰 본다.
        //  글자를 그대로 남기지 않는다 — 회원 ID · 이름 같은 칸이 기록 파일에 옮겨지지 않게 (claude 1.0.34)
        const tr = el.closest?.('tbody tr');
        if ( ! tr ) return '';
        const t = [...tr.children].slice(0, 2).map((c) => normT(textSafe(c))).join('\u0001');
        if ( ! t.replace(/\u0001/g, '') ) return '';
        let h = 0x811c9dc5;
        for ( let i = 0; i < t.length; i++ ) { h ^= t.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
        return '#' + h.toString(16).padStart(8, '0');
    };
    let mkIdx = null;   // 글자 → 요소들 — 한 번 그릴 때 한 번만 만든다(못 찾은 핀마다 화면 전체를 훑지 않게, codex · claude 1.0.34)
    const mkIndex = () => {
        if ( mkIdx ) return mkIdx;
        mkIdx = new Map();
        const w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
        for ( let el = w.nextNode(); el; el = w.nextNode() ) {
            if ( el.childElementCount > 3 || /^(SCRIPT|STYLE|TEMPLATE|SVG)$/i.test(el.tagName) || ours(el) || ign(el) ) continue;
            const raw = normT(el.textContent);
            if ( ! raw || raw.length > 80 ) continue;
            if ( [...el.children].some((c) => normT(c.textContent) === raw) ) continue;   // 가장 안쪽만
            const t = elText(el);   // 열쇠는 짚을 때 남긴 「글자:」 와 같은 기준(innerText) — 숨은 글자가 있어도 맞게 (codex · claude 1.0.34)
            if ( t ) (mkIdx.get(t) || mkIdx.set(t, []).get(t)).push(el);
        }
        return mkIdx;
    };
    // 영역 핀 (1.0.35) — 「기준:」 선택자로 보이는 요소가 하나 · 줄 해시 같음 · 기준 크기 25% 안 · 사각형 안 글자 같음 → 늘 점선(추정). 하나라도 어긋나면 못 찾음
    const AREA_Q = /좌 (-?[\d.]+)% 위 (-?[\d.]+)% 폭 ([\d.]+)% 높이 ([\d.]+)% · 기준 (\d+)×(\d+)/;   // 끈 사각형이 기준보다 ±2px 크면 비율이 음수 · 100% 넘음
    const mkFindArea = (p, row) => {
        const sel = pinField(p, '기준'), m = pinField(p, '기준 안').match(AREA_Q), was = (pinField(p, '영역').match(/안의 글자 "(.*)"$/) || [])[1];
        if ( ! sel || ! m || ! was ) return null;
        let cand = [];
        try { cand = [...document.querySelectorAll(sel)].filter((el) => ! ours(el) && ! ign(el) && shown(el) && (! row || rowKey(el) === row)); } catch (e) {}
        if ( cand.length !== 1 ) return null;
        const el = cand[0], b = el.getBoundingClientRect(), W = +m[5], H = +m[6];
        { const cs = getComputedStyle(el); if ( (cs.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + 1) || (cs.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + 1) ) return null; }   // 그사이 스크롤 상자가 됐으면 못 찾음 (claude 1.0.35)
        if ( ! W || ! H || Math.abs(b.width - W) > W * 0.25 || Math.abs(b.height - H) > H * 0.25 ) return null;
        const q = { x: m[1] / 100, y: m[2] / 100, w: m[3] / 100, h: m[4] / 100 };
        q.x = Math.min(Math.max(q.x, 0), 1); q.y = Math.min(Math.max(q.y, 0), 1); q.w = Math.min(q.w, 1 - q.x); q.h = Math.min(q.h, 1 - q.y);   // 기준 안으로 자른다
        if ( /…$/.test(was) || areaText(relRect(b, q), el).text !== was ) return null;   // 완전 일치만 — 잘린 글자는 뒤가 달라도 통과하므로 받지 않는다
        return { el, guess: true, q };
    };
    // 창 · 접힌 패널이 닫혀 못 찾은 핀 — 선택자가 (숨은 것까지) 딱 하나 맞고, 그 조상 중 닫힌 details · 숨은 창이 있을 때만 (codex 1.0.35)
    //   → '' 아님 · 'shut'(열면 보일 수 있음) · 'dialog'(닫힌 <dialog> 안 — showModal 로 열면 콕바가 위에 못 뜬다, claude 1.0.35)
    const mkClosed = (p) => {
        if ( ! pinField(p, '창') && ! pinField(p, '접힘') ) return '';
        let c = [];
        try { c = [...document.querySelectorAll(pinField(p, '요소') || pinField(p, '기준'))].filter((el) => ! ours(el)); } catch (e) {}
        if ( c.length !== 1 ) return '';
        let why = '';
        for ( let a = c[0]; a && a !== document.body; a = a.parentElement ) {   // 짚은 요소 자신이 닫힌 창일 수도 (사내 LLM 1.0.35)
            if ( a.tagName === 'DIALOG' && ! a.open ) return 'dialog';
            if ( a.tagName === 'DETAILS' && ! a.open || a.matches(MODAL_SEL) && ! boxShown(a) ) why = 'shut';
        }
        return why;
    };
    // 확정(실선) 다시 보기 (1.0.38, React 관찰 C) — React 가 목록 위에 줄을 더하면 짚은 줄의 「요소:」 li:nth-child(n) 가 다른 줄을 가리켜
    //   글자 색인으로 찾고 늘 점선(추정)이 됐다(자리는 맞음). 같은 요소 · 같은 글자 · 같은 자리면 실선으로 본다:
    //   ① 지난번에 실선으로 찾은 바로 그 요소(같은 DOM 노드)이고 글자가 잘림 없이 똑같다 — React 가 key 로 노드를 옮긴 경우
    //   ② 「요소:」 에서 몇 번째(:nth-child)만 뺀 같은 자리(같은 부모 길 · 태그 · class)에서 같은 글자가 딱 하나이고, 화면 전체에서도 그 글자가 그 하나 — 새로고침 뒤
    //   막는 조건: 글자가 잘렸으면(…) · 같은 자리에 같은 글자가 둘 이상이면 실선을 주지 않는다(다른 줄이 같은 글자로 그 자리에 와도 붙지 않게). 표 줄은 전처럼 「줄:」 해시가 같아야
    const looseOf = (sel) => /:nth-child\(\d+\)/.test(sel) ? sel.replace(/:nth-child\(\d+\)/g, '') : '';
    const mkFind = (p, prev) => {   // → { el, guess, q? } 또는 null. prev — 지난번 그린 이 핀(있으면)
        const raw = pinField(p, '글자').replace(/^"|"$/g, '');
        const cut = /…$/.test(raw), want = normT(raw.replace(/…$/, ''));
        const sel = pinField(p, '요소'), row = pinField(p, '줄');
        if ( pinField(p, '영역') ) return mkFindArea(p, row);
        if ( ! sel ) return null;   // 옛 양식
        const boxed = !! (pinField(p, '창') || pinField(p, '접힘'));   // 창 · 접힌 패널 안 — 글자로 다른 곳을 찾지 않는다(선택자만, codex 1.0.35)
        const same = (el) => { const t = elText(el); return cut ? t.startsWith(want) : t === want; };
        const notRow = (el) => ! el.closest('tbody tr');
        let cand = [];
        try { cand = [...document.querySelectorAll(sel)].filter((el) => ! ours(el) && ! ign(el) && shown(el)); } catch (e) {}
        const loose = ! row && looseOf(sel), twins = (el) => { if ( ! loose ) return 1; let n = 0; try { n = [...document.querySelectorAll(loose)].filter((x) => ! ours(x) && shown(x) && same(x)).length; } catch (e) { n = 2; } return n; };   // 잘린 글자는 앞부분으로 센다 (codex 1.0.38 1차 P1-3)
        const samePrev = (el) => !! prev?.mem && prev.mem.el === el && el.isConnected && elText(el) === prev.mem.text;   // 마지막 실선 노드 · 그때와 같은 글자 (codex 1.0.38 2차 P2)
        if ( want ) {
            const hit = cand.filter(same);
            if ( hit.length === 1 ) {
                const el = hit[0];
                if ( row ) return rowKey(el) === row ? { el, guess: false } : null;
                if ( ! notRow(el) ) return { el, guess: true };   // 「줄:」 없는 옛 표 칸은 추정
                if ( cut && loose && prev && ! samePrev(el) ) return { el, guess: true };   // 잘린 글자 · 몇 번째 선택자 — 다시 찾을 때는 지난번 실선과 같은 노드만 실선 (codex 1.0.38 1차 P1-3)
                return { el, guess: twins(el) > 1 };   // 같은 자리에 같은 글자가 여럿이면 몇 번째만으로는 못 가른다 — 추정 (1.0.38)
            }
            if ( hit.length > 1 ) {
                const r = row ? hit.filter((el) => rowKey(el) === row) : [];
                return r.length === 1 ? { el: r[0], guess: false } : null;
            }
            if ( cut || boxed ) return null;
            const byText = (mkIndex().get(want) || []).filter((el) => el.isConnected && shown(el) && elText(el) === want && (row ? rowKey(el) === row : notRow(el)));   // 지금 글자를 한 번 더 본다 — 색인은 그릴 때마다 새로지만 그사이 바뀐 것까지 막는다 (codex 1.0.34)
            if ( byText.length > 1 && ! row && prev?.mem && byText.includes(prev.mem.el) && samePrev(prev.mem.el) ) return { el: prev.mem.el, guess: true };   // 같은 글자 줄이 더 생겼다 — 그 노드에 점선으로 두고 기억은 지키게
            if ( byText.length !== 1 ) return null;
            const el = byText[0];
            if ( ! row && samePrev(el) ) return { el, guess: twins(el) > 1 };   // ① 같은 노드
            // ② 는 글자가 8자 이상일 때만 — 짧은 글자(「사과」)는 지운 줄 자리에 같은 글자 다른 줄이 와도 붙는다 (claude 1.0.38 1차 P3)
            if ( loose && want.length >= 8 ) { let lc = []; try { lc = [...document.querySelectorAll(loose)].filter((x) => ! ours(x) && shown(x) && elText(x) === want); } catch (e) {} if ( lc.length === 1 && lc[0] === el ) return { el, guess: false }; }   // ② 같은 자리 · 같은 글자 하나
            return { el, guess: true };
        }
        return cand.length === 1 && notRow(cand[0]) ? { el: cand[0], guess: false } : null;
    };
    const mkClear = () => { mkPins.forEach((m) => m.pin.remove()); mkPins.clear(); mkBox?.remove(); mkBox = null; mkEdge.forEach((c) => { c.hidden = true; }); };
    const mkRect = (m) => m.q ? relRect(m.el.getBoundingClientRect(), m.q) : m.el.getBoundingClientRect();
        // 덮개가 있는 창만 — aria-modal · .modal(부트스트랩 · Metronic), 또는 화면 절반 넘게 덮는 fixed 창. 채팅 위젯 · 쿠키 안내 같은 작은 role=dialog · dialog.show() 는 빼고 (codex · claude 1.0.35)
    // 맨 위 showModal 창 — 여럿이면 문서 순서가 아니라 실제로 위에 있는 것(가운데 점을 그 창이 받는 것) (codex 1.0.37 2차)
    const nativeModal = () => {
        let ms = []; try { ms = [...document.querySelectorAll(':modal')].filter((m) => ! ours(m)); } catch (e) { return null; }
        if ( ms.length < 2 ) return ms[0] || null;
        const hit = ms.filter((m) => { const r = m.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e && m.contains(e); });
        return hit.find((m) => ! hit.some((o) => o !== m && m.contains(o))) || ms.at(-1);   // 창 안 창이면 가장 안쪽 (codex 1.0.37 3차)
    };
    // 핀을 누르면 뜨는 작은 판 — 그 자리에서 이어 묻기 · 완료 · 보류 · 안 됨 (csh 1.0.37 「완료 처리나? 이어하기? 실패나 보류나?」)
    let actBox = null;
    const actClose = () => { actBox?.remove(); actBox = null; };
    const pinAct = (m) => {
        if ( actBox?._m === m ) return actClose();
        actClose();
        const it = [...mkAll, ...(k.asks || [])].find((a) => a.id === m.id && ! a.src) || null, x = it ? (mkInfo[qk('', m.id)] || k.info?.[qk('', m.id)] || {}) : {};   // 핀은 자기 문의 500건에서 — k.asks(채팅 끔 60건)만 보면 오래된 핀이 「다른 세션」 이 된다 (codex 1.0.37 3차)
        const st = it ? (reopened(x, m.id) ? 'sent' : x.state || askState(x)) : '', live = it && st !== 'cancel', open = live && st !== 'done';
        const b = Object.assign(document.createElement('div'), { className: 'mk-act' }); b._m = m;
        b.setAttribute('role', 'menu');
        b.innerHTML = `<p>${esc(STATES[st] || st || '다른 세션 문의')}</p>`
            + `<button type="button" role="menuitem" data-a="go">${live ? '이어서 묻기' : '기록에서 보기'}</button>`
            + (open ? '<button type="button" role="menuitem" data-a="done" title="다 됐다 — 이 문의를 처리됨으로 닫는다">✓ 완료</button>' : live && doneUnseen(x) ? '<button type="button" role="menuitem" data-a="done" title="세션이 완료했다 — 확인했으니 핀을 치운다">✓ 확인 · 핀 치우기</button>' : '')
            + (open && x.mark !== '나중에' ? '<button type="button" role="menuitem" data-a="later" title="나중에 한 번에 본다">보류</button>' : '')
            + (live ? '<button type="button" role="menuitem" data-a="fail" title="해 봤는데 안 된다 — 다시 봐 달라고 이 문의에 붙인다">✕ 안 됨</button>' : '');
        k.layer.append(b); actBox = b;
        const r = m.pin.getBoundingClientRect(), v = vpBox();
        b.style.left = Math.max(v.left + 4, Math.min(v.left + v.width - b.offsetWidth - 4, r.left)) + 'px';
        b.style.top = (r.bottom + 4 + b.offsetHeight > v.top + v.height ? r.top - b.offsetHeight - 4 : r.bottom + 4) + 'px';
        b.addEventListener('keydown', (e) => { if ( e.key === 'Escape' ) { e.stopPropagation(); e.preventDefault(); actClose(); m.pin.focus(); } });
        b.addEventListener('click', async (e) => {
            e.stopPropagation();
            const a = e.target.closest('[data-a]')?.dataset.a; if ( ! a ) return;
            if ( a === 'go' ) { actClose(); return mkFocus(m.id); }
            e.target.disabled = true;
            const ok = a === 'done' ? await (open ? k.done(m.id) : k.mark('완료', m.id)) : a === 'later' ? await k.mark('나중에', m.id)
                : await k.send(`[이어서 ${m.id}] 해 봤는데 안 됩니다 — 다시 봐 주세요`, { kind: fuKind(m.id, '요청'), ctx: null });
            actClose();
            if ( ok ) k.toast('success', a === 'done' ? (open ? '완료로 닫았습니다' : '확인 — 핀을 치웠습니다') : a === 'later' ? '보류(나중에)로 옮겼습니다' : '「안 됨」 을 이 문의에 붙였습니다');
        });
        b.querySelector('button')?.focus({ preventScroll: true });
    };
    { const down = (e) => { if ( actBox && ! e.composedPath().includes(actBox) && ! e.composedPath().includes(actBox._m.pin) ) actClose(); };
      const scr = (e) => { if ( actBox && ! (e.target?.contains?.(actBox._m.el)) ) return; actClose(); };   // 핀이 붙은 요소를 굴리는 스크롤에만 — 저절로 도는 다른 영역은 무시 (claude 1.0.37 3차)
      // 핀 판이 열려 있으면 Esc 는 어디에 포커스가 있든 판만 닫는다 — 창의 포커스 가두기가 포커스를 창 입력칸에 붙잡아 두면 Esc 가 창을 닫았다 (React 시험 1.0.37 h1). window 잡기 단계라 React · 창보다 먼저
      const esc = (e) => { if ( ! actBox || e.key !== 'Escape' || e.isComposing ) return; e.preventDefault(); e.stopImmediatePropagation(); const pin = actBox._m.pin; actClose(); pin.focus?.({ preventScroll: true }); };
      window.addEventListener('keydown', esc, true);
      document.addEventListener('pointerdown', down, true); window.addEventListener('scroll', scr, { passive: true, capture: true });
      k.keep(() => { window.removeEventListener('keydown', esc, true); document.removeEventListener('pointerdown', down, true); window.removeEventListener('scroll', scr, { capture: true }); actClose(); }); }
    const mkModalOpen = () => [...document.querySelectorAll(MODAL_SEL)].some((b) => {
        if ( ours(b) || ! boxShown(b) ) return false;
        if ( b.matches('[aria-modal="true"], .modal') ) return true;
        if ( getComputedStyle(b).position !== 'fixed' ) return false;
        const r = b.getBoundingClientRect(), v = vpBox();
        return Math.max(0, Math.min(r.right, v.left + v.width) - Math.max(r.left, v.left)) * Math.max(0, Math.min(r.bottom, v.top + v.height) - Math.max(r.top, v.top)) >= v.width * v.height * 0.5;
    });
    // 자리 판정 (1.0.35 — 화면 밖과 가림을 가른다, codex · claude): 'in' 보임 · 'above' · 'below' 문서 스크롤로 화면 밖 · 'hidden' 가림 · 안쪽 상자 밖 · 가로 밖 · 크기 0
    // 보이는 화면 = visualViewport(가상 키보드가 열리면 줄어든다, codex 1.0.35). 없으면 창 크기
    const vpBox = () => { const v = globalThis.visualViewport; return v ? { top: v.offsetTop, left: v.offsetLeft, width: v.width, height: v.height } : { top: 0, left: 0, width: innerWidth, height: innerHeight }; };
    const mkGeo = (m, r) => {
        if ( ! r.width || ! r.height ) return 'hidden';
        const vp = vpBox();
        let fixed = getComputedStyle(m.el).position === 'fixed';
        for ( let a = m.q ? m.el : m.el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement ) {   // 영역은 기준 자신이 자르는 것까지
            const cs = getComputedStyle(a); if ( cs.position === 'fixed' ) fixed = true;
            const ox = cs.overflowX !== 'visible', oy = cs.overflowY !== 'visible';
            if ( ! ox && ! oy ) continue;
            const b = a.getBoundingClientRect();
            if ( oy && (r.bottom <= b.top + 1 || r.top >= b.bottom - 1) || ox && (r.right <= b.left + 1 || r.left >= b.right - 1) ) return 'hidden';
        }
        if ( r.right < vp.left || r.left > vp.left + vp.width ) return 'hidden';
        if ( r.bottom < vp.top || r.top > vp.top + vp.height ) return fixed ? 'hidden' : r.bottom < vp.top ? 'above' : 'below';   // fixed 요소는 문서를 굴려도 안 온다 — 칩에 안 센다 (codex 1.0.35)
        const pts = [[r.left + Math.min(r.width / 2, 12), r.top + Math.min(r.height / 2, 10)]];
        if ( m.q ) pts.push([r.left + r.width / 2, r.top + r.height / 2]);   // 영역은 핀 자리와 가운데 둘 다
        for ( const [px, py] of pts ) {
            const x = Math.min(vp.left + vp.width - 1, Math.max(vp.left, px)), y = Math.min(vp.top + vp.height - 1, Math.max(vp.top, py));
            const top = document.elementsFromPoint(x, y).find((e) => ! ours(e));   // 콕바 자신(핀 · 막대)은 건너뛴다
            if ( ! top || m.el.contains(top) ) continue;
            if ( top.contains(m.el) && getComputedStyle(m.el).pointerEvents === 'none' ) continue;
            return 'hidden';   // 다른 것 · 덮개가 된 조상이 맨 위 — 모달에 가려진 핀은 숨긴다
        }
        return 'in';
    };
    // 화면 밖 안내 칩 (1.0.35) — 찾은 핀 중 위 · 아래로 화면 밖인 것만 센다. 창이 열렸거나 콕바 판이 열려 있으면 숨긴다
    const mkEdge = ['up', 'down'].map((d) => {
        const c = Object.assign(document.createElement('button'), { type: 'button', className: 'mk-edge is-' + d, hidden: true });
        c.addEventListener('click', (e) => { e.stopPropagation(); mkJump(d); });
        k.layer.append(c);
        return c;
    });
    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    const mkJump = (d) => {
        const all = [...mkPins.values()].filter((m) => m.geo === (d === 'up' ? 'above' : 'below'));
        if ( ! all.length ) return;
        const m = all.reduce((a, x) => (d === 'up' ? mkRect(x).bottom > mkRect(a).bottom : mkRect(x).top < mkRect(a).top) ? x : a);
        const behavior = reduce.matches ? 'auto' : 'smooth';
        if ( m.q ) { const r = mkRect(m); scrollBy({ top: r.top + r.height / 2 - vpBox().top - vpBox().height / 2, behavior }); }   // 영역은 사각형으로 간다 — 기준을 가운데 두면 영역이 밖에 남을 수 있다 (codex 1.0.35)
        else m.el.scrollIntoView({ block: 'center', behavior });
        // 스크롤이 끝난 뒤 판정 — scrollend 를 기다리고, 없거나 안 오면 1.5초 (claude 1.0.35). 가려진(hidden) 때만 「가려짐」
        let done = false;
        const after = () => {
            if ( done || mkDead ) return; done = true;
            removeEventListener('scrollend', after);
            mkPlace();
            if ( m.geo === 'hidden' ) return k.toast('warning', '그 핀은 다른 것에 가려져 있거나 안쪽 상자 밖에 있습니다');
            if ( m.geo !== 'in' ) return k.toast('warning', '그 핀까지 가지 못했습니다 — 화면이 더 굴러가지 않습니다');
            m.flash = Date.now() + 1500; m.pin.classList.add('is-flash'); setTimeout(() => { if ( m.flash <= Date.now() ) m.pin.classList.remove('is-flash'); }, 1500);
        };
        if ( reduce.matches ) return void setTimeout(after, 60);
        addEventListener('scrollend', after);   // 문서 스크롤만 — 안쪽 상자의 scrollend 는 window 까지 안 온다 (claude 1.0.35)
        setTimeout(after, 1500);
    };
    const mkPlace = () => {
        if ( mkPage !== null && mkKeyOf(location.href) !== mkPage ) { mkPins.forEach((m) => { m.pin.hidden = true; m.geo = 'hidden'; }); mkEdge.forEach((c) => { c.hidden = true; }); return; }   // 주소가 바뀐 뒤 받기 전 — 앞 화면 핀을 새 화면에 두지 않는다 (1.0.39)
        const native = nativeModal(), hide = mkMode === 'off' || picking || mkDead || k.capturing;   // showModal 창이 열려도 겉층이 창 안으로 옮겨 가 핀이 뜬다 — 창 안 요소 핀만 (1.0.37)
        const up = [], down = [];
        mkPins.forEach((m) => {
            let r = null; m.geo = 'hidden';
            if ( ! hide && m.el.isConnected && shown(m.el) && ( ! native || native.contains(m.el)) ) { r = mkRect(m); m.geo = mkGeo(m, r); }
            if ( m.geo === 'above' ) up.push(m); else if ( m.geo === 'below' ) down.push(m);
            const ok = m.geo === 'in';
            m.pin.hidden = ! ok;
            if ( ok ) {   // 화면 오른쪽 · 아래 밖으로 넘지 않게 (codex 1.0.35)
                const w = m.pin.offsetWidth || 20, h = m.pin.offsetHeight || 20;
                const v = vpBox(), x0 = r.left - 9 + m.off * (w + 3), y0 = r.top - 9;
                const x = Math.min(v.left + v.width - w - 2, Math.max(v.left + 2, x0)), y = Math.min(v.top + v.height - h - 2, Math.max(v.top + 2, y0));
                if ( x !== x0 || y !== y0 ) {   // 잘라서 옮겼으면 옮긴 자리 밑도 그 요소인지 본다 — 가장자리에서 덮개 위로 옮겨지지 않게 (codex 1.0.35)
                    const px = Math.min(Math.max(x + w / 2, r.left + 1), r.right - 1), py = Math.min(Math.max(y + h / 2, r.top + 1), r.bottom - 1);
                    const top = document.elementsFromPoint(px, py).find((e) => ! ours(e));
                    if ( top && ! m.el.contains(top) ) { m.geo = 'hidden'; m.pin.hidden = true; return; }
                }
                m.pin.style.left = x + 'px'; m.pin.style.top = y + 'px';
            }
        });
        if ( mkBox ) {
            const m = mkBox._m;
            mkBox.hidden = ! mkPins.has(m.key) || m.pin.hidden;
            if ( ! mkBox.hidden ) { const r = mkRect(m); Object.assign(mkBox.style, { left: r.left - 3 + 'px', top: r.top - 3 + 'px', width: r.width + 6 + 'px', height: r.height + 6 + 'px' }); }
        }
        const vp = vpBox(), panel = ! pop.hidden || ! hist.hidden || ! mkMenu.hidden, noEdge = hide || panel || mkModalOpen();
        const br = bar.getBoundingClientRect(), barTop = br.top < vp.top + vp.height / 2;
        [[mkEdge[0], up, '↑', '위쪽'], [mkEdge[1], down, '↓', '아래쪽']].forEach(([c, list, arrow, where], i) => {
            c.hidden = noEdge || ! list.length;
            if ( c.hidden ) return;
            c.textContent = `${arrow} 핀 ${list.length}`;
            c.setAttribute('aria-label', `${where} 화면 밖 핀 ${list.length}개 — 눌러서 가기`);
            c.title = c.getAttribute('aria-label');
            const h = c.offsetHeight || 28;
            c.style.top = (i === 0 ? (barTop ? Math.max(br.bottom, vp.top) + 6 : vp.top + 8) : (barTop ? vp.top + vp.height - h - 8 : Math.max(vp.top + 8, Math.min(br.top, vp.top + vp.height) - h - 6))) + 'px';   // 막대가 보이는 화면 위로 밀려도 칩은 화면 안 (사내 LLM 1.0.35)   // 막대를 피한다
            c.style.left = vp.left + vp.width / 2 + 'px';
        });
    };
    let mkRaf = 0;
    let mkTo = 0;
    const mkSoon = () => {   // 다음 프레임에 — 프레임이 늦게 오는 탭(뒤에 있는 창 · 자동화 브라우저)은 150ms 뒤 대비책 (ego 1.0.35)
        if ( mkRaf || mkDead ) return;
        const go = () => { cancelAnimationFrame(mkRaf); clearTimeout(mkTo); mkRaf = 0; mkTo = 0; mkPlace(); };
        mkRaf = requestAnimationFrame(go); mkTo = setTimeout(go, 150);
    };
    const mkShowOf = (x, it) => x && x.state !== 'cancel' && (mkMode === 'all' || x.state !== 'done' && x.state !== 'later' || isStar(it) || doneUnseen(x) || reopened(x, it.id));
    // 세션이 「완료」 로 닫았는데 사람이 아직 확인 안 함 — 초록 ✓ 핀으로 남긴다. 핀 판 「✓ 확인」 을 누르면 치운다 (csh 1.0.37)
    const HUMAN_BY = new Set(['bar', 'inbox']);   // 사람이 막대 · /inbox 에서 남긴 말 — 세션이 한 일로 세지 않는다
    const DONE_KEEP = 7 * 864e5;   // 올리자마자 옛 완료가 한꺼번에 뜨지 않게 — 세션 완료가 7일 안인 것만 (claude 1.0.37 3차)
    const doneUnseen = (x) => x.state === 'done' && x.kind === '완료' && x.who === 'A' && ! HUMAN_BY.has(x.last?.by) && x.mark !== '완료' && ! x.cancel && Date.now() - when(x.last?.ts) < DONE_KEEP;
    // 세션이 완료했는데 사람이 「안 됨」 · 이어 묻기로 다시 연 것 — 처리 전으로 보인다 (claude 1.0.37 3차)
    const fuAt = (id) => { try { return +localStorage.getItem('kokbar:fu-at:' + id) || 0; } catch (e) { return 0; } };
    // 다시 열기 — 완료보다 뒤 분에 이어 물었거나, 같은 분이면 이 브라우저가 적어 둔 보낸 시각(초)이 완료보다 뒤일 때만. 모르면 처리된 것으로 본다 (codex 1.0.37 6차)
    const reopened = (x, id) => { if ( x.state !== 'done' || x.last?.kind !== '완료' || HUMAN_BY.has(x.last?.by) || x.mark === '완료' || x.cancel || ! x.fu ) return false;
        const t = when(x.last.ts), m = Math.floor(t / 60000) * 60000; return x.fu > m || (x.fu === m && fuAt(id) > t); };
    // 핀 열쇠 → 마지막으로 실선이던 { el, text } (1.0.38). 그 노드가 떨어지거나 글자가 바뀌었거나 핀을 한 번이라도 못 찾으면 기억을 놓는다(null) —
    //   열쇠는 남겨 「처음 그림」 으로 다시 보지 않는다. 같은 노드를 React 가 다른 글자로 썼다가 다른 자리에서 같은 글자로 다시 쓰면 실선이 아니다 (codex 1.0.38 2차 P2)
    const mkSolid = new Map();
    const mkPaint = () => {
        mkSolid.forEach((v, key) => { if ( v && (! v.el.isConnected || elText(v.el) !== v.text) ) mkSolid.set(key, null); });   // 받아 둔 문의로 핀을 맞춘다 — 있는 핀은 그대로 두고 자리 · 모양만, 없어진 것만 뺀다
        if ( mkDead ) return;
        if ( mkPage !== null && mkKeyOf(location.href) !== mkPage ) { mkItems = []; mkAll = []; mkNoPin = []; }   // 주소가 바뀐 걸 알아채기 전(1초 안)에도 앞 페이지 핀을 새 화면에 붙이지 않는다 (claude 1.0.34)
        mkMiss = 0; mkShut = 0; mkDlg = 0;
        mkIdx = null;   // 글자 색인은 그릴 때마다 새로(한 번 그릴 때 핀들이 같이 쓴다) — 그리기 사이에 남겨 두면 낡은 후보로 「하나뿐」 을 잘못 판정한다 (codex 1.0.34)
        const have = new Set(mkAll.map((a) => qk(a.src, a.id)));
        const info = mkInfo = askInfo([...mkAll, ...k.asks.filter((a) => ! a.src && ! have.has(qk(a.src, a.id)))], k.notes, k.checked);
        const keep = new Set(), shownAsks = new Set(), taken = new Map();
        let no = 0;
        const rows = [];   // 판의 목록 (1.0.37, csh 「내가 문의한 거는 화면 표시 이곳에도」) — 핀을 찾았든 못 찾았든 이 페이지 문의 전부
        if ( mkMode !== 'off' ) mkItems.forEach((it) => {
            const x = info[qk(it.src, it.id)];
            if ( ! mkShowOf(x, it) ) return;
            no += 1;   // 번호 = 이 페이지에서 보일 문의 순서 — 찾았는지와 상관없이 같은 번호
            const star = isStar(it), st = reopened(x, it.id) ? 'sent' : x.state, kd = kindOf(it);
            const row = { no, it, st, kd, found: 0, shut: 0, miss: 0 }; rows.push(row);
            const seenEl = new Set(); let sub = 0;
            const many = it.pins.length > 1;   // 한 문의에 짚은 곳이 여럿이면 1-1 · 1-2 — 같은 번호 핀이 둘 보이지 않게 (1.0.39, csh 「같은 핀 33 이 두 개」)
            it.pins.forEach((p, i) => {
                const h = mkFind(p, mkSolid.has(it.id + ':' + i) ? { mem: mkSolid.get(it.id + ':' + i) } : undefined);   // 핀이 잠깐 못 찾혀 빠졌다 돌아와도 마지막 실선 노드는 기억한다
                if ( ! h && mkSolid.has(it.id + ':' + i) ) mkSolid.set(it.id + ':' + i, null);   // 못 찾았다 — 기억을 놓는다
                if ( ! h ) { const c = mkClosed(p); if ( c === 'shut' ) { mkShut += 1; row.shut += 1; } else if ( c === 'dialog' ) { mkDlg += 1; row.shut += 1; } else { mkMiss += 1; row.miss += 1; } return; }
                if ( seenEl.has(h.el) ) return;   // 같은 요소에 같은 문의 핀 둘 — 한 번만
                seenEl.add(h.el); sub += 1;
                row.found += 1;
                shownAsks.add(it.id);
                const key = it.id + ':' + i;
                keep.add(key);
                let m = mkPins.get(key);
                if ( ! m ) {
                    const pin = Object.assign(document.createElement('button'), { type: 'button' });
                    pin.dataset.mkAsk = it.id;
                    m = { pin, key, id: it.id };
                    const boxOn = () => { mkBox?.remove(); mkBox = Object.assign(document.createElement('div'), { className: 'mk-box' + (m.guess ? ' is-guess' : '') }); mkBox._m = m; k.layer.append(mkBox); mkPlace(); };
                    const boxOff = () => { if ( mkBox?._m === m ) { mkBox.remove(); mkBox = null; } };
                    pin.addEventListener('pointerenter', boxOn); pin.addEventListener('pointerleave', () => { if ( ! pin.matches(':focus-visible') ) boxOff(); });
                    pin.addEventListener('focus', boxOn); pin.addEventListener('blur', boxOff);   // 키보드 포커스에도 테두리 (codex 1.0.35)
                    pin.addEventListener('click', (e) => { e.stopPropagation(); if ( e.detail === 0 && ! pin._sp ) return mkFocus(m.id); pin._sp = false; pinAct(m); });
                    pin.addEventListener('keydown', (e) => { if ( e.key === ' ' || e.key === 'ContextMenu' || e.key === 'F10' && e.shiftKey ) { pin._sp = true; if ( e.key !== ' ' ) { e.preventDefault(); pin.click(); } } });   // 키보드 — Enter 이어 묻기 · Space(또는 메뉴 키) 핀 판 (claude 1.0.37 3차)   // 마우스는 작은 판(이어서 · 완료 · 보류 · 안 됨), 키보드 Enter 는 바로 이어 묻기 (csh 1.0.37)
                    k.layer.append(pin);
                    mkPins.set(key, m);
                }
                const off = taken.get(h.el) || 0; taken.set(h.el, off + 1);
                Object.assign(m, { el: h.el, off, q: h.q || null, guess: h.guess });
                if ( ! h.guess ) mkSolid.set(key, { el: h.el, text: elText(h.el) });
                else if ( ! mkSolid.has(key) ) mkSolid.set(key, null);   // 처음부터 점선 — 열쇠만   // 마지막으로 실선이던 노드 — 다시 찾을 때 「같은 노드만 실선」 의 기준 (1.0.38)
                const canFu = ! it.src && st !== 'cancel';
                m.pin.className = `mk-pin is-${st}${kd === '질문' ? ' is-q' : ''}${h.guess ? ' is-guess' : ''}${star ? ' is-star' : ''}${m.flash > Date.now() ? ' is-flash' : ''}`;   // 다시 그려도 강조는 남긴다 (ego 1.0.35)
                m.pin.textContent = no + (many ? '-' + sub : '') + (st === 'need' ? '?' : st === 'done' ? '✓' : '');
                m.pin.title = `${no}. [${kd}] ${short(String(it.request || '').replace(/^\[이어서 [0-9a-f]+\]\s*/, ''), 60)} — ${STATES[st] || st}${star ? ' · ★' : ''}${h.guess ? ` · ${h.q ? '영역 — ' : ''}자리가 바뀌었을 수 있음(추정)` : ''} · ${canFu ? '눌러서 이어 묻기 · 완료 · 보류 · 안 됨 (키보드 Enter 이어 묻기 · Space 판)' : '눌러서 기록에서 보기'}`;
                m.pin.setAttribute('aria-label', m.pin.title);
                if ( mkBox?._m === m ) mkBox.className = 'mk-box' + (h.guess ? ' is-guess' : '');
            });
        });
        mkPins.forEach((m, key) => { if ( ! keep.has(key) ) { m.pin.remove(); mkPins.delete(key); if ( mkBox?._m === m ) { mkBox.remove(); mkBox = null; } } });
        const n = shownAsks.size, nb = $('[data-mk-n]');
        nb.hidden = ! n || mkMode === 'off'; nb.textContent = n;
        mkBtn.dataset.on = String(mkMode !== 'off');
        mkBtn.setAttribute('aria-label', `화면 표시 — ${mkMode === 'off' ? '꺼짐' : `핀 문의 ${n}건`}`);
        root.querySelectorAll('[data-mk-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mkMode === mkMode)));
        const guess = [...mkPins.values()].some((m) => m.pin.classList.contains('is-guess'));
        $('[data-mk-info]').textContent = mkMode === 'off' ? '꺼짐 — 고르면 다시 보입니다'
            : `문의 ${n}건 · 핀 ${mkPins.size}곳${mkShut ? ` · 닫힌 창 · 패널 안 ${mkShut}곳 — 열면 보일 수 있음` : ''}${mkDlg ? ` · dialog 창 안 ${mkDlg}곳 — 창을 열면 보임` : ''}${mkMiss ? ` · 못 찾음 ${mkMiss}` : ''}${guess ? ' · 점선 = 자리가 바뀌었을 수 있는 추정' : ''}`;
        // 목록 — 번호 · 종류(요청 · 질문 색) · 글 · 핀 자리. 누르면 기록 판의 그 문의로(핀과 같게)
        const ul = $('[data-mk-list]'), all = mkMode === 'off' ? [] : [...rows, ...mkNoPin.filter((it) => mkShowOf(info[qk(it.src, it.id)], it)).map((it) => ({ no: 0, it, st: info[qk(it.src, it.id)].state, kd: kindOf(it), found: 0, shut: 0, miss: 0, none: true }))];
        ul.hidden = ! all.length;
        ul.innerHTML = all.map((r) => `<li><button type="button" data-mk-go="${esc(r.it.id)}" title="${esc(short(String(r.it.request || ''), 200))} — 눌러서 기록에서 보기"><span class="mk-no is-${r.st}${r.kd === '질문' ? ' is-q' : ''}">${r.none ? '·' : r.no}</span><em class="tag" data-kind="${esc(r.kd)}">${esc(r.kd)}</em><span class="mk-t">${esc(short(String(r.it.request || '').replace(/^\[이어서 [0-9a-f]+\]\s*/, ''), 48))}</span><small>${esc(STATES[r.st] || r.st)} · ${r.none ? '짚은 곳 없음' : [r.found ? `핀 ${r.found}` : '', r.shut ? `닫힘 ${r.shut}` : '', r.miss ? `못 찾음 ${r.miss}` : ''].filter(Boolean).join(' · ')}</small></button></li>`).join('');
        mkPlace();
    };
    const mkFetch = async () => {   // 이 화면(포트)의 문의 최근 500건 — 상태 셈에 취소 · 나중에 · 완료 줄도 필요하다
        const seq = ++mkSeq, page = mkKeyOf(location.href);
        if ( page !== mkPage ) { mkItems = []; mkAll = []; mkNoPin = []; mkPaint(); }   // 페이지가 바뀌면 받기 전에 앞 페이지 핀부터 걷는다 — 받기가 실패해도 남지 않게 (codex · claude · 사내 LLM 1.0.34)
        mkPage = page; mkAt = Date.now();
        if ( ! k.ask || mkDead ) return;   // 실패해도 이 페이지는 받은 것으로 — 수신기가 꺼져 있을 때 1초마다 두드리지 않게 (claude 1.0.34)
        let all = null;
        try { all = (await getJSON(k.ask + '/history?limit=500&own=1&source=' + encodeURIComponent(hereKey()), 3000)).items || []; } catch (e) {}
        if ( mkDead || seq !== mkSeq || page !== mkKeyOf(location.href) ) return;   // 그사이 다른 페이지로 갔으면 버린다 (codex 1.0.34)
        if ( all ) {
            mkAll = all;
            mkItems = all.filter((it) => ! it.src && it.pins?.length && ! isWork(it) && mkKeyOf(it.url) === page && ! CTRL_RE.test(String(it.request || ''))).reverse();   // 오래된 것부터 번호 · 업무는 화면에 안 묶여 넣지 않는다 (1.0.38)
            mkNoPin = all.filter((it) => ! it.src && ! it.pins?.length && ! isWork(it) && mkKeyOf(it.url) === page && ! CTRL_RE.test(String(it.request || '')) && ! /^\[(이어서|취소) /.test(String(it.request || ''))).reverse();
        }
        mkPaint();
    };
    const mkClose = () => { if ( mkMenu.hidden ) return; mkMenu.hidden = true; mkBtn.setAttribute('aria-expanded', 'false'); };
    const mkFocus = async (id) => {   // 핀 → 기록 판에서 그 문의를 펼치고 포커스(이 메뉴 · 모든 종류로, 찾기는 푼다)
        mkClose();
        // 창(div 모달)이 열려 있으면 기록 판을 열지 않는다 — 부트스트랩 식 창은 바깥 포커스를 도로 가져가 판을 쓸 수 없다 (claude · codex 1.0.35)
        // 창이 열려 있어도 된다 (1.0.37) — 기록 판이 창 안으로 옮겨 가(dock) 포커스를 가두는 창과 부딪히지 않는다. 1.0.35~36 은 막고 알림만
        hFilter = ''; hKind = '';
        root.querySelectorAll('[data-h-filter]').forEach((b) => b.classList.toggle('is-on', b.dataset.hFilter === ''));
        root.querySelectorAll('[data-h-kind]').forEach((b) => b.classList.toggle('is-on', b.dataset.hKind === ''));
        if ( hQ || ! qBox.hidden ) { qBox.hidden = true; qBtn.setAttribute('aria-expanded', 'false'); qBox.value = ''; hQ = ''; }
        hSrc = 'menu'; hSrcBack = null; paintSrcTabs();
        hOwn = true; hLimit = 500;   // 핀을 만든 목록(최근 500건)과 같게 — 오래된 핀도 기록에서 찾는다 (codex · claude 1.0.34)
        await openHistory();
        const d = [...list.querySelectorAll('details.h-item')].find((x) => x.dataset.askId === id && ! x.dataset.src);
        if ( ! d ) return k.toast('warning', '기록에서 그 문의를 못 찾았습니다');
        for ( let p = d; p && p !== list; p = p.parentElement ) if ( p.tagName === 'DETAILS' ) p.open = true;
        d.scrollIntoView({ block: 'nearest' });
        // 핀에서 바로 이어 묻기 (1.0.35) — 기록 판의 이어 묻기 칸으로(초안 · 사진 · 한글 조합 · 보내기는 그 칸 그대로). 없는 문의(다른 출처 · 취소)는 summary
        //   창(div 모달)이 열려 있으면 포커스를 옮기지 않는다 — 부트스트랩 식 창은 바깥으로 나간 포커스를 도로 가져간다 (claude 1.0.35)
        const fu = d.querySelector('.fu textarea');
        if ( fu && ! fu.disabled ) { fu.focus({ preventScroll: true }); fu.scrollIntoView({ block: 'nearest' }); }
        else d.querySelector('summary')?.focus({ preventScroll: true });
        d.classList.add('is-flash'); setTimeout(() => d.classList.remove('is-flash'), 1800);
    };
    // 띠의 「먼저 보기」 (1.0.37) — 확인 필요 탭 · 모든 곳 · 모든 종류 · 찾기 풂, 가장 오래된 것을 펼치고 이어 묻기 칸으로 (codex 1.0.37 P2)
    const needOpen = async () => {
        const id = needOldest;
        hFilter = 'need'; hKind = '';
        root.querySelectorAll('[data-h-filter]').forEach((b) => b.classList.toggle('is-on', b.dataset.hFilter === 'need'));
        root.querySelectorAll('[data-h-kind]').forEach((b) => b.classList.toggle('is-on', b.dataset.hKind === ''));
        if ( hQ || ! qBox.hidden ) { qBox.hidden = true; qBtn.setAttribute('aria-expanded', 'false'); qBox.value = ''; hQ = ''; }
        if ( hSrcBack === null ) hSrcBack = hSrc;
        hSrc = ''; paintSrcTabs(); hOwn = false; hLimit = 500;
        await openHistory();
        const d = id && [...list.querySelectorAll('details.h-item')].find((x) => x.dataset.askId === id && ! x.dataset.src);
        if ( ! d ) return;
        for ( let p = d; p && p !== list; p = p.parentElement ) if ( p.tagName === 'DETAILS' ) p.open = true;
        d.scrollIntoView({ block: 'nearest' });
        const fu = d.querySelector('.fu textarea');
        if ( fu && ! fu.disabled ) fu.focus({ preventScroll: true }); else d.querySelector('summary')?.focus({ preventScroll: true });
    };
    const mkSetMode = (v) => { mkMode = v; mkSeq++; try { localStorage.setItem(MK_KEY, v); } catch (e) {} if ( v === 'off' ) mkPaint(); else mkFetch(); };
    k.keep(() => { mkDead = true; mkSeq++; cancelAnimationFrame(mkRaf); clearTimeout(mkTo); mkClear(); });
    k.on(window, 'scroll', mkSoon, true); k.on(window, 'resize', mkSoon);
    // 콕바 판(문의 칸 · 기록 · 화면 표시 메뉴)이 열리고 닫힐 때 칩을 숨기고 되살린다 — 섀도 안이라 문서 MutationObserver 가 못 본다 (claude 1.0.35)
    { const po = new MutationObserver(mkSoon); [pop, hist, mkMenu].forEach((x) => po.observe(x, { attributes: true, attributeFilter: ['hidden'] })); k.keep(() => po.disconnect()); }
    if ( globalThis.visualViewport ) { k.on(visualViewport, 'resize', mkSoon); k.on(visualViewport, 'scroll', mkSoon); }
    // 화면이 다시 그려지면(목록 새로 받음 · 탭 전환 · class 로 접고 펴기) 핀을 다시 찾는다 — 0.6초에 한 번까지, 계속 바뀌어도 0.6초마다는 돈다 (claude 1.0.34)
    let mkMoT = 0;
    const mkMo = new MutationObserver(() => { if ( mkMoT ) return; mkMoT = setTimeout(() => { mkMoT = 0; if ( mkMode !== 'off' && mkItems.length ) mkPaint(); }, 600); });
    mkMo.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class', 'hidden', 'style', 'open', 'aria-hidden'] });
    k.keep(() => { mkMo.disconnect(); clearTimeout(mkMoT); });
    // 주소(경로 · 쿼리 · 해시 라우트)가 바뀌면 그 페이지 문의로, 그 밖에는 막대가 기록을 다시 읽을 때(decorate) 10초에 한 번
    k.keep(((t) => () => clearInterval(t))(setInterval(() => { if ( mkMode !== 'off' && mkPage !== null && mkKeyOf(location.href) !== mkPage ) mkFetch(); }, 1000)));
    k.onRoute?.(() => { if ( mkPage !== null && mkKeyOf(location.href) !== mkPage ) { if ( mkMode !== 'off' ) mkFetch(); else { mkPage = mkKeyOf(location.href); mkPaint(); } } });   // 주소가 바뀌면 그 자리에서 앞 화면 핀을 걷고 다시 받는다 (1.0.39)
    const mkPull = () => { if ( mkMode !== 'off' && mkPage !== null && Date.now() - mkAt > 10000 ) mkFetch(); };
    k.keep(((t) => () => clearTimeout(t))(setTimeout(() => { if ( mkMode !== 'off' ) mkFetch(); else { mkPage = mkKeyOf(location.href); mkPaint(); } }, 900)));
    // ── 새 답 (1.0.24, 시뮬레이션 2026-11-18) — 펼쳐 본 뒤 온 세션 답. 처음 켠 때(since) 전 답은 본 것으로 친다(쏟아지지 않게)
    const nowStr = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace('T', ' ');
    let seen = { since: '', ids: {} };
    try { seen = Object.assign(seen, JSON.parse(localStorage.getItem(SEEN_KEY + ':' + k.ask) || '{}')); } catch (e) {}
    if ( ! seen.since ) { seen.since = nowStr(); try { localStorage.setItem(SEEN_KEY + ':' + k.ask, JSON.stringify(seen)); } catch (e) {} }
    //    세는 것 = since 뒤에 온 세션 답 수(사람이 /inbox · 막대에서 쓴 by:inbox · bar 는 빼고). 시각이 아니라 수로 — 같은 초에 온 둘째 답도 잡는다
    const SELF_BY = new Set(['inbox', 'bar']);
    const noteCount = (src, id) => k.notes.reduce((c, n) => c + (n.ask === id && (n.src || '') === (src || '') && ! SELF_BY.has(n.by) && String(n.ts) > seen.since ? 1 : 0), 0);
    const hasNew = (it) => noteCount(it.src, it.id) > (+seen.ids[qk(it.src, it.id)] || 0);
    const markSeen = (src, id) => {
        const c = noteCount(src, id); if ( ! c ) return;
        try { Object.assign(seen.ids, JSON.parse(localStorage.getItem(SEEN_KEY + ':' + k.ask) || '{}').ids || {}); } catch (e) {}   // 다른 탭이 읽은 것을 덮지 않게 먼저 합친다
        seen.ids[qk(src, id)] = Math.max(c, +seen.ids[qk(src, id)] || 0);
        const keys = Object.keys(seen.ids); if ( keys.length > 3000 ) keys.slice(0, keys.length - 3000).forEach((x) => delete seen.ids[x]);
        try { localStorage.setItem(SEEN_KEY + ':' + k.ask, JSON.stringify(seen)); } catch (e) {}
    };
    const newItems = (all) => pool().filter((it) => (all || inScope(it)) && ! CTRL_RE.test(String(it.request || '')) && hasNew(it));   // all — 막대 점 · 「다른 곳」 숫자는 메뉴 · 화면 거르기 없이
    // 다시 보기 별표 (1.0.29) — 수신기 stars.json 이 정본. 누른 직후에는 이 브라우저의 값(starWant)을 먼저 보인다
    //    별 목록은 불러온 30건과 따로 수신기에서 통째로(/history?star=1) — 오래된 별 문의도 탭에 나온다 (codex 1.0.29)
    //    상태는 둘뿐 — starSet(수신기에서 받은 별 문의 열쇠, 정본) · starWant(누른 뒤 아직 수신기에 다 안 간 값). codex 1.0.29 7차 권고로 단순화
    //    같은 문의의 요청은 차례로(starBusy), 차례가 다 끝나면 한 번 다시 받고, 받기가 반영되면 끝난 문의의 starWant 를 지운다
    const starWant = new Map(), starBusy = new Map(), starDoneAt = new Map();   // starDoneAt: 그 문의의 저장이 끝난 때의 조회 순번 — 그 뒤에 시작한 조회만 starWant 를 지운다 (codex 9차)
    let starPool = [], starSet = null, starPullSeq = 0, starApplied = 0;
    const starOk = (it) => ! it.src || it.src === 'forge';   // 쓸 수 있는 기록만 — --also 다른 프로젝트는 읽기만
    const isStar = (it) => { const q = qk(it.src || '', it.id); return starWant.has(q) ? starWant.get(q) : starSet ? starSet.has(q) : !! it.star; };
    const paintStars = () => {
        list.querySelectorAll('[data-ask-id] > summary [data-star]').forEach((b) => { const d = b.closest('[data-ask-id]'), on = isStar({ src: d.dataset.src || '', id: d.dataset.askId }); b.textContent = on ? '★' : '☆'; b.setAttribute('aria-pressed', on); });
        if ( hFilter === 'star' && ! hist.hidden ) renderHistory(); else paintNew();
    };
    let starRetry = 0;
    const pullStars = async () => {
        const my = ++starPullSeq;   // 겹친 조회 — 이미 반영된 것보다 나중에 시작한 성공만 반영(뒤 조회가 실패해도 앞 성공은 남는다, codex 8차)
        try {
            const items = (await getJSON(k.ask + '/history?star=1', 3000)).items || [];
            if ( my < starApplied ) return;
            starApplied = my;
            starPool = items; starSet = new Set(items.map((a) => qk(a.src, a.id)));
            starRetry = 0;
            [...starWant.keys()].forEach((q) => { if ( ! starBusy.has(q) && my > (starDoneAt.get(q) ?? Infinity) ) { starWant.delete(q); starDoneAt.delete(q); } });
            paintStars();
        } catch (e) { if ( starWant.size && starRetry < 3 ) { starRetry++; setTimeout(pullStars, 3000 * starRetry); } }   // 남은 임시 값이 있으면 세 번까지 다시
    };
    const starItems = (all) => {
        const seen = new Set(), out = [];
        [...pool(), ...starPool].forEach((a) => { const q = qk(a.src, a.id); if ( ! seen.has(q) && a.request !== undefined ) { seen.add(q); out.push(a); } });
        return out.filter((it) => starOk(it) && (all || inScope(it)) && ! CTRL_RE.test(String(it.request || '')) && isStar(it)).sort((a, b) => when(b.at) - when(a.at));
    };
    const postStar = async (id, on) => {
        try {
            const r = await fetch(k.ask + '/star', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ ask: id, on }), signal: AbortSignal.timeout(8000) });
            if ( r.ok ) return true;
        } catch (e) {}
        k.toast('warning', '별표를 남기지 못했습니다 — 수신기가 꺼져 있거나 옛 판입니다');
        return false;
    };
    const setStar = (src, id, on) => {
        const q = qk(src, id);
        starWant.set(q, on); paintStars();   // 바로 보이게
        const run = (starBusy.get(q) || Promise.resolve()).then(() => postStar(id, on));
        starBusy.set(q, run);
        // 이 문의의 마지막 요청이 끝나면 차례를 비우고 다시 받는다 — 받기가 반영되면 starWant 가 지워지고 수신기 값이 보인다(실패했으면 원래 값으로)
        run.then((ok) => { if ( starBusy.get(q) !== run ) return; starBusy.delete(q); starDoneAt.set(q, starPullSeq); pullStars(); });   // 성공 · 실패 모두 다시 받기가 반영될 때 수신기 값으로 확정(codex 8차)
        return run;
    };
    // ── 업무 (1.0.38) — 화면에 안 묶인 문의. 막대 칩(열린 업무 수) · 기록 「업무」 탭 · 단계 막대 · 완료 알림 · 확인할 곳 열기
    //    목록은 막대가 30초마다 읽는 최근 목록과 따로 10초에 한 번까지 수신기에서(kind=업무) — 오래된 업무도 칩에 센다
    // 업무 받기 — 최근 300건 + 열린 것 전부(open=1, 최근 n건 밖의 옛 업무도 칩 · 알림에 들게 — codex 1.0.38 1차 P1-4).
    //   열린 목록에서 빠진 id 는 ids= 로 그 문의만 다시 받아 상태를 본다(완료면 알림). 실패하면 지난 값을 그대로 둔다(칩이 0 이 되지 않게, 사내 LLM 1.0.38)
    //   빠진 id 는 200 개씩 나눠 받고, 못 받은 몫(실패)은 열린 id 기억에 남겨 다음 차례에 다시 본다 — 알림을 영영 잊지 않게 (codex 1.0.38 2차 P1)
    //   칩 숫자는 수신기 open=1 결과(열린 id 집합)가 정본 — 옛 수신기(open_only 표 없음)일 때만 막대가 센다 (codex 1.0.38 2차 P2)
    let workPool = [], workOpenIds = null, workSrv = false, workGone = new Set(), workAt = 0, workBusy = false, workAgain = false;
    const WK_Q = '&own=1&kind=' + encodeURIComponent('업무');
    const workMerge = (list) => { const m = new Map(workPool.map((a) => [a.id, a])); list.filter((it) => ! it.src && isWork(it)).forEach((a) => m.set(a.id, a)); workPool = [...m.values()].sort((a, b) => String(b.at).localeCompare(String(a.at))); };
    const workPull = async (force) => {
        if ( workBusy && force ) { workAgain = true; return; }   // 보낸 직후 받기가 돌고 있으면 끝난 뒤 한 번 더 (claude 1.0.38 4차)
        if ( ! k.ask || workBusy || mkDead || (! force && Date.now() - workAt < 10000) ) return;
        workBusy = true; workAt = Date.now();
        try {
            const [recent, open] = await Promise.all([getJSON(k.ask + '/history?limit=300' + WK_Q, 3000), getJSON(k.ask + '/history?open=1' + WK_Q, 3000)]);
            if ( Array.isArray(recent?.items) && Array.isArray(open?.items) ) {
                const srv = open.open_only === true;   // 옛 수신기(1.0.37)는 open=1 을 몰라 최근 목록을 준다 — 끝난 것 · 취소는 빼고 연다 (claude 1.0.38 5차)
                const gone0 = new Set(open.items.map((a) => (String(a.request || '').match(/^(?:\[카드 [^\]]+\]\s*)?\[취소 ([0-9a-f]+)\]/) || [])[1]).filter(Boolean));
                const ids = new Set((srv ? open.items : open.items.filter((a) => ! a.done && ! gone0.has(a.id) && ! CTRL_RE.test(String(a.request || '')) && isWork(a))).map((a) => a.id));
                const left = [...(workLeft() || [])].filter((id) => ! ids.has(id) && ! recent.items.some((a) => a.id === id));
                const back = [], gone = new Set();
                for ( let i = 0; i < left.length; i += 200 ) {
                    const part = left.slice(i, i + 200), r = await getJSON(k.ask + '/history?ids=' + part.join(',') + '&own=1', 3000).catch(() => null);
                    if ( ! Array.isArray(r?.items) ) continue;   // 실패한 몫 — 기억에 남아 다음 차례에
                    back.push(...r.items); part.filter((id) => ! r.items.some((a) => a.id === id)).forEach((id) => gone.add(id));   // 받았는데 없는 문의 — 지워진 것, 잊는다
                }
                workPool = []; workMerge([...recent.items, ...open.items, ...back]);
                workOpenIds = ids; workSrv = srv; workGone = gone;
            }
        } catch (e) {}
        finally { workBusy = false; }
        if ( ! mkDead ) decorate();
        if ( workAgain ) { workAgain = false; setTimeout(() => workPull(true), 0); }
    };
    const workItems = () => pool().filter((it) => ! it.src && isWork(it) && ! CTRL_RE.test(String(it.request || '')));
    const workOpen = (info) => { const st = info || infoNow(); return workItems().filter((it) => ! ['done', 'cancel'].includes(st[qk('', it.id)]?.state || (it.done ? 'done' : 'sent'))); };
    const workOpenN = (info) => workSrv && workOpenIds ? workOpenIds.size : workOpen(info).length;
    const openWork = () => {
        if ( ! hist.hidden && hKind === '업무' ) return closePanels();
        hKind = '업무'; hFilter = ''; hLimit = 30; hOwn = false;
        root.querySelectorAll('[data-h-filter]').forEach((b) => b.classList.toggle('is-on', b.dataset.hFilter === ''));
        root.querySelectorAll('[data-h-kind]').forEach((b) => b.classList.toggle('is-on', b.dataset.hKind === '업무'));
        return openHistory();
    };
    const workHead = (it) => (String(it.request || '').split('\n').find((l) => l.trim()) || '').replace(/^\s*무엇\s*[:：]\s*/, '') || '(글 없음)';
    // 완료 알림 — 세션이 「완료」 로 닫은 업무를 한 번만. 본 것은 이 브라우저(localStorage)에, 처음 켠 때(since) 전 완료는 알리지 않는다(쏟아지지 않게)
    const WK_KEY = 'kokbar:work-done:' + (k.cfg.project || location.host);
    //   열린 업무 id(open)도 남긴다 — 다음에 열린 목록에서 빠진 것만 ids= 로 다시 받아 완료인지 본다(최근 n건 밖의 옛 업무, codex 1.0.38 1차 P1-4)
    //   탭이 둘이면 한 번만 — 다른 탭과 Web Locks 로 차례를 지키고, 쓰기 바로 전에 다시 읽는다 (claude 1.0.38 1차 P3)
    //   저장이 실패하면(용량 · 사생활 모드) 그 기억을 이 탭 메모리(wkMem)에 두고 다음 차례에 그것을 읽는다 — 같은 탭에서 같은 완료를 다시 알리지 않게 (claude 1.0.38 9차 P3)
    let wkMem = null;
    const wkRead = () => { if ( wkMem ) return JSON.parse(JSON.stringify(wkMem)); let s = null; try { s = JSON.parse(localStorage.getItem(WK_KEY) || 'null'); } catch (e) {} return s && typeof s === 'object' && Array.isArray(s.ids) && typeof s.since === 'string' ? s : null; };
    const workLeft = () => wkRead()?.open || null;
    // 판정은 util.js workNotice(순수 함수 · 단위 시험 tests/web/util.test.cjs). 여기는 읽고 · 쓰고 · 알리고 · notes 한 번 당기기만
    const workNotifyNow = (wk, info) => {
        const now = Date.now();
        const r = workNotice(wkRead(), { wk, info, openIds: workOpenIds, gone: workGone, byId: new Map(workPool.map((a) => [a.id, a])), notesOk: k.notesOk !== false, nAt: k.notesAt || 0, now, stamp: nowStr(), humanBy: HUMAN_BY });
        // done 뒤에 받은 notes 가 아직 없다 — 채팅 끔이면 30초 주기라 한 번 당긴다
        //   notes 받기가 이어서 실패하면 실패한 받기마다 간격을 두 배로 2 → 4 → 8 … 30초, 받으면 2초로 (claude 1.0.38 8차 P3)
        if ( k.notesOk !== false ) wkGap = 2000;
        else if ( k.notesTry !== wkTry ) { wkTry = k.notesTry; wkGap = Math.min(wkGap * 2, 30000); }
        if ( r.nudge && now - wkNudge > wkGap ) { wkNudge = now; setTimeout(() => k.pull(), 50); }
        if ( ! r.write ) return;
        try { localStorage.setItem(WK_KEY, JSON.stringify(r.s)); wkMem = null; } catch (e) { wkMem = r.s; }
        const { all, old } = r;
        if ( all.length > 3 ) k.toast('success', `업무 완료 ${all.length}건 — ${short(workHead(all[0]), 30)} 외`);   // 한꺼번에 끝나면 묶어서 한 번
        else all.forEach((it) => k.toast('success', `업무 완료 — ${short(workHead(it), 48)}`));
        if ( old.length > 3 ) k.toast('success', `업무 완료(오래 전) ${old.length}건 — ${short(workHead(old[0]), 30)} 외`);
        else old.forEach((it) => k.toast('success', `업무 완료(오래 전) — ${short(workHead(it), 48)}`));
    };
    let wkLocking = false, wkNudge = 0, wkGap = 2000, wkTry = 0;
    // ── 업무 사건 피드 (1.0.39) — 끝난 업무는 수신기가 정한다(GET /events). 막대는 seq 하나만 기억하고 그 뒤 사건만 알린다 (docs/work-notify.md)
    //    피드를 모르는 옛 수신기(404)면 위의 1.0.38 판정(workNotifyNow) 길을 그대로 쓴다
    let feedOk = null, feedBusy = false, feedAt = 0, feedMem = null;
    const FEED_KEY = 'kokbar:work-feed:' + (k.cfg.project || location.host);
    const feedRead = () => { if ( feedMem ) return { ...feedMem }; let s = null; try { s = JSON.parse(localStorage.getItem(FEED_KEY) || 'null'); } catch (e) {} return s && typeof s.epoch === 'string' && Number.isInteger(s.seq) ? s : null; };
    const feedWrite = (s) => { try { localStorage.setItem(FEED_KEY, JSON.stringify(s)); feedMem = null; } catch (e) { feedMem = s; } };   // 못 쓰면 이 탭 메모리 — 같은 탭에서 두 번 알리지 않게
    const feedTell = (evs) => {
        const done = evs.filter((e) => e.end !== '안 함'), skip = evs.filter((e) => e.end === '안 함');
        const name = (e) => e.what || '(글 없음)';
        if ( done.length > 3 ) k.toast('success', `업무 완료 ${done.length}건 — ${short(name(done[0]), 30)} 외`);
        else done.forEach((e) => k.toast('success', `업무 완료 — ${short(name(e), 48)}`));
        if ( skip.length > 3 ) k.toast('info', `업무 안 함 ${skip.length}건 — ${short(name(skip[0]), 30)} 외`);
        else skip.forEach((e) => k.toast('info', `업무 안 함 — ${short(name(e), 48)}`));
    };
    const feedTurn = async () => {
        for ( let round = 0; round < 20; round++ ) {
            const s0 = feedRead();
            let j = null;
            try {
                const r = await fetch(k.ask + '/events' + (s0 ? '?since=' + s0.seq : ''), { cache: 'no-store', signal: AbortSignal.timeout(3000) });
                if ( r.status === 404 ) { feedOk = false; return; }   // 옛 수신기 — 1.0.38 길
                if ( ! r.ok ) return;
                j = await r.json();
            } catch (e) { return; }   // 받기 실패 — 기억 그대로, 다음 차례에 같은 since 로
            if ( ! j || typeof j.epoch !== 'string' || ! Number.isInteger(j.last) || ! Array.isArray(j.events) ) return;
            feedOk = true;
            const res = feedNotice(s0, j);
            if ( res.write ) feedWrite(res.s);
            if ( res.tell.length ) feedTell(res.tell);
            if ( ! res.again ) return;
        }
    };
    const feedPull = (force) => {
        if ( ! k.ask || mkDead || feedBusy || (! force && Date.now() - feedAt < 2000) ) return;
        feedBusy = true; feedAt = Date.now();
        const run = () => feedTurn().catch((e) => console.warn('kokbar 업무 피드:', e)).finally(() => { feedBusy = false; });
        if ( navigator.locks?.request ) navigator.locks.request(FEED_KEY, run).catch(() => { feedBusy = false; });   // 탭이 여럿이면 차례로 — 읽기 · 받기 · 알리기 · 쓰기가 한 묶음
        else run();
    };
    const workNotify = (wk, info) => {
        if ( feedOk !== false ) { feedPull(); return; }   // 피드를 쓸 수 있으면(또는 아직 모르면) 피드 한 길
        if ( ! navigator.locks?.request ) return workNotifyNow(wk, info);
        if ( wkLocking ) return;
        wkLocking = true;
        navigator.locks.request(WK_KEY, () => { try { workNotifyNow(wk, infoNow()); } finally { wkLocking = false; } }).catch((e) => { wkLocking = false; console.warn('kokbar 업무 알림:', e); });
    };
    const paintWork = (info) => {
        const wk = workItems(), n = workOpenN(info), c = $('[data-wk-chip]');
        c.hidden = ! n; $('[data-wk-n]').textContent = n ? String(n) : '';
        c.setAttribute('aria-label', `열린 업무 ${n}건 — 눌러서 기록 「업무」 탭`);
        workNotify(wk, info);
    };
    // 업무 줄 — 단계 막대(세션 답 첫머리 「1/3」) · 진행 중이면 돌아가는 표시 · 완료면 ✓ · 확인할 곳(세션 마지막 답 → 문의 글)
    const paintWkRow = (d, x, st) => {
        const box = d.querySelector('[data-wk]');
        if ( ! box ) return;
        const sess = (notesBy.map?.get(qk(d.dataset.src || '', d.dataset.askId)) || []).filter((n) => ! HUMAN_BY.has(n.by));
        let step = null, place = '';
        for ( let i = sess.length - 1; i >= 0 && ! step; i-- ) step = stepOf(sess[i].text);
        for ( let i = sess.length - 1; i >= 0 && ! place; i-- ) place = placeOf(sess[i].text);
        const html = (st === 'doing' ? '<i class="wk-spin" aria-hidden="true"></i>' : '')
            + (step ? `<span class="wk-bar" aria-hidden="true">${'▰'.repeat(step.n)}${'▱'.repeat(step.of - step.n)}</span><b class="wk-n">${step.n}/${step.of}</b>` : '')
            + (st === 'done' ? (x.skip ? '<b class="wk-skip" aria-hidden="true">안 함</b>' : '<b class="wk-ok" aria-hidden="true">✓</b>') : '');
        if ( box.dataset.k !== html ) { box.dataset.k = html; box.innerHTML = html; }
        box.hidden = ! html;
        const label = `업무 · ${st === 'done' && x.skip ? '안 함' : (STATES[st] || st).split(' — ')[0]}${step ? ` · ${step.n}/${step.of} 단계` : ''}`;
        box.setAttribute('role', 'img'); box.setAttribute('aria-label', label); box.title = label;
        const pl = d.querySelector('[data-wk-place]');
        if ( ! pl ) return;
        const v = place || pl.dataset.reqPlace || '', href = placeHref(v);
        const h = ! v ? '' : href ? `<a class="wk-open" data-wk-open href="${esc(href)}" target="_blank" rel="noopener" title="확인할 곳 ${esc(href)} — 새 탭으로">확인할 곳 열기</a><code>${esc(href)}</code>`
            : `<span title="같은 출처 경로(/ 로 시작)가 아니라 단추를 만들지 않았다">확인할 곳: ${esc(v)}</span>`;
        if ( pl.dataset.k !== h ) { pl.dataset.k = h; pl.innerHTML = h; }
        pl.hidden = ! h;
    };
    let hData = null;   // 마지막으로 받은 기록 — 위 탭(전체 · 확인 필요 · 처리 전)만 바꿀 때 숫자를 다시 그리려고
    const renderHistory = (data) => {
        if ( data ) hData = data; else data = hData;
        const info = hFilter === 'need' || hFilter === 'unread' ? infoNow() : null;
        const needAll = hFilter === 'unread' ? unreadItems(info) : info ? needItems(info) : hFilter === 'new' ? newItems() : hFilter === 'star' ? starItems() : null;
        const stNow = hFilter === 'need' || hFilter === 'open' ? info || infoNow() : null, isDone = (it) => { const x = stNow?.[qk(it.src, it.id)]; return x ? x.state === 'done' : !! it.done; };
        const scoped = hFilter === 'need' ? () => true : inScope;   // needItems 가 이미 찾기로 걸렀다
        // 업무 탭 — 받아 온 500건(hItems)에 열린 업무 전부(workPool, open=1)를 합쳐 열린 것을 맨 위로. 칩에는 잡히는 옛 열린 업무가 탭에서 빠지지 않게 (codex 1.0.38 5차)
        const wkBase = () => {
            const m = new Map(); [...hItems, ...workPool].forEach((a) => { const q = qk(a.src, a.id); if ( ! m.has(q) ) m.set(q, a); });
            const st = infoNow(), on = (a) => wkIsOpen(a, st[qk(a.src, a.id)]);
            return [...m.values()].sort((a, b) => (on(b) - on(a)) || String(b.at).localeCompare(String(a.at)));
        };
        const rows = (needAll || (hKind === '업무' && ! hQ ? wkBase() : hItems)).filter((it) => scoped(it) && (hFilter !== 'open' || ! (it.done || isDone(it))) && (! hKind || ! needAll || kindOf(it) === hKind) && ! CTRL_RE.test(String(it.request || '')));   // 「완료」 · 「나중에」 · 「취소」 알림 줄은 그 문의의 상태로만
        // 처리함 묶음 (1.0.21, csh 콕바 요청 2026-11-17) — 「확인 필요」 · 「처리 전」 에서 완료로 닫은 문의가 그냥 사라져 어디서 뭘 했는지 못 찾았다.
        //    목록 아래 접힌 「처리함 — 최근」 으로 최근 20건을 남긴다(같은 출처 · 종류 거르기). 펼치면 평소처럼 앞선 대화 · 답이 보인다
        const doneRows = stNow ? pool().filter((it) => inScope(it) && (! hKind || kindOf(it) === hKind) && ! CTRL_RE.test(String(it.request || ''))
            && isDone(it)).slice(0, 20) : [];   // 「처리 전」 은 본문에서 isDone 을 빼므로 두 곳에 겹치지 않는다
        const doneHtml = doneRows.length ? `<details class="h-later h-donegrp"><summary>처리함 — 최근 <b>${doneRows.length}</b></summary><div class="h-later-list">${doneRows.map((it) => itemHtml(it)).join('')}</div></details>` : '';
        paintSrcTabs(data);
        paintKindTabs(data, needAll);
        const work = hKind === '업무';
        // 업무 탭 · 확인 필요는 출처 거르기를 안 쓴다 — paintSrcTabs 가 칩 줄을 흐리게 (1.0.41 F163)
        const sc = (hFilter === 'need' || work ? '모든 메뉴 · ' : hSrc === 'menu' ? '이 메뉴 · ' : hSrc ? '이 화면 · ' : '') + (hQ ? `「${hQ}」 찾음 · ` : ''), nm = hFilter === 'star' ? '다시 보기' : hFilter === 'new' ? '새 답' : hFilter === 'unread' ? '안 읽음' : '확인 필요';
        if ( needAll ) $('[data-h-count]').textContent = `${sc}${nm} ${needAll.length}건${hKind ? ` · 그중 ${hKind} ${rows.length}` : ''}`;
        // 「열림 n」 은 정렬과 같은 판정 wkIsOpen (claude 1.0.38 6차)
        else if ( work ) { const st = infoNow(), o = rows.filter((it) => wkIsOpen(it, st[qk(it.src, it.id)])).length; $('[data-h-count]').textContent = `${sc}업무 ${rows.length}건 · 열림 ${o}`; }
        else if ( data ) $('[data-h-count]').textContent = `${sc}${hKind ? hKind + ' · ' : ''}최근 ${data.items.length} / 전체 ${data.total}건 · 처리 전 ${data.open}`;
        if ( ! rows.length ) {
            // 비면 왜 비었는지 — 거르기를 겹쳐 비었으면 그렇게 말한다(「확인할 것이 없다」 고 하지 않는다)
            const otherNew = hFilter === 'new' ? newItems(true).length : 0;
            const otherStar = hFilter === 'star' ? starItems(true).length : 0;
            const why = hFilter === 'star' ? (otherStar ? `여기엔 별 단 문의가 없습니다 — 다른 메뉴 · 화면에 ${otherStar}건, 「모든 곳」 에서 보세요` : '별 단 문의가 없습니다 — 다시 볼 문의는 줄의 ☆ 이나 문의 칸의 「☆ 다시 보기」 로')
                : hFilter === 'new' ? (otherNew ? `여기엔 새 답이 없습니다 — 다른 메뉴 · 화면에 ${otherNew}건, 「모든 곳」 에서 보세요` : '새 답이 없습니다 — 펼쳐 본 뒤 새로 온 세션 답이 없다')
                : hFilter === 'unread' ? (hKind && needAll.length ? `안 읽음 ${needAll.length}건은 있지만 「${hKind}」 종류는 없습니다 — 「모든 종류」 에서 보세요` : '안 읽은 문의가 없습니다 — 보낸 것은 모두 세션이 가져갔거나 답했다')
                : needAll ? (hKind && needAll.length ? `확인 필요 ${needAll.length}건은 있지만 「${hKind}」 종류(보낼 때 고른 종류)는 없습니다 — 「모든 종류」 에서 보세요` : '확인할 것이 없습니다 — 내 결정을 기다리는 문의가 없다')
                : hFilter === 'open' ? (hKind ? `처리 전 「${hKind}」 문의가 없습니다 — 다른 종류는 「모든 종류」` : '처리 전 문의가 없습니다')
                : work ? '업무 문의가 없습니다 — 문의 칸에서 「업무」 를 골라 보내면 어느 화면에서 보냈든 여기 모입니다'
                : hKind ? `「${hKind}」 문의가 없습니다 — 다른 종류는 「모든 종류」` : '아직 문의가 없습니다';
            list.innerHTML = `<p class="h-empty">${esc(why)}${hQ ? ` — 「${esc(hQ)}」 찾기 중` : ''}${hFilter === 'need' || work ? '' : hSrc === 'menu' ? ' — 이 메뉴 기준. 다른 메뉴 것은 「이 화면」 · 「모든 곳」' : hSrc ? ' — 이 화면 기준. 다른 화면 · 워크트리 것은 「모든 곳」' : ''}</p>${doneHtml}`; decorate(); return;
        }
        list.innerHTML = rows.map((it) => itemHtml(it)).join('') + doneHtml;
        decorate();
    };
    // Atelier 카드 칩 (link 1, 2026-12-04) — 이 수신기 것(--also 아님)이고 /history 항목에 card 가 있으며 수신기가 Atelier 를 찾은 적이 있을 때만(util cardChip).
    //   옛 수신기 · atelier:false 만 본 수신기면 빈 글 — 기록 줄 DOM 이 전과 같다(모드 a)
    const cardLine = (it) => { const c = it.src ? '' : cardChip(it.card, k.atl); return c ? `<small class="h-card-line" data-card-line>${c}</small>` : ''; };
    // Atelier 가 켜지고 꺼질 때 · 주소를 알게 됐을 때 — 목록을 다시 그리지 않고(펼친 줄 · 쓰던 글 그대로) 칩만 바꾼다
    k.bar_onAtelier = () => list.querySelectorAll('details.h-item:not([data-src])').forEach((d) => {
        const it = pool().find((a) => ! a.src && String(a.id) === d.dataset.askId), html = it ? cardLine(it) : '';
        const sum = d.querySelector(':scope > summary [data-sum]'), old = d.querySelector(':scope > summary [data-card-line]');
        if ( old ) { if ( html ) old.outerHTML = html; else old.remove(); } else if ( html && sum ) sum.insertAdjacentHTML('afterend', html);
    });
    const itemHtml = (it) => {
        {
            const head = (String(it.request || '').split('\n').find((l) => l.trim()) || '(요청 글 없음)').replace(/\[이어서 [0-9a-f]+\]\s*/, '');   // ↩ 번호가 따로 보인다 (1.0.21)
            const url = /^https?:\/\//.test(it.url) ? `<a href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.url)}</a>` : esc(it.url || '—');
            // 짚은 곳 — 한 줄 요약(글자만), 크기 · 위치 · 요소는 눌러야 펼친다 (1.0.10)
            const pinList = it.pins?.length ? it.pins : it.pin_summary || [];
            if ( it.pins?.length ) pinStore.set(String(it.id), { pins: it.pins, url: it.url });
            const pinsHtml = pinList.length ? `<details class="h-pins"><summary>짚은 곳 ${pinList.length} — ${pinList.map((p, i) => `${pinNo(i)} ${esc(String(p).split('\n')[0].replace(/^글자:\s*/, ''))}`).join(' · ')}</summary>${it.pins?.length ? `<button type="button" class="ghost h-pins-show" data-pins-show="${esc(it.id)}" title="이 화면에서 짚은 곳을 번호 상자로 다시 보여 줍니다 — 다른 페이지면 그 주소를 새 탭으로 열고 보여 줍니다">화면에서 보기</button>` : ''}<ol>${pinList.map((p, i) => `<li>${pinNo(i)} <pre>${esc(p)}</pre></li>`).join('')}</ol></details>` : '';
            const big = k.ask && ! it.src ? `<a class="h-big" href="${esc(k.ask)}/inbox#ask-${encodeURIComponent(it.id)}" target="_blank" rel="noopener" title="수신기의 받은 문의 화면에서 이 문의를 크게 본다">크게 보기 ↗</a>` : '';
            const imgs = (it.images || []).map((p) => { const n = String(p).split('/').pop(); return `<img class="h-shot" loading="lazy" alt="화면 사진 ${esc(n)}" src="${esc(k.ask)}/shot/${encodeURIComponent(n)}">`; }).join('');
            // 문의 번호 앞 5글자 — 세션 답에 나오는 id 로 이 줄을 찾게. 이어 묻기면 원래 문의 번호도 (1.0.15)
            const fu = String(it.request || '').match(FU_RE)?.[1] || '';
            const idTag = it.id ? `<code class="h-id" data-h-id title="문의 번호 ${esc(it.id)}${fu ? ' · 이어 물은 문의 ' + esc(fu) : ''}">${esc(String(it.id).slice(0, 5))}${fu ? ' ↩ ' + esc(fu.slice(0, 5)) : ''}</code>` : '';
            const kd = kindOf(it);   // 「답변」 은 없앤 종류 — 옛 기록은 요청으로 묶고 원래 이름은 툴팁에 · 업무는 옛 수신기가 종류를 바꿔도 「업무:」 줄로 (1.0.38)
            const work = kd === '업무', wkPlace = work ? placeOf(it.request) : '';
            const src = (it.src ? `<em class="tag" data-kind="기타" title="${esc(it.src)} 에서 한 문의 — 읽기만">${esc(it.src)}</em>` : '')
                + `<em class="tag src-tag${isHere(it) ? ' is-here' : ''}" data-src-tag title="${esc(srcTip(it))}">${esc(srcName(it))}</em>`;
            const inMenu = (hSrc !== 'menu' || hFilter === 'need') && isHere(it) && menuOf(it) === menuNow();   // 다른 탭에서 볼 때도 이 메뉴 것은 표시 (1.0.24)
            const otherMenu = hFilter === 'need' && ! (isHere(it) && menuOf(it) === menuNow());   // 확인 필요는 모든 메뉴 — 다른 메뉴 · 화면 문의라고 줄에 (1.0.41 F163)
            return `<details class="h-item${it.done ? ' is-done' : ''}${isHere(it) && menuOf(it) === menuNow() ? ' is-menu' : ''}${work ? ' is-work' : ''}" data-ask-id="${esc(it.id)}"${it.src ? ` data-src="${esc(it.src)}"` : ''}${work ? ' data-work="1"' : ''}>`
                + `<summary>${it.src && it.src !== 'forge' ? '' : `<button type="button" class="h-star" data-star aria-pressed="${isStar(it)}" title="다시 보기 — 별을 켜면 「다시 보기」 탭에 남는다">${isStar(it) ? '★' : '☆'}</button>`}<i class="st" data-state-ico role="img" aria-label="${it.done ? STATES.done : STATES.sent}">${it.done ? ICON.st_done : ICON.st_sent}</i>${src}${inMenu ? '<em class="tag menu-tag" title="지금 메뉴에서 물은 문의">이 메뉴</em>' : ''}${otherMenu ? `<em class="tag other-menu-tag" data-other-menu title="다른 메뉴 · 화면에서 물은 문의 — 확인 필요는 메뉴와 상관없이 전부 보인다">다른 메뉴${menuOf(it) ? ' ' + esc(menuOf(it)) : ''}</em>` : ''}<em class="new-ans" data-new-ans hidden title="펼쳐 본 뒤 새로 온 세션 답">새 답</em><em class="fu-draft" data-fu-draft hidden title="이어서 묻기에 쓰다 만 글이 있다 — 보내면 지워진다">쓰던 글</em><em class="tag" data-kind="${esc(kd)}" title="${it.kind === '답변' ? '옛 종류: 답변' : it.kind_guess ? '종류 줄이 없는 옛 문의 — 글로 추정' : '보낼 때 고른 종류'}">${esc(kd)}${it.kind_guess && ! work ? '?' : ''}</em>${work ? '<span class="wk" data-wk></span>' : ''}`
                + `<span><b>${esc(head)}</b><small class="h-page" data-page title="${esc((it.screen || '화면 이름 없음') + (pagePath(it) ? ' — ' + pagePath(it) : ''))}">${idTag}${esc(it.screen || '화면 이름 없음')}${pagePath(it) ? `<i>${esc(pagePath(it))}</i>` : ''}</small><small data-sum><span data-st-name>${it.done ? '완료' : it.read ? '읽음' : '안 읽음'}</span> · ${esc(it.at)}${esc(it.src ? ' · ' + it.src : '')}<span data-ans>${it.result ? ' · 답 있음' : ''}</span></small>${cardLine(it)}<small data-chk hidden></small>${work ? `<small class="wk-place" data-wk-place data-req-place="${esc(wkPlace)}"></small>` : ''}</span></summary>`
                + `<div class="h-body"><p class="h-url">${url}${it.width ? ` · ${esc(it.width)}` : ''}${big}</p>${fu ? `<div class="h-prev" data-prev="${esc(fu)}"><p class="h-prev-wait">↩ 이어 물은 문의 ${esc(fu.slice(0, 5))} — 불러오는 중</p></div><b class="h-now">이번 질문</b>` : ''}<div class="h-req">${kqBox(fmtText(it.request || '—'), 'h|' + qk(it.src, it.id), 5)}</div>${it.selected ? `<p>선택한 글자: "${esc(it.selected)}"</p>` : ''}`
                + `${pinsHtml}${imgs ? `<div class="h-shots">${imgs}</div>` : ''}${it.result ? `<div class="answer" data-result><b>답</b>${fmtText(it.result, { fold: 4 })}</div>` : ''}`
                + `<div data-notes></div>${it.src ? '' : '<div class="qa-acts" data-qa hidden><span>확인 필요 — 내 결정을 기다림</span><button type="button" data-mark="완료" title="질문이 풀렸다 — 이대로 닫는다">완료</button><button type="button" class="ghost" data-mark="나중에" title="나중에 한 번에 본다 — 목록 아래 「나중에」 묶음으로">나중에</button></div>'}${it.src ? (it.src === 'forge' && ! it.done ? '<div class="fu"><button type="button" class="ghost" data-done title="다 됐다 — 이 문의를 처리됨으로 닫는다">완료</button></div>' : '') : `<div class="fu"><textarea rows="1" aria-label="이어서 묻기" placeholder="이어서 묻기 — 이 문의에 붙는다 · Enter 보내기 · 사진 붙여넣기"></textarea><button type="button" data-fu>보내기</button><span class="fa" data-fo-box${it.done ? ' hidden' : ''}><button type="button" class="ghost" data-done title="다 됐다 — 이 문의를 처리됨으로 닫는다">완료</button><button type="button" class="ghost" data-cancel>취소</button></span>${FA_HTML}</div><div class="shots" data-fu-shots hidden></div>`}</div></details>`;
        }
    };
    // 끝난 문의의 이어 묻기 줄 (1.0.38, csh 「보내기 말고 완료 처리나 다른 게 필요하다」) — 핀 판과 같은 동작: ✓ 확인(세션 완료를 봤다 · 핀 치움) · ✕ 안 됨(글칸 글을 붙여 [이어서 id]) · 보류.
    //   세션이 닫은 것만 — 사람이 닫은 것은 숨긴다. 이미 확인한 것(doneUnseen 아님)은 「✓ 확인」 을 숨긴다. 보이기는 decorate 의 paintFa 가 정한다
    const FA_HTML = '<span class="fa" data-fa-box hidden><button type="button" class="ghost" data-fa="done" hidden title="세션이 완료했다 — 확인했으니 핀을 치운다">✓ 확인</button><button type="button" class="ghost" data-fa="fail" title="해 봤는데 안 된다 — 글칸의 글을 붙여 이 문의에 다시 묻는다">✕ 안 됨</button><button type="button" class="ghost" data-fa="later" title="나중에 한 번에 본다 — 「나중에」 묶음으로">보류</button></span>';
    //   상태가 바뀔 때마다 단추 줄을 그 상태에 맞춘다(펼쳐 둔 채 세션이 완료해도, codex 1.0.38 5차) — 열림: 완료 · 취소 / 세션 완료: ✓ 확인 · ✕ 안 됨 · 보류 /
    //   확인함(내가 [완료] 누름) · 사람이 닫음 · 취소: 보내기만. 단추를 숨기고 보이기만 해서 글칸 글 · 포커스는 그대로
    const paintFa = (d, x) => {
        const box = d.querySelector('[data-fa-box]'), fo = d.querySelector('[data-fo-box]');
        if ( ! box || ! x ) return;
        const human = !! x.last && HUMAN_BY.has(x.last.by) && x.who === 'A';
        const done = x.state === 'done', seen = x.mark === '완료';
        const show = (el, on) => { if ( el && el.hidden === on ) el.hidden = ! on; };
        show(fo, ! done && x.state !== 'cancel' && ! x.cancel);
        show(box, done && ! human && ! seen && ! x.cancel);
        const ok = box.querySelector('[data-fa="done"]');
        if ( ! ok.dataset.locked ) show(ok, doneUnseen(x));
    };
    // 원래 문의가 업무면 이어 묻기 · 「안 됨」 도 업무로 — 칩 · 업무 탭 · 완료 알림에서 이어 잡힌다 (claude 1.0.38 12차 P3)
    const fuKind = (id, def) => isWork(pool().find((a) => a.id === id && ! a.src)) ? '업무' : def;
    const faAct = async (b) => {
        const d = b.closest('[data-ask-id]'), id = d.dataset.askId, a = b.dataset.fa, ta2 = d.querySelector('.fu textarea');
        b.disabled = true;
        const said = (ta2?.value || '').trim(), images = a === 'fail' ? (fuShots.get(id) || []) : [];
        const ok = a === 'done' ? await k.mark('완료', id) : a === 'later' ? await k.mark('나중에', id)
            : await k.send(`[이어서 ${id}] 해 봤는데 안 됩니다 — ${said || '다시 봐 주세요'}`, { kind: fuKind(id, '요청'), ctx: null, images });   // 이어 묻기 사진도 같이 (claude 1.0.38 5차)
        if ( ok && a === 'done' ) { b.textContent = '확인함'; b.dataset.locked = '1'; mkPaint(); }
        else b.disabled = false;
        if ( ok && a === 'fail' ) fuSent(d, said, images);   // 보내기(followUp)와 같게 — 보낸 글 · 사진만 비운다
        if ( ok ) k.toast('success', a === 'done' ? '확인 — 핀을 치웠습니다' : a === 'later' ? '보류(나중에)로 옮겼습니다' : '「안 됨」 을 이 문의에 붙였습니다');
        else k.toast('error', '보내지 못했습니다');
    };
    // 이어 묻기 — 펼치면 앞선 대화(처음 → 바로 앞 질문 + 그 마지막 답)를 이번 질문 위에 (1.0.21, csh 콕바 요청 · codex 와 정함 2026-11-17)
    //    부모가 받아 온 30건 · 종류 거르기 밖일 수 있어 수신기 /context 로 사슬을 받는다. 바로 앞 하나만 펼쳐 두고 그 앞은 「앞선 대화 더 보기」 로 접는다
    const ctxCache = new Map();
    const prevHtml = (x, wide) => {
        const t = String(x.request || '').replace(/^(?:\[카드 [^\]]+\]\s*)?\[이어서 [0-9a-f]+\]\s*/, '') || '(요청 글 없음)';
        const a = x.answer;
        return `<div class="h-prev-q"><small><code>${esc(String(x.id).slice(0, 5))}</code> ${esc(String(x.at || '').slice(5))}${x.screen ? ' · ' + esc(x.screen) : ''}</small>${kqBox(fmtText(t), 'p|' + qk(x.src || '', x.id), wide ? 4 : 3)}</div>`
            + (a ? `<div class="answer" data-kind="${esc(a.kind || '')}"><b>세션 · ${esc(a.kind || '')}${a.ts ? ' · ' + esc(String(a.ts).slice(5, 16)) : ''}${x.notes > 1 ? ` · 답 ${x.notes} 중 마지막` : ''}</b>${fmtText(a.text, { fold: 4 })}</div>` : '<p class="h-prev-none">아직 답 없음</p>');
    };
    const paintPrev = (box, chain) => {
        if ( ! chain ) { box.innerHTML = '<p class="h-prev-wait">이어 물은 문의를 못 찾았습니다 — 지운 기록이거나 수신기가 꺼짐</p>'; return; }
        if ( ! chain.length ) { box.remove(); return; }
        const last = chain[chain.length - 1], older = chain.slice(0, -1);
        box.innerHTML = (older.length ? `<details class="h-prev-more"><summary>앞선 대화 ${older.length}개 더 보기</summary>${older.map((x) => prevHtml(x)).join('')}</details>` : '')
            + `<p class="h-prev-head">↩ 이어 물은 질문</p>${prevHtml(last, true)}`;
    };
    const loadPrev = async (d) => {
        const box = d.querySelector('[data-prev]');
        if ( ! box || ! k.ask ) return;
        if ( k.lite?.() ) { box.remove(); return; }   // Atelier v1 에는 /context 가 없다 — 앞선 대화 칸을 안 만든다
        const key = qk(d.dataset.src || '', d.dataset.askId);
        if ( ctxCache.has(key) ) paintPrev(box, ctxCache.get(key));
        try {
            const r = await getJSON(k.ask + '/context?id=' + encodeURIComponent(d.dataset.askId) + (d.dataset.src ? '&src=' + encodeURIComponent(d.dataset.src) : ''), 3000);
            ctxCache.set(key, r.chain || []);
        } catch (e) { if ( ctxCache.has(key) ) return; ctxCache.set(key, null); }
        if ( box.isConnected ) paintPrev(box, ctxCache.get(key));
    };
    list.addEventListener('toggle', (e) => {
        const d = e.target; if ( ! d.matches?.('details.h-item') || ! d.open ) return;
        loadPrev(d);
        markSeen(d.dataset.src || '', d.dataset.askId); paintNew();
    }, true);
    // 문의마다 세션의 말(notes) — 「결과:」 는 마지막 완료 답 하나뿐이라 진행 · 질문 답이 안 보였다
    // Q/A · 마지막 확인 · 질문 단추 · 나중에 묶음 (1.0.6) — 마지막 말이 사용자면 Q, 세션 답이면 A(색은 답 종류). 처리 상태는 요약 줄 글자로 따로
    const infoNow = () => {
        const have = new Set(k.asks.map((a) => qk(a.src, a.id))), hRead = new Map(hItems.filter((a) => a.read).map((a) => [qk(a.src, a.id), a.read]));
        // 읽음은 판의 목록(방금 받은 /history)이 막대 목록보다 새로울 수 있다 — 어느 쪽이든 있으면 쓴다
        const more = [...hItems, ...workPool].filter((a) => { const q = qk(a.src, a.id); if ( have.has(q) ) return false; have.add(q); return true; });
        return askInfo([...k.asks.map((a) => ! a.read && hRead.has(qk(a.src, a.id)) ? { ...a, read: hRead.get(qk(a.src, a.id)) } : a), ...more], k.notes, k.checked);
    };
    // 확인 필요 — 처리하는 쪽이 내 결정을 기다리는 문의 수. 막대 기록 단추 · 접힌 배지 · 판의 묶음 · 탭 제목에 같이 뜬다 (2026-10-28)
    //    다른 수신기(--also)의 것은 읽기만이라 세지 않는다
    const TITLE_RE = /^\(확인 \d+\) /;
    let needOldest = '';
    //    숫자 = 모든 메뉴 · 화면의 확인 필요 (1.0.26) — 내가 답해야 할 것은 어디서 물었든 늘 센다
    const paintNeed = (info) => {
        const n = needItems(info, true).length;
        const b = $('[data-need]');
        b.hidden = ! n; b.textContent = n ? String(n) : '';
        $('[data-history]').dataset.tip = n ? `기록 — 확인 필요 ${n}건 · 내 결정을 기다림 (모든 메뉴)` : TIP.history;
        $('[data-need-n]').textContent = n ? ' ' + n : '';
        // 「내 답 기다림」 띠 (1.0.37) — 확인 필요를 둔 채 새 문의로 넘어가는 일이 잦았다(232건, r37 기록 조사). 적는 판 맨 위에서 먼저 보이게
        const ages = needItems(info, true).map((it) => [Date.parse(String(it.at || '').replace(' ', 'T')), it.id]).filter(([t]) => t).sort((a, b) => a[0] - b[0]);
        const band = $('[data-need-band]'), old = ages[0]?.[0];
        needOldest = ages[0]?.[1] || '';
        band.hidden = ! n;
        if ( n ) band.innerHTML = `<span>내 답을 기다리는 문의 <b>${n}</b>건${old ? ` · 가장 오래된 것 ${ageText(old)} 전` : ''}</span><button type="button" data-need-open>먼저 보기</button>`;
        $('[data-other-need]').textContent = '';
        bar.classList.toggle('has-need', !! n); badge.dataset.needCount = n || '';
        const base = document.title.replace(TITLE_RE, '');
        const want = n ? `(확인 ${n}) ${base}` : base;
        if ( document.title !== want ) document.title = want;
    };
    k.keep(() => { document.title = document.title.replace(TITLE_RE, ''); });
    let redrawing = false;
    const paintNew = () => {
        // 다시 보기 (1.0.29) — 탭 숫자 = 별 단 문의 수, 그중 새 답이 있으면 「새 N」. 막대 점도 별 단 문의의 새 답만(다 보지 않아도 되게 — csh 2026-11-19)
        const st = starItems(), stAll = starItems(true), n = st.length, other = stAll.length - n, fresh = stAll.filter(hasNew).length;
        $('[data-new-n]').textContent = (n ? ' ' + n : '') + (other ? ' ◆' + other : '') + (fresh ? ` · 새 ${fresh}` : '');
        $('[data-new-n]').title = (other ? `다른 메뉴 · 화면에 별 단 문의 ${other}건 — 「모든 곳」 에서. ` : '') + (fresh ? `별 단 문의 중 새 답 ${fresh}건` : '');
        bar.classList.toggle('has-new', !! fresh);
        list.querySelectorAll('[data-ask-id]').forEach((d) => { const t = d.querySelector('[data-new-ans]'); if ( t ) t.hidden = ! hasNew({ src: d.dataset.src || '', id: d.dataset.askId }); });
        // 「새 답」 탭을 보는 중에 새 답이 오면 목록도 다시 그린다(펼친 것은 그대로 둔다 — 읽은 것이 사라지면 헷갈린다)
        if ( (hFilter === 'new' || hFilter === 'star') && ! hist.hidden && ! redrawing && (hFilter === 'star' ? starItems() : newItems()).some((it) => ! list.querySelector(`[data-ask-id="${window.CSS.escape(it.id)}"]`)) ) {
            redrawing = true; queueMicrotask(() => { try { renderHistory(); } finally { redrawing = false; } });
        }
    };
    const decorate = () => {
        mkPull(); workPull();
        const info = infoNow();
        paintNeed(info); paintNew(); paintWork(info);
        { const n = unreadItems(info).length, o = unreadItems(info, true).length - n; $('[data-unread-n]').textContent = (n ? ' ' + n : '') + (o ? ' ◆' + o : ''); $('[data-unread-n]').title = o ? `다른 메뉴 · 화면에 안 읽음 ${o}건 — 「모든 곳」 에서` : ''; }
        let later = list.querySelector('.h-later:not(.h-donegrp)');
        list.querySelectorAll('[data-ask-id]').forEach((d) => {
            decorateNotes(d);
            fuRestore(d);
            const x = info[qk(d.dataset.src, d.dataset.askId)] || {}, ico = d.querySelector('[data-state-ico]');
            const st = x.state || (d.classList.contains('is-done') ? 'done' : 'sent');
            if ( d.dataset.state !== st ) { d.dataset.state = st; ico.dataset.state = st; ico.innerHTML = ICON['st_' + st]; ico.setAttribute('aria-label', STATES[st]); ico.dataset.tip = STATES[st].split(' — ')[0]; }
            ico.title = STATES[st] + (x.read && st === 'read' ? ` · ${String(x.read).slice(5, 16)}` : '');
            const nm = d.querySelector('[data-st-name]'); if ( nm ) nm.textContent = (st === 'done' && x.skip ? '안 함' : STATES[st].split(' — ')[0]) + (st === 'read' && x.read ? ' ' + String(x.read).slice(11, 16) : '');   // 요약 줄 첫 낱말 = 아이콘과 같은 상태 · 안 함 (1.0.39)
            d.classList.toggle('is-skip', st === 'done' && !! x.skip);
            if ( d.dataset.work ) paintWkRow(d, x, st);
            paintFa(d, x.state ? x : { ...x, state: st });
            const ck = d.querySelector('[data-chk]');
            ck.hidden = ! x.doing; ck.innerHTML = x.doing ? (x.seen ? chkSpan(x.seen, x.tip) : `<span class="chk stale" title="${esc(x.tip)}">확인 기록 없음</span>`) : '';
            const qa = d.querySelector('[data-qa]');
            if ( qa ) { qa.hidden = ! (x.asking || x.mark === '나중에'); qa.querySelector('[data-mark="나중에"]').hidden = x.mark === '나중에'; }
            d.classList.toggle('is-marked', x.mark === '완료');
            const isLater = x.mark === '나중에';
            if ( isLater && d.parentElement !== later?.querySelector('.h-later-list') ) {
                if ( ! later ) { later = document.createElement('details'); later.className = 'h-later'; later.innerHTML = '<summary>나중에 <b></b></summary><div class="h-later-list"></div>'; list.append(later); }
                later.querySelector('.h-later-list').append(d);
            } else if ( ! isLater && d.parentElement !== list && ! d.closest('.h-donegrp') ) (later || list).before(d);
        });
        if ( later ) { const n = later.querySelectorAll('[data-ask-id]').length; later.hidden = ! n; later.querySelector('summary b').textContent = n; list.append(later); }
        const dg = list.querySelector('.h-donegrp'); if ( dg ) list.append(dg);   // 처리함 묶음은 늘 맨 아래
        // 완료 단추 · 30초 읽기로 처리됨이 된 문의가 본문에 남아 있으면 한 번 다시 그려 처리함으로 옮긴다
        if ( hFilter && ! redrawing && [...list.querySelectorAll('[data-ask-id]')].some((d) => ! d.closest('.h-donegrp, .h-later') && (d.dataset.state === 'done' || hFilter === 'unread' && d.dataset.state !== 'sent'))
            || hFilter === 'unread' && ! hist.hidden && ! redrawing && unreadItems(info).some((it) => (! hKind || kindOf(it) === hKind) && ! list.querySelector(`[data-ask-id="${window.CSS.escape(it.id)}"]`)) ) {   // 안 읽음 탭 — 세션이 가져간 것은 빠지고, 새로 온 것은 바로 보인다
            redrawing = true; queueMicrotask(() => { try { renderHistory(); } finally { redrawing = false; } });
        }
    };
    // 세션 답 사진 (1.0.39) — say --img · MCP reply images. 이 수신기(/shot/)의 이름만 — 다른 출처 주소 · 경로 · 모르는 확장자는 그리지 않는다. 눌러 크게(.h-shot)
    const ANS_IMG = /^say-[\w-]{1,80}\.(?:png|jpe?g)$/;
    const ansShots = (n) => {
        const list = (Array.isArray(n.images) ? n.images : []).slice(0, 4).filter((x) => x && typeof x === 'object' && ANS_IMG.test(String(x.name || '')));
        if ( ! list.length || ! k.ask || n.src ) return '';
        return `<div class="h-shots ans-shots">${list.map((x) => { const tag = x.tag === '전' || x.tag === '후' ? x.tag : ''; return `<figure class="ans-shot">${tag ? `<figcaption>${tag}</figcaption>` : ''}<img class="h-shot" loading="lazy" alt="세션 답 사진${tag ? ' ' + tag : ''}" src="${esc(k.ask)}/shot/${encodeURIComponent(x.name)}"></figure>`; }).join('')}</div>`;
    };
    const notesBy = { of: null, map: null };
    const decorateNotes = (d) => {
        // 답을 (출처, 문의 id) 로 한 번만 묶어 둔다 — 기록 30건마다 답 전체를 다시 훑지 않게
        if ( notesBy.of !== k.notes ) { notesBy.of = k.notes; notesBy.map = new Map(); k.notes.forEach((n) => { const q = qk(n.src || '', n.ask); notesBy.map.has(q) ? notesBy.map.get(q).push(n) : notesBy.map.set(q, [n]); }); }
        const mine = notesBy.map.get(qk(d.dataset.src || '', d.dataset.askId)) || [];
        const key = mine.map((n) => n.id).join(',');
        if ( d.dataset.notesKey === key ) return;
        d.dataset.notesKey = key;
        const box = d.querySelector('[data-notes]');
        box.innerHTML = mine.map((n) => `<div class="answer" data-kind="${esc(n.kind || '')}"><b>세션 · ${esc(n.kind || '')} · ${esc(String(n.ts || '').slice(5, 16))}</b>${fmtText(n.text, { fold: 4 })}${ansShots(n)}</div>`).join('');
        if ( ! mine.length ) return;
        d.querySelector('[data-result]')?.remove();   // 같은 답을 두 번 보이지 않게
        d.querySelector('[data-ans]').textContent = ` · 답 ${mine.length}`;
    };
    k.keep(((t) => () => clearInterval(t))(setInterval(() => tickChk(root), 30000)));
    const openHistory = async (keep) => {
        const seq = ++hSeq;
        moreClose(); mkClose(); hist.hidden = false; pop.hidden = true; logsBox.hidden = true; dock(); setSize(hSize); fit(hist);
        $('[data-history]').setAttribute('aria-expanded', 'true');
        $('[data-ask]').setAttribute('aria-expanded', 'false');
        const all = $('[data-h-all]');
        all.href = k.cfg.historyUrl || '#';
        if ( ! keep ) list.innerHTML = '<div class="h-skel" aria-label="불러오는 중">' + '<i></i>'.repeat(4) + '</div>';
        try {
            // 업무 탭 (1.0.38) — 출처 · 메뉴 거르기 없이 이 수신기(own=1) 것 500건. 옛 수신기는 kind=업무 를 몰라 다 돌려주므로 막대가 한 번 더 거른다(inScope)
            const data = await getJSON(k.ask + (hKind === '업무' ? '/history?limit=500&own=1&kind=' + encodeURIComponent('업무') + (hQ ? '&q=' + encodeURIComponent(hQ) : '')
                : '/history?limit=' + hLimit + (hKind ? '&kind=' + encodeURIComponent(hKind) : '') + (hSrc ? '&source=' + encodeURIComponent(hereKey()) : '') + (hSrc === 'menu' ? '&path=' + encodeURIComponent(menuNow()) : '') + (hQ ? '&q=' + encodeURIComponent(hQ) : '') + (hOwn ? '&own=1' : '')), 3000);
            if ( seq !== hSeq ) return;
            hItems = data.items || [];
            if ( hKind === '업무' && ! hQ ) workMerge(hItems);   // 열린 것 전부(open=1)로 받은 옛 업무를 지우지 않게 합친다
            hHit = hQ ? new Set(hItems.map((a) => qk(a.src, a.id))) : null;
            pullStars();
            k.pullNotes().then(decorate);
            renderHistory(data);
            const left = Math.min(data.total, 500) - hItems.length, more = $('[data-h-more]');
            more.hidden = left <= 0;
            more.textContent = `더 보기 (${Math.min(30, left)}건 더 · 남은 ${left}건)`;
            all.hidden = true;
        } catch (e) {
            if ( seq !== hSeq ) return;
            hItems = []; hData = null;
            $('[data-h-count]').textContent = '';
            // 상태별 문구 (1.0.46 K3) — 수신기가 답은 했는데 오류(500 등)인 것과 아예 닿지 않은 것을 가른다. 연결 로그에도 한 줄
            const hs = /^HTTP (\d{3})/.exec(e?.message || '')?.[1];
            const hmsg = hs ? `수신기가 오류(HTTP ${hs})로 답해 목록을 못 받았습니다` : e?.name === 'TimeoutError' ? '수신기가 시간 안에 답하지 않아 목록을 못 받았습니다' : '세션 수신기에 닿지 않아 목록을 못 받았습니다';
            k.log?.('link', '기록 읽기 실패 · /history ' + (hs ? 'HTTP ' + hs : e?.name === 'TimeoutError' ? '시간 초과' : '닿지 않음'));
            list.innerHTML = `<p class="h-empty">${hmsg}${k.cfg.historyUrl ? ' — 아래 「전체 보기」 로 보세요' : ''}</p>`;
            $('[data-h-more]').hidden = true;
            all.hidden = ! k.cfg.historyUrl;
        }
    };
    // ── 기록 판 크기 — 작게 · 보통 · 크게 · 최대 + 모서리 끌기(직접). 이 브라우저(localStorage)에 기억한다 (2026-10-28)
    const sizeOf = (v) => {
        const top = Math.max(0, bar.getBoundingClientRect().bottom + 8), room = Math.max(240, innerHeight - top - 12);
        return v === 's' ? [Math.min(30 * 16, innerWidth - 16), Math.min(room, Math.round(innerHeight * 0.45))]
            : v === 'l' ? [Math.min(80 * 16, innerWidth - 16), Math.min(room, Math.round(innerHeight * 0.8))]
            : v === 'max' ? [innerWidth - 16, room] : null;
    };
    let hSize = 'm';
    try { hSize = JSON.parse(localStorage.getItem(H_SIZE_KEY) || '"m"'); } catch (e) {}
    const setSize = (v, save) => {
        hSize = v;
        const wh = narrow.matches ? null : Array.isArray(v) ? v : sizeOf(v);   // 좁은 화면은 CSS 가 아래 칸 크기를 정한다
        hist.classList.toggle('is-sized', !! wh);
        hist.style.width = wh ? Math.min(wh[0], innerWidth - 16) + 'px' : '';
        hist.style.height = wh ? wh[1] + 'px' : '';
        root.querySelectorAll('[data-h-size]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.hSize === v)));
        if ( save ) try { localStorage.setItem(H_SIZE_KEY, JSON.stringify(v)); } catch (e) {}
        if ( ! hist.hidden ) fit(hist);
    };
    // 모서리를 끌어 바꾼 크기 — 손을 뗄 때 크기가 달라졌으면 「직접」 으로 남긴다(단추는 하나도 눌리지 않은 모양)
    let dragFrom = null;
    hist.addEventListener('pointerdown', () => { if ( ! narrow.matches ) dragFrom = [hist.offsetWidth, hist.offsetHeight]; });
    k.on(window, 'pointerup', () => {
        if ( ! dragFrom ) return;
        const now = [hist.offsetWidth, hist.offsetHeight], from = dragFrom; dragFrom = null;
        if ( Math.abs(now[0] - from[0]) > 2 || Math.abs(now[1] - from[1]) > 2 ) setSize(now, true);
    });
    // 이어서 묻기 쓰던 글 — 문의마다 이 브라우저(localStorage)에. 판을 닫았다 열어도 · 새로고침해도 남고, 보내면 지운다 (1.0.15, csh 콕바 요청 2026-11-06)
    const fuKey = (d) => `kokbar.draft.${k.cfg.project || '-'}.fu.${d.dataset.src || '-'}.${d.dataset.askId}`;
    // 이어서 묻기 사진 (1.0.17) — 칸마다 메모리에 두어 판을 닫았다 열어도 남고, 수신기 drafts/fu-<id> 에도 두어 새로고침해도 남는다.
    //    사진이 있는 칸만 표시(localStorage)를 남겨 기록을 그릴 때 칸마다 수신기를 부르지 않는다
    const fuShots = new Map();
    const fuImgKey = (id) => `kokbar.draft.${k.cfg.project || '-'}.fuimg.${id}`;
    const fuEl = (id) => [...list.querySelectorAll('[data-ask-id]')].find((d) => d.dataset.askId === id && ! d.dataset.src);
    const fuPaint = (d) => {
        const a = fuShots.get(d.dataset.askId) || [], box = d.querySelector('[data-fu-shots]');
        if ( ! box ) return;
        box.hidden = ! a.length;
        box.innerHTML = a.map((src, i) => `<button type="button" class="shot" data-fu-shot-remove="${i}" title="눌러서 빼기" aria-label="사진 ${i + 1} 빼기"><img src="${src}" alt=""></button>`).join('');
        const tag = d.querySelector('[data-fu-draft]'); if ( tag ) tag.hidden = ! (d.querySelector('.fu textarea').value.trim() || a.length);
    };
    const fuSetShots = (id, a) => {
        a.length ? fuShots.set(id, a) : fuShots.delete(id);
        k.draft.images('fu-' + id, a);
        try { a.length ? localStorage.setItem(fuImgKey(id), String(a.length)) : localStorage.removeItem(fuImgKey(id)); } catch (e) {}
        const d = fuEl(id); if ( d ) fuPaint(d);
    };
    const fuGet = (d) => { try { return localStorage.getItem(fuKey(d)) || ''; } catch (e) { return ''; } };
    const fuSave = (d, v) => {
        try { if ( String(v || '').trim() ) localStorage.setItem(fuKey(d), v); else localStorage.removeItem(fuKey(d)); } catch (e) {}
        const tag = d.querySelector('[data-fu-draft]'); if ( tag ) tag.hidden = ! (String(v || '').trim() || fuShots.has(d.dataset.askId));
    };
    const fuRestore = (d) => {
        const t = d.querySelector('.fu textarea');
        if ( ! t || d.dataset.fuInit ) return;
        d.dataset.fuInit = '1';                          // 그린 뒤 한 번만 — 사용자가 접은 것을 다시 펼치지 않는다
        const v = fuGet(d);
        if ( v && ! t.value ) { t.value = v; d.open = true; }
        const tag = d.querySelector('[data-fu-draft]'); if ( tag ) tag.hidden = ! (t.value || v).trim();
        const id = d.dataset.askId;
        let marked = false; try { marked = !! localStorage.getItem(fuImgKey(id)); } catch (e) {}
        if ( fuShots.has(id) ) { fuPaint(d); d.open = true; }
        else if ( marked ) k.draft.load('fu-' + id).then((r) => {
            if ( fuShots.has(id) || ! r.images.length ) return;
            fuShots.set(id, r.images);
            const cur = fuEl(id); if ( cur ) { fuPaint(cur); cur.open = true; }
        });
    };
    hist.addEventListener('paste', async (e) => {
        if ( ! e.target.matches?.('.fu textarea') ) return;
        const fs = pastedImages(e);
        if ( ! fs.length ) return;
        e.preventDefault();
        const id = e.target.closest('[data-ask-id]').dataset.askId, add = [];
        for ( const f of fs ) { const src = await toJpeg(f); if ( src ) add.push(src); }
        if ( add.length < fs.length ) k.toast('warning', '붙여 넣은 그림을 읽지 못했습니다');
        if ( add.length ) fuSetShots(id, [...(fuShots.get(id) || []), ...add]);
    });
    // 보낸 뒤 비우기 — 보내는 동안 새로 쓴 글 · 붙인 사진은 남긴다 (codex 1.0.38 10 · 11차 P1)
    //   보내는 사이 기록을 다시 그렸을 수 있어 d(옛 칸)는 쓰지 않고 id 로 지금 칸을 다시 찾는다 — 없으면 화면은 건드리지 않는다
    //   글칸은 보낸 글 그대로일 때만, 저장된 쓰던 글도 「저장값 = 보낸 글」 일 때만 지운다. 사진은 지금 사진에서 보낸 것만 뺀다
    const fuSent = (d, said, sentImgs) => {
        const id = d.dataset.askId, sent = String(said || '').trim(), cur = fuEl(id), t = cur?.querySelector('.fu textarea');
        const left = [...(fuShots.get(id) || [])];
        for ( const src of sentImgs ) { const i = left.indexOf(src); if ( i >= 0 ) left.splice(i, 1); }
        fuSetShots(id, left);
        if ( t && t.value.trim() === sent ) t.value = '';
        const key = fuKey(cur || d);
        try { if ( (localStorage.getItem(key) || '').trim() === sent ) localStorage.removeItem(key); } catch (e) {}
        const tag = cur?.querySelector('[data-fu-draft]'); if ( tag ) tag.hidden = ! ((t?.value || '').trim() || left.length);
    };
    const followUp = async (d, cancel) => {
        const id = d.dataset.askId, t = d.querySelector('.fu textarea'), v = t.value.trim(), images = cancel ? [] : (fuShots.get(id) || []);
        if ( ! cancel && ! v && ! images.length ) return t.focus();
        t.disabled = true;
        const ok = cancel ? await k.send(`[취소 ${id}] 요청 취소 — 하던 작업을 멈추고, 이미 고친 게 있으면 되돌려 줘.`, { kind: '요청', ctx: null })
            : await k.send(`[이어서 ${id}] ${v || `(사진 ${images.length}장)`}`, { kind: fuKind(id, '질문'), ctx: null, images });
        t.disabled = false;
        if ( ok && ! cancel ) fuSent(d, v, images);
        if ( ok ) k.toast('success', cancel ? '취소를 보냈습니다' : '이어서 물었습니다');
    };

    // ── 단추 클릭 기록 (1.0.49) — 막대 단추를 눌렀다는 사실만 trace 에 남긴다(ev bar.click, btn = 단추 이름). 글 · 선택자 · 화면 값은 싣지 않는다
    const BAR_BTNS = [['[data-history]', 'history'], ['[data-pick]', 'pick'], ['[data-ask]', 'ask'], ['[data-more]', 'more'], ['[data-copy="all"]', 'copy'], ['[data-marks]', 'marks'], ['.is-chat', 'chat'], ['[data-wk-chip]', 'work'], ['.badge', 'kokbar']];
    const barClick = (t) => {
        if ( ! t.closest ) return;
        const hit = BAR_BTNS.find(([sel]) => t.closest(sel));
        if ( hit ) k.trace?.('bar.click', { why: hit[1] });
    };
    // ── 누름 · 키 (막대 안)
    root.addEventListener('click', (e) => {
        const t = e.target;
        barClick(t);
        if ( t.closest('.more-menu') && ! t.closest('[data-marks]') ) { const had = root.activeElement && moreMenu.contains(root.activeElement); moreClose(); if ( had && t.closest('[data-copy]') ) setTimeout(() => moreBtn.focus(), 30); }   // 복사 · 채팅을 고르면 메뉴는 닫힌다
        if ( t.closest('.badge') && narrow.matches ) {
            bar.classList.toggle('is-open'); if ( ! bar.classList.contains('is-open') ) moreClose();
            badge.setAttribute('aria-expanded', bar.classList.contains('is-open'));
            if ( ! pop.hidden ) fit(pop);
            if ( ! hist.hidden ) fit(hist);
            return;
        }
        if ( t.closest('[data-h-close]') ) { closePanels(); return $('[data-history]').focus(); }
        const sb_ = t.closest('[data-star]');
        if ( sb_ ) { e.preventDefault(); const d = sb_.closest('[data-ask-id]'); return void setStar(d.dataset.src || '', d.dataset.askId, sb_.getAttribute('aria-pressed') !== 'true'); }
        if ( t.closest('[data-ask-star]') ) { askStar = ! askStar; return paintAskStar(); }
        const rmPin = t.closest('[data-pin-remove]');
        if ( rmPin ) return removePin(+rmPin.dataset.pinRemove);
        const rmShot = t.closest('[data-shot-remove]');
        if ( rmShot ) { shots.splice(+rmShot.dataset.shotRemove, 1); return renderShots(); }
        const rmFu = t.closest('[data-fu-shot-remove]');
        if ( rmFu ) { const id = rmFu.closest('[data-ask-id]').dataset.askId; return fuSetShots(id, (fuShots.get(id) || []).filter((_, i) => i !== +rmFu.dataset.fuShotRemove)); }
        const chip = t.closest('.kinds [data-kind]');   // 문의 칸의 종류 칩만 — 기록의 종류 꼬리표 · 답 상자(data-kind)를 누른 것은 아니다 (1.0.38)
        if ( chip ) {
            kind = chip.dataset.kind; kindLocked = true;
            if ( kind === '업무' && ! ta.value.trim() ) { ta.value = WORK_TPL; ta.focus(); ta.setSelectionRange(4, 4); }   // 빈 칸이면 틀 — 지우면 그대로 보낸다
            saveText(); return paintKind();
        }
        if ( t.closest('[data-wk-chip]') ) return openWork();
        const ps = t.closest('[data-pins-show]');
        if ( ps ) return pinsShow(ps.dataset.pinsShow);
        if ( t.closest('.h-shot') ) return t.classList.toggle('is-big');
        if ( t.closest('[data-info]') ) { forge = ! forge; if ( forge ) loadAbout(); else paintAbout(); fit(pop); return ta.focus(); }
        const al = t.closest('[data-align]');
        if ( al ) { setAlign(al.dataset.align, true); paintAbout(); fit(pop); return; }
        if ( t.closest('[data-update-copy]') ) return void copyText(updateGuide()).then((ok) => k.toast(ok ? 'success' : 'error', ok ? '업데이트 안내를 복사했습니다 — 이 프로젝트의 작업 세션에 붙여 넣으세요' : '복사하지 못했습니다'));
        if ( t.closest('[data-update]') ) { ta.value = updateText(); kind = '요청'; kindLocked = true; paintKind(); return sendAsk().then((ok) => { if ( ok ) loadAbout(); }); }
        const dn = t.closest('[data-done]');
        if ( dn ) { dn.disabled = true; return k.done(dn.closest('[data-ask-id]').dataset.askId).then((ok) => { dn.disabled = false; if ( ok ) { k.toast('success', '완료로 닫았습니다'); openHistory(true); } }); }
        const mk = t.closest('[data-mark]');
        if ( mk ) { mk.disabled = true; return k.mark(mk.dataset.mark, mk.closest('[data-ask-id]').dataset.askId).then((ok) => { mk.disabled = false; if ( ok ) k.toast('success', mk.dataset.mark === '완료' ? '완료로 닫았습니다' : '나중에 묶음으로 옮겼습니다'); }); }
        const fa = t.closest('[data-fa]');
        if ( fa ) return faAct(fa);
        const fu = t.closest('[data-fu], [data-cancel]');
        if ( fu ) return followUp(fu.closest('[data-ask-id]'), fu.hasAttribute('data-cancel'));
        if ( t.closest('[data-h-more]') ) {
            // 펼쳐 둔 문의와 스크롤 자리는 지킨다
            const opened = [...list.querySelectorAll('details[open]')].map((x) => x.dataset.askId), top = list.scrollTop;
            hLimit = Math.min(500, hLimit + 30);
            return openHistory(true).then(() => { opened.forEach((id) => list.querySelector(`details[data-ask-id="${window.CSS.escape(id)}"]`)?.setAttribute('open', '')); list.scrollTop = top; });
        }
        const kt = t.closest('[data-h-kind]');
        if ( kt ) {
            hLimit = 30; hOwn = false; hKind = kt.dataset.hKind;
            root.querySelectorAll('[data-h-kind]').forEach((b) => b.classList.toggle('is-on', b === kt));
            return openHistory();
        }
        const sz = t.closest('[data-h-size]');
        if ( sz ) return setSize(sz.dataset.hSize, true);
        if ( t.closest('[data-more]') ) {
            if ( ! moreMenu.hidden ) return moreClose();
            moreOpen(); return void moreItems()[0]?.focus();
        }
        if ( t.closest('[data-marks]') ) {
            moreClose();
            if ( ! mkMenu.hidden ) return mkClose();
            closePanels(); mkMenu.hidden = false; dock(); mkBtn.setAttribute('aria-expanded', 'true'); fit(mkMenu); mkPaint();
            return void $(`[data-mk-mode="${mkMode}"]`)?.focus();
        }
        const mg = t.closest('[data-mk-go]');
        if ( mg ) return mkFocus(mg.dataset.mkGo);
        const mm = t.closest('[data-mk-mode]');
        if ( mm ) return mkSetMode(mm.dataset.mkMode);
        const sb = t.closest('[data-h-src]');
        if ( sb ) {
            hSrc = sb.dataset.hSrc; hSrcBack = null; hLimit = 30; hOwn = false;
            try { localStorage.setItem(H_SRC_KEY, JSON.stringify(hSrc)); } catch (e) {}
            paintSrcTabs();
            return openHistory();
        }
        const ft = t.closest('[data-h-filter]');
        if ( ft ) {
            hFilter = ft.dataset.hFilter;
            root.querySelectorAll('[data-h-filter]').forEach((b) => b.classList.toggle('is-on', b === ft));
            // 「먼저 보기」 가 확인 필요를 열며 비운 출처 — 확인 필요를 끄면 고른 출처로 되돌린다 (1.0.41 F163)
            if ( hFilter !== 'need' && hSrcBack !== null ) { hSrc = hSrcBack; hSrcBack = null; hLimit = 30; paintSrcTabs(); return openHistory(); }
            return renderHistory();
        }
        if ( t.closest('[data-need-open]') ) return needOpen();
        if ( t.closest('[data-logs]') ) return logsBox.hidden ? openLogs() : (logsBox.hidden = true, $('[data-logs]').setAttribute('aria-expanded', 'false'), openPop(false));
        if ( t.closest('[data-lg-close]') ) { logsBox.hidden = true; $('[data-logs]').setAttribute('aria-expanded', 'false'); return openPop(false); }
        const lk = t.closest('[data-lg-kind]');
        if ( lk ) { lgKind = lk.dataset.lgKind; root.querySelectorAll('[data-lg-kind]').forEach((b) => b.setAttribute('aria-pressed', String(b === lk))); return renderLogs(); }
        const lt = t.closest('[data-lg-time]');
        if ( lt ) { lgTime = +lt.dataset.lgTime; root.querySelectorAll('[data-lg-time]').forEach((b) => b.setAttribute('aria-pressed', String(b === lt))); return renderLogs(); }
        if ( t.closest('[data-lg-dl]') ) return downloadLogs();
        if ( t.closest('[data-lg-attach]') ) return attachLogs();
        if ( t.closest('[data-lg-att-x]') ) { logAtt = null; return paintLogAtt(); }
        if ( t.closest('[data-history]') ) {
            hLimit = 30; hOwn = false;
            if ( ! hist.hidden ) return closePanels();
            if ( k.linked === false && k.cfg.historyUrl ) return void open(k.cfg.historyUrl, '_blank', 'noopener');
            return openHistory();
        }
        if ( t.closest('[data-pick]') ) { closePanels(); return picking ? stopPicking(true) : startPicking(); }
        if ( t.closest('[data-shot]') ) return captureShot();
        if ( t.closest('[data-send]') ) return sendAsk();
        if ( t.closest('[data-ask]') ) {
            if ( picking ) { stopPicking(true); if ( ! pins.length ) openPop(true); return; }
            return pop.hidden ? openPop(true) : closePanels();
        }
        const cp = t.closest('[data-copy]');
        if ( cp ) return copy(cp.dataset.copy);
    });
    root.addEventListener('input', (e) => { if ( e.target.matches?.('.fu textarea') ) fuSave(e.target.closest('[data-ask-id]'), e.target.value); });
    // 찾기 (1.0.24) — 수신기가 글 · 세션 답 · 번호 · 화면을 띄어쓰기 무시로 찾는다. 0.3초 쉬면 다시 읽는다
    // 1.0.33 (csh 2026-11-24) — 찾기 칸은 늘 떠 있지 않고 머리의 돋보기를 눌러야 나온다. 다시 누르거나 칸에서 Esc 면 닫고 찾기를 푼다
    let qTimer = 0;
    const qBox = $('[data-h-q]'), qBtn = $('[data-h-find]');
    const setFind = (on) => {
        qBox.hidden = ! on; qBtn.setAttribute('aria-expanded', on);
        if ( on ) { qBox.focus(); return; }
        clearTimeout(qTimer);
        qBox.value = '';
        if ( hQ ) { hQ = ''; hLimit = 30; openHistory(true); }
    };
    qBtn.addEventListener('click', () => setFind(qBox.hidden));
    // 찾기 칸의 Esc 는 기록 판까지 가지 않는다 — 한글 조합을 끝내는 Esc 도 (codex 1.0.33)
    qBox.addEventListener('keydown', (e) => { if ( e.key !== 'Escape' ) return; e.stopPropagation(); if ( e.isComposing ) return; e.preventDefault(); setFind(false); qBtn.focus(); });
    root.addEventListener('input', (e) => {
        const box = e.target;   // 섀도 DOM 에서는 보낸 뒤 e.target 이 비므로 먼저 잡는다
        if ( ! box.matches?.('[data-h-q]') ) return;
        clearTimeout(qTimer);
        // 그사이 기록 판을 닫았으면 다시 열지 않는다 — 찾는 말만 남기고 다음에 열 때 반영 (claude 1.0.33)
        qTimer = setTimeout(() => { const v = box.value.trim(); if ( v === hQ ) return; hQ = v; hLimit = 30; hOwn = false; if ( ! hist.hidden ) openHistory(true); }, 300);
    });
    root.addEventListener('input', (e) => { if ( e.target === ta ) { if ( ! kindLocked ) { kind = guessKind(ta.value); paintKind(); } saveText(); } });
    root.addEventListener('keydown', (e) => {
        if ( e.target === ta && e.key === 'Enter' && (e.ctrlKey || e.metaKey) ) { e.preventDefault(); sendAsk(); }
        else if ( e.target.matches('.fu textarea') && e.key === 'Enter' && ! e.shiftKey && ! e.isComposing ) { e.preventDefault(); followUp(e.target.closest('[data-ask-id]')); }
        else if ( e.key === 'Tab' && ! moreMenu.hidden && (e.target === moreBtn || moreMenu.contains(e.target)) ) moreClose();
        else if ( e.key === 'Escape' && ! moreMenu.hidden ) { e.stopPropagation(); e.preventDefault(); moreClose(); moreBtn.focus(); }
        else if ( ! moreMenu.hidden && ['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key) && (e.target === moreBtn || moreMenu.contains(e.target)) ) {
            e.preventDefault(); const it = moreItems(), cur = it.indexOf(e.composedPath()[0]);
            it[e.key === 'Home' ? 0 : e.key === 'End' ? it.length - 1 : e.key === 'ArrowDown' ? (cur + 1) % it.length : (cur - 1 + it.length) % it.length]?.focus();
        }
        else if ( e.key === 'ArrowDown' && e.target === moreBtn ) { e.preventDefault(); moreOpen(); moreItems()[0]?.focus(); }
        else if ( e.key === 'Escape' && ! mkMenu.hidden ) { e.stopPropagation(); e.preventDefault(); mkClose(); (mkBtn.getClientRects().length ? mkBtn : moreBtn).focus(); }
        else if ( e.key === 'Escape' && ! logsBox.hidden ) { e.stopPropagation(); e.preventDefault(); logsBox.hidden = true; $('[data-logs]').setAttribute('aria-expanded', 'false'); openPop(false); $('[data-logs]').focus(); }
        else if ( e.key === 'Escape' && (! pop.hidden || ! hist.hidden) ) { e.stopPropagation(); e.preventDefault(); closePanels(); $('[data-ask]').focus(); }
        else if ( e.target === badge && (e.key === 'Enter' || e.key === ' ') ) { e.preventDefault(); badge.click(); }
    });
    // 바깥을 누르면 문의 칸 · 기록을 닫는다
    // 화면이 누름을 가로채도(stopPropagation) 닫히게 캡처 단계의 pointerdown 으로 본다
    k.on(document, 'pointerdown', (e) => { if ( ! e.composedPath().includes(host) ) closePanels(); }, true);
    k.on(window, 'resize', () => { if ( ! pop.hidden ) fit(pop); if ( ! hist.hidden ) setSize(hSize); });

    // 좁은 화면 — 배지가 펼치기 단추가 된다
    const narrow = matchMedia('(max-width:768px)');
    const syncNarrow = () => {
        moreClose();
        if ( narrow.matches ) { badge.setAttribute('role', 'button'); badge.tabIndex = 0; badge.setAttribute('aria-expanded', bar.classList.contains('is-open')); badge.setAttribute('aria-label', '콕바 — 눌러서 펼치고 접는다'); }
        else { ['role', 'tabindex', 'aria-expanded', 'aria-label'].forEach((a) => badge.removeAttribute(a)); bar.classList.remove('is-open'); }
    };
    syncNarrow();
    k.on(narrow, 'change', syncNarrow);

    // ── 연결 · 처리 중 표시 (코어가 부른다)
    // 연결 표시 (1.0.39) — st: up · down(끊김 · 다시 시도 중) · wrong(같은 주소에 다른 프로젝트 수신기). 끊기면 처리 중 · 답 옴 보다 끊김이 앞선다
    const LINK_TIP = { up: '수신기 연결됨 — 「문의」가 작업 세션 수신기로 바로 갑니다', down: '연결 끊김 · 다시 시도 중 — 「문의」는 클립보드 복사로 대신합니다', wrong: '연결 끊김 — 같은 주소에 다른 프로젝트의 수신기가 있습니다' };
    const whyKnown = () => k.linkWhy === k.whyOrigin || k.linkWhy === '수신기가 응답하지 않음';
    const linkTip = () => k.linkSt === 'wrong' ? LINK_TIP.wrong + (k.wrongProject ? ` (${k.wrongProject})` : '') : k.linked || ! whyKnown() ? LINK_TIP[k.linked ? 'up' : 'down'] : '연결 끊김 · ' + k.linkWhy + ' — 「문의」는 클립보드 복사로 대신합니다';
    const SENT_TEXT = { busy: '처리 중', done: '답 옴' }, SENT_TIP = { busy: '세션이 요청을 받아 처리하는 중 — 답이 오면 바뀐다', done: '세션의 답이 왔다' };
    const paintLink = (ok, st) => {
        if ( ok ) k.bar_confirm?.();   // 저장됐는지 모르는 보내기가 있으면 같은 cid 로 확인 (1.0.41, F150)
        st = st || (ok ? 'up' : 'down');
        bar.classList.toggle('is-linked', ok); bar.classList.toggle('is-unlinked', ! ok);
        bar.dataset.link = st;
        $('.dot').classList.toggle('is-on', ok);
        $('[data-ask]').setAttribute('aria-label', ok ? '문의' : '문의 — ' + (st === 'wrong' ? '다른 프로젝트 수신기' : '연결 끊김'));
        $('[data-ask]').dataset.tip = ok ? '문의 — 작업 세션 수신기가 받는 중 · 「보내기」로 바로 전달' : '문의 — ' + linkTip().replace(' — 「문의」는', ' · 「보내기」는');
        const note = $('[data-link-note]');
        if ( note ) {
            note.hidden = ok; note.textContent = ok ? '' : linkTip();
            // 원인을 모르거나(응답 없음) 허용 목록 문제면 수신기가 적은 이유를 볼 수 있게 /trace 링크 (1.0.46 K1)
            if ( ! ok && st === 'down' && k.ask && (k.linkWhy === k.whyOrigin || ! whyKnown()) ) {
                const a = document.createElement('a'); a.href = k.ask + '/trace'; a.target = '_blank'; a.rel = 'noopener'; a.textContent = '수신기 /trace 에서 원인 보기 ↗';
                note.append(' · ', a);
            }
        }
        badge.title = ok && bar.dataset.sent ? SENT_TIP[bar.dataset.sent] : linkTip();
        badge.setAttribute('aria-label', '콕바 — ' + (ok ? '연결됨' : st === 'wrong' ? '다른 프로젝트 수신기' : '연결 끊김 · 다시 시도 중'));
        if ( ! pop.hidden ) fit(pop);
    };
    const paintSent = (state, n) => {
        if ( state ) bar.dataset.sent = state; else delete bar.dataset.sent;
        const pend = $('[data-history] .pend'); pend.textContent = state === 'busy' ? String(n || 1) : '';   // 기록 단추 모서리 — 처리 중 건수 (1.0.49)
        $('[data-label]').textContent = SENT_TEXT[state] || k.cfg.label;
        badge.title = (k.linked && SENT_TIP[state]) || (k.linked === null ? '세션 수신 확인 중' : linkTip());
    };
    badge.title = '세션 수신 확인 중';

    // 채팅 단추 — 「문의」 앞에 끼운다. tip 을 주면 아이콘 단추(이름은 data-tip · aria-label)
    //  1.0.49 — 단추는 ⋯ 메뉴 안 줄(아이콘 + 이름)로 들어간다. label 이 이름
    const addButton = (html, onClick, tip, label) => {
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'btn mi'; b.setAttribute('role', 'menuitem'); b.tabIndex = -1;
        b.innerHTML = html + `<span class="ml">${esc(label || (tip || '').split(' — ')[0])}</span>`; b.onclick = onClick;
        if ( tip ) b.setAttribute('aria-label', (label || tip.split(' — ')[0]));
        moreMenu.append(b);
        return b;
    };

    // ── 창 안에서 짚기 · 적기 (1.0.37, csh 「모달 같은 거나 select box 도 잘 선택되게」)
    //    창이 열린 채 짚거나 판을 열면 막대 · 겉층을 그 창 안으로 옮긴다 — 포커스를 가두는 창(부트스트랩 · focus-trap)이 막대 칸을 창 안으로 보고,
    //    showModal 창(최상위 층 + 창 밖 inert)에서도 막대를 누를 수 있다. 옮긴 동안 막대 안 키 · 누름은 창까지 올려 보내지 않는다(Esc 가 창을 닫지 않게)
    const STOP = ['keydown', 'keyup', 'keypress', 'pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click', 'focusin', 'focusout', 'touchstart'];
    const stopOut = (e) => e.stopPropagation();
    const activeModal = () => nativeModal() || [...document.querySelectorAll('[aria-modal="true"], .modal, dialog[open]')].filter((b) => ! ours(b) && boxShown(b) && b.getBoundingClientRect().width).at(-1) || null;
    let docked = null;
    // 마지막으로 포커스된 막대 칸 (1.0.38, React 관찰 B) — React 가 포털 창을 먼저 지우면(막대도 같이 떨어짐) activeElement 가 비어 dock 이 포커스를 못 돌렸다.
    //   막대 안 focusin 마다 기억하고, 막대 밖으로 나가면(relatedTarget 이 밖 · 한 틈 뒤에도 막대가 붙어 있는데 포커스 없음) 잊는다. 창과 같이 떨어지며 생긴 focusout 은 잊지 않는다
    let lastFo = null;
    root.addEventListener('focusin', (e) => { lastFo = e.composedPath()[0] || e.target; });
    root.addEventListener('focusout', (e) => {
        const to = e.relatedTarget;
        if ( to ) { if ( ! root.contains(to) ) lastFo = null; return; }
        setTimeout(() => { if ( host.isConnected && ! root.activeElement ) lastFo = null; }, 0);   // 떼어지며 나는 focusout 은 막대가 아직 붙어 있을 때 온다 — 한 틈 뒤에 본다
    });
    // 막대 자리를 막대가 받나 — 배지 가운데 점의 elementFromPoint. 배지가 안 보이거나 화면 밖이면 모른다(null)
    const barHit = () => {
        const bd = [root.querySelector('.badge'), root.querySelector('[data-ask]')].find((x) => x?.getClientRects().length), r = bd?.getBoundingClientRect();
        if ( ! r || ! r.width || ! r.height ) return null;
        const x = r.left + r.width / 2, y = r.top + r.height / 2;
        if ( x < 0 || y < 0 || x >= innerWidth || y >= innerHeight ) return null;
        const e = document.elementFromPoint(x, y);
        return e ? e === host : null;
    };
    // 바깥에 있는 막대가 창 때문에 막혔나 (1.0.40) — 조상 inert · body/html pointer-events:none(Radix · MUI) · 막대 자리를 창 덮개가 받음
    const barBlocked = () => {
        if ( host.parentElement?.closest('[inert]') ) return true;
        if ( [document.body, document.documentElement].some((e) => e && getComputedStyle(e).pointerEvents === 'none') ) return true;
        return barHit() === false;
    };
    // 옮겨 들어가면 막대가 잘리는 창 — 상자가 overflow hidden 이고 transform · translate 로 fixed 의 기준이 되면 막대 · 겉층이 그 안에서 잘린다(관리자 앱 1.0.39).
    //   그런 창은 기억해 두고 다시 옮기지 않는다. 창 요소가 지워지면 잊는다(WeakSet — 닫아도 DOM 에 남는 창은 계속 기억)
    const clipsBar = new WeakSet();
    let dockWhy = '', dockScroll = null, stopKept = false;   // stopKept — 잘리는 창 곁 바깥에 둔 동안에도 막대 누름 · 키를 창(바깥 누름에 닫히는 Radix 꼴)까지 올려 보내지 않는다
    // 옮긴 동안 상자(사용자 스크롤 칸이 아닌 overflow hidden · clip)가 우리 때문에 스크롤되면 되돌린다 — 겉층 · 막대가 상자 넘침을 만들어
    //   autofocus · scrollIntoView · 막대 칸 포커스가 상자를 옆으로 밀었다 (관리자 앱 1.0.39 「모달 내용이 왼쪽으로 밀림」)
    const noUserScroll = (b) => { const cs = getComputedStyle(b); return /hidden|clip/.test(cs.overflowX) && /hidden|clip/.test(cs.overflowY); };
    const keepScroll = () => { const s = dockScroll; if ( s && s.box === docked && (s.box.scrollLeft !== s.l || s.box.scrollTop !== s.t) ) { s.box.scrollLeft = s.l; s.box.scrollTop = s.t; } };
    const dock = () => {
        if ( ! host.isConnected && ! docked ) return;
        // 바깥을 막는 창 (1.0.39, csh 「모달은 짚기를 잘 못한다」) — Radix · MUI 식 포털 창은 열 때 body 의 다른 자식(우리 막대 · 겉층 포함)에 aria-hidden · inert 를 붙이고
        //   body 에 pointer-events:none 을 건다. 그러면 막대 단추를 아예 못 누른다(바쁠 때만 창 안으로 옮기던 1.0.37 dock 은 짚기를 켜기 전이라 소용없었다).
        //   우리 요소에 붙은 것은 걷는다
        [host, k.layerHost].forEach((h) => { if ( h.hasAttribute('inert') ) h.removeAttribute('inert'); if ( h.getAttribute('aria-hidden') === 'true' ) h.removeAttribute('aria-hidden'); });
        // 언제 창 안으로 옮기나 (1.0.40, 관리자 앱 신고) — showModal 창은 늘(바깥이 inert). 그 밖의 창은 바쁠 때(짚기 · 판 열림 · 1.0.38 과 같다) 또는
        //   바깥 막대가 실제로 막혔을 때만(barBlocked). 1.0.39 는 창만 열려도 옮겨, 잘리는 창(overflow hidden + translate)에서 막대가 안 보이고 내용이 밀렸다.
        //   막혀서 옮긴 창은 그 창이 열려 있는 동안 그대로 둔다(안에서는 막힘을 다시 잴 수 없다)
        const busy = picking || ! pop.hidden || ! hist.hidden || ! mkMenu.hidden || ! moreMenu.hidden || !! actBox;
        const nat = nativeModal(), m = nat || activeModal();
        let why = '';
        if ( nat ) why = 'native';
        else if ( m && ! clipsBar.has(m) ) why = docked === m && dockWhy === 'blocked' ? 'blocked' : busy ? 'busy' : (docked ? false : barBlocked()) ? 'blocked' : '';
        const want = why ? m : null;
        if ( stopKept && ! (m && clipsBar.has(m)) ) { stopKept = false; if ( ! docked ) STOP.forEach((t) => { host.removeEventListener(t, stopOut); k.layerHost.removeEventListener(t, stopOut); }); }
        if ( want === docked && host.isConnected && k.layerHost.isConnected ) { dockWhy = why; if ( docked ) keepScroll(); return; }
        const lost = ! host.isConnected;   // 창과 같이 문서에서 떨어졌다 — 포커스가 이미 풀렸다
        const fo = host.shadowRoot?.activeElement || root.activeElement || (lost && lastFo && root.contains(lastFo) ? lastFo : null);
        const toBody = (keep) => {
            document.body.append(k.layerHost);
            if ( slot ) { host.classList.replace('k-float', 'k-slot'); slot.append(host); } else document.body.append(host);
            if ( ! keep ) STOP.forEach((t) => { host.removeEventListener(t, stopOut); k.layerHost.removeEventListener(t, stopOut); });
            stopKept = !! keep;
        };
        if ( docked && docked !== want && dockScroll?.box === docked ) { keepScroll(); docked.removeEventListener('scroll', keepScroll); }
        dockScroll = null;
        if ( want ) {
            const s0 = { box: want, l: want.scrollLeft, t: want.scrollTop };
            want.append(k.layerHost, host);
            if ( slot ) host.classList.replace('k-slot', 'k-float');
            if ( ! docked && ! stopKept ) STOP.forEach((t) => { host.addEventListener(t, stopOut); k.layerHost.addEventListener(t, stopOut); });   // 겉층(핀 · 핀 판)도 — 창의 포커스 가두기 · Esc 가 핀 판을 못 건드리게 (React 시험 1.0.37 h1)
            docked = want; dockWhy = why;
            fixShift();
            if ( ! nat && barHit() === false ) {   // 옮긴 자리에서 막대가 잘린다 — 바깥으로 되돌리고 이 창에는 다시 옮기지 않는다 (관리자 앱 1.0.39)
                clipsBar.add(want); toBody(true); docked = null; dockWhy = ''; fixShift();
                if ( want.scrollLeft !== s0.l || want.scrollTop !== s0.t ) { want.scrollLeft = s0.l; want.scrollTop = s0.t; }
            } else if ( noUserScroll(want) ) {
                dockScroll = s0; keepScroll(); want.addEventListener('scroll', keepScroll);
            }
        } else {
            toBody();
            if ( docked && ! docked.isConnected ) actClose();   // 창이 지워지면 핀 판도 닫는다 (React 시험 1.0.37 h2)
            docked = null; dockWhy = '';
            fixShift();
        }
        // 옮기면 포커스가 풀린다 — 적던 칸으로 돌려놓는다. 떨어졌다 돌아온 때는 그 칸이 보이고, 그사이 페이지가 다른 칸에 포커스를 주지 않았을 때만 (창을 연 단추로 돌려주는 앱을 이기지 않게)
        if ( fo && ( ! lost || (shown(fo) && ! fo.disabled && (! document.activeElement || document.activeElement === document.body || document.activeElement === host)) ) ) fo.focus?.({ preventScroll: true });
    };
    // 창에 transform 이 있으면 안의 fixed 가 그 창 기준이 된다 — 재어서 되돌려 놓는다(겉층 · 막대 둘 다). 창이 잘라 내는(overflow) 것은 못 막는다 (codex 1.0.37 2차)
    const fixShift = () => {
        let dx = 0, dy = 0;
        if ( docked ) { const p = document.createElement('div'); p.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;visibility:hidden;pointer-events:none'; docked.append(p); const r = p.getBoundingClientRect(); p.remove(); dx = r.left; dy = r.top; }
        const on = !! (dx || dy), W = document.documentElement.clientWidth, H = document.documentElement.clientHeight;
        const right = host.classList.contains('k-right'), left = host.classList.contains('k-left');
        const key = on ? `${dx},${dy},${W},${H},${right},${left}` : '';
        if ( host._shiftKey === key ) return;
        host._shiftKey = key;
        const v = on ? `${-dx}px ${-dy}px` : '';
        host.style.translate = v; k.layerHost.style.translate = v;
        // 기준이 창이라 % · inset 이 창 크기를 따른다 — 화면 크기(스크롤 막대 뺀 clientWidth)로 바꿔 둔다
        Object.assign(k.layerHost.style, on ? { inset: 'auto', left: '0', top: '0', width: W + 'px', height: H + 'px' } : { inset: '', left: '', top: '', width: '', height: '' });
        Object.assign(host.style, on ? (right ? { left: 'auto', right: `calc(100% - ${W - 10}px)` } : left ? { left: '', right: '' } : { left: W / 2 + 'px', right: '' }) : { right: '', left: '' });
    };
    { const t = setInterval(() => { dock(); if ( docked ) fixShift(); }, 250); k.keep(() => clearInterval(t)); }

    return {
        icon: (name) => ICON[name] || '',
        host, root, paintLink, paintSent, decorate, addButton,
        paintDraftFail: (w) => { if ( w === 'ask' ) paintDraft(); },
        open: (what) => what === 'history' ? (hOwn = false, hLimit = 30, openHistory()) : openPop(true),
        // 페이지 어디서든 붙여넣기 · 끌어놓기로 온 그림 — 문의 칸을 열고 붙인다 (포커스는 건드리지 않는다)
        paste: (files) => { if ( pop.hidden ) openPop(false); return addImages(files); },
        setDraft: (text) => { if ( pop.hidden ) openPop(false); ta.value = String(text ?? ''); ta.dispatchEvent(new Event('input', { bubbles: true })); },
        getDraft: () => ta.value,
        focus: () => { if ( pop.hidden ) openPop(false); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); },
        destroy: () => {
            if ( picking ) stopPicking(false);
            pins.forEach((p) => p.mark.remove());
            host.remove();
            if ( slotPos !== null ) slot.style.position = slotPos;
        },
    };
}
