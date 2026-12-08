"""연동 코어 (2026-12-04 W5) — [atelier.link] 설정 · data/run.json · 옛 /ping 의 role · kb card from-ask · kb up / kb down.

kb up / down 은 진짜 프로세스(kb serve · kokbar serve)를 띄운다 — 포트는 support.PORTS(8792~8795) 안의 빈 것 둘.
"""
import contextlib
import io
import json
import os
import socket
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

import support
from devhub import cli, config, link
from devhub.store import open_store

ASKS_MD = '''# 문의

- [ ] 2026-12-04 10:00 · abc123def456
    [로컬 화면 문의]
    화면: 회원 목록
    주소: http://127.0.0.1:8799/admin/members
    종류: 요청
    출처: 127.0.0.1:8799
    요청: 합계가 틀린다
    둘째 줄
    화면 사진:
      /tmp/x/asks/20261204-100000-abc123def456-1.png

- [x] 2026-12-04 10:05 · fff000fff000
    화면: 홈
    주소: http://127.0.0.1:8799/
    종류: 질문
    요청: 이건 왜 이래?
    결과: 답함
'''


def two_ports():
    got = []
    for p in support.PORTS:
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(('127.0.0.1', p))
            got.append(p)
        except OSError:
            pass
        finally:
            s.close()
        if len(got) == 2:
            return got
    raise unittest.SkipTest('빈 포트 둘이 없다')


def write_kokbar(root, port=8799, extra=''):
    root = Path(root)
    (root / '.kokbar').mkdir(parents=True, exist_ok=True)
    (root / '.kokbar' / 'asks.md').write_text(ASKS_MD, encoding='utf-8')
    (root / 'kokbar.toml').write_text(
        f'project = "test"\ndir = ".kokbar"\n\n[serve]\nport = {port}\nforge_dir = "off"\nactivity = "off"\n{extra}', encoding='utf-8')
    return root / 'kokbar.toml'


def run_cli(*argv):
    out, errb = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(errb):
        code = cli.main(list(argv))
    return code, out.getvalue(), errb.getvalue()


class LinkConfigTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def test_defaults(self):
        cfg = support.make_project(self.t, port=8799)
        self.assertEqual(cfg.link, {'kokbar': 'auto', 'auto_cards': 'inbox'})

    def test_bad_values(self):
        with self.assertRaises(config.ConfigError):
            support.make_project(self.t, port=8799, extra='\n[atelier.link]\nauto_cards = "some"\n')
        with self.assertRaises(config.ConfigError):
            support.make_project(self.t, port=8799, extra='\n[atelier.link]\nkokbar = 3\n')
        with self.assertRaises(config.ConfigError):
            support.make_project(self.t, port=8799, extra='\n[atelier.link]\nkokbar = ""\n')
        for v in ('inbox', 'request', 'all', 'off'):
            self.assertEqual(support.make_project(self.t, port=8799, extra=f'\n[atelier.link]\nauto_cards = "{v}"\n').link['auto_cards'], v)

    def test_find_auto(self):
        write_kokbar(self.t, port=8711)
        cfg = support.make_project(self.t, port=8799)
        k = config.find_kokbar(cfg)
        self.assertEqual(k['mode'], 'auto')
        self.assertEqual(k['toml'], (self.t / 'kokbar.toml').resolve())
        self.assertEqual(k['dir'], (self.t / '.kokbar').resolve())
        self.assertEqual((k['port'], k['project']), (8711, 'test'))

    def test_find_auto_serve_dir_and_up(self):
        """[serve] dir 이 맨 위 dir 보다 먼저 · 프로젝트 폴더보다 위의 kokbar.toml 도 찾는다"""
        write_kokbar(self.t, extra='dir = "inbox2"\n')
        sub = self.t / 'app'
        cfg = support.make_project(sub, port=8799)
        self.assertEqual(config.find_kokbar(cfg)['dir'], (self.t / 'inbox2').resolve())

    def test_find_off_and_missing(self):
        write_kokbar(self.t)
        cfg = support.make_project(self.t, port=8799, extra='\n[atelier.link]\nkokbar = "off"\n')
        self.assertEqual(config.find_kokbar(cfg), {'mode': 'off', 'toml': None, 'dir': None, 'port': None, 'project': ''})
        cfg = support.make_project(self.t / 'x', port=8799, extra='\n[atelier.link]\nkokbar = "../nowhere"\n')
        k = config.find_kokbar(cfg)
        self.assertEqual((k['mode'], k['toml'], k['dir']), ('path', None, None))
        self.assertTrue(any('nowhere' in w for w in cfg.warnings))

    def test_find_path_toml_or_folder(self):
        write_kokbar(self.t / 'k', port=8712)
        cfg = support.make_project(self.t / 'p', port=8799, extra=f'\n[atelier.link]\nkokbar = "{self.t / "k" / "kokbar.toml"}"\n')
        k = config.find_kokbar(cfg)
        self.assertEqual((k['mode'], k['dir'], k['port']), ('path', (self.t / 'k' / '.kokbar').resolve(), 8712))
        cfg = support.make_project(self.t / 'p', port=8799, extra=f'\n[atelier.link]\nkokbar = "{self.t / "k" / ".kokbar"}"\n')
        k = config.find_kokbar(cfg)                            # 문의 폴더를 바로 — toml 없이
        self.assertEqual((k['toml'], k['dir'], k['port']), (None, (self.t / 'k' / '.kokbar').resolve(), None))
        cfg = support.make_project(self.t / 'p', port=8799, extra=f'\n[atelier.link]\nkokbar = "{self.t / "k"}"\n')
        self.assertEqual(config.find_kokbar(cfg)['toml'], (self.t / 'k' / 'kokbar.toml').resolve())   # toml 이 든 폴더


