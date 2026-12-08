# 콕바 올리기 — 프로젝트 세션 몫

`<대상>` = 막대가 복사해 준 안내의 「대상 버전」(없으면 `ls <forge 폴더>/kokbar/releases` 의 가장 높은 번호). 무엇이 바뀌었나는 `<forge 폴더>/kokbar/releases/<대상>/CHANGELOG.md`.
이 프로젝트 안에서만 한다 — 남의 수신기 · 폴더는 건드리지 않는다.

1. 이 프로젝트가 콕바 버전을 정하는 자리를 **전부** 찾는다 — 후보:
   - 설정 값: 예 관리자 앱의 `config/debug_tools.php` 의 `kokbar_version`, .env 의 `KOKBAR_VERSION`
   - 주소에 박은 번호: `<script src=".../v/<버전>/kokbar.js">` · `/kokbar/<버전>/kokbar.js` · `/kokbar/<버전>/early.js`
   - 번호 없는 `/kokbar.js` · `/early.js` 를 쓰면: 수신기의 고정 버전 — 켤 때 준 `--version`, 환경 변수 `KOKBAR_VERSION`, `kokbar.toml` 의 `[serve] version` 중 쓰는 것
   - 번호 없는 주소를 쓰는데 고정 버전을 어디에서도 못 찾으면(이미 /kokbar.js 가 404 일 수 있다) 버전을 지어 넣지 말고 csh 에게 알린다
   - vendor 판: 앱 공개 폴더 안에 `kokbar/<버전>/kokbar.js` 가 복사돼 있으면 vendor 판이다
2. vendor 판이면 새 판을 푼다(원본은 늘 `<forge 폴더>/kokbar/releases/<대상>`):
   `<forge 폴더>/kokbar/bin/kokbar vendor <공개 폴더>/kokbar <대상> --releases <forge 폴더>/kokbar/releases` → `<forge 폴더>/kokbar/bin/kokbar doctor --vendor <공개 폴더>/kokbar --releases <forge 폴더>/kokbar/releases` 로 체크섬 확인(`--releases` 를 늘 붙인다 — 환경 변수 · kokbar.toml 의 다른 경로를 따르지 않게)
   - vendor · doctor 는 Python 판에만 있다. `KOKBAR_RUNTIME=node` 를 쓰는 곳이면 이 두 명령 앞에만 `KOKBAR_RUNTIME=python` 을 붙인다. Python 3.11 이상을 쓸 수 없으면 csh 에게 알린다
   - 옛 버전 폴더는 지우지 않는다(되돌릴 때 씀). 풀린 폴더는 git 에 넣지 않는다
3. 1의 자리를 모두 <대상> 으로 바꾼다 — kokbar.js · early.js 둘 다 <대상>. 버전을 기대값으로 박은 시험(예: KokbarEarlyIncludeTest · LocalProposalTest)이 있으면 같이 고치고 실제로 돌린다
4. 수신기 — 다시 켜야 하는 때: ① 1의 고정 버전(--version · KOKBAR_VERSION · [serve] version)을 바꿨을 때 ② `/ping` 의 server 가 <대상> 보다 낮을 때(수신기 쪽 새 기능 — 예: 1.0.34 `GET /history?own=1`, 1.0.37 접수 번호 · 업데이트 요청 상태, 1.0.38 종류 「업무」 — 옛 수신기는 「종류: 업무」 를 글로 추정해 바꿔 적는다, 1.0.39 업무 사건 피드 `GET /events` · 답 종류 「안 함」 · `say --img` — 옛 수신기면 막대는 1.0.38 판정으로 알리고 「안 함」 · 사진은 수신기가 거절한다). 둘 다 아니면 다시 켜지 않아도 된다
   - 버전 · 주인 확인: `curl -fsS http://127.0.0.1:<포트>/ping` → JSON 의 `server`(버전) · `project`
   - 자기 수신기인지: 포트 대장(있으면 그 도구의 `who <포트>`)과 `ps` 의 실행 인자(--dir · --project)가 이 프로젝트 것일 때만. `/ping` 의 project 가 비어 있으면(예: 9999) `--dir` 이 이 프로젝트 폴더인지로 본다
   - `--also` 로 묶인 짝 수신기(예: 관리자 앱의 9999 · 8889)가 같은 프로젝트 것이면 같이 본다
   - 켜는 법: 이 프로젝트 문서 · 스크립트에 적힌 시작 명령으로, 같은 런타임 · 환경 변수 · 작업 폴더 · 인자(①이면 버전 값만 바꿈). `<forge 폴더>/kokbar/bin/kokbar serve …` 로 켜는 수신기는 같은 명령으로 다시 켜기만 하면 새 서버 코드가 뜬다. `releases/<옛 버전>/bin` 에서 켜는 곳이면 그 경로를 <대상> 으로 바꾼다
   - Node 판 수신기가 1.0.31 이하였으면 그 기록 폴더의 Node 수신기 · `say` 를 모두 내리고 함께 올린다(옛 `.lock` 과 새 `.gen` 잠금이 서로 막지 않는다 — docs/attach.md)
   - 그 PID 만 끈다 — 포트 번호로 끄지 않는다. 시작 명령을 모르거나 주인을 확인 못 하면 다시 켜지 말고 csh 에게 알린다
   - 다시 켠 뒤 `/ping` 으로 server · project 를 한 번 더 본다
