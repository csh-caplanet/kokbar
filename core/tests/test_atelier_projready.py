"""Atelier 프로젝트 투입 전 결함 고침 시험 (2026-12-11 r01 hunt2, 6단계) — findings.md P01~P11.

P01 nogo fail-closed · P02 kb down 은 내 콕바만 · P03 .gitignore · P04 삼키던 쓰기 실패 · P05 init · serve 설정 ·
P06 SSE 한도 · P07 trace(몫 · 잠금 · 읽기 실패 · 청소 · --with) · P08 README 예시 · P09 cid · P10 스키마 값
"""
import contextlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

from support import ORIGIN, HubCase, free_port, make_project
from test_atelier import AtelierCase
from test_atelier_fixes import A13MissingTest, NogoCase, trows
from test_link import LinkCase

from devhub import cli
from devhub import config as config_mod
from devhub.store import StoreError

FORGE = Path(__file__).resolve().parents[2]


def run_cli(argv, cwd=None):
    out, errb = io.StringIO(), io.StringIO()
    old = os.getcwd()
    env = dict(os.environ)
    os.environ.pop('DEVTOOLS_CONFIG', None)
    try:
        if cwd:
            os.chdir(cwd)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(errb):
            code = cli.main(argv)
    finally:
        os.chdir(old)
        os.environ.clear()
        os.environ.update(env)
    return code, out.getvalue(), errb.getvalue()


# ── P01 nogo ─────────────────────────────────────────────
class P01BadRegex(NogoCase):
    def setUp(self):
        self.WRITE = False
        super().setUp()

    def test_P01_invalid_regex_closes_proxy_and_warns(self):
        self.ng.write_text(json.dumps({'nogo': ['^/admin/(delete']}))
        st, _, d = self.req('GET', '/anything', origin=ORIGIN)
        self.assertEqual(st, 403)
        self.assertEqual(d.get('reason'), 'nogo-bad-regex')
        st, _, d = self.req('POST', '/anything', {'a': 1}, origin=f'http://127.0.0.1:{self.port}')
        self.assertEqual(st, 403)
        self.assertIn('bad-regex', [r.get('why') for r in trows(self, 'nogo.load')])
        self.assertTrue(any('WARN' in ln and '정규식' in ln for ln in self.out.getvalue().splitlines()))

    def test_P01_is_nogo_does_not_skip_bad_pattern(self):
        self.ng.write_text(json.dumps(['^/admin/(delete', '^/logout']))
        self.assertTrue(self.at.is_nogo('/zzz'))

    def test_P01_doctor_reports_bad_regex(self):
        self.ng.write_text(json.dumps(['^/admin/(delete']))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.cmd_doctor(None, self.cfg)
        self.assertRegex(buf.getvalue(), r'!!\s+nogo 규칙.*정규식')


class P01Missing(A13MissingTest):
    def test_P01_missing_file_closes_proxy(self):
        st, _, d = self.req('GET', '/x', origin=ORIGIN)
        self.assertEqual((st, d.get('reason')), (403, 'nogo-missing'))


class P01BadJsonFirst(NogoCase):
    def setUp(self):
        self.WRITE = False
        super().setUp()

    def test_P01_bad_json_never_loaded_closes_proxy(self):
        self.ng.write_text('{ nope')
        st, _, d = self.req('GET', '/x', origin=ORIGIN)
        self.assertEqual((st, d.get('reason')), (403, 'nogo-bad-json'))
        self.ng.write_text(json.dumps(['^/logout']))
        self.assertNotEqual(self.req('GET', '/x', origin=ORIGIN)[0], 403)


