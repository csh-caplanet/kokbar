# 콕바 붙이는 법

어디서든 순서는 같다.

1. 수신기를 켠다 — `kokbar serve <포트> --mode continuous --allow-origin <앱 주소> --dir <기록 폴더> --project <이름>`
   (앱 주소는 스킴 · 호스트 · 포트까지. `localhost` 와 `127.0.0.1` 로 둘 다 열면 둘 다 준다)
2. 앱 화면에 스크립트를 붙인다 — 아래 중 하나. 주소에 **버전 번호**를 박는다.
3. 막대는 **고정 허용 호스트**에서만 그려진다 — `localhost` · `127.0.0.1` · `::1` · `*.localhost` · `*.test`. 이 목록은 막대 쪽에 박혀 있고 **옵션(`data-hosts` 등)으로 넓힐 수 없다.** 그 밖(운영 · 개발서버 도메인)에서는 아무것도 안 한다. 그래도 운영 빌드에는 넣지 않는다.

`kokbar snippet [html|react|next] --port <포트> --project <이름>` 이 아래 토막을 값까지 채워 찍어 준다 — early.js 토막은 찍지 않으니 아래에서 직접 넣는다.

**예시의 판 번호는 한 판으로 맞춘다.** 막대(`kokbar.js`)와 `early.js` 를 같은 판으로 부른다 — early.js 를 넘겨받는 것 · React 19 코드 위치는 막대 1.0.30 이상에만 있다.

**SPA(React · Next · Svelte · Vue)는 먼저 받기 `early.js` 를 같이 붙인다 (1.0.30).** 막대는 앱이 뜬 뒤에 붙어서, 화면이 처음 뜰 때 난 실패 요청 · 콘솔 오류를 못 본다.
`early.js` 를 `<head>` 맨 앞(앱 스크립트보다 먼저, `defer` · `async` 없이)에 두면 그것을 모아 두었다가 막대가 뜰 때 넘긴다.
기준은 렌더 방식이 아니라 **실행 순서**다 — 막대(`defer`)보다 먼저 도는 스크립트가 요청을 내거나 오류를 낼 수 있으면 서버 렌더 화면에도 붙인다. 앱 스크립트가 모두 막대 뒤에 돌면(이번 시험의 서버 렌더 7개) 없어도 된다.
번호 없는 `/early.js` 도 있다 — `/kokbar.js` 처럼 수신기 `--version` 판을 내준다.

2026-11-23 스택 11개 시험(Flask 3.1 · Django 5.2 · Express 5 · Laravel 13 · Spring Boot 3.5 · .NET 10 · React 19 + Vite 8 · Next 16 · SvelteKit 3 · Vue 3)에서 아래 토막 그대로 붙여 이동 · 뒤로 · 새로고침 · 375 폭까지 통과했다.
`data-*` 속성 · `Kokbar.mount` 옵션의 전체 목록은 브라우저 쪽 문서(`web/`)가 정본이다.

<details>
<summary>HTML · 아무 서버 템플릿 — 스크립트 한 줄</summary>

```html
<script src="http://127.0.0.1:8790/v/1.0.34/kokbar.js"
        data-enabled="true" data-project="my-app" data-preset="generic" defer></script>
```

- 수신기 주소는 스크립트가 불린 출처(`http://127.0.0.1:8790`)에서 저절로 안다. 다르면 `data-ask-url="http://127.0.0.1:8790"`.
- 수신기가 꺼져도 막대가 떠야 하면 vendor 판을 앱이 직접 내준다:
  `kokbar vendor public/kokbar 1.0.34` → `<script src="/kokbar/1.0.34/kokbar.js" data-ask-url="http://127.0.0.1:8790" data-enabled="true" …>`.
  막대는 「끊김」 으로 뜨고 보내기는 클립보드로 대신한다.

</details>

<details>
<summary>React (Vite · CRA)</summary>

