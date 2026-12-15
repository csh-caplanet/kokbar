# 콕바 · Atelier · 콕짚

[![CI](https://github.com/csh-caplanet/kokbar/actions/workflows/ci.yml/badge.svg)](https://github.com/csh-caplanet/kokbar/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](#설치)

**화면에서 콕 짚고, 사진 붙이고, 한 줄 쓰면 — 고칠 사람에게 바로 갑니다.**

<!-- 데모 GIF 자리 (10초: 짚기 · 붙이기 · 쓰기 → 막대에 답). docs/demo.gif 가 생기면 주석을 푼다:
![콕바 데모](docs/demo.gif)
-->

## 설치

도구마다 한 줄입니다. 의존성은 없습니다([uv](https://docs.astral.sh/uv/) 또는 [pipx](https://pipx.pypa.io/)).

```sh
uvx --from "git+https://github.com/csh-caplanet/kokbar#subdirectory=kokbar" kokbar version
pipx install "git+https://github.com/csh-caplanet/kokbar#subdirectory=kokjip"       # 명령: kokjip
```

판을 고정하려면 `#subdirectory` 앞에 `@kokbar-v1.0.17` · `@kokjip-v0.1.0` 을 붙입니다. 내려받아 `<도구>/bin/<도구>` 로 바로 써도 됩니다.

**Atelier 는 설치할 꾸러미가 없습니다.** 이 저장소를 내려받아 `bin/kb` 로 씁니다(Python 3.11 이상, 표준 라이브러리만). 프로젝트 폴더에서 `<내려받은 폴더>/bin/kb init --project <이름> --origin <개발 화면 주소>` → `<내려받은 폴더>/bin/kb serve`.

- macOS · Linux 를 지원합니다. **Windows 는 WSL2** 에서 도구와 앱을 돌리고 Windows 브라우저로 `http://localhost:<포트>` 를 엽니다.
- **브라우저로 여는 Codespaces · Gitpod 는 지원하지 않습니다**(화면 주소가 `localhost` 가 아님). 데스크톱 VS Code 로 연결해 포트 전달을 씁니다.

```mermaid
flowchart LR
  KB["콕바<br/>내 개발 화면"] -->|"127.0.0.1 수신기"| AI["AI 세션<br/>Claude Code · Codex"]
  KJ["콕짚<br/>의뢰인 · 스테이징 · 운영"] -->|"내 중계 서버"| OUT["GitHub issue · Slack · 메일 · 웹훅"]
  KJ --> AT["Atelier<br/>묶음 · 날짜 · 내 할 일 · 기록 · 미리보기"]
  KB --> AT
  AT -->|"세션에 보내기"| AI
  AI -->|"답"| KB
```

| 도구 | 누가 | 어디서 | 하는 일 |
|---|---|---|---|
| [콕바](kokbar/) | 나와 AI | 로컬 개발 화면만 | 짚고 · 사진 · 글 → AI 세션, 답은 막대에 |
| [콕짚](kokjip/) | 의뢰인 | 스테이징 · 운영 | 짚은 위치 · 사진 → GitHub · Slack · 메일 · 웹훅 · Atelier · 콕바 |
| [Atelier](atelier/) | 팀 | 로컬 | 카드 보드 — 묶음 · 날짜 · 내 할 일 · 완료 기록 · 화면 미리보기 · 위치 |

## 가장 빠른 방법 — AI 에게 맡기기

```text
이 앱에 콕바 적용해줘: https://github.com/csh-caplanet/kokbar
```

```text
스테이징에 콕짚 붙여서 의뢰인 문의가 GitHub issue 로 오게 해줘: https://github.com/csh-caplanet/kokbar
```

AI 는 [AGENTS.md](AGENTS.md) 를 읽고 다음 순서로 진행합니다.

1. 스택을 알아냅니다.
2. 조건을 건 한 줄을 넣습니다.
3. 사람이 칠 명령 하나를 알려 줍니다.

## 원칙

- 설치할 것이 없습니다. Python 표준 라이브러리와 순수 JS 만 씁니다.
- 기본은 로컬입니다. 콕짚의 비밀값은 내 서버에만 둡니다.
- 기록은 프로젝트 안의 파일입니다.

라이선스는 MIT 입니다.
