"""Atelier v1 (atelier/v1.py) — 콕바 프로토콜 v1 일부를 Atelier 쪽 저장소로 (a2-link.md 결정 2).

주소는 허브 포크의 옛 /ping · /ask · /history 와 겹치지 않게 `/__at/v1/…` 아래에 둔다. 막대(1.0 vendor)는 askUrl = <Atelier>/__at/v1.
콕바 연동은 끈 채(`[atelier.link] kokbar = "off"`) — 모드 (b) Atelier 만.
"""
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path

from support import EVIL, ORIGIN, HubCase, free_port, make_project

PNG = base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'0' * 32).decode()


def atelier_extra(kokbar='off', auto_cards='inbox'):
    return (f'\n[atelier]\nenabled = true\nboard = "b1"\n\n[atelier.link]\nkokbar = "{kokbar}"\nauto_cards = "{auto_cards}"\n')


class V1Case(HubCase):
    link_mode = 'off'

    def setUp(self):
        from devhub.http import Hub
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        port = free_port()
        self.cfg = make_project(self.tmp, self.backend, port=port, extra=atelier_extra(self.link_mode))
        self.out = io.StringIO()
        self.hub = Hub(self.cfg, port=port, out=self.out).start()
        self.port = self.hub.port
        self.token = self.hub.app.token

    def ask(self, text='요청: 버튼 색 바꿔줘', origin=ORIGIN, **kw):
        body = dict({'text': '[로컬 화면 문의]\n화면: Atelier\n주소: http://127.0.0.1:8799/\n' + text, 'url': 'http://127.0.0.1:8799/'}, **kw)
        return self.req('POST', '/__at/v1/ask', body, origin=origin)


