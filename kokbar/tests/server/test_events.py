"""업무 사건 피드 (1.0.39) — 끝난 업무를 수신기가 정한다. 규칙표 docs/work-notify.md

- GET /events: since 없으면 last 만 · since 뒤 사건을 seq 순으로 · 한 업무에 사건 한 번 · who(session · human · unknown) · by
- 「안 함」 답: 완료처럼 [x] + 「결과: 안 함: 이유」, 피드에 end=안 함
- 무작위(사건 순서 수천 개): seq 는 1 부터 빈틈 없이 · 업무마다 사건 한 번 · 사건의 end · who 는 사건이 생길 때의 마지막 끝 답 · 끝난 업무는 결국 사건이 된다
- epoch: 파일을 지우면 새 epoch · 깨진 머리 줄은 새로
"""
import json
import os
import random
import unittest

import support as S
from kokbar_server import records as R, say as say_mod

WL = R.WORK_LINE


def work_block(i, at, done=False, head=False, kind='업무'):
    rid = f'f0{i:010x}'
    body = (f'- [{"x" if done else " "}] {at} · {rid}\n    [로컬 화면 문의]\n' + (f'    {WL}\n' if head else '') +
            f'    화면: 생산\n    주소: http://localhost:15123/p\n    종류: {kind}\n    요청: 무엇: 일 {i}\n    다 됐다는 기준: x\n\n')
    return rid, body


def append_ask(folder, rid, text, at):
    with open(os.path.join(folder, 'asks.md'), 'a', encoding='utf-8') as f:
        f.write(f'- [ ] {at} · {rid}\n    요청: {text}\n\n')


