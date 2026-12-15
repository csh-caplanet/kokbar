"""수신기 — 화면의 콕바가 보낸 문의를 받아 기록하고, 세션(또는 사람)에게 알린다. 프로토콜 v1.

옛 serve_ask.py(2026-10-02 판)와 같은 인자 · 응답 · 기록 형식 · 표준출력 · 종료 코드:

    kokbar serve 8889 --mode continuous --allow-origin http://localhost:8888 --dir ./asks --project my-app \
        [--also 이름=문의폴더[:답폴더]] [--version 1.0.0] [--on-ask "<명령>"] [--forge-dir <폴더>] [--on-forge "<명령>"] \
        [--source 15127=feat-newsletter …] [--sources-file <문의폴더>/sources.json]

    GET  /ping                  {"ok":true,"tool":"kokbar","v":1,"project":"…","server":"1.0.0","activity":true,
                                 "caps":["ask","history","notes","events","activity","inbox","cards"],"atelier":false} — 누구나.
                                ?n=<영숫자 1~40> 이면 끝에 "n" 을 되돌림 (1.0.42). caps · atelier 는 연동(link 1) — atelier = 같은 프로젝트의 Atelier 를 찾았나
    GET  /draft?w=ask|chat      임시 저장 사진 (drafts/<사이트>-<칸>/) — 허용 origin
    POST /draft                 {w, images} 임시 저장 사진 바꾸기 · 빈 목록이면 지움 — 허용 origin
    POST /star                  다시 보기 별표 {ask, on} (1.0.29) — 허용 origin
    POST /ask                   문의 한 건 (text/plain 으로 JSON {text,url,images,kind?}, 20MB) — 허용 origin
    POST /forge                 콕바 자체에 대한 문의(막대의 「!」) — forge 문의 폴더(--forge-dir)에 쓴다. ASK 줄은 내지 않는다 — 허용 origin
    POST /done                  {ask, text?} 막대에서 사람이 「완료」 — 이 수신기 폴더 · forge 폴더 문의만(--also 는 403) — 허용 origin
    GET  /about                 연결 정보 — 프로젝트 · 문의 폴더 · --also · 서버 · 고정 버전 · 최신 릴리스 · forge 폴더 · forge_handler · forge_updates(1.0.37)
                                · links {atelier: "http://127.0.0.1:<포트>" | ""} (link 1) — 허용 origin
    GET  /context?id&src             이어 묻기 사슬 — 앞선 문의(처음 → 바로 앞) + 각 마지막 세션 답 (1.0.21) — 허용 origin
    GET  /history?limit&kind&source&path&q&own  asks.md 를 최신부터 (path = 메뉴 · q = 글 · 답 · 번호 검색, 1.0.24) (--also · forge 섞음). source = 포트 · 호스트:포트 · 이름으로 거름 — 허용 origin
                                문의마다 read = 세션이 처음 가져간 때(reads.json — kokbar wait · read · say 가 적음, 1.0.25)
    GET  /notes                 notes.jsonl (--also 섞음) — 허용 origin
    GET  /events?since=<seq>    업무 사건 피드 (1.0.39) — 끝난 업무 · 취소 · 누가 닫았나(who · by), seq 순. since 없으면 last 만 — 허용 origin
    GET  /shot/<파일>           문의에 붙은 사진 — Referer 가 허용 origin(또는 이 수신기의 /inbox)일 때
    GET  /v/<버전>/kokbar.js    releases/<버전>/ 의 파일 (kokbar.mjs · kokbar.d.ts 도). latest 는 시험용
    GET  /kokbar.js             설정의 고정 버전(--version · KOKBAR_VERSION · [serve] version)
    GET  /inbox                 사람이 보는 받은 문의 화면 — 이 컴퓨터(127.0.0.1 · localhost)에서만
    GET  /inbox/data            그 화면의 자료 (JSON)
    POST /inbox/say             {ask, text, kind:진행|완료|질문} — 화면 자기 출처(Origin)일 때만. --also 항목은 403
    POST /activity              활동 기록 묶음 {project?, events:[…1000], dropped?} 256KB (1.0.43) — 허용 origin. --activity off 면 404 off
    GET  /activity              활동 기록 화면 (많이 누른 요소 · 10분 활동량 · 낱건) — 이 컴퓨터에서만 (다른 화면에서 연 링크 탐색은 받는다)
    GET  /activity/data         그 화면의 자료 ?day&path&page&n (JSON) — 이 컴퓨터 · 같은 출처만

표준출력: `READY <주소> …` (켜짐) · `ASK {"id","kind","text","url","images","source","origin","from","parent"}` (한 건 받음)
출처(1.0.12): origin = 보낸 화면의 Origin 머리(호스트:포트). 이어 묻기([이어서 id] 등)면 처음 문의의 출처를 물려받고, 실제로 친 화면은 from.
source = 출처 이름 — --source 포트=이름 · <문의폴더>/sources.json({"15127": "feat-newsletter"}, 바뀌면 다시 읽음) 에서. 없으면 호스트:포트.
종료 코드: 0 = once 모드에서 한 건 받고 끝(SIGTERM · Ctrl-C 도) · 2 = 포트를 못 잡음 · 1 = 설정 오류

연동 (link 1, 2026-12-04 — docs/protocol.md 「Atelier 연동」):
  실행 파일 <문의 폴더>/.run/kokbar.json {tool, version, link, port, pid, project, nonce, started, caps} — 켜지면 쓰고 깨끗이 끝날 때 지운다(내 nonce 일 때만)
  card-links.json (Atelier 가 씀) → /history 항목에 card {card, state, title, at}
  link=auto — <프로젝트 폴더>/.devtools/data/run.json(Atelier) 의 pid 가 살아 있고 그 /__at/ping 의 tool · project(· nonce) 가 맞으면
  http://127.0.0.1:<포트> · http://localhost:<포트> 를 허용 출처에 더하고 /ping atelier:true. 켤 때 한 번 + 2초마다 다시 본다
"""
import base64
import contextlib
import datetime
import hashlib
import http.client
import http.server
import json
import os
import re
import signal
import socketserver
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, quote, unquote, urlparse

from . import PROTOCOL, __version__, activity, drafts, inbox, records, releases, serverlog
from . import trace as trace_mod
from . import usage as usage_mod
from .records import KINDS, SAY_KINDS

MAX_BODY = 20 * 1024 * 1024
# --allow-origin local — 이 컴퓨터 화면이면 포트와 상관없이 받는다 (막대가 그려지는 호스트와 같은 목록)
LOCAL_ORIGIN = re.compile(r'^https?://(localhost|127\.0\.0\.1|\[::1\]|[a-z0-9-]+(\.[a-z0-9-]+)*\.(localhost|test))(:\d{1,5})?$')
JS_TYPES = {'kokbar.js': 'text/javascript; charset=utf-8', 'kokbar.mjs': 'text/javascript; charset=utf-8', 'early.js': 'text/javascript; charset=utf-8',
            'kokbar.d.ts': 'text/plain; charset=utf-8'}


ActRecent = activity.Recent   # Receiver.__init__ 의 activity 인자가 모듈 이름을 가린다
CAPS = ('ask', 'history', 'notes', 'events', 'activity', 'inbox', 'cards', 'trace')   # 연동 (link 1) — /ping · 실행 파일의 caps. activity · trace 는 켰을 때만
LINK = 1             # 연동 판 — 덧붙임은 그대로, 깨면 2
LINK_EVERY = 2.0     # link=auto 가 Atelier 실행 파일을 다시 보는 사이(초)
RUN_FILE = os.path.join('.run', 'kokbar.json')
SURR = re.compile('[\ud800-\udfff]')
FU_ASK = re.compile(r'^(?:\[카드 [^\]]+\]\s*)?\[이어서 ([0-9a-f]+)\]')   # 이어 묻기 — 그 문의의 사진 초안 칸 fu-<id>


