"""kokbar release · vendor · doctor — 임시 releases · build 폴더로만 (진짜 <forge 폴더>/kokbar/releases 는 건드리지 않는다)."""
import os
import subprocess
import unittest

import support as S
from kokbar_server import __version__, releases

V = __version__


def kb(*args, cwd=None):
    return subprocess.run(['sh', str(S.BIN), *args], capture_output=True, text=True, cwd=cwd, timeout=30)


@unittest.skipIf(os.environ.get('KOKBAR_RUNTIME') == 'node',
                 'release · vendor · doctor 는 Python 판 전용 명령 — Node 판은 거절만 한다(test_runtime_parity.PythonOnly 가 본다)')
class ReleaseTest(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.rel = self.tmp.path / 'releases'
        self.build = self.tmp.path / 'build'
        self.build.mkdir()
        # 진짜 build/kokbar.js 처럼 막대 버전 줄(web/build.py 의 `const VERSION = "…";`)을 넣는다 — release 가 요청 번호와 대조한다 (1.0.37)
        (self.build / 'kokbar.js').write_text(f'/* kokbar 시험 */\nconst VERSION = "{V}";\nwindow.Kokbar={{mount:function(){{return{{destroy:function(){{}}}}}}}};\n', encoding='utf-8')
        (self.build / 'kokbar.d.ts').write_text('export declare function mount(o: object): { destroy(): void };\n', encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def release(self, version=V, *extra):
        return kb('release', version, '--releases', str(self.rel), '--build', str(self.build), *extra)

    def test_release_makes_readonly_snapshot(self):
        r = self.release(V, '--changes', '첫 판')
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.rel / V
        for name in ('kokbar.js', 'kokbar.d.ts', 'VERSION', 'CHANGELOG.md', 'SHA256SUMS', 'server/kokbar_server/receiver.py',
                     'server/hooks/atelier_card.py', 'server/compat/serve_ask.py', 'bin/kokbar',
                     'server/node/kokbar.mjs', 'bin/kokbar.cmd'):   # Node 판 · Windows 입구 (1.0.31 — python3 가 없는 곳의 2순위)
            if name.startswith('server/compat/') and not (S.KOKBAR / name).exists():
                continue   # 배포판은 compat(옛 관리자 앱 호환)을 뺀다
            self.assertTrue((d / name).is_file(), name)
        self.assertFalse(list(d.rglob('__pycache__')))
        self.assertEqual((d / 'VERSION').read_text(encoding='utf-8').strip(), V)
        self.assertIn('첫 판', (d / 'CHANGELOG.md').read_text(encoding='utf-8'))
        ok, problems = releases.verify(d)
        self.assertTrue(ok, problems)
        self.assertFalse(os.access(d / 'kokbar.js', os.W_OK))
        self.assertFalse(os.access(d, os.W_OK))

    def test_release_writes_link(self):
        # 연동 판 (2026-12-04) — releases/<판>/LINK 에 link · caps. bin/compat 가 읽는다. SHA256SUMS 에 들고 vendor 에는 안 든다
        from kokbar_server import receiver
        self.assertEqual(self.release().returncode, 0)
        d = self.rel / V
        got = dict(l.split('=', 1) for l in (d / 'LINK').read_text(encoding='utf-8').splitlines() if '=' in l and not l.startswith('#'))
        self.assertEqual(got['tool'], 'kokbar')
        self.assertEqual(got['version'], V)
        self.assertEqual(got['link'], str(receiver.LINK))
        self.assertEqual(got['caps'], ','.join(receiver.CAPS))
        self.assertIn('  LINK', (d / 'SHA256SUMS').read_text(encoding='utf-8'))
        self.assertTrue(releases.verify(d)[0])
        self.assertNotIn('LINK', releases.VENDOR_FILES)

    def test_release_refuses_overwrite(self):
        self.assertEqual(self.release().returncode, 0)
        before = (self.rel / V / 'SHA256SUMS').read_bytes()
        (self.build / 'kokbar.js').write_text('바뀐 것', encoding='utf-8')
        r = self.release()
        self.assertEqual(r.returncode, 1)
        self.assertIn('덮어쓰지 않는다', r.stderr)
        self.assertEqual((self.rel / V / 'SHA256SUMS').read_bytes(), before)

    def test_release_needs_build(self):
        (self.build / 'kokbar.js').unlink()
        r = self.release()
        self.assertEqual(r.returncode, 1)
        self.assertIn('web/build.py', r.stderr)
        self.assertFalse((self.rel / V).exists())

    def test_release_bad_or_mismatched_version(self):
        self.assertEqual(self.release('1.0').returncode, 1)
        self.assertEqual(self.release('9.9.9').returncode, 1)   # 서버 __version__ 과 다르다
        self.assertEqual(list(self.rel.glob('*')) if self.rel.exists() else [], [])

    def test_release_refuses_other_bar_version(self):
        # build/kokbar.js 에 박힌 막대 VERSION 이 요청 번호와 다르면 내지 않는다 (1.0.37) — 옛 빌드를 새 번호로 내는 사고 막기
        (self.build / 'kokbar.js').write_text('const VERSION = "1.0.1";\nwindow.Kokbar={};\n', encoding='utf-8')
        r = self.release()
        self.assertEqual(r.returncode, 1)
        self.assertIn('막대 버전', r.stderr)
        self.assertFalse((self.rel / V).exists())
        # 버전 줄이 아예 없어도(손으로 만든 · 깨진 빌드) 거절
        (self.build / 'kokbar.js').write_text('window.Kokbar={};\n', encoding='utf-8')
        r = self.release()
        self.assertEqual(r.returncode, 1)
        self.assertIn('막대 버전', r.stderr)
        self.assertFalse((self.rel / V).exists())

    def test_vendor_checksum(self):
        self.assertEqual(self.release().returncode, 0)
        dest = self.tmp.path / 'public' / 'kokbar'
        r = kb('vendor', str(dest), V, '--releases', str(self.rel))
        self.assertEqual(r.returncode, 0, r.stderr)
        got = sorted(p.name for p in (dest / V).iterdir())
        self.assertEqual(got, ['CHANGELOG.md', 'SHA256SUMS', 'VERSION', 'kokbar.d.ts', 'kokbar.js'])
        self.assertEqual((dest / V / 'kokbar.js').read_bytes(), (self.rel / V / 'kokbar.js').read_bytes())
        self.assertTrue(releases.verify(dest / V)[0])
        # 다시 해도 같으면 그대로
        r = kb('vendor', str(dest), V, '--releases', str(self.rel))
        self.assertEqual(r.returncode, 0)
        self.assertIn('이미 같은 것', r.stdout)
        # doctor 는 맞다고 본다
        r = kb('doctor', '--vendor', str(dest), '--releases', str(self.rel))
        self.assertEqual(r.returncode, 0, r.stdout)
        # 손으로 고치면 vendor · doctor 둘 다 잡는다
        f = dest / V / 'kokbar.js'
        os.chmod(f, 0o644)
        f.write_text('손으로 고침', encoding='utf-8')
        r = kb('vendor', str(dest), V, '--releases', str(self.rel))
        self.assertEqual(r.returncode, 1)
        self.assertIn('다르다', r.stderr)
        r = kb('doctor', '--vendor', str(dest), '--releases', str(self.rel))
        self.assertEqual(r.returncode, 1)
        self.assertIn('다름 kokbar.js', r.stdout)

    def test_vendor_refuses_broken_release_and_latest(self):
        self.assertEqual(self.release().returncode, 0)
        self.assertEqual(kb('vendor', str(self.tmp.path / 'v'), 'latest', '--releases', str(self.rel)).returncode, 1)
        self.assertEqual(kb('vendor', str(self.tmp.path / 'v'), '2.0.0', '--releases', str(self.rel)).returncode, 1)
        js = self.rel / V / 'kokbar.js'
        os.chmod(js, 0o644)
        js.write_text('깨짐', encoding='utf-8')
        r = kb('vendor', str(self.tmp.path / 'v'), V, '--releases', str(self.rel))
        self.assertEqual(r.returncode, 1)
        self.assertIn('원본 릴리스 체크섬', r.stderr)
        self.assertFalse((self.tmp.path / 'v' / V).exists())


if __name__ == '__main__':
    unittest.main()
