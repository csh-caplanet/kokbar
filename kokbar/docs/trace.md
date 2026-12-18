# 진단 기록 (trace) — 콕바 1.0.46

일이 제대로 흘렀나 · 어디서 어긋났나를 남기는 기록. 활동 기록(`activity/`, 「무엇을 눌렀나」)과는 파일도 화면도 따로다.

- 파일: `<기록 폴더>/trace/YYYY-MM-DD.jsonl` — 한 줄에 사건 하나(JSON). 하루 5MB, 넘는 줄은 버리고 수를 `trace/dropped.json` `{날짜: 수}` 에 센다.
- 여러 프로세스가 같이 쓴다(수신기 · `kokbar say` · 훅). 줄은 `O_APPEND` 한 번 쓰기로 붙이고, 하루 크기 확인과 `dropped.json` 갱신은 `trace/.lock`(Python `flock`) · `trace/.lock.x`(Node 와 둘이 섞여도 막는 `O_EXCL` 파일, 3초 넘은 것은 낡았다고 보고 깬다 — 기다리는 한도 5초보다 짧아야 죽은 쓰기가 남긴 것을 한도 안에 깬다. 깰 때는 깨는 표 `.lock.x.break-…` 를 쥔 한 프로세스만 다시 확인하고 지운다 — 그 사이 남이 새로 잡은 잠금을 지우지 않는다. `usage/` 도 같다)을 잡은 채 한다. 본문 파일은 이름을 바꾸지 않는다 — 줄이 섞이거나 사라지거나 `dropped.json` 이 덜 세어지지 않는다(시험 `test_trace.TraceMultiProcess`).
- 잠금 마감: 잠금(`flock` · `.lock.x`)은 `LOCK_NB` 로 짧게 되풀이하며 5초까지만 기다린다. 문의를 받는 길(수신기 `ask.recv` · `forge.recv` 등 자기 줄)은 0.3초만 기다리고, 못 잡으면 뒤에서 쓰게 넘긴다 — 그래서 trace 잠금이 막혀도 문의 응답은 늦어지지 않는다. 마감(5초)을 넘기면 그 줄은 버리고 수를 센다(`why = lock-timeout`). 프로세스가 곧 끝나는 `kokbar say` 도 잠금을 못 잡으면 센 수를 `trace/dropped.pending-<pid>-….json` `{날짜: 수}` 에 임시 파일 → rename 으로 남기고, 다음에 잠금을 잡는 쪽이 `dropped.json` 에 합친다(합치기 전에도 둘을 더하면 유실 수다).
- 보관: 기본 14일(`--trace-keep N`, 1~365). 수신기를 켤 때와 날이 바뀔 때 `YYYY-MM-DD.jsonl` 이름의 오래된 파일만 지운다.
- 끄기: `--trace off` · `KOKBAR_TRACE=off` · `[serve] trace = false`. 끄면 `/ping` caps 에서 `trace` 가 빠지고, `POST /trace` 는 404 `off`, 수신기는 자기 줄을 쓰지 않는다. `kokbar say` · 훅은 `KOKBAR_TRACE=off` 일 때 쓰지 않는다.
- 받는 것은 허용 목록뿐: 글 · 입력값 · 쿼리 · 이메일 · 5자리 이상 숫자(id · cid · t · ms · st · n · bt 칸 밖)는 서버가 버린다.

## 주소

| 주소 | 무엇 |
|---|---|
| `POST /trace` | 막대가 보내는 묶음 `{project?, bid?, events:[최대 200], lost?}` (text/plain JSON, 64KB, 허용 origin). 답 `{ok, saved, bad}` · 같은 `bid`(최근 2000개)는 한 번만(`dup`). 오류 400 json·shape · 409 project · 413 too-large·too-many · 404 off |
| `GET /trace` | 사람이 보는 화면 (`trace.html` 한 파일 — 자료는 `location.pathname + '/data'`). 이 컴퓨터에서만 |
| `GET /trace/data` | 화면 자료 `?day&id&errors=1&at=HH:MM&page&n`. 이 컴퓨터 · 같은 출처만 |

