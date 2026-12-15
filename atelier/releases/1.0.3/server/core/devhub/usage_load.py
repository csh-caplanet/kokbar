"""토큰 · 계정 기록(usage) 모듈 찾기 — Atelier 는 수집 코드를 베끼지 않고 콕바 판 usage.py 를 경로로 불러 쓴다.

찾는 차례: 환경변수 DEVTOOLS_USAGE_PY(있으면 그것만 — 시험 · 직접 지정) → <forge>/atelier/usage.py(고정 판에 release.sh 가 복사)
→ <forge>/kokbar/server/kokbar_server/usage.py. 어느 것도 못 불러오면 None — 부른 쪽은 「꺼짐」 으로 보여 준다(오류 없음).
화면 파일 usage.html 은 모듈 옆에서 찾는다.
"""
import os
import sys
from pathlib import Path

from . import config

NAME = 'atelier_usage'


def candidates():
    env = os.environ.get('DEVTOOLS_USAGE_PY', '').strip()
    if env:
        return [Path(env)]
    root = config.FORGE_ROOT
    return [root / 'atelier' / 'usage.py', root / 'kokbar' / 'server' / 'kokbar_server' / 'usage.py']


def load():
    """→ (module, path) 또는 (None, None)"""
    from importlib import util
    if NAME in sys.modules and getattr(sys.modules[NAME], '__file__', None):
        m = sys.modules[NAME]
        if any(str(p) == m.__file__ for p in candidates()):
            return m, Path(m.__file__)
    for p in candidates():
        try:
            if not p.is_file():
                continue
            spec = util.spec_from_file_location(NAME, p)
            mod = util.module_from_spec(spec)
            sys.modules[NAME] = mod
            spec.loader.exec_module(mod)
            if not all(hasattr(mod, n) for n in ('collect', 'data', 'loop', 'on_say')):
                sys.modules.pop(NAME, None)
                continue
            return mod, p
        except Exception:   # noqa: BLE001 — 못 불러오면 다음 후보, 끝내 없으면 꺼짐
            sys.modules.pop(NAME, None)
    return None, None


def html(path):
    """usage.html 바이트 (모듈 옆 → atelier/web). 없으면 None"""
    for p in ([Path(path).with_name('usage.html')] if path else []) + [config.FORGE_ROOT / 'atelier' / 'web' / 'usage.html']:
        try:
            return p.read_bytes()
        except OSError:
            continue
    return None
