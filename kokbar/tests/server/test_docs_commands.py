"""문서의 코드(펜스 · 인라인)에 적힌 `kokbar <명령>` 이 실제 있는 명령인지 본다 (r49 O1 — 없는 `kokbar init` 이 공개 README · AGENTS 에 있었다).

대상: kokbar/docs/*.md · 공개판 oss/ 의 README · AGENTS · llms.txt (oss/ 가 없으면 그쪽은 건너뛴다).
명령 이름은 `bin/kokbar --help` 에서 읽는다 — 새 명령을 만들어 문서에 맞추지 않는다.
"""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
KOKBAR = ROOT / 'kokbar' / 'bin' / 'kokbar'
FILES = sorted((ROOT / 'kokbar' / 'docs').glob('*.md'))
OSS = ROOT / 'oss'
for rel in ('README.md', 'README.ko.md', 'kokbar/README.md', 'kokbar/README.ko.md', 'kokbar/AGENTS.md', 'kokbar/llms.txt', 'llms.txt', 'AGENTS.md'):
    if (OSS / rel).is_file():
        FILES.append(OSS / rel)

# 줄 · 인라인 코드의 맨 앞에서 시작하는 명령만(「kokbar http://…」 처럼 이름으로 쓰인 곳은 안 본다) + uvx --from "…" kokbar <명령>
CMD = re.compile(r'^\s*(?:\$\s+)?(?:[\w./~-]*/bin/)?kokbar[ \t]+([a-z][a-z-]*)\b|^\s*uvx\s+--from\s+\S+\s+kokbar[ \t]+([a-z][a-z-]*)\b')


def real_commands():
    out = subprocess.run([str(KOKBAR), '--help'], capture_output=True, text=True, timeout=30).stdout
    m = re.search(r'\{([a-z,-]+)\}', out)
    return set(m.group(1).split(',')) if m else set()


def code_chunks(text):
    fenced = re.findall(r'```[^\n]*\n(.*?)```', text, re.S)
    rest = re.sub(r'```[^\n]*\n.*?```', '', text, flags=re.S)
    return fenced + re.findall(r'`([^`\n]+)`', rest)


class DocCommands(unittest.TestCase):
    def test_commands_in_docs_exist(self):
        real = real_commands()
        self.assertIn('serve', real)
        bad = []
        for f in FILES:
            for chunk in code_chunks(f.read_text(encoding='utf-8')):
                for line in chunk.splitlines():
                    if re.match(r'\s*(#|//)', line):
                        continue
                    m = CMD.match(line)
                    name = m and (m.group(1) or m.group(2))
                    if name and name not in real:
                        bad.append(f'{f.relative_to(ROOT)}: kokbar {name}')
        self.assertEqual(sorted(set(bad)), [], '문서에 있는데 실제 없는 명령')


if __name__ == '__main__':
    unittest.main()