class RunFileTest(support.HubCase):
    def test_run_file_written_and_removed(self):
        p = Path(self.cfg.data_dir) / 'run.json'
        info = json.loads(p.read_text())
        for k in ('tool', 'version', 'link', 'port', 'pid', 'project', 'nonce', 'started', 'caps'):
            self.assertIn(k, info)
        self.assertEqual((info['tool'], info['link'], info['port'], info['pid'], info['project']),
                         ('atelier', 1, self.port, os.getpid(), 'test'))
        self.assertIsInstance(info['caps'], list)
        self.assertEqual(oct(p.stat().st_mode & 0o777), '0o600')
        st, _, d = self.req('GET', '/__hub/ping')
        self.assertEqual((d['nonce'], d['link'], d['tool']), (info['nonce'], 1, 'kokbar'))
        self.assertEqual(link.read_run(p)['nonce'], info['nonce'])
        self.hub.stop()
        self.assertFalse(p.exists())
        self.hub.stop = lambda: None

    def test_other_run_file_not_removed(self):
        """내가 쓴 것이 아니면(다른 nonce) 끌 때 지우지 않는다"""
        p = Path(self.cfg.data_dir) / 'run.json'
        other = dict(json.loads(p.read_text()), nonce='other')
        p.write_text(json.dumps(other))
        self.hub.stop()
        self.assertTrue(p.exists())
        self.hub.stop = lambda: None

    def test_legacy_ping_role(self):
        st, _, d = self.req('GET', '/ping')
        self.assertEqual((st, d['tool'], d['v'], d['project']), (200, 'kokbar', 1, 'test'))
        self.assertEqual((d['role'], d['server']), ('atelier-hub', 'devhub'))

    def test_read_run_dead_pid(self):
        p = Path(self.cfg.data_dir) / 'run.json'
        info = json.loads(p.read_text())
        p.write_text(json.dumps(dict(info, pid=999999)))
        self.assertIsNone(link.read_run(p))
        p.write_text('{깨짐')
        self.assertIsNone(link.read_run(p))


class CardFromAskTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)
        write_kokbar(self.t)
        self.cfg = support.make_project(self.t, port=8799, extra='\n[atelier]\nboard = "rel"\n')
        self.cp = str(self.cfg.path)

    def tearDown(self):
        self._t.cleanup()

    def test_from_ask_defect_then_decision(self):
        code, out, err = run_cli('--config', self.cp, 'card', 'from-ask', 'abc123def456')
        self.assertEqual(code, 0, err)
        self.assertIn('kq-abc123def456', out)
        st = open_store(self.cfg)
        cards = {c['id']: c for c in st.cards('rel')}
        c = cards['kq-abc123def456']
        self.assertEqual((c['type'], c['kind'], c['inbox'], c['title']), ('defect', 'real', False, '합계가 틀린다'))
        self.assertEqual(c['kokbar']['ask'], 'abc123def456')
        self.assertEqual(c['kokbar']['url'], 'http://127.0.0.1:8799/admin/members')
        self.assertEqual(c['kokbar']['images'], 1)
        self.assertEqual(st.ask_link('rel', kokbar='abc123def456')['card_id'], 'kq-abc123def456')
        st.close()
        code, out, err = run_cli('--config', self.cp, 'card', 'from-ask', 'abc123def456', '--type', 'decision')
        self.assertEqual(code, 0, err)
        st = open_store(self.cfg)
        c = {c['id']: c for c in st.cards('rel')}['kq-abc123def456']
        self.assertEqual((c['type'], c['status']), ('decision', 'ask'))
        self.assertEqual(len(st.ask_links('rel')), 1)
        code, out, err = run_cli('--config', self.cp, 'card', 'from-ask', 'abc123def456', '--type', 'decision')
        self.assertEqual(code, 0, err)
        self.assertIn('그대로', out)

    def test_not_found_and_off(self):
        code, _, err = run_cli('--config', self.cp, 'card', 'from-ask', 'zzz')
        self.assertEqual(code, cli.EXIT_NOTFOUND, err)
        cfg = support.make_project(self.t / 'o', port=8799, extra='\n[atelier.link]\nkokbar = "off"\n')
        code, _, err = run_cli('--config', str(cfg.path), 'card', 'from-ask', 'abc123def456')
        self.assertEqual(code, cli.EXIT_ERR)
        self.assertIn('off', err)

    def test_card_shape_helper(self):
        from devhub import asks_md
        a = [x for x in asks_md.parse_asks(ASKS_MD) if x['id'] == 'abc123def456'][0]
        inbox = link.card_from_ask(a, inbox=True)
        self.assertEqual((inbox['id'], inbox['inbox'], inbox['type'], inbox['status']), ('kq-abc123def456', True, 'inbox', 'open'))
        self.assertEqual(inbox['kind'], 'inbox')                # 받은 칸 카드는 결함 · 결정 수에 안 센다 (kind ≠ real)
        with self.assertRaises(ValueError):
            link.card_from_ask(a, type_='엉뚱')
        self.assertEqual([link.backoff(n) for n in range(1, 9)], [1, 2, 4, 8, 16, 32, 60, 60])


