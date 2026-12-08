"""서버 로그 꼬리 (1.0.41) · X-Kokbar-Project 머리 — 두 판(python · node)에 같은 차례를 넣고, 각자 맞는지 + 서로 바이트가 같은지 본다.

로그 · 비밀값은 전부 지어낸 시험 값이다(고객 데이터 아님).
"""
import datetime
import json
import os
import re
import sys
import unittest
from pathlib import Path

import support as S

sys.path.insert(0, str(S.KOKBAR / 'server'))
from kokbar_server import serverlog  # noqa: E402

from test_runtime_parity import BOTH, NODE, RUNTIMES, Norm, py_usable  # noqa: E402

H = {'Origin': S.ORIGIN}
DAY = '2026-11-25'


def ms(hms):
    return datetime.datetime.fromisoformat(f'{DAY} {hms}').timestamp() * 1000


LARAVEL = '\n'.join([
    f'[{DAY} 09:00:00] local.INFO: 아침 시작',
    f'[{DAY} 09:58:00] local.INFO: 너무 이른 줄',
    f'[{DAY} 09:59:40] local.ERROR: 실패 앞 줄 user=tester@example.test phone 010-1234-5678',
    '  #0 /app/Http/Kernel.php(12): stack  들여쓰기 유지',
    f'[{DAY} 10:00:00] local.ERROR: Authorization: Bearer abc.def.ghi token=SECRET123 /x?api_key=K1&page=2',
    f'[{DAY} 10:00:05] local.INFO: "password": "hunter2" cookie=sess-1',
    f'[{DAY} 10:00:20] local.INFO: 뒤 10초 넘음',
    '[2026-02-30 10:00:01] 없는 날짜 — 시각으로 안 읽는다',
    f'[{DAY} 11:00:00] local.INFO: 마지막 줄',
]) + '\n'
APP_OLD = '127.0.0.1 - - [25/Nov/2026:10:00:01 +0900] "GET /old HTTP/1.1" 500 1\n'
APP_NEW = '127.0.0.1 - - [25/Nov/2026:10:00:02 +0900] "GET /new?email=a@b.test HTTP/1.1" 500 1\n'


# 가림 시험 줄 (r42 검토 1차) — 비밀 조각은 SYNTH_ · 지어낸 번호 · 지어낸 주소. 지킬 조각은 줄마다
SECRET_BITS = ('SYNTH', '1234-5678', '1234 5678', '12345678', 'someone%40example.test', 'someone@example.test', 'someone＠example.test', 'ab cd')
# 1.0.41 r4 (감독 결정) — 줄 전체 가림: 줄 어디든 비밀 이름 조각(token · secret · passw · pwd · auth · cookie · session · credential · signature · api/access/private key · -key:)이 있으면
#   그 줄은 통째로 「*** (비밀 이름이 있어 줄을 가림)」. 그 밖 줄은 쿼리 비밀 · Bearer · 이메일 · 휴대전화만. 둘째 칸 = 남아야 하는 조각
MASK_CORPUS = [
    ('Cookie: foo=SYNTH_A1; bar=SYNTH_A2; laravel_session=SYNTH_A3', []),
    ('Set-Cookie: sid=SYNTH_B1; Path=/; HttpOnly', []),
    ('Authorization: Digest username="u", realm="r", nonce="SYNTH_C1", response="SYNTH_C2"', []),
    ('authorization: Basic SYNTH_C3==', []),
    ('Proxy-Authorization: Negotiate SYNTH_C4 SYNTH_C5', []),
    ("token='SYNTH_D1' next=1", []),
    ('"api_token": \'SYNTH_D2\', "page": 2', []),
    ('"password": "two SYNTH_E1 words", "user": "kim"', []),
    ("'password' => 'SYNTH_F1', 'name' => 'kim'", []),
    ('"password" => "SYNTH_F2 sp"', []),
    ('    [password] => SYNTH_G1', []),
    ('    [api_token] => SYNTH_G2', []),
    ('    [_token] => SYNTH_G3', []),
    ('X-Api-Key: SYNTH_H1', []),
    ('x-auth-token: SYNTH_H2', []),
    ('X-Client-Secret: SYNTH_H3', []),
    ('X-CSRF-TOKEN: SYNTH_H4', []),
    ('call 010 1234 5678 now', ['call', 'now']),
    ('call +82-10-1234-5678 now', ['now']),
    ('call 821012345678 now', ['now']),
    ('call +82 10 1234 5678 now', ['now']),
    ('call 010-1234-5678 / 01012345678', []),
    ('user someone%40example.test signed', ['signed']),
    ('user someone@example.test signed', ['signed']),
    ('Bearer SYNTH_I1 in text', ['in text']),
    ('DB_PASSWORD=SYNTH_J1', []),
    ('{"secret":"SYNTH_K1","ok":true}', []),
    ('Authorization=Basic SYNTH_AUTH', []),
    ('{"password":"before\\"SYNTH_TAIL", "status":500}', []),
    ("'password' => 'before\\'SYNTH_TAIL2'", []),
    ('authorization=Basic SYNTHAZ', []),
    ('Authorization = Digest nonce="SYNTHAZ2"', []),
    ('    [HTTP_AUTHORIZATION] => Basic SYNTHAZ3', []),
    ('    [HTTP_COOKIE] => a=1; remember_web_59ba=SYNTHAZ4; other=SYNTHAZ5', []),
    ('    [PHP_AUTH_PW] => SYNTHAZ6', []),
    ('HTTP_AUTHORIZATION=Bearer-less SYNTHAZ7', []),
    ('cookie=SYNTHAZ8; x=SYNTHAZ9', []),
    ('"Cookie" => "a=SYNTHB1; b=SYNTHB2"', []),
    ('X-Api-Key=SYNTHB3', []),
    ('{"headers":{"cookie":["a=SYNTHB4; b=SYNTHB5"]}}', []),
    ('password="unterminated SYNTHB6 rest', []),
    ('mail someone＠example.test', ['mail']),
    ('remember_web_59ba=SYNTHB7', []),
    ('sessionid=SYNTHB8 next', []),
    ('X-Access-Key: SYNTHB9', []),
    ('private_key = "SYNTHC1"', []),
    ('credentials: SYNTHC2', []),
    ('tokens=SYNTHC3', []),
    ('PASSWD:SYNTHC4', []),
    ('pwd=SYNTHC5', []),
    ('apikey SYNTHC6', []),
    ('GET /ok?page=2&id=7 200 at 2026-11-25 10:00:00', ['GET /ok?page=2&id=7 200 at 2026-11-25 10:00:00']),
    ('2026-11-25T10:16:12.123+09:00 took 1234 ms', ['2026-11-25T10:16:12.123+09:00 took 1234 ms']),
    ('version v0.17.1234.5678 build', ['version v0.17.1234.5678 build']),
    ('the keyword key: value stays', ['the keyword key: value stays']),
    ('keyboard layout ko', ['keyboard layout ko']),
    ('tokenizer=bert next', []),
    ('X-monkey: diagnostic status=500', ['X-monkey: diagnostic status=500']),
    ('Illuminate\\Foundation\\Http\\Kernel->handle() #12 took 88 ms', ['Illuminate\\Foundation\\Http\\Kernel->handle() #12 took 88 ms']),
    # r4 — codex 3차
    ('signature=SYNTH_SIG', []),
    ('X-Request-Key: SYNTH_KEY', []),
    ('X-Auth: SYNTH_AUTH', []),
    ('secret SYNTH_SPACE next=1', []),
    ('Authorization Basic SYNTH_AUTH==', []),
    ('SYNTH_BEFORE : secret', []),
    # r4 — claude 3차 lines.txt (한 줄짜리)
    ('secret SYNTH1 status=500', []),
    ('token SYNTH2 expired at 10:00:00', []),
    ('password is SYNTH3, retry: later', []),
    ('{"accessToken":"SYNTH4","ok":1}', []),
    ('{"refreshToken":"SYNTH5"}', []),
    ('clientSecret=SYNTH6', []),
    ('authToken: SYNTH7', []),
    ('secretKey=SYNTH8', []),
    ('userPassword=SYNTH9', []),
    ('{"idToken":"SYNTHA","jwt":"x"}', []),
    ('SYNTHB is not a valid token', []),
    ('/cb?code=ab cd&x=1', ['x=1']),
    ('Authorization Basic SYNTHE x=1', []),
    # r4 — 평범한 줄은 그대로
    ('GET /orders 200 12ms', ['GET /orders 200 12ms']),
    ('[2026-11-25 10:00:00] local.INFO: GET /orders 200 took 1234 ms', ['[2026-11-25 10:00:00] local.INFO: GET /orders 200 took 1234 ms']),
]
# 여러 줄 덤프 — 값 없이 끝난 비밀 이름 줄 다음의 들여쓴 블록도 가린다(최대 20줄). 블록이 끝난 뒤 줄은 남는다
BLOCK_CORPUS = [
    '    [cookie] => Array',
    '        (',
    '            [0] => a=SYNTHC',
    '        )',
    '    [page] => 2',
    '  "password":',
    '    "SYNTHD"',
    '  "status": 500',
    '[headers] => Array',
    '    [x-session] => Array',
    '        [0] => SYNTHE2',
    '    [accept] => text/html',
    'credentials =>',
    '    SYNTHF1',
    'after block stays',
]
BLOCK_KEEP = ['    [page] => 2', '  "status": 500', 'after block stays']

