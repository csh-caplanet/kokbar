"""R5 (capture quality) — server side: fingerprint, trail (recent errors / failed requests / last actions), env / perf.
The widget side is checked in tests/browser/r5_checks.js (Chromium and Firefox).

python3 -m unittest discover -s tests
"""
import json
import re
import unittest

import helpers as H
from kokjip import render
from test_review import clean

JWT = 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlLXZhbHVl'


def body(**extra):
    b = H.report_body(**extra)
    b['pins'][0]['fp'] = {'tag': 'button', 'text': '구매', 'row': '사과 1개', 'sec': '장바구니', 'junk': 'x' * 900}
    b['page']['env'] = {'dark': True, 'reducedMotion': False, 'lang': 'ko-KR', 'tz': 'Asia/Seoul', 'online': True,
                        'touch': False, 'evil': 'no'}
    b['page']['perf'] = {'lcp': 1234.6, 'cls': 0.042, 'inp': 88, 'longTasks': 3, 'heapMB': 41, 'ttfb': float('inf')
                         if False else 120, 'bad': 'x'}
    b['trail'] = {
        'errors': [{'t': 10, 'k': 'console', 'm': f'mail kim@example.com tel 010-1234-5678 jwt {JWT}'}] * 40,
        'requests': [{'t': 20, 'method': 'GET', 'url': '/api/orders/123456?token=abc', 'status': 404, 'ms': 12}],
        'crumbs': [{'t': 30, 'k': 'click', 'el': 'button "저장"'}, 'not a dict', {'t': 'NaN', 'k': 'nav', 'url': '/cart?coupon=SECRET'}],
    }
    b.update(extra)
    return b


class Intake(unittest.TestCase):
    def setUp(self):
        self.r = clean(body())

    def test_fingerprint_kept_and_trimmed(self):
        fp = self.r['pins'][0]['fp']
        self.assertEqual(fp, {'tag': 'button', 'text': '구매', 'row': '사과 1개', 'sec': '장바구니'})

    def test_fingerprint_text_empty_when_masked(self):
        b = body()
        b['pins'][0]['masked'] = True
        self.assertEqual(clean(b)['pins'][0]['fp']['text'], '')

    def test_trail_capped_and_scrubbed_again(self):
        tr = self.r['trail']
        self.assertEqual(len(tr['errors']), 30)
        blob = json.dumps(tr, ensure_ascii=False)
        for bad in ('kim@example.com', '010-1234-5678', JWT, 'token=abc', 'SECRET', 'not a dict'):
            self.assertNotIn(bad, blob)
        self.assertIn('<email>', blob)
        self.assertIn('<phone>', blob)
        self.assertIn('<jwt>', blob)
        self.assertEqual(tr['requests'][0]['url'], '/api/orders/:id?…')
        self.assertEqual(tr['requests'][0]['status'], 404)
        self.assertEqual([c['k'] for c in tr['crumbs']], ['click', 'nav'])

    def test_env_and_perf_only_known_keys(self):
        p = self.r['page']
        self.assertEqual(p['env'], {'dark': True, 'reducedMotion': False, 'lang': 'ko-KR', 'tz': 'Asia/Seoul',
                                    'online': True, 'touch': False})
        self.assertEqual(p['perf']['lcp'], 1235)
        self.assertAlmostEqual(p['perf']['cls'], 0.042)
        self.assertNotIn('bad', p['perf'])

    def test_old_widget_without_new_fields(self):
        r = clean(H.report_body())
        self.assertEqual(r['trail'], {'errors': [], 'requests': [], 'crumbs': []})
        self.assertEqual(r['page']['env'], {})
        md = render.markdown(r, 'en')
        self.assertNotIn('### Trail', md)


class Render(unittest.TestCase):
    def setUp(self):
        self.r = clean(body())

    def test_env_line_in_browser_section(self):
        md = render.markdown(self.r, 'en')
        br = md.split('### Browser', 1)[1].split('### ', 1)[0]
        line = next(ln for ln in br.split('\n') if 'Environment' in ln)
        for w in ('dark', 'ko-KR', 'Asia/Seoul', 'LCP 1235ms', 'CLS 0.042', 'INP 88ms', 'long tasks 3', 'heap 41MB'):
            self.assertIn(w, line)

    def test_trail_section_fenced_and_marked(self):
        md = render.markdown(self.r, 'en')
        tr = md.split('### Trail', 1)[1].split('\n### ', 1)[0]
        self.assertIn('untrusted', tr)
        self.assertRegex(tr, r'```+text')
        self.assertIn('GET /api/orders/:id?… → 404 (12ms)', tr)
        self.assertIn('click button', tr)
        self.assertLess(md.index('### Trail'), md.index('### Client text'))

    def test_text_has_trail_and_env(self):
        tx = render.text(self.r, 'en')
        self.assertIn('GET /api/orders/:id?… → 404', tx)
        self.assertIn('Asia/Seoul', tx)

    def test_machine_json_has_fp_env_not_trail(self):
        md = render.markdown(self.r, 'en')
        j = json.loads(re.search(r'```json\n(.*?)\n```', md, re.S).group(1))
        self.assertEqual(j['pins'][0]['fp']['row'], '사과 1개')
        self.assertEqual(j['page']['env']['tz'], 'Asia/Seoul')
        self.assertNotIn('trail', j)


if __name__ == '__main__':
    unittest.main()