def _get(url, timeout=2):
    with urllib.request.urlopen(urllib.request.Request(url, headers={}), timeout=timeout) as r:
        return json.loads(r.read())


class UpDownTest(unittest.TestCase):
    """진짜 프로세스 — kb up 이 kb serve · kokbar serve 를 따로 띄우고, kb down 이 실행 파일의 pid 만 끈다."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)
        self.hub_port, self.kb_port = two_ports()
        self.pids = []

    def tearDown(self):
        for pid in self.pids:                         # 시험이 남긴 것이 있으면 (내가 띄운 pid 만)
            try:
                os.kill(pid, 15)
            except OSError:
                pass
        self._t.cleanup()

    def _up(self, cfg):
        code, out, err = run_cli('--config', str(cfg.path), 'up', '--timeout', '20')
        run = link.read_run(Path(cfg.data_dir) / 'run.json')
        if run:
            self.pids.append(run['pid'])
        up = Path(cfg.data_dir) / 'up.json'
        if up.exists():
            self.pids += [v['pid'] for v in json.loads(up.read_text()).values() if v.get('pid')]
        return code, out, err

    def test_up_down_both(self):
        write_kokbar(self.t, port=self.kb_port)
        cfg = support.make_project(self.t, port=self.hub_port)
        code, out, err = self._up(cfg)
        self.assertEqual(code, 0, out + err)
        lines = [ln for ln in out.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 2, out)
        self.assertTrue(lines[0].startswith('Atelier'), out)
        self.assertTrue(lines[1].startswith('콕바'), out)
        self.assertIn(str(self.kb_port), lines[1])
        run = link.read_run(Path(cfg.data_dir) / 'run.json')
        self.assertNotEqual(run['pid'], os.getpid())
        self.assertEqual(_get(f'http://127.0.0.1:{self.hub_port}/__hub/ping')['nonce'], run['nonce'])
        self.assertEqual(_get(f'http://127.0.0.1:{self.kb_port}/ping')['project'], 'test')
        # 두 번째 up — 이미 켜짐, 새로 띄우지 않는다
        code, out2, err = self._up(cfg)
        self.assertEqual(code, 0, out2 + err)
        self.assertIn('이미', out2)
        self.assertEqual(link.read_run(Path(cfg.data_dir) / 'run.json')['pid'], run['pid'])
        # down — 둘 다 꺼지고 실행 파일이 없어진다
        code, out3, err = run_cli('--config', str(cfg.path), 'down')
        self.assertEqual(code, 0, out3 + err)
        self.assertFalse(link.pid_alive(run['pid']))
        self.assertFalse((Path(cfg.data_dir) / 'run.json').exists())
        with self.assertRaises(OSError):
            _get(f'http://127.0.0.1:{self.kb_port}/ping', timeout=1)

    def test_up_atelier_only(self):
        cfg = support.make_project(self.t, port=self.hub_port, extra='\n[atelier.link]\nkokbar = "off"\n')
        code, out, err = self._up(cfg)
        self.assertEqual(code, 0, out + err)
        lines = [ln for ln in out.splitlines() if ln.strip()]
        self.assertTrue(lines[0].startswith('Atelier'), out)
        self.assertIn('콕바', lines[1])
        self.assertIn('끔', lines[1])
        code, out, err = run_cli('--config', str(cfg.path), 'down')
        self.assertEqual(code, 0, out + err)
        deadline = time.monotonic() + 3
        while (Path(cfg.data_dir) / 'run.json').exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertFalse((Path(cfg.data_dir) / 'run.json').exists())

    def test_down_nothing_running(self):
        cfg = support.make_project(self.t, port=self.hub_port, extra='\n[atelier.link]\nkokbar = "off"\n')
        code, out, err = run_cli('--config', str(cfg.path), 'down')
        self.assertEqual(code, 0, out + err)
        self.assertIn('꺼져', out)

    def test_up_port_taken_fails(self):
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 앞 시험이 남긴 TIME_WAIT 은 넘는다 (듣는 중인 포트는 kb serve 가 못 잡는다)
        s.bind(('127.0.0.1', self.hub_port))
        s.listen(1)
        try:
            cfg = support.make_project(self.t, port=self.hub_port, extra='\n[atelier.link]\nkokbar = "off"\n')
            code, out, err = self._up(cfg)
            self.assertNotEqual(code, 0, out)
            self.assertIn('Atelier', err)
        finally:
            s.close()


if __name__ == '__main__':
    unittest.main()
