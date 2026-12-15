"""Atelier 1.0.3 — 로고를 누르면 쿼리 · 해시 없이 홈(/)으로 (csh 2026-12-15)."""
import re
import unittest
from pathlib import Path

HTML = Path(__file__).resolve().parents[2] / 'atelier' / 'web' / 'atelier.html'


class LogoHome(unittest.TestCase):
    def test_logo_links_home_without_query(self):
        s = HTML.read_text(encoding='utf-8')
        m = re.search(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>\s*<h1 class="mark"', s)
        self.assertIsNotNone(m, '로고가 링크가 아니다')
        self.assertEqual(m.group(1), '/')


if __name__ == '__main__':
    unittest.main()
