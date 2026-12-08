# 콕바 MCP · 훅

읽음 · 확인 필요 · 완료를 세션 습관(명령 치기)에 맡기지 않고 도구로 남긴다.

| 도구 | 하는 일 |
|---|---|
| `kokbar_pending` | 처리 전 문의 목록 (최신부터, `limit` 기본 20 · `unread_only`) — 상태 안 읽음 · 읽음 · 진행 · 확인 필요 |
| `kokbar_get` | 문의 하나의 전부 (요청 · 화면 · 주소 · 짚은 곳 · 사진 절대 경로 · 앞선 대화 · 세션 답). **부르면 읽음** (`reads.json`) |
| `kokbar_reply` | `id` · `kind`(진행 · 완료 · 질문 · 안 함) · `text` · `need` · `images` — `kokbar say` 와 같은 길이라 notes.jsonl · asks.md 결과 줄이 같다. 「안 함」(1.0.39)은 이유를 text 에 — 완료처럼 닫히고 결과 줄 「안 함: 이유」. `images`(1.0.39)는 `["전=/abs/a.png", {"path": "/abs/b.png", "tag": "후"}]` 처럼 PNG · JPEG 4장 · 장당 5MB 까지 — 기록 판 답 상자에 썸네일 |
| `kokbar_watch` | (1.0.39) 새 문의를 기다렸다 돌려준다 — `timeout_s`(기본 300 · 최대 3600) · `window_ms`(기본 1500, 첫 건 뒤 이만큼 더 모음) · `source`. 이미 돌려준 문의는 다시 주지 않는다. 기다리는 중에 클라이언트가 취소(`notifications/cancelled` · Esc)하면 읽음을 남기지 않고 답 없이 끝난다 — 다음 watch 가 그 문의를 받는다(되돌리는 것은 그 watch 가 새로 찍은 읽음뿐 — 그사이 다른 쪽이 읽었으면 그대로). 입력(stdin)이 이미 닫힌 뒤 차례가 오면 기다리지 않고 지금 것만 답하고 읽음은 남기지 않는다. 훅 없는 세션이 「문의 오면 받기」 를 돌 때 |

`--also 이름=문의폴더[:답폴더]` 로 섞은 기록은 읽기만 한다 — `kokbar_reply` 는 거절, 그쪽 `reads.json` 도 안 쓴다.

## Claude Code

```bash
# 1. MCP 서버 붙이기
claude mcp add kokbar -- <forge 폴더>/kokbar/bin/kokbar mcp --dir <기록 폴더>
```

훅 — 프롬프트를 보낼 때마다 아직 안 가져간 문의(최대 5건, 한 id 는 한 번만)를 세션에 알린다. 프로젝트 `.claude/settings.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      { "hooks": [ { "type": "command",
        "command": "python3 <forge 폴더>/kokbar/server/hooks/claude_prompt_asks.py --dir <기록 폴더>" } ] }
    ]
  }
}
```

훅은 실패해도 종료 코드 0 이다 (입력을 막지 않는다). 알린 id 는 `<기록 폴더>/.hook-told.json`.

## Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.kokbar]
command = "<forge 폴더>/kokbar/bin/kokbar"
args = ["mcp", "--dir", "<기록 폴더>"]
```

## 시험

`python3 -B -m unittest discover -s tests/server -p 'test_mcp.py'`
