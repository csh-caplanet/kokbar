/* ── preset: atelier — Atelier(배포 전 공방) · 375 보고서 ──
 * 막대는 윗줄(#top) 또는 보고서의 #kokbar-slot 가운데. 「지금 보는 자리」 줄은 페이지가 window.KOKBAR_CHAT_CONTEXT 로 준다.
 * 세션의 답 (2026-12-04 연동 link 1) — data-chat-notes 값이 있으면 그대로. 비면:
 *   수신기가 페이지와 같은 출처(forge Atelier 의 v1 — askUrl = <Atelier>/__at/v1, /notes 를 말한다)면 askUrl + /notes · 감독 확인 기록 없음 · LITE_OFF 주소 안 부름,
 *   다른 출처(관리자 앱 작업대 8888 → 수신기 8889 — 문의 폴더와 답 폴더가 따로)면 옛 계약 그대로 페이지 서버의 /__notes · /__checked.
 */
PRESETS.atelier = {
    mount: ['#kokbar-slot', '#top'],   // 보고서의 칸이 먼저
    notesUrl: (askUrl) => atlNotes(askUrl, location.origin),
    checkedUrl: (askUrl) => atlNotes(askUrl, location.origin) === '/__notes' ? '/__checked' : '',   // 진행 중 항목의 감독 확인 기록 (1.0.6) — 관리자 앱 작업대만
    lite: (askUrl) => atlNotes(askUrl, location.origin) !== '/__notes',   // forge Atelier v1(같은 출처) 에는 /draft · /done · /activity · /context 가 없다 (util LITE_OFF)
    chatTitle: 'Atelier 세션',
    // Atelier 도 --color-* 를 정의해 둔다 — 관리자 앱 preset 과 같은 값(그 preset 이 없는 배포판에서도 돈다)
    vars: { '--kokbar-surface': 'var(--color-surface)', '--kokbar-text': 'var(--color-text)', '--kokbar-muted': 'var(--color-muted-text)',
        '--kokbar-line': 'var(--color-border)', '--kokbar-sunken': 'var(--h-sunken)', '--kokbar-primary': 'var(--primary)' },
};
