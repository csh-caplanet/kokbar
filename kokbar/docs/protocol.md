# 프로토콜 v1

옛 수신기 `serve_ask.py`(사내 관리자 앱, 2026-10-02 판)와 **같다**. 같은 입력에 같은 응답 · 같은 기록 바이트가 나오는지 `tests/server/test_golden.py` 가 본다.
바뀌면 안 되는 이유: Atelier · 9998 기록 화면 · `atl kokbar` 가 기록 파일을 손대지 않고 읽는다.

<details>
<summary>엔드포인트</summary>

| 요청 | 누가 | 응답 |
|---|---|---|
| `GET /ping` | 누구나 | `{"ok":true,"tool":"kokbar","v":1,"project":"…","server":"1.0.0","activity":true}` — `server` 만 1.0 에서 더함 · `activity`(활동 기록을 받는가) 1.0.43 에서 더함. 1.0.42: `?n=<영숫자 1~40>` 이면 끝에 `"n"` 을 그대로 되돌린다 — 막대는 되돌림 번호가 맞을 때만 연결로 본다(서비스 워커 캐시 · 프록시의 옛 응답 가리기, 1.0.42+ 인데 `n` 이 없으면 옛 응답). 연동(link 1): `activity` 뒤에 `"caps":["ask","history","notes","events","activity","inbox","cards","trace"]`(`--activity off` 면 activity, `--trace off` 면 trace 빠짐 — 1.0.46 에서 trace 를 맨 끝에 더함) · `"atelier":true\|false` 를 덧붙인다 — `n` 은 늘 맨 끝. 주소는 싣지 않는다(→ `/about`) |
| `GET /about` | 허용 origin | 연결 정보 `{ok, project, dir, server, v, version, latest, releases, also, forge, forge_handler, forge_updates, links}`. `links`(link 1) = `{"atelier": "http://127.0.0.1:<포트>"}`, 못 찾았으면 `""` — 막대의 카드 칩이 `<주소>/#card=<id>` 로 연다 |
| `POST /ask` | 허용 origin | 본문 `text/plain` 의 JSON `{text, url, images:[dataURL…], kind?}`, 20MB. → `{"ok":true}` · 400(`length`·`json`·`shape`·`empty`·`images`·`image-data`) · 413 · 400 `length`(음수 · 숫자 아님) · 403 · 503(`busy`, once 모드에서 이미 한 건 받음) · 500(`save`) |
| `GET /history?limit=N&kind=K&source=S` | 허용 origin | `{ok, total, open, kinds:{종류:{total,open}}, sources:{열쇠:{label,origin,total,open}}, items:[…최신부터]}`. limit 기본 30 · 최대 500. source(1.0.12, 포트 · 호스트:포트 · 이름) → kind 로 거른 뒤 limit. `sources` 는 거르기 전 전체(열쇠 = 포트) |
| `GET /notes` | 허용 origin | `{ok, notes:[…적힌 순서, 최근 500]}` |
| `GET /shot/<파일>` | Referer 가 허용 origin 의 화면(또는 이 수신기의 `/inbox`) | 문의에 붙은 사진. 심볼릭 링크 · 폴더 밖 실제 자리는 403 |
| `GET /v/<버전>/kokbar.js` · `.mjs` · `.d.ts` | 누구나 | `releases/<버전>/` 의 파일. 오래 캐시(immutable) · ETag. 심볼릭 링크 · 폴더 밖 실제 자리는 404 |
| `GET /v/latest/…` | 누구나 | 가장 높은 버전 (시험용, `no-cache`) |
| `GET /kokbar.js` | 누구나 | 수신기 설정의 고정 버전. 없으면 404 `no-version` |
| `GET /inbox` · `/inbox/data` | 이 컴퓨터 (Host 가 `127.0.0.1:<포트>` · `localhost:<포트>`) | 사람이 보는 받은 문의 화면 · 그 자료 |
| `POST /inbox/say` | Origin 이 이 수신기 자신 | `{ask, text, kind:진행\|완료\|질문\|안 함}`. `--also` 항목은 403 `read-only`. 「안 함」(1.0.39)은 완료처럼 닫고 결과 줄에 「안 함: 이유」 |
| `GET /events?since=N` | 허용 origin | (1.0.39) 업무 사건 피드 `{ok, epoch, last, events:[{seq,ts,ask,end,who,by,what}], more}` — 끝난 업무(완료 · 안 함 · 취소)를 수신기가 정해 seq 를 붙인다. since 없으면 last 만, 500 개씩. 규칙표 `docs/work-notify.md`. 옛 수신기는 404 — 막대는 1.0.38 판정으로 |
| `POST /activity` | 허용 origin | (1.0.43) 활동 기록 묶음 `text/plain` JSON `{project?, bid?, events:[…최대 1000], dropped?}` 256KB → `{ok, saved, bad, dropped}` (같은 bid 다시면 `saved 0 · dup true`) · 400(`length` · `json` · `shape`) · 409 `project`(막대 project 가 다름) · 413(`too-large` · `too-many`) · 404 `off`(`--activity off`). 칸 · 가림 · 기록 자리는 [활동 기록](activity.md) |
| `GET /activity` · `/activity/data` | 이 컴퓨터 | (1.0.43) 활동 기록 화면 · 그 자료 `?day&path&page&n`. 화면은 다른 화면 링크의 탐색(`Sec-Fetch-Mode: navigate` · `Dest: document`)도 받고, 자료는 `/inbox/data` 처럼 같은 출처만 |
| `POST /trace` | 허용 origin | (1.0.46) 진단 기록 묶음 `text/plain` JSON `{project?, bid?, events:[…최대 200], lost?}` 64KB → `{ok, saved, bad}` (같은 bid 다시면 `saved 0 · dup true`) · 400(`length` · `json` · `shape`) · 409 `project` · 413(`too-large` · `too-many`) · 404 `off`(`--trace off`). 막대가 보내는 건 `bar.mount conn.up conn.down send.ok send.fail chat.gap bar.error` 뿐, 받는 칸은 허용 목록(id · cid · ok · st · why · ms · v · n · t)뿐이다. 수신기는 허용 안 된 origin 의 요청(ping 포함)과 4xx · 5xx 응답도 스스로 남긴다(`ask.reject` · `rx.error`, 같은 origin 은 1분에 한 줄 + `n`). 칸 · 사건 이름 정본은 [진단 기록](trace.md) |
| `GET /trace` · `/trace/data` | 이 컴퓨터 | (1.0.46) 진단 기록 화면 · 그 자료 `?day&id&errors=1&at=HH:MM&page&n`. 접근 규칙은 `/activity` 와 같다 |