`GET /trace/data` 는 그날 기록 파일을 못 읽으면(권한 · 입출력 오류) 0건으로 보이지 않고 `ok: false` · `read: "unreadable"` 을 돌려준다(파일이 없는 날은 `ok: true` · `read: ""` 로 빈 것). `kokbar trace` 는 맨 위에 「읽기 실패」 한 줄을 보인다.

`kokbar trace [--dir D] [--day YYYY-MM-DD] [--id ID] [--errors] [--json]` — 요약(어긋난 문의 · 낱건) 또는 `/trace/data` 와 같은 JSON. `kokbar doctor` 는 trace 폴더 크기와 오늘 판 어긋남 건수를 한 줄 보인다.

## 화면

- 문의별 흐름: 단계 띠와 단계 사이 ms(폭포). 단계 결과는 성공 · 실패 · 미정 세 값을 색으로 구분하고 why 코드를 붙인다.
- 하루 띠: 연결 · 버전 · 거절 줄을 문의 흐름과 같은 시간축에 24시간(10분 칸 144개)으로 그린다. 칸을 누르면 낱건이 그 시각 ±10분으로 걸러진다. 바깥 라이브러리 없음.

## 형식 v1 — 칸 이름 · ev 이름 고정

**칸 이름 · ev 이름은 고정이다. 늘릴 때는 칸 · ev 추가만 하고, 뜻을 바꾸거나 빼면 v2 다.** 아래 두 표가 정본이고, 시험(`test_trace.py`)이 코드의 목록과 표가 같은지 본다.

### 칸 표

| 칸 | 뜻 · 규칙 |
|---|---|
| `t` | 기록한 시각, 밀리초 (막대 사건은 수신기가 받은 시각) |
| `src` | 어디서 났나 — `rx` 수신기 · `bar` 막대 · `say` say 명령 · `at` Atelier 서버 · `ui` Atelier 화면(atelier.html 이 `/__at/v1/trace` 로 보냄) |
| `ev` | 사건 이름 (아래 ev 표) |
| `id` | 문의 id, `[A-Za-z0-9_-]{1,64}` |
| `cid` | 막대가 붙인 문의 구분 값, 같은 규칙 |
| `ok` | 성공 여부 true · false · 없음(미정) |
| `st` | HTTP 상태 0~999 |
| `why` | 이유 코드 `[a-z0-9.-]{1,40}` |
| `ms` | 걸린 시간 밀리초 |
| `v` | 판 번호 `N.N.N` |
| `o` | 보낸 화면 `호스트:포트` 만 |
| `n` | 개수 |
| `bt` | 막대 쪽 시각(밀리초) — 막대 사건에서만. 막대가 보낸 사건 시각 `bt` 를 그대로 남긴다(옛 본문은 `t`). 이때 `t` 는 받은 시각 |

줄의 칸 차례는 위 표 차례, 있는 칸만 쓴다. JSON 은 `json.dumps` 기본 구분자(`", "` · `": "`) · 한글 그대로.

### ev 표

