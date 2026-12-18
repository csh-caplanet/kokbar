"""콕바 ↔ Atelier 세 모드 회귀 — W8 (2026-12-04). 설계 정본 .tmp/forge-suite/a2-link.md 「세 모드」 · A2 시험 표 4-2.

모드 × 수신기 판 × 저장소 × 폭:
  (a) 콕바만      — 수신기 Python · Node (저장소 없음)
  (b) Atelier 만  — 저장소 sqlite · jsonl (수신기 없음)
  (c) 둘 다       — kb up / kb down, 수신기 Python · Node × 저장소 sqlite · jsonl
  브라우저(Playwright chromium) 1440 · 375

칸 (A2 4-2 시험 표 그대로):
  a-1  콕바만 — /ping atelier:false · 막대에 Atelier UI 0(칩 · 칩 줄 · localStorage kokbar-atelier:*) — card-links.json 이 있어도
  b-1  Atelier 채팅 보내기 → kb watch 에 ASK, kb say --card --state → 카드 한 장만 바뀜 · 연동 UI 0
  c-1  앱 막대 문의(짚은 곳 2 · 사진 1) → 1초 안에 「콕바 받은 칸」 카드 kq-<id>, Atelier 화면에 사진 · 짚은 곳
  c-2  Atelier 채팅 → 수신기 로그에 ASK · source "Atelier", kokbar wait --source Atelier 가 받음
  c-3  kokbar say --card --state 확인대기 (hook atelier_hub) → Atelier 카드 상태 · 막대 칩 둘 다 바뀜
  c-4  수신기 끈 채 Atelier 3건 → 대기 3(배지) → 켜면 정확히 3건 (다시 봐도 3)
  c-5  Atelier 끈 채 say --card → link-inbox → 켜면 한 번만 (다시 켜도 한 번)
  c-6  옛 실행 파일(죽은 pid · 다른 nonce) → 믿지 않음 (두 방향)
  c-7  같은 포트에 다른 project 수신기 → mismatch · 넘기기 멈춤 · 대기열 지킴 → 원래 수신기면 넘어감
  c-8  켜는 차례 둘(콕바 먼저 · Atelier 먼저) · kb up/down 두 번 → 같은 결과
  c-9  375 에서 칩 · 배지 가로 넘침 0
  c-10 Python 수신기와 Node 수신기가 같은 폴더 → /history card 칸 바이트 같음
  c-11 수신기 project 빈값(kokbar.toml project 줄 없음) → Atelier mismatch · 넘기기 · 받은 칸 · card-links.json 멈춤 (검토 B1)

판정은 실제 결과(서버 JSON · 파일 · 로그 줄 · 그린 DOM 수치)로만. 쓰기는 임시 프로젝트 폴더(.tmp/forge-suite/impl/W8/runs/)에만.
포트는 port-ledger pick 4300-4309 + check 로 받은 것만, 띄운 PID 만 끈다(포트로 끄지 않음).

  python3 atelier/sim/link_sim.py                       # 전부
  python3 atelier/sim/link_sim.py --only c:python:sqlite --keep
  python3 atelier/sim/link_sim.py --no-browser
결과: atelier/sim/out/<날짜>/link-report.txt · link-report.json
"""
import argparse
import datetime as dt
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

FORGE = Path(__file__).resolve().parents[2]
KB = FORGE / 'bin' / 'kb'
KOKBAR = FORGE / 'kokbar' / 'bin' / 'kokbar'
HOOK = FORGE / 'kokbar' / 'server' / 'hooks' / 'atelier_hub.py'
LEDGER = Path.home() / 'Projects/atlas/docs/projects/common/tools/port-ledger.py'
NODE_PATH = FORGE / '.tmp/kokbar-lab/runner/node_modules'
RUNS = FORGE / '.tmp/forge-suite/impl/W8/runs'
TODAY = dt.date.today().isoformat()
OUT = FORGE / 'atelier/sim/out' / TODAY
PROJECT = 'kokbar-demo'          # demo/v1.html 의 data-project 와 같아야 막대가 「연결됨」
BOARD = 'w8'
OWNER = 'forge'

R = []          # 결과 줄
PIDS = set()    # 내가 띄운 PID (끝에 이것만 끈다)


# ── 기록 ──────────────────────────────────────────────────
def rec(cell, mode, runtime, store, width, tool, ok, detail=''):
    r = {'cell': cell, 'mode': mode, 'runtime': runtime or '-', 'store': store or '-', 'width': width or '-', 'tool': tool,
         'result': 'pass' if ok is True else ('skip' if ok is None else 'fail'), 'detail': detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)}
    R.append(r)
    print(f"  {r['result'].upper():4} {cell:5} {mode} {r['runtime']:6} {r['store']:6} {str(r['width']):4} {tool:10} {r['detail'][:160]}", flush=True)
    return ok


# ── 포트 ──────────────────────────────────────────────────
def ports(n):
    got = []
    for p in list(range(4304, 4310)) + list(range(8793, 8800)):
        if p in (8792,) or len(got) == n:
            continue
        if subprocess.run(['python3', str(LEDGER), 'check', str(p), '--owner', OWNER], capture_output=True).returncode == 0 and not listening(p):
            got.append(p)
    if len(got) < n:
        raise SystemExit(f'빈 포트가 모자람 ({got})')
    return got


def listening(p):
    import socket
    s = socket.socket()
    s.settimeout(0.3)
    try:
        return s.connect_ex(('127.0.0.1', p)) == 0
    finally:
        s.close()


# ── HTTP ──────────────────────────────────────────────────
def http(method, url, body=None, origin=None, token=None, ctype='text/plain;charset=UTF-8', timeout=8):
    h = {}
    if origin:
        h['Origin'] = origin
    if token:
        h['X-Devtools-Token'] = token
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        h['Content-Type'] = ctype
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        return 0, str(e).encode()


def jget(url, **kw):
    st, b = http('GET', url, **kw)
    try:
        return st, json.loads(b)
    except ValueError:
        return st, None


def until(fn, timeout=10.0, step=0.1):
    end = time.monotonic() + timeout
    v = None
    while time.monotonic() < end:
        try:
            v = fn()
        except Exception:   # noqa: BLE001 — 기다리는 동안의 연결 오류는 다시
            v = None
        if v:
            return v
        time.sleep(step)
    return v


# ── 프로세스 ───────────────────────────────────────────────
def spawn(cmd, cwd, log, env=None):
    f = open(log, 'ab')
    p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    f.close()
    PIDS.add(p.pid)
    return p


class Detached:
    """내 자식이 아닌 프로세스 — sh 가 띄우고 바로 끝나 launchd 가 거둔다. 사람이 터미널에서 켠 것과 같게(kb down 이 SIGTERM 뒤 좀비를 「안 꺼짐」 으로 보지 않게)."""
    def __init__(self, pid):
        self.pid = pid


