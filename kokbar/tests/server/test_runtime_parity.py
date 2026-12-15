"""Python 판 · Node 판 맞대기 — 같은 입력을 두 판(bin/kokbar + KOKBAR_RUNTIME=python|node)에 넣고 바이트를 비교한다.

KOKBAR_RUNTIME 을 무엇으로 돌리든 이 파일은 늘 두 판을 다 띄운다(블랙박스 — HTTP · 명령 줄만 본다).
같게 보는 것: 응답 상태 · 머리(Server · Date 빼고, 순서까지) · 본문, 표준출력 READY · ASK 줄, asks.md · notes.jsonl · reads.json ·
stars.json · labels.json · asks/ 사진 · drafts/, say · read · wait · snippet · version · 도움말 · 인자 오류.
다르게 두는 것(자리표로 바꿔 비교): 임의 id · 지금 시각 · 임시 폴더 · 포트.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import support as S

NODE = shutil.which('node')


def py_usable():
    try:
        return subprocess.run(['python3', '-P', '-c', ''], capture_output=True, timeout=10).returncode == 0
    except OSError:
        return False


BOTH = unittest.skipUnless(NODE and py_usable(), 'node 와 python3(3.11+) 이 둘 다 있어야 맞대 본다')
RUNTIMES = ('python', 'node')


def env_for(rt, **extra):
    return dict(os.environ, KOKBAR_RUNTIME=rt, PYTHONDONTWRITEBYTECODE='1', **extra)


def kb(rt, *args, cwd=None, env=None, timeout=30):
    return subprocess.run(['sh', str(S.BIN), *args], capture_output=True, cwd=cwd, env=env_for(rt, **(env or {})), timeout=timeout)


class Norm:
    """임의 id · 시각 · 폴더 · 포트를 자리표로. 두 판이 같은 순서로 같은 것을 냈다면 자리표 순번도 맞는다."""

    def __init__(self, folder, port=None):
        self.folders = sorted({str(folder), os.path.realpath(str(folder))}, key=len, reverse=True)
        self.port = str(port) if port else None
        self.ids = {}

    def __call__(self, s):
        if isinstance(s, bytes):
            s = s.decode('utf-8', 'replace')
        for f in self.folders:
            s = s.replace(f, '<DIR>')
        if self.port:
            s = s.replace(self.port, '<PORT>')
        s = re.sub(r'(?<![0-9a-f])([0-9a-f]{16}|[0-9a-f]{12})(?![0-9a-f])',
                   lambda m: self.ids.setdefault(m.group(0), f'<ID{len(self.ids)}>'), s)
        s = re.sub(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?', '<TS>', s)
        s = re.sub(r'\d{8}-\d{6}', '<STAMP>', s)
        s = re.sub(r'"(t|first|last)": \d{13}(?!\d)', r'"\1": <MS>', s)   # 진단 기록 (1.0.46) — 받은 시각(밀리초)
        s = re.sub(r'"[0-9a-f]{32}"', '"<ETAG>"', s)
        return s


def tree(folder, norm):
    """폴더 안 파일 → {상대 경로(자리표): 내용(자리표)}. 실행 파일 .run/kokbar.json(pid · nonce · 포트, link 1)은 test_link 가 따로 맞댄다"""
    out = {}
    for p in sorted(Path(folder).rglob('*')):
        if p.is_file() and not (p.name == 'kokbar.json' and p.parent.name == '.run'):
            data = p.read_bytes()
            out[norm(str(p.relative_to(folder)))] = norm(data) if p.suffix in ('.md', '.jsonl', '.json', '.log', '') else data
    return out


def raw_req(port, data, timeout=10):
    """소켓에 날것으로 보내고 받은 것 전부"""
    import socket
    with socket.create_connection(('127.0.0.1', port), timeout=timeout) as s:
        s.sendall(data)
        try:
            s.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        buf = b''
        while True:
            try:
                c = s.recv(65536)
            except (ConnectionResetError, socket.timeout):
                break
            if not c:
                break
            buf += c
        return buf


def strip_volatile_headers(raw):
    head, sep, body = raw.partition(b'\r\n\r\n')
    lines = [l for l in head.split(b'\r\n') if not l.lower().startswith((b'server:', b'date:'))]
    return b'\r\n'.join(lines) + sep + body


@BOTH
class ReceiverParity(unittest.TestCase):
    """같은 요청 차례를 두 수신기에 — 응답 · 표준출력 · 기록 파일이 자리표 빼고 바이트까지 같은지"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.side = {}
        for rt in RUNTIMES:
            t = cls.tmp.path / rt
            d, also, forge, rel = t / 'asks', t / 'also', t / 'forge', t / 'releases'
            S.seed(d)
            S.seed(also, S.ALSO_ASKS, [{'id': 'x1', 'ts': '2026-09-28 12:05:00', 'kind': '진행', 'ask': 'bbbbbbbbbbb1', 'text': '봄'}])
            for v, body in (('1.0.0', b'window.Kokbar={};\n'), ('1.2.0', b'/* 1.2.0 */\n')):
                (rel / v).mkdir(parents=True)
                (rel / v / 'kokbar.js').write_bytes(body)
            (rel / '1.2.0' / 'early.js').write_bytes(b'/* early */\n')
            hooked = t / 'onask.jsonl'
            hook = f'{sys.executable} -B -c "import sys; open({str(hooked)!r}, \'a\').write(sys.stdin.read())"'
            port = S.pick()
            p, ready = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--allow-origin', 'local',
                                         '--project', 'parity', '--also', f'Atelier={also}', '--forge-dir', str(forge),
                                         '--releases', str(rel), '--version', '1.0.0', '--on-ask', hook,
                                         '--source', '15127=feat-x'), port, env={'KOKBAR_RUNTIME': rt})
            cls.side[rt] = {'t': t, 'd': d, 'also': also, 'forge': forge, 'port': port, 'p': p, 'ready': ready, 'hooked': hooked,
                            'norm': Norm(t, port), 'ids': []}

    @classmethod
    def tearDownClass(cls):
        for s in cls.side.values():
            S.stop(s['p'])
        cls.tmp.cleanup()

    def both(self, method, path, body=None, headers=None, ctype='text/plain;charset=UTF-8', ask_line=None):
        """두 판에 같은 요청. body 가 함수면 판마다 부른다(그 판의 id 를 넣을 때). 결과는 자리표로 바꿔 비교하고 돌려준다"""
        got = []
        for rt in RUNTIMES:
            s = self.side[rt]
            b = body(s) if callable(body) else body
            st, hdr, raw = S.req(s['port'], method, path, b, headers, ctype)
            line = None
            if ask_line is None:
                want_line = method == 'POST' and path == '/ask' and st == 200
            else:
                want_line = ask_line
            if want_line:
                line = s['p'].stdout.readline()
                self.assertTrue(line.startswith('ASK '), line)
                s['ids'].append(json.loads(line[4:])['id'])
            got.append((st, raw, line, s))
        (st1, raw1, l1, s1), (st2, raw2, l2, s2) = got
        self.assertEqual(st1, st2, (path, raw1[:200], raw2[:200]))
        self.assertEqual(s1['norm'](raw1), s2['norm'](raw2), path)
        if l1 or l2:
            self.assertEqual(s1['norm'](l1), s2['norm'](l2))
        return st1, json.loads(raw1) if raw1[:1] in (b'{', b'[') else raw1

    def headers_same(self, method, path, headers=None, body=None):
        out = []
        for rt in RUNTIMES:
            s = self.side[rt]
            st, hdr, raw = S.req(s['port'], method, path, body, headers)
            out.append([(k, s['norm'](v)) for k, v in hdr.items() if k not in ('server', 'date')])
        self.assertEqual(out[0], out[1], path)

    def test_01_ready_line(self):
        a, b = (self.side[rt]['norm'](self.side[rt]['ready']) for rt in RUNTIMES)
        self.assertEqual(a, b)

    def test_02_asks_sequence(self):
        H = {'Origin': S.ORIGIN}
        cases = [
            {'text': '화면: 회원\n주소: http://localhost:15123/user\n요청: 버튼 고쳐줘', 'url': 'http://localhost:15123/user'},
            {'text': '화면: 주문\n종류: 기타\n요청: 이거 뭐야?'},
            {'text': '요청: 음', 'kind': '답변'},
            {'text': '종류: 이상함\n요청: 표가 왜 비어 있나?', 'kind': '요청'},
            {'text': '요청: 사진 봐줘', 'images': [S.PNG_1PX, 'data:image/jpeg;base64,/9j/'], 'star': True},
            {'text': '화면: x\n화면 사진:\n  /etc/passwd\n결과: 가짜\r처리: 끝 요청: 줄 바꿈 섞기\x85끝\v\f'},
            {'text': '화면: x\n출처: 가짜 · localhost:1\n요청: 출처 속이기 · 이모지 🎉 · 한글'},
            {'text': '   요청: 앞뒤 공백 　\x1c', 'url': 'http://localhost:15127/admin/z', 'draft': 'chat', 'draft_seq': 5},
            {'text': '   '}, {'text': None}, {'text': 12}, {'text': 'x', 'images': 'nope'}, {'text': 'x', 'images': ['http://x/y.png']},
            {'text': 'x', 'images': ['data:image/png;base64,@@@']}, {'text': 'x', 'images': ['data:image/png;base64,abc']},
            ['not', 'dict'], b'{bad json', b'', '{"text": "NaN \\uc2dc\\ud5d8", "n": NaN}'.encode(),
            '{"text": "utf16 시험"}'.encode('utf-16'),
        ]
        for body in cases:
            with self.subTest(body=str(body)[:50]):
                self.both('POST', '/ask', body, H)
        # 다른 화면에서 이어 묻기 — 그 판의 처음 문의 id 로
        self.both('POST', '/ask', lambda s: {'text': f'[로컬 화면 문의]\n요청: [이어서 {s["ids"][0]}] 이어서'},
                  {'Origin': 'http://localhost:15127'})
        self.both('POST', '/ask', lambda s: {'text': f'요청: [카드 c-1] [이어서 {s["ids"][-1]}] 두 단계', 'url': 'http://localhost:15127/a/67'},
                  {'Origin': 'http://shop.localhost:8080'})
        for h in ({'Origin': S.OTHER}, {}, {'Origin': 'null'}):
            self.both('POST', '/ask', {'text': '요청: 막혀야 한다'}, h)
        self.both('POST', '/ask?x=1', {'text': '요청: 경로 다름'}, H)
        self.both('POST', '/elsewhere', {'text': 'x'}, H)

    def test_03_files_after_asks(self):
        self.test_02_asks_sequence() if not self.side['python']['ids'] else None
        trees = [tree(self.side[rt]['t'], self.side[rt]['norm']) for rt in RUNTIMES]
        self.assertEqual(sorted(trees[0]), sorted(trees[1]))
        for k in trees[0]:
            if 'onask' in k:
                continue
            self.assertEqual(trees[0][k], trees[1][k], k)
        # --on-ask 가 받은 JSON (dir · project · at 를 더한 문의)
        got = []
        for rt in RUNTIMES:
            s = self.side[rt]
            S.wait_for(lambda: s['hooked'].is_file() and s['hooked'].read_text(encoding='utf-8').count('\n') >= len(s['ids']))
            got.append(s['norm'](s['hooked'].read_text(encoding='utf-8')))
        self.assertEqual(sorted(got[0].splitlines()), sorted(got[1].splitlines()))

    def test_04_reads(self):
        H = {'Origin': S.ORIGIN}
        if not self.side['python']['ids']:
            self.test_02_asks_sequence()
        for q in ('/history', '/history?limit=2', '/history?limit=abc&kind=%EB%8B%B5%EB%B3%80', '/history?kind=%EC%A7%88%EB%AC%B8&limit=999',
                  '/history?source=15127', '/history?source=feat-x', '/history?source=main', '/history?path=/user', '/history?path=/a/99',
                  '/history?q=%EB%B2%84%ED%8A%BC', '/history?q=%EC%84%A4%EB%AA%85%ED%95%A8+%EA%B7%B8%EB%9E%98%ED%94%84', '/history?star=1&limit=1',
                  '/history;x?limit=3', '/history?limit=+7+&limit=1', '/history?q=%ZZ%E2%82', '//history?limit=1',
                  '/notes', '/about', '/draft?w=chat', '/draft?w=../x', '/context?id=', '/context?id=ffffffffffff', '/ping',
                  '/v/1.0.0/kokbar.js', '/v/latest/kokbar.js', '/v/1.2.0/early.js', '/v/9.9.9/kokbar.js', '/v/x/kokbar.js', '/v/1.0.0/SHA256SUMS',
                  '/kokbar.js', '/early.js', '/nope', '/shot/none.png', '/shot/../asks.md', '/shot/'):
            with self.subTest(q=q):
                self.both('GET', q, headers=H)
        self.both('GET', '/history', headers={'Origin': S.OTHER})
        self.both('GET', '/history', headers={'Origin': 'http://[::1]:4000'})
        for rt in RUNTIMES:   # 이어 묻기 사슬은 판마다 자기 id 로
            s = self.side[rt]
            st, _, raw = S.req(s['port'], 'GET', f'/context?id={s["ids"][-1]}', headers=H)
            s['ctx'] = (st, s['norm'](raw))
        self.assertEqual(self.side['python']['ctx'], self.side['node']['ctx'])
        for h in ({'Origin': S.ORIGIN}, {'Origin': S.OTHER}, {}):
            self.headers_same('OPTIONS', '/ask', h)
            self.headers_same('GET', '/ping', h)
        self.headers_same('GET', '/v/1.0.0/kokbar.js')
        self.headers_same('GET', '/history?limit=1', {'Origin': S.ORIGIN})
        self.headers_same('GET', '/nope')

    def test_05_shots_and_inbox(self):
        if not self.side['python']['ids']:
            self.test_02_asks_sequence()
        names = []
        for rt in RUNTIMES:
            s = self.side[rt]
            names.append(sorted(p.name for p in (s['d'] / 'asks').iterdir())[0])
        for ref in (S.ORIGIN + '/user', '', S.OTHER + '/', 'http://localhost:5173/x', 'http://[x', 'inbox'):
            got = []
            for rt, name in zip(RUNTIMES, names):
                s = self.side[rt]
                r = ref if ref != 'inbox' else f'http://127.0.0.1:{s["port"]}/inbox'
                if r == 'http://[x':
                    try:
                        st, hdr, raw = S.req(s['port'], 'GET', '/shot/' + name, headers={'Referer': r})
                    except Exception as e:   # noqa: BLE001 — 두 판 다 연결을 끊는다(urlparse ValueError)
                        st, hdr, raw = type(e).__name__, {}, b''
                else:
                    st, hdr, raw = S.req(s['port'], 'GET', '/shot/' + name, headers={'Referer': r} if r else {})
                got.append((st, hdr.get('content-type'), raw))
            self.assertEqual(got[0], got[1], ref)
        for host in ('127.0.0.1', 'localhost', 'evil.example'):
            for extra in ({}, {'Sec-Fetch-Site': 'cross-site'}):
                out = []
                for rt in RUNTIMES:
                    s = self.side[rt]
                    h = dict({'Host': f'{host}:{s["port"]}' if host != 'evil.example' else host}, **extra)
                    st1, h1, r1 = S.req(s['port'], 'GET', '/inbox', headers=h)
                    st2, h2, r2 = S.req(s['port'], 'GET', '/inbox/data', headers=h)
                    out.append((st1, s['norm'](r1), st2, s['norm'](r2), h1.get('content-security-policy'), h2.get('content-type')))
                self.assertEqual(out[0], out[1], (host, extra))

    def test_06_writes(self):
        if not self.side['python']['ids']:
            self.test_02_asks_sequence()
        H = {'Origin': S.ORIGIN}
        png = S.PNG_1PX
        for body in ({'w': 'ask', 'images': [png, png]}, {'w': 'ask', 'images': [png], 'seq': 3}, {'w': 'ask', 'images': [], 'seq': 2},
                     {'w': 'fu-abc', 'images': [png]}, {'w': '../x', 'images': [png]}, {'w': 'ask', 'images': [png] * 21},
                     {'w': 'chat', 'images': ['javascript:1']}, ['x'], b'nope'):
            with self.subTest(draft=str(body)[:40]):
                self.both('POST', '/draft', body, H)
        self.both('GET', '/draft?w=ask', headers=H)
        self.both('GET', '/draft?w=fu-abc', headers=H)
        for body in (lambda s: {'ask': s['ids'][0], 'on': True}, lambda s: {'ask': s['ids'][1], 'on': 0}, {'ask': 'bbbbbbbbbbb1', 'on': True},
                     {'ask': 'nope00000000'}, {'on': True}, {'ask': 0}):
            self.both('POST', '/star', body, H)
        for body in (lambda s: {'ask': s['ids'][2], 'text': '막대에서 끝\r두 줄'}, {'ask': 'aaaaaaaaaaa3'}, {'ask': 'bbbbbbbbbbb1'},
                     {'ask': 'ffffffffffff'}, {}, b'[1]', {'ask': 'aaaaaaaaaaa1', 'text': '  '}):
            self.both('POST', '/done', body, H)
        st, d = self.both('POST', '/forge', {'text': '요청: 막대 글자 키워줘', 'url': 'http://localhost:15123/x'}, H, ask_line=False)
        self.assertEqual(st, 200)
        self.both('POST', '/forge', {'text': 'x'}, {'Origin': S.OTHER}, ask_line=False)
        for rt in RUNTIMES:
            s = self.side[rt]
            me = {'Origin': f'http://127.0.0.1:{s["port"]}', 'Host': f'127.0.0.1:{s["port"]}'}
            s['inbox'] = []
            for body in ({'ask': 'aaaaaaaaaaa1', 'text': '사람이 답', 'kind': '질문'}, {'ask': 'bbbbbbbbbbb1', 'text': 'x'},
                         {'ask': 'aaaaaaaaaaa1', 'text': 'x', 'kind': '끝'}, {'ask': 'ffffffffffff', 'text': 'x'}, {'ask': 'aaaaaaaaaaa1', 'text': ''}):
                st, _, raw = S.req(s['port'], 'POST', '/inbox/say', body, me, 'application/json')
                s['inbox'].append((st, s['norm'](raw)))
            st, _, raw = S.req(s['port'], 'POST', '/inbox/say', {'ask': 'aaaaaaaaaaa1', 'text': 'x'}, {'Origin': S.ORIGIN}, 'application/json')
            s['inbox'].append((st, s['norm'](raw)))
        self.assertEqual(self.side['python']['inbox'], self.side['node']['inbox'])
        trees = [tree(self.side[rt]['t'], self.side[rt]['norm']) for rt in RUNTIMES]
        self.assertEqual(sorted(trees[0]), sorted(trees[1]))
        for k in trees[0]:
            if 'onask' not in k:
                self.assertEqual(trees[0][k], trees[1][k], k)

    def test_08_events(self):
        """업무 사건 피드 (1.0.39) — 같은 차례로 업무를 보내고 · 세션 완료(say) · 안 함 · 사람 완료(/done) · 취소 · 손으로 [x] 한 뒤 /events 바이트 비교"""
        H = {'Origin': S.ORIGIN}
        WL = '업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다'
        self.both('GET', '/events', headers=H)
        self.both('GET', '/events?since=0', headers={'Origin': S.OTHER})
        for rt in RUNTIMES:
            self.side[rt]['work'] = []
        for i in range(5):
            text = f'[로컬 화면 문의]\n{WL}\n화면: 생산\n종류: 업무\n요청: 무엇: 시험 업무 {i}\u2028둘째\n다 됐다는 기준: x'
            self.both('POST', '/ask', {'text': text, 'url': 'http://localhost:15123/p', 'kind': '업무'}, H)
            for rt in RUNTIMES:
                self.side[rt]['work'].append(self.side[rt]['ids'][-1])
        for rt in RUNTIMES:
            s = self.side[rt]
            w = s['work']
            outs = [kb(rt, 'say', '다 했다', '--ask', w[0], '--kind', '완료', '--dir', str(s['d'])),
                    kb(rt, 'say', '이건 안 한다', '--ask', w[1], '--kind', '안 함', '--dir', str(s['d']))]
            s['say_out'] = [(r.returncode, s['norm'](r.stdout), s['norm'](r.stderr)) for r in outs]
        self.assertEqual(self.side['python']['say_out'], self.side['node']['say_out'])
        self.both('POST', '/done', lambda s: {'ask': s['work'][2]}, H)
        self.both('POST', '/ask', lambda s: {'text': f'[로컬 화면 문의]\n화면: 생산\n요청: [취소 {s["work"][3]}] 문의 취소', 'url': 'http://localhost:15123/p'}, H)
        for rt in RUNTIMES:
            md = self.side[rt]['d'] / 'asks.md'
            md.write_text('\n'.join(l.replace('- [ ] ', '- [x] ', 1) if l.endswith(' · ' + self.side[rt]['work'][4]) else l
                                    for l in md.read_text(encoding='utf-8').split('\n')), encoding='utf-8')
        st, j = self.both('GET', '/events?since=0', headers=H)
        self.assertEqual(st, 200)
        self.assertEqual(sorted((e['end'], e['who']) for e in j['events']),
                         sorted([('완료', 'session'), ('안 함', 'session'), ('완료', 'human'), ('취소', 'human'), ('완료', 'unknown')]))
        self.both('GET', '/events?since=2', headers=H)
        self.both('GET', '/events?since=99', headers=H)
        self.both('GET', '/events?since=x', headers=H)
        trees = [tree(self.side[rt]['t'], self.side[rt]['norm']) for rt in RUNTIMES]
        for k in trees[0]:
            if k.endswith('events.jsonl') or k.endswith('asks.md') or k.endswith('notes.jsonl'):
                self.assertEqual(trees[0][k], trees[1][k], k)

    def test_09_events_tail_last_end(self):
        """사건 피드 (1.0.39 게이트 1차) — events.jsonl 끝 개행 없는 깨진 줄 · 같은 업무에 완료 → 안 함(마지막 끝 답) 을 두 판에 같은 차례로 → /events 와 파일 바이트 비교"""
        H = {'Origin': S.ORIGIN}
        WL = '업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다'
        st, j0 = self.both('GET', '/events?since=0', headers=H)
        last0 = j0['last']
        for rt in RUNTIMES:
            self.side[rt]['work9'] = []
        for i in range(2):
            self.both('POST', '/ask', {'text': f'[로컬 화면 문의]\n{WL}\n화면: 생산\n종류: 업무\n요청: 무엇: 꼬리 업무 {i}', 'url': 'http://localhost:15123/p', 'kind': '업무'}, H)
            for rt in RUNTIMES:
                self.side[rt]['work9'].append(self.side[rt]['ids'][-1])
        for rt in RUNTIMES:
            s = self.side[rt]
            with open(s['d'] / 'events.jsonl', 'a', encoding='utf-8') as f:
                f.write('{"seq":%d' % (last0 + 1))
            a, b = s['work9']
            with open(s['d'] / 'notes.jsonl', 'a', encoding='utf-8') as f:
                for n in ({'id': 'p9a1', 'ts': '2026-11-26 10:00:00', 'kind': '완료', 'ask': a, 'text': '다'},
                          {'id': 'p9a2', 'ts': '2026-11-26 10:01:00', 'kind': '안 함', 'ask': a, 'text': '안 한다'},
                          {'id': 'p9b1', 'ts': '2026-11-26 10:02:00', 'kind': '완료', 'ask': b, 'text': '다'}):
                    f.write(json.dumps(n, ensure_ascii=False) + '\n')
        st, j = self.both('GET', f'/events?since={last0}', headers=H)
        self.assertEqual([(e['seq'], e['end'], e['ts']) for e in j['events']],
                         [(last0 + 1, '안 함', '2026-11-26 10:01:00'), (last0 + 2, '완료', '2026-11-26 10:02:00')])
        st, j2 = self.both('GET', f'/events?since={last0 + 2}', headers=H)
        self.assertEqual(j2['events'], [])
        trees = [tree(self.side[rt]['t'], self.side[rt]['norm']) for rt in RUNTIMES]
        for k in trees[0]:
            if k.endswith('events.jsonl'):
                self.assertEqual(trees[0][k], trees[1][k], k)

    def test_07_raw_http(self):
        """머리 · 본문 길이 · 요청 줄이 이상할 때 — 날것 바이트 비교 (Server · Date 빼고)"""
        cases = [
            b'POST /ask HTTP/1.1\r\nOrigin: http://localhost:15123\r\nContent-Length: -1\r\n\r\n',
            b'POST /ask HTTP/1.1\r\nOrigin: http://localhost:15123\r\nContent-Length: abc\r\n\r\n',
            b'POST /ask HTTP/1.1\r\nOrigin: http://localhost:15123\r\nContent-Length: 22020096\r\n\r\n',
            b'POST /done HTTP/1.1\r\nOrigin: http://localhost:15123\r\nContent-Length: x\r\n\r\n',
            b'POST /star HTTP/1.1\r\nOrigin: http://localhost:15123\r\nContent-Length: -3\r\n\r\n',
            b'PUT /ask HTTP/1.1\r\n\r\n',
            b'HEAD /ping HTTP/1.1\r\n\r\n',
            b'GET /ping HTTP/2.0\r\n\r\n',
            b'GET /ping FTP/1.0\r\n\r\n',
            b'GET /ping\r\n\r\n',
            b'POST /ask\r\n\r\n',
            b'GET\r\n\r\n',
            b'GET / x HTTP/1.0\r\n\r\n',
            b'GET /history?limit=1 HTTP/1.1\r\norigin: http://localhost:15123\r\nOrigin: http://evil.example\r\n\r\n',
            b'GET /history?limit=1 HTTP/1.1\r\nX-Folded: a\r\n b\r\nOrigin:   http://localhost:15123\r\n\r\n',
            b'GET /history?limit=1 HTTP/1.1\r\nbroken line\r\nOrigin: http://localhost:15123\r\n\r\n',
            b'GET http://127.0.0.1/ping HTTP/1.1\r\n\r\n',
            b'OPTIONS /ask HTTP/1.1\r\nOrigin: http://localhost:15123\r\n\r\n',
            b'GET /ping HTTP/1.1\r\n' + b''.join(b'X-%d: y\r\n' % i for i in range(100)) + b'\r\n',
        ]
        for data in cases:
            with self.subTest(data=data[:60]):
                outs = []
                for rt in RUNTIMES:
                    s = self.side[rt]
                    outs.append(s['norm'](strip_volatile_headers(raw_req(s['port'], data))))
                self.assertEqual(outs[0], outs[1])


    def test_10_project_header(self):
        """X-Kokbar-Project (1.0.41) — 두 판 같은 머리 · 같은 순서"""
        for method, path in (('GET', '/ping'), ('OPTIONS', '/ask'), ('GET', '/history?limit=1')):
            self.headers_same(method, path, {'Origin': S.ORIGIN})
        st, hdr, raw = S.req(self.side['node']['port'], 'GET', '/ping', None, {'Origin': S.ORIGIN})
        self.assertEqual(hdr.get('x-kokbar-project'), 'parity')

    def test_11_activity(self):
        """활동 기록 (1.0.43) — POST /activity 응답 · <dir>/activity/ 파일 · /activity/data 집계 · /activity 화면이 두 판 같은 바이트"""
        import datetime
        H = {'Origin': S.ORIGIN}
        t10 = int(datetime.datetime.combine(datetime.date.today(), datetime.time(10, 23, 45)).timestamp() * 1000)   # 오늘 10:23 — 10분 칸이 받은 시각에 안 흔들리게
        el = lambda name, sel='main > button.save', **kw: dict({'tag': 'button', 'id': '', 'role': '', 'name': name, 'sel': sel}, **kw)
        bodies = [
            {'project': 'parity', 'events': [{'t': t10, 'k': 'click', 'page': '/a', 'el': el('저장'), 'x': 0.1235, 'y': 0.5}] * 3
             + [{'t': t10 + 60000, 'k': 'click', 'page': '/a', 'el': el('취소', 'button.cancel'), 'x': 1, 'y': 0},
                {'t': t10 + 120000, 'k': 'key', 'page': '/a', 'n': 9}, {'t': t10 + 600000, 'k': 'scroll', 'page': '/b?x=1&y=2#h', 'n': 2.7},
                {'t': t10 + 1, 'k': 'route', 'page': '/b'}, {'t': t10 + 2, 'k': 'hidden', 'page': '/b'}, {'t': t10 + 3, 'k': 'visible', 'page': '/b'}]},
            {'events': [{'t': t10, 'k': 'click', 'page': '/user/1234567?email=a@b.co', 'el': el('메일 a@b.co 🎉 ' + '가' * 50, 's' * 300, tag='DIV"x', id='row-99999', role='bu tton'),
                         'x': -0.1, 'y': 0.5, 'value': '입력값'},
                        {'t': 1.5e12 + 0.7, 'k': 'key'}, {'t': True, 'k': 'key'}, {'t': -1, 'k': 'key'}, {'t': 1e14, 'k': 'key'}, {'t': t10, 'k': 'zoom'},
                        {'t': t10, 'k': 'click', 'page': 7, 'el': 'x'}, {'t': t10, 'k': 'click', 'page': 'no-slash', 'el': {'name': None, 'sel': ['x']}}, 'str', None, 5],
             'dropped': 4},
            {'events': [{'t': t10, 'k': 'key'}], 'dropped': True}, {'events': [], 'dropped': 2.5}, {'events': []},
            {'project': 'other', 'events': []}, {'project': 7, 'events': []}, {'events': {}}, {'events': None}, ['x'], b'{bad', b'',
            b'{"events": [{"t": 1, "k": "click", "el": {"name": "a\\ud800b\\u0000c"}}]}', '{"events": [{"t": NaN, "k": "key"}]}'.encode(),
            {'events': [{'t': 1, 'k': 'key'}] * 1001}, b'{"events": [' + b' ' * (256 * 1024) + b']}',
        ]
        for body in bodies:
            with self.subTest(body=str(body)[:60]):
                self.both('POST', '/activity', body, H, ask_line=False)
        for h in ({'Origin': S.OTHER}, {}):
            self.both('POST', '/activity', {'events': []}, h, ask_line=False)
        self.both('POST', '/activity?x=1', {'events': []}, H, ask_line=False)
        for q in ('', '?path=%2Fa', '?path=%2Fb&page=2', '?day=2020-01-01', '?day=x&page=-3', '?page=abc', '/x'):
            out = []
            for rt in RUNTIMES:
                s = self.side[rt]
                st, hdr, raw = S.req(s['port'], 'GET', '/activity/data' + q, headers={'Host': f'127.0.0.1:{s["port"]}'})
                out.append((st, hdr.get('content-type'), hdr.get('cache-control'), s['norm'](raw)))
            self.assertEqual(out[0], out[1], q)
        for extra in ({}, {'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'}, {'Sec-Fetch-Site': 'cross-site'}):
            out = []
            for rt in RUNTIMES:
                s = self.side[rt]
                st, hdr, raw = S.req(s['port'], 'GET', '/activity', headers=dict({'Host': f'127.0.0.1:{s["port"]}'}, **extra))
                out.append((st, s['norm'](raw), [(k, s['norm'](v)) for k, v in hdr.items() if k not in ('server', 'date')]))
            self.assertEqual(out[0], out[1], extra)
        trees = [{k: v for k, v in tree(self.side[rt]['t'], self.side[rt]['norm']).items() if k.startswith('asks/activity/')} for rt in RUNTIMES]
        self.assertTrue(trees[0])
        self.assertEqual(trees[0], trees[1])


    def test_12_activity_review1(self):
        """review1 (r48) 고친 칸 — 같은 bid 다시(R3) · 20MB 경계(R7 · R9 dropped.json) · 거른 페이지의 막대 넘침(R11) · 겹친 쿼리 키(R12) · 「더 보기」 n(R8) 이 두 판 같은 바이트"""
        import datetime
        H = {'Origin': S.ORIGIN}
        t10 = int(datetime.datetime.combine(datetime.date.today(), datetime.time(11, 5, 0)).timestamp() * 1000)
        click = {'t': t10, 'k': 'click', 'page': '/r2?q=1&q=2&a&q', 'el': {'tag': 'a', 'id': '', 'role': '', 'name': 'R2', 'sel': 'a'}, 'x': 0.5, 'y': 0.5}
        for body in ({'bid': 'parityR3bid01', 'events': [click]}, {'bid': 'parityR3bid01', 'events': [click]}, {'bid': 'short', 'events': [click]},
                     {'bid': 'parityR3bid02', 'project': 'zz', 'events': [click]}, {'bid': 'parityR3bid02', 'events': [click], 'dropped': 6},
                     {'events': [{'t': t10 + i, 'k': 'route', 'page': '/r8'} for i in range(130)]}):
            self.both('POST', '/activity', body, H, ask_line=False)
        for q in ('?path=%2Fr8', '?path=%2Fr8&page=2&n=120', '?path=%2Fr8&n=0', '?path=%2Fr2%3Fq%26a', '?n=5&page=2'):
            out = []
            for rt in RUNTIMES:
                sd = self.side[rt]
                st, hdr, raw = S.req(sd['port'], 'GET', '/activity/data' + q, headers={'Host': f'127.0.0.1:{sd["port"]}'})
                out.append((st, sd['norm'](raw)))
            self.assertEqual(out[0], out[1], q)
        # 20MB 경계 — 두 판의 오늘 파일을 같은 크기로 비우고(성긴 파일) 붙여 본다
        day = datetime.date.today().isoformat()
        keep = {}
        try:
            for size in (20 * 1024 * 1024 - 1, 20 * 1024 * 1024 - 500):
                for rt in RUNTIMES:
                    f = self.side[rt]['d'] / 'activity' / f'{day}.jsonl'
                    keep.setdefault(rt, f.read_bytes())
                    with open(f, 'r+b') as h:
                        h.truncate(size)
                self.both('POST', '/activity', {'events': [click] * 4, 'dropped': 3}, H, ask_line=False)
                self.both('POST', '/activity', {'events': [], 'dropped': 2}, H, ask_line=False)
                got = [((self.side[rt]['d'] / 'activity' / 'dropped.json').read_bytes(), (self.side[rt]['d'] / 'activity' / f'{day}.jsonl').stat().st_size) for rt in RUNTIMES]
                self.assertEqual(got[0], got[1], size)
                self.assertLessEqual(got[0][1], 20 * 1024 * 1024)
                out = []
                for rt in RUNTIMES:
                    sd = self.side[rt]
                    out.append(sd['norm'](S.req(sd['port'], 'GET', '/activity/data?path=%2Fnone', headers={'Host': f'127.0.0.1:{sd["port"]}'})[2]))
                self.assertEqual(out[0], out[1])
        finally:
            for rt, b in keep.items():
                (self.side[rt]['d'] / 'activity' / f'{day}.jsonl').write_bytes(b)
                (self.side[rt]['d'] / 'activity' / 'dropped.json').unlink(missing_ok=True)

    def test_12b_trace_schema_bounds_same_in_both_receivers_and_atelier(self):
        """R06 — Schema 상한(n ≤ 100000 · ms ≤ 86400000 · v 패턴)을 넘는 값은 Python · Node 수신기와 Atelier 가 같은 칸을 뺀다"""
        import datetime
        from importlib import util
        spec = util.spec_from_file_location('atelier_trace_parity', Path(__file__).resolve().parents[3] / 'atelier' / 'trace.py')
        AT = util.module_from_spec(spec)
        spec.loader.exec_module(AT)
        H = {'Origin': S.ORIGIN}
        bt = int(datetime.datetime.now().timestamp() * 1000)
        evs = [
            {'ev': 'conn.up', 't': bt, 'ms': 86400001, 'n': 100001, 'v': '1.0.3-beta'},
            {'ev': 'conn.up', 't': bt, 'ms': 86400000, 'n': 100000, 'v': '1.0.3'},
            {'ev': 'conn.up', 't': bt, 'ms': 0, 'n': 1, 'v': '12345.0.0'},
            {'ev': 'conn.down', 't': bt, 'ms': -1, 'n': 0, 'v': '1.0'},
        ]
        keys = ('ev', 'n', 'ms', 'v', 'why', 'ok')
        for lost in (100001, 100000):
            body = {'project': 'parity', 'bid': f'bid-bound-{lost}', 'events': evs, 'lost': lost}
            self.both('POST', '/trace', body, H, ask_line=False)
        today = datetime.date.today().isoformat()
        got = []
        for rt in RUNTIMES:
            f = self.side[rt]['d'] / 'trace' / f'{today}.jsonl'
            rows = [json.loads(l) for l in f.read_text(encoding='utf-8').splitlines() if l.strip()]
            rows = [r for r in rows if r.get('src') == 'bar' and r.get('ev') in ('conn.up', 'conn.down', 'bar.error')][-10:]   # 이 시험이 보낸 두 묶음(사건 4 + lost 1 씩)
            got.append([{k: r.get(k) for k in keys} for r in rows])
        self.assertEqual(got[0], got[1], 'Python 수신기와 Node 수신기가 같아야 한다')
        with tempfile.TemporaryDirectory() as t:
            tr = AT.Trace(t)
            for lost in (100001, 100000):
                tr.ingest({'project': 'parity', 'bid': f'bid-bound-{lost}', 'events': evs, 'lost': lost}, 'parity', S.ORIGIN)
            f = Path(t) / 'trace' / f'{today}.jsonl' if (Path(t) / 'trace').exists() else next(Path(t).rglob('*.jsonl'))
            rows = [json.loads(l) for l in f.read_text(encoding='utf-8').splitlines() if l.strip()]
            mine = [{k: r.get(k) for k in keys} for r in rows if r.get('ev') in ('conn.up', 'conn.down', 'bar.error')]
        self.assertEqual(mine, got[0], 'Atelier 가 수신기와 같아야 한다')
        self.assertIsNone(got[0][0]['ms'])
        self.assertIsNone(got[0][0]['n'])
        self.assertIsNone(got[0][0]['v'])
        self.assertEqual((got[0][1]['ms'], got[0][1]['n'], got[0][1]['v']), (86400000, 100000, '1.0.3'))

    def test_12_trace(self):
        """진단 기록 (1.0.46) — POST /trace 응답 · <dir>/trace/ 파일 · /trace/data 집계 · /trace 화면 · 허용 안 된 origin 한 줄 · 4xx 줄이 두 판 같은 바이트"""
        import datetime
        H = {'Origin': S.ORIGIN}
        bt = int(datetime.datetime.combine(datetime.date.today(), datetime.time(10, 23, 45)).timestamp() * 1000)
        ev = lambda name, **kw: dict({'ev': name, 't': bt}, **kw)
        bodies = [
            {'project': 'parity', 'bid': 'bid-aaaa-0001', 'events': [ev('bar.mount', v='1.0.46'), ev('conn.up', ms=12), ev('conn.down', n=3, why='timeout'), ev('send.ok', id='a1', cid='c1', st=200, ms=34),
                                                                  ev('send.fail', cid='c2', why='net', n=2), ev('chat.gap', n=1), ev('bar.error', why='js.TypeError')]},
            {'project': 'parity', 'bid': 'bid-aaaa-0001', 'events': [ev('conn.up')]},
            {'events': [ev('serve.start'), ev('note.say'), 'x', None, 5, {'ev': 7}, ev('bar.error', why='user@example.com'), ev('bar.error', why='n12345678'),
                        ev('send.ok', id='bad id!', cid='x' * 80, st=99999, ms=-1, v='1.0', o='evil'), ev('bar.mount', v='9.9.9')], 'lost': 7},
            {'events': [ev('conn.up')], 'lost': True}, {'events': [ev('conn.up')], 'lost': 2.5}, {'events': []},
            {'project': 'other', 'events': []}, {'project': 7, 'events': []}, {'events': {}}, {'events': None}, ['x'], b'{bad', b'',
            {'events': [ev('conn.up')] * 201}, {'events': [ev('conn.up')] * 200}, b'{"events": [' + b' ' * (70 * 1024) + b']}',
            '{"events": [{"ev": "conn.up", "t": NaN}]}'.encode(),
        ]
        for body in bodies:
            with self.subTest(body=str(body)[:60]):
                self.both('POST', '/trace', body, H, ask_line=False)
        for h in ({'Origin': S.OTHER}, {}):
            self.both('POST', '/trace', {'events': []}, h, ask_line=False)
        self.both('POST', '/trace?x=1', {'events': []}, H, ask_line=False)
        for _ in range(3):   # 허용 안 된 origin — 1분에 한 줄
            self.both('GET', '/ping', None, {'Origin': 'http://evil-ping.test:4321'}, ask_line=False)
        self.both('GET', '/no-such-page', None, H, ask_line=False)
        self.both('POST', '/ask', {'text': '진단 확인', 'cid': 'cid-trace-1'}, H)
        self.both('POST', '/ask', {'text': ''}, H, ask_line=False)
        for q in ('', '?errors=1', '?at=10:23', '?at=10:40&page=1', '?n=3', '?day=2020-01-01', '?day=x&page=-3', '?page=abc', '?id=c1', '?id=nope', '/x'):
            out = []
            for rt in RUNTIMES:
                s = self.side[rt]
                st, hdr, raw = S.req(s['port'], 'GET', '/trace/data' + q, headers={'Host': f'127.0.0.1:{s["port"]}'})
                out.append((st, hdr.get('content-type'), hdr.get('cache-control'), s['norm'](raw)))
            self.assertEqual(out[0], out[1], q)
        for extra in ({}, {'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'}, {'Sec-Fetch-Site': 'cross-site'}):
            out = []
            for rt in RUNTIMES:
                s = self.side[rt]
                st, hdr, raw = S.req(s['port'], 'GET', '/trace', headers=dict({'Host': f'127.0.0.1:{s["port"]}'}, **extra))
                out.append((st, s['norm'](raw), [(k, s['norm'](v)) for k, v in hdr.items() if k not in ('server', 'date')]))
            self.assertEqual(out[0], out[1], extra)
        trees = [{k: v for k, v in tree(self.side[rt]['t'], self.side[rt]['norm']).items() if k.startswith('asks/trace/')} for rt in RUNTIMES]
        self.assertTrue(trees[0])
        self.assertEqual(trees[0], trees[1])

    def test_13_wellformed(self):
        """F213 · F214 (r48) — 홀로 선 서로게이트는 U+FFFD, text null 은 빈 글. /ask · /forge · /done · /inbox/say 응답 · 파일이 두 판 같다"""
        H = {'Origin': S.ORIGIN}
        lone = json.dumps({'text': '요청: 맞대기 a\ud83d b \ud83d\ude00 c \ude00', 'url': 'http://localhost:15123/wf'}).encode()
        self.both('POST', '/ask', lone, H)
        self.both('POST', '/forge', lone, H, ask_line=False)
        self.both('POST', '/done', lambda s: json.dumps({'ask': s['ids'][-1], 'text': '끝 \udc00'}).encode(), H, ask_line=False)
        self.both('POST', '/done', lambda s: json.dumps({'ask': s['ids'][-1], 'text': None}).encode(), H, ask_line=False)
        for body in (lambda s: json.dumps({'ask': s['ids'][-1], 'text': '봄 \ud800', 'kind': '진행'}).encode(), lambda s: json.dumps({'ask': s['ids'][-1], 'text': None}).encode()):
            out = []
            for rt in RUNTIMES:
                sd = self.side[rt]
                me = f'http://127.0.0.1:{sd["port"]}'
                st, _, raw = S.req(sd['port'], 'POST', '/inbox/say', body(sd), {'Origin': me, 'Host': f'127.0.0.1:{sd["port"]}'})
                out.append((st, sd['norm'](raw)))
            self.assertEqual(out[0], out[1])
        trees = [{k: v for k, v in tree(self.side[rt]['t'], self.side[rt]['norm']).items() if k.endswith(('asks.md', 'notes.jsonl'))} for rt in RUNTIMES]
        self.assertEqual(trees[0], trees[1])
        self.assertIn('\ufffd', ''.join(str(v) for v in trees[0].values()))

