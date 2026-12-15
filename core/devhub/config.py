"""설정 읽기 — `<프로젝트>/.devtools/config.toml` 한 파일.

찾는 순서: --config 인자 → DEVTOOLS_CONFIG 환경변수 → 지금 폴더에서 위로 올라가며 `.devtools/config.toml` → 기본값.
기본값일 때는 지금 폴더의 `.devtools/` 를 쓴다(파일이 없어도 serve 는 뜬다 — 허용 출처는 자기 자신뿐).

경로 값(data · md_export · adapter · kinds)은 `.devtools/` 기준 상대 경로다.
"""
import copy
import os
try:
    import tomllib
except ModuleNotFoundError:   # 3.10 이하 — bin/kb 의 python3 -P 도 3.11 부터다
    raise SystemExit('kb 는 Python 3.11 이상이 필요하다 (tomllib · python3 -P). python3 --version 을 확인한다')
from pathlib import Path

FORGE_ROOT = Path(__file__).resolve().parents[2]   # <forge 폴더>
# 이름 → 라우트 모듈 자리. 표에 없으면 <forge 폴더>/<이름>/routes.py.
# 콕바 허브 포크는 kokbar/hub/ 로 옮겼다 (2026-10-03, 콕바 1.0 의 kokbar/server 와 자리를 나눔)
MODULE_PATHS = {'kokbar': Path('kokbar') / 'hub' / 'routes.py'}


def module_path(name):
    """설정 hub.modules 의 이름 하나 → 그 routes.py 경로 (FORGE_ROOT 기준). '.py' 경로는 부르는 쪽이 cfg.resolve 로 푼다."""
    return FORGE_ROOT / MODULE_PATHS.get(name, Path(name) / 'routes.py')

DEFAULTS = {
    'project': '',
    'port': 8790,
    'data': 'data',
    'hub': {
        # 코어가 불러올 라우트 모듈. 이름만 주면 <forge 폴더>/<이름>/routes.py, 경로(.py)면 그 파일
        'modules': ['kokbar'],
    },
    'kokbar': {
        'origins': [],        # 막대를 띄울 앱 주소 (스킴 · 호스트 · 포트까지)
        'legacy_port': 0,     # 옛 /ping /ask /history 를 따로 받을 포트 (0 = 끔 — 본 포트에서는 늘 받는다)
        'max_body_mb': 20,
        'kinds': '',          # 종류 규칙 파일. 비우면 <forge 폴더>/kokbar/kinds.json
    },
    'store': {
        'backend': 'auto',    # auto = sqlite → jsonl (처음 켤 때 한 번 고르고 data/backend 에 남긴다)
        'md_export': 'data/asks.md',
    },
    'push': {
        'transport': 'auto',  # auto = sse → longpoll → poll
        'poll_ms': 3000,
        'ping_s': 15,
        'max_streams': 64,    # 동시 SSE 연결 수 (넘으면 503 sse-cap)
    },
    'session': {
        'consumers': ['claude', 'codex'],
        'watch_max_minutes': 28,
    },
    'atelier': {
        'enabled': False,
        'who': 'me',              # 화면에서 사람이 한 일 · 장부 「직접」 종류의 보이는 이름 (키는 옛 기록 호환으로 csh 그대로)
        'codex_profile': '',      # kb vote --codex 의 codex 프로필 (비우면 -p 없이)
        'trace': True,            # 진단 기록 (data/trace/YYYY-MM-DD.jsonl) — false 면 쓰지도 · 받지도 않는다 (2026-12-11)
        'trace_keep': 14,         # 진단 기록 보관 일수 1~365
        # 콕바 ↔ Atelier 연동 (2026-12-04). kokbar = auto(프로젝트 폴더에서 위로 kokbar.toml) · off · <kokbar.toml 또는 문의 폴더>
        # auto_cards = 콕바 문의를 「받은 칸」 카드로 자동으로 올릴 범위 — inbox(기본) · request · all · off
        'link': {
            'kokbar': 'auto',
            'auto_cards': 'inbox',
        },
    },
}
LINK_AUTO_CARDS = ('inbox', 'request', 'all', 'off')


