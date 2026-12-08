"""cids.lock/ 세대 잠금 (1.0.37, codex 검토 1~3차) — Python 판 _gen_acquire · Node 판 lockAcquire 가 같은 파일로 서로를 막는다.
1 · 2차에 「죽은 잠금을 읽고 → 비교하고 → 지우기」 가 둘로 갈라져, 둘이 동시에 회수하면 살아 있는 잠금(또는 회수 잠금)을 지웠다.
세대 잠금은 지우지 않고 다음 번호 g<n+1> 을 link 로 만든다 — 한 번호는 한 사람만 만들 수 있어 회수자가 둘이어도 하나만 이긴다."""
import json
import os
import re
import subprocess
import sys
import time
import unittest

import support as S
from kokbar_server import records

NODE_SRC = S.KOKBAR / 'server' / 'node' / 'kokbar.mjs'
FOREIGN = os.getppid()   # 살아 있는 남의 pid (이 시험을 띄운 셸)

# Node 판 — kokbar.mjs 사본에서 main() 부르기를 떼고 함수를 내보낸다 (원본은 그대로)
NODE_RUN = r"""
import fs from 'node:fs';
import path from 'node:path';
import { lockAcquire, __wrapGenOpen, __wrapSleep, lockDirOf, genOpen, REQ_BUDGET_MS, saveOnce, withLock, appendAsk, sleepMs } from './kokbar-under-test.mjs';
const [dir, mode, foreign] = JSON.parse(process.argv[2]);
process.env.KOKBAR_LOCK_TIMEOUT = '1';
let n = 0;
__wrapGenOpen((orig) => (d, g, ...rest) => {
    const v = orig(d, g, ...rest);
    if (mode === 'race' && v && n++ === 0) fs.writeFileSync(path.join(d, 'g' + (g + 1)), `${foreign} tokenB`);   // B 가 먼저 넘겨받았다
    return v;
});
if (mode === 'probe') { process.stdout.write(JSON.stringify({ open: genOpen(dir, 1, Date.now() + 12000), budget: REQ_BUDGET_MS / 1000 })); process.exit(0); }
if (mode.startsWith('lost-')) {   // 저장 중에 내 세대를 남이 넘겨받은 경우 — prepare 또는 commit 안에서 B 가 g<n+1> 을 만든다
    const [, when, withCid] = mode.split('-');
    const folder = path.dirname(dir), committed = [], shot = path.join(path.dirname(dir), 'shot-1.png');
    const takeover = () => {
        const top = Math.max(...fs.readdirSync(dir).filter((x) => /^g\d+$/.test(x)).map((x) => Number(x.slice(1))));
        fs.writeFileSync(path.join(dir, 'g' + (top + 1)), `${foreign} tokenB`);
        if (withCid === 'cid') fs.writeFileSync(path.join(folder, 'cids.json'), JSON.stringify([['lost-cid-0001', 'bbbbbbbbbbbb']]));
    };
    let out;
    try {
        out = saveOnce(folder, 'lost-cid-0001', () => { fs.writeFileSync(shot, 'png'); if (when === 'prepare') takeover(); return { id: 'aaaaaaaaaaaa', images: [shot] }; },
            (ask) => { committed.push(ask.id); if (when === 'commit') takeover(); }, Date.now() + 3000);
    } catch (e) { out = { err: e.code || String(e) }; }
    process.stdout.write(JSON.stringify({ out, committed, shot: fs.existsSync(shot), cids: fs.existsSync(path.join(folder, 'cids.json')) ? JSON.parse(fs.readFileSync(path.join(folder, 'cids.json'), 'utf8')) : null }));
    process.exit(0);
}
if (mode === 'expired') {   // 마감이 이미 지났으면 잠금이 비어 있어도 잡지 않는다
    let r;
    try { lockAcquire(dir, { deadline: Date.now() - 1 }); r = 'got'; } catch (e) { r = e.code; }
    process.stdout.write(JSON.stringify({ r, files: fs.existsSync(dir) ? fs.readdirSync(dir).sort() : [] }));
    process.exit(0);
}
if (mode === 'wake-late') {   // 실패 → 자는 사이 주인이 풀고 · 깨어나 보니 마감이 지났다 → 비어 있어도 잡지 않는다 (codex 6차 P2)
    const file = path.join(path.dirname(dir), 'asks.md');
    const ldir = lockDirOf(file);
    fs.mkdirSync(ldir, { recursive: true });
    const top = Math.max(0, ...fs.readdirSync(ldir).filter((x) => /^g\d+$/.test(x)).map((x) => Number(x.slice(1))));
    fs.writeFileSync(path.join(ldir, 'g' + (top + 1)), `${foreign} holder`);   // 살아 있는 남이 쥠
    const deadline = Date.now() + 300;
    __wrapSleep((orig) => (ms) => { fs.writeFileSync(path.join(ldir, 'g' + (top + 1) + '.free'), ''); orig(Math.max(ms, deadline - Date.now() + 50)); });
    let r;
    try { lockAcquire(ldir, { deadline }); r = 'got'; } catch (e) { r = e.code; }
    process.stdout.write(JSON.stringify({ r }));
    process.exit(0);
}
if (mode === 'hold') {   // asks.md 파일 잠금을 쥐고 잠깐 버틴다
    withLock(path.join(path.dirname(dir), 'asks.md'), () => { process.stdout.write('held\n'); sleepMs(4000); });
    process.exit(0);
}
if (mode === 'busy-file') {   // 남이 asks.md 파일 잠금을 쥐었으면 마감(1초)에 busy — cid 세대는 풀고 · 이번 사진은 지운다
    const folder = path.dirname(dir), shot = path.join(folder, 'shot-2.png');
    const t0 = Date.now();
    let r;
    try {
        saveOnce(folder, 'busy-cid-0001', () => { fs.writeFileSync(shot, 'png'); return { id: 'cccccccccccc', images: [shot], text: 'x' }; },
            () => appendAsk(folder, 'cccccccccccc', '요청: x', new Date()), Date.now() + 1000);
        r = 'saved';
    } catch (e) { r = e.code || String(e); }
    process.stdout.write(JSON.stringify({ r, took: Date.now() - t0, shot: fs.existsSync(shot), files: fs.readdirSync(dir).sort() }));
    process.exit(0);
}
let out;
try { out = { got: lockAcquire(dir) }; } catch (e) { out = { err: e.code || String(e) }; }
if (mode === 'die') process.exit(0);   // 잡은 채 죽는다
process.stdout.write(JSON.stringify(out));
"""


