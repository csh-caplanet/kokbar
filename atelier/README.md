# Atelier — 배포 전 결함 보드

> 테스트 보고서에서 만든 카드 json 을 `kb serve` 허브(SQLite)에 올려, 사람은 브라우저에서 카드를 보고 · 앱 화면을 미리보기로 열고 · 채팅(콕바)으로 세션에 일을 맡기고, 세션은 `kb` 명령으로 답 · 상태 · 제안을 올린다. 화면은 새로고침 없이 카드 한 장씩 바뀐다.
> 사람용 한 장 그림: [flow.html](flow.html) · 도구 전체 지도: [../AGENTS.md](../AGENTS.md) · [../README.md](../README.md) · 콕바: [../kokbar/README.md](../kokbar/README.md) · [../kokbar/flow.html](../kokbar/flow.html)

이 문서는 AI 가 읽고 그대로 설정할 수 있게 쓴다. 적힌 키 · 주소 · 명령은 코드(`atelier/routes.py` · `core/devhub/config.py` · `core/devhub/cli.py` · `core/devhub/sse.py` · `atelier/web/atelier.html` · `atelier/link.py` · `atelier/v1.py`)에서 확인한 것이다 (2026-09-30, 연동 2026-12-04).

`kb` 는 `<forge 폴더>/bin/kb` 다. PATH 에 걸려 있지 않으면 전체 경로로 부른다 (PATH 에 링크를 걸지는 사용자가 정한다).
**Python 3.11 이상**이 필요하다(`tomllib` · `python3 -P`). 그보다 낮으면 `kb` 가 「Python 3.11 이상 필요」 한 줄로 끝난다.

## 0. 세 모드 — 콕바와 따로 · 같이 (2026-12-04)

| 모드 | 켜는 법 | 뜻 |
|---|---|---|
| (a) 콕바만 | `kokbar serve …` | Atelier 없이 앱 막대 + 수신기. 막대에 Atelier UI 가 안 뜬다 |
| (b) Atelier만 | `kb serve` (`[atelier.link] kokbar = "off"` 이거나 콕바를 못 찾음) | 보드 화면의 채팅은 Atelier 가 내주는 막대 고정 판(`/__at/kokbar.js`) → 같은 출처 `/__at/v1`. 콕바 배지 · 받은 칸 · 콕바 탭 · 활동 링크는 숨김 |
| (c) 둘 다 | `kb up` · `kb down` (따로 켜도 서로 찾는다) | 앱 막대 문의 → 「콕바 받은 칸」 카드 `kq-<문의 id>` · Atelier 채팅 → 콕바 수신기 · 카드 상태 → 막대 칩 · 머리 콕바 배지 |

```sh
kb up [--timeout 15]      # Atelier(kb serve) + 같은 프로젝트 콕바(kokbar serve)를 서로 독립 백그라운드로. READY · 실행 파일 확인 뒤 두 줄
kb down                   # 실행 파일에 적힌 pid 만 끈다 (SIGTERM, 5초 뒤 SIGKILL)
kb card from-ask <콕바 문의 id> [--type defect|decision] [--board B]   # 문의 → 카드 kq-<id> (asks.md 는 읽기만). 없는 id 종료 4, 연동 off 종료 1
```

- 콕바는 `.devtools/` 의 프로젝트 폴더에서 위로 `kokbar.toml` 을 찾는다(`[atelier.link] kokbar` 로 바꿈). 없으면 `kb up` 은 「Atelier 만」.
- 두 서버가 같은 포트면 `kb up` 이 거절한다. 배포판 기본은 **Atelier 8790 · 콕바 8791**.
- 로그 `data/logs/{atelier,kokbar}.log`, 실행 파일 `data/run.json`(Atelier) · `<문의 폴더>/.run/kokbar.json`(콕바).
- 서로 찾기 · 끊김 · 카드 칩 계약 전부: [../kokbar/docs/link.md](../kokbar/docs/link.md). 판 · 호환: [../VERSIONS.md](../VERSIONS.md).

## 1. 새 프로젝트에 붙이기 — 순서대로

### 1-1. `.devtools/` 만들기

카드 원천(json)과 가까운 폴더에서 연다. 설정은 **지금 폴더에서 위로 올라가며** `.devtools/config.toml` 을 찾는다 — 아래로는 찾지 않는다.

```sh
cd <프로젝트 또는 그 안의 작업 폴더>
<forge 폴더>/bin/kb init --project my-app --port 8790 --origin http://localhost:3000 --origin http://127.0.0.1:3000
```

만들어지는 것: `.devtools/config.toml` · `.devtools/data/` · `.devtools/token`(0600) · `.devtools/.gitignore`(`data/` · `token`).
이미 있으면 덮지 않는다(`--force` 로 덮는다). 포트는 기본 8790.

다른 폴더에서 `kb` 를 부를 때는 `--config <경로>/config.toml` 또는 `DEVTOOLS_CONFIG=<경로>/config.toml` 을 준다.

### 1-2. `config.toml` 채우기

경로 값은 전부 **`.devtools/` 기준 상대 경로**다.

