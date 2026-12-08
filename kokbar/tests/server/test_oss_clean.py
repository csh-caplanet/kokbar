"""배포판(oss) 정리 — 관리자 앱 전용 preset 이 없는 폴더에서도 막대가 묶이고 atelier preset 이 돈다 (W12, 2026-12-04)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KOKBAR = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which('node'), 'node 가 없다')
class BuildWithoutAppPreset(unittest.TestCase):
    def test_build_and_atelier_vars_without_app_preset(self):
        with tempfile.TemporaryDirectory() as d:
            k = Path(d) / 'kokbar'
            shutil.copytree(KOKBAR / 'web', k / 'web')
            (k / 'server' / 'kokbar_server').mkdir(parents=True)
            shutil.copy(KOKBAR / 'server' / 'kokbar_server' / 'fmt.js', k / 'server' / 'kokbar_server' / 'fmt.js')
            for p in (k / 'web' / 'presets').glob('*-admin.js'):   # 배포판에서 빠지는 관리자 앱 전용 preset
                p.unlink()
            out = Path(d) / 'out.js'
            r = subprocess.run([sys.executable, '-B', str(k / 'web' / 'build.py'), '--out', str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            # 묶음을 DOM 없이 돌려 PRESETS.atelier.vars 를 읽는다 (document.currentScript 없음 → 태그 붙이기 없음)
            js = ("const vm=require('vm');const fs=require('fs');"
                  "const ctx={document:{currentScript:null,querySelector:()=>null},location:{href:'http://x/',origin:'http://x'},"
                  "console,setTimeout,clearTimeout,URL};ctx.globalThis=ctx;ctx.window=ctx;vm.createContext(ctx);"
                  "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);"
                  "const v=ctx.Kokbar.presets.atelier.vars;process.stdout.write(JSON.stringify(v));")
            r = subprocess.run(['node', '-e', js, str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            self.assertIn('--kokbar-surface', r.stdout)


if __name__ == '__main__':
    unittest.main()
