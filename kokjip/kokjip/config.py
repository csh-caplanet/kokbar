"""kokjip.toml — read, fill defaults, validate.

Secrets never live in the file. Destinations name an environment variable (`*_env`) and the
value is read at send time, so the browser and the config file never carry a secret.
"""
import datetime as dt
import ipaddress
import os
import re
import tomllib
from urllib.parse import urlsplit

LOCAL_HOSTS = {'127.0.0.1', '::1', 'localhost'}
DEST_TYPES = {'github', 'slack', 'email', 'webhook', 'atelier', 'kokbar', 'file'}
MODES = ('question', 'fix')
PUBLIC_STATES = ('received', 'in_progress', 'check', 'done')    # what a client sees (Atelier card-format.md)
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
# these end up in API paths and in the `git show` lines of the issue: plain names only
UPLOAD_PATH_RE = re.compile(r'^[A-Za-z0-9._/{}-]{1,120}$')
BRANCH_RE = re.compile(r'^[A-Za-z0-9._/-]{1,100}$')
REPO_RE = re.compile(r'^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$')
GITHUB_IMAGES = ('link', 'commit', 'upload', 'none')     # upload = old name of commit (old paths, no branch made)
# Labels that start a coding agent in common setups. kokjip never puts one on an issue: a person does, after reading it.
AI_TRIGGER_LABELS = {'ai-fix', 'claude', 'codex', 'copilot', 'fix-me', 'openhands', 'cursor', 'devin', 'jules', 'ai'}

DEFAULTS = {
    'server': {
        'host': '127.0.0.1',
        'port': 8794,
        'public_url': '',            # https://feedback.example.com — used for image links in issues / chat
        'data': 'data',
        'allow_public_bind': False,  # must be true to bind anything but loopback
        'trust_proxy': False,        # read X-Forwarded-For only from these peers
        'trusted_proxies': ['127.0.0.1', '::1'],
        'inbox_token_env': 'KOKJIP_INBOX_TOKEN',
        'secret_env': 'KOKJIP_SECRET',   # signs image links; if unset a random secret is kept in data/secret
        'allowed_hosts': [],         # Host header values accepted; empty = public_url host + loopback
        'image_ttl_days': 90,        # picture links sent to destinations stop working after this (0 = never); /inbox always works
        'accept_legacy_image_links': False,  # links made before expiry existed (?s= only); true only for old installs
        'read_timeout_s': 15,        # each read (headers, body) on a connection
        'header_deadline_s': 20,     # request line + all headers, in total
        'body_deadline_s': 60,       # whole body must arrive within this
        'max_connections': 64,       # open at once; more get 503
        'max_connections_per_ip': 16,  # per direct peer (not applied to trusted_proxies)
        'status_ttl_days': 180,      # the client's status link (/s/<ticket>) stops working after this (0 = never)
        'public_status_file': '',    # Atelier's public-status.jsonl copied here is read every few seconds ('' = off)
    },
    'limits': {
        'max_body_mb': 16,
        'max_images': 10,
        'max_image_mb': 4,
        'max_pins': 20,
        'max_message': 5000,
        'max_note': 2000,
        'per_minute': 6,             # per IP + key
        'per_hour': 60,
        'ip_per_minute': 20,         # per IP across keys
    },
    'retry': {
        'base_s': 5.0,               # 1st retry after base, then x3 each time
        'max_s': 3600.0,
        'max_attempts': 12,
        'timeout_s': 15.0,
        'workers': 4,
    },
}

ENV_KEYS = {
    'github': ('token_env',),
    'slack': ('webhook_url_env',),
    'email': ('password_env',),
    'webhook': ('secret_env',),
    'atelier': (),
    'kokbar': (),
    'file': (),
}


class ConfigError(Exception):
    pass


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def is_loopback(host):
    if host in LOCAL_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def norm_origin(o):
    p = urlsplit(str(o).strip())
    if p.scheme not in ('http', 'https') or not p.hostname or p.path not in ('', '/') or p.query or p.fragment:
        raise ConfigError(f'origin must look like https://app.example.com (no path): {o!r}')
    port = f':{p.port}' if p.port and p.port != {'http': 80, 'https': 443}[p.scheme] else ''
    return f'{p.scheme}://{p.hostname.lower()}{port}'