# 1.0.42 F202 — 주민등록번호(6-7) · 카드 번호(4-4-4-4 · 13~19자리) · 막대와 같은 기준의 긴 숫자(5자리 이상 이어진 숫자 — core.js maskBits \\d{5,}).
#   전부 지어낸 번호. (줄, 남으면 안 되는 조각, 남아야 하는 조각)
ID_CORPUS = [
    ('주민번호 900101-1234567 확인', ['900101', '1234567'], ['주민번호', '확인']),
    ('rrn=9001011234567 next', ['9001011234567'], ['next']),
    ('카드 4111-1111-1111-1111 결제', ['4111', '1111'], ['카드', '결제']),
    ('card 4111 1111 1111 1111 ok', ['4111', '1111 1111'], ['card', 'ok']),
    ('card 4111111111111111 ok', ['4111111111111111'], ['card', 'ok']),
    ('pan 3782822463100051 amex', ['3782822463100051'], ['amex']),
    ('user_id=1234567 member 88231234', ['1234567', '88231234'], ['user_id=', 'member']),
    ('order #20261127001 실패', ['20261127001'], ['order #', '실패']),
    # r2 (r44 검토 1차 codex 1 · claude 4-5) — 구분자 여러 칸 · 탭 · 점 · 섞임
    #   (묶음 숫자는 다른 줄 · 지킬 줄과 겹치지 않게 — MaskParity 가 파일 전체에서 찾는다)
    ('card 5274  9183  6620  4417 paid', ['5274', '9183', '6620', '4417'], ['card', 'paid']),
    ('card 5381\t7294\t2056\t8813 paid', ['5381', '7294', '2056', '8813'], ['card', 'paid']),
    ('card 6011 3392-7748 1265 paid', ['6011', '3392', '7748', '1265'], ['card', 'paid']),
    ('card 4929.8146.3057.2290 paid', ['4929', '8146', '3057', '2290'], ['card', 'paid']),
    ('card 3566 - 0021 - 4478 - 9930 paid', ['3566', '0021', '4478', '9930'], ['card', 'paid']),
    # r3 (검토 2차 claude 2) — 점 · 하이픈 바로 뒤 카드 번호(1차 판은 가렸고 r2 가 놓침 · card- 는 처음부터 놓침)
    ('카드번호.5193 7720 4486 0315 승인', ['5193', '7720', '4486', '0315'], ['카드번호.', '승인']),
    ('card no.4024 0071 5336 2481 ok', ['4024', '0071', '5336', '2481'], ['card no.', 'ok']),
    ('card-4916 3385 0607 1752 ok', ['4916', '3385', '0607', '1752'], ['card-', 'ok']),
]
# 남김 — 날짜 · 시각(소수 초 포함) · 버전 · 4자리까지 숫자 · IP · 줄 번호는 그대로
ID_KEEP = [
    '[2026-11-27T03:27:03.000000Z] production.ERROR: GET /orders 500',
    '[2026-11-25 10:00:00.123456] local.INFO: took 1234 ms',
    '2026-11-25T10:16:12.123+09:00 took 1234 ms',
    '127.0.0.1 - - [27/Nov/2026:03:27:03 +0000] "GET /x HTTP/1.1" 500 1234',
    'version v0.17.1234.5678 build',
    '#12 /app/Http/Kernel.php(1234): handle()',
    'at 2026-11-25 10:00:00 retry 3/5 port 8790',
    '[2026-11-27 10:00:00:123456] local.INFO: colon ms',   # r2 — 콜론 뒤 소수 초(claude 4-2)
]


