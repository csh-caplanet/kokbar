"""출처 (1.0.12) — 문의마다 온 화면(호스트:포트 + 이름표)을 남기고, 이어 묻기는 처음 문의의 출처를 물려받는다.

하나의 수신기(문이 한곳)에 여러 워크트리 화면이 보내도, 처리하는 세션이 자기 출처만 골라 받게(kokbar wait --source).
"""
import json
import subprocess
import sys
import time
import unittest

import support as S
from kokbar_server import records

OLD_ASKS = """
- [ ] 2026-10-20 10:00 · cccccccccc01
    화면: 옛 문의
    주소: http://localhost:15127/admin/x
    종류: 요청
    요청: 옛 수신기가 받은 것 — 출처 줄 없음

- [ ] 2026-10-20 10:05 · cccccccccc02
    화면: 옛 이어 묻기
    주소: http://localhost:15123/admin/y
    종류: 질문
    요청: [이어서 cccccccccc01] 메인 화면에서 이어 물음
"""


def ask_line(proc):
    line = proc.stdout.readline()
    assert line.startswith('ASK '), line
    return json.loads(line[4:])


class Source(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.d = cls.tmp.path / 'asks'
        S.seed(cls.d, OLD_ASKS, [])
        cls.port = S.pick()
        cls.p, _ = S.spawn(S.new_cmd(cls.port, cls.d, '--mode', 'continuous', '--allow-origin', 'local',
                                     '--source', '15127=feat-newsletter'), cls.port)

    @classmethod
    def tearDownClass(cls):
        S.stop(cls.p)
        cls.tmp.cleanup()

    def post(self, origin, text, url=None):
        st, _, raw = S.req(self.port, 'POST', '/ask', {'text': text, 'url': url or origin + '/admin/z'}, {'Origin': origin})
        self.assertEqual(st, 200, raw)
        return ask_line(self.p)

    def history(self, q=''):
        st, _, raw = S.req(self.port, 'GET', '/history?limit=500' + q, headers={'Origin': 'http://localhost:15123'})
        self.assertEqual(st, 200)
        return json.loads(raw)

    def test_01_tag_from_origin_and_label(self):
        a = self.post('http://localhost:15127', '화면: 빌더\n요청: 버튼 고쳐줘')
        self.assertEqual((a['source'], a['origin'], a['from'], a['parent']), ('feat-newsletter', 'localhost:15127', 'localhost:15127', ''))
        self.assertIn('\n출처: feat-newsletter · localhost:15127\n요청: 버튼 고쳐줘', a['text'])
        self.assertNotIn('보낸 곳:', a['text'])
        md = (self.d / 'asks.md').read_text(encoding='utf-8')
        self.assertIn(f'· {a["id"]}\n    화면: 빌더\n    종류: 요청\n    출처: feat-newsletter · localhost:15127\n    요청: 버튼 고쳐줘\n', md)
        type(self).first = a['id']

    def test_02_unlabelled_origin_and_sources_json_reload(self):
        a = self.post('http://localhost:15123', '요청: 메인에서 한 건')
        self.assertEqual((a['source'], a['origin']), ('localhost:15123', 'localhost:15123'))
        self.assertIn('출처: localhost:15123\n', a['text'])
        time.sleep(0.01)
        (self.d / 'sources.json').write_text(json.dumps({'_': '설명', '15123': 'main'}), encoding='utf-8')
        b = self.post('http://localhost:15123', '요청: 이름표를 더한 뒤')
        self.assertEqual(b['source'], 'main')
        # 이름표가 없던 옛 줄도 /history 에서는 지금 이름표로 보인다
        it = next(x for x in self.history()['items'] if x['id'] == a['id'])
        self.assertEqual((it['source'], it['origin']), ('main', 'localhost:15123'))

    def test_03_follow_up_inherits_parent_source(self):
        a = self.post('http://localhost:15123', f'[로컬 화면 문의]\n화면: 메인\n종류: 질문\n요청: [이어서 {self.first}] 메인 화면에서 이어서',
                      'http://localhost:15123/admin/main')
        self.assertEqual((a['source'], a['origin'], a['from'], a['parent']),
                         ('feat-newsletter', 'localhost:15127', 'localhost:15123', self.first))
        self.assertIn('출처: feat-newsletter · localhost:15127\n보낸 곳: main · localhost:15123\n요청: [이어서', a['text'])
        it = next(x for x in self.history()['items'] if x['id'] == a['id'])
        self.assertEqual((it['source'], it['origin'], it['from'], it['from_label'], it['parent']),
                         ('feat-newsletter', 'localhost:15127', 'localhost:15123', 'main', self.first))

    def test_04_follow_up_card_prefix_and_old_parent(self):
        # 출처 줄이 없는 옛 문의에 이어 물으면 그 문의의 주소에서 출처를 잡는다
        a = self.post('http://localhost:15123', '요청: [카드 c-1] [이어서 cccccccccc01] 옛 문의에 이어서')
        self.assertEqual((a['origin'], a['source'], a['from'], a['parent']), ('localhost:15127', 'feat-newsletter', 'localhost:15123', 'cccccccccc01'))

    def test_05_page_cannot_forge_source_line(self):
        a = self.post('http://localhost:15123', '화면: x\n출처: 가짜 · localhost:1\n요청: 출처를 속이려 함')
        self.assertEqual(a['origin'], 'localhost:15123')
        self.assertNotIn('가짜', a['text'])
        self.assertEqual(a['text'].count('출처:'), 1)

    def test_06_history_old_records_and_filter(self):
        h = self.history()
        old1 = next(x for x in h['items'] if x['id'] == 'cccccccccc01')
        old2 = next(x for x in h['items'] if x['id'] == 'cccccccccc02')
        self.assertEqual((old1['origin'], old1['source']), ('localhost:15127', 'feat-newsletter'))
        # 옛 이어 묻기 — 처음 문의의 출처를 물려받고 친 화면은 from
        self.assertEqual((old2['origin'], old2['from'], old2['parent']), ('localhost:15127', 'localhost:15123', 'cccccccccc01'))
        self.assertEqual(h['sources']['15127']['label'], 'feat-newsletter')
        self.assertEqual(h['sources']['15123']['label'], 'main')
        for q in ('&source=15127', '&source=feat-newsletter', '&source=localhost:15127'):
            f = self.history(q)
            self.assertTrue(f['items'])
            self.assertTrue(all(x['origin'] == 'localhost:15127' for x in f['items']), q)
            self.assertEqual(f['total'], len(f['items']))
            self.assertEqual(f['sources'], h['sources'])   # 탭 숫자는 거르기 전 전체
        self.assertTrue(all(x['origin'] == 'localhost:15123' for x in self.history('&source=main')['items']))


class Parse(unittest.TestCase):

    def test_helpers(self):
        self.assertEqual(records.origin_host('http://LocalHost:15127/a?b'), 'localhost:15127')
        self.assertEqual(records.origin_host(''), '')
        self.assertEqual(records.port_of('[::1]:80'), '80')
        self.assertEqual(records.split_source('a · b · localhost:1'), ('a · b', 'localhost:1'))
        self.assertEqual(records.parent_of('[카드 x] [취소 abc123] 멈춰'), 'abc123')
        self.assertEqual(records.parent_of('그냥 [이어서 abc]'), '')
        t = records.with_source_lines('화면: x\n종류: 요청\n요청: 본문\n출처: 본문 안의 줄은 그대로', 'm · h:1', 'n · h:2')
        self.assertEqual(t, '화면: x\n종류: 요청\n출처: m · h:1\n보낸 곳: n · h:2\n요청: 본문\n출처: 본문 안의 줄은 그대로')


class Wait(unittest.TestCase):
    """kokbar wait — receiver.log 의 새 ASK 줄을 출처로 골라 받는다. 옛 줄(출처 칸 없음)은 url 로 본다"""

    def setUp(self):
        self.tmp = S.TempDir()
        self.log = self.tmp.path / 'receiver.log'
        self.log.write_text('READY http://127.0.0.1:9 · …\nASK {"id": "000000000001", "kind": "요청", "text": "x", "url": "http://localhost:15127/a", "images": []}\n',
                            encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def run_wait(self, *args, write=(), timeout='3'):
        p = subprocess.Popen(['sh', str(S.BIN), 'wait', '--log', str(self.log), '--timeout', timeout, *args],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(0.6)
        with open(self.log, 'a', encoding='utf-8') as f:
            for w in write:
                f.write('ASK ' + json.dumps(w, ensure_ascii=False) + '\n')
                f.flush()
        out, err = p.communicate(timeout=10)
        return p.returncode, out, err

    def test_filters_by_source_and_inherited_origin(self):
        rc, out, _ = self.run_wait('--source', 'feat-newsletter', write=[
            {'id': 'a1', 'url': 'http://localhost:15123/x', 'source': 'main', 'origin': 'localhost:15123', 'from': 'localhost:15123'},
            {'id': 'a2', 'url': 'http://localhost:15123/x', 'source': 'feat-newsletter', 'origin': 'localhost:15127', 'from': 'localhost:15123'},
        ])
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith('ASK '))
        self.assertEqual(json.loads(out[4:])['id'], 'a2')

    def test_port_matches_legacy_line_by_url_and_after(self):
        # --after 그 id → 그 줄 다음부터라 이미 있던 옛 줄(000000000001)은 다시 받지 않는다 · 옛 모양 줄은 url 포트로
        rc, out, _ = self.run_wait('--source', '15127', '--after', '000000000001', write=[
            {'id': 'b1', 'kind': '요청', 'text': 'y', 'url': 'http://localhost:15127/b', 'images': []}])
        self.assertEqual((rc, json.loads(out[4:])['id']), (0, 'b1'))

    def test_timeout_exit_3(self):
        rc, out, _ = self.run_wait('--source', 'nobody', timeout='1', write=[{'id': 'c1', 'url': 'http://localhost:15123/'}])
        self.assertEqual((rc, out), (3, ''))


if __name__ == '__main__':
    unittest.main()