```jsx
import { useEffect } from 'react';

// 개발 중에만 붙인다 — 전역 window.Kokbar.mount 를 쓴다
export default function Kokbar() {
  useEffect(() => {
    if (!/^(localhost|127\.0\.0\.1|\[::1\]|.+\.localhost|.+\.test)$/.test(location.hostname)) return;
    let k, gone = false, s = document.querySelector('script[data-kokbar-loader]');
    const go = () => { if (!gone && window.Kokbar) k = window.Kokbar.mount({ askUrl: 'http://127.0.0.1:8790', project: 'my-app', preset: 'generic' }); };
    if (window.Kokbar) go();
    else {
      if (!s) { s = document.createElement('script'); s.src = 'http://127.0.0.1:8790/v/1.0.34/kokbar.js'; s.dataset.kokbarLoader = '1'; document.head.appendChild(s); }
      s.addEventListener('load', go, { once: true });
    }
    return () => {                 // StrictMode 두 번 부름 · HMR · 언마운트 — 늦게 끝난 load 가 막대를 다시 만들지 않게
      gone = true;
      if (s) s.removeEventListener('load', go);
      if (k) k.destroy();
    };
  }, []);
  return null;
}
```

`App` 맨 아래에 `{import.meta.env.DEV && <Kokbar />}`.
CRA(webpack) 면 먼저 받기는 `public/index.html` 의 `<head>` 맨 앞에 `<script src="http://127.0.0.1:8790/v/1.0.34/early.js"></script>` — 운영 빌드에서는 빼거나, early.js 가 허용 호스트(localhost 등) 밖에서는 아무것도 안 하니 남아도 해는 없다.
TypeScript 면 파일 맨 위에 `declare global { interface Window { Kokbar?: { mount(o: object): { destroy(): void } } } }` 를 두고 `window.Kokbar?.mount(…)` 로 부른다(아래 Next 토막과 같은 꼴).

먼저 받기 — `vite.config.ts` 에 개발 서버에서만 도는 플러그인 하나(Vue 도 같다):

```ts
import type { Plugin } from 'vite';

function kokbarEarly(): Plugin {
  return { name: 'kokbar-early', apply: 'serve',
    transformIndexHtml: () => [{ tag: 'script', attrs: { src: 'http://127.0.0.1:8790/v/1.0.34/early.js' }, injectTo: 'head-prepend' }] };
}
// plugins: [kokbarEarly(), react()]
```

코드 위치: React 19 는 `_debugSource` 가 없어 막대가 `_debugStack` + Vite 소스맵으로 `코드: src/components/OrderTable.tsx:16 (OrderTable)` 를 찾는다. 소스맵을 아직 못 받았으면 파일 이름만 쓴다.

</details>

<details>
<summary>Next.js (App Router)</summary>

`app/kokbar.tsx`:

```tsx
'use client';
import { useEffect } from 'react';

declare global { interface Window { Kokbar?: { mount(o: object): { destroy(): void } } } }

export default function Kokbar() {
  useEffect(() => {                       // 서버 렌더에서는 아무것도 안 한다
    if (!/^(localhost|127\.0\.0\.1|\[::1\]|.+\.localhost|.+\.test)$/.test(location.hostname)) return;
    let k: { destroy(): void } | undefined;
    let gone = false;
    const go = () => { if (!gone) k = window.Kokbar?.mount({ askUrl: 'http://127.0.0.1:8790', project: 'my-app', preset: 'generic' }); };
    let s = document.querySelector<HTMLScriptElement>('script[data-kokbar-loader]');
    if (window.Kokbar) go();
    else {
      if (!s) { s = document.createElement('script'); s.src = 'http://127.0.0.1:8790/v/1.0.34/kokbar.js'; s.dataset.kokbarLoader = '1'; document.head.appendChild(s); }
      s.addEventListener('load', go, { once: true });
    }
    return () => { gone = true; s?.removeEventListener('load', go); k?.destroy(); };
  }, []);
  return null;
}
```

`app/layout.tsx` 의 `<body>` 끝에 `{process.env.NODE_ENV === 'development' && <Kokbar />}`.
Pages Router 면 `_app.tsx` 에 같은 것.

먼저 받기 — 같은 `app/layout.tsx` 의 `<html>` 바로 안에(이미 `<head>` 가 있으면 새로 만들지 말고 그 `<head>` 맨 앞에 `<script>` 만):

```tsx
{process.env.NODE_ENV === 'development' && <head><script src="http://127.0.0.1:8790/v/1.0.34/early.js"></script></head>}
```

`next/script` 의 `strategy="beforeInteractive"` 도 되지만 이번 시험(Next 16)은 위 꼴로만 확인했다.

