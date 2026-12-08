#!/usr/bin/env python3
"""web/ 의 소스를 묶어 build/kokbar.js 한 파일(IIFE)을 만든다. 표준 라이브러리만 쓴다.

    python3 web/build.py            # → build/kokbar.js
    python3 web/build.py --out X    # 다른 자리에

묶는 순서: 머리(VERSION · 스크립트 출처 · 중복 막기) → CSS → util → fmt(server/kokbar_server/fmt.js — /inbox 와 같은 파일) → presets(generic · 관리자 앱 preset · atelier · 그 밖 이름순 — 없는 파일은 건너뛴다) → bar → chat → core → 꼬리.
다 묶은 뒤 `node --check` 를 통과해야 쓴다. 통과하지 못하면 원래 파일을 그대로 둔다.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

WEB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WEB)
# 묶는 차례 고정(옛 판과 같은 차례): generic → 관리자 앱 preset(*-admin, 배포판엔 없다 — 없으면 건너뛴다) → atelier → 그 밖 이름순


def first(names):
    return [n for n in names if n == 'generic'] + [n for n in names if n.endswith('-admin')] + [n for n in names if n == 'atelier']


def read(*p):
    with open(os.path.join(WEB, *p), encoding='utf-8') as f:
        return f.read().rstrip() + '\n'


def bundle():
    version = read('VERSION').strip()
    names = [n[:-3] for n in sorted(os.listdir(os.path.join(WEB, 'presets'))) if n.endswith('.js')]
    head_ = first(names)
    presets = head_ + [n for n in names if n not in head_]
    head = f"""/*! 콕바 (kokbar) {version} — 화면을 짚어 작업 세션에 묻는 막대 · 채팅. 한 파일 · 의존성 없음.
 * 이 파일은 forge/kokbar/web/build.py 가 만든다 — 손으로 고치지 않는다. 소스: forge/kokbar/web/
 *   <script src="…/kokbar.js" defer data-enabled="true" data-project="…" data-preset="generic"></script>
 *   data-ask-url(없으면 preset → 스크립트 출처) · data-chat="off" · data-global-paste="off" · data-chat-notes · data-chat-title · data-screen · data-mount · data-history-url · data-label · data-hosts · data-nonce
 *   코드에서: const k = Kokbar.mount({{ askUrl, project, preset, context: () => ({{…}}) }}); … k.destroy()
 */
(function (global) {{
'use strict';
const VERSION = {json.dumps(version)};
const SCRIPT = document.currentScript;
let SCRIPT_ORIGIN = '';
try {{ if ( SCRIPT && SCRIPT.src ) SCRIPT_ORIGIN = new URL(SCRIPT.src, location.href).origin; }} catch (e) {{}}
// 이미 다른 콕바가 실렸다(같은 페이지에 태그가 둘) — 다시 정의하지 않고 이 태그만 넘긴다
if ( global.Kokbar && global.Kokbar.mount ) {{ if ( SCRIPT && global.Kokbar._fromTag ) global.Kokbar._fromTag(SCRIPT); return; }}
const CSS = {json.dumps(read('kokbar.css'), ensure_ascii=False)};
const PRESETS = {{}};
"""
    fmt = open(os.path.join(ROOT, 'server', 'kokbar_server', 'fmt.js'), encoding='utf-8').read().rstrip() + '\n'
    parts = [head, read('util.js'), fmt] + [read('presets', n + '.js') for n in presets] + [read('bar.js'), read('chat.js'), read('core.js')]
    tail = """
// 옛 전역 모양(Kokbar.active · reason · config)도 같은 뜻으로 읽힌다
global.Kokbar = { version: VERSION, presets: PRESETS, mount, get: () => current, _fromTag: fromTag,
    get active() { return !! current; }, get reason() { return current ? undefined : lastReason; }, get config() { return current ? current.config : undefined; } };
if ( SCRIPT ) fromTag(SCRIPT);
})(globalThis);
"""
    return '\n'.join(parts) + tail


def main():
    ap = argparse.ArgumentParser(description='콕바 브라우저 파일 묶기')
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'kokbar.js'))
    a = ap.parse_args()
    src = bundle()
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as t:
        t.write(src)
    try:
        r = subprocess.run(['node', '--check', t.name], capture_output=True, text=True)
        if r.returncode:
            sys.stderr.write('node --check 실패 — 쓰지 않았다\n' + r.stderr)
            return 1
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            f.write(src)
    finally:
        os.unlink(t.name)
    print(f'{a.out} · {len(src.encode()):,} 바이트 · {src.count(chr(10)):,} 줄 · node --check 통과')
    # 먼저 받기 (1.0.30) — 따로 한 파일. SPA <head> 맨 앞에 붙인다
    early = read('early.js')
    r = subprocess.run(['node', '--check', os.path.join(WEB, 'early.js')], capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write('early.js node --check 실패 — 쓰지 않았다\n' + r.stderr)
        return 1
    eout = os.path.join(os.path.dirname(os.path.abspath(a.out)), 'early.js')
    with open(eout, 'w', encoding='utf-8') as f:
        f.write(early)
    print(f'{eout} · {len(early.encode()):,} 바이트')
    return 0


if __name__ == '__main__':
    sys.exit(main())
