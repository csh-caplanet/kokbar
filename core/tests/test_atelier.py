"""Atelier — 자료(카드 · 상태 · 제안 · seq) · 상태 POST · ETag · 프록시(nogo 403 · 되쓰기 · 출처) · 카드 한 장 이벤트 · 어댑터 적재 · kb 명령.

시험용 「앱」 은 이 파일이 8792~8799 안의 빈 포트에 잠깐 띄우는 작은 서버다(바깥 요청 없음). 고객 데이터는 쓰지 않는다.
"""
import io
import json
import os
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from support import EVIL, ORIGIN, HubCase, free_port, make_project

CARDS = {'at': '2026-09-30 10:00', 'verdict': 'NO-GO', 'menu': [],
         'cards': [{'id': 'c1', 'kind': 'real', 'cat': 'admin', 'group': '회원관리', 'sub': '회원', 'title': '버튼 색이 다르다', 'status': 'open'},
                   {'id': 'c2', 'kind': 'real', 'cat': 'front', 'group': '공개 화면', 'title': '글자가 잘린다', 'status': 'ask'},
                   {'id': 'c3', 'kind': 'harness', 'cat': 'tool', 'group': '테스트 도구', 'title': '장치 오류', 'status': 'harness'}]}
PROP = {'q': '어떻게 할까', 'note': '배경', 'options': [{'key': 'A', 'title': '고친다', 'body': '색을 맞춘다', 'rec': True},
                                                   {'key': 'B', 'title': '둔다', 'body': '그대로'}],
        'claude_pick': 'A', 'claude_why': '간단하다'}
ADAPTER = '''
from devhub.http import json_response
def register(app, cfg):
    app.route('GET', '/__x/hello', lambda req: json_response({'ok': True, 'project': cfg.project}), auth='origin')
    app.route('GET', '/shot/{path*}', lambda req: json_response({'path': req.params['path']}), auth='origin')
'''


