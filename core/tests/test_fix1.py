"""발행 게이트 1차 NO-GO 고침 시험 (2026-12-11 fix1) — review1/codex.md R01~R06 · claude.md T1 · G1 · L1~L3.

칸 이름의 R01 · T1 … 이 지적 번호. 고침 전에 먼저 써서 실패를 확인한 칸들이다 (.tmp/forge-suite/fix1/failfirst-<번호>.log).
"""
import contextlib
import datetime
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from importlib import util
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from support import ORIGIN, HubCase, free_port, make_project

import test_atelier_fixes as F

from devhub import cli
from devhub import config as config_mod

FORGE = Path(__file__).resolve().parents[2]
TMP = FORGE / '.tmp' if (FORGE / '.tmp').is_dir() else None


def load_file(name, path):
    spec = util.spec_from_file_location(name, path)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_oss_sync():
    import importlib.machinery
    loader = importlib.machinery.SourceFileLoader('oss_sync_fix1', str(FORGE / 'bin' / 'oss-sync'))
    spec = util.spec_from_loader('oss_sync_fix1', loader)
    m = util.module_from_spec(spec)
    loader.exec_module(m)
    return m


def writable(root):
    for dp, dns, fns in os.walk(root):
        os.chmod(dp, os.stat(dp).st_mode | stat.S_IWUSR)
        for fn in fns:
            p = os.path.join(dp, fn)
            os.chmod(p, os.stat(p).st_mode | stat.S_IWUSR)


def git_ok():
    return shutil.which('git') is not None


# ── R01 배포물 모듈 누락 ───────────────────────────────────
@unittest.skipUnless((FORGE / 'bin' / 'oss-sync').is_file(), 'oss-sync 는 정본에만 있다')
class R01Dist(unittest.TestCase):
    def test_R01_every_atelier_module_is_listed_in_oss_allow_and_release_sh(self):
        m = load_oss_sync()
        mods = sorted(p.name for p in (FORGE / 'atelier').glob('*.py'))
        self.assertIn('trace.py', mods)
        sh = (FORGE / 'atelier' / 'release.sh').read_text(encoding='utf-8')
        loop = re.search(r'for f in ([a-z0-9_. ]+); do cp "\$here/\$f"', sh)
        self.assertTrue(loop, 'release.sh 의 사본 목록 줄을 못 찾았다')
        listed = loop.group(1).split()
        for n in mods:
            self.assertIn('atelier/' + n, m.ALLOW, f'oss-sync ALLOW 에 atelier/{n} 이 없다')
            self.assertIn(n, listed, f'release.sh 사본 목록에 {n} 이 없다')

    def test_R01_every_source_file_is_allowed_or_excluded(self):
        """core · atelier · kokbar/server 의 파일이 ALLOW 에 들어가거나 일부러 뺀 이유(EXCLUDE)가 있다 — 새 파일이 조용히 빠지지 않게."""
        m = load_oss_sync()
        missing = []
        for top in ('core/devhub', 'atelier', 'kokbar/server'):
            for p in sorted((FORGE / top).rglob('*')):
                if not p.is_file() or '__pycache__' in p.parts or p.suffix == '.pyc':
                    continue
                rel = str(p.relative_to(FORGE))
                if rel.startswith(('atelier/releases/', 'atelier/sim/out/')) or m.excluded(rel):
                    continue
                if not any(rel == a or rel.startswith(a + '/') for a in m.ALLOW):
                    missing.append(rel)
        self.assertEqual(missing, [], '배포판 목록(ALLOW)에 없는 정본 파일')

    def test_R01_oss_stage_imports_atelier_and_cli(self):
        m = load_oss_sync()
        with tempfile.TemporaryDirectory(dir=TMP) as t:
            stage = Path(t) / 'stage'
            try:
                m.build_stage(stage, [])
                for code in ('import atelier.routes', 'import devhub.cli'):
                    p = subprocess.run([sys.executable, '-B', '-c', f"import sys;sys.path.insert(0,'core');{code}"], cwd=stage, capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, code + '\n' + p.stderr[-600:])
            finally:
                writable(stage)

    def test_R01_release_sh_copy_imports(self):
        """release.sh 를 임시 사본 트리(실제 atelier/releases 에는 안 씀)에서 돌려 나온 server/ 가 import 된다."""
        with tempfile.TemporaryDirectory(dir=TMP) as t:
            root = Path(t)
            ign = shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store', 'releases', 'out')
            shutil.copytree(FORGE / 'atelier', root / 'atelier', ignore=ign)
            shutil.copytree(FORGE / 'core' / 'devhub', root / 'core' / 'devhub', ignore=ign)
            (root / 'atelier' / 'releases').mkdir()
            (root / 'atelier' / 'VERSION').write_text('9.9.9\n', encoding='utf-8')
            try:
                env = dict(os.environ, KOKBAR_MIN='1.0.0')
                p = subprocess.run(['sh', str(root / 'atelier' / 'release.sh'), '9.9.9', '시험'], capture_output=True, text=True, env=env)
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                srv = root / 'atelier' / 'releases' / '9.9.9' / 'server'
                for code in ('import atelier.routes', 'import devhub.cli'):
                    q = subprocess.run([sys.executable, '-B', '-c', f"import sys;sys.path.insert(0,'core');sys.path.insert(0,'.');{code}"], cwd=srv, capture_output=True, text=True)
                    self.assertEqual(q.returncode, 0, code + '\n' + q.stderr[-600:])
                self.assertTrue((root / 'atelier' / 'releases' / '9.9.9' / 'web' / 'trace.html').is_file(), 'web/trace.html 이 판에 없다')
            finally:
                writable(root)