```toml
project = "my-app"          # 콕바 태그의 data-project 와 같아야 한다
port    = 8790
data    = "data"

[hub]
modules = ["kokbar"]        # atelier 는 아래 enabled 로 켠다

[kokbar]
origins = ["http://localhost:3000", "http://127.0.0.1:3000"]   # 콕바를 띄울 앱 주소 (스킴 · 호스트 · 포트 그대로)

[atelier]
enabled = true
board   = "release-2026-10-01"
title   = "my-app 배포 전 공방"
source  = "../qa/data.json"
states  = ["새로", "처리중", "확인대기", "피드백", "완료", "보류"]
proxy   = "http://localhost:3000"
nogo    = ["^/logout", "^/admin/.*/delete"]
# adapter = "adapters.py"   # 프로젝트 전용 라우트 파일이 있을 때만 — 없는 파일을 적으면 허브가 안 켜진다
who     = "me"              # 화면 · 장부에 보일 사람 이름
codex_profile = ""          # kb vote --codex 의 -p 값 (비우면 없이)
scopes  = [
  { k = "main",  t = "어드민", cats = ["admin"] },
  { k = "front", t = "프론트", cats = ["front"] },
]

[atelier.labels]
admin = "어드민"
front = "프론트"

[atelier.link]
kokbar     = "auto"         # auto · off · kokbar.toml 경로
auto_cards = "inbox"        # inbox · request · all · off
```

**`[atelier]` 키**

| 키 | 필수 | 기본값 | 뜻 |
|---|---|---|---|
| `enabled` | 예 | `false` | `true` 여야 Atelier 라우트(화면 · `/__at/…` · 프록시)가 붙는다 |
| `board` | 아니오 | `project` 값, 그것도 없으면 `default` | 보드 이름. 화면 · `/__at/boards/{b}/…` · `kb say` 의 기본 보드. 다른 이름으로 부르면 404 |
| `title` | 아니오 | 없음 | 화면 머리 · 탭 제목 (`Atelier — <title>`) |
| `source` | 사실상 예 | 없음 | 카드 원천 json (2절). 1초마다 mtime · 크기를 보고 바뀌면 다시 읽어 **해시가 바뀐 카드만** 올린다 |
| `states` | 아니오 | `새로 · 처리중 · 확인대기 · 피드백 · 완료 · 보류` | 카드 상태 목록. 이 밖의 값은 400. 화면의 단계 판정(4절)은 이 여섯 이름을 글자 그대로 본다 — 이름을 바꾸면 단계 칸에 안 잡힌다 |
| `proxy` | 미리보기에 필요 | 없음 | 미리보기로 열 앱 주소. **localhost · 127.0.0.1 · ::1 만** 받는다 — 다른 호스트면 허브가 켜지지 않는다 |
| `nogo` | 아니오 | 없음 | 미리보기가 열면 안 되는 GET(열기만 해도 DB 를 쓰는 주소). 정규식 목록, 또는 json 파일 경로(목록 또는 `{"nogo":[…]}`). 경로(path)에 `re.search` 로 맞추고, 맞으면 403. **규칙을 믿을 수 없으면 프록시 전체를 닫는다**(모든 요청 403 `nogo-<이유>`): 파일을 한 번도 못 읽음(없음 · JSON 깨짐) · 맞출 수 없는 정규식. 시작할 때 경고 한 줄, `kb doctor` 에 한 줄 |
| `trace` · `trace_keep` | 아니오 | `true` · `14` | 진단 기록(12절) 끄기 · 보관 일수(1~365). 막대 · 화면 줄은 하루 한도의 절반까지만 쓰고, 오래된 파일은 사건이 없어도 하루에 한 번 지운다 |
| `adapter` | 아니오 | 없음 | 프로젝트 전용 라우트 파일 (3절). `[hub] adapter` 에 적어도 된다 |
| `scopes` | 아니오 | 없음(나누지 않음) | 작업대 나누기 `[{k, t, cats}]`. 첫 것이 기본. 화면 머리에 단추로 뜨고 `#scope=<k>` 로 연다 |
| `[atelier.labels]` | 아니오 | 없음 | 카드 `cat` → 화면 이름. 적은 순서가 왼쪽 메뉴 순서다 |
| `who` | 아니오 | `"me"` | 화면에서 사람이 한 일의 이름 · 검증 장부 「<who> 직접」 종류 이름 · `kb test-paste --as` 기본 |
| `codex_profile` | 아니오 | `""` | `kb vote --codex` 의 codex 프로필. 비우면 `-p` 없이 부른다 |
| `[atelier.link] kokbar` | 아니오 | `"auto"` | 짝 콕바 찾기 — `auto`(프로젝트 폴더에서 위로 `kokbar.toml`) · `off` · 경로(`kokbar.toml` · 그 폴더 · 문의 폴더) |
| `[atelier.link] auto_cards` | 아니오 | `"inbox"` | 콕바 문의를 받은 칸 카드로 올리는 범위 — `inbox`(답변 · 조종 줄 빼고 전부) · `request`(요청만) · `all`(조종 줄만 빼고) · `off` |

**그 밖의 키** (허브 공통 — 콕바와 같이 쓴다)

