"""kokjip init | serve | test-send <dest> | doctor | snippet <stack> | status-import <file>"""
import argparse
import datetime as dt
import json
import urllib.request
import os
import secrets
import sys

from . import __version__, config, snippets

TEMPLATE = '''# kokjip.toml — secrets never go in this file. Name an environment variable (*_env) instead.

[server]
host = "127.0.0.1"          # keep loopback; put nginx / Caddy in front (docs/self-host.md)
port = 8794
public_url = ""             # e.g. "https://feedback.example.com" — used for image links in issues / chat / mail
data = "data"               # reports.jsonl (source of truth), events.jsonl, img/
# allow_public_bind = false # must be true to listen on 0.0.0.0
trust_proxy = false         # set true behind nginx / Caddy, or every client looks like 127.0.0.1 and shares one limit
trusted_proxies = ["127.0.0.1", "::1"]   # the proxy's address as kokjip sees it (Docker: the bridge gateway)
inbox_token_env = "KOKJIP_INBOX_TOKEN"   # /inbox needs this token, 24+ characters (shorter = inbox stays off)
secret_env = "KOKJIP_SECRET"             # signs image links; unset = random key in data/secret
image_ttl_days = 90                      # picture links in GitHub / Slack / mail stop working after this; 0 = never. /inbox always shows them
accept_legacy_image_links = false        # true only if issues made before kokjip 0.2 must keep their picture links
status_ttl_days = 180                    # the client's status link stops working after this; 0 = never
public_status_file = ""                  # Atelier's public-status.jsonl copied here is read every second ("" = off)

[limits]
max_body_mb = 16
max_images = 10
max_image_mb = 4
per_minute = 6              # per IP + key
per_hour = 60
ip_per_minute = 20

[retry]
base_s = 5                  # 5s, 15s, 45s, ... up to max_s
max_s = 3600
max_attempts = 12
timeout_s = 15

[[projects]]
name = "{project}"
key = "{key}"               # public — it is in the page; it only works from the origins below
origins = ["https://staging.example.com"]
send_to = ["inbox-file"]
# turnstile_secret_env = "KOKJIP_TURNSTILE_SECRET"   # optional, for anonymous public pages
# status_page = true          # the client gets a signed link (/s/<ticket>) to see the status and answer 「still broken」
# notify = {{ dest = "email", on = ["check", "done"] }}   # mail the client (only if they left an e-mail) — needs Atelier rows
# accept_until = 2026-12-31   # after this day the widget says feedback is closed (accept_from = first day)
# lang = "ko"                 # status page and client mail: "ko" | "en"

[destinations.inbox-file]
type = "file"
path = "data/reports.md"

# [destinations.github]
# type = "github"
# repo = "owner/name"
# token_env = "KOKJIP_GITHUB_TOKEN"     # fine-grained PAT, Issues: read and write (+ Contents if images = "commit")
# labels = ["kokjip"]                   # never an AI trigger label (ai-fix, claude, ...) — a person adds that, docs/ai-fix.md
# mode_labels = {{ fix = "bug", question = "question" }}
# images = "link"                       # "link" (signed kokjip URL, needs public_url) | "commit" (branch kokjip-assets) | "none"
# images_repo = "owner/name-pictures"   # with images = "commit": a pictures-only repo, so the token cannot touch code
# include_contact = false               # issues may be public — keep client contact out by default
# assign_copilot = false                # true = Copilot agent starts on every report with no person reading it first

# [destinations.slack]
# type = "slack"
# webhook_url_env = "KOKJIP_SLACK_WEBHOOK"
# image_blocks = false                  # true shows pictures inline (Slack must reach public_url)

# [destinations.email]
# type = "email"
# host = "smtp.example.com"
# port = 587
# tls = "starttls"                      # starttls | ssl | none (none only for localhost relays)
# user = "kokjip@example.com"
# password_env = "KOKJIP_SMTP_PASSWORD"
# from = "kokjip@example.com"
# to = ["dev@example.com"]

# [destinations.webhook]
# type = "webhook"
# url_env = "KOKJIP_WEBHOOK_URL"
# secret_env = "KOKJIP_WEBHOOK_SECRET"  # Standard Webhooks: whsec_<base64>
# images = "link"                       # link | inline

# [destinations.atelier]
# type = "atelier"
# path = "../.devtools/kokjip-cards.json"   # point Atelier [atelier] source at this file

# [destinations.kokbar]
# type = "kokbar"
# url = "http://127.0.0.1:9999"
# origin = "http://localhost:3000"      # one of the receiver's --allow-origin values
'''


