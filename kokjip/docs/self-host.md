# Self-hosting

The relay is one Python process (3.11+, standard library only). Keep it on `127.0.0.1` and put a reverse proxy with HTTPS in front.

```
browser ──https──> nginx / Caddy (feedback.example.com) ──http──> 127.0.0.1:8794 kokjip serve
```

## Files

```
/opt/kokjip/              # this repository (read-only for the service user)
/etc/kokjip/kokjip.toml   # config
/etc/kokjip/env           # secrets, 0600, owned by root
/var/lib/kokjip/          # data (reports.jsonl, events.jsonl, img/), owned by the service user
```

`kokjip.toml`:

```toml
[server]
host = "127.0.0.1"
port = 8794
public_url = "https://feedback.example.com"
data = "/var/lib/kokjip"
trust_proxy = true
```

`/etc/kokjip/env`:

```
KOKJIP_INBOX_TOKEN=<openssl rand -base64 33>
KOKJIP_SECRET=<openssl rand -base64 33>
KOKJIP_SLACK_WEBHOOK=https://hooks.slack.com/services/...
```

## systemd

`/etc/systemd/system/kokjip.service`:

```ini
[Unit]
Description=kokjip relay
After=network-online.target
Wants=network-online.target

[Service]
User=kokjip
Group=kokjip
EnvironmentFile=/etc/kokjip/env
Environment=KOKJIP_CONFIG=/etc/kokjip/kokjip.toml
ExecStart=/opt/kokjip/bin/kokjip serve
Restart=on-failure
KillSignal=SIGTERM
TimeoutStopSec=30
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/var/lib/kokjip
# for atelier / file destinations outside /var/lib/kokjip, add their folders here

[Install]
WantedBy=multi-user.target
```

```sh
sudo useradd --system --home /var/lib/kokjip --shell /usr/sbin/nologin kokjip
sudo install -d -o kokjip -g kokjip -m 700 /var/lib/kokjip
sudo systemctl daemon-reload && sudo systemctl enable --now kokjip
sudo -u kokjip env $(sudo cat /etc/kokjip/env | xargs) KOKJIP_CONFIG=/etc/kokjip/kokjip.toml /opt/kokjip/bin/kokjip doctor
journalctl -u kokjip -f
```

## Docker

[`Dockerfile`](../Dockerfile) uses only the official Python image (non-root user 10001, health check on `/health`).
Release tags also publish `ghcr.io/<owner>/kokjip:<version>`.

Inside a container the relay must listen on the container interface, so set `host = "0.0.0.0"` and `allow_public_bind = true`
in that config, and publish the port **only to the host's loopback**:

```sh
docker build -t kokjip /opt/kokjip
docker run -d --name kokjip --restart unless-stopped \
  -p 127.0.0.1:8794:8794 \
  -v /etc/kokjip/kokjip.toml:/config/kokjip.toml:ro -v /var/lib/kokjip:/data \
  --env-file /etc/kokjip/env kokjip
```

(set `data = "/data"` and `trusted_proxies = ["172.17.0.1"]` — the Docker bridge gateway — in that config.
The host folder must be writable by uid 10001: `sudo chown 10001 /var/lib/kokjip`.)

### Docker Compose with Caddy

[`deploy/compose.yaml`](../deploy/compose.yaml) runs kokjip and Caddy (automatic HTTPS) together. Only Caddy publishes
80 / 443; kokjip sits on a private network with Caddy at a fixed address (`trusted_proxies = ["172.30.94.2"]`) and is
published only to `127.0.0.1:8794` on the host. Secrets go in `deploy/kokjip.env` (copy `kokjip.env.example`, `chmod 600`).
The steps are at the top of the compose file.

## nginx

```nginx
server {
    listen 443 ssl http2;
    server_name feedback.example.com;
    # ssl_certificate ... (certbot)

    client_max_body_size 20m;          # a bit above [limits] max_body_mb

    location / {
        proxy_pass http://127.0.0.1:8794;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }
    # optional: only your office may open the inbox
    # location /inbox { allow 203.0.113.0/24; deny all; proxy_pass http://127.0.0.1:8794; proxy_set_header Host $host; }
}
```

## Caddy

```
feedback.example.com {
    request_body {
        max_size 20MB
    }
    reverse_proxy 127.0.0.1:8794
}
```

Caddy sets `X-Forwarded-For` and keeps `Host`.

## Same host as the site

You can also serve the relay under the site's own domain, e.g. `https://shop.example.com/kokjip/` → proxy to `127.0.0.1:8794/`
with the prefix stripped. Then set `public_url = "https://shop.example.com/kokjip"`, add `shop.example.com` to
`allowed_hosts`, set `trust_proxy = true`, and use `data-endpoint="https://shop.example.com/kokjip"`.
Open the inbox at `https://shop.example.com/kokjip/inbox` — it calls `kokjip/inbox/api/…` and `kokjip/i/…` relative to
itself, so the token and the pictures stay on the relay.

```nginx
location /kokjip/ {
    proxy_pass http://127.0.0.1:8794/;      # trailing slash strips /kokjip
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    client_max_body_size 20m;
}
```

## Windows

`bin/kokjip` is a shell script; on Windows run the module directly from the repository folder:

```bat
set PYTHONPATH=C:\kokjip
py -3 -P -m kokjip --config C:\kokjip-data\kokjip.toml serve
```

File locks use `msvcrt` there (`fcntl` on Linux / macOS, a lock directory elsewhere).

## Upgrades and backups

- Stop, replace `/opt/kokjip`, start. The data format is append-only JSON Lines; old lines stay readable.
- Back up `/var/lib/kokjip` (and keep `KOKJIP_SECRET` — it signs picture links already in issues and chats).
