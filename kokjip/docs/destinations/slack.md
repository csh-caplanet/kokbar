# Slack

A message per report in one channel: header, the text, pins with selectors, page / viewport / browser / ticket fields, picture links, and a link to `/inbox`.

```toml
[destinations.slack]
type = "slack"
webhook_url_env = "KOKJIP_SLACK_WEBHOOK"
# image_blocks = false     # true = show pictures inline (Slack must be able to fetch public_url)
# include_contact = true
# modes = ["fix", "question"]
# lang = "ko"
```

Incoming webhooks cannot upload files; pictures are signed links to your relay (`server.public_url`).
`@channel`, `@here`, `<!here>` and `<@U…>` typed by a client are removed before sending.

## Webhook URL

https://api.slack.com/apps → **Create New App** → **From scratch**

```
App Name     kokjip
Workspace    <your workspace>
```

**Incoming Webhooks** → **Activate Incoming Webhooks** on → **Add New Webhook to Workspace** → pick the channel → **Allow** → copy **Webhook URL**.

`export KOKJIP_SLACK_WEBHOOK=https://hooks.slack.com/services/...` on the relay host. Never in `kokjip.toml` — the config refuses it.

## Test

```sh
kokjip test-send slack       # posts one real message to that channel
```

## When it fails

| Error | Meaning | Retried? |
|---|---|---|
| `HTTP 400 invalid_blocks` | a block too long (should not happen; report a bug) | no |
| `HTTP 403` / `404 no_service` | webhook removed or channel archived | no |
| `HTTP 429`, `5xx`, network | Slack busy | yes |
