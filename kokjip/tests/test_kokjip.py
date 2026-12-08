"""unittest: config · intake · render · destinations (against fakes on 8795) · relay HTTP on 8794.

python3 -m unittest discover -s tests
"""
import base64
import json
import os
import shutil
import tempfile
import time
import unittest

import fakes
import helpers as H
from kokjip import config, dests, intake, render
from kokjip import server as kserver
from kokjip.store import Store


class ConfigTests(unittest.TestCase):
    def test_refuses_public_bind_without_flag(self):
        raw = H.raw_config('/tmp/x')
        raw['server']['host'] = '0.0.0.0'
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw)
        raw['server']['allow_public_bind'] = True
        config.from_dict(raw)

    def test_refuses_secret_in_file(self):
        raw = H.raw_config('/tmp/x')
        raw['destinations']['slack']['webhook_url'] = 'https://hooks.slack.com/services/T/B/X'
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw)
        raw = H.raw_config('/tmp/x')
        raw['destinations']['github']['token'] = 'ghp_abc'
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw)

    def test_origin_shape(self):
        raw = H.raw_config('/tmp/x')
        raw['projects'][0]['origins'] = ['https://a.example.com/path']
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw)
        self.assertEqual(config.norm_origin('HTTPS://A.example.com:443'), 'https://a.example.com')

    def test_unknown_send_to(self):
        raw = H.raw_config('/tmp/x', send_to=['nope'])
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw)


class IntakeTests(unittest.TestCase):
    proj = {'name': 'shop', 'key': H.KEY}
    lim = config.DEFAULTS['limits']

    def test_card_numbers_masked(self):
        self.assertIn('[masked]', intake.scrub('카드 4111 1111 1111 1111 입니다'))
        self.assertNotIn('[masked]', intake.scrub('주문 1234567890123'))     # fails Luhn

    def test_mentions_defanged(self):
        out = intake.defang('hi <!channel> and @here <@U123> ok')
        self.assertNotIn('<!channel>', out)
        self.assertNotIn('<@U123>', out)
        self.assertNotIn('@here', out)

    def test_masked_pin_drops_text_and_dom(self):
        b = H.report_body()
        b['pins'][0].update(masked=True, text='secret', dom='<input value="x">')
        r, _ = intake.clean(b, self.proj, H.ORIGIN, self.lim)
        self.assertEqual(r['pins'][0]['text'], '')
        self.assertEqual(r['pins'][0]['dom'], '')

    def test_empty_refused(self):
        with self.assertRaises(intake.Refused) as c:
            intake.clean(H.report_body(message='', pins=0), self.proj, H.ORIGIN, self.lim)
        self.assertEqual(c.exception.code, 400)

    def test_image_type_is_sniffed(self):
        b = H.report_body(images=0)
        b['images'] = ['data:image/png;base64,' + base64.b64encode(b'<svg onload=alert(1)>').decode()]
        with self.assertRaises(intake.Refused) as c:
            intake.clean(b, self.proj, H.ORIGIN, self.lim)
        self.assertEqual(c.exception.reason, 'image-type')

    def test_question_keeps_one_pin(self):
        r, _ = intake.clean(H.report_body(pins=3, mode='question'), self.proj, H.ORIGIN, self.lim)
        self.assertEqual(len(r['pins']), 1)

    def test_javascript_url_dropped(self):
        b = H.report_body()
        b['page']['url'] = 'javascript:alert(1)'
        r, _ = intake.clean(b, self.proj, H.ORIGIN, self.lim)
        self.assertEqual(r['page']['url'], '')