class V1Test(V1Case):
    def test_ping_v1_and_discovery(self):
        st, r, d = self.req('GET', '/__at/v1/ping?n=abc123')
        self.assertEqual(st, 200)
        self.assertEqual(d['tool'], 'atelier')
        self.assertEqual(d['kokbar_compat'], 1)
        self.assertEqual(d['v'], 1)
        self.assertEqual(d['project'], 'test')
        self.assertEqual(d['n'], 'abc123')
        self.assertTrue(d['ok'])
        self.assertIn('server', d)
        self.assertEqual(r.getheader('X-Kokbar-Project'), 'test')
        st, _, d = self.req('GET', '/__at/v1/ping?n=bad!')        # 꼴이 틀린 n 은 되돌리지 않는다
        self.assertNotIn('n', d)
        st, _, d = self.req('GET', '/__at/ping')
        self.assertEqual(st, 200)
        self.assertEqual((d['tool'], d['link'], d['board'], d['project']), ('atelier', 1, 'b1', 'test'))
        self.assertEqual(d['nonce'], self.hub.app.nonce)
        self.assertEqual(d['kokbar']['state'], 'off')
        for k in ('version', 'port'):
            self.assertIn(k, d['kokbar'])
        # 허브 옛 /ping 은 그대로 (role atelier-hub) — 겹치지 않는다
        st, _, d = self.req('GET', '/ping')
        self.assertEqual((d['tool'], d.get('role')), ('kokbar', 'atelier-hub'))
        # 실행 파일 caps 에 v1 이 실린다
        self.assertTrue({'ask', 'history', 'notes'} <= set(self.hub.app.caps))

    def test_ask_cid_once(self):
        st, _, d = self.ask(cid='c0123456789abcdef')
        self.assertEqual(st, 200, d)
        aid = d['id']
        self.assertFalse(d.get('dup'))
        st, _, d2 = self.ask(cid='c0123456789abcdef')
        self.assertEqual(st, 200)
        self.assertEqual((d2['id'], d2.get('dup')), (aid, True))
        self.assertEqual(len(self.hub.store.list_asks()), 1)
        a = self.hub.store.get_ask(aid)
        self.assertEqual(a['source'], 'atelier')
        self.assertEqual(a['board'], 'b1')
        # cid 없이 두 번 = 두 건
        self.ask()
        self.ask()
        self.assertEqual(len(self.hub.store.list_asks()), 3)
        # 연동이 꺼졌으면 대기열에 안 쌓는다
        self.assertEqual(self.hub.store.outbox_count(), 0)

    def test_ask_rejects(self):
        self.assertEqual(self.req('POST', '/__at/v1/ask', {'text': ''}, origin=ORIGIN)[0], 400)
        self.assertEqual(self.req('POST', '/__at/v1/ask', {'text': 'x', 'images': ['nope']}, origin=ORIGIN)[0], 400)
        self.assertEqual(self.req('POST', '/__at/v1/ask', b'[1]', origin=ORIGIN)[0], 400)
        self.assertEqual(self.ask(origin=EVIL)[0], 403)
        self.assertEqual(self.ask(origin=None)[0], 403)      # 출처 없는 브라우저 밖 요청
        st, _, d = self.ask(images=['data:image/png;base64,' + PNG])
        self.assertEqual(st, 200)
        a = self.hub.store.get_ask(d['id'])
        self.assertEqual(len(a['images']), 1)

    def test_history_shape(self):
        ids = [self.ask(f'요청: {i}번째', cid=f'cid-history-{i}')[2]['id'] for i in range(3)]
        st, r, d = self.req('GET', '/__at/v1/history?limit=2', origin=ORIGIN)
        self.assertEqual(st, 200)
        for k in ('ok', 'total', 'open', 'kinds', 'sources', 'items'):
            self.assertIn(k, d)
        self.assertEqual(d['total'], 3)
        self.assertEqual(len(d['items']), 2)
        self.assertEqual(d['items'][0]['id'], ids[-1])          # 최신부터
        it = d['items'][0]
        for k in ('id', 'at', 'kind', 'request', 'done', 'images', 'kokbar', 'link'):
            self.assertIn(k, it)
        self.assertEqual(it['src'], '')
        self.assertEqual(r.getheader('X-Kokbar-Project'), 'test')
        # ETag
        st, r2, _ = self.req('GET', '/__at/v1/history?limit=2', origin=ORIGIN, headers={'If-None-Match': r.getheader('ETag')})
        self.assertEqual(st, 304)
        self.assertEqual(self.req('GET', '/__at/v1/history', origin=EVIL)[0], 403)
        self.assertEqual(self.req('GET', '/__at/v1/history')[0], 403)
        self.assertEqual(self.req('GET', '/__at/v1/history', token=True)[0], 200)

    def test_notes_and_events(self):
        aid = self.ask(cid='cid-notes-0001')[2]['id']
        st, _, d = self.req('GET', '/__at/v1/events', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual(d['events'], [])
        last = d['last']
        self.assertTrue(d['epoch'])
        self.hub.store.add_reply('보고 있다', ask_id=aid, kind='진행', actor='세션')
        self.hub.store.set_result(aid, '세션', '고쳤다', done=True)
        self.hub.bus.notify()
        st, _, d = self.req('GET', '/__at/v1/notes', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual([(n['ask'], n['kind'], n['text']) for n in d['notes']], [(aid, '진행', '보고 있다')])
        st, _, d = self.req('GET', f'/__at/v1/events?since={last}', origin=ORIGIN)
        self.assertEqual(len(d['events']), 1, d)
        ev = d['events'][0]
        self.assertEqual((ev['ask'], ev['end']), (aid, '완료'))
        for k in ('seq', 'ts', 'who', 'by', 'what'):
            self.assertIn(k, ev)
        self.assertGreater(d['last'], last)
        # 같은 since 로 다시 = 같은 것, 마지막 seq 로 = 없음
        st, _, d2 = self.req('GET', f'/__at/v1/events?since={d["last"]}', origin=ORIGIN)
        self.assertEqual(d2['events'], [])
        self.assertEqual(self.req('GET', '/__at/v1/events?since=x', origin=ORIGIN)[2]['events'], [])

    def test_link_status_off(self):
        st, _, d = self.req('GET', '/__at/link', origin=ORIGIN)
        self.assertEqual(st, 200)
        self.assertEqual(d['kokbar']['state'], 'off')
        self.assertEqual(d['queue'], 0)
        self.assertEqual(self.req('GET', '/__at/link')[0], 403)


class KokbarJsTest(V1Case):
    """GET /__at/kokbar.js — Atelier 가 내주는 콕바 1.0 막대 고정 판.
    차례: 찾은 콕바의 releases 중 LINK 있는 판(kokbar.toml [serve] version 이 LINK 있으면 그것) → Atelier 릴리스 vendor/kokbar/<판> → forge kokbar/build/kokbar.js"""
    link_mode = 'auto'

    def test_build_fallback(self):
        st, r, body = self.req('GET', '/__at/kokbar.js')
        self.assertEqual(st, 200)
        self.assertIn('javascript', r.getheader('Content-Type'))
        self.assertEqual(r.getheader('X-Kokbar-Source'), 'build')
        from pathlib import Path as P
        self.assertEqual(body, (P(__file__).resolve().parents[2] / 'kokbar' / 'build' / 'kokbar.js').read_bytes())
        st, _, _ = self.req('GET', '/__at/kokbar.js', headers={'If-None-Match': r.getheader('ETag')})
        self.assertEqual(st, 304)

    def _releases(self, pin=''):
        rel = self.tmp / 'rel'
        for v, link in (('1.0.50', True), ('1.0.49', True), ('1.0.51', False)):
            d = rel / v
            d.mkdir(parents=True)
            (d / 'kokbar.js').write_text(f'/* kokbar {v} */', encoding='utf-8')
            if link:
                (d / 'LINK').write_text('tool=kokbar\nlink=1\n', encoding='utf-8')
        (self.tmp / 'kb').mkdir()
        (self.tmp / 'kokbar.toml').write_text(f'project = "test"\ndir = "kb"\n[serve]\nreleases = "rel"\n' + (f'version = "{pin}"\n' if pin else ''),
                                              encoding='utf-8')

    def test_kokbar_releases_link_aware(self):
        self._releases()
        st, r, body = self.req('GET', '/__at/kokbar.js')
        self.assertEqual((st, body), (200, b'/* kokbar 1.0.50 */'))           # 1.0.51 은 LINK 없음 = 연동 모르는 막대
        self.assertEqual((r.getheader('X-Kokbar-Source'), r.getheader('X-Kokbar-Version')), ('release', '1.0.50'))

    def test_kokbar_pinned(self):
        self._releases(pin='1.0.49')
        st, r, body = self.req('GET', '/__at/kokbar.js')
        self.assertEqual(body, b'/* kokbar 1.0.49 */')

    def test_pinned_without_link_skipped(self):
        self._releases(pin='1.0.51')
        st, r, body = self.req('GET', '/__at/kokbar.js')
        self.assertEqual(body, b'/* kokbar 1.0.50 */')


class V1JsonlTest(V1Test):
    backend = 'jsonl'


class V1SqliteTest(V1Test):
    backend = 'sqlite'


del V1Test

if __name__ == '__main__':
    unittest.main()