# r45 가림 규칙표 — .tmp/kokbar-lab/r45/impl/rules-mask.md 와 같은 id · 같은 칸. (id, 줄들, 가려야 할 조각) — 조각이 빈 목록이면 「남김」(줄이 그대로)
MASK_RULES = [
    ('r1-csv-rrn', ['2026-11-27 10:00:00,9001011234567,login ok'], ['9001011234567']),
    ('r1-csv-card', ['2026-11-27 10:00:00,4111111111111111,pay'], ['4111111111111111']),
    ('r1-issuer', ['{"pan":"issuer:12:4111111111111111"}'], ['4111111111111111']),
    ('r1-shop', ['{"member_ref":"shop:12:88231234"}'], ['88231234']),
    ('r1-colon13', ['time=10:00:00:1234567890123'], ['1234567890123']),
    ('r1-amount', ['amount:12.4111111111111111'], ['4111111111111111']),
    ('r1-acct', ['acct:12.345678901'], ['345678901']),
    ('k-frac6', ['[2026-11-25 10:00:00.123456] local.INFO: took 1234 ms'], []),
    ('k-fracZ', ['[2026-11-27T03:27:03.000000Z] production.ERROR: GET /orders 500'], []),
    ('k-frac-comma', ['2026-11-25 10:00:00,123456 INFO ok'], []),
    ('k-frac-colon', ['[2026-11-27 10:00:00:123456] local.INFO: colon ms'], []),
    ('k-frac9', ['2026-11-27T03:27:03.123456789Z boot'], []),
    ('r1-hh99', ['{"member_ref":"99:12:34.88231234"}'], ['88231234']),   # r45 검토 2차 codex — 시 · 분 · 초 범위 밖은 시각 아님
    ('r1-mm60', ['{"member_ref":"12:60:34.88231234"}'], ['88231234']),
    ('r1-ss60', ['{"member_ref":"12:34:60.88231234"}'], ['88231234']),
    ('k-frac-2359', ['at 23:59:59.123456 done'], []),
    ('k-frac-0000', ['at 00:00:00,123 done'], []),
    ('f206-tail-hyphen', ['card 4111-1111-1111-1111- ok'], ['4111', '1111-1111']),
    ('f206-tail-01', ['card 5274-9183-6620-4417-01 ok'], ['5274', '9183', '6620', '4417']),
    ('f206-19', ['card 6011-0009-9013-9424-123 ok'], ['6011', '0009', '9013', '9424', '-123']),
    ('f206-us', ['card 4929_8146_3057_2290 ok'], ['4929', '8146', '3057', '2290']),
    ('f206-slash', ['card 5381/7294/2056/8813 ok'], ['5381', '7294', '2056', '8813']),
    ('f206-comma', ['card 6011,3392,7748,1265 ok'], ['6011', '3392', '7748', '1265']),
    ('f206-4443', ['card 3566 0021 4478 993 ok'], ['3566', '0021', '4478', '993']),
    ('f206-amex', ['amex 3782 822463 10005 ok'], ['3782', '822463', '10005']),
    ('f206-amex-h', ['amex 3714-496353-98431 ok'], ['3714', '496353', '98431']),
    ('k-date', ['at 2026-11-25 10:00:00 retry 3/5 port 8790'], []),
    ('k-date-slash', ['2026/11/27 10:00 batch'], []),
    ('k-ip', ['127.0.0.1 10.0.0.1 192.168.10.200 fe80::1'], []),
    ('k-ver', ['version v0.17.1234.5678 build v11.34.2'], []),
    ('k-ports3', ['ports 8790,8791,8792 up'], []),
    ('k-took', ['#12 /app/Http/Kernel.php(1234): handle() took 1234 ms'], []),
    ('k-pair', ['ratio 1234/5678 ok'], []),
    ('f207-paren', ['tel (010)1234-5678 ok'], ['1234-5678', '(010)']),
    ('f207-paren-sp', ['tel (010) 1234 5678 ok'], ['1234 5678']),
    ('f207-82-0', ['tel +82 (0)10-1234-5678 ok'], ['1234-5678', '(0)10']),
    ('f208-mysql', ['db mysql://app:Zq81Lm2Xv93@db:3306/app ok'], ['Zq81Lm2Xv93']),
    ('f208-amqp', ['amqp://guest:Pq7Rt5Nm2@rabbit/vhost'], ['Pq7Rt5Nm2']),
    ('f208-redis', ['redis://:Hx4Kp9Lw2@cache:6379/0'], ['Hx4Kp9Lw2']),
    ('k-dsn-nocred', ['connect mysql://db:3306/app'], []),
    ('k-url', ['GET https://example.test/a/b?page=2 200'], []),
    ('f208-ko-pw', ['비밀번호=Zq81Lm2Xv93p'], ['Zq81Lm2Xv93p']),
    ('f208-ko-bibeon', ['비번: Qw3rT5yU7'], ['Qw3rT5yU7']),
    ('f208-ko-amho', ['암호 Lk8Jh6Gf4'], ['Lk8Jh6Gf4']),
    ('f208-ko-pass', ['패스워드 = Mn5Bv3Cx1'], ['Mn5Bv3Cx1']),
    ('f208-ko-token', ['토큰: Tk9Rf7Ed5'], ['Tk9Rf7Ed5']),
    ('f208-ko-key', ['인증키=Ak2Sd4Fg6'], ['Ak2Sd4Fg6']),
    ('f205-x1c', ['  "password":', '    \x1c', '      "Hu4nt2Er9"'], ['Hu4nt2Er9']),
    ('f205-x85', ['  "password":', '    \x85', '      "Hu4nt2Er9"'], ['Hu4nt2Er9']),
    ('f205-feff', ['  "password":', '    ﻿', '      "Hu4nt2Er9"'], ['Hu4nt2Er9']),
    ('f205-nbsp', ['  "password":', '    \xa0', '      "Hu4nt2Er9"'], ['Hu4nt2Er9']),
]
# 빈 줄(빈칸 · 탭 · \r · \f · \v 만)은 블록을 끝낸다 — 1.0.41 과 같고, 두 판이 같은 바이트(값은 남는 것이 규칙표 「범위 밖」)
MASK_SAME = [('f205-blank', ['  "password":', '    \t\f\v', '      "Hu4nt2Er9"'])]

def make_project(root):
    proj = root / 'proj'
    (proj / '.git').mkdir(parents=True)
    logs = proj / 'storage' / 'logs'
    logs.mkdir(parents=True)
    (logs / 'laravel.log').write_text(LARAVEL, encoding='utf-8')
    (logs / 'app-2026-11-24.log').write_text(APP_OLD)
    (logs / 'app-2026-11-25.log').write_text(APP_NEW)
    os.utime(logs / 'app-2026-11-24.log', (1_700_000_000, 1_700_000_000))
    os.utime(logs / 'app-2026-11-25.log', (1_800_000_000, 1_800_000_000))
    (logs / 'rotated.log').write_text('')
    (root / 'outside.log').write_text(f'[{DAY} 10:00:00] 밖의 비밀\n')
    return proj


F201_OFF = unittest.skip('1.0.42 에서 뺌 — 다음 판 (F201 시간대 읽기, r4 감독 결정 · 검토 3차 claude laravel_stray_Z)')


