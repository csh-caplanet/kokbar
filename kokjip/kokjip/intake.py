"""Turn a browser payload into a clean report, or refuse it with (code, reason)."""
import math
import re
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from .store import decode_data_url, now_iso

MODES = ('question', 'fix')
CARD_RE = re.compile(r'(?<!\d)(?:\d[ \-]?){12,18}\d(?!\d)')
EMAIL_RE = re.compile(r'^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$')


class Refused(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code, self.reason = code, reason


def luhn(digits):
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def scrub(text):
    """Server-side second line of defence: hide card-like numbers that pass Luhn."""
    def rep(m):
        digits = re.sub(r'\D', '', m.group(0))
        return '[masked]' if 13 <= len(digits) <= 19 and luhn(digits) else m.group(0)
    return CARD_RE.sub(rep, text)


MENTION_RE = re.compile(r'<[!@#][^>\n]{0,80}>')
BROADCAST_RE = re.compile(r'@(channel|here|everyone|all)\b', re.I)
# Words that start a coding agent when they appear in an issue / comment (R3). The client must not be able to call one.
AI_MENTION_RE = re.compile(r'@(?=(?:claude|codex|copilot|github-copilot|copilot-swe-agent|cursor|openhands-agent|openhands|'
                           r'devin|gemini|gemini-code-assist|jules|sweep|sweep-ai|aider|codegen|coderabbitai|coderabbit)\b)', re.I)
# Text a person does not see but a model reads: zero-width, direction overrides, tag characters (ASCII smuggling),
# variation selectors, soft hyphen, filler letters, C1 controls.
INVISIBLE_RE = re.compile('[\u0080-\u009f\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f'
                          '\u2028-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb'
                          '\U000e0000-\U000e007f\U000e0100-\U000e01ef]')
COMMENT_RE = re.compile(r'<!--.*?-->', re.S)     # closed comments go whole; a lone <!-- loses only the marker


def defang(text):
    """Remove Slack/Discord-style mention tokens, break @channel/@here and AI-agent mentions (full-width ＠, which
    survives an agent stripping invisible characters) so a client cannot page a team or start a coding agent."""
    text = MENTION_RE.sub('(mention removed)', text)
    text = BROADCAST_RE.sub(lambda m: '\uff20' + m.group(1), text)
    return AI_MENTION_RE.sub('\uff20', text)


def unhide(text):
    """Drop HTML comments and characters that are invisible on screen but read by a model."""
    return COMMENT_RE.sub('', INVISIBLE_RE.sub('', text)).replace('<!--', '')


def s(v, n):
    v = '' if v is None else str(v)
    v = v.replace('\x00', '').replace('\r\n', '\n').replace('\r', '\n')
    v = ''.join(ch for ch in unhide(v) if ch in '\n\t' or ord(ch) >= 32)
    return defang(scrub(v.strip()))[:n]


EMAIL_TXT = re.compile(r'[\w.+-]+(?:@|%40)[\w-]+(?:\.[\w-]+)+', re.I)
JWT_TXT = re.compile(r'\beyJ[\w-]{4,}\.[\w-]{4,}\.[\w-]*')
RRN_TXT = re.compile(r'\b\d{6}[ -]?[1-8]\d{6}\b')                       # 주민등록번호 · 외국인등록번호
PHONE_TXT = re.compile(r'(?<![\w])(?:\+?\d{1,3}[ .-]?)?\(?\d{2,4}\)?[ .-]\d{3,4}[ .-]\d{4}(?![\w])|\b01[016789]\d{7,8}\b')
BEARER_TXT = re.compile(r'\b(Bearer|Basic|Token)\s+[\w.~+/=-]{8,}', re.I)
# well-known secret shapes: Stripe, GitHub, AWS, Slack, Google, OpenAI / Anthropic, webhook secrets, private keys
KEY_TXT = re.compile(r'\b(?:sk|rk|pk)_(?:live|test)_[\w]{6,}|\b(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{16,}|\bgithub_pat_\w{16,}'
                     r'|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bxox[abposr]-[\w-]{6,}|\bAIza[\w-]{30,}|\bsk-(?:ant-)?[\w-]{16,}'
                     r'|\bwhsec_[\w+/=]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY-----')
SECRET_NAMES = r'(?:token|access_token|refresh_token|id_token|password|passwd|pwd|pw|secret|client_secret|api[_-]?key|apikey|auth|session|sessionid|sid|code|otp|pin|signature|sig|key)'
NAMED_TXT = re.compile(r'(?<![\w])(' + SECRET_NAMES + r')(\s*[=:]\s*)("[^"]*"|\'[^\']*\'|[^\s&#,;]+)', re.I)
QS_VAL = re.compile(r'([?&][^=\s&#]{1,40}=)[^\s&#]+')


def pii(v):
    """Second pass over page-made text (the widget already did it): JWTs, keys, auth headers, named secrets
    (`token=…`, `password: …`), emails, resident numbers, phones and query values."""
    v = JWT_TXT.sub('<jwt>', v)
    v = KEY_TXT.sub('<secret>', v)
    v = BEARER_TXT.sub(lambda m: m.group(1) + ' <token>', v)
    v = NAMED_TXT.sub(lambda m: m.group(1) + m.group(2) + '…', v)
    v = EMAIL_TXT.sub('<email>', v)
    v = RRN_TXT.sub('<rrn>', v)
    v = PHONE_TXT.sub('<phone>', v)
    return QS_VAL.sub(lambda m: m.group(1) + '…', v)


# path parts that are secrets: after these words everything is a key (reset links, magic links, invites, …),
# and any long mixed letters-and-digits part looks like a token
PATH_KEYWORDS = {'reset', 'password', 'password-reset', 'magic', 'magic-link', 'token', 'tokens', 'verify', 'verification',
                 'confirm', 'confirmation', 'invite', 'invites', 'invitation', 'activate', 'activation', 'unsubscribe',
                 'login', 'signin', 'auth', 'oauth', 'callback', 'share', 'download', 'key', 'keys', 'secret', 'otp', 'sso'}
LONG_TOKEN = re.compile(r'^(?=[\w.~%-]*\d)(?=[\w.~%-]*[A-Za-z])[\w.~%-]{16,}$|^[\w~-]{32,}$')


def mask_path(path, rep=':secret', ids=True, email='<email>'):
    out, after = [], False
    for seg in path.split('/'):
        low = seg.lower()
        if not seg:
            out.append(seg)
        elif EMAIL_TXT.search(seg):
            out.append(email)
        elif ids and re.fullmatch(r'\d{3,}|[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,}', seg):
            out.append(':id')
        elif after or LONG_TOKEN.match(seg):
            out.append(rep)
        else:
            out.append(seg)
        if low in PATH_KEYWORDS:
            after = True
    return '/'.join(out)


def trail_url(v):
    v = s(v, 300)
    m = re.match(r'^(https?://[^/?#]+)?([^?#]*)(\?)?', v)
    return (m.group(1) or '') + pii(mask_path(m.group(2))) + ('?…' if m.group(3) else '')


TRAIL_N = 30
TRAIL_KEYS = {'errors': ('t', 'k', 'm', 'at'), 'requests': ('t', 'method', 'url', 'status', 'ms', 'm'),
              'crumbs': ('t', 'k', 'el', 'url')}


def trail(v):
    """Recent errors, failed requests and last actions from the widget's recorder: 30 each, numbers or short text."""
    v = v if isinstance(v, dict) else {}
    out = {}
    for name, keys in TRAIL_KEYS.items():
        items = v.get(name) if isinstance(v.get(name), list) else []
        rows = []
        for it in items[-TRAIL_N:]:
            if not isinstance(it, dict):
                continue
            row = {}
            for k in keys:
                x = it.get(k)
                if k in ('t', 'status', 'ms'):
                    row[k] = num(x, 0, 10 ** 9)
                elif k == 'url':
                    if x:
                        row[k] = trail_url(x)
                elif k == 'k':
                    row[k] = word(x, re.compile(r'^[a-z]{1,20}$'))
                elif k == 'method':
                    row[k] = word(x, re.compile(r'^[a-z]{1,10}$')).upper()
                elif x not in (None, ''):
                    row[k] = pii(s(x, 300 if k == 'm' else 120).replace('\n', ' ').replace('\t', ' '))
            rows.append(row)
        out[name] = rows
    return out


ENV_BOOL = ('dark', 'reducedMotion', 'online', 'touch')
PERF_KEYS = ('lcp', 'inp', 'longTasks', 'heapMB', 'ttfb', 'load')


def env(v):
    v = v if isinstance(v, dict) else {}
    out = {k: v[k] for k in ENV_BOOL if isinstance(v.get(k), bool)}
    for k, rx in (('lang', LANG_RE), ('tz', TZ_RE)):
        if v.get(k) and rx.match(str(v[k])):
            out[k] = str(v[k])
    return {k: out[k] for k in ('dark', 'reducedMotion', 'lang', 'tz', 'online', 'touch') if k in out}


def perf(v):
    v = v if isinstance(v, dict) else {}
    def ok(x):
        try:
            return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
        except OverflowError:                  # int too big for a float
            return False
    out = {k: int(round(min(max(v[k], 0), 10 ** 7))) for k in PERF_KEYS if ok(v.get(k))}
    if ok(v.get('cls')):
        out['cls'] = round(min(max(v['cls'], 0), 1000), 3)
    return out


LANG_RE = re.compile(r'^[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8}){0,3}$')
TZ_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_+/-]{1,59}$')
TAG_RE = re.compile(r'^[a-z][a-z0-9-]{0,39}$')
ROLE_RE = re.compile(r'^[a-z][a-z -]{0,59}$')