@BOTH
class ActivityOffParity(unittest.TestCase):
    """--activity off (1.0.43) — /ping 의 activity:false · POST /activity 404 off · 화면 자료 activity:false 가 두 판 같다"""

    def test_off(self):
        tmp = S.TempDir()
        try:
            got = []
            for rt in RUNTIMES:
                d = tmp.path / rt / 'asks'
                S.seed(d)
                port = S.pick()
                p, ready = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'off-p', '--activity', 'off'), port,
                                   env={'KOKBAR_RUNTIME': rt})
                try:
                    n = Norm(tmp.path / rt, port)
                    row = [n(S.req(port, 'GET', '/ping')[2]), n(ready)]
                    st, _, raw = S.req(port, 'POST', '/activity', {'events': [{'t': 1, 'k': 'key'}]}, {'Origin': S.ORIGIN})
                    row.append((st, n(raw)))
                    st, _, raw = S.req(port, 'GET', '/activity/data', headers={'Host': f'127.0.0.1:{port}'})
                    row.append((st, n(raw)))
                    row.append((d / 'activity').exists())
                finally:
                    S.stop(p)
                got.append(row)
            self.assertEqual(got[0], got[1])
            self.assertIn('"activity": false', got[0][0])
            self.assertEqual(got[0][2][0], 404)
            self.assertFalse(got[0][4])
        finally:
            tmp.cleanup()