class AskError(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def well_formed(v):
    """본문 글 칸의 홀로 선 서로게이트를 U+FFFD 로 (1.0.43 r48 F213) — 막대가 이모지를 반으로 잘라 보내면 asks.md 쓰기가 UnicodeEncodeError 였다.
    Node 판 loadsBytes 의 wellFormed 와 같은 바이트(온전한 쌍은 그 글자로, 홀로 선 것 하나마다 U+FFFD 하나)"""
    if isinstance(v, str):
        return v.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'replace') if SURR.search(v) else v
    if isinstance(v, list):
        return [well_formed(x) for x in v]
    if isinstance(v, dict):
        return {well_formed(k): well_formed(x) for k, x in v.items()}
    return v


def body_loads(raw):
    """요청 본문 JSON — json.loads 뒤 well_formed. ValueError 는 그대로"""
    return well_formed(json.loads(raw))


def decode_images(images):
    """data URL 목록 → [(확장자, 바이트)…]. 모양이 틀리면 AskError 400"""
    if not isinstance(images, list) or not all(isinstance(x, str) and x.startswith('data:image/') for x in images):
        raise AskError(400, 'images')
    decoded = []
    for data_url in images:
        head, _, data = data_url.partition(',')
        try:
            if len(data) % 4:   # 패딩이 모자라거나 넘치면 거절 — 파이썬 버전과 상관없이 Node 판과 같은 뜻 (r49 K5)
                raise ValueError('padding')
            decoded.append(('png' if 'image/png' in head else 'jpg', base64.b64decode(data, validate=True)))
        except ValueError:
            raise AskError(400, 'image-data')
    return decoded


def source_spec(spec):
    """'15127=feat-newsletter' · 'localhost:15127=이름' → (열쇠, 이름)"""
    key, _, label = str(spec).partition('=')
    if not key.strip() or not label.strip():
        raise SystemExit(f'--source 는 포트=이름 꼴이다: {spec}')
    return key.strip().lower(), label.strip()


def also_spec(spec):
    """'이름=문의폴더[:답폴더]' → (이름, 문의폴더, 답폴더)"""
    label, _, dirs = spec.partition('=')
    asks, _, notes = dirs.partition(':')
    if not label or not asks:
        raise SystemExit(f'--also 는 이름=문의폴더[:답폴더] 꼴이다: {spec}')
    return label.strip(), os.path.expanduser(asks), os.path.expanduser(notes or asks)