코드 위치: 서버 컴포넌트는 스택이 `.next` 서버 묶음을 가리켜 `코드: 컴포넌트 OrderTable`(이름만)으로 나온다. 클라이언트 컴포넌트는 소스맵이 있으면 파일:줄.

</details>

<details>
<summary>SvelteKit (Svelte 5)</summary>

`src/lib/kokbar.ts` — React 토막과 같은 몸통을 함수로:

```ts
declare global { interface Window { Kokbar?: { mount(o: object): { destroy(): void } } } }

export function attachKokbar(): () => void {
  if (!/^(localhost|127\.0\.0\.1|\[::1\]|.+\.localhost|.+\.test)$/.test(location.hostname)) return () => {};
  let k: { destroy(): void } | undefined;
  let gone = false;
  const go = () => { if (!gone) k = window.Kokbar?.mount({ askUrl: 'http://127.0.0.1:8790', project: 'my-app', preset: 'generic' }); };
  let s = document.querySelector<HTMLScriptElement>('script[data-kokbar-loader]');
  if (window.Kokbar) go();
  else {
    if (!s) { s = document.createElement('script'); s.src = 'http://127.0.0.1:8790/v/1.0.34/kokbar.js'; s.dataset.kokbarLoader = '1'; document.head.appendChild(s); }
    s.addEventListener('load', go, { once: true });
  }
  return () => { gone = true; s?.removeEventListener('load', go); k?.destroy(); };
}
```

`src/routes/+layout.svelte` — 서버 렌더에서는 `onMount` 가 돌지 않는다:

```svelte
<script lang="ts">
  import { onMount } from 'svelte';
  import { dev } from '$app/environment';
  import { attachKokbar } from '$lib/kokbar';
  onMount(() => (dev ? attachKokbar() : undefined));
</script>
```

먼저 받기 — `src/hooks.server.ts`:

```ts
import type { Handle } from '@sveltejs/kit';
import { dev } from '$app/environment';

const EARLY = '<script src="http://127.0.0.1:8790/v/1.0.34/early.js"></script>';
export const handle: Handle = ({ event, resolve }) =>
  resolve(event, { transformPageChunk: ({ html }) => (dev ? html.replace('<head>', '<head>' + EARLY) : html) });
```

`$app/environment` 이 없는 판이면 그 판의 개발 판정(`$app/env` 등)을 쓴다. 코드 위치는 `코드: src/lib/components/OrderTable.svelte:15`(Svelte 개발 빌드의 `__svelte_meta`).

</details>

<details>
<summary>Vue 3 (Vite)</summary>

`src/kokbar.ts` 는 위 SvelteKit 의 `attachKokbar` 와 같다. `src/main.ts` 맨 끝에:

```ts
if (import.meta.env.DEV) {
  const off = attachKokbar();
  import.meta.hot?.dispose(off);   // HMR 로 main 이 다시 돌 때 막대가 둘이 되지 않게
}
```

먼저 받기는 React 절의 `kokbarEarly()` 플러그인을 `plugins: [kokbarEarly(), vue()]` 로.
코드 위치는 `코드: src/components/OrderTable.vue (OrderTable)` — Vue 는 개발 빌드가 파일만 남겨 줄이 없다.

</details>

<details>
<summary>Python — Flask · Django · FastAPI 템플릿 + kokbar serve</summary>

수신기는 앱과 따로 띄운다 (앱 서버 안에 넣지 않는다):

```sh
kokbar serve 8790 --mode continuous --allow-origin http://127.0.0.1:5000 --allow-origin http://localhost:5000 \
    --dir ./.kokbar --project my-flask --version 1.0.34
```

템플릿에는 개발일 때만:

```jinja
{# Flask (Jinja2) — app.debug 일 때만. /kokbar.js(번호 없음)는 수신기 --version 판을 내준다 — 아래 설명 #}
{% if config.DEBUG %}
<script src="http://127.0.0.1:8790/kokbar.js" data-enabled="true" data-project="my-flask" defer></script>
{% endif %}
```

Django 의 `{% if debug %}` 는 **`settings.INTERNAL_IPS` 에 요청 주소가 있을 때만** 참이다. 빠지면 오류 없이 막대가 안 뜬다:

