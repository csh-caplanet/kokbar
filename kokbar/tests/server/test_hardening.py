"""검토(Codex NO-GO) 반영 — 같은 초 사진 · 예제 언마운트 · snippet --src · 링크 탈출 · 음수 길이 · --also 답 묶기."""
import datetime
import http.client
import json
import os
import shutil
import subprocess
import unittest

import support as S
from kokbar_server import inbox, receiver, records, releases


class ShotNames(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_same_second_never_overwrites(self):
        now = datetime.datetime(2026, 10, 3, 12, 0, 0)
        a = records.save_shots(str(self.tmp.path), [('png', b'A')], now, 'aaaaaaaaaaaa')
        b = records.save_shots(str(self.tmp.path), [('png', b'B')], now, 'bbbbbbbbbbbb')
        c = records.save_shots(str(self.tmp.path), [('png', b'C')], now, 'aaaaaaaaaaaa')   # 같은 id · 같은 초 → -2
        self.assertEqual(len({a[0], b[0], c[0]}), 3)
        self.assertTrue(c[0].endswith('-1-2.png'))
        self.assertEqual([S.Path(p).read_bytes() for p in (a[0], b[0], c[0])], [b'A', b'B', b'C'])

    def test_two_asks_same_second_over_http(self):
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, self.tmp.path, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port)
        try:
            paths = []
            for _ in range(2):
                st, _, _ = S.req(port, 'POST', '/ask', {'text': '요청: 사진', 'images': [S.PNG_1PX]}, {'Origin': S.ORIGIN})
                self.assertEqual(st, 200)
                paths += json.loads(p.stdout.readline()[4:])['images']
            self.assertEqual(len(set(paths)), 2)
            self.assertTrue(all(os.path.isfile(x) for x in paths))
        finally:
            S.stop(p)