def cmd_init(a):
    path = os.path.join(a.dir, 'kokjip.toml')
    if os.path.exists(path) and not a.force:
        print(f'{path} already exists (use --force to overwrite)', file=sys.stderr)
        return 1
    os.makedirs(os.path.join(a.dir, 'data'), exist_ok=True)
    key = 'pk_' + secrets.token_urlsafe(12).replace('-', 'x').replace('_', 'y')
    with open(path, 'w') as f:
        f.write(TEMPLATE.format(project=a.project, key=key))
    gi = os.path.join(a.dir, '.gitignore')
    lines = open(gi).read().splitlines() if os.path.exists(gi) else []
    if 'data/' not in lines:
        with open(gi, 'a') as f:
            f.write('data/\n')
    print(f'wrote {path}\npublic key: {key}\nnext: edit origins / send_to, then `kokjip doctor` and `kokjip serve`')
    return 0


def cmd_serve(a):
    cfg = config.load(a.config)
    if a.port:
        cfg.server['port'] = a.port
    from .server import serve
    serve(cfg)
    return 0


def sample_report(project='demo'):
    from .store import now_iso
    return {'id': 'KJ-TEST-' + secrets.token_hex(3).upper(), 'at': now_iso(), 'project': project, 'key': '', 'origin': '',
            'mode': 'fix', 'message': 'kokjip test-send: if you can read this, the destination works.',
            'pins': [{'n': 1, 'note': 'This button', 'selector': 'main > button.buy', 'path': 'main > button.buy', 'tag': 'button',
                      'label': '', 'text': 'Buy', 'masked': False, 'xpath': '', 'role': 'button', 'src': '', 'dom': '<button class="buy">Buy</button>',
                      'rect': {'x': 120, 'y': 340, 'w': 96, 'h': 40}, 'page': {'x': 120, 'y': 940}}],
            'page': {'url': 'https://staging.example.com/cart', 'title': 'Cart', 'referrer': '', 'lang': 'en', 'ua': 'kokjip-cli',
                     'browser': 'kokjip-cli', 'viewport': {'w': 1440, 'h': 900}, 'doc': {'w': 1440, 'h': 3000}, 'dpr': 2,
                     'scroll': {'x': 0, 'y': 600}, 'theme': 'light'},
            'contact': {'name': 'Test', 'email': 'test@example.com'}, 'images': [], 'widget': 'cli'}


def cmd_test_send(a):
    cfg = config.load(a.config)
    spec = cfg.destinations.get(a.dest)
    if not spec:
        print(f'no [destinations.{a.dest}] — have: {", ".join(cfg.destinations) or "(none)"}', file=sys.stderr)
        return 1
    from . import dests
    from .store import Store
    store = Store(cfg.data_dir, os.environ.get(cfg.server['secret_env'], '') if cfg.server['secret_env'] else '')
    spec = dict(spec)
    if spec['type'] in ('atelier', 'file'):
        spec['_path'] = cfg.resolve(spec.get('path', ''))
    ctx = dests.Ctx(sample_report(), store, cfg.base_url(), float(spec.get('timeout_s', cfg.retry['timeout_s'])),
                    ttl_s=float(cfg.server['image_ttl_days']) * 86400)
    try:
        res = dests.send(spec, ctx)
    except dests.DeliveryError as e:
        print(f'FAIL {a.dest}: {e} ({"would retry" if e.retry else "permanent"})')
        return 1
    print(f'OK {a.dest} {res or ""}')
    return 0