`--also 이름=문의폴더[:답폴더]` — 다른 수신기의 기록을 `src=이름` 을 달아 `/history` · `/notes` · `/inbox` 에 섞는다. 읽기만 한다.
막대가 그려지는 호스트는 고정이다 — `localhost` · `127.0.0.1` · `::1` · `*.localhost` · `*.test`, 옵션으로 넓힐 수 없다(브라우저 쪽 규칙). 수신기는 `127.0.0.1` 에만 묶는다.
허용 origin 은 `--allow-origin`(여러 번, `local` = 이 컴퓨터 화면 전부 — localhost · 127.0.0.1 · [::1] · *.localhost · *.test 의 어느 포트든) → `KOKBAR_ORIGINS`(콤마) → `kokbar.toml`. CORS 응답은 허용 origin 에만, `Access-Control-Allow-Private-Network: true` 를 붙인다.

(1.0.41) `--project` 가 있으면 모든 응답에 `X-Kokbar-Project: <프로젝트 이름, 퍼센트 인코딩>` 과 `Access-Control-Expose-Headers: X-Kokbar-Project` 를 붙인다(두 판 같은 바이트).
막대는 이 머리가 자기 `project` 와 다르면 그 응답을 쓰지 않고 바로 「다른 프로젝트」 로 바꾸며, 그동안 `/ping` 말고는 보내지 않는다 — 같은 포트에 다른 프로젝트 수신기가 떴을 때 기록 · 피드 기억을 덮지 않는다.
머리가 없는 읽기(GET) 응답(1.0.40 까지 옛 수신기)은 받은 뒤 `/ping` 의 `project` 로 같은 프로젝트인지 보고 쓴다(1.0.42) — 아니면 버리고 숫자 · 기록을 그대로 둔다.

(1.0.43) 본문 글 칸 — 두 수신기 다 본문을 읽자마자 홀로 선 서로게이트(반쪽 이모지)를 U+FFFD 로 바꿔 같은 바이트로 남긴다(`/ask` · `/forge` · `/done` · `/inbox/say` · `/activity`). `/done` · `/inbox/say` 의 `text: null` 은 빈 글. 막대는 글을 코드 포인트로 자르고, 문의 「주소:」 줄 · `url` 은 쿼리 이름(%xx 풀고 소문자) 「전체」 가 비밀 이름(token · access_token · password · secret · api_key · key · auth · sig · session · sid · jwt · otp · email · phone · tel … — 표는 막대 util.js `HREF_SECRET`)일 때만 값을 `***` 로 보낸다. 해시는 `a=b&c=d` 꼴과 해시 라우트의 `?` 뒤만 같은 규칙. 경로 · 일반 쿼리(keyword · product_code · code …) · `?ask=` 는 그대로.