class Upstream(BaseHTTPRequestHandler):
    """시험용 앱 — 받은 요청을 적어 두고, 자기 주소가 든 본문 · Location 을 돌려준다."""
    seen = []

    def log_message(self, *a):
        pass

    def _reply(self):
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n) if n else b''
        Upstream.seen.append({'method': self.command, 'path': self.path, 'headers': dict(self.headers), 'body': body})
        me = f'http://127.0.0.1:{self.server.server_address[1]}'
        if self.path.startswith('/redir'):
            self.send_response(302)
            self.send_header('Location', me + '/page?x=1')
            self.end_headers()
            return
        out = f'<a href="{me}/page">링크</a><script>var u="{me.replace("/", chr(92) + "/")}\\/api"</script>'.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Set-Cookie', 'a=1; Path=/')
        self.send_header('Set-Cookie', 'b=2; Path=/')
        self.send_header('Content-Length', str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    do_GET = do_POST = do_HEAD = _reply


class AtelierCase(HubCase):
    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.up = ThreadingHTTPServer(('127.0.0.1', free_port()), Upstream)
        threading.Thread(target=self.up.serve_forever, kwargs={'poll_interval': 0.1}, daemon=True).start()
        self.up_port = self.up.server_address[1]
        Upstream.seen = []
        port = free_port()
        dv = self.tmp / '.devtools'
        dv.mkdir(parents=True)
        self.src = dv / 'cards.json'
        self.src.write_text(json.dumps(CARDS, ensure_ascii=False), encoding='utf-8')
        (dv / 'adapters.py').write_text(ADAPTER, encoding='utf-8')
        self.cfg = make_project(self.tmp, port=port, extra=(
            '\n[atelier]\nenabled = true\nboard = "b1"\nsource = "cards.json"\n'
            f'proxy = "http://127.0.0.1:{self.up_port}"\nnogo = ["^/blocked/"]\nadapter = "adapters.py"\n'
            '[atelier.labels]\nadmin = "어드민"\n'))
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token
        self.me = f'http://127.0.0.1:{self.port}'

    def tearDown(self):
        self.hub.stop()
        self.up.shutdown()
        self.up.server_close()
        self._tmp.cleanup()

    def data(self, **kw):
        st, r, d = self.req('GET', '/__at/boards/b1/data', origin=ORIGIN, **kw)
        return st, r, d

    def state(self, card, state, origin=ORIGIN):
        return self.req('POST', f'/__at/boards/b1/cards/{card}/state', {'state': state, 'note': '시험'}, origin=origin)


class DataTest(AtelierCase):
    def test_data_shape_and_auth(self):
        st, _, d = self.data()
        self.assertEqual(st, 200)
        self.assertEqual([c['id'] for c in d['cards']], ['c1', 'c2', 'c3'])
        self.assertEqual((d['board'], d['project'], d['extra']['verdict']), ('b1', 'test', 'NO-GO'))
        self.assertNotIn('cards', d['extra'])
        self.assertEqual(d['seq'], self.hub.bus.seq)
        self.assertEqual(d['ui']['proxy'], f'http://127.0.0.1:{self.up_port}')
        self.assertEqual(d['ui']['labels'], {'admin': '어드민'})
        self.assertIn('확인대기', d['ui']['states'])
        self.assertEqual(d['nogo'], ['^/blocked/'])
        st, _, d = self.req('GET', '/__at/boards/nope/data', origin=ORIGIN)
        self.assertEqual((st, d['reason']), (404, 'board'))
        st, _, _ = self.req('GET', '/__at/boards/b1/data')                 # 출처도 토큰도 없다
        self.assertEqual(st, 403)
        st, _, _ = self.req('GET', '/__at/boards/b1/data', origin=EVIL)
        self.assertEqual(st, 403)
        st, _, _ = self.req('GET', '/__at/boards/b1/data', token=True)
        self.assertEqual(st, 200)

    def test_page_has_board(self):
        st, r, body = self.req('GET', '/')
        self.assertEqual(st, 200)
        self.assertIn(b'"b1"', body)
        self.assertNotIn(b'__AT_BOARD__', body)
        tag = r.getheader('ETag')
        st, _, _ = self.req('GET', '/', headers={'If-None-Match': tag})
        self.assertEqual(st, 304)
        st, r, _ = self.req('GET', '/favicon.svg')
        self.assertEqual((st, r.getheader('Content-Type')), (200, 'image/svg+xml'))

    def test_state_post(self):
        st, _, d = self.state('c1', '확인대기')
        self.assertEqual(st, 200, d)
        self.assertEqual((d['state']['state'], d['state']['by']), ('확인대기', '사람'))
        _, _, dd = self.data()
        self.assertEqual(dd['state']['c1']['state'], '확인대기')
        self.assertRegex(dd['state']['c1']['at'], r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$')   # 화면에는 로컬 시각
        self.assertEqual(self.state('c1', '엉뚱')[0], 400)
        self.assertEqual(self.state('zz', '완료')[0], 404)
        self.assertEqual(self.state('c1', '완료', origin=EVIL)[0], 403)
        # 2026-12-04 연동 계약(a2-link 「단위 사이에 생긴 계약」 W3 → W4): 토큰(콕바 hook)도 바꾼다 — by 는 본문 by(기본 kokbar), 사람이 아니다
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/state', {'state': '완료'}, token=True)
        self.assertEqual((st, d['state']['by']), (200, 'kokbar'))
        self.assertEqual(self.req('POST', '/__at/boards/b1/cards/c1/state', {'state': '완료'})[0], 403)   # 토큰 · 출처 없음

    def test_etag(self):
        st, r, _ = self.data()
        tag = r.getheader('ETag')
        st, _, _ = self.data(headers={'If-None-Match': tag})
        self.assertEqual(st, 304)
        self.state('c2', '처리중')
        st, r, _ = self.data(headers={'If-None-Match': tag})
        self.assertEqual(st, 200)
        self.assertNotEqual(r.getheader('ETag'), tag)

    def test_proposal_choose_vote_cancel(self):
        st, _, d = self.req('POST', '/__at/boards/b1/proposals', {'card': 'c1', 'proposal': PROP}, origin=ORIGIN)
        self.assertEqual(st, 401)                                            # 제안은 세션(토큰)만
        st, _, d = self.req('POST', '/__at/boards/b1/proposals', {'card': 'c1', 'proposal': PROP}, token=True)
        self.assertEqual(st, 200, d)
        st, _, d = self.req('POST', '/__at/boards/b1/proposals', {'card': 'c1', 'proposal': {'options': []}}, token=True)
        self.assertEqual(st, 400)
        st, _, d = self.req('POST', '/__at/boards/b1/votes', {'card': 'c1', 'votes': [{'who': 'Codex', 'pick': 'B', 'why': '덜 위험'}]}, token=True)
        self.assertEqual(st, 200, d)
        self.req('POST', '/__at/boards/b1/votes', {'card': 'c1', 'votes': [{'who': 'Codex', 'pick': 'A', 'why': '다시 보니'}]}, token=True)
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/choose', {'key': 'Z'}, origin=ORIGIN)
        self.assertEqual(st, 400)
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/choose', {'key': 'A'}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        _, _, dd = self.data()
        p = dd['props']['c1']
        self.assertEqual((p['chosen'], dd['state']['c1']['state']), ('A', '처리중'))
        self.assertEqual([(v['who'], v['pick']) for v in p['votes']], [('Claude', 'A'), ('Codex', 'A')])   # 같은 사람은 마지막 것만
        aid = self.post_ask('요청: [카드 c1] 고쳐줘')['id']
        st, _, d = self.req('POST', '/__at/boards/b1/cards/c1/cancel', {'ask': aid, 'no': 3}, origin=ORIGIN)
        self.assertEqual(st, 200, d)
        _, _, dd = self.data()
        self.assertIn(aid, dd['cancels'])
        self.assertEqual(self.hub.store.get_ask(aid)['status'], 'cancelled')


class EventTest(AtelierCase):
    def test_source_change_emits_one_card(self):
        since = self.hub.bus.seq
        d = json.loads(self.src.read_text(encoding='utf-8'))
        d['cards'][1]['title'] = '글자가 잘린다 (고침)'
        d['verdict'] = 'GO'
        self.src.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
        st = os.stat(self.src)
        os.utime(self.src, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
        t0 = time.monotonic()
        st, _, got = self.req('GET', f'/__hub/events/poll?since={since}&wait=10', origin=ORIGIN)   # 감시 스레드가 1초 안에 잡는다
        self.assertLess(time.monotonic() - t0, 5)
        evs = [e for e in got['events'] if e['type'] == 'card.data']
        self.assertEqual([e['ref_id'] for e in evs], ['c2'])
        self.assertEqual(evs[0]['data']['card']['title'], '글자가 잘린다 (고침)')
        _, _, dd = self.data()
        self.assertEqual(dd['extra']['verdict'], 'GO')                       # 카드 밖 칸도 새로

    def test_state_event_on_sse(self):
        since = self.hub.bus.seq
        threading.Timer(0.3, lambda: self.state('c3', '보류')).start()
        st, _, got = self.req('GET', f'/__hub/events/poll?since={since}&wait=10', origin=ORIGIN)
        self.assertEqual([(e['type'], e['ref_id'], e['board']) for e in got['events']], [('card.state', 'c3', 'b1')])


class ProxyTest(AtelierCase):
    def test_nogo_403_and_not_forwarded(self):
        st, _, body = self.req('GET', '/blocked/7')
        self.assertEqual(st, 403)
        self.assertIn('Atelier 가 막은 주소'.encode(), body)
        self.assertEqual(Upstream.seen, [])

    def test_rewrite_and_headers(self):
        st, r, body = self.req('GET', '/page?q=1', headers={'X-Devtools-Token': self.token, 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(st, 200)
        up = f'127.0.0.1:{self.up_port}'.encode()
        self.assertNotIn(up, body)                                          # 대상 주소는 지워 같은 출처로
        self.assertIn(b'href="/page"', body)
        self.assertIsNone(r.getheader('X-Frame-Options'))
        self.assertEqual(len([h for h in r.getheaders() if h[0].lower() == 'set-cookie']), 2)
        seen = Upstream.seen[-1]
        self.assertEqual((seen['path'], seen['headers']['Host']), ('/page?q=1', f'127.0.0.1:{self.up_port}'))
        self.assertNotIn('X-Devtools-Token', seen['headers'])               # 토큰은 앱에 넘기지 않는다
        st, r, _ = self.req('GET', '/redir')
        self.assertEqual((st, r.getheader('Location')), (302, '/page?x=1'))

    def test_origin_rules(self):
        st, _, _ = self.req('GET', '/page', headers={'Sec-Fetch-Site': 'cross-site'})
        self.assertEqual(st, 403)
        st, _, _ = self.req('POST', '/form', {'a': 1}, origin=EVIL)
        self.assertEqual(st, 403)
        st, _, _ = self.req('POST', '/form', {'a': 1})                      # 출처 없는 POST
        self.assertEqual(st, 403)
        n = len(Upstream.seen)
        st, _, _ = self.req('POST', '/form', {'a': 1}, origin=self.me)
        self.assertEqual(st, 200)
        self.assertEqual(Upstream.seen[n]['headers']['Origin'], f'http://127.0.0.1:{self.up_port}')
        st, _, d = self.req('GET', '/__nope', origin=ORIGIN)                # /__ 는 중계하지 않는다
        self.assertEqual((st, d['reason']), (404, 'no-route'))

    def test_proxy_must_be_local(self):
        from devhub import config
        from devhub.http import Hub
        cfg = config.load(explicit=self.cfg.path, overrides={'atelier': {'proxy': 'http://example.com'}})
        with self.assertRaises(RuntimeError):
            Hub(cfg, port=0, out=io.StringIO())


class AdapterTest(AtelierCase):
    def test_adapter_routes_and_features(self):
        st, _, d = self.req('GET', '/__x/hello', origin=ORIGIN)
        self.assertEqual((st, d['project']), (200, 'test'))
        st, _, d = self.req('GET', '/shot/lanes/A/x.png', origin=ORIGIN)   # {path*} 는 / 를 포함한다
        self.assertEqual(d['path'], 'lanes/A/x.png')
        _, _, dd = self.data()
        self.assertEqual(dd['ui']['features'], ['/__x/hello', '/shot/'])
        self.assertIn('adapters.py', self.hub.app.modules)


class CliTest(AtelierCase):
    def run_cli(self, *args):
        from devhub import cli
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(['--config', str(self.cfg.path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_propose_vote_import(self):
        pf = self.tmp / 'prop.json'
        pf.write_text(json.dumps({'c2': PROP}, ensure_ascii=False), encoding='utf-8')   # 묶음 파일에서 그 카드 것만
        code, out, err = self.run_cli('propose', 'c2', '--file', str(pf))
        self.assertEqual(code, 0, err)
        code, out, err = self.run_cli('vote', 'c2', '--claude', 'B: 되돌리기 쉽다')
        self.assertEqual(code, 0, err)
        p = self.hub.store.proposals('b1')['c2']
        self.assertEqual(p['options'][0]['key'], 'A')
        self.assertEqual([v['pick'] for v in p['votes'] if v['who'] == 'Claude'][-1], 'B')     # 제안의 claude_pick(A) 뒤에 단 의견이 마지막
        self.assertEqual(self.run_cli('vote', 'c9', '--claude', 'A: x')[0], 1)
        code, out, _ = self.run_cli('import')
        self.assertEqual((code, out.strip()), (0, '카드 3장 중 0장 바뀜 · 보드 b1'))
        self.hub.stop()                                                     # 허브가 꺼지면 DB 직접
        self.hub.stop = lambda: None
        d = json.loads(self.src.read_text(encoding='utf-8'))
        d['cards'].append({'id': 'c4', 'title': '새 카드'})
        self.src.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
        code, out, err = self.run_cli('import')
        self.assertEqual((code, out.strip()), (0, '카드 4장 중 1장 바뀜 · 보드 b1'), err)
        self.assertIn('DB 직접', err)

    def test_codex_vote_parse(self):
        import importlib.util
        from devhub.config import FORGE_ROOT
        spec = importlib.util.spec_from_file_location('atelier_vote_t', FORGE_ROOT / 'atelier' / 'vote.py')
        vote = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vote)
        calls = []

        class R:
            stdout = 'thinking…\ncodex\n{"pick":"B","why":"덜 위험하다"}\n'

        def fake(cmd, **kw):
            calls.append((cmd, kw))
            return R()
        v = vote.ask_codex(PROP, 'test', cwd='/tmp', run=fake)
        self.assertEqual((v['who'], v['pick'], v['why']), ('Codex', 'B', '덜 위험하다'))
        cmd, kw = calls[0]
        self.assertEqual(cmd[:4], ['codex', 'exec', '-s', 'read-only'])   # 2026-12-04 X8: 프로필 고정(-p test) 없음 — 설정 codex_profile 로만
        self.assertIs(kw['stdin'], vote.subprocess.DEVNULL)
        self.assertEqual(vote.claude('A: 간단'), {'who': 'Claude', 'pick': 'A', 'why': '간단'})


if __name__ == '__main__':
    unittest.main()