def doctor_lines(cfg):
    out = []
    add = lambda lvl, msg: out.append((lvl, msg))  # noqa: E731
    s = cfg.server
    add('OK', f'config {cfg.path}')
    if config.is_loopback(s['host']):
        add('OK', f"listens on {s['host']}:{s['port']} (loopback)")
    else:
        add('WARN', f"listens on {s['host']} — reachable from the network; prefer 127.0.0.1 + reverse proxy")
    if not s['public_url']:
        add('WARN', 'public_url is empty — image links will point at 127.0.0.1 and only work on this machine')
    elif not s['public_url'].startswith('https://'):
        add('WARN', 'public_url is not https')
    try:
        os.makedirs(cfg.data_dir, exist_ok=True)
        probe = os.path.join(cfg.data_dir, '.probe')
        open(probe, 'w').close()
        os.remove(probe)
        add('OK', f'data dir writable: {cfg.data_dir}')
    except OSError as e:
        add('FAIL', f'data dir not writable: {e}')
    if s['public_url'].startswith('https://') and not s['trust_proxy']:
        add('WARN', 'public_url is https (so a proxy is in front) but trust_proxy = false — every client will look like '
                    'the proxy and share one rate limit. Set trust_proxy = true and trusted_proxies to the proxy address')
    for env_key, what in ((s['inbox_token_env'], '/inbox token'), (s['secret_env'], 'image-link secret')):
        if env_key and not os.environ.get(env_key):
            add('WARN' if what == '/inbox token' else 'OK',
                f'{env_key} not set — ' + ('/inbox is off' if what == '/inbox token' else 'using data/secret'))
        elif env_key:
            v = os.environ[env_key]
            if len(v) >= 24:
                add('OK', f'{env_key} set')
            elif what == '/inbox token':
                add('FAIL', f'{env_key} is shorter than 24 characters — /inbox will stay off (openssl rand -base64 33)')
            else:
                add('WARN', f'{env_key} set but short (< 24 chars)')
    widget = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'widget', 'kokjip.js')
    add('OK' if os.path.exists(widget) else 'FAIL', f'widget {widget}')
    if not cfg.projects:
        add('FAIL', 'no [[projects]] — nothing can send')
    for p in cfg.projects:
        for o in p['origins']:
            if o.endswith('.example.com') or o.endswith('//example.com'):
                add('WARN', f"project {p['name']}: origin {o} is still the template placeholder — put your site address")
            if o.startswith('http://') and not any(h in o for h in ('localhost', '127.0.0.1')):
                add('WARN', f"project {p['name']}: origin {o} is plain http")
        if not p['send_to']:
            add('WARN', f"project {p['name']}: send_to is empty — reports stay in /inbox only")
        today = dt.date.today()
        if p.get('accept_until'):
            left = (dt.date.fromisoformat(p['accept_until']) - today).days
            if left < 0:
                add('WARN', f"project {p['name']}: accept_until {p['accept_until']} has passed — the widget answers 「closed」")
            elif left <= 7:
                add('WARN', f"project {p['name']}: feedback closes after {p['accept_until']} ({left} days left)")
            else:
                add('OK', f"project {p['name']}: feedback open until {p['accept_until']}")
        if p.get('accept_from') and dt.date.fromisoformat(p['accept_from']) > today:
            add('WARN', f"project {p['name']}: feedback opens on {p['accept_from']} — reports before that are refused")
        if p.get('notify'):
            if not p.get('status_page'):
                add('WARN', f"project {p['name']}: notify without status_page — the client mail has no link")
            add('OK', f"project {p['name']}: clients who left an e-mail get a mail on {', '.join(p['notify']['on'])} "
                      f"(via {p['notify']['dest']}; needs Atelier's public-status rows — server.public_status_file or "
                      f"`kokjip status-import`)")
        if p.get('status_page') and not s['public_url']:
            add('WARN', f"project {p['name']}: status links point at 127.0.0.1 until public_url is set")
    for name, d in cfg.destinations.items():
        for k in [k for k in d if k.endswith('_env')]:
            if not os.environ.get(d[k]):
                needed = not (d['type'] == 'webhook' and k in ('secret_env',)) and not (d['type'] == 'email' and not d.get('user'))
                add('FAIL' if needed and not (k == 'url_env' and d.get('url')) else 'WARN', f'{name}: env {d[k]} is empty')
        if d['type'] == 'email' and d.get('tls') == 'none' and d.get('host') not in ('127.0.0.1', 'localhost'):
            add('WARN', f'{name}: tls = "none" to a non-local host sends mail in clear text')
        if d['type'] == 'github' and d.get('include_contact'):
            add('WARN', f'{name}: include_contact = true — client name/email will be in the issue')
        if d['type'] == 'github':
            trig = [x for x in list(d.get('labels', [])) + list((d.get('mode_labels') or {}).values())
                    if str(x).lower() in config.AI_TRIGGER_LABELS]
            if trig:
                add('FAIL', f'{name}: label {", ".join(map(str, trig))} starts a coding agent — kokjip will not set it; '
                    'a person adds it after reading the issue (docs/ai-fix.md)')
            if d.get('assign_copilot'):
                add('WARN', f'{name}: assign_copilot = true — client text goes to the Copilot agent with no person reading it '
                    'first (prompt injection). Needs a user token (fine-grained PAT), not an app token. Preview feature')
        if d['type'] == 'github' and d.get('images', 'link') == 'link' and not s['public_url']:
            add('WARN', f'{name}: images = "link" needs public_url')
        if d['type'] == 'github' and d.get('images', 'link') in ('commit', 'upload') and not d.get('images_repo'):
            add('WARN', f'{name}: images = "{d.get("images")}" gives the relay token Contents: write on {d.get("repo")} — if the relay '
                'is broken into, code can be pushed. Set images_repo = "owner/<pictures-only repo>" or protect the default '
                'branch with a ruleset (docs/ai-fix.md)')
        if d['type'] == 'github' and d.get('images', 'link') in ('commit', 'upload'):
            add('OK', f'{name}: pictures are committed to {d.get("repo")}'
                + (f' branch {d.get("branch") or "kokjip-assets"}' if d.get('images') == 'commit' else '')
                + ' — on a PUBLIC repo anyone can see them, forever (git history)')
        elif d['type'] == 'github' and d.get('images', 'link') != 'none':
            ttl = float(s['image_ttl_days'])
            add('OK', f'{name}: pictures are linked from the issue ' + (f'for {ttl:g} days' if ttl else 'with no expiry') +
                f' — if {d.get("repo")} is PUBLIC, anyone with the issue can see them meanwhile; use images = "none" there')
        if d['type'] == 'webhook' and not d.get('secret_env'):
            add('WARN', f'{name}: no secret_env — receivers cannot verify the signature')
        if d['type'] in ('atelier', 'file'):
            folder = os.path.dirname(cfg.resolve(d.get('path', ''))) or '.'
            add('OK' if os.path.isdir(folder) else 'WARN', f'{name}: {cfg.resolve(d.get("path", ""))}'
                + ('' if os.path.isdir(folder) else ' (folder will be created)'))
        if d['type'] == 'kokbar' and not d.get('origin'):
            add('FAIL', f'{name}: origin is required')
    return out