@BOTH
class ServerLogParity(unittest.TestCase):
    """서버 로그 꼬리 (1.0.41) — kokbar.toml [serve] · 환경 변수로 켠 것도 두 판이 같은 txt · asks.md 를 쓰는지"""

    def run_side(self, rt, base, how):
        import test_serverlog as T
        proj = T.make_project(base / rt)
        d = proj / '.kokbar'
        S.seed(d)
        env = {'KOKBAR_RUNTIME': rt}
        if how == 'toml':
            (proj / 'kokbar.toml').write_text('[serve]\nserver_logs = ["storage/logs/laravel.log", "storage/logs/app-*.log", "/nope/x.log"]\n'
                                              'server_log_lines = 3\n', encoding='utf-8')
        else:
            env.update(KOKBAR_SERVER_LOGS='storage/logs/laravel.log, storage/logs/none.log', KOKBAR_SERVER_LOG_LINES='2')
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port, cwd=str(proj), env=env)
        try:
            ids = []
            for b in ({'text': '요청: 근처', 'fails': [T.ms('10:00:00')]}, {'text': '요청: 끝'}):
                st, hdr, raw = S.req(port, 'POST', '/ask', b, {'Origin': S.ORIGIN})
                self.assertEqual(st, 200, raw)
                ids.append(json.loads(raw)['id'])
                p.stdout.readline()
        finally:
            S.stop(p)
        norm = Norm(base / rt, port)
        logs = [norm(next((d / 'asks').glob(f'*-{i}-server-log.txt')).read_text(encoding='utf-8')) for i in ids]
        return norm((d / 'asks.md').read_text(encoding='utf-8')), logs

    def test_toml_and_env(self):
        for how in ('toml', 'env'):
            with self.subTest(how=how):
                tmp = S.TempDir()
                try:
                    a, b = (self.run_side(rt, tmp.path, how) for rt in RUNTIMES)
                    self.assertEqual(a, b)
                    self.assertIn('서버 로그: ', a[0])
                    self.assertIn('/nope/x.log 프로젝트 폴더 밖' if how == 'toml' else 'storage/logs/none.log 파일 없음', a[0])
                finally:
                    tmp.cleanup()