class GenLock(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.dir = self.tmp.path / 'asks' / 'cids.lock'
        src = NODE_SRC.read_text(encoding='utf-8')
        src = src[:src.rindex('\nmain(process.argv.slice(2))')] + \
            '\nexport { lockAcquire, lockDirOf, genOpen, REQ_BUDGET_MS, saveOnce, withLock, appendAsk, sleepMs };\nexport function __wrapGenOpen(f) { genOpen = f(genOpen); }\nexport function __wrapSleep(f) { sleepMs = f(sleepMs); }\n'
        (self.tmp.path / 'kokbar-under-test.mjs').write_text(src, encoding='utf-8')
        (self.tmp.path / 'run.mjs').write_text(NODE_RUN, encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def node(self, mode):
        r = subprocess.run(['node', str(self.tmp.path / 'run.mjs'), json.dumps([str(self.dir), mode, FOREIGN])],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout else None

    def python(self, mode):
        if mode == 'die':
            code = f'import sys; sys.path.insert(0, {str(S.SERVER)!r}); from kokbar_server import records; records._gen_acquire({str(self.dir)!r})'
            subprocess.run([sys.executable, '-B', '-c', code], check=True, timeout=30)
            return None
        orig, state = records._gen_open, {'n': 0}

        def fake(d, g, *rest):
            v = orig(d, g, *rest)
            if mode == 'race' and v and state['n'] == 0:
                state['n'] = 1
                with open(os.path.join(d, f'g{g + 1}'), 'w', encoding='utf-8') as f:
                    f.write(f'{FOREIGN} tokenB')   # A 가 「넘겨받아도 된다」 고 본 직후 B 가 먼저 넘겨받았다
            return v
        records._gen_open = fake
        try:
            return {'got': records._gen_acquire(str(self.dir), wait=1)}
        except TimeoutError:
            return {'err': 'EKOKBARLOCK'}
        finally:
            records._gen_open = orig

    def gens(self):
        return sorted(os.listdir(self.dir))

    def check(self, die, take):
        # 1) 잡은 채 죽은 주인 — 지우지 않고 다음 번호로 넘겨받는다 (다른 판이 죽었어도)
        die('die')
        self.assertEqual(self.gens(), ['g1'])
        self.assertEqual(take('plain'), {'got': 2})
        (self.dir / 'g2.free').write_text('')
        # 2) 회수자 둘 — A 가 넘겨받아도 된다고 본 직후 B 가 g3 을 먼저 만들면 A 는 지고(살아 있는 B 를 기다리다 시간 초과), B 의 g3 은 그대로
        self.assertEqual(take('race'), {'err': 'EKOKBARLOCK'})
        self.assertEqual((self.dir / 'g3').read_text(), f'{FOREIGN} tokenB')
        self.assertFalse((self.dir / 'g3.free').exists())
        self.assertNotIn('g4', self.gens())
        # 3) B 가 풀면 넘겨받고, 옛 세대(맨 위보다 둘 이상 낮은 것)만 치운다
        (self.dir / 'g3.free').write_text('')
        self.assertEqual(take('plain'), {'got': 4})
        self.assertEqual(self.gens(), ['g3', 'g3.free', 'g4'])

    def probe(self, rt):
        if rt == 'python':
            return {'open': records._gen_open(str(self.dir), 1, time.monotonic() + 12), 'budget': records.REQ_BUDGET}
        return self.node('probe')

    def check_probe(self, rt):
        self.dir.mkdir(parents=True)
        g = self.dir / 'g1'

        def put(content, age):
            g.write_text(content, encoding='utf-8')
            t = time.time() - age
            os.utime(g, (t, t))
        # (1) 내용을 못 읽으면(빈 · 깨진) 바로 넘겨받지 않는다 — 30초 넘게 묵은 것만
        for content in ('', 'xyz'):
            put(content, 0)
            self.assertFalse(self.probe(rt)['open'], (rt, content))
            put(content, 60)
            self.assertTrue(self.probe(rt)['open'], (rt, content))
        # (2) 주인 pid 가 살아 있으면(콕바) 아무리 묵어도 넘겨받지 않는다 — 멈췄다 깨어난 주인과 겹치지 않게 (codex 4차 P1)
        sleeper = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', 'kokbar-pid-reuse'])
        try:
            for age in (60, 200, 3600):
                put(f'{sleeper.pid} tok', age)
                self.assertFalse(self.probe(rt)['open'], (rt, age))
        finally:
            sleeper.kill()
            sleeper.wait()
        # (3) 요청 하나의 마감은 시작 + 12초 (막대 fetch 15초 안)
        self.assertEqual(self.probe(rt)['budget'], 12)

    # ── 저장 중 세대를 잃으면 (codex 4차 P1-2) ──
    def lost_python(self, mode):
        _, when, with_cid = mode.split('-')
        folder, committed = str(self.dir.parent), []

        def takeover():
            top = max(int(x[1:]) for x in os.listdir(self.dir) if re.fullmatch(r'g\d+', x))
            (self.dir / f'g{top + 1}').write_text(f'{FOREIGN} tokenB', encoding='utf-8')
            if with_cid == 'cid':
                (self.dir.parent / 'cids.json').write_text(json.dumps([['lost-cid-0001', 'bbbbbbbbbbbb']]), encoding='utf-8')

        shot = self.dir.parent / 'shot-1.png'

        def prepare():
            shot.write_text('png')
            if when == 'prepare':
                takeover()
            return {'id': 'aaaaaaaaaaaa', 'images': [str(shot)]}

        def commit(ask):
            committed.append(ask['id'])
            if when == 'commit':
                takeover()
        try:
            out = records.save_once(folder, 'lost-cid-0001', prepare, commit, time.monotonic() + 3)
        except records.CidLockLost:
            out = {'err': 'EKOKBARLOST'}
        cj = self.dir.parent / 'cids.json'
        return {'out': out, 'committed': committed, 'shot': shot.exists(), 'cids': json.loads(cj.read_text()) if cj.exists() else None}

    def lost_node(self, mode):
        return self.node(mode)

    def check_lost(self, run):
        self.dir.mkdir(parents=True)
        B = [['lost-cid-0001', 'bbbbbbbbbbbb']]
        cases = [
            # 쓰기 전에 잃음 — 쓰지 않고, 남이 그 cid 를 저장했으면 그 id 를 dup 으로 · 아니면 실패. 이번에 쓴 사진은 지운다 (claude P3)
            ('lost-prepare-cid', {'out': {'id': 'bbbbbbbbbbbb', 'dup': True}, 'committed': [], 'shot': False, 'cids': B}),
            ('lost-prepare-none', {'out': {'err': 'EKOKBARLOST'}, 'committed': [], 'shot': False, 'cids': None}),
            # cid 기록 전에 잃음 — cid 표는 쓰지 않는다. 문의는 이미 asks.md 에 있으니 사진은 남긴다
            ('lost-commit-cid', {'out': {'id': 'bbbbbbbbbbbb', 'dup': True}, 'committed': ['aaaaaaaaaaaa'], 'shot': True, 'cids': B}),
            ('lost-commit-none', {'out': {'err': 'EKOKBARLOST'}, 'committed': ['aaaaaaaaaaaa'], 'shot': True, 'cids': None}),
        ]
        for mode, want in cases:
            for x in self.dir.parent.glob('cids.json'):
                x.unlink()
            for x in os.listdir(self.dir):
                os.unlink(self.dir / x)
            self.assertEqual(run(mode), want, mode)

    # ── 파일 잠금도 요청 마감까지만 · 마감이 지났으면 잡지 않는다 (codex 5차 P2) ──
    def test_expired_python(self):
        with self.assertRaises(records.LockBusy):
            records._gen_acquire(str(self.dir), deadline=time.monotonic() - 0.001)
        self.assertEqual(os.listdir(self.dir) if self.dir.exists() else [], [])
        f = self.dir.parent / 'asks.md'
        with records.request_deadline(time.monotonic() - 0.001), self.assertRaises(records.LockBusy):
            with records.locked(str(f), 'a'):
                pass

    def test_wake_late_python(self):
        # 파일 잠금 실패 → 자는 사이 주인이 풀고 · 깨어나 보니 마감이 지났다 → 비어 있어도 잡지 않는다 (codex 6차 P2)
        self.dir.parent.mkdir(parents=True, exist_ok=True)
        f = str(self.dir.parent / 'asks.md')
        holder = open(f, 'a')
        import fcntl
        fcntl.flock(holder, fcntl.LOCK_EX)   # 같은 프로세스라도 다른 열기라 서로 막는다
        deadline = time.monotonic() + 0.3
        real = records.time

        class Clock:
            monotonic = staticmethod(real.monotonic)
            time = staticmethod(real.time)
            strftime = staticmethod(real.strftime)

            @staticmethod
            def sleep(sec):
                holder.close()   # 자는 사이 주인이 풀었다
                real.sleep(max(sec, deadline - real.monotonic() + 0.05))
        records.time = Clock
        try:
            with records.request_deadline(deadline), self.assertRaises(records.LockBusy):
                with records.locked(f, 'a'):
                    pass
            # cid 세대도 같다 — 살아 있는 남의 세대가 자는 사이 풀려도 마감이 지났으면 잡지 않는다
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / 'g1').write_text(f'{FOREIGN} holder')
            deadline = real.monotonic() + 0.3

            def sleep2(sec):
                (self.dir / 'g1.free').write_text('')
                real.sleep(max(sec, deadline - real.monotonic() + 0.05))
            Clock.sleep = staticmethod(sleep2)
            with self.assertRaises(records.LockBusy):
                records._gen_acquire(str(self.dir), deadline=deadline)
            self.assertEqual(sorted(os.listdir(self.dir)), ['g1', 'g1.free'])
        finally:
            records.time = real
            holder.close()

    def test_wake_late_node(self):
        self.assertEqual(self.node('wake-late'), {'r': 'EKOKBARBUSY'})

    def test_expired_node(self):
        self.assertEqual(self.node('expired'), {'r': 'EKOKBARBUSY', 'files': []})

    def check_busy_file(self, got):
        r, took, shot, files = got
        self.assertEqual(r, 'busy', got)
        self.assertGreater(took, 0.8)
        self.assertLess(took, 3)
        self.assertFalse(shot, '이번에 쓴 사진이 남았다')
        self.assertEqual(files, ['g1', 'g1.free'])   # 쥐었던 cid 세대는 풀었다

    def test_busy_file_python(self):
        self.dir.parent.mkdir(parents=True, exist_ok=True)
        f = self.dir.parent / 'asks.md'
        holder = subprocess.Popen([sys.executable, '-c', 'import fcntl, sys, time; f = open(sys.argv[1], "a"); fcntl.flock(f, fcntl.LOCK_EX); '
                                   'print("held", flush=True); time.sleep(4)', str(f)], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), 'held')
            shot = self.dir.parent / 'shot-2.png'

            def prepare():
                shot.write_text('png')
                return {'id': 'cccccccccccc', 'images': [str(shot)], 'text': 'x'}
            t0 = time.time()
            try:
                records.save_once(str(self.dir.parent), 'busy-cid-0001', prepare,
                                  lambda ask: records.append_ask(str(self.dir.parent), ask['id'], '요청: x', __import__('datetime').datetime.now()),
                                  time.monotonic() + 1)
                r = 'saved'
            except records.LockBusy:
                r = 'busy'
            self.check_busy_file((r, time.time() - t0, shot.exists(), sorted(os.listdir(self.dir))))
        finally:
            holder.kill()
            holder.wait()
            holder.stdout.close()

    def test_busy_file_node(self):
        self.dir.parent.mkdir(parents=True, exist_ok=True)
        holder = subprocess.Popen(['node', str(self.tmp.path / 'run.mjs'), json.dumps([str(self.dir), 'hold', FOREIGN])], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), 'held')
            o = self.node('busy-file')
            self.check_busy_file(('busy' if o['r'] == 'EKOKBARBUSY' else o['r'], o['took'] / 1000, o['shot'], o['files']))
        finally:
            holder.kill()
            holder.wait()
            holder.stdout.close()

    def test_lost_python(self):
        self.check_lost(self.lost_python)

    def test_lost_node(self):
        self.check_lost(self.lost_node)

    def test_probe_python(self):
        self.check_probe('python')

    def test_probe_node(self):
        self.check_probe('node')

    def test_python(self):
        self.check(self.python, self.python)

    def test_node(self):
        self.check(self.node, self.node)

    def test_python_dies_node_takes(self):
        self.check(self.python, self.node)

    def test_node_dies_python_takes(self):
        self.check(self.node, self.python)


if __name__ == '__main__':
    unittest.main()
