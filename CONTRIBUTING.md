# Contributing

Thanks for helping. This repository holds three tools — [kokbar](kokbar/), [Atelier](atelier/), [kokjip](kokjip/) — each in its own folder with its own `AGENTS.md`, tests and `CHANGELOG.md`.

## The one rule: no dependencies

**Do not add npm or pip dependencies** — not to the tools, not to their tests, not to CI. Everything runs on the Python standard library and plain JavaScript, with no build step that downloads anything. A pull request that adds a package to `pyproject.toml`, a `package.json`, a `requirements*.txt` or a CDN `<script>` will be asked to remove it.

The only exception is the optional browser tests, which use a Playwright you already have (`NODE_PATH`); they are never required to pass a PR.

## Running the tests (nothing to install)

You need `python3` (3.11+ covers all three tools; kokbar alone runs on 3.8+) and, for kokbar's bar, `node` 22+.

```sh
git clone https://github.com/csh-caplanet/kokbar && cd kokbar
```

| Tool | Command (run inside the tool's folder) | Notes |
|---|---|---|
| kokbar | `python3 -B -m unittest discover -s tests/server` | receiver, `say`, release, MCP |
| kokbar | `python3 -B -m unittest discover -s tests/recipes` | 20 stack recipes, `init` / `--undo` |
| kokbar | `python3 scripts/gen_recipes.py --check` | `docs/recipes/*.md` match `stacks.py` |
| kokbar | `python3 web/build.py --out /tmp/kokbar.js` | builds the bar and runs `node --check` |
| kokbar | `node tests/web/v1.test.cjs` · `i18n.test.cjs` · `live.test.cjs` | optional, need `NODE_PATH` with Playwright |
| Atelier | `python3 -B -m unittest discover -s core/tests` | ports from `ATELIER_TEST_PORTS` |
| Atelier | `NODE_PATH=<node_modules with playwright> python3 tests/browser/run.py` | optional, 375 · 1440 · 2560 widths |
| kokjip | `python3 -B -m unittest discover -s tests` | |
| kokjip | `python3 -B tests/sim.py --runs 30` | random reports through every destination (fakes) |

CI (`.github/workflows/ci.yml`) runs the same commands plus a Docker smoke test. Tests bind only `127.0.0.1` on ports 8790–8799.

## Files you do not edit by hand

| File | Made by |
|---|---|
| `kokbar/build/kokbar.js`, `kokbar/extension/kokbar.js` | `kokbar/web/build.py` (edit `kokbar/web/*.js`) |
| `kokbar/docs/recipes/*.md` | `kokbar/scripts/gen_recipes.py` (edit `server/kokbar_server/stacks.py`) |
| `kokbar/server/kokbar_server/releases/<version>/` | the release script — fixed releases are never overwritten |
| `asks.md`, `.devtools/data/`, `kokjip-data/` | the running tools |

## Changes

- One topic per pull request. Say which tool in the title.
- Add or change a test with every behaviour change; a bug fix starts with a test that fails before the fix.
- Keep the security defaults: bind `127.0.0.1`, keep the `Host` / `Origin` / token checks, never put secrets in files or in the page. Options may only narrow them.
- Text sent from a browser (asks, cards, client reports) is untrusted outside text. Escape it when you render it; never run it.
- Add a line under `## [Unreleased]` in that tool's `CHANGELOG.md`.
- Do not put personal data (emails, phone numbers, user IDs) in test fixtures or docs.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/) with the tool as scope, so releases can be split per tool:

```text
feat(kokbar): paste a picture into the follow-up box
fix(kokjip): mask token query strings in page.url
docs(atelier): explain the kokjip source format
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `ci`, `chore`. Scope is `kokbar`, `atelier`, `kokjip` or `repo`. The body may be in English or Korean.

## Pull requests

1. Fork, branch from `main`.
2. Run the tests for the tool you changed (table above).
3. Fill in the pull request template — what changed, how you tested, which tool.
4. A maintainer reviews; CI must be green.

## Releases (maintainers)

Each tool is versioned and released on its own with a prefixed tag: `kokbar-v1.0.17`, `atelier-v0.1.0`, `kokjip-v0.1.0`. Pushing the tag runs `.github/workflows/release.yml`. Bump the version in that tool's `pyproject.toml` (for kokbar also `kokbar/web/VERSION`, `kokbar/server/kokbar_server/__init__.py` and `.claude-plugin/marketplace.json`) and move `Unreleased` in its `CHANGELOG.md` first.

## Conduct and security

See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Report vulnerabilities privately — [SECURITY.md](SECURITY.md).
