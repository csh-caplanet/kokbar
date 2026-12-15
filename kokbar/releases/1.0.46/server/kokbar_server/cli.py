"""kokbar 명령 — serve · say · wait · release · vendor · doctor · snippet · version.

값은 명령 인자 → 환경변수 KOKBAR_* → kokbar.toml(작업 폴더에서 위로) → 기본값 순으로 정한다 (config.py).
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

from . import PROTOCOL, __version__, releases, serverlog, trace, usage
from .config import Settings, default_forge_dir, default_releases


def _settings():
    return Settings()


# ── serve ────────────────────────────────────────────
def _off(v):
    """--forge-dir off · none · - → 끔"""
    return '' if str(v).strip().lower() in ('off', 'none', '-', '') else v


def _on(v):
    """--activity on|off · KOKBAR_ACTIVITY · [serve] activity = false (1.0.43) — off · false · no · 0 · none · - 면 끔, 그 밖은 켬"""
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() not in ('off', 'false', 'no', '0', 'none', '-')


def _server_logs(a, st, folder):
    """서버 로그 꼬리 설정 (1.0.41) — --server-log(여러 번) · KOKBAR_SERVER_LOGS · [serve] server_logs, 허용 폴더는 serverlog.project_root"""
    logs = st.get('server_logs', a.server_log, 'serve', default=[])
    if isinstance(logs, str):
        logs = [x.strip() for x in logs.split(',') if x.strip()]
    lines = st.get('server_log_lines', a.server_log_lines, 'serve', default=serverlog.DEFAULT_LINES)
    return {'server_logs': list(logs), 'server_log_lines': lines,
            'log_root': serverlog.project_root(os.path.expanduser(folder), st.path.parent if st.path else None)}


def cmd_serve(a, st):
    from . import receiver
    port = st.get('port', a.port, 'serve')
    if port in (None, ''):
        sys.stderr.write('포트가 없다 — kokbar serve <포트> (또는 KOKBAR_PORT · kokbar.toml [serve] port). 기본 포트는 두지 않는다\n')
        return 1
    try:
        port = int(port)
    except ValueError:
        sys.stderr.write(f'포트는 숫자다: {port}\n')
        return 1
    origins = st.get('origins', a.origin, 'serve', default=[])
    if isinstance(origins, str):
        origins = [o.strip() for o in origins.split(',') if o.strip()]
    folder = st.get('dir', a.dir, 'serve', default=os.getcwd())
    mode = st.get('mode', a.mode, 'serve', default='once')
    if mode not in ('once', 'continuous'):
        sys.stderr.write('--mode 는 once · continuous\n')
        return 1
    also = st.get('also', a.also, 'serve', default=[])
    if isinstance(also, str):
        also = [also]
    sources = st.get('sources', a.source, 'serve', default=[])
    if isinstance(sources, str):
        sources = [x.strip() for x in sources.split(',') if x.strip()]
    elif isinstance(sources, dict):   # toml 표 [serve.sources] 15127 = "이름"
        sources = [f'{k}={v}' for k, v in sources.items()]
    keep_days = st.get('trace_keep', a.trace_keep, 'serve', default=trace.KEEP_DEFAULT)
    try:
        keep_days = int(keep_days)
        if not 1 <= keep_days <= 365:
            raise ValueError
    except (TypeError, ValueError):
        sys.stderr.write('--trace-keep 은 1~365 (일)\n')
        return 1
    rx = receiver.Receiver(
        port=port, origins=origins, folder=os.path.expanduser(folder),
        project=st.get('project', a.project, 'serve', default=''),
        keep=a.keep or mode == 'continuous',
        also=[receiver.also_spec(x) for x in also],
        version=st.get('version', a.version, 'serve', default=''),
        releases_dir=st.get('releases', a.releases, 'serve', default=str(default_releases())),
        on_ask=st.get('on_ask', a.on_ask, 'serve', default=''),
        forge_dir=_off(st.get('forge_dir', a.forge_dir, 'serve', default=str(default_forge_dir()))),
        on_forge=st.get('on_forge', a.on_forge, 'serve', default=''),
        sources=[receiver.source_spec(x) for x in sources],
        sources_file=st.get('sources_file', a.sources_file, 'serve', default=None),
        activity=_on(st.get('activity', a.activity, 'serve', default=True)),
        trace=_on(st.get('trace', a.trace, 'serve', default=True)), trace_keep=keep_days,
        usage=_on(st.get('usage', a.usage, 'serve', default=True)), usage_root=_usage_root_arg(a, st, folder),
        link=_on(st.get('link', None, 'serve', default='auto')),   # Atelier 연동 (link 1) — KOKBAR_LINK · [serve] link = auto|off
        **_server_logs(a, st, folder))
    for spec, path, why in serverlog.check(rx.server_logs, rx.log_root):
        if why == '프로젝트 폴더 밖':
            sys.stderr.write(f'서버 로그 {spec} 는 프로젝트 폴더 {rx.log_root} 밖이라 읽지 않는다\n')
        elif why:
            sys.stderr.write(f'서버 로그 {spec} — {why} (문의마다 다시 본다)\n')
    if not rx.origins and not rx.any_local:
        sys.stderr.write('허용 origin 이 없다 — 화면에서 보내기 · 기록은 403. /ping · /v/ · /inbox 만 된다 (--allow-origin 으로 준다)\n')
    return receiver.serve(rx)



def records_kinds():
    from .records import SAY_KINDS
    return SAY_KINDS

# ── usage ────────────────────────────────────────────
def usage_root(asks_dir, st):
    """토큰 기록을 모을 프로젝트 폴더 — KOKBAR_PROJECT_DIR · --project-dir 이 먼저, 아니면 문의 폴더에서 찾은 프로젝트 루트"""
    p = os.environ.get('KOKBAR_PROJECT_DIR') or st.get('project_dir', None, 'serve', default='')
    return os.path.realpath(os.path.expanduser(p)) if p else serverlog.project_root(asks_dir, st.path.parent if getattr(st, 'path', None) else None)


def _usage_root_arg(a, st, folder):
    p = a.project_dir or os.environ.get('KOKBAR_PROJECT_DIR')
    return os.path.realpath(os.path.expanduser(p)) if p else None


def _usage_on_say(a, asks_dir, st):
    """say 가 끝난 뒤 — say 이력 한 줄만 남기고 수집은 하지 않는다(수신기 · 화면 · usage 명령이 한다). 실패해도 say 는 그대로 (조용히)"""
    try:
        if getattr(a, 'usage', None) in ('off', 'false', 'no', '0') or usage.off_env():
            return
        asks_dir = os.path.expanduser(asks_dir)
        usage.on_say(asks_dir, None, a.ask or '')
    except Exception:   # noqa: BLE001
        pass


def cmd_usage(a, st):
    base = os.path.expanduser(st.get('dir', a.dir, 'serve', default=os.getcwd()))
    if usage.off_env() or a.usage == 'off':
        d = usage.data(base, '', False, day=a.day or '', days_n=a.days or 0, version=__version__)
        sys.stdout.write(json.dumps(d, ensure_ascii=False) + '\n' if a.json else usage.render_text(d))
        return 0
    if a.project_dir:
        os.environ['KOKBAR_PROJECT_DIR'] = a.project_dir
    if not a.no_collect:
        usage.collect(base, usage_root(base, st), budget=usage.CLI_BUDGET, wait=usage.LOCK_WAIT)
    if a.collect_only:
        return 0
    d = usage.data(base, '', True, day=a.day or '', days_n=a.days or 0, version=__version__)
    sys.stdout.write(json.dumps(d, ensure_ascii=False) + '\n' if a.json else usage.render_text(d))
    return 0


# ── say ──────────────────────────────────────────────
def cmd_say(a, st):
    from . import records, say
    base = st.get('dir', a.dir, 'say', default=os.getcwd())
    asks_dir = st.get('asks_dir', a.asks_dir, 'say', default=base)
    notes = st.get('notes', a.notes, 'say', default='')
    if not notes and a.dir:
        notes = os.path.join(base, 'notes.jsonl')
    try:
        r = say.say(' '.join(a.text), ask=a.ask, kind=a.kind, asks_dir=asks_dir, notes=notes, card=a.card,
                    state=a.state, label=a.label, hook=st.get('hook', a.hook, 'say', default=''), need=a.need, images=a.img)
    except say.SayError as e:
        sys.stderr.write(str(e) + '\n')
        return e.code
    if a.kind == '진행' and not a.need and records.asks_back(' '.join(a.text)):
        sys.stderr.write('경고: 「진행」 인데 되묻는 말로 끝난다 — 사용자 결정을 기다리면 --need (또는 --kind 질문) 를 붙인다. 막대의 「확인 필요」 에 뜬다\n')
    if a.ask and r['marked'] is False:
        print('asks.md 에 그 문의 id 가 없다:', a.ask)
    elif a.ask:
        try:
            records.mark_read(os.path.expanduser(asks_dir), [a.ask])   # 답했으면 읽은 것 (1.0.25)
        except OSError:
            pass
    _usage_on_say(a, asks_dir, st)
    ts = r['row']['ts'] if r['row'] else '-'
    print('남김', ts, a.kind, a.ask or '-', *([f'{a.card}→{a.state or "-"}'] if a.card else []))
    return 0


# ── wait ─────────────────────────────────────────────
def ask_matches(ask, wants):
    """ASK 한 건이 --source 중 하나에 맞나 — 이름(source) · 호스트:포트(origin) · 포트. 옛 줄(출처 칸 없음)은 url 의 호스트:포트로 본다"""
    from . import records
    if not wants:
        return True
    origin = str(ask.get('origin') or records.origin_host(ask.get('url', ''))).lower()
    have = {origin, records.port_of(origin), str(ask.get('source', '')).lower()} - {''}
    return any(w.strip().lower() in have for w in wants)


def cmd_wait(a, st):
    """receiver.log 에 새 ASK 줄이 (출처가 맞는 것으로) 올 때까지 기다렸다가 그 줄을 찍고 끝난다 — 세션의 백그라운드 대기용"""
    import time
    log = a.log or os.path.join(st.get('dir', a.dir, 'serve', default=os.getcwd()), 'receiver.log')
    try:
        f = open(log, 'rb')
    except OSError as e:
        sys.stderr.write(f'기록을 열지 못했다: {log} ({e.strerror})\n')
        return 1
    with f:
        pos = f.seek(0, os.SEEK_END)
        if a.after:
            f.seek(0)
            needle = f'"id": "{a.after}"'.encode()
            off = 0
            for line in f:
                off += len(line)
                if line.startswith(b'ASK ') and needle in line:
                    pos = off
        f.seek(pos)
        end = time.time() + a.timeout if a.timeout else None
        got, buf = 0, b''
        while True:
            chunk = f.read()
            if chunk:
                buf += chunk
                *lines, buf = buf.split(b'\n')
                for line in lines:
                    if not line.startswith(b'ASK '):
                        continue
                    try:
                        ask = json.loads(line[4:])
                    except ValueError:
                        continue
                    if isinstance(ask, dict) and ask_matches(ask, a.source):
                        print(line.decode('utf-8', 'replace'), flush=True)
                        try:   # 세션이 가져갔다 = 읽음 (1.0.25) — 막대 기록에 「읽음」 으로 뜬다
                            from . import records
                            records.mark_read(os.path.dirname(os.path.abspath(log)), [ask.get('id', '')])
                        except OSError:
                            pass
                        got += 1
                        if got >= a.count:
                            return 0
            else:
                try:
                    if os.path.getsize(log) < f.tell():   # 기록을 비웠다 — 처음부터
                        f.seek(0)
                        buf = b''
                except OSError:
                    pass
                if end and time.time() > end:
                    return 3
                time.sleep(a.interval)


# ── read ─────────────────────────────────────────────
def cmd_read(a, st):
    """문의를 읽었다고 남긴다 (1.0.25) — wait 없이 asks.md 를 직접 읽은 세션(codex 등)이 친다. 막대 기록에 「읽음」"""
    from . import records
    d = os.path.expanduser(st.get('dir', a.dir, 'say', default=os.getcwd()))
    have = {x['id'] for x in records.read_asks(d)}
    bad = [i for i in a.ids if i not in have]
    if bad:
        sys.stderr.write('asks.md 에 없는 문의 id: ' + ' '.join(bad) + '\n')
    new = records.mark_read(d, [i for i in a.ids if i in have])
    print('읽음', ' '.join(new) or '-', f'(이미 {len(a.ids) - len(bad) - len(new)}건)' if len(a.ids) - len(bad) - len(new) else '')
    return 1 if bad else 0


# ── release · vendor ─────────────────────────────────
def cmd_release(a, st):
    try:
        dest = releases.release(a.version, releases=a.releases or st.get('releases', None, 'serve'), build=a.build, changes=a.changes)
    except releases.ReleaseError as e:
        sys.stderr.write(f'거절 — {e}\n')
        return 1
    print(f'냈다 {dest} (읽기 전용) · 파일 {sum(1 for _ in dest.rglob("*") if _.is_file())}개')
    return 0


def cmd_vendor(a, st):
    try:
        dest, fresh = releases.vendor(a.folder, a.version, releases=a.releases or st.get('releases', None, 'serve'))
    except releases.ReleaseError as e:
        sys.stderr.write(f'거절 — {e}\n')
        return 1
    print(('풀었다 ' if fresh else '이미 같은 것이 있다 ') + str(dest) + ' · 체크섬 맞음')
    return 0


# ── doctor ───────────────────────────────────────────
def cmd_doctor(a, st):
    bad = 0

    def line(ok, msg):
        nonlocal bad
        bad += 0 if ok else 1
        print(('  ok  ' if ok else '  !!  ') + msg)

    print(f'kokbar {__version__} · 프로토콜 v{PROTOCOL} · python {sys.version.split()[0]}')
    print(f'  설정 파일: {st.path or "(없음 — 인자 · 환경변수 · 기본값)"}')
    rel = Path(a.releases or st.get('releases', None, 'serve', default=str(default_releases())))
    vs = releases.versions(rel)
    line(rel.is_dir(), f'릴리스 폴더 {rel} — 버전 {", ".join(vs) or "없음"}')
    for v in vs:
        ok, problems = releases.verify(rel / v)
        line(ok, f'릴리스 {v} 체크섬' + ('' if ok else ' — ' + ', '.join(problems[:5])))
    pin = st.get('version', None, 'serve', default='')
    if pin:
        line(pin in vs, f'고정 버전 {pin}' + ('' if pin in vs else ' — releases 에 없다'))
    for d in a.vendor or []:
        root = Path(d).expanduser()
        found = sorted((p for p in root.iterdir() if p.is_dir() and releases.SEMVER.match(p.name)), key=lambda p: releases.vkey(p.name)) if root.is_dir() else []
        line(bool(found), f'vendor 폴더 {root} — ' + (', '.join(p.name for p in found) or '설치된 버전 없음'))
        for p in found:
            ok, problems = releases.verify(p)
            line(ok, f'vendor {p} 체크섬' + ('' if ok else ' — ' + ', '.join(problems[:5])))
    port = a.port or st.get('port', None, 'serve')
    if port:
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{int(port)}/ping', timeout=1.5) as r:
                info = json.loads(r.read() or b'{}')
            line(bool(info.get('ok')), f'수신기 127.0.0.1:{port} — project {info.get("project") or "-"} · 프로토콜 v{info.get("v")} · '
                 f'서버 {info.get("server") or "옛 serve_ask.py (server 필드 없음)"}')
        except Exception as e:   # noqa: BLE001
            line(False, f'수신기 127.0.0.1:{port} 응답 없음 ({e.__class__.__name__}) — kokbar serve {port} …')
    else:
        print('  --  수신기 포트를 안 줬다 (--port 또는 KOKBAR_PORT) — 건너뜀')
    # 서버 로그 꼬리 (1.0.41) — 설정한 파일이 허용 폴더 안에 있나 · 있나
    logs = st.get('server_logs', None, 'serve', default=[])
    if isinstance(logs, str):
        logs = [x.strip() for x in logs.split(',') if x.strip()]
    if logs:
        root = serverlog.project_root(os.path.expanduser(st.get('dir', None, 'serve', default=os.getcwd())), st.path.parent if st.path else None)
        for spec, path, why in serverlog.check(logs, root):
            if why == '프로젝트 폴더 밖':
                line(False, f'서버 로그 {spec} — 프로젝트 폴더 {root} 밖이라 읽지 않는다')
            elif why:
                print(f'  --  서버 로그 {spec} — {why} (문의 때 「서버 로그 없음」 한 줄)')
            else:
                line(True, f'서버 로그 {spec} → {path}')
    else:
        print('  --  서버 로그 꼬리 설정 없음 ([serve] server_logs · --server-log)')
    tb = os.path.expanduser(st.get('dir', None, 'serve', default=os.getcwd()))
    td = trace.data(tb, '', True)
    print(f'  --  진단 기록 {trace.folder(tb)} — {trace.folder_size(tb)} 바이트 · 오늘 판 어긋남 {td["summary"]["mismatch"]}건')
    return 1 if bad else 0


# ── trace ────────────────────────────────────────────
def cmd_trace(a, st):
    base = os.path.expanduser(st.get('dir', a.dir, 'serve', default=os.getcwd()))
    d = trace.data(base, '', True, day=a.day or '', id=a.id or '', errors=bool(a.errors))
    sys.stdout.write(json.dumps(d, ensure_ascii=False) + '\n' if a.json else trace.render_text(d))
    return 0


# ── snippet ──────────────────────────────────────────
def cmd_snippet(a, st):
    port = a.port or st.get('port', None, 'serve')
    if not port:
        sys.stderr.write('포트가 없다 — kokbar snippet --port <수신기 포트>\n')
        return 1
    v = a.version or st.get('version', None, 'serve') or __version__
    project = a.project or st.get('project', None, 'serve', default='') or 'my-app'
    base = a.src or f'http://127.0.0.1:{port}/v/{v}/kokbar.js'
    ask = f'http://127.0.0.1:{port}'
    if a.kind == 'html':
        # vendor 판(--src)은 스크립트 출처가 수신기가 아니므로 수신기 주소를 속성으로 준다
        extra = f' data-ask-url="{ask}"' if a.src else ''
        print(f'<script src="{base}"{extra} data-enabled="true" data-project="{project}" data-preset="{a.preset}" defer></script>')
    elif a.kind == 'react':
        print(REACT.format(src=base, ask=ask, project=project, preset=a.preset))
    elif a.kind == 'next':
        print("'use client';\n" + REACT.format(src=base, ask=ask, project=project, preset=a.preset))
    return 0


REACT = """import {{ useEffect }} from 'react';