```python
# settings.py (개발)
DEBUG = True
INTERNAL_IPS = ['127.0.0.1']          # localhost 로 열면 '::1' 도
# TEMPLATES[0]['OPTIONS']['context_processors'] 에 'django.template.context_processors.debug' (startproject 기본에 있음)
```

```django
{# Django — settings.DEBUG 와 context_processors.debug 가 켜져 있을 때 #}
{% if debug %}
<script src="http://127.0.0.1:8790/v/1.0.34/kokbar.js" data-enabled="true" data-project="my-django" defer></script>
{% endif %}
```

```python
# FastAPI + Jinja2Templates — 템플릿에 dev 값을 넘긴다
templates.env.globals['kokbar_dev'] = os.getenv('ENV', 'dev') == 'dev'
# base.html: {% if kokbar_dev %}<script src="http://127.0.0.1:8790/v/1.0.34/kokbar.js" data-enabled="true" data-project="my-api" defer></script>{% endif %}
```

`/kokbar.js`(번호 없음)는 수신기의 `--version` 을 따른다 — 판을 올릴 때 수신기 한 곳만 바꾸면 된다. 수신기를 `--version` 없이 켜면 404 다.
번호를 박는 꼴(`/v/1.0.34/kokbar.js`)과 둘 중 하나를 골라 프로젝트 안에서는 하나로 맞춘다.

</details>

<details>
<summary>Node — Express + EJS</summary>

```js
// app.js — 개발일 때만 템플릿에 dev 값
app.locals.dev = process.env.NODE_ENV === 'development';
```

```ejs
<%# views/partials/foot.ejs — 레이아웃 </body> 앞 %>
<% if (dev) { %>
<script src="http://127.0.0.1:8790/v/1.0.34/kokbar.js" data-enabled="true" data-project="my-node" defer></script>
<% } %>
```

다른 템플릿(Pug · Handlebars · Nunjucks)도 같다 — 개발일 때만 위 `<script>` 한 줄. `NODE_ENV=development` 로 켜야 보인다.

</details>

<details>
<summary>Java — Spring Boot + Thymeleaf</summary>

```properties
# application.properties (기본 꺼짐)
kokbar.enabled=false
kokbar.url=http://127.0.0.1:8790
kokbar.version=1.0.34
kokbar.project=my-java
# application-dev.properties — spring.profiles.active=dev 일 때만
kokbar.enabled=true
```

```java
@ControllerAdvice
class KokbarAdvice {
    @Value("${kokbar.enabled:false}") boolean enabled;
    @Value("${kokbar.url:http://127.0.0.1:8790}") String url;
    @Value("${kokbar.version}") String version;
    @Value("${kokbar.project}") String project;
    @ModelAttribute("kokbarEnabled") boolean enabled() { return enabled; }
    @ModelAttribute("kokbarSrc") String src() { return url + "/v/" + version + "/kokbar.js"; }
    @ModelAttribute("kokbarProject") String project() { return project; }
}
```

```html
<!-- templates/fragments/kokbar.html — 레이아웃 </body> 앞에 th:replace="~{fragments/kokbar :: kokbar}" -->
<th:block th:fragment="kokbar" th:if="${kokbarEnabled}">
<script th:src="${kokbarSrc}" data-enabled="true" th:attr="data-project=${kokbarProject}" data-preset="generic" defer></script>
</th:block>
```

</details>

<details>
<summary>.NET — ASP.NET Core Razor Pages · MVC</summary>

```json
// appsettings.Development.json
"Kokbar": { "Url": "http://127.0.0.1:8790", "Version": "1.0.34", "Project": "my-dotnet" }
```

```cshtml
@* Pages/Shared/_Layout.cshtml — </body> 앞. @inject IConfiguration Config 를 맨 위에 *@
<environment include="Development">
<script src="@(Config["Kokbar:Url"])/v/@(Config["Kokbar:Version"])/kokbar.js"
        data-enabled="true" data-project="@Config["Kokbar:Project"]" data-preset="generic" defer></script>
</environment>
```

`.cshtml` 을 고친 뒤 화면에 바로 안 보이면 `dotnet watch` 로 켜거나 다시 빌드한다(런타임 컴파일을 안 켠 판).

</details>

<details>
<summary>그 밖 아무 서버 (PHP · Rails · Go · 정적 파일)</summary>

