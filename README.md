# kokbar · Atelier · kokjip

[![CI](https://github.com/csh-caplanet/kokbar/actions/workflows/ci.yml/badge.svg)](https://github.com/csh-caplanet/kokbar/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](#install)

**Point at the spot on a web page, add a picture, write one line — the request lands where it gets fixed.**

> 한국어: [README.ko.md](README.ko.md) · For AI coding agents: [AGENTS.md](AGENTS.md) · [llms.txt](llms.txt)

<!-- Demo GIF goes here (10 s: point · paste · type → the answer shows in the bar). Uncomment when docs/demo.gif exists:
![kokbar demo](docs/demo.gif)
-->

## Install

One line each, no dependencies ([uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/)):

```sh
uvx --from "git+https://github.com/csh-caplanet/kokbar#subdirectory=kokbar" kokbar version
pipx install "git+https://github.com/csh-caplanet/kokbar#subdirectory=kokjip"       # command: kokjip
```

Pin a release with `@kokbar-v1.0.17` or `@kokjip-v0.1.0` before `#subdirectory`. Or clone and run `<tool>/bin/<tool>` — nothing to install.

**Atelier has no package to install.** Clone this repo and run `bin/kb` (Python 3.11+, standard library only): `git clone https://github.com/csh-caplanet/kokbar && cd <your project> && <clone>/bin/kb init --project <name> --origin <your dev page origin>`, then `<clone>/bin/kb serve`.

- **macOS and Linux** are supported. **Windows: use WSL2** — run the tools and your app inside WSL and open `http://localhost:<port>` in the Windows browser.
- **Browser-based Codespaces / Gitpod are not supported** (the page is not on `localhost`); connect from desktop VS Code with port forwarding instead.

```mermaid
flowchart LR
  subgraph DEV["You, on localhost"]
    KB["kokbar<br/>bar on your dev app"]
  end
  subgraph CLIENT["Client, on staging / production"]
    KJ["kokjip<br/>pin · question · picture"]
  end
  KB -->|"127.0.0.1 receiver"| AI["AI session<br/>Claude Code · Codex (MCP)"]
  KJ -->|"your relay server"| OUT["GitHub issue · Slack · Mail · Webhook"]
  KJ --> AT
  KB --> AT["Atelier<br/>board: bundles · dates · my to-do · history · preview"]
  AT -->|"send to session"| AI
  AI -->|"kokbar say / MCP reply"| KB
```

| Tool | Who uses it | Where it runs | What it does |
|---|---|---|---|
| [**kokbar**](kokbar/) | you and your AI | local dev only (`localhost`, `*.test`) | Point at an element, paste a screenshot, type — it reaches your Claude Code / Codex session; replies show in the bar |
| [**kokjip**](kokjip/) (콕짚) | your clients | staging and production | Client pins the spot and asks; you get selector, position, viewport, picture in GitHub / Slack / mail / webhook / Atelier / kokbar |
| [**Atelier**](atelier/) | the team | local | Board of cards from kokbar, kokjip and GitHub issues: by bundle or date, my to-do, done history, live preview, exact location |

## Fastest start: let your AI do it

Give your AI coding assistant this repository and say what you want:

```text
Apply kokbar to this app: https://github.com/csh-caplanet/kokbar
```

```text
Add kokjip to our staging site so clients can send feedback to GitHub issues: https://github.com/csh-caplanet/kokbar
```

The assistant reads [AGENTS.md](AGENTS.md), detects your stack (HTML, React, Next.js, Vue, Nuxt, SvelteKit, Astro, Angular, Remix, Laravel, Django, Flask, Rails, Express, WordPress, Spring, ASP.NET, Go, PHP), inserts one guarded line, and tells you the one command to run.

## Doing it by hand

| Tool | 3 steps |
|---|---|
| kokbar | `kokbar/bin/kokbar snippet html` (paste the printed block into your dev page) → `kokbar/bin/kokbar serve` → open your dev page |
| kokjip | `kokjip/bin/kokjip init` → set `origins`, `send_to`, secrets in env → `kokjip serve` behind HTTPS, add the `<script>` line |
| Atelier | in your project folder: `<clone>/bin/kb init --project <name> --origin <your dev page origin>` → set `[atelier] source` in `.devtools/config.toml` → `<clone>/bin/kb serve` → open the printed `READY http://127.0.0.1:<port>` |

Each folder's README has details.

## Principles

- **Nothing to install.** Python standard library and plain JavaScript. No npm, no CDN, no account.
- **Local by default.** kokbar and Atelier bind `127.0.0.1` and check `Host` / `Origin` / token. kokjip keeps every secret on your server; the page only gets a public key bound to allowed origins.
- **Files are the record.** Requests, replies and cards are plain files (`asks.md`, `reports.jsonl`, SQLite/JSONL) in your project.
- **AI-ready.** `AGENTS.md`, `CLAUDE.md`, `llms.txt`, a Claude Code plugin (`/plugin marketplace add csh-caplanet/kokbar`), and an MCP endpoint on the kokbar receiver.

## License

MIT — see [LICENSE](LICENSE).