class ConfigError(Exception):
    pass


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def find_config(explicit=None, cwd=None):
    """설정 파일 경로(없으면 None)와 .devtools 폴더를 돌려준다."""
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if not p.is_file():
            raise ConfigError(f'설정 파일이 없다: {p}')
        return p, p.parent
    env = os.environ.get('DEVTOOLS_CONFIG')
    if env:
        p = Path(env).expanduser().resolve()
        if not p.is_file():
            raise ConfigError(f'DEVTOOLS_CONFIG 가 가리키는 파일이 없다: {p}')
        return p, p.parent
    here = Path(cwd or os.getcwd()).resolve()
    for d in (here, *here.parents):
        p = d / '.devtools' / 'config.toml'
        if p.is_file():
            return p, p.parent
    return None, here / '.devtools'


class Config:
    def __init__(self, raw, path, devtools_dir):
        self.raw = raw
        self.path = path                          # 설정 파일 (없으면 None)
        self.dir = Path(devtools_dir)             # <프로젝트>/.devtools
        self.root = self.dir.parent               # 프로젝트 폴더
        self.warnings = []
        self._validate()

    # ── 값 ──────────────────────────────────────────────
    def section(self, name):
        return self.raw.get(name) or {}

    @property
    def project(self):
        return str(self.raw.get('project') or '')

    @property
    def port(self):
        return int(self.raw['port'])

    @property
    def data_dir(self):
        return self.resolve(self.raw.get('data') or 'data')

    @property
    def token_path(self):
        return self.dir / 'token'

    @property
    def origins(self):
        return [o.rstrip('/') for o in self.section('kokbar').get('origins') or []]

    @property
    def modules(self):
        mods = list(self.section('hub').get('modules') or [])
        if self.section('atelier').get('enabled') and 'atelier' not in mods:
            mods.append('atelier')
        return mods

    @property
    def link(self):
        """[atelier.link] — {kokbar, auto_cards} (기본값 채움)."""
        return dict(DEFAULTS['atelier']['link'], **(self.section('atelier').get('link') or {}))

    @property
    def md_export(self):
        v = self.section('store').get('md_export')
        return self.resolve(v) if v else None

    @property
    def kinds_path(self):
        v = self.section('kokbar').get('kinds')
        return self.resolve(v) if v else FORGE_ROOT / 'kokbar' / 'kinds.json'

    def resolve(self, p):
        p = Path(str(p)).expanduser()
        return p if p.is_absolute() else (self.dir / p).resolve()

    def own_origins(self, port=None):
        port = port or self.port
        return [f'http://127.0.0.1:{port}', f'http://localhost:{port}', f'http://[::1]:{port}']

    def allowed_origins(self):
        ports = [self.port]
        lp = int(self.section('kokbar').get('legacy_port') or 0)
        if lp:
            ports.append(lp)
        own = [o for p in ports for o in self.own_origins(p)]
        return tuple(dict.fromkeys(self.origins + own))

    # ── 검사 ────────────────────────────────────────────
    def _validate(self):
        r = self.raw
        try:
            port = int(r.get('port'))
        except (TypeError, ValueError):
            raise ConfigError(f'port 는 숫자여야 한다: {r.get("port")!r}')
        if not 1 <= port <= 65535:
            raise ConfigError(f'port 범위 밖: {port}')
        origins = self.section('kokbar').get('origins') or []
        if not isinstance(origins, list) or not all(isinstance(o, str) and o.startswith(('http://', 'https://')) for o in origins):
            raise ConfigError('kokbar.origins 는 "http://호스트:포트" 문자열 목록이어야 한다')
        backend = self.section('store').get('backend')
        if backend not in ('auto', 'sqlite', 'jsonl'):
            raise ConfigError(f'store.backend 는 auto · sqlite · jsonl 중 하나: {backend!r}')
        if self.section('push').get('transport') not in ('auto', 'sse', 'longpoll', 'poll'):
            raise ConfigError('push.transport 는 auto · sse · longpoll · poll 중 하나')
        mods = self.section('hub').get('modules')
        if not isinstance(mods, list):
            raise ConfigError('hub.modules 는 목록이어야 한다')
        lk = self.section('atelier').get('link')
        if not isinstance(lk, dict):
            raise ConfigError('[atelier.link] 은 표여야 한다')
        kb = lk.get('kokbar')
        if not isinstance(kb, str) or not kb.strip():
            raise ConfigError(f'atelier.link.kokbar 는 "auto" · "off" · 경로(kokbar.toml 또는 문의 폴더): {kb!r}')
        if kb not in ('auto', 'off') and not self.resolve(kb).exists():
            self.warnings.append(f'atelier.link.kokbar 가 가리키는 곳이 없다: {self.resolve(kb)} (콕바 연동 없이 돈다)')
        if lk.get('auto_cards') not in LINK_AUTO_CARDS:
            raise ConfigError(f'atelier.link.auto_cards 는 {" · ".join(LINK_AUTO_CARDS)} 중 하나: {lk.get("auto_cards")!r}')
        at = self.section('atelier')
        if not isinstance(at.get('trace'), bool):
            raise ConfigError(f'atelier.trace 는 true · false: {at.get("trace")!r}')
        tk = at.get('trace_keep')
        if isinstance(tk, bool) or not isinstance(tk, int) or not 1 <= tk <= 365:
            raise ConfigError(f'atelier.trace_keep 은 1~365 사이 정수: {tk!r}')
        for k in lk:
            if k not in DEFAULTS['atelier']['link']:
                self.warnings.append(f'모르는 설정 키: atelier.link.{k} (무시)')
        known = set(DEFAULTS) | {'atelier'}
        for k in r:
            if k not in known:
                self.warnings.append(f'모르는 설정 키: {k} (무시)')


