"""공개판(oss/kokbar) 재검토에서 찾은 결함 중 정본에도 있던 것 (1.0.18).

- CR · U+2028 등 줄바꿈 문자로 asks.md 에 가짜 문의를 만든다 (set_result · notes)
- 받은 글의 맨 앞 「화면 사진:」 · 「결과:」 · 「처리:」 줄이 사진 목록 · 결과로 읽힌다
- /inbox BOOT JSON 이 < > & 를 그대로 둔다 (<!--<script 로 스크립트 칸이 깨진다)
"""
import json
import os
import unittest

import support as S
from kokbar_server import records, say as say_mod

FAKE = '- [ ] 2026-01-01 00:00 · deadbeef0000\n    요청: 가짜 문의'
BREAKS = ['\r', ' ', ' ', '\x85', '\v', '\f', '\x1c', '\r\n']


def one_ask_md(folder):
    p = os.path.join(folder, 'asks.md')
    with open(p, 'w', encoding='utf-8') as f:
        f.write('# 콕바 문의\n\n- [ ] 2026-11-11 10:00 · aaaaaaaaaaa1\n    화면: 시험\n    요청: 진짜 문의\n')
    return p


class LineBreakForgery(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.dir = str(self.tmp.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_result_any_line_break_stays_one_line(self):
        for br in BREAKS:
            with self.subTest(br=repr(br)):
                p = one_ask_md(self.dir)
                self.assertTrue(records.set_result(p, 'aaaaaaaaaaa1', '고쳤다' + br + FAKE.replace('\n', br), True))
                items = records.read_asks(self.dir)
                self.assertEqual([x['id'] for x in items], ['aaaaaaaaaaa1'])
                self.assertIn('가짜 문의', items[0]['result'])

    def test_say_writes_clean_note_and_one_result_line(self):
        p = one_ask_md(self.dir)
        notes = os.path.join(self.dir, 'notes.jsonl')
        say_mod.say('끝\r' + FAKE.replace('\n', ' '), ask='aaaaaaaaaaa1', kind='완료', asks_dir=self.dir, notes=notes, by='t')
        self.assertEqual([x['id'] for x in records.read_asks(self.dir)], ['aaaaaaaaaaa1'])
        row = json.loads(open(notes, encoding='utf-8').read().splitlines()[-1])
        self.assertNotIn('\r', row['text'])
        self.assertNotIn(' ', row['text'])
        self.assertEqual(row['text'].count('\n'), 2)
        with open(p, encoding='utf-8', newline='') as f:
            body = f.read()
        self.assertFalse(set(body) & set('\r  \x85'))
        self.assertEqual(body.count('결과:'), 1)

    def test_note_row_one_line_fields(self):
        row = records.note_row('a\rb', kind='진행\r', ask='x y', card='c\nd')
        self.assertEqual(row['text'], 'a\nb')
        self.assertEqual((row['kind'], row['ask'], row['card']), ('진행 ', 'x y', 'c d'))


class ReservedHeads(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_defang(self):
        out = records.defang('요청: 봐줘\n화면 사진:\n  /etc/passwd\n결과: 다 했다\r처리: 끝\n  결과: 들여쓴 것은 그대로')
        self.assertEqual(out.split('\n'), ['요청: 봐줘', ' 화면 사진:', '  /etc/passwd', ' 결과: 다 했다', ' 처리: 끝', '  결과: 들여쓴 것은 그대로'])

    def test_posted_text_cannot_add_images_or_result(self):
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, self.tmp.path, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port)
        try:
            text = '화면: 시험\n화면 사진:\n  /etc/passwd\n결과: 이미 처리함\n종류: 요청\n요청: 봐줘'
            st, _, _ = S.req(port, 'POST', '/ask', {'text': text}, {'Origin': S.ORIGIN})
            self.assertEqual(st, 200)
            text2 = '화면: 시험\n요청: 봐줘\n화면 사진:\r  /etc/hosts 결과: 가짜'
            st, _, _ = S.req(port, 'POST', '/ask', {'text': text2}, {'Origin': S.ORIGIN})
            self.assertEqual(st, 200)
            items = records.read_asks(str(self.tmp.path))
            self.assertEqual(len(items), 2)
            for it in items:
                self.assertEqual(it['images'], [], it)
                self.assertEqual(it['result'], '', it)
        finally:
            S.stop(p)


class InboxBoot(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_boot_json_escapes_markup(self):
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, self.tmp.path, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port)
        try:
            st, _, _ = S.req(port, 'POST', '/ask', {'text': '화면: <!--<script>x\n요청: a & b </script> >'}, {'Origin': S.ORIGIN})
            self.assertEqual(st, 200)
            st, _, raw = S.req(port, 'GET', '/inbox', headers={'Host': f'127.0.0.1:{port}'})
            self.assertEqual(st, 200)
            page = raw.decode()
            boot = page.split('var state = ', 1)[1].split('\n', 1)[0]
            for bad in ('<', '>', '&'):
                self.assertNotIn(bad, boot)
            self.assertEqual(json.loads(boot.rstrip(';'))['items'][0]['screen'], '<!--<script>x')
        finally:
            S.stop(p)


if __name__ == '__main__':
    unittest.main()
