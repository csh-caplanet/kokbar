"""asks.md 만들기 — 머리글, 옛 양식과 같은지(parse_asks 로 다시 읽힘), 1초 디바운스, 허브에서 자동으로 써지는지."""
import tempfile
import time
import unittest
from pathlib import Path

from support import HubCase
from devhub import asks_md, export_md
from devhub.db import SqliteStore


class RenderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.s = SqliteStore(Path(self._tmp.name) / 'hub.db')
        for i, kind in enumerate(('요청', '질문', '답변')):
            self.s.create_ask({'id': f'k{i}', 'kind': kind, 'text': f'[로컬 화면 문의]\n화면: 시험\n종류: {kind}\n요청: {i}번째\n둘째 줄'})
        self.s.set_result('k0', 'claude', '고침 → a.css\n두 줄', done=True)
        self.s.cancel('k1', '사람')

    def tearDown(self):
        self.s.close()
        self._tmp.cleanup()

    def test_header_and_roundtrip(self):
        text = export_md.render(self.s, 'demo')
        self.assertIn('만들어지는 파일 — kb done 으로 고친다', text.splitlines()[0])
        items = {it['id']: it for it in asks_md.parse_asks(text)}
        self.assertEqual(set(items), {'k0', 'k1', 'k2'})
        self.assertEqual((items['k0']['done'], items['k0']['result']), (True, '고침 → a.css 두 줄'))
        self.assertEqual((items['k1']['done'], items['k1']['result']), (True, '(취소)'))
        self.assertFalse(items['k2']['done'])
        self.assertEqual(items['k2']['request'], '2번째\n둘째 줄')
        self.assertEqual([items[k]['kind'] for k in ('k0', 'k1', 'k2')], ['요청', '질문', '답변'])

    def test_debounce_one_write(self):
        path = Path(self._tmp.name) / 'out' / 'asks.md'
        ex = export_md.MdExporter(self.s, path, delay=0.3)
        for _ in range(20):
            ex.poke()
        time.sleep(0.7)
        self.assertEqual(ex.writes, 1)
        self.assertTrue(path.is_file())
        ex.poke()
        ex.close()                                  # 끌 때는 기다리지 않고 바로 한 번
        self.assertEqual(ex.writes, 2)


class HubExportTest(HubCase):
    def test_hub_writes_md_after_ask(self):
        aid = self.post_ask()['id']
        md = Path(self.cfg.md_export)
        end = time.monotonic() + 4
        while time.monotonic() < end and not (md.is_file() and aid in md.read_text(encoding='utf-8')):
            time.sleep(0.1)
        self.assertIn(f'· {aid}', md.read_text(encoding='utf-8'))
        self.assertIn('ASK {', self.out.getvalue())                # 옛 수신기처럼 stdout 에 ASK 한 줄
        self.assertIn(aid, (Path(self.cfg.data_dir) / 'asks.log').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
