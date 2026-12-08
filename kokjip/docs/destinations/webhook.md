# Webhook

`POST` JSON to your URL, signed with [Standard Webhooks](https://www.standardwebhooks.com/).
Use it for Jira, Linear, n8n, Zapier, your own service.

```toml
[destinations.webhook]
type = "webhook"
url_env = "KOKJIP_WEBHOOK_URL"        # or url = "https://..." if the URL has no secret in it
secret_env = "KOKJIP_WEBHOOK_SECRET"  # whsec_<base64>
images = "link"                        # link (signed URLs) | inline (data: URLs in the body)
# include_contact = true
```

## Body

```json
{"type": "report.created", "timestamp": "2026-11-11T02:10:00+09:00",
 "data": {"id": "KJ-261111-7F3KQ", "project": "shop", "mode": "fix", "message": "…",
          "pins": [{"n": 1, "note": "…", "selector": "#buy", "xpath": "/html[1]/body[1]/…", "rect": {"x":0,"y":0,"w":0,"h":0},
                    "page": {"x":0,"y":0}, "text": "…", "masked": false, "src": "", "dom": "…"}],
          "page": {"url": "…", "title": "…", "viewport": {"w": 1440, "h": 900}, "dpr": 2, "scroll": {"x": 0, "y": 600}, "browser": "Chrome 141"},
          "contact": {"name": "…", "email": "…"}, "images": ["https://feedback.example.com/i/2026-11/KJ-…-1.jpg?s=…"],
          "inbox_url": "https://feedback.example.com/inbox#KJ-…"}}
```

Headers: `webhook-id` (`<ticket>:<destination>`, the same on every retry — dedupe on it), `webhook-timestamp` (unix seconds),
`webhook-signature: v1,<base64 HMAC-SHA256(key, id + "." + timestamp + "." + body)>`. `key` is the base64 part after `whsec_`.

## Secret

```sh
python3 -c "import secrets,base64;print('whsec_'+base64.b64encode(secrets.token_bytes(32)).decode())"
```

Put the same value in `KOKJIP_WEBHOOK_SECRET` on the relay and in the receiver.

## Verify on the receiving side

```python
import base64, hashlib, hmac, time
def verify(secret, headers, body: bytes, tolerance=300):
    ts = headers["webhook-timestamp"]
    if abs(time.time() - int(ts)) > tolerance:
        return False
    key = base64.b64decode(secret.removeprefix("whsec_"))
    mac = hmac.new(key, f'{headers["webhook-id"]}.{ts}.'.encode() + body, hashlib.sha256).digest()
    want = "v1," + base64.b64encode(mac).decode()
    return any(hmac.compare_digest(want, s) for s in headers["webhook-signature"].split())
```

```js
// Node
const crypto = require('crypto');
function verify(secret, h, body /* Buffer */) {
  if (Math.abs(Date.now() / 1000 - Number(h['webhook-timestamp'])) > 300) return false;
  const key = Buffer.from(secret.replace(/^whsec_/, ''), 'base64');
  const want = 'v1,' + crypto.createHmac('sha256', key).update(`${h['webhook-id']}.${h['webhook-timestamp']}.`).update(body).digest('base64');
  return h['webhook-signature'].split(' ').some((s) => s.length === want.length && crypto.timingSafeEqual(Buffer.from(s), Buffer.from(want)));
}
```

Any 2xx is success. `5xx`, `408`, `425`, `429` and network errors are retried; other `4xx` are not.

## Test

```sh
kokjip test-send webhook
```
