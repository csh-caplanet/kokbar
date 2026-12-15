/* ── 글 → 읽기 쉬운 HTML (1.0.10) — 기록 · 채팅의 세션 답, 수신기 /inbox 가 같이 쓴다 ──
 * 먼저 전부 이스케이프하고 그 위에 모양만 입힌다 — 글 안의 HTML 은 글자 그대로 보인다.
 *   [제목] 줄 → 작은 제목 · 「· 」「- 」「• 」 줄 → 글머리 · ① ② … · (가) (나) … · 1) 2) → 번호 줄(글 중간에 있어도 줄을 나눈다)
 *   지금: · 계획: · 정할 것: … (줄 머리의 짧은 이름 + 콜론) → 굵은 이름표 · [추천] → 배지 · 주소 → 링크 · `코드` · 파일 경로 → 고정폭 · **굵게**
 *   fold 가 있으면 그 수보다 덩어리가 많을 때 앞 덩어리만 보이고 나머지는 「더 보기」 로 접는다.
 * 정본은 server/kokbar_server/fmt.js 한 곳 — web/build.py 가 막대에 묶고, inbox.py 가 /inbox 에 그대로 넣는다.
 */
var FMT_LABELS = '지금|계획|변경|원인|결과|확인|정할 것|남은 것|남은 일|다음|예외|주의|위험|좋은 점|추천|바꾼 곳|고친 곳|이유|질문|답|요약|결론|예';
function fmtText(src, opts) {
    opts = opts || {};
    var E = function (s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); };
    var text = String(src == null ? '' : src).replace(/\r\n?/g, '\n').replace(/\u0000/g, '');
    // 글 중간의 번호 · 이름표 앞에서 줄을 나눈다 — 「계획: ① … ② …」 처럼 한 줄에 몰린 답
    text = text.replace(/([^\n])[ \t]+(?=[①-⑳][ \t]?\S)/g, '$1\n')
        .replace(/([^\n])[ \t]+(?=\((?:[가-하]|\d{1,2})\)[ \t]\S)/g, '$1\n')
        .replace(new RegExp('([.!?。]|다\\.|니다)[ \\t]+(?=(?:' + FMT_LABELS + ')[ \\t]?:(?:\\s|$))', 'g'), '$1\n');
    var inline = function (raw) {
        var keep = [], put = function (h) { keep.push(h); return '\u0000' + (keep.length - 1) + '\u0000'; };
        // 코드 · 주소 · 파일 경로는 원문에서 먼저 떼어 따로 이스케이프한다 — 이스케이프한 글(&amp; 등)을 정규식이 자르지 않게
        var s = E(String(raw)
            .replace(/`([^`\n]+)`/g, function (m, c) { return put('<code>' + E(c) + '</code>'); })
            .replace(/\bhttps?:\/\/[^\s<>"'`]+/g, function (u) {
                var tail = (u.match(/[.,;:)\]」』]+$/) || [''])[0]; u = u.slice(0, u.length - tail.length);
                return put('<a href="' + E(u) + '" target="_blank" rel="noopener">' + E(u) + '</a>') + tail;
            })
            .replace(/(^|[\s(「])((?:~\/|\.{1,2}\/|\/)?[\w.@-]+(?:\/[\w.@-]+)+\.[A-Za-z0-9]{1,6}(?::\d+)?)(?=$|[\s),.」:;])/g, function (m, a, p) { return a + put('<code>' + E(p) + '</code>'); }))
            .replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>')
            .replace(/\[(추천|recommended)((?:[,·][^\]\n]{1,20})?)\]/gi, '<span class="fx-rec">$1$2</span>')
            .replace(new RegExp('^((?:' + FMT_LABELS + ')|[가-힣A-Za-z][가-힣A-Za-z0-9 ·]{0,9})[ \\t]?:(?=[ \\t]|$)'), '<b class="fx-k">$1</b>');
        return s.replace(/\u0000(\d+)\u0000/g, function (m, i) { return keep[+i]; });
    };
    var blocks = [], list = null;
    var flush = function () { if (list) { blocks.push('<' + list.tag + ' class="fx-l">' + list.items.join('') + '</' + list.tag + '>'); list = null; } };
    var item = function (tag, html) { if (!list || list.tag !== tag) { flush(); list = { tag: tag, items: [] }; } list.items.push('<li>' + html + '</li>'); };
    text.split('\n').forEach(function (line) {
        var t = line.trim(), m;
        if (!t) { flush(); return; }
        if ((m = t.match(/^\[([^\]\n]{1,40})\][ \t]*(.*)$/)) && !/^(추천|recommended)([,·]|$)/i.test(m[1])) {
            flush(); blocks.push('<h5 class="fx-h">' + E(m[1]) + '</h5>');
            if (m[2]) blocks.push('<p>' + inline(m[2]) + '</p>');
            return;
        }
        if ((m = t.match(/^[·•\-*][ \t]+(.+)$/))) { item('ul', inline(m[1])); return; }
        if ((m = t.match(/^([①-⑳]|\((?:[가-하]|\d{1,2})\)|\d{1,2}[.)])[ \t]*(.+)$/))) { item('ul', '<span class="fx-n">' + E(m[1]) + '</span>' + inline(m[2])); return; }
        flush(); blocks.push('<p>' + inline(t) + '</p>');
    });
    flush();
    var fold = opts.fold || 0;
    if (fold && blocks.length > fold + 1) {
        return '<div class="fx">' + blocks.slice(0, fold).join('') + '<details class="fx-more"><summary>더 보기 · ' + (blocks.length - fold) + '덩어리</summary>' + blocks.slice(fold).join('') + '</details></div>';
    }
    return '<div class="fx">' + blocks.join('') + '</div>';
}