@unittest.skipUnless(shutil.which('node'), 'node 가 없다')
class SnippetUnmount(unittest.TestCase):
    """snippet react 의 useEffect 를 가짜 DOM 으로 돌려 본다 — 언마운트 뒤 늦은 load 가 막대를 만들면 안 된다."""

    HARNESS = r"""
let effect; const useEffect = (fn) => { effect = fn; };
const listeners = []; let mounts = 0, destroys = 0;
const script = { dataset: {}, addEventListener: (t, f) => listeners.push(f), removeEventListener: (t, f) => { const i = listeners.indexOf(f); if (i >= 0) listeners.splice(i, 1); } };
global.location = { hostname: 'localhost' };
global.window = {};
global.document = { querySelector: () => null, createElement: () => script, head: { appendChild: () => {} } };
__SNIPPET__
Kokbar();
const out = {};
let cleanup = effect();                 // 1) load 전에 언마운트
cleanup();
window.Kokbar = { mount: () => { mounts++; return { destroy: () => destroys++ }; } };
listeners.slice().forEach((f) => f());
out.afterEarlyUnmount = mounts;
out.listenersLeft = listeners.length;
cleanup = effect(); cleanup();          // 2) 이미 불러온 뒤 — 붙었다 떨어진다
out.mounts = mounts; out.destroys = destroys;
console.log(JSON.stringify(out));
"""

    def test_late_load_does_not_mount(self):
        snip = subprocess.run(['sh', str(S.BIN), 'snippet', 'react', '--port', '8790'], capture_output=True, text=True).stdout
        snip = snip.replace("import { useEffect } from 'react';", '').replace('export default function', 'function')
        r = subprocess.run(['node', '-e', self.HARNESS.replace('__SNIPPET__', snip)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {'afterEarlyUnmount': 0, 'listenersLeft': 0, 'mounts': 1, 'destroys': 1})


class SnippetSrc(unittest.TestCase):

    def test_vendor_tag_has_ask_url_attribute(self):
        out = subprocess.run(['sh', str(S.BIN), 'snippet', '--port', '9999', '--src', '/kokbar/1.0.0/kokbar.js'],
                             capture_output=True, text=True).stdout.strip()
        self.assertTrue(out.startswith('<script src="/kokbar/1.0.0/kokbar.js" data-ask-url="http://127.0.0.1:9999" data-enabled="true"'), out)
        self.assertNotIn('<!--', out)


class LinkEscape(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.outside = self.tmp.path / 'secret.txt'
        self.outside.write_text('밖', encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def test_versioned_js_symlink_refused(self):
        rel = self.tmp.path / 'releases'
        (rel / '1.0.0').mkdir(parents=True)
        os.symlink(self.outside, rel / '1.0.0' / 'kokbar.js')
        self.assertIsNone(releases.resolve(rel, '1.0.0', 'kokbar.js'))
        os.symlink(self.tmp.path / 'elsewhere', rel / '1.1.0')
        (self.tmp.path / 'elsewhere').mkdir()
        (self.tmp.path / 'elsewhere' / 'kokbar.js').write_text('x', encoding='utf-8')
        self.assertIsNone(releases.resolve(rel, '1.1.0', 'kokbar.js'))

    def test_verify_rejects_bad_paths_and_links(self):
        d = self.tmp.path / 'v'
        d.mkdir()
        (d / 'kokbar.js').write_text('x', encoding='utf-8')
        h = releases.sha256(self.outside)
        for bad in ('../secret.txt', str(self.outside), './kokbar.js', 'a//b'):
            (d / 'SHA256SUMS').write_text(f'{releases.sha256(d / "kokbar.js")}  kokbar.js\n{h}  {bad}\n', encoding='utf-8')
            ok, problems = releases.verify(d)
            self.assertFalse(ok, bad)
            self.assertTrue(any('경로 거절' in p for p in problems), problems)
        os.symlink(self.outside, d / 'link.js')
        (d / 'SHA256SUMS').write_text(f'{releases.sha256(d / "kokbar.js")}  kokbar.js\n{h}  link.js\n', encoding='utf-8')
        ok, problems = releases.verify(d)
        self.assertFalse(ok)
        self.assertIn('링크 거절 link.js', problems)

    def test_vendor_refuses_release_with_escape(self):
        rel = self.tmp.path / 'releases' / '1.0.0'
        rel.mkdir(parents=True)
        (rel / 'kokbar.js').write_text('x', encoding='utf-8')
        (rel / 'SHA256SUMS').write_text(f'{releases.sha256(rel / "kokbar.js")}  kokbar.js\n{releases.sha256(self.outside)}  ../../secret.txt\n',
                                         encoding='utf-8')
        with self.assertRaises(releases.ReleaseError):
            releases.vendor(self.tmp.path / 'out', '1.0.0', releases=self.tmp.path / 'releases')
        self.assertFalse((self.tmp.path / 'out' / '1.0.0').exists())

    def test_shot_symlink_refused(self):
        d = self.tmp.path / 'rec'
        (d / 'asks').mkdir(parents=True)
        os.symlink(self.outside, d / 'asks' / 'evil.png')
        (d / 'asks' / 'ok.png').write_bytes(b'png')
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port)
        try:
            ref = {'Referer': S.ORIGIN + '/'}
            self.assertEqual(S.req(port, 'GET', '/shot/evil.png', headers=ref)[0], 403)
            self.assertEqual(S.req(port, 'GET', '/shot/ok.png', headers=ref)[0], 200)
        finally:
            S.stop(p)


    def test_shot_parent_link_swapped_after_start_refused(self):
        d = self.tmp.path / 'rec'
        d.mkdir()
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN), port)
        try:
            out = self.tmp.path / 'outside'
            out.mkdir()
            (out / 'x.png').write_bytes(b'png')
            os.symlink(out, d / 'asks')          # 켜진 뒤 asks 폴더를 바깥 링크로
            self.assertEqual(S.req(port, 'GET', '/shot/x.png', headers={'Referer': S.ORIGIN + '/'})[0], 403)
        finally:
            S.stop(p)

    def test_record_dir_under_normal_link_at_start_ok(self):
        real = self.tmp.path / 'real'
        (real / 'rec' / 'asks').mkdir(parents=True)
        (real / 'rec' / 'asks' / 'ok.png').write_bytes(b'png')
        os.symlink(real, self.tmp.path / 'linked')   # admin-kokbar 처럼 시작 전부터 있던 정상 링크
        port = S.pick()
        p, _ = S.spawn(S.new_cmd(port, self.tmp.path / 'linked' / 'rec', '--mode', 'continuous', '--allow-origin', S.ORIGIN), port)
        try:
            self.assertEqual(S.req(port, 'GET', '/shot/ok.png', headers={'Referer': S.ORIGIN + '/'})[0], 200)
        finally:
            S.stop(p)

    def test_vendor_refuses_linked_version_dir(self):
        real = self.tmp.path / 'elsewhere' / '1.0.0'
        real.mkdir(parents=True)
        (real / 'kokbar.js').write_text('x', encoding='utf-8')
        releases.write_sums(real)
        rel = self.tmp.path / 'releases'
        rel.mkdir()
        os.symlink(real, rel / '1.0.0')
        with self.assertRaises(releases.ReleaseError):
            releases.vendor(self.tmp.path / 'out', '1.0.0', releases=rel)
        # 받는 쪽 버전 폴더가 링크여도 거절
        good = self.tmp.path / 'releases2' / '1.0.0'
        good.mkdir(parents=True)
        (good / 'kokbar.js').write_text('x', encoding='utf-8')
        releases.write_sums(good)
        (self.tmp.path / 'out2').mkdir()
        os.symlink(self.tmp.path / 'elsewhere', self.tmp.path / 'out2' / '1.0.0')
        with self.assertRaises(releases.ReleaseError):
            releases.vendor(self.tmp.path / 'out2', '1.0.0', releases=self.tmp.path / 'releases2')