class Config:
    def __init__(self, raw, path=None):
        self.path = os.path.abspath(path) if path else None
        self.base = os.path.dirname(self.path) if self.path else os.getcwd()
        self.raw = raw
        d = _merge(DEFAULTS, {k: v for k, v in raw.items() if k in DEFAULTS})
        self.server, self.limits, self.retry = d['server'], d['limits'], d['retry']
        self.destinations = {}
        for name, spec in (raw.get('destinations') or {}).items():
            if not isinstance(spec, dict):
                raise ConfigError(f'[destinations.{name}] must be a table')
            t = spec.get('type', name)
            if t not in DEST_TYPES:
                raise ConfigError(f'[destinations.{name}] unknown type {t!r} (one of {", ".join(sorted(DEST_TYPES))})')
            for k, v in spec.items():
                if k not in ('type',) and isinstance(v, str) and _looks_secret(k, v):
                    raise ConfigError(f'[destinations.{name}] {k} looks like a secret — put it in an env var and use {k}_env')
            if t == 'github' and spec.get('images', 'link') not in GITHUB_IMAGES:
                raise ConfigError(f'[destinations.{name}] images must be one of {", ".join(GITHUB_IMAGES)}')
            if t == 'github':
                for k, rx in (('upload_path', UPLOAD_PATH_RE), ('branch', BRANCH_RE), ('base_branch', BRANCH_RE),
                              ('assets_base', BRANCH_RE), ('images_repo', REPO_RE), ('repo', REPO_RE)):
                    v = spec.get(k)
                    if v is not None and (not isinstance(v, str) or not rx.match(v) or '..' in v or v.startswith(('-', '/'))):
                        raise ConfigError(f'[destinations.{name}] {k} = {v!r} is not allowed (letters, digits, . _ - / only)')
            modes = spec.get('modes', list(MODES))
            if not set(modes) <= set(MODES):
                raise ConfigError(f'[destinations.{name}] modes must be from {MODES}')
            self.destinations[name] = dict(spec, type=t, name=name, modes=list(modes))
        self.projects = []
        keys = set()
        for i, p in enumerate(raw.get('projects') or []):
            key = str(p.get('key', '')).strip()
            if not re.fullmatch(r'[A-Za-z0-9_\-]{6,64}', key):
                raise ConfigError(f'[[projects]] #{i + 1}: key must be 6-64 chars of A-Z a-z 0-9 _ -')
            if key in keys:
                raise ConfigError(f'[[projects]] key {key!r} is used twice')
            keys.add(key)
            origins = [norm_origin(o) for o in p.get('origins') or []]
            if not origins:
                raise ConfigError(f'[[projects]] {key}: origins is empty — list the sites that may send')
            send_to = list(p.get('send_to') or [])
            for s in send_to:
                if s not in self.destinations:
                    raise ConfigError(f'[[projects]] {key}: send_to {s!r} is not a [destinations.*] name')
            notify = p.get('notify')
            if notify is not None:
                if not isinstance(notify, dict):
                    raise ConfigError(f'[[projects]] {key}: notify must be a table like {{ dest = "mail", on = ["check", "done"] }}')
                nd = self.destinations.get(str(notify.get('dest', '')))
                if not nd or nd['type'] != 'email':
                    raise ConfigError(f'[[projects]] {key}: notify.dest must name an email destination (its SMTP settings are used)')
                on = list(notify.get('on', ['check', 'done']))
                if not on or not set(on) <= set(PUBLIC_STATES):
                    raise ConfigError(f'[[projects]] {key}: notify.on must be from {PUBLIC_STATES}')
                notify = {'dest': nd['name'], 'on': on}
            window = {}
            for k in ('accept_from', 'accept_until'):
                v = p.get(k)
                if v in (None, ''):
                    continue
                v = v.isoformat() if hasattr(v, 'isoformat') else str(v)      # TOML dates arrive as datetime.date
                try:
                    if not DATE_RE.match(v):
                        raise ValueError
                    dt.date.fromisoformat(v)
                except ValueError:
                    raise ConfigError(f'[[projects]] {key}: {k} must be a date like 2026-12-31') from None
                window[k] = v
            lang = p.get('lang', 'ko')
            if lang not in ('ko', 'en'):
                raise ConfigError(f'[[projects]] {key}: lang must be "ko" or "en"')
            self.projects.append({'key': key, 'name': str(p.get('name') or key), 'origins': origins, 'send_to': send_to,
                                  'status_page': bool(p.get('status_page', True)), 'notify': notify, 'lang': lang,
                                  'accept_from': window.get('accept_from', ''), 'accept_until': window.get('accept_until', ''),
                                  'turnstile_secret_env': str(p.get('turnstile_secret_env') or ''),
                                  'turnstile_verify_url': str(p.get('turnstile_verify_url') or
                                                              'https://challenges.cloudflare.com/turnstile/v0/siteverify')})
        host = self.server['host']
        if not is_loopback(host) and not self.server['allow_public_bind']:
            raise ConfigError(f'server.host = {host!r} is not loopback. Put a reverse proxy in front and keep 127.0.0.1, '
                              'or set server.allow_public_bind = true if you really mean it')
        pu = self.server['public_url']
        if pu:
            p = urlsplit(pu)
            if p.scheme not in ('http', 'https') or not p.hostname:
                raise ConfigError('server.public_url must be like https://feedback.example.com')
            self.server['public_url'] = pu.rstrip('/')

    # helpers
    def resolve(self, p):
        p = os.path.expanduser(str(p))
        return p if os.path.isabs(p) else os.path.join(self.base, p)

    @property
    def data_dir(self):
        return self.resolve(self.server['data'])

    def project_for(self, key):
        for p in self.projects:
            if p['key'] == key:
                return p
        return None

    def all_origins(self):
        return sorted({o for p in self.projects for o in p['origins']})

    def allowed_hosts(self):
        hosts = set(h.lower() for h in self.server['allowed_hosts'])
        port = self.server['port']
        for h in ('127.0.0.1', 'localhost', '[::1]'):
            hosts |= {h, f'{h}:{port}'}
        if self.server['public_url']:
            hosts.add(urlsplit(self.server['public_url']).netloc.lower())
        if not is_loopback(self.server['host']):
            hosts |= {self.server['host'], f"{self.server['host']}:{port}"}
        return hosts

    def base_url(self):
        return self.server['public_url'] or f"http://127.0.0.1:{self.server['port']}"