| 키 | 기본값 | 뜻 |
|---|---|---|
| `project` | `""` | 프로젝트 이름. 콕바 `data-project` 와 같아야 연결로 본다 |
| `port` | `8790` | 허브 포트 (127.0.0.1 에만 묶는다). 못 잡으면 `kb serve` 종료 코드 2 |
| `data` | `"data"` | 기록 폴더 (`hub.db` · `asks.md` · `asks.log` · 사진). 동기화 폴더(iCloud · Dropbox …)에 두지 않는다 |
| `[hub] modules` | `["kokbar"]` | 불러올 라우트 모듈 |
| `[kokbar] origins` | `[]` | 콕바 · 채팅을 띄울 앱 주소. 허브 자기 주소(`localhost:<port>` 등)는 자동으로 들어간다 |
| `[kokbar] legacy_port` | `0` | 옛 막대(`/ping /ask /history` 를 박아 둔 것)를 받을 두 번째 포트. 0 = 끔 |
| `[kokbar] max_body_mb` | `20` | 문의 한 건 최대 크기 (사진 포함) |
| `[kokbar] kinds` | `<forge 폴더>/kokbar/kinds.json` | 문의 종류 규칙 |
| `[store] backend` | `auto` | `auto`(sqlite → jsonl, 처음 켤 때 한 번 고르고 `data/backend` 에 남김) · `sqlite` · `jsonl` |
| `[store] md_export` | `data/asks.md` | DB 에서 만들어지는 문의 요약. 손으로 고치지 않는다 |
| `[push] transport` | `auto` | `auto` · `sse` · `longpoll` · `poll` |
| `[push] poll_ms` · `ping_s` | `3000` · `15` | 폴링 간격 · SSE ping 간격 |
| `[push] max_streams` | `64` | 동시에 열 수 있는 SSE 연결 수 — 넘으면 503 `sse-cap` |
| `[session] consumers` | `["claude","codex"]` | 세션 이름 |
| `[session] watch_max_minutes` | `28` | `kb watch` 가 스스로 끝나는 시간(분) |

실제 적용 예: 관리자 앱 저장소의 `note/test/release-2026-09-29/.devtools/config.toml` (포트 8792 · 보드 `release-2026-09-29` · proxy 15123 · nogo 는 data.json 의 `nogo` 칸).

### 1-3. 카드 원천 json 만들기

2절 스키마대로 `source` 파일을 만든다. 테스트 보고서에서 만드는 스크립트(예: 관리자 앱의 `workbench/build.py`)는 프로젝트마다 쓴다 — Atelier 는 결과 json 만 읽는다.

### 1-4. (필요하면) 어댑터

3절. 메뉴 트리 · 캡처 · 보낸 편지함처럼 프로젝트에만 있는 것.

### 1-5. 켜고 확인

```sh
<forge 폴더>/bin/kb doctor        # 설정 · 토큰 · 저장소 · 허브 · 모듈 · 어댑터 · 카드 원천 · 막대 파일
<forge 폴더>/bin/kb serve         # 앞에 두고 켠다. READY http://127.0.0.1:<port> 줄이 나오면 켜진 것
```

### 1-6. 브라우저로 열기

**`http://localhost:<port>/`** 로 연다. `127.0.0.1` 로 열지 않는다 — 앱이 `localhost` 로 로그인돼 있으면 미리보기에 그 세션이 안 붙는다 (7절).

## 2. 카드 자료 json

받는 모양 셋: `{"cards":[{…}], <나머지 칸>}` (권장) · `[{…}]` · `{"<id>": {…}}`.
`cards` 밖의 칸은 DB 에 넣지 않고 메모리에 들고 화면에 `extra` 로 준다.

### 카드 한 장

| 필드 | 필수 | 형 | 화면에서 |
|---|---|---|---|
| `id` | **예** | 문자열(비지 않게 · 보드 안에서 겹치지 않게) | 카드 번호 · 상태 · 제안 · 채팅이 이 값으로 묶인다 |
| `title` | 권장 | 문자열 | 제목 |
| `cat` | 권장 | 문자열 | 1단 구분 (왼쪽 메뉴 · `scopes` 의 `cats` · `labels` 의 키) |
| `group` · `sub` | 권장 | 문자열 | 2 · 3단 구분 (메뉴 › 하위) |
| `open` | 미리보기에 필요 | 절대 주소 (`proxy` 와 같은 출처) | 「화면 열기」 — 미리보기로 연다. `nogo` 에 맞으면 버튼이 안 뜬다 |
| `url` | 아니오 | 문자열 | 주소 표시 (`open` 이 없을 때) |
| `kind` | 아니오 | `real` · 그 밖 | 없거나 `real` 이면 실제 결함. 그 밖(`env` · `harness` · `intended` …)은 단계 「해당 없음」 |
| `status` | 아니오 | 문자열 | `fixed` → 단계 「완료」. `ask` → 「사람이 정할 것」 안내. `ask` · `open` · `judged-other` 이고 제안이 없으면 「제안 받기」 단추 |
| `status_ko` | 아니오 | 문자열 | 상태 배지 글자 |
| `severity` | 아니오 | `low` · `medium` · `high` | 심각도 점 |
| `risk` · `risk_why` | 아니오 | `낮음` · `보통` · `높음` / 문자열 | 고칠 때 위험 · 「위험 높은 순」 정렬 |
| `actual` · `expected` · `plain` | 아니오 | 문자열 | 카드 맨 위 「지금 → 고치면 · 왜」 |
| `cause` · `fix` · `files` · `nfiles` | 아니오 | 문자열 · 문자열 · 문자열 목록 · 수 | 「개발자용」 칸 |
| `location` · `steps` · `changed` · `judge` · `area` · `status_note` | 아니오 | 문자열 (`steps` 는 목록) | 상세 표 |
| `sels` · `texts` | 아니오 | 문자열 목록 | 미리보기에서 자리 짚기 — CSS 선택자, 못 찾으면 화면 글자로 |
| `shots` | 아니오 | 문자열 목록 | 캡처. `http(s):` · `/` 로 시작하면 그대로, 아니면 어댑터 `/shot/<경로>` 로 부른다 (어댑터가 있을 때만) |

