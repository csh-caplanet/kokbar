"""bin/kb 첫머리 Python 판 검사 (2026-12-04 W9).

python3 -P 와 tomllib 는 3.11 부터다. 3.10 이하 python3 로 부르면 -P 에서 먼저 터져 config.py 의 안내까지 못 간다 —
그래서 bin/kb(sh)가 exec 전에 판을 보고 「Python 3.11 이상 필요」 로 끝낸다.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

KB = Path(__file__).resolve().parents[2] / 'bin' / 'kb'

# 3.10 이하 흉내 — 판 검사(-c)는 실패, 그 밖에 불리면 표시를 남기고 실패
OLD_PY = """#!/bin/sh
if [ "$1" = "-c" ]; then exit 1; fi
if [ "$1" = "--version" ]; then echo "Python 3.10.12"; exit 0; fi
echo "old-python-ran $*" >&2
exit 9
"""


class KbPythonCheck(unittest.TestCase):
    def run_kb(self, *args, path=None):
        env = dict(os.environ)
        if path is not None:
            env['PATH'] = path
        return subprocess.run(['sh', str(KB), *args], capture_output=True, text=True, env=env, timeout=30)

    def test_old_python_stops_with_message(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / 'python3'
            fake.write_text(OLD_PY)
            fake.chmod(0o755)
            r = self.run_kb('--help', path=f'{d}:{os.environ.get("PATH", "")}')
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(r.stderr.rstrip().endswith('Python 3.11 이상 필요'), r.stderr)
        self.assertNotIn('old-python-ran', r.stderr)   # 옛 python3 로 devhub.cli 를 부르지 않는다

    def test_current_python_runs(self):
        r = self.run_kb('--help')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('Python 3.11 이상 필요', r.stderr)


if __name__ == '__main__':
    unittest.main()
