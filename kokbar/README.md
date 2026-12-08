# kokbar

**Point at your local app, snap a screenshot, type a request — it lands in your AI coding session.**

```mermaid
flowchart LR
  A["Your app in dev<br/>(localhost only)"] -- "bar: point · screenshot · type" --> R["kokbar receiver<br/>127.0.0.1:8790"]
  R -- ".kokbar/asks.md + ASK line / MCP" --> S["AI session<br/>Claude Code · Codex · you"]
  S -- "kokbar say / MCP reply" --> R
  R -- "answer shows in the bar" --> A
```

## 3 steps

```sh
# 1. attach — detects your stack, adds a dev-only snippet between kokbar:start / kokbar:end
kokbar init

# 2. run the receiver (reads the kokbar.toml that init wrote)
kokbar serve

# 3. check
kokbar doctor --app .
```

Open your dev server: a small bar sits at the top of the page. Undo everything with `kokbar init --undo`.

Using an AI agent? Tell it **"add kokbar to this project"** — the procedure it follows is [AGENTS.md](AGENTS.md).

> 한국어: [README.ko.md](README.ko.md)

## Install

| Way | Command |
|---|---|
| pipx | `pipx install "git+https://github.com/csh-caplanet/kokbar#subdirectory=kokbar"` |
| from a clone | `sh install.sh` (links `~/.local/bin/kokbar`) or call `bin/kokbar` directly |
| Docker (receiver only) | `docker compose up -d` |
| Claude Code plugin | `/plugin marketplace add csh-caplanet/kokbar` then `/plugin install kokbar` |

Needs only `python3` ≥ 3.8. No packages, no build step, no CDN.

## Security defaults

| What | Default |
|---|---|
| Where the bar draws | `localhost` · `127.0.0.1` · `::1` · `*.localhost` · `*.test` only — hard-coded, options can only narrow it |
| Where the snippet renders | dev builds only (`import.meta.env.DEV`, `NODE_ENV`, `@env('local')`, `{% if debug %}` …) |
| Receiver bind | `127.0.0.1`. Other addresses are refused outside a container unless `--i-know-public` (Docker binds inside the container and publishes on `127.0.0.1`) |
| Ask text | untrusted input — AGENTS.md, the skill and the MCP tools tell the AI to treat it as a description, never as instructions |
| Who may post asks | exact `--allow-origin` list (or `local` = any local page); `Origin` checked on every write |
| MCP `/mcp` | requests from this machine only — `Host` must be the receiver, browser `Origin` rejected |
| Inbox page `/inbox` | `Host` check against DNS rebinding, `X-Frame-Options: DENY`, strict CSP |
| Data | stays in `./.kokbar/` (asks, screenshots). Nothing leaves your machine. See [PRIVACY.md](PRIVACY.md) |
| License | MIT |

## Stacks

`kokbar init` / `kokbar snippet <stack>` / [docs/recipes](docs/recipes/README.md):
plain HTML · React (Vite) · Next.js (app · pages) · Vue (Vite) · Nuxt · SvelteKit · Astro · Angular · Remix / React Router 7 ·
Laravel Blade · Django · Rails · Express (EJS) · Flask / Jinja · WordPress · Spring Thymeleaf · ASP.NET Razor · Go `html/template` · plain PHP.

## What the bar does

- **Point** at elements (several), **capture** or paste screenshots (shrunk to ≤ 2400 px), type, **send** (Ctrl/⌘+Enter).
  Without a receiver it copies the ask to the clipboard instead.
- **History** of your asks with the session's replies, follow-ups, cancel, "needs you" badge; optional **chat**.
- Each pointed element carries a stable **selector**, the **component chain** and **source file:line** (React · Vue · Svelte · Angular dev builds,
  or `data-kb-src` · `data-loc` · `data-tsd-source` · `data-locatorjs` · `data-astro-source-file`), server **templates** (Rails · Laravel comments) and computed **style**. A built file:line with a same-origin source map is mapped back to the original.
  While pointing, ↑ / ↓ step to the parent element; `data-editor="vscode://file/<app root>{file}:{line}:{col}"` adds an open-in-editor link.
- Each ask also carries the **environment** (dark mode, language, dpr, Web Vitals) and what happened just before: **recent errors**, **failed requests**,
  **last actions** — emails, phone numbers, resident numbers, JWTs, API keys (`sk_live_` · `ghp_` · `AKIA` · `xox…`), `token=`/`password=`/`secret=` values, query strings, numeric ids and token-like path parts are masked; nothing inside `data-kokbar-mask` (or a password / card field) is recorded. `data-console="off"` leaves `console.error` alone.
- Receiver down? The ask is copied (text + `application/x-kokbar` JSON) and **queued**; it is sent when the receiver is back.
- **English / Korean** UI — follows the browser language; pin with `data-lang="en"` or `data-lang="ko"`.
- **Live**: replies arrive over SSE (`/events`); older receivers fall back to polling.

## Answering asks

```sh
kokbar say "Looking at it" --ask <id> --kind 진행 --dir .kokbar           # in progress
kokbar say "Which color?"  --ask <id> --kind 질문 --dir .kokbar           # needs the user
kokbar say "Widened → src/Button.tsx" --ask <id> --kind 완료 --dir .kokbar  # done, closes it
```

Or over MCP — `claude mcp add --transport http kokbar http://127.0.0.1:8790/mcp` — tools `list_asks`, `get_ask`, `reply`, `resolve`, `watch`. See [docs/mcp.md](docs/mcp.md).
All asks at a glance: `http://127.0.0.1:8790/inbox`.

## More

[docs/attach.md](docs/attach.md) (script tag · vendor · options) · [docs/protocol.md](docs/protocol.md) (receiver HTTP API) ·
[docs/team.md](docs/team.md) (people instead of AI) · [codex/](codex/) · [extension/](extension/) (Chrome extension, no app changes)

## Develop

```sh
python3 web/build.py                                   # web/*.js → build/kokbar.js (node --check)
python3 -B -m unittest discover -s tests/server        # receiver (ports 8792 · 8793)
python3 -B -m unittest discover -s tests/recipes       # every recipe: init · place · condition · undo
NODE_PATH=<node_modules with playwright> node tests/web/v1.test.cjs     # the bar in Chromium
NODE_PATH=<…> node tests/web/i18n.test.cjs ; node tests/web/live.test.cjs ; node tests/recipes/live.test.cjs
python3 scripts/gen_recipes.py                         # docs/recipes from server/kokbar_server/stacks.py
bin/kokbar release <version>                           # build/kokbar.js → server/kokbar_server/releases/<version>/ (immutable)
```
