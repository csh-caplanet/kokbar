"""HTTP 허브 — Host · Origin · 토큰 거부, SSE 재생(Last-Event-ID), long-poll, 세션 줄 스트림, claim 409, 옛 주소, ETag."""
import base64
import io
import json
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from support import EVIL, ORIGIN, HubCase

PNG = 'data:image/png;base64,' + base64.b64encode(
    bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010806000000'
                  '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082')).decode()


class SecurityTest(HubCase):
    def test_host_rejected(self):
        st, _, data = self.req('GET', '/__hub/ping', host='evil.example:80')
        self.assertEqual((st, data['reason']), (403, 'host'))
        st, _, _ = self.req('GET', '/__hub/ping')
        self.assertEqual(st, 200)

    def test_origin_rules_on_read(self):
        self.post_ask()
        st, _, d = self.req('GET', '/__hub/asks', origin=EVIL)
        self.assertEqual((st, d['reason']), (403, 'origin'))
        st, _, _ = self.req('GET', '/__hub/asks')                      # 출처도 토큰도 없다
        self.assertEqual(st, 403)
        st, r, d = self.req('GET', '/__hub/asks', origin=ORIGIN)
        self.assertEqual((st, d['total']), (200, 1))
        self.assertEqual(r.getheader('Access-Control-Allow-Origin'), ORIGIN)
        st, _, d = self.req('GET', '/__hub/asks', origin=EVIL, token=True)   # 토큰이 있어도 낯선 출처면 거부
        self.assertEqual(st, 403)
        st, _, _ = self.req('GET', '/history', origin=EVIL)
        self.assertEqual(st, 403)
        st, _, _ = self.req('POST', '/__hub/asks', {'text': 'x'}, origin=EVIL)
        self.assertEqual(st, 403)

    def test_token_rules(self):
        aid = self.post_ask()['id']
        st, _, d = self.req('POST', f'/__hub/asks/{aid}/claim', {'as': 'claude'}, origin=ORIGIN)   # 브라우저는 claim 못 한다
        self.assertEqual((st, d['reason']), (401, 'token'))
        st, _, _ = self.req('POST', f'/__hub/asks/{aid}/claim', {'as': 'claude'}, token='wrong-token')
        self.assertEqual(st, 401)
        st, _, _ = self.req('GET', '/__hub/session/wait?as=x&timeout=0')
        self.assertEqual(st, 401)
        st, _, _ = self.req('POST', f'/__hub/asks/{aid}/claim', {'as': 'claude'}, token=True)
        self.assertEqual(st, 200)
        self.assertEqual(oct(Path(self.cfg.token_path).stat().st_mode & 0o777), '0o600')

    def test_preflight(self):
        st, r, _ = self.req('OPTIONS', '/__hub/asks', origin=ORIGIN, headers={'Access-Control-Request-Method': 'POST'})
        self.assertEqual((st, r.getheader('Access-Control-Allow-Origin')), (204, ORIGIN))
        st, _, _ = self.req('OPTIONS', '/__hub/asks', origin=EVIL)
        self.assertEqual(st, 403)


