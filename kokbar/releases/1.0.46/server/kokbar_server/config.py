"""설정 읽기 — 명령 인자 → 환경변수 KOKBAR_* → kokbar.toml(작업 폴더에서 위로 처음 만나는 것) → 기본값.

kokbar.toml 견본 (모든 키는 생략할 수 있다):

    project = "my-app"
    dir = ".kokbar"                      # 문의 폴더 (asks.md · asks/) — 이 파일 기준 상대 경로
    [serve]
    port = 8790
    origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
    mode = "continuous"                  # once | continuous
    version = "1.0.0"                    # GET /kokbar.js 가 내줄 고정 버전
    releases = "<콕바 폴더>/releases"     # 비우면 이 수신기가 든 콕바 폴더의 releases
    also = ["Atelier=../workbench/asks:../workbench"]
    on_ask = "python3 notify.py"
    sources = ["15123=main", "15127=feat-newsletter"]   # 출처 이름표 (포트 · 호스트:포트 = 이름). <dir>/sources.json 도 읽는다
    sources_file = ".kokbar/sources.json"   # 비우면 <dir>/sources.json
    server_logs = ["storage/logs/laravel.log"]   # 서버 로그 꼬리 (1.0.41) — 프로젝트 폴더 기준, 그 밖은 읽지 않음. 이름 칸 * 는 회전 파일(가장 새것)
    server_log_lines = 80                # 실패 시각을 못 쓰면 마지막 N줄 (1~400)
    link = "auto"                        # Atelier 연동 (link 1) — auto = 같은 프로젝트 폴더의 .devtools/data/run.json 을 찾아 그 출처를 허용 · off = 안 찾음
    [say]
    asks_dir = ".kokbar"                 # 비우면 dir
    notes = ".kokbar/notes.jsonl"        # 비우면 asks_dir/notes.jsonl
    hook = "python3 <콕바 폴더>/server/hooks/atelier_card.py --dir ../workbench"

환경변수: KOKBAR_CONFIG(파일 경로) · KOKBAR_PORT · KOKBAR_ORIGINS(콤마) · KOKBAR_DIR · KOKBAR_PROJECT · KOKBAR_MODE ·
KOKBAR_VERSION · KOKBAR_RELEASES · KOKBAR_ALSO(세미콜론) · KOKBAR_SOURCES(콤마) · KOKBAR_SOURCES_FILE · KOKBAR_ON_ASK · KOKBAR_ASKS_DIR · KOKBAR_NOTES · KOKBAR_HOOK ·
KOKBAR_SERVER_LOGS(콤마) · KOKBAR_SERVER_LOG_LINES · KOKBAR_ACTIVITY(on · off, 1.0.43) · KOKBAR_LINK(auto · off, link 1).
"""
import os
import re
from pathlib import Path

try:
    import tomllib
except ImportError:      # Python < 3.11
    tomllib = None

KOKBAR_ROOT = Path(__file__).resolve().parents[2]          # 콕바 폴더 <저장소>/kokbar (또는 releases/<버전>)


def default_releases():
    """<콕바 폴더>/releases. 릴리스 스냅샷(releases/<버전>/server) 안에서 돌면 그 releases."""
    if KOKBAR_ROOT.parent.name == 'releases':
        return KOKBAR_ROOT.parent
    return KOKBAR_ROOT / 'releases'


def default_forge_dir():
    """막대 「!」 문의 자리 — 콕바를 고치는 세션이 읽는다: <콕바 폴더>/inbox (릴리스 스냅샷 안에서 돌아도 같은 자리).
    그 폴더가 없으면(git clone 한 배포판) 'off' — 「!」 · 「forge 에 요청」 이 안 보인다. 켜려면 폴더를 만들거나 --forge-dir."""
    d = default_releases().parent / 'inbox'
    return d if d.is_dir() else 'off'


def find_toml(start=None):
    env = os.environ.get('KOKBAR_CONFIG')
    if env:
        p = Path(env).expanduser()
        return p if p.is_file() else None
    d = Path(start or os.getcwd()).resolve()
    for p in (d, *d.parents):
        f = p / 'kokbar.toml'
        if f.is_file():
            return f
    return None


