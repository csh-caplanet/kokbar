"""보낸 문의 한 번만 저장 (1.0.37) — POST /ask · /forge 본문 cid. 같은 기록 폴더에 같은 cid 가 이미 있으면 쓰지 않고
200 {ok, id: 앞 id, dup: true}. 기억은 기록 폴더의 cids.json(최근 500개) — 수신기를 다시 켜도 남는다."""
import http.client
import json
import os
import select
import subprocess
import sys
import threading
import time
import unittest
from urllib.parse import quote

import support as S
from kokbar_server import records

CID = 'r37-cid_0001'


class Cid(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        t = self.tmp.path
        self.d, self.forge = t / 'asks', t / 'forge'
        S.seed(self.d)
        self.port = S.pick()
        self.p = None
        self.start()

    def tearDown(self):
        S.stop(self.p)
        self.tmp.cleanup()

    def start(self):
        self.p, _ = S.spawn(S.new_cmd(self.port, self.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN,
                                      '--forge-dir', str(self.forge)), self.port)

    def post(self, path, body):
        st, _, raw = S.req(self.port, 'POST', path, body, {'Origin': S.ORIGIN})
        return st, S.jbody(raw)

    def ask_line(self):
        ready, _, _ = select.select([self.p.stdout], [], [], 10)   # 안 나오면 멈추지 말고 실패
        self.assertTrue(ready, 'ASK 줄이 10초 안에 안 나왔다')
        line = self.p.stdout.readline()
        self.assertTrue(line.startswith('ASK '), line)
        return json.loads(line[4:])['id']

    def test_ask_dup(self):
        n = len(records.read_asks(self.d))
        st, r = self.post('/ask', {'text': '요청: 한 번만', 'cid': CID})
        first = self.ask_line()
        self.assertEqual((st, r), (200, {'ok': True, 'id': first}))   # 처음 응답에도 새 id (1.0.37 — 막대 알림 「접수 <앞 6>」)
        st, r = self.post('/ask', {'text': '요청: 한 번만', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': first, 'dup': True}))
        self.assertEqual(len(records.read_asks(self.d)), n + 1)
        # 다시 켜도 기억한다 — ASK 줄은 다시 나가지 않는다
        S.stop(self.p)
        self.start()
        st, r = self.post('/ask', {'text': '요청: 한 번만', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': first, 'dup': True}))
        self.assertEqual(len(records.read_asks(self.d)), n + 1)
        # 다른 cid · cid 없음 · 꼴이 틀린 cid 는 새로 쓴다
        for body in ({'cid': 'r37-cid_0002'}, {}, {'cid': 'short'}, {'cid': 'a/b' * 5}, {'cid': 12345678}, {'cid': 'x' * 65}):
            st, r = self.post('/ask', dict({'text': '요청: 또'}, **body))
            self.assertEqual((st, r), (200, {'ok': True, 'id': self.ask_line()}), body)
        self.assertEqual(len(records.read_asks(self.d)), n + 7)

    def test_forge_dup_separate_folder(self):
        st, r = self.post('/forge', {'text': '요청: 막대 키워줘', 'cid': CID})
        self.assertEqual(st, 200)
        first = r['id']
        self.assertNotIn('dup', r)
        st, r = self.post('/forge', {'text': '요청: 막대 키워줘', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': first, 'dup': True}))
        self.assertEqual(len(records.read_asks(self.forge)), 1)
        # 기억은 기록 폴더마다 — 같은 cid 라도 이 프로젝트 기록에는 새로 쓴다
        st, r = self.post('/ask', {'text': '요청: 프로젝트 쪽', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': self.ask_line()}))

    def about(self, script=None):
        q = '' if script is None else '?script=' + quote(script, safe='')
        st, _, raw = S.req(self.port, 'GET', '/about' + q, headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200)
        return json.loads(raw)

    def test_about_forge_fields(self):
        # --on-forge 가 없으면 forge_handler false · 열린 「콕바 업데이트 해줘」 중 ?script= 의 것만 forge_updates 로
        a = self.about()
        self.assertEqual((a['forge_handler'], a['forge_updates']), (False, []))
        mine = 'http://localhost:15123/kokbar/1.0.30/kokbar.js'
        st, r = self.post('/forge', {'text': '요청: 콕바 업데이트 해줘 — 이 화면 막대 v1.0.30 · 최신 릴리스 v1.0.36\n'
                                             f'프로젝트: fx · 문의 폴더: /x\n스크립트: {mine}'})
        up = r['id']
        self.post('/forge', {'text': '요청: 막대 글자 키워줘'})
        st, r = self.post('/forge', {'text': f'요청: 콕바 업데이트 해줘 — 끝난 것\n스크립트: {mine}'})
        self.assertEqual(self.post('/done', {'ask': r['id']})[0], 200)
        # 남의 프로젝트 요청 (claude 검토 P3) — 다른 스크립트 주소는 보이지 않는다
        self.post('/forge', {'text': '요청: 콕바 업데이트 해줘 — 남의 것\n스크립트: http://localhost:3201/v/1.0.21/kokbar.js'})
        self.assertEqual(self.about()['forge_updates'], [])          # script 가 없으면 빈 목록
        self.assertEqual(self.about('')['forge_updates'], [])
        a = self.about(mine)
        self.assertEqual([(x['id'], x['script']) for x in a['forge_updates']], [(up, mine)])
        self.assertRegex(a['forge_updates'][0]['at'], r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$')
        self.assertEqual(self.about('http://localhost:15123/kokbar/1.0.31/kokbar.js')['forge_updates'], [])

    def test_about_script_query_tail(self):
        # 막대는 쿼리를 뺀 주소 + 「 (뒤 ?·# 값 생략)」 꼬리를 적는다 — 양쪽 다 꼬리를 떼고 첫 ? 또는 # 앞까지만 비교
        base = 'http://localhost:15123/k/kokbar.js'
        st, r1 = self.post('/forge', {'text': f'요청: 콕바 업데이트 해줘 — 새 막대\n스크립트: {base} (뒤 ?·# 값 생략)'})
        st, r2 = self.post('/forge', {'text': f'요청: 콕바 업데이트 해줘 — 옛 막대\n스크립트: {base}?v=3#x'})
        for q in (base, base + '?v=9', base + '#h', base + ' (뒤 ?·# 값 생략)', base + '?t=1 (뒤 ?·# 값 생략)'):
            self.assertEqual(sorted(x['id'] for x in self.about(q)['forge_updates']), sorted([r1['id'], r2['id']]), q)
        got = {x['id']: x['script'] for x in self.about(base)['forge_updates']}
        self.assertEqual(got[r1['id']], f'{base} (뒤 ?·# 값 생략)')    # 적힌 값 그대로 돌려준다
        self.assertEqual(self.about('http://localhost:15123/k/kokbar.jsx')['forge_updates'], [])

    # ── 잠금 · 원자적 쓰기 · 깨진 파일 (codex 검토 1.0.37) ──
    def stop_err(self):
        """수신기를 끄고 stderr 를 읽는다"""
        self.p.terminate()
        self.p.wait(5)
        e = self.p.stderr.read()
        S.stop(self.p)
        return e

    def test_bad_cids_kept_aside(self):
        (self.d / 'cids.json').write_text('not json{', encoding='utf-8')
        st, r = self.post('/ask', {'text': '요청: 깨진 이력', 'cid': CID})
        first = self.ask_line()
        self.assertEqual((st, r), (200, {'ok': True, 'id': first}))
        bad = sorted(self.d.glob('cids.json.bad-*'))
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0].read_text(encoding='utf-8'), 'not json{')   # 덮어쓰지 않고 옆에 남긴다
        self.assertEqual(json.loads((self.d / 'cids.json').read_text()), [[CID, first]])
        self.assertEqual(self.post('/ask', {'text': '요청: 깨진 이력', 'cid': CID}), (200, {'ok': True, 'id': first, 'dup': True}))
        self.assertEqual(sorted(x.name for x in self.d.glob('cids*')), ['cids.json', bad[0].name, 'cids.lock'])   # 임시 파일이 남지 않는다 (cids.lock/ 은 세대 잠금 폴더)
        self.assertIn('cids.json', self.stop_err())

    def test_remember_failure_keeps_answer(self):
        (self.d / 'cids.json').mkdir()   # 이력을 쓸 수 없게
        st, r = self.post('/ask', {'text': '요청: 이력 못 씀', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': self.ask_line()}))   # 문의는 저장됐으니 성공
        self.assertTrue((self.d / 'cids.json').is_dir())
        self.assertEqual(sorted(x.name for x in self.d.glob('cids*')), ['cids.json', 'cids.lock'])
        self.assertIn('cid', self.stop_err())   # 삼키지 않는다

    def test_stale_lock_taken_over(self):
        dead = subprocess.run([sys.executable, '-c', 'import os; print(os.getpid())'], capture_output=True, text=True).stdout.strip()
        (self.d / 'cids.lock').mkdir()
        (self.d / 'cids.lock' / 'g7').write_text(f'{dead} old', encoding='utf-8')   # 잡은 채 죽은 주인
        t0 = time.time()
        st, r = self.post('/ask', {'text': '요청: 죽은 잠금', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': self.ask_line()}))
        self.assertLess(time.time() - t0, 3)
        self.assertEqual(sorted(os.listdir(self.d / 'cids.lock')), ['g7', 'g8', 'g8.free'])   # 죽은 것도 지우지 않고 다음 번호로

    def test_live_lock_waits(self):
        (self.d / 'cids.lock').mkdir()
        (self.d / 'cids.lock' / 'g1').write_text(f'{os.getpid()} test', encoding='utf-8')   # 살아 있는 남(이 시험 프로세스)의 잠금
        threading.Timer(0.6, lambda: (self.d / 'cids.lock' / 'g1.free').write_text('')).start()
        t0 = time.time()
        st, r = self.post('/ask', {'text': '요청: 잠금 기다림', 'cid': CID})
        self.assertEqual((st, r), (200, {'ok': True, 'id': self.ask_line()}))
        self.assertGreater(time.time() - t0, 0.5)
        self.assertTrue((self.d / 'cids.lock' / 'g2.free').exists())

    def test_held_lock_busy_before_bar_timeout(self):
        # 살아 있는 콕바 주인이 놓지 않으면 요청 마감(시작 + 12초)에 503 busy — 막대 fetch 15초 안 (codex 4차 P1 · P2)
        holder = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', 'kokbar-holder'])
        try:
            (self.d / 'cids.lock').mkdir()
            g = self.d / 'cids.lock' / 'g1'
            g.write_text(f'{holder.pid} held', encoding='utf-8')
            old = time.time() - 3600
            os.utime(g, (old, old))
            t0 = time.time()
            c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)   # S.req 는 10초에 끊는다 — 막대처럼 15초 넘게 기다린다
            c.request('POST', '/ask', json.dumps({'text': '요청: 막힌 잠금', 'cid': CID}).encode(), {'Origin': S.ORIGIN})
            resp = c.getresponse()
            st, r = resp.status, S.jbody(resp.read())
            c.close()
            took = time.time() - t0
            self.assertEqual((st, r), (503, {'ok': False, 'reason': 'busy'}))
            self.assertGreater(took, 11)
            self.assertLess(took, 14.5)
            self.assertEqual(sorted(os.listdir(self.d / 'cids.lock')), ['g1'])   # 살아 있는 주인의 잠금은 넘겨받지 않는다
            self.assertIn(str(g), self.stop_err())   # 사람이 지울 잠금 경로를 적는다
        finally:
            holder.kill()
            holder.wait()


class Concurrent(unittest.TestCase):
    """같은 기록 폴더를 쓰는 수신기 둘(Python · Node 섞어서)에 같은 cid 가 동시에 오면 한 건만 저장된다"""

    def run_pair(self, rts, rounds=12):
        tmp = S.TempDir()
        d = tmp.path / 'asks'
        procs = []
        try:
            for rt in rts:
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port, env={'KOKBAR_RUNTIME': rt})
                procs.append((p, port))
            for i in range(rounds):
                cid = f'race-{i:04d}-cid'
                gate = threading.Barrier(len(procs))
                out = [None] * len(procs)

                def send(k, port):
                    gate.wait()
                    st, _, raw = S.req(port, 'POST', '/ask', {'text': f'요청: 동시 {i}', 'cid': cid, 'images': [S.PNG_1PX] * 3}, {'Origin': S.ORIGIN})
                    out[k] = (st, S.jbody(raw))
                ts = [threading.Thread(target=send, args=(k, port)) for k, (_, port) in enumerate(procs)]
                for t in ts:
                    t.start()
                for t in ts:
                    t.join()
                self.assertEqual([o[0] for o in out], [200] * len(procs), out)
                self.assertEqual(len({o[1]['id'] for o in out}), 1, (rts, i, out))
                self.assertEqual(sum(1 for o in out if o[1].get('dup')), len(procs) - 1, (rts, i, out))
            self.assertEqual(len(records.read_asks(d)), rounds)
            self.assertEqual(sorted(x.name for x in d.glob('cids*')), ['cids.json', 'cids.lock'])
            self.assertTrue(all(n.endswith('.free') or n + '.free' in os.listdir(d / 'cids.lock') for n in os.listdir(d / 'cids.lock')))   # 다 풀렸다
        finally:
            for p, _ in procs:
                S.stop(p)
            tmp.cleanup()

    def test_python_node(self):
        self.run_pair(('python', 'node'))

    def test_python_python(self):
        self.run_pair(('python', 'python'))

    def test_node_node(self):
        self.run_pair(('node', 'node'))


class CrossRuntime(unittest.TestCase):
    """같은 기록 폴더를 Python 판 · Node 판이 번갈아 써도 cids.json 으로 서로 알아본다"""

    def test_python_then_node_then_python(self):
        tmp = S.TempDir()
        d = tmp.path / 'asks'
        try:
            ids = {}
            for i, rt in enumerate(('python', 'node', 'python', 'node')):
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port, env={'KOKBAR_RUNTIME': rt})
                try:
                    # 처음 판(python)이 py 를, 둘째 판(node)이 node 를 새로 쓰고 — 그 뒤로는 어느 판이든 dup
                    for cid in ('cross-py-0001', 'cross-node-0001')[:i + 1]:
                        st, _, raw = S.req(port, 'POST', '/ask', {'text': '요청: 번갈아', 'cid': cid}, {'Origin': S.ORIGIN})
                        r = S.jbody(raw)
                        if cid in ids:
                            self.assertEqual((st, r), (200, {'ok': True, 'id': ids[cid], 'dup': True}), (rt, cid))
                        else:
                            ids[cid] = json.loads(p.stdout.readline()[4:])['id']
                            self.assertEqual((st, r), (200, {'ok': True, 'id': ids[cid]}), (rt, cid))
                finally:
                    S.stop(p)
            self.assertEqual(len(records.read_asks(d)), 2)
            self.assertEqual(sorted(c for c, _ in json.loads((d / 'cids.json').read_text())), ['cross-node-0001', 'cross-py-0001'])
        finally:
            tmp.cleanup()


class CidStore(unittest.TestCase):

    def test_keeps_last_500(self):
        tmp = S.TempDir()
        try:
            for i in range(510):
                records.remember_cid(tmp.path, f'cid-{i:08d}', f'id{i}')
            self.assertIsNone(records.cid_ask(tmp.path, 'cid-00000009'))
            self.assertEqual(records.cid_ask(tmp.path, 'cid-00000010'), 'id10')
            self.assertEqual(records.cid_ask(tmp.path, 'cid-00000509'), 'id509')
            self.assertIsNone(records.cid_ask(tmp.path / 'none', 'cid-00000509'))
        finally:
            tmp.cleanup()

    def test_valid(self):
        for good in ('abcdEFGH', 'a-b_c-d_e', 'x' * 64):
            self.assertTrue(records.valid_cid(good), good)
        for bad in ('', 'short', 'x' * 65, 'a b c d e', 'a/b/c/d/e', None, 12345678, '가나다라마바사아'):
            self.assertFalse(records.valid_cid(bad), bad)


if __name__ == '__main__':
    unittest.main()
