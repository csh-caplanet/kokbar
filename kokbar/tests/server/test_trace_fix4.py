"""진단 기록 게이트 4차 지적 고침 (G4K01 · G4K02 · G4K03) — Python · Node 같은 값.

KOKBAR_RUNTIME 으로 고른 판을 본다.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import support as S
from test_trace_fix3 import H, RT, Server, hold, release, lost_total, today

ROOT = Path(S.__file__).resolve().parents[3]
HTML = ROOT / 'kokbar' / 'server' / 'kokbar_server' / 'trace.html'

# 실제 trace.html 스크립트를 최소 DOM 에서 돌려 화면 글을 읽는다
VM = r'''
const fs = require('fs'), vm = require('vm');
const data = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const els = new Map();
const get = (id) => { if (!els.has(id)) els.set(id, { textContent: '', innerHTML: '', hidden: false, className: '', addEventListener() {}, querySelector() { return null; } }); return els.get(id); };
const code = fs.readFileSync(process.argv[2], 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInNewContext(code, { location: { pathname: '/trace', search: '' }, URLSearchParams, document: { getElementById: get, set title(v) {} }, fetch: async () => ({ ok: true, json: async () => data }) });
setTimeout(() => { console.log(JSON.stringify({ state: get('state').textContent, list: get('list').innerHTML })); }, 30);
'''


def page_text(data):
    with tempfile.TemporaryDirectory() as td:
        j = Path(td) / 'd.json'
        j.write_text(json.dumps(data), encoding='utf-8')
        v = Path(td) / 'vm.js'
        v.write_text(VM, encoding='utf-8')
        r = subprocess.run(['node', str(v), str(HTML), str(j)], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)


@unittest.skipUnless(shutil.which('node'), 'node 없음')
class G4K01Screen(Server):
    @unittest.skipIf(os.geteuid() == 0, 'root 는 권한을 무시한다')
    def test_unreadable_shown_not_empty_success(self):
        """기록을 못 읽은 응답(ok:false · read:unreadable)은 「받는 중 · 문의 0」 · 「사건이 없다」 가 아니라 읽기 실패 안내"""
        self.post({'events': [{'ev': 'send.ok', 't': int(time.time() * 1000)}]})
        self.f.chmod(0)
        try:
            d = self.data()
        finally:
            self.f.chmod(0o644)
        self.assertIs(d['ok'], False)
        got = page_text(d)
        self.assertRegex(got['state'], '읽.*못|읽기 실패')
        self.assertNotIn('사건이 없다', got['list'])
        self.assertRegex(got['list'], '읽.*못|읽기 실패')

    def test_ok_empty_still_plain(self):
        """정상 응답은 그대로 — 없는 날은 「사건이 없다」"""
        got = page_text(self.data('?day=2020-01-01'))
        self.assertIn('사건이 없다', got['list'])
        self.assertIn('받는 중', got['state'])
        self.assertNotRegex(got['state'], '읽기 실패')


class G4K02EventLoop(Server):
    def test_trace_post_under_lock_does_not_stall_other_requests(self):
        """trace 잠금이 잡힌 동안 POST /trace 가 처리되고 있어도 다른 요청(GET /ping)은 1초 안에 진행"""
        h = hold(self.d, 6)
        res = {}
        try:
            def go():
                res['post'] = self.post({'events': [{'ev': 'send.ok', 'bt': int(time.time() * 1000)}] * 3})
            th = threading.Thread(target=go)
            th.start()
            time.sleep(0.3)
            worst = 0.0
            for _ in range(4):
                t0 = time.monotonic()
                st, _, _ = S.req(self.port, 'GET', '/ping', headers={'Host': f'127.0.0.1:{self.port}'})
                worst = max(worst, time.monotonic() - t0)
                self.assertEqual(st, 200)
                time.sleep(0.2)
            self.assertLess(worst, 1.0, f'/ping 이 {worst:.2f}초')
            th.join(15)
            self.assertEqual(res['post'][0], 200)
        finally:
            release(h)
        # 잠금이 풀린 뒤 — 기록 + 센 수 = 3 (잃은 줄 0)
        rec = lambda: len([r for r in self.lines() if r['src'] == 'bar'])
        S.wait_for(lambda: rec() + lost_total(self.d) >= 3, 12)
        self.assertEqual(rec() + lost_total(self.d), 3)

    def test_trace_post_lock_released_soon_is_written(self):
        """잠금이 1초만 잡혔다 풀리면 줄은 버려지지 않고 쓰인다 (기다리는 동안 응답이 막히지 않는다)"""
        h = hold(self.d, 1)
        try:
            st, got = self.post({'events': [{'ev': 'send.ok', 'bt': 5}, {'ev': 'send.ok', 'bt': 6}]})
            self.assertEqual(st, 200)
        finally:
            h.wait(10)
            release(h)
        S.wait_for(lambda: len([r for r in self.lines() if r['src'] == 'bar']) >= 2, 8)
        self.assertEqual(len([r for r in self.lines() if r['src'] == 'bar']), 2)


FINISH_PY = ("import sys,time;sys.path.insert(0,sys.argv[1]);from kokbar_server.trace import Tracer;t=Tracer(sys.argv[2]);"
             "t.emit('ask.recv',id='a1');time.sleep(.1);t.emit('ask.recv',id='a2');t.finish();print('finish returned',flush=True)")
FINISH_NODE = ("import {Tracer} from %s;const t=new Tracer(process.argv[1]);t.emit('ask.recv',{id:'a1'});"
               "await new Promise(r=>setTimeout(r,100));t.emit('ask.recv',{id:'a2'});t.finish();console.log('finish returned');")


class G4K03Finish(unittest.TestCase):
    def test_finish_accounts_every_event(self):
        """잠금이 잡힌 동안 사건 2건을 시간차로 남기고 정상 종료 — 기록 + 센 유실 = 2"""
        tmp = S.TempDir()
        try:
            base = tmp.path / 'asks'
            (base / 'trace').mkdir(parents=True)
            h = hold(base, 40)
            try:
                if RT == 'node':
                    self.skipTest('Node Tracer 는 모듈 밖에 노출되지 않는다 — 아래 수신기 종료 칸(두 판)으로 본다')
                cmd = [sys.executable, '-B', '-c', FINISH_PY, str(ROOT / 'kokbar' / 'server'), str(base)]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn('finish returned', p.stdout)
                f = base / 'trace' / f'{today()}.jsonl'
                saved = len([x for x in f.read_text().splitlines() if x.strip()]) if f.is_file() else 0
                self.assertEqual(saved + lost_total(base), 2)
            finally:
                release(h)
        finally:
            tmp.cleanup()


class G4K03ServerStop(unittest.TestCase):
    """수신기(선택한 판) 종료 — 잠금이 잡힌 동안 문의 2건을 시간차로 받고 정상 종료해도 한 줄도 기록도 계수도 없이 사라지지 않는다"""

    def run_once(self, locked):
        tmp = S.TempDir()
        h = None
        try:
            d = tmp.path / 'asks'
            S.seed(d)
            port = S.pick()
            env = {'KOKBAR_RUNTIME': RT} if RT != 'python' else None
            p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', 'trc'), port, env=env)
            try:
                if locked:
                    h = hold(d, 60)
                for i in range(2):
                    st, _, raw = S.req(port, 'POST', '/ask', {'text': f'종료 시험 {i}', 'cid': f'c-fin-000{i}'}, H)
                    self.assertEqual(st, 200, raw)
                    time.sleep(0.1)
            finally:
                p.terminate()
                try:
                    p.wait(30)
                except subprocess.TimeoutExpired:
                    p.kill()
                    self.fail('종료가 30초 넘게 걸렸다')
                for s in (p.stdout, p.stderr):
                    s.close()
            if h:
                release(h)
                h = None
            f = d / 'trace' / f'{today()}.jsonl'
            saved = len([x for x in f.read_text().splitlines() if x.strip()]) if f.is_file() else 0
            return saved, lost_total(d)
        finally:
            if h:
                release(h)
            tmp.cleanup()

    def test_all_events_recorded_or_counted(self):
        base_saved, base_lost = self.run_once(False)
        self.assertEqual(base_lost, 0)
        saved, lost = self.run_once(True)
        # serve.stop 은 잠금 때문에 못 쓰고 세므로 같은 건수: 기록 + 센 수 = 잠금 없을 때의 줄 수
        self.assertEqual(saved + lost, base_saved, f'기록 {saved} + 유실 {lost} != {base_saved}')


if __name__ == '__main__':
    unittest.main()