(1.0.41) `POST /ask` 본문의 `fails` — 막대가 본 실패한 요청 시각(ms, 최근 5)이다. 수신기에 서버 로그 꼬리(`--server-log`)를 켰을 때만 쓴다(`attach.md` 「서버 로그 꼬리」). 보내기 결과 규칙(413 · 400 · 5xx 는 글을 칸에 두고 원인 안내, 시간 초과는 같은 cid 로 확인)은 막대 core.js `postTo` · bar.js `sendAsk` 가 정본이다.

</details>

<details>
<summary>Atelier 연동 (link 1, 2026-12-04)</summary>

세 모드 · 서로 찾기 · 끊김 · 카드 칩은 [link.md](link.md). 여기는 수신기 쪽 약속만 적는다. 다 덧붙임이라 옛 막대 · 옛 기록은 그대로다.

| 무엇 | 꼴 |
|---|---|
| 실행 파일 | `<문의 폴더>/.run/kokbar.json` 한 줄 `{"tool":"kokbar","version","link":1,"port","pid","project","nonce"(16 hex),"started"(YYYY-MM-DDTHH:MM:SS),"caps"}`. READY 줄 **앞에** 바꿔치기로 쓰고, 깨끗이 끝날 때(SIGTERM · Ctrl-C · once 한 건) 지운다 — 파일의 `nonce` 가 내 것일 때만. `.run/.gitignore`(`*`) 를 같이 둔다. 못 쓰면 경고 한 줄, 받기는 그대로. SIGTERM 종료 코드는 0 |
| 카드 짝 | `<문의 폴더>/card-links.json` `{"<문의 id>": {"card","state","title","at"}}` — Atelier 가 바꿔치기로 쓰고 수신기는 읽기만. 있으면 `/history` 항목(이 폴더 것만, `--also` 는 아님) 맨 끝에 `"card": {"card","state","title","at"}` (글이 아니면 빈 글, 80 · 40 · 200 · 40 자). `card` 가 빈 칸 · 깨진 파일은 무시. 파일이 없으면 바이트 그대로 |
| `[serve] link` | `auto`(기본) \| `off` · `KOKBAR_LINK`. auto 면 켤 때 한 번 + 2초마다 `<프로젝트 폴더>/.devtools/data/run.json`(Atelier 실행 파일)을 본다. 프로젝트 폴더 = 서버 로그 꼬리와 같은 자리(kokbar.toml 폴더 → 위로 첫 `.git` → 문의 폴더의 부모) |
| 믿는 조건 | run.json 의 `tool` 이 `atelier` · `port` · `pid` 정수 · `project` 가 이 수신기 `--project` 와 같음 · pid 살아 있음 · `GET http://127.0.0.1:<port>/__at/ping`(1초) 이 200 `{"tool":"atelier","project":같음}` · ping 에 `nonce` 가 있으면 run.json 의 것과 같음 |
| 믿으면 | `http://127.0.0.1:<port>` · `http://localhost:<port>` 를 허용 origin 에 더하고(사진 Referer 도) `/ping` `atelier:true` · `/about` `links.atelier`. 조건이 깨지면 2초 안에 빼고 false |

</details>

<details>
<summary>출처 (1.0.12)</summary>

수신기 하나(문이 한곳)에 여러 화면 · 워크트리가 보낸다. 문의마다 **어느 화면에서 시작했나**를 남겨, 막대는 그것으로 거르고 세션은 자기 것만 받는다.

| 칸 | 뜻 | 어디서 |
|---|---|---|
| `origin` | 처음 문의가 온 화면 `호스트:포트` | 보낸 요청의 `Origin` 머리(없으면 본문 url). 화면이 보낸 「출처:」 줄은 지우고 수신기 값으로 쓴다 |
| `source` | 그 화면의 이름 (없으면 `origin`) | 이름표 — `--source 포트=이름`(여러 번) · `KOKBAR_SOURCES`(콤마) · `[serve] sources` → `<문의 폴더>/sources.json` `{"15127": "feat-newsletter"}`. 열쇠는 `호스트:포트` → `포트` 순으로 찾는다. JSON 은 바뀔 때마다 다시 읽는다(수신기를 다시 켜지 않고 워크트리를 더한다). `_` 로 시작하는 열쇠는 설명 |
| `from` | 실제로 친 화면 `호스트:포트` | `Origin`. 보통 `origin` 과 같다 |
| `parent` | 이어 묻기의 처음 문의 id | 요청이 `[이어서 id]` · `[취소 id]` · `[완료 id]` · `[나중에 id]` 로 시작하면(앞의 `[카드 …]` 는 건너뜀) |