class AskTest(HubCase):
    def test_kind_image_and_claim_409(self):
        d = self.post_ask('요청: 이 칸 뜻 설명해줘', images=[PNG])
        self.assertEqual(d['kind'], '답변')                       # 서버가 판정
        a = self.hub.store.get_ask(d['id'])
        self.assertIn('종류: 답변', a['text'])
        self.assertEqual(len(a['images']), 1)
        self.assertTrue(Path(a['images'][0]['path']).is_file())
        self.assertIn('/shots/', a['images'][0]['path'])
        st, _, _ = self.req('POST', f'/__hub/asks/{d["id"]}/claim', {'as': 'claude'}, token=True)
        self.assertEqual(st, 200)
        st, _, body = self.req('POST', f'/__hub/asks/{d["id"]}/claim', {'as': 'codex'}, token=True)
        self.assertEqual((st, body['by']), (409, 'claude'))
        st, _, _ = self.req('POST', '/__hub/asks/nope/claim', {'as': 'codex'}, token=True)
        self.assertEqual(st, 404)

    def test_bad_input(self):
        for body, reason in (({'text': ''}, 'empty'), ({'text': 'x', 'images': ['http://x']}, 'images')):
            st, _, d = self.req('POST', '/__hub/asks', body, origin=ORIGIN)
            self.assertEqual((st, d['reason']), (400, reason))
        st, _, d = self.req('POST', '/__hub/asks', b'{not json', origin=ORIGIN)
        self.assertEqual((st, d['reason']), (400, 'json'))

    def test_reply_done_and_notes(self):
        aid = self.post_ask()['id']
        st, _, d = self.req('POST', '/__hub/replies', {'text': '고쳤다', 'ask': aid, 'kind': '완료', 'as': 'claude'}, token=True)
        self.assertEqual(st, 200, d)
        a = self.hub.store.get_ask(aid)
        self.assertEqual((a['status'], a['result']), ('done', '고쳤다'))
        st, _, d = self.req('GET', '/__hub/replies', origin=ORIGIN)
        self.assertEqual([n['text'] for n in d['notes']], ['고쳤다'])
        st, _, d = self.req('POST', '/__hub/replies', {'text': 'x', 'kind': '엉뚱'}, token=True)
        self.assertEqual(st, 400)

    def test_legacy_routes(self):
        st, _, d = self.req('GET', '/ping')
        self.assertEqual((st, d['v'], d['tool'], d['project']), (200, 1, 'kokbar', 'test'))
        st, _, d = self.req('POST', '/ask', {'text': '요청: 옛 막대에서 보냄', 'url': 'u'}, origin=ORIGIN)
        self.assertEqual((st, d['ok']), (200, True))
        st, _, d = self.req('GET', '/history?limit=5', origin=ORIGIN)
        self.assertEqual((d['total'], d['items'][0]['request']), (1, '옛 막대에서 보냄'))
        self.assertIn('요청', d['kinds'])

    def test_etag_304(self):
        st, r, _ = self.req('GET', '/kokbar.js')
        self.assertEqual(st, 200)
        tag = r.getheader('ETag')
        st, _, _ = self.req('GET', '/kokbar.js', headers={'If-None-Match': tag})
        self.assertEqual(st, 304)
        self.post_ask()
        st, r, _ = self.req('GET', '/__hub/asks', origin=ORIGIN)
        tag = r.getheader('ETag')
        st, _, _ = self.req('GET', '/__hub/asks', origin=ORIGIN, headers={'If-None-Match': tag})
        self.assertEqual(st, 304)
        self.post_ask()                                            # 바뀌면 새 ETag
        st, _, _ = self.req('GET', '/__hub/asks', origin=ORIGIN, headers={'If-None-Match': tag})
        self.assertEqual(st, 200)


