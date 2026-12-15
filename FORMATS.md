# 콕바 · Atelier 파일 형식 (2026-12-11)

다른 도구(대시보드 · CI · 사내 도구)가 **이 문서만 보고 콕바 · Atelier 가 남긴 파일을 「읽기만」** 할 수 있게 하는 한 장이다. 칸 이름은 코드에서 확인한 것만 적고, 확인하지 못한 것은 「미확인」 으로 둔다.

## 봉투 이름 규칙

- 새로 만드는 JSON 꼴은 `format`(이름, 아래 표) · `format_v`(정수 판)를 쓴다. **`v` 는 쓰지 않는다** — `v` 는 이미 뜻이 셋이다(trace 줄의 제품 판 · `/ping` 의 프로토콜 판 · 옛 초안의 내보내기 판).
- jsonl 은 줄이 가벼워야 하므로 **줄마다 봉투를 붙이지 않는다.** 판은 이 표에 적는다.
- **기존 파일은 바이트를 바꾸지 않는다**(골든 시험이 지킨다). 이미 있는 꼴은 아래 표에 `format_v` 1 로 적어 두기만 한다 — 파일 안에는 `format` 칸이 없다.

## 형식 표

| 이름 | 경로(그 폴더 기준) | 쓰는 이 | 쓰는 법 | 읽는 이 | format_v | 상세 |
|---|---|---|---|---|---|---|
| `forge.asks-md` | `<문의 폴더>/asks.md` | 콕바 수신기 · 허브(그리고 `kokbar say` 가 `[x]` 와 결과 줄을 고침) | 새 문의는 덧붙이기, 처리 표시는 **그 파일 자체에 flock** 을 걸고 제자리에서 고침 | Atelier 연동 · 다른 도구(읽기만) | 1 | [kokbar/docs/protocol.md](kokbar/docs/protocol.md) 「기록 양식」 |
| `forge.notes` | `<답 자리>/notes.jsonl` | `kokbar say` · 수신기(`/inbox`) | 한 줄 덧붙이기, 그 파일에 flock | Atelier 연동 · 막대 · 다른 도구 | 1 | 같은 문서 |
| `forge.activity` | `<문의 폴더>/activity/YYYY-MM-DD.jsonl` (+ `activity/dropped.json`) | 콕바 수신기 | 덧붙이기. 하루 20MB 를 넘기면 앞부분만 쓰고 못 쓴 수를 `dropped.json` 에 센다 | `/activity` 화면 · 다른 도구 | 1 | [kokbar/docs/activity.md](kokbar/docs/activity.md) |
| `forge.trace` | `<기록 폴더>/trace/YYYY-MM-DD.jsonl` (+ `trace/dropped.json` · 잠금을 못 잡았을 때 센 수 `trace/dropped.pending-*.json`) | 수신기 · `kokbar say` · 훅 · Atelier 서버 | `O_APPEND` 한 번 쓰기 + `trace/.lock` · `trace/.lock.x` 를 잡고 크기 확인. 본문 파일은 이름을 바꾸지 않는다 | `/trace` 화면 · 다른 도구 | 1 (Schema 있음) | [kokbar/docs/trace.md](kokbar/docs/trace.md) · [formats/forge.trace.1.schema.json](formats/forge.trace.1.schema.json) |
| `forge.usage` | `<기록 폴더>/usage/YYYY-MM-DD.jsonl` (+ `usage/cursor.json` 이어 읽기 커서 · `usage/says/YYYY-MM-DD.jsonl` say 이력(날짜별 덧붙이기만) · `usage/intent.json` 쓰기 전 의도(쓰는 동안만) · `usage/accounts.json` 계정 별칭) | 콕바 수신기 · `kokbar say` · `kokbar usage` · Atelier 서버 · `kb say` · `kb usage` | 대화 기록을 읽기만 한다. `usage/.lock` · `usage/.lock.x` 를 잡고 커서를 읽고 → 쓸 파일 · 쓰기 전 크기 · 묶음 번호를 `intent.json` 에 남기고 → 줄 덧붙이기 → 커서(묶음 번호 포함)를 바꿔치기 → 의도 지우기. 어디서 죽어도 다음 수집이 의도 · 커서 묶음 번호를 맞춰 되돌리거나 확정해 한 번만 센다. say 이력(`says/`)은 잠금 없이 `O_APPEND` 한 줄 — say 는 이것만 쓰고 수집은 하지 않는다. 의도 파일을 못 읽거나 깨졌으면 지우지 않고 수집을 멈춘다(자료 `intent: unreadable`). 하루 5MB 를 넘기면 못 쓴 수를 커서의 `lost` 에 센다 | `/usage` · `/__at/usage` 화면 · 다른 도구 | 1 (Schema 있음) | [kokbar/docs/usage.md](kokbar/docs/usage.md) · [formats/forge.usage.1.schema.json](formats/forge.usage.1.schema.json) |
| `forge.card-links` | `<문의 폴더>/card-links.json` | Atelier 만 | 통째로 tmp + rename(바꿔치기) | 콕바 수신기(`/history` 의 `card`) · 다른 도구 | 1 | [kokbar/docs/link.md](kokbar/docs/link.md) 「카드 칩 계약」 |
| `forge.run-kokbar` | `<문의 폴더>/.run/kokbar.json` | 콕바 수신기 | 켤 때 바꿔치기, 깨끗이 끝날 때 **내 nonce 일 때만** 지움 | Atelier · 다른 도구 | 1 | [kokbar/docs/link.md](kokbar/docs/link.md) 「서로 찾기」 |
| `forge.run-atelier` | `<프로젝트>/.devtools/data/run.json` | Atelier 서버 | 켤 때 바꿔치기, 끝날 때 내 nonce 일 때만 지움 | 콕바 수신기 · 다른 도구 | 1 | 같은 문서 |
| `forge.link-inbox` | `<프로젝트>/.devtools/data/link-inbox.jsonl` | 상태 hook(`atelier_hub.py`) | 한 줄 덧붙이기, 그 파일에 flock (Atelier 가 켜져 있으면 안 쓴다) | Atelier 만(읽고 적용한 줄은 지움) | 1 | [kokbar/docs/link.md](kokbar/docs/link.md) |