# ── R02 kb down PID 신원 ──────────────────────────────────
class R02Down(unittest.TestCase):
    def _down(self, run, ping, proc_cmd):
        from devhub import link
        with tempfile.TemporaryDirectory() as d:
            k = {'project': 'alpha', 'mode': 'auto', 'dir': d}
            out = io.StringIO()
            with mock.patch.object(cli.config_mod, 'find_kokbar', return_value=k), \
                    mock.patch.object(link, 'read_run', return_value=None), \
                    mock.patch.object(cli, '_kokbar_run', return_value=run), \
                    mock.patch.object(cli, '_get_json', return_value=ping), \
                    mock.patch.object(cli, '_proc_cmd', return_value=proc_cmd), \
                    mock.patch.object(cli, '_stop_pid', return_value=True) as stop, \
                    contextlib.redirect_stdout(out):
                cli.cmd_down(NS(), NS(project='alpha', data_dir=d))
            return stop, out.getvalue()

    def test_R02_down_rejects_reused_pid_even_with_valid_ping(self):
        stop, out = self._down({'pid': os.getpid(), 'port': 4300, 'project': 'alpha'},
                               {'tool': 'kokbar', 'project': 'alpha', 'nonce': 'a' * 16}, 'sleep 30')
        stop.assert_not_called()
        self.assertIn('끄지 않는다', out)

    def test_R02_down_stops_when_nonce_matches(self):
        stop, out = self._down({'pid': 4242, 'port': 4300, 'project': 'alpha', 'nonce': 'a' * 16},
                               {'tool': 'kokbar', 'project': 'alpha', 'nonce': 'a' * 16}, 'python3 -m kokbar_server serve')
        stop.assert_called_once_with(4242)

    def test_R02_down_stops_when_cmdline_is_kokbar_without_nonce(self):
        stop, out = self._down({'pid': 4242, 'port': 4300, 'project': 'alpha'},
                               {'tool': 'kokbar', 'project': 'alpha', 'nonce': 'a' * 16}, 'python3 -m kokbar_server serve')
        stop.assert_called_once_with(4242)

    def test_R02_down_rejects_matching_nonce_but_foreign_cmdline_is_not_needed(self):
        """nonce 가 서로 다르면(ping 쪽이 다른 콕바) 끄지 않는다."""
        stop, out = self._down({'pid': 4242, 'port': 4300, 'project': 'alpha', 'nonce': 'b' * 16},
                               {'tool': 'kokbar', 'project': 'alpha', 'nonce': 'a' * 16}, 'python3 -m kokbar_server serve')
        stop.assert_not_called()


