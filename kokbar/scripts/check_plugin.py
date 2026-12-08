#!/usr/bin/env python3
"""Claude Code 플러그인 묶음 검사 (R3-12) — `claude plugin validate` 가 없는 CI 에서도 돈다. 표준 라이브러리만.

    python3 scripts/check_plugin.py        # 0 = 맞음, 1 = 틀린 곳을 찍는다

본다: plugin.json(이름 · 판 = web/VERSION · 설명 · homepage · license) · skills/*/SKILL.md 머리(name = 폴더 · description 1024자 · Use when)
· commands/*.md 머리 · .mcp.json(mcpServers · http url 이 127.0.0.1) · 저장소 맨 위 marketplace.json 의 이 플러그인 항목(source 폴더 · 판).
"""
import json
import re
import sys
from pathlib import Path

K = Path(__file__).resolve().parents[1]
bad = []


def need(ok, msg):
    if not ok:
        bad.append(msg)


def load(p):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        bad.append(f'{p.relative_to(K.parent)}: {e}')
        return {}


version = (K / 'web' / 'VERSION').read_text().strip()
pj = load(K / '.claude-plugin' / 'plugin.json')
need(pj.get('name') == 'kokbar', 'plugin.json name')
need(pj.get('version') == version, f'plugin.json version {pj.get("version")} != web/VERSION {version}')
need(bool(pj.get('description')), 'plugin.json description')
need(str(pj.get('homepage', '')).startswith('https://github.com/') and 'OWNER' not in pj.get('homepage', ''), 'plugin.json homepage')
need(pj.get('license') == 'MIT', 'plugin.json license')

for sk in sorted((K / 'skills').glob('*/SKILL.md')):
    m = re.match(r'---\nname: (\S+)\ndescription: (.+?)\n---\n', sk.read_text(encoding='utf-8'), re.S)
    need(bool(m), f'{sk.relative_to(K)}: front matter')
    if m:
        need(m.group(1) == sk.parent.name, f'{sk.relative_to(K)}: name must equal folder')
        need(len(m.group(2)) <= 1024, f'{sk.relative_to(K)}: description over 1024 chars')
        need('Use when' in m.group(2), f'{sk.relative_to(K)}: description needs "Use when"')

for cmd in sorted((K / 'commands').glob('*.md')):
    need(cmd.read_text(encoding='utf-8').startswith('---\ndescription: '), f'{cmd.relative_to(K)}: front matter description')

mcp = load(K / '.mcp.json')
for name, srv in (mcp.get('mcpServers') or {}).items():
    need(srv.get('type') == 'http' and str(srv.get('url', '')).startswith('http://127.0.0.1:'), f'.mcp.json {name}: http url on 127.0.0.1')
need(bool(mcp.get('mcpServers')), '.mcp.json mcpServers')

mk = K.parent / '.claude-plugin' / 'marketplace.json'
if mk.is_file():
    m = load(mk)
    ent = next((p for p in m.get('plugins', []) if p.get('name') == 'kokbar'), None)
    need(ent is not None, 'marketplace.json: no kokbar entry')
    if ent:
        need((K.parent / ent.get('source', '')).resolve() == K, f'marketplace.json source {ent.get("source")} is not this folder')
        need(ent.get('version') in (None, version), f'marketplace.json version {ent.get("version")} != {version}')

for b in bad:
    print('!!', b)
print('plugin ok' if not bad else f'{len(bad)} problem(s)')
sys.exit(1 if bad else 0)