def _looks_secret(key, value):
    k = key.lower()
    if k.endswith('_env'):
        return False
    if k in ('token', 'password', 'secret', 'webhook_url', 'api_key'):
        return bool(value)
    return bool(SECRET_VALUE.match(value))


# values that carry their own secret — tokens, and webhook URLs where the URL itself is the password
SECRET_VALUE = re.compile(r'(ghp_|gho_|ghs_|github_pat_|xox[abposr]-|whsec_|sk_live_|'
                          r'https://(hooks\.slack\.com|hooks\.zapier\.com|(ptb\.|canary\.)?discord(app)?\.com/api/webhooks|'
                          r'[a-z0-9-]+\.webhook\.office\.com|outlook\.office\.com/webhook|hook\.[a-z0-9]+\.make\.com|'
                          r'maker\.ifttt\.com|chat\.googleapis\.com/v1/spaces/.+key=))', re.I)


def load(path=None):
    """--config → KOKJIP_CONFIG → ./kokjip.toml"""
    path = path or os.environ.get('KOKJIP_CONFIG') or 'kokjip.toml'
    if not os.path.exists(path):
        raise ConfigError(f'no config at {path} — run `kokjip init` first')
    with open(path, 'rb') as f:
        try:
            raw = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f'{path}: {e}')
    return Config(raw, path)


def from_dict(raw, base=None):
    c = Config(raw)
    if base:
        c.base = base
    return c


def env_value(spec, key, required=True):
    """Read a secret named by spec[key] (an env var name)."""
    name = spec.get(key)
    if not name:
        if required:
            raise ConfigError(f'[destinations.{spec.get("name")}] {key} is not set')
        return ''
    val = os.environ.get(name, '')
    if required and not val:
        raise ConfigError(f'env {name} is empty (needed by [destinations.{spec.get("name")}] {key})')
    return val