# ── R03 · G1 .gitignore ──────────────────────────────────
@unittest.skipUnless(git_ok(), 'git 이 없다')
class R03Gitignore(unittest.TestCase):
    def _repo(self, d):
        subprocess.run(['git', 'init', '-q', str(d)], check=True)

    def _ignored(self, d, rel):
        return subprocess.run(['git', '-C', str(d), 'check-ignore', '-q', rel]).returncode == 0

    def test_R03_gitignore_negation_cannot_expose_token(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._repo(d)
            dv = d / '.devtools'
            dv.mkdir()
            gi = dv / '.gitignore'
            gi.write_text('data/\ntoken\n__pycache__/\n!token\n')
            (dv / 'token').write_text('FAKE-REVIEW-TOKEN')
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                cli.ensure_gitignore(gi)
            self.assertTrue(self._ignored(d, '.devtools/token'), gi.read_text())
            self.assertIn('!token', err.getvalue())          # 경고
            self.assertEqual(gi.read_text().splitlines()[-1], 'token')   # 맨 끝에 다시 무시 줄

    def test_R03_negation_of_wildcard_is_caught_by_real_git_check(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._repo(d)
            dv = d / '.devtools'
            dv.mkdir()
            gi = dv / '.gitignore'
            gi.write_text('data/\ntoken\n__pycache__/\n!tok*\n')
            cli.ensure_gitignore(gi)
            self.assertTrue(self._ignored(d, '.devtools/token'), gi.read_text())

    def test_R03_idempotent_without_negation(self):
        with tempfile.TemporaryDirectory() as d:
            gi = Path(d) / '.gitignore'
            self.assertTrue(cli.ensure_gitignore(gi))
            first = gi.read_text()
            self.assertEqual(cli.ensure_gitignore(gi), [])
            self.assertEqual(gi.read_text(), first)

    def test_R03_no_git_is_skipped_and_said(self):
        with tempfile.TemporaryDirectory() as d:
            gi = Path(d) / '.gitignore'
            err = io.StringIO()
            with mock.patch.object(cli.subprocess, 'run', side_effect=FileNotFoundError('git')), contextlib.redirect_stderr(err):
                added = cli.ensure_gitignore(gi)
            self.assertTrue(added)
            self.assertIn('git', err.getvalue())

    def test_R03b_existing_kokbar_ignore_is_completed(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._repo(d)
            kd = d / 'kq'
            kd.mkdir()
            (kd / '.gitignore').write_text('mine.log\n')
            (kd / 'asks.md').write_text('synthetic')
            with mock.patch.object(cli.config_mod, 'find_kokbar', return_value={'dir': kd, 'toml': d / 'kokbar.toml'}):
                cli.kokbar_dir_gitignore(NS(root=d))
            self.assertTrue(self._ignored(d, 'kq/asks.md'))
            self.assertIn('mine.log', (kd / '.gitignore').read_text())     # 있던 줄은 그대로

    def test_G1_kokbar_ignore_lists_runtime_names_not_vendor(self):
        sys.path.insert(0, str(FORGE / 'kokbar' / 'server'))
        from kokbar_server import records
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._repo(d)
            kd = d / 'kq'
            kd.mkdir()
            with mock.patch.object(cli.config_mod, 'find_kokbar', return_value={'dir': kd, 'toml': d / 'kokbar.toml'}):
                cli.kokbar_dir_gitignore(NS(root=d))
            names = ['asks.md', 'notes.jsonl', 'cids.json', 'cids.lock/g1', 'reads.json', 'reads.hold.json', records.STARS, 'labels.json', records.EVENTS,
                     'card-links.json', 'receiver.log', '.run/kokbar.json', 'asks/photo-1.png', 'trace/2026-12-11.jsonl', 'trace/.lock', 'activity/2026-12-11.jsonl',
                     'drafts/localhost_5173-ask/1.png', 'cids.json.tmp-abcdef123456']
            for n in names:
                self.assertTrue(self._ignored(d, 'kq/' + n), f'{n} 이 무시되지 않는다')
            for n in ('1.0.45/kokbar.js', '1.0.45/VERSION', 'kokbar.toml', '.gitignore', 'sources.json'):
                self.assertFalse(self._ignored(d, 'kq/' + n), f'{n} 은 무시하면 안 된다')

    def test_G1_old_star_ignore_file_is_migrated(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._repo(d)
            kd = d / 'kq'
            kd.mkdir()
            (kd / '.gitignore').write_text('# 콕바 문의 · 사진 · 실행 기록은 저장소에 올리지 않는다 (kokbar.toml 만 올려도 된다)\n*\n!.gitignore\n!kokbar.toml\n')
            with mock.patch.object(cli.config_mod, 'find_kokbar', return_value={'dir': kd, 'toml': d / 'kokbar.toml'}):
                cli.kokbar_dir_gitignore(NS(root=d))
            self.assertFalse(self._ignored(d, 'kq/1.0.45/kokbar.js'))
            self.assertTrue(self._ignored(d, 'kq/asks.md'))


# ── R04 nogo JSON 모양 ───────────────────────────────────
class R04NogoShapeAfter(F.NogoCase):
    """처음 정상으로 읽은 뒤 모양이 틀린 파일 — 마지막 정상 규칙 유지."""
    def test_R04_malformed_object_after_load_keeps_last(self):
        self.assertTrue(self.at.is_nogo('/logout'))
        for body in ('{"nogoo": ["^/logout"]}', '{"nogo": "^/logout"}', '{"nogo": [1, 2]}', '{"nogo": null}', '"^/logout"', '5'):
            time.sleep(0.01)
            self.ng.write_text(body + ' ' * len(body))   # 크기가 달라야 다시 읽는다
            self.assertTrue(self.at.is_nogo('/logout'), body)
            self.assertEqual(self.at.nogo_problem(), '', body)
        self.ng.write_text(json.dumps({'nogo': ['^/other']}))
        self.assertFalse(self.at.is_nogo('/logout'))
        self.assertTrue(self.at.is_nogo('/other'))

    def test_R04_object_with_other_keys_is_fine(self):
        self.ng.write_text(json.dumps({'cards': [1], 'nogo': ['^/zz']}))
        self.assertTrue(self.at.is_nogo('/zz'))
        self.assertEqual(self.at.nogo_problem(), '')

    def test_R04_list_form_still_ok(self):
        self.ng.write_text(json.dumps(['^/a', '^/b']))
        self.assertTrue(self.at.is_nogo('/b'))
        self.assertEqual(self.at.nogo_problem(), '')
        self.ng.write_text(json.dumps({'nogo': []}) + ' ')
        self.assertFalse(self.at.is_nogo('/b'))
        self.assertEqual(self.at.nogo_problem(), '')


class R04NogoShapeFirst(F.NogoCase):
    def setUp(self):
        self.WRITE = False
        super().setUp()

    def test_R04_malformed_object_first_load_closes_proxy(self):
        self.ng.write_text('{"nogoo": ["^/logout"]}')
        self.assertEqual(self.at.nogo_problem(), 'bad-json')
        st, _, d = self.req('GET', '/anything', origin=ORIGIN)
        self.assertEqual((st, d.get('reason')), (403, 'nogo-bad-json'))

    def test_R04_non_string_items_first_load_closes_proxy(self):
        self.ng.write_text('{"nogo": [1, {"a": 2}]}')
        self.assertEqual(self.at.nogo_problem(), 'bad-json')


# ── R05 trace 몫 (잠금 안에서 파일 실제 상태) ─────────────
class R05R06Trace(unittest.TestCase):
    def setUp(self):
        self.T = load_file('fix1_atelier_trace', FORGE / 'atelier' / 'trace.py')

    def test_R05_two_live_trace_writers_share_bar_quota(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d:
            a = T.Trace(d, day_max=4000)
            b = T.Trace(d, day_max=4000)
            row = {'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True}
            a.write([row])
            b.write([row])
            a.write([row] * 200)
            b.write([row] * 200)
            a.write([row] * 200)
            p = Path(d) / 'trace' / (datetime.date.today().isoformat() + '.jsonl')
            used = sum(len(x) for x in p.read_bytes().splitlines(keepends=True) if json.loads(x)['src'] == 'bar')
            self.assertLessEqual(used, 2000)

    def test_R05_hub_rows_still_fit_after_bar_flood_from_two_writers(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d:
            a, b = T.Trace(d, day_max=4000), T.Trace(d, day_max=4000)
            bar = {'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True}
            for _ in range(5):
                a.write([bar] * 50)
                b.write([bar] * 50)
            self.assertGreaterEqual(a.write([{'t': 2, 'src': 'at', 'ev': 'ask.recv', 'ok': True}]), 1)

    def test_R05_external_truncate_is_followed(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d:
            a = T.Trace(d, day_max=4000)
            bar = {'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True}
            a.write([bar] * 100)
            p = Path(d) / 'trace' / (datetime.date.today().isoformat() + '.jsonl')
            p.write_bytes(b'')
            self.assertGreater(a.write([bar] * 10), 0)

    def test_R06_schema_accepts_actual_trace_rows(self):
        T = self.T
        schema = json.loads((FORGE / 'formats' / 'forge.trace.1.schema.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            tr = T.Trace(d)
            saved, bad = tr.ingest({'events': [{'ev': 'send.ok', 'n': 100001, 'ms': 86400001, 'v': '1.0.3-beta'}, {'ev': 'send.ok', 'n': 100000, 'ms': 86400000, 'v': '1.0.3'}], 'lost': 100001}, 'review')
            self.assertEqual(saved, 3)
            rows = T.read_rows(d, datetime.date.today().isoformat())[0]
        props = schema['properties']
        for r in rows:
            for k, spec in props.items():
                if k not in r:
                    continue
                if 'maximum' in spec:
                    self.assertLessEqual(r[k], spec['maximum'], (k, r))
                if 'pattern' in spec:
                    self.assertRegex(str(r[k]), spec['pattern'], (k, r))
        self.assertNotIn('n', rows[0])
        self.assertNotIn('ms', rows[0])
        self.assertNotIn('v', rows[0])
        self.assertEqual((rows[1]['n'], rows[1]['ms'], rows[1]['v']), (100000, 86400000, '1.0.3'))
        self.assertNotIn('n', rows[2])           # lost 100001 — 받는 쪽(수신기)과 같이 n 칸만 뺀다
        self.assertEqual(rows[2]['why'], 'lost')

    # ── L2 낡은 잠금이 대기보다 먼저 깨진다
    def test_L2_stale_less_than_wait(self):
        T = self.T
        self.assertLess(T.LOCK_STALE, T.LOCK_WAIT)
        sys.path.insert(0, str(FORGE / 'kokbar' / 'server'))
        from kokbar_server import trace as KT
        self.assertLess(KT.LOCK_STALE, KT.LOCK_WAIT)
        self.assertEqual((T.LOCK_STALE, T.LOCK_WAIT), (KT.LOCK_STALE, KT.LOCK_WAIT))
        mjs = (FORGE / 'kokbar' / 'server' / 'node' / 'kokbar.mjs').read_text(encoding='utf-8')
        w = int(re.search(r'LOCK_WAIT_MS: (\d+)', mjs).group(1))
        s = int(re.search(r'LOCK_STALE_MS: (\d+)', mjs).group(1))
        self.assertLess(s, w)
        self.assertEqual((s, w), (int(T.LOCK_STALE * 1000), int(T.LOCK_WAIT * 1000)))

    def test_L2_dead_writers_lock_is_broken_before_wait_ends(self):
        T = self.T
        with tempfile.TemporaryDirectory() as d:
            tr = T.Trace(d)
            os.makedirs(os.path.join(d, 'trace'), exist_ok=True)
            xp = os.path.join(d, 'trace', '.lock.x')
            open(xp, 'w').close()                        # 죽은 쓰기가 남긴 잠금 (방금 만든 것)
            t0 = time.monotonic()
            n = tr.write([{'t': 1, 'src': 'at', 'ev': 'ask.recv', 'ok': True}])
            self.assertEqual(n, 1)
            self.assertLess(time.monotonic() - t0, T.LOCK_WAIT)
            self.assertEqual(tr.write_errors, 0)


# ── T1 · L3 SSE · long-poll 한도 ─────────────────────────
class CapHub(HubCase):
    """설정 [push] max_streams 로 한도를 준다 — 상수만 바꾸면 설정 기본값(64)이 가려서 안 먹는다 (T1)."""
    CAP = 2

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=f'max_streams = {self.CAP}\n')
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def open_sse(self, timeout=5):
        import http.client
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)
        c.request('GET', '/__hub/events', headers={'Origin': ORIGIN, 'Host': f'127.0.0.1:{self.port}'})
        r = c.getresponse()                        # 200 이면 본문을 읽지 않는다 (스트림 — 끝나지 않는다)
        real_close = c.close

        def close():                               # HTTP/1.0 응답은 getresponse 가 연결을 먼저 닫아 버려서, 응답(fp)까지 닫아야 소켓이 진짜 끊긴다
            r.close()
            real_close()
        c.close = close
        return c, r

    def get(self, path, timeout=5):
        import http.client
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)
        c.request('GET', path, headers={'Origin': ORIGIN, 'Host': f'127.0.0.1:{self.port}'})
        r = c.getresponse()
        body = r.read() if r.status != 200 or 'json' in (r.getheader('Content-Type') or '') else b''
        c.close()
        return r.status, body

    def wait_open(self, n):
        deadline = time.time() + 5
        while time.time() < deadline and getattr(self.hub.app, 'sse_open', 0) > n:
            time.sleep(0.1)
        return getattr(self.hub.app, 'sse_open', 0)


class T1Cap(CapHub):
    def test_T1_config_max_streams_is_what_the_cap_reads(self):
        from devhub import sse
        self.assertEqual(sse._max_streams(self.hub.app), 2)

    def test_T1_sse_cap_returns_503_then_frees(self):
        conns = []
        try:
            for _ in range(2):
                c, r = self.open_sse()
                self.assertEqual(r.status, 200)
                conns.append(c)
            c3, r3 = self.open_sse()
            self.assertEqual(r3.status, 503)
            self.assertEqual(json.loads(r3.read()).get('reason'), 'sse-cap')
            c3.close()
            conns.pop().close()
            self.assertLess(self.wait_open(1), 2)
            c4, r4 = self.open_sse()
            self.assertEqual(r4.status, 200)
            conns.append(c4)
        finally:
            for c in conns:
                c.close()

    def test_T1_no_test_patches_constant_that_config_shadows(self):
        bad = []
        for p in sorted((FORGE / 'core' / 'tests').glob('test_*.py')):
            if p.name == 'test_fix1.py':
                continue
            if re.search(r"patch\.object\(\s*sse\s*,\s*'MAX_STREAMS'", p.read_text(encoding='utf-8')):
                bad.append(p.name)
        self.assertEqual(bad, [])


class L3LongPollCap(CapHub):
    CAP = 1

    def test_L3_long_poll_counts_against_the_same_cap_and_frees(self):
        import threading
        c, r = self.open_sse()
        self.assertEqual(r.status, 200)
        try:
            st, body = self.get('/__hub/events/poll?since=0&wait=1')
            self.assertEqual(st, 503, body)
            self.assertEqual(json.loads(body).get('reason'), 'sse-cap')
            st, body = self.get('/__hub/events/poll')            # since 없음 = 바로 끝나는 호출은 자리를 안 쓴다
            self.assertEqual(st, 200)
        finally:
            c.close()
        self.assertEqual(self.wait_open(0), 0)
        st, body = self.get('/__hub/events/poll?since=0&wait=1')
        self.assertEqual(st, 200, body)
        self.assertEqual(getattr(self.hub.app, 'sse_open', 0), 0)               # 끝나면 자리를 돌려준다

    def test_L3_long_poll_frees_slot_after_wait(self):
        for _ in range(3):
            st, body = self.get('/__hub/events/poll?since=0&wait=1')
            self.assertEqual(st, 200, body)
        self.assertEqual(getattr(self.hub.app, 'sse_open', 0), 0)


# ── L1 시험 순서 의존 ────────────────────────────────────
class L1PruneTimer(F.NogoCase):
    def test_L1_this_hub_has_its_own_prune_thread(self):
        th = self.hub.app.atelier._prune_thread
        self.assertTrue(th.is_alive())
        self.assertEqual(th.name, 'trace-prune')
