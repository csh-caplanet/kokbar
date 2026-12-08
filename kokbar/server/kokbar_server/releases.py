"""릴리스 — releases/<버전>/ 만들기(release) · 다른 폴더에 풀기(vendor) · 체크섬 검사 · 수신기가 내줄 파일 찾기.

releases/<버전>/
  kokbar.js         IIFE — window.Kokbar.mount (필수)
  kokbar.mjs        ESM (있으면)
  kokbar.d.ts       타입 (있으면)
  early.js          먼저 받기 — SPA <head> 맨 앞 (1.0.30, 있으면)
  server/           그 버전의 수신기 스냅샷 (kokbar_server · hooks · compat · bin/kokbar)
  VERSION           버전 한 줄
  CHANGELOG.md      이 버전의 변경 조각
  LINK              연동 판 (2026-12-04) — tool · version · link · caps 한 줄씩. bin/compat 가 읽는다. 없으면 「연동 없음」
  SHA256SUMS        `<sha256>  <상대 경로>` 줄 (sha256sum -c 와 같은 꼴)

한 번 내면 덮어쓰지 않는다 — 이미 있으면 거절하고, 다 쓰면 chmod a-w.
"""
import datetime
import hashlib
import os
import re
import shutil
import stat
from pathlib import Path

from . import __version__
from .config import KOKBAR_ROOT

SEMVER = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')
BROWSER_FILES = ('kokbar.js', 'kokbar.mjs', 'kokbar.d.ts', 'early.js')   # early.js (1.0.30) — 먼저 받기
VENDOR_FILES = BROWSER_FILES + ('VERSION', 'CHANGELOG.md')
SKIP_NAMES = {'__pycache__', '.DS_Store'}


class ReleaseError(Exception):
    pass


def vkey(v):
    m = SEMVER.match(v)
    return tuple(int(x) for x in m.groups()) if m else (-1,)


def versions(releases):
    """kokbar.js 가 있는 버전 목록 (낮은 것부터)"""
    try:
        names = [p.name for p in Path(releases).iterdir() if SEMVER.match(p.name) and (p / 'kokbar.js').is_file()]
    except FileNotFoundError:
        return []
    return sorted(names, key=vkey)


def resolve(releases, version, name):
    """수신기 GET /v/<버전>/<이름> — 파일 경로 또는 None. 'latest' 는 가장 높은 버전(시험용)."""
    if name not in BROWSER_FILES:
        return None
    if version == 'latest':
        vs = versions(releases)
        if not vs:
            return None
        version = vs[-1]
    if not SEMVER.match(version or ''):
        return None
    p = Path(releases) / version / name
    if not p.is_file() or p.is_symlink() or not _inside(p, Path(releases) / version) or not _inside(p, releases):
        return None   # 심볼릭 링크로 릴리스 폴더 밖을 내주지 않는다
    return p


def _inside(path, root):
    r = os.path.realpath(root)
    return os.path.realpath(path).startswith(r + os.sep)


def safe_name(name):
    """SHA256SUMS 의 경로 — 상대 경로이고 ../ · 절대경로 · 빈 칸이 없어야 한다"""
    if not name or name.startswith(('/', '\\')) or '\\' in name or re.match(r'^[A-Za-z]:', name):
        return False
    return all(part not in ('', '.', '..') for part in name.split('/'))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _files(root):
    out = []
    for dp, dns, fns in os.walk(root):
        links = [d for d in dns if os.path.islink(os.path.join(dp, d))]   # 링크된 폴더는 따라가지 않고 항목으로 남긴다(검사가 거절)
        out += [Path(dp, d).relative_to(root).as_posix() for d in sorted(links)]
        dns[:] = sorted(d for d in dns if d not in SKIP_NAMES and d not in links)
        for fn in sorted(fns):
            if fn in SKIP_NAMES or fn == 'SHA256SUMS' or fn.endswith('.pyc'):
                continue
            out.append(Path(dp, fn).relative_to(root).as_posix())
    return out


