"""형식 정본(FORMATS.md · formats/*.schema.json) 시험 — Schema 의 src · ev 가 trace.py · trace.md 와 같은가, 실제로 만든 줄이 Schema 를 만족하는가.
표준 라이브러리만. 간단 검사기는 type · required · enum · pattern · min/max · items · $ref(같은 폴더 Schema) 만 본다."""
import json
import re
import tempfile
import unittest
from pathlib import Path

import support as S
from kokbar_server import trace as T

FORGE = S.KOKBAR.parent
FORMATS = FORGE / 'formats'
TRACE_MD = S.KOKBAR / 'docs' / 'trace.md'


def load(name):
    return json.loads((FORMATS / name).read_text(encoding='utf-8'))


def check(v, sch, path='$'):
    """어긋난 곳 글 목록 (비면 통과)"""
    if '$ref' in sch:
        return check(v, load(sch['$ref']), path)
    errs = []
    if 'enum' in sch and v not in sch['enum']:
        errs.append(f'{path}: {v!r} 은 enum 밖')
    t = sch.get('type')
    if t:
        ok = {'object': isinstance(v, dict), 'array': isinstance(v, list), 'string': isinstance(v, str),
              'boolean': isinstance(v, bool),
              'integer': isinstance(v, int) and not isinstance(v, bool)}[t]
        if not ok:
            return errs + [f'{path}: {t} 아님 ({v!r})']
    if isinstance(v, str) and 'pattern' in sch and not re.search(sch['pattern'], v):
        errs.append(f'{path}: 꼴이 안 맞음 {v!r}')
    if isinstance(v, int) and not isinstance(v, bool):
        if 'minimum' in sch and v < sch['minimum']:
            errs.append(f'{path}: {v} < 최솟값')
        if 'maximum' in sch and v > sch['maximum']:
            errs.append(f'{path}: {v} > 최댓값')
    if isinstance(v, list):
        if 'minItems' in sch and len(v) < sch['minItems']:
            errs.append(f'{path}: 항목 부족 {len(v)}')
        if 'maxItems' in sch and len(v) > sch['maxItems']:
            errs.append(f'{path}: 항목 넘침 {len(v)}')
        for i, x in enumerate(v):
            errs += check(x, sch.get('items', {}), f'{path}[{i}]')
    if isinstance(v, dict):
        for k in sch.get('required', []):
            if k not in v:
                errs.append(f'{path}: 필수 칸 {k} 없음')
        for k, sub in sch.get('properties', {}).items():
            if k in v:
                errs += check(v[k], sub, f'{path}.{k}')
    return errs


def md_table(heading_start, col=0):
    """trace.md 에서 `### <heading_start>` 아래 첫 표의 첫 칸(백틱 안 값들)"""
    text = TRACE_MD.read_text(encoding='utf-8')
    i = text.index('### ' + heading_start)
    out = []
    for line in text[i:].split('\n')[1:]:
        if line.startswith('#') and out:
            break
        m = re.match(r'\|\s*`([^`]+)`\s*\|', line)
        if m:
            out.append(m.group(1))
    return out


class SchemaVsCode(unittest.TestCase):

    def setUp(self):
        self.line = load('forge.trace.1.schema.json')

    def test_fields_same_as_code(self):
        self.assertEqual(list(self.line['properties']), list(T.FIELDS))

    def test_src_enum_same_as_code(self):
        self.assertEqual(self.line['properties']['src']['enum'], list(T.SRCS))

    def test_ev_enum_same_as_code(self):
        self.assertEqual(self.line['properties']['ev']['enum'], list(T.EVENTS))

    def test_fields_same_as_trace_md(self):
        self.assertEqual(md_table('칸 표'), list(self.line['properties']))

    def test_ev_same_as_trace_md(self):
        """trace.md ev 표의 ev(「card.source 의 why」 같은 설명 줄은 뺀다)"""
        names = md_table('ev 표')
        self.assertEqual(sorted(set(names)), sorted(self.line['properties']['ev']['enum']))

    def test_src_same_as_trace_md(self):
        text = TRACE_MD.read_text(encoding='utf-8')
        row = next(l for l in text.split('\n') if l.startswith('| `src` |'))
        self.assertEqual(re.findall(r'`([a-z]+)`', row)[1:], self.line['properties']['src']['enum'])