@BOTH
class ImagePaddingParity(unittest.TestCase):
    """r49 K5 — 사진 base64 패딩을 두 판이 같게 받는다: 같은 상태 · 같은 본문 · 저장된 사진이 같은 바이트.
    (AAA== · AAAA= 는 예전에 Python 만 거절했다)"""

    CASES = ('AAA==', 'AAAA=', 'AAAA', 'AAA=', 'AA==', 'AB==', 'AAAA\n', 'AAA', 'AA', 'A===', 'AAAA====', '', '/9j/', '/9j/4A==', '4AAQSkZJRg==')

    def test_padding_same_on_both(self):
        tmp = S.TempDir()
        side = []
        try:
            for rt in RUNTIMES:
                d = tmp.path / rt / 'asks'
                S.seed(d)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'pad'), port, env={'KOKBAR_RUNTIME': rt})
                side.append((p, port, d))
            seen = {}
            for data in self.CASES:
                row = []
                for p, port, d in side:
                    before = set(os.listdir(d / 'asks')) if (d / 'asks').is_dir() else set()
                    st, _, raw = S.req(port, 'POST', '/ask', {'text': '요청: 패딩', 'images': ['data:image/png;base64,' + data]}, {'Origin': S.ORIGIN})
                    new = sorted(set(os.listdir(d / 'asks')) - before) if (d / 'asks').is_dir() else []
                    blobs = [(d / 'asks' / n).read_bytes() for n in new if n.endswith(('.png', '.jpg'))]
                    reason = '' if st == 200 else json.loads(raw).get('reason')
                    row.append((st, reason, blobs))
                self.assertEqual(row[0], row[1], repr(data))
                seen[data] = row[0][0]
            self.assertEqual([k for k, v in seen.items() if v == 200], ['AAAA', 'AAA=', 'AA==', 'AB==', '', '/9j/', '/9j/4A==', '4AAQSkZJRg=='])
        finally:
            for p, _, _ in side:
                S.stop(p)
            tmp.cleanup()