class RenderTests(unittest.TestCase):
    def test_markdown_neutralises_links_and_mentions(self):
        r, _ = intake.clean(H.report_body(message='[click](https://evil.example.com) @octocat <img src=x>'),
                            {'name': 'shop', 'key': H.KEY}, H.ORIGIN, config.DEFAULTS['limits'])
        r['id'], r['images'] = 'KJ-1', []
        md = render.markdown(r)
        self.assertNotIn('@octocat', md)
        # client words are only inside the fenced block (rendered literally: no link, no image, no HTML)
        head, tail = md.split('```text\n', 1)
        block = tail.split('\n```', 1)[0]
        outside = head + tail.split('\n```', 1)[1]
        self.assertIn('[click](https://evil.example.com)', block)
        for bad in ('[click](', '<img', 'octocat'):
            self.assertNotIn(bad, outside)

    def test_webhook_signature_roundtrip(self):
        sec = H.ENV['KJT_WH_SECRET']
        body = b'{"a":1}'
        sig = dests.sign(sec, 'id1', '1700000000', body)
        self.assertTrue(sig.startswith('v1,'))
        hd = {'webhook-id': 'id1', 'webhook-timestamp': '1700000000', 'webhook-signature': sig}
        self.assertTrue(dests.verify(sec, hd, body, now=1700000100))
        self.assertFalse(dests.verify(sec, hd, body + b' ', now=1700000100))
        self.assertFalse(dests.verify(sec, hd, body, now=1700000400))   # older than 300 s