def write_sums(root, names=None):
    names = names if names is not None else _files(root)
    lines = [f'{sha256(Path(root) / n)}  {n}' for n in names]
    (Path(root) / 'SHA256SUMS').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return len(lines)


def verify(root):
    """SHA256SUMS 대로인지. (맞음?, 문제 목록). 목록에 없는 파일이 끼어도 문제로 본다(.pyc · __pycache__ 는 뺀다)."""
    root = Path(root)
    sums = root / 'SHA256SUMS'
    if not sums.is_file():
        return False, ['SHA256SUMS 없음']
    problems, listed = [], set()
    for line in sums.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        digest, _, name = line.partition('  ')
        if not safe_name(name):
            problems.append(f'경로 거절 {name}')
            continue
        listed.add(name)
        p = root / name
        if p.is_symlink() or (p.exists() and not _inside(p, root)):
            problems.append(f'링크 거절 {name}')
        elif not p.is_file():
            problems.append(f'없음 {name}')
        elif sha256(p) != digest:
            problems.append(f'다름 {name}')
    for name in _files(root):
        if (root / name).is_symlink() and name not in listed:
            problems.append(f'링크 거절 {name}')
        elif name not in listed:
            problems.append(f'목록 밖 {name}')
    return not problems, problems


def _readonly(root):
    for dp, dns, fns in os.walk(root, topdown=False):
        for fn in fns:
            p = os.path.join(dp, fn)
            os.chmod(p, os.stat(p).st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
        os.chmod(dp, os.stat(dp).st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def server_snapshot_sources():
    """릴리스에 같이 묶는 서버 쪽 — (원본, 릴리스 안 자리)"""
    s = KOKBAR_ROOT / 'server'
    return [(s / 'kokbar_server', 'server/kokbar_server'), (s / 'hooks', 'server/hooks'),
            (s / 'compat', 'server/compat'), (s / 'node', 'server/node'),   # Node 판 (1.0.31) — bin/kokbar 가 python3 다음으로 고른다
            (KOKBAR_ROOT / 'bin' / 'kokbar', 'bin/kokbar'), (KOKBAR_ROOT / 'bin' / 'kokbar.cmd', 'bin/kokbar.cmd')]


BAR_VERSION = re.compile(r'^const VERSION = "([^"]*)";$', re.M)   # web/build.py 가 머리에 박는 줄


def link_text(version):
    """releases/<버전>/LINK — 연동 판 (2026-12-04). 덧붙임만이면 link 그대로, 깨면 link 2."""
    from .receiver import CAPS, LINK   # receiver 가 releases 를 불러서 여기서 늦게 부른다
    return ('# 연동 판 — bin/compat 가 읽는다 (release 가 만든다, 손으로 고치지 않음)\n'
            f'tool=kokbar\nversion={version}\nlink={LINK}\ncaps={",".join(CAPS)}\n')


def release(version, releases=None, build=None, changes=None, sources=None):
    """build/kokbar.js(+ .mjs · .d.ts) + 서버 스냅샷 → releases/<버전>/. 만든 폴더를 돌려준다."""
    if not SEMVER.match(version or ''):
        raise ReleaseError(f'버전은 MAJOR.MINOR.PATCH 꼴이다: {version!r}')
    if version != __version__:
        raise ReleaseError(f'서버 프로그램 버전({__version__})과 다르다 — kokbar_server/__init__.py 의 __version__ 을 {version} 으로 올리고 다시')
    releases = Path(releases or KOKBAR_ROOT / 'releases')
    build = Path(build or KOKBAR_ROOT / 'build')
    dest = releases / version
    if dest.exists():
        raise ReleaseError(f'{dest} 가 이미 있다 — 낸 버전은 덮어쓰지 않는다. 버전을 올린다')
    js = build / 'kokbar.js'
    if not js.is_file():
        raise ReleaseError(f'{js} 가 없다 — 먼저 브라우저 쪽을 만든다: python3 {KOKBAR_ROOT / "web" / "build.py"}')
    m = BAR_VERSION.search(js.read_text(encoding='utf-8', errors='replace'))
    if not m or m.group(1) != version:
        got = m.group(1) if m else '없음'
        raise ReleaseError(f'{js} 의 막대 버전({got})이 {version} 과 다르다 — web/VERSION 을 {version} 으로 올리고 '
                           f'python3 {KOKBAR_ROOT / "web" / "build.py"} 로 다시 만든 뒤 다시')
    tmp = releases / f'.{version}.tmp'
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    try:
        for name in BROWSER_FILES:
            if (build / name).is_file():
                shutil.copy2(build / name, tmp / name)
        for src, rel in (sources or server_snapshot_sources()):
            src = Path(src)
            if src.is_dir():
                shutil.copytree(src, tmp / rel, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
            elif src.is_file():
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, tmp / rel)
        (tmp / 'VERSION').write_text(version + '\n', encoding='utf-8')
        body = changes
        if body is None and (build / 'CHANGELOG.md').is_file():
            body = (build / 'CHANGELOG.md').read_text(encoding='utf-8').strip()
        today = datetime.date.today().isoformat()
        (tmp / 'CHANGELOG.md').write_text(f'## {version} — {today}\n\n{(body or "(변경 메모 없음)").strip()}\n', encoding='utf-8')
        (tmp / 'LINK').write_text(link_text(version), encoding='utf-8')
        write_sums(tmp)
        tmp.rename(dest)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    _readonly(dest)
    return dest


def vendor(folder, version, releases=None):
    """releases/<버전> 의 브라우저 파일을 <folder>/<버전>/ 에 풀고 SHA256SUMS 로 검사. (자리, 새로 풀었나)."""
    if not SEMVER.match(version or ''):
        raise ReleaseError(f'버전은 MAJOR.MINOR.PATCH 꼴이다 (latest 는 쓰지 않는다): {version!r}')
    root = Path(releases or KOKBAR_ROOT / 'releases')
    src = root / version
    if src.is_symlink() or (src.exists() and not _inside(src / 'kokbar.js', root)):
        raise ReleaseError(f'{src} 가 링크이거나 releases 밖을 가리킨다 — 거절')
    if not (src / 'kokbar.js').is_file():
        raise ReleaseError(f'{src} 에 kokbar.js 가 없다 — kokbar release {version} 가 먼저다')
    ok, problems = verify(src)
    if not ok:
        raise ReleaseError(f'원본 릴리스 체크섬이 틀렸다 ({src}): ' + ', '.join(problems[:5]))
    want = {}
    for line in (src / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest, _, name = line.partition('  ')
        if name in VENDOR_FILES:
            want[name] = digest
    dest = Path(folder).expanduser() / version
    if dest.is_symlink():
        raise ReleaseError(f'{dest} 가 링크다 — 거절')
    if dest.exists():
        ok, problems = verify(dest)
        got = {}
        if (dest / 'SHA256SUMS').is_file():
            got = dict((n, d) for d, _, n in (l.partition('  ') for l in (dest / 'SHA256SUMS').read_text(encoding='utf-8').splitlines() if l))
        if ok and got == want:
            return dest, False
        raise ReleaseError(f'{dest} 가 이미 있는데 릴리스와 다르다 ({", ".join(problems[:5]) or "목록 다름"}) — 손으로 고친 것인지 보고, 지운 뒤 다시')
    tmp = dest.with_name(f'.{version}.tmp')
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    for name in want:
        shutil.copy2(src / name, tmp / name)
    write_sums(tmp, sorted(want))
    ok, problems = verify(tmp)
    if not ok or dict((n, sha256(tmp / n)) for n in want) != want:
        shutil.rmtree(tmp, ignore_errors=True)
        raise ReleaseError('풀어 놓은 파일 체크섬이 다르다: ' + ', '.join(problems[:5]))
    tmp.rename(dest)
    for name in want:
        p = dest / name
        os.chmod(p, os.stat(p).st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    os.chmod(dest / 'SHA256SUMS', os.stat(dest / 'SHA256SUMS').st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    return dest, True