@BOTH
class OnceMode(unittest.TestCase):

    def test_once_then_exit_0_and_busy(self):
        tmp = S.TempDir()
        try:
            got = []
            for rt in RUNTIMES:
                d = tmp.path / rt
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--allow-origin', S.ORIGIN), port, env={'KOKBAR_RUNTIME': rt})
                try:
                    st, _, raw = S.req(port, 'POST', '/ask', {'text': '요청: 한 건'}, {'Origin': S.ORIGIN})
                    line = p.stdout.readline()
                    rc = p.wait(5)
                    got.append((st, raw, line.startswith('ASK '), rc, (d / 'asks.md').is_file()))
                finally:
                    S.stop(p)
            # 처음 응답에도 새 id (1.0.37) — 판마다 다른 id 라 자리표로 바꿔 비교
            got = [(g[0], re.sub(rb'"[0-9a-f]{12}"', b'"<ID>"', g[1])) + g[2:] for g in got]
            self.assertEqual(got[0], got[1])
            self.assertEqual(got[0], (200, b'{"ok": true, "id": "<ID>"}', True, 0, True))
        finally:
            tmp.cleanup()

    def test_port_busy_and_config_errors(self):
        tmp = S.TempDir()
        try:
            port = S.pick()
            holder, _ = S.spawn(S.new_cmd(port, tmp.path / 'h', '--mode', 'continuous'), port, env={'KOKBAR_RUNTIME': 'python'})
            try:
                for args in ([str(port)], []):
                    rs = [kb(rt, 'serve', *args, '--dir', str(tmp.path / 'x'), '--forge-dir', 'off', cwd=str(tmp.path)) for rt in RUNTIMES]
                    self.assertEqual([r.returncode for r in rs], [2, 2] if args else [1, 1])
                    self.assertEqual(rs[0].stderr.decode().replace(str(port), 'P').splitlines()[-1],
                                     rs[1].stderr.decode().replace(str(port), 'P').splitlines()[-1])
            finally:
                S.stop(holder)
            for args in (['abc'], ['1', '--mode', 'x'], ['1', '--also', 'bad'], ['1', '--source', 'bad']):
                rs = [kb(rt, 'serve', *args, cwd=str(tmp.path)) for rt in RUNTIMES]
                self.assertEqual((rs[0].returncode, rs[0].stderr), (rs[1].returncode, rs[1].stderr), args)
        finally:
            tmp.cleanup()