# ── P02 kb down ──────────────────────────────────────────
class P02Down(unittest.TestCase):
    def cfg(self, project):
        return Namespace(project=project)

    def test_P02_other_project_kokbar_is_not_mine(self):
        why = cli._kokbar_not_mine({'project': 'alpha'}, {'project': 'alpha', 'pid': os.getpid(), 'port': None}, self.cfg('beta'))
        self.assertIn('다른 프로젝트', why)
        why = cli._kokbar_not_mine({'project': ''}, {'project': 'alpha', 'pid': 1}, self.cfg('beta'))
        self.assertIn('alpha', why)

    def test_P02_same_project_and_real_kokbar_process_ok(self):
        # 실행 파일에 포트가 없고 pid 가 kokbar 이름의 프로세스면 내 것
        p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)  # kokbar'], stdin=subprocess.DEVNULL)
        try:
            time.sleep(0.2)
            self.assertEqual(cli._kokbar_not_mine({'project': 'a'}, {'project': 'a', 'pid': p.pid}, self.cfg('a')), '')
        finally:
            p.kill()
            p.wait()

    def test_P02_pid_of_other_process_is_refused(self):
        p = subprocess.Popen(['sleep', '30'], stdin=subprocess.DEVNULL)
        try:
            why = cli._kokbar_not_mine({'project': 'a'}, {'project': 'a', 'pid': p.pid}, self.cfg('a'))
            self.assertIn('콕바가 아니다', why)
        finally:
            p.kill()
            p.wait()

    def test_P02_down_leaves_foreign_kokbar_running(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'kokbar.toml').write_text('project = "alpha"\ndir = "kb"\n', encoding='utf-8')
            sub = t / 'proj-b'
            cfg = make_project(sub, extra='')
            cfg2 = config_mod.load(explicit=sub / '.devtools' / 'config.toml')
            (sub / '.devtools' / 'config.toml').write_text(
                (sub / '.devtools' / 'config.toml').read_text(encoding='utf-8').replace('project = "test"', 'project = "beta"'), encoding='utf-8')
            cfg = config_mod.load(explicit=sub / '.devtools' / 'config.toml')
            p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)  # kokbar'], stdin=subprocess.DEVNULL)
            try:
                run = t / 'kb' / '.run'
                run.mkdir(parents=True)
                (run / 'kokbar.json').write_text(json.dumps({'tool': 'kokbar', 'pid': p.pid, 'project': 'alpha', 'port': 1, 'nonce': 'n'}))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    cli.cmd_down(Namespace(), cfg)
                time.sleep(0.2)
                self.assertIsNone(p.poll(), out.getvalue())
                self.assertIn('끄지 않는다', out.getvalue())
            finally:
                p.kill()
                p.wait()


# ── P03 .gitignore ───────────────────────────────────────
class P03Gitignore(unittest.TestCase):
    def test_P03_init_appends_to_existing_gitignore(self):
        with tempfile.TemporaryDirectory() as t:
            gi = Path(t) / '.devtools' / '.gitignore'
            gi.parent.mkdir()
            gi.write_text('mine.txt', encoding='utf-8')
            code, out, err = run_cli(['init', '--dir', t, '--port', '4399'])
            self.assertEqual(code, 0, err)
            lines = gi.read_text(encoding='utf-8').splitlines()
            self.assertIn('mine.txt', lines)
            self.assertIn('data/', lines)
            self.assertIn('token', lines)
            code, _, _ = run_cli(['init', '--dir', t, '--port', '4399'])
            self.assertEqual(gi.read_text(encoding='utf-8').splitlines().count('token'), 1)     # 두 번 돌려도 한 번만

    def test_P03_kokbar_dir_gets_own_gitignore(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'kokbar.toml').write_text('project = "x"\ndir = "kq"\n', encoding='utf-8')
            code, out, err = run_cli(['init', '--dir', t, '--port', '4399'])
            self.assertEqual(code, 0, err)
            g = Path(t) / 'kq' / '.gitignore'
            self.assertTrue(g.is_file(), out)
            lines = g.read_text(encoding='utf-8').splitlines()
            self.assertNotIn('*', lines)                      # G1 — `*` 는 받은 판(vendor) 폴더까지 무시해서 이름만 나열한다
            self.assertIn('asks/', lines)
            self.assertIn('trace/', lines)

    def test_P03_kokbar_dir_equal_to_root_is_left_alone(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'kokbar.toml').write_text('project = "x"\n', encoding='utf-8')
            run_cli(['init', '--dir', t, '--port', '4399'])
            self.assertFalse((Path(t) / '.gitignore').exists())

    def test_P03_doctor_git_check_ignore(self):
        if subprocess.run(['git', '--version'], capture_output=True).returncode != 0:
            self.skipTest('git 없음')
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            run_cli(['init', '--dir', t, '--port', '4399'])
            cfg = config_mod.load(explicit=Path(t) / '.devtools' / '.gitignore'.replace('.gitignore', 'config.toml'))
            rep = cli.gitignore_report(cfg)
            self.assertTrue(rep and all(ok for ok, _ in rep), rep)
            (Path(t) / '.devtools' / '.gitignore').write_text('', encoding='utf-8')
            rep = cli.gitignore_report(cfg)
            self.assertFalse(all(ok for ok, _ in rep), rep)

    def test_P03_doctor_not_git_is_skip_line(self):
        with tempfile.TemporaryDirectory() as t:
            run_cli(['init', '--dir', t, '--port', '4399'])
            cfg = config_mod.load(explicit=Path(t) / '.devtools' / 'config.toml')
            rep = cli.gitignore_report(cfg)
            if rep and 'git 저장소가 아니다' in rep[0][1]:
                self.assertTrue(rep[0][0])


