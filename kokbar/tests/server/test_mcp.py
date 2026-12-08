"""kokbar mcp (stdio MCP) · Claude Code UserPromptSubmit 훅 시험."""
import json
import subprocess
import sys
import unittest

import support as S
from kokbar_server import records as R

HOOK = S.SERVER / 'hooks' / 'claude_prompt_asks.py'


class Mcp:
    def __init__(self, *args):
        self.p = subprocess.Popen([sys.executable, '-B', '-m', 'kokbar_server', 'mcp', *args], cwd=str(S.SERVER),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                  encoding='utf-8')
        self.n = 0

    def send(self, method, params=None, notify=False):
        msg = {'jsonrpc': '2.0', 'method': method, 'params': params or {}}
        if not notify:
            self.n += 1
            msg['id'] = self.n
        self.p.stdin.write(json.dumps(msg, ensure_ascii=False) + '\n')
        self.p.stdin.flush()
        if notify:
            return None
        r = json.loads(self.p.stdout.readline())
        assert r['id'] == self.n, r
        return r

    def tool(self, name, **args):
        return self.send('tools/call', {'name': name, 'arguments': args})['result']

    def close(self):
        self.p.stdin.close()
        self.p.wait(5)
        self.p.stdout.close()
        self.p.stderr.close()


