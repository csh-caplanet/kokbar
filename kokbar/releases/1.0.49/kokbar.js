/*! 콕바 (kokbar) 1.0.49 — 화면을 짚어 작업 세션에 묻는 막대 · 채팅. 한 파일 · 의존성 없음.
 * 이 파일은 forge/kokbar/web/build.py 가 만든다 — 손으로 고치지 않는다. 소스: forge/kokbar/web/
 *   <script src="…/kokbar.js" defer data-enabled="true" data-project="…" data-preset="generic"></script>
 *   data-ask-url(없으면 preset → 스크립트 출처) · data-chat="off" · data-global-paste="off" · data-chat-notes · data-chat-title · data-screen · data-mount · data-history-url · data-label · data-hosts · data-nonce
 *   코드에서: const k = Kokbar.mount({ askUrl, project, preset, context: () => ({…}) }); … k.destroy()
 */
(function (global) {
'use strict';
const VERSION = "1.0.49";
const SCRIPT = document.currentScript;
let SCRIPT_ORIGIN = '';
try { if ( SCRIPT && SCRIPT.src ) SCRIPT_ORIGIN = new URL(SCRIPT.src, location.href).origin; } catch (e) {}
// 이미 다른 콕바가 실렸다(같은 페이지에 태그가 둘) — 다시 정의하지 않고 이 태그만 넘긴다
if ( global.Kokbar && global.Kokbar.mount ) { if ( SCRIPT && global.Kokbar._fromTag ) global.Kokbar._fromTag(SCRIPT); return; }
const CSS = "/* 콕바 — Shadow DOM 안에서만 쓰인다. 바깥에서 바꿀 것은 --kokbar-* 변수뿐이다.\n   host 둘: kokbar-bar(막대 · 문의 칸 · 기록) · kokbar-layer(짚기 표시 · 알림 · 채팅). data-mode 는 코어가 페이지를 보고 단다. */\n:host{all:initial;display:block;\n  --k-surface:var(--kokbar-surface,#fff);--k-text:var(--kokbar-text,#1f2937);--k-muted:var(--kokbar-muted,#4b5563);--k-line:var(--kokbar-line,#e5e7eb);\n  --k-sunken:var(--kokbar-sunken,#f3f4f6);--k-accent:var(--kokbar-accent,#f59e0b);--k-ink:var(--kokbar-accent-ink,#b45309);--k-primary:var(--kokbar-primary,#4318ff);\n  --k-ok:var(--kokbar-ok,#047857);--k-bad:var(--kokbar-danger,#b91c1c);--k-me:var(--kokbar-me,#fff7ed);--k-me-ink:var(--kokbar-me-ink,#7c2d12);--k-q:#0369a1;\n  font:13px/1.45 var(--kokbar-font,system-ui,-apple-system,\"Apple SD Gothic Neo\",\"Malgun Gothic\",sans-serif);color:var(--k-text);color-scheme:light}\n:host([data-mode=dark]){--k-surface:var(--kokbar-surface,#1b1e25);--k-text:var(--kokbar-text,#e6e3dc);--k-muted:var(--kokbar-muted,#a3a7b1);--k-line:var(--kokbar-line,#2b2f3a);\n  --k-sunken:var(--kokbar-sunken,#14161b);--k-ink:var(--kokbar-accent-ink,#fbbf24);--k-primary:var(--kokbar-primary,#a78bff);--k-ok:var(--kokbar-ok,#6ee7b7);\n  --k-bad:var(--kokbar-danger,#fca5a5);--k-me:var(--kokbar-me,#2e2611);--k-me-ink:var(--kokbar-me-ink,#fcd9a8);--k-q:#7dd3fc;color-scheme:dark}\n*{box-sizing:border-box}\n[hidden]{display:none!important}\nbutton,textarea{font:inherit;color:inherit}\nbutton:focus-visible,textarea:focus-visible,a:focus-visible,summary:focus-visible,.badge[role=button]:focus-visible{outline:2px solid var(--k-accent);outline-offset:1px}\n.sr{position:fixed;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}\n@keyframes k-blink{50%{opacity:.35}}\n@keyframes k-spin{to{transform:rotate(360deg)}}\n@keyframes k-dot{0%,80%,100%{opacity:.2}40%{opacity:1}}\n\n/* ── 막대 ── */\n:host([data-kokbar=bar]){z-index:2147482980}\n:host(.k-slot){position:absolute;left:50%;top:50%;transform:translate(-50%,-50%)}\n:host(.k-float){position:fixed;top:10px;left:50%;transform:translateX(-50%)}\n.bar{position:relative;display:flex;align-items:center;gap:.3rem;padding:.25rem .3rem .25rem .35rem;border:1px dashed color-mix(in srgb,var(--k-accent) 60%,var(--k-line));\n  border-radius:999px;background:color-mix(in srgb,var(--k-accent) 8%,var(--k-surface));font-size:12.5px;white-space:nowrap}\n:host(.k-slot.k-left){left:.75rem;transform:translateY(-50%)}\n:host(.k-slot.k-right){left:auto;right:.75rem;transform:translateY(-50%)}\n:host(.k-float.k-left){left:10px;transform:none}\n:host(.k-float.k-right){left:auto;right:10px;transform:none}\n.mk-menu{position:absolute;top:calc(100% + .5rem);left:50%;transform:translateX(-50%);width:min(21rem,92vw)}   /* 자리 — 768 이하 미디어 쿼리보다 앞에 둔다 (1.0.41 F107) */\n:host(.k-left) .pop,:host(.k-left) .history,:host(.k-left) .logs,:host(.k-left) .mk-menu{left:0;transform:none}\n:host(.k-right) .pop,:host(.k-right) .history,:host(.k-right) .logs,:host(.k-right) .mk-menu{left:auto;right:0;transform:none}\n:host(.k-float) .bar{box-shadow:0 6px 20px rgba(0,0,0,.12)}\n.badge{display:inline-flex;align-items:center;gap:.35rem;padding:.15rem .55rem;border-radius:999px;background:#b45309;color:#fff;font-weight:700;letter-spacing:.06em;transition:background-color .25s}\n.badge i{width:6px;height:6px;border-radius:50%;background:#fff;animation:k-blink 2s ease-in-out infinite}\n.bar.is-linked .badge{background:#4318ff;box-shadow:0 0 0 3px rgba(67,24,255,.22)}\n.bar.is-unlinked .badge{background:#c53030}\n.bar.is-unlinked .badge i{animation:none;opacity:.6}\n.bar[data-sent=busy] .badge{background:#0e7490;box-shadow:0 0 0 3px rgba(14,116,144,.22)}\n.bar[data-sent=busy] .badge i{width:10px;height:10px;background:none;border:2px solid rgba(255,255,255,.4);border-top-color:#fff;opacity:1;animation:k-spin .9s linear infinite}\n.bar[data-sent=done] .badge{background:#047857;box-shadow:0 0 0 3px rgba(4,120,87,.22)}\n.bar[data-sent=done] .badge i{opacity:1;animation:none}\n.bar.is-unlinked[data-sent] .badge{background:#c53030;box-shadow:none}\n.bar.is-unlinked[data-sent] .badge i{width:6px;height:6px;border:0;background:#fff;animation:none;opacity:.6}\n.lk-note{margin:.3rem 0 0;padding:.3rem .5rem;border-radius:6px;background:color-mix(in srgb,#c53030 12%,transparent);color:#c53030;font-size:12px;line-height:1.4}\n.btn{display:inline-flex;align-items:center;gap:.3rem;min-height:28px;padding:.2rem .6rem;border:0;border-radius:999px;background:none;color:var(--k-text);cursor:pointer;white-space:nowrap}\n.btn:hover{background:color-mix(in srgb,var(--k-accent) 18%,var(--k-surface))}\n.btn.ico{justify-content:center;width:28px;min-width:28px;height:28px;padding:0}\n.btn.ico svg{display:block}\n.btn.icx{justify-content:center;min-width:28px;height:28px;padding:0 .45rem}\n.btn svg,.pb svg{display:block;flex:none}\n.btn .n{font-weight:700;font-size:11px;font-variant-numeric:tabular-nums}\n/* 아이콘 단추의 이름 — 올리면 바로 뜬다(title 은 늦다). 막대 단추는 아래, 문의 칸 단추는 위 */\n[data-tip]{position:relative}\n[data-tip]:hover::after,[data-tip]:focus-visible::after{content:attr(data-tip);position:absolute;left:50%;top:calc(100% + 6px);transform:translateX(-50%);z-index:3;\n  width:max-content;max-width:16rem;padding:.3rem .55rem;border-radius:6px;background:#1f2937;color:#fff;font:500 12px/1.4 var(--kokbar-font,system-ui,-apple-system,\"Apple SD Gothic Neo\",\"Malgun Gothic\",sans-serif);\n  letter-spacing:0;white-space:normal;text-align:left;pointer-events:none;box-shadow:0 4px 12px rgba(0,0,0,.18)}\n:host([data-mode=dark]) [data-tip]:hover::after,:host([data-mode=dark]) [data-tip]:focus-visible::after{background:#e6e3dc;color:#14161b}\n.pb[data-tip]:hover::after,.pb[data-tip]:focus-visible::after{top:auto;bottom:calc(100% + 6px);left:auto;right:0;transform:none}\n.btn.is-done{color:var(--k-ok)}\n.btn.is-ask{font-weight:600;color:var(--k-ink)}\n.btn.is-picking{background:#b45309;color:#fff;font-weight:600}\n.dot,.kbc-dot{display:inline-block;flex:none;width:7px;height:7px;border-radius:50%;background:#9ca3af}\n.dot.is-on{background:#4318ff;box-shadow:0 0 0 3px rgba(67,24,255,.22)}\n.kbc-dot{width:8px;height:8px}\n.kbc-dot.is-on{background:#059669}\n.kbc-dot.is-off{background:#dc2626}\n.kbc-dot.is-busy{width:10px;height:10px;background:none;box-shadow:none;border:2px solid color-mix(in srgb,#0e7490 30%,transparent);border-top-color:#0e7490;animation:k-spin .9s linear infinite}\n:host([data-mode=dark]) .kbc-dot.is-busy{border-color:rgba(103,232,249,.3);border-top-color:#67e8f9}\n.kbc-n{display:none;min-width:1.7em;height:1.6em;padding:0 .5em;border-radius:999px;background:#422afb;color:#fff;font:700 11px/1 system-ui,sans-serif;font-variant-numeric:tabular-nums;place-items:center}\n.kbc-n.has{display:inline-grid}\n\n/* 문의 칸 · 기록 — 막대 아래 가운데에 뜬다 (넘치면 코어가 margin-left 로 안쪽에 들인다) */\n.pop,.history,.logs{position:absolute;top:calc(100% + .5rem);left:50%;transform:translateX(-50%);padding:.7rem;border:1px solid var(--k-line);border-radius:14px;\n  background:var(--k-surface);color:var(--k-text);box-shadow:0 18px 44px rgba(27,37,89,.22);white-space:normal;text-align:left;letter-spacing:normal}\n.pop{width:min(26rem,90vw)}\n.kinds{display:flex;flex-wrap:wrap;gap:.3rem;margin:0 0 .45rem}\n/* 버전 (1.0.6) — 종류 단추 줄 오른쪽 끝(textarea 오른쪽 위)에 작게 흐린 글자. 값은 빌드의 VERSION */\n.krow{display:flex;align-items:flex-start;gap:.4rem;margin:0 0 .45rem}\n.krow>.kinds{flex:1;min-width:0;margin:0}\n.ver{flex:none;margin-left:auto;padding-top:.4rem;color:var(--k-muted);opacity:.7;font-size:11px;line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums}\n.kinfo{flex:none;display:inline-grid;place-items:center;width:22px;height:22px;margin-top:.15rem;border:1.5px solid var(--k-line);border-radius:50%;background:none;color:var(--k-muted);font:700 12px/1 system-ui,sans-serif;cursor:pointer}\n.kinfo:hover,.kinfo[aria-pressed=true]{border-color:var(--k-accent);color:var(--k-ink);background:color-mix(in srgb,var(--k-accent) 14%,transparent)}\n.about{display:flex;flex-direction:column;gap:.2rem;margin:0 0 .45rem;padding:.45rem .6rem;border-radius:10px;background:color-mix(in srgb,var(--k-accent) 8%,var(--k-surface));font-size:12px;line-height:1.45}\n.about p{display:flex;gap:.5rem;margin:0;min-width:0}\n.about b{flex:none;width:4.6rem;color:var(--k-muted);font-weight:600}\n.about span{min-width:0;overflow-wrap:anywhere;color:var(--k-text)}\n.about .al{align-items:center}\n.about .seg{display:inline-flex;gap:.25rem}\n.about .seg button{min-height:24px;padding:.05rem .55rem;border:1px solid var(--k-line);border-radius:999px;background:var(--k-surface);color:var(--k-muted);font-size:12px;cursor:pointer}\n.about .seg button[aria-pressed=true]{border-color:var(--k-accent);color:var(--k-ink);font-weight:600;background:color-mix(in srgb,var(--k-accent) 14%,var(--k-surface))}\n.about .muted{color:var(--k-muted)}\n.about .upd{align-items:center;justify-content:space-between;margin-top:.2rem;color:var(--k-ink)}\n.about .upd button{min-height:26px;padding:.1rem .6rem;border:1px solid var(--k-accent);border-radius:999px;background:var(--k-accent);color:var(--k-surface);font-size:12px;font-weight:600;cursor:pointer}\n.pop.is-forge textarea{border-color:var(--k-accent)}\n.about .upd-acts{display:inline-flex;flex-wrap:wrap;gap:.3rem;justify-content:flex-end}\n.about .upd button.ghost{background:none;color:var(--k-ink)}\n.about .upd-st{display:block;color:var(--k-muted);font-size:11.5px}\n.need-band{display:flex;align-items:center;justify-content:space-between;gap:.5rem;margin:0 0 .45rem;padding:.35rem .6rem;border-radius:10px;background:color-mix(in srgb,var(--k-accent) 14%,var(--k-surface));color:var(--k-ink);font-size:12.5px}\n.need-band button{flex:none;min-height:26px;padding:.1rem .6rem;border:1px solid var(--k-accent);border-radius:999px;background:var(--k-accent);color:var(--k-surface);font-size:12px;font-weight:600;cursor:pointer}\n.dup{margin:.35rem 0 0;padding:.3rem .55rem;border-radius:8px;background:color-mix(in srgb,var(--k-accent) 10%,var(--k-surface));color:var(--k-ink);font-size:12px}\n.drafted.is-fail{color:#d9534f;font-weight:600}\n.kinds button,.tabs button{min-height:28px;padding:.1rem .6rem;border:1px solid var(--k-line);border-radius:999px;background:none;color:var(--k-muted);font-size:12.5px;cursor:pointer}\n.kinds button.is-on,.tabs button.is-on{border-color:var(--k-accent);background:color-mix(in srgb,var(--k-accent) 12%,transparent);color:var(--k-ink);font-weight:600}\n.kinds button.is-on[data-kind=답변]{border-color:var(--k-primary);background:color-mix(in srgb,var(--k-primary) 12%,transparent);color:var(--k-primary)}\n.kinds button.is-on[data-kind=질문]{border-color:#0284c7;background:color-mix(in srgb,#0284c7 12%,transparent);color:var(--k-q)}\n.kinds button.is-on[data-kind=기타]{border-color:var(--k-muted);color:var(--k-text)}\n.pop textarea{display:block;width:100%;min-height:5.5rem;padding:.5rem .6rem;border:1px solid var(--k-line);border-radius:8px;background:var(--k-surface);color:var(--k-text);font-size:13.5px;resize:vertical}\n.pinned{display:flex;flex-direction:column;gap:.3rem;margin-top:.5rem;padding:.45rem .6rem;border-radius:10px;background:color-mix(in srgb,var(--k-accent) 10%,var(--k-surface));font-size:12px;line-height:1.45}\n.pin{display:flex;align-items:flex-start;gap:.4rem}\n.pin b{flex:none;color:var(--k-ink)}\n.pin span{flex:1;min-width:0;overflow-wrap:anywhere}\n.pin button{flex:none;min-width:24px;min-height:24px;padding:0;border:0;background:none;color:var(--k-muted);font-size:16px;line-height:1;cursor:pointer}\n.pin button:hover{color:var(--k-bad)}\n.shots{display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.5rem}\n.shot{position:relative;width:5.5rem;height:3.5rem;padding:0;border:1px solid var(--k-line);border-radius:8px;overflow:hidden;background:var(--k-sunken);cursor:pointer}\n.shot img{display:block;width:100%;height:100%;object-fit:cover}\n.shot::after{content:\"×\";position:absolute;top:2px;right:4px;color:#fff;font-size:14px;text-shadow:0 0 3px rgba(0,0,0,.6)}\n.shot:hover{border-color:var(--k-bad)}\n.foot{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.4rem .6rem;margin-top:.5rem}\n.foot small{flex:1 1 8rem;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--k-muted)}\n.acts{display:flex;flex:none;gap:.3rem}\n.pb{display:inline-flex;align-items:center;gap:.25rem;min-height:30px;padding:.3rem .65rem;border:1px solid var(--k-line);border-radius:8px;background:var(--k-surface);color:var(--k-text);font-size:12.5px;cursor:pointer;white-space:nowrap}\n.pb:hover{border-color:var(--k-accent)}\n.pb.ico{justify-content:center;width:34px;min-width:34px;padding:0}\n.pb.primary{background:#4318ff;border-color:#4318ff;color:#fff}\n.pb:disabled{cursor:default;opacity:.6}\n.pb.is-sending svg{animation:k-spin .9s linear infinite}   /* 보내는 중 (1.0.41 F161) */\n\n.history{display:flex;flex-direction:column;width:min(46rem,94vw);min-width:min(20rem,94vw);min-height:12rem;max-width:calc(100vw - 16px);padding:.6rem;font-size:12.8px;resize:both;overflow:hidden}\n/* 판 크기 (2026-10-28) — 단추로 고르거나 오른쪽 아래 모서리를 끈다. 크기를 정하면 목록이 남은 높이를 다 쓴다 */\n.history.is-sized .h-list{flex:1 1 auto;min-height:0;max-height:none}\n.history>*{flex:none}\n.sizes{display:inline-flex;flex:none;border:1px solid var(--k-line);border-radius:999px;overflow:hidden}\n.sizes button{min-height:26px;padding:0 .55rem;border:0;border-left:1px solid var(--k-line);background:none;color:var(--k-muted);font-size:11.5px;cursor:pointer}\n.sizes button:first-child{border-left:0}\n.sizes button[aria-pressed=true]{background:color-mix(in srgb,var(--k-accent) 14%,transparent);color:var(--k-ink);font-weight:600}\n/* 확인 필요 — 처리하는 쪽이 내 결정을 기다림. 놋쇠(앰버) 마름모 · 숫자 (2026-10-28) */\n.btn .need{position:absolute;top:-5px;right:-6px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;background:var(--k-ink);color:var(--k-surface);font:700 10.5px/16px system-ui,sans-serif;text-align:center;font-variant-numeric:tabular-nums}\n.btn[data-history]{position:relative}\n.tabs button.is-need b{margin-left:.2rem;color:var(--k-ink);font-weight:700}\n.tabs button.is-need.is-on{border-color:var(--k-ink)}\n.h-head{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .5rem;padding:0 .2rem .45rem}\n.h-head>b{white-space:nowrap}\n.h-close{display:none;order:9;flex:none;align-items:center;justify-content:center;width:32px;height:32px;padding:0;border:1px solid var(--k-line);border-radius:8px;background:none;color:var(--k-muted);font-size:18px;line-height:1;cursor:pointer}\n.h-close:hover{color:var(--k-text);border-color:var(--k-accent)}\n.h-head small{flex:1 1 8rem;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--k-muted)}\n.tabs{display:flex;flex:none;flex-wrap:wrap;gap:.2rem}\n.tabs.is-kinds{padding:0 0 .4rem}\n.h-list{max-height:min(72vh,52rem);overflow-y:auto;border-top:1px solid var(--k-line)}\n.h-empty{margin:0;padding:.8rem .3rem;color:var(--k-muted)}\n.h-item{border-bottom:1px solid var(--k-line)}\n.h-item>summary{display:flex;align-items:flex-start;gap:.45rem;padding:.45rem .3rem;list-style:none;cursor:pointer}\n.h-item>summary::-webkit-details-marker{display:none}\n.h-item>summary:hover,.h-item[open]>summary{background:color-mix(in srgb,var(--k-accent) 7%,var(--k-surface))}\n/* 상태 아이콘 (2026-10-28, Codex 와 정함) — 문의 하나에 상태 하나. 모양으로 갈리고 색은 거든다:\n   보냄 = 빈 원 · 진행 = 도는 화살표(파랑) · 확인 필요 = 마름모 속 물음표(놋쇠) · 완료 = 원 속 체크(녹색) · 취소 = 빗금 원 · 나중에 = 시계(흐림) */\n/* 상태 아이콘 — 상태마다 색 하나. 완료 · 확인 필요는 꽉 찬 원, 나머지는 옅은 원 */\n.st{--st:var(--k-muted)}\n.h-item>summary>i.st{flex:none;display:inline-grid;place-items:center;width:22px;height:22px;margin-top:-.05rem;border-radius:50%;\n  background:color-mix(in srgb,var(--st) 16%,transparent);box-shadow:inset 0 0 0 1.5px color-mix(in srgb,var(--st) 55%,transparent);color:var(--st);font-style:normal}\n.h-item>summary>i.st svg{width:15px;height:15px;stroke-width:2.2}\n.st[data-state=sent]{--st:#64748b}\n.st[data-state=read]{--st:#0891b2}\n.st[data-state=doing]{--st:#2563eb}\n.st[data-state=need]{--st:#ea580c}\n.st[data-state=done]{--st:#16a34a}\n.st[data-state=later]{--st:#7c3aed}\n.st[data-state=cancel]{--st:#dc2626}\n.h-item>summary>i.st:is([data-state=done],[data-state=need]){background:var(--st);box-shadow:none;color:#fff}\n.h-item>summary>i.st:is([data-state=done],[data-state=need]) svg{stroke-width:2.6}\n.st[data-state=done] svg circle,.st[data-state=need] svg path:first-child{stroke:none}\n:host([data-mode=dark]) .st[data-state=sent]{--st:#94a3b8}\n:host([data-mode=dark]) .st[data-state=read]{--st:#22d3ee}\n:host([data-mode=dark]) .st[data-state=doing]{--st:#60a5fa}\n:host([data-mode=dark]) .st[data-state=need]{--st:#fb923c}\n:host([data-mode=dark]) .st[data-state=done]{--st:#4ade80}\n:host([data-mode=dark]) .st[data-state=later]{--st:#a78bfa}\n:host([data-mode=dark]) .st[data-state=cancel]{--st:#f87171}\n:host([data-mode=dark]) .h-item>summary>i.st:is([data-state=done],[data-state=need]){color:#14161b}\n.h-item[data-state=done]>summary{box-shadow:inset 3px 0 0 color-mix(in srgb,#16a34a 55%,transparent)}\n.h-item[data-state=doing]>summary{box-shadow:inset 3px 0 0 color-mix(in srgb,#2563eb 55%,transparent)}\n.h-item[data-state=need]>summary{box-shadow:inset 3px 0 0 #ea580c}\n.h-item[data-state=cancel]>summary b{text-decoration:line-through;font-weight:400;color:var(--k-muted)}\n.h-item.is-marked>summary b{font-weight:400;color:var(--k-muted)}\n/* 마지막 확인 — 진행 중 문의. 10분 넘게 소식이 없으면 흐린 경고색 */\n.chk{color:var(--k-muted);font-size:11.5px;white-space:nowrap}\n.chk.stale{color:var(--k-ink);opacity:.75}\n.qa-acts{display:flex;flex-wrap:wrap;align-items:center;gap:.35rem;margin:.1rem 0 .45rem;color:var(--k-q);font-size:12px;font-weight:600}\n.qa-acts button{min-height:32px;padding:0 .8rem;border:1px solid var(--k-q);border-radius:8px;background:var(--k-q);color:var(--k-surface);font-weight:600;font-size:12.5px;cursor:pointer}\n.qa-acts button.ghost{background:none;color:var(--k-q)}\n.qa-acts button:disabled{opacity:.5;cursor:default}\n/* 이 메뉴 · 찾기 · 새 답 (1.0.24) */\n.h-q{flex:1 1 100%;min-width:0;height:28px;margin:0;padding:0 .6rem;border:1px solid var(--k-line);border-radius:8px;background:var(--k-sunken);color:inherit;font:inherit;font-size:12.5px}\n.h-q:focus{outline:2px solid var(--k-primary);outline-offset:1px}\n/* 찾기 칸은 돋보기를 눌러야 나온다 (1.0.33) */\n.h-q[hidden]{display:none}\n.h-find{display:inline-flex;flex:none;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:1px solid var(--k-line);border-radius:8px;background:none;color:var(--k-muted);cursor:pointer}\n.h-find svg{width:15px;height:15px}\n.h-find:hover,.h-find[aria-expanded=\"true\"]{color:var(--k-text);border-color:var(--k-accent)}\n.h-find:focus-visible{outline:2px solid var(--k-primary);outline-offset:1px}\n.tabs.is-src button small[data-menu-name]{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}\n/* 이 메뉴 문의 — 어느 탭에서든 바탕 · 경로 색으로 구별 (1.0.27, csh 2026-11-19) */\n.h-item.is-menu>summary{box-shadow:inset 3px 0 0 var(--k-primary);background:color-mix(in srgb,var(--k-primary) 7%,transparent)}\n.h-item.is-menu .h-page i{color:var(--k-primary);opacity:1;font-weight:600}\n.tag.menu-tag{border-color:var(--k-primary);color:var(--k-primary);font-weight:600}\n.new-ans{display:inline-block;margin-right:.3rem;padding:0 .4rem;border-radius:99px;background:var(--k-q);color:#fff;font:700 11px/1.6 inherit;font-style:normal;white-space:nowrap;flex:none}\n.new-ans[hidden]{display:none}\n.tabs button.is-new b{color:var(--k-q)}\n.bar.has-new [data-history]::after{content:\"\";position:absolute;right:3px;bottom:3px;width:7px;height:7px;border-radius:50%;background:var(--k-q)}\n.h-later{border-bottom:1px solid var(--k-line)}\n.h-later>summary{padding:.45rem .3rem;color:var(--k-muted);font-weight:600;cursor:pointer}\n.h-later>summary b{display:inline-block;min-width:1.4em;margin-left:.2rem;padding:0 .35rem;border-radius:99px;background:var(--k-sunken);text-align:center}\n.h-later-list{padding-left:.6rem;border-top:1px dashed var(--k-line)}\n.h-item>summary>span{min-width:0}\n.h-item>summary b,.h-item>summary small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.h-item>summary b{font-weight:600}\n.h-item>summary small{color:var(--k-muted);font-size:11.5px}\n.h-item>summary small.h-page{margin-top:.05rem;color:var(--k-muted);font-size:11px}\n.h-page .h-id{margin-right:.45rem;font:500 10.5px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--k-muted);opacity:.85}\n.h-page i{margin-left:.4rem;font-style:normal;opacity:.75;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:10.5px}\n.h-item[open]>summary b{white-space:normal;overflow-wrap:anywhere}\n.h-item.is-done>summary b{font-weight:400;color:var(--k-muted)}\n.fu-draft{flex:none;margin-top:.1rem;padding:0 .4rem;border:1px dashed var(--k-accent);border-radius:999px;color:var(--k-accent);font-size:11px;font-style:normal;font-weight:600;line-height:1.5}   /* 이어서 묻기 쓰던 글 (1.0.15) */\n.fu-draft[hidden]{display:none}\n.tag{flex:none;margin-top:.1rem;padding:0 .4rem;border:1px solid var(--k-accent);border-radius:999px;color:var(--k-ink);font-size:11px;font-style:normal;font-weight:600;line-height:1.5}\n.tag[data-kind=답변]{border-color:var(--k-primary);color:var(--k-primary)}\n.tag[data-kind=질문]{border-color:#0284c7;color:var(--k-q)}\n.tag[data-kind=기타]{border-color:var(--k-line);color:var(--k-muted)}\n/* 출처 (1.0.12) — 이 화면에서 시작한 문의는 악센트 채움, 다른 화면 · 워크트리 것은 흐린 점선 */\n.tag.src-tag{border-style:dashed;border-color:var(--k-line);color:var(--k-muted);font-weight:500;max-width:14em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.tag.src-tag.is-here{border-style:solid;border-color:var(--k-accent);background:color-mix(in srgb,var(--k-accent) 18%,transparent);color:var(--k-ink);font-weight:600}\n.tabs.is-src button small{margin-left:.15rem;font-size:11px;color:inherit;opacity:.8}\n.tabs.is-src button b{margin-left:.2rem;color:var(--k-ink);font-weight:700}\n.h-body{padding:.1rem .3rem .6rem 1.1rem}\n.h-body p{margin:0 0 .3rem;overflow-wrap:anywhere}\n.h-body a{color:var(--k-primary)}\n.h-body pre{margin:0 0 .35rem;padding:.4rem .5rem;border-radius:8px;background:var(--k-sunken);font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}\n.h-body ol{margin:0 0 .35rem;padding:0;list-style:none;color:var(--k-muted);overflow-wrap:anywhere}\n.h-body ol li{margin-bottom:.3rem;white-space:pre-wrap}\n.h-shots{display:flex;flex-wrap:wrap;gap:.4rem;margin:0 0 .45rem}\n.h-shot{width:9rem;max-width:100%;border:1px solid var(--k-line);border-radius:8px;cursor:zoom-in}\n.h-shot.is-big{width:100%;cursor:zoom-out}\n.ans-shots{margin:.35rem 0 0;white-space:normal}\n.ans-shot{margin:0;display:flex;flex-direction:column;gap:.15rem;max-width:100%}\n.ans-shot:has(.is-big){flex-basis:100%}\n.ans-shot figcaption{font-size:11px;font-weight:600;color:var(--k-muted)}\n.answer[data-kind=\"안 함\"]{border-left-color:var(--k-muted);background:var(--k-sunken)}\n.answer[data-kind=\"안 함\"]>b{color:var(--k-muted)}\n.wk-skip{font-size:11px;color:var(--k-muted);font-weight:600}\n.h-item.is-skip [data-st-name]{color:var(--k-muted)}\n/* 이어 묻기 — 앞선 대화 (1.0.21). 바로 앞 질문 + 답을 흐린 판으로, 그 아래 「이번 질문」 */\n.h-prev{margin:0 0 .4rem;padding:.4rem .55rem;border:1px dashed var(--k-line);border-radius:8px;background:var(--k-sunken);overflow-wrap:anywhere}\n.h-prev p{margin:0 0 .25rem}\n.h-prev-head,.h-prev-wait,.h-prev-none{font-size:11.5px;color:var(--k-muted)}\n.h-prev-q{margin:0 0 .35rem;color:var(--k-muted);white-space:pre-wrap}\n.h-prev-q>small{display:block;margin-bottom:.1rem;font-size:11px}\n.h-prev-q code{font:500 10.5px/1 ui-monospace,SFMono-Regular,Menlo,monospace}\n.h-prev-more{margin:0 0 .35rem;padding-bottom:.25rem;border-bottom:1px dashed var(--k-line)}\n.h-prev-more>summary{cursor:pointer;font-size:11.5px;color:var(--k-primary)}\n.h-prev .answer{margin-bottom:.2rem}\n.h-now{display:block;margin:0 0 .15rem;font-size:11.5px;color:var(--k-accent)}\n.answer{margin:0 0 .45rem;padding:.45rem .6rem;border-left:3px solid var(--k-ok);border-radius:8px;background:color-mix(in srgb,var(--k-ok) 10%,transparent);white-space:pre-wrap;overflow-wrap:anywhere}\n.answer>b{display:block;margin-bottom:.15rem;font-size:11.5px;color:var(--k-ok)}\n/* 세션의 말 — 진행 = 회색 점선 ◌ · 완료 = 녹색 실선 ✓ · 질문 = 파랑 실선 ? (색과 모양을 같이, 2026-10-08) */\n.answer[data-kind=진행]{border-left-style:dashed;border-left-color:var(--k-muted);background:var(--k-sunken)}\n.answer[data-kind=진행]>b{color:var(--k-muted)}\n.answer[data-kind=질문]{border-left-color:var(--k-q);background:color-mix(in srgb,var(--k-q) 10%,transparent)}\n.answer[data-kind=질문]>b{color:var(--k-q)}\n.answer>b::before,.kbc-k::before{content:\"✓ \";font-weight:700}\n.answer[data-kind=진행]>b::before,.kbc-k[data-kind=진행]::before{content:\"◌ \"}\n.answer[data-kind=질문]>b::before,.kbc-k[data-kind=질문]::before{content:\"? \"}\n.fu{display:flex;gap:.35rem;margin-top:.45rem}\n.fu textarea{flex:1;min-height:32px;max-height:120px;padding:.35rem .5rem;border:1px solid var(--k-line);border-radius:8px;background:var(--k-surface);font-size:12.5px;resize:vertical;field-sizing:content}\n.fu button{min-height:30px;padding:0 .8rem;border:1px solid color-mix(in srgb,var(--k-ink) 80%,#000);border-radius:7px;background:linear-gradient(180deg,color-mix(in srgb,var(--k-ink) 88%,#fff),var(--k-ink));color:#fff;font-weight:600;font-size:12.5px;line-height:1;letter-spacing:-.01em;box-shadow:0 1px 0 rgba(255,255,255,.18) inset,0 1px 2px rgba(15,23,42,.18);cursor:pointer;transition:background-color .15s,box-shadow .15s,transform .05s}\n.fu button:hover{background:color-mix(in srgb,var(--k-ink) 92%,#000);box-shadow:0 1px 0 rgba(255,255,255,.18) inset,0 2px 6px rgba(180,83,9,.28)}\n.fu button:active{transform:translateY(1px);box-shadow:0 1px 1px rgba(15,23,42,.2) inset}\n.fu button:focus-visible{outline:2px solid color-mix(in srgb,var(--k-ink) 55%,#fff);outline-offset:2px}\n.fu button:disabled{opacity:.5;cursor:default;transform:none}\n.fu button.ghost{border:1px solid var(--k-line);background:var(--k-surface);color:var(--k-muted);box-shadow:none}\n.fu button.ghost:hover{border-color:color-mix(in srgb,var(--k-ink) 45%,var(--k-line));color:var(--k-ink);background:color-mix(in srgb,var(--k-accent) 7%,var(--k-surface))}\n/* 끝난 문의의 이어 묻기 줄 (1.0.38) — ✓ 확인 · ✕ 안 됨 · 보류. 좁으면 단추 줄만 아래로 */\n.fu{flex-wrap:wrap}\n.fu textarea{min-width:min(100%,180px)}\n.fu .fa{display:flex;flex-wrap:wrap;gap:.35rem}\n.fu .fa[hidden],.fu .fa [hidden]{display:none}\n.h-more{display:block;width:100%;margin-top:.5rem;padding:.45rem;border:1px solid var(--k-line);border-radius:8px;background:var(--k-sunken);font-weight:600;cursor:pointer}\n.h-all{display:block;padding:.5rem .3rem 0;color:var(--k-primary);font-weight:600;text-decoration:none}\n\n@media (max-width:1100px){.bar:not(.is-open)>.btn:not(.is-ask):not(.ico):not(.icx){display:none}}   /* is-open 은 768 아래에서만 붙는다 */\n/* 좁은 화면(768 이하) — 왼쪽 아래 접힌 단추(배지 📌). 누르면 「콕 짚기 · 문의」 가 펼쳐진다 */\n@media (max-width:768px){\n  :host([data-kokbar=bar]){position:fixed!important;left:8px!important;right:auto!important;top:auto!important;bottom:12px!important;transform:none!important}\n  .bar{flex-wrap:wrap;max-width:calc(100vw - 150px);background:var(--k-surface);box-shadow:0 6px 18px rgba(0,0,0,.22)}\n  .bar>.btn{display:none}\n  .bar.is-open>.btn{display:inline-flex;min-height:32px}   /* 펼치면 단추(복사 · 짚기 · 기록 · 문의) */\n  /* 펼쳐도 한 줄 (1.0.28): 상태 글은 점 · 색으로만. 채팅은 1.0.49 부터 ⋯ 메뉴 안 */\n  .bar.is-open{flex-wrap:nowrap}\n  .bar.is-open .badge [data-label]{display:none}\n  .bar>.btn.ico{width:32px;height:32px}\n  .bar>.btn.icx{height:32px}\n  [data-tip]:hover::after,[data-tip]:focus-visible::after{top:auto;bottom:calc(100% + 6px)}\n  .badge{min-height:32px;cursor:pointer}\n  .bar:not(.is-open) .badge::after{content:\"📌\"}\n  .bar.has-need:not(.is-open) .badge::after{content:\"◆ \" attr(data-need-count);color:var(--k-ink);font-weight:700}   /* 접혀 있어도 확인 필요 수 */\n  .sizes{display:none}\n  .history{resize:none;min-width:0}\n  .h-close{display:inline-flex}\n  .pop,.history,.logs,.mk-menu,:host(.k-left) .pop,:host(.k-left) .logs,:host(.k-right) .logs,:host(.k-left) .history,:host(.k-left) .mk-menu,:host(.k-right) .pop,:host(.k-right) .history,:host(.k-right) .mk-menu{position:fixed;left:8px;right:8px;top:auto;bottom:64px;transform:none;width:auto;max-height:70vh;overflow:auto;margin-left:0!important}\n}\n\n/* ── 겉층 — 짚기 표시 · 알림 · 채팅. 겉층 자체는 누름을 받지 않는다 ── */\n:host([data-kokbar=layer]){position:fixed;inset:0;z-index:2147482600;pointer-events:none}   /* 막대(2147482980) 아래 — 문의 칸이 채팅 위에 뜬다 */\n.pick-box{position:fixed;border:2px solid #f59e0b;border-radius:6px;background:rgba(245,158,11,.12);transition:all .06s}\n.pick-tag{position:fixed;padding:.15rem .45rem;border-radius:6px;background:#b45309;color:#fff;font:11px ui-monospace,Menlo,monospace;white-space:nowrap}\n.pin-mark{position:fixed;border:2px solid #b45309;border-radius:6px;background:rgba(245,158,11,.1)}\n.pin-mark::before{content:attr(data-no);position:absolute;left:-10px;top:-10px;min-width:20px;height:20px;padding:0 3px;border-radius:999px;background:#b45309;color:#fff;font:700 12px/20px ui-monospace,Menlo,monospace;text-align:center;box-shadow:0 1px 4px rgba(0,0,0,.25)}\n.k-drop{position:fixed;inset:8px;display:flex;align-items:center;justify-content:center;border:2px dashed var(--k-accent);border-radius:14px;\n  background:color-mix(in srgb,var(--k-accent) 12%,transparent);color:var(--k-ink);font-size:16px;font-weight:700;pointer-events:none;backdrop-filter:blur(1px)}\n.toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);max-width:min(32rem,92vw);padding:.6rem 1rem;border-radius:10px;background:#1f2937;color:#fff;box-shadow:0 8px 24px rgba(0,0,0,.25)}\n.toast.is-error{background:#b91c1c}\n.toast.is-warning{background:#b45309}\n.toast.is-success{background:#047857}\n\n/* ── 채팅 (원본: chat/chat.js 2026-10-02) ── */\n.kbc-pill,.kbc{pointer-events:auto}\n.kbc-pill{position:fixed;right:16px;bottom:calc(16px + var(--kbc-lift,0px));display:inline-flex;align-items:center;gap:.45rem;min-height:44px;padding:0 1rem;border-radius:999px;\n  border:1px solid color-mix(in srgb,#f59e0b 55%,transparent);background:var(--k-surface);color:var(--k-text);font-weight:600;font-size:13px;cursor:pointer;box-shadow:0 10px 28px rgba(0,0,0,.18);touch-action:none}\n.kbc-pill.moving{cursor:grabbing;opacity:.9}\n.kbc{position:fixed;right:16px;bottom:72px;width:min(460px,calc(100vw - 24px));height:min(72vh,640px);min-width:320px;min-height:300px;max-width:calc(100vw - 8px);max-height:calc(100vh - 8px);\n  display:none;flex-direction:column;border:2px solid #f59e0b;border-radius:16px;background:var(--k-surface);color:var(--k-text);box-shadow:0 24px 60px rgba(0,0,0,.25);overflow:hidden;resize:both;font-size:14px;line-height:1.55}\n.kbc.open{display:flex}\n.kbc.moving{box-shadow:0 30px 70px rgba(0,0,0,.35);opacity:.97}\n.kbc.moving *{user-select:none}\n.kbc-head{display:flex;align-items:center;gap:.6rem;padding:.6rem .8rem;border-bottom:1px solid var(--k-line);cursor:move;user-select:none;touch-action:none}\n.kbc-head b{font-size:14px}\n.kbc-head small{display:block;max-width:30ch;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--k-muted);font-size:11.5px}\n.kbc-who{flex:1;min-width:0}\n.kbc-head button,.kbc-tabs button,.kbc-kind button{min-width:32px;min-height:32px;padding:0 .55rem;border:1px solid transparent;border-radius:8px;background:none;color:var(--k-muted);font-size:12.5px;cursor:pointer}\n.kbc-head button:hover,.kbc-tabs button:hover{border-color:var(--k-line)}\n.kbc-tabs{display:flex;gap:.25rem;padding:.35rem .7rem;border-bottom:1px solid var(--k-line);background:var(--k-sunken)}\n.kbc-tabs button[aria-pressed=true],.kbc-kind button[aria-pressed=true]{border-color:var(--k-line);background:var(--k-surface);color:var(--k-text);font-weight:600}\n.kbc-log{flex:1;display:flex;flex-direction:column;gap:.55rem;padding:.8rem;overflow:auto;background:var(--k-sunken)}\n.kbc-row{max-width:88%;padding:.5rem .7rem;border-radius:12px;font-size:13.5px;white-space:pre-wrap;overflow-wrap:anywhere}\n.kbc-t{display:block;margin-bottom:.15rem;color:var(--k-muted);font-size:11px}\n.kbc-row.me{align-self:flex-end;border-bottom-right-radius:4px;background:var(--k-me);color:var(--k-me-ink)}\n.kbc-row.me .kbc-t{color:inherit;opacity:.8}\n.kbc-row.ai{align-self:flex-start;border:1px solid var(--k-line);border-bottom-left-radius:4px;background:var(--k-surface)}\n.kbc-row.ai.k-진행{border-left:3px dashed var(--k-muted)}\n.kbc-row.ai.k-완료{border-left:3px solid var(--k-ok)}\n.kbc-row.ai.k-질문{border-left:3px solid var(--k-q)}\n.kbc-k{font-weight:600}\n.kbc-k[data-kind=진행]{color:var(--k-muted)}\n.kbc-k[data-kind=완료]{color:var(--k-ok)}\n.kbc-k[data-kind=질문]{color:var(--k-q)}\n.kbc-row.sys{align-self:center;padding:.2rem;background:none;color:var(--k-muted);font-size:12px}\n.kbc-row.sys.err{color:var(--k-bad)}\n.kbc-tag{display:inline-block;margin-right:.35rem;padding:0 .4em;border:1px solid currentColor;border-radius:999px;font-size:10.5px;line-height:1.5;vertical-align:1px;opacity:.85}\n.kbc-src{display:inline-block;margin-right:.35rem;padding:0 .5em;border-radius:999px;background:#0f766e;color:#fff;font-size:10.5px;font-weight:600;line-height:1.55;vertical-align:1px}\n.kbc-src.is-other{background:none;border:1px dashed currentColor;color:var(--k-muted,#6b7280)}\n.kbc-card{display:inline-block;margin-right:.35rem;padding:0 .45em;border:0;border-radius:6px;background:rgba(180,83,9,.12);font:600 11.5px ui-monospace,Menlo,monospace;cursor:pointer}\n.kbc-id,.kbc-cancel{display:inline-block;margin:0 0 0 .35rem;padding:0 .45em;border:1px dashed currentColor;border-radius:6px;background:none;font:600 10.5px/1.5 ui-monospace,Menlo,monospace;cursor:copy;opacity:.85;vertical-align:1px}\n.kbc-cancel{font-family:inherit;cursor:pointer}\n.kbc-id:hover,.kbc-id:focus-visible,.kbc-id.ok,.kbc-cancel:hover{border-style:solid;opacity:1}\n.kbc-wait{align-self:flex-start;color:var(--k-ok);font-size:12.5px}\n.kbc-wait.slow{color:var(--k-muted)}\n.kbc-wait i{font-style:normal;animation:k-dot 1.2s infinite}\n.kbc-wait i:nth-child(2){animation-delay:.2s}\n.kbc-wait i:nth-child(3){animation-delay:.4s}\n.kbc-ctx{display:none;align-items:center;gap:.4rem;margin:0 .7rem;padding:.35rem .6rem;border-radius:10px;background:var(--k-me);color:var(--k-me-ink);font-size:12.5px}\n.kbc-ctx.has{display:flex}\n.kbc-ctx span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.kbc-ctx button{min-width:28px;min-height:28px;border:0;background:none;font-size:15px;cursor:pointer}\n.kbc-in{display:flex;flex-direction:column;gap:.4rem;padding:.55rem .7rem .7rem;border-top:1px solid var(--k-line)}\n.kbc-in-row{display:flex;align-items:flex-end;gap:.45rem}\n.kbc-pics{display:flex;flex-wrap:wrap;gap:.35rem}\n.kbc-pics button{padding:0;border:1px solid var(--k-line);border-radius:8px;background:none;line-height:0;overflow:hidden;cursor:pointer}\n.kbc-pics img{display:block;width:auto;max-width:120px;height:54px;object-fit:cover}\n.kbc-in textarea{flex:1;min-height:44px;max-height:160px;padding:.55rem .65rem;border:1px solid var(--k-line);border-radius:10px;background:var(--k-surface);color:var(--k-text);font-size:14px;outline:none;resize:none;field-sizing:content}\n.kbc-in textarea:focus{border-color:#f59e0b;box-shadow:0 0 0 3px rgba(245,158,11,.2)}\n.kbc-send{min-height:44px;padding:0 1rem;border:0;border-radius:10px;background:#b45309;color:#fff;font-weight:600;font-size:13px;cursor:pointer}\n.kbc-send:disabled{opacity:.55;cursor:default}\n.kbc-kind{display:flex;align-items:center;gap:.2rem;color:var(--k-muted);font-size:12px}\n.kbc-kind small{margin-left:auto;font-size:11.5px}\n@media (max-width:600px){\n  .kbc{left:0!important;right:0!important;top:auto!important;bottom:0!important;width:100vw!important;height:86vh!important;min-width:0;border-radius:16px 16px 0 0;resize:none}\n  .kbc-head{cursor:default}\n  .kbc-pill{right:12px;bottom:calc(12px + var(--kbc-lift,0px))}\n  .kbc-kind small{display:none}\n  :host([data-chat-open]){display:none!important}   /* 채팅이 화면 아래를 다 덮는 동안 막대는 비켜 둔다 */\n}\n@media (prefers-reduced-motion:reduce){.badge i,.bar[data-sent=busy] .badge i,.kbc-dot.is-busy,.kbc-wait i,.pb.is-sending svg{animation:none}}\n/* 채팅 — Q/A 칩 · 마지막 확인 · 나중에 묶음 (1.0.6) */\n.kbc-qa{display:inline-grid;place-items:center;width:16px;height:16px;margin-right:.3rem;border:1.5px solid currentColor;border-radius:50%;font:700 9.5px/1 system-ui,sans-serif;vertical-align:-3px;opacity:.85}\n.kbc-qa[data-kind=진행]{border-style:dashed;color:var(--k-muted)}\n.kbc-qa[data-kind=완료]{border-color:var(--k-ok);background:var(--k-ok);color:var(--k-surface);opacity:1}\n.kbc-qa[data-kind=질문]{border-color:var(--k-q);background:var(--k-q);color:var(--k-surface);opacity:1}\n.kbc-chk{display:block;margin-top:.3rem}\n.kbc-row .qa-acts{margin:.4rem 0 0}\n.kbc-later{align-self:stretch;border:1px dashed var(--k-line);border-radius:10px;padding:.2rem .5rem}\n.kbc-later>summary{padding:.3rem 0;color:var(--k-muted);font-weight:600;font-size:12.5px;cursor:pointer}\n.kbc-later>summary b{display:inline-block;min-width:1.4em;margin-left:.2rem;padding:0 .35rem;border-radius:99px;background:var(--k-sunken);text-align:center}\n.kbc-later[open]{display:flex;flex-direction:column;gap:.5rem;padding-bottom:.5rem}\n.drafted{color:var(--k-accent);font-size:11px;white-space:nowrap}\n.btn.has-draft{box-shadow:inset 0 -2px 0 var(--k-accent)}\n/* 글 → HTML (1.0.10) — 세션 답 · 요청 글 · 결과 */\n.fx{display:grid;gap:4px;overflow-wrap:anywhere;white-space:normal}\n.fx p,.fx-l{margin:0}\n.fx-h{margin:4px 0 0;font-size:12px;font-weight:700;color:var(--k-ink)}\n.fx-l{padding-left:16px;display:grid;gap:2px}\n.fx-n{display:inline-block;min-width:1.5em;color:var(--k-ink);font-weight:700}\n.fx-k{font-weight:700;margin-right:3px}\n.fx-k::after{content:\" —\";font-weight:400;opacity:.55}\n.fx-rec{display:inline-block;padding:0 6px;border:1px solid var(--k-accent);border-radius:99px;color:var(--k-ink);font-size:11px;line-height:1.5}\n.fx code{font:11.5px/1.45 ui-monospace,Menlo,monospace;padding:0 3px;border-radius:4px;background:var(--k-sunken)}\n.fx a{color:var(--k-primary);overflow-wrap:anywhere}\n.fx-more>summary{cursor:pointer;color:var(--k-ink);font-size:12px;font-weight:600;list-style:none}\n.fx-more>summary::before{content:\"▸ \"}\n.fx-more[open]>summary::before{content:\"▾ \"}\n.h-pins>summary{cursor:pointer;font-size:12px;opacity:.8;overflow-wrap:anywhere}\n.h-pins-show{display:inline-flex;align-items:center;gap:.35rem;margin:.35rem 0 0;min-height:26px;padding:0 .7rem 0 .55rem;border:1px solid color-mix(in srgb,var(--k-primary) 28%,var(--k-line));border-radius:999px;background:color-mix(in srgb,var(--k-primary) 6%,var(--k-surface));color:var(--k-primary);font-weight:600;font-size:12px;line-height:1;cursor:pointer;transition:background-color .15s,border-color .15s}\n.h-pins-show::before{content:\"\";width:12px;height:12px;flex:none;background:currentColor;-webkit-mask:url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z'/%3E%3Ccircle cx='12' cy='9.5' r='2.5'/%3E%3C/svg%3E\") center/contain no-repeat;mask:url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z'/%3E%3Ccircle cx='12' cy='9.5' r='2.5'/%3E%3C/svg%3E\") center/contain no-repeat}\n.h-pins-show:hover{background:color-mix(in srgb,var(--k-primary) 12%,var(--k-surface));border-color:color-mix(in srgb,var(--k-primary) 45%,var(--k-line))}\n.h-pins-show:focus-visible{outline:2px solid var(--k-primary);outline-offset:2px}\n.pin-mark.is-replay{border-color:#d97706;box-shadow:0 0 0 3px rgba(245,158,11,.35);pointer-events:none;animation:kb-pin-pulse 1.2s ease-out 2}\n@keyframes kb-pin-pulse{0%{box-shadow:0 0 0 0 rgba(245,158,11,.6)}100%{box-shadow:0 0 0 10px rgba(245,158,11,0)}}\n@media (prefers-reduced-motion:reduce){.pin-mark.is-replay{animation:none}}\n.h-pins ol{margin:4px 0 0;padding-left:4px;list-style:none;display:grid;gap:4px}\n.h-pins pre{display:inline;padding:0;margin:0;background:none;white-space:pre-wrap;font:11px/1.45 ui-monospace,Menlo,monospace}\n.h-big{margin-left:8px;white-space:nowrap;color:var(--k-primary);font-size:12px;font-weight:600}\n.h-skel{display:grid;gap:8px;padding:8px 2px}\n.h-skel i{display:block;height:34px;border-radius:8px;background:linear-gradient(90deg,var(--k-sunken) 25%,rgba(127,127,127,.12) 50%,var(--k-sunken) 75%);background-size:200% 100%;animation:k-skel 1.2s linear infinite}\n@keyframes k-skel{to{background-position:-200% 0}}\n@media (prefers-reduced-motion:reduce){.h-skel i{animation:none}}\n.h-req{margin:0 0 .35rem;padding:.4rem .5rem;border-radius:8px;background:var(--k-sunken)}\n.fx-k:last-child::after{content:\"\"}\n.h-head .tabs{flex:0 1 auto;min-width:0;max-width:100%}\n.tabs.is-src button{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n\n/* 1.0.29 — 다시 보기 별표 · 영역 짚기 */\n.pb.star{width:auto;padding:0 8px;font-size:12px;white-space:nowrap}\n.pb.star[aria-pressed=true]{color:#b45309;border-color:#f59e0b;background:rgba(245,158,11,.12)}\n.h-star{flex:none;width:22px;height:22px;margin-right:2px;border:0;border-radius:6px;background:none;color:#9ca3af;font-size:15px;line-height:22px;cursor:pointer;padding:0}\n.h-star:hover{background:rgba(245,158,11,.14);color:#b45309}\n.h-star[aria-pressed=true]{color:#f59e0b}\n.pin-mark.is-area{border-style:dashed}\n/* 화면 표시 (1.0.34) — 이 화면에서 물은 곳 핀. 겉층(pointer-events:none) 안에서 핀만 누를 수 있다 */\n.btn[data-marks]{position:relative}\n.btn[data-marks][aria-expanded=\"true\"]::after{display:none}   /* 고르기 판이 열려 있으면 이름표가 판 제목을 가리지 않게 */\n.btn .mk-n{position:absolute;top:-5px;right:-6px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;background:var(--k-primary);color:#fff;font:700 10.5px/16px system-ui,sans-serif;text-align:center;font-variant-numeric:tabular-nums}\n.btn[data-marks][data-on=\"false\"]{opacity:.55}\n.mk-menu{padding:.65rem .7rem;border:1px solid var(--k-line);border-radius:12px;background:var(--k-surface);color:var(--k-text);box-shadow:0 18px 44px rgba(27,37,89,.22);white-space:normal;text-align:left;letter-spacing:normal;font-size:13px}\n.mk-menu>b{display:block;margin:0 0 .45rem}\n.mk-modes{display:flex;flex-wrap:wrap;gap:.3rem;margin:0 0 .45rem}\n.mk-modes button{min-height:30px;padding:0 .7rem;border:1px solid var(--k-line);border-radius:999px;background:none;color:inherit;font:inherit;font-size:12.5px;cursor:pointer}\n.mk-modes button[aria-pressed=\"true\"]{border-color:var(--k-primary);color:var(--k-primary);font-weight:600}\n.mk-menu small{display:block;color:var(--k-muted);font-size:12px}\n.mk-pin{position:fixed;z-index:1;min-width:20px;height:20px;padding:0 5px;border:2px solid #fff;border-radius:999px;background:#475569;color:#fff;font:700 11.5px/16px ui-monospace,Menlo,monospace;text-align:center;box-shadow:0 1px 5px rgba(0,0,0,.3);cursor:pointer;pointer-events:auto}\n.mk-pin[hidden]{display:none}\n.mk-pin.is-doing{background:#2563eb}\n.mk-pin.is-need{background:#b45309}\n.mk-pin.is-done{background:#16a34a}\n.mk-pin.is-doing::after{content:\"\";position:absolute;inset:-5px;border:2px solid transparent;border-top-color:#2563eb;border-right-color:#2563eb;border-radius:999px;animation:kb-spin .9s linear infinite;pointer-events:none}\n@keyframes kb-spin{to{transform:rotate(360deg)}}\n@media (prefers-reduced-motion:reduce){.mk-pin.is-doing::after{animation:none;border-style:dotted;border-color:#2563eb}}\n.mk-act{position:fixed;z-index:3;min-width:9.5rem;padding:6px;border:1px solid #cbd5e1;border-radius:10px;background:#fff;color:#0f172a;box-shadow:0 8px 24px rgba(15,23,42,.18);font:13px/1.35 system-ui,-apple-system,'IBM Plex Sans KR',sans-serif;pointer-events:auto;display:grid;gap:2px}\n.mk-act p{margin:2px 6px 4px;color:#64748b;font-size:11.5px}\n.mk-act button{all:unset;box-sizing:border-box;padding:6px 8px;border-radius:6px;cursor:pointer}\n.mk-act button:hover,.mk-act button:focus-visible{background:#eef2ff;outline:2px solid #4318ff;outline-offset:-2px}\n.mk-act button[data-a=done]{color:#15803d}\n.mk-act button[data-a=fail]{color:#b91c1c}\n.mk-act button:disabled{opacity:.5;cursor:default}\n.mk-pin.is-later{background:#64748b}\n.mk-pin.is-guess{border-style:dashed;border-color:#b45309;background:#fff;color:#7c2d12}\n.mk-pin.is-star{box-shadow:0 0 0 2px #f59e0b,0 1px 5px rgba(0,0,0,.3)}\n.mk-pin:hover,.mk-pin:focus-visible{transform:scale(1.15);outline:2px solid #4318ff;outline-offset:1px}\n.mk-box{position:fixed;border:2px solid #4318ff;border-radius:6px;background:rgba(67,24,255,.06);pointer-events:none}\n.mk-box.is-guess{border-style:dashed}\n.mk-box[hidden]{display:none}\n.h-item.is-flash>summary{outline:2px solid var(--k-primary);outline-offset:-2px;border-radius:6px}\n@media (prefers-reduced-motion:reduce){.mk-pin:hover{transform:none}}\n/* 화면 표시 2차 (1.0.35) — 화면 밖 안내 칩 · 칩으로 간 핀 강조 · 굵은 포인터 핀 크기 */\n.mk-edge{position:fixed;left:50%;transform:translateX(-50%);z-index:2;min-height:28px;padding:0 .75rem;border:1px solid var(--k-line);border-radius:999px;background:var(--k-surface);color:var(--k-text);font:600 12.5px/26px system-ui,sans-serif;box-shadow:0 4px 14px rgba(27,37,89,.18);cursor:pointer;pointer-events:auto;white-space:nowrap}\n.mk-edge[hidden]{display:none}\n.mk-edge:focus-visible{outline:2px solid #4318ff;outline-offset:2px}\n.mk-pin.is-flash{outline:3px solid #4318ff;outline-offset:2px}\n.mk-pin.is-q{border-radius:999px 999px 999px 3px}\n.mk-list{list-style:none;margin:.45rem 0 0;padding:.35rem 0 0;border-top:1px solid var(--k-line);max-height:min(40vh,18rem);overflow-y:auto;overflow-x:hidden}\n.mk-list li{margin:0}\n.mk-list button{display:grid;grid-template-columns:auto auto 1fr;grid-template-rows:auto auto;column-gap:.35rem;align-items:center;width:100%;min-height:36px;padding:.25rem .3rem;border:0;border-radius:8px;background:none;color:inherit;font:inherit;font-size:12.5px;text-align:left;cursor:pointer}\n.mk-list button:hover,.mk-list button:focus-visible{background:color-mix(in srgb,var(--k-primary) 8%,transparent)}\n.mk-list .mk-no{grid-row:1/3;min-width:20px;height:20px;padding:0 5px;border-radius:999px;background:#475569;color:#fff;font:700 11.5px/20px ui-monospace,Menlo,monospace;text-align:center}\n.mk-list .mk-no.is-doing{background:#2563eb}.mk-list .mk-no.is-need{background:#b45309}.mk-list .mk-no.is-done{background:#94a3b8}.mk-list .mk-no.is-later{background:#64748b}\n.mk-list .mk-no.is-q{border-radius:999px 999px 999px 3px}\n.mk-list .tag{font-style:normal;font-size:11px;padding:0 .4rem;border-radius:999px;border:1px solid var(--k-line)}\n.mk-list .tag[data-kind=\"질문\"]{border-color:#b45309;color:#b45309}\n.mk-list .tag[data-kind=\"요청\"]{border-color:var(--k-primary);color:var(--k-primary)}\n.mk-list .mk-t{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.mk-list small{grid-column:2/4;font-size:11px}\n@media (pointer:coarse){.mk-pin{min-width:24px;height:24px;line-height:20px}}\n/* ── 업무 (1.0.38) — 화면에 안 묶인 문의: 막대 칩 · 안내 한 줄 · 종류 색 · 업무 줄의 단계 막대 · 돌아가는 표시 · 확인할 곳 */\n.btn.wk-chip{position:relative;gap:.25rem;padding:0 .55rem;border:1px solid color-mix(in srgb,#0f766e 55%,var(--k-line));color:#0f766e;font-size:12px;font-weight:600}\n.btn.wk-chip[hidden]{display:none}\n.btn.wk-chip b{font-variant-numeric:tabular-nums}\n:host([data-mode=dark]) .btn.wk-chip{color:#5eead4;border-color:color-mix(in srgb,#5eead4 45%,var(--k-line))}\n@media (max-width:768px){.bar.is-open>.btn.wk-chip{display:none}}   /* 좁은 화면은 펼친 막대가 한 줄을 넘지 않게 — 업무는 기록 「업무」 탭에서 */\n.wk-note{margin:0 0 .45rem;padding:.3rem .55rem;border-radius:8px;background:color-mix(in srgb,#0f766e 10%,var(--k-surface));color:var(--k-ink);font-size:12px}\n.kinds button.is-on[data-kind=업무]{border-color:#0f766e;background:color-mix(in srgb,#0f766e 12%,transparent);color:#0f766e}\n.tag[data-kind=업무]{border-color:#0f766e;color:#0f766e}\n:host([data-mode=dark]) .kinds button.is-on[data-kind=업무],:host([data-mode=dark]) .tag[data-kind=업무]{border-color:#5eead4;color:#5eead4}\n.h-item>summary>.wk{flex:none;display:inline-flex;align-items:center;gap:.25rem;font-size:11.5px;color:var(--k-muted);white-space:nowrap}\n.h-item>summary>.wk[hidden]{display:none}\n.wk-bar{letter-spacing:-.05em;color:#0f766e}\n.wk-n{font-weight:700;font-variant-numeric:tabular-nums;color:var(--k-ink)}\n.wk-ok{color:var(--k-ok);font-weight:700}\n.wk-spin{position:relative;display:inline-block;width:12px;height:12px;border:2px solid transparent;border-top-color:#2563eb;border-right-color:#2563eb;border-radius:999px;animation:kb-spin .9s linear infinite}\n@media (prefers-reduced-motion:reduce){.wk-spin{animation:none;border-style:dotted;border-color:#2563eb}}\n.wk-place{display:flex;flex-wrap:wrap;align-items:center;gap:.35rem;margin-top:.15rem;font-size:11.5px;color:var(--k-muted);min-width:0}\n.wk-place[hidden]{display:none}\n.wk-place code{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}\n.wk-open{padding:.05rem .5rem;border:1px solid #0f766e;border-radius:999px;color:#0f766e;font-weight:600;text-decoration:none}\n.tabs.is-src.is-moot [data-h-src]{opacity:.45}   /* 확인 필요 · 업무 — 출처 칩은 쓰지 않는다 (1.0.41 F163) */\n.tabs.is-src .src-note{align-self:center;margin-left:.3rem;font-size:11px;color:var(--k-ink);font-weight:600}\n.tabs.is-src .src-note[hidden]{display:none}\n.tag.other-menu-tag{border-style:dashed;color:var(--k-muted)}\n\n/* 로그 판 (1.0.39) — 문의 판 머리 「로그」 에서 연다. 종류 · 시각 거르기, txt 내려받기 · 문의에 붙이기 */\n.klog{flex:none;padding:.15rem .45rem;border:1px solid var(--k-line);border-radius:999px;background:transparent;color:var(--k-muted);font:inherit;font-size:11px;line-height:1.4;cursor:pointer}\n.klog[aria-expanded=\"true\"],.klog:hover{color:var(--k-text);border-color:var(--k-muted)}\n.logs{display:flex;flex-direction:column;gap:.4rem;width:min(40rem,94vw);max-height:min(70vh,34rem);font-size:12.5px}\n.logs .tabs{display:flex;flex-wrap:wrap;gap:.25rem}\n.logs .tabs button{padding:.1rem .5rem;border:1px solid var(--k-line);border-radius:999px;background:transparent;color:var(--k-muted);font:inherit;cursor:pointer}\n.logs .tabs button[aria-pressed=\"true\"]{color:var(--k-text);border-color:var(--k-text);font-weight:600}\n.lg-list{flex:1;min-height:6rem;margin:0;padding:0;list-style:none;overflow:auto;border-top:1px solid var(--k-line)}\n.lg-list li{display:grid;grid-template-columns:auto auto minmax(0,1fr);gap:.45rem;padding:.2rem 0;border-bottom:1px solid var(--k-line);align-items:baseline}\n.lg-list time{color:var(--k-muted);font-variant-numeric:tabular-nums}\n.lg-list em{font-style:normal;font-size:11px;color:var(--k-muted);white-space:nowrap}\n.lg-list li[data-lg-k=\"error\"] em,.lg-list li[data-lg-k=\"script\"] em,.lg-list li[data-lg-k=\"req\"] em{color:#c0392b}\n.lg-list li[data-lg-k=\"warn\"] em{color:#b7791f}\n.lg-list span{overflow-wrap:anywhere;word-break:break-word}\n.lg-none{margin:0;color:var(--k-muted)}\n.lg-acts{display:flex;justify-content:flex-end;gap:.4rem;flex-wrap:wrap}\n.lg-acts [data-lg-dl]{margin-left:auto}\n.lg-acts .act-link{text-decoration:none;display:inline-flex;align-items:center}\n.lg-att{display:flex;align-items:center;gap:.4rem;margin:0 0 .4rem;padding:.25rem .5rem;border:1px dashed var(--k-line);border-radius:8px;color:var(--k-muted);font-size:12px}\n.lg-att span{flex:1;min-width:0}\n.lg-att button{border:0;background:transparent;color:inherit;font:inherit;cursor:pointer}\n/* Atelier 카드 칩 (link 1, 2026-12-04) — 기록 줄 요약 아래 한 줄. 꺼짐이면 흐리게 + 「(Atelier 꺼짐 · HH:MM 기준)」. 좁으면 칩 안에서 줄을 바꾼다(넘침 · 잘림 없음) */\n.h-item>summary small.h-card-line{margin-top:.15rem;white-space:normal;overflow:visible}\n.h-card{display:inline-block;max-width:100%;box-sizing:border-box;overflow-wrap:anywhere;padding:0 .4rem;border:1px solid color-mix(in srgb,var(--k-accent) 55%,transparent);border-radius:999px;color:var(--k-ink);font-size:11px;font-weight:600;line-height:1.5;text-decoration:none}\na.h-card:hover,a.h-card:focus-visible{background:color-mix(in srgb,var(--k-accent) 12%,transparent);text-decoration:underline}\n.h-card i{font-style:normal;font-weight:400;color:var(--k-muted)}\n.h-card.is-off{border-style:dashed;color:var(--k-muted)}\n\n/* 긴 내 질문 접기 (1.0.48) — 본문 한 벌을 --kq-lines 줄로 자르고(…), 넘칠 때만 단추 */\n.kq{min-width:0}\n.kq-body{min-width:0;overflow-wrap:anywhere}\n.kq-body>.fx{display:block}   /* grid 면 line-clamp 가 안 먹는다 */\n.kq-body>.fx>*+*{margin-top:4px}\n.kq-body .fx-l{display:block}\n.kq-body .fx-l>li+li{margin-top:2px}\n.kq-body a,.kq-body code{overflow-wrap:anywhere;word-break:break-all}\n.kq:not(.is-open) .kq-body{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:var(--kq-lines,5);overflow:hidden}\n.kq-btn{display:inline-flex;align-items:center;min-height:32px;margin:.15rem 0 0;padding:0 .5rem;border:1px solid var(--k-line);border-radius:8px;background:var(--k-surface);color:var(--k-ink);font-family:inherit;font-size:12px;font-weight:600;line-height:1;cursor:pointer}\n.kq-btn[hidden]{display:none}\n.kq-btn:focus-visible{outline:2px solid var(--k-primary);outline-offset:2px}\n@media (max-width:640px){.kq-btn{min-height:44px;padding:0 .8rem}}\n\n/* ── 1.0.49 막대 4칸(기록 · 짚기 · 문의 · ⋯) — 알약은 넓은 화면에서 숨기고, 처리 중 · 답 옴 · 끊김은 단추 모서리로 ── */\n@media (min-width:769px){.badge{display:none}}\n.badge .dn{display:none;width:7px;height:7px;border-radius:50%;background:#fff}\n.bar[data-sent=done] .badge .dn{display:inline-block}\n.bar.is-unlinked .badge .dn{display:none}\n.btn .ring,.btn .dn{position:absolute;display:none;border-radius:50%;pointer-events:none}\n.btn .ring{top:1px;left:1px;width:9px;height:9px;border:2px solid color-mix(in srgb,#0e7490 30%,transparent);border-top-color:#0e7490;animation:k-spin .9s linear infinite}\n.btn .dn{top:3px;right:3px;width:8px;height:8px;background:#4318ff;box-shadow:0 0 0 2px var(--k-surface)}\n.btn .pend{position:absolute;display:none;bottom:-4px;right:-6px;min-width:15px;height:15px;padding:0 4px;border-radius:999px;background:#0e7490;color:#fff;font:700 10px/15px system-ui,sans-serif;text-align:center;font-variant-numeric:tabular-nums}\n.bar[data-sent=busy]:not(.is-unlinked) [data-history] .ring{display:block}\n.bar[data-sent=busy]:not(.is-unlinked) [data-history] .pend:not(:empty){display:block}\n.bar[data-sent=done]:not(.is-unlinked) [data-history] .dn{display:block}\n.bar.chat-busy:not(.is-unlinked) [data-more] .ring{display:block}\n.bar.chat-new [data-more] .dn{display:block}\n/* 연결 끊김(빨강) — 알약이 하던 일을 문의 점 · 막대 테두리가 맡는다. 끊김은 처리 중 · 답 옴보다 앞선다 */\n.bar.is-unlinked{border-style:solid;border-color:#c53030}\n.bar.is-unlinked [data-ask] .dot{background:#c53030;box-shadow:0 0 0 3px rgba(197,48,48,.22)}\n.more-menu{position:absolute;top:calc(100% + .5rem);right:0;z-index:4;min-width:11.5rem;padding:.3rem;border:1px solid var(--k-line);border-radius:12px;background:var(--k-surface);color:var(--k-text);box-shadow:0 18px 44px rgba(27,37,89,.22);white-space:normal;letter-spacing:normal;font-size:13px}\n.more-menu[hidden]{display:none}\n:host(.k-left) .more-menu{left:0;right:auto}\n.more-menu .mi{display:flex;width:100%;justify-content:flex-start;gap:.6rem;min-height:34px;padding:.3rem .65rem;border-radius:8px;text-align:left}\n.more-menu .mi svg{order:1}.more-menu .mi .ml{order:2;flex:1}.more-menu .mi .kbc-n,.more-menu .mi .mk-n{order:3}.more-menu .mi .kbc-dot{order:0}\n.more-menu .mi .mk-n{position:static}\n.more-menu .mi:focus-visible{outline-offset:-2px}\n.more-menu [data-tip]::after{display:none!important}\n@media (max-width:768px){\n  .more-menu,:host(.k-left) .more-menu{position:fixed;left:8px;right:auto;top:auto;bottom:64px;width:12.5rem;margin-left:0!important}\n  .bar:not(.is-open)>.badge{display:inline-flex}\n}\n@media (prefers-reduced-motion:reduce){.btn .ring{animation:none}}\n";
const PRESETS = {};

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

// 옛 전역 모양(Kokbar.active · reason · config)도 같은 뜻으로 읽힌다
global.Kokbar = { version: VERSION, presets: PRESETS, mount, get: () => current, _fromTag: fromTag,
    get active() { return !! current; }, get reason() { return current ? undefined : lastReason; }, get config() { return current ? current.config : undefined; } };
if ( SCRIPT ) fromTag(SCRIPT);
})(globalThis);
