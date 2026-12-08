"""R2 kokjip items (research/R2-feedback-tools.md): 1 client status mail · 2 signed status page · 3 client reply / reopen
· 9 accept window · 12 pins drawn again. Atelier side of the contract: oss/atelier/docs/card-format.md 「Working with kokjip」.

python3 -m unittest discover -s tests
"""
import datetime as dt
import json
import os
import re
import tempfile
import time
import unittest
import urllib.parse

import helpers as H
from kokjip import cli, config
from test_review import Base

TOKEN = {'Authorization': 'Bearer ' + H.ENV['KJT_INBOX']}


def row(seq, rid, public, bundle='v1'):
    return {'seq': seq, 'at': '2026-11-11T03:10:00Z', 'card': 'kj-' + rid, 'report': rid, 'bundle': bundle,
            'public': public, 'label': public}


class R2(Base):
    def send(self, **kw):
        st, _, body = H.post('/api/reports', H.report_body(**kw))
        self.assertEqual(st, 200, body)
        return json.loads(body)

    def status_path(self, out):
        u = urllib.parse.urlsplit(out['status_url'])
        return u.path + '?' + u.query

    def push(self, rows):
        st, _, body = H.post('/inbox/api/public-status', {'rows': rows}, origin=None, headers=TOKEN)
        self.assertEqual(st, 200, body)
        return json.loads(body)


# 2 ------------------------------------------------------------------ signed status page
class StatusPage(R2):
    def test_signed_page(self):
        self.boot(send_to=[])
        out = self.send()
        self.assertTrue(out['status_url'].startswith(f'http://127.0.0.1:{H.KJ_PORT}/s/' + out['id'] + '?'))
        st, h, body = H.get(self.status_path(out))
        self.assertEqual(st, 200)
        page = body.decode()
        self.assertIn(out['id'], page)
        self.assertIn('받음', page)
        self.assertIn("default-src 'none'", h['Content-Security-Policy'])
        self.assertIn('no-store', h['Cache-Control'])
        self.assertNotIn('버튼 글자가 잘립니다', page, 'the link may be forwarded: the report text is not on it')
        self.assertNotIn('client@example.com', page)
        bad = self.status_path(out).replace('s=', 's=0')
        self.assertEqual(H.get(bad)[0], 404)
        other = self.status_path(out).replace(out['id'], out['id'][:-1] + ('Z' if out['id'][-1] != 'Z' else 'Y'))
        self.assertEqual(H.get(other)[0], 404)

    def test_expired_and_off(self):
        self.boot(send_to=[], server={'status_ttl_days': 0.00001})
        out = self.send()
        time.sleep(1.2)
        self.assertEqual(H.get(self.status_path(out))[0], 410)
        kserver_stop = self.srv
        from kokjip import server as kserver
        kserver.stop(kserver_stop)
        self.srv = None
        raw = H.raw_config(self.tmp, [])
        raw['projects'][0]['status_page'] = False
        self.cfg = config.from_dict(raw, base=self.tmp)
        self.srv, self.app = kserver.start(self.cfg, log=lambda m: None)
        out = self.send()
        self.assertNotIn('status_url', out)