### 칸 (코드에서 확인한 것)

- **`forge.asks-md`** — 한 건: 머리 `- [ ] YYYY-MM-DD HH:MM · <id>`(처리하면 `[x]`), 네 칸 들여쓴 본문 `화면: · 주소: · 종류: · 출처: · 보낸 곳: · 요청: · 화면 사진:`, 처리하면 맨 끝에 `    결과: …` 한 줄. 종류는 `요청 · 답변 · 질문 · 기타 · 업무`. 머리에 `<id>` 가 없는 옛 항목은 읽는 쪽이 날짜 · 시각으로 가른다.
- **`forge.notes`** — `id`(16자) · `ts`(`YYYY-MM-DD HH:MM:SS`) · `kind`(`진행 · 완료 · 질문 · 안 함`) · `ask` · `card` · `text`. 있을 때만 `by`(`inbox`) · `need`(true).
- **`forge.activity`** — `rt`(받은 시각 `YYYY-MM-DD HH:MM:SS`) · `t`(막대 시각 ms) · `k`(`click · route · key · scroll · visible · hidden`, 또는 버린 수를 알리는 `dropped`) · `page` · 있을 때만 `el`(`tag · id · role · name · sel`) · `x` · `y` · `n` · `o`(보낸 화면 `호스트:포트`). `dropped` 줄은 `rt · k · n · o`. 글자 입력 · 입력값은 없다.
- **`forge.trace`** — `t · src · ev` 필수, 나머지 `id · cid · ok · st · why · ms · v · o · n · bt` 는 있을 때만. 값 · 범위 · 허용 목록은 Schema 가 정본이다. `src` 는 `rx · bar · say · at · ui`. `v` 는 제품 판 번호다(봉투 `format_v` 가 아니다).
- **`forge.usage`** — `t · tool · acct · model · sid · n · in · cw · cr · out` 필수, `sub`(작업자 호출이면 true) · `ask`(붙은 문의 id, 없으면 줄에 없다)는 있을 때만. `in` 새 입력(캐시 아닌 것) · `cw` 캐시에 저장 · `cr` 다시 읽음 · `out` 출력. `acct` 는 계정 고유번호를 해시한 16자 키(이름이 아니다 · 이메일 · accountUuid 원문은 어디에도 없다) — 보여 줄 이름은 읽을 때 붙인다. 값 · 범위는 Schema 가 정본이다.
- **`forge.card-links`** — `{"<문의 id>": {"card","state","title","at"}}`.
- **`forge.run-kokbar` · `forge.run-atelier`** — `{tool, version, link, port, pid, project, nonce(16 hex), started, caps}`. Atelier 판은 `board` · `modules` 가 더 있다. `started` 의 시각 꼴은 미확인.
- **`forge.link-inbox`** — `{note_id, ask, card, state, at, board, note, why}`.
- **`GET /trace/data`**(Atelier 는 `/__at/trace/data`) 응답 — Schema [formats/forge.trace-data.1.schema.json](formats/forge.trace-data.1.schema.json). Atelier 판은 `kokbar · can_merge · merge_why · lost` 칸이 더 있다(Schema 에는 아직 안 올림).
- **`GET /activity/data`** 응답 — `{day, days, paths, totals, dropped:{full, bar}, top, buckets(144), total, page, page_count, size, items}` ([activity.md](kokbar/docs/activity.md)). Schema 는 아직 없다.

