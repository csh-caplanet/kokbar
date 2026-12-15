"""atelier/release.sh (서버 포함 판) · bin/compat — 임시 forge 사본으로만 (진짜 releases/ 는 건드리지 않는다)."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE = Path(__file__).resolve().parents[2]
CORE = FORGE / 'core'
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

from devhub import link as core_link  # noqa: E402

SERVER_FILES = ('routes.py', 'link.py', 'v1.py', 'ledger.py', 'vote.py', 'trace.py')
IGNORE = shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store')


def _writable(root):
    for dp, dns, fns in os.walk(root):
        os.chmod(dp, os.stat(dp).st_mode | stat.S_IWUSR)
        for fn in fns:
            p = os.path.join(dp, fn)
            os.chmod(p, os.stat(p).st_mode | stat.S_IWUSR)


def kv(path):
    out = {}
    for ln in Path(path).read_text(encoding='utf-8').splitlines():
        if not ln.strip() or ln.startswith('#'):
            continue
        if '>=' in ln:
            k, v = ln.split('>=', 1)
            out[k.strip() + '>='] = v.strip()
        else:
            k, v = ln.split('=', 1)
            out[k.strip()] = v.strip()
    return out


class Sandbox:
    """forge 의 필요한 부분만 떠 온 임시 폴더"""

    def __init__(self, atelier_version='1.0.2'):
        self.td = tempfile.mkdtemp(prefix='w7-release-', dir=str(FORGE / '.tmp') if (FORGE / '.tmp').is_dir() else None)
        self.root = Path(self.td)
        a = self.root / 'atelier'
        (a / 'web').mkdir(parents=True)
        (a / 'adapters').mkdir()
        shutil.copy2(FORGE / 'atelier' / 'release.sh', a / 'release.sh')
        for n in ('atelier.html', 'favicon.svg', 'ledger.html', 'trace.html'):
            shutil.copy2(FORGE / 'atelier' / 'web' / n, a / 'web' / n)
        for n in SERVER_FILES:
            shutil.copy2(FORGE / 'atelier' / n, a / n)
        shutil.copy2(FORGE / 'atelier' / 'adapters' / 'example.py', a / 'adapters' / 'example.py')
        ks = self.root / 'kokbar' / 'server' / 'kokbar_server'
        ks.mkdir(parents=True)
        for n in ('usage.py', 'usage.html'):   # Atelier 에는 usage 자기 사본이 없다 — release.sh 가 콕바 판을 담는다
            shutil.copy2(FORGE / 'kokbar' / 'server' / 'kokbar_server' / n, ks / n)
        shutil.copytree(FORGE / 'core' / 'devhub', self.root / 'core' / 'devhub', ignore=IGNORE)
        (a / 'VERSION').write_text(atelier_version + '\n', encoding='utf-8')
        (a / 'CHANGELOG.md').write_text(
            '# Atelier 버전 (머리)\n\n> 머리 설명 한 줄\n\n- 1.0.1 — 둘째 (2026-12-04)\n- 1.0.0 — 첫 (2026-12-04)\n', encoding='utf-8')
        for v in ('1.0.0', '1.0.1'):   # 옛 화면만 사본
            d = a / 'releases' / v
            d.mkdir(parents=True)
            (d / 'atelier.html').write_text('old', encoding='utf-8')
            (d / 'VERSION').write_text(v + '\n', encoding='utf-8')
        self.kr = self.root / 'kokbar' / 'releases'
        for v in ('1.0.42', '1.0.43'):
            self.kokbar(v)
        (self.root / 'bin').mkdir()
        shutil.copy2(FORGE / 'bin' / 'compat', self.root / 'bin' / 'compat')

    def kokbar(self, v, link=None, caps='ask,history,notes,events,activity,inbox,cards'):
        d = self.kr / v
        d.mkdir(parents=True, exist_ok=True)
        (d / 'kokbar.js').write_text('x', encoding='utf-8')
        (d / 'VERSION').write_text(v + '\n', encoding='utf-8')
        if link is not None:
            (d / 'LINK').write_text(f'tool=kokbar\nversion={v}\nlink={link}\ncaps={caps}\n', encoding='utf-8')
        return d

    def atelier(self, v, link=None, kmin='1.0.44', caps='ask,cards,activity'):
        d = self.root / 'atelier' / 'releases' / v
        d.mkdir(parents=True, exist_ok=True)
        (d / 'VERSION').write_text(v + '\n', encoding='utf-8')
        if link is not None:
            (d / 'LINK').write_text(f'tool=atelier\nversion={v}\nlink={link}\nkokbar>={kmin}\ncaps={caps}\n', encoding='utf-8')
        return d

    def release(self, ver, note='바뀐 것', env=None):
        e = dict(os.environ)
        e.pop('KOKBAR_MIN', None)
        e.update(env or {})
        return subprocess.run(['sh', str(self.root / 'atelier' / 'release.sh'), ver, note],
                              capture_output=True, text=True, timeout=60, env=e)

    def compat(self, *args):
        return subprocess.run([sys.executable, str(self.root / 'bin' / 'compat'), *args],
                              capture_output=True, text=True, timeout=60)

    def cleanup(self):
        _writable(self.root)
        shutil.rmtree(self.root, ignore_errors=True)


class ReleaseShTest(unittest.TestCase):

    def setUp(self):
        self.sb = Sandbox()
        self.rel = self.sb.root / 'atelier' / 'releases'

    def tearDown(self):
        self.sb.cleanup()

    def test_server_shape_readonly_sums(self):
        r = self.sb.release('1.0.2', '서버 포함 첫 판')
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.rel / '1.0.2'
        want = ['web/atelier.html', 'web/favicon.svg', 'web/ledger.html', 'VERSION', 'CHANGELOG.md', 'LINK', 'SHA256SUMS',
                'server/atelier/adapters/example.py', 'server/core/devhub/__init__.py', 'server/core/devhub/http.py',
                'server/core/devhub/schema.sql', 'server/core/devhub/link.py'] + [f'server/atelier/{n}' for n in SERVER_FILES]
        for n in want:
            self.assertTrue((d / n).is_file(), n)
        self.assertFalse(list(d.rglob('__pycache__')))
        self.assertFalse(list(d.rglob('*.pyc')))
        self.assertEqual((d / 'VERSION').read_text(encoding='utf-8').strip(), '1.0.2')
        self.assertIn('서버 포함 첫 판', (d / 'CHANGELOG.md').read_text(encoding='utf-8'))
        self.assertEqual((d / 'web' / 'atelier.html').read_bytes(), (FORGE / 'atelier' / 'web' / 'atelier.html').read_bytes())
        # SHA256SUMS — 모든 파일(자기 빼고), shasum -c 통과
        listed = sorted(l.split('  ', 1)[1] for l in (d / 'SHA256SUMS').read_text(encoding='utf-8').splitlines() if l)
        files = sorted(p.relative_to(d).as_posix() for p in d.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
        self.assertEqual(listed, files)
        c = subprocess.run(['shasum', '-a', '256', '-c', 'SHA256SUMS'], cwd=d, capture_output=True, text=True)
        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
        # 읽기 전용 (파일 · 폴더 모두)
        self.assertFalse(os.access(d, os.W_OK))
        self.assertFalse(os.access(d / 'server' / 'core' / 'devhub', os.W_OK))
        self.assertFalse(os.access(d / 'web' / 'atelier.html', os.W_OK))
        # LINK
        k = kv(d / 'LINK')
        self.assertEqual(k['tool'], 'atelier')
        self.assertEqual(k['version'], '1.0.2')
        self.assertEqual(k['link'], str(core_link.LINK))
        self.assertEqual(k['kokbar>='], '1.0.44')   # LINK 있는 콕바 판이 없으면 가장 높은 판의 다음
        self.assertTrue(k['caps'])
        # 맨 위 CHANGELOG — 머리는 그대로, 새 줄은 첫 「- 」 줄 앞
        lines = (self.sb.root / 'atelier' / 'CHANGELOG.md').read_text(encoding='utf-8').splitlines()
        self.assertEqual(lines[:4], ['# Atelier 버전 (머리)', '', '> 머리 설명 한 줄', ''])
        self.assertTrue(lines[4].startswith('- 1.0.2 — 서버 포함 첫 판 ('), lines[4])
        self.assertTrue(lines[5].startswith('- 1.0.1 — 둘째'))
        # 옛 판은 그대로
        self.assertEqual((self.rel / '1.0.1' / 'atelier.html').read_text(encoding='utf-8'), 'old')

    def test_usage_files_included(self):
        r = self.sb.release('1.0.2', 'usage')
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.rel / '1.0.2'
        for n in ('server/atelier/usage.py', 'server/atelier/usage.html', 'web/usage.html', 'server/core/devhub/usage_load.py'):
            self.assertTrue((d / n).is_file(), n)

    def test_refuses_overwrite(self):
        self.assertEqual(self.sb.release('1.0.2').returncode, 0)
        before = (self.rel / '1.0.2' / 'SHA256SUMS').read_bytes()
        log = (self.sb.root / 'atelier' / 'CHANGELOG.md').read_bytes()
        r = self.sb.release('1.0.2', '또')
        self.assertEqual(r.returncode, 1)
        self.assertIn('덮어쓰지 않음', r.stderr)
        self.assertEqual((self.rel / '1.0.2' / 'SHA256SUMS').read_bytes(), before)
        self.assertEqual((self.sb.root / 'atelier' / 'CHANGELOG.md').read_bytes(), log)

    def test_version_checks(self):
        for bad in ('1.0', '1.0.2a', 'v1.0.2', '01.0.2'):
            r = self.sb.release(bad)
            self.assertEqual(r.returncode, 2, (bad, r.stderr))
        # VERSION 파일과 다르면 거절
        r = self.sb.release('1.0.3')
        self.assertEqual(r.returncode, 2)
        self.assertIn('atelier/VERSION', r.stderr)
        # 올라가기만 — 가장 높은 낸 판(1.0.1)보다 낮거나 같으면 거절
        (self.sb.root / 'atelier' / 'VERSION').write_text('1.0.0\n', encoding='utf-8')
        shutil.rmtree(self.rel / '1.0.0')
        r = self.sb.release('1.0.0')
        self.assertEqual(r.returncode, 2)
        self.assertIn('올라가기만', r.stderr)
        self.assertEqual(sorted(p.name for p in self.rel.iterdir()), ['1.0.1'])
        # 1.0.10 > 1.0.9 (숫자 비교)
        self.sb.atelier('1.0.9')
        (self.sb.root / 'atelier' / 'VERSION').write_text('1.0.10\n', encoding='utf-8')
        self.assertEqual(self.sb.release('1.0.10').returncode, 0)

    def test_kokbar_min(self):
        self.sb.kokbar('1.0.44', link=1)
        self.sb.kokbar('1.0.45', link=1)
        self.assertEqual(self.sb.release('1.0.2').returncode, 0)
        self.assertEqual(kv(self.rel / '1.0.2' / 'LINK')['kokbar>='], '1.0.44')   # LINK 있는 가장 낮은 판
        (self.sb.root / 'atelier' / 'VERSION').write_text('1.0.3\n', encoding='utf-8')
        r = self.sb.release('1.0.3', env={'KOKBAR_MIN': '1.0.45'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(kv(self.rel / '1.0.3' / 'LINK')['kokbar>='], '1.0.45')
        (self.sb.root / 'atelier' / 'VERSION').write_text('1.0.4\n', encoding='utf-8')
        self.assertEqual(self.sb.release('1.0.4', env={'KOKBAR_MIN': 'x'}).returncode, 2)

    def test_real_version_file(self):
        v = (FORGE / 'atelier' / 'VERSION').read_text(encoding='utf-8').strip()
        self.assertEqual(core_link.atelier_version(), v)   # /__at/ping · run.json 의 version
        self.assertRegex(v, r'^\d+\.\d+\.\d+$')


class CompatTest(unittest.TestCase):

    def setUp(self):
        self.sb = Sandbox()

    def tearDown(self):
        self.sb.cleanup()

    def run_compat(self):
        r = self.sb.compat('--forge', str(self.sb.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        j = json.loads((self.sb.root / 'COMPAT.json').read_text(encoding='utf-8'))
        return j, (self.sb.root / 'COMPAT.md').read_text(encoding='utf-8')

    def level(self, j, k, a):
        def inside(v, rg):
            from_, to = rg.split('~') if '~' in rg else (rg, rg)
            key = lambda s: tuple(int(x) for x in s.split('.'))
            return key(from_) <= key(v) <= key(to)
        hits = [p['level'] for p in j['pairs'] if inside(k, p['kokbar']) and inside(a, p['atelier'])]
        self.assertEqual(len(hits), 1, (k, a, j['pairs']))
        return hits[0]

    def test_levels(self):
        sb = self.sb
        sb.kokbar('1.0.44', link=1, caps='ask,history,notes,events,inbox')            # cards 없음
        sb.kokbar('1.0.45', link=1, caps='ask,history,notes,events,inbox,cards')      # 카드
        sb.kokbar('1.0.46', link=1)                                                     # 카드 + 활동
        sb.kokbar('2.0.0', link=2)
        sb.atelier('1.0.2', link=1, kmin='1.0.44')
        sb.atelier('1.0.3', link=1, kmin='1.0.46')
        sb.atelier('1.0.4', link=1, kmin='1.0.44', caps='ask,cards')                   # 활동 없음
        j, md = self.run_compat()
        self.assertEqual(self.level(j, '1.0.43', '1.0.2'), '없음')      # link 없음 = 연동 없음
        self.assertEqual(self.level(j, '1.0.46', '1.0.1'), '없음')      # 화면만 사본
        self.assertEqual(self.level(j, '1.0.44', '1.0.2'), 'v1 기본')
        self.assertEqual(self.level(j, '1.0.45', '1.0.2'), '+카드 칩')
        self.assertEqual(self.level(j, '1.0.46', '1.0.2'), '+활동')
        self.assertEqual(self.level(j, '1.0.45', '1.0.3'), 'v1 기본')   # 콕바가 최소 판보다 낮음
        self.assertEqual(self.level(j, '1.0.46', '1.0.3'), '+활동')
        self.assertEqual(self.level(j, '1.0.46', '1.0.4'), '+카드 칩')
        self.assertEqual(self.level(j, '2.0.0', '1.0.2'), 'v1 기본')    # link 다름
        self.assertIn('손으로 고치지 않음', md.splitlines()[0] + md.splitlines()[1] + md.splitlines()[2])
        self.assertIn('손으로 고치지 않음', j['note'])
        self.assertIn('1.0.42~1.0.43', md)
        # 같은 입력이면 같은 바이트 (시각을 싣지 않는다)
        a = (sb.root / 'COMPAT.json').read_bytes(), (sb.root / 'COMPAT.md').read_bytes()
        self.run_compat()
        self.assertEqual(a, ((sb.root / 'COMPAT.json').read_bytes(), (sb.root / 'COMPAT.md').read_bytes()))

    def test_nothing_linked_yet(self):
        j, md = self.run_compat()
        self.assertEqual([p['level'] for p in j['pairs']], ['없음'])
        self.assertEqual(j['kokbar'][0]['from'], '1.0.42')
        self.assertEqual(j['kokbar'][0]['link'], None)

    def test_after_release_sh(self):
        # release.sh 가 쓴 LINK 를 compat 가 그대로 읽는다
        self.sb.kokbar('1.0.44', link=1)
        self.assertEqual(self.sb.release('1.0.2').returncode, 0)
        j, _ = self.run_compat()
        self.assertEqual(self.level(j, '1.0.44', '1.0.2'), '+활동')
        self.assertEqual(self.level(j, '1.0.43', '1.0.2'), '없음')

    def test_bad_link_file(self):
        d = self.sb.kokbar('1.0.44')
        (d / 'LINK').write_text('link=abc\n', encoding='utf-8')
        r = self.sb.compat('--forge', str(self.sb.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn('1.0.44', r.stderr)
        self.assertFalse((self.sb.root / 'COMPAT.json').exists())


if __name__ == '__main__':
    unittest.main()