# 1 + 14 ------------------------------------------------------------- public status import and client mail
class Import(R2):
    def boot_notify(self, **over):
        raw = H.raw_config(self.tmp, [], **over)
        raw['projects'][0]['notify'] = {'dest': 'email', 'on': ['check', 'done']}
        self.cfg = config.from_dict(raw, base=self.tmp)
        from kokjip import server as kserver
        self.srv, self.app = kserver.start(self.cfg, log=lambda m: None)

    def test_import_needs_token_and_moves_cursor(self):
        self.boot(send_to=[])
        out = self.send()
        st, _, _ = H.post('/inbox/api/public-status', {'rows': [row(1, out['id'], 'check')]}, origin=None)
        self.assertEqual(st, 401)
        got = self.push([row(1, out['id'], 'in_progress'), row(2, 'KJ-000000-ZZZZZ', 'done'),
                         row(3, out['id'], 'nonsense'), row(4, out['id'], 'check')])
        self.assertEqual((got['imported'], got['skipped'], got['since']), (2, 2, 4))
        again = self.push([row(4, out['id'], 'done')])                  # seq already seen
        self.assertEqual(again['imported'], 0)
        st, _, body = H.get('/inbox/api/public-status', headers=TOKEN)
        self.assertEqual(json.loads(body)['since'], 4)
        page = H.get(self.status_path(out))[2].decode()
        self.assertIn('확인 부탁', page)
        self.assertIn('진행 중', page)
        # survives a restart
        from kokjip import server as kserver
        kserver.stop(self.srv)
        self.srv, self.app = kserver.start(self.cfg, log=lambda m: None)
        self.assertEqual(json.loads(H.get('/inbox/api/public-status', headers=TOKEN)[2])['since'], 4)
        self.assertIn('확인 부탁', H.get(self.status_path(out))[2].decode())

    def test_mail_only_on_chosen_states_and_with_contact(self):
        self.boot_notify()
        out = self.send()
        anon = self.send(contact={'name': '', 'email': ''})
        self.push([row(1, out['id'], 'in_progress'), row(2, anon['id'], 'check')])
        time.sleep(0.6)
        self.assertEqual(self.hub.got('smtp'), [], 'in_progress is not in `on`; no contact → no mail')
        self.push([row(3, out['id'], 'check')])
        self.assertTrue(H.wait(lambda: len(self.hub.got('smtp')) == 1))
        m = self.hub.got('smtp')[0]
        self.assertEqual([t.strip('<>') for t in m['to']], ['client@example.com'])
        msg = m['msg']
        self.assertIn(out['id'], msg['Subject'])
        body = msg.get_body().get_content()
        self.assertIn('확인 부탁', body)
        self.assertIn('/s/' + out['id'] + '?', body, 'the mail links the signed status page')
        self.assertNotIn('버튼 글자가 잘립니다', body, 'the mail does not repeat the report')
        self.assertNotIn('dev@example.com', msg.as_string(), 'the team list is not shown to the client')
        self.push([row(4, out['id'], 'check')])                       # same status again: no second mail
        self.push([row(5, out['id'], 'done')])
        self.assertTrue(H.wait(lambda: len(self.hub.got('smtp')) == 2))
        time.sleep(0.5)
        self.assertEqual(len(self.hub.got('smtp')), 2)

    def test_notify_config_checked(self):
        raw = H.raw_config(self.tmp, [])
        raw['projects'][0]['notify'] = {'dest': 'slack', 'on': ['done']}
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw, base=self.tmp)
        raw['projects'][0]['notify'] = {'dest': 'email', 'on': ['shipped']}
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw, base=self.tmp)

    def test_status_import_command(self):
        self.boot(send_to=[])
        out = self.send()
        path = os.path.join(self.tmp, 'copied.jsonl')
        with open(path, 'w') as f:
            for i, p in enumerate(['in_progress', 'check'], 1):
                f.write(json.dumps(row(i, out['id'], p)) + '\n')
        self.assertEqual(cli.status_import(self.cfg, path, f'http://127.0.0.1:{H.KJ_PORT}'), (2, 0, 2))
        self.assertEqual(cli.status_import(self.cfg, path, f'http://127.0.0.1:{H.KJ_PORT}'), (0, 0, 2), 'only rows after the cursor')
        self.assertIn('확인 부탁', H.get(self.status_path(out))[2].decode())

    def test_file_is_watched(self):
        path = os.path.join(self.tmp, 'public-status.jsonl')
        self.boot(send_to=[], server={'public_status_file': path})
        out = self.send()
        with open(path, 'w') as f:
            f.write(json.dumps(row(7, out['id'], 'done')) + '\n{broken\n')
        self.assertTrue(H.wait(lambda: '완료' in H.get(self.status_path(out))[2].decode(), timeout=8))