class EventsHttp(unittest.TestCase):
    def setUp(self):
        self.tmp = S.TempDir()
        self.d = self.tmp.path / 'k'
        S.seed(self.d, asks='', notes=[])
        self.ids = []
        txt = ''
        for i in range(6):
            rid, b = work_block(i, f'2026-11-26 09:0{i}', head=(i == 5), kind='요청' if i == 5 else '업무')
            self.ids.append(rid)
            txt += b
        txt += '- [ ] 2026-11-26 09:10 · aaaaaaaa0001\n    종류: 요청\n    요청: 보통 문의\n\n'
        (self.d / 'asks.md').write_text(txt, encoding='utf-8')
        self.port = S.pick()
        self.p, _ = S.spawn(S.new_cmd(self.port, self.d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), self.port)

    def tearDown(self):
        S.stop(self.p)
        self.tmp.cleanup()

    def ev(self, since=None):
        st, _, raw = S.req(self.port, 'GET', '/events' + (f'?since={since}' if since is not None else ''), headers={'Origin': S.ORIGIN})
        self.assertEqual(st, 200, raw)
        return json.loads(raw)

    def test_feed(self):
        st, _, _ = S.req(self.port, 'GET', '/events', headers={'Origin': S.OTHER})
        self.assertEqual(st, 403)
        j = self.ev()
        self.assertEqual((j['last'], j['events'], j['more']), (0, [], False))
        self.assertRegex(j['epoch'], r'^[0-9a-f]{12}$')
        a, b, c, d, e, f = self.ids
        say_mod.say('다 했다', ask=a, kind='완료', asks_dir=str(self.d))                       # 세션
        S.req(self.port, 'POST', '/done', {'ask': b}, {'Origin': S.ORIGIN})                     # 사람(막대)
        S.req(self.port, 'POST', '/ask', {'text': f'[로컬 화면 문의]\n화면: 생산\n요청: [취소 {c}] 문의 취소', 'url': 'http://localhost:15123/p'}, {'Origin': S.ORIGIN})
        self.p.stdout.readline()
        r = say_mod.say('이건 안 한다 — 운영 데이터라', ask=d, kind='안 함', asks_dir=str(self.d))
        self.assertTrue(r['marked'])
        raw = (self.d / 'asks.md').read_text(encoding='utf-8')
        self.assertIn(f'- [x] 2026-11-26 09:03 · {d}', raw)
        self.assertIn('결과: 안 함: 이건 안 한다 — 운영 데이터라', raw)
        md = raw.replace(f'- [ ] 2026-11-26 09:04 · {e}', f'- [x] 2026-11-26 09:04 · {e}')   # 손으로 닫음
        (self.d / 'asks.md').write_text(md, encoding='utf-8')
        say_mod.say('업무 머리 줄 업무', ask=f, kind='완료', asks_dir=str(self.d))
        say_mod.say('보통 문의 완료', ask='aaaaaaaa0001', kind='완료', asks_dir=str(self.d))   # 업무 아님 — 사건 없음
        j = self.ev(0)
        got = {x['ask']: (x['end'], x['who'], x['by']) for x in j['events']}
        self.assertEqual(got, {a: ('완료', 'session', ''), b: ('완료', 'human', 'bar'), c: ('취소', 'human', ''),
                               d: ('안 함', 'session', ''), e: ('완료', 'unknown', ''), f: ('완료', 'session', '')})
        self.assertEqual([x['seq'] for x in j['events']], list(range(1, 7)))
        self.assertEqual(j['last'], 6)
        self.assertEqual({x['what'] for x in j['events'] if x['ask'] == a}, {'일 0'})
        # 다시 물어도 같은 사건 · 새 사건 없음
        self.assertEqual(self.ev(0)['events'], j['events'])
        self.assertEqual(self.ev(6)['events'], [])
        self.assertEqual([x['seq'] for x in self.ev(4)['events']], [5, 6])
        # 끝난 업무에 또 답해도(다시 완료 · 사람 완료) 사건은 그대로
        say_mod.say('또', ask=a, kind='완료', asks_dir=str(self.d))
        self.assertEqual(self.ev(6)['events'], [])
        # 깨진 since 는 없는 것으로(사건 없이 last 만)
        for bad in ('-1', 'x', '1e3'):
            jb = json.loads(S.req(self.port, 'GET', '/events?since=' + bad, headers={'Origin': S.ORIGIN})[2])
            self.assertEqual((jb['events'], jb['last']), ([], 6), bad)

    def note(self, ask, kind, ts, by=''):
        with open(self.d / 'notes.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps({'id': 'n' + ts[-5:].replace(':', ''), 'ts': ts, 'kind': kind, 'ask': ask, 'text': kind, **({'by': by} if by else {})}, ensure_ascii=False) + '\n')

    def test_broken_tail(self):
        """events.jsonl 끝에 개행 없는 깨진 줄(쓰다 끊김) — 다음 덧붙임이 그 줄에 붙어 사건이 사라지고 같은 업무를 또 알리면 안 된다 (codex 1.0.39 게이트 1차)"""
        e0 = self.ev()['epoch']
        with open(self.d / R.EVENTS, 'a', encoding='utf-8') as f:
            f.write('{"seq":1')
        a, b = self.ids[:2]
        say_mod.say('다', ask=a, kind='완료', asks_dir=str(self.d))
        say_mod.say('다', ask=b, kind='완료', asks_dir=str(self.d))
        j = self.ev(0)
        self.assertEqual(j['epoch'], e0)
        self.assertEqual([(x['seq'], x['ask']) for x in j['events']], [(1, a), (2, b)])
        self.assertEqual(self.ev(2)['events'], [])
        j2 = self.ev(0)
        self.assertEqual([(x['seq'], x['ask']) for x in j2['events']], [(1, a), (2, b)])
        # 파일도 줄마다 온전한 JSON(깨진 꼬리는 바로잡혔다) · 같은 업무 둘 없음
        rows = [json.loads(l) for l in (self.d / R.EVENTS).read_text(encoding='utf-8').splitlines()[1:] if l.strip() and l != '{"seq":1']
        self.assertEqual(sorted(r['ask'] for r in rows), sorted([a, b]))
        # 온전한 줄인데 개행만 빠진 꼬리 — 그 사건은 살리고 다음 줄은 새 줄로
        raw = (self.d / R.EVENTS).read_text(encoding='utf-8')
        (self.d / R.EVENTS).write_text(raw.rstrip('\n'), encoding='utf-8')
        c = self.ids[2]
        say_mod.say('다', ask=c, kind='완료', asks_dir=str(self.d))
        j3 = self.ev(0)
        self.assertEqual([(x['seq'], x['ask']) for x in j3['events']], [(1, a), (2, b), (3, c)])
        self.assertEqual(self.ev(3)['events'], [])

    def test_last_end(self):
        """규칙표 1절 「그 업무의 마지막 끝 답」 — 완료 10:00 → 안 함 10:01 이면 안 함 / 10:01 (codex 1.0.39 게이트 1차)"""
        a, b = self.ids[:2]
        self.note(a, '완료', '2026-11-26 10:00:00')
        self.note(a, '안 함', '2026-11-26 10:01:00')
        self.note(b, '안 함', '2026-11-26 10:02:00')
        self.note(b, '완료', '2026-11-26 10:03:00', by='bar')
        j = self.ev(0)
        got = {x['ask']: (x['end'], x['ts'], x['who'], x['by']) for x in j['events']}
        self.assertEqual(got[a], ('안 함', '2026-11-26 10:01:00', 'session', ''))
        self.assertEqual(got[b], ('완료', '2026-11-26 10:03:00', 'human', 'bar'))
        # 사건이 생긴 뒤의 끝 답은 사건을 바꾸지 않는다(한 업무에 사건 한 번)
        self.note(a, '완료', '2026-11-26 10:05:00')
        self.assertEqual({x['ask']: x['end'] for x in self.ev(0)['events']}[a], '안 함')

    def test_epoch_and_more(self):
        e0 = self.ev()['epoch']
        os.remove(self.d / R.EVENTS)
        say_mod.say('다', ask=self.ids[0], kind='완료', asks_dir=str(self.d))
        j = self.ev(0)
        self.assertNotEqual(j['epoch'], e0)
        self.assertEqual(len(j['events']), 1)
        (self.d / R.EVENTS).write_text('깨진 줄\n', encoding='utf-8')
        j2 = self.ev(0)
        self.assertNotEqual(j2['epoch'], j['epoch'])
        self.assertEqual(len(j2['events']), 1)
        # 500 개 넘게 — more
        txt = ''
        for i in range(10, 530):
            rid, b = work_block(i, '2026-11-26 10:00', done=True)
            txt += b
        with open(self.d / 'asks.md', 'a', encoding='utf-8') as f:
            f.write(txt)
        j3 = self.ev(0)
        self.assertEqual((len(j3['events']), j3['more'], j3['last']), (500, True, 521))
        j4 = self.ev(500)
        self.assertEqual((len(j4['events']), j4['more']), (21, False))


class EventsRandom(unittest.TestCase):
    """사건 순서 수천 개 — 모형(끝난 업무마다 사건 한 번)과 피드가 같은가"""

    def test_random_sequences(self):
        rnd = random.Random(int(os.environ.get('KB_SEED', '39')))
        tmp = S.TempDir()
        total_ops = 0
        try:
            for run in range(12):
                d = str(tmp.path / f'r{run}')
                S.seed(d, asks='', notes=[])
                model = {}     # id → None(열림) | (end, who, by)
                seen = set()
                n = 0
                last_seq = 0
                minute = 0
                for step in range(260):
                    total_ops += 1
                    op = rnd.random()
                    opens = [i for i, v in model.items() if v is None]
                    if op < 0.3 or not opens:
                        minute += 1
                        rid, b = work_block(run * 1000 + n, f'2026-11-26 {minute // 60:02d}:{minute % 60:02d}', head=rnd.random() < 0.3,
                                            kind='업무' if rnd.random() < 0.85 else '요청')
                        with open(os.path.join(d, 'asks.md'), 'a', encoding='utf-8') as f:
                            f.write(b)
                        n += 1
                        model[rid] = None if ('종류: 업무' in b or WL in b) else 'not-work'
                        continue
                    rid = rnd.choice(opens)
                    if op < 0.45:
                        say_mod.say('끝', ask=rid, kind='완료', asks_dir=d)
                    elif op < 0.55:
                        say_mod.say('사람 끝', ask=rid, kind='완료', asks_dir=d, by=rnd.choice(R.HUMAN_BY))
                    elif op < 0.62:
                        say_mod.say('안 한다', ask=rid, kind='안 함', asks_dir=d)
                    elif op < 0.7:
                        minute += 1
                        append_ask(d, f'c{n:011x}', f'[취소 {rid}] 문의 취소', f'2026-11-26 {minute // 60:02d}:{minute % 60:02d}')
                        n += 1
                    elif op < 0.76:
                        path = os.path.join(d, 'asks.md')
                        with open(path, encoding='utf-8') as f:
                            raw = f.read()
                        with open(path, 'w', encoding='utf-8') as f:
                            f.write(_close(raw, rid))
                    elif op < 0.8:
                        say_mod.say('보는 중', ask=rid, kind='진행', asks_dir=d)
                        continue
                    else:
                        # 피드 읽기 — 이 순간 끝난 업무가 모두 사건이 된다
                        j = R.read_events(d, last_seq)
                        for e in j['events']:
                            self.assertNotIn(e['ask'], seen, '업무 하나에 사건 둘')
                            seen.add(e['ask'])
                            self.assertEqual(e['seq'], last_seq + 1, '빈틈 없는 seq')
                            last_seq = e['seq']
                        continue
                    # 끝낸 것 — 모형: 이 업무가 처음 끝날 때의 값
                    if model.get(rid) is None:
                        model[rid] = 'ended'
                # 마지막에 한 번 더 읽으면 끝난 업무 전부가 사건
                j = R.read_events(d, 0)
                evs = {e['ask']: e for e in j['events']}
                self.assertEqual([e['seq'] for e in j['events']], list(range(1, len(j['events']) + 1)))
                ended = {i for i, v in model.items() if v == 'ended'}
                self.assertEqual(set(evs), ended, '끝난 업무 = 사건(업무 아닌 것 · 열린 것 없음)')
                # 사건의 who · end 는 지금 기록으로 다시 정한 값과 같다(사람 by → human, 취소 → human)
                for rid, e in evs.items():
                    if e['end'] == '취소':
                        self.assertEqual(e['who'], 'human')
                    elif e['by'] in R.HUMAN_BY:
                        self.assertEqual(e['who'], 'human')
                    elif e['who'] == 'session':
                        self.assertIn(e['end'], ('완료', '안 함'))
            self.assertGreater(total_ops, 3000)
        finally:
            tmp.cleanup()


def _close(raw, rid):
    """손으로 [x] — 그 문의 머리 줄만"""
    return '\n'.join(l.replace('- [ ] ', '- [x] ', 1) if l.endswith(' · ' + rid) else l for l in raw.split('\n'))


if __name__ == '__main__':
    unittest.main()