5. 화면 확인:
   - 실제로 불러온 막대 · early 파일이 <대상> 인지 — 번호 있는 주소는 script src · 네트워크로, 번호 없는 `/kokbar.js` · `/early.js` 는 받은 파일을 `<forge 폴더>/kokbar/releases/<대상>/` 의 같은 파일과 대조(`curl -fsS http://127.0.0.1:<포트>/kokbar.js | shasum -a 256` 와 `releases/<대상>/SHA256SUMS`). `/ping` 의 server 는 수신기 버전일 뿐 내준 파일 버전이 아니다
   - 문의가 있는 화면이면: 핀 단추 숫자 · 핀을 눌렀을 때 「이어서 묻기」 칸에 포커스. 문의가 하나도 없으면 시험 문의를 하나 짚어 보내고 같은 것을 본 뒤 그 문의는 완료로 닫는다(`<forge 폴더>/kokbar/bin/kokbar say --dir <기록 폴더> --ask <id> --kind 완료 "시험 문의"`)
   - 1440 · 375 가로 넘침 없음(scrollWidth ≤ clientWidth)
   - 못 한 확인은 「미확인」 으로 적는다
   - 1.0.38 부터(업무): 문의 칸 종류에 「업무」 가 보이는지, 업무로 시험 문의 하나를 보내 기록 「업무」 탭 · 막대 칩 「업무 1」 이 뜨는지 본 뒤 그 문의는 완료로 닫는다. 이 프로젝트 세션 안내(CLAUDE.md · AGENTS.md 등 콕바 답하는 법이 적힌 곳)에 「업무 답은 첫머리에 단계 `1/3` · 완료 끝에 `확인할 곳: /경로`」 한 줄을 더한다 — docs/attach.md 「업무」
   - 1.0.39 부터: 수신기 `curl -fsS -H 'Origin: <앱 주소>' 'http://127.0.0.1:<포트>/events'` 가 `{"ok":true,"epoch":…}` 인지(404 면 수신기가 옛 판). 막대 배지 위에 마우스를 올려 「수신기 연결됨」 인지. 세션 안내에 「하지 않을 일은 `--kind "안 함" "이유"` 로 닫는다 · 고친 화면은 `--img 전=… --img 후=…` 로 붙일 수 있다」 한 줄을 더한다 — docs/attach.md 「1.0.39」. 문의에 「최근 동작:」 이 붙는 것이 싫은 프로젝트는 태그에 `data-actions="off"`
6. 되돌리기: 1의 자리를 예전 버전 값으로 되돌리면 된다(vendor 옛 폴더 · releases/<옛 버전> 은 그대로 있다). 수신기를 바꿨으면 같은 방법으로 다시 켠다
7. git 커밋은 하지 않는다(csh 가 요청할 때만). 끝나면 바꾼 자리 목록 · 수신기 재시작 여부 · 확인 결과를 짧게 csh 에게 알린다

막히면 csh 에게 알리거나 forge 세션에 콕바 「!」 문의로 남긴다.
