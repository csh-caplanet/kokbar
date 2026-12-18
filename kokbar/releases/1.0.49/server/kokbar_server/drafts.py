"""임시 저장 사진 — 막대 · 채팅에 붙였지만 아직 보내지 않은 사진 (1.0.9).

<문의 폴더>/drafts/<사이트>-<칸>/1.jpg 2.png …   사이트 = 화면 origin(예 localhost_15123), 칸 = ask · chat · fu-<문의 id>
글 · 종류는 브라우저(localStorage)가 들고, 사진만 여기 둔다. 보내면 막대가 빈 목록을 보내 폴더를 지운다.
"""
import base64
import os
import re
import shutil
from pathlib import Path

WHERE = ('ask', 'chat')
FOLLOW_UP = re.compile(r'fu-[0-9a-f]{1,64}')     # 이어서 묻기 칸 — fu-<문의 id> (1.0.17)
MAX_IMAGES = 20


def valid(where):
    return isinstance(where, str) and (where in WHERE or FOLLOW_UP.fullmatch(where) is not None)


def slug(origin):
    return re.sub(r'[^A-Za-z0-9]+', '_', origin.split('://', 1)[-1]).strip('_')[:80] or 'site'


def folder(base, origin, where):
    return Path(base) / 'drafts' / f'{slug(origin)}-{where}'


def _key(p):
    return int(p.stem) if p.stem.isdigit() else 0


def load(base, origin, where):
    d = folder(base, origin, where)
    if not d.is_dir() or d.is_symlink():
        return []
    out = []
    for p in sorted((x for x in d.iterdir() if x.suffix in ('.jpg', '.png') and x.is_file() and not x.is_symlink()), key=_key):
        mime = 'image/png' if p.suffix == '.png' else 'image/jpeg'
        out.append(f'data:{mime};base64,' + base64.b64encode(p.read_bytes()).decode())
    return out


def save(base, origin, where, decoded):
    """decoded = [(확장자, 바이트)…]. 빈 목록이면 지운다. 임시 폴더에 다 쓴 뒤 바꿔치기한다."""
    d = folder(base, origin, where)
    if not decoded:
        shutil.rmtree(d, ignore_errors=True)
        return 0
    tmp = d.with_name(d.name + '.tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for i, (ext, data) in enumerate(decoded, 1):
        (tmp / f'{i}.{ext}').write_bytes(data)
    old = d.with_name(d.name + '.old')
    shutil.rmtree(old, ignore_errors=True)
    if d.exists():
        os.rename(d, old)
    os.rename(tmp, d)
    shutil.rmtree(old, ignore_errors=True)
    return len(decoded)
