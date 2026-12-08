"""읽음 (1.0.25) — 세션이 문의를 가져간 때를 남긴다. csh 콕바 요청 2026-11-19: 「내가 질문한 거 확인했는지 읽었는지」.

- `kokbar wait` 가 ASK 줄을 돌려줄 때 · `kokbar read <id>` · `kokbar say --ask <id>` 가 <폴더>/reads.json 에 처음 읽은 때를 적는다
- /history 의 문의마다 read = "YYYY-MM-DD HH:MM:SS" (없으면 칸 없음)
"""
import json
import subprocess
import sys
import unittest

import support as S
from kokbar_server import records as R

ASKS = """
- [ ] 2026-11-19 09:00 · cccccccc0001
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 질문
    요청: 첫째

- [ ] 2026-11-19 09:05 · cccccccc0002
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 요청
    요청: 둘째
"""


def kb(*args):
    return subprocess.run([sys.executable, '-B', '-m', 'kokbar_server', *args], cwd=str(S.SERVER),
                          capture_output=True, text=True, timeout=20)


class MarkRead(unittest.TestCase):
    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'asks'
        S.seed(self.d, ASKS, [])

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_read_kept(self):
        R.mark_read(str(self.d), ['cccccccc0001'], now='2026-11-19 09:01:00')
        R.mark_read(str(self.d), ['cccccccc0001', 'cccccccc0002'], now='2026-11-19 09:30:00')
        got = R.read_marks(str(self.d))
        self.assertEqual(got, {'cccccccc0001': '2026-11-19 09:01:00', 'cccccccc0002': '2026-11-19 09:30:00'})

    def test_other_read_releases_watch_hold(self):
        """watch 가 남긴 「답 전」 읽음을 다른 쪽(kokbar read · say — 두 판)이 읽으면 표에서 빠져, watch 가 취소돼도 되돌리지 않는다 (1.0.39 게이트 3차)"""
        import os
        for rt in ('python', 'node'):
            d = self.tmp.path / ('h-' + rt)
            S.seed(d, ASKS, [])
            R.mark_read(str(d), ['cccccccc0001', 'cccccccc0002'], '2026-11-26 10:00:00', hold=True)
            self.assertTrue((d / R.HOLD).is_file())
            r = subprocess.run(['sh', str(S.BIN), 'read', '--dir', str(d), 'cccccccc0001'], capture_output=True, text=True, timeout=20,
                               env=dict(os.environ, KOKBAR_RUNTIME=rt))
            self.assertEqual(r.returncode, 0, (rt, r.stdout, r.stderr))
            gone = R.unmark_read(str(d), {'cccccccc0001': '2026-11-26 10:00:00', 'cccccccc0002': '2026-11-26 10:00:00'})
            self.assertEqual(gone, ['cccccccc0002'], rt)
            self.assertEqual(R.read_marks(str(d)), {'cccccccc0001': '2026-11-26 10:00:00'}, rt)
            self.assertFalse((d / R.HOLD).exists(), rt)

    def test_history_has_read(self):
        R.mark_read(str(self.d), ['cccccccc0002'], now='2026-11-19 09:06:00')
        items = {x['id']: x for x in R.read_history(str(self.d))['items']}
        self.assertEqual(items['cccccccc0002']['read'], '2026-11-19 09:06:00')
        self.assertNotIn('read', items['cccccccc0001'])

    def test_bad_file_ignored(self):
        (self.d / 'reads.json').write_text('{oops', encoding='utf-8')
        self.assertEqual(R.read_marks(str(self.d)), {})
        R.mark_read(str(self.d), ['cccccccc0001'])
        self.assertIn('cccccccc0001', R.read_marks(str(self.d)))

    def test_read_command(self):
        r = kb('read', 'cccccccc0001', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('cccccccc0001', R.read_marks(str(self.d)))
        r = kb('read', 'zzzz', '--dir', str(self.d))
        self.assertNotEqual(r.returncode, 0)   # 없는 문의

    def test_wait_marks_read(self):
        log = self.d / 'receiver.log'
        ask = {'id': 'cccccccc0002', 'kind': '요청', 'text': '둘째', 'url': 'http://127.0.0.1:3201/production'}
        log.write_text('READY x\nASK ' + json.dumps(ask, ensure_ascii=False) + '\n', encoding='utf-8')
        r = kb('wait', '--dir', str(self.d), '--after', 'cccccccc0001x', '--timeout', '3')
        # --after 가 없는 id 면 끝부터 본다 — 줄을 하나 더 쓰고 받는다
        self.assertEqual(r.returncode, 3)
        p = subprocess.Popen([sys.executable, '-B', '-m', 'kokbar_server', 'wait', '--dir', str(self.d), '--timeout', '10'],
                             cwd=str(S.SERVER), stdout=subprocess.PIPE, text=True)
        S.wait_for(lambda: True, timeout=0.5)
        import time
        time.sleep(0.8)
        with open(log, 'a', encoding='utf-8') as f:
            f.write('ASK ' + json.dumps(ask, ensure_ascii=False) + '\n')
        out, _ = p.communicate(timeout=15)
        self.assertEqual(p.returncode, 0)
        self.assertIn('cccccccc0002', out)
        self.assertIn('cccccccc0002', R.read_marks(str(self.d)))

    def test_say_marks_read(self):
        r = kb('say', '--dir', str(self.d), '--ask', 'cccccccc0001', '--kind', '진행', '보는 중')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('cccccccc0001', R.read_marks(str(self.d)))


class HistoryRoute(unittest.TestCase):
    def test_route_carries_read(self):
        tmp = S.TempDir()
        try:
            d = tmp.path / 'asks'
            S.seed(d, ASKS, [])
            R.mark_read(str(d), ['cccccccc0001'], now='2026-11-19 09:02:00')
            port = S.pick()
            p, _ = S.spawn(S.new_cmd(port, d, '--allow-origin', S.ORIGIN), port)
            try:
                st, _, raw = S.req(port, 'GET', '/history?limit=10', headers={'Origin': S.ORIGIN})
                self.assertEqual(st, 200)
                items = {x['id']: x for x in json.loads(raw)['items']}
                self.assertEqual(items['cccccccc0001']['read'], '2026-11-19 09:02:00')
            finally:
                S.stop(p)
        finally:
            tmp.cleanup()


if __name__ == '__main__':
    unittest.main()