def word(v, rx):
    """Tag / role names are plain words; anything else (new lines, markup, mentions) is dropped, not escaped."""
    v = str(v or '').strip().lower()
    return v if rx.match(v) else ''


def fingerprint(v, masked):
    v = v if isinstance(v, dict) else {}
    return {'tag': word(v.get('tag'), TAG_RE), 'text': '' if masked else s(v.get('text'), 80), 'row': s(v.get('row'), 80),
            'sec': s(v.get('sec'), 80)}


def num(v, lo=-10 ** 7, hi=10 ** 7):
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        return 0
    if not math.isfinite(f):
        return 0
    return int(max(lo, min(hi, f)))


def rect(v):
    v = v if isinstance(v, dict) else {}
    return {k: num(v.get(k)) for k in ('x', 'y', 'w', 'h')}


def xy(v):
    v = v if isinstance(v, dict) else {}
    return {'x': num(v.get('x')), 'y': num(v.get('y'))}


SECRET_QS = re.compile(r'(token|code|key|secret|pass|pwd|auth|session|sig|signature|state|otp|jwt|access|refresh|nonce|ticket)', re.I)
HOST_RE = re.compile(r'^[a-z0-9.\-]{1,253}$')
PATH_SAFE = "/%:!$&'()*+,;=-._~"       # no space < > | [ ] ` " { } \\ ^ @ — they are percent-encoded


