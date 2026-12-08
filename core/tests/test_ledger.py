"""Atelier 검증 장부 — 작업(브랜치 · 번호) · 테스트 기록 · 붙여넣기 해석 · 요약(최신 · 옛 버전 · 미완료) · git 푸시 상태 · HTTP · kb 명령.

git 은 임시 폴더에 저장소 · 원격(bare)을 새로 만들어 쓴다. 고객 데이터는 쓰지 않는다.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from support import EVIL, ORIGIN, HubCase, make_project

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'atelier') not in sys.path:
    sys.path.insert(0, str(ROOT / 'atelier'))

import ledger  # noqa: E402
from devhub.db import SqliteStore  # noqa: E402
from devhub.store import NotFound  # noqa: E402
from devhub.store_jsonl import JsonlStore  # noqa: E402


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, text=True, check=True,
                          env=dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t',
                                   GIT_COMMITTER_EMAIL='t@t', GIT_CONFIG_GLOBAL='/dev/null')).stdout.strip()


def make_repo(tmp):
    """원격(bare) + 저장소. main 은 푸시됨, feat/a 는 1개 앞섬, feat/b 는 원격 없음, feat/c 는 worktree."""
    tmp = Path(tmp)
    remote, repo = tmp / 'remote.git', tmp / 'repo'
    subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True)
    git(repo, 'remote', 'add', 'origin', str(remote))
    (repo / 'a.txt').write_text('1')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'first')
    git(repo, 'push', '-qu', 'origin', 'main')
    git(repo, 'switch', '-qc', 'feat/a')
    (repo / 'a.txt').write_text('2')
    git(repo, 'commit', '-qam', 'a1')
    pushed = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'push', '-qu', 'origin', 'feat/a')
    (repo / 'a.txt').write_text('3')
    git(repo, 'commit', '-qam', 'a2')
    local = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'switch', '-qc', 'feat/b')
    git(repo, 'switch', '-q', 'main')
    git(repo, 'worktree', 'add', '-q', str(tmp / 'wt-c'), '-b', 'feat/c')
    return repo, pushed, local


class StoreLedger:
    def open(self):
        raise NotImplementedError

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.s = self.open()

    def tearDown(self):
        self.s.close()
        self._tmp.cleanup()

    def test_item_upsert_keeps_created_and_changed(self):
        it, seq = self.s.put_work_item('b', {'branch': 'feat/a', 'n': 1, 'title': '저장 단추'}, 'claude')
        self.assertEqual((it['id'], it['status'], seq), ('feat/a#1', '진행', 1))
        self.assertEqual(it['changed_at'], '')                      # 처음 넣은 것은 바뀜이 아니다 — 넣기 전 테스트도 옛 버전이 아니다
        it2, _ = self.s.put_work_item('b', {'branch': 'feat/a', 'n': 1, 'status': '완료'}, 'claude')
        self.assertEqual((it2['title'], it2['status'], it2['created_at']), ('저장 단추', '완료', it['created_at']))
        self.assertEqual(it2['changed_at'], '')                     # 상태만 바뀌면 옛 테스트를 옛 버전으로 보지 않는다
        it3, _ = self.s.put_work_item('b', {'branch': 'feat/a', 'n': 1, 'commit': 'abc1234'}, 'claude')
        self.assertNotEqual(it3['changed_at'], '')
        it4, _ = self.s.put_work_item('b', {'branch': 'feat/a', 'n': 1, 'commit': 'abc1234', 'note': '메모'}, 'claude')
        self.assertEqual(it4['changed_at'], it3['changed_at'])      # 커밋 · 제목이 같으면 그대로
        self.assertEqual([i['id'] for i in self.s.work_items('b')], ['feat/a#1'])
        self.assertEqual(self.s.work_items('없는보드'), [])

    def test_same_item_with_padded_number(self):                # Codex 지적 2 — 「01」 도 같은 작업
        self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't', 'status': '완료', 'commit': 'abcd1234'}, 'claude')
        it, _ = self.s.put_work_item('b', {'branch': ' x ', 'n': '01', 'title': 't2'}, 'claude')
        self.assertEqual((it['status'], it['commit'], it['title']), ('완료', 'abcd1234', 't2'))
        self.assertEqual(len(self.s.work_items('b')), 1)

    def test_bad_branch_and_url(self):                           # git 인자로 읽힐 이름 · 남의 사이트 주소
        for b in ('-x', '--upload-pack=x', 'a b', 'a..b', 'a~1', 'a:b', ''):
            with self.assertRaises(ValueError, msg=b):
                self.s.put_work_item('b', {'branch': b, 'n': 1, 'title': 't'}, 'claude')
        for u in ('javascript:alert(1)', '//evil.example/x', 'data:text/html,x'):
            with self.assertRaises(ValueError, msg=u):
                self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't', 'url': u}, 'claude')

    def test_same_second_change_is_stale(self):                  # Codex 지적 3 — 같은 초에 바뀌어도 옛 버전
        import importlib.util
        self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't'}, 'claude')
        self.s.add_test_run('b', {'item': 'x#1', 'kind': 'code', 'result': 'pass'}, 'claude')
        self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't 고침'}, 'claude')
        s = ledger.summarize(self.s.work_items('b'), self.s.test_runs('b'), {})
        self.assertTrue(s['branches'][0]['items'][0]['cells']['code']['stale'])

    def test_new_item_needs_title(self):
        with self.assertRaises(ValueError):
            self.s.put_work_item('b', {'branch': 'x', 'n': 1}, 'claude')

    def test_test_run_needs_item_and_keeps_status(self):
        with self.assertRaises(NotFound):
            self.s.add_test_run('b', {'item': 'x#1', 'kind': 'code', 'result': 'pass'}, 'claude')
        self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't'}, 'claude')
        run, seq = self.s.add_test_run('b', {'item': 'x#1', 'kind': 'csh', 'result': 'fail', 'at': '2026-11-03',
                                             'how': '375 에서 저장'}, 'csh')
        self.assertEqual((run['item_status'], run['by'], run['at']), ('진행', 'csh', '2026-11-03'))
        self.assertEqual(seq, 2)
        self.assertEqual(len(self.s.test_runs('b')), 1)
        self.assertEqual(self.s.test_runs('b')[0]['how'], '375 에서 저장')


class SqliteLedger(StoreLedger, unittest.TestCase):
    def open(self):
        return SqliteStore(self.dir / 'hub.db')

    def test_reopen_and_v1_db_upgrades(self):
        import sqlite3
        self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't'}, 'claude')
        self.s.close()
        self.s = SqliteStore(self.dir / 'hub.db')
        self.assertEqual(len(self.s.work_items('b')), 1)
        self.s.close()
        c = sqlite3.connect(self.dir / 'hub.db')                    # 옛 v1 DB 처럼 — 표가 없고 버전 1
        c.executescript("DROP TABLE work_items; DROP TABLE test_runs; UPDATE meta SET value='1' WHERE key='schema_version';")
        c.close()
        self.s = SqliteStore(self.dir / 'hub.db')
        self.assertEqual(self.s.work_items('b'), [])
        self.s.put_work_item('b', {'branch': 'x', 'n': 2, 'title': 't'}, 'claude')
        v = sqlite3.connect(self.dir / 'hub.db').execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]
        from devhub.db import SCHEMA_VERSION
        self.assertEqual(v, str(SCHEMA_VERSION))                    # v1 → 지금 판까지 한 번에 (2026-12-04 연동 표로 3)


class JsonlLedger(StoreLedger, unittest.TestCase):
    def open(self):
        return JsonlStore(self.dir)

    def test_other_process_sees_runs(self):
        self.s.put_work_item('b', {'branch': 'x', 'n': 1, 'title': 't'}, 'claude')
        other = JsonlStore(self.dir)
        other.add_test_run('b', {'item': 'x#1', 'kind': 'code', 'result': 'pass'}, 'claude')
        self.assertEqual(len(self.s.test_runs('b')), 1)
        other.close()


class Paste(unittest.TestCase):
    ITEMS = [{'id': f'feat/a#{n}', 'branch': 'feat/a', 'n': n} for n in range(1, 6)]

    def parse(self, text, today='2026-11-04'):
        return ledger.parse_paste(text, self.ITEMS, 'feat/a', today=today)

    def test_basic_lines(self):
        runs, errs = self.parse('1 통과 375 모바일에서 저장 확인\n2,3 실패 저장 안 됨\n4-5 ok')
        self.assertEqual(errs, [])
        self.assertEqual([(r['item'], r['kind'], r['result']) for r in runs],
                         [('feat/a#1', 'csh', 'pass'), ('feat/a#2', 'csh', 'fail'), ('feat/a#3', 'csh', 'fail'),
                          ('feat/a#4', 'csh', 'pass'), ('feat/a#5', 'csh', 'pass')])
        self.assertEqual(runs[0]['how'], '375 모바일에서 저장 확인')
        self.assertEqual(runs[1]['how'], '저장 안 됨')
        self.assertTrue(all(r['at'] == '2026-11-04' for r in runs))

    def test_dates_kinds_and_words(self):
        runs, errs = self.parse('11/3\n1 크롬 통과\n2 안 됨 버튼 없음\n2026-11-01 3번 빌드 성공\n전부 codex 일부\n12/30 4 못 함')
        self.assertEqual(errs, [])
        got = [(r['item'][-1], r['kind'], r['result'], r['at']) for r in runs]
        self.assertEqual(got[:3], [('1', 'chrome', 'pass', '2026-11-03'), ('2', 'csh', 'fail', '2026-11-03'),
                                   ('3', 'build', 'pass', '2026-11-01')])
        self.assertEqual([g[0] for g in got[3:8]], list('12345'))
        self.assertTrue(all(g[1:3] == ('codex', 'partial') for g in got[3:8]))
        self.assertEqual(got[8], ('4', 'csh', 'skip', '2025-12-30'))   # 앞날이면 지난해

    def test_errors_are_reported_not_dropped(self):
        runs, errs = self.parse('9 통과\n1 그냥 봤음\n\n# 메모\n1 ok')
        self.assertEqual(len(runs), 1)
        self.assertEqual([e['line'] for e in errs], [1, 2])
        self.assertIn('9', errs[0]['reason'])

    def test_huge_range_is_error_not_hang(self):                # Codex 지적 1
        runs, errs = self.parse('1-1000000000 통과\n2-4 통과')
        self.assertEqual(len(errs), 1)
        self.assertEqual(len(runs), 3)

    def test_total_targets_capped(self):                         # Codex 재검토 — 「1-9999」 여러 줄로 부풀리기
        import time
        t = time.time()
        runs, errs = self.parse('\n'.join(['1-9999 통과'] * 300))
        self.assertLess(time.time() - t, 2)
        self.assertEqual(runs, [])
        self.assertTrue(errs)
        many = [{'id': f'feat/a#{n}', 'branch': 'feat/a', 'n': n} for n in range(1, 1501)]
        runs, errs = ledger.parse_paste('1-1500 통과\n1-1500 실패', many, 'feat/a', today='2026-11-04')
        self.assertEqual((len(runs), len(errs)), (1500, 1))          # 두 줄째는 상한(2000)에 걸린다
        t = time.time()
        runs, errs = self.parse(','.join(['1-9999'] * 2800) + ' 통과')   # 한 줄 안에서 부풀리기 (Codex 3차)
        self.assertLess(time.time() - t, 1)
        self.assertEqual((runs, len(errs)), ([], 1))

    def test_date_with_text_is_error(self):                      # Codex 지적 4 — 날짜 뒤 글은 버리지 않는다
        runs, errs = self.parse('11/3 검사 메모\n1 통과')
        self.assertEqual([e['line'] for e in errs], [1])
        self.assertEqual(runs[0]['at'], '2026-11-04')

    def test_time_kept(self):
        runs, _ = self.parse('11/3 14:20 1 통과')
        self.assertEqual(runs[0]['at'], '2026-11-03 14:20')


def item(n, status='완료', changed='2026-11-02T00:00:00Z', commit=''):
    return {'id': f'f#{n}', 'branch': 'f', 'n': n, 'title': f'작업 {n}', 'status': status, 'commit': commit, 'url': '',
            'note': '', 'by': 'claude', 'created_at': changed, 'changed_at': changed, 'updated_at': changed}


def run(n, kind, result, at, created='2026-11-04T00:00:00Z', status='완료'):
    return {'id': f'r{n}{kind}{at}{result}', 'item': f'f#{n}', 'kind': kind, 'result': result, 'at': at, 'how': '',
            'by': 'csh', 'evidence': '', 'item_status': status, 'created_at': created}


class Summary(unittest.TestCase):
    def test_latest_stale_undone_and_stage(self):
        items = [item(1), item(2, status='진행'), item(3, changed='2026-11-05T00:00:00Z')]
        runs = [run(1, 'code', 'fail', '2026-11-02 10:00'), run(1, 'code', 'pass', '2026-11-03 10:00'),
                run(1, 'build', 'pass', '2026-11-03'), run(2, 'csh', 'pass', '2026-11-03', status='진행'),
                run(3, 'code', 'pass', '2026-11-03')]
        s = ledger.summarize(items, runs, {})
        b = s['branches'][0]
        i1, i2, i3 = b['items']
        self.assertEqual(i1['cells']['code']['result'], 'pass')
        self.assertEqual(len(i1['cells']['code']['history']), 2)
        self.assertEqual(i1['passed'], ['code', 'build'])
        self.assertEqual(i1['next'], 'playwright')
        self.assertTrue(i2['cells']['csh']['undone'])
        self.assertFalse(i2['done'])
        self.assertTrue(i3['cells']['code']['stale'])               # 테스트 뒤에 작업이 바뀜
        never = item(4, changed='')
        s2 = ledger.summarize([never], [run(4, 'code', 'pass', '2026-10-01')], {})
        self.assertFalse(s2['branches'][0]['items'][0]['cells']['code']['stale'])   # 바뀐 적 없으면 옛 날짜도 옛 버전 아님
        self.assertEqual(i3['passed'], [])
        self.assertEqual(b['counts'], {'items': 3, 'done': 2, 'ready': 0, 'failing': 0, 'untested': 0, 'stale': 1})

    def test_date_only_same_day_uses_recorded_time(self):
        items = [item(1, changed='2026-11-03T05:00:00Z')]
        before = [run(1, 'code', 'pass', '2026-11-03', created='2026-11-03T04:00:00Z')]
        after = [run(1, 'code', 'pass', '2026-11-03', created='2026-11-03T06:00:00Z')]
        self.assertTrue(ledger.summarize(items, before, {})['branches'][0]['items'][0]['cells']['code']['stale'])
        self.assertFalse(ledger.summarize(items, after, {})['branches'][0]['items'][0]['cells']['code']['stale'])

    def test_ready_needs_all_and_push(self):
        items = [item(1)]
        runs = [run(1, k, 'pass', '2026-11-03') for k, _ in ledger.KINDS]
        g = {'f': {'push': 'pushed', 'ahead': 0}}
        self.assertEqual(ledger.summarize(items, runs, g)['branches'][0]['counts']['ready'], 1)
        g = {'f': {'push': 'ahead', 'ahead': 2}}
        self.assertEqual(ledger.summarize(items, runs, g)['branches'][0]['counts']['ready'], 0)

    def test_worktree_without_items_is_listed(self):
        s = ledger.summarize([], [], {'w': {'push': 'none', 'worktree': '/tmp/w'}})
        self.assertEqual([(b['branch'], b['items']) for b in s['branches']], [('w', [])])


class Git(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo, self.pushed, self.local = make_repo(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_push_states(self):
        g = ledger.git_state(self.repo, ['main', 'feat/a', 'feat/b', 'feat/c', '없는'],
                             commits={'feat/a': [self.pushed, self.local, 'deadbeef']})
        self.assertEqual(g['main']['push'], 'pushed')
        self.assertEqual((g['feat/a']['push'], g['feat/a']['ahead']), ('ahead', 1))
        self.assertEqual(g['feat/b']['push'], 'none')
        self.assertTrue(g['feat/c']['worktree'].endswith('wt-c'))
        self.assertEqual(g['없는']['push'], 'missing')
        c = g['feat/a']['commits']
        self.assertEqual((c[self.pushed], c[self.local], c['deadbeef']), ('pushed', 'local', 'missing'))

    def test_not_a_repo(self):
        g = ledger.git_state(Path(self._tmp.name) / 'nothing', ['main'])
        self.assertEqual(g['main']['push'], 'unknown')

    def test_worktrees_listed(self):
        self.assertIn('feat/c', ledger.worktrees(self.repo))


class LedgerHttp(HubCase):
    def setUp(self):
        from devhub.http import Hub
        from support import free_port
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo, self.pushed, self.local = make_repo(self.tmp / 'g')
        port = free_port()
        self.cfg = make_project(self.tmp, port=port, extra=f'\n[atelier]\nenabled = true\nboard = "bd"\nrepo = "{self.repo}"\n')
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def post(self, path, body, origin=ORIGIN):
        return self.req('POST', '/__at/boards/bd/ledger' + path, body, origin=origin)

    def test_flow(self):
        st, _, body = self.req('GET', '/ledger')
        self.assertEqual(st, 200)
        self.assertIn(b'"bd"', body)
        st, _, d = self.post('/items', {'branch': 'feat/a', 'n': 1, 'title': '저장', 'commit': self.local})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.post('/items', {'branch': 'feat/a', 'n': 1, 'title': 'x'}, origin=EVIL)[0], 403)
        st, _, out = self.post('/paste', {'branch': 'feat/a', 'text': '1 통과 확인\n7 실패'})
        self.assertEqual((len(out['runs']), len(out['errors']), out.get('saved', 0)), (1, 1, 0))
        st, _, out = self.post('/paste', {'branch': 'feat/a', 'text': '1 통과 확인\n7 실패', 'save': True})
        self.assertEqual((st, out.get('saved')), (409, 0))         # 못 읽은 줄이 있으면 저장하지 않는다
        st, _, out = self.post('/paste', {'branch': 'feat/a', 'text': '1 통과 확인\n' + 'x' * 25000, 'save': True})
        self.assertEqual((st, out.get('saved', 0)), (413, 0))      # 길면 자르지 않고 거절
        st, _, out = self.post('/paste', {'branch': 'feat/a', 'text': '1 통과 확인', 'save': True})
        self.assertEqual(out['saved'], 1)
        st, _, d = self.post('/tests', {'item': 'feat/a#1', 'kind': 'code', 'result': 'pass'})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.post('/tests', {'item': 'feat/a#9', 'kind': 'code', 'result': 'pass'})[0], 404)
        self.assertEqual(self.post('/tests', {'item': 'feat/a#1', 'kind': 'nope', 'result': 'pass'})[0], 400)
        st, r, d = self.req('GET', '/__at/boards/bd/ledger', origin=ORIGIN)
        self.assertEqual(st, 200, d)
        b = {x['branch']: x for x in d['branches']}
        self.assertEqual(b['feat/a']['git']['push'], 'ahead')
        it = b['feat/a']['items'][0]
        self.assertEqual((it['cells']['csh']['result'], it['cells']['code']['result'], it['commit_push']), ('pass', 'pass', 'local'))
        self.assertIn('feat/c', b)                                   # worktree 는 작업이 없어도 보인다
        st2, _, _ = self.req('GET', '/__at/boards/bd/ledger', origin=ORIGIN, headers={'If-None-Match': r.getheader('ETag')})
        self.assertEqual(st2, 304)
        self.assertEqual(self.req('GET', '/__at/boards/zz/ledger', origin=ORIGIN)[0], 404)
        self.assertEqual(self.req('GET', '/__at/boards/bd/ledger', origin=EVIL)[0], 403)


class LedgerCli(unittest.TestCase):
    def test_work_and_test_without_hub(self):
        from devhub import cli
        with tempfile.TemporaryDirectory() as tmp:
            cfg = make_project(tmp, extra='\n[atelier]\nenabled = true\nboard = "bd"\n')
            conf = str(Path(tmp) / '.devtools' / 'config.toml')

            def kb(*args, stdin=None):
                o, e = io.StringIO(), io.StringIO()
                old = sys.stdin
                if stdin is not None:
                    sys.stdin = io.StringIO(stdin)
                try:
                    with redirect_stdout(o), redirect_stderr(e):
                        code = cli.main(['--config', conf, *args])
                finally:
                    sys.stdin = old
                return code, o.getvalue(), e.getvalue()

            self.assertEqual(kb('work', 'feat/x', '1', '목록 정렬')[0], 0)
            self.assertEqual(kb('work', 'feat/x', '1', '--status', '완료')[0], 0)
            code, out, _ = kb('test', 'feat/x', '1', '--kind', 'code', '--result', 'pass', '--how', 'unittest 41개')
            self.assertEqual(code, 0, out)
            self.assertEqual(kb('test', 'feat/x', '2', '--kind', 'code', '--result', 'pass')[0], 4)
            code, out, _ = kb('test-paste', 'feat/x', '--save', stdin='11/3 1 통과 직접 눌러 봄\n5 실패')
            self.assertEqual(code, 1)                                # 못 읽은 줄이 있으면 저장하지 않는다
            self.assertIn('5', out)
            code, out, _ = kb('test-paste', 'feat/x', '--save', stdin='11/3 1 통과 직접 눌러 봄')
            self.assertEqual(code, 0)
            self.assertIn('저장 1건', out)
            code, out, _ = kb('ledger', '--json')
            d = json.loads(out)
            it = d['branches'][0]['items'][0]
            self.assertEqual((it['status'], it['cells']['code']['result'], it['cells']['csh']['how']), ('완료', 'pass', '직접 눌러 봄'))


if __name__ == '__main__':
    unittest.main()