## 판 규칙

| 바꾸는 일 | 판 |
|---|---|
| 칸 추가 · 값(ev · src · 종류 등) 추가 | **같은 판** — 읽는 쪽은 모르는 칸 · 값을 무시한다 |
| 칸 뜻 바꿈 · 칸 뺌 · 칸 이름 바꿈 | **판 올림** (`format_v` +1). 옛 판 파일은 그대로 두고, 쓰는 쪽은 한 MINOR 동안 옛 판도 읽는다 |

읽는 쪽이 모르는 `format_v` 를 만나면 그 파일만 건너뛰고 한 줄 알린다. 제품 판(`VERSIONS.md`)과 형식 판은 따로 센다.

## 읽는 쪽 규칙

1. **쓰지 않는다.** 파일을 읽을 때는 경로로 열고, 바꿔치기로 쓰이는 파일(`card-links.json` · `kokbar.json` · `run.json`)은 읽을 때마다 새로 연다(핸들을 쥐고 `tail -f` 로 따라가지 않는다).
2. **`asks.md` 는 콕바 수신기 · 허브만 쓴다.** 수신기는 그 파일 자체에 flock 을 걸고 쓰므로, 다른 도구가 tmp + rename 으로 바꿔치면 잠금을 쥔 쪽이 옛 inode 에 쓰게 되어 **덧붙인 문의가 사라진다.** 답 · 완료는 `kokbar say` 로 한다.
3. **완성된 줄까지만 읽는다.** jsonl 은 `\n` 으로 끝난 줄만 본다. 오늘 파일 끝의 미완성 줄은 보류하고 다음에 다시 읽는다. 완성됐는데 JSON 이 깨진 줄은 건너뛰되 **깨진 줄 수를 센다.**
4. **offset 으로 이어 읽는다면** inode 가 바뀌었거나, 파일 크기가 줄었거나, 날짜(파일 이름)가 바뀌면 offset 을 버리고 처음부터 다시 읽는다.
5. **모르는 칸 · 모르는 `ev` · 모르는 `k` 는 무시한다.** `ok` 가 없으면 「미정」 이다.
6. **보관은 14일이다**(`trace` 기본, `--trace-keep` 1~365). 날짜 파일은 읽는 중에도 지워질 수 있으니 파일이 없으면 빈 것으로 본다. **사건이 없다 ≠ 일이 없었다** — 기록을 끄면(`--trace off`) 줄이 아예 안 생긴다. 켜 있는지는 `/ping` 의 `caps` 또는 `/trace/data` 의 `trace` 로 본다.
7. 날짜 파일은 `YYYY-MM-DD.jsonl` 꼴 이름만 본다(`dropped.json` · `.lock` · `.lock.x` 는 다른 용도). `dropped.json` 의 수는 「못 쓴 줄」 이니 합계에 더해 표시한다.
8. (2026-12-11) Atelier 서버도 쓸 때 `trace/.lock` 을 잡는다. 막대 · 화면(`src` bar · ui) 줄은 하루 한도의 절반까지만 받는다. `/trace/data` 는 기록 파일을 못 읽으면 `read: "unreadable"` · `ok: false` 를 돌려준다 — 0건으로 읽지 않는다(추가 필드, 판 그대로).
8. 고객 글 · 이메일 · 입력값은 이 형식 어디에도 없다. 읽은 값을 다른 곳에 옮길 때도 만들어 넣지 않는다.

## 예정 (다음 판 — 아직 없다)

| 이름 | 무엇 |
|---|---|
| `forge.snapshot` | 허브가 카드 · 문의를 내보내는 파일(export). 바꿔치기, `stale_after_s` 로 낡음 표시. 카드 상태의 한국어 이름 옆에 영어 값(`state_group`) · 카드의 `from_ask` |
| `forge.docs` | Atelier 문서 목록 `docs.json` — 종류 · 상태의 영어 값과 한국어 이름표를 둘 다 |
| `kb claim` · `kokbar say --kind 진행` | 콕바 문의를 집었다고 알리는 정식 길 — 지금은 `say --kind 진행` 이 그 일을 하지만 문서화 전이다 |
| `kb formats check` | 이 문서의 Schema 로 파일을 검사하는 표준 라이브러리 검사기 |