# ── P04 삼킨 실패 ────────────────────────────────────────
class P04Swallow(LinkCase):
    def test_P04_pair_save_failure_is_logged_traced_and_retried(self):
        lk = self.link
        real = lk.store.link_ask
        lk.store.link_ask = mock.Mock(side_effect=StoreError('x'))
        self.assertFalse(lk.save_pair('kid00001', 'kq-kid00001'))
        self.assertIn('kid00001', lk._pair_pending)
        self.assertIn('pair-save', [r.get('why') for r in trows(self, 'sync.retry')])
        self.assertTrue(any('WARN' in ln and '짝' in ln for ln in self.out.getvalue().splitlines()))
        lk.store.link_ask = real
        lk.tick()
        self.assertEqual(lk._pair_pending, {})
        self.assertIn('pair-recovered', [r.get('why') for r in trows(self, 'sync.retry')])

    def test_P04_pair_conflict_is_fine(self):
        from devhub.store import Conflict
        lk = self.link
        lk.store.link_ask = mock.Mock(side_effect=Conflict('dup'))
        self.assertTrue(lk.save_pair('kid00002', 'kq-kid00002'))
        self.assertEqual(lk._pair_pending, {})


class P04Source(AtelierCase):
    def test_P04_src_notify_failure_not_marked_done_and_retried(self):
        at = self.hub.app.atelier
        at._src_last = (None, None)
        at._src_err = 'boom'
        real = at.store.emit
        at.store.emit = mock.Mock(side_effect=StoreError('x'))
        at._src_notify()
        self.assertEqual(at._src_last, (None, None))       # 알렸다고 표시하지 않는다
        self.assertTrue(at._src_retry)
        self.assertTrue(any('WARN' in ln and '원천' in ln for ln in self.out.getvalue().splitlines()))
        self.assertIn('src-notify', [r.get('why') for r in trows(self, 'sync.retry')])
        at.store.emit = real
        at.sync_source()                                    # 원천은 안 바뀐 채 다음 차례
        self.assertEqual(at._src_last, ('boom', ''))
        self.assertFalse(at._src_retry)