- 개발 환경일 때만 위의 `<script>` 한 줄을 레이아웃 맨 끝에 찍는다. 버전은 설정 값으로 읽어 박는다(예: Laravel `config('kokbar.version')`).
- 수신기가 꺼져도 막대가 떠야 하면 `kokbar vendor <공개 폴더>/kokbar <버전>` 으로 풀고(그 폴더는 git 에 넣지 않는다) 그 주소를 부른다.
  `kokbar doctor --vendor <공개 폴더>/kokbar` 가 손으로 고친 파일을 체크섬으로 잡는다.
- 화면 주소와 고칠 파일이 다른 앱(Blade · Jinja · EJS · Thymeleaf · Razor)은 개발 빌드에서 요소에 `data-source="resources/views/orders/index.blade.php:12"` 처럼 `파일:줄` 을 찍어 두면 막대가 짚은 곳에 `코드:` 줄로 싣는다(가까운 조상 10단계까지 본다). 운영 빌드에서는 찍지 않는다.
- 화면이 Content-Security-Policy 를 쓰면 `script-src` 에 `http://127.0.0.1:<포트>` 와 `connect-src` 에 같은 주소를 더한다.

</details>

<details>
<summary>업무 — 화면에 안 묶인 문의 (1.0.38)</summary>

- 「인스타로 들어온 주문이 추적되게」 처럼 백엔드 · 배치 · 연동에서 도는 일은 어디를 짚기 애매하다. 문의 칸 종류에서 **업무** 를 고른다 — 빈 칸이면 틀 `무엇: / 다 됐다는 기준: / 확인할 곳:` 이 들어간다(지우면 그대로 보낸다).
- 업무는 짚은 곳 · 선택한 글자 · 화면 상황 · 실패한 요청을 붙이지 않는다(짚어 둔 게 있으면 판에 「업무는 화면에 안 묶입니다 — 짚은 곳은 빼고 보냅니다」). 글 머리에 `업무:` 한 줄이 붙고, 화면 · 주소는 보낸 곳(기록 찾기용)으로만 남는다. 화면 표시(핀 · 이 화면 문의 목록)에는 들지 않는다.
- 진행은 기록 판 「업무」 탭 — 어느 화면에서 열어도 이 수신기의 업무 전부(이 메뉴 · 이 화면 거르기를 안 쓴다). 막대에는 열린 업무 수 칩 「업무 N」(768px 이하 화면에서는 숨김 — 기록 「업무」 탭으로).
- 받는 세션은 답 첫머리에 단계를 쓰면 줄에 막대로 보인다 — `kokbar say --ask <id> --kind 진행 "1/3 유입 로그 모으는 중"` → ▰▱▱ 1/3. 다 되면 `--kind 완료` 로 닫고 끝에 `확인할 곳: /orders?source=instagram` 한 줄을 두면 줄에 「확인할 곳 열기」 단추(같은 출처 경로 `/…` 만 — 다른 출처 · `javascript:` 는 글자로만). 세션 「완료」 는 막대가 한 번 알린다.
- 수신기가 1.0.37 이하면 「종류: 업무」 를 모르는 종류로 보고 글로 추정해 바꿔 적는다. 막대는 `업무:` 줄로 업무를 알아보지만 `/history?kind=업무` 거르기 · 종류 숫자는 수신기를 1.0.38 로 다시 켜야 맞는다.

</details>

<details>
<summary>연결 표시 · 업무 알림 · 안 함 · 답 사진 · 최근 동작 (1.0.39)</summary>

