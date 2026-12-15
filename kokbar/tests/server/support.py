"""콕바 서버 시험 도우미 — 수신기 띄우기 · HTTP · 임시 폴더. 표준 라이브러리만, 포트 8790~8799."""
import http.client
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KOKBAR = Path(__file__).resolve().parents[2]            # <forge 폴더>/kokbar
SERVER = KOKBAR / 'server'
BIN = KOKBAR / 'bin' / 'kokbar'


def _old(pattern):
    """옛 판 파일(관리자 앱 저장소 안) — 이 컴퓨터에 있으면 그 경로, 없으면 없는 경로(그 시험은 건너뛴다)."""
    found = sorted(Path.home().glob('Projects/*/' + pattern))
    return found[0] if found else Path('/nonexistent') / pattern


# 비교 기준(골든) — 옛 수신기 · 옛 say. 읽기만 하고, 임시 폴더로 기록하게 띄운다
OLD_SERVE_ASK = _old('note/design/admin-renewal/serve_ask.py')
OLD_SAY_ADMIN = _old('note/design/admin-renewal/say.py')
OLD_SAY_ATELIER = _old('note/test/release-2026-09-29/workbench/say.py')

if str(SERVER) not in sys.path:
    sys.path.insert(0, str(SERVER))
sys.dont_write_bytecode = True
os.environ.setdefault('KOKBAR_USAGE', 'off')   # 토큰 기록(usage)은 이 컴퓨터의 실제 대화 기록을 읽는다 — 다른 시험이 say · 수신기를 띄워도 쓸어 담지 않게 끈다 (test_usage 는 HOME 을 임시로 돌려 켠다)

ORIGIN = 'http://localhost:15123'
OTHER = 'http://evil.example:80'

# 옛 항목 · 처리한 항목 · 짚은 곳 · 사진 · 옛 「처리:」 줄이 섞인 기록
FIXTURE_ASKS = """# 콕바 문의

- [x] 2026-09-27 10:01
    화면: 회원 목록
    주소: http://localhost:15123/user
    요청: 버튼을 오른쪽으로 옮겨줘
    처리: 옮겼다

- [ ] 2026-09-28 11:22 · aaaaaaaaaaa1
    화면: 주문 목록
    주소: http://localhost:15123/order
    폭: 1440
    짚은 곳 (2)
      ① 검색 단추
         크기: 80×32
         요소: button.search
      ② 표 머리
    종류: 질문
    요청: 이 숫자는 어디서 오나?
    둘째 줄
    화면 사진:
      /tmp/x/asks/20260928-112200-1.jpg

- [x] 2026-09-29 09:00 · aaaaaaaaaaa2
    화면: 대시보드
    요청: 설명해줘 이 그래프
    결과: 설명함 → note/x.md

- [ ] 2026-09-30 08:00 · aaaaaaaaaaa3
    요청: 색 바꿔
"""
FIXTURE_NOTES = [
    {'id': 'n1', 'ts': '2026-09-28 11:30:00', 'kind': '진행', 'ask': 'aaaaaaaaaaa1', 'card': '', 'text': '보는 중'},
    {'id': 'n2', 'ts': '2026-09-29 09:10:00', 'kind': '완료', 'ask': 'aaaaaaaaaaa2', 'card': '', 'text': '설명함'},
]
ALSO_ASKS = """
- [ ] 2026-09-28 12:00 · bbbbbbbbbbb1
    화면: Atelier
    요청: 카드 3 다시 봐줘
"""
PNG_1PX = ('data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')


def free(port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 끝난 시험의 TIME_WAIT 는 빈 것으로 (수신기도 같은 옵션)
        try:
            s.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def pick():
    """빈 포트 하나 — KOKBAR_TEST_PORTS(예: 8792-8795) 또는 기본 8792~8795 (8790 · 8791 · 8796 · 8797 은 다른 프로그램이 쓴다)"""
    lo, hi = (int(x) for x in os.environ.get('KOKBAR_TEST_PORTS', '8792-8795').split('-'))
    for port in range(hi, lo - 1, -1):
        if free(port):
            return port
    raise RuntimeError(f'{lo}~{hi} 에 빈 포트가 없다')


def seed(folder, asks=FIXTURE_ASKS, notes=FIXTURE_NOTES):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if asks is not None:
        (folder / 'asks.md').write_text(asks, encoding='utf-8')
    if notes is not None:
        (folder / 'notes.jsonl').write_text(''.join(json.dumps(n, ensure_ascii=False) + '\n' for n in notes), encoding='utf-8')


def spawn(cmd, port, cwd=None, env=None):
    """프로세스를 띄우고 READY 줄을 기다린다. (프로세스, READY 줄)"""
    if not free(port):
        raise RuntimeError(f'포트 {port} 가 이미 쓰인다 — 시험 포트는 8790~8799')
    e = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', **(env or {}))
    p = subprocess.Popen(cmd, cwd=cwd, env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    line = p.stdout.readline()
    if not line.startswith('READY'):
        p.kill()
        raise RuntimeError(f'안 켜졌다: {line!r} {p.stderr.read()!r}')
    return p, line.strip()


def old_cmd(port, folder, *extra):
    return [sys.executable, '-B', str(OLD_SERVE_ASK), str(port), '--dir', str(folder), *extra]


def new_cmd(port, folder, *extra):
    # 시험은 진짜 forge 문의 폴더(<forge 폴더>/kokbar/inbox)를 읽지 않는다 — 따로 줄 때만 켠다
    off = () if '--forge-dir' in extra else ('--forge-dir', 'off')
    return ['sh', str(BIN), 'serve', str(port), '--dir', str(folder), *off, *extra]


def stop(p):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
    for s in (p.stdout, p.stderr):
        if s:
            s.close()


def req(port, method, path, body=None, headers=None, ctype='text/plain;charset=UTF-8'):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    h = dict(headers or {})
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        h.setdefault('Content-Type', ctype)
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    raw = r.read()
    hdr = {k.lower(): v for k, v in r.getheaders()}
    c.close()
    return r.status, hdr, raw


def jbody(raw):
    try:
        return json.loads(raw)
    except ValueError:
        return None


class TempDir:
    def __init__(self):
        self.path = Path(tempfile.mkdtemp(prefix='kokbar-test-'))

    def cleanup(self):
        for dp, dns, fns in os.walk(self.path):
            os.chmod(dp, os.stat(dp).st_mode | stat.S_IWUSR)
            for fn in fns:
                fp = os.path.join(dp, fn)
                if not os.path.islink(fp):
                    os.chmod(fp, os.stat(fp).st_mode | stat.S_IWUSR)
        shutil.rmtree(self.path, ignore_errors=True)


def wait_for(fn, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.05)
    return fn()