class McpServer(unittest.TestCase):
    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'main'
        self.o = self.tmp.path / 'other'
        S.seed(self.d)
        S.seed(self.o, S.ALSO_ASKS, [])
        self.m = Mcp('--dir', str(self.d), '--also', f'atelier={self.o}')

    def tearDown(self):
        self.m.close()
        self.tmp.cleanup()

    def test_flow(self):
        r = self.m.send('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 't'}})
        self.assertEqual(r['result']['protocolVersion'], '2025-03-26')
        self.assertIn('tools', r['result']['capabilities'])
        self.m.send('notifications/initialized', notify=True)
        self.assertEqual(self.m.send('ping')['result'], {})
        tools = self.m.send('tools/list')['result']['tools']
        self.assertEqual(sorted(t['name'] for t in tools), ['kokbar_get', 'kokbar_pending', 'kokbar_reply', 'kokbar_watch'])   # watch (1.0.39)
        self.assertTrue(all('kokbar_reply' in t['description'] for t in tools))

        # pending — 처리 전 3건(주 2 + also 1), 최신부터, 상태
        p = self.m.tool('kokbar_pending')
        items = p['structuredContent']['items']
        self.assertEqual([x['id'] for x in items], ['aaaaaaaaaaa3', 'bbbbbbbbbbb1', 'aaaaaaaaaaa1'])
        one = items[2]
        self.assertEqual((one['status'], one['pins'], one['images'], one['screen']), ('진행', 2, 1, '주문 목록'))
        self.assertEqual(items[0]['status'], '안 읽음')
        self.assertIn('aaaaaaaaaaa3', p['content'][0]['text'])
        self.assertEqual(len(self.m.tool('kokbar_pending', limit=1)['structuredContent']['items']), 1)

        # get — 읽음이 남는다
        self.assertNotIn('aaaaaaaaaaa3', R.read_marks(str(self.d)))
        g = self.m.tool('kokbar_get', id='aaaaaaaaaaa3')
        self.assertFalse(g.get('isError'))
        self.assertEqual(g['structuredContent']['request'], '색 바꿔')
        self.assertIn('aaaaaaaaaaa3', R.read_marks(str(self.d)))
        g = self.m.tool('kokbar_get', id='aaaaaaaaaaa1')['structuredContent']
        self.assertEqual(len(g['pins']), 2)
        self.assertEqual(g['answers'][0]['text'], '보는 중')
        self.assertTrue(g['images'][0].startswith('/'))
        unread = self.m.tool('kokbar_pending', unread_only=True)['structuredContent']['items']
        self.assertEqual([x['id'] for x in unread], ['bbbbbbbbbbb1'])
        self.assertTrue(self.m.tool('kokbar_get', id='nope')['isError'])

        # reply 진행 — 되묻는 말이면 경고
        r = self.m.tool('kokbar_reply', id='aaaaaaaaaaa3', kind='진행', text='파랑으로 할까요?')
        self.assertIn('경고', r['content'][0]['text'])
        r = self.m.tool('kokbar_reply', id='aaaaaaaaaaa3', kind='진행', text='보는 중')
        self.assertNotIn('경고', r['content'][0]['text'])
        # 질문 + need
        r = self.m.tool('kokbar_reply', id='aaaaaaaaaaa1', kind='질문', text='어느 숫자인가', need=True)
        self.assertFalse(r.get('isError'))
        notes = R.read_note_rows(str(self.d))
        self.assertTrue(notes[-1]['need'])
        self.assertEqual(notes[-1]['kind'], '질문')
        st = {x['id']: x['status'] for x in self.m.tool('kokbar_pending')['structuredContent']['items']}
        self.assertEqual(st['aaaaaaaaaaa1'], '확인 필요')
        # 완료 — [x] + 결과 줄
        self.m.tool('kokbar_reply', id='aaaaaaaaaaa3', kind='완료', text='파랑으로 바꿨다')
        md = (self.d / 'asks.md').read_text(encoding='utf-8')
        self.assertIn('- [x] 2026-09-30 08:00 · aaaaaaaaaaa3\n    요청: 색 바꿔\n    결과: 파랑으로 바꿨다\n', md)
        self.assertIn('결과: 어느 숫자인가', md)
        self.assertIn('- [ ] 2026-09-28 11:22 · aaaaaaaaaaa1', md)
        ids = [x['id'] for x in self.m.tool('kokbar_pending')['structuredContent']['items']]
        self.assertNotIn('aaaaaaaaaaa3', ids)

        # also — 읽기는 되고 reply 는 거절, 그쪽 파일은 그대로
        g = self.m.tool('kokbar_get', id='bbbbbbbbbbb1', src='atelier')
        self.assertEqual(g['structuredContent']['request'], '카드 3 다시 봐줘')
        self.assertTrue(self.m.tool('kokbar_reply', id='bbbbbbbbbbb1', kind='완료', text='x')['isError'])
        self.assertTrue(self.m.tool('kokbar_reply', id='bbbbbbbbbbb1', kind='완료', text='x', src='atelier')['isError'])
        self.assertEqual((self.o / 'asks.md').read_text(encoding='utf-8'), S.ALSO_ASKS)
        self.assertFalse((self.o / 'reads.json').exists())

        self.assertEqual(self.m.send('nope/method')['error']['code'], -32601)

    def test_watch(self):
        """kokbar_watch (1.0.39) — 새 문의까지 기다림 · 시간 제한 · 모으기 창 · 두 번 주지 않음"""
        import threading
        import time as T
        # 씨앗의 처리 전 문의(안 읽음)를 먼저 한 번에 받는다
        r = self.m.tool('kokbar_watch', timeout_s=2, window_ms=0)
        first = [x['id'] for x in r['structuredContent']['items']]
        self.assertEqual(sorted(first), ['aaaaaaaaaaa1', 'aaaaaaaaaaa3'])
        self.assertTrue(all(R.read_marks(str(self.d)).get(i) for i in first), '받은 것은 읽음')
        # 다시 부르면 같은 것을 안 준다 — 시간 다함
        t0 = T.time()
        r = self.m.tool('kokbar_watch', timeout_s=1, window_ms=0)
        self.assertTrue(r['structuredContent']['timeout'])
        self.assertIn('새 문의 없음', r['content'][0]['text'])
        self.assertGreaterEqual(T.time() - t0, 0.9)
        # 기다리는 동안 두 건이 0.4초 사이로 온다 — 모으기 창(1.2초) 안이라 한 묶음
        def later():
            T.sleep(0.6)
            with open(self.d / 'asks.md', 'a', encoding='utf-8') as f:
                f.write('\n- [ ] 2026-11-26 10:00 · cccccccc0001\n    요청: 새 문의 하나\n')
            T.sleep(0.4)
            with open(self.d / 'asks.md', 'a', encoding='utf-8') as f:
                f.write('\n- [ ] 2026-11-26 10:00 · cccccccc0002\n    요청: 새 문의 둘\n\n- [ ] 2026-11-26 10:01 · cccccccc0003\n    요청: [취소 cccccccc0001] 문의 취소\n')
        th = threading.Thread(target=later)
        th.start()
        r = self.m.tool('kokbar_watch', timeout_s=10, window_ms=1200)
        th.join()
        self.assertEqual([x['id'] for x in r['structuredContent']['items']], ['cccccccc0001', 'cccccccc0002'])
        self.assertTrue(self.m.tool('kokbar_watch', timeout_s=1)['structuredContent']['timeout'])
        self.assertTrue(self.m.tool('kokbar_watch', timeout_s='x')['isError'])

    def raw(self, msg):
        self.m.p.stdin.write(json.dumps(msg, ensure_ascii=False) + '\n')
        self.m.p.stdin.flush()

    def test_watch_cancel(self):
        """취소된 kokbar_watch (claude 1.0.39 게이트 1차) — 기다리는 동안 notifications/cancelled 가 오면 읽음 없이 끝나고(답 없음), 다음 watch 가 그 뒤 온 문의를 받는다"""
        import time as T
        self.m.tool('kokbar_watch', timeout_s=2, window_ms=0)   # 씨앗의 처리 전 문의를 먼저 비운다
        self.raw({'jsonrpc': '2.0', 'id': 101, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 6, 'window_ms': 0}}})
        T.sleep(0.3)
        self.raw({'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 101, 'reason': 'user Esc'}})
        self.raw({'jsonrpc': '2.0', 'id': 102, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 5, 'window_ms': 0}}})
        T.sleep(0.6)
        with open(self.d / 'asks.md', 'a', encoding='utf-8') as f:
            f.write('\n- [ ] 2026-11-26 10:00 · dddddddd0001\n    요청: 취소 뒤 온 문의\n')
        r = json.loads(self.m.p.stdout.readline())
        self.assertEqual(r['id'], 102, '취소된 101 에는 답하지 않는다')
        self.assertEqual([x['id'] for x in r['result']['structuredContent']['items']], ['dddddddd0001'])
        # 이미 취소된 요청이 나중에 차례가 와도 돌지 않는다 — 다음 응답은 ping 의 것
        self.raw({'jsonrpc': '2.0', 'id': 103, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 3, 'window_ms': 0}}})
        self.raw({'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 103}})
        self.raw({'jsonrpc': '2.0', 'id': 104, 'method': 'ping'})
        t0 = T.time()
        r = json.loads(self.m.p.stdout.readline())
        self.assertEqual(r['id'], 104)
        self.assertLess(T.time() - t0, 2.5)

    def test_watch_cancel_keeps_unread(self):
        """취소가 모으기 창 안에 와도 읽음을 남기지 않는다 — 다음 watch 가 같은 문의를 받는다"""
        import time as T
        self.m.tool('kokbar_watch', timeout_s=2, window_ms=0)
        with open(self.d / 'asks.md', 'a', encoding='utf-8') as f:
            f.write('\n- [ ] 2026-11-26 10:00 · dddddddd0002\n    요청: 창 안에서 취소\n')
        self.raw({'jsonrpc': '2.0', 'id': 201, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 5, 'window_ms': 3000}}})
        T.sleep(0.8)
        self.raw({'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 201}})
        T.sleep(0.5)
        self.assertFalse(R.read_marks(str(self.d)).get('dddddddd0002'), '취소된 watch 는 읽음을 남기지 않는다')
        r = self.m.tool('kokbar_watch', timeout_s=3, window_ms=0)
        self.assertEqual([x['id'] for x in r['structuredContent']['items']], ['dddddddd0002'])

    def test_reply_question_with_image(self):
        """질문 + 사진 (claude 1.0.39 게이트 1차 5) — 사진 줄과 「asks.md 에 결과 줄」 안내가 둘 다"""
        a = self.tmp.path / 'q.png'
        a.write_bytes(b'\x89PNG\r\n\x1a\n' + b'x' * 20)
        r = self.m.tool('kokbar_reply', id='aaaaaaaaaaa1', kind='질문', text='어느 쪽으로 할까요?', images=[str(a)])
        self.assertFalse(r.get('isError'), r)
        t = r['content'][0]['text']
        self.assertIn('사진 ', t)
        self.assertIn('asks.md 에 결과 줄 (답을 기다림)', t)

    def _inproc(self, d, patch=None):
        """같은 프로세스에서 serve() — stdin · stdout 은 파이프. patch 는 (이름, 함수)로 records 를 잠깐 바꾼다"""
        import os as _os
        import threading
        from kokbar_server import mcp as M
        ri, wi = _os.pipe()
        ro, wo = _os.pipe()
        fin, fout = _os.fdopen(ri, 'r', encoding='utf-8'), _os.fdopen(wo, 'w', encoding='utf-8')
        tin, tout = _os.fdopen(wi, 'w', encoding='utf-8'), _os.fdopen(ro, 'r', encoding='utf-8')
        th = threading.Thread(target=M.serve, args=(str(d),), kwargs={'stdin': fin, 'stdout': fout}, daemon=True)
        th.start()

        def send(m):
            tin.write(json.dumps(m, ensure_ascii=False) + '\n')
            tin.flush()
        return send, tin, tout, th

    def test_watch_cancel_during_save(self):
        """읽음 저장 중에 취소 (codex 1.0.39 게이트 2차) — 저장 뒤에도 취소를 다시 보고 읽음을 되돌린다 · 답 없음 · 다음 watch 가 받는다"""
        import threading
        import time as T
        from kokbar_server import mcp as M
        d = self.tmp.path / 'save'
        S.seed(d, asks='', notes=[])
        entered, release = threading.Event(), threading.Event()
        orig = M.records.mark_read
        state = {'first': True}

        def slow(folder, ids, now=None, **kw):   # mark_read 는 hold= 도 받는다 (1.0.39 게이트 3차)
            if state['first']:
                state['first'] = False
                entered.set()
                release.wait(5)
            return orig(folder, ids, now, **kw)
        M.records.mark_read = slow
        try:
            send, tin, tout, th = self._inproc(d)
            with open(d / 'asks.md', 'a', encoding='utf-8') as f:
                f.write('\n- [ ] 2026-11-26 10:00 · eeeeeeee0001\n    요청: 저장 중 취소\n')
            send({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 5, 'window_ms': 0}}})
            self.assertTrue(entered.wait(5))
            send({'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 1}})
            T.sleep(0.3)
            release.set()
            send({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 3, 'window_ms': 0}}})
            r = json.loads(tout.readline())
            self.assertEqual(r['id'], 2, '취소된 1 에는 답하지 않는다')
            self.assertEqual([x['id'] for x in r['result']['structuredContent']['items']], ['eeeeeeee0001'])
            tin.close()
            th.join(5)
        finally:
            M.records.mark_read = orig

    def test_watch_eof(self):
        """stdin 이 닫힌 뒤(클라이언트 종료) 돌던 watch 는 바로 끝나고 읽음을 남기지 않는다 (claude 1.0.39 게이트 2차)"""
        import time as T
        d = self.tmp.path / 'eof'
        S.seed(d, asks='', notes=[])
        send, tin, tout, th = self._inproc(d)
        send({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 6, 'window_ms': 0}}})
        T.sleep(0.3)
        t0 = T.time()
        tin.close()
        with open(d / 'asks.md', 'a', encoding='utf-8') as f:
            f.write('\n- [ ] 2026-11-26 10:00 · eeeeeeee0002\n    요청: 닫힌 뒤 온 문의\n')
        th.join(8)
        self.assertFalse(th.is_alive())
        self.assertLess(T.time() - t0, 3, '닫히면 바로 끝난다')
        self.assertFalse(R.read_marks(str(d)).get('eeeeeeee0002'), '닫힌 뒤 온 문의를 읽음으로 남기지 않는다')

    def test_eof_after_request_still_answers(self):
        """요청을 보내고 바로 stdin 을 닫아도(echo … | kokbar mcp) 그 요청은 답한다"""
        d = self.tmp.path / 'eof2'
        S.seed(d)
        send, tin, tout, th = self._inproc(d)
        send({'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call', 'params': {'name': 'kokbar_pending', 'arguments': {}}})
        tin.close()
        r = json.loads(tout.readline())
        self.assertEqual(r['id'], 7)
        self.assertFalse(r['result'].get('isError'))
        th.join(5)

    def test_unmark_keeps_others_read(self):
        """watch A 가 읽음 저장 → 그사이 B 가 같은 문의를 읽음(mark_read) → A 취소 → 읽음은 남는다 (codex 1.0.39 게이트 3차)"""
        import threading
        import time as T
        from kokbar_server import mcp as M
        d = self.tmp.path / 'keep'
        S.seed(d, asks='', notes=[])
        entered, release = threading.Event(), threading.Event()
        orig = M.records.mark_read
        state = {'first': True}

        def slow(folder, ids, now=None, **kw):
            r = orig(folder, ids, now, **kw)
            if state['first']:
                state['first'] = False
                entered.set()
                release.wait(5)
            return r
        M.records.mark_read = slow
        try:
            send, tin, tout, th = self._inproc(d)
            with open(d / 'asks.md', 'a', encoding='utf-8') as f:
                f.write('\n- [ ] 2026-11-26 10:00 · eeeeeeee0003\n    요청: 남도 읽음\n')
            send({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {'timeout_s': 5, 'window_ms': 0}}})
            self.assertTrue(entered.wait(5))
            orig(str(d), ['eeeeeeee0003'])   # B (다른 세션 · kokbar read)
            send({'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 1}})
            T.sleep(0.3)
            release.set()
            send({'jsonrpc': '2.0', 'id': 2, 'method': 'ping'})
            r = json.loads(tout.readline())
            self.assertEqual(r['id'], 2)
            self.assertTrue(R.read_marks(str(d)).get('eeeeeeee0003'), 'B 가 읽은 것은 A 취소가 지우지 않는다')
            tin.close()
            th.join(5)
        finally:
            M.records.mark_read = orig
        # 남이 손대지 않았으면 전처럼 되돌린다
        R.mark_read(str(d), ['x1'], '2026-11-26 10:00:00', hold=True)
        self.assertEqual(R.unmark_read(str(d), {'x1': '2026-11-26 10:00:00'}), ['x1'])
        self.assertFalse(R.read_marks(str(d)).get('x1'))
        # 이미 읽음이던 것 · 값이 다른 것은 손대지 않는다
        R.mark_read(str(d), ['x2'], '2026-11-26 09:00:00')
        self.assertEqual(R.mark_read(str(d), ['x2'], '2026-11-26 10:00:00', hold=True), [])
        self.assertEqual(R.unmark_read(str(d), {'x2': '2026-11-26 10:00:00'}), [])
        self.assertTrue(R.read_marks(str(d)).get('x2'))

    def test_watch_after_eof_answers(self):
        """stdin 이 이미 닫힌 뒤 차례가 온 watch(printf watch | kokbar mcp) — 기다리지 않고 바로 답 한 줄, 읽음은 남기지 않는다 (사내 LLM 1.0.39 게이트 3차)"""
        d = self.tmp.path / 'pipe'
        S.seed(d, asks='', notes=[])
        msg = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'kokbar_watch', 'arguments': {}}}) + '\n'
        import time as T
        t0 = T.time()
        p = subprocess.run([sys.executable, '-B', '-m', 'kokbar_server', 'mcp', '--dir', str(d)], cwd=str(S.SERVER), input=msg,
                           capture_output=True, text=True, encoding='utf-8', timeout=20)
        lines = [l for l in p.stdout.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, p.stdout + p.stderr)
        r = json.loads(lines[0])
        self.assertEqual(r['id'], 1)
        self.assertTrue(r['result']['structuredContent']['timeout'])
        self.assertLess(T.time() - t0, 10)
        # 안 읽은 문의가 있으면 돌려주되 읽음은 남기지 않는다
        with open(d / 'asks.md', 'a', encoding='utf-8') as f:
            f.write('\n- [ ] 2026-11-26 10:00 · eeeeeeee0004\n    요청: 파이프로 본 문의\n')
        p = subprocess.run([sys.executable, '-B', '-m', 'kokbar_server', 'mcp', '--dir', str(d)], cwd=str(S.SERVER), input=msg,
                           capture_output=True, text=True, encoding='utf-8', timeout=20)
        r = json.loads([l for l in p.stdout.splitlines() if l.strip()][0])
        self.assertEqual([x['id'] for x in r['result']['structuredContent']['items']], ['eeeeeeee0004'])
        self.assertFalse(R.read_marks(str(d)).get('eeeeeeee0004'), '받을 사람이 없을 수 있다 — 읽음 안 남김')

    def test_reply_skip_and_images(self):
        """kokbar_reply — 안 함(1.0.39) · images(전 · 후)"""
        a, b = self.tmp.path / 'a.png', self.tmp.path / 'b.jpg'
        a.write_bytes(b'\x89PNG\r\n\x1a\n' + b'x' * 20)
        b.write_bytes(b'\xff\xd8\xff\xe0' + b'y' * 20)
        r = self.m.tool('kokbar_reply', id='aaaaaaaaaaa3', kind='안 함', text='운영 데이터라 안 한다')
        self.assertFalse(r.get('isError'), r)
        md = (self.d / 'asks.md').read_text(encoding='utf-8')
        self.assertIn('- [x] 2026-09-30 08:00 · aaaaaaaaaaa3', md)
        self.assertIn('결과: 안 함: 운영 데이터라 안 한다', md)
        r = self.m.tool('kokbar_reply', id='aaaaaaaaaaa1', kind='진행', text='고친 전 · 후', images=[{'path': str(a), 'tag': '전'}, f'후={b}'])
        self.assertFalse(r.get('isError'), r)
        row = R.read_note_rows(str(self.d))[-1]
        self.assertEqual([i.get('tag') for i in row['images']], ['전', '후'])
        for i in row['images']:
            self.assertTrue((self.d / 'asks' / i['name']).is_file())
            self.assertRegex(i['name'], r'^say-\d{8}-\d{6}-[0-9a-f]{12}-\d\.(png|jpg)$')
        bad = self.m.tool('kokbar_reply', id='aaaaaaaaaaa1', kind='진행', text='x', images=[str(self.tmp.path / 'none.png')])
        self.assertTrue(bad['isError'])
        self.assertTrue(self.m.tool('kokbar_reply', id='aaaaaaaaaaa1', kind='진행', text='x', images=[{'nope': 1}])['isError'])
        self.assertTrue(self.m.tool('kokbar_reply', id='aaaaaaaaaaa1', kind='진행', text='x', images=[str(a)] * 5)['isError'])
        self.assertEqual(len(R.read_note_rows(str(self.d))), 4, '실패한 답은 남기지 않는다')

    def test_needs_dir(self):
        r = subprocess.run([sys.executable, '-B', '-m', 'kokbar_server', 'mcp'], cwd=str(S.SERVER),
                           capture_output=True, text=True, timeout=20)
        self.assertNotEqual(r.returncode, 0)