def cmd_doctor(a):
    try:
        cfg = config.load(a.config)
    except config.ConfigError as e:
        print(f'FAIL {e}')
        return 1
    lines = doctor_lines(cfg)
    for lvl, msg in lines:
        print(f'{lvl:4} {msg}')
    return 1 if any(lvl == 'FAIL' for lvl, _ in lines) else 0


def cmd_snippet(a):
    try:
        stack, where, lang, code, undo = snippets.render(a.stack, a.endpoint, a.key, a.project, a.lang, a.mode)
    except KeyError:
        print(f'unknown stack {a.stack!r}. One of: {", ".join(snippets.STACKS)}', file=sys.stderr)
        return 1
    print(f'# {stack}: {where}\n')
    print(code)
    print(f'\n# undo: {undo}')
    return 0


def status_import(cfg, path, relay=None):
    """Send Atelier public-status rows (oss/atelier/docs/card-format.md) to a running relay: only rows after its cursor.
    → (imported, skipped, cursor)."""
    relay = (relay or f"http://127.0.0.1:{cfg.server['port']}").rstrip('/')
    token = os.environ.get(cfg.server['inbox_token_env'] or '', '')
    if not token:
        raise config.ConfigError(f"{cfg.server['inbox_token_env']} is empty — status-import uses the /inbox token")
    h = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}

    def call(method, body=None):
        req = urllib.request.Request(relay + '/inbox/api/public-status', method=method, headers=h,
                                     data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    since = call('GET')['since']
    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            try:
                v = json.loads(line) if line.strip() else None
            except ValueError:
                continue
            if isinstance(v, dict) and isinstance(v.get('seq'), int) and v['seq'] > since:
                rows.append(v)
    rows.sort(key=lambda v: v['seq'])
    imported = skipped = 0
    for i in range(0, len(rows), 5000):
        got = call('POST', {'rows': rows[i:i + 5000]})
        imported += got['imported']
        skipped += got['skipped']
        since = got['since']
    return imported, skipped, since


def cmd_status_import(a):
    cfg = config.load(a.config)
    n, skipped, since = status_import(cfg, a.file, a.relay)
    print(f'imported {n}, skipped {skipped}, cursor {since}')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog='kokjip', description='kokjip relay')
    ap.add_argument('--version', action='version', version=__version__)
    ap.add_argument('--config', help='path to kokjip.toml (default: $KOKJIP_CONFIG or ./kokjip.toml)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('init', help='write a kokjip.toml template')
    p.add_argument('--dir', default='.')
    p.add_argument('--project', default='my-site')
    p.add_argument('--force', action='store_true')
    p.set_defaults(fn=cmd_init)
    p = sub.add_parser('serve', help='run the relay')
    p.add_argument('--port', type=int)
    p.set_defaults(fn=cmd_serve)
    p = sub.add_parser('test-send', help='send a sample report to one destination')
    p.add_argument('dest')
    p.set_defaults(fn=cmd_test_send)
    p = sub.add_parser('doctor', help='check config, env vars and safety')
    p.set_defaults(fn=cmd_doctor)
    p = sub.add_parser('snippet', help='print the widget line for a stack')
    p.add_argument('stack', help=', '.join(snippets.STACKS))
    p.add_argument('--endpoint', default='https://feedback.example.com')
    p.add_argument('--key', default='pk_demo_change_me')
    p.add_argument('--project', default='my-site')
    p.add_argument('--lang', default='ko')
    p.add_argument('--mode', default='fix', choices=['fix', 'question'])
    p.set_defaults(fn=cmd_snippet)
    p = sub.add_parser('status-import', help="send Atelier's public-status.jsonl rows to the running relay")
    p.add_argument('file')
    p.add_argument('--relay', help='relay address (default http://127.0.0.1:<port>)')
    p.set_defaults(fn=cmd_status_import)
    a = ap.parse_args(argv)
    os.umask(0o077)          # data, pictures and the secret file are for the service user only
    try:
        return a.fn(a)
    except config.ConfigError as e:
        print(f'config error: {e}', file=sys.stderr)
        return 2