적힌 것 밖의 필드는 그대로 저장 · 전달되고 화면이 안 쓸 뿐이다.

### 나머지 칸 (선택 — 있으면 화면이 쓴다)

| 칸 | 모양 | 화면에서 |
|---|---|---|
| `at` | 문자열 | 만든 때 |
| `verdict` | `GO` · `NO-GO` | 머리 판정 배지 |
| `round` | 수 | 회차 |
| `counts` | `{ask, open, fixed, fail_cells}` | 머리 한 줄 숫자. 없으면 「보드 · 카드 N」 |
| `fails` | `[{cat, group, lane, lane_name, why, type, plain, n, ex}]` | 「테스트 결과」 |
| `ops` | `[{cat, group, sub, status, title, body}]` | 카드가 아닌 할 일 · 결정 (`status: ask` 면 「결정 필요」) |
| `lanes` · `rounds` | 목록 | 테스트 줄 · 회차 요약 |
| `nogo` | 정규식 목록 | 설정 `nogo` 가 이 파일을 가리킬 때만 쓰인다 |

### 최소 예시

```json
{
  "at": "2026-10-01 09:00",
  "cards": [
    {
      "id": "adm-001",
      "title": "회원 목록 — 총건수와 상태별 합이 다르다",
      "cat": "admin", "group": "회원", "sub": "회원 목록",
      "open": "http://localhost:3000/admin/users",
      "kind": "real", "status": "open", "status_ko": "남은 결함",
      "severity": "medium", "risk": "보통",
      "actual": "총 120건인데 상태별 합이 118건",
      "expected": "총건수와 상태별 합이 같다",
      "sels": [".list-count"]
    }
  ]
}
```

원천 파일을 고쳐 저장하면 1초 안에 바뀐 카드만 화면에 간다. 허브가 꺼져 있을 때는 `kb import` 로 DB 에 직접 넣는다.

### 제안 json (`kb propose` 에 주는 것)

```json
{"q": "어떻게 고칠까", "note": "배경 한두 줄",
 "options": [{"key": "A", "title": "…", "body": "…", "pros": "…", "cons": "…", "files": "…", "rec": true},
             {"key": "B", "title": "…", "body": "…"}],
 "claude_pick": "A", "claude_why": "이유 한 줄"}
```

`options` 는 1개 이상 · `key` 는 겹치지 않게. `claude_pick` · `claude_why` 는 Claude 의견(투표)으로 옮겨 적힌다. 이미 고른 안이 새 안에도 있으면 고른 것은 그대로 둔다.

## 3. 어댑터 — 프로젝트 전용 라우트

견본 `<forge 폴더>/atelier/adapters/example.py` 를 `.devtools/adapters.py` 로 복사해 고치고 `[atelier] adapter = "adapters.py"`.

```python
from devhub.http import HttpError, json_response

def register(app, cfg):              # 코어가 부른다. cfg.root = 프로젝트 폴더(.devtools 의 부모)
    def admin_menu(req):
        return json_response({'trees': {'admin': [{'group': '회원', 'items': [{'label': '회원 목록', 'href': '/admin/users'}]}]},
                              'labels': {'admin': '어드민'}, 'links': []})
    app.route('GET', '/__x/admin-menu', admin_menu, auth='origin')
```

화면은 **있는 주소만** 기능으로 켠다 (`data.ui.features` — `/__x/…` 와 어댑터 파일이 붙인 GET):

| 주소 | 돌려줄 것 | 화면에서 |
|---|---|---|
| `GET /__x/outbox` | `{rows:[{channel, title, content, to:[…], at}]}` | 「보낸 편지함 (로컬)」 — 15초마다 다시 읽는다 |
| `GET /__x/admin-menu` | `{trees:{<cat>:[{group, items:[{label, href}]}]}, labels:{…}, links:[{href, label}]}` | 구분 트리 순서 · 메뉴 이름 · 「원래 자료」 링크 |
| `GET /shot/{path*}` | 이미지 파일 | 카드 `shots` 가 상대 경로일 때 |
| `GET /report/{path*}` | 정적 파일 | 원래 보고서 |

지킬 것: 표준 라이브러리만 · `auth` 는 기록을 읽으면 `origin` 이상(`public` 은 파비콘 같은 것만) · 고객 데이터(이메일 · 전화 · 회원 ID · 세션 ID)를 응답 · 로그에 싣지 않는다 · 파일은 기준 폴더 밖으로 못 나가게 (`resolve()` 뒤 부모 확인).
`app.route(메서드, 패턴, fn, auth=…)` 의 패턴에서 `{이름}` 은 한 칸, `{이름*}` 은 `/` 를 포함한 나머지. 오류는 `raise HttpError(상태, 'reason')`. 저장은 `app.store`, 쓴 뒤 `app.bus.notify()`.
실제 예: 관리자 앱 저장소의 `note/test/release-2026-09-29/.devtools/adapters.py` (outbox · goto-user · 가린 캡처만 · 보고서 · 어드민 메뉴).

## 4. 상태 단계

사람 · 세션이 바꾸는 **상태**(`states`)와, 화면이 카드를 나누는 **단계**가 있다. 단계는 상태가 먼저, 없으면 카드 필드 · 제안으로 정한다.