class Live(unittest.TestCase):
    """Relay on 8794 + fakes on 8795."""

    @classmethod
    def setUpClass(cls):
        cls.fsrv, cls.hub = fakes.start()

    @classmethod
    def tearDownClass(cls):
        fakes.stop(cls.fsrv)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='kokjip-test-')
        self.hub.reset()
        self.srv = None

    def tearDown(self):
        if self.srv:
            kserver.stop(self.srv)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def boot(self, send_to=None, **over):
        cfg = H.make_config(self.tmp, send_to, **over)
        self.srv, self.app = kserver.start(cfg, log=lambda m: None)
        return cfg

    def send(self, **kw):
        st, hd, body = H.post('/api/reports', H.report_body(**kw))
        return st, hd, json.loads(body)

    # ---------------------------------------------------------------- intake
    def test_cors_preflight_and_origin(self):
        self.boot([])
        st, hd, _ = H.post('/api/reports', None, raw=b'', method='OPTIONS')
        self.assertEqual(st, 204)
        self.assertEqual(hd.get('Access-Control-Allow-Origin'), H.ORIGIN)
        st, hd, _ = H.post('/api/reports', None, origin='https://evil.example.net', raw=b'', method='OPTIONS')
        self.assertEqual(st, 403)
        st, hd, body = H.post('/api/reports', H.report_body(), origin='https://evil.example.net')
        self.assertEqual((st, json.loads(body)['reason']), (403, 'origin'))
        self.assertNotIn('Access-Control-Allow-Origin', hd)
        st, _, _ = H.post('/api/reports', H.report_body(), origin=None)
        self.assertEqual(st, 403)

    def test_bad_key_host_size(self):
        self.boot([], limits={'max_body_mb': 0.01})
        st, _, body = H.post('/api/reports', dict(H.report_body(), key='pk_wrong_999'))
        self.assertEqual((st, json.loads(body)['reason']), (403, 'key'))
        st, _, _ = H.post('/api/reports', H.report_body(), headers={'Host': 'evil.example.net'})
        self.assertEqual(st, 421)
        st, _, body = H.post('/api/reports', H.report_body(images=1, message='x' * 20000))
        self.assertEqual(st, 413)

    def test_honeypot_looks_ok_but_keeps_nothing(self):
        self.boot(['file'])
        st, _, j = self.send(website='http://spam.example.com')
        self.assertEqual(st, 200)
        self.assertTrue(j['id'].startswith('KJ-'))
        self.assertEqual(len(self.app.store.order), 0)

    def test_rate_limit(self):
        self.boot([], limits={'per_minute': 3, 'ip_per_minute': 100})
        codes = [self.send()[0] for _ in range(5)]
        self.assertEqual(codes, [200, 200, 200, 429, 429])

    def test_report_stored_with_images_and_signed_links(self):
        self.boot([])
        st, _, j = self.send(images=2)
        self.assertEqual(st, 200)
        r = self.app.store.get(j['id'])
        self.assertEqual(len(r['images']), 2)
        url = self.app.store.link('', r['images'][0], 3600)      # signed with an expiry (old ?s= links are off by default)
        st, hd, raw = H.get(url)
        self.assertEqual((st, hd['Content-Type']), (200, 'image/png'))
        self.assertEqual(H.get(url.split('?')[0] + '?s=00')[0], 404)
        self.assertEqual(H.get('/i/../reports.jsonl?s=' + self.app.store.sign('img/../reports.jsonl'))[0], 404)
        with open(os.path.join(self.tmp, 'reports.jsonl')) as f:
            self.assertIn(j['id'], f.read())

    def test_widget_served(self):
        self.boot([])
        st, hd, raw = H.get('/kokjip.js')
        self.assertEqual(st, 200)
        self.assertIn(b'kokjip', raw[:200])
        st2, _, _ = H.get('/kokjip.js', {'If-None-Match': hd['ETag']})
        self.assertEqual(st2, 304)

    # ---------------------------------------------------------------- destinations
    def test_all_destinations_once(self):
        self.boot()
        st, _, j = self.send(images=2, pins=2)
        rid = j['id']
        self.assertTrue(H.wait(lambda: all(d['state'] == 'ok' for d in self.app.store.deliveries_of(rid))
                               and len(self.app.store.deliveries_of(rid)) == 7, 10))
        gh = self.hub.got('github')[0]
        issue = json.loads(gh['body'])
        self.assertIn(rid, issue['body'])
        self.assertIn('bug', issue['labels'])
        self.assertNotIn('client@example.com', issue['body'])        # contact kept out of issues by default
        self.assertTrue(gh['headers']['authorization'].startswith('Bearer '))
        sl = json.loads(self.hub.got('slack')[0]['body'])
        self.assertEqual(sl['blocks'][0]['type'], 'header')
        wh = self.hub.got('webhook')[0]
        self.assertTrue(dests.verify(H.ENV['KJT_WH_SECRET'], wh['headers'], wh['body']))
        self.assertEqual(wh['headers']['webhook-id'], f'{rid}:webhook')
        mail = self.hub.got('smtp')[0]['msg']
        self.assertIn(rid, mail['Subject'] + mail['X-Kokjip-Id'])
        self.assertEqual(len([p for p in mail.iter_attachments()]), 2)
        self.assertEqual(mail['Reply-To'], 'client@example.com')
        kb = json.loads(self.hub.got('kokbar')[0]['body'])
        self.assertIn('[콕짚 문의]', kb['text'])
        self.assertEqual(len(kb['images']), 2)
        with open(os.path.join(self.tmp, 'atelier-cards.json')) as f:
            cards = json.load(f)['cards']
        self.assertEqual([c['id'] for c in cards], [rid])
        self.assertEqual(len(cards[0]['shots']), 2)
        with open(os.path.join(self.tmp, 'out.md')) as f:
            self.assertEqual(f.read().count(f'kokjip:{rid}'), 1)

    def test_github_upload_mode(self):
        raw = H.raw_config(self.tmp, ['github'])
        raw['destinations']['github']['images'] = 'upload'
        cfg = config.from_dict(raw, base=self.tmp)
        self.srv, self.app = kserver.start(cfg, log=lambda m: None)
        _, _, j = self.send(images=2)
        self.assertTrue(H.wait(lambda: self.app.store.deliveries_of(j['id'])[0]['state'] == 'ok'))
        self.assertEqual(len(self.hub.got('github-upload')), 2)
        self.assertIn('?raw=true', json.loads(self.hub.got('github')[0]['body'])['body'])

    def test_retry_after_5xx_then_arrives(self):
        self.boot(['slack', 'webhook'])
        self.hub.plan('slack', ['500', '503', 'ok'])
        self.hub.plan('webhook', ['timeout', 'ok'])
        self.hub.timeout_s = 1.5
        _, _, j = self.send()
        self.assertTrue(H.wait(lambda: all(d['state'] == 'ok' for d in self.app.store.deliveries_of(j['id'])), 15))
        self.assertEqual(len(self.hub.got('slack')), 1)
        self.assertEqual(len(self.hub.got('webhook')), 1)
        att = {d['dest']: d['attempts'] for d in self.app.store.deliveries_of(j['id'])}
        self.assertEqual(att, {'slack': 3, 'webhook': 2})

    def test_4xx_is_permanent_and_inbox_retry(self):
        self.boot(['slack'])
        self.hub.plan('slack', ['404', 'ok'])
        _, _, j = self.send()
        self.assertTrue(H.wait(lambda: self.app.store.deliveries_of(j['id'])[0]['state'] == 'failed'))
        auth = {'Authorization': 'Bearer ' + H.ENV['KJT_INBOX'], 'Content-Type': 'application/json'}
        st, _, _ = H.post(f"/inbox/api/reports/{j['id']}/retry", {}, origin=None, headers=auth)
        self.assertEqual(st, 200)
        self.assertTrue(H.wait(lambda: self.app.store.deliveries_of(j['id'])[0]['state'] == 'ok'))

    def test_restart_resumes_queue(self):
        self.boot(['slack'])
        self.hub.plan('slack', ['500'])
        _, _, j = self.send()
        self.assertTrue(H.wait(lambda: self.app.store.deliveries_of(j['id'])[0]['attempts'] >= 1))
        kserver.stop(self.srv)
        self.hub.plan('slack', ['ok'])
        self.boot(['slack'])
        self.assertTrue(H.wait(lambda: self.app.store.deliveries_of(j['id'])[0]['state'] == 'ok'))
        self.assertEqual(len(self.hub.got('slack')), 1)

    def test_inbox_auth_and_listing(self):
        self.boot([])
        _, _, j = self.send(images=1)
        self.assertEqual(H.get('/inbox/api/reports')[0], 401)
        self.assertEqual(H.get('/inbox/api/reports', {'Authorization': 'Bearer nope'})[0], 401)
        st, _, raw = H.get('/inbox/api/reports?status=new', {'Authorization': 'Bearer ' + H.ENV['KJT_INBOX']})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)['reports'][0]['id'], j['id'])
        st, _, raw = H.get('/inbox/api/reports/' + j['id'], {'Authorization': 'Bearer ' + H.ENV['KJT_INBOX']})
        d = json.loads(raw)
        self.assertIsNone(d['report']['key'])
        self.assertEqual(H.get(d['images'][0])[0], 200)
        st, hd, page = H.get('/inbox')
        self.assertEqual(st, 200)
        self.assertIn("frame-ancestors 'none'", hd['Content-Security-Policy'])

    def test_kokbar_origin_refusal_is_permanent(self):
        raw = H.raw_config(self.tmp, ['kokbar'])
        raw['destinations']['kokbar']['origin'] = 'http://localhost:9'
        cfg = config.from_dict(raw, base=self.tmp)
        self.srv, self.app = kserver.start(cfg, log=lambda m: None)
        _, _, j = self.send()
        self.assertTrue(H.wait(lambda: self.app.store.deliveries_of(j['id'])[0]['state'] == 'failed'))
        self.assertIn('allow-origin', self.app.store.deliveries_of(j['id'])[0]['error'])


class SnippetTests(unittest.TestCase):
    def test_every_stack_renders_with_the_key(self):
        from kokjip import snippets
        self.assertEqual(len(snippets.STACKS), 19)
        for k in snippets.STACKS:
            _, _, _, code, _ = snippets.render(k, key='pk_check_1234')
            self.assertIn('pk_check_1234', code, k)
            self.assertIn('/kokjip.js', code, k)


class StoreTests(unittest.TestCase):
    def test_torn_line_is_skipped(self):
        d = tempfile.mkdtemp()
        try:
            s = Store(d)
            s.add_report({'id': 'KJ-A', 'images': []}, ['x'])
            with open(s.reports_path, 'a') as f:
                f.write('{"id":"KJ-B", "broken')
            s2 = Store(d)
            self.assertEqual(s2.order, ['KJ-A'])
            self.assertEqual(s2.deliveries_of('KJ-A')[0]['state'], 'pending')
        finally:
            shutil.rmtree(d)


if __name__ == '__main__':
    unittest.main()