class PromptHook(unittest.TestCase):
    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'main'
        S.seed(self.d)
        R.mark_read(str(self.d), ['aaaaaaaaaaa1'])

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, *args, env=None, session='s1'):
        return subprocess.run([sys.executable, '-B', str(HOOK), *args], input=json.dumps({'prompt': 'hi', 'session_id': session}),
                              capture_output=True, text=True, timeout=20, env=env)

    def told(self, r):
        return json.loads(r.stdout)['hookSpecificOutput']['additionalContext'] if r.stdout else ''

    def test_tells_once(self):
        r = self.hook('--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)['hookSpecificOutput']
        self.assertEqual(out['hookEventName'], 'UserPromptSubmit')
        ctx = out['additionalContext']
        self.assertIn('aaaaaaaaaaa3', ctx)
        self.assertNotIn('aaaaaaaaaaa1', ctx)   # 이미 가져간 것
        self.assertNotIn('aaaaaaaaaaa2', ctx)   # 처리한 것
        self.assertIn('kokbar_get', ctx.splitlines()[-1])
        r = self.hook('--dir', str(self.d))
        self.assertEqual((r.returncode, r.stdout), (0, ''))   # 두 번째엔 같은 id 안 나옴

    def test_retells_when_left_untouched(self):
        # 1.0.30 — 다른 일 중에 알린 문의를 세션이 안 가져가면 3 프롬프트 뒤 다시 알린다 (kokbar-lab 2026-11-23)
        self.assertIn('aaaaaaaaaaa3', self.told(self.hook('--dir', str(self.d))))
        self.assertEqual(self.told(self.hook('--dir', str(self.d))), '')
        self.assertEqual(self.told(self.hook('--dir', str(self.d))), '')
        self.assertIn('aaaaaaaaaaa3', self.told(self.hook('--dir', str(self.d))))   # 세 번째 프롬프트에서 다시
        self.assertEqual(self.told(self.hook('--dir', str(self.d))), '')

    def test_retell_stops_once_taken(self):
        self.hook('--dir', str(self.d))
        R.mark_read(str(self.d), ['aaaaaaaaaaa3'])
        for _ in range(4):
            self.assertEqual(self.told(self.hook('--dir', str(self.d))), '')

    def test_new_session_is_told_again(self):
        self.assertIn('aaaaaaaaaaa3', self.told(self.hook('--dir', str(self.d), session='s1')))
        self.assertIn('aaaaaaaaaaa3', self.told(self.hook('--dir', str(self.d), session='s2')))
        self.assertEqual(self.told(self.hook('--dir', str(self.d), session='s1')), '')

    def test_untold_first_no_starvation(self):
        # codex 1.0.30 — 다시 알릴 것이 MAX 를 채워도 아직 한 번도 안 알린 문의가 먼저
        row = lambda i: f"- [ ] 2026-11-23 10:{i:02d} · bbbbbbbbbb{i:02d}\n    화면: x\n    요청: 일 {i}\n\n"
        S.seed(self.d, '# 콕바 문의\n\n' + ''.join(row(i) for i in range(6)), [])
        ids = lambda r: {l.split(' · ')[0][2:] for l in self.told(r).splitlines() if l.startswith('- ')}
        six = {f'bbbbbbbbbb{i:02d}' for i in range(6)}
        first = ids(self.hook('--dir', str(self.d)))
        self.assertEqual(len(first), 5)
        self.assertEqual(ids(self.hook('--dir', str(self.d))), six - first)
        self.assertEqual(ids(self.hook('--dir', str(self.d))), set())
        old = lambda i: row(i).replace('2026-11-23 10:', '2026-11-22 09:')   # 목록 뒤쪽(오래된 쪽)에 오는 새 문의
        S.seed(self.d, '# 콕바 문의\n\n' + ''.join(old(i) for i in range(6, 11)) + ''.join(row(i) for i in range(6)), None)   # 파일 앞 = 기록 목록 뒤
        self.assertEqual(ids(self.hook('--dir', str(self.d))), {f'bbbbbbbbbb{i:02d}' for i in range(6, 11)})

    def test_old_told_list_still_read(self):
        (self.d / '.hook-told.json').write_text('["aaaaaaaaaaa3"]', encoding='utf-8')   # 1.0.29 꼴
        self.assertEqual(self.told(self.hook('--dir', str(self.d), session='')), '')

    def test_quiet_on_trouble(self):
        r = self.hook('--dir', str(self.tmp.path / 'none'))
        self.assertEqual((r.returncode, r.stdout), (0, ''))
        import os
        env = {k: v for k, v in os.environ.items() if k != 'KOKBAR_DIR'}   # 진짜 기록 폴더를 건드리지 않게
        r = self.hook(env=env)
        self.assertEqual((r.returncode, r.stdout), (0, ''))


if __name__ == '__main__':
    unittest.main()