| 상태 | 단계(화면 거르개) | 뜻 · 누가 |
|---|---|---|
| `새로` | 아래 「상태 없음」 규칙 | 아직 아무도 손대지 않음 |
| `처리중` | 진행 중 | 세션이 고치는 중. 사람이 제안에서 안을 고르면 자동으로 이 상태 |
| `확인대기` | 확인할 것 | 세션이 고쳤다 — 사람이 보고 완료 · 피드백을 누른다 (`kb say … --state 확인대기`) |
| `피드백` | 피드백 | 사람이 다시 봐 달라고 돌려보냄. 누르면 채팅이 그 카드로 열린다 |
| `완료` | 완료 | 확인까지 끝남 |
| `보류` | 대기 | 미룸 |
| (상태 없음) | `kind` 가 real 이 아니면 해당 없음 → `status: fixed` 면 완료 → 안 고른 제안이 있으면 **결정할 것** → 고른 제안이 있으면 진행 중 → 그 밖 대기 | |

흔한 흐름: 새로 → (세션 제안) 결정할 것 → 사람이 안 고름 → 처리중 → 세션 `--state 확인대기` → 사람 완료 (또는 피드백 → 처리중 → 확인대기 …).

## 5. 콕바 연결 — 채팅 하나로 앱과 보드를 잇는다

- **Atelier 화면의 채팅 막대.** 화면이 뜨면 먼저 `/__at/kokbar.js`(콕바 1.0 막대 고정 판, preset `atelier`, `data-ask-url=<출처>/__at/v1`)를 붙인다. 고르는 차례: 찾은 콕바 releases 중 `LINK` 가 있는 판 → Atelier 릴리스의 `vendor/kokbar/<판>` → `kokbar/build/kokbar.js` (응답 머리 `X-Kokbar-Source` · `X-Kokbar-Version`). 그게 없으면 예전 허브 `/kokbar.js`, 둘 다 없으면 채팅 없이 보드만.
- **짝 콕바가 켜져 있으면(모드 c)** Atelier 채팅은 Atelier 에 저장된 뒤 콕바 수신기로 넘어가고(꺼져 있으면 대기열), 세션은 수신기 하나만 본다. 앱 막대 문의는 「콕바 받은 칸」 카드가 된다 — 0절 · [link.md](../kokbar/docs/link.md).
- **허브 막대(옛 길).** 같은 `kb serve` 가 `/kokbar.js`(허브 막대 + 채팅)도 준다 — 허브 포크는 얼렸다(라우트는 남김, 새 기능 없음).
- **카드 맥락이 붙는 법.** 카드의 「채팅에 붙이기」(키 `c`) · 「고쳐 줘」 · 「질문하기」 · 피드백은 채팅을 그 카드로 연다. 보낼 글 머리에 `메뉴 · 보던 목록 · 미리보기 주소`(`window.KOKBAR_CHAT_CONTEXT`)와 `카드: <id> · <제목>` · `카드 주소` 가 붙고, 요청 줄이 `[카드 <id>] …` 로 시작한다. 허브가 이 머리를 읽어 문의에 `card_id` 를 적는다 → `kb watch` 줄의 `card` 칸.
- **앱 화면의 콕바를 같은 허브로.** 앱의 개발 화면(운영 HTML 에는 넣지 않는다)에 한 줄:

  ```html
  <script src="http://127.0.0.1:8790/kokbar.js" defer data-enabled="true" data-project="my-app" data-hub="http://127.0.0.1:8790"></script>
  ```

  `data-project` 는 설정 `project` 와 같게, 앱 주소(스킴 · 호스트 · 포트)는 `[kokbar] origins` 에 넣는다 — 안 넣으면 보내기가 403.
  주소를 박아 둔 옛 막대(예: 관리자 앱 어드민의 `adminUi.js` 가 `http://localhost:8902` 로 보냄)는 `[kokbar] legacy_port` 로 옛 `/ping /ask /history` 를 받을 수 있다. 다만 그 포트를 옛 수신기가 쓰고 있으면 허브가 못 켜진다(종료 코드 2) — 옛 것을 끄는 일은 사용자가 한다.
- **미리보기 안의 앱.** 미리보기는 허브 출처로 중계된 앱이다. 그 안에 콕바가 떠도 통로(SSE)는 켜지 않는다(탭당 연결 수 제한 때문).
- **세션 쪽.** 사람이 어디서 보내든(앱 막대 · Atelier 채팅) 세션은 `kb watch --as claude` 한 줄로 받는다 (6절).

## 6. 세션이 일하는 법

`kb` 를 부르는 폴더에서 위로 `.devtools/config.toml` 이 안 보이면 `--config` 나 `DEVTOOLS_CONFIG` 를 준다. `say · wait · claim · done · watch · import · propose · vote` 는 허브에 HTTP 로 묻고, 허브가 꺼졌거나 닿지 않으면(Codex 샌드박스 등) **DB 를 직접** 읽고 쓴다 (stderr 에 `(허브에 닿지 않는다 — … → DB 직접)`).

**받기**

```sh
kb watch --as claude                 # Claude Code Monitor 에 건다. 처리 전 문의부터 한 줄씩, 그다음 새 문의
kb wait --as codex --timeout 25m --claim   # Codex — 한 건 받으면 끝. 없으면 TIMEOUT · 종료 코드 1
```

