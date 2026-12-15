"""토큰 · 계정 기록 (usage, 1.0.46) — 대화 기록 읽기 · 중복 · 계정 · 문의 붙이기 · 두 판 같은 값.

모든 시험은 HOME · CLAUDE_CONFIG_DIR 을 임시 폴더로 돌려 이 컴퓨터의 실제 기록을 읽지 않는다. 계정은 꾸민 것만 (someone@example.com).
명령(`kokbar usage` · `kokbar say`)으로 본다 — KOKBAR_RUNTIME(python · node) 로 고른 판. 단위 칸은 Python 모듈을 직접.
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import unittest
import unittest.mock
from pathlib import Path

import support as S
from kokbar_server import usage as U

RT = os.environ.get('KOKBAR_RUNTIME', 'python')
UUID_A = '11111111-aaaa-4bbb-8ccc-000000000001'
UUID_B = '22222222-aaaa-4bbb-8ccc-000000000002'
MAIL_A, MAIL_B = 'someone@example.com', 'other.person@example.com'


def iso(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + f'{ms % 1000:03d}Z'


class Env:
    """임시 HOME + 프로젝트 + 기록 폴더 한 벌"""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory(dir=str(S.KOKBAR.parent / '.tmp') if (S.KOKBAR.parent / '.tmp').is_dir() else None)
        t = Path(os.path.realpath(self.tmp.name))
        self.home = t / 'home'
        self.cfg = self.home / '.claude'
        self.root = t / 'proj'
        self.asks = t / 'asks'
        for p in (self.cfg / 'projects', self.root, self.asks):
            p.mkdir(parents=True)
        (self.asks / 'asks.md').write_text('# 콕바 문의\n\n', encoding='utf-8')
        self.pdir = self.cfg / 'projects' / U.enc_dir(str(self.root))
        self.pdir.mkdir()
        self.now = int(time.time() * 1000)
        self.n = 0
        (self.home / '.claude.json').write_text(json.dumps({'oauthAccount': {'accountUuid': UUID_A, 'emailAddress': MAIL_A}}))
        (self.cfg / '.claude.json').write_text(json.dumps({'oauthAccount': {'accountUuid': UUID_B, 'emailAddress': MAIL_B}}))

    def close(self):
        self.tmp.cleanup()

    def env(self, **kw):
        e = dict(os.environ, HOME=str(self.home), CLAUDE_CONFIG_DIR=str(self.cfg), KOKBAR_PROJECT_DIR=str(self.root), PYTHONDONTWRITEBYTECODE='1')
        for k in ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'CODEX_SESSION_ID', 'KOKBAR_USAGE'):
            e.pop(k, None)
        e.update(kw)
        return e

    def apply(self):
        """같은 프로세스에서 모듈을 직접 부를 때 — 환경을 돌려 둔다"""
        self._old = {k: os.environ.get(k) for k in ('HOME', 'CLAUDE_CONFIG_DIR', 'CLAUDE_CODE_SESSION_ID', 'KOKBAR_USAGE')}
        os.environ['HOME'] = str(self.home)
        os.environ['CLAUDE_CONFIG_DIR'] = str(self.cfg)
        os.environ.pop('CLAUDE_CODE_SESSION_ID', None)
        os.environ.pop('KOKBAR_USAGE', None)

    def restore(self):
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    # 대화 기록 쓰기
    def asst(self, mid, i=10, cw=0, cr=0, o=1, ms=None, model='claude-test-1', sidechain=False, cwd=None):
        self.n += 1
        ms = ms if ms is not None else self.now - 60000 + self.n
        return json.dumps({'type': 'assistant', 'timestamp': iso(ms), 'cwd': cwd or str(self.root), 'isSidechain': sidechain, 'uuid': f'u{self.n}',
                           'message': {'id': mid, 'model': model, 'role': 'assistant', 'content': [{'type': 'text', 'text': 'SECRET-TEXT'}],
                                       'usage': {'input_tokens': i, 'cache_creation_input_tokens': cw, 'cache_read_input_tokens': cr, 'output_tokens': o}}})

    @staticmethod
    def owner(uuid):
        return json.dumps({'type': 'session-owner', 'sessionId': 'x', 'accountUuid': uuid, 'organizationUuid': 'org'})

    def session(self, sid, lines, d=None, name=None):
        p = (d or self.pdir) / (name or sid + '.jsonl')
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, 'a', encoding='utf-8') as f:
            for ln in lines:
                f.write(ln + '\n')
        return p

    def worker(self, sid, lines, name='agent-1.jsonl'):
        return self.session(sid, lines, d=self.pdir / sid / 'subagents', name=name)

    def kb(self, *args, env=None, timeout=60):
        return subprocess.run(['sh', str(S.BIN), *args], capture_output=True, text=True, env=env or self.env(), timeout=timeout, cwd=str(self.root))

    def usage(self, *extra, env=None):
        r = self.kb('usage', '--dir', str(self.asks), *extra, '--json', env=env)
        assert r.returncode == 0, (r.stdout, r.stderr)
        return json.loads(r.stdout)


def tot(d):
    t = d['totals']
    return (t['in'], t['cw'], t['cr'], t['out'], t['n'])


class Base(unittest.TestCase):
    def setUp(self):
        self.e = Env()
        self.addCleanup(self.e.close)


class Core(Base):
    def test_01_duplicate_id_counts_once_with_max(self):
        sid = 'aaaaaaaa-1'
        self.e.session(sid, [self.e.owner(UUID_A), self.e.asst('m1', i=5, o=1), self.e.asst('m1', i=5, o=9), self.e.asst('m1', i=5, o=30), self.e.asst('m2', i=7, o=2)])
        self.assertEqual(tot(self.e.usage()), (12, 0, 0, 32, 2))

    def test_02_branched_session_does_not_double(self):
        a = [self.e.owner(UUID_A), self.e.asst('m1', i=5, o=3), self.e.asst('m2', i=6, o=4)]
        self.e.session('bbbbbbbb-1', a)
        self.e.session('cccccccc-1', a + [self.e.asst('m3', i=1, o=1)])   # 갈라진 세션 — 앞 줄을 복사
        self.assertEqual(tot(self.e.usage()), (12, 0, 0, 8, 3))

    def test_03_account_change_midway(self):
        self.e.session('dddddddd-1', [self.e.owner(UUID_A), self.e.asst('m1', i=1, o=1), self.e.owner(UUID_B), self.e.asst('m2', i=2, o=2)])
        d = self.e.usage()
        self.assertEqual({a['acct']: a['in'] for a in d['accts']}, {'someone': 1, 'other.person': 2})

    def test_04_worker_inherits_account(self):
        sid = 'eeeeeeee-1'
        self.e.session(sid, [self.e.owner(UUID_B), self.e.asst('m1', i=1, o=1)])
        self.e.worker(sid, [self.e.asst('w1', i=40, o=4, sidechain=True)])
        d = self.e.usage()
        self.assertEqual({a['acct']: a['in'] for a in d['accts']}, {'other.person': 41})

    def test_05_unknown_account(self):
        self.e.session('ffffffff-1', [self.e.asst('m1', i=3, o=1)])
        self.assertEqual([a['acct'] for a in self.e.usage()['accts']], ['미확인'])

    def test_06_overlapping_prefix_dirs(self):
        other = self.e.cfg / 'projects' / (U.enc_dir(str(self.e.root)) + '-sub')
        self.e.session('11110000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=4, o=1, cwd=str(self.e.root) + '/sub')], d=other)   # 프로젝트 안 하위 폴더
        sib = self.e.cfg / 'projects' / (U.enc_dir(str(self.e.root)) + '-other')
        self.e.session('22220000-1', [self.e.owner(UUID_A), self.e.asst('m9', i=900, o=1, cwd=str(self.e.root) + '-other')], d=sib)   # 이름만 닮은 다른 폴더
        self.assertEqual(self.e.usage()['totals']['in'], 4)

    def test_07_no_secret_in_any_output(self):
        self.e.session('33330000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=1, o=1)])
        r = self.e.kb('usage', '--dir', str(self.e.asks))
        out = r.stdout + r.stderr + json.dumps(self.e.usage())
        blob = ''.join(p.read_text(errors='ignore') for p in (self.e.asks / 'usage').rglob('*') if p.is_file())
        for bad in (UUID_A, UUID_B, MAIL_A, MAIL_B, 'example.com', 'SECRET-TEXT', str(self.e.root)):
            self.assertNotIn(bad, out + blob, bad)
        self.assertNotRegex(out + blob, r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-')

    def test_08_truncated_last_line_waits(self):
        p = self.e.session('44440000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=1, o=1)])
        half = self.e.asst('m2', i=100, o=1)
        with open(p, 'a') as f:
            f.write(half[:len(half) // 2])
        self.assertEqual(self.e.usage()['totals']['in'], 1)
        with open(p, 'a') as f:
            f.write(half[len(half) // 2:] + '\n')
        d = self.e.usage()
        self.assertEqual(d['totals']['in'], 101)
        with open(p, 'a') as f:
            f.write('{not json usage"\n' + self.e.asst('m3', i=1, o=1) + '\n')
        self.assertEqual(self.e.usage()['totals']['in'], 102)

    def test_09_second_collect_adds_nothing(self):
        self.e.session('55550000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=1, o=1)])
        a = self.e.usage()
        b = self.e.usage()
        self.assertEqual(tot(a), tot(b))

    def test_10_file_replaced(self):
        p = self.e.session('66660000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=1, o=1), self.e.asst('m2', i=2, o=1)])
        self.assertEqual(self.e.usage()['totals']['in'], 3)
        os.remove(p)
        self.e.session('66660000-1', [self.e.owner(UUID_A), self.e.asst('m2', i=2, o=1), self.e.asst('m3', i=10, o=1)])   # 새 파일 — m2 는 이미 센 것
        self.assertEqual(self.e.usage()['totals']['in'], 13)

    def test_11_two_concurrent_collections(self):
        self.e.apply()
        self.addCleanup(self.e.restore)
        self.e.session('77770000-1', [self.e.owner(UUID_A)] + [self.e.asst(f'm{i}', i=1, o=1) for i in range(300)])
        res = []
        ths = [threading.Thread(target=lambda: res.append(U.collect(str(self.e.asks), str(self.e.root), budget=20, wait=10))) for _ in range(4)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        self.assertTrue(all(r['ok'] for r in res), res)
        self.assertEqual(U.data(str(self.e.asks))['totals']['in'], 300)

    def test_12_codex_cumulative_difference(self):
        cdir = self.e.home / '.codex' / 'sessions' / datetime.date.today().strftime('%Y/%m/%d')
        cdir.mkdir(parents=True)
        f = cdir / 'rollout-2026-12-14T00-00-00-abcdef12-0000-0000-0000-000000000000.jsonl'

        def tc(ms, inp, cached, out):
            u = {'input_tokens': inp, 'cached_input_tokens': cached, 'cache_write_input_tokens': 0, 'output_tokens': out, 'reasoning_output_tokens': 0, 'total_tokens': inp + out}
            return json.dumps({'timestamp': iso(ms), 'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {'total_token_usage': u, 'last_token_usage': u}}})
        lines = [json.dumps({'timestamp': iso(self.e.now - 9000), 'type': 'session_meta', 'payload': {'id': 'abcdef12', 'cwd': str(self.e.root), 'creator_account_id': 'zzzz9999'}}),
                 json.dumps({'timestamp': iso(self.e.now - 8000), 'type': 'turn_context', 'payload': {'model': 'gpt-test'}}),
                 tc(self.e.now - 7000, 100, 40, 10), tc(self.e.now - 6000, 100, 40, 10), tc(self.e.now - 5000, 250, 100, 30)]
        f.write_text('\n'.join(lines) + '\n')
        d = self.e.usage()
        x = [a for a in d['accts'] if a['tool'] == 'codex']
        self.assertEqual(len(x), 1)
        self.assertEqual((x[0]['in'], x[0]['cr'], x[0]['out'], x[0]['n']), (150, 100, 30, 2))
        self.assertEqual(x[0]['acct'], 'codex-' + U.sha('zzzz9999')[:4])
        self.assertEqual(d['models'][0]['model'], 'gpt-test')

    def test_13_retention_drops_old(self):
        old = self.e.now - 200 * 86400000
        self.e.session('88880000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=5, o=1, ms=old), self.e.asst('m2', i=1, o=1)])
        self.assertEqual(self.e.usage('--days', '90')['totals']['in'], 1)

    def test_14_off_switch(self):
        self.e.session('99990000-1', [self.e.owner(UUID_A), self.e.asst('m1', i=5, o=1)])
        r = self.e.kb('usage', '--dir', str(self.e.asks), '--json', env=self.e.env(KOKBAR_USAGE='off'))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertFalse(d['usage'])
        self.assertEqual(d['totals']['in'], 0)


class AskAttribution(Base):
    def say(self, ask, text='했다', kind='완료', env=None):
        return self.e.kb('say', text, '--ask', ask, '--kind', kind, '--dir', str(self.e.asks), env=env)

    def test_20_calls_attach_to_ask_and_rest_do_not(self):
        sid = 'abcd1234-aaaa'
        ask = 'ask-one'
        (self.e.asks / 'asks.md').write_text(f'# 콕바 문의\n\n- [ ] {datetime.datetime.fromtimestamp((self.e.now - 600000) / 1000):%Y-%m-%d %H:%M} · {ask}\n  글\n', encoding='utf-8')
        self.e.session(sid, [self.e.owner(UUID_A), self.e.asst('m0', i=1000, o=1000, ms=self.e.now - 3600000),   # 문의 전 호출
                             self.e.asst('m1', i=10, o=5, ms=self.e.now - 300000), self.e.asst('m2', i=20, o=6, ms=self.e.now - 200000)])
        self.e.worker(sid, [self.e.asst('w1', i=3, o=3, ms=self.e.now - 250000, sidechain=True)])
        r = self.say(ask, env=self.e.env(CLAUDE_CODE_SESSION_ID=sid))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.e.usage()
        by = {a['ask']: a for a in d['asks']}
        self.assertEqual((by[ask]['in'], by[ask]['out']), (33, 14))
        self.assertEqual((by['']['in'], by['']['out']), (1000, 1000))
        # 두 번째 say — 그 사이 새 호출만 (앞 say 이후)
        time.sleep(0.05)
        self.e.session(sid, [self.e.asst('m3', i=7, o=1, ms=int(time.time() * 1000))])
        self.say(ask, env=self.e.env(CLAUDE_CODE_SESSION_ID=sid))
        by = {a['ask']: a for a in self.e.usage()['asks']}
        self.assertEqual(by[ask]['in'], 40)

    def test_21_say_succeeds_when_collection_fails(self):
        (self.e.asks / 'usage').write_text('파일이 폴더 자리를 막았다')
        r = self.say('ask-two', text='되었다', kind='진행', env=self.e.env(CLAUDE_CODE_SESSION_ID='abcd1234'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('남김', r.stdout)

    def test_22_say_off_does_not_collect(self):
        self.e.session('abcd1234-x', [self.e.owner(UUID_A), self.e.asst('m1', i=5, o=1)])
        r = self.say('ask-three', kind='진행', env=self.e.env(CLAUDE_CODE_SESSION_ID='abcd1234', KOKBAR_USAGE='off'))
        self.assertEqual(r.returncode, 0)
        self.assertFalse((self.e.asks / 'usage' / 'cursor.json').exists())


class Parity(Base):
    def test_30_python_equals_node(self):
        if not (S.KOKBAR / 'server' / 'node' / 'kokbar.mjs').is_file() or subprocess.run(['node', '-v'], capture_output=True).returncode:
            self.skipTest('node 없음')
        sid = 'cafe0000-1'
        self.e.session(sid, [self.e.owner(UUID_A), self.e.asst('m1', i=5, cw=2, cr=100, o=1), self.e.asst('m1', i=5, cw=2, cr=100, o=9),
                             self.e.owner(UUID_B), self.e.asst('m2', i=7, o=2, model='claude-test-2')])
        self.e.worker(sid, [self.e.asst('w1', i=3, o=3, sidechain=True)])
        outs = {}
        for rt in ('python', 'node'):
            a = self.e.asks.parent / ('asks-' + rt)
            a.mkdir()
            r = self.e.kb('usage', '--dir', str(a), '--json', env=self.e.env(KOKBAR_RUNTIME=rt))
            self.assertEqual(r.returncode, 0, r.stderr)
            d = json.loads(r.stdout)
            for k in ('collect', 'server', 'days'):
                d.pop(k, None)
            outs[rt] = d
        self.assertEqual(outs['python'], outs['node'])
        self.assertEqual(outs['python']['totals']['in'], 15)


class Speed(Base):
    def test_40_big_file_second_run_is_fast(self):
        lines = [self.e.owner(UUID_A)] + [self.e.asst(f'm{i}', i=1, o=1) for i in range(40000)]
        self.e.session('beef0000-1', lines)
        t0 = time.time()
        a = self.e.usage()
        first = time.time() - t0
        t1 = time.time()
        b = self.e.usage()
        second = time.time() - t1
        self.assertEqual(a['totals']['n'], 40000)
        self.assertEqual(tot(a), tot(b))
        self.assertLess(second, max(3.0, first), (first, second))


class Review5(Base):
    """코덱스 검토에서 재현된 여섯 건 (G5U01~06) — 두 판(python · node) 같은 결과"""

    def run_usage(self, asks, *extra, env_kw=None):
        return self.e.kb('usage', '--dir', str(asks), *extra, '--json', env=self.e.env(KOKBAR_RUNTIME=RT, **(env_kw or {})))

    def codex_file(self, day, lines, name='rollout-x-abcdef12-0000-0000-0000-000000000000.jsonl'):
        cdir = self.e.home / '.codex' / 'sessions' / day.strftime('%Y/%m/%d')
        cdir.mkdir(parents=True, exist_ok=True)
        f = cdir / name
        f.write_text('\n'.join(lines) + '\n')
        return f

    # G5U01 — 일별 기록은 쓰였는데 커서 저장 전에 죽어도 두 번 세지 않는다 (죽는 지점을 하나씩)
    def test_61_crash_points_count_once(self):
        old = self.e.now - 40 * 3600000
        mid = self.e.now - 8 * 3600000
        self.e.session('c0c0c0c0-1', [self.e.owner(UUID_A), self.e.asst('m1', i=10, o=1, ms=old), self.e.asst('m2', i=20, o=1, ms=mid)])
        for point in ('before-intent', 'after-intent', 'partial', 'written', 'before-cursor', 'after-cursor'):
            with self.subTest(point=point):
                a = self.e.asks.parent / ('asks-' + point)
                a.mkdir()
                self.run_usage(a, env_kw={'KOKBAR_USAGE_CRASH': point})
                u = a / 'usage'
                days = sorted(u.glob('2*.jsonl'))
                if point == 'before-intent':
                    self.assertEqual(days, [])
                    self.assertFalse((u / 'intent.json').exists())
                elif point == 'after-intent':
                    self.assertEqual(days, [])
                    self.assertTrue((u / 'intent.json').exists())
                elif point == 'partial':
                    self.assertEqual(len(days), 1)
                    self.assertFalse(days[0].read_bytes().endswith(b'\n'))
                elif point == 'written':
                    self.assertEqual(len(days), 1)
                    self.assertTrue(days[0].read_bytes().endswith(b'\n'))
                elif point == 'before-cursor':
                    self.assertEqual(len(days), 2)
                    self.assertFalse((u / 'cursor.json').exists())
                else:
                    self.assertEqual(len(days), 2)
                    self.assertEqual(json.loads((u / 'cursor.json').read_text()).get('batch'), 1)
                for _ in range(2):   # 다시 해도 · 또 해도 한 번만
                    d = json.loads(self.run_usage(a, '--days', '10').stdout)
                    self.assertEqual((d['totals']['in'], d['totals']['n']), (30, 2), d['totals'])

    def test_62_python_cursor_save_failure_does_not_duplicate(self):
        self.e.apply()
        self.addCleanup(self.e.restore)
        self.e.session('d0d0d0d0-1', [self.e.owner(UUID_A), self.e.asst('m1', i=10, o=1, ms=self.e.now - 7 * 3600000)])
        u = self.e.asks / 'usage'
        u.mkdir()
        block = u / f'cursor.json.tmp-{os.getpid()}'
        block.mkdir()
        first = U.collect(str(self.e.asks), str(self.e.root), budget=10)
        block.rmdir()
        U.collect(str(self.e.asks), str(self.e.root), budget=10)
        self.assertFalse(first['ok'])
        self.assertEqual(U.data(str(self.e.asks))['totals']['in'], 10)

    # G5U02 — say 보다 늦게 읽힌 호출도 호출 시각으로 그 문의에 붙는다
    def test_63_late_read_calls_keep_ask(self):
        sid = 'abab1212-aaaa'
        ask = 'ask-late'
        (self.e.asks / 'asks.md').write_text(f'# 콕바 문의\n\n- [ ] {datetime.datetime.fromtimestamp((self.e.now - 600000) / 1000):%Y-%m-%d %H:%M} · {ask}\n  글\n', encoding='utf-8')
        r = self.e.kb('say', '했다', '--ask', ask, '--kind', '진행', '--dir', str(self.e.asks), env=self.e.env(CLAUDE_CODE_SESSION_ID=sid, KOKBAR_RUNTIME=RT))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.e.session(sid, [self.e.owner(UUID_A), self.e.asst('m1', i=10, o=1, ms=int(time.time() * 1000) - 2000)])   # say 뒤에 파일에 나타난 · say 앞 시각의 호출
        time.sleep(0.05)
        for _ in range(2):
            by = {a['ask']: a for a in json.loads(self.run_usage(self.e.asks).stdout)['asks']}
            self.assertEqual(by.get(ask, {}).get('in'), 10, by)
            self.assertNotIn('', by)

    # G5U03 — 원본을 못 읽으면 0 이 아니라 읽기 실패 (일부면 일부 빠짐)
    def test_64_unreadable_source_is_failure_not_zero(self):
        if os.geteuid() == 0:
            self.skipTest('root 는 권한을 무시한다')
        f1 = self.e.session('e1e1e1e1-1', [self.e.owner(UUID_A), self.e.asst('m1', i=10, o=1)])
        f1.chmod(0)
        self.addCleanup(lambda: f1.chmod(0o600))
        r = self.run_usage(self.e.asks)
        d = json.loads(r.stdout)
        self.assertFalse(d['ok'])
        self.assertEqual((d['read'], d['unread']), ('unreadable', 1))
        t = self.e.kb('usage', '--dir', str(self.e.asks), env=self.e.env(KOKBAR_RUNTIME=RT)).stdout
        self.assertIn('읽기 실패', t)
        self.assertNotIn('기록 없음', t)
        self.e.session('e2e2e2e2-1', [self.e.owner(UUID_A), self.e.asst('m2', i=5, o=1)])
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertTrue(d['ok'])
        self.assertEqual((d['read'], d['unread'], d['totals']['in']), ('partial', 1, 5))
        t = self.e.kb('usage', '--dir', str(self.e.asks), env=self.e.env(KOKBAR_RUNTIME=RT)).stdout
        self.assertIn('일부 빠짐', t)

    # G5U04 — 저장은 이름이 아니라 안정된 키, 이름은 보여 줄 때만
    def test_65_late_name_collision_keeps_one_account(self):
        self.e.session('f1f1f1f1-1', [self.e.owner(UUID_A), self.e.asst('m1', i=10, o=1, ms=self.e.now - 7 * 3600000)])
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertEqual([(a['acct'], a['in']) for a in d['accts']], [('someone', 10)])
        (self.e.cfg / '.claude.json').write_text(json.dumps({'oauthAccount': {'accountUuid': UUID_B, 'emailAddress': 'someone@other.example'}}))
        self.e.session('f1f1f1f1-1', [self.e.asst('m2', i=10, o=1)])
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertEqual([(a['acct'], a['in']) for a in d['accts']], [('someone#' + U.sha(UUID_A)[:4], 20)])
        rows = [json.loads(x) for f in (self.e.asks / 'usage').glob('2*.jsonl') for x in f.read_text().splitlines()]
        self.assertTrue(rows)
        for r in rows:
            self.assertRegex(r['acct'], r'^[0-9a-f]{16}$')

    # G5U05 — 오래전에 시작해 오늘 다시 연 Codex 세션
    def test_66_old_codex_session_resumed_today(self):
        def tok(ms, inp, out):
            u = {'input_tokens': inp, 'cached_input_tokens': 0, 'output_tokens': out}
            return json.dumps({'timestamp': iso(ms), 'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {'total_token_usage': u}}})
        old = self.e.now - 116 * 86400000
        lines = [json.dumps({'timestamp': iso(old), 'type': 'session_meta', 'payload': {'id': 'abcdef12', 'cwd': str(self.e.root), 'creator_account_id': 'fake9999'}}),
                 json.dumps({'timestamp': iso(old), 'type': 'turn_context', 'payload': {'model': 'gpt-test'}}), tok(old, 100, 10), tok(self.e.now - 1000, 140, 14)]
        self.codex_file(datetime.date.today() - datetime.timedelta(days=116), lines)
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertEqual(d['totals']['in'], 40)

    # G5U06 — 큰 기록에서도 say 는 1초 안, 수집은 뒤에서 빠짐없이
    def test_67_say_is_fast_on_huge_record_and_nothing_is_lost(self):
        sid = 'bbbb7777-aaaa'
        ask = 'ask-big'
        (self.e.asks / 'asks.md').write_text(f'# 콕바 문의\n\n- [ ] {datetime.datetime.fromtimestamp((self.e.now - 600000) / 1000):%Y-%m-%d %H:%M} · {ask}\n  글\n', encoding='utf-8')
        n = 250000
        ms = self.e.now - 3000
        pad = 'fictional message ' * 20
        with open(self.e.pdir / (sid + '.jsonl'), 'w', encoding='utf-8') as f:
            f.write(self.e.owner(UUID_A) + '\n')
            for i in range(n):
                f.write(json.dumps({'type': 'assistant', 'timestamp': iso(ms), 'cwd': str(self.e.root), 'message': {'id': f'b{i}', 'model': 'm-big', 'content': [{'type': 'text', 'text': pad}],
                                                                                                                 'usage': {'input_tokens': 1, 'output_tokens': 1}}}) + '\n')
        t0 = time.monotonic()
        r = self.e.kb('say', '했다', '--ask', ask, '--kind', '진행', '--dir', str(self.e.asks), env=self.e.env(CLAUDE_CODE_SESSION_ID=sid, KOKBAR_RUNTIME=RT))
        took = time.monotonic() - t0
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLessEqual(took, 1.0, took)
        d = json.loads(self.run_usage(self.e.asks).stdout)
        by = {a['ask']: a for a in d['asks']}
        self.assertEqual((by.get(ask, {}).get('in'), d['totals']['n']), (n, n), by)


class Review6(Base):
    """코덱스 gate6 재검토 네 건 (G6U01~04) — say 이력은 날짜별 파일에 덧붙이기만 한다 · say 는 수집하지 않는다 · 두 판 같은 결과"""

    def ask_file(self, asks, ask, ms):
        (asks / 'asks.md').write_text(f'# 콕바 문의\n\n- [ ] {datetime.datetime.fromtimestamp(ms / 1000):%Y-%m-%d %H:%M} · {ask}\n  글\n', encoding='utf-8')

    def run_usage(self, asks, *extra, env_kw=None, rt=None):
        return self.e.kb('usage', '--dir', str(asks), *extra, '--json', env=self.e.env(KOKBAR_RUNTIME=rt or RT, **(env_kw or {})))

    def say(self, asks, sid, ask, rt=None, env_kw=None):
        return self.e.kb('say', '했다', '--ask', ask, '--kind', '진행', '--dir', str(asks), env=self.e.env(CLAUDE_CODE_SESSION_ID=sid, KOKBAR_RUNTIME=rt or RT, **(env_kw or {})))

    def by_ask(self, d):
        return {a['ask']: a for a in d['asks']}

    # G6U01 — 수신기를 안 돌려 늦게 읽혀도(72시간 · 20일 뒤) 호출은 그 say 의 문의에 붙는다 (48시간 기준으로 이력을 버리지 않는다)
    def late_collect(self, delta_ms):
        sid, ask = 'aa77ee99-aaaa', 'ask-friday'
        self.ask_file(self.e.asks, ask, self.e.now - 600000)
        self.e.session(sid, [self.e.owner(UUID_A), self.e.asst('m1', i=10, o=1, ms=self.e.now - 300000)])
        r = self.run_usage(self.e.asks, env_kw={'KOKBAR_USAGE_NOW': str(self.e.now)})
        self.assertEqual(r.returncode, 0, r.stderr)
        U.record_say(str(self.e.asks), sid[:8], ask, self.e.now - 600000, self.e.now + 1000)   # 수신기가 꺼져 있을 때의 say — 이력만 남는다
        d = json.loads(self.run_usage(self.e.asks, '--days', '60', env_kw={'KOKBAR_USAGE_NOW': str(self.e.now + delta_ms)}).stdout)
        by = self.by_ask(d)
        self.assertEqual(by.get(ask, {}).get('in'), 10, by)
        self.assertNotIn('', by)

    def test_71_collect_72_hours_later_keeps_ask(self):
        self.late_collect(72 * 3600000)

    def test_72_collect_20_days_later_keeps_ask(self):
        self.late_collect(20 * 86400000)

    def test_73_old_say_files_dropped_only_whole_and_only_when_safe(self):
        now = self.e.now

        def day(n):
            return datetime.datetime.fromtimestamp((now - n * 86400000) / 1000).strftime('%Y-%m-%d')
        sdir = self.e.asks / 'usage' / 'says'

        def seed():
            sdir.mkdir(parents=True, exist_ok=True)
            for n in (40, 36, 34, 5):
                (sdir / (day(n) + '.jsonl')).write_text(json.dumps({'s': 'zz00zz00', 'a': 'x', 'm': 0, 't': now - n * 86400000}) + '\n')
        self.e.session('bb00bb00-1', [self.e.owner(UUID_A), self.e.asst('m1', i=1, o=1)])
        seed()
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertTrue(d['collect']['done'])
        self.assertEqual(sorted(p.name for p in sdir.glob('*.jsonl')), sorted(day(n) + '.jsonl' for n in (34, 5)))
        if os.geteuid() != 0:   # 원본 읽기에 실패한 차례에는 지우지 않는다
            bad = self.e.session('bb00bb00-2', [self.e.owner(UUID_A), self.e.asst('m2', i=1, o=1)])
            bad.chmod(0)
            self.addCleanup(lambda: bad.chmod(0o600))
            seed()
            self.run_usage(self.e.asks)
            self.assertEqual(len(list(sdir.glob('*.jsonl'))), 4)

    # G6U02 — 이력이 큰 상태에서 수집과 실제 say 가 동시에 돌아도 이력이 안 사라진다 (덧붙이기만 · 다시 쓰지 않는다). 수집기 2판 × say 2판
    def test_74_collect_and_say_concurrently_never_lose_history(self):
        for say_rt in ('python', 'node'):
            for col_rt in ('python', 'node'):
                with self.subTest(say=say_rt, collect=col_rt):
                    a = self.e.asks.parent / f'asks-{say_rt}-{col_rt}'
                    a.mkdir()
                    sid, ask = f'ccdd{say_rt[:1]}{col_rt[:1]}00', 'ask-race'
                    self.ask_file(a, ask, self.e.now - 600000)
                    for j in range(4500):
                        U.record_say(str(a), 'filler00', f'ask-padding-{j}', self.e.now - 3600000, self.e.now - 2000000)
                    files = sorted((a / 'usage' / 'says').glob('*.jsonl'))
                    self.assertTrue(files)
                    ino = {f.name: f.stat().st_ino for f in files}
                    self.e.session(sid, [self.e.owner(UUID_A), self.e.asst(f'race-{say_rt}-{col_rt}', i=10, o=1, ms=self.e.now - 1000)])
                    procs = [subprocess.Popen(['sh', str(S.BIN), 'say', '했다', '--ask', ask, '--kind', '진행', '--dir', str(a)],
                                              env=self.e.env(CLAUDE_CODE_SESSION_ID=sid, KOKBAR_RUNTIME=say_rt), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for _ in range(4)]
                    for _ in range(3):
                        self.assertEqual(self.run_usage(a, rt=col_rt).returncode, 0)
                    for q in procs:
                        self.assertEqual(q.communicate(timeout=60)[0], None)
                        self.assertEqual(q.returncode, 0)
                    d = json.loads(self.run_usage(a, rt=col_rt).stdout)
                    self.assertEqual(self.by_ask(d).get(ask, {}).get('in'), 10, self.by_ask(d))
                    n = sum(len(f.read_bytes().splitlines()) for f in (a / 'usage' / 'says').glob('*.jsonl'))
                    self.assertEqual(n, 4500 + 4)
                    for f in (a / 'usage' / 'says').glob('*.jsonl'):   # 파일을 바꿔 치우지 않았다
                        if f.name in ino:
                            self.assertEqual(f.stat().st_ino, ino[f.name])
                    self.assertFalse((a / 'usage' / 'says.jsonl').exists())
                    self.assertEqual([p.name for p in (a / 'usage' / 'says').iterdir() if not p.name.endswith('.jsonl')], [])

    # G6U03 — 의도 기록을 못 읽으면 지우지 않고 멈추며 「읽기 실패」, 깨진 JSON 도 같다 (두 번 세지 않는다)
    def crashed_intent(self):
        self.e.session('ee55aa11-1', [self.e.owner(UUID_A), self.e.asst('crash-m', i=10, o=1, ms=self.e.now - 7 * 3600000)])
        self.run_usage(self.e.asks, env_kw={'KOKBAR_USAGE_CRASH': 'before-cursor'})
        ip = self.e.asks / 'usage' / 'intent.json'
        self.assertTrue(ip.exists())
        return ip

    def test_75_unreadable_intent_stops_and_shows_failure(self):
        if os.geteuid() == 0:
            self.skipTest('root 는 권한을 무시한다')
        ip = self.crashed_intent()
        ip.chmod(0)
        self.addCleanup(lambda: ip.exists() and ip.chmod(0o600))
        for _ in range(2):
            d = json.loads(self.run_usage(self.e.asks).stdout)
            self.assertFalse(d['ok'])
            self.assertEqual(d['read'], 'unreadable')
            self.assertEqual(d['totals']['in'], 10, d['totals'])
            self.assertTrue(ip.exists())
        t = self.e.kb('usage', '--dir', str(self.e.asks), env=self.e.env(KOKBAR_RUNTIME=RT)).stdout
        self.assertIn('읽기 실패', t)
        ip.chmod(0o600)   # 권한을 돌리면 이어서 — 한 번만 센다
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertTrue(d['ok'])
        self.assertEqual((d['totals']['in'], d['totals']['n']), (10, 1), d['totals'])
        self.assertFalse(ip.exists())

    def test_76_broken_intent_json_stops_and_does_not_count_twice(self):
        ip = self.crashed_intent()
        ip.write_text('{"b": 1, "siz')
        for _ in range(2):
            d = json.loads(self.run_usage(self.e.asks).stdout)
            self.assertFalse(d['ok'])
            self.assertEqual(d['read'], 'unreadable')
            self.assertEqual((d['totals']['in'], d['totals']['n']), (10, 1), d['totals'])
            self.assertEqual(ip.read_text(), '{"b": 1, "siz')
        self.assertFalse((self.e.asks / 'usage' / 'cursor.json').exists())

    def test_77_missing_intent_is_normal(self):
        self.e.session('ee55aa22-1', [self.e.owner(UUID_A), self.e.asst('m', i=10, o=1, ms=self.e.now - 7 * 3600000)])
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertTrue(d['ok'])
        self.assertEqual(d['read'], '')

    # G6U04 — say 는 이력 한 줄만 남기고 수집은 하지 않는다 (30만 호출에서도 1초 안) · 나중에 전부 그 문의에 붙는다
    def test_78_say_never_collects_300k(self):
        sid, ask = 'bbbb7878-aaaa', 'ask-big6'
        self.ask_file(self.e.asks, ask, self.e.now - 600000)
        n = 300000
        ms = self.e.now - 3000
        pad = 'fictional message ' * 20
        with open(self.e.pdir / (sid + '.jsonl'), 'w', encoding='utf-8') as f:
            f.write(self.e.owner(UUID_A) + '\n')
            for i in range(n):
                f.write(json.dumps({'type': 'assistant', 'timestamp': iso(ms), 'cwd': str(self.e.root), 'message': {'id': f'b{i}', 'model': 'm-big', 'content': [{'type': 'text', 'text': pad}],
                                                                                                                 'usage': {'input_tokens': 1, 'output_tokens': 1}}}) + '\n')
        t0 = time.monotonic()
        r = self.say(self.e.asks, sid, ask)
        took = time.monotonic() - t0
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLessEqual(took, 1.0, took)
        u = self.e.asks / 'usage'
        self.assertFalse((u / 'cursor.json').exists())
        self.assertFalse((u / 'intent.json').exists())
        self.assertEqual(len(list((u / 'says').glob('*.jsonl'))), 1)
        ru = self.run_usage(self.e.asks)
        d = json.loads(ru.stdout)
        self.assertEqual((self.by_ask(d).get(ask, {}).get('in'), d['totals']['n']), (n, n), (ru.stderr[-300:], d.get('collect'), d.get('read')))

    def test_79_say_succeeds_when_history_cannot_be_written(self):
        (self.e.asks / 'usage').mkdir()
        (self.e.asks / 'usage' / 'says').write_text('파일이 폴더 자리를 막았다')
        r = self.say(self.e.asks, 'abcd1234', 'ask-x')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('남김', r.stdout)


class Review7(Review6):
    """gate7 두 건 — 모양이 틀린 의도 기록 · 없는 날짜"""
    for _n in [n for n in dir(Review6) if n.startswith('test_')]:
        locals()[_n] = None   # 물려받은 칸은 다시 돌리지 않는다
    del _n

    def test_80_malformed_intent_sizes_stop_and_do_not_count_twice(self):
        ip = self.crashed_intent()
        good = ip.read_text()
        it = json.loads(good)
        day = next(iter(it['sizes']))
        for sizes in ({day: 'x'}, {day: -1}, {'not-a-day': 0}):
            with self.subTest(sizes=sizes):
                ip.write_text(json.dumps(dict(it, sizes=sizes)))
                d = json.loads(self.run_usage(self.e.asks).stdout)
                self.assertFalse(d['ok'])
                self.assertEqual(d['read'], 'unreadable')
                self.assertEqual((d['totals']['in'], d['totals']['n']), (10, 1), d['totals'])
                self.assertTrue(ip.exists())
        ip.write_text(good)
        d = json.loads(self.run_usage(self.e.asks).stdout)
        self.assertTrue(d['ok'])
        self.assertEqual((d['totals']['in'], d['totals']['n']), (10, 1), d['totals'])

    def test_81_impossible_day_is_treated_as_today(self):
        self.e.session('ee55aa33-1', [self.e.owner(UUID_A), self.e.asst('m', i=10, o=1)])
        want = json.loads(self.run_usage(self.e.asks).stdout)
        for bad in ('2026-13-45', '2026-02-30', '0000-01-01', '0001-01-01', 'abc'):
            with self.subTest(day=bad):
                r = self.run_usage(self.e.asks, '--day', bad)
                self.assertEqual(r.returncode, 0, r.stderr[-300:])
                d = json.loads(r.stdout)
                self.assertEqual((d['day'], d['window'], d['totals']), (want['day'], want['window'], want['totals']))
        d = json.loads(self.run_usage(self.e.asks, '--day', '2024-02-29').stdout)   # 있는 날짜는 그대로
        self.assertEqual(d['day'], '2024-02-29')


class Format(unittest.TestCase):
    def test_50_row_fields_match_format_doc(self):
        self.assertEqual(U.FIELDS, ('t', 'tool', 'acct', 'model', 'sid', 'sub', 'ask', 'n', 'in', 'cw', 'cr', 'out'))

    def test_51_written_rows_satisfy_schema(self):
        from test_formats import check, load
        sch = load('forge.usage.1.schema.json')
        self.assertEqual(sch['required'], [k for k in U.FIELDS if k not in ('sub', 'ask')])
        self.assertEqual(sorted(sch['properties']), sorted(U.FIELDS))
        with tempfile.TemporaryDirectory() as d:
            now = int(time.time() * 1000)
            st = U.new_state()
            key = U.sha(UUID_A)
            ents = [[now, 'claude', key, 'm-1', 'abcd1234', 0, 1, 5, 0, 7, 2, ''], [now, 'claude', key, 'm-1', 'abcd1234', 1, 1, 1, 2, 3, 4, 'ask-one']]
            os.makedirs(os.path.join(d, 'usage'))
            U.commit_rows(d, st, ents)
            rows = [json.loads(x) for f in Path(d, 'usage').glob('2*.jsonl') for x in f.read_text().splitlines()]
            self.assertEqual(len(rows), 2)
            for r in rows:
                self.assertEqual(check(r, sch), [], r)
            self.assertEqual(check({'t': 1, 'tool': 'x'}, sch) != [], True)


class StaleLockRace(unittest.TestCase):
    """낡은 잠금을 「보고 → 지우는」 사이에 남이 새로 잡은 잠금을 지우지 않는다 (R46-1 — Node 둘이 겹치면 합계가 2배가 됐다). usage · trace 두 잠금, 두 판"""

    def setUp(self):
        self.e = Env()
        self.addCleanup(self.e.close)
        dead = subprocess.Popen(['true'])
        dead.wait()
        self.dead = dead.pid

    def stale(self, name):
        d = self.e.asks / name
        d.mkdir(exist_ok=True)
        xp = d / '.lock.x'
        xp.write_text(f'{self.dead} {int(time.time() * 1000) - 60000}\n')
        os.utime(xp, (time.time() - 30, time.time() - 30))
        return xp

    def test_node_does_not_remove_new_lock(self):
        # 잠금 속 pid 를 읽은(낡았다고 본) 바로 뒤 남(이 시험 프로세스)이 새 잠금을 잡은 것처럼 바꾼다. RACE_AT 째 읽기에서
        pre = self.e.asks / 'race.cjs'
        pre.write_text("""const fs = require('fs'); const real = fs.readFileSync; let n = 0;
