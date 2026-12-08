# Security

kokjip puts a form on pages that clients — and anyone else who loads the page — can use. These are the defences and
what is left to you.

## Trust boundaries

| Party | Trusted with |
|---|---|
| Browser / widget | nothing secret. It knows the endpoint and the **public** key only |
| Relay (`kokjip serve`) | destination secrets (from env), stored reports and pictures |
| Destinations | what you route to them. GitHub issues may be public: client contact is left out by default |
| `/inbox` | everything, behind `KOKJIP_INBOX_TOKEN` |

## Network

- Binds `127.0.0.1` by default. Any other address needs `allow_public_bind = true` and prints a warning on start. Put nginx / Caddy with HTTPS in front (`self-host.md`).
- `Host` header must be the `public_url` host or loopback (421 otherwise) — blocks DNS rebinding and stray vhosts.
- Slow clients: every read on a connection (request line, headers, body) gives up after `read_timeout_s` (15 s), the request line and all headers must arrive within `header_deadline_s` (20 s, a watchdog closes the socket — a client that sends one byte every few seconds does not keep a thread), and the whole body must arrive within `body_deadline_s` (60 s) → 408. At most `max_connections` (64) connections at once and `max_connections_per_ip` (16) per client: per direct peer, and behind a `trusted_proxies` proxy per forwarded client address (counted once the headers are read); more get an immediate 503 instead of a waiting thread.
- Behind a proxy set `trust_proxy = true` (the template has the line; `doctor` warns when `public_url` is https and it is off); `X-Forwarded-For` is read only when the direct peer is in `trusted_proxies`, so a client cannot fake its IP for the rate limiter.

## Who may send

- Every report carries a public key; the key lists its `origins`. The relay answers CORS only for those origins and re-checks the `Origin` header on the POST (403 otherwise). No wildcard.
- A public key is not a secret. It stops other sites from embedding your widget against your relay; it does not stop a script that fakes the `Origin` header. That is why the limits below exist.
- Limits per IP + key (`per_minute` 6, `per_hour` 60) and per IP (`ip_per_minute` 20, checked before the body is read) → 429 with `Retry-After`. Refused requests do not count. IPv6 clients are counted per /64.
- Honeypot field `website`: a bot that fills it gets a normal-looking ticket and nothing is stored.
- Anonymous public pages: optional Cloudflare Turnstile — set `turnstile_secret_env` on the project and `data-turnstile="<site key>"` on the script tag. Off by default (it loads a third-party script).

## What the widget records on the page (the trail)

- From the moment `kokjip.js` runs: `console.error`, uncaught errors, unhandled promise rejections, failed `fetch` / XHR
  (method, path, status, time), clicks, `change` events and address changes — 30 of each, in memory only. Sent only with a report,
  and shown in the preview before sending.
- Never recorded: request or response bodies, headers, cookies, input values, text of masked fields (`input (가림)`).
- Cut in the page and again on the relay: emails (also `%40`) → `<email>`, phone numbers → `<phone>`, Korean resident numbers → `<rrn>`,
  JWTs → `<jwt>`, `Bearer …` → `<token>`, known key shapes (`sk_live_…`, `ghp_…`, `github_pat_…`, `AKIA…`, `xox?-…`, `AIza…`, `sk-…`, `whsec_…`) → `<secret>`,
  `token=` / `password:` / `api_key=` … values even without `?`, long digit runs, every query value (`?…`), numeric / hash / UUID path parts → `:id`,
  and path parts that are secrets → `:secret` (everything after `reset`, `magic`, `invite`, `verify`, `token`, … and any 16+ character letters-and-digits part).
- Text of masked (`data-kj-mask`) and excluded (`data-kj-exclude`) elements, and of anything inside them, is never in the trail,
  the pin label, the text fingerprint or the section heading — those come from a copy with the masked parts taken out.
- An object passed to `console.error` is sent as its key names only (`{name,addr}`), never its values.
- The widget wraps `fetch`, `XMLHttpRequest.open/send`, `console.error` and `history.pushState/replaceState` to see this;
  the relay's own requests are not recorded. Developer tools show the wrapper as the caller of `console.error`.
