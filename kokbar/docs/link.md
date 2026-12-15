# 콕바 ↔ Atelier 연동 (link 1, 2026-12-04)

콕바(앱 화면 위 문의 막대 + 수신기)와 Atelier(배포 전 결함 보드)는 **따로도, 같이도** 돈다. 같이 돌면 앱 막대 문의가 Atelier 카드가 되고, Atelier 채팅이 콕바 수신기로 넘어가며, 카드 상태가 막대 기록 줄에 칩으로 뜬다.
수신기 쪽 HTTP 약속은 [protocol.md](protocol.md) 「Atelier 연동」 절, 판 번호 · 호환 표는 forge 뿌리의 `VERSIONS.md` · `COMPAT.md`.

## 세 모드

| 모드 | 켜는 법 | 무엇이 보이나 |
|---|---|---|
| (a) 콕바만 | `kokbar serve …` | 지금 그대로. `/ping` 의 `atelier:false` → 막대에 Atelier UI 0, 저장 · 요청 0 |
| (b) Atelier만 | `kb serve` (`[atelier.link] kokbar = "off"` 이거나 콕바를 못 찾음) | Atelier 화면의 채팅은 Atelier 가 내주는 1.0 막대 고정 판(`/__at/kokbar.js`) → 같은 출처 v1(`/__at/v1`). 콕바 탭 · 받은 칸 · 활동 링크 · 콕바 배지 숨김 |
| (c) 둘 다 | `kb up` / `kb down` (따로 켜도 서로 찾는다) | 받은 칸 카드 · 채팅 넘기기 · 카드 칩 · 콕바 배지 · 활동 링크 |

- `kb up` 은 Atelier(`kb serve`)와 같은 프로젝트 콕바(`kokbar serve`)를 **서로 독립된** 백그라운드 프로세스로 띄우고(부모-자식 아님), READY 줄과 실행 파일을 확인한 뒤 두 줄로 알린다. 이미 켜져 있으면 그대로. `kokbar.toml` 이 없거나 연동이 off 면 「Atelier 만」.
- `kb down` 은 실행 파일에 적힌 pid 만 끈다(SIGTERM, 5초 뒤 SIGKILL). 포트로 찾아 끄지 않는다.
- 로그 `.devtools/data/logs/{atelier,kokbar}.log`, `kb up` 이 띄운 pid 는 `.devtools/data/up.json`.
- 두 서버가 같은 포트면 `kb up` 이 거절한다. 배포판 기본은 Atelier 8790 · 콕바 8791.

<details>
<summary>(c) 둘 다 — 흐름 넷</summary>

| 흐름 | 어떻게 |
|---|---|
| 앱 막대 문의 → 카드 | 수신기가 `asks.md` 에 남김 → Atelier `atelier/link.py` 가 읽어 「콕바 받은 칸」 카드 `kq-<문의 id>`(상태 새로, 결함 · 결정 수에 안 셈). 어떤 문의를 올리나는 `[atelier.link] auto_cards`. 「카드로 올리기」 · `kb card from-ask <id> [--type defect\|decision]` 로 결함 · 결정 카드가 된다 |
| Atelier 채팅 → 수신기 | Atelier v1 `/ask` 에 저장 → 수신기 `POST /ask`(cid = Atelier 문의 id) → 짝 저장. 세션은 수신기 하나만 본다 |
| 답 → Atelier | `kokbar say --ask <id> "…"` → `notes.jsonl` → Atelier 가 읽어 `note.linked` 사건. 짝 콕바 문의가 끝나면 Atelier 문의도 끝 |
| 카드 상태 | `kokbar say --ask <id> --card C --state S --hook "python3 <콕바 폴더>/server/hooks/atelier_hub.py"` → 토큰 `POST /__at/boards/{b}/cards/{id}/state`. 실패면 `.devtools/data/link-inbox.jsonl` 한 줄 → Atelier 가 켜질 때 `note_id` 로 한 번만 적용 |

`auto_cards`: `inbox`(기본 — 답변 · 조종 줄 `[취소 · 완료 · 나중에 · 이어서 id]` 빼고 전부) · `request`(요청만) · `all`(조종 줄만 빼고) · `off`. Atelier 가 넘긴 문의는 안 올린다. 처음 켤 때 이미 있던 기록은 올리지 않는다(`.devtools/data/link-cursor.json`).

</details>

## 서로 찾기

포트 대장 없이, 남의 컴퓨터에서도 실행 파일 + ping 으로 찾는다.