def _kokbar_toml_raw(toml):
    try:
        with open(toml, 'rb') as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _kokbar_toml_values(toml):
    """kokbar.toml → (문의 폴더, 포트, 프로젝트). 콕바 설정과 같은 규칙: [serve] 의 값 → 맨 위 값, 경로는 toml 폴더 기준, dir 기본은 toml 폴더."""
    data = _kokbar_toml_raw(toml)
    serve = data.get('serve') if isinstance(data.get('serve'), dict) else {}

    def get(k):
        v = serve.get(k)
        if v is None:
            v = data.get(k)
        return None if isinstance(v, dict) else v
    base = Path(toml).parent
    d = get('dir')
    folder = (base / Path(str(d)).expanduser()).resolve() if d else base.resolve()
    try:
        port = int(get('port')) if get('port') not in (None, '') else None
    except (TypeError, ValueError):
        port = None
    return folder, port, str(get('project') or '')


def find_kokbar(cfg):
    """[atelier.link] kokbar 를 풀어 같은 프로젝트의 콕바를 찾는다 (파일만 본다 — 켜졌는지는 실행 파일 · ping 으로 따로).
    → {mode: auto|off|path, toml: Path|None, dir: 문의 폴더 Path|None, port: int|None, project: str}"""
    v = str(cfg.link.get('kokbar') or 'auto')
    out = {'mode': v if v in ('auto', 'off') else 'path', 'toml': None, 'dir': None, 'port': None, 'project': ''}
    if v == 'off':
        return out
    toml = None
    if v == 'auto':
        for d in (cfg.root.resolve(), *cfg.root.resolve().parents):
            if (d / 'kokbar.toml').is_file():
                toml = d / 'kokbar.toml'
                break
    else:
        p = cfg.resolve(v)
        if p.is_file():
            toml = p
        elif p.is_dir() and (p / 'kokbar.toml').is_file():
            toml = p / 'kokbar.toml'
        elif p.is_dir():
            out['dir'] = p.resolve()                 # 문의 폴더를 바로 준 것 — 포트 · 프로젝트는 그 폴더의 실행 파일에서
            return out
    if toml:
        out['toml'] = toml.resolve()
        out['dir'], out['port'], out['project'] = _kokbar_toml_values(toml)
    return out


def load(explicit=None, cwd=None, overrides=None):
    path, ddir = find_config(explicit, cwd)
    raw = {}
    if path:
        try:
            with open(path, 'rb') as f:
                raw = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f'설정 파일을 읽지 못했다 ({path}): {e}')
    merged = _merge(DEFAULTS, raw)
    if overrides:
        merged = _merge(merged, overrides)
    return Config(merged, path, ddir)
