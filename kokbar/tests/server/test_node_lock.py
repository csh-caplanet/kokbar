"""Node 판 세대 잠금 (1.0.32) — 살아 있는 주인은 빼앗지 않고, 죽은 주인 · pid 재사용 · 시간 초과 · 동시 쓰기를 본다.
Node 판 say 를 실제로 돌린다. node 가 없으면 건너뛴다."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import support as S

NODE = shutil.which('node')


def gen_dir(path):
    key = os.path.abspath(path)
    if sys.platform in ('darwin', 'win32'):
        key = key.lower()
    return Path(tempfile.gettempdir()) / 'kokbar-locks' / (hashlib.sha1(key.encode('utf-8')).hexdigest()[:32] + '.gen')


@unittest.skipUnless(NODE, 'node 없음')
class NodeLock(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kb-nodelock-'))
        S.seed(self.tmp)
        self.notes = self.tmp / 'notes.jsonl'
        self.g = gen_dir(self.notes)
        shutil.rmtree(self.g, ignore_errors=True)
        self.env = dict(os.environ, KOKBAR_RUNTIME='node')

    def tearDown(self):
        shutil.rmtree(self.g, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def say(self, text, env=None):
        return subprocess.Popen(['sh', str(S.BIN), 'say', '--dir', str(self.tmp), '--ask', 'aaaaaaaaaaa3', '--kind', '진행', text],
                                env=env or self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def hold(self, n, who, age=0):
        self.g.mkdir(parents=True, exist_ok=True)
        f = self.g / f'g{n}'
        f.write_text(who)
        if age:
            t = time.time() - age
            os.utime(f, (t, t))
        return f

    def proc(self, *argv):
        p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)', *argv])
        self.addCleanup(lambda: (p.kill(), p.wait()))
        return p.pid

    def kokbar_owner(self):
        # 살아 있는 콕바 주인 흉내 — 명령 줄에 kokbar 가 들어간 프로세스
        return self.proc('kokbar-holder')

    def texts(self):
        return [json.loads(l)['text'] for l in self.notes.read_text(encoding='utf-8').splitlines() if l.strip()]

    def test_live_owner_never_stolen_even_when_old(self):
        # 1.0.31 까지는 10초 지난 잠금을 지웠다 — 살아 있는 주인이면 몇 분이 지나도 기다린다
        self.hold(1, f'{self.kokbar_owner()} live', age=600)
        p = self.say('살아 있는 주인')
        time.sleep(2.0)
        self.assertIsNone(p.poll(), 'Node say 가 살아 있는 잠금을 빼앗았다')
        self.assertNotIn('살아 있는 주인', self.notes.read_text(encoding='utf-8'))
        (self.g / 'g1.free').write_text('')
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn('살아 있는 주인', self.texts())

    def test_dead_owner_taken_over(self):
        q = subprocess.Popen([sys.executable, '-c', 'pass']); q.wait()
        self.hold(1, f'{q.pid} dead')
        p = self.say('죽은 주인')
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn('죽은 주인', self.texts())
        self.assertTrue((self.g / 'g1').exists(), '남의 세대 파일을 지우면 안 된다')

    def test_reused_pid_taken_over(self):
        # 30초 넘게 잡혀 있고 그 pid 가 콕바가 아닌 다른 프로그램이면(재사용) 넘겨받는다 — 시계를 쓰지 않는다
        self.hold(1, f'{self.proc()} reused', age=60)
        p = self.say('재사용 pid')
        out, err = p.communicate(timeout=30)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn('재사용 pid', self.texts())

    def test_timeout_fails_loudly_and_keeps_lock(self):
        f = self.hold(1, f'{self.kokbar_owner()} live')
        before = f.read_text()
        p = self.say('시간 초과', env=dict(self.env, KOKBAR_LOCK_TIMEOUT='2'))
        out, err = p.communicate(timeout=30)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('잠금', out + err)
        self.assertEqual(f.read_text(), before)
        self.assertFalse((self.g / 'g1.free').exists())
        self.assertFalse((self.g / 'g2').exists(), '살아 있는 주인을 두고 다음 세대를 만들면 안 된다')
        self.assertNotIn('시간 초과', self.notes.read_text(encoding='utf-8'))

    def test_many_writers_no_loss(self):
        n = 24
        ps = [self.say(f'동시 {i}') for i in range(n)]
        for p in ps:
            out, err = p.communicate(timeout=120)
            self.assertEqual(p.returncode, 0, err)
        got = [t for t in self.texts() if t.startswith('동시 ')]
        self.assertEqual(sorted(got), sorted(f'동시 {i}' for i in range(n)))
        gens = sorted(int(x.name[1:]) for x in self.g.iterdir() if x.name[1:].isdigit())
        self.assertLessEqual(len(gens), 2, f'옛 세대가 쌓였다 {gens}')
        self.assertFalse([x for x in self.g.iterdir() if x.name.startswith('tmp-')], '임시 파일이 남았다')

    def test_young_foreign_pid_still_waits(self):
        # 30초 안이면 명령 줄을 보지 않는다 — 막 잡은 주인을 넘보지 않는다
        f = self.hold(1, f'{self.proc()} young')
        p = self.say('젊은 잠금', env=dict(self.env, KOKBAR_LOCK_TIMEOUT='2'))
        out, err = p.communicate(timeout=30)
        self.assertNotEqual(p.returncode, 0)
        self.assertFalse((self.g / 'g2').exists())

    def test_old_temp_of_dead_cleared_live_kept(self):
        # 죽은 사람이 남긴 10분 지난 임시 파일은 치우고, 갓 만든 남의 임시 파일은 두다
        self.g.mkdir(parents=True, exist_ok=True)
        old = self.g / 'tmp-old'; old.write_text('1 x'); t = time.time() - 900; os.utime(old, (t, t))
        new = self.g / 'tmp-new'; new.write_text('2 y')
        p = self.say('임시 파일')
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        self.assertFalse(old.exists()); self.assertTrue(new.exists())

    def test_read_lock_timeout_not_swallowed(self):
        # 읽음 표시(reads.json)를 읽다 잠금 시간 초과가 나면 「읽음 없음」 으로 삼키지 않고 실패한다 (claude 1.0.32)
        port = 8797
        g = gen_dir(self.tmp / 'reads.json')
        shutil.rmtree(g, ignore_errors=True); self.addCleanup(shutil.rmtree, g, True)
        g.mkdir(parents=True); (g / 'g1').write_text(f'{self.kokbar_owner()} live')
        p, _ = S.spawn(S.new_cmd(port, self.tmp, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'lk'), port,
                       env=dict(self.env, KOKBAR_LOCK_TIMEOUT='1'))
        try:
            import http.client
            try:
                st, _, _ = S.req(port, 'GET', '/history?limit=5', None, {'Origin': S.ORIGIN})
            except (http.client.RemoteDisconnected, ConnectionError):
                st = None   # Python 판과 같다 — 오류를 기록하고 그 연결만 닫는다
            self.assertNotEqual(st, 200, '잠금 시간 초과를 빈 읽음으로 삼키고 200 을 냈다')
            self.assertIsNone(p.poll(), '수신기가 죽으면 안 된다')
            (g / 'g1.free').write_text('')
            st, _, _ = S.req(port, 'GET', '/history?limit=5', None, {'Origin': S.ORIGIN})
            self.assertEqual(st, 200)
        finally:
            p.terminate(); p.wait(10)

    def test_stale_generation_recreated_is_withdrawn(self):
        # 이미 치운 옛 번호를 누군가 다시 만들어도(오래된 시야) 가장 큰 번호가 아니면 잠금으로 치지 않는다
        self.hold(5, f'{self.kokbar_owner()} live')
        (self.g / 'g2').write_text('99999999 0 ghost')
        p = self.say('옛 번호', env=dict(self.env, KOKBAR_LOCK_TIMEOUT='2'))
        out, err = p.communicate(timeout=30)
        self.assertNotEqual(p.returncode, 0, '가장 큰 g5 의 주인이 살아 있으니 못 잡아야 한다')
        self.assertFalse((self.g / 'g6').exists())


if __name__ == '__main__':
    unittest.main()