fs.readFileSync = function (p, ...a) { const r = real.call(fs, p, ...a);
  if (String(p) === process.env.RACE_LOCK && ++n === Number(process.env.RACE_AT)) { fs.unlinkSync(p); fs.writeFileSync(p, process.env.RACE_PID + ' ' + Date.now() + '\\n'); fs.writeFileSync(p + '.hit', '1'); }
  return r; };
require('module').syncBuiltinESMExports();
""")
        ask = 'ask-race'
        (self.e.asks / 'asks.md').write_text(f'# 콕바 문의\n\n- [ ] 2026-12-14 12:00 · {ask}\n  글\n', encoding='utf-8')
        for name, args in (('usage', ('usage', '--dir', str(self.e.asks), '--json')), ('trace', ('say', '시험', '--ask', ask, '--kind', '진행', '--dir', str(self.e.asks)))):
            for at in (1, 2):
                with self.subTest(name, at=at):
                    xp = self.stale(name)
                    r = self.e.kb(*args, env=self.e.env(KOKBAR_RUNTIME='node', NODE_OPTIONS=f'--require {pre}', RACE_LOCK=str(xp), RACE_PID=str(os.getpid()), RACE_AT=str(at)))
                    hit = Path(str(xp) + '.hit')
                    self.assertTrue(hit.exists(), '끼어들기가 안 일어남 — 시험이 아무것도 못 봤다 ' + r.stderr)
                    hit.unlink()
                    self.assertTrue(xp.exists(), '남이 새로 잡은 잠금을 지웠다')
                    self.assertEqual(xp.read_text().split()[0], str(os.getpid()))
                    xp.unlink()

    def test_python_does_not_remove_new_lock(self):
        from kokbar_server import trace as T
        for mod, name, fn in ((U, 'usage', '_owner_alive'), (T, 'trace', '_lock_owner_alive')):
            with self.subTest(name):
                xp = self.stale(name)
                real, hit = getattr(mod, fn), []

                def alive(p, age):
                    r = real(p, age)
                    if not hit:
                        hit.append(r)
                        os.unlink(p)
                        Path(p).write_text(f'{os.getpid()} {int(time.time() * 1000)}\n')
                    return r
                with unittest.mock.patch.object(mod, fn, alive):
                    with self.assertRaises(mod.LockTimeout):
                        with mod.locked(str(self.e.asks), wait=0.3):
                            pass
                self.assertEqual(hit, [False])
                self.assertEqual(xp.read_text().split()[0], str(os.getpid()))

    def test_lock_file_is_never_empty(self):
        """잠금 파일은 처음 보일 때부터 「pid 시각」 이 들어 있다 — 만들기와 쓰기 사이에 멈춘 쪽의 빈 잠금을 낡았다고 깨면 둘이 들어간다 (R46-2)"""
        from kokbar_server import trace as T
        for mod, name in ((U, 'usage'), (T, 'trace')):
            with self.subTest(name):
                xp, seen = self.e.asks / name / '.lock.x', []
                real = os.write

                def write(fd, b):
                    seen.append(xp.exists())
                    return real(fd, b)
                with unittest.mock.patch.object(os, 'write', write):
                    with mod.locked(str(self.e.asks)):
                        self.assertEqual(xp.read_text().split()[0], str(os.getpid()))
                self.assertFalse(any(seen), '빈 잠금 파일이 먼저 보였다')
        pre = self.e.asks / 'empty.cjs'
        pre.write_text("""const fs = require('fs'); const w = fs.writeSync;