`watch` 줄: `ASK {"id","kind","text","url","images":[경로…],"at","card","status"}` · `CANCEL {"id"}` · 끝은 `END max`(기본 28분 — 다시 건다) · `END once`(`--once`).

**처리하기**

```sh
kb claim <문의id> --as claude                               # 가져가기. 남이 먼저 가져갔으면 종료 코드 3
kb say "원인 찾는 중" --ask <문의id> --kind 진행
kb say "고쳤다 — 회원 목록 합계 쿼리 수정" --ask <문의id> --kind 완료 --card adm-001 --state 확인대기
kb say "어느 쪽이 맞나?" --ask <문의id> --kind 질문             # 결과만 적고 문의는 열어 둔다
kb done <문의id> --result "…"                               # 말 없이 끝낼 때
```

`--kind` 는 `진행 · 완료 · 질문`. `완료` + `--ask` 는 그 문의를 끝낸다. `--card` + `--state` 는 카드 상태를 바꾼다(보드는 설정 `board`, `--board` 로 바꿈). 화면에는 바로 뜬다.

**제안 · 의견 · 원천**

```sh
kb propose adm-001 --file prop.json [--by 세션]           # 2절 제안 json. {카드: 제안} 묶음 파일이면 그 카드 것만
kb vote adm-001 adm-002 --claude "A: 쿼리만 고쳐 범위가 작다"   # Claude 의견을 적는다
kb vote adm-001 --codex                                   # codex exec [-p <codex_profile>] -s read-only 로 물어 적는다. 실패면 「응답 없음」
kb import [--file data.json] [--board B]                  # 원천 다시 읽기 — 바뀐 카드만 card.data
```

`vote --codex` 에는 제안 글만 넘긴다 — 덤프 · 로그 원문 · 고객 데이터는 넘기지 않는다.

**그 밖**: `kb stats [--by day|kind|status]` · `kb export`(asks.md 다시 만들기) · `kb doctor`.

## 7. 새로고침 없는 갱신

| 단계 | 어떻게 |
|---|---|
| 처음 | `GET /__at/boards/<b>/data` 한 번 — 카드 · 상태 · 제안(투표) · 취소 · `seq` · `extra` · `ui`. 서버는 메모리 캐시(seq · 원천 버전 · nogo 가 같으면 다시 안 만듦) + `ETag`, 브라우저는 `no-cache` 로 매번 묻고 같으면 304 |
| 그 뒤 | 모든 변경은 원장 이벤트(`seq`)다. 통로 순서: **SSE** `/__hub/events`(끊기면 `Last-Event-ID` 뒤부터 재생, 15초 ping) → **long-poll** `/__hub/events/poll?since=N&wait=25` → **poll**(3초). 콕바가 연 통로를 같이 쓰고, 없으면 화면이 혼자 long-poll 한다. 머리의 「통로 …」 가 지금 방식 |
| 적용 | `card.state` · `card.data` · `proposal.set` · `proposal.chosen` · `vote` · `ask.cancelled` 를 60ms 묶어 **카드 한 장씩 갈아 끼운다**. 자료를 읽은 seq 이하 · 이미 적용한 seq 는 건너뛴다. 목록에 들고 나는 카드만 목록을 다시 그리고 보던 스크롤은 지킨다 |
| 탭 여럿 | 탭당 SSE 하나 — BroadcastChannel 로 대표 탭이 받아 나눈다 |

## 8. 옛 workbench(8771)에서 옮기기

옛 파일(asks.md · notes.jsonl · state.json · cancels.json · proposals.json · data.json)은 **읽기만** 한다.

```sh
kb migrate --from <옛 workbench 폴더> --dry-run      # 건수만 — DB · 사본 모두 안 건드림
kb migrate --from <옛 workbench 폴더>                # 먼저 data/import/<날짜>/ 에 사본 → DB. 여러 번 돌려도 같은 것은 한 번만
```

옮긴 뒤 설정 `source` 를 옛 `data.json` 에 걸면 원천은 그대로 쓴다(관리자 앱 예: `source = "../workbench/data.json"`). 옛 서버(8771 · 8906)를 끄는 것은 사용자가 한다.

## 9. 보안

- 허브는 127.0.0.1 에만 묶는다. Host 가 `127.0.0.1:<port>` · `localhost:<port>` · `[::1]:<port>` 가 아니면 403 (DNS 리바인딩 차단).
- 브라우저 요청은 Origin 이 허용 목록(`[kokbar] origins` + 허브 자기 주소) 안이어야 한다. 기록을 읽는 GET 도 같다. 세션 명령(`kb`)은 `.devtools/token` 을 `X-Devtools-Token` 으로 보낸다.
- 프록시는 설정한 `proxy` 한 곳(이 컴퓨터)만 중계한다. 다른 사이트에서 온 요청(`Sec-Fetch-Site: cross-site · same-site`)은 403, GET 밖은 자기 출처에서 온 것만, 토큰은 앱에 넘기지 않는다.
- `nogo` 에 맞는 GET · HEAD 는 403 — 열기만 해도 DB 를 쓰는 주소를 미리보기가 열지 않게.
- **미리보기 안에서 저장 · 삭제를 누르면 실제 로컬 앱 DB 에 쓴다.** 보기 전용이 아니다.
- `.devtools/data/` · `token` 은 커밋하지 않는다(`kb init` 이 `.gitignore` 를 만든다). 운영 · 개발서버에 붙이지 않는다.

