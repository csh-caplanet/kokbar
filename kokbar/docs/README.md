# 콕바 1.0

화면 위 막대에서 「여기 이거 고쳐줘」 를 짚고 · 찍고 · 적어 보내면, 이 컴퓨터의 **수신기**가 받아 기록하고 세션(AI)이나 사람에게 알린다.
정본은 `<forge 폴더>/kokbar/` 한 곳이다. 화면은 수신기(또는 `vendor` 로 푼 폴더)가 내주는 **버전 파일을 주소로** 부른다 — 코드를 복사해 두지 않는다.

<details>
<summary>자리</summary>

| 자리 | 무엇 |
|---|---|
| `web/` → `build/kokbar.js` | 브라우저 쪽 정본과 빌드 결과 (`python3 web/build.py`) |
| `server/kokbar_server/` | 수신기 · say · 기록 · release · vendor · doctor · snippet (Python 표준 라이브러리만) |
| `server/hooks/atelier_card.py` | say hook 견본 — Atelier 카드 상태 |
| `server/compat/` | 옛 `serve_ask.py` · `asks_history.py` 를 쓰던 곳을 위한 호환 껍데기 |
| `bin/kokbar` | 명령 입구 |
| `releases/<버전>/` | 낸 판. 덮어쓰지 않는다 (읽기 전용) |
| `hub/` | 옛 forge 허브 포크(`kb serve` 의 `/kokbar.js`). 콕바 1.0 과 별개 |
| `docs/` | 이 문서들 |
| `tests/server/` | 서버 쪽 시험 |

</details>

<details>
<summary>명령</summary>

```sh
K=<forge 폴더>/kokbar/bin/kokbar
$K serve 8790 --mode continuous --allow-origin http://localhost:3000 --dir ./.kokbar --project my-app --version 1.0.0
$K say "고쳤다 → src/a.tsx" --ask <문의 id> --kind 완료 --dir ./.kokbar
$K wait --dir ./.kokbar --source feat-newsletter   # 그 출처 문의가 오면 ASK 줄을 찍고 끝 (1.0.12, 이어 묻기는 처음 문의 출처로)
$K snippet --port 8790 --project my-app            # 붙일 <script> 한 줄 (react · next 도)
$K release 1.0.0                                   # build/kokbar.js + 서버 → releases/1.0.0/
$K vendor web/public/kokbar 1.0.0                  # 그 폴더/1.0.0/ 에 풀고 체크섬 검사
$K doctor --port 8790 --vendor web/public/kokbar   # 릴리스 · vendor · 수신기 점검
$K version
```

값은 **명령 인자 → 환경변수 `KOKBAR_*` → `kokbar.toml`(작업 폴더에서 위로)** 순으로 정한다. 키 목록은 `server/kokbar_server/config.py` 머리말.
기본 포트 · 기본 허용 주소는 없다 — 프로젝트마다 정한다 (예: 그 프로젝트의 포트 대장 파일).

**출처 (1.0.12)** — 수신기 하나에 여러 화면 · 워크트리가 보내도 문의마다 온 곳(`호스트:포트` + 이름)이 남는다. 이름은 `<문의 폴더>/sources.json` `{"15123": "main", "15127": "feat-newsletter"}`(바뀌면 다시 읽음) 또는 `serve --source 15127=feat-newsletter`. 막대 기록은 기본 「이 화면」 만 보이고, 세션은 `kokbar wait --source …` 로 자기 것만 받는다. 자세히는 [프로토콜](protocol.md) 「출처」.

</details>

<details>
<summary>버전 고르기</summary>

- 버전은 `MAJOR.MINOR.PATCH`. 첫 판 `1.0.0`. 한 번 낸 버전은 바뀌지 않는다 — 화면마다 다른 버전을 써도 된다.
- 적용하는 화면은 **번호를 박는다**: `/v/1.0.0/kokbar.js`. 또는 수신기에 `--version 1.0.0` 을 주고 `/kokbar.js` 를 부른다(수신기 쪽에서 한 번에 올린다).
- `/v/latest/kokbar.js` 는 시험용이다. 적용 화면에 쓰지 않는다.
- 수신기가 꺼져도 막대가 떠야 하면 `kokbar vendor <폴더> <버전>` 으로 그 앱의 정적 폴더에 풀고 그 주소를 부른다(이때는 `data-ask-url` 로 수신기 주소를 준다).
- 무엇이 바뀌었나는 `releases/<버전>/CHANGELOG.md`.

</details>

더 읽을 것: [붙이는 법](attach.md) · [프로토콜 v1](protocol.md) · [사람 팀 운영](team.md) · [활동 기록](activity.md) · [진단 기록](trace.md)