class BodyLength(unittest.TestCase):

    def setUp(self):
        self.tmp = S.TempDir()
        self.port = S.pick()
        self.p, _ = S.spawn(S.new_cmd(self.port, self.tmp.path, '--mode', 'continuous', '--allow-origin', S.ORIGIN), self.port)

    def tearDown(self):
        S.stop(self.p)
        self.tmp.cleanup()

    def raw(self, path, length, headers):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        c.putrequest('POST', path)
        c.putheader('Content-Length', str(length))
        for k, v in headers.items():
            c.putheader(k, v)
        c.endheaders()
        r = c.getresponse()
        st, body = r.status, r.read()
        c.close()
        return st, body

    def test_negative_length(self):
        st, body = self.raw('/ask', -1, {'Origin': S.ORIGIN})
        self.assertEqual((st, json.loads(body)['reason']), (400, 'length'))
        me = f'http://127.0.0.1:{self.port}'
        st, _ = self.raw('/inbox/say', -5, {'Origin': me, 'Host': f'127.0.0.1:{self.port}'})
        self.assertEqual(st, 400)
        st, body = self.raw('/ask', 21 * 1024 * 1024, {'Origin': S.ORIGIN})
        self.assertEqual(st, 413)

    def test_read_timeout_set(self):
        self.assertTrue(0 < receiver.Handler.timeout <= 60)


class AlsoNotesBySource(unittest.TestCase):

    def test_same_id_other_source_not_mixed(self):
        tmp = S.TempDir()
        try:
            own, other = tmp.path / 'own', tmp.path / 'other'
            S.seed(own, '\n- [ ] 2026-10-01 10:00 · cccccccccccc\n    요청: 내 것\n',
                   [{'id': '1', 'ts': '2026-10-01 10:01:00', 'kind': '진행', 'ask': 'cccccccccccc', 'text': '내 답'}])
            S.seed(other, '\n- [ ] 2026-10-01 09:00 · cccccccccccc\n    요청: 남의 것\n',
                   [{'id': '2', 'ts': '2026-10-01 09:01:00', 'kind': '진행', 'ask': 'cccccccccccc', 'text': '남의 답'}])

            class RX:
                dir, also, project = str(own), [('Atelier', str(other), str(other))], 'p'
            items = {(x['src'], x['request']): [n['text'] for n in x['notes']] for x in inbox.data(RX)['items']}
            self.assertEqual(items, {('', '내 것'): ['내 답'], ('Atelier', '남의 것'): ['남의 답']})
        finally:
            tmp.cleanup()


if __name__ == '__main__':
    unittest.main()