- 연결 표시는 최근 실제 왕복 근거로 — 보내기 · 기록 받기 · 확인이 수신기까지 다녀오면 초록, 끊기면 바로 빨간 「연결 끊김 · 다시 시도 중」(1 → 2 → 4 → 5초로 다시 확인). 같은 포트에 다른 프로젝트 수신기면 「다른 프로젝트」. 초록은 「수신기 연결됨」 이지 세션이 듣고 있다는 뜻이 아니다.
- 업무 완료 알림은 수신기가 정한다 — `GET /events`(업무 사건 피드). 막대는 seq 하나만 기억한다. 수신기가 1.0.38 이하면 404 라 막대는 1.0.38 판정으로 알린다. 규칙표 `docs/work-notify.md`.
- 세션 답 「안 함」 — 하지 않기로 한 일은 이유와 함께 닫는다: `kokbar say --ask <id> --kind "안 함" "운영 데이터라 손대지 않음"` (MCP `kokbar_reply` kind 「안 함」). 업무 알림은 「업무 안 함 — …」.
- 세션 답 사진 — `kokbar say --ask <id> --kind 완료 --img 전=before.png --img 후=after.png "고쳤습니다"`. PNG · JPEG, 4장 · 장당 5MB 까지, 수신기 기록 폴더 `asks/say-…` 에 저장. 막대 기록 판 답 상자에 썸네일(눌러 크게).
- 핀은 짚은 화면(주소 + 해시)에서만 — SPA 가 pushState · replaceState · popstate · 해시로 메뉴를 바꾸면 바로 걷고 다시 판정한다. 한 문의에 짚은 곳이 여럿이면 1-1 · 1-2.
- 모달 — 창(Bootstrap · Metronic · 포털 · showModal)이 열려 있으면 막대가 창 안으로 옮겨 가 짚기 · 글쓰기가 된다. 창이 바깥에 붙인 inert · aria-hidden 은 막대에서만 걷는다.
- 로그 판 — 문의 판 머리 「로그」: 콘솔 오류 · 경고 · 실패한 요청 · 스크립트 오류 · 콕바 연결 기록(종류마다 최근 200건, 민감값 가림), 「txt 내려받기」 · 「문의에 붙이기」.
- 최근 동작 — 문의에 그 직전 동작 20개(누름 · 보냄 · 주소 바뀜)를 「최근 동작:」 으로 붙인다. 태그 · role · aria-label 일부 · 경로만 싣고 입력 값 · 비밀번호 칸 · 글자 내용 · 쿼리 · 해시는 싣지 않는다. 업무에는 안 붙인다. 끄기: 태그 `data-actions="off"` 또는 `Kokbar.mount({ actions: false })`.
- 활동 기록 (1.0.43) — 누른 요소 · 이동 · 키 · 스크롤 횟수를 10초마다 수신기에 남기고 `http://127.0.0.1:<수신기 포트>/activity` 에서 많이 누른 요소 · 10분 활동량 · 낱건을 본다(막대 「로그」 판 「활동 기록 ↗」). 입력 값 · 친 글자 · 쿼리 값은 안 모은다. 기본 켬 — 끄기: 수신기 `--activity off`(또는 `[serve] activity = false`), 막대 하나만 `data-activity="off"`. 자세히는 [활동 기록](activity.md).
- 진단 기록 (1.0.46) — 문의가 어디까지 흘렀나 · 연결이 끊겼나 · 판이 어긋났나를 `<기록폴더>/trace/YYYY-MM-DD.jsonl` 에 남기고 `http://127.0.0.1:<수신기 포트>/trace` 에서 본다(문의별 흐름 · 24시간 띠 · 어긋남). 글 · 입력값 · 쿼리는 안 모은다. 허용 안 된 화면에서 온 요청은 「허용 안 된 화면에서 온 요청 n건 — kokbar.toml allow-origin 에 넣으세요」 로 보인다. 기본 켬 — 끄기: 수신기 `--trace off`(또는 `KOKBAR_TRACE` · `[serve] trace = false`), 보관 `--trace-keep N`(기본 14일). 터미널은 `kokbar trace`. 자세히는 [진단 기록](trace.md).

</details>

<details>
<summary>수신기 — Python 판 · Node 판 · 수신기 없을 때</summary>