class WrittenLines(unittest.TestCase):

    def test_built_lines_satisfy_schema(self):
        sch = load('forge.trace.1.schema.json')
        full = {'id': 'a1b2', 'cid': 'c-9f', 'ok': True, 'st': 200, 'why': 'origin', 'ms': 12, 'v': '1.0.46', 'o': '127.0.0.1:5173', 'n': 3, 'bt': 1765432100000}
        n = 0
        for src in T.SRCS:
            for ev in T.EVENTS:
                for f in (full, {}):
                    r = T.build(1765432100123, src, ev, f)
                    self.assertIsNotNone(r)
                    self.assertEqual(check(r, sch), [], (src, ev))
                    self.assertEqual(check(json.loads(T.line_of(r)), sch), [])
                    n += 1
        self.assertGreater(n, 100)

    def test_unknown_src_ev_not_written(self):
        self.assertIsNone(T.build(1, 'xx', 'send.ok', {}))
        self.assertIsNone(T.build(1, 'rx', 'no.such', {}))

    def test_checker_rejects_bad(self):
        sch = load('forge.trace.1.schema.json')
        for bad in ({'t': 1, 'src': 'zz', 'ev': 'send.ok'}, {'t': 1, 'src': 'rx', 'ev': 'nope'}, {'src': 'rx', 'ev': 'send.ok'},
                    {'t': 1, 'src': 'rx', 'ev': 'send.ok', 'st': 1000}, {'t': 1, 'src': 'rx', 'ev': 'send.ok', 'ok': 'yes'}):
            self.assertNotEqual(check(bad, sch), [], bad)

    def test_file_lines_and_data_response(self):
        """실제로 trace 폴더에 쓴 줄 · data() 응답이 Schema 를 만족한다"""
        with tempfile.TemporaryDirectory() as d:
            for i, ev in enumerate(('ask.recv', 'note.say', 'conn.down', 'ask.reject')):
                T.emit_file(d, ev, 'say', id='a%d' % i, ok=ev != 'conn.down', why='origin', st=403, n=2)
            day = T.days(d)[0]
            lines = (Path(d) / 'trace' / (day + '.jsonl')).read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(lines), 4)
            line_s = load('forge.trace.1.schema.json')
            for ln in lines:
                self.assertEqual(check(json.loads(ln), line_s), [])
            data = T.data(d, project='p')
            self.assertEqual(check(data, load('forge.trace-data.1.schema.json')), [])
            self.assertEqual(len(data['items']), 4)
            self.assertEqual(set(data['summary']), set(load('forge.trace-data.1.schema.json')['properties']['summary']['required']))


class FormatsDoc(unittest.TestCase):

    def test_formats_md_lists_all_names(self):
        text = (FORGE / 'FORMATS.md').read_text(encoding='utf-8')
        for name in ('forge.asks-md', 'forge.notes', 'forge.activity', 'forge.trace', 'forge.card-links', 'forge.run-kokbar', 'forge.run-atelier', 'forge.link-inbox'):
            self.assertIn('`' + name + '`', text)
        for f in FORMATS.glob('*.schema.json'):
            self.assertIn('formats/' + f.name, text)

    def test_no_local_paths_in_formats(self):
        for p in [FORGE / 'FORMATS.md', *FORMATS.glob('*')]:
            t = p.read_text(encoding='utf-8')
            for bad in ('/Us' + 'ers/', '~/Pro' + 'jects', 'Uttu' + 'Me', 'uttu' + 'me', 'cer' + 'afy'):
                self.assertNotIn(bad, t, f'{p.name}: {bad}')


if __name__ == '__main__':
    unittest.main()