class Unit(unittest.TestCase):
    """serverlog.py 낱개 (Python)"""

    def test_mask(self):
        # Authorization 은 1.0.41 r2 부터 줄 끝까지 가린다 — 뒤 칸(ok=1)은 Authorization 없는 줄로 본다
        got = serverlog.mask('Authorization: Bearer abc.def x a@b.co')
        self.assertNotIn('abc.def', got)
        # r3 줄 단위 — 비밀 이름(token · password)이 있는 줄은 그 뒤 전부. 이름 없는 줄의 쿼리 비밀 값(code)은 그 값만
        got = serverlog.mask('x a@b.co 010-1111-2222 /p?token=zz&ok=1 "password": "pw"')
        for bad in ('a@b.co', '010-1111-2222', 'zz', '"pw"'):
            self.assertNotIn(bad, got)
        got = serverlog.mask('/cb?code=zz&ok=1')
        self.assertNotIn('zz', got)
        self.assertIn('ok=1', got)

    def test_mask_block(self):
        got = serverlog.mask_lines(BLOCK_CORPUS)
        self.assertEqual(len(got), len(BLOCK_CORPUS))
        joined = '\n'.join(got)
        self.assertNotIn('SYNTH', joined, joined)
        for k in BLOCK_KEEP:
            self.assertIn(k, got, joined)
        self.assertEqual(got[0], '    *** (비밀 이름이 있어 줄을 가림)')   # 앞 들여쓰기는 남긴다(덤프 모양)
        self.assertEqual(got[2], '            *** (앞 비밀 이름 줄에 이어진 값이라 가림)')

    def test_mask_corpus(self):
        """r42 검토 1차 (codex 1 · claude P3 2) — 한 줄씩, 비밀 조각이 하나도 안 남고 지킬 조각은 남는다"""
        for line, keep in MASK_CORPUS:
            with self.subTest(line=line):
                got = serverlog.mask(line)
                if not keep and not any(x in line for x in ('call', 'user ', 'mail', 'Bearer')):
                    self.assertIn('*** (비밀 이름이 있어 줄을 가림)', got)
                for bad in SECRET_BITS:
                    self.assertNotIn(bad, got, got)
                for k in keep:
                    self.assertIn(k, got, got)

    def test_mask_ids(self):
        """1.0.42 F202 — 주민 · 카드 · 긴 숫자는 ***, 평범한 줄(날짜 · 시각 · 버전 · took 1234 ms)은 그대로"""
        for line, bad, keep in ID_CORPUS:
            with self.subTest(line=line):
                got = serverlog.mask_lines([line])[0]
                for b in bad:
                    self.assertNotIn(b, got, got)
                for k in keep:
                    self.assertIn(k, got, got)
        for line in ID_KEEP:
            with self.subTest(keep=line):
                self.assertEqual(serverlog.mask_lines([line])[0], line)

    @F201_OFF
    def test_stamp_tz(self):
        """1.0.42 F201 — 시각에 적힌 시간대(Z · +0000 · +09:00)를 읽는다"""
        utc = datetime.datetime(2026, 11, 27, 3, 27, 3, tzinfo=datetime.timezone.utc).timestamp() * 1000
        self.assertEqual(serverlog._stamp_ms('[2026-11-27T03:27:03.000000Z] production.ERROR: x'), utc)
        self.assertEqual(serverlog._stamp_ms('127.0.0.1 - - [27/Nov/2026:03:27:03 +0000] "GET /x" 500'), utc)
        self.assertEqual(serverlog._stamp_ms('2026-11-27T12:27:03.123+09:00 took 1 ms'), utc)
        self.assertEqual(serverlog._stamp_ms('2026-11-26T22:27:03-0500 x'), utc)
        naive = datetime.datetime(2026, 11, 27, 3, 27, 3).timestamp() * 1000   # 시간대 없는 시각은 이 컴퓨터 시각이 먼저
        self.assertEqual(serverlog._stamp_ms('[2026-11-27 03:27:03] local.INFO: x'), naive)

    @F201_OFF
    def test_pick_utc(self):
        """1.0.42 F201 — 시간대 적힌 UTC 로그(Z · +0000)는 그 시간대로 근처를 고른다. 시간대 없는 로그는 로컬로만 읽고 추측하지 않는다(r3 감독 결정)"""
        fail = datetime.datetime(2026, 11, 27, 3, 27, 3, tzinfo=datetime.timezone.utc).timestamp() * 1000
        z = ['[2026-11-27T03:20:00.000000Z] early', '[2026-11-27T03:27:01.000000Z] NEAR', '[2026-11-27T04:00:00.000000Z] late']
        got, how = serverlog.pick(z, [fail], 80)
        self.assertEqual(got, ['[2026-11-27T03:27:01.000000Z] NEAR'], how)
        self.assertIn('실패 시각 근처', how)
        self.assertNotIn('UTC 로', how)
        naive = ['[2026-11-27 03:20:00] production.INFO: early', '[2026-11-27 03:27:01] production.ERROR: NEAR', '[2026-11-27 03:27:30] production.INFO: last']
        got, how = serverlog.pick(naive, [fail], 80)
        local_off = datetime.datetime.fromtimestamp(fail / 1000).astimezone().utcoffset()
        if local_off:   # r3 — 시간대 없는 UTC 로그를 UTC 로 추측하지 않는다 — 로컬 창에 줄이 없으면 마지막 N줄
            self.assertEqual(got, naive, how)
            self.assertIn('마지막 3줄(시간대 없는 로그라 시각으로 고르지 않음)', how)
            self.assertNotIn('근처', how)
        else:
            self.assertEqual(got, [naive[1]], how)
        loc = [datetime.datetime.fromtimestamp(fail / 1000 + d).strftime('[%Y-%m-%d %H:%M:%S] ') + t for d, t in ((-300, 'early'), (-2, 'NEAR'), (25, 'last'))]
        got, how = serverlog.pick(loc, [fail], 80)
        self.assertEqual(got, [loc[1]], how)
        self.assertNotIn('UTC 로', how)
        got, how = serverlog.pick(z, [fail + 7200_000], 80)
        self.assertIn('그 시각 줄 없음', how)
        # 섞인 파일(Z · 시간대 없는 Laravel UTC · CLF +0000 — r44 sl-probe 꼴) — 시간대 있는 줄 기준, 시간대 없는 줄은 앞 줄 시각을 이어받는다
        mixed = ['[2026-11-27T03:27:01.000000Z] NEAR-Z', '[2026-11-27 03:27:01] NEAR-NAIVE', '127.0.0.1 - - [27/Nov/2026:03:27:01 +0000] "GET /x" 500 NEAR-CLF']
        got, how = serverlog.pick(mixed, [fail], 80)
        self.assertEqual(got, mixed, how)

    def test_mask_rules(self):
        """r45 규칙표 (impl/rules-mask.md) — 가림 칸은 조각이 없고, 남김 칸은 줄이 그대로"""
        for cid, lines, bad in MASK_RULES:
            with self.subTest(id=cid):
                got = serverlog.mask_lines(lines)
                if bad:
                    for b in bad:
                        self.assertNotIn(b, '\n'.join(got), got)
                else:
                    self.assertEqual(got, lines)

    def test_stamp_colon_ms(self):
        """r2 (claude 4-2) — 콜론 뒤 밀리초 꼴을 1.0.41 처럼 읽는다"""
        naive = datetime.datetime(2026, 11, 27, 10, 0, 0).timestamp() * 1000
        self.assertEqual(serverlog._stamp_ms('2026-11-27 10:00:00:123 x'), naive)
        self.assertEqual(serverlog._stamp_ms('[2026-11-27 10:00:00:123456] x'), naive)

    @F201_OFF
    def test_pick_no_guess(self):
        """r3 (검토 2차 codex 1 · claude 3 · 4) — 추측하지 않는다. 시간대 없는 로그에서 로컬 창에 줄이 없으면 「마지막 N줄(시간대 없는 로그라 시각으로 고르지 않음)」,
        9시간 전 줄을 「근처」 로 고르지 않는다. 섞인 로그는 시간대 있는 줄 기준"""
        now = datetime.datetime.now().replace(microsecond=0).timestamp() * 1000
        if not datetime.datetime.fromtimestamp(now / 1000).astimezone().utcoffset():
            self.skipTest('이 컴퓨터가 UTC — 두 해석이 같다')
        utc_wall = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('[%Y-%m-%d %H:%M:%S] ')
        utc_z = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('[%Y-%m-%dT%H:%M:%S.000000Z] ')
        loc_wall = lambda ms: datetime.datetime.fromtimestamp(ms / 1000).strftime('[%Y-%m-%d %H:%M:%S] ')
        # claude 2차 3 앞 판 · 1차 3 — 시간대 없이 UTC 로 적는 로그, 마지막 줄 = 지금, 실패는 15분 전 — 추측하지 않고 마지막 N줄
        lines = [utc_wall(now - m * 60_000) + f'production.INFO: m{m}' for m in range(40, -1, -1)]
        got, how = serverlog.pick(lines, [now - 15 * 60_000], 80)
        self.assertEqual(how, '마지막 41줄(시간대 없는 로그라 시각으로 고르지 않음)')
        # codex 1 — 로컬 로그가 9시간 전 두 줄로 끝남(mtime 은 어떻든), 실패는 지금
        old = now - 9 * 3600_000
        lines = [loc_wall(old - 30_000) + 'local.INFO: a', loc_wall(old) + 'local.INFO: b', 'worker: heartbeat']
        got, how = serverlog.pick(lines, [now - 60_000], 80)
        self.assertEqual(how, '마지막 3줄(시간대 없는 로그라 시각으로 고르지 않음)')
        # claude 2차 3 — 로컬 OLD-9h 줄 뒤에 지금 시각 Z 줄이 이어짐, 실패 5초 전 — Z 줄만 근처로
        lines = [loc_wall(old) + 'local.ERROR: OLD-9h'] + [utc_z(now - s_ * 1000) + f'production.INFO: z{s_}' for s_ in (30, 5, 1)]
        got, how = serverlog.pick(lines, [now - 5_000], 80)
        self.assertIn('실패 시각 근처', how)
        self.assertNotIn('OLD-9h', '\n'.join(got))
        self.assertIn('z5', '\n'.join(got))

    def test_long_last_line(self):
        t = S.TempDir()
        try:
            proj = make_project(t.path)
            p = proj / 'storage' / 'logs' / 'big.log'
            p.write_bytes(b'short line\n' + b'{"x": "' + b'a' * 300_000 + b'"}\n')
            line, out = serverlog.attach(['storage/logs/big.log'], serverlog.project_root(proj / '.kokbar'), 80, str(proj / '.kokbar'), 'abc123', datetime.datetime(2026, 11, 26, 10, 0, 0), [])
            self.assertNotIn('비어 있음', line)
            self.assertIsNotNone(out, line)
            txt = Path(out).read_text(encoding='utf-8')
            self.assertIn('줄이 너무 김', txt)
        finally:
            t.cleanup()

    def test_binary_skipped(self):
        t = S.TempDir()
        try:
            proj = make_project(t.path)
            (proj / 'storage' / 'logs' / 'bin.log').write_bytes(bytes(range(256)) * 40 + b'\n')
            line, out = serverlog.attach(['storage/logs/bin.log'], serverlog.project_root(proj / '.kokbar'), 80, str(proj / '.kokbar'), 'abc123', datetime.datetime(2026, 11, 26, 10, 0, 0), [])
            self.assertIsNone(out)
            self.assertIn('storage/logs/bin.log 이진 파일이라 건너뜀', line)
        finally:
            t.cleanup()

    def test_stamp_invalid_date(self):
        self.assertIsNone(serverlog._stamp_ms('[2026-02-30 10:00:00]'))
        self.assertIsNone(serverlog._stamp_ms('no time'))
        self.assertEqual(serverlog._stamp_ms('[25/Nov/2026:10:00:00 +0900]'), ms('10:00:00'))

    def test_clamp(self):
        self.assertEqual(serverlog.clamp_lines('x'), 80)
        self.assertEqual(serverlog.clamp_lines(0), 1)
        self.assertEqual(serverlog.clamp_lines(9999), 400)

    def test_valid_fails(self):
        self.assertEqual(serverlog.valid_fails([1, True, 'x', -1, 1e15, 2.5, 3, 4, 5, 6]), [1.0])
        self.assertEqual(serverlog.valid_fails([2.5, 3]), [2.5, 3.0])
        self.assertEqual(serverlog.valid_fails('x'), [])

    def test_root_and_outside(self):
        t = S.TempDir()
        try:
            proj = make_project(t.path)
            root = serverlog.project_root(proj / '.kokbar')
            self.assertEqual(root, os.path.realpath(proj))
            self.assertEqual(serverlog.resolve('../outside.log', root)[1], '프로젝트 폴더 밖')
            self.assertEqual(serverlog.resolve(str(t.path / 'outside.log'), root)[1], '프로젝트 폴더 밖')
            self.assertEqual(serverlog.resolve('storage/logs/rotated.log', root)[1], '비어 있음(회전된 듯)')
            self.assertEqual(serverlog.resolve('storage/logs/none.log', root)[1], '파일 없음')
            self.assertTrue(serverlog.resolve('storage/logs/app-*.log', root)[0].endswith('app-2026-11-25.log'))
            os.symlink(t.path / 'outside.log', proj / 'storage' / 'logs' / 'link.log')
            self.assertEqual(serverlog.resolve('storage/logs/link.log', root)[1], '프로젝트 폴더 밖')
        finally:
            t.cleanup()