- `bin/kokbar` 는 python3 → node 순으로 고른다. `KOKBAR_RUNTIME=python|node` 로 고정할 수 있다.
- Node 판을 1.0.31 이하에서 1.0.32 로 올릴 때는 그 기록 폴더의 Node 수신기 · `say` 를 모두 내리고 함께 바꾼다 — 옛 `.lock` 잠금과 새 `.gen` 잠금은 서로 막지 않는다. 수신기와 `say` 는 같은 `TMPDIR` 에서 돌린다(잠금 폴더가 그 아래). 잠금을 쥔 프로세스가 멈춰 있으면(Ctrl-Z 등) Node 수신기는 `KOKBAR_LOCK_TIMEOUT`(기본 120초) 동안 기다리다 오류를 낸다.
- Node 판에는 `serve` · `say` · `wait` · `read` · `snippet` · `version` 만 있다. `release` · `vendor` · `doctor` · `mcp` 는 Python 판에만 있어 Node 판에서는 「Python 판에만 있다」 를 찍고 1 로 끝난다 — 위의 vendor · doctor 안내는 python3 가 있어야 한다.
- **한 기록 폴더에는 한 판만 쓴다.** 수신기 · `say` · `wait` 를 같은 판으로 — Python 판은 flock, Node 판은 임시 폴더의 `kokbar-locks/<sha1>.gen` 세대 잠금(1.0.32)으로 잠가서 두 판을 섞어 동시에 쓰면 서로 막지 못한다. 한 컴퓨터에서는 `bin/kokbar` 가 늘 같은 판을 고르므로 `KOKBAR_RUNTIME` 을 명령마다 다르게 주지 않는 한 섞이지 않는다.
- 수신기가 없으면 막대의 「보내기」 가 복사로 바뀐다. 복사 글 맨 위에 「직접 붙여 넣은 콕바 문의 — 수신기를 거치지 않음 · say 답장 필요 없음」 한 줄이 붙는다 — 붙여 넣은 세션은 그 자리에서 처리하면 된다.

</details>

<details>
<summary>서버 로그 꼬리 (1.0.41)</summary>

문의를 받을 때 앱 서버 로그에서 **막대가 본 실패한 요청 시각 근처 줄**을 잘라 문의 폴더에 txt 로 남긴다. 세션은 문의 글의 `서버 로그:` 줄에 적힌 파일을 열면 된다.

```sh
# 1. 켜기 — 여러 번 줄 수 있다. 마지막 이름 칸의 * · ? 는 회전 파일 중 가장 늦게 바뀐 것
kokbar serve 8790 --mode continuous --allow-origin local --dir .kokbar --server-log storage/logs/laravel.log --server-log 'storage/logs/laravel-*.log'

# 2. 줄 수 (기본 80, 1~400)
kokbar serve 8790 --dir .kokbar --server-log storage/logs/laravel.log --server-log-lines 120
```

`kokbar.toml` 로는 `[serve]` 아래 `server_logs = ["storage/logs/laravel.log"]` · `server_log_lines = 80`, 환경 변수로는 `KOKBAR_SERVER_LOGS`(콤마) · `KOKBAR_SERVER_LOG_LINES`. Python 판 · Node 판이 같은 파일을 쓴다.

