# Back to the client: status link, mail, reply, pins, feedback window

A client who sent a report can see what happened to it, without an account. Atelier decides the status;
kokjip only shows it, mails it and carries the client's answer back.
The contract on the Atelier side is in `../atelier/docs/card-format.md` 「Working with kokjip」.

```mermaid
flowchart LR
  W["widget"] -->|report| R["kokjip relay"]
  R -->|"reports.jsonl (file destination, format jsonl)"| A["Atelier board"]
  A -->|"public-status.jsonl<br/>(copied up, or kokjip status-import)"| R
  R -->|"mail on check / done<br/>(only if an e-mail was left)"| C["client"]
  C -->|"/s/<ticket> — 「still broken」 + a line"| R
  R -->|"{id, reply, reopen} line in reports.jsonl"| A
```

## 1 · Status link (on by default)

After sending, the widget shows the ticket and a link **See status · reply** — `https://<public_url>/s/<ticket>?e=<expiry>&s=<signature>`.

- The page shows the ticket, when it was sent, the **public status** — `받음 · 진행 중 · 확인 부탁 · 완료` /
  `Received · In progress · Please check · Done` — the history of those, and the client's own replies.
- It does **not** show the report text, the contact, pictures or who changed anything: the link can be forwarded.
- The link expires after `server.status_ttl_days` (180; 0 = never) → 410. A wrong signature → 404.
- `status_page = false` on a project turns the link, the page and the reply off.
- No script on the page; CSP `default-src 'none'`, `frame-ancestors 'none'`, `Referrer-Policy: same-origin` (the signed address never goes to another site).

## 2 · Status from Atelier

Atelier writes one line per public status change to `<data>/public-status.jsonl`:

```json
{"seq":41,"at":"2026-11-11T03:10:00Z","card":"kj-KJ-261111-7F3KQ","report":"KJ-261111-7F3KQ","bundle":"v1.4.2","public":"check","label":"확인 부탁"}
```

Get those lines to the relay in one of two ways:

| How | Set up |
|---|---|
| The relay reads a file | `server.public_status_file = "data/public-status.jsonl"` and copy Atelier's file there (rsync, CI). Checked every second |
| Push to the relay | `kokjip status-import public-status.jsonl [--relay https://feedback.example.com]` — uses the `/inbox` token, sends only rows after the relay's cursor |

`seq` is the cursor: rows at or below the last one read are skipped, so sending the whole file again is safe.
A row for an unknown ticket or an unknown status only moves the cursor. Raw API: `GET|POST /inbox/api/public-status` (token).

## 3 · Mail to the client

```toml
[[projects]]
notify = { dest = "email", on = ["check", "done"] }
```

- `dest` names an `email` destination; only its SMTP settings are used — the mail goes to the client, never to its `to` list.
- Sent only when the client left an e-mail, and only when the public status **changes** into a state in `on`.
- The mail holds the ticket, the new status and the status link. Not the report text.
- It goes through the same retry queue as everything else (`/inbox` shows it as `<dest>~notify~<seq>`).

## 4 · Client reply and 「still broken」

The status page has one box and two buttons: **아직 안 됨 — 다시 열기 / Still broken — reopen**, and **reply only**.

- The text is cleaned like a report (hidden text, mentions, e-mails, keys, phone numbers), up to 2000 characters;
  20 replies per ticket and 60 per address per hour.
- The relay writes the line Atelier reads into every `file` destination of that report with `format = "jsonl"`:
  `{"id":"KJ-…","reply":{"at":"…","text":"…","n":1},"reopen":true}` (`n` = which reply of that ticket). Atelier adds it to the card's thread and, with `reopen`,
  moves a done / waiting card back to new.
- With 「still broken」 the report's `/inbox` status goes back to `new`.
- The form only works from the status page itself (the `Origin` must be the relay).

## 5 · Pins drawn again

The status page links to the reported page with `#kokjip-pins=<ticket>.<expiry>.<signature>`. On that page the widget:

1. removes the fragment from the address at once,
2. fetches `/s/<ticket>/pins` (CORS for the project's origins only),
3. draws each pin where its element is now (selector + text fingerprint, the same search used while picking),
   or at the saved page position when the element is gone, with a bar to close them.

The pins link has **its own signature**: it can read pins but cannot open the status page or reply — any script on the
client's page can read the address, so it gets the weaker key. Atelier or support can call `kokjip.showPins(pins)` directly.

## 6 · Feedback window

```toml
[[projects]]
accept_from = 2026-11-01     # optional
accept_until = 2026-12-31    # the last day reports are taken (the relay's own date)
```

Outside the window the relay answers `403 {"reason":"closed","until":…}` (or `not-open`) and the widget says
「지금은 의견을 받는 기간이 아닙니다」 / "Feedback is not being collected right now". `kokjip doctor` warns 7 days before the end.