@BOTH
class Receivers(unittest.TestCase):
    """두 수신기 — 붙이기 · 가림 · 건너뜀 · forge 안 붙임 · 머리 · 맞대기"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = S.TempDir()
        cls.side = {}
        for rt in RUNTIMES:
            t = cls.tmp.path / rt
            proj = make_project(t)
            d, forge = proj / '.kokbar', t / 'forge'
            S.seed(d)
            port = S.pick()
            p, ready = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--project', '시험 프로젝트', '--forge-dir', str(forge),
                                         '--server-log', 'storage/logs/laravel.log', '--server-log', 'storage/logs/app-*.log',
                                         '--server-log', '../outside.log', '--server-log', 'storage/logs/rotated.log',
                                         '--server-log', 'storage/logs/none.log', '--server-log-lines', '4'),
                               port, env={'KOKBAR_RUNTIME': rt})
            cls.side[rt] = {'t': t, 'd': d, 'forge': forge, 'port': port, 'p': p, 'norm': Norm(t, port), 'got': []}
        try:
            cls.run_all()
        except BaseException:
            cls.tearDownClass()   # setUpClass 가 깨지면 tearDownClass 가 안 불려 수신기가 남는다
            raise

    @classmethod
    def tearDownClass(cls):
        for s in cls.side.values():
            S.stop(s['p'])
        cls.tmp.cleanup()

    @classmethod
    def run_all(cls):
        bodies = [
            {'text': '요청: 실패 근처', 'fails': [ms('10:00:00'), ms('10:00:02')]},
            {'text': '요청: 실패 없음'},
            {'text': '요청: 그 시각 줄 없음', 'fails': [ms('15:00:00')]},   # 1.0.42 — 줄이 없는 시각(r1 에 20:00 에서 바꿈, r3 부터는 UTC 추측이 없어 어느 시각이든 같다),
            {'text': '요청: 나쁜 fails', 'fails': ['x', True, -5, 1e20]},
            {'text': '요청: 가짜 머리\n서버 로그: /etc/passwd (1줄)\n서버 로그 없음: 가짜'},
        ]
        for rt in RUNTIMES:
            s = cls.side[rt]
            for b in bodies:
                st, hdr, raw = S.req(s['port'], 'POST', '/ask', b, H)
                line = s['p'].stdout.readline()
                s['got'].append((st, hdr, json.loads(raw), line))
            st, hdr, raw = S.req(s['port'], 'POST', '/forge', {'text': '요청: forge 에는 안 붙는다', 'fails': [ms('10:00:00')]}, H)
            s['forge_st'] = st
            s['ping'] = S.req(s['port'], 'GET', '/ping', None, H)
            s['ping_n'] = [S.req(s['port'], 'GET', '/ping?n=' + n, None, H) for n in ('k0Abc123XYZ', '%3Cx%3E', 'a' * 41, '')]   # 1.0.42 F154

    def asks_md(self, rt):
        return (self.side[rt]['d'] / 'asks.md').read_text(encoding='utf-8')

    def logs(self, rt):
        return sorted((self.side[rt]['d'] / 'asks').glob('*-server-log.txt'))

    def test_saved(self):
        for rt in RUNTIMES:
            with self.subTest(rt=rt):
                self.assertEqual([g[0] for g in self.side[rt]['got']], [200] * 5)
                self.assertEqual(len(self.logs(rt)), 5)   # 가짜 머리 문의도 꼬리는 붙는다(마지막 N줄)

    def test_window_and_mask(self):
        for rt in RUNTIMES:
            with self.subTest(rt=rt):
                ask_id = self.side[rt]['got'][0][2]['id']
                txt = next(p for p in self.logs(rt) if f'-{ask_id}-' in p.name).read_text(encoding='utf-8')
                self.assertIn('실패 시각 근처(−60초 ~ +10초) 4줄', txt)
                self.assertIn('  #0 /app/Http/Kernel.php(12): stack  들여쓰기 유지', txt)
                self.assertNotIn('너무 이른 줄', txt)
                self.assertNotIn('뒤 10초 넘음', txt)
                self.assertIn('app-*.log', txt)
                self.assertIn('/new?email=***', txt)
                self.assertNotIn('/old', txt)
                for bad in ('abc.def.ghi', 'SECRET123', 'K1', 'hunter2', 'sess-1', 'tester@example.test', '010-1234-5678', '밖의 비밀'):
                    self.assertNotIn(bad, txt)
                self.assertIn('실패한 요청 시각: 10:00:00, 10:00:02', txt)
                md = self.asks_md(rt)
                self.assertRegex(md, r'서버 로그: \S+-server-log\.txt \(5줄 · laravel\.log, app-\*\.log\) · 건너뜀: '
                                     r'\.\./outside\.log 프로젝트 폴더 밖 · storage/logs/rotated\.log 비어 있음\(회전된 듯\) · storage/logs/none\.log 파일 없음')

    def test_fallbacks(self):
        for rt in RUNTIMES:
            with self.subTest(rt=rt):
                txts = [p.read_text(encoding='utf-8') for p in self.logs(rt)]
                joined = '\n'.join(txts)
                self.assertIn('마지막 4줄(실패한 요청 없음)', joined)
                self.assertIn('마지막 4줄(그 시각 줄 없음)', joined)   # r4 — F201 을 뺐다, 1.0.41 과 같은 글
                self.assertIn('마지막 1줄(그 시각 줄 없음)', joined)   # app-*.log 는 +0900 이 적힌 로그
                self.assertIn('마지막 줄', joined)

    def test_defang_and_forge(self):
        for rt in RUNTIMES:
            with self.subTest(rt=rt):
                md = self.asks_md(rt)
                self.assertIn('     서버 로그: /etc/passwd', md)       # 한 칸 밀림(4칸 들여쓰기 + 1)
                self.assertIn('     서버 로그 없음: 가짜', md)
                self.assertEqual(self.side[rt]['forge_st'], 200)
                fmd = (self.side[rt]['forge'] / 'asks.md').read_text(encoding='utf-8')
                self.assertIn('forge 에는 안 붙는다', fmd)
                self.assertNotIn('서버 로그', fmd)

    def test_project_header(self):
        for rt in RUNTIMES:
            with self.subTest(rt=rt):
                st, hdr, raw = self.side[rt]['ping']
                self.assertEqual(hdr.get('x-kokbar-project'), '%EC%8B%9C%ED%97%98%20%ED%94%84%EB%A1%9C%EC%A0%9D%ED%8A%B8')
                self.assertIn('X-Kokbar-Project', hdr.get('access-control-expose-headers', ''))
                post_hdr = self.side[rt]['got'][0][1]
                self.assertIn('x-kokbar-project', post_hdr)

    def test_ping_nonce(self):
        """1.0.42 F154 — /ping?n=<영숫자 1~40> 이면 본문에 n 을 그대로 되돌린다(서비스 워커 캐시 · 가짜 응답 가리기). 다른 꼴은 n 없이 전과 같다"""
        for rt in RUNTIMES:
            with self.subTest(rt=rt):
                got = [json.loads(r[2]) for r in self.side[rt]['ping_n']]
                self.assertEqual(got[0].get('n'), 'k0Abc123XYZ')
                self.assertEqual(got[0]['project'], '시험 프로젝트')
                for g in got[1:]:
                    self.assertNotIn('n', g)
                    self.assertEqual(g, json.loads(self.side[rt]['ping'][2]))
        a, b = ([r[2] for r in self.side[rt]['ping_n']] for rt in RUNTIMES)
        nn = lambda x: re.sub(rb'"nonce": "[0-9a-f]{16}"', b'"nonce": "N"', x.replace(b'1.0.', b''))   # 수신기마다 다른 nonce (link 1, W8 c-6)
        self.assertEqual([nn(x) for x in a], [nn(x) for x in b])

    def test_parity(self):
        a, b = ({'md': self.side[rt]['norm'](self.asks_md(rt)),
                 'logs': [self.side[rt]['norm'](next(p for p in self.logs(rt) if f'-{g[2]["id"]}-' in p.name).read_text(encoding='utf-8'))
                          for g in self.side[rt]['got']],
                 'resp': [(g[0], self.side[rt]['norm'](json.dumps(g[2], ensure_ascii=False)), self.side[rt]['norm'](g[3])) for g in self.side[rt]['got']]}
                for rt in RUNTIMES)
        self.assertEqual(a['md'], b['md'])
        self.assertEqual(a['logs'], b['logs'])
        self.assertEqual(a['resp'], b['resp'])
        ha, hb = ([(k, v) for k, v in self.side[rt]['ping'][1].items() if k not in ('server', 'date')] for rt in RUNTIMES)
        self.assertEqual(ha, hb)


@BOTH
class MaskParity(unittest.TestCase):
    """가림 · 긴 줄 · 이진 파일 — 두 수신기가 같은 txt · 같은 문의 줄을 쓰고, 비밀 조각이 없다"""

    def test_mask_long_binary(self):
        t = S.TempDir()
        try:
            out = []
            for rt in RUNTIMES:
                proj = make_project(t.path / rt)
                logs = proj / 'storage' / 'logs'
                (logs / 'mask.log').write_text('\n'.join([l for l, _ in MASK_CORPUS] + BLOCK_CORPUS + [l for l, _, _ in ID_CORPUS] + ID_KEEP) + '\n', encoding='utf-8')
                (logs / 'big.log').write_bytes(b'short line\n' + b'{"x": "' + b'a' * 300_000 + b'"}\n')
                (logs / 'bin.log').write_bytes(bytes(range(256)) * 40 + b'\n')
                d = proj / '.kokbar'
                S.seed(d)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--server-log-lines', '400',
                                         '--server-log', 'storage/logs/mask.log', '--server-log', 'storage/logs/big.log', '--server-log', 'storage/logs/bin.log'),
                               port, env={'KOKBAR_RUNTIME': rt})
                try:
                    st, hdr, raw = S.req(port, 'POST', '/ask', {'text': '요청: 가림'}, H)
                    self.assertEqual(st, 200, raw)
                    ask_id = json.loads(raw)['id']
                    p.stdout.readline()
                finally:
                    S.stop(p)
                txt = next((d / 'asks').glob(f'*-{ask_id}-server-log.txt')).read_text(encoding='utf-8')
                md = (d / 'asks.md').read_text(encoding='utf-8')
                for bad in SECRET_BITS:
                    self.assertNotIn(bad, txt, rt)
                self.assertIn('줄이 너무 김', txt, rt)
                for _, bad, _ in ID_CORPUS:   # 1.0.42 F202
                    for b in bad:
                        self.assertNotIn(b, txt, rt)
                for line in ID_KEEP:
                    self.assertIn(line, txt, rt)
                self.assertIn('storage/logs/bin.log 이진 파일이라 건너뜀', md, rt)
                norm = Norm(t.path / rt, port)
                out.append((norm(txt), norm(md)))
            self.assertEqual(out[0][0], out[1][0])
            self.assertEqual(out[0][1], out[1][1])
        finally:
            t.cleanup()


@F201_OFF
@BOTH
class TzParity(unittest.TestCase):
    """1.0.42 F201 — UTC 로그(Z · CLF +0000 · 시간대 없는 Laravel UTC)와 로컬 로그. 두 판이 같은 줄을 고르고 머리 글이 고른 방식대로"""

    def test_utc_logs(self):
        fail = datetime.datetime(2026, 11, 25, 1, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000
        loc = lambda d: datetime.datetime.fromtimestamp(fail / 1000 + d)
        files = {
            'z.log': ['[2026-11-25T00:50:00.000000Z] production.INFO: early-z', '[2026-11-25T00:59:30.000000Z] production.ERROR: NEAR-Z', '[2026-11-25T02:00:00.000000Z] production.INFO: late-z'],
            'clf.log': ['127.0.0.1 - - [25/Nov/2026:00:50:00 +0000] "GET /a HTTP/1.1" 200 1 early-clf', '127.0.0.1 - - [25/Nov/2026:00:59:40 +0000] "GET /x HTTP/1.1" 500 1 NEAR-CLF'],
            'naive-utc.log': ['[2026-11-25 00:50:00] production.INFO: early-naive', '[2026-11-25 00:59:50] production.ERROR: NEAR-NAIVE', '[2026-11-25 01:00:30] production.INFO: last-naive'],
            'local.log': [loc(-600).strftime('[%Y-%m-%d %H:%M:%S] local.INFO: early-local'), loc(-5).strftime('[%Y-%m-%d %H:%M:%S] local.ERROR: NEAR-LOCAL'), loc(30).strftime('[%Y-%m-%d %H:%M:%S] local.INFO: last-local')],
        }
        off = datetime.datetime.fromtimestamp(fail / 1000).astimezone().utcoffset()
        t = S.TempDir()
        try:
            out = []
            for rt in RUNTIMES:
                proj = make_project(t.path / rt)
                logs = proj / 'storage' / 'logs'
                args = []
                for name, lines in files.items():
                    (logs / name).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                    args += ['--server-log', 'storage/logs/' + name]
                d = proj / '.kokbar'
                S.seed(d)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, *args), port, env={'KOKBAR_RUNTIME': rt})
                try:
                    st, hdr, raw = S.req(port, 'POST', '/ask', {'text': '요청: 시간대', 'fails': [fail]}, H)
                    self.assertEqual(st, 200, raw)
                    ask_id = json.loads(raw)['id']
                    p.stdout.readline()
                finally:
                    S.stop(p)
                txt = next((d / 'asks').glob(f'*-{ask_id}-server-log.txt')).read_text(encoding='utf-8')
                for name in files:
                    with self.subTest(rt=rt, f=name):
                        head = next(l for l in txt.splitlines() if l.startswith(f'== storage/logs/{name} '))
                        guess = bool(off) and name == 'naive-utc.log'   # r3 — 시간대 없는 UTC 로그는 추측하지 않는다
                        self.assertIn('마지막 3줄(시간대 없는 로그라 시각으로 고르지 않음)' if guess else '실패 시각 근처', head, txt)
                        self.assertNotIn('UTC 로', head)
                for bit in ('NEAR-Z', 'NEAR-CLF', 'NEAR-NAIVE', 'NEAR-LOCAL'):
                    self.assertIn(bit, txt, rt)
                for bit in ('early-z', 'late-z', 'early-clf', 'early-local') + (() if off else ('early-naive',)):
                    self.assertNotIn(bit, txt, rt)
                self.assertRegex(txt, r'실패한 요청 시각: \d\d:\d\d:\d\d \(이 컴퓨터 시각 UTC[+-]\d\d:\d\d\)')
                out.append(Norm(t.path / rt, port)(txt))
            self.assertEqual(out[0], out[1])
        finally:
            t.cleanup()


@F201_OFF
@BOTH
class NowParity(unittest.TestCase):
    """r2 · r3 F201 — 추측하지 않는다(검토 2차 codex 1 mtime 갱신 · claude 3 OLD-9h 섞임 · 4 동률). 두 판이 같은 줄 · 같은 머리 글"""

    def test_now(self):
        now = datetime.datetime.now().replace(microsecond=0).timestamp() * 1000
        if not datetime.datetime.fromtimestamp(now / 1000).astimezone().utcoffset():
            self.skipTest('이 컴퓨터가 UTC')
        utc_wall = lambda ms, f='[%Y-%m-%d %H:%M:%S:123] ': datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime(f)
        loc_wall = lambda ms: datetime.datetime.fromtimestamp(ms / 1000).strftime('[%Y-%m-%d %H:%M:%S] ')
        old = now - 9 * 3600_000
        utc_z = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('[%Y-%m-%dT%H:%M:%S.000000Z] ')
        files = {   # 이름 → (줄, 파일 고친 때) — r3: 고친 때는 더는 기준이 아니다(local-old 는 codex 1 처럼 지금으로 갱신, tie 는 두 해석 가운데)
            'utc-late.log': ([utc_wall(now - m * 60_000) + f'production.INFO: u{m:02d}' for m in range(40, -1, -1)], now),
            'local-old.log': ([loc_wall(old - 30_000) + 'local.INFO: OLD-A', loc_wall(old) + 'local.INFO: OLD-B'], now),
            'tie.log': ([loc_wall(old - 30_000) + 'local.INFO: TIE-A', loc_wall(old) + 'local.INFO: TIE-B'], old + 4.5 * 3600_000),
            'mixed.log': ([loc_wall(old) + 'local.ERROR: OLD-9h'] + [utc_z(now - m * 60_000) + f'production.INFO: z{m:02d}' for m in range(20, -1, -1)], now),
        }
        t = S.TempDir()
        try:
            out = []
            for rt in RUNTIMES:
                proj = make_project(t.path / rt)
                logs = proj / 'storage' / 'logs'
                args = []
                for name, (lines, mt) in files.items():
                    (logs / name).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                    os.utime(logs / name, (mt / 1000, mt / 1000))
                    args += ['--server-log', 'storage/logs/' + name]
                d = proj / '.kokbar'
                S.seed(d)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, *args), port, env={'KOKBAR_RUNTIME': rt})
                try:
                    st, hdr, raw = S.req(port, 'POST', '/ask', {'text': '요청: now', 'fails': [now - 15 * 60_000]}, H)
                    self.assertEqual(st, 200, raw)
                    ask_id = json.loads(raw)['id']
                    p.stdout.readline()
                finally:
                    S.stop(p)
                txt = next((d / 'asks').glob(f'*-{ask_id}-server-log.txt')).read_text(encoding='utf-8')
                heads = {n: next(l for l in txt.splitlines() if l.startswith(f'== storage/logs/{n} ')) for n in files}
                with self.subTest(rt=rt):
                    self.assertIn('마지막 41줄(시간대 없는 로그라 시각으로 고르지 않음)', heads['utc-late.log'], txt)
                    self.assertIn('마지막 2줄(시간대 없는 로그라 시각으로 고르지 않음)', heads['local-old.log'], txt)
                    self.assertIn('마지막 2줄(시간대 없는 로그라 시각으로 고르지 않음)', heads['tie.log'], txt)
                    self.assertIn('실패 시각 근처', heads['mixed.log'], txt)
                    self.assertIn('z15', txt)
                    self.assertNotIn('OLD-9h', txt)
                    self.assertNotIn('UTC 로', txt)
                out.append(Norm(t.path / rt, port)(txt))
            self.assertEqual(out[0], out[1])
        finally:
            t.cleanup()


@BOTH
class RulesParity(unittest.TestCase):
    """r45 규칙표 두 판 — 수신기 실제 길(POST /ask → 꼬리 txt)에서 같은 바이트 · 가림 칸 조각 없음 · 남김 칸 줄 그대로"""

    def test_rules(self):
        t = S.TempDir()
        try:
            out = []
            for rt in RUNTIMES:
                proj = make_project(t.path / rt)
                lines = []
                for i, (cid, ls, _) in enumerate(MASK_RULES + [(c, l, []) for c, l in MASK_SAME]):
                    lines += [f'case {i}'] + ls   # 칸 머리는 번호만(id 에 token 같은 비밀 이름 조각이 있어 머리 줄이 가려지지 않게)
                (proj / 'storage' / 'logs' / 'rules.log').write_text('\n'.join(lines) + '\n', encoding='utf-8')
                d = proj / '.kokbar'
                S.seed(d)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, '--server-log-lines', '400', '--server-log', 'storage/logs/rules.log'), port, env={'KOKBAR_RUNTIME': rt})
                try:
                    st, hdr, raw = S.req(port, 'POST', '/ask', {'text': '요청: 규칙표'}, H)
                    self.assertEqual(st, 200, raw)
                    ask_id = json.loads(raw)['id']
                    p.stdout.readline()
                finally:
                    S.stop(p)
                txt = next((d / 'asks').glob(f'*-{ask_id}-server-log.txt')).read_text(encoding='utf-8')
                for i, (cid, ls, bad) in enumerate(MASK_RULES):
                    with self.subTest(rt=rt, id=cid):
                        sec = txt.split(f'case {i}\n', 1)[1].split('\ncase ', 1)[0].rstrip('\n').split('\n')
                        if bad:
                            for b_ in bad:
                                self.assertNotIn(b_, '\n'.join(sec), sec)
                        else:
                            self.assertEqual(sec, ls)
                out.append(Norm(t.path / rt, port)(txt))
            self.assertEqual(out[0], out[1])
        finally:
            t.cleanup()


@BOTH
class StrayParity(unittest.TestCase):
    """r4 (검토 3차 claude — .tmp/review-r44c laravel_stray_Z · laravel_stray_Z_after) — 시간대 없는 로그에 Z 시각 한 줄이 섞여도 1.0.41 처럼 실패 근처 두 줄"""

    FILES = {
        'stray-z.log': ['[2026-11-27 09:59:58] local.ERROR: SQLSTATE boom', '  "created_at": "2026-11-20T03:00:00.000000Z",', '#0 /app/x.php(10)', '[2026-11-27 10:00:00] local.ERROR: second'],
        'stray-z-after.log': ['[2026-11-27 09:59:58] local.ERROR: boom', '[2026-11-27 10:00:00] local.INFO: ok', '  "updated_at": "2026-11-27T00:59:59.000000Z"', '[2026-11-27 13:00:00] local.INFO: 3h later', '[2026-11-27 14:00:00] local.INFO: 4h later'],
    }
    WANT = {   # 1.0.41 릴리스 serverlog.pick 결과 그대로
        'stray-z.log': ['[2026-11-27 09:59:58] local.ERROR: SQLSTATE boom', '[2026-11-27 10:00:00] local.ERROR: second'],
        'stray-z-after.log': ['[2026-11-27 09:59:58] local.ERROR: boom', '[2026-11-27 10:00:00] local.INFO: ok'],
    }

    def test_unit(self):
        fail = datetime.datetime(2026, 11, 27, 10, 0, 0).timestamp() * 1000
        for name, lines in self.FILES.items():
            with self.subTest(f=name):
                self.assertEqual(serverlog.pick(lines, [fail], 80), (self.WANT[name], '실패 시각 근처(−60초 ~ +10초) 2줄'))

    def test_receivers(self):
        fail = datetime.datetime(2026, 11, 27, 10, 0, 0).timestamp() * 1000
        t = S.TempDir()
        try:
            out = []
            for rt in RUNTIMES:
                proj = make_project(t.path / rt)
                logs = proj / 'storage' / 'logs'
                args = []
                for name, lines in self.FILES.items():
                    (logs / name).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                    args += ['--server-log', 'storage/logs/' + name]
                d = proj / '.kokbar'
                S.seed(d)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, d, '--mode', 'continuous', '--allow-origin', S.ORIGIN, *args), port, env={'KOKBAR_RUNTIME': rt})
                try:
                    st, hdr, raw = S.req(port, 'POST', '/ask', {'text': '요청: stray Z', 'fails': [fail]}, H)
                    self.assertEqual(st, 200, raw)
                    ask_id = json.loads(raw)['id']
                    p.stdout.readline()
                finally:
                    S.stop(p)
                txt = next((d / 'asks').glob(f'*-{ask_id}-server-log.txt')).read_text(encoding='utf-8')
                for name in self.FILES:
                    with self.subTest(rt=rt, f=name):
                        sec = txt.split(f'== storage/logs/{name} — ', 1)[1].split('\n\n', 1)[0].rstrip('\n').split('\n')
                        self.assertEqual(sec[0], '실패 시각 근처(−60초 ~ +10초) 2줄 ==', txt)
                        self.assertEqual(sec[1:], self.WANT[name], txt)
                out.append(Norm(t.path / rt, port)(txt))
            self.assertEqual(out[0], out[1])
        finally:
            t.cleanup()


@BOTH
class StartWarnings(unittest.TestCase):
    """시작할 때 stderr 알림 — 두 판 같은 글"""

    def test_warn(self):
        t = S.TempDir()
        try:
            out = []
            for rt in RUNTIMES:
                proj = make_project(t.path / rt)
                port = S.pick()
                p, _ = S.spawn(S.new_cmd(port, proj / '.kokbar', '--server-log', '../outside.log', '--server-log', 'storage/logs/none.log'),
                               port, env={'KOKBAR_RUNTIME': rt})
                p.terminate()
                _, raw_err = p.communicate(timeout=10)
                err = Norm(t.path / rt, port)(raw_err)
                self.assertIn('../outside.log 는 프로젝트 폴더', err)
                self.assertIn('storage/logs/none.log — 파일 없음', err)
                out.append([l for l in err.splitlines() if '서버 로그' in l])
            self.assertEqual(out[0], out[1])
        finally:
            t.cleanup()


if __name__ == '__main__':
    unittest.main()
