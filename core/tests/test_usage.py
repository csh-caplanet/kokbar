"""Atelier 의 토큰 · 계정 기록 (usage, Atelier 1.0.3) — 콕바 usage.py 를 경로로 불러 쓴다.

화면 `/__at/usage` · 자료 `/__at/usage/data` · `kb usage` · `kb say --ask` 붙이기 · 끄기 · 모듈이 없을 때 「꺼짐」 · .gitignore · 고정 판 복사.
모든 시험은 HOME · CLAUDE_CONFIG_DIR 을 임시 폴더로 돌린다 (이 컴퓨터의 실제 대화 기록을 읽지 않는다). 계정은 꾸민 것만.
"""
import datetime
import io
import json
import os
import re
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from support import EVIL, ORIGIN, HubCase, free_port, make_project
from test_v1 import atelier_extra

FORGE = Path(__file__).resolve().parents[2]
UUID_A = '11111111-aaaa-4bbb-8ccc-000000000001'


def iso(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + f'{ms % 1000:03d}Z'


class UsageEnv:
    """임시 HOME 에 꾸민 대화 기록 하나 — 프로젝트 폴더 root 의 것으로"""

    KEYS = ('HOME', 'CLAUDE_CONFIG_DIR', 'CLAUDE_CODE_SESSION_ID', 'KOKBAR_USAGE', 'DEVTOOLS_USAGE_PY', 'KOKBAR_PROJECT_DIR')

    def __init__(self, root):
        self.root = Path(os.path.realpath(root))
        self.tmp = tempfile.TemporaryDirectory(dir=str(FORGE / '.tmp') if (FORGE / '.tmp').is_dir() else None)
        self.home = Path(os.path.realpath(self.tmp.name)) / 'home'
        self.cfg = self.home / '.claude'
        self.cfg.mkdir(parents=True)
        (self.home / '.claude.json').write_text(json.dumps({'oauthAccount': {'accountUuid': UUID_A, 'emailAddress': 'someone@example.com'}}))
        self._old = {k: os.environ.get(k) for k in self.KEYS}
        os.environ['HOME'] = str(self.home)
        os.environ['CLAUDE_CONFIG_DIR'] = str(self.cfg)
        for k in ('CLAUDE_CODE_SESSION_ID', 'KOKBAR_USAGE', 'DEVTOOLS_USAGE_PY', 'KOKBAR_PROJECT_DIR'):
            os.environ.pop(k, None)

    def record(self, sid='abcd1234-0000', calls=((10, 2),), tag='m', ago=60000):
        from kokbar_server import usage as U
        d = self.cfg / 'projects' / U.enc_dir(str(self.root))
        d.mkdir(parents=True, exist_ok=True)
        now = int(time.time() * 1000)
        lines = [json.dumps({'type': 'session-owner', 'sessionId': sid, 'accountUuid': UUID_A, 'organizationUuid': 'org'})]
        for i, (inp, out) in enumerate(calls):
            lines.append(json.dumps({'type': 'assistant', 'timestamp': iso(now - ago + i), 'cwd': str(self.root), 'isSidechain': False,
                                     'message': {'id': f'{tag}{i}', 'model': 'claude-test-1', 'role': 'assistant', 'content': [{'type': 'text', 'text': 'SECRET-TEXT'}],
                                                 'usage': {'input_tokens': inp, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0, 'output_tokens': out}}}))
        with open(d / f'{sid}.jsonl', 'a', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')

    def close(self):
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()


class UsageCase(HubCase):
    extra = atelier_extra('off')

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.ue = UsageEnv(self.tmp)
        self.addCleanup(self.ue.close)
        self.ue.record()
        self.before_hub()
        self.start_hub()

    def before_hub(self):
        pass

    def start_hub(self):
        from devhub.http import Hub
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=self.extra)
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def data(self, **kw):
        st, _, d = self.req('GET', '/__at/usage/data?days=7', origin=ORIGIN)
        return st, d

    def wait_total(self, want, secs=10):
        end = time.time() + secs
        d = {}
        while time.time() < end:
            st, d = self.data()
            if st == 200 and d.get('totals', {}).get('in') == want:
                return d
            time.sleep(0.2)
        return d


class ScreenAndData(UsageCase):
    def test_01_page_and_data(self):
        st, r, raw = self.req('GET', '/__at/usage')
        self.assertEqual(st, 200)
        self.assertIn('text/html', r.getheader('Content-Type'))
        self.assertIn('문의 읽기'.encode(), raw)
        d = self.wait_total(10)
        self.assertTrue(d['usage'])
        self.assertEqual((d['totals']['in'], d['totals']['out'], d['totals']['n']), (10, 2, 1))
        self.assertEqual(d['accts'][0]['acct'], 'someone')
        self.assertNotIn('example.com', json.dumps(d))
        self.assertNotIn('SECRET-TEXT', json.dumps(d))

    def test_02_data_origin_rules(self):
        st, _, _ = self.req('GET', '/__at/usage/data', origin=EVIL)
        self.assertEqual(st, 403)
        st, _, _ = self.req('GET', '/__at/usage/data', token=True)
        self.assertEqual(st, 200)

    def test_03_files_land_in_data_dir(self):
        self.wait_total(10)
        self.assertTrue((self.cfg.data_dir / 'usage' / 'cursor.json').is_file())


class OffByConfig(UsageCase):
    extra = atelier_extra('off') + '\n'

    def setUp(self):
        self.extra = atelier_extra('off').replace('[atelier.link]', 'usage = false\n\n[atelier.link]')
        super().setUp()

    def test_04_config_off_shows_off_and_reads_nothing(self):
        st, d = self.data()
        self.assertEqual(st, 200)
        self.assertFalse(d['usage'])
        self.assertEqual(d['totals']['in'], 0)
        time.sleep(0.5)
        self.assertFalse((self.cfg.data_dir / 'usage' / 'cursor.json').exists())
        st, _, raw = self.req('GET', '/__at/usage')
        self.assertEqual(st, 200)


class MissingModule(UsageCase):
    def before_hub(self):
        os.environ['DEVTOOLS_USAGE_PY'] = '/nonexistent/usage.py'   # UsageEnv.close 가 돌려 놓는다

    def test_05_no_module_is_off_without_error(self):
        st, d = self.data()
        self.assertEqual(st, 200)
        self.assertFalse(d['usage'])
        self.assertEqual(d.get('why'), 'no-module')
        st, _, raw = self.req('GET', '/__at/usage')
        self.assertEqual(st, 200)
        self.assertNotIn('Traceback', self.out.getvalue())


class CliUsage(UsageCase):
    def run_cli(self, *args):
        from devhub import cli
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(['--config', str(self.cfg.path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_06_kb_usage_json_and_text(self):
        self.hub.stop()
        code, out, err = self.run_cli('usage', '--json')
        self.assertEqual(code, 0, err)
        d = json.loads(out)
        self.assertEqual((d['totals']['in'], d['totals']['out']), (10, 2))
        code, out, _ = self.run_cli('usage')
        self.assertEqual(code, 0)
        self.assertIn('문의 읽기', out)
        self.assertNotIn('example.com', out)
        self.start_hub()

    def test_07_kb_usage_off_env(self):
        self.hub.stop()
        os.environ['KOKBAR_USAGE'] = 'off'
        code, out, _ = self.run_cli('usage', '--json')
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out)['usage'])
        self.start_hub()

    def test_08_kb_say_attaches_calls_to_ask(self):
        os.environ['CLAUDE_CODE_SESSION_ID'] = 'abcd1234-0000-1111'
        st, _, a = self.req('POST', '/__at/v1/ask', {'text': '[로컬 화면 문의]\n화면: x\n주소: http://127.0.0.1:8799/\n요청: 해줘', 'url': 'http://127.0.0.1:8799/'}, origin=ORIGIN)
        self.assertEqual(st, 200, a)
        ask = a.get('id') or a.get('ask')
        self.assertTrue(ask, a)
        # 문의가 생긴 뒤의 호출만 붙는다 — 기록 시각을 문의 뒤로
        time.sleep(1.2)
        self.ue.record(calls=((7, 3),), tag='n', ago=300)
        code, out, err = self.run_cli('say', '했다', '--ask', ask, '--kind', '완료')
        self.assertEqual(code, 0, err)
        # 동작 변경(G6U04): say 는 이력 한 줄만 남기고 수집하지 않는다 — 수집은 수신기 · 화면 · kb usage 가 하므로 kb usage 로 한 번 읽게 한다
        code, out, err = self.run_cli('usage', '--json')
        self.assertEqual(code, 0, err)
        st, _, d = self.req('GET', '/__at/usage/data?days=1', origin=ORIGIN)
        self.assertEqual(st, 200)
        asks = {x['ask']: x for x in d['asks']}
        self.assertIn(ask, asks, list(asks))
        self.assertEqual((asks[ask]['in'], asks[ask]['out']), (7, 3))


class Wiring(unittest.TestCase):
    def test_09_gitignore_has_usage(self):
        from devhub import cli
        self.assertIn('usage/', cli.KOKBAR_NEED)

    def test_10_loader_prefers_env_and_missing_is_none(self):
        from devhub import usage_load
        old = os.environ.get('DEVTOOLS_USAGE_PY')
        try:
            os.environ['DEVTOOLS_USAGE_PY'] = '/nonexistent/usage.py'
            self.assertEqual(usage_load.load(), (None, None))
            os.environ.pop('DEVTOOLS_USAGE_PY')
            mod, p = usage_load.load()
            self.assertIsNotNone(mod)
            self.assertTrue(usage_load.html(p))
        finally:
            if old is not None:
                os.environ['DEVTOOLS_USAGE_PY'] = old

    def test_11_oss_sync_and_release_list_usage(self):
        rel = (FORGE / 'atelier' / 'release.sh').read_text(encoding='utf-8')
        self.assertIn('usage.py', rel)
        self.assertIn('usage.html', rel)


if __name__ == '__main__':
    unittest.main()