## 10. 자주 막히는 것

| 증상 | 원인 · 해결 |
|---|---|
| 미리보기가 로그인 화면으로 간다 | 화면을 `127.0.0.1:<port>` 로 열었다. 앱 로그인 쿠키는 `localhost` 에 붙어 있다(쿠키는 포트를 가리지 않는다) → **`http://localhost:<port>/`** 로 연다 |
| 「자료를 못 읽었다」 | 허브가 꺼졌거나 보드 이름이 설정 `board` 와 다르다 (`/__at/boards/<b>/data` 404) |
| 카드가 0장 | `source` 경로가 `.devtools/` 기준이 아니다 · json 모양이 틀림 · `id` 없는 카드가 있다 (허브 로그 `WARN 카드 원천을 못 읽었다`) — `kb doctor` 의 「카드 원천」 줄 |
| 앱 막대에서 보내면 403 | 앱 주소가 `[kokbar] origins` 에 없다 · `localhost` 와 `127.0.0.1` 을 둘 다 넣지 않았다 |
| 막대가 안 뜬다 | `data-enabled="true"` 없음 · `data-project` 가 설정 `project` 와 다름 · 앱 호스트가 localhost · 127.0.0.1 · ::1 이 아님 |
| 「미리보기할 앱 주소가 설정에 없다」 | `[atelier] proxy` 가 비었다 |
| 「설정한 앱 주소만 연다」 | 카드 `open` 의 출처가 `proxy` 와 다르다 |
| `kb serve` 종료 코드 2 | 포트를 다른 것이 쓴다 (`legacy_port` 포함) — `kb doctor` |
| `kb say` 가 `DB 직접` 으로 돈다 | 허브가 꺼졌거나 다른 프로젝트 허브가 그 포트에 있다(토큰 불일치). 기록은 남고, 화면에는 허브가 다시 켜진 뒤 원장으로 간다 |
| `kb` 가 설정을 못 찾는다 | 위로만 찾는다 — `--config` 또는 `DEVTOOLS_CONFIG` |
| `kb` 가 「Python 3.11 이상 필요」 로 끝난다 | `python3 --version` 이 3.10 이하 — 3.11 이상을 PATH 앞에 둔다 |
| 머리에 「콕바 끊김 · 대기 n」 | 짝 콕바 수신기가 꺼졌다. 채팅은 대기열에 있다가 켜지면 넘어간다 — `kb up` |
| 머리에 「다른 프로젝트」 | 찾은 콕바의 `project` 가 설정 `project` 와 다르다. 넘기기를 멈췄다 — `[atelier.link] kokbar` 로 맞는 `kokbar.toml` 을 가리킨다 |
| 프록시가 모든 요청에 403 `nogo-…` | nogo 규칙을 믿을 수 없어 닫았다 — 파일이 없다 · JSON 이 깨졌다 · 맞출 수 없는 정규식. `kb doctor` 의 「nogo 규칙」 줄을 보고 고친다 |
| `kb serve` · `kb up` 이 「설정 파일을 못 찾았다」 | 위로만 찾는다 — 먼저 `kb init`, 또는 `--config` |
| 실시간 연결이 503 `sse-cap` | 열린 SSE 가 한도(`[push] max_streams`, 기본 64)에 찼다 — 안 쓰는 탭을 닫는다 |
| `releases/1.0.2/server/` 사본이 혼자 안 켜진다 | 1.0.2 사본에는 `kokbar/hub/routes.py` 와 `atelier/VERSION` 이 빠져 있다(그래서 `라우트 모듈이 없다` · 판 0.1.0). 고정판이라 고치지 않는다 — 다음 판 `release.sh` 가 서버 사본에 이 두 가지를 넣고, 「사본 혼자 켜지는지」 시험을 발행 점검에 넣는다. 지금은 forge 폴더에서 실행한다 |

## 11. 검증 장부 — 브랜치마다 작업 · 테스트 · 푸시를 한눈에 (2026-11-04)

화면 `http://127.0.0.1:<포트>/ledger` (보드 화면 머리의 링크로도 간다). 브랜치(worktree) 하나를 고르거나 「전체」 로 모두 펼친다.

- 줄 = 그 브랜치의 작업 n번. 칸 = 상태 · 코드 · 빌드 · Playwright · Chrome · ego · csh 직접 · codex · 커밋 · 어디까지(통과 n/7 · 다음 할 것).
- 칸에는 그 종류의 **가장 최근** 결과(✓ 통과 · ✗ 실패 · △ 일부 · – 못 함 · · 없음)와 날짜. 줄을 누르면 기록 전부 · 테스트 남기기 · 상태 바꾸기 · 미리보기.
- **옛 버전**(점선 「옛」) = 테스트한 뒤에 작업의 제목 · 커밋이 바뀌었다. 처음 넣은 것 · 상태만 바뀐 것은 바뀜으로 치지 않는다.
- **미완료 때 테스트**(주황 점) = 작업 상태가 「완료」 가 아닐 때 한 테스트. 기록은 받지만 작업은 완료로 치지 않는다(줄에 「작업 미완료」).
- **다 됨** = 완료 + 일곱 종류 모두 최신 통과(옛 버전 아님) + 브랜치가 푸시됨.
- 푸시 = 원격 추적 브랜치 기준(fetch 하지 않는다): 푸시됨 · 안 올린 커밋 n · 원격이 앞섬 · 갈라짐 · 원격 없음 · 브랜치 없음. 작업에 커밋을 적으면 그 커밋이 원격에 올라갔는지(올림 · 안 올림 · 없음)도 본다.
- 저장소는 `[atelier] repo`(.devtools 기준), 없으면 `.devtools` 의 윗 폴더. worktree 는 작업이 없어도 목록에 뜬다.
- 미리보기: 작업에 `--url` 을 주면 「미리보기」 칸에 띄운다. 5초 안에 안 뜨면(사이트가 막음 · 응답 없음) 「새 창」 으로 열라고 알린다. 장부 자체가 다른 화면 안에 떠 있으면 머리의 「새 창으로 열기」 가 강조된다.