- The text can still be made by a visitor (an error message is page text), so issues show it in a fenced block marked untrusted.

## Input

- Body ≤ `max_body_mb` (16), ≤ `max_images` (10) pictures of ≤ `max_image_mb` (4) each, ≤ `max_pins` (20), message ≤ 5000 chars, notes ≤ 2000. Over → 413 (the body is drained so the client sees the code).
- Picture type is decided from the bytes (PNG, JPEG, GIF, WebP). SVG and anything else → 400. Pictures are served with `Content-Security-Policy: default-src 'none'` and `nosniff`.
- The page URL is rebuilt from its parts: `http(s)` only, no `user:password@`, the host must equal the sending origin (else it is dropped and `url_mismatch` set), path / query / fragment percent-encoded (no space, `< > | [ ] \` " { } ^ @` survive), and values of secret-looking query keys (`token`, `code`, `key`, `session`, `sig`, `state`, …) become `masked`, secret path parts become `:secret` and emails in the path `:email`, and a fragment holding `access_token=` / `code=` … is dropped. Referrer the same, without the origin rule.
- JSON must be strict: `NaN` / `Infinity` → 400, integers longer than 15 digits and numbers that overflow a float → 400; nothing non-finite is stored or sent. Control characters are dropped.
- Mentions are removed: `<!here>`, `<!channel>`, `<@U…>`, `<#C…>` and `@channel` / `@here` / `@everyone` / `@all`.
- Coding-agent mentions (`@claude`, `@codex`, `@copilot`, `@cursor`, `@openhands-agent`, `@devin`, `@gemini`, `@jules`, …)
  become `＠name` (full-width — still not a mention after an agent strips invisible characters), in titles too.
- Hidden text is removed before storing: closed HTML comments, a lone `<!--` (only the marker goes — the text after it stays visible), zero-width characters, direction overrides
  (U+202A–202E, U+2066–2069, U+061C), Unicode tag characters (U+E0000–E007F, "ASCII smuggling"), variation selectors,
  C1 controls. An agent reads what a reviewer cannot see — this is the first line against prompt injection.
- GitHub issues put the client's words last, in a code block under *Client text (untrusted)*; kokjip never sets a label
  that starts a coding agent and `assign_copilot` is off. See [ai-fix.md](ai-fix.md).
- Markdown destinations put the URL in `<…>` and escape `[ ] < > | * _ \``, and `@name` gets a zero-width break so nobody is pinged and no links or HTML are injected. Slack text escapes `& < >`.
- kokbar: the client text sits between two boundary lines that carry a fresh random nonce per report; a line in the client text
  that looks like a boundary (`----`, `====`, `───`, …) is quoted with `> ` so it cannot close the block early.
- Mail subject has no line breaks (no header injection); the library builds the message.

## Private data

In the browser, before anything is sent:

- Masked automatically: `type=password|email|tel`, `autocomplete` personal tokens (`name`, `email`, `tel*`, `street-address`, `address-*`, `postal-code`, `cc-*`, `bday*`, `username`, `*-password`, `one-time-code`, …), and fields whose name/id looks like password / card / CVC / IBAN / SSN / token.
- Masked by you: `data-kj-mask` (grey box), `data-kj-exclude` (left out of pictures, cannot be picked). `data-kokjip-mask` / `data-kokjip-exclude` also work.
- Form values are never sent. Pin text and the DOM excerpt come from a copy where masked parts are replaced.
- *Capture page* draws the page from a copy with masked parts blanked. *Exact picture* (screen share) paints grey boxes over masked areas on the canvas.
- The client sees a **preview** of the text and pictures before Send.
- Pasted / dropped pictures are the client's own files — they are shown in the preview but cannot be masked automatically.

On the relay: card-like numbers (13–19 digits passing Luhn) are replaced with `[masked]` in all text.

## Client status link

- `/s/<ticket>?e=&s=` is signed (HMAC of `status/<ticket>` + expiry, same key as picture links) and expires after
  `status_ttl_days` (180). It shows only the ticket, time, public status and the client's own replies — not the report,
  contact or pictures — so a forwarded link leaks little. CSP `default-src 'none'`, no script, `Referrer-Policy: same-origin` (the signed address never goes to another site).