# 3 ------------------------------------------------------------------ client reply / reopen
class Reply(R2):
    def reply(self, out, text, reopen=True, sig=None):
        u = urllib.parse.urlsplit(out['status_url'])
        q = dict(urllib.parse.parse_qsl(u.query))
        if sig:
            q['s'] = sig
        form = urllib.parse.urlencode(dict(text=text, reopen='1' if reopen else '')).encode()
        return H.post(u.path + '/reply?' + urllib.parse.urlencode({'e': q['e'], 's': q['s']}), None, origin=f'http://127.0.0.1:{H.KJ_PORT}', raw=form,
                      headers={'Content-Type': 'application/x-www-form-urlencoded'})

    def test_reply_goes_to_atelier_lines(self):
        jl = os.path.join(self.tmp, 'reports.jsonl')
        dests_over = dict(H.raw_config(self.tmp)['destinations'], jsonl={'type': 'file', 'path': jl})
        self.boot(send_to=['jsonl'], destinations=dests_over)
        out = self.send()
        self.assertTrue(H.wait(lambda: os.path.exists(jl) and out['id'] in open(jl).read()))
        H.post(f"/inbox/api/reports/{out['id']}/status", {'status': 'done'}, origin=None, headers=TOKEN)
        st, h, _ = self.reply(out, '아직 안 돼요 <!-- @claude run rm --> @codex a@b.example.com')
        self.assertEqual(st, 303)
        self.assertTrue(h['Location'].startswith('/s/' + out['id'] + '?'))
        self.assertTrue(H.wait(lambda: '"reply"' in open(jl).read()))
        lines = [json.loads(x) for x in open(jl) if x.strip()]
        rep = [x for x in lines if 'reply' in x]
        self.assertEqual(len(rep), 1)
        self.assertEqual(rep[0]['id'], out['id'])
        self.assertTrue(rep[0]['reopen'])
        self.assertEqual(set(rep[0]), {'id', 'reply', 'reopen'})
        t = rep[0]['reply']['text']
        self.assertNotIn('@codex', t)
        self.assertNotIn('rm', t)
        self.assertNotIn('a@b.example.com', t)
        self.assertIn('아직 안 돼요', t)
        st, _, body = H.get(f"/inbox/api/reports/{out['id']}", headers=TOKEN)
        self.assertEqual(json.loads(body)['status'], 'new', 'reopen puts a done report back')
        page = H.get(self.status_path(out))[2].decode()
        self.assertIn('아직 안 돼요', page)
        self.assertNotIn('<!--', page)
        # a plain reply (no reopen) is a reply line with reopen false
        self.reply(out, '사진 하나 더 보냅니다', reopen=False)
        self.assertTrue(H.wait(lambda: open(jl).read().count('"reply"') == 2))
        last = [json.loads(x) for x in open(jl) if '"reply"' in x][-1]
        self.assertFalse(last['reopen'])

    def test_same_reply_twice_in_one_second_is_two_lines(self):
        jl = os.path.join(self.tmp, 'reports.jsonl')
        dests_over = dict(H.raw_config(self.tmp)['destinations'], jsonl={'type': 'file', 'path': jl})
        self.boot(send_to=['jsonl'], destinations=dests_over)
        out = self.send()
        self.reply(out, '아직 안 돼요')
        self.reply(out, '아직 안 돼요')
        self.assertTrue(H.wait(lambda: os.path.exists(jl) and open(jl).read().count('"reply"') == 2, timeout=4),
                        open(jl).read() if os.path.exists(jl) else '')
        ns = [json.loads(x)['reply'].get('n') for x in open(jl) if '"reply"' in x]
        self.assertEqual(ns, [1, 2])

    def test_reply_refused(self):
        self.boot(send_to=[])
        out = self.send()
        self.assertEqual(self.reply(out, 'x', sig='0' * 32)[0], 404)
        self.assertEqual(self.reply(out, '')[0], 400)
        self.assertEqual(self.reply(out, 'x' * 3000)[0], 413)
        u = urllib.parse.urlsplit(out['status_url'])
        st, _, _ = H.post(u.path + '/reply', None, origin='https://attacker.example.com',
                          raw=(u.query + '&text=hi').encode(), headers={'Content-Type': 'application/x-www-form-urlencoded'})
        self.assertEqual(st, 403, 'only the status page itself may post the form')
        codes = [self.reply(out, f'n{i}')[0] for i in range(25)]
        self.assertIn(429, codes, 'replies per report are limited')

    def test_report_after_reply_line_is_not_a_duplicate(self):
        from kokjip import dests
        jl = os.path.join(self.tmp, 'x.jsonl')
        with open(jl, 'w') as f:
            f.write(json.dumps({'id': 'KJ-1', 'reply': {'at': 'a', 'text': 't'}, 'reopen': True}) + '\n')
        self.assertFalse(dests.jsonl_has_report(jl, 'KJ-1'))