**세션(claude · codex)이 적는 법**

```sh
kb work feat/login 1 "로그인 저장 단추"                          # 작업 넣기 (번호는 그 브랜치 안에서)
kb work feat/login 1 --status 완료 --commit 3f2a9c1 --url /login  # 끝냄 · 커밋 · 미리보기 주소
kb test feat/login 1 --kind code --result pass --how "unittest 81개" --evidence out/test.log
kb test feat/login 1 --kind playwright --result fail --how "375 에서 단추 가림"
kb ledger --branch feat/login                                    # 글로 보기 (--json)
```

**csh 가 결과를 주면** — 받은 글을 그대로 `kb test-paste <브랜치>` 에 넣어 먼저 읽어 보고(저장 안 함), 못 읽은 줄이 없으면 `--save`. 화면의 「결과 붙여 넣기」 도 같다.

```
11/3                         ← 날짜만 있는 줄: 아래 줄들의 날
1 통과 375 에서 저장 → 새로고침 확인
2,3 크롬 실패 버튼 안 보임      ← 번호 여럿 · 종류(코드 · 빌드 · pw · 크롬 · ego · codex · 직접, 없으면 직접)
4-5 ok                       ← 범위
2026-11-01 14:20 6 일부        ← 줄 앞 날짜 · 시각
전부 codex 통과                ← 그 브랜치 작업 전부
```
결과 낱말: 통과 · 성공 · ok · o · ✓ / 실패 · 안 됨 · x · ng / 일부 · 부분 · △ / 못 함 · 건너뜀 · skip. 종류는 결과 앞에만 — 결과 뒤는 전부 「어떻게」.

**시뮬레이션** — `python3 atelier/sim/ledger_sim.py` (50회, 빈 장부 ~ 브랜치 15 × 작업 40). 씨앗마다 임시 git 저장소 · 허브를 새로 만들어 요약 JSON · 다시 켠 뒤 · 붙여넣기 해석 · 브라우저(1440 · 375) DOM 수치를 따로 계산한 기대값과 대조한다. 보고 `atelier/sim/out/<날짜>/report.txt`.


## 12. 진단 기록 (trace) — 일이 어디서 어긋났나 (2026-12-11)

- 파일 `.devtools/data/trace/YYYY-MM-DD.jsonl` (한 줄에 사건 하나, `src:"at"`, 하루 5MB, 기본 `trace_keep = 14` — 오늘 + 14일 전 날짜까지 15개 파일이 남는다). 끄기 `[atelier] trace = false` — 쓰지도 받지도 않고 `/__at/v1/ping` caps 에서 `trace` 가 빠진다.
- 글 · 예외 메시지 · 쿼리 값은 남기지 않는다. 이유는 `[a-z0-9.-]` 낱말(예외는 클래스 이름 소문자)만.
- 사건: `serve.start/stop` · `ask.recv/reject/dup` · `link.state/send/drop/inbox` · `card.source` · `proxy.fail` · `rx.error` · `note.say`/`ask.done`(kb say · done) · 막대가 보낸 `bar.*` `conn.*` `send.*` · 화면이 보낸 `ui.error`(src `ui`). 고침 5단계(2026-12-11)부터 실제로 남는다: `sync.retry`(처리 표시를 성공 뒤에 찍어 실패는 다음 틱에 다시 — 2의 거듭제곱 번째 실패와 회복 `recovered`) · `note.link` · `state.set` · `nogo.load`(ok · missing · kept-last · bad-json) · `nogo.block`(300초마다 건수) · `link.stuck`(600초 넘게 못 보낸 문의). `link.send` why 에 `image-skip` · `compat-old` · `no-id`. 화면 `ui.error` why: `choose-fail` · `chat-send-fail` · `data-load-fail` · `retry`(글 · 값 없음). `/__at/link` 에 `outbox:[{ask,tries,next_at,last_error,created_at}]`, 문의 접수 응답에 `link`(`off`|`queued`)·`link_why`, `/data` 의 `ui.source.warn`(겹친 id · 빈 목록).
- 주소: `POST /__at/v1/trace`(origin, 막대 · 화면이 보냄) · `GET /__at/trace`(화면 — 콕바 `trace.html` 이 있으면 그것, 없으면 `web/trace.html`) · `GET /__at/trace/data?day&id&errors=1&at&page&n[&with=kokbar]`. `with=kokbar` 는 연동된 콕바 문의 폴더의 같은 날 기록을 합친다. `/__at/link` 에 `trace_url`.
- 명령 `kb trace [--day D] [--id ID] [--errors] [--with] [--json]` — 허브가 꺼져 있어도 파일을 바로 읽는다.
