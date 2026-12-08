"""fmt.js — 글 → HTML. 이스케이프 · 덩어리 나누기 · 오탐(시간 · URL 의 콜론) · 접기. node 가 없으면 건너뛴다."""
import json
import shutil
import subprocess
import unittest

import support as S

FMT = S.SERVER / 'kokbar_server' / 'fmt.js'


def fmt(text, **opts):
    js = FMT.read_text(encoding='utf-8') + f'\nprocess.stdout.write(fmtText({json.dumps(text)}, {json.dumps(opts)}));'
    return subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=10, check=True).stdout


@unittest.skipUnless(shutil.which('node'), 'node 가 없다')
class Fmt(unittest.TestCase):

    def test_escapes_everything(self):
        h = fmt('<img src=x onerror=alert(1)> <script>x</script> "q" \'s\' **<b>** `<i>` \u0000' + '0\u0000')
        self.assertNotIn('<img', h)
        self.assertNotIn('<script', h)
        self.assertNotIn('<i>', h)
        self.assertIn('&lt;img', h)
        self.assertNotIn('undefined', h)

    def test_links_only_http(self):
        h = fmt('javascript:alert(1) https://a.test/x?y=1&z="2" 끝')
        self.assertNotIn('href="javascript', h)
        self.assertIn('href="https://a.test/x?y=1&amp;z="', h)            # 따옴표에서 주소가 끝난다
        self.assertEqual(h.count('<a '), 1)

    def test_structure(self):
        h = fmt('[K1 회원]\n· Claude: 좋음\n· Codex: 작음\n바이트). 계획: ① 하나 ② 둘. 정할 것: (가) A [추천, 단순] (나) B')
        self.assertIn('<h5 class="fx-h">K1 회원</h5>', h)
        self.assertIn('<b class="fx-k">Claude</b>', h)
        self.assertEqual(h.count('<span class="fx-n">'), 4)
        self.assertIn('<span class="fx-rec">추천, 단순</span>', h)
        self.assertIn('<b class="fx-k">계획</b>', h)

    def test_no_false_split(self):
        h = fmt('15:06 에 배포. 주소 http://localhost:15123/a 확인. 비율 3:2 유지')
        self.assertNotIn('fx-k', h)
        self.assertEqual(h.count('<p>'), 1)

    def test_paths_and_code(self):
        h = fmt('고친 곳 src/app/page.tsx:12 · `npm test` · ~/work/x/y.md')
        self.assertIn('<code>src/app/page.tsx:12</code>', h)
        self.assertIn('<code>npm test</code>', h)
        self.assertIn('<code>~/work/x/y.md</code>', h)

    def test_fold(self):
        h = fmt('\n\n'.join(f'문단 {i}' for i in range(8)), fold=3)
        self.assertIn('<details class="fx-more">', h)
        self.assertIn('더 보기 · 5덩어리', h)
        self.assertNotIn('fx-more', fmt('하나\n\n둘', fold=3))


if __name__ == '__main__':
    unittest.main()
