# 토큰 · 계정 기록 (usage, 콕바 1.0.46 · Atelier 1.0.3)

AI 가 일할 때마다 **어느 계정으로 얼마나 썼나**를 문의별로 남긴다. 훅을 걸지 않는다 — 이 맥에 이미 있는 대화 기록을 **읽기만** 한다.
화면: 콕바 `http://127.0.0.1:<포트>/usage` · Atelier `/__at/usage`. 글 · 경로 · 이메일 · accountUuid 는 기록 · 화면 · 보고 어디에도 남기지 않는다.

## 어디서 읽나

| 도구 | 읽는 곳 | 계정 |
|---|---|---|
| Claude | `<설정 폴더>/projects/<프로젝트>/<세션>.jsonl` + `<세션>/subagents/**/*.jsonl`. 설정 폴더 = `CLAUDE_CONFIG_DIR` · `~/.claude` · Orca 프로필 `home` | 대화 기록의 마지막 `session-owner` 줄의 accountUuid → `.claude.json` 에서 이메일 앞부분만. 일꾼(subagents)은 부모 세션의 계정을 이어받는다 |
| Codex | `~/.codex/sessions/YYYY/MM/DD/*.jsonl` 의 `token_count` 누적값 **차이**. 파일은 폴더 날짜가 아니라 **수정 시각**(보관 일수 안)으로 골라서, 오래전에 시작해 오늘 다시 연 세션도 읽는다. `auth.json` 은 열지 않는다 | `session_meta.creator_account_id` 의 해시 → 보여 줄 때 `codex-xxxx`, 없으면 「미확인」 |

- 프로젝트 폴더 이름은 경로의 영숫자 아닌 글자를 `-` 로 바꾼 것이다. 뒤에 `-접미`가 붙은 폴더는 첫 assistant 줄의 `cwd` 가 이 프로젝트 안일 때만 센다.
- 같은 `message.id` 는 한 번만 센다(필드마다 큰 값). 파일을 넘나들어도 같다.
- 프로젝트 폴더는 `--project-dir` · `KOKBAR_PROJECT_DIR`, 없으면 문의 폴더에서 찾는다(git 저장소가 아니어도 된다).

## 칸 (형식 `forge.usage` v1)

`<기록 폴더>/usage/YYYY-MM-DD.jsonl` 한 줄 = 한 세션 · 한 모델 · 한 계정의 묶음. 정본 [formats/forge.usage.1.schema.json](../../formats/forge.usage.1.schema.json).

| 칸 | 뜻 |
|---|---|
| `t` | 시각(ms) |
| `tool` | `claude` · `codex` |
| `acct` | **계정의 안정된 키** = 고유번호를 해시한 16자(이름이 아니다 · 모르면 빈 문자열). 보여 줄 이름은 읽을 때 붙인다 — 이메일 앞부분 · 같은 앞부분이 둘이면 `이름#키앞4자` · 모르면 `claude-xxxx` · `codex-xxxx` · 「미확인」. 나중에 같은 이름의 계정이 생겨도 이미 쓴 줄은 바뀌지 않고 합계가 갈리지 않는다 |
| `model` | 모델 이름 |
| `sid` | 세션 id 앞 8자 |
| `sub` | 일꾼 호출이면 true |
| `ask` | 붙은 문의 id (못 붙이면 칸이 없다) |
| `n` | 묶은 호출 수 |
| `in` | 새 입력(캐시 아닌 것) — 화면의 「문의 읽기」 |
| `cw` | 캐시에 저장 |
| `cr` | 캐시에서 다시 읽음 — 「다시 읽음」 |
| `out` | 출력 — 「답변 쓰기」 |

이어 읽기 커서는 `usage/cursor.json`(이 안에 키 → 이름 표 `accts`, 하루 5MB 를 넘어 못 쓴 수 `lost`, 마지막으로 확정한 묶음 번호 `batch`), say 이력은 날짜별 파일 `usage/says/YYYY-MM-DD.jsonl`(덧붙이기만 한다), 쓰는 동안만 있는 `usage/intent.json`. 보관 90일. 계정 별칭은 `usage/accounts.json` (`{"someone":"표시 이름"}`).

## 언제 읽나

`kokbar say` · `kb say` 는 **수집하지 않는다** — say 이력 한 줄만 덧붙이고 끝난다(기록이 얼마나 쌓였든 1초 안, 이력을 못 써도 say 는 성공). 읽기는 아래 세 곳만 한다. 수신기가 꺼져 있어도 다음 `kokbar usage` 때 호출 시각으로 빠짐없이 그 문의에 붙는다.