def safe_url(v, origin=None):
    """Rebuild a page URL from its parts so nothing in it can act as markup, a link or a mention downstream.
    http(s) only, no user:password@, host must look like a host, path / query / fragment percent-encoded,
    values of secret-looking query keys replaced. With `origin`, a URL on another host is dropped."""
    raw = str(v or '').strip()[:2000]
    try:
        p = urlsplit(raw)
        host, port = (p.hostname or '').lower(), p.port
    except ValueError:
        return ''
    if p.scheme not in ('http', 'https') or not HOST_RE.match(host):
        return ''
    netloc = host + (f':{port}' if port else '')
    if origin and f'{p.scheme}://{netloc}' != origin.lower():
        return None
    path = quote(mask_path(p.path or '/', ':secret', ids=False, email=':email'), safe=PATH_SAFE)
    q = parse_qsl(p.query, keep_blank_values=True)
    query = urlencode([(k, 'masked' if SECRET_QS.search(k) else val) for k, val in q], quote_via=quote,
                      safe="-._~!$'()*,;:/")
    fr = p.fragment
    if fr and '=' in fr:                      # #access_token=… (OAuth implicit flow) — same rule as the query
        fr = '&'.join(k + ('=masked' if SECRET_QS.search(k) else ('=' + val if '=' in kv else ''))
                      for kv in fr.split('&') for k, _, val in [kv.partition('=')])
    frag = quote(fr, safe="/-._~!$'()*,;=:&") if fr else ''
    return f'{p.scheme}://{netloc}{path}' + (f'?{query}' if query else '') + (f'#{frag}' if frag else '')