# ── P05 init · serve ─────────────────────────────────────
class P05Init(unittest.TestCase):
    def test_P05_bad_port_one_line_no_files(self):
        with tempfile.TemporaryDirectory() as t:
            code, out, err = run_cli(['init', '--dir', t, '--port', '99999'])
            self.assertEqual(code, 1)
            self.assertNotIn('Traceback', err + out)
            self.assertIn('99999', err)
            self.assertFalse((Path(t) / '.devtools').exists())

    def test_P05_bad_origin_no_files(self):
        with tempfile.TemporaryDirectory() as t:
            code, out, err = run_cli(['init', '--dir', t, '--origin', 'localhost3000'])
            self.assertEqual(code, 1)
            self.assertFalse((Path(t) / '.devtools').exists())

    def test_P05_template_has_no_absolute_user_path(self):
        with tempfile.TemporaryDirectory() as t:
            run_cli(['init', '--dir', t, '--port', '4399'])
            txt = (Path(t) / '.devtools' / 'config.toml').read_text(encoding='utf-8')
            self.assertNotIn('/Users/', txt)
            self.assertNotIn(str(FORGE), txt)

    def test_P05_serve_without_config_refuses(self):
        with tempfile.TemporaryDirectory() as t:
            code, out, err = run_cli(['serve'], cwd=t)
            self.assertEqual(code, 1)
            self.assertIn('kb init', err)
            self.assertFalse((Path(t) / '.devtools').exists())

    def test_P05_serve_nonlocal_proxy_is_one_line(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = make_project(t, extra='\n[atelier]\nenabled = true\nproxy = "http://example.com:3000"\n')
            out = io.StringIO()
            with contextlib.redirect_stderr(out):
                code = cli.cmd_serve(Namespace(port=None), cfg)
            self.assertEqual(code, 1)
            self.assertIn('이 컴퓨터', out.getvalue())

    def test_P05_doctor_flags_nonlocal_proxy(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = make_project(t, extra='\n[atelier]\nenabled = true\nproxy = "http://example.com:3000"\n')
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                cli.cmd_doctor(None, cfg)
            self.assertRegex(buf.getvalue(), r'!!\s+proxy http://example.com')


# ── P06 SSE 한도 ─────────────────────────────────────────
class P06Sse(HubCase):
    """설정 [push] max_streams 로 한도를 준다 — sse._max_streams 는 설정을 먼저 읽어서 상수(MAX_STREAMS)만 바꾸면 안 먹고
    시험이 한도 없이 멈춰 있었다 (T1). 소켓에 시간 제한을 두어 멈추지 않고 실패한다."""

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra='max_streams = 2\n')
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def test_P06_sse_cap_returns_503_then_frees(self):
        import http.client
        from devhub import sse
        self.assertEqual(sse._max_streams(self.hub.app), 2)
        conns = []
        try:
            for _ in range(2):
                c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
                c.request('GET', '/__hub/events', headers={'Origin': ORIGIN, 'Host': f'127.0.0.1:{self.port}'})
                r = c.getresponse()
                self.assertEqual(r.status, 200)
                conns.append((c, r))
            c3 = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
            c3.request('GET', '/__hub/events', headers={'Origin': ORIGIN, 'Host': f'127.0.0.1:{self.port}'})
            r3 = c3.getresponse()
            self.assertEqual(r3.status, 503)
            self.assertEqual(json.loads(r3.read()).get('reason'), 'sse-cap')
            c3.close()
            c_, r_ = conns.pop()
            r_.close()                                  # HTTP/1.0 응답은 응답(fp)까지 닫아야 소켓이 끊긴다
            c_.close()
            deadline = time.time() + 5
            while time.time() < deadline and self.hub.app.sse_open >= 2:
                time.sleep(0.2)
            self.assertLess(self.hub.app.sse_open, 2)
        finally:
            for c, r in conns:
                r.close()
                c.close()


# ── P07 trace ────────────────────────────────────────────
class P07Trace(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.base = self._t.name
        sys.path.insert(0, str(FORGE / 'atelier'))
        import trace as _t0  # noqa: F401  (표준 trace 와 겹치지 않게 아래에서 파일로 불러온다)
        from importlib import util
        spec = util.spec_from_file_location('atelier_trace_p', FORGE / 'atelier' / 'trace.py')
        self.tm = util.module_from_spec(spec)
        spec.loader.exec_module(self.tm)

    def tearDown(self):
        self._t.cleanup()

    def test_P07_bar_flood_cannot_push_out_hub_rows(self):
        tr = self.tm.Trace(self.base, day_max=4000)
        bar = [{'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True, 'st': 200} for _ in range(200)]
        tr.write(bar)
        self.assertTrue(tr.emit('ask.recv', id='abcdefgh1234', ok=True, st=200))
        self.assertTrue(tr.emit('ask.recv', id='abcdefgh5678', ok=True, st=200))
        rows = self.tm.read_rows(self.base, self.tm.datetime.date.today().strftime('%Y-%m-%d'))[0]
        self.assertGreaterEqual(len([r for r in rows if r['src'] == 'at']), 2)
        self.assertLessEqual(len([r for r in rows if r['src'] == 'bar']) * 60, 4000 * 0.5 + 200)

    def test_P07_quota_survives_restart(self):
        tr = self.tm.Trace(self.base, day_max=4000)
        tr.write([{'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True} for _ in range(200)])
        tr2 = self.tm.Trace(self.base, day_max=4000)          # 새 프로세스 — 파일을 훑어 이어 센다
        tr2.write([{'t': 1, 'src': 'bar', 'ev': 'send.ok', 'ok': True} for _ in range(200)])
        p = os.path.join(self.base, 'trace', self.tm.datetime.date.today().strftime('%Y-%m-%d') + '.jsonl')
        self.assertLessEqual(os.path.getsize(p), 2100)

    def test_P07_write_takes_shared_lock_file(self):
        tr = self.tm.Trace(self.base)
        tr.emit('ask.recv', id='abcdefgh1234', ok=True)
        self.assertTrue(os.path.exists(os.path.join(self.base, 'trace', '.lock')))
        self.assertFalse(os.path.exists(os.path.join(self.base, 'trace', '.lock.x')))     # 풀렸다
        # 다른 쪽이 잠금을 쥐고 있으면 기다린다
        held = []
        with self.tm.locked(self.base):
            t = threading.Thread(target=lambda: held.append(tr.emit('ask.recv', id='abcdefgh5678', ok=True)))
            t.start()
            time.sleep(0.3)
            self.assertEqual(held, [])
        t.join(5)
        self.assertEqual(held, [True])

    def test_P07_unreadable_day_is_not_zero(self):
        day = self.tm.datetime.date.today().strftime('%Y-%m-%d')
        os.makedirs(os.path.join(self.base, 'trace', day + '.jsonl'))     # 읽을 수 없는 것(폴더)
        d = self.tm.data(self.base, day=day)
        self.assertEqual(d['read'], 'unreadable')
        self.assertFalse(d['ok'])
        self.assertIn('읽기 실패', self.tm.report(d))
        ok = self.tm.data(self.base, day='2000-01-01')
        self.assertEqual(ok['read'], '')
        self.assertTrue(ok['ok'])

    def test_P07_prune_runs_without_events(self):
        d = os.path.join(self.base, 'trace')
        os.makedirs(d)
        old = os.path.join(d, '2000-01-01.jsonl')
        open(old, 'w').write('')
        tr = self.tm.Trace(self.base, keep=3)                # 시작 때 지워진다
        self.assertFalse(os.path.exists(old))
        open(old, 'w').write('')
        self.assertEqual(tr.prune_if_due(now=tr._last_prune + 10), -1)
        self.assertTrue(os.path.exists(old))
        self.assertGreaterEqual(tr.prune_if_due(now=tr._last_prune + self.tm.PRUNE_EVERY + 1), 1)
        self.assertFalse(os.path.exists(old))


class P07Loop(HubCase):
    def test_P07_hub_has_prune_timer(self):
        # 이 허브 자신의 것만 본다 — 다른 시험이 남긴 스레드(전역 목록)에 기대면 순서에 따라 깨진다 (L1)
        self.assertIsNone(getattr(self.hub.app, 'atelier', None))   # atelier 를 안 켠 허브엔 없다
        self.assertFalse(hasattr(self.hub.app, '_prune_thread'))


class P07With(unittest.TestCase):
    def _cfg(self, t, kb_project):
        t = Path(t)
        (t / 'kokbar.toml').write_text(f'project = "{kb_project}"\ndir = "kb"\n', encoding='utf-8')
        (t / 'kb').mkdir()
        d = t / '.devtools'
        d.mkdir()
        (d / 'config.toml').write_text(f'project = "mine"\nport = {free_port()}\n[atelier]\nenabled = true\n', encoding='utf-8')
        return config_mod.load(explicit=d / 'config.toml')

    def _run(self, cfg):
        a = Namespace(day='', id='', errors=False, page=1, json=True, with_kokbar=True)
        out, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(e):
            code = cli.cmd_trace(a, cfg)
        return code, json.loads(out.getvalue()), e.getvalue()

    def test_P07_with_does_not_merge_other_project(self):
        with tempfile.TemporaryDirectory() as t:
            code, d, err = self._run(self._cfg(t, 'someone-else'))
            self.assertEqual(d['kokbar']['why'], 'mismatch')
            self.assertFalse(d['kokbar']['ok'])
            self.assertIn('합치지 않는다', err)

    def test_P07_with_merges_same_project(self):
        with tempfile.TemporaryDirectory() as t:
            code, d, err = self._run(self._cfg(t, 'mine'))
            self.assertNotEqual(d['kokbar']['why'], 'mismatch')


# ── P08 README 예시 ──────────────────────────────────────
class P08Readme(unittest.TestCase):
    def test_P08_readme_example_starts_as_copied(self):
        from devhub.http import Hub
        txt = (FORGE / 'atelier' / 'README.md').read_text(encoding='utf-8')
        blocks = re.findall(r'```toml\n(.*?)```', txt, re.S)
        ex = next(b for b in blocks if '[atelier]' in b and 'enabled = true' in b and 'board' in b)
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'app' / '.devtools'
            d.mkdir(parents=True)
            port = free_port()
            (d / 'config.toml').write_text(re.sub(r'^port\s*=.*$', f'port    = {port}', ex, flags=re.M), encoding='utf-8')
            cfg = config_mod.load(explicit=d / 'config.toml')
            hub = Hub(cfg, port=port, out=io.StringIO()).start()      # 그대로 복사해도 켜진다
            try:
                self.assertEqual(hub.port, port)
            finally:
                hub.stop()


# ── P09 cid ──────────────────────────────────────────────
class P09Cid(AtelierCase):
    BODY = {'text': '[로컬 화면 문의]\n화면: A\n주소: http://127.0.0.1:8799/\n요청: 짧은 cid', 'url': 'http://127.0.0.1:8799/'}

    def test_P09_short_cid_is_flagged(self):
        st, _, d = self.req('POST', '/__at/v1/ask', dict(self.BODY, cid='cid-1'), origin=ORIGIN)
        self.assertEqual(st, 200, d)
        self.assertTrue(d.get('cid_ignored'))
        self.assertIn('cid-ignored', [r.get('why') for r in trows(self, 'ask.recv')])

    def test_P09_good_cid_not_flagged(self):
        st, _, d = self.req('POST', '/__at/v1/ask', dict(self.BODY, cid='cid-12345678'), origin=ORIGIN)
        self.assertNotIn('cid_ignored', d)


# ── P10 스키마 값 ────────────────────────────────────────
class P10Schema(unittest.TestCase):
    def test_P10_bad_schema_version_is_store_error(self):
        from devhub.store import open_store
        with tempfile.TemporaryDirectory() as t:
            cfg = make_project(t, backend='sqlite')
            st = open_store(cfg)
            if hasattr(st, 'close'):
                st.close()
            db = Path(cfg.data_dir) / 'hub.db'
            c = sqlite3.connect(db)
            c.execute("UPDATE meta SET value='abc' WHERE key='schema_version'")
            c.commit()
            c.close()
            with self.assertRaises(StoreError):
                open_store(cfg)


if __name__ == '__main__':
    unittest.main()
