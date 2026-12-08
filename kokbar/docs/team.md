# 사람 팀 운영

콕바는 AI 세션이 없어도 쓴다. 받는 사람이 이 컴퓨터에서 수신기를 켜 두고 `/inbox` 를 열어 둔다.

<details>
<summary>1. 수신기를 계속 켜 둔다</summary>

```sh
kokbar serve 8790 --mode continuous --allow-origin http://localhost:3000 --dir ~/kokbar/my-app --project my-app --version 1.0.0
```

`--mode continuous` 가 없으면 한 건 받고 꺼진다(세션용). 자주 쓰면 값을 프로젝트 맨 위 `kokbar.toml` 에 적고 `kokbar serve` 만 친다.

</details>

<details>
<summary>2. 받은 문의 보기 · 답하기 — /inbox</summary>

- 브라우저로 `http://127.0.0.1:8790/inbox` 를 연다. 이 컴퓨터에서만 열린다.
- 문의 한 건이 접힌 줄 하나다. 누르면 화면 · 주소 · 짚은 곳 · 사진 · 지금까지의 답이 펼쳐진다. 5초마다 새로 읽는다.
- 아래 칸에 적고
  - 「답 남기기」 — 막대의 채팅에 뜬다. 처리 상태는 그대로.
  - 「되묻기」 — 채팅에 뜨고 기록에 `결과:` 로 남는다. 아직 처리 전.
  - 「완료」 — 채팅에 뜨고 그 문의를 `[x]` 로 닫는다.
- `--also` 로 섞어 보는 다른 수신기의 문의는 읽기만 된다.

</details>

<details>
<summary>3. 터미널에서 답하기 — say</summary>

```sh
kokbar say "로그인 단추 색 바꿨다 → src/login.css" --ask 1a2b3c4d5e6f --kind 완료 --dir ~/kokbar/my-app
kokbar say "어느 화면 말인가요?" --ask 1a2b3c4d5e6f --kind 질문 --dir ~/kokbar/my-app
```

문의 id 는 `/inbox` 의 줄 끝 · 수신기 출력의 `ASK` 줄에 있다.

</details>

<details>
<summary>4. 새 문의가 오면 알림 받기 — --on-ask</summary>

```sh
# 다른 프로그램에 넘기기 — 표준입력의 JSON 한 줄을 그대로
kokbar serve 8790 --mode continuous … --on-ask "tee -a ~/kokbar/incoming.jsonl"

# macOS 알림 — 작은 스크립트를 부른다
kokbar serve 8790 --mode continuous … --on-ask "python3 ~/kokbar/notify.py"
```

`~/kokbar/notify.py`:

```python
import json, subprocess, sys
a = json.load(sys.stdin)
first = next((l[3:].strip() for l in a['text'].splitlines() if l.startswith('요청:')), a['kind'])
subprocess.run(['osascript', '-e', 'on run argv', '-e', 'display notification (item 1 of argv) with title "콕바"', '-e', 'end run', first[:80]])
```

명령은 문의를 다 기록한 뒤 띄우고 기다리지 않는다. 실패해도 문의 받기는 그대로다.
바깥 서비스(메신저 웹훅 등)로 보내는 기능은 1.0 에 없다 — 필요하면 on-ask 명령이 직접 보낸다(그 명령의 책임).

</details>

<details>
<summary>5. 점검</summary>

```sh
kokbar doctor --port 8790                       # 수신기가 응답하나 · 릴리스 체크섬
kokbar doctor --vendor public/kokbar            # vendor 로 푼 파일을 누가 손댔나
```

</details>