class Receiver:
    """수신기 한 개의 설정과 상태. Handler 는 self.server.rx 로 닿는다."""

    def __init__(self, port, origins, folder, project='', keep=False, also=(), version='', releases_dir=None, on_ask='',
                 forge_dir='', on_forge='', sources=(), sources_file=None, server_logs=(), server_log_lines=None, log_root=None, activity=True,
                 link=False, link_root=None, trace=True, trace_keep=trace_mod.KEEP_DEFAULT, usage=True, usage_root=None):
        self.port = port
        # 활동 기록 (1.0.43) — 막대가 /ping 의 activity 를 보고 따른다. 기본 켬(로컬 전용 도구)
        self.activity = bool(activity)
        self.activity_lock = threading.Lock()
        self.trace = bool(trace)   # 진단 기록 (1.0.46) — 끄면 /ping caps 에서 빠지고 POST 는 404 · 수신기도 안 쓴다
        self.tracer = trace_mod.Tracer(folder, self.trace, trace_keep)
        self.usage = bool(usage) and not usage_mod.off_env()   # 토큰 · 계정 기록 (1.0.46) — 대화 기록을 읽기만. 끄면 수집 안 함
        self.usage_root = usage_root or serverlog.project_root(folder)
        self.activity_bids = ActRecent()   # 최근 받은 묶음 id (r48 R3) — 메모리만, 다시 켜면 비어 있다
        # 서버 로그 꼬리 (1.0.41) — 문의마다 이 파일들에서 실패 시각 근처 줄을 붙인다. 허용 폴더(log_root) 밖은 읽지 않는다
        self.server_logs = [str(x) for x in server_logs if str(x).strip()]
        self.server_log_lines = serverlog.clamp_lines(server_log_lines if server_log_lines is not None else serverlog.DEFAULT_LINES)
        self.log_root = log_root or serverlog.project_root(folder)
        # 출처 이름표 (1.0.12) — 인자로 준 것이 sources.json 보다 이긴다. 파일은 바뀔 때마다 다시 읽는다(수신기를 다시 켜지 않고 워크트리를 더한다)
        self.sources = dict(sources)
        self.sources_file = os.path.expanduser(sources_file) if sources_file else os.path.join(folder, 'sources.json')
        self._sf = (None, {})
        self.any_local = any(o.strip().lower() == 'local' for o in origins)
        self.origins = tuple(o.rstrip('/') for o in origins if o.strip().lower() != 'local')
        self.dir = folder
        self.project = project
        self.keep = keep
        self.also = list(also)
        self.version = version or ''
        self.releases = str(releases_dir)
        self.on_ask = on_ask or ''
        # 막대의 「!」 문의 — 이 프로젝트 세션이 아니라 forge 세션이 받는다. 기록은 --also 처럼 같이 보인다(답 · 완료 표시)
        self.forge_dir = os.path.expanduser(forge_dir) if forge_dir else ''
        self.on_forge = on_forge or ''
        if self.forge_dir and not any(os.path.abspath(a[1]) == os.path.abspath(self.forge_dir) for a in self.also):
            self.also.append(('forge', self.forge_dir, self.forge_dir))
        self.taken = threading.Lock()
        self.write_lock = threading.Lock()
        self.draft_seq = {}   # (사이트, 칸) → 마지막으로 받은 사진 초안 seq — 늦게 도착한 옛 저장을 버린다 (1.0.20)
        # 연동 (link 1) — link=auto 면 같은 프로젝트 폴더의 Atelier 를 찾는다. atelier = 찾은 출처(없으면 '')
        self.link = bool(link)
        self.link_root = link_root or self.log_root
        self.caps = [c for c in CAPS if (c != 'activity' or self.activity) and (c != 'trace' or self.trace)]
        self.nonce = os.urandom(8).hex()
        self.started = datetime.datetime.now().isoformat(timespec='seconds')
        self.atelier = ''
        self.link_origins = ()
        self.link_hosts = ()
        self._set_ping()
        self.self_origins = (f'http://127.0.0.1:{port}', f'http://localhost:{port}')
        # /shot/ 이 읽어도 되는 자리 — 시작할 때 한 번 realpath 로 고정한다. 그 뒤 asks 폴더를 바깥 링크로 바꿔도 따라가지 않는다
        # (시작 때부터 정상 링크 아래에 있던 기록 폴더 — 예: note/study/admin-kokbar — 는 푼 자리로 고정되어 통과)
        self.shot_roots = tuple(os.path.realpath(os.path.join(d, 'asks')) for d in (folder, *[a[1] for a in self.also]))

    def _set_ping(self):
        self.ping_obj = {'ok': True, 'tool': 'kokbar', 'v': PROTOCOL, 'project': self.project, 'server': __version__, 'activity': self.activity,
                         'caps': self.caps, 'atelier': bool(self.atelier), 'nonce': self.nonce}
        self.ping = json.dumps(self.ping_obj, ensure_ascii=False).encode()

    def set_atelier(self, origin):
        """찾은 Atelier 출처로 바꾼다 — 허용 목록 · /ping 을 같이"""
        if origin == self.atelier:
            return
        self.atelier = origin
        self.tracer.emit('link.state', ok=True, why='up' if origin else 'off')
        self.link_origins = (origin, origin.replace('://127.0.0.1:', '://localhost:', 1)) if origin else ()
        self.link_hosts = tuple(o.split('://', 1)[1] for o in self.link_origins)
        self._set_ping()

    def run_file(self):
        return os.path.join(self.dir, RUN_FILE)

    def write_run(self):
        """<문의 폴더>/.run/kokbar.json — 바꿔치기로. 못 써도 받기는 그대로(연동 찾기만 안 된다)"""
        path = self.run_file()
        obj = {'tool': 'kokbar', 'version': __version__, 'link': LINK, 'port': self.port, 'pid': os.getpid(), 'project': self.project,
               'nonce': self.nonce, 'started': self.started, 'caps': self.caps}
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            ign = os.path.join(os.path.dirname(path), '.gitignore')
            if not os.path.exists(ign):
                with open(ign, 'w', encoding='utf-8') as f:
                    f.write('*\n')
            tmp = f'{path}.{os.getpid()}.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(json.dumps(obj, ensure_ascii=False) + '\n')
            os.replace(tmp, path)
        except OSError:
            sys.stderr.write(f'실행 파일 {path} 를 쓰지 못했다 — 받기는 그대로, Atelier 가 이 수신기를 못 찾는다\n')

    def remove_run(self):
        """깨끗이 끝날 때 — 실행 파일이 내 것(nonce)일 때만 지운다. 뒤에 켜진 다른 수신기의 것은 그대로"""
        path = self.run_file()
        try:
            with open(path, encoding='utf-8') as f:
                cur = json.load(f)
            if isinstance(cur, dict) and cur.get('nonce') == self.nonce:
                os.remove(path)
        except (OSError, ValueError):
            pass

    def probe_link(self):
        if self.link:
            self.set_atelier(atelier_probe(self.link_root, self.project))

    def source_map(self):
        try:
            mt = os.stat(self.sources_file).st_mtime_ns
        except OSError:
            return self.sources
        if self._sf[0] != mt:
            try:
                with open(self.sources_file, encoding='utf-8') as f:
                    raw = json.load(f)
                got = {str(k).strip().lower(): str(v).strip() for k, v in raw.items() if not str(k).startswith('_') and str(v).strip()} \
                    if isinstance(raw, dict) else {}
            except (OSError, ValueError) as e:
                sys.stderr.write(f'sources.json 을 읽지 못했다 ({e!r}) — 인자로 준 이름표만 쓴다\n')
                got = {}
            self._sf = (mt, got)
        return {**self._sf[1], **self.sources}

    def label_of(self, origin):
        """'localhost:15127' → 이름표의 이름(호스트:포트 → 포트 순으로 찾음). 없으면 ''"""
        if not origin:
            return ''
        m = self.source_map()
        return m.get(origin.lower()) or m.get(records.port_of(origin)) or ('Atelier' if origin.lower() in self.link_hosts else '')   # 찾은 Atelier 의 기본 이름 (link 1)

    def origin_ok(self, origin):
        return origin in self.origins or origin in self.link_origins or (self.any_local and bool(LOCAL_ORIGIN.match(origin or '')))

    def mode(self):
        return 'continuous' if self.keep else 'once'

    # ── 새 문의 알림 ────────────────────────────────
    def run_on_ask(self, ask, cmd=None, folder=None):
        """--on-ask(forge 문의는 --on-forge) 명령을 셸로 띄우고 표준입력에 새 문의 JSON 한 개를 넣는다. 기다리지 않는다 — 실패해도 받기는 그대로."""
        cmd = self.on_ask if cmd is None else cmd
        folder = folder or self.dir
        if not cmd:
            return
        payload = dict(ask, project=self.project, dir=os.path.abspath(folder), at=datetime.datetime.now().isoformat(timespec='seconds'))
        try:
            p = subprocess.Popen(cmd, shell=True, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                 cwd=os.path.abspath(folder), start_new_session=True)
            p.stdin.write(json.dumps(payload, ensure_ascii=False).encode() + b'\n')
            p.stdin.close()
        except OSError as e:
            sys.stderr.write(f'{"--on-forge" if folder != self.dir else "--on-ask"} 를 띄우지 못했다: {e!r}\n')

    def rebuild_page(self):
        """기록 폴더에 asks_history.py 가 있으면(관리자 앱 기록) asks.html 을 다시 만든다. 실패해도 받기는 그대로."""
        script = os.path.join(self.dir, 'asks_history.py')
        if not os.path.isfile(script):
            return
        try:
            subprocess.run([sys.executable, script, '--dir', os.path.abspath(self.dir)], cwd=os.path.abspath(self.dir),
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=20, check=True)
        except Exception as e:     # noqa: BLE001
            sys.stderr.write(f'asks.html 을 다시 만들지 못했다: {e!r}\n')


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = 'kokbar/' + __version__
    _tr = False   # 이 요청의 거절 · 오류를 이미 진단 기록에 남겼나
    timeout = 30   # 소켓 읽기 시간 제한(초) — 본문을 덜 보내고 붙잡는 연결을 끊는다

    @property
    def rx(self):
        return self.server.rx

    def allowed(self):
        return self.rx.origin_ok(self.headers.get('Origin', ''))

    def cors(self):
        if self.allowed():
            self.send_header('Access-Control-Allow-Origin', self.headers.get('Origin'))
            self.send_header('Access-Control-Allow-Private-Network', 'true')
            self.send_header('Vary', 'Origin')
            if self.rx.project:   # 1.0.41 — 막대가 ping 사이에 바뀐 다른 프로젝트 수신기의 응답을 쓰지 않게 (F152). 이름은 %-인코딩
                self.send_header('X-Kokbar-Project', quote(self.rx.project, safe=''))
                self.send_header('Access-Control-Expose-Headers', 'X-Kokbar-Project')

    def log_message(self, fmt, *args):
        pass

    def send_response(self, code, message=None):
        if code >= 400 and not self._tr:   # 4xx · 5xx 응답은 모두 진단 기록에 (1.0.46)
            self.tr_emit('ask.reject' if code < 500 else 'rx.error', ok=False, st=code, why=f'http-{code}')
        super().send_response(code, message)

    def tr_emit(self, ev, **f):
        self._tr = True
        self.rx.tracer.emit(ev, **f)

    def trace_origin(self):
        """허용 안 된 origin 의 요청(ping 포함)은 거절 한 줄(why=origin) — 같은 origin 은 1분에 한 줄"""
        o = self.headers.get('Origin', '') if getattr(self, 'headers', None) else ''
        if o and not self.rx.origin_ok(o):
            self._tr = True
            self.rx.tracer.reject_origin(o, records.origin_host(o))

    def reply(self, code, body=b'{"ok":true}', ctype='application/json', extra=()):
        self.send_response(code)
        self.cors()
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def json(self, code, obj):
        self.reply(code, json.dumps(obj, ensure_ascii=False).encode())

    def do_OPTIONS(self):
        self.trace_origin()
        self.send_response(204)
        self.cors()
        self.send_header('Access-Control-Allow-Methods', 'GET, POST')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    # ── GET ─────────────────────────────────────────
    def do_GET(self):
        self.trace_origin()
        u = urlparse(self.path)
        p = u.path
        if p == '/history':
            if not self.allowed():
                self.send_error(403)
                return
            qs = parse_qs(u.query)
            try:
                limit = max(1, min(500, int(qs.get('limit', ['30'])[0])))
            except ValueError:
                limit = 30
            kind = qs.get('kind', [''])[0]
            source = qs.get('source', [''])[0].strip()
            path = qs.get('path', [''])[0].strip()[:300]
            q = qs.get('q', [''])[0].strip()[:200]
            if qs.get('star', [''])[0] == '1':
                limit = None   # 별 단 문의는 csh 가 고른 것만이라 통째로 — 끊으면 끊긴 뒤의 별이 꺼진 것으로 보인다 (codex 1.0.29)
            self.reply(200, json.dumps(dict(records.read_history(self.rx.dir, limit, kind if kind in KINDS else None, () if qs.get('own', [''])[0] == '1' else self.rx.also,   # own=1 — --also 를 자르기 전에 뺀다 (화면 표시 1.0.34)
                                                                 source=source or None, label_of=self.rx.label_of,
                                                                 path=path or None, q=q or None,
                                                                 star=qs.get('star', [''])[0] == '1',
                                                                 open_only=qs.get('open', [''])[0] == '1',   # 열린 것 전부 (1.0.38 업무 칩)
                                                                 ids=[x for x in qs.get('ids', [''])[0].split(',') if re.fullmatch(r'[0-9a-z-]{1,40}', x)][:200] if 'ids' in qs else None), ok=True),   # 별 목록은 상한 없이 통째로 (1.0.29)
                                       ensure_ascii=False).encode())
            return
        if p == '/context':
            if not self.allowed():
                self.send_error(403)
                return
            qs = parse_qs(u.query)
            ask = qs.get('id', [''])[0].strip()
            if not ask:
                self.json(400, {'ok': False, 'reason': 'id'})
                return
            chain = records.ask_chain(self.rx.dir, ask, qs.get('src', [''])[0].strip(), self.rx.also)
            if chain is None:
                self.json(404, {'ok': False, 'reason': 'not-found'})
                return
            self.json(200, {'ok': True, 'id': ask, 'chain': chain})
            return
        if p == '/draft':
            if not self.allowed():
                self.send_error(403)
                return
            w = parse_qs(u.query).get('w', [''])[0]
            if not drafts.valid(w):
                self.json(400, {'ok': False, 'reason': 'where'})
                return
            self.json(200, {'ok': True, 'images': drafts.load(self.rx.dir, self.headers.get('Origin', ''), w)})
            return
        if p.startswith('/shot/'):
            self.shot(p)
            return
        if p == '/notes':
            if not self.allowed():
                self.send_error(403)
                return
            self.reply(200, json.dumps({'ok': True, 'notes': records.read_notes(self.rx.dir, also=self.rx.also)}, ensure_ascii=False).encode())
            return
        if p == '/ping':
            # 되돌림 번호 (1.0.42 F154) — 막대가 ?n=<영숫자 1~40> 을 실으면 그대로 돌려준다. 서비스 워커 캐시 · 프록시가 옛 응답을 줘도 막대가 가려낸다
            n = parse_qs(u.query).get('n', [''])[0]
            if re.fullmatch(r'[A-Za-z0-9]{1,40}', n, re.A):
                self.reply(200, json.dumps({**self.rx.ping_obj, 'n': n}, ensure_ascii=False).encode())
                return
            self.reply(200, self.rx.ping)
            return
        if p == '/events':   # 업무 사건 피드 (1.0.39) — docs/work-notify.md
            if not self.allowed():
                self.send_error(403)
                return
            since = parse_qs(u.query).get('since', [''])[0]
            since = int(since) if re.fullmatch(r'[0-9]{1,12}', since) else None
            self.json(200, records.read_events(self.rx.dir, since))   # 파일 잠금(events.jsonl) 안에서 맞춘다 — 문의 저장 잠금은 안 잡는다(바쁜 저장에 막히지 않게)
            return
        if p == '/about':
            if not self.allowed():
                self.send_error(403)
                return
            self.json(200, self.about(parse_qs(u.query).get('script', [''])[0]))
            return
        if p.startswith('/v/') or p in ('/kokbar.js', '/kokbar.mjs', '/kokbar.d.ts', '/early.js'):
            self.script(p)
            return
        if p in ('/inbox', '/inbox/'):
            if not self.local_page():
                return
            self.reply(200, inbox.page(self.rx).encode(), 'text/html; charset=utf-8',
                       (('Cache-Control', 'no-store'), ('X-Frame-Options', 'DENY'),
                        ('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'")))
            return
        if p == '/inbox/data':
            if not self.local_page():
                return
            self.reply(200, json.dumps(inbox.data(self.rx), ensure_ascii=False).encode(), 'application/json; charset=utf-8',
                       (('Cache-Control', 'no-store'),))
            return
        if p in ('/activity', '/activity/'):   # 활동 기록 화면 (1.0.43) — 막대의 링크(다른 화면에서 연 탐색)도 열린다. 자료는 같은 출처만
            if not self.local_page(navigate=True):
                return
            self.reply(200, activity.page(self.rx).encode(), 'text/html; charset=utf-8',
                       (('Cache-Control', 'no-store'), ('X-Frame-Options', 'DENY'),
                        ('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'")))
            return
        if p == '/activity/data':
            if not self.local_page():
                return
            qs = parse_qs(u.query)
            pg, an = qs.get('page', [''])[0], qs.get('n', [''])[0]   # n — 「더 보기」 기준점(첫 쪽의 total, r48 R8)
            self.reply(200, json.dumps(activity.data(self.rx, qs.get('day', [''])[0], qs.get('path', [''])[0][:300],
                                                     int(pg) if re.fullmatch(r'[0-9]{1,7}', pg) else 1,
                                                     int(an) if re.fullmatch(r'[0-9]{1,9}', an) else None), ensure_ascii=False).encode(),
                       'application/json; charset=utf-8', (('Cache-Control', 'no-store'),))
            return
        if p in ('/trace', '/trace/'):   # 진단 기록 화면 (1.0.46) — 활동 기록과 같은 규칙
            if not self.local_page(navigate=True):
                return
            self.reply(200, trace_mod.page().encode(), 'text/html; charset=utf-8',
                       (('Cache-Control', 'no-store'), ('X-Frame-Options', 'DENY'),
                        ('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'")))
            return
        if p == '/trace/data':
            if not self.local_page():
                return
            qs = parse_qs(u.query)
            pg, an = qs.get('page', [''])[0], qs.get('n', [''])[0]
            self.reply(200, json.dumps(trace_mod.data(self.rx.dir, self.rx.project, self.rx.trace, qs.get('day', [''])[0], qs.get('id', [''])[0][:80],
                                                      qs.get('errors', [''])[0] == '1', qs.get('at', [''])[0][:5],
                                                      int(pg) if re.fullmatch(r'[0-9]{1,7}', pg) else 1,
                                                      int(an) if re.fullmatch(r'[0-9]{1,9}', an) else None), ensure_ascii=False).encode(),
                       'application/json; charset=utf-8', (('Cache-Control', 'no-store'),))
            return
        if p in ('/usage', '/usage/'):   # 토큰 · 계정 기록 화면 (1.0.46) — 진단 기록과 같은 규칙
            if not self.local_page(navigate=True):
                return
            self.reply(200, usage_mod.page().encode(), 'text/html; charset=utf-8',
                       (('Cache-Control', 'no-store'), ('X-Frame-Options', 'DENY'),
                        ('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'")))
            return
        if p == '/usage/data':
            if not self.local_page():
                return
            qs = parse_qs(u.query)
            if self.rx.usage:
                usage_mod.kick(self.rx.dir, self.rx.usage_root)   # 열 때마다 뒤에서 한 번 — 기다리지 않는다
            dn = qs.get('days', [''])[0]
            self.reply(200, json.dumps(usage_mod.data(self.rx.dir, self.rx.project, self.rx.usage, qs.get('day', [''])[0][:10],
                                                      int(dn) if re.fullmatch(r'[0-9]{1,3}', dn) else 0, __version__), ensure_ascii=False).encode(),
                       'application/json; charset=utf-8', (('Cache-Control', 'no-store'),))
            return
        self.send_error(404)


    def shot(self, p):
        # 문의에 붙은 화면 사진. <img> 는 Origin 을 보내지 않으므로 Referer 가 허용 origin(또는 /inbox)일 때만 내준다
        name = os.path.basename(unquote(p[len('/shot/'):]))
        ref = self.headers.get('Referer', '')
        rx = self.rx
        path = next((x for x in (os.path.join(d, 'asks', name) for d in (rx.dir, *[a[1] for a in rx.also])) if os.path.isfile(x)),
                    os.path.join(rx.dir, 'asks', name))
        u = urlparse(ref)
        ok_ref = any(ref == o or ref.startswith(o + '/') for o in rx.origins + rx.link_origins) or \
            (rx.any_local and bool(u.scheme and u.netloc) and rx.origin_ok(f'{u.scheme}://{u.netloc}')) or \
            any(ref.startswith(o + '/inbox') for o in rx.self_origins)
        if not ok_ref or not name or not os.path.isfile(path):
            self.send_error(403 if name and os.path.isfile(path) else 404)
            return
        real = os.path.realpath(path)
        if os.path.islink(path) or not any(real.startswith(r + os.sep) for r in rx.shot_roots):
            self.send_error(403)   # 심볼릭 링크로 기록 폴더 밖을 읽지 않는다
            return
        with open(path, 'rb') as f:
            data = f.read()
        self.send_response(200)
        self.send_header('Content-Type', 'image/png' if name.lower().endswith('.png') else 'image/jpeg')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'private, max-age=3600')
        self.end_headers()
        self.wfile.write(data)

    def about(self, script=''):
        """막대의 「!」 — 지금 이 막대가 어디에 붙어 있고 어느 판인지"""
        rx = self.rx
        vs = releases.versions(rx.releases)
        return {'ok': True, 'project': rx.project, 'dir': os.path.abspath(rx.dir), 'server': __version__, 'v': PROTOCOL,
                'version': rx.version, 'latest': vs[-1] if vs else '', 'releases': vs,
                'also': [{'name': a[0], 'dir': os.path.abspath(a[1])} for a in rx.also if a[0] != 'forge' or not rx.forge_dir],
                'forge': os.path.abspath(rx.forge_dir) if rx.forge_dir else '',
                # 1.0.37 — forge 세션이 받는가(--on-forge) · 아직 열린 「콕바 업데이트 해줘」 문의 (막대가 같은 요청을 또 보내지 않게)
                'forge_handler': bool(rx.on_forge), 'forge_updates': forge_updates(rx.forge_dir, script),
                'links': {'atelier': rx.atelier}}   # 연동 (link 1) — 찾은 Atelier 화면 주소(없으면 ''). 막대의 카드 칩이 <주소>/#card=<id> 로 연다

    def script(self, p):
        """GET /v/<버전>/<파일> · /kokbar.js(고정 버전). 버전 파일은 바뀌지 않으므로 오래 캐시, latest 는 매번 확인."""
        if p.startswith('/v/'):
            parts = p[3:].split('/')
            if len(parts) != 2:
                self.send_error(404)
                return
            version, name = parts
        else:
            version, name = self.rx.version, p.lstrip('/')
            if not version:
                self.reply(404, json.dumps({'ok': False, 'reason': 'no-version',
                                            'message': '고정 버전이 없다 — kokbar serve --version 1.0.0 (또는 /v/<버전>/kokbar.js)'},
                                           ensure_ascii=False).encode())
                return
        path = releases.resolve(self.rx.releases, version, name)
        if not path:
            self.send_error(404)
            return
        data = path.read_bytes()
        etag = '"' + hashlib.sha256(data).hexdigest()[:32] + '"'
        cache = 'no-cache' if version == 'latest' or not p.startswith('/v/') else 'public, max-age=31536000, immutable'
        extra = [('ETag', etag), ('Cache-Control', cache), ('X-Kokbar-Version', path.parent.name),
                 ('Cross-Origin-Resource-Policy', 'cross-origin')]
        if self.headers.get('If-None-Match') == etag:
            self.send_response(304)
            for k, v in extra:
                self.send_header(k, v)
            self.end_headers()
            return
        self.reply(200, data, JS_TYPES[name], extra)

    def local_page(self, navigate=False):
        """/inbox — 이 컴퓨터에서 이 수신기 주소로 연 것만. Host 를 봐서 DNS 바꿔치기(rebinding)를 막는다.
        navigate — 화면 HTML 은 다른 화면의 링크로 연 탐색(Sec-Fetch-Mode navigate · Dest document)도 받는다. 읽어 가는 요청(fetch)은 아니다 (1.0.43)"""
        host = self.headers.get('Host', '')
        if f'http://{host}' not in self.rx.self_origins:
            self.send_error(403)
            return False
        nav = navigate and self.headers.get('Sec-Fetch-Mode') == 'navigate' and self.headers.get('Sec-Fetch-Dest') == 'document'
        if not nav and self.headers.get('Sec-Fetch-Site') not in (None, 'same-origin', 'none'):
            self.send_error(403)
            return False
        return True

    # ── POST ────────────────────────────────────────
    def do_POST(self):
        self.trace_origin()
        if self.path == '/inbox/say':
            self.inbox_say()
            return
        rx = self.rx
        if self.path == '/forge' and self.allowed():
            self.forge_ask()
            return
        if self.path == '/draft' and self.allowed():
            self.save_draft()
            return
        if self.path == '/done' and self.allowed():
            self.bar_done()
            return
        if self.path == '/star' and self.allowed():
            self.bar_star()
            return
        if self.path == '/activity' and self.allowed():
            self.post_activity()
            return
        if self.path == '/trace' and self.allowed():
            self.post_trace()
            return
        if self.path != '/ask' or not self.allowed():
            self.send_error(403)
            return
        if not rx.keep and not rx.taken.acquire(blocking=False):
            self.reply(503, b'{"ok":false,"reason":"busy"}')
            return
        try:
            ask = self.read_ask()
        except AskError as e:
            if not rx.keep:
                rx.taken.release()
            self.tr_emit('ask.reject', ok=False, st=e.code, why=e.reason)
            self.reply(e.code, json.dumps({'ok': False, 'reason': e.reason}).encode())
            return
        except Exception as e:     # noqa: BLE001 — 디스크 · 디코딩 등
            self.tr_emit('rx.error', ok=False, st=500, why='save')
            if not rx.keep:
                rx.taken.release()
            sys.stderr.write(f'문의를 저장하지 못했다: {e!r}\n')
            self.reply(500, b'{"ok":false,"reason":"save"}')
            return
        rx.tracer.emit('ask.dup' if ask.get('dup') else 'ask.recv', id=ask['id'], cid=getattr(self, 'cid', None), ok=True)
        if ask.get('dup'):
            # 이미 받은 문의 — ASK 줄 · on-ask 를 다시 내지 않고, once 모드도 끝내지 않는다 (1.0.37)
            if not rx.keep:
                rx.taken.release()
            self.json(200, {'ok': True, 'id': ask['id'], 'dup': True})
            return
        # 기록이 끝났으면 세션에 먼저 알린다 — 브라우저 응답이 실패해도 ASK 는 나가고 once 모드는 끝난다
        print('ASK ' + json.dumps(ask, ensure_ascii=False), flush=True)
        rx.run_on_ask(ask)
        try:
            self.json(200, {'ok': True, 'id': ask['id']})   # 1.0.37 — 막대 알림 「접수 <id 앞 6>」
        except OSError:
            pass
        if not rx.keep:
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    def read_body(self):
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            raise AskError(400, 'length')
        if length < 0:
            raise AskError(400, 'length')
        if length > MAX_BODY:
            raise AskError(413, 'too-large')
        try:
            body = body_loads(self.rfile.read(length) or b'{}')
        except ValueError:
            raise AskError(400, 'json')
        if not isinstance(body, dict):
            raise AskError(400, 'shape')
        return body

    def save_draft(self):
        """POST /draft — 막대 · 채팅에 붙인 사진을 보내기 전까지 drafts/ 에 둔다 (새로고침해도 남게)"""
        try:
            body = self.read_body()
            w = body.get('w')
            images = body.get('images') or []
            if not drafts.valid(w) or not isinstance(images, list) or len(images) > drafts.MAX_IMAGES:
                raise AskError(400, 'shape')
            decoded = decode_images(images)
        except AskError as e:
            self.json(e.code, {'ok': False, 'reason': e.reason})
            return
        seq = body.get('seq')
        seq = seq if isinstance(seq, (int, float)) and not isinstance(seq, bool) else None
        try:
            with self.rx.write_lock:
                # seq(1.0.20) — 이 칸에 이미 더 새 쓰기(또는 보낸 문의의 지우기)가 있었으면 이 저장은 늦게 온 옛것이라 버린다
                key = (drafts.slug(self.headers.get('Origin', '')), w)
                if seq is not None and seq <= self.rx.draft_seq.get(key, float('-inf')):
                    self.json(200, {'ok': True, 'stale': True})
                    return
                if seq is not None:
                    self.rx.draft_seq[key] = seq
                n = drafts.save(self.rx.dir, self.headers.get('Origin', ''), w, decoded)
        except OSError as e:
            sys.stderr.write(f'임시 저장 사진을 쓰지 못했다: {e!r}\n')
            self.json(500, {'ok': False, 'reason': 'save'})
            return
        self.json(200, {'ok': True, 'images': n})

    def bar_done(self):
        """POST /done — 화면을 보는 사람이 문의를 끝냈다고 표시한다. asks.md 를 [x] 로 · notes.jsonl 에 완료 한 줄(by=bar)"""
        rx = self.rx
        try:
            length = int(self.headers.get('Content-Length') or 0)
            body = body_loads(self.rfile.read(length) or b'{}') if 0 <= length <= 64 * 1024 else None
        except ValueError:
            body = None
        if not isinstance(body, dict) or not str(body.get('ask', '')):
            self.json(400, {'ok': False, 'reason': 'shape'})
            return
        ask = str(body['ask'])
        text = body.get('text')
        text = ('' if text is None else str(text)).strip()[:2000] or '화면에서 완료 처리'   # null 은 빈 글 (r48 F214 — 「None」 으로 남았다)
        folder = next((d for d in (rx.dir, rx.forge_dir) if d and ask in {x['id'] for x in records.read_asks(d)}), '')
        if not folder:
            other = any(ask in {x['id'] for x in records.read_asks(a[1])} for a in rx.also)
            self.json(403 if other else 404, {'ok': False, 'reason': 'read-only' if other else 'not-found'})
            return
        from . import say as say_mod
        with rx.write_lock:
            r = say_mod.say(text, ask=ask, kind='완료', asks_dir=folder, notes=os.path.join(folder, 'notes.jsonl'), by='bar', trace_on=False)
        rx.tracer.emit('ask.done', id=ask, ok=bool(r['marked']), why='bar')
        self.json(200, {'ok': True, 'marked': r['marked']})

    def post_activity(self):
        """POST /activity — 막대가 모은 활동 묶음 (1.0.43). 하루 파일에 붙이고 {saved, bad, dropped}"""
        rx = self.rx
        if not rx.activity:
            self.json(404, {'ok': False, 'reason': 'off'})
            return
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = -1
        if length < 0:
            self.json(400, {'ok': False, 'reason': 'length'})
            return
        if length > activity.MAX_BODY:
            self.json(413, {'ok': False, 'reason': 'too-large'})
            return
        try:
            body = body_loads(self.rfile.read(length) or b'{}')
        except ValueError:
            self.json(400, {'ok': False, 'reason': 'json'})
            return
        now = datetime.datetime.now()
        try:
            rows, good, bad = activity.rows_of(body, rx.project, now, records.origin_host(self.headers.get('Origin', '')))
        except activity.BodyError as e:
            self.json(e.code, {'ok': False, 'reason': e.reason})
            return
        bid = activity.bid_of(body)
        try:
            with rx.activity_lock:
                if bid and bid in rx.activity_bids:   # 같은 묶음을 다시 보냄(저장 뒤 응답만 끊김) — 한 번만 (r48 R3)
                    self.json(200, {'ok': True, 'saved': 0, 'bad': 0, 'dropped': 0, 'dup': True})
                    return
                dropped = activity.save(rx.dir, rows, good, now)
                if bid:
                    rx.activity_bids.add(bid)
        except OSError as e:
            sys.stderr.write(f'활동 기록을 쓰지 못했다: {e!r}\n')
            self.json(500, {'ok': False, 'reason': 'save'})
            return
        self.json(200, {'ok': True, 'saved': good - dropped, 'bad': bad, 'dropped': dropped})

    def trace_reject(self, code, reason):
        """POST /trace 거절 — 기록 줄의 why 는 응답 reason 과 같다(json · shape · project · length · too-large · too-many), http-NNN 은 그 밖의 4xx"""
        self.tr_emit('ask.reject', ok=False, st=code, why=reason)
        self.json(code, {'ok': False, 'reason': reason})

    def post_trace(self):
        """POST /trace — 막대가 모은 진단 사건 묶음 (1.0.46). 하루 파일에 붙이고 {saved, bad}"""
        rx = self.rx
        if not rx.trace:
            self.json(404, {'ok': False, 'reason': 'off'})
            return
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = -1
        if length < 0:
            self.trace_reject(400, 'length')
            return
        if length > trace_mod.MAX_BODY:
            self.trace_reject(413, 'too-large')
            return
        try:
            body = body_loads(self.rfile.read(length) or b'{}')
        except ValueError:
            self.trace_reject(400, 'json')
            return
        now = datetime.datetime.now()
        try:
            rows, good, bad = trace_mod.rows_of(body, rx.project, int(now.timestamp() * 1000), records.origin_host(self.headers.get('Origin', '')))
        except trace_mod.BodyError as e:
            self.trace_reject(e.code, e.reason)
            return
        try:
            lost = rx.tracer.accept(rows, trace_mod.bid_of(body), now)
        except OSError as e:
            sys.stderr.write(f'진단 기록을 쓰지 못했다: {e!r}\n')
            self.tr_emit('rx.error', ok=False, st=500, why='save')
            self.json(500, {'ok': False, 'reason': 'save'})
            return
        if lost is None:   # 같은 묶음을 다시 보냄 — 한 번만
            self.json(200, {'ok': True, 'saved': 0, 'bad': 0, 'dup': True})
            return
        self.json(200, {'ok': True, 'saved': min(good, len(rows) - lost), 'bad': bad})

    def bar_star(self):
        """POST /star {ask, on} — 다시 보기 별표 (1.0.29). 이 프로젝트 · forge 기록의 문의만(--also 는 읽기만)"""
        rx = self.rx
        try:
            body = self.read_body()
        except AskError as e:
            self.json(e.code, {'ok': False, 'reason': e.reason})
            return
        ask = str(body.get('ask') or '')
        if not ask:
            self.json(400, {'ok': False, 'reason': 'shape'})
            return
        folder = next((d for d in (rx.dir, rx.forge_dir) if d and ask in {x['id'] for x in records.read_asks(d)}), '')
        if not folder:
            other = any(ask in {x['id'] for x in records.read_asks(a[1])} for a in rx.also)
            self.json(403 if other else 404, {'ok': False, 'reason': 'read-only' if other else 'not-found'})
            return
        with rx.write_lock:
            records.set_star(folder, ask, bool(body.get('on')))
        self.json(200, {'ok': True, 'star': bool(body.get('on'))})

    def forge_ask(self):
        """POST /forge — 콕바 자체 문의. forge 폴더에 쓰고 --on-forge 만 부른다(이 프로젝트 세션의 ASK 줄 · once 종료와 무관)"""
        rx = self.rx
        if not rx.forge_dir:
            self.json(404, {'ok': False, 'reason': 'no-forge'})
            return
        try:
            ask = self.read_ask(rx.forge_dir)
        except AskError as e:
            self.tr_emit('ask.reject', ok=False, st=e.code, why=e.reason)
            self.json(e.code, {'ok': False, 'reason': e.reason})
            return
        except Exception as e:     # noqa: BLE001
            self.tr_emit('rx.error', ok=False, st=500, why='save')
            sys.stderr.write(f'forge 문의를 저장하지 못했다: {e!r}\n')
            self.json(500, {'ok': False, 'reason': 'save'})
            return
        rx.tracer.emit('ask.dup' if ask.get('dup') else 'forge.recv', id=ask['id'], cid=getattr(self, 'cid', None), ok=True)
        if ask.get('dup'):
            self.json(200, {'ok': True, 'id': ask['id'], 'dup': True})
            return
        rx.run_on_ask(ask, rx.on_forge, rx.forge_dir)
        self.json(200, {'ok': True, 'id': ask['id']})

    def read_ask(self, folder=None):
        rx = self.rx
        folder = folder or rx.dir
        deadline = time.monotonic() + records.REQ_BUDGET
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            raise AskError(400, 'length')
        if length < 0:
            raise AskError(400, 'length')
        if length > MAX_BODY:
            raise AskError(413, 'too-large')
        try:
            body = body_loads(self.rfile.read(length) or b'{}')
        except ValueError:
            raise AskError(400, 'json')
        if not isinstance(body, dict):
            raise AskError(400, 'shape')
        if not isinstance(body.get('text', ''), str):   # null · 숫자 · 목록은 글이 없는 것으로 (퍼징 1.0.38 — 'None' 으로 저장되던 것)
            raise AskError(400, 'empty')
        text = records.defang(str(body.get('text', '')).strip())   # 글이 「화면 사진:」 · 「결과:」 줄을 흉내 내지 못하게 (1.0.18)
        if not text.strip():
            raise AskError(400, 'empty')
        decoded = decode_images(body.get('images') or [])
        # 종류 — 글 안의 「종류:」 줄 → 본문 kind → 요청 글로 추정 (기록을 읽을 때와 같은 해석)
        probe = records.ask_fields({'done': False, 'date': '', 'time': '', 'id': '-', 'lines': text.split('\n')})
        kind = body['kind'] if probe['kind_guess'] and body.get('kind') in KINDS else probe['kind']
        text = records.with_kind_line(text, kind)
        now = datetime.datetime.now()
        cid = body.get('cid') if records.valid_cid(body.get('cid')) else None
        self.cid = cid

        def prepare():
            nonlocal text
            src = self.ask_source(folder, probe['request'], str(body.get('url', '')))
            text = records.with_source_lines(text, records.source_text(src['source'], src['origin']),
                                             records.source_text(src['from_label'], src['from']) if src['from'] != src['origin'] else '') \
                if src['origin'] else text
            ask_id = records.new_ask_id()
            shots = records.save_shots(folder, decoded, now, ask_id)
            if shots:
                text += '\n화면 사진:\n' + '\n'.join('  ' + p for p in shots)
            log = None
            if rx.server_logs and folder == rx.dir:   # 서버 로그 꼬리 (1.0.41) — forge 문의(막대 「!」)에는 안 붙인다
                try:
                    line, log = serverlog.attach(rx.server_logs, rx.log_root, rx.server_log_lines, folder, ask_id, now, serverlog.valid_fails(body.get('fails')))
                except Exception as e:     # noqa: BLE001 — 로그를 못 붙여도 문의는 받는다
                    line = f'서버 로그 없음: 오류({e.__class__.__name__})'
                text += '\n' + line
            ask = {'id': ask_id, 'kind': kind, 'text': text, 'url': str(body.get('url', '')), 'images': shots,
                   'source': src['source'] or src['origin'], 'origin': src['origin'], 'from': src['from'], 'parent': src['parent']}
            if log:
                ask['server_log'] = log
            return ask

        def commit(ask):
            os.makedirs(folder, exist_ok=True)
            records.append_ask(folder, ask['id'], ask['text'], now)

        def after(ask):
            if body.get('star') is True:   # 다시 보기 별표 (1.0.29)
                records.set_star(folder, ask['id'], True)
            self.clear_sent_draft(body, probe['request'])
        # 요청 마감 하나(시작 + 12초) — write_lock · cid 잠금 · 주인 명령 조회 모두 여기까지만, 넘으면 503 busy (codex 4차 P2)
        left = deadline - time.monotonic()
        if left <= 0 or not rx.write_lock.acquire(timeout=left):   # 마감이 지났으면 비어 있어도 잡지 않는다 (codex 5차 P2)
            sys.stderr.write('문의를 받지 못했다 — 요청 마감(12초) 안에 앞 저장이 끝나지 않았다\n')
            raise AskError(503, 'busy')
        try:
            # 같은 cid 는 cids.lock 안에서 한 번만 — 같은 폴더를 쓰는 다른 수신기(Node 판 포함)와도 (codex 검토 1~4차)
            ask = records.save_once(folder, cid, prepare, commit, deadline, after)
        except records.LockBusy as e:
            sys.stderr.write(f'문의를 받지 못했다 — {e}\n')
            raise AskError(503, 'busy')
        finally:
            rx.write_lock.release()
        if ask.get('dup'):
            return ask
        if folder == rx.dir:
            rx.rebuild_page()
        return ask

    def clear_sent_draft(self, body, request):
        """보낸 문의의 사진 초안을 수신기 쪽에서 지운다 (1.0.20) — 막대의 지우기 요청이 새로고침 · 이동으로 안 나가도,
        큰 사진 저장이 늦게 도착해도 되살아나지 않게. 자리는 본문 draft(ask · chat), 이어 묻기면 fu-<원래 문의 id>.
        draft_seq(보낸 순간 막대가 붙임)를 그 칸의 마지막 seq 로 남겨 그보다 옛 저장을 버린다. write_lock 안에서 부른다"""
        rx, origin = self.rx, self.headers.get('Origin', '')
        if not origin:
            return
        m = FU_ASK.match(request or '')
        where = f'fu-{m.group(1)}' if m else body.get('draft')
        if not drafts.valid(where):
            return
        seq = body.get('draft_seq')
        if not isinstance(seq, (int, float)) or isinstance(seq, bool):
            return   # 보낸 순간의 seq 가 없으면(옛 막대 · 나중에 쌓아 보낸 문의) 지금 칸에 새로 붙인 사진일 수 있어 건드리지 않는다
        key = (drafts.slug(origin), where)
        if rx.draft_seq.get(key, float('-inf')) > seq:
            return   # 보낸 뒤 그 칸에 새로 붙인 사진이 먼저 도착했다 — 그것은 이 문의의 것이 아니라 지우지 않는다 (1.0.37)
        rx.draft_seq[key] = seq
        try:
            drafts.save(rx.dir, origin, where, [])
        except OSError as e:
            sys.stderr.write(f'보낸 문의의 사진 초안을 지우지 못했다: {e!r}\n')

    def ask_source(self, folder, request, url):
        """이 문의의 출처 — 보낸 화면(Origin, 없으면 url)이 기본. 이어 묻기면 처음 문의의 출처를 물려받는다(실제로 친 화면은 from)."""
        rx = self.rx
        typed = records.origin_host(self.headers.get('Origin', '')) or records.origin_host(url)
        parent = records.parent_of(request)
        origin, label = typed, ''
        if parent:
            items = records.inherit_sources(records.read_asks(folder))
            p = next((x for x in items if x['id'] == parent), None)
            if p and p['origin']:
                origin, label = p['origin'], p['source']
        return {'origin': origin, 'source': label or rx.label_of(origin), 'from': typed,
                'from_label': rx.label_of(typed), 'parent': parent}

    def inbox_say(self):
        """사람이 /inbox 에서 답 · 완료. 자기 출처(이 수신기 주소)에서 온 요청만, --also 항목은 읽기만."""
        rx = self.rx
        if self.headers.get('Origin', '') not in rx.self_origins or f'http://{self.headers.get("Host", "")}' not in rx.self_origins:
            self.send_error(403)
            return
        try:
            length = int(self.headers.get('Content-Length') or 0)
            body = body_loads(self.rfile.read(length) or b'{}') if 0 <= length <= 1024 * 1024 else None
        except ValueError:
            body = None
        if not isinstance(body, dict):
            self.json(400, {'ok': False, 'reason': 'json'})
            return
        text = body.get('text')   # null 은 빈 글 (r48 F214)
        ask, text, kind = str(body.get('ask', '')), ('' if text is None else str(text)).strip(), str(body.get('kind', '진행'))
        if kind not in SAY_KINDS or not text or not ask:
            self.json(400, {'ok': False, 'reason': 'shape'})
            return
        own = {x['id'] for x in records.read_asks(rx.dir)}
        if ask not in own:
            other = any(ask in {x['id'] for x in records.read_asks(a[1])} for a in rx.also)
            self.json(403 if other else 404, {'ok': False, 'reason': 'read-only' if other else 'not-found'})
            return
        from . import say as say_mod
        r = say_mod.say(text, ask=ask, kind=kind, asks_dir=rx.dir, notes=os.path.join(rx.dir, 'notes.jsonl'), by='inbox', trace_on=False)
        rx.tracer.emit('note.say', id=ask, ok=True, why=trace_mod.SAY_WORD[kind])
        if r['marked'] and kind in ('완료', '안 함'):
            rx.tracer.emit('ask.done', id=ask, ok=True, why='inbox')
        self.json(200, {'ok': True, 'note': r['row'], 'marked': r['marked']})


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128   # 기본 5 — 탭 · 화면 여럿이 한꺼번에 붙으면 연결이 끊겼다 (1.0.32 부하 시뮬레이션). Node 판은 511


UPDATE_ASK = re.compile(r'^콕바 업데이트 해줘')
SCRIPT_LINE = re.compile(r'^스크립트:[ \t]*(.*)$', re.M)
SCRIPT_TAIL = ' (뒤 ?·# 값 생략)'


def script_key(s):
    """스크립트 주소 비교 열쇠 — 「 (뒤 ?·# 값 생략)」 꼬리를 떼고 첫 ? 또는 # 앞까지"""
    s = (s or '').strip()
    if s.endswith(SCRIPT_TAIL):
        s = s[:-len(SCRIPT_TAIL)]
    return re.split(r'[?#]', s, 1)[0].strip()


def forge_updates(folder, script=''):
    """forge 폴더의 열린(- [ ]) 「콕바 업데이트 해줘」 문의 중 이 스크립트의 것 — [{id, at(기록 시각 글), script(「스크립트:」 줄 값)}], 최신부터.
    script 가 없으면 빈 목록 — 남의 프로젝트 요청을 보이지 않게 (claude 검토 P3)"""
    key = script_key(script)
    if not folder or not key:
        return []
    out = []
    for x in records.read_asks(folder):
        if x['done'] or not UPDATE_ASK.match(x['request']):
            continue
        m = SCRIPT_LINE.search(x['raw'])
        val = m.group(1).strip() if m else ''
        if script_key(val) == key:
            out.append({'id': x['id'], 'at': x['at'], 'script': val})
    return out


def atelier_probe(root, project, timeout=1.0):
    """<root>/.devtools/data/run.json(Atelier 실행 파일) → 믿을 만하면 'http://127.0.0.1:<포트>', 아니면 ''.
    믿는 조건: tool atelier · port · pid 숫자 · project 가 이 수신기와 같음 · pid 살아 있음 · 그 /__at/ping 이 tool atelier ·
    같은 project · (nonce 를 실으면) 같은 nonce. Node 판 atelierProbe 와 같다"""
    try:
        with open(os.path.join(root, '.devtools', 'data', 'run.json'), encoding='utf-8') as f:
            run = json.load(f)
    except (OSError, ValueError):
        return ''
    if not isinstance(run, dict) or run.get('tool') != 'atelier':
        return ''
    port, pid, proj = run.get('port'), run.get('pid'), run.get('project', '')
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (port, pid)) or not 0 < port < 65536:
        return ''
    if not isinstance(proj, str) or proj != project or not records._pid_alive(pid):
        return ''
    try:
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
        try:
            c.request('GET', '/__at/ping')
            r = c.getresponse()
            ping = json.loads(r.read(65536)) if r.status == 200 else None
        finally:
            c.close()
    except (OSError, ValueError, http.client.HTTPException):
        return ''
    if not isinstance(ping, dict) or ping.get('tool') != 'atelier' or ping.get('project') != proj:
        return ''
    if 'nonce' in ping and ping['nonce'] != run.get('nonce'):
        return ''
    return f'http://127.0.0.1:{port}'


def link_loop(rx, stop):
    while not stop.wait(LINK_EVERY):
        try:
            rx.probe_link()
        except Exception as e:     # noqa: BLE001 — 찾기가 실패해도 받기는 그대로
            sys.stderr.write(f'Atelier 찾기 오류: {e!r}\n')


def _term(signum, frame):
    raise KeyboardInterrupt


def make_server(rx):
    httpd = Server(('127.0.0.1', rx.port), Handler)
    httpd.rx = rx
    return httpd


def serve(rx):
    """켜고 기다린다. 종료 코드를 돌려준다 (0 · 2). SIGTERM 도 Ctrl-C 처럼 깨끗이 끝낸다(실행 파일을 지우고 0)."""
    rx.probe_link()   # 켜기 전에 한 번 — READY 뒤 첫 /ping 부터 맞는 atelier
    try:
        httpd = make_server(rx)
    except OSError as e:
        sys.stderr.write(f'포트 {rx.port} 를 잡지 못했다 ({e.strerror}) — 누가 쓰고 있다. 다른 번호로 옮기지 않는다 · lsof -nP -iTCP:{rx.port} -sTCP:LISTEN\n')
        return 2
    main = threading.current_thread() is threading.main_thread()
    old = signal.signal(signal.SIGTERM, _term) if main else None
    stop = threading.Event()
    try:
        with httpd:
            rx.write_run()
            allowed = ', '.join(rx.origins + (('local(이 컴퓨터 전부)',) if rx.any_local else ()))   # f-string 안 같은 따옴표는 3.12+ 만 — 3.11 을 위해 밖에서
            rx.tracer.emit('serve.start', ok=True, v=__version__, why=rx.mode())
            print(f'READY http://127.0.0.1:{rx.port} · 허용 {allowed} · 기록 {rx.dir} · '
                  f'프로젝트 {rx.project or "-"} · {rx.mode()}', flush=True)
            if rx.usage:
                threading.Thread(target=usage_mod.loop, args=(rx.dir, rx.usage_root, stop), name='kokbar-usage-loop', daemon=True).start()
            if rx.link:
                threading.Thread(target=link_loop, args=(rx, stop), daemon=True).start()
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                pass
    finally:
        stop.set()
        rx.tracer.flush_rejects()
        rx.tracer.emit('serve.stop', ok=True)
        rx.tracer.finish()
        rx.remove_run()
        if main:
            signal.signal(signal.SIGTERM, old)
    return 0