| 쪽 | 설정 | 실행 파일 |
|---|---|---|
| Atelier | `[atelier.link] kokbar = "auto"`(기본) \| `"off"` \| `"<kokbar.toml 또는 그 폴더 또는 문의 폴더>"`. auto 는 프로젝트 폴더에서 위로 `kokbar.toml` | `.devtools/data/run.json` (0600) |
| 콕바 | `[serve] link = "auto"`(기본) \| `"off"` · `KOKBAR_LINK` | `<문의 폴더>/.run/kokbar.json` (`.run/.gitignore` = `*`) |

- 실행 파일 칸: `{tool, version, link:1, port, pid, project, nonce(16 hex), started, caps}` (Atelier 는 `board` · `modules` 도). 포트를 잡은 뒤(콕바는 READY 줄 앞) 바꿔치기로 쓰고, 깨끗이 끝날 때 **내 nonce 일 때만** 지운다.
- 믿는 조건: pid 살아 있음 · `project` 같음 · ping(`/__at/ping` 또는 `/ping`)이 200 이고 tool · project 가 맞음 · ping 에 nonce 가 있으면 실행 파일 것과 같음. 하나라도 깨지면 「못 찾음」.
- 둘의 `project` 는 정확히 같아야 한다 — 한쪽만 비어도 Atelier 배지는 「콕바 project 비어 있음」(mismatch · `project-empty`) 이고 넘기기를 멈춘다. 수신기 `/ping` 이 `atelier:false` 면 「콕바가 Atelier 를 안 믿음」(`not-trusted`).
- 연동은 콕바 `link = "auto"` 로 쓴다. `link = "off"` 에 Atelier 주소를 허용 목록에 손으로 넣어도 Atelier 는 `not-trusted` 로 보고 넘기지 않는다.
- 콕바는 Atelier 를 믿으면 그 출처(`http://127.0.0.1:<p>` · `http://localhost:<p>`)를 허용 origin 에 더하고(켤 때 한 번 + 2초마다) `/ping` `atelier:true`, `/about` `links.atelier` 를 싣는다.
- Atelier 가 콕바 폴더에 쓰는 것은 `card-links.json`(바꿔치기) **하나**뿐이다. `asks.md` 는 절대 쓰지 않는다. 콕바는 Atelier DB 에 직접 쓰지 않는다(토큰 HTTP 또는 `link-inbox.jsonl`).

<details>
<summary>ping 모양</summary>

| 주소 | 응답 |
|---|---|
| 콕바 `GET /ping` | `{ok, tool:"kokbar", v:1, project, server, activity, caps:[ask,history,notes,events,activity,inbox,cards], atelier:true\|false[, n]}` — 주소는 싣지 않는다 |
| 콕바 `GET /about` (허용 origin) | 기존 칸 + `links:{atelier:"http://127.0.0.1:<포트>"}` (못 찾으면 `""`) |
| Atelier `GET /__at/ping` | `{ok, tool:"atelier", version, link:1, board, project, nonce, port, caps, kokbar:{state, version, port, compat, why}}` |
| Atelier `GET /__at/v1/ping` | `{ok, tool:"atelier", kokbar_compat:1, v:1, project, server, link:1, caps, activity:false[, n]}` — 막대가 v1 수신기로 본다 |
| Atelier `GET /__at/link` (origin · 토큰) | `{kokbar:{state, why, version, port, project, dir, compat, link, caps, since}, queue, inbox_cards, activity_url, inbox_url, mode, auto_cards}` |
| 허브 옛 `/ping` | 옛 칸 + `role:"atelier-hub"` · `server` |

`kokbar.state`: `off`(끔 · 못 찾음) · `down` · `up` · `mismatch`(다른 프로젝트). `compat`: `ok` · `old`(ping 에 caps 없음 — v1 기본만) · `new`(link > 1).

</details>

## 끊김

| 상황 | Atelier | 콕바 막대 |
|---|---|---|
| 콕바 꺼짐 | 배지 「콕바 끊김 · 대기 n」. 넘길 채팅은 대기열(`link_outbox`)에 쌓고 1 · 2 · 4 … 60초 간격으로 다시(403 · 5xx · 끊김). 400 · 404 · 413 은 다시 안 함. 문의 · 답은 파일(`asks.md` · `notes.jsonl`)을 1초마다 읽어 그대로 따라감 | — |
| Atelier 꺼짐 | — | 카드 칩이 마지막 상태 + 「(Atelier 꺼짐 · HH:MM 기준)」. 상태 hook 은 `link-inbox.jsonl` 에 남기고 0 으로 끝남 |
| project 다름 | 배지 「다른 프로젝트」(`mismatch`), 넘기기 · `card-links.json` 쓰기 멈춤 | 연동 UI 0 |
| 판 어긋남 | 노란 배지(`compat` old · new), v1 기본만 | — |

## 카드 칩 계약 (막대)

