# Changelog — kokjip

All notable changes to kokjip. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org/). Release tags are `kokjip-v<version>`.

## [Unreleased]

## [0.1.0] — 2026-11-11 — first public release

### Added
- Widget `kokjip.js`: the client picks a spot, writes a line, adds a picture and sends — selector, position, scroll, viewport, URL and browser come along.
- Relay `kokjip serve` (Python standard library): writes every report to `reports.jsonl` first, then delivers through a retrying queue.
- Destinations: GitHub issue, Slack, mail, webhook, Atelier board, file, kokbar (local AI session).
- `/inbox` for the team (token), signed picture links.
- `kokjip init`, `doctor`, `test-send`, `snippet <stack>` with recipes in `docs/recipes/`.
- Self-hosting guide (systemd, Docker, nginx, Caddy, same-host prefix) and a Docker / Caddy compose example in `deploy/`.

### Security
- Listens on `127.0.0.1` unless `allow_public_bind = true`; meant to sit behind an HTTPS reverse proxy.
- Secrets only in environment variables; the page gets a public key bound to allowed origins.
- Read and body time limits, connection caps per IP, rate limits on the inbox token.
- Secret-looking query parameters in the page URL are masked before storing.
- Reports reaching the local AI session are marked as untrusted outside text.

[Unreleased]: https://github.com/csh-caplanet/kokbar/compare/kokjip-v0.1.0...HEAD
[0.1.0]: https://github.com/csh-caplanet/kokbar/releases/tag/kokjip-v0.1.0
