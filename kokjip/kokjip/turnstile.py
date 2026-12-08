"""Optional Cloudflare Turnstile check for anonymous clients. Off unless a project sets turnstile_secret_env."""
import json
import os
import urllib.parse
import urllib.request


def accept(result, origins):
    """Siteverify said success AND the token was made on one of this project's sites."""
    if not result.get('success'):
        return False
    host = str(result.get('hostname') or '').lower()
    return any(urllib.parse.urlsplit(o).hostname == host for o in origins)


def verify(cfg, project, token, ip):
    secret = os.environ.get(project['turnstile_secret_env'], '')
    if not secret or not token:
        return False
    data = urllib.parse.urlencode({'secret': secret, 'response': token, 'remoteip': ip}).encode()
    try:
        with urllib.request.urlopen(project['turnstile_verify_url'], data=data, timeout=8) as r:
            return accept(json.loads(r.read(65536)), project['origins'])
    except (OSError, ValueError):
        return False
