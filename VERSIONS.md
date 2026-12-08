# 콕바 · Atelier 판 규칙 (2026-12-04)

| 무엇 | 콕바 | Atelier |
|---|---|---|
| 제품 판 | MAJOR.MINOR.PATCH, 올라가기만 | 같음 |
| 판 정본 | `kokbar/server/kokbar_server/__init__.py` `__version__` · `web/VERSION` · `server/node/kokbar.mjs` 세 자리 | `atelier/VERSION` (`/__at/ping` · `run.json` 의 version) |
| 내는 명령 | `kokbar/bin/kokbar release <판>` | `sh atelier/release.sh <판> "<한 줄>"` |
| 판 폴더 | `kokbar/releases/<판>/` 막대 · `server/` · `VERSION` · `CHANGELOG.md` · `LINK` · `SHA256SUMS` | `atelier/releases/<판>/` `web/` · `server/atelier/` · `server/core/devhub/` · `VERSION` · `CHANGELOG.md` · `LINK` · `SHA256SUMS` |
| 연동 판 `link` | `receiver.LINK` (지금 1) | `core/devhub/link.py` `LINK` (지금 1) |
| LINK 없는 옛 판 | 1.0.0~1.0.43 = 연동 없음 | 1.0.0 · 1.0.1 = 화면만 사본, 연동 없음 |

- 판 폴더는 읽기 전용. 이미 있으면 거절한다 — 고칠 일은 다음 판으로.
- 연동 판 `link` 는 정수. 덧붙임(칸 · caps 더하기)은 link 그대로, 깨는 변경이면 link 2 + 한 MINOR 동안 1 도 읽는다.
- LINK 파일 꼴: 한 줄에 하나 — `tool=` · `version=` · `link=` · `caps=a,b` · (Atelier 만) `kokbar>=<최소 콕바 판>`. `#` 줄은 설명.
- Atelier 의 `kokbar>=` 기본값은 LINK 가 있는 가장 낮은 콕바 판, 없으면 가장 높은 콕바 판의 다음 PATCH. `KOKBAR_MIN=<판>` 으로 바꾼다.
- 발행 순서: 세 모드 회귀(`atelier/sim/link_sim.py`) PASS → `kokbar release` → `atelier/VERSION` 올리고 `atelier/release.sh` → `bin/compat`.
- `bin/compat` 가 두 `releases/*/LINK` 를 읽어 `COMPAT.json` · `COMPAT.md` 를 만든다(손으로 고치지 않음). 수준: 없음(어느 한쪽 LINK 없음) · v1 기본(link 다름 · 콕바가 최소 판보다 낮음 · cards 없음) · +카드 칩(둘 다 cards) · +활동(둘 다 cards · activity).
- `atelier/release.sh <판> "<한 줄>"` 는 번호 꼴이 틀리거나 · `atelier/VERSION` 과 다르거나 · 앞 판보다 낮으면 2, 판 폴더가 이미 있으면 1 로 거절한다.
- 어느 판끼리 되는지는 `COMPAT.md`(사람) · `COMPAT.json`(기계)을 본다. 연동 계약(세 모드 · 서로 찾기 · 끊김 · 카드 칩)은 [kokbar/docs/link.md](kokbar/docs/link.md), 수신기 HTTP 는 [kokbar/docs/protocol.md](kokbar/docs/protocol.md).
- 배포판(oss)은 `bin/oss-sync` 가 정본 + 판마다 가장 높은 릴리스 하나에서 떠 간다(기본 dry-run, 검사가 깨끗할 때만 `--write`). 새 판을 내기 전에 배포판에 실릴 흔적이 없는지 dry-run 으로 먼저 본다.
- 실행 환경: Atelier(`bin/kb`)는 Python 3.11 이상 — 낮으면 「Python 3.11 이상 필요」 로 끝난다. 콕바 수신기는 Python · Node 두 판이 같은 바이트.
