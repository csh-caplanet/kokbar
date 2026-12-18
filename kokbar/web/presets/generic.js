/* ── preset: generic (기본) ──
 * preset 은 화면마다 다른 것만 담는다. 코어는 이름 · 포트 · 선택자를 모른다. 빠진 칸은 generic 것을 쓴다.
 *   label        배지 글자
 *   mount        막대를 가운데 둘 요소의 선택자 — 배열이나 쉼표면 적힌 순서대로 처음 찾은 것 (없으면 화면 위에 떠 있다)
 *   vars         막대 · 채팅에 줄 CSS 변수 { '--kokbar-surface': 'var(--color-surface)' … }
 *   askUrl()     수신기 주소 (data-ask-url 다음, 스크립트 출처 앞)
 *   historyUrl() 「기록 › 전체 보기」 주소 · notesUrl · chatTitle
 *   screen()     화면 이름 · modal() 열린 창 이름 · snapshot() 「전체 복사」 의 지금 화면 줄 배열
 *   describe     짚은 곳 설명에 쓸 선택자 { section, heading, field, fieldLabel }
 *   toast(type, text)  화면 자체 알림을 쓸 때 — 처리했으면 true
 *   bar()        false 를 돌려주면 막대를 그리지 않는다(채팅만)
 */
PRESETS.generic = {
    label: 'LOCAL',
    mount: null,
    vars: {},
    describe: {
        section: '.card, section, dialog, [role="dialog"], form',
        heading: ':scope > header :is(h1, h2, h3, h4), :scope > header, :scope > :is(h1, h2, h3, h4), :scope > legend',
        field: 'label, .field, fieldset',
        fieldLabel: ':scope > span:first-child, :scope > label, :scope > legend',
    },
    screen: () => { const t = document.querySelector('title:not(svg *)'); return t && ign(t) ? MASKED : document.title; },
    modal: () => {
        const m = [...document.querySelectorAll('dialog[open], [role="dialog"], [aria-modal="true"]')].find((x) => shown(x) && ! ours(x) && ! ign(x));   // 가림 창(data-kokbar-ignore)은 열린 창으로 안 친다 (1.0.47)
        return m ? short(m.getAttribute('aria-label') || textSafe(m.querySelector('h1, h2, h3, header')) || '', 40) : '';
    },
    snapshot: () => {
        const lines = [];
        const h1 = [...document.querySelectorAll('h1')].find((x) => shown(x) && ! ours(x) && ! ign(x));
        if ( h1 ) lines.push(`제목: ${short(textSafe(h1), 50)}`);
        const q = [...new URLSearchParams(location.search)].filter((kv) => kv[1] !== '');
        if ( q.length ) lines.push('주소 조건: ' + q.slice(0, 12).map((kv) => `${kv[0]}=${short(kv[1], 30)}`).join(' · '));
        const tabs = [...document.querySelectorAll('[role="tab"][aria-selected="true"]')].filter((t) => shown(t) && ! ign(t));
        if ( tabs.length ) lines.push('켜진 탭: ' + tabs.slice(0, 6).map((t) => short(textSafe(t), 20)).join(' · '));
        return lines;
    },
};