1. 수신기 · Atelier 가 켜져 있는 동안 60초마다 뒤에서
2. 화면 자료(`/usage/data`)를 열 때 뒤에서 한 번 (기다리지 않는다)
3. 직접: `kokbar usage [--days N] [--json]` · `kb usage` (최대 120초)

끄기: `--usage off` · 환경변수 `KOKBAR_USAGE=off` · Atelier `[atelier] usage = false`. 끄면 읽지도 쓰지도 않고 화면은 「꺼짐」. Atelier 는 usage.py 를 못 찾아도 「꺼짐」(`why: no-module`)이며 오류가 없다. 보관 일수 `[atelier] usage_keep`.

## 문의에 붙이는 법 (어림값)

`say --ask <id>` 는 `usage/says/YYYY-MM-DD.jsonl` 에 한 줄 `{s: 세션 앞 8자, a: 문의, m: 문의가 생긴 시각, t: say 시각}` 을 덧붙인다 — 시작 = `max(그 세션의 바로 앞 say 시각, 문의가 생긴 시각)`, 끝 = say 시각. 호출(그 세션과 일꾼)은 **호출 시각이 시작 < 시각 <= 끝 인 이력의 문의**에 붙는다. 이력 파일이 유일한 근거라(커서에 사본이 없다) 며칠 뒤에 읽어도 같은 문의에 붙는다. 이력 파일은 다시 쓰거나 이름을 바꾸지 않고, 35일이 지났고 날짜가 아직 못 붙인 가장 이른 호출보다 앞일 때만, 수집이 끝까지 됐고 원본을 다 읽었을 때만 파일째 지운다. 아직 이력에 안 걸린 호출은 대기(pending)에 두고, 6시간이 지나도 못 붙은 것은 「문의 없음」 줄이 된다. 화면 · 합계에는 대기 중인 것도 든다.

## 중간에 죽어도 한 번만 센다

날짜 파일에 쓰기 전에 `usage/intent.json`(쓸 파일별 쓰기 전 크기 · 묶음 번호)을 남기고, 다 쓴 뒤 커서(`batch` = 그 번호)를 저장하고, 마지막에 의도를 지운다. **의도 기록이 있는데 못 읽거나(권한) 깨져 있으면**(없는 것과 다르다) 지우지 않고 그 차례 수집을 멈춘다 — 얼마나 썼는지 모르니 다시 세면 두 번 센다. 자료에는 `intent: "unreadable"` · `ok:false` · `read: "unreadable"` 로 「읽기 실패」가 보인다. 풀려면 권한을 고치거나 `usage/` 를 지워 처음부터 다시 센다. 다음 수집은 의도가 남아 있으면 커서의 `batch` 와 맞춰 본다 — 커서가 그 번호를 확정하지 않았으면 날짜 파일을 쓰기 전 크기로 되돌려(줄 일부만 쓴 것 포함) 다시 세고, 확정했으면 의도만 지운다.

## 못 읽은 것

읽어야 하는데 열지 못한 대화 기록 파일(권한 · 디스크)은 수를 세어 `data` 의 `unread` 와 `read` 로 알린다. 하나도 못 읽었으면 `read: unreadable`(`ok: false`, 화면 · 글에 「읽기 실패」), 일부만이면 `read: partial`(「일부 빠짐」). 0 으로 보이지 않는다.

## 알려진 한계 (미리 읽을 것)

- **마지막 답은 안 잡힌다** — `say` 를 부른 뒤에 나오는 마지막 응답의 토큰은 다음 수집에서야 읽혀 그 문의가 아니라 다음 문의 · 「문의 없음」 에 붙는다.
- 문의별 값은 **어림값**이다 — 한 세션이 여러 문의를 번갈아 하면 시각으로만 가른다.
- 남은 구독 한도는 알 수 없고, 돈으로 바꾸지 않는다.
- `in` 은 Codex 에서 `input_tokens - cached_input_tokens` (cache write 는 따로) 라는 가정이다. reasoning 토큰은 출력에 더하지 않는다.
- Codex 세션 id 환경변수는 확인하지 못해 `CODEX_THREAD_ID` · `CODEX_SESSION_ID` 가 있으면 쓴다(미확인). 이 맥의 Codex 표본에는 `creator_account_id` 가 없었다.
- 두 수신기 · 두 판(Python · Node)이 같은 폴더를 읽어도 `usage/.lock` 으로 한 번만 센다. 커서를 못 읽으면 지금 있는 기록은 건너뛰고 앞으로 생길 것부터 센다.