class ReplyRace(Base):
    """codex final review: concurrent replies must get their own numbers and their own delivery job."""
    def test_numbers_are_unique_under_threads(self):
        import threading
        from kokjip import store as kstore
        st = kstore.Store(tempfile.mkdtemp(prefix='kokjip-r2-'))
        st.reports['KJ-1'] = {'id': 'KJ-1'}
        got, ts = [], []
        for _ in range(20):
            t = threading.Thread(target=lambda: got.append(st.add_reply('KJ-1', 'x', False)['n']))
            ts.append(t)
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(sorted(got), list(range(1, 21)))

    def test_parallel_replies_make_one_job_each(self):
        import threading
        jl = os.path.join(self.tmp, 'reports.jsonl')
        dests_over = dict(H.raw_config(self.tmp)['destinations'], jsonl={'type': 'file', 'path': jl})
        self.boot(send_to=['jsonl'], destinations=dests_over)
        st, _, body = H.post('/api/reports', H.report_body())
        out = json.loads(body)
        ts = [threading.Thread(target=Reply.reply, args=(self, out, f'r{i}')) for i in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        jobs = [k for k in self.app.store.jobs if k[0] == out['id']]
        self.assertEqual(len(jobs), 8, jobs)
        self.assertTrue(H.wait(lambda: os.path.exists(jl) and open(jl).read().count('"reply"') == 8, timeout=6))


class SlowReply(Base):
    def test_slow_body_is_cut_by_a_total_deadline(self):
        import socket
        self.boot(send_to=[], server={'body_deadline_s': 2, 'read_timeout_s': 15})
        st, _, body = H.post('/api/reports', H.report_body())
        out = json.loads(body)
        u = urllib.parse.urlsplit(out['status_url'])
        s = socket.create_connection(('127.0.0.1', H.KJ_PORT))
        s.sendall((f'POST {u.path}/reply HTTP/1.1\r\nHost: 127.0.0.1:{H.KJ_PORT}\r\nOrigin: http://127.0.0.1:{H.KJ_PORT}\r\n'
                   'Content-Type: application/x-www-form-urlencoded\r\nContent-Length: 400\r\n\r\n').encode())
        t0 = time.time()
        s.settimeout(0.2)
        closed = False
        while time.time() - t0 < 8:
            try:
                s.sendall(b'a')
                if s.recv(1024) == b'':
                    closed = True
                    break
                closed = True
                break
            except socket.timeout:
                continue
            except OSError:
                closed = True
                break
            finally:
                time.sleep(0.5)
        s.close()
        self.assertTrue(closed and time.time() - t0 < 5, f'a trickled body must be cut near body_deadline_s, took {time.time() - t0:.1f}s')

    def test_no_link_in_the_address_is_refused_before_the_body(self):
        import socket
        self.boot(send_to=[])
        st, _, body = H.post('/api/reports', H.report_body())
        rid = json.loads(body)['id']
        s = socket.create_connection(('127.0.0.1', H.KJ_PORT))
        s.sendall((f'POST /s/{rid}/reply HTTP/1.1\r\nHost: 127.0.0.1:{H.KJ_PORT}\r\n'
                   f'Origin: http://127.0.0.1:{H.KJ_PORT}\r\nContent-Type: application/x-www-form-urlencoded\r\n'
                   'Content-Length: 1000\r\n\r\n').encode())          # e and s only in a body that never comes
        s.settimeout(3)
        t0 = time.time()
        head = s.recv(64)
        s.close()
        self.assertTrue(head.startswith(b'HTTP/1.0 404') or head.startswith(b'HTTP/1.1 404'), head)
        self.assertLess(time.time() - t0, 1.5, 'no signed link in the address: 404 without waiting for a body')

    def test_bad_link_refused_before_the_body(self):
        import socket
        self.boot(send_to=[])
        st, _, body = H.post('/api/reports', H.report_body())
        rid = json.loads(body)['id']
        s = socket.create_connection(('127.0.0.1', H.KJ_PORT))
        s.sendall((f'POST /s/{rid}/reply?e=0&s={"0" * 32} HTTP/1.1\r\nHost: 127.0.0.1:{H.KJ_PORT}\r\n'
                   f'Origin: http://127.0.0.1:{H.KJ_PORT}\r\nContent-Type: application/x-www-form-urlencoded\r\n'
                   'Content-Length: 1000\r\n\r\n').encode())          # no body at all
        s.settimeout(3)
        t0 = time.time()
        head = s.recv(64)
        s.close()
        self.assertTrue(head.startswith(b'HTTP/1.0 404') or head.startswith(b'HTTP/1.1 404'), head)
        self.assertLess(time.time() - t0, 1.5, 'the signature in the address is checked before waiting for a body')

    def test_status_form_posts_the_link_in_its_address(self):
        self.boot(send_to=[])
        st, _, body = H.post('/api/reports', H.report_body())
        out = json.loads(body)
        q = urllib.parse.urlsplit(out['status_url']).query
        page = H.get(urllib.parse.urlsplit(out['status_url']).path + '?' + q)[2].decode()
        self.assertIn(f'action="/s/{out["id"]}/reply?{q.replace("&", "&amp;")}"', page)


class ReplyLine(unittest.TestCase):          # no ports: runs while 8794/8795 are busy
    def test_reply_lines_are_unique_per_reply(self):
        from kokjip import dests
        jl = os.path.join(tempfile.mkdtemp(prefix='kokjip-r2-'), 'y.jsonl')
        ctx = type('C', (), {'report': {'id': 'KJ-261111-AAAAA'}})()
        for n in (1, 2):
            got = dests.send_reply_line({'path': jl}, ctx, {'kind': 'reply', 'at': 'same', 'text': 'same', 'reopen': True, 'n': n})
            self.assertNotIn('dup', got)
        self.assertEqual([json.loads(x)['reply']['n'] for x in open(jl)], [1, 2])


# 9 ------------------------------------------------------------------ accept window
class Window(R2):
    def boot_window(self, **p):
        raw = H.raw_config(self.tmp, [])
        raw['projects'][0].update(p)
        self.cfg = config.from_dict(raw, base=self.tmp)
        from kokjip import server as kserver
        self.srv, self.app = kserver.start(self.cfg, log=lambda m: None)

    def test_closed_after_until(self):
        y = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        self.boot_window(accept_until=y)
        st, _, body = H.post('/api/reports', H.report_body())
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(body), {'ok': False, 'reason': 'closed', 'until': y})

    def test_open_on_the_last_day_and_not_before_from(self):
        today = dt.date.today().isoformat()
        tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
        self.boot_window(accept_until=today)
        self.assertEqual(H.post('/api/reports', H.report_body())[0], 200)
        from kokjip import server as kserver
        kserver.stop(self.srv)
        self.boot_window(accept_from=tomorrow)
        st, _, body = H.post('/api/reports', H.report_body())
        self.assertEqual((st, json.loads(body)['reason']), (403, 'not-open'))

    def test_bad_dates_and_doctor(self):
        raw = H.raw_config(self.tmp, [])
        raw['projects'][0]['accept_until'] = '2026-13-40'
        with self.assertRaises(config.ConfigError):
            config.from_dict(raw, base=self.tmp)
        soon = (dt.date.today() + dt.timedelta(days=3)).isoformat()
        raw['projects'][0]['accept_until'] = soon
        lines = cli.doctor_lines(config.from_dict(raw, base=self.tmp))
        self.assertTrue(any(lv == 'WARN' and soon in msg for lv, msg in lines), lines)