def clean(body, project, origin, limits, store_images=None):
    """body: dict from JSON. Returns (report_without_id_and_images, decoded_images)."""
    if not isinstance(body, dict):
        raise Refused(400, 'shape')
    mode = body.get('mode') if body.get('mode') in MODES else 'fix'
    message = s(body.get('message'), limits['max_message'])
    pins_in = body.get('pins') or []
    if not isinstance(pins_in, list):
        raise Refused(400, 'pins')
    if len(pins_in) > limits['max_pins']:
        raise Refused(413, 'too-many-pins')
    if mode == 'question' and len(pins_in) > 1:
        pins_in = pins_in[:1]
    pins = []
    for i, p in enumerate(pins_in, 1):
        if not isinstance(p, dict):
            raise Refused(400, 'pins')
        pins.append({
            'n': i,
            'note': s(p.get('note'), limits['max_note']),
            'selector': s(p.get('selector'), 600),
            'path': s(p.get('path'), 300),
            'tag': word(p.get('tag'), TAG_RE),
            'label': s(p.get('label'), 120),
            'text': '' if p.get('masked') else s(p.get('text'), 200),
            'masked': bool(p.get('masked')),
            'xpath': s(p.get('xpath'), 600),
            'role': word(p.get('role'), ROLE_RE),
            'src': s(p.get('src'), 300),
            'dom': '' if p.get('masked') else s(p.get('dom'), 1500),
            'fp': fingerprint(p.get('fp'), bool(p.get('masked'))),
            'rect': rect(p.get('rect')),
            'page': xy(p.get('page')),
        })
    if not message and not any(p['note'] for p in pins):
        raise Refused(400, 'empty')
    page_in = body.get('page') if isinstance(body.get('page'), dict) else {}
    vp = page_in.get('viewport') if isinstance(page_in.get('viewport'), dict) else {}
    doc = page_in.get('doc') if isinstance(page_in.get('doc'), dict) else {}
    url = safe_url(page_in.get('url'), origin)
    dpr = page_in.get('dpr')
    try:
        dpr = float(dpr) if isinstance(dpr, (int, float)) and not isinstance(dpr, bool) and math.isfinite(dpr) else 1.0
    except OverflowError:                      # a 400-digit integer: clamp like any other too-big number
        dpr = 10.0
    page = {
        'url': url or '',
        'title': s(page_in.get('title'), 200),
        'referrer': safe_url(page_in.get('referrer')) or '',
        'lang': str(page_in.get('lang')) if LANG_RE.match(str(page_in.get('lang') or '')) else '',
        'ua': s(page_in.get('ua'), 400),
        'browser': s(page_in.get('browser'), 80),
        'viewport': {'w': num(vp.get('w'), 0, 100000), 'h': num(vp.get('h'), 0, 100000)},
        'doc': {'w': num(doc.get('w'), 0, 10 ** 7), 'h': num(doc.get('h'), 0, 10 ** 7)},
        'dpr': round(min(max(dpr, 0.1), 10), 2),
        'scroll': xy(page_in.get('scroll')),
        'theme': page_in.get('theme') if page_in.get('theme') in ('light', 'dark') else '',
        'env': env(page_in.get('env')),
        'perf': perf(page_in.get('perf')),
    }
    if url is None:                     # the page claimed another site — keep no link to it
        page['url_mismatch'] = True
    contact_in = body.get('contact') if isinstance(body.get('contact'), dict) else {}
    email = s(contact_in.get('email'), 254)
    contact = {'name': s(contact_in.get('name'), 80), 'email': email if EMAIL_RE.match(email) else ''}
    images_in = body.get('images') or []
    if not isinstance(images_in, list):
        raise Refused(400, 'images')
    if len(images_in) > limits['max_images']:
        raise Refused(413, 'too-many-images')
    decoded = []
    for im in images_in:
        try:
            decoded.append(decode_data_url(im, int(limits['max_image_mb'] * 1024 * 1024)))
        except OverflowError:
            raise Refused(413, 'image-too-large')
        except ValueError as e:
            raise Refused(400, str(e))
    report = {
        'at': now_iso(),
        'project': project['name'],
        'key': project['key'],
        'origin': origin,
        'mode': mode,
        'message': message,
        'pins': pins,
        'page': page,
        'contact': contact,
        'repro': {k: s(body.get(k), limits['max_note']) for k in ('steps', 'expected', 'actual')},
        'trail': trail(body.get('trail')),
        'widget': s(body.get('v'), 20),
    }
    return report, decoded
