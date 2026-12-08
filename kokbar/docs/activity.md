# 활동 기록 (1.0.43)

결론: 로컬 시험 중 **어느 요소를 많이 누르는지 · 언제 얼마나 움직였는지**를 막대가 모아 수신기에 남긴다. 기본 켬이고, 수신기 화면 `http://127.0.0.1:<포트>/activity` 에서 본다(막대 「로그」 판의 「활동 기록 ↗」).

<details>
<summary>켜고 끄기</summary>

| 어디서 | 끄는 법 |
|---|---|
| 수신기 (정본) | `kokbar serve … --activity off` · `KOKBAR_ACTIVITY=off` · `kokbar.toml` `[serve] activity = false`. `/ping` 에 `"activity": false` 가 실리고 막대는 모으지도 보내지도 않는다. `POST /activity` 는 404 `off` |
| 막대 하나만 | `<script … data-activity="off">` · `Kokbar.mount({ activity: false })` · preset `activity: false` |

옛 수신기(1.0.42 까지, `/ping` 에 `activity` 없음)에는 보내지 않는다.

</details>

<details>
<summary>모으는 것 · 안 모으는 것</summary>

| 사건 | 칸 |
|---|---|
| `click` | 누른 요소 `el {tag, id, role, name, sel}` · 자리 `x · y`(화면 비율 0~1, 소수 셋) |
| `route` | 주소 바뀜 (pushState · replaceState · 뒤로/앞으로 · 해시) |
| `key` · `scroll` | **횟수만** `n` — 같은 페이지 5초 안은 한 줄로 묶는다. 누른 글자는 없다 |
| `visible` · `hidden` | 탭 보임 · 숨김 |

모든 사건에 `t`(막대 시각 ms) · `page`(경로 — 쿼리는 **키 이름만**, 값 · 해시 버림).
`name` = aria-label, 없으면 보이는 글 40자(코드 포인트). %xx 를 풀고 비밀 이름=값(password= · token= · api_key: · Authorization …) · 이메일 · 휴대전화 · uuid · 긴 토큰 · 5자리 넘는 숫자는 `***`(막대 「최근 동작」 과 같은 규칙, 이메일 · 긴 숫자는 수신기가 한 번 더 가린다). 목록(select · datalist)의 option 글은 고른 값이라 이름 없음.

**절대 안 모음:** input · textarea · select 의 값과 친 글자, 비밀번호 칸과 그 이름표, 입력 칸을 품은 칸의 글, contenteditable 안 글, 쿠키 · 스토리지 · 쿼리 값, 콕바 자기 막대 · 판 · 짚기 겹층 안 누름.

</details>

<details>
<summary>보내기 · 기록 자리</summary>

- 막대는 10초마다 · 탭을 숨길 때 · 페이지를 떠날 때(pagehide) 한 묶음 `POST /activity` `{project, bid, events:[…], dropped?}`. 묶음은 60KB 안(`fetch keepalive` 한도 64KB) — 남은 것은 다음 묶음으로, 버리는 것은 떠날 때 못 실은 것뿐(버린 수는 그 묶음의 `dropped`).
- `bid` = 묶음 id. 성공을 못 본 묶음은 같은 bid · 같은 사건으로 다시 보내고, 수신기는 최근 bid 2000개를 기억해 두 번 붙이지 않는다(응답 `dup: true`). 수신기를 다시 켜면 잊는다.
- 끊기면 최대 500건(다시 보낼 묶음 포함)까지 들고 있다가 다시 붙으면 보낸다. 넘치면 오래된 것부터 버리고 버린 수를 `dropped` 로 싣는다(수신기 줄 `{"k":"dropped","n":…}`).
- 수신기: 허용 origin 만 · 본문 256KB · 한 묶음 1000건 · `project` 가 다르면 409. 응답 `{ok, saved, bad, dropped}`.
- 기록: `<문의 폴더>/activity/YYYY-MM-DD.jsonl` 한 줄 한 사건 + `rt`(받은 시각) · `o`(보낸 화면 호스트:포트). 하루 파일은 20MB 를 넘기지 않는다 — 들어가는 앞부분만 쓰고 못 쓴 것은 `activity/dropped.json` `{날짜: {full: 사건 수, bar: 막대 넘침 수}}` 에 센다.
- 지울 때는 그 날짜 파일을 지운다. 커밋하지 않는다.

</details>

<details>
<summary>보는 법</summary>

`GET /activity` — 이 컴퓨터에서만(Host 가 수신기 주소). 막대 링크처럼 다른 화면에서 연 탐색은 열리고, 자료(`GET /activity/data`)는 같은 출처만 읽는다.

1. 많이 누른 요소 — 요소(이름 · CSS 경로) · 페이지 · 횟수 · 마지막 시각, 위 50개
2. 활동량 — 10분 칸 144개 막대(클릭 · 키 · 스크롤), 칸에 올리면 이동 · 활동한 분 수
3. 낱건 — 최신부터 100건씩, 펼치면 그 줄 JSON · 「더 보기」

날짜 · 페이지로 거른다(막대 넘침 수는 거르지 않은 그날 전체). 「더 보기」 는 첫 쪽의 `total` 을 `n` 으로 실어 그 뒤 온 사건이 쪽을 밀지 않는다. 자료 `GET /activity/data?day=YYYY-MM-DD&path=<경로>&page=N&n=<첫 쪽 total>` → `{day, days, paths, totals, dropped:{full, bar}, top, buckets(144), total, page, page_count, size, items}` — 다른 도구도 이것을 읽으면 된다.

</details>