- **이어 묻기는 처음 문의의 출처를 물려받는다.** 15127 에서 시작한 문의에 15123 화면에서 이어 물어도 `origin` · `source` 는 15127 것, `from` 만 15123 — 15127 을 맡은 세션이 받는다.
- 출처 줄이 없는 옛 기록은 읽을 때 `주소:` 의 `호스트:포트` 로 보고, 옛 이어 묻기는 같은 기록 안의 처음 문의에서 물려받는다(8단까지). 이름이 비면 지금 이름표로 채운다.
- 막대 — 기록 줄마다 출처 이름표(이 화면이면 악센트 채움, 다른 곳은 흐린 점선). 기록 판 「이 화면」(기본, 같은 포트) · 「모든 곳」 탭, 이 브라우저에 기억. 「확인 필요」 숫자 = 「확인 필요」 탭을 눌렀을 때 보이는 줄 수(같은 출처 거르기). 다른 화면의 확인 필요는 「모든 곳」 옆 ◆N. 채팅은 다른 화면에서 시작한 내 문의에만 출처 칩.

</details>

<details>
<summary>문의 종류</summary>

요청 · 답변 · 질문 · 기타. 정하는 순서: 글 머리(「요청:」 줄 앞)의 첫 `종류:` 줄 → 본문 `kind` → 요청 글로 추정(답변 > 해 달라는 말 = 요청 > 물음표로 끝남 = 질문 > 요청). 기타는 추정으로 나오지 않는다.
저장할 때 `종류: <값>` 줄을 머리에 둔다.

</details>

<details>
<summary>기록 양식</summary>

`<문의 폴더>/asks.md` — 한 건마다:

```
(빈 줄)
- [ ] 2026-10-03 12:39 · 1a2b3c4d5e6f
    화면: …
    주소: …
    종류: 요청
    출처: feat-newsletter · localhost:15127
    보낸 곳: main · localhost:15123
    요청: 본문 (여러 줄)
    화면 사진:
      <문의 폴더>/asks/20261003-123940-1.png
```

`출처:` 는 1.0.12 부터 늘 쓴다(이름이 없으면 `호스트:포트` 만). `보낸 곳:` 은 친 화면이 출처와 다를 때(다른 화면에서 이어 물음)만. 둘 다 「요청:」 줄 바로 앞이다.
처리하면 `- [x]` 로 바꾸고 맨 끝에 `    결과: <무엇을 했나 → 경로>` 한 줄, 그 뒤 빈 줄 하나. 옛 이름 `처리:` 도 결과로 읽는다.
사진은 `<문의 폴더>/asks/<날짜>-<시각>-<문의 id>-<번호>.png|jpg` — 배타 생성이고, 그래도 겹치면 `-2` · `-3` 을 붙인다. 옛 수신기는 `<날짜>-<시각>-<번호>` 라 같은 초 두 문의가 서로 덮어썼다(1.0 에서 바꿈 — 읽는 쪽은 asks.md 의 경로를 그대로 쓴다).

`<답 자리>/notes.jsonl` — 한 줄에 `{"id":16자,"ts":"YYYY-MM-DD HH:MM:SS","kind":"진행|완료|질문","ask":"…","card":"…","text":"…"}`. `/inbox` 에서 사람이 쓰면 `"by":"inbox"` 가 붙는다. `say --need` 면 `"need":true` 가 붙는다(1.0.11) — 막대의 「확인 필요」 는 need · kind 질문 · 되묻는 말로 끝나는 진행 답을 본다.
`labels.json`(답 자리 옆) — `{문의 id: 이름}` (`say --label`).

</details>

<details>
<summary>표준출력 · 종료 코드 · --on-ask</summary>

