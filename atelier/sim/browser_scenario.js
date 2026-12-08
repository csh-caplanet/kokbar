// 검증 장부 고정 회귀표 — 브라우저 3종(Playwright · Claude in Chrome · ego)이 같은 동작을 하도록 이 함수 하나를 그대로 돌린다.
// 부르는 법: (SCENARIO)('도구 이름') → 수치 객체. 데모(atelier/sim/demo.py) 의 /ledger 에서.
async (tag) => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s, el = document) => el.querySelector(s), qa = (s, el = document) => [...el.querySelectorAll(s)];
  const ov = () => document.documentElement.scrollWidth > document.documentElement.clientWidth;
  const out = { tag, width: innerWidth };
  await sleep(800);
  q('[data-view=one]').click(); await sleep(250);
  out.one = { sections: qa('#main section.br').length, rows: qa('#main .it').length, overflow: ov() };
  q('[data-view=all]').click(); await sleep(250);
  out.all = { sections: qa('#main section.br').length, side: qa('#blist .bl').length, rows: qa('#main .it').length, overflow: ov() };
  // 거르기 「실패」 — 남은 줄은 모두 옛 버전 아닌 실패 칸이 있어야 한다
  const sec0 = qa('#main section.br').find((s) => q('.it', s));
  const b0 = sec0.dataset.branch;
  q('.chip[data-f=failing]', sec0).click(); await sleep(200);
  let s = qa('#main section.br').find((x) => x.dataset.branch === b0);
  const fr = qa('.it', s);
  out.filter_failing = { rows: fr.length, all_have_fail: fr.every((it) => q('.c[data-r=fail][data-stale="0"]', it)) };
  q('.chip[data-f=all]', s).click(); await sleep(200);
  // 줄 펼치고 테스트 남기기
  s = qa('#main section.br').find((x) => x.dataset.branch === b0);
  const it = q('.it', s), id = it.dataset.id, n = id.split('#').pop();
  q('.row', it).click(); await sleep(150);
  out.opened = q('details.more', it).open;
  const f = q('form.add', it);
  f.kind.value = 'ego'; f.result.value = 'partial'; f.how.value = '회귀표 ' + tag; f.requestSubmit(); await sleep(1500);
  let it2 = qa('#main .it').find((x) => x.dataset.id === id);
  out.form = { cell: q('.c[data-k=ego]', it2).dataset.r, still_open: q('details.more', it2).open,
               top_how: (q('.hist .h span:nth-child(5)', it2) || {}).textContent };
  // 붙여 넣기 — 못 읽는 줄이 있으면 저장 단추가 꺼져야 하고, 지우면 저장된다
  s = qa('#main section.br').find((x) => x.dataset.branch === b0);
  let pd = q('details.paste', s); pd.open = true;
  q('textarea', pd).value = `${n} 크롬 통과 붙여넣기 ${tag}\n9999 통과`;
  q('[data-act=parse]', pd).click(); await sleep(900);
  s = qa('#main section.br').find((x) => x.dataset.branch === b0); pd = q('details.paste', s);
  out.paste_bad = { errors: qa('.pv-out .e', pd).length, save_disabled: q('[data-act=save]', pd).disabled };
  q('textarea', pd).value = `${n} 크롬 통과 붙여넣기 ${tag}`;
  q('[data-act=parse]', pd).click(); await sleep(900);
  s = qa('#main section.br').find((x) => x.dataset.branch === b0); pd = q('details.paste', s);
  out.paste_ok = { runs: qa('.pv-out div:not(.e)', pd).length, save_disabled: q('[data-act=save]', pd).disabled };
  q('[data-act=save]', pd).click(); await sleep(1800);
  it2 = qa('#main .it').find((x) => x.dataset.id === id);
  s = qa('#main section.br').find((x) => x.dataset.branch === b0);
  out.paste_saved = { chrome_cell: q('.c[data-k=chrome]', it2).dataset.r, toast: q('#toast').textContent,
                      textarea_empty: q('details.paste textarea', s).value === '' };
  const cd = q('#main .c[data-r=pass]');                       // 칸 안에서 기호 아래에 날짜
  out.cell_stack = cd ? q('.d', cd).getBoundingClientRect().top >= q('.m', cd).getBoundingClientRect().bottom - 1 : 'pass 칸 없음';
  // 미리보기 — 주소가 / 인 작업(같은 출처)
  const withUrl = qa('#main .it').map((x) => [x, q('[data-act=pv]', x)]).find(([, b]) => b && b.dataset.url === '/');
  if (withUrl) {
    q('details.more', withUrl[0]).open = true; withUrl[1].click(); await sleep(2500);
    const fr2 = q('#pvf');
    let title = ''; try { title = fr2.contentDocument.title; } catch (e) { title = '(남의 출처)'; }
    out.preview = { shown: q('#wrap').classList.contains('has-pv'), failed: q('#pv').classList.contains('failed'), title,
                    newwin: q('#pvopen').getAttribute('href'), overflow: ov() };
    q('#pvclose').click(); await sleep(200);
  } else out.preview = 'url / 작업 없음';
  out.popout = q('#popout').getAttribute('href');
  out.end_overflow = ov();
  return out;
}