class PushTest(HubCase):
    def _sse_events(self, headers, want, timeout=5):
        c = self.conn(timeout=timeout)
        c.request('GET', '/__hub/events' + headers.pop('_q', ''), headers=dict({'Host': f'127.0.0.1:{self.port}', 'Origin': ORIGIN}, **headers))
        r = c.getresponse()
        self.assertEqual(r.getheader('Content-Type').split(';')[0], 'text/event-stream')
        got, cur = [], {}
        end = time.monotonic() + timeout
        while len(got) < want and time.monotonic() < end:
            line = r.fp.readline().decode().rstrip('\n')
            if line.startswith('id: '):
                cur['id'] = int(line[4:])
            elif line.startswith('data: '):
                cur['data'] = json.loads(line[6:])
            elif line == '' and 'data' in cur:
                got.append(cur)
                cur = {}
        c.close()
        return got

    def test_sse_replay_from_last_event_id(self):
        for i in range(3):
            self.post_ask(f'요청: {i}번 고쳐줘')
        got = self._sse_events({'Last-Event-ID': '1'}, want=2)
        self.assertEqual([g['id'] for g in got], [2, 3])
        self.assertEqual(got[0]['data']['type'], 'ask.created')
        got = self._sse_events({'_q': '?since=2'}, want=1)
        self.assertEqual([g['id'] for g in got], [3])

    def test_sse_live_and_ping(self):
        threading.Timer(0.3, lambda: self.req('POST', '/__hub/replies', {'text': '보는 중', 'kind': '진행'}, token=True)).start()
        got = self._sse_events({'_q': f'?since={self.hub.bus.seq}'}, want=1)
        self.assertEqual(got[0]['data']['type'], 'reply')

    def test_longpoll_wakes_up(self):
        st, _, d = self.req('GET', '/__hub/events/poll', origin=ORIGIN)
        since = d['seq']
        threading.Timer(0.3, self.post_ask).start()
        t0 = time.monotonic()
        st, _, d = self.req('GET', f'/__hub/events/poll?since={since}&wait=10', origin=ORIGIN)
        self.assertLess(time.monotonic() - t0, 5)
        self.assertEqual([e['type'] for e in d['events']], ['ask.created'])
        st, _, d = self.req('GET', f'/__hub/events/poll?since={d["seq"]}&wait=1', origin=ORIGIN)
        self.assertEqual(d['events'], [])

    def test_session_stream_pending_first(self):
        a1 = self.post_ask('요청: 첫째 고쳐줘')['id']
        a2 = self.post_ask('요청: 둘째 고쳐줘')['id']
        self.hub.store.claim(a2, 'codex')                    # 남이 가져간 것은 안 준다
        c = self.conn(timeout=10)
        c.request('GET', '/__hub/session/stream?as=claude&max=3', headers={'Host': f'127.0.0.1:{self.port}', 'X-Devtools-Token': self.token})
        r = c.getresponse()
        lines = [r.fp.readline().decode().rstrip('\n')]
        threading.Timer(0.2, lambda: self.post_ask('요청: 셋째 고쳐줘')).start()
        while not lines[-1].startswith('END'):
            lines.append(r.fp.readline().decode().rstrip('\n'))
        c.close()
        self.assertTrue(lines[0].startswith('ASK '))
        self.assertEqual(json.loads(lines[0][4:])['id'], a1)
        self.assertEqual(json.loads(lines[1][4:])['text'].splitlines()[-1], '요청: 셋째 고쳐줘')
        self.assertEqual(lines[2], 'END max')
        self.assertEqual(len(lines), 3)                      # ping 같은 다른 줄이 없다

    def test_session_wait_claim(self):
        aid = self.post_ask()['id']
        st, _, d = self.req('GET', '/__hub/session/wait?as=codex&timeout=1&claim=1', token=True)
        self.assertEqual(d['ask']['id'], aid)
        self.assertEqual(self.hub.store.get_ask(aid)['claimed_by'], 'codex')
        st, _, d = self.req('GET', '/__hub/session/wait?as=claude&timeout=1&claim=1', token=True)
        self.assertTrue(d['timeout'])


class CliTest(HubCase):
    def run_cli(self, *args):
        from devhub import cli
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(['--config', str(self.cfg.path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_cli_http_then_db_fallback(self):
        aid = self.post_ask()['id']
        code, out, _ = self.run_cli('claim', aid, '--as', 'claude')
        self.assertEqual(code, 0, out)
        code, _, err = self.run_cli('claim', aid, '--as', 'codex')
        self.assertEqual(code, 3, err)                         # 409 → 종료 코드 3
        code, out, _ = self.run_cli('say', '보는 중', '--ask', aid)
        self.assertEqual(code, 0)
        self.hub.stop()                                        # 허브를 끄면 DB 직접으로 내려간다
        self.hub.stop = lambda: None
        code, out, err = self.run_cli('done', aid, '--result', '끝냄')
        self.assertEqual(code, 0, err)
        self.assertIn('DB 직접', err)
        code, out, err = self.run_cli('wait', '--as', 'codex', '--timeout', '1s')
        self.assertEqual((code, out.strip()), (1, 'TIMEOUT'))
        from devhub.store import open_store
        s = open_store(self.cfg)
        self.assertEqual(s.get_ask(aid)['status'], 'done')
        self.assertEqual(len(s.list_replies(ask=aid)), 1)


if __name__ == '__main__':
    unittest.main()