fs.writeSync = function (...a) { try { if (fs.statSync(process.env.RACE_LOCK).size === 0) fs.appendFileSync(process.env.RACE_LOCK + '.empty', '1'); } catch {} return w.apply(fs, a); };
require('module').syncBuiltinESMExports();
""")
        xp = self.e.asks / 'usage' / '.lock.x'
        r = self.e.kb('usage', '--dir', str(self.e.asks), '--json', env=self.e.env(KOKBAR_RUNTIME='node', NODE_OPTIONS=f'--require {pre}', RACE_LOCK=str(xp)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(Path(str(xp) + '.empty').exists(), 'Node 판에서 빈 잠금 파일이 먼저 보였다')

    def test_node_lock_released_while_looking(self):
        """낡았나 보는 사이 주인이 잠금을 놓아도(파일 없음) 오류가 아니라 다시 잡는다 (R46-3)"""
        pre = self.e.asks / 'gone.cjs'
        pre.write_text("""const fs = require('fs'); const real = fs.statSync; let n = 0;
fs.statSync = function (p, ...a) { if (String(p) === process.env.RACE_LOCK && fs.existsSync(p) && ++n === 3) { fs.unlinkSync(p); fs.writeFileSync(p + '.hit', '1'); } return real.call(fs, p, ...a); };
require('module').syncBuiltinESMExports();
""")
        xp = self.stale('usage')
        r = self.e.kb('usage', '--dir', str(self.e.asks), '--json', env=self.e.env(KOKBAR_RUNTIME='node', NODE_OPTIONS=f'--require {pre}', RACE_LOCK=str(xp)))
        self.assertTrue(Path(str(xp) + '.hit').exists(), '끼어들기가 안 일어남')
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertTrue(d.get('ok') and (d.get('collect') or {}).get('done'), str(d)[:400])

    def test_unreadable_lock_times_out(self):
        """읽을 수 없는 낡은 잠금 — 끝없이 되풀이하지 않고 마감에 멈춘다 (R46-4). 문의 받기도 멈추지 않는다"""
        for rt in ('python', 'node'):
            for name, args in (('usage', ('usage', '--dir', str(self.e.asks), '--json')), ('trace', ('say', '시험', '--ask', 'ask-x', '--kind', '진행', '--dir', str(self.e.asks)))):
                with self.subTest(rt, lock=name):
                    (self.e.asks / 'asks.md').write_text('# 콕바 문의\n\n- [ ] 2026-12-14 12:00 · ask-x\n  글\n', encoding='utf-8')
                    xp = self.stale(name)
                    xp.chmod(0)
                    try:
                        cmd = ['sh', str(S.KOKBAR / 'bin' / 'kokbar'), *args]
                        r = subprocess.run(cmd, env=self.e.env(KOKBAR_RUNTIME=rt), cwd=str(self.e.root), capture_output=True, text=True, timeout=25)
                        self.assertEqual(r.returncode, 0, r.stderr)
                        if name == 'usage':
                            self.assertIs(json.loads(r.stdout)['collect']['done'], False, r.stdout[-400:])
                    finally:
                        xp.chmod(0o644)
                        xp.unlink()

    def test_breaker_died_midway_is_recovered(self):
        """깨던 프로세스가 표만 남기고 죽어도 다음 쪽이 이어서 깬다 · 남는 파일 없음"""
        for rt in ('python', 'node'):
            with self.subTest(rt):
                xp = self.stale('usage')
                claim = Path(f'{xp}.break-{"-".join(xp.read_text().split())}-{xp.stat().st_ino}-1')
                claim.write_text(f'{self.dead} 1\n')
                r = self.e.kb('usage', '--dir', str(self.e.asks), '--json', env=self.e.env(KOKBAR_RUNTIME=rt))
                self.assertFalse((json.loads(r.stdout).get('collect') or {}).get('busy'), r.stdout[:300])
                self.assertEqual([p.name for p in xp.parent.glob('.lock.x*')], [])


if __name__ == '__main__':
    unittest.main()