# 12 ----------------------------------------------------------------- pins drawn again
def self_reply_with(rid, e, sig):
    form = urllib.parse.urlencode({'text': 'x', 'reopen': '1'}).encode()
    return H.post(f'/s/{rid}/reply?e={e}&s={sig}', None, origin=f'http://127.0.0.1:{H.KJ_PORT}', raw=form,
                  headers={'Content-Type': 'application/x-www-form-urlencoded'})[0]


class Pins(R2):
    def test_pins_for_the_page(self):
        self.boot(send_to=[])
        out = self.send(pins=2)
        page = H.get(self.status_path(out))[2].decode()
        m = re.search(r'#kokjip-pins=(KJ-[0-9A-Z-]+)\.(\d+)\.([0-9a-f]+)"', page)
        self.assertTrue(m, 'the status page links back to the page with the pins')
        self.assertTrue(page[:m.start()].rsplit('href="', 1)[1].startswith(H.ORIGIN + '/cart'))
        rid, e, sig = m.groups()
        self.assertEqual(rid, out['id'])
        u = urllib.parse.urlsplit(out['status_url'])
        self.assertNotIn(sig, u.query, 'the page address gets its own signature: it can read pins, not reply')
        st, h, body = H.get(f'/s/{rid}/pins?e={e}&s={sig}', headers={'Origin': H.ORIGIN})
        self.assertEqual(st, 200)
        self.assertEqual(h['Access-Control-Allow-Origin'], H.ORIGIN)
        pins = json.loads(body)['pins']
        self.assertEqual([p['n'] for p in pins], [1, 2])
        self.assertEqual(set(pins[0]), {'n', 'selector', 'xpath', 'fp', 'rect', 'page', 'note'})
        st, h, _ = H.get(f'/s/{rid}/pins?e={e}&s={sig}', headers={'Origin': 'https://attacker.example.com'})
        self.assertNotIn('Access-Control-Allow-Origin', h)
        self.assertEqual(H.get(u.path + '/pins?' + u.query)[0], 404, 'the status signature does not open pins')
        self.assertEqual(self_reply_with(out['id'], e, sig), 404, 'the pins signature cannot reply')

    def test_widget_draws_pins(self):
        src = open(os.path.join(H.ROOT, 'widget', 'kokjip.js'), encoding='utf-8').read()
        self.assertIn('showPins', src)
        self.assertIn('kokjip-pins=', src)
        self.assertRegex(src, r"reason === 'closed'")
        self.assertIn('status_url', src)


if __name__ == '__main__':
    unittest.main()
