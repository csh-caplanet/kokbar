# Mail (SMTP)

Plain-text mail per report; pictures are attached (up to `attach_max_mb`, default 15 MB) and also linked.
`Reply-To` is the client's email when they gave one.

```toml
[destinations.email]
type = "email"
host = "smtp.example.com"
port = 587
tls = "starttls"           # starttls (587) | ssl (465) | none (only for a relay on localhost)
user = "kokjip@example.com"   # leave out for an open local relay
password_env = "KOKJIP_SMTP_PASSWORD"
from = "kokjip@example.com"
to = ["dev@example.com", "pm@example.com"]
# subject_prefix = "[kokjip]"
# attach_max_mb = 15
# include_contact = true
```

## Password

| Provider | Where | host / port |
|---|---|---|
| Google Workspace / Gmail | Google Account → **Security** → **2-Step Verification** → **App passwords** → create "kokjip" | `smtp.gmail.com` 587 starttls |
| Microsoft 365 | Admin center → **Users** → the mailbox → **Mail** → **Manage email apps** → **Authenticated SMTP** on | `smtp.office365.com` 587 starttls |
| Amazon SES | SES console → **SMTP settings** → **Create SMTP credentials** | `email-smtp.<region>.amazonaws.com` 587 starttls |
| Postfix on the same host | none | `127.0.0.1` 25, `tls = "none"`, no `user` |

`export KOKJIP_SMTP_PASSWORD=...` on the relay host.

## Test

```sh
kokjip test-send email       # sends one real mail to every address in `to`
```

## When it fails

| Error | Meaning | Retried? |
|---|---|---|
| `SMTP 535` | wrong user / password | no |
| `SMTP 550/553` | sender or recipient refused | no |
| `SMTP 421/45x`, network | server busy / greylisting | yes |
