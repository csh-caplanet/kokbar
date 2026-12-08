"""Shared test setup: a config wired to the fakes on 8795, and a client for kokjip on 8794."""
import http.client
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kokjip import config  # noqa: E402

# KOKJIP_TEST_PORT / KOKJIP_FAKE_PORT move the two test ports when 8794 / 8795 are taken by something else
KJ_PORT = int(os.environ.get('KOKJIP_TEST_PORT', '8794'))
FAKE_PORT = int(os.environ.get('KOKJIP_FAKE_PORT', '8795'))
FAKE = f'http://127.0.0.1:{FAKE_PORT}'
ORIGIN = 'https://staging.example.com'
KEY = 'pk_test_123456'
ALL = ['github', 'slack', 'email', 'webhook', 'atelier', 'kokbar', 'file']
ENV = {'KJT_GH': 'ghs_fake_for_tests_only', 'KJT_SLACK': FAKE + '/slack/T000/B000/XXXX',
       'KJT_WH_SECRET': 'whsec_' + 'MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw', 'KJT_INBOX': 'inbox-token-for-tests-0123456789',
       'KJT_SMTP_PW': 'fake-password'}


def raw_config(data_dir, send_to=None, **over):
    os.environ.update(ENV)
    cfg = {
        'server': {'host': '127.0.0.1', 'port': KJ_PORT, 'data': data_dir, 'inbox_token_env': 'KJT_INBOX',
                   'public_url': f'http://127.0.0.1:{KJ_PORT}', 'secret_env': ''},
        'limits': {'per_minute': 1000, 'per_hour': 100000, 'ip_per_minute': 1000},
        'retry': {'base_s': 0.05, 'max_s': 0.4, 'max_attempts': 40, 'timeout_s': 1.0, 'workers': 6},
        'projects': [{'name': 'shop', 'key': KEY, 'origins': [ORIGIN, FAKE],
                      'send_to': ALL if send_to is None else send_to}],
        'destinations': {
            'github': {'type': 'github', 'repo': 'acme/shop', 'token_env': 'KJT_GH', 'api_url': FAKE + '/github',
                       'labels': ['kokjip'], 'mode_labels': {'fix': 'bug'}, 'images': 'link'},
            'slack': {'type': 'slack', 'webhook_url_env': 'KJT_SLACK'},
            'email': {'type': 'email', 'host': '127.0.0.1', 'port': FAKE_PORT, 'tls': 'none', 'user': 'kokjip',
                      'password_env': 'KJT_SMTP_PW', 'from': 'kokjip@example.com', 'to': ['dev@example.com']},
            'webhook': {'type': 'webhook', 'url': FAKE + '/webhook/in', 'secret_env': 'KJT_WH_SECRET'},
            'atelier': {'type': 'atelier', 'path': os.path.join(data_dir, 'atelier-cards.json')},
            'kokbar': {'type': 'kokbar', 'url': FAKE + '/kokbar', 'origin': 'http://localhost:3000'},
            'file': {'type': 'file', 'path': os.path.join(data_dir, 'out.md')},
        },
    }
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def make_config(data_dir, send_to=None, **over):
    return config.from_dict(raw_config(data_dir, send_to, **over), base=data_dir)


def report_body(message='버튼 글자가 잘립니다', pins=1, images=0, mode='fix', **extra):
    from fakes import png_data_url
    b = {'key': KEY, 'mode': mode, 'message': message, 'v': 'test',
         'pins': [{'note': f'pin {i}', 'selector': f'main > button:nth-of-type({i + 1})', 'path': 'main > button', 'tag': 'button',
                   'text': '구매', 'rect': {'x': 10 * i, 'y': 20, 'w': 80, 'h': 30}, 'page': {'x': 10 * i, 'y': 620}} for i in range(pins)],
         'page': {'url': ORIGIN + '/cart', 'title': 'Cart', 'ua': 'test', 'browser': 'Test 1',
                  'viewport': {'w': 1440, 'h': 900}, 'doc': {'w': 1440, 'h': 3000}, 'dpr': 2, 'scroll': {'x': 0, 'y': 600}},
         'contact': {'name': '홍길동', 'email': 'client@example.com'},
         'images': [png_data_url(4 + i, 3) for i in range(images)]}
    b.update(extra)
    return b


def post(path, body, origin=ORIGIN, headers=None, raw=None, port=KJ_PORT, method='POST'):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    data = raw if raw is not None else json.dumps(body).encode()
    h = {'Content-Type': 'application/json'}
    if origin:
        h['Origin'] = origin
    h.update(headers or {})
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    out = r.status, dict(r.getheaders()), r.read()
    c.close()
    return out


def get(path, headers=None, port=KJ_PORT):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    c.request('GET', path, headers=headers or {})
    r = c.getresponse()
    out = r.status, dict(r.getheaders()), r.read()
    c.close()
    return out


def wait(pred, timeout=10.0, step=0.02):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return pred()