- 수신기 `/history` 항목(이 폴더 것만, `--also` 아님) 맨 끝에 `card:{card, state, title, at}` — 원천은 `<문의 폴더>/card-links.json` `{"<문의 id>":{"card":"kq-…","state":"새로","title":"…","at":"…"}}`. 파일이 없으면 응답 바이트 그대로.
- 칩이 보이는 조건: 항목에 `card` 가 있고, `/ping` 이 `atelier:true` 이거나 이 브라우저가 그 수신기에서 `atelier:true` 를 본 적이 있음. `atelier:false` 만 본 수신기 · 옛 수신기는 연동 UI 0.
- 칩 글: 「카드 · <상태>」(빈 상태면 「상태 없음」). 꺼짐이면 뒤에 「 (Atelier 꺼짐 · HH:MM 기준)」 — HH:MM 은 마지막으로 `atelier:true` 를 본 때.
- 링크: `<links.atelier>/#card=<id>` 새 탭(`noopener`). `links.atelier` 가 `127.0.0.1` · `localhost`(경로 없음)가 아니면 링크 없이 글만. `links.atelier` 는 Atelier 가 켜질 때마다 `/about` 로 다시 받는다(포트가 바뀌었을 수 있음).
- 막대 연결 판정: `/ping` 의 `tool === "kokbar"`, 또는 `tool === "atelier" && kokbar_compat === 1`. `/__at/ping` 꼴(compat 없음)은 연결이 아니다.
- preset `atelier`: askUrl 이 페이지와 같은 출처(`<Atelier>/__at/v1`)면 notesUrl = askUrl + `/notes` · checkedUrl 없음 · lite(`/draft` · `/done` · `/activity` · `/context` 안 부름, 「완료」 는 `[완료 id]` 문의로). `data-chat-notes` 를 주면 그 값이 이긴다.

## localStorage 키

| 키 | 값 | 누가 |
|---|---|---|
| `kokbar-atelier:<project>@<askUrl>` | `{up, url}` — 마지막으로 본 Atelier 연결 여부 · `links.atelier` 주소. 꺼짐 칩의 「HH:MM 기준」 과 꺼진 동안의 링크에 쓴다 | 막대(`util.js` `ATL_KEY`) |

`atelier:false` 만 본 수신기에는 이 키를 만들지 않는다.

## Atelier 쪽 주소 · 사건 (요약)

| 주소 | 인증 | 뜻 |
|---|---|---|
| `GET /__at/kokbar.js` | public | 1.0 막대 고정 판. 찾은 콕바 releases 중 LINK 있는 판 → Atelier 릴리스 vendor → `kokbar/build/kokbar.js`. 머리 `X-Kokbar-Source` · `X-Kokbar-Version` |
| `POST /__at/v1/ask` · `GET /__at/v1/{history,notes,events}` | origin(읽기는 토큰도) | 콕바 프로토콜 v1 일부, Atelier 저장소 |
| `GET /__at/kokbar/ask/{id}` | origin · 토큰 | 콕바 문의 한 건 `{ask, notes, card, atelier_ask, kokbar}` — 파일만 읽어 수신기가 꺼져도 |
| `GET /__at/shot/{문의}/{n}` | origin · 토큰 | 문의 n번째 사진. realpath 가 사진 폴더 밖이면 403 |
| `POST /__at/boards/{b}/cards/{id}/state` | origin · 토큰 | 토큰이면 `{state, note_id, by, ask, note}`, 같은 `note_id` 는 한 번만. 없는 `kq-` 카드는 콕바 기록에 그 문의가 있을 때만 만들어 적용하고, 기록에 없으면 HTTP 는 404(유령 카드를 안 만든다 — 꺼진 동안 훅이 적어 둔 `link-inbox.jsonl` 쪽지만 이름만 있는 카드를 만든다) |
| `POST /__at/boards/{b}/cards/{id}/promote` | origin · 토큰 | `{type: defect\|decision}` — 받은 칸 카드를 결함 · 결정으로 |

사건(`/__hub/events`): `ask.linked` · `note.linked` · `link.state`(상태가 바뀔 때만) + 기존 `card.data` · `card.state` · `ask.done`.
연동 일꾼 주기는 1초(`DEVTOOLS_LINK_TICK` 로 바꿈).

- 진단 기록(Atelier 쪽, 2026-12-11): 연동 상태 바뀜 · 보내기 · 받은 쪽지는 Atelier 의 `.devtools/data/trace/` 에 `link.state` · `link.send` · `link.drop` · `link.inbox`(src `at`)로 남는다. `GET /__at/trace/data?with=kokbar` 가 수신기 폴더의 `trace/` 와 합친다. 글은 싣지 않는다.