def spawn_detached(cmd, cwd, log, env=None):
    r = subprocess.run(['sh', '-c', 'log=$1; shift; "$@" >>"$log" 2>&1 </dev/null & echo $!', 'sh', str(log), *map(str, cmd)],
                       cwd=str(cwd), env=env, capture_output=True, text=True, start_new_session=True)
    pid = int(r.stdout.strip())
    PIDS.add(pid)
    return Detached(pid)


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def stop(pid, wait=5.0):
    if not pid:
        return True
    try:
        os.kill(int(pid), signal.SIGTERM)
    except ProcessLookupError:
        PIDS.discard(pid)
        return True
    end = time.monotonic() + wait
    while time.monotonic() < end:
        try:
            if os.waitpid(int(pid), os.WNOHANG)[0] == int(pid):
                break
        except ChildProcessError:
            if not alive(pid):
                break
        time.sleep(0.05)
    else:
        try:
            os.kill(int(pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
    PIDS.discard(pid)
    return not alive(pid)


def read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def proc_cmd(pid):
    return subprocess.run(['ps', '-o', 'command=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()


# ── 임시 프로젝트 ───────────────────────────────────────────
class Proj:
    def __init__(self, name, mode, runtime, store, at, kb, web):
        self.mode, self.runtime, self.store = mode, runtime, store
        self.at, self.kbp, self.web = at, kb, web
        self.root = RUNS / f'{name}-{secrets.token_hex(3)}'
        self.root.mkdir(parents=True)
        self.dv = self.root / '.devtools'
        self.kbdir = self.root / 'kb'
        self.web_origin = f'http://127.0.0.1:{web}'
        self.at_origin = f'http://127.0.0.1:{at}'
        self.rx = f'http://127.0.0.1:{kb}'
        self.env = dict(os.environ, KOKBAR_FORGE_DIR='off', DEVTOOLS_CONFIG='', PYTHONDONTWRITEBYTECODE='1')
        self.env.pop('DEVTOOLS_CONFIG')
        self.env.pop('KOKBAR_CONFIG', None)
        if runtime:
            self.env['KOKBAR_RUNTIME'] = runtime
        if mode in ('b', 'c'):
            self.write_devtools(link='off' if mode == 'b' else 'auto')
        if mode in ('a', 'c'):
            self.kbdir.mkdir()
            (self.root / 'kokbar.toml').write_text(
                f'project = "{PROJECT}"\ndir = "kb"\n[serve]\nport = {kb}\nmode = "continuous"\norigins = ["{self.web_origin}"]\nlink = "auto"\n', encoding='utf-8')

    def write_devtools(self, link):
        self.dv.mkdir()
        (self.root / 'src').mkdir()
        cards = [{'id': f'w8-real-{i}', 'title': f'시험 결함 {i}', 'cat': 'admin', 'group': '시험 묶음', 'sub': '', 'kind': 'real', 'status': 'open',
                  'status_ko': '남은 결함', 'severity': 'mid', 'risk': '보통', 'area': '화면', 'location': '시험 화면'} for i in range(1, 4)]
        (self.root / 'src/cards.json').write_text(json.dumps({'cards': cards, 'counts': {'ask': 0, 'open': 3, 'fail_cells': 0, 'fixed': 0}}, ensure_ascii=False), encoding='utf-8')
        (self.dv / 'config.toml').write_text(
            f'project = "{PROJECT}"\nport = {self.at}\ndata = "data"\n\n[hub]\nmodules = ["kokbar"]\n\n[kokbar]\norigins = ["{self.web_origin}"]\nlegacy_port = 0\n\n'
            f'[store]\nbackend = "{self.store}"\nmd_export = "data/asks.md"\n\n'
            f'[atelier]\nenabled = true\nboard = "{BOARD}"\ntitle = "W8 시험"\nsource = "../src/cards.json"\n\n[atelier.link]\nkokbar = "{link}"\nauto_cards = "inbox"\n',
            encoding='utf-8')

    # 명령
    def kb(self, *a, timeout=40):
        r = subprocess.run([str(KB), '--config', str(self.dv / 'config.toml'), *map(str, a)], cwd=str(self.root), env=self.env,
                           capture_output=True, text=True, timeout=timeout)
        self.track()
        return r

    def track(self):
        for p in (self.run_at(), self.run_kb()):
            if p and p.get('pid'):
                PIDS.add(int(p['pid']))

    def run_at(self):
        return read_json(self.dv / 'data/run.json')

    def run_kb(self):
        return read_json(self.kbdir / '.run/kokbar.json')

    def token(self):
        try:
            return (self.dv / 'token').read_text().strip()
        except OSError:
            return ''

    def data(self):
        st, d = jget(f'{self.at_origin}/__at/boards/{BOARD}/data', origin=self.at_origin)
        return d if st == 200 else None

    def link(self):
        st, d = jget(f'{self.at_origin}/__at/link', origin=self.at_origin)
        return d if st == 200 else None

    def at_ping(self):
        st, d = jget(f'{self.at_origin}/__at/ping')
        return d if st == 200 else None

    def kb_ping(self):
        st, d = jget(f'{self.rx}/ping')
        return d if st == 200 else None

    def history_raw(self):
        return http('GET', f'{self.rx}/history?limit=200', origin=self.web_origin)

    def events(self, types=None):
        st, d = jget(f'{self.at_origin}/__hub/events/poll?since=0', origin=self.at_origin)
        evs = (d or {}).get('events') or []
        return [e for e in evs if not types or e.get('type') in types]

    def asks_md(self):
        try:
            return (self.kbdir / 'asks.md').read_text(encoding='utf-8')
        except OSError:
            return ''

    def kokbar(self, *a, env=None):
        return subprocess.run([str(KOKBAR), *map(str, a)], cwd=str(self.root), env=env or self.env, capture_output=True, text=True, timeout=40)

    def say(self, ask, text, card=None, state=None, kind='진행'):
        a = ['say', '--dir', self.kbdir, '--ask', ask, '--kind', kind]
        if card:
            a += ['--card', card, '--state', state, '--hook', f'python3 {HOOK} --devtools {self.dv}']
        return self.kokbar(*a, text)

    def start_kb_direct(self, runtime=None, cwd=None, extra=(), env_over=None):
        env = dict(self.env, KOKBAR_CONFIG=str(self.root / 'kokbar.toml'))
        if runtime:
            env['KOKBAR_RUNTIME'] = runtime
        if env_over:
            env.update(env_over)
        log = self.root / 'kokbar-direct.log'
        p = spawn_detached([KOKBAR, 'serve', *extra], cwd or self.root, log, env)
        ok = until(lambda: (self.run_kb() or {}).get('pid') == p.pid and self.kb_ping(), 10)
        return p, bool(ok)

    def start_at_direct(self):
        log = self.root / 'atelier-direct.log'
        p = spawn_detached([KB, '--config', self.dv / 'config.toml', 'serve'], self.root, log, self.env)
        ok = until(lambda: (self.run_at() or {}).get('pid') == p.pid and self.at_ping(), 10)
        return p, bool(ok)

    def stop_kb(self):
        r = self.run_kb()
        if r and r.get('pid'):
            stop(int(r['pid']))
        return until(lambda: not listening(self.kbp), 5)

    def stop_at(self):
        r = self.run_at()
        if r and r.get('pid'):
            stop(int(r['pid']))
        return until(lambda: not listening(self.at), 5)


# ── 브라우저 (Playwright) ────────────────────────────────────
STEP_JS = r"""
// link_sim.py 가 쓰는 브라우저 한 걸음 — node step.mjs '<json>' → 한 줄 JSON
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const A = JSON.parse(process.argv[2]);
const out = { ok: true };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const W0 = A.step === 'app_hist' ? 1440 : A.width;   // 375 에서는 기록 단추가 접혀 있다 — 1440 에서 열고 폭을 줄여 잰다(catalog-18 W 와 같은 방법)
const ctx = await b.newContext({ viewport: { width: W0, height: W0 <= 375 ? 812 : 900 } });
const pg = await ctx.newPage();
const errs = []; pg.on('pageerror', (e) => errs.push(String(e).slice(0, 200)));
const until = async (fn, ms = 8000) => { const t0 = Date.now(); for (;;) { let v; try { v = await fn(); } catch (e) { v = null; } if (v) return v; if (Date.now() - t0 > ms) return v; await sleep(120); } };
const bar = (s) => pg.locator(`kokbar-bar ${s}`);
const R = `document.querySelector('kokbar-bar')?.shadowRoot`;
const ovApp = () => pg.evaluate(`(() => { const d = document.documentElement, h = ${R}?.querySelector('.history'), l = h?.querySelector('[data-h-list]');
  const hr = h?.getBoundingClientRect(), chips = h ? [...h.querySelectorAll('[data-card-chip]')].map((c) => c.getBoundingClientRect()).filter((r) => r.width) : [];
  return { doc: d.scrollWidth - d.clientWidth, hist: h ? h.scrollWidth - h.clientWidth : null, list: l ? l.scrollWidth - l.clientWidth : null,
    chipOut: hr ? chips.filter((r) => r.left < hr.left - 1 || r.right > hr.right + 1).length : 0, chips: chips.length }; })()`);
const ovAt = () => pg.evaluate(() => { const els = [document.documentElement, document.querySelector('#top'), document.querySelector('#list'), document.querySelector('#nav')];
  const b = document.querySelector('#kbLink'), r = b && !b.hidden ? b.getBoundingClientRect() : null;
  return { over: els.filter((e) => e && e.scrollWidth > e.clientWidth + 1).map((e) => e.id || e.tagName), badgeOut: r ? (r.right > innerWidth + 1 || r.left < -1) : false }; });
const DEMO = `${A.web}/demo/v1.html?ask=${encodeURIComponent(A.rx || '')}&chat=off&project=${A.project}`;
try {
  if (A.step === 'app_ask') {
    await pg.goto(DEMO);
    out.linked = !!(await until(() => bar('.bar.is-linked').count(), 10000));
    await bar('[data-pick]').click();
    await pg.locator('td', { hasText: '김하나' }).click();
    await pg.locator('input[name=who]').click();
    await pg.keyboard.press('Escape');
    await until(() => bar('.pop').isVisible(), 3000);
    out.pins = await bar('.pin').count();
    await pg.evaluate(async () => { const c = Object.assign(document.createElement('canvas'), { width: 120, height: 80 }); const g = c.getContext('2d'); g.fillStyle = '#c8a15a'; g.fillRect(0, 0, 120, 80);
      const blob = await new Promise((r) => c.toBlob(r, 'image/png')); const dt = new DataTransfer(); dt.items.add(new File([blob], 'x.png', { type: 'image/png' }));
      document.querySelector('kokbar-bar').shadowRoot.querySelector('.pop textarea').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, composed: true })); });
    out.shots = await until(() => bar('.shot').count(), 3000);
    await bar('.pop textarea').fill(A.text);
    await bar('[data-send]').click();
    const t0 = Date.now();
    const hist = async () => (await (await pg.request.get(A.rx + '/history?limit=20', { headers: { Origin: A.web } })).json()).items || [];
    const it = await until(async () => (await hist()).find((x) => JSON.stringify(x).includes(A.text)), 8000);
    out.id = it?.id || ''; out.msAsk = Date.now() - t0;
    if (A.at && out.id) {
      const kid = 'kq-' + out.id;
      const got = await until(async () => { const r = await pg.request.get(`${A.at}/__at/boards/${A.board}/data`, { headers: { Origin: A.at } }); const d = await r.json(); return (d.cards || []).find((c) => c.id === kid); }, 10000, 50);
      out.msCard = got ? Date.now() - t0 : -1; out.card = got ? { id: got.id, inbox: got.inbox, kind: got.kind, images: got.kokbar?.images, pins: got.kokbar?.pins } : null;
    }
  } else if (A.step === 'app_hist') {
    if (A.clear) { await pg.goto(DEMO); await pg.evaluate(() => localStorage.clear()); }
    await pg.goto(DEMO);
    out.linked = !!(await until(() => bar('.bar.is-linked').count(), 10000));
    await sleep(A.settle || 2500);   // /ping atelier → /about 를 볼 틈
    const openHist = async () => { if (await pg.evaluate(`!${R}.querySelector('.history').hidden`)) await bar('[data-history]').click(); await bar('[data-history]').click();
      await until(() => pg.evaluate(`${R}.querySelectorAll('[data-h-list] details.h-item').length > 0`), 8000); };
    const row = () => pg.evaluate(`(() => { const d = ${R}.querySelector('[data-h-list] details.h-item[data-ask-id="${A.id}"]:not([data-src])'); if (!d) return null;
      const a = d.querySelector('[data-card-chip]'); return { chip: a?.textContent || '', href: a?.getAttribute('href') || '', line: !!d.querySelector('[data-card-line]') }; })()`);
    let r = null;
    for (let i = 0; i < (A.tries || 1); i++) { await openHist(); r = await row(); if (!A.want || (r && r.chip && new RegExp(A.want).test(r.chip))) break; await sleep(1500); }
    if (A.width !== W0) { await pg.setViewportSize({ width: A.width, height: 812 }); await sleep(400); r = await row(); }
    out.row = r;
    out.anyChip = await pg.evaluate(`${R}.querySelectorAll('[data-card-chip],[data-card-line]').length`);
    out.ls = await pg.evaluate(() => Object.keys(localStorage).filter((x) => x.startsWith('kokbar-atelier:')));
    out.ov = await ovApp();
  } else if (A.step === 'at_view') {
    await pg.goto(`${A.at}/#n=inbox&f=all`);
    await until(() => pg.evaluate(() => !!document.querySelector('#list')), 8000);
    const kid = A.kid;
    out.inList = !!(await until(() => pg.evaluate((kid) => !!document.querySelector(`#list section.cz[data-card="${kid}"]`), kid), 8000));
    out.inboxCt = await pg.evaluate(() => document.querySelector('[data-inboxnav] .ct')?.textContent ?? (document.querySelector('option[value="inbox"]')?.textContent || null));
    await pg.evaluate((kid) => { const d = document.querySelector(`#list details[data-id="${kid}"]`); if (d) d.open = true; }, kid);
    const tab = pg.locator(`#list details[data-id="${kid}"] [data-ktab="kokbar"]`);
    out.tab = await tab.count();
    if (out.tab) {
      await tab.click();
      out.pins = !!(await until(() => pg.evaluate((kid) => { const x = document.querySelector(`#list details[data-id="${kid}"] .kbx`); return x && !x.hidden && /김하나|who/.test(x.textContent); }, kid), 6000));
      out.pinText = await pg.evaluate((kid) => document.querySelector(`#list details[data-id="${kid}"] .kbx`)?.textContent.replace(/\s+/g, ' ').slice(0, 240), kid);
      out.img = !!(await until(() => pg.evaluate((kid) => { const im = document.querySelector(`#list details[data-id="${kid}"] .kbx img`); im?.scrollIntoView({ block: 'center' });
        return im && im.complete && im.naturalWidth > 0 && /\/__at\/shot\//.test(im.src); }, kid), 6000));
    }
    out.badge = await pg.evaluate(() => { const b = document.querySelector('#kbLink'); return b && !b.hidden ? b.textContent : ''; });
    out.ov = await ovAt();
  } else if (A.step === 'at_chat') {
    await pg.goto(`${A.at}/`);
    out.linked = !!(await until(() => bar('.bar.is-linked').count(), 10000));
    out.src = await pg.evaluate(() => [...document.scripts].map((s) => s.src).filter((s) => /kokbar\.js/.test(s)));
    if (A.width <= 768) { await bar('.badge').click(); out.unfolded = await until(() => bar('.bar.is-open').count(), 3000); }   // 좁으면 왼쪽 아래 접힌 단추를 눌러 펼친다(설계)
    await bar('[data-ask]').click();
    await until(() => bar('.pop').isVisible(), 3000);
    await bar('.pop textarea').fill(A.text);
    await bar('[data-send]').click();
    out.sent = !!(await until(async () => !(await bar('.pop').isVisible()), 5000));
    out.ov = await ovAt();
  } else if (A.step === 'at_badge') {
    await pg.goto(`${A.at}/`);
    const re = new RegExp(A.want);
    out.badge = await until(() => pg.evaluate(() => { const b = document.querySelector('#kbLink'); return b && !b.hidden ? b.textContent : ''; }).then((t) => re.test(t) ? t : ''), A.ms || 15000)
      || await pg.evaluate(() => { const b = document.querySelector('#kbLink'); return b && !b.hidden ? b.textContent : '(숨김)'; });
    out.match = re.test(out.badge);
    out.act = await pg.evaluate(() => { const a = document.querySelector('#kbAct'); return a && !a.hidden ? a.getAttribute('href') : ''; });
    out.ov = await ovAt();
  } else if (A.step === 'at_noui') {
    await pg.goto(`${A.at}/#n=all&f=all`);
    await sleep(3000);
    out.v = await pg.evaluate(() => ({ badge: !!document.querySelector('#kbLink:not([hidden])'), compat: !!document.querySelector('#kbCompat:not([hidden])'), act: !!document.querySelector('#kbAct:not([hidden])'),
      inbox: document.querySelectorAll('[data-inboxnav], option[value="inbox"]').length, tabs: document.querySelectorAll('.ktabs, .kbx').length, cards: document.querySelectorAll('#list section.cz').length }));
    out.linked = !!(await until(() => bar('.bar.is-linked').count(), 8000));
    out.ov = await ovAt();
  }
} catch (e) { out.ok = false; out.error = String(e).slice(0, 400); }
out.errs = errs;
await b.close();
console.log(JSON.stringify(out));
"""


def browser(step, **a):
    a['step'] = step
    a.setdefault('project', PROJECT)
    a.setdefault('board', BOARD)
    js = RUNS / 'step.mjs'
    if not js.exists():
        js.write_text(STEP_JS, encoding='utf-8')
    env = dict(os.environ, NODE_PATH=str(NODE_PATH))
    r = subprocess.run(['node', str(js), json.dumps(a, ensure_ascii=False)], capture_output=True, text=True, timeout=120, env=env, cwd=str(RUNS))
    line = (r.stdout.strip().splitlines() or [''])[-1]
    try:
        return json.loads(line)
    except ValueError:
        return {'ok': False, 'error': (r.stderr or r.stdout)[-400:]}


def static_site(web, root):
    log = root / 'web.log'
    p = spawn(['python3', '-m', 'http.server', str(web), '--bind', '127.0.0.1', '-d', FORGE / 'kokbar'], root, log)
    until(lambda: listening(web), 5)
    return p


def card_bytes(raw):
    """/history 응답 바이트에서 "card":{…} 조각만 (id 순서)."""
    return re.findall(rb'"id":\s*"([0-9a-f]{12})"[^{}]*?"card":\s*(\{[^{}]*\})', raw)


# ── 모드 a ────────────────────────────────────────────────
def mode_a(runtime, P, widths, use_browser):
    site = static_site(P.web, P.root)
    try:
        p, ok = P.start_kb_direct(runtime)
        cmdline = proc_cmd(p.pid)
        rt_ok = ('node' in cmdline) == (runtime == 'node')
        ping = P.kb_ping() or {}
        rec('a-1', 'a', runtime, None, None, 'http', ok and rt_ok and ping.get('atelier') is False and 'cards' in (ping.get('caps') or []),
            {'ping': {k: ping.get(k) for k in ('tool', 'server', 'atelier', 'caps')}, 'proc': cmdline[:80]})
        if not use_browser:
            return
        r = browser('app_ask', web=P.web_origin, rx=P.rx, at=None, width=1440, text='W8 a-1 앱 문의 ' + secrets.token_hex(3))
        kid = r.get('id')
        rec('a-1', 'a', runtime, None, 1440, 'playwright', bool(r.get('ok') and r.get('linked') and kid and r.get('pins') == 2), {k: r.get(k) for k in ('linked', 'id', 'pins', 'shots', 'msAsk', 'error')})
        if kid:   # Atelier 없는 수신기 폴더에 card-links.json 이 있어도 막대는 칩을 안 그린다
            (P.kbdir / 'card-links.json').write_text(json.dumps({kid: {'card': 'kq-' + kid, 'state': '처리중', 'title': 'a-1', 'at': '2026-12-04 12:00'}}, ensure_ascii=False), encoding='utf-8')
            st, raw = P.history_raw()
            rec('a-1', 'a', runtime, None, None, 'http', st == 200 and b'"card"' in raw, '/history 에 card 칸 실림(막대가 숨겨야 함) ' + str(st))
        for w in widths:
            h = browser('app_hist', web=P.web_origin, rx=P.rx, width=w, id=kid or '', clear=True)
            ov = h.get('ov') or {}
            ok = h.get('ok') and h.get('linked') and h.get('row') is not None and h.get('anyChip') == 0 and not h.get('ls') and ov.get('doc', 1) <= 0 and (ov.get('hist') or 0) <= 0
            rec('a-1', 'a', runtime, None, w, 'playwright', bool(ok), {k: h.get(k) for k in ('linked', 'row', 'anyChip', 'ls', 'ov', 'errs', 'error')})
    finally:
        r = P.run_kb()
        if r:
            stop(r.get('pid'))
        stop(site.pid)


# ── 모드 b ────────────────────────────────────────────────
def mode_b(store, P, widths, use_browser):
    r = P.kb('up')
    pa = P.run_at() or {}
    up_ok = r.returncode == 0 and pa.get('pid') and '연동 끔' in r.stdout and not P.run_kb()
    lk = P.link() or {}
    rec('b-1', 'b', None, store, None, 'http', bool(up_ok and lk.get('mode') == 'off' and (lk.get('kokbar') or {}).get('state') == 'off'),
        {'kb up': r.stdout.strip().splitlines()[-1:] + r.stderr.strip().splitlines()[-1:], 'link': {'mode': lk.get('mode'), 'state': (lk.get('kokbar') or {}).get('state')}})
    try:
        # kb say --card — 한 장만 바뀜 (HTTP 확인, 브라우저 없이도)
        d0 = P.data() or {}
        s0 = {k: v.get('state') for k, v in (d0.get('state') or {}).items()}
        e0 = len(P.events(['card.state']))
        r = P.kb('say', '--card', 'w8-real-2', '--state', '처리중', 'b-1 한 장만')
        d1 = P.data() or {}
        s1 = {k: v.get('state') for k, v in (d1.get('state') or {}).items()}
        changed = sorted(k for k in set(s0) | set(s1) if s0.get(k) != s1.get(k))
        e1 = P.events(['card.state'])
        ncards = len(d1.get('cards') or [])
        rec('b-1', 'b', None, store, None, 'http', r.returncode == 0 and changed == ['w8-real-2'] and s1.get('w8-real-2') == '처리중' and len(e1) - e0 == 1 and ncards == 3,
            {'rc': r.returncode, 'changed': changed, 'card.state 사건': len(e1) - e0, 'cards': ncards, 'err': r.stderr[-120:]})
        if not use_browser:
            return
        for w in widths:
            txt = f'W8 b-1 채팅 {w} {secrets.token_hex(3)}'
            log = P.root / f'watch-{w}.log'
            wp = spawn([KB, '--config', P.dv / 'config.toml', 'watch', '--as', 'claude', '--max', '1'], P.root, log, P.env)   # 앞 폭의 문의가 처리 전으로 먼저 나오므로 --once 없이 이 글을 기다린다
            time.sleep(1.0)
            c = browser('at_chat', at=P.at_origin, width=w, text=txt)
            got = until(lambda: ('ASK' in log.read_text(encoding='utf-8', errors='replace') and txt in log.read_text(encoding='utf-8', errors='replace')) or None, 15)
            line = next((ln for ln in log.read_text(encoding='utf-8', errors='replace').splitlines() if 'ASK' in ln and txt in ln), '')
            stop(wp.pid)
            rec('b-1', 'b', None, store, w, 'playwright', bool(c.get('ok') and c.get('linked') and c.get('sent') and got),
                {'linked': c.get('linked'), 'unfolded': c.get('unfolded'), 'sent': c.get('sent'), 'src': c.get('src'), 'watch': line[:140], 'error': c.get('error'), 'errs': c.get('errs')})
            n = browser('at_noui', at=P.at_origin, width=w)
            v, ov = n.get('v') or {}, n.get('ov') or {}
            rec('b-1', 'b', None, store, w, 'playwright', bool(n.get('ok') and not v.get('badge') and not v.get('compat') and not v.get('act') and not v.get('inbox') and not v.get('tabs') and v.get('cards') == 3 and not ov.get('over')),
                {'연동 UI': v, 'ov': ov, 'error': n.get('error')})
    finally:
        r = P.kb('down')
        rec('b-1', 'b', None, store, None, 'http', r.returncode == 0 and not listening(P.at) and not (P.dv / 'data/run.json').exists(), 'kb down: ' + ' / '.join(r.stdout.strip().splitlines()))


# ── 모드 c ────────────────────────────────────────────────
def mode_c(runtime, store, P, widths, use_browser):
    other_rt = 'node' if runtime == 'python' else 'python'
    site = static_site(P.web, P.root)
    try:
        _mode_c(runtime, store, P, widths, use_browser, other_rt)
    finally:
        for f in (P.run_kb, P.run_at):
            r = f()
            if r:
                stop(r.get('pid'))
        stop(site.pid)


def linked_both(P, t=12):
    return until(lambda: (P.kb_ping() or {}).get('atelier') is True and ((P.at_ping() or {}).get('kokbar') or {}).get('state') == 'up', t)


def _mode_c(rt, store, P, widths, use_browser, other_rt):
    C = lambda cell, w, tool, ok, d='': rec(cell, 'c', rt, store, w, tool, ok, d)   # noqa: E731
    # ── 켜기 ──
    r = P.kb('up')
    lines = r.stdout.strip().splitlines()
    rk = P.run_kb() or {}
    cmdline = proc_cmd(rk.get('pid')) if rk.get('pid') else ''
    ok = r.returncode == 0 and len(lines) == 2 and bool(linked_both(P))
    C('c-8', None, 'http', ok and (('node' in cmdline) == (rt == 'node')), {'kb up': lines + r.stderr.strip().splitlines()[-1:], 'proc': cmdline[:60]})
    if not ok:
        return
    # ── c-1 앱 막대 문의 → 받은 칸 카드 1초 ──
    kid = ''
    if use_browser:
        a = browser('app_ask', web=P.web_origin, rx=P.rx, at=P.at_origin, width=1440, text='W8 c-1 앱 문의 ' + secrets.token_hex(3))
        kid = a.get('id') or ''
        card = a.get('card') or {}
        ms = a.get('msCard', -1)
        C('c-1', 1440, 'playwright', bool(a.get('ok') and kid and card.get('inbox') and card.get('images') == 1 and 0 <= ms <= 1000),
          {'id': kid, 'msAsk': a.get('msAsk'), 'msCard(보낸 때부터)': ms, 'card': card, 'error': a.get('error')})
    else:
        st, d = jget(f'{P.rx}/ask', origin=P.web_origin)
        st, b = http('POST', f'{P.rx}/ask', {'text': '[로컬 화면 문의]\n화면: 앱\n요청: W8 c-1 HTTP', 'url': P.web_origin + '/x'}, origin=P.web_origin)
        kid = (json.loads(b) if st == 200 else {}).get('id', '')
        t0 = time.monotonic()
        got = until(lambda: any(c['id'] == 'kq-' + kid for c in (P.data() or {}).get('cards', [])), 10, 0.05)
        C('c-1', None, 'http', bool(got) and time.monotonic() - t0 <= 1.0, f'{(time.monotonic() - t0) * 1000:.0f}ms')
    if not kid:
        return
    kq = 'kq-' + kid
    cl = read_json(P.kbdir / 'card-links.json') or {}
    C('c-1', None, 'http', (cl.get(kid) or {}).get('card') == kq, {'card-links.json': cl.get(kid)})
    if use_browser:
        for w in widths:
            v = browser('at_view', at=P.at_origin, width=w, kid=kq)
            C('c-1', w, 'playwright', bool(v.get('ok') and v.get('inList') and v.get('tab') == 1 and v.get('pins') and v.get('img')),
              {k: v.get(k) for k in ('inList', 'inboxCt', 'tab', 'pins', 'img', 'pinText', 'error', 'errs')})
            if w <= 375:
                ov = v.get('ov') or {}
                C('c-9', w, 'playwright', not ov.get('over') and not ov.get('badgeOut'), {'Atelier 받은 칸 · 콕바 탭': ov, 'badge': v.get('badge')})
    # ── c-2 Atelier 채팅 → 수신기 ──
    klog = P.dv / 'data/logs/kokbar.log'
    txt = 'W8 c-2 Atelier 채팅 ' + secrets.token_hex(3)
    wout = P.root / 'wait-c2.out'
    wp = spawn([KOKBAR, 'wait', '--log', klog, '--source', 'Atelier', '--timeout', '25'], P.root, wout, P.env)
    time.sleep(0.8)
    if use_browser:
        c = browser('at_chat', at=P.at_origin, width=1440, text=txt)
        sent = bool(c.get('ok') and c.get('linked') and c.get('sent'))
    else:
        st, _ = http('POST', f'{P.at_origin}/__at/v1/ask', {'text': txt, 'url': P.at_origin + '/'}, origin=P.at_origin)
        sent, c = st == 200, {}
    in_md = until(lambda: txt in P.asks_md(), 10)
    try:
        wp.wait(30)
    except subprocess.TimeoutExpired:
        stop(wp.pid)
    PIDS.discard(wp.pid)
    wtext = wout.read_text(encoding='utf-8', errors='replace')
    logl = [ln for ln in klog.read_text(encoding='utf-8', errors='replace').splitlines() if txt[-6:] in ln or ('ASK' in ln and 'Atelier' in ln)]
    ask_line = next((ln for ln in reversed(klog.read_text(encoding='utf-8', errors='replace').splitlines()) if ln.startswith('ASK') or '"source"' in ln), '')
    src_ok = '"source": "Atelier"' in ask_line or '"source":"Atelier"' in ask_line
    C('c-2', 1440 if use_browser else None, 'playwright' if use_browser else 'http', bool(sent and in_md and wp.returncode == 0 and src_ok),
      {'sent': sent, 'asks.md': bool(in_md), 'wait rc': wp.returncode, 'wait': wtext.strip()[:160], 'log ASK': ask_line[:200], 'error': c.get('error')})
    # ── c-3 say --card --state 확인대기 → 카드 · 칩 ──
    r = P.say(kid, 'W8 c-3 확인 부탁', card=kq, state='확인대기')
    st_ok = until(lambda: ((P.data() or {}).get('state') or {}).get(kq, {}).get('state') == '확인대기', 8)
    cl_ok = until(lambda: ((read_json(P.kbdir / 'card-links.json') or {}).get(kid) or {}).get('state') == '확인대기', 8)
    st, raw = P.history_raw()
    hist_card = re.search(rb'"card":\s*\{[^{}]*"card":\s*"' + kq.encode() + rb'"[^{}]*\}', raw)
    C('c-3', None, 'http', bool(r.returncode == 0 and st_ok and cl_ok and hist_card and '확인대기'.encode() in hist_card.group(0)),
      {'say rc': r.returncode, 'Atelier 상태': bool(st_ok), 'card-links': bool(cl_ok), '/history card': hist_card.group(0).decode()[:160] if hist_card else None, 'err': r.stderr[-160:]})
    if use_browser:
        for w in widths:
            h = browser('app_hist', web=P.web_origin, rx=P.rx, width=w, id=kid, clear=True, want='확인대기', tries=3)
            row, ov = h.get('row') or {}, h.get('ov') or {}
            C('c-3', w, 'playwright', bool(h.get('ok') and re.search('카드 · 확인대기', row.get('chip', '')) and row.get('href', '').endswith('#card=' + kq)),
              {'row': row, 'ls': h.get('ls'), 'error': h.get('error')})
            if w <= 375:
                C('c-9', w, 'playwright', bool(ov.get('chips')) and ov.get('doc', 1) <= 0 and (ov.get('hist') or 0) <= 0 and (ov.get('list') or 0) <= 0 and ov.get('chipOut') == 0,
                  {'앱 막대 기록 칩': ov})
            b = browser('at_badge', at=P.at_origin, width=w, want='콕바 연결')
            if w <= 375:
                ov = b.get('ov') or {}
                C('c-9', w, 'playwright', bool(b.get('match')) and not ov.get('over') and not ov.get('badgeOut'), {'Atelier 배지': b.get('badge'), 'ov': ov})
    # ── c-10 Python · Node 같은 폴더 → card 칸 바이트 ──
    st1, raw1 = P.history_raw()
    P.stop_kb()
    p2, ok2 = P.start_kb_direct(other_rt)
    st2, raw2 = P.history_raw() if ok2 else (0, b'')
    c1, c2 = card_bytes(raw1), card_bytes(raw2)
    C('c-10', None, 'http', bool(ok2 and c1 and c1 == c2), {f'{rt} card 칸': len(c1), f'{other_rt} card 칸': len(c2), '같음': c1 == c2, '본문 전체 같음': raw1 == raw2,
                                                          '다른 곳': [(a, b) for a, b in zip(c1, c2) if a != b][:1] and str([(a, b) for a, b in zip(c1, c2) if a != b][:1])[:200]})
    stop(p2.pid)
    until(lambda: not listening(P.kbp), 5)
    # ── c-4 수신기 꺼진 동안 Atelier 3건 ──
    down = until(lambda: ((P.at_ping() or {}).get('kokbar') or {}).get('state') == 'down', 10)
    texts = [f'W8 c-4 대기 {i} {secrets.token_hex(3)}' for i in range(3)]
    sts = [http('POST', f'{P.at_origin}/__at/v1/ask', {'text': t, 'url': P.at_origin + '/'}, origin=P.at_origin)[0] for t in texts]
    q3 = until(lambda: (P.link() or {}).get('queue') == 3, 6)
    badge = browser('at_badge', at=P.at_origin, width=1440, want='대기 3') if use_browser else {'match': None}
    C('c-4', None, 'http', bool(down and sts == [200] * 3 and q3), {'down': bool(down), 'POST': sts, 'queue': (P.link() or {}).get('queue')})
    if use_browser:
        C('c-4', 1440, 'playwright', bool(badge.get('match')), {'badge': badge.get('badge')})
    r = P.kb('up')
    drained = until(lambda: (P.link() or {}).get('queue') == 0 and all(t in P.asks_md() for t in texts), 20)
    n1 = [P.asks_md().count(t) for t in texts]
    time.sleep(3.5)
    n2 = [P.asks_md().count(t) for t in texts]
    C('c-4', None, 'http', bool(drained) and n1 == [1, 1, 1] and n2 == [1, 1, 1], {'kb up': r.stdout.strip().splitlines(), 'queue': (P.link() or {}).get('queue'), '건수': n1, '3.5초 뒤': n2})
    # 진단 기록 (2026-12-11): 끊김 → 다시 붙음이 link.state down → up 으로 남는다 (글 · 이름 없이)
    tr_rows = []
    for tf in sorted((P.dv / 'data' / 'trace').glob('*.jsonl')):
        for ln in tf.read_text(encoding='utf-8').splitlines():
            try:
                tr_rows.append(json.loads(ln))
            except ValueError:
                pass
    ls = [r.get('why', '') for r in tr_rows if r.get('ev') == 'link.state']
    di = next((i for i, w in enumerate(ls) if w.startswith('down')), -1)
    raw_tr = ''.join(tf.read_text(encoding='utf-8') for tf in (P.dv / 'data' / 'trace').glob('*.jsonl'))
    C('c-4t', None, 'http', bool(di >= 0 and 'up' in ls[di + 1:] and not any(t in raw_tr for t in texts)),
      {'link.state': ls[:8], 'link.send': sum(1 for r in tr_rows if r.get('ev') == 'link.send' and r.get('ok'))})
    # ── c-5 Atelier 꺼진 동안 say --card → link-inbox → 한 번만 ──
    linked_both(P)
    P.stop_at()
    r = P.say(kid, 'W8 c-5 꺼진 동안 완료', card=kq, state='완료', kind='완료')
    inbox_p = P.dv / 'data/link-inbox.jsonl'
    lines0 = inbox_p.read_text(encoding='utf-8').splitlines() if inbox_p.exists() else []
    r2 = P.kb('up')
    applied = until(lambda: ((P.data() or {}).get('state') or {}).get(kq, {}).get('state') == '완료', 10)
    ev = [e for e in P.events(['card.state']) if e.get('ref_id') == kq and (e.get('data') or {}).get('state') == '완료']
    left = inbox_p.read_text(encoding='utf-8').strip() if inbox_p.exists() else ''
    P.stop_at()
    P.kb('up')
    until(lambda: P.at_ping(), 8)
    time.sleep(2.5)
    ev2 = [e for e in P.events(['card.state']) if e.get('ref_id') == kq and (e.get('data') or {}).get('state') == '완료']
    C('c-5', None, 'http', bool(r.returncode == 0 and len(lines0) == 1 and applied and len(ev) == 1 and not left and len(ev2) == 1),
      {'say rc': r.returncode, 'link-inbox 줄': len(lines0), 'why': (json.loads(lines0[0]).get('why') if lines0 else None), '적용': bool(applied),
       '사건 수': len(ev), '남은 줄': left[:80], '다시 켠 뒤 사건 수': len(ev2), 'kb up': r2.stdout.strip().splitlines()[:1]})
    # ── c-6 옛 실행 파일 ──
    linked_both(P)
    # (1) Atelier 쪽: 수신기 실행 파일 nonce 를 바꾸면 믿지 않음 · 죽은 pid 실행 파일도
    rk = P.run_kb()
    good = (P.kbdir / '.run/kokbar.json').read_text(encoding='utf-8')
    bad = dict(rk, nonce=secrets.token_hex(8))
    (P.kbdir / '.run/kokbar.json').write_text(json.dumps(bad), encoding='utf-8')
    s_nonce = until(lambda: ((P.at_ping() or {}).get('kokbar') or {}).get('state') not in ('up', None) and P.at_ping()['kokbar'], 8)
    (P.kbdir / '.run/kokbar.json').write_text(good, encoding='utf-8')
    s_back = until(lambda: ((P.at_ping() or {}).get('kokbar') or {}).get('state') == 'up', 8)
    dead = subprocess.Popen(['true'])
    dead.wait()
    P.stop_kb()
    (P.kbdir / '.run').mkdir(exist_ok=True)
    (P.kbdir / '.run/kokbar.json').write_text(json.dumps(dict(rk, pid=dead.pid)), encoding='utf-8')
    s_dead = until(lambda: ((P.at_ping() or {}).get('kokbar') or {}).get('state') not in ('up', None) and P.at_ping()['kokbar'], 8)
    C('c-6', None, 'http', bool(s_nonce and s_back and s_dead), {'다른 nonce': (s_nonce or {}).get('state') if s_nonce else '(그대로 up)', '되돌림': bool(s_back),
                                                               '죽은 pid': (s_dead or {}).get('state') if s_dead else '(up)', 'why': [(s_nonce or {}).get('why'), (s_dead or {}).get('why')]})
    try:
        (P.kbdir / '.run/kokbar.json').unlink()
    except OSError:
        pass
    P.kb('up')
    linked_both(P)
    # (2) 수신기 쪽: Atelier run.json nonce 를 바꾸면 /ping atelier:false · 되돌리면 true
    ra = (P.dv / 'data/run.json').read_text(encoding='utf-8')
    (P.dv / 'data/run.json').write_text(json.dumps(dict(json.loads(ra), nonce=secrets.token_hex(8))), encoding='utf-8')
    f1 = until(lambda: (P.kb_ping() or {}).get('atelier') is False, 8)
    (P.dv / 'data/run.json').write_text(ra, encoding='utf-8')
    t1 = until(lambda: (P.kb_ping() or {}).get('atelier') is True, 8)
    C('c-6', None, 'http', bool(f1 and t1), {'Atelier run.json 다른 nonce → atelier:false': bool(f1), '되돌림 → true': bool(t1)})
    # ── c-7 같은 포트에 다른 project 수신기 ──
    P.stop_kb()
    od = P.root / 'other'
    od.mkdir()
    op = spawn_detached([KOKBAR, 'serve', P.kbp, '--dir', od, '--project', 'other-proj', '--mode', 'continuous', '--forge-dir', 'off', '--allow-origin', P.web_origin],
               od, od / 'rx.log', dict(P.env))
    until(lambda: (P.kb_ping() or {}).get('project') == 'other-proj', 8)
    mm = until(lambda: ((P.at_ping() or {}).get('kokbar') or {}).get('state') == 'mismatch', 10)
    cl_m0 = (P.kbdir / 'card-links.json').stat().st_mtime_ns
    q0 = (P.link() or {}).get('queue')
    t7 = 'W8 c-7 mismatch ' + secrets.token_hex(3)
    st7, _ = http('POST', f'{P.at_origin}/__at/v1/ask', {'text': t7, 'url': P.at_origin + '/'}, origin=P.at_origin)
    time.sleep(3.5)
    q1 = (P.link() or {}).get('queue')
    other_md = (od / 'asks.md').read_text(encoding='utf-8') if (od / 'asks.md').exists() else ''
    badge = browser('at_badge', at=P.at_origin, width=1440, want='다른 프로젝트') if use_browser else {}
    C('c-7', None, 'http', bool(mm and st7 == 200 and q1 == (q0 or 0) + 1 and t7 not in other_md and (P.kbdir / 'card-links.json').stat().st_mtime_ns == cl_m0),
      {'state': ((P.at_ping() or {}).get('kokbar') or {}).get('state'), 'queue 전 · 뒤': [q0, q1], '다른 수신기에 감': t7 in other_md, 'badge': badge.get('badge')})
    stop(op.pid)
    until(lambda: not listening(P.kbp), 5)
    P.kb('up')
    d7 = until(lambda: (P.link() or {}).get('queue') == 0 and P.asks_md().count(t7) == 1, 20)
    C('c-7', None, 'http', bool(d7), {'원래 수신기로 넘어감': P.asks_md().count(t7), 'queue': (P.link() or {}).get('queue')})
    # ── c-8 켜는 차례 · up/down 두 번 ──
    res = []
    for order in ('kokbar-first', 'atelier-first', 'kb-up-twice'):
        P.kb('down')
        clean0 = not listening(P.at) and not listening(P.kbp) and not P.run_at() and not P.run_kb()
        if order == 'kokbar-first':
            p, _ = P.start_kb_direct(rt)
            time.sleep(1.0)
            r = P.kb('up')
        elif order == 'atelier-first':
            p, _ = P.start_at_direct()
            time.sleep(1.0)
            r = P.kb('up')
        else:
            P.kb('up')
            r = P.kb('up')
        lk = bool(linked_both(P))
        d1 = P.kb('down')
        d2 = P.kb('down')
        gone = until(lambda: not listening(P.at) and not listening(P.kbp), 6)
        files = [bool(P.run_at()), bool(P.run_kb())]
        res.append({'차례': order, '깨끗이 시작': clean0, 'up rc': r.returncode, 'up': [ln[:40] for ln in r.stdout.strip().splitlines()], '연결': lk,
                    'down rc': [d1.returncode, d2.returncode], 'down': [ln[:50] for ln in (d1.stdout + d1.stderr).strip().splitlines()], '꺼짐': bool(gone), '실행 파일 남음': files})
    ok = all(x['깨끗이 시작'] and x['up rc'] == 0 and x['연결'] and x['down rc'] == [0, 0] and x['꺼짐'] and x['실행 파일 남음'] == [False, False] for x in res)
    C('c-8', None, 'http', ok, res)
    # ── c-11 수신기 project 빈값 → mismatch (검토 B1, 2026-12-04) ──
    #   수신기 atelier_probe 는 project 가 정확히 같아야 Atelier 를 믿는다. Atelier 도 한쪽만 비면 up 으로 보지 않는다 — 넘기기 · 짝 파일 · 받은 칸 멈춤
    toml = P.root / 'kokbar.toml'
    toml0 = toml.read_text(encoding='utf-8')
    toml.write_text('\n'.join(ln for ln in toml0.splitlines() if not ln.startswith('project')) + '\n', encoding='utf-8')
    cl_p = P.kbdir / 'card-links.json'
    cl0 = cl_p.stat().st_mtime_ns if cl_p.exists() else None
    pk, okk = P.start_kb_direct(rt)
    pa, oka = P.start_at_direct()
    kbp = P.kb_ping() or {}
    mm = until(lambda: ((P.at_ping() or {}).get('kokbar') or {}).get('state') == 'mismatch' and P.at_ping()['kokbar'], 10)
    t11 = 'W8 c-11 빈 project ' + secrets.token_hex(3)
    st11, _ = http('POST', f'{P.at_origin}/__at/v1/ask', {'text': t11, 'url': P.at_origin + '/'}, origin=P.at_origin)
    k11 = 'c11' + secrets.token_hex(5)
    with open(P.kbdir / 'asks.md', 'a', encoding='utf-8') as f:   # 앱 막대 문의처럼 — 받은 칸 카드로 올리면 안 된다
        f.write(f'\n- [ ] 2026-12-04 12:00 · {k11}\n    종류: 요청\n    출처: localhost:15123\n    요청: c-11 앱 문의\n')
    time.sleep(3.5)
    retries = [e for e in P.events(['outbox.retry'])]
    cards = [c.get('id') for c in (P.data() or {}).get('cards') or []]
    st_after = ((P.at_ping() or {}).get('kokbar') or {}).get('state')
    C('c-11', None, 'http', bool(okk and oka and kbp.get('project') == '' and mm and st11 == 200 and not retries and t11 not in P.asks_md()
                                and ('kq-' + k11) not in cards and (cl_p.stat().st_mtime_ns if cl_p.exists() else None) == cl0 and st_after == 'mismatch'),
      {'수신기 project': kbp.get('project'), 'Atelier': mm or st_after, '대기 다시 보냄': len(retries), '수신기에 감': t11 in P.asks_md(),
       '받은 칸 카드': ('kq-' + k11) in cards, 'card-links 바뀜': (cl_p.stat().st_mtime_ns if cl_p.exists() else None) != cl0})
    stop(pk.pid)
    stop(pa.pid)
    toml.write_text(toml0, encoding='utf-8')
    until(lambda: not listening(P.at) and not listening(P.kbp), 6)


# ── 함께 돌리는 기존 칸 (W2 catalog-18 · W6 link-ui) ──────────
def extra_catalog18(rx, web):
    work = RUNS / f'cat18-{secrets.token_hex(3)}'
    env = dict(os.environ, KB_RX_PORT=str(rx), KB_WEB_PORT=str(web), KOKBAR_FORGE_DIR='off')
    r = subprocess.run(['sh', str(FORGE / 'kokbar/tests/browser/serve-version.sh'), 'build', str(work)], env=env, capture_output=True, text=True, timeout=60)
    for p in (work / 'pids').read_text().split() if (work / 'pids').exists() else []:
        PIDS.add(int(p))
    try:
        env2 = dict(env, KB_ROOT=str(FORGE / 'kokbar'), KB_WORK=str(work))
        t = subprocess.run(['node', str(FORGE / '.tmp/kokbar-lab/r48/test/run-catalog.mjs'), '18'], env=env2, capture_output=True, text=True, timeout=300)
        line = (t.stdout.strip().splitlines() or [''])[-1]
        OUT.mkdir(parents=True, exist_ok=True)   # 그날 첫 실행이면 out/<날짜>/ 가 아직 없다 (r03: FileNotFoundError)
        (OUT / 'catalog-18.log').write_text(t.stdout + t.stderr, encoding='utf-8')
        rec('cat-18', 'a·c', 'python', None, '375·1440', 'playwright', t.returncode == 0 and '"ok":true' in line, line[:200])
    finally:
        for f in ('rx.pid', 'pids'):
            if (work / f).exists():
                for p in (work / f).read_text().split():
                    stop(int(p))


def extra_w6(at, kbp, ctl):
    src = FORGE / '.tmp/forge-suite/impl/W6'
    dst = RUNS / f'w6-{secrets.token_hex(3)}'
    dst.mkdir()
    for f in ('srv.py', 'link-ui.mjs'):
        shutil.copy(src / f, dst / f)
    env = dict(os.environ, NODE_PATH=str(NODE_PATH))
    for m, args in (('b', [at]), ('c', [at, kbp, ctl])):
        log = dst / f'srv-{m}.log'
        p = spawn(['python3', dst / 'srv.py', m, *args], dst, log, env)
        until(lambda: 'READY' in log.read_text(errors='replace'), 15)
        t = subprocess.run(['node', str(dst / 'link-ui.mjs'), m, f'w8-{m}', str(at), str(ctl) if m == 'c' else ''], env=env, capture_output=True, text=True, timeout=400, cwd=str(dst))
        stop(p.pid)
        out = read_json(dst / f'link-w8-{m}.json') or {}
        fails = {k: v.get('why') for k, v in (out.get('keys') or {}).items() if v.get('r') == 'fail'}
        rec('w6-ui', m, 'fake', 'sqlite', '375·1440·2560', 'playwright', t.returncode == 0 and out.get('fail') == 0,
            {'pass': out.get('pass'), 'fail': out.get('fail'), '실패': fails, 'err': t.stderr[-200:] if t.returncode and not out else ''})


# ── 보고 ──────────────────────────────────────────────────
def report(started, ports_used):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'link-report.json').write_text(json.dumps({'at': started, 'ports': ports_used, 'rows': R}, ensure_ascii=False, indent=1), encoding='utf-8')
    cells = ['a-1', 'b-1'] + [f'c-{i}' for i in range(1, 12)] + ['cat-18', 'w6-ui']
    combos = sorted({(r['mode'], r['runtime'], r['store']) for r in R})
    lines = [f'콕바 ↔ Atelier 세 모드 회귀 (link_sim.py) — {started}', f'포트 {ports_used} · 폴더 {RUNS}', '']
    npass = sum(r['result'] == 'pass' for r in R)
    nfail = sum(r['result'] == 'fail' for r in R)
    lines.append(f'판정: {"PASS" if nfail == 0 and R else "FAIL"} — 줄 {len(R)} · 통과 {npass} · 실패 {nfail}')
    lines.append('')
    lines.append('칸 × (모드 · 수신기 · 저장소) — 통과/전체 (실패 있으면 !)')
    head = f'{"칸":6}' + ''.join(f'{m}:{rt}:{st}'.ljust(20) for m, rt, st in combos)
    lines.append(head)
    for c in cells:
        row = f'{c:6}'
        any_ = False
        for m, rt, st in combos:
            rs = [r for r in R if r['cell'] == c and (r['mode'], r['runtime'], r['store']) == (m, rt, st)]
            if not rs:
                row += '-'.ljust(20)
                continue
            any_ = True
            p = sum(r['result'] == 'pass' for r in rs)
            row += (f'{p}/{len(rs)}' + (' !' if p < len(rs) else '')).ljust(20)
        if any_:
            lines.append(row)
    lines.append('')
    lines.append('실패 · 건너뜀 줄')
    for r in R:
        if r['result'] != 'pass':
            lines.append(f"- {r['result']} {r['cell']} {r['mode']}:{r['runtime']}:{r['store']} 폭 {r['width']} {r['tool']} — {r['detail'][:600]}")
    lines.append('')
    lines.append('전체 줄')
    for r in R:
        lines.append(f"{r['result']:4} {r['cell']:6} {r['mode']}:{r['runtime']}:{r['store']} {str(r['width']):10} {r['tool']:10} {r['detail'][:300]}")
    (OUT / 'link-report.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines[:40]))
    return nfail


def hold(spec):
    """Claude in Chrome · ego 로 같은 칸을 손으로 볼 자리 — 켜 두고 주소 · 문의 id 를 hold.json 에 적는다."""
    m, rt, st = (spec.split(':') + [None, None])[:3]
    RUNS.mkdir(parents=True, exist_ok=True)
    at, kbp, web, _ = ports(4)
    P = Proj(f'hold-{m}-{rt}-{st}', m, rt if m != 'b' else None, st if m != 'a' else None, at, kbp, web)
    site = static_site(web, P.root)
    info = {'mode': m, 'runtime': rt, 'store': st, 'root': str(P.root), 'atelier': P.at_origin + '/', 'rx': P.rx,
            'app': f'{P.web_origin}/demo/v1.html?ask={P.rx}&chat=off&project={PROJECT}', 'harness_pid': os.getpid()}
    stopping = []
    signal.signal(signal.SIGTERM, lambda *_: stopping.append(1))
    try:
        r = P.kb('up')
        info['up'] = r.stdout.strip().splitlines()
        if m == 'c':
            linked_both(P)
            st_, b = http('POST', f'{P.rx}/ask', {'text': '[로컬 화면 문의]\n화면: 주문 목록 (시험)\n짚은 곳 (1):\n  ① 저장 단추 — button.w8-save\n  크기: 120×40\n요청: W8 손 시험 문의', 'url': P.web_origin + '/demo/v1.html'}, origin=P.web_origin)
            kid = (json.loads(b) if st_ == 200 else {}).get('id', '')
            until(lambda: any(c['id'] == 'kq-' + kid for c in (P.data() or {}).get('cards', [])), 10)
            P.say(kid, 'W8 손 시험 — 확인 부탁', card='kq-' + kid, state='확인대기')
            until(lambda: ((read_json(P.kbdir / 'card-links.json') or {}).get(kid) or {}).get('state') == '확인대기', 8)
            info['kid'] = kid
        (RUNS / 'hold.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
        print(json.dumps(info, ensure_ascii=False), flush=True)
        while not stopping:
            time.sleep(0.5)
    finally:
        P.kb('down')
        stop(site.pid)
        for pid in list(PIDS):
            if alive(pid):
                stop(pid)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', action='append', help='a:python · b:sqlite · c:node:jsonl · cat18 · w6 (여러 번)')
    ap.add_argument('--no-browser', action='store_true')
    ap.add_argument('--keep', action='store_true', help='임시 프로젝트 폴더를 남긴다')
    ap.add_argument('--widths', default='1440,375')
    ap.add_argument('--hold', metavar='MODE:RT:STORE', help='손 시험용 — c:python:sqlite 등 한 조합을 켜 두고(앱 문의 · 카드 상태 하나 넣음) SIGTERM 까지 기다린다')
    a = ap.parse_args()
    if a.hold:
        return hold(a.hold)
    widths = [int(x) for x in a.widths.split(',')]
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / 'step.mjs').write_text(STEP_JS, encoding='utf-8')
    at, kbp, web, ctl = ports(4)
    started = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f'포트 Atelier {at} · 수신기 {kbp} · 앱 화면 {web} · 조종 {ctl}', flush=True)
    plan = [('a', 'python', None), ('a', 'node', None), ('b', None, 'sqlite'), ('b', None, 'jsonl'),
            ('c', 'python', 'sqlite'), ('c', 'node', 'sqlite'), ('c', 'python', 'jsonl'), ('c', 'node', 'jsonl'), ('cat18', None, None), ('w6', None, None)]
    want = a.only

    def chosen(m, rt, st):
        if not want:
            return True
        key = ':'.join(x for x in (m, rt, st) if x)
        return any(key == w or key.startswith(w + ':') for w in want)
    made = []
    try:
        for m, rt, st in plan:
            if not chosen(m, rt, st):
                continue
            print(f'\n== {m} {rt or ""} {st or ""}', flush=True)
            t0 = time.monotonic()
            try:
                if m == 'cat18':
                    extra_catalog18(kbp, web)
                    continue
                if m == 'w6':
                    extra_w6(at, kbp, ctl)
                    continue
                P = Proj(f'{m}-{rt or "x"}-{st or "x"}', m, rt, st, at, kbp, web)
                made.append(P.root)
                {'a': lambda: mode_a(rt, P, widths, not a.no_browser), 'b': lambda: mode_b(st, P, widths, not a.no_browser),
                 'c': lambda: mode_c(rt, st, P, widths, not a.no_browser)}[m]()
            except Exception as e:  # noqa: BLE001 — 한 조합이 터져도 나머지는 돈다
                rec('run', m, rt, st, None, 'harness', False, f'{e!r} {traceback.format_exc()[-400:]}')
            print(f'   ({time.monotonic() - t0:.0f}초)', flush=True)
    finally:
        for pid in list(PIDS):
            if alive(pid):
                stop(pid)
        if not a.keep:
            for d in made:
                shutil.rmtree(d, ignore_errors=True)
    n = report(started, [at, kbp, web, ctl])
    return 1 if n else 0


if __name__ == '__main__':
    sys.exit(main())