- `READY http://127.0.0.1:<포트> · 허용 … · 기록 … · 프로젝트 … · once|continuous` — 켜짐
- `ASK {"id","kind","text","url","images":[경로…],"source","origin","from","parent"}` — 한 건 받음 (기록을 다 쓴 뒤, 브라우저 응답 전에 찍는다). 뒤 네 칸은 1.0.12 에서 더함 — 앞 칸 · 줄 머리 `ASK ` 는 그대로라 `grep '^ASK '` 대기는 그대로 돈다
- 출처로 골라 기다리기 — `kokbar wait --dir <기록 폴더> --source <이름|포트|호스트:포트> [--after <마지막으로 받은 id>] [--count N] [--timeout 초]`: `receiver.log` 에 맞는 `ASK` 줄이 오면 그 줄을 찍고 0 으로 끝난다(시간 넘김 3 · 기록 못 엶 1). `--source` 는 여러 번. 이어 묻기는 처음 문의의 출처로 맞춘다. 옛 줄(출처 칸 없음)은 url 의 호스트:포트로. `--after` 를 주면 그 줄 다음부터 봐서 다시 거는 사이에 온 것을 놓치지 않는다. grep 으로 하려면 `grep '^ASK ' receiver.log | grep '"source": "feat-newsletter"'`
- 연결 하나의 소켓 읽기는 30초 제한(본문을 덜 보내고 붙잡는 연결을 끊는다).
- 종료 코드: 0 = once 모드에서 한 건 받고 끝 · 2 = 포트를 못 잡음(다른 번호로 옮기지 않는다) · 1 = 설정 오류
- `--on-ask "<명령>"` — 새 문의마다 셸로 띄우고 표준입력에 `ASK` 의 JSON + `project` · `dir` · `at` 을 한 줄로 넣는다. 기다리지 않는다. 작업 폴더는 기록 폴더.
- 기록 폴더에 `asks_history.py` 가 있으면(관리자 앱 기록) 문의마다 `python3 asks_history.py --dir <폴더>` 로 `asks.html` 을 다시 만든다.

</details>

<details>
<summary>say 와 hook 계약</summary>

`kokbar say "<말>" [--ask id] [--kind 진행|완료|질문] [--dir D | --asks-dir A --notes N] [--label L] [--card C --state S] [--hook "<명령>"]`

1. 말이 있으면 답 한 줄을 `notes.jsonl` 에 붙인다 (`card` 칸에 `--card`).
2. `--ask` + `--label` 이면 `labels.json` 에 적는다.
3. `--hook` 이 있으면 셸로 띄우고 표준입력에 `{"text","ask","kind","card","state","label","ts","note_id","asks_dir","notes"}`. 0 이 아니면 **asks.md 를 고치지 않고** 그 코드로 끝난다.
4. `완료` + `--ask` → 그 문의를 `[x]` + `결과:`. `질문` + `--ask` → `결과:` 만(답을 기다림). 있던 결과 줄은 바꾼다.
5. 문의 폴더에 `asks_history.py` 가 있으면 `asks.html` 을 다시 만든다.

Atelier 카드 상태는 hook 견본 `server/hooks/atelier_card.py --dir <작업대>` 가 한다: `card` 와 `state` 가 다 있으면 `<작업대>/state.lock` 에 배타 flock → `state.json` 의 그 카드를 `{state, by:'세션', at, note:text[:300]}` 로 → 임시 파일에 써서 바꿔치기. 허용 상태 밖이면 종료 코드 2.
옛 `workbench/say.py` 를 껍데기로 바꾸는 코드는 그 파일 머리말에 있다.

</details>

<details>
<summary>호환 껍데기</summary>

`server/compat/serve_ask.py` — 옛 이름(`KINDS` · `read_history` · `parse_asks` · `guess_kind` · `with_kind_line` · `read_notes` · `_ask_fields` · `_read_asks` …)을 그대로 내보내고, 실행하면 `kokbar serve` 와 같다.
옛 자리의 `serve_ask.py` 를 이 파일로 가는 심볼릭 링크로 바꾸면 `asks_history.py` 의 `from serve_ask import KINDS, read_history` 와 `python3 serve_ask.py 9999 …` 둘 다 그대로 돈다.
`server/compat/asks_history.py` — 같은 이름 · 같은 함수(`build(folder, out=None, also=None)` · `render`)의 일반판(읽기 전용 HTML). 관리자 앱 원본을 대신하지는 않는다.

옛 판과 다른 점: 기본 포트(8902)와 기본 허용 origin(관리자 앱 15123)이 없다 — 인자 · 환경변수 · `kokbar.toml` 로 준다. 기록 폴더 기본은 스크립트 옆이 아니라 **지금 폴더**.

</details>