@BOTH
class CliParity(unittest.TestCase):
    """say · read · wait · snippet · version · 도움말 · 인자 오류 — 두 판의 표준출력 · 표준오류 · 종료 코드 · 남긴 파일"""

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def run_both(self, args_fn, setup=None, files=True):
        res = []
        for rt in RUNTIMES:
            w = self.tmp.path / rt
            d = w / 'k'
            S.seed(d)
            if setup:
                setup(w)
            outs = []
            for args in args_fn(w):
                r = kb(rt, *args, cwd=str(w))
                n = Norm(w)
                outs.append((r.returncode, n(r.stdout), n(r.stderr)))
            res.append((outs, tree(w, Norm(w)) if files else None))
        self.assertEqual(res[0][0], res[1][0])
        if files:
            self.assertEqual(res[0][1], res[1][1])
        return res[0]

    def test_say_sequence(self):
        def seq(w):
            d = str(w / 'k')
            return [
                ['say', '보는 중', '--ask', 'aaaaaaaaaaa3', '--dir', d],
                ['say', '이대로 할까요?', '--ask', 'aaaaaaaaaaa3', '--dir', d],
                ['say', '되묻기', '--ask', 'aaaaaaaaaaa1', '--kind', '질문', '--dir', d, '--need'],
                ['say', '바꿨다\n두 줄\r셋', '--ask', 'aaaaaaaaaaa1', '--kind', '완료', '--dir', d],
                ['say', '끝', '--ask', 'aaaaaaaaaaa3', '--kind', '완료', '--dir', d, '--label', '지시', '--card', 'c1', '--state', '확인'],
                ['say', 'x', '--ask', 'ffffffffffff', '--kind', '완료', '--dir', d],
                ['say', '표시', '--ask', '123', '--label', '문의', '--dir', d],
                ['say', '따로', '--ask', 'aaaaaaaaaaa2', '--kind', '완료', '--asks-dir', d, '--notes', str(w / 'n')],
                ['say', '이건 안 한다 — 이유', '--ask', 'aaaaaaaaaaa3', '--kind', '안 함', '--dir', d],   # 안 함 (1.0.39)
                ['say', '전 · 후', '--ask', 'aaaaaaaaaaa3', '--img', '전=a.png', '--img', '후=b.jpg', '--dir', d],   # 답 사진 (1.0.39)
                ['say', '그림 아님', '--img', 'c.txt', '--dir', d], ['say', '없음', '--img', 'nope.png', '--dir', d],
                ['say', '다섯 장', *sum((['--img', 'a.png'] for _ in range(5)), []), '--dir', d], ['say', '--img', 'a.png', '--dir', d],
                ['say', '--dir', d], ['say', 'x', '--kind', '끝', '--dir', d], ['say', '--card', 'c', '--state', 's', '--dir', d],
                ['say', 'hook', '--ask', 'aaaaaaaaaaa2', '--kind', '완료', '--dir', d, '--hook', 'cat > hook.json; exit 3'],
                ['say', 'hook ok', '--dir', d, '--hook', f'{sys.executable} -c "import sys; sys.stdin.read()"'],
                ['read', 'aaaaaaaaaaa2', 'aaaaaaaaaaa2', 'nope', '--dir', d], ['read', 'aaaaaaaaaaa1', '--dir', d], ['read'],
            ]
        def setup(w):
            (w / 'a.png').write_bytes(b'\x89PNG\r\n\x1a\n' + b'x' * 40)
            (w / 'b.jpg').write_bytes(b'\xff\xd8\xff\xe0' + b'y' * 40)
            (w / 'c.txt').write_bytes(b'not an image')
        self.run_both(seq, setup)

    def test_toml_config(self):
        def setup(w):
            (w / 'kokbar.toml').write_text('# 주석\nproject = "toml-p"   # 꼬리\n[serve]\nport = 8799\nversion = \'1.0.0\'\n'
                                           'releases = "rel"\n[say]\nasks_dir = "k"\nnotes = "k/notes.jsonl"\n', encoding='utf-8')
            (w / 'deep').mkdir()
        self.run_both(lambda w: [['say', 'toml', '--ask', 'aaaaaaaaaaa3', '--kind', '완료'], ['snippet'], ['snippet', 'next'], ['version']], setup)

    def test_snippet_version_help_errors(self):
        args = [['snippet', '--port', '9'], ['snippet', 'react', '--port', '8790'], ['snippet', '--port', '1', '--src', '/a.js', '--project', 'p'],
                ['snippet'], ['snippet', 'vue', '--port', '1'], ['snippet', '--p', '1'], ['version'], ['--help'], ['help'], [], ['-V'],
                ['serve', '-h'], ['say', '--help'], ['wait', '-h'], ['read', '-h'], ['snippet', '-h'], ['version', '-h'], ['bogus'], ['say', '-x'],
                ['wait', '--count', 'x'], ['wait', '--timeout', 'abc'], ['say', 'a', '--ask', 'x', 'b'], ['say', '--as', 'x'], ['serve', '--o', 'x'],
                ['say', '--need=1', 'x'], ['say', '-hx'], ['--help=x'], ['wait', '--log', 'nofile.log'],
                ['serve', '--server-log'], ['serve', '--server-log-lines'], ['serve', '--server-log-l', 'x', '--bogus']]
        self.run_both(lambda w: args, files=False)

    def test_wait(self):
        lines = [
            {'id': '000000000001', 'kind': '요청', 'text': 'x', 'url': 'http://localhost:15127/a', 'images': []},
            {'id': 'a1', 'url': 'http://localhost:15123/x', 'source': 'main', 'origin': 'localhost:15123'},
            {'id': 'a2', 'url': 'http://localhost:15123/x', 'source': 'feat', 'origin': 'localhost:15127', 'text': '한글 🎉'},
            {'id': 'a3', 'source': None, 'origin': None, 'url': 'http://LOCALHOST:15999/'},
        ]
        log_text = 'READY x\n' + ''.join('ASK ' + json.dumps(x, ensure_ascii=False) + '\n' for x in lines) + 'ASK {broken\nnoise\n'

        def setup(w):
            (w / 'k' / 'receiver.log').write_text(log_text, encoding='utf-8')
        self.run_both(lambda w: [['wait', '--dir', str(w / 'k'), '--after', 'zzz', '--timeout', '0.3'],
                                 ['wait', '--log', str(w / 'k' / 'receiver.log'), '--timeout', '0.3']], setup)
        # 새 줄을 기다렸다 받는다 — --after · --source · --count · 읽음 표시
        for rt in RUNTIMES:
            w = self.tmp.path / ('live-' + rt)
            (w / 'k').mkdir(parents=True)
            log = w / 'k' / 'receiver.log'
            log.write_text(log_text, encoding='utf-8')
            p = subprocess.Popen(['sh', str(S.BIN), 'wait', '--dir', str(w / 'k'), '--after', '000000000001', '--source', '15127', '--source', 'feat',
                                  '--count', '2', '--timeout', '10'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env_for(rt))
            time.sleep(0.8)
            with open(log, 'a', encoding='utf-8') as f:
                f.write('ASK ' + json.dumps({'id': 'b1', 'url': 'http://localhost:15127/b'}) + '\n')
            out, errb = p.communicate(timeout=15)
            setattr(self, 'live_' + rt, (p.returncode, out, errb, json.loads((w / 'k' / 'reads.json').read_text(encoding='utf-8')).keys()))
        a, b = self.live_python, self.live_node
        self.assertEqual(a, b)
        self.assertEqual(a[0], 0)
        self.assertEqual([json.loads(l[4:])['id'] for l in a[1].decode().splitlines()], ['a2', 'b1'])


EDGE_ASKS = """# 콕바 문의

- [x] 2026-11-17 09:00 · aaaaaaaa0001
    화면: 생산
    주소: http://127.0.0.1:3201/production
    종류: 질문
    요청: 체크 박스 모양 어때

- [ ] 2026-11-17 09:05 · aaaaaaaa0002
    화면: 생산 상세
    주소: http://127.0.0.1:3201/production/67?tab=log#x
    요청: [이어서 aaaaaaaa0001] 폰트가 갑자기 커졌어

- [ ] 2026-11-17 09:10 · aaaaaaaa0003
    화면: 회원 수정
    주소: http://h/admin/user/4992/edit
    요청: [이어서 aaaaaaaa0002] 셋째 단

- [ ] 2026-11-17 09:20 · bbbbbbbb0004
    주소: http://h/a/3f2b9c1d7e8a4b6c
    요청: 긴 16진 칸

- [ ] 2026-11-17 09:21 · bbbbbbbb0005
    주소: http://h/materials/v14
    짚은 곳 (1)
      ① 표
         크기: 1×1
    선택한 글자: "따옴표"
    요청: 판 번호는 메뉴 이름
    결과: 처리함

- [ ] 2026-11-17 09:22
    요청: id 없는 옛 항목
"""


@BOTH
class RecordEdgeParity(unittest.TestCase):
    """Python 판은 모듈을 바로 불러 시험하는 것들 — 줄 바꿈 위조 · 깨진 reads/stars · 메뉴 접기 · 별 물려받기 — 를 두 판 바깥에서"""

    BREAKS = ['\r', ' ', ' ', '\x85', '\v', '\f', '\x1c', '\r\n']

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_result_line_breaks_cannot_forge_asks(self):
        fake = '- [ ] 2026-01-01 00:00 · deadbeef0000\n    요청: 가짜 문의'
        res = []
        for rt in RUNTIMES:
            w = self.tmp.path / rt
            outs = []
            for i, br in enumerate(self.BREAKS):
                d = w / f'k{i}'
                S.seed(d, '# 콕바 문의\n\n- [ ] 2026-11-11 10:00 · aaaaaaaaaaa1\n    화면: 시험\n    요청: 진짜 문의\n', None)
                r = kb(rt, 'say', '고쳤다' + br + fake.replace('\n', br), '--ask', 'aaaaaaaaaaa1', '--kind', '완료', '--dir', str(d))
                outs.append(r.returncode)
            res.append((outs, tree(w, Norm(w))))
        self.assertEqual(res[0], res[1])
        md = {k: v for k, v in res[0][1].items() if k.endswith('asks.md')}
        self.assertEqual(len(md), len(self.BREAKS))
        for k, v in md.items():   # 위조 글은 결과 한 줄 안에 갇힌다 — 줄 머리 「- [」 는 진짜 문의 하나뿐
            self.assertEqual(sum(1 for l in v.split('\n') if l.startswith('- [')), 1, (k, v))
            self.assertNotIn('deadbeef0000', [l.rsplit(' ', 1)[-1] for l in v.split('\n') if l.startswith('- [')])

    def test_history_menus_stars_and_bad_marks(self):
        got = []
        for rt in RUNTIMES:
            d = self.tmp.path / rt / 'asks'
            S.seed(d, EDGE_ASKS, [{'id': 'n1', 'ts': '2026-11-17 09:30:00', 'kind': '완료', 'ask': 'bbbbbbbb0004', 'text': '넓힘 → orders.tsx'}])
            (d / 'reads.json').write_text('{oops', encoding='utf-8')
            (d / 'stars.json').write_text('{"aaaaaaaa0001": true, "aaaaaaaa0003": 0, "123": true}', encoding='utf-8')
            port = S.pick()
            p, _ = S.spawn(S.new_cmd(port, d, '--allow-origin', S.ORIGIN, '--mode', 'continuous'), port, env={'KOKBAR_RUNTIME': rt})
            try:
                n = Norm(d, port)
                rows = []
                for q in ('/history?limit=100', '/history?star=1', '/history?path=/production', '/history?path=/admin/user/1/edit',
                          '/history?q=%ED%8C%90+%EB%B2%88%ED%98%B8', '/history?q=orders.tsx', '/notes'):
                    st, _, raw = S.req(port, 'GET', q, headers={'Origin': S.ORIGIN})
                    rows.append((st, n(raw)))
                for body in ({'ask': '123', 'on': True}, {'ask': 'at-20261117-0922', 'on': True}, {'ask': 'aaaaaaaa0002', 'on': False}):
                    st, _, raw = S.req(port, 'POST', '/star', body, {'Origin': S.ORIGIN})
                    rows.append((st, n(raw)))
                st, _, raw = S.req(port, 'GET', '/history?star=1', headers={'Origin': S.ORIGIN})
                rows.append((st, n(raw)))
            finally:
                S.stop(p)
            r1 = kb(rt, 'read', 'aaaaaaaa0002', 'bbbbbbbb0005', '--dir', str(d))
            r2 = kb(rt, 'read', 'aaaaaaaa0002', '--dir', str(d))
            rows.append((r1.returncode, r1.stdout, r2.returncode, r2.stdout))
            got.append((rows, tree(d, Norm(d))))
        self.assertEqual(got[0][0], got[1][0])
        self.assertEqual(got[0][1], got[1][1])


@BOTH
class PythonOnly(unittest.TestCase):
    """Node 판에 없는 명령은 분명히 거절한다 — 1 로 끝나고 무엇을 하면 되는지 말한다"""

    def test_refused_in_node(self):
        for cmd in (['release', '9.9.9'], ['vendor', 'x', '1.0.0'], ['doctor'], ['mcp', '--dir', 'x']):
            r = kb('node', *cmd)
            self.assertEqual(r.returncode, 1, cmd)
            self.assertIn('이 명령은 Python 판에만 있다', r.stderr.decode())
            self.assertEqual(r.stdout, b'')

    def test_doctor_trace_line_same_in_node(self):
        """Node 판 doctor 는 거절하지만 진단 기록 한 줄은 Python 판 doctor 와 같은 글자로 낸다 (r49 항목 8)"""
        with tempfile.TemporaryDirectory(prefix='kokbar-dt-') as d:
            line = lambda r: [x for x in (r.stdout + r.stderr).decode().splitlines() if '진단 기록' in x]
            py, nd = kb('python', 'doctor', cwd=d), kb('node', 'doctor', cwd=d)
            self.assertEqual(len(line(py)), 1, py.stdout.decode())
            self.assertEqual(line(py), line(nd))
            self.assertEqual(nd.returncode, 1)
            self.assertEqual(nd.stdout, b'')

    def test_version_follows_python(self):
        from kokbar_server import PROTOCOL, __version__
        out = kb('node', 'version').stdout.decode()
        self.assertTrue(out.startswith(f'kokbar {__version__} (프로토콜 v{PROTOCOL})'), out)


class RuntimeChoice(unittest.TestCase):
    """bin/kokbar 가 판을 고르는 법 — python3 → node, KOKBAR_RUNTIME 고정, 둘 다 없으면 한 줄 안내"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='kokbar-rt-'))
        self.bare = self.tmp / 'bin'       # sh 가 부르는 도구만 있고 python3 · node 는 없는 PATH
        self.bare.mkdir()
        for tool in ('dirname', 'readlink', 'uname', 'xcode-select'):
            w = shutil.which(tool)
            if w:
                os.symlink(w, self.bare / tool)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_bin(self, *args, path=None, **env):
        e = dict(os.environ, **env)
        if path is not None:
            e['PATH'] = path
        return subprocess.run(['/bin/sh', str(S.BIN), *args], capture_output=True, text=True, env=e, timeout=30)

    def test_bad_runtime_name(self):
        r = self.run_bin('version', KOKBAR_RUNTIME='ruby')
        self.assertEqual(r.returncode, 1)
        self.assertIn('python 또는 node', r.stderr)

    def test_neither_runtime(self):
        r = self.run_bin('version', path=str(self.bare), KOKBAR_RUNTIME='')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn('클립보드 복사', r.stderr)
        self.assertIn('node', r.stderr)

    def test_forced_runtime_missing(self):
        for rt in RUNTIMES:
            r = self.run_bin('version', path=str(self.bare), KOKBAR_RUNTIME=rt)
            self.assertEqual(r.returncode, 1, rt)
            self.assertIn(f'KOKBAR_RUNTIME={rt}', r.stderr)

    @unittest.skipUnless(NODE, 'node 가 없다')
    def test_node_when_no_python(self):
        os.symlink(NODE, self.bare / 'node')
        r = self.run_bin('version', path=str(self.bare), KOKBAR_RUNTIME='')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith('kokbar '), r.stdout)

    @unittest.skipUnless(NODE, 'node 가 없다')
    def test_symlinked_bin(self):
        link = self.tmp / 'kokbar'
        os.symlink(S.BIN, link)
        for rt in RUNTIMES:
            r = subprocess.run(['/bin/sh', str(link), 'version'], capture_output=True, text=True, env=dict(os.environ, KOKBAR_RUNTIME=rt), timeout=30)
            self.assertEqual(r.returncode, 0, (rt, r.stderr))


if __name__ == '__main__':
    unittest.main()