| ev | 누가 | 뜻 |
|---|---|---|
| `serve.start` | rx | 수신기 켜짐 (`why` = once · continuous, `v`) |
| `serve.stop` | rx | 수신기 꺼짐 |
| `ask.recv` | rx | 문의 받음 (`id`, `cid`) |
| `ask.reject` | rx | 문의 거절 · 4xx 응답 (`st`, `why` = origin · project · json · shape · length · too-large · too-many · http-404 …). `POST /trace` 거절은 응답 `reason` 과 같은 낱말, 그 밖의 4xx 는 `http-<상태>` |
| `ask.dup` | rx | 같은 `cid` 를 다시 받음 |
| `forge.recv` | rx | 막대 「!」 문의 받음 |
| `note.say` | rx · say | 답 한 줄 (`why` = progress · done · question · answer) |
| `ask.done` | rx · say | 문의 완료 표시 |
| `ask.stuck` | rx | 답 없이 30분이 지남 — 파일에 쓰지 않고 `/trace/data` 가 계산해 붙인다 |
| `link.state` | rx | Atelier 연동 상태 (`why` = up · off · mismatch…) |
| `rx.error` | rx | 수신기 안의 오류 |
| `bar.mount` | bar | 막대가 뜸 (`why` = server-<판> 이면 판 어긋남) |
| `conn.up` | bar | 수신기 연결됨 |
| `conn.down` | bar | 연결 끊김 (`n` = 연속 횟수). `why`: `origin`(수신기는 있는데 이 화면 주소가 허용 목록에 없음) · `timeout` · `nonce` · `offline` · `send` · `project` · `refused` |
| `send.ok` | bar | 문의 보내기 성공 |
| `send.fail` | bar | 문의 보내기 실패 |
| `chat.gap` | bar | 채팅 줄이 건너뜀 |
| `bar.error` | bar | 막대 안의 오류 (`why` = lost 면 못 보낸 묶음 `n`) |
| `bar.click` | bar | 막대 단추를 누름 (1.0.49) — `why` = 단추 이름뿐(history · pick · ask · more · copy · marks · chat · work · kokbar). 글 · 선택자 · 화면 값은 싣지 않는다 |
| `link.send` | at | Atelier → 수신기 보냄 |
| `link.drop` | at | 연동에서 버려짐 |
| `link.inbox` | at | 연동 편지함 적용 |
| `card.source` | at | 카드 원천 읽기 |
| `proxy.fail` | at | 프록시 실패 |
| `sync.retry` | at | 카드 · 상태 동기화를 다시 시도 |
| `recovered` | at | 실패하던 것이 돌아옴 |
| `note.link` | at | 연동된 답(`note.linked`)을 카드에 붙임 |
| `state.set` | at | 카드 상태를 바꿈 |
| `nogo.load` | at | nogo(막을 주소) 목록을 읽음 |
| `nogo.block` | at | nogo 때문에 프록시가 막음 |
| `link.stuck` | at | 연동이 한 곳에 멈춤 |
| `ui.error` | ui | Atelier 화면(atelier.html)이 `/__at/v1/trace` 로 보낸 오류 (`why` = choose-fail · chat-send-fail · data-load-fail · retry) |
| `card.source` 의 `why` | at | `dup-id` · `empty` · `no-id` (`n` = 개수) |
| `link.send` 의 `why` | at | `image-skip` · `no-id` · `compat-old` |

## 다른 도구가 읽는 법 (Atlas 등)

- 파일만 읽는다. `trace/` 에 쓰지 않는다 — 쓰는 것은 수신기 · say · Atelier 뿐이다.
- 줄 단위로 읽는다. 한 줄이 JSON 으로 안 읽히면 그 줄만 건너뛴다. 오늘 파일은 쓰는 중일 수 있어 마지막 줄이 잘렸을 수 있다.
- 모르는 칸 · 모르는 `ev` 는 무시한다 (v1 안에서는 추가만 있다). `ok` 가 없으면 미정이다.
- 파일 이름이 `YYYY-MM-DD.jsonl` 인 것만 본다 (`dropped.json` 등은 다른 용도).
- 한 문의의 흐름은 `id` 로 묶고, `id` 가 없는 줄은 같은 `cid` 가 `id` 와 같이 나온 줄로 이어 붙인다.
- 「어긋남」 기준은 `kokbar trace --json` 의 `summary` 와 같은 뜻을 쓰면 된다: 멈춘 문의 · 거절 · 연결 끊김 · 보내기 실패 · 판 어긋남(`why` 가 mismatch 로 시작하거나 `bar.mount` 의 `why` 가 server- 로 시작) · 오류 · 허용 안 된 화면의 요청(`ask.reject` 의 `why` 가 origin — 같은 origin 은 1분에 한 줄, 묶인 수는 `n`. 해결은 kokbar.toml 의 allow-origin).