// 콕바 — 개발 중에만. 전역 window.Kokbar.mount 를 쓴다 (스크립트는 한 번만 불러온다)
// 허용 호스트는 막대 쪽 고정 목록과 같다: localhost · 127.0.0.1 · ::1 · *.localhost · *.test
export default function Kokbar() {{
  useEffect(() => {{
    if (!/^(localhost|127\\.0\\.0\\.1|\\[::1\\]|.+\\.localhost|.+\\.test)$/.test(location.hostname)) return;
    let k, gone = false, s = document.querySelector('script[data-kokbar-loader]');
    const go = () => {{ if (!gone && window.Kokbar) k = window.Kokbar.mount({{ askUrl: '{ask}', project: '{project}', preset: '{preset}' }}); }};
    if (window.Kokbar) go();
    else {{
      if (!s) {{ s = document.createElement('script'); s.src = '{src}'; s.dataset.kokbarLoader = '1'; document.head.appendChild(s); }}
      s.addEventListener('load', go, {{ once: true }});
    }}
    return () => {{                       // 언마운트 — 늦게 끝난 load 가 막대를 다시 만들지 않게
      gone = true;
      if (s) s.removeEventListener('load', go);
      if (k) k.destroy();
    }};
  }}, []);
  return null;
}}"""


def cmd_version(a, st):
    rel = Path(st.get('releases', None, 'serve', default=str(default_releases())))
    print(f'kokbar {__version__} (프로토콜 v{PROTOCOL}) · 릴리스 {", ".join(releases.versions(rel)) or "없음"} · {rel}')
    return 0


# ── 인자 ─────────────────────────────────────────────
def build_parser():
    p = argparse.ArgumentParser(prog='kokbar', description='콕바 1.0 — 수신기 · say · release · vendor · doctor · snippet')
    sub = p.add_subparsers(dest='cmd')

    s = sub.add_parser('serve', help='수신기 (옛 serve_ask.py 와 같은 인자)')
    s.add_argument('port', nargs='?', default=None, help='묶을 포트 (KOKBAR_PORT · [serve] port). 기본값 없음')
    s.add_argument('--origin', '--allow-origin', dest='origin', action='append', default=None,
                   help='받아 줄 화면 주소, 스킴 · 호스트 · 포트까지 (여러 번). local = 이 컴퓨터 화면 전부(포트 무관). 없으면 KOKBAR_ORIGINS(콤마) → [serve] origins')
    s.add_argument('--dir', '--output-dir', dest='dir', default=None, help='asks.md · asks/ 를 남길 폴더 (KOKBAR_DIR · dir · 기본: 지금 폴더)')
    s.add_argument('--project', default=None, help='/ping 에 실을 프로젝트 이름 (막대의 data-project 와 같게)')
    s.add_argument('--mode', choices=('once', 'continuous'), default=None, help='once = 한 건 받고 끝(기본) · continuous = 계속')
    s.add_argument('--keep', action='store_true', help='--mode continuous 와 같다 (옛 이름)')
    s.add_argument('--also', action='append', default=None, metavar='이름=문의폴더[:답폴더]', help='다른 기록을 읽기 전용으로 섞는다')
    s.add_argument('--version', dest='version', default=None, help='GET /kokbar.js 가 내줄 고정 버전 (예 1.0.0)')
    s.add_argument('--releases', default=None, help='릴리스 폴더 (기본 <콕바 폴더>/releases)')
    s.add_argument('--on-ask', dest='on_ask', default=None, help='새 문의마다 띄울 셸 명령 — 표준입력에 문의 JSON')
    s.add_argument('--forge-dir', dest='forge_dir', default=None,
                   help='막대 「!」 문의(콕바 자체)를 남길 폴더 (KOKBAR_FORGE_DIR · 기본: <콕바 폴더>/inbox 가 있으면 그것 · off 면 끔)')
    s.add_argument('--on-forge', dest='on_forge', default=None, help='「!」 문의마다 띄울 셸 명령 — 표준입력에 문의 JSON (예: forge 세션 깨우기)')
    s.add_argument('--source', action='append', default=None, metavar='포트=이름',
                   help='출처 이름표 — 그 포트(또는 호스트:포트) 화면에서 온 문의에 붙일 이름 (여러 번). 예 15127=feat-newsletter')
    s.add_argument('--sources-file', dest='sources_file', default=None,
                   help='출처 이름표 JSON {"15127": "feat-newsletter"} — 바뀌면 다시 읽는다 (기본 <문의폴더>/sources.json)')
    s.add_argument('--server-log', dest='server_log', action='append', default=None, metavar='파일',
                   help='서버 로그 꼬리 (1.0.41) — 문의마다 이 파일에서 실패 시각 근처 줄(못 읽으면 마지막 N줄)을 가려 붙인다. 프로젝트 폴더 기준 · 그 밖은 거절 · 이름 칸 * 는 회전 파일 (여러 번)')
    s.add_argument('--server-log-lines', dest='server_log_lines', default=None, metavar='N', help='서버 로그 꼬리 줄 수 (기본 80, 1~400)')
    s.add_argument('--activity', dest='activity', default=None, metavar='on|off', help='활동 기록 받기 (기본 on · KOKBAR_ACTIVITY · [serve] activity)')
    s.add_argument('--trace', dest='trace', default=None, metavar='on|off', help='진단 기록 받기 (기본 on · KOKBAR_TRACE · [serve] trace)')
    s.add_argument('--usage', dest='usage', default=None, metavar='on|off', help='토큰 · 계정 기록 모으기 (기본 on · KOKBAR_USAGE · [serve] usage)')
    s.add_argument('--project-dir', dest='project_dir', default=None, help='대화 기록을 모을 프로젝트 폴더 (기본: 문의 폴더에서 찾은 프로젝트 루트 · KOKBAR_PROJECT_DIR)')
    s.add_argument('--trace-keep', dest='trace_keep', default=None, metavar='N', help='진단 기록 보관 일수 (기본 14, 1~365)')
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser('say', help='채팅에 말 남기기 · 완료 처리')
    s.add_argument('text', nargs='*')
    s.add_argument('--ask', default='')
    s.add_argument('--usage', default=None, metavar='on|off', help='off 면 이 say 에서 토큰 기록을 모으지 않는다 (KOKBAR_USAGE)')
    s.add_argument('--project-dir', dest='project_dir', default=None, help='토큰 기록을 모을 프로젝트 폴더 (KOKBAR_PROJECT_DIR)')
    s.add_argument('--kind', default='진행', choices=records_kinds())
    s.add_argument('--dir', default=None, help='기록 폴더 — 문의(asks.md)와 답(notes.jsonl)이 같은 폴더일 때')
    s.add_argument('--asks-dir', dest='asks_dir', default=None, help='asks.md 가 있는 폴더')
    s.add_argument('--notes', default=None, help='답 파일(.jsonl) 또는 그 폴더')
    s.add_argument('--label', default='', help='그 문의에 붙일 이름 (labels.json)')
    s.add_argument('--card', default='', help='카드 id (hook 에 넘긴다 · notes 의 card)')
    s.add_argument('--state', default='', help='카드 상태 (hook 에 넘긴다)')
    s.add_argument('--hook', default=None, help='프로젝트 특유 동작 — 셸 명령, 표준입력에 JSON')
    s.add_argument('--need', action='store_true', help='사용자 결정을 기다린다 — 막대 · 기록의 「확인 필요」 에 뜬다')
    s.add_argument('--img', action='append', default=[], metavar='FILE',
                   help='답에 붙일 사진 (PNG · JPEG, 한 장 5MB · 4장까지) — 앞에 전= · 후= 를 붙이면 꼬리표 (예 --img 후=after.png)')
    s.set_defaults(fn=cmd_say)

    s = sub.add_parser('wait', help='receiver.log 에 새 ASK 줄이 올 때까지 기다린다 (--source 로 출처 거르기)')
    s.add_argument('--log', default=None, help='수신기 표준출력을 받는 파일 (기본 <--dir>/receiver.log)')
    s.add_argument('--dir', default=None, help='기록 폴더 — --log 가 없으면 그 안의 receiver.log')
    s.add_argument('--source', action='append', default=None, metavar='이름|포트|호스트:포트',
                   help='이 출처의 문의만 (여러 번). 이어 묻기는 처음 문의의 출처로 본다 — 어느 화면에서 쳤든 그 세션이 받는다')
    s.add_argument('--after', default='', metavar='문의 id', help='그 문의 줄 다음부터 본다 (다시 걸 때 그 사이 온 것을 놓치지 않게). 없으면 지금 끝부터')
    s.add_argument('--count', type=int, default=1, help='몇 건 받고 끝낼까 (기본 1)')
    s.add_argument('--timeout', type=float, default=0, help='초. 지나면 종료 코드 3 (기본 없음)')
    s.add_argument('--interval', type=float, default=0.5, help=argparse.SUPPRESS)
    s.set_defaults(fn=cmd_wait)

    s = sub.add_parser('read', help='문의를 읽었다고 남긴다 — 막대 기록에 「읽음」 (wait 로 받으면 저절로)')
    s.add_argument('ids', nargs='+', metavar='문의 id')
    s.add_argument('--dir', default=None, help='기록 폴더 (asks.md · reads.json)')
    s.set_defaults(fn=cmd_read)

    s = sub.add_parser('mcp', help='MCP 서버 (stdio) — kokbar_pending · kokbar_get · kokbar_reply')
    s.add_argument('--dir', required=True, help='기록 폴더 (asks.md · notes.jsonl · reads.json)')
    s.add_argument('--also', action='append', default=[], metavar='이름=문의폴더[:답폴더]', help='다른 기록을 읽기 전용으로 섞는다 (reply 거절)')
    s.set_defaults(fn=lambda a, st: __import__('kokbar_server.mcp', fromlist=['serve']).serve(
        a.dir, [__import__('kokbar_server.receiver', fromlist=['also_spec']).also_spec(x) for x in a.also]))

    s = sub.add_parser('release', help='build/kokbar.js + 서버 스냅샷 → releases/<버전>/ (덮어쓰기 거절)')
    s.add_argument('version')
    s.add_argument('--changes', default=None, help='CHANGELOG 조각 글 (없으면 build/CHANGELOG.md)')
    s.add_argument('--releases', default=None)
    s.add_argument('--build', default=None, help='브라우저 빌드 폴더 (기본 <콕바 폴더>/build)')
    s.set_defaults(fn=cmd_release)

    s = sub.add_parser('vendor', help='releases/<버전> 을 <폴더>/<버전>/ 에 풀고 체크섬 검사')
    s.add_argument('folder')
    s.add_argument('version')
    s.add_argument('--releases', default=None)
    s.set_defaults(fn=cmd_vendor)

    s = sub.add_parser('doctor', help='릴리스 · vendor 폴더 · 수신기 점검')
    s.add_argument('--port', default=None)
    s.add_argument('--vendor', action='append', default=None, help='vendor 로 푼 폴더 (여러 번)')
    s.add_argument('--releases', default=None)
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser('trace', help='진단 기록 요약 — 어긋난 문의 · 연결 · 판 (trace/ 폴더)')
    s.add_argument('--dir', '--output-dir', dest='dir', default=None, help='기록 폴더 (KOKBAR_DIR · dir · 기본: 지금 폴더)')
    s.add_argument('--day', default=None, help='날짜 YYYY-MM-DD (기본 오늘)')
    s.add_argument('--id', default=None, help='문의 id 또는 cid 하나만')
    s.add_argument('--errors', action='store_true', help='어긋난 것만')
    s.add_argument('--json', action='store_true', help='/trace/data 와 같은 JSON')
    s.set_defaults(fn=cmd_trace)

    s = sub.add_parser('usage', help='토큰 · 계정 기록 요약 — 문의 읽기 · 답변 쓰기 · 다시 읽음 (usage/ 폴더)')
    s.add_argument('--dir', '--output-dir', dest='dir', default=None, help='기록 폴더 (KOKBAR_DIR · dir · 기본: 지금 폴더)')
    s.add_argument('--day', default=None, help='날짜 하나 YYYY-MM-DD')
    s.add_argument('--days', type=int, default=0, help='오늘까지 N일 (기본 7, 1~120)')
    s.add_argument('--json', action='store_true', help='/usage/data 와 같은 JSON')
    s.add_argument('--project-dir', default=None, help='대화 기록을 모을 프로젝트 폴더 (기본: 문의 폴더에서 찾은 프로젝트 루트 · KOKBAR_PROJECT_DIR)')
    s.add_argument('--usage', default=None, metavar='on|off', help='off 면 모으지 않고 읽기만')
    s.add_argument('--no-collect', action='store_true', help='모으지 않고 지금 기록만 본다')
    s.add_argument('--collect-only', action='store_true', help='모으기만 하고 끝 (뒤에서 도는 일꾼용)')
    s.set_defaults(fn=cmd_usage)

    s = sub.add_parser('snippet', help='붙이는 코드 한 토막')
    s.add_argument('kind', nargs='?', default='html', choices=('html', 'react', 'next'))
    s.add_argument('--port', default=None)
    s.add_argument('--version', default=None)
    s.add_argument('--project', default=None)
    s.add_argument('--preset', default='generic')
    s.add_argument('--src', default=None, help='vendor 로 푼 파일 주소 (예 /kokbar/1.0.0/kokbar.js)')
    s.set_defaults(fn=cmd_snippet)

    s = sub.add_parser('version', help='프로그램 버전 · 있는 릴리스')
    s.set_defaults(fn=cmd_version)
    return p


def main(argv=None):
    p = build_parser()
    a = p.parse_args(argv)
    if not getattr(a, 'fn', None):
        p.print_help()
        return 1
    return a.fn(a, _settings())


if __name__ == '__main__':
    sys.exit(main())
