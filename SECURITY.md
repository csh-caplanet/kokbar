# Security policy

All three tools handle text, screenshots and page details that people send from a browser, so security defaults are part of the design (loopback only, `Host` / `Origin` / token checks, secrets only on your server). Reports are welcome.

## Supported versions

| Tool | Supported | Notes |
|---|---|---|
| kokbar | latest `1.0.x` (now 1.0.17) | older 1.0.x releases get fixes only by upgrading |
| Atelier | latest `0.1.x` | |
| kokjip | latest `0.1.x` | runs on public sites — highest priority |

Only the latest release of each tool gets security fixes. Release tags are `kokbar-v*`, `atelier-v*`, `kokjip-v*`.

## Reporting a vulnerability

**Do not open a public issue.** Use GitHub private vulnerability reporting:

1. Go to the repository's **Security** tab → **Report a vulnerability**
   (direct link: <https://github.com/csh-caplanet/kokbar/security/advisories/new>).
2. Say which tool and version, how to reproduce, and what an attacker gains.
3. A proof of concept against `127.0.0.1` is enough. Do not test against sites you do not own.

What to expect:

| Step | Within |
|---|---|
| First reply | 3 business days |
| Confirmed or not, with a severity | 10 business days |
| Fix released for high / critical | 30 days after confirmation |

We credit reporters in the advisory and the tool's `CHANGELOG.md` unless you ask us not to.

## In scope

- kokbar receiver or Atelier hub reachable from another machine, or accepting requests without the `Host` / `Origin` / token checks
- the kokbar bar drawing outside `localhost`, `127.0.0.1`, `::1`, `*.localhost`, `*.test`
- kokjip leaking a secret (destination tokens, `KOKJIP_SECRET`, inbox token) to the page, a file or a destination
- stored XSS through ask text, card fields or kokjip reports (in the bar, `/inbox`, Atelier, or a destination)
- path traversal in picture / shot / file routes
- text from a client report being run as instructions by the AI integration (the docs mark it as untrusted outside text)

## Out of scope

- running a tool with defaults you changed on purpose (for example `allow_public_bind = true` or `--i-know-public` without a proxy)
- denial of service that needs local access
- missing hardening headers with no concrete attack

## Security notes per tool

- kokbar — [kokbar/README.md](kokbar/README.md), [kokbar/PRIVACY.md](kokbar/PRIVACY.md)
- Atelier — [atelier/README.md](atelier/README.md) (security defaults)
- kokjip — [kokjip/docs/security.md](kokjip/docs/security.md), [kokjip/docs/self-host.md](kokjip/docs/self-host.md)
