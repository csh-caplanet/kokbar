"""kokbar say — asks.md · notes.jsonl 결과. 옛 어드민 say.py · Atelier say.py 를 임시 폴더에 복사해 같은 인자로 돌린 것과 비교."""
import json
import os
import shutil
import subprocess
import sys
import unittest

import support as S
from kokbar_server import records

FIXTURE = S.FIXTURE_ASKS


def kokbar(*args, cwd=None):
    return subprocess.run(['sh', str(S.BIN), 'say', *args], capture_output=True, text=True, cwd=cwd, timeout=30)


def note_rows(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def strip_volatile(rows):
    return [{k: v for k, v in r.items() if k not in ('id', 'ts')} for r in rows]


class SayBasics(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'k'
        S.seed(self.d, FIXTURE, [])

    def tearDown(self):
        self.tmp.cleanup()

    def items(self):
        return {x['id']: x for x in records.parse_asks((self.d / 'asks.md').read_text(encoding='utf-8'))}

    def test_progress_only_notes(self):
        r = kokbar('보는 중', '--ask', 'aaaaaaaaaaa3', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.d / 'asks.md').read_text(encoding='utf-8'), FIXTURE)
        rows = note_rows(self.d / 'notes.jsonl')
        self.assertEqual(strip_volatile(rows), [{'kind': '진행', 'ask': 'aaaaaaaaaaa3', 'card': '', 'text': '보는 중'}])
        self.assertEqual(len(rows[0]['id']), 16)
        self.assertTrue(r.stdout.startswith('남김 '))

    def test_need_flag_marks_decision(self):
        # 처리하는 쪽이 내 결정을 기다린다는 명시 표시 (2026-10-28) — 막대의 「확인 필요」 가 이 칸을 본다
        r = kokbar('색을 바꾸면 겹칩니다. 이대로 할까요', '--ask', 'aaaaaaaaaaa3', '--need', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = note_rows(self.d / 'notes.jsonl')
        self.assertEqual(strip_volatile(rows), [{'kind': '진행', 'ask': 'aaaaaaaaaaa3', 'card': '', 'text': '색을 바꾸면 겹칩니다. 이대로 할까요', 'need': True}])
        self.assertEqual((self.d / 'asks.md').read_text(encoding='utf-8'), FIXTURE)

    def test_progress_question_warns(self):
        # 「진행」 인데 되묻는 말로 끝나면 경고만 한다 — 저장은 그대로
        r = kokbar('이대로 진행할까요?', '--ask', 'aaaaaaaaaaa3', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('--need', r.stderr)
        self.assertNotIn('need', note_rows(self.d / 'notes.jsonl')[0])
        r = kokbar('보는 중', '--ask', 'aaaaaaaaaaa3', '--dir', str(self.d))
        self.assertEqual(r.stderr, '')

    def test_done_marks_x_and_result(self):
        r = kokbar('색을 바꿨다 → a.scss', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        it = self.items()['aaaaaaaaaaa3']
        self.assertEqual((it['done'], it['result']), (True, '색을 바꿨다 → a.scss'))

    def test_question_result_without_x(self):
        kokbar('어느 색?', '--ask', 'aaaaaaaaaaa1', '--kind', '질문', '--dir', str(self.d))
        it = self.items()['aaaaaaaaaaa1']
        self.assertEqual((it['done'], it['result']), (False, '어느 색?'))
        kokbar('바꿨다', '--ask', 'aaaaaaaaaaa1', '--kind', '완료', '--dir', str(self.d))
        it = self.items()['aaaaaaaaaaa1']
        self.assertEqual((it['done'], it['result']), (True, '바꿨다'))   # 결과 줄은 하나로 바뀐다
        self.assertEqual((self.d / 'asks.md').read_text(encoding='utf-8').count('결과: '), 2)   # 이 항목 1 + 다른 항목 1

    def test_unknown_ask(self):
        r = kokbar('x', '--ask', 'ffffffffffff', '--kind', '완료', '--dir', str(self.d))
        self.assertEqual(r.returncode, 0)
        self.assertIn('asks.md 에 그 문의 id 가 없다', r.stdout)

    def test_separate_asks_dir_and_notes(self):
        notes = self.tmp.path / 'w' / 'notes.jsonl'
        r = kokbar('끝', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--asks-dir', str(self.d), '--notes', str(notes))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.items()['aaaaaaaaaaa3']['done'])
        self.assertEqual(len(note_rows(notes)), 1)
        self.assertEqual(note_rows(self.d / 'notes.jsonl') if (self.d / 'notes.jsonl').stat().st_size else [], [])

    def test_label(self):
        kokbar('표시', '--ask', 'aaaaaaaaaaa3', '--label', '지시', '--dir', str(self.d))
        kokbar('표시2', '--ask', 'aaaaaaaaaaa1', '--label', '문의', '--dir', str(self.d))
        self.assertEqual(json.loads((self.d / 'labels.json').read_text(encoding='utf-8')), {'aaaaaaaaaaa3': '지시', 'aaaaaaaaaaa1': '문의'})

    def test_bad_kind_and_empty(self):
        self.assertNotEqual(kokbar('x', '--kind', '끝', '--dir', str(self.d)).returncode, 0)
        self.assertNotEqual(kokbar('--dir', str(self.d)).returncode, 0)

    def test_config_from_toml(self):
        (self.tmp.path / 'kokbar.toml').write_text('[say]\nasks_dir = "k"\nnotes = "k/notes.jsonl"\n', encoding='utf-8')
        sub = self.tmp.path / 'deep' / 'er'
        sub.mkdir(parents=True)
        r = kokbar('toml', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', cwd=str(sub))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.items()['aaaaaaaaaaa3']['done'])


class SayHookAtelier(unittest.TestCase):
    """--hook + server/hooks/atelier_card.py = 옛 Atelier say.py 의 카드 상태 · state.lock"""

    def setUp(self):
        self.tmp = S.TempDir()
        self.w = self.tmp.path / 'workbench'
        S.seed(self.w / 'asks', FIXTURE, None)
        self.hook = f'{sys.executable} -B {S.SERVER / "hooks" / "atelier_card.py"} --dir {self.w}'

    def tearDown(self):
        self.tmp.cleanup()

    def run_new(self, *a):
        return kokbar(*a, '--asks-dir', str(self.w / 'asks'), '--notes', str(self.w / 'notes.jsonl'), '--hook', self.hook)

    def test_card_state(self):
        r = self.run_new('고쳤다', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--card', 'c7', '--state', '확인대기')
        self.assertEqual(r.returncode, 0, r.stderr)
        st = json.loads((self.w / 'state.json').read_text(encoding='utf-8'))
        self.assertEqual({k: v for k, v in st['c7'].items() if k != 'at'}, {'state': '확인대기', 'by': '세션', 'note': '고쳤다'})
        self.assertTrue((self.w / 'state.lock').exists())
        self.assertEqual(note_rows(self.w / 'notes.jsonl')[0]['card'], 'c7')

    def test_state_only(self):
        r = self.run_new('--card', 'c8', '--state', '보류')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((self.w / 'state.json').read_text(encoding='utf-8'))['c8']['state'], '보류')
        self.assertFalse((self.w / 'notes.jsonl').exists())

    def test_bad_state_stops_before_asks_md(self):
        r = self.run_new('끝', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--card', 'c9', '--state', '이상')
        self.assertEqual(r.returncode, 2)
        self.assertEqual((self.w / 'asks' / 'asks.md').read_text(encoding='utf-8'), FIXTURE)


@unittest.skipUnless(S.OLD_SAY_ADMIN.is_file() and S.OLD_SAY_ATELIER.is_file(), '옛 say.py 가 없다')
class SayGolden(unittest.TestCase):
    """옛 say.py 를 임시 폴더로 복사해(원본은 읽기만) 같은 순서로 돌리고 결과 파일을 비교한다."""

    SEQ = [('보는 중', 'aaaaaaaaaaa3', '진행'), ('어느 쪽?', 'aaaaaaaaaaa1', '질문'), ('바꿨다\n두 줄', 'aaaaaaaaaaa1', '완료'),
           ('끝', 'aaaaaaaaaaa3', '완료'), ('다시 봄', 'aaaaaaaaaaa2', '완료')]

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_admin_say_same_bytes(self):
        old, new = self.tmp.path / 'old', self.tmp.path / 'new'
        S.seed(old, FIXTURE, None)
        S.seed(new, FIXTURE, None)
        shutil.copy(S.OLD_SAY_ADMIN, old / 'say.py')
        for text, ask, kind in self.SEQ:
            r1 = subprocess.run([sys.executable, '-B', str(old / 'say.py'), text, '--ask', ask, '--kind', kind], capture_output=True, text=True)
            r2 = kokbar(text, '--ask', ask, '--kind', kind, '--dir', str(new))
            self.assertEqual((r1.returncode, r2.returncode), (0, 0), r1.stderr + r2.stderr)
        self.assertEqual((old / 'asks.md').read_text(encoding='utf-8'), (new / 'asks.md').read_text(encoding='utf-8'))
        self.assertEqual(strip_volatile(note_rows(old / 'notes.jsonl')), strip_volatile(note_rows(new / 'notes.jsonl')))

    def test_atelier_say_same_meaning(self):
        old, new = self.tmp.path / 'old', self.tmp.path / 'new'
        for w in (old, new):
            S.seed(w / 'asks', FIXTURE, None)
        shutil.copy(S.OLD_SAY_ATELIER, old / 'say.py')
        hook = f'{sys.executable} -B {S.SERVER / "hooks" / "atelier_card.py"} --dir {new}'
        seq = [(t, a, k, ['--card', 'c1', '--state', '처리중']) for t, a, k in self.SEQ[:2]] + \
              [(t, a, k, ['--card', 'c1', '--state', '확인대기']) for t, a, k in self.SEQ[2:]]
        for text, ask, kind, extra in seq:
            r1 = subprocess.run([sys.executable, '-B', str(old / 'say.py'), text, '--ask', ask, '--kind', kind, *extra], capture_output=True, text=True)
            r2 = kokbar(text, '--ask', ask, '--kind', kind, *extra, '--asks-dir', str(new / 'asks'), '--notes', str(new / 'notes.jsonl'), '--hook', hook)
            self.assertEqual((r1.returncode, r2.returncode), (0, 0), r1.stderr + r2.stderr)
        # 옛 Atelier say 는 결과 줄 뒤 빈 줄을 지운다 — 바이트 대신 읽은 뜻(parse_asks)을 비교한다
        p1 = records.parse_asks((old / 'asks' / 'asks.md').read_text(encoding='utf-8'))
        p2 = records.parse_asks((new / 'asks' / 'asks.md').read_text(encoding='utf-8'))
        self.assertEqual(p1, p2)
        self.assertEqual(strip_volatile(note_rows(old / 'notes.jsonl')), strip_volatile(note_rows(new / 'notes.jsonl')))
        s1 = json.loads((old / 'state.json').read_text(encoding='utf-8'))
        s2 = json.loads((new / 'state.json').read_text(encoding='utf-8'))
        for s in (s1, s2):
            for v in s.values():
                v.pop('at')
        self.assertEqual(s1, s2)


if __name__ == '__main__':
    unittest.main()