- Replies: only from that page (`Origin` must be the relay), ≤ 2000 characters, cleaned like a report, 20 per ticket and 60 per
  address per hour. They reach Atelier as a reply line (outside text — same rules as the report).
- The pins link in the page address has its own signature (`pins/<ticket>`): read pins only. The widget removes it from the
  address at once.
- Client mail goes only to the address the client typed, only on a change into `notify.on`, and carries no report text.

## Storage

- `data/reports.jsonl` (source of truth) and `data/events.jsonl` are append-only; a short write is continued until the whole line is on disk. On start, an unterminated last line left by a crash is cut off (kept in `<file>.torn`) so the next record is not glued to it. A report records the destinations it was meant for; on start, every destination that has no delivery record for it is queued again (one missing destination does not wait for the others).
- `kokjip` runs with umask 077: `data/` and `data/img/` are `0700`, every file `0600`.
- Pictures live in `data/img/`. Links are `/i/<month>/<file>?e=<expiry>&s=<HMAC of path + expiry>`; a wrong signature (or an edited expiry) → 404, an expired link → 410. The key is `KOKJIP_SECRET`, or a random `data/secret` (0600). Rotating it breaks all links.
- Links sent to destinations expire after `image_ttl_days` (90; 0 = never). `/inbox` makes fresh 12-hour links on every authorised request, so the token holder can always see every picture. `Cache-Control` never outlives the link (no `immutable`).
- Links made before expiry existed (`?s=` only) are refused (→ 410) unless you set `accept_legacy_image_links = true` (default `false`).
- Ticket ids (`KJ-YYMMDD-XXXXX`, 32⁵ per day) are not secrets; they are not enough to read anything.
- Back up `data/`; delete old reports by editing the jsonl files while the relay is stopped.

## Inbox

- Off until `KOKJIP_INBOX_TOKEN` is set to **24+ characters** (shorter: stays off, `doctor` FAIL). `Authorization: Bearer` only (no cookies → no CSRF). Token compared in constant time; after 10 wrong tries in a minute from an IP, every request from it gets 429 **before** the token is looked at, so the right token cannot be confirmed by brute force.
- The page uses paths relative to where it is served, so behind a path prefix the token only goes to the relay.
- The page sends no requests to other hosts; CSP `default-src 'none'`, `frame-ancestors 'none'`, `X-Frame-Options: DENY`. The token is kept in `sessionStorage` for the tab.

## Secrets

- The config only names env vars (`*_env`). A value that looks like a token or a Slack webhook in the file is refused at load.
- `kokjip doctor` warns on short tokens, plain-http origins, mail without TLS to a remote host, GitHub with contact on, webhooks without a secret.

## Delivery

- A report is written to disk before the client gets a ticket. Each destination is tried on its own; one failing does not hold up others.
- Retries: 5xx / 408 / 425 / 429 / timeouts / connection errors, with backoff 5 s ×3 up to 1 h, 12 tries; `Retry-After` is honoured. Other 4xx and config errors stop at `failed` until **Retry** in `/inbox`.
- A graceful stop (SIGTERM / Ctrl-C) finishes sends in flight; a second signal during the stop is ignored.
- **Duplicates.** When a destination does the work but answers after our timeout (or the process is killed mid-send), the retry may deliver again:
  - GitHub: no duplicate — before every retry kokjip lists recent issues and looks for the `<!-- kokjip:<ticket> -->` marker in the body.
  - Webhook: the same `webhook-id` on every retry — receivers should dedupe on it.
  - File, Atelier: dedupe by ticket.
  - Slack, mail, kokbar: may show a report twice in that case (they have no idempotency key). Raise `timeout_s` for slow mail relays.
- Picture links in GitHub / Slack / mail work for `image_ttl_days`. Until then, if the repo or channel is public, the pictures are public too — use `images = "none"` there, or a shorter `image_ttl_days`.

## Reporting a vulnerability

Open a private security advisory on the repository, or mail the maintainers. Please do not file a public issue.