| 무엇 | 규칙 |
|---|---|
| 허용 폴더 | 프로젝트 폴더만 — `kokbar.toml` 이 있는 폴더(`--dir` 이 그 안일 때) → `--dir` 위로 처음 만나는 `.git` 의 폴더 → `--dir` 의 부모. 상대 경로는 이 폴더 기준 |
| 밖의 경로 | 읽지 않는다(심볼릭 링크로 나가도). 켤 때 stderr 한 줄 · `kokbar doctor` 에 `!!` · 문의에 「건너뜀 … 프로젝트 폴더 밖」 |
| 고르는 줄 | 막대가 보낸 실패 시각(`fails`)의 −60초 ~ +10초 줄. 시각 없는 줄(스택)은 앞 줄 시각을 따른다. 시각은 `2026-11-25 10:00:00` · `[25/Nov/2026:10:00:00` 꼴 |
| 대신 마지막 N줄 | 실패한 요청이 없을 때 · 그 시각 줄이 없을 때 · 시각을 못 읽을 때 — 고른 방법을 txt 의 구역 제목에 적는다 |
| 크기 | 파일 끝 256KB 만 읽고, 한 줄 2000자 · 한 파일 64KB 까지 |
| 가림 | 줄 전체 — 줄 어디든(부분 문자열 · 대소문자 무시) `token` · `secret` · `passw` · `pwd` · `auth` · `cookie` · `session` · `credential` · `signature` · `api/access/private key` · `remember_` · `-key:` · `비밀번호` · `비번` · `암호` · `패스워드` · `토큰` · `인증키` 머리가 있으면 그 줄을 「*** (비밀 이름이 있어 줄을 가림)」 으로. 값 없이 끝난 줄(`"password":` · `=> Array`) 다음의 더 깊은 들여쓰기 블록(최대 20줄)도. 그 밖 줄은 쿼리의 비밀 이름 값 · Bearer 토큰 · DSN 비밀번호(`scheme://사용자:비밀번호@호스트`) · 이메일(`%40` · `＠`) · 휴대전화(010 · +82 · 82 · `(010)` · `+82 (0)10`) · 주민등록번호(6-7) · 카드 번호(4-4-4-3 · 4-4-4-4 · 19자리 4-4-4-4-1~3 · 뒤 하이픈 · Amex 4-6-5, 묶음 사이 빈칸 · 탭 · 점 · 쉼표 · 밑줄 · 빗금 · 하이픈 1~3글자 · 섞여도) · 5자리 이상 이어진 숫자(막대와 같은 기준 — 회원 번호 · 주문 번호, 1.0.42. 진짜 시각(시 00~23 · 분 · 초 00~59 의 `HH:MM:SS` 뒤 `.` `,` `:`)의 9자리까지 소수 초 · 날짜 · 4자리까지 숫자(`took 1234 ms`) · 묶음 셋까지 버전은 남김. 네 자리 묶음 넷이 이어지면 버전이라도 카드 꼴로 가림). tokenizer 같은 낱말 줄도 가려진다(안전한 쪽) |
| 가림 한계 | 비밀 이름 없이 값만 있는 줄(이름이 다른 줄에 있고 들여쓰기 블록 밖)은 위 그 밖 줄 규칙만 걸린다. 이름 없는 값 토큰(sk_live · AKIA · JWT) · 전각 숫자 · 카드 구분자 `|` `:` · 계좌 번호는 가리지 않는다 |
| 이진 · 긴 줄 | NUL 이 있거나 제어 문자가 10% 넘으면 「이진 파일이라 건너뜀」. 끝 256KB 에 줄바꿈이 없으면 잘린 줄을 붙이고 「줄이 너무 김」 |
| 없는 파일 · 빈 파일 | 조용히 건너뛰고 문의에 `서버 로그 없음: <설정> 파일 없음` · `비어 있음(회전된 듯)` 한 줄 |
| 남는 곳 | `<--dir>/asks/<날짜시각>-<문의 id>-server-log.txt`. 막대 「!」 로 forge 에 보낸 문의에는 붙이지 않는다 |

문의 글 끝에는 `서버 로그: <txt 경로> (N줄 · laravel.log)[ · 건너뜀: …]` 한 줄이 붙는다. 화면이 보낸 글 안의 `서버 로그:` 줄은 한 칸 밀려(가짜 머리 막기) 이 줄로 읽히지 않는다.

</details>


<details>
<summary>짚지 말 곳 — data-kokbar-ignore (1.0.47)</summary>

앱 쪽 요소에 `data-kokbar-ignore` 속성을 달면(값은 상관없다 — 속성이 있으면 가림) 그 요소와 **그 아래 전부**를 콕바가 못 짚는다. React Grab 의 `data-react-grab-ignore` 와 같은 뜻이다.

```html
<div data-kokbar-ignore>고객 이름 · 토큰 · 관리자 도구 상자</div>
```

| 어디 | 가림 요소 안이면 |
|---|---|
| 짚는 중 마우스 올림 | 강조 상자가 없다(「짚을 수 없는 곳」). 눌러도 핀이 안 생기고 누름은 앱으로 그대로 간다 |
| 영역(끌기) | 가림 요소 위에서는 끌기를 시작하지 않는다. 가림 요소를 덮는 영역의 「안의 글자」 에는 그 자리가 `(가림)` 으로만 남는다 |
| 다른 곳을 짚은 문의 | 짚은 곳의 「글자」 · 구역 제목 · 칸 이름 · 표 머리글 중 가림 요소 안의 글은 `(가림)`. 열린 창 제목 · 지금 화면(제목 · 탭)도 같다 |
| 선택한 글자 | 선택이 가림 요소에 걸치면 그 자리만 `(가림)` |
| 최근 동작 | 가림 요소를 누른 줄은 `클릭 (가림)` — aria-label 도 안 남긴다 |
| 이미 있던 핀 다시 찾기 | 가림 요소는 후보에서 뺀다 |

막대 자신(`data-kokbar`)은 처음부터 짚기 · 글 모으기에서 빠진다.
**아직 안 되는 것(다음 판):** 화면 사진(캡처)은 이번 판에서 손대지 않았다 — 가림 요소가 사진에는 그대로 찍힐 수 있다. 캡처에서 가리는 것은 다음 판 후보.

</details>