def _mini_toml(text):
    """tomllib 이 없을 때 — 문자열 · 정수 · 참거짓 · 문자열 목록 · [표] 만 읽는다."""
    out = cur = {}
    for raw in text.splitlines():
        line = re.sub(r'\s+#[^"\']*$', '', raw).strip()   # 따옴표가 뒤에 없는 꼬리 주석만 뗀다
        if line.startswith('#'):
            continue
        if not line:
            continue
        m = re.match(r'^\[([A-Za-z0-9_.-]+)\]$', line)
        if m:
            cur = out.setdefault(m.group(1), {})
            continue
        k, _, v = line.partition('=')
        k, v = k.strip(), v.strip()
        if v.startswith('['):
            cur[k] = [a or b for a, b in re.findall(r'"([^"]*)"|\'([^\']*)\'', v)]
        elif v[:1] in '"\'':
            cur[k] = v[1:-1]
        elif v in ('true', 'false'):
            cur[k] = v == 'true'
        else:
            try:
                cur[k] = int(v)
            except ValueError:
                cur[k] = v
    return out


def load_toml(path):
    if not path:
        return {}
    data = Path(path).read_bytes()
    if tomllib:
        return tomllib.loads(data.decode('utf-8'))
    return _mini_toml(data.decode('utf-8'))


class Settings:
    """한 명령이 쓰는 값 모음. get(이름, 인자값, 절) — 인자 → 환경변수 → toml(절 → 맨 위) → 기본값."""

    ENV = {'port': 'KOKBAR_PORT', 'origins': 'KOKBAR_ORIGINS', 'dir': 'KOKBAR_DIR', 'project': 'KOKBAR_PROJECT',
           'mode': 'KOKBAR_MODE', 'version': 'KOKBAR_VERSION', 'releases': 'KOKBAR_RELEASES', 'also': 'KOKBAR_ALSO',
           'on_ask': 'KOKBAR_ON_ASK', 'asks_dir': 'KOKBAR_ASKS_DIR', 'notes': 'KOKBAR_NOTES', 'hook': 'KOKBAR_HOOK',
           'forge_dir': 'KOKBAR_FORGE_DIR', 'on_forge': 'KOKBAR_ON_FORGE', 'sources': 'KOKBAR_SOURCES',
           'sources_file': 'KOKBAR_SOURCES_FILE', 'server_logs': 'KOKBAR_SERVER_LOGS', 'server_log_lines': 'KOKBAR_SERVER_LOG_LINES',
           'activity': 'KOKBAR_ACTIVITY', 'link': 'KOKBAR_LINK', 'trace': 'KOKBAR_TRACE', 'trace_keep': 'KOKBAR_TRACE_KEEP', 'usage': 'KOKBAR_USAGE', 'project_dir': 'KOKBAR_PROJECT_DIR'}
    PATHS = {'dir', 'releases', 'asks_dir', 'notes', 'sources_file'}

    def __init__(self, start=None):
        self.path = find_toml(start)
        self.data = load_toml(self.path)
        self.base = self.path.parent if self.path else Path(start or os.getcwd())

    def source(self, name, arg, section=None):
        if arg not in (None, [], ''):
            return 'arg'
        if os.environ.get(self.ENV.get(name, '-')):
            return 'env'
        if self._toml(name, section) is not None:
            return f'toml {self.path}'
        return 'default'

    def _toml(self, name, section):
        if section and isinstance(self.data.get(section), dict) and name in self.data[section]:
            return self.data[section][name]
        v = self.data.get(name)
        return None if isinstance(v, dict) else v

    def get(self, name, arg=None, section=None, default=None):
        if arg not in (None, [], ''):
            return arg
        env = os.environ.get(self.ENV.get(name, '-'))
        if env:
            if name in ('origins', 'sources', 'server_logs'):
                return [o.strip() for o in env.split(',') if o.strip()]
            if name == 'also':
                return [x.strip() for x in env.split(';') if x.strip()]
            return env
        v = self._toml(name, section)
        if v is not None:
            if name in self.PATHS and isinstance(v, str):
                return str((self.base / os.path.expanduser(v)).resolve()) if not os.path.isabs(os.path.expanduser(v)) else os.path.expanduser(v)
            return v
        return default
