"""발행 게이트 2차 지적 고침 시험 (2026-12-11 fix2) — gate2/codex-verdict.md N01~N04 · claude-verdict.md 낮음(SSE 슬롯).

칸 이름의 N01 … 이 지적 번호. 고침 전에 먼저 써서 실패를 확인한 칸들이다 (.tmp/forge-suite/fix2/failfirst-<번호>.log).
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from test_fix1 import CapHub, load_file, FORGE

from devhub import cli
from devhub import config as config_mod

sys.path.insert(0, str(FORGE / 'kokbar' / 'server'))
from kokbar_server import trace as KT          # noqa: E402
from kokbar_server import records              # noqa: E402

NODE = shutil.which('node')
MJS = FORGE / 'kokbar' / 'server' / 'node' / 'kokbar.mjs'


def git_init(d):
    subprocess.run(['git', 'init', '-q', str(d)], check=True)


def ignored(repo, rel):
    return subprocess.run(['git', '-C', str(repo), 'check-ignore', '-q', '--', rel]).returncode == 0


# ── N01 trace 숫자 — 세 구현이 같게 ───────────────────────
class N01(unittest.TestCase):
    CASES = ['{"ev":"send.ok","n":1.0,"ms":1e3,"st":200.0}',
             '{"ev":"send.ok","n":2.9,"ms":0.5,"st":404.7}',
             '{"ev":"send.ok","n":0.5,"ms":-1.0,"st":1000.0}',
             '{"ev":"send.ok","n":100000.0,"ms":86400000.0,"st":999.0}',
             '{"ev":"send.ok","n":100001.0,"ms":86400001,"st":true}',
             '{"ev":"send.ok","n":1e999,"ms":"5","st":null}']

    def setUp(self):
        self.T = load_file('fix2_atelier_trace', FORGE / 'atelier' / 'trace.py')

    def node_build(self, e):
        js = MJS.read_text(encoding='utf-8')
        start, end = js.index('const TR = '), js.index('function trRows(', js.index('const TR = '))
        pre = 'const actNum=v=>typeof v === "number" && Number.isFinite(v)?v:null; const g0=(d,k)=>d[k];\n'
        p = subprocess.run([NODE, '-e', pre + js[start:end] + '\nconsole.log(JSON.stringify(trBuild(1,"bar","send.ok",' + json.dumps(e) + ')));'],
                           capture_output=True, text=True, check=True)
        return json.loads(p.stdout)

    def test_N01_python_atelier_same(self):
        for raw in self.CASES:
            e = json.loads(raw)
            with self.subTest(raw):
                self.assertEqual(self.T.clean_row(e, src='bar', t=1), KT.build(1, 'bar', e['ev'], e))

    @unittest.skipUnless(NODE, 'node 없음')
    def test_N01_node_same(self):
        for raw in self.CASES:
            e = json.loads(raw)
            with self.subTest(raw):
                self.assertEqual(self.node_build(e), KT.build(1, 'bar', e['ev'], e))
                self.assertEqual(self.node_build(e), self.T.clean_row(e, src='bar', t=1))

    def test_N01_integral_floats_kept(self):
        r = self.T.clean_row(json.loads(self.CASES[0]), src='bar', t=1)
        self.assertEqual((r['n'], r['ms'], r['st']), (1, 1000, 200))


# ── N02 수신기가 만드는 백업 · 임시 이름은 모두 제외 ────────
class N02(unittest.TestCase):
    def kq(self, d):
        git_init(d)
        kd = d / 'kq'
        kd.mkdir()
        with mock.patch.object(cli.config_mod, 'find_kokbar', return_value={'dir': kd, 'toml': d / 'kokbar.toml'}):
            cli.kokbar_dir_gitignore(NS(root=d))
        return kd

    def test_N02_cid_corruption_backup_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            kd = self.kq(d)
            (kd / 'cids.json').write_text('[["synthetic-cid","synthetic-id"],')
            records._cid_rows(str(kd))
            backups = list(kd.glob('cids.json.bad-*'))
            self.assertTrue(backups)
            for b in backups:
                self.assertTrue(ignored(d, f'kq/{b.name}'), b.name)

    def test_N02_every_receiver_made_name_is_ignored(self):
        names = ['cids.json.bad-20261211-101010', 'cids.json.bad-20261211-101010-2', 'cids.json.tmp-0123456789ab', 'reads.hold.json',
                 'trace/dropped.json.tmp', 'trace/.lock.x', 'activity/dropped.json.tmp', 'drafts/x.tmp', 'drafts/x.old', '.run/run.json.123.tmp',
                 'cids.lock/tmp-abc', 'asks/a.png']
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.kq(d)
            for n in names:
                with self.subTest(n):
                    self.assertTrue(ignored(d, 'kq/' + n))


# ── N03 옛 생성 .gitignore 를 바꿀 때 사용자 줄을 지우지 않는다 ─
class N03(unittest.TestCase):
    def test_N03_old_ignore_preserves_user_rules(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            git_init(d)
            kd = d / 'kq'
            kd.mkdir()
            (kd / '.gitignore').write_text(cli.KOKBAR_GI_OLD_HEAD + '\n*\n!.gitignore\n!kokbar.toml\n# local additions\nprivate/\n')
            with mock.patch.object(cli.config_mod, 'find_kokbar', return_value={'dir': kd, 'toml': d / 'kokbar.toml'}):
                cli.kokbar_dir_gitignore(NS(root=d))
                text = (kd / '.gitignore').read_text()
                self.assertIn('private/', text.splitlines())
                self.assertIn('# local additions', text)
                self.assertNotIn('\n*\n', '\n' + text + '\n')               # 예전 생성 줄은 없어졌다
                self.assertTrue(ignored(d, 'kq/private/settings.env'))
                self.assertTrue(ignored(d, 'kq/asks.md'))
                self.assertFalse(ignored(d, 'kq/kokbar.toml'))
                self.assertFalse(ignored(d, 'kq/v1.0.0/kokbar.js'))
                again = text
                cli.kokbar_dir_gitignore(NS(root=d))                         # 두 번째 실행은 바꾸지 않는다
                self.assertEqual((kd / '.gitignore').read_text(), again)

    def test_N03_generated_section_is_marked(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            kd = d / 'kq'
            kd.mkdir()
            (kd / '.gitignore').write_text(cli.KOKBAR_GI_OLD_HEAD + '\n*\n!.gitignore\n!kokbar.toml\nmine.txt\n')
            with mock.patch.object(cli.config_mod, 'find_kokbar', return_value={'dir': kd, 'toml': d / 'kokbar.toml'}):
                cli.kokbar_dir_gitignore(NS(root=d))
            lines = (kd / '.gitignore').read_text().splitlines()
            self.assertLess(lines.index('mine.txt'), lines.index(cli.KOKBAR_GI_HEAD.strip()))
            self.assertIn('asks.md', lines[lines.index(cli.KOKBAR_GI_HEAD.strip()):])


# ── N04 살아 있는 작성자의 잠금을 뺏지 않는다 ──────────────
class N04(unittest.TestCase):
    def setUp(self):
        self.T = load_file('fix2_atelier_trace4', FORGE / 'atelier' / 'trace.py')

    def make_lock(self, base, pid, age):
        d = Path(base) / 'trace'
        d.mkdir(parents=True, exist_ok=True)
        xp = d / '.lock.x'
        xp.write_text(f'{pid} {int(time.time() * 1000)}\n')
        t = time.time() - age
        os.utime(xp, (t, t))
        return xp

    def dead_pid(self):
        p = subprocess.Popen([sys.executable, '-c', 'pass'])
        p.wait()
        return p.pid

    def test_N04_live_lock_does_not_allow_quota_overrun(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d, mock.patch.object(T, 'fcntl', None):
            a, b = T.Trace(d, day_max=4000), T.Trace(d, day_max=4000)
            inside = threading.Event()
            orig = a._bar_now

            def delayed(*args):
                n = orig(*args)
                inside.set()
                time.sleep(3.5)
                return n
            a._bar_now = delayed
            row = {'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True}
            th = threading.Thread(target=lambda: a.write([row] * 100))
            th.start()
            self.assertTrue(inside.wait(2))
            b.write([row] * 100)
            th.join(8)
            p = Path(d) / 'trace' / (datetime.date.today().isoformat() + '.jsonl')
            used = sum(len(line) for line in p.read_bytes().splitlines(keepends=True))
            self.assertLessEqual(used, 2000)

    def test_N04_python_lock_file_holds_pid(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d:
            with T.locked(d):
                head = (Path(d) / 'trace' / '.lock.x').read_text().split()
            self.assertEqual(int(head[0]), os.getpid())

    def test_N04_dead_pid_lock_is_broken_live_is_not(self):
        for mod, name in ((self.T, 'atelier'), (KT, 'receiver')):
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                xp = self.make_lock(d, self.dead_pid(), 10)
                t0 = time.monotonic()
                with mod.locked(d):
                    pass
                self.assertLess(time.monotonic() - t0, 2)
                self.assertFalse(xp.exists())
        for mod, name in ((self.T, 'atelier'), (KT, 'receiver')):
            with self.subTest(name + '-live'), tempfile.TemporaryDirectory() as d, \
                    mock.patch.object(mod, 'LOCK_WAIT', 0.6), mock.patch.object(mod, 'LOCK_STALE', 0.1):
                xp = self.make_lock(d, os.getpid(), 10)
                with self.assertRaises(OSError):
                    with mod.locked(d):
                        self.fail('살아 있는 작성자의 잠금을 뺏었다')
                self.assertTrue(xp.exists())

    def test_N04_timeout_counts_drop_with_why(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d, mock.patch.object(T, 'LOCK_WAIT', 0.4), mock.patch.object(T, 'LOCK_STALE', 0.1):
            tr = T.Trace(d)
            xp = self.make_lock(d, os.getpid(), 10)
            row = {'t': 1, 'src': 'at', 'ev': 'ask.recv', 'ok': True}
            self.assertEqual(tr.write([row, row, row]), 0)
            self.assertEqual(tr.last_drop_why, 'lock-timeout')
            self.assertEqual(tr.write_errors, 0)
            xp.unlink()
            self.assertEqual(tr.write([row]), 1)                                 # 풀린 뒤 첫 쓰기가 못 쓴 3줄을 dropped.json 에 더한다
            day = datetime.date.today().isoformat()
            got = json.loads((Path(d) / 'trace' / 'dropped.json').read_text())
            self.assertEqual(got.get(day), 3)

    def test_N04_receiver_timeout_counts_drop(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(KT, 'LOCK_WAIT', 0.4), mock.patch.object(KT, 'LOCK_STALE', 0.1):
            xp = self.make_lock(d, os.getpid(), 10)
            now = datetime.datetime.now()
            t = int(now.timestamp() * 1000)
            r = KT.build(t, 'rx', 'serve.start', {})
            self.assertEqual(KT.save(d, [r, r], t), 2)                           # 못 쓴 줄 수로 돌려준다
            self.assertEqual(KT.LAST_DROP['why'], 'lock-timeout')
            xp.unlink()
            self.assertEqual(KT.save(d, [r], t), 0)
            got = json.loads((Path(d) / 'trace' / 'dropped.json').read_text())
            self.assertEqual(got.get(now.strftime('%Y-%m-%d')), 2)

    @unittest.skipUnless(NODE, 'node 없음')
    def test_N04_node_live_lock_kept_dead_lock_broken(self):
        env = dict(os.environ, KOKBAR_RUNTIME='node')
        bin_ = FORGE / 'kokbar' / 'bin' / 'kokbar'
        for alive in (True, False):
            with self.subTest(alive=alive), tempfile.TemporaryDirectory() as d:
                (Path(d) / 'asks.md').write_text('# 콕바 문의\n')
                xp = self.make_lock(d, os.getpid() if alive else self.dead_pid(), 10)
                subprocess.run(['sh', str(bin_), 'say', '--dir', d, '--ask', 'aaaaaaaaaaa3', '--kind', '진행', 'x'],
                               env=env, capture_output=True, text=True, timeout=30)
                files = list((Path(d) / 'trace').glob('2*.jsonl'))
                if alive:
                    self.assertTrue(xp.exists())
                    self.assertEqual(files, [])
                else:
                    self.assertFalse(xp.exists())


# ── 낮음 · 끊긴 SSE 연결의 슬롯은 곧 돌아온다 ──────────────
class SseSlot(CapHub):
    CAP = 2
    PING = 15                                   # 실제 기본 핑 간격 — 시험 기본(1초)이면 이 결함이 가려진다

    def setUp(self):
        from devhub import sse
        super().setUp()
        self.hub.app.cfg.section('push')['ping_s'] = self.PING

    def test_sse_slot_freed_within_few_seconds_after_client_drop(self):
        c, r = self.open_sse()
        self.assertEqual(r.status, 200)
        self.assertEqual(self.hub.app.sse_open, 1)
        c.close()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 6 and self.hub.app.sse_open > 0:
            time.sleep(0.1)
        self.assertEqual(self.hub.app.sse_open, 0, '끊긴 연결의 슬롯이 6초 안에 돌아오지 않았다')


if __name__ == '__main__':
    unittest.main()
