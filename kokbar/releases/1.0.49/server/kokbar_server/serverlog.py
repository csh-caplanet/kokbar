"""서버 로그 꼬리 (1.0.41, r42 조사 후보 A) — 문의를 받을 때 설정한 서버 로그에서 실패한 요청 시각 근처 줄을 잘라 문의 폴더에 txt 로 남긴다.

    kokbar serve 8790 --dir .kokbar --server-log storage/logs/laravel.log --server-log 'storage/logs/laravel-*.log' [--server-log-lines 80]
    kokbar.toml [serve] server_logs = ["storage/logs/laravel.log"] · server_log_lines = 80   (환경 KOKBAR_SERVER_LOGS 콤마 · KOKBAR_SERVER_LOG_LINES)

- 허용 폴더(root) = --dir 의 프로젝트 폴더: kokbar.toml 이 있는 폴더(--dir 이 그 안일 때) → --dir 위로 처음 만나는 .git 의 폴더 → --dir 의 부모.
  상대 경로는 root 기준. realpath 가 root 밖이면 읽지 않는다(시작할 때 stderr · doctor · 문의마다 「건너뜀 … 프로젝트 폴더 밖」).
- 마지막 이름 칸의 * · ? 는 회전 파일 고르기 — 맞는 것 중 mtime 이 가장 늦은 것. 없는 파일 · 빈 파일은 조용히 건너뛰고 문의에 이유 한 줄.
- 고르기: 막대가 보낸 fails(실패한 요청 시각 ms, 최근 5)가 있으면 그 시각 −60초 ~ +10초 줄(시각 없는 줄은 앞 줄 시각을 따른다).
  시각을 못 읽거나 · 그 범위 줄이 없거나 · fails 가 없으면 마지막 N줄(기본 80, 최대 400). 파일 끝 256KB 만 읽고, 한 줄 2000자 · 한 파일 64KB 까지.
- 가림(1.0.41 r4): 줄 전체 — 줄 어디든 비밀 이름 조각(token · secret · passw · pwd · auth · cookie · session · credential · signature · api/access/private key · -key: · 비밀번호 · 비번 · 암호 · 패스워드 · 토큰 · 인증키)이
  있으면 그 줄을 통째로 가리고, 값 없이 끝난 줄 다음의 들여쓴 블록(최대 20줄)도 가린다. 그 밖 줄은 쿼리 비밀 값 · Bearer · DSN 비밀번호 · 이메일(%40 · ＠ 포함) · 휴대전화(괄호 꼴 포함)
  · 주민등록번호 · 카드 번호 · 5자리 이상 숫자(막대와 같은 기준, 1.0.42 F202 — 진짜 시각 뒤 9자리까지 소수 초만 남김). 규칙표 r45/impl/rules-mask.md.
  이진 파일(NUL · 제어 문자 10% 넘음)은 건너뛴다. 끝 256KB 에 줄바꿈이 없으면(아주 긴 마지막 줄) 잘린 줄을 붙이고 「줄이 너무 김」.
  줄 안 공백은 그대로 둔다(스택 들여쓰기). Node 판(kokbar.mjs serverLog*)과 같은 바이트 — test_runtime_parity.py
"""
import datetime
import os
import re

MAX_READ = 256 * 1024
MAX_LINE = 2000
MAX_FILE_OUT = 64 * 1024
DEFAULT_LINES = 80
MAX_LINES = 400
BEFORE_MS = 60_000
AFTER_MS = 10_000

# 가림 (1.0.41 r4, 감독 결정) — 줄 전체. 값 모양 · 이름 경계를 맞히지 않는다(r2 · r3 에서 camelCase · 공백 값 · 먼 구분자로 샜다)
#   줄 어디든(부분 문자열, 대소문자 무시) 비밀 이름 조각이 있으면 그 줄은 앞 들여쓰기만 남기고 통째로 「*** (비밀 이름이 있어 줄을 가림)」.
#   그 줄이 값 없이 끝나면(`"password":` · `=> Array` · `=>` · `=`) 다음 줄들도 들여쓰기가 더 깊은 동안(최대 20줄) 가린다 — 여러 줄 덤프.
#   tokenizer · author 같은 낱말이 가려지는 것은 받는다(안전한 쪽). 한계: 값이 이름 없이 따로 있는 줄은 아래 SOFT 규칙만
SECRET_ANY = re.compile(r'token|secret|passw|pwd|auth|cookie|session|credential|signature|api[-_]?key|access[-_]?key|private[-_]?key|remember[-_]|-key[ \t]*[:=]'
                        r'|비밀번호|비번|암호|패스워드|토큰|인증키', re.I | re.A)   # 한국어 비밀 이름 (1.0.42 r45 F208) — 「암호화」 낱말 줄도 가려진다(안전한 쪽)
OPEN_END = re.compile(r'(?:=>|[:=({\[]|\bArray)[ \t]*$', re.A)
MASKED = '*** (비밀 이름이 있어 줄을 가림)'
MASKED_CONT = '*** (앞 비밀 이름 줄에 이어진 값이라 가림)'
BLOCK_MAX = 20
# 덤프 블록의 「빈 줄」 (1.0.42 r45 F205) — 이 글자들로만 된 줄. 두 판이 같은 집합을 적어 쓴다(Python strip() · JS trim() 기본 집합이 달라 바이트가 갈렸다)
BLANK = ' \t\r\n\f\v'
# 카드 묶음 사이 (r2 · r45 F206) — 빈칸 · 탭 · 점 · 쉼표 · 밑줄 · 빗금 · 하이픈 1~3글자, 섞여도 된다
_SEP = r'[ \t.,_/\-]{1,3}'
SOFT = (
    (re.compile(r'([?&](?:[\w-]*(?:token|key|secret|pass(?:word)?|auth|session|sig|code|email|phone|tel)[\w-]*))=([^&#"]*)', re.I | re.A), r'\1=***'),   # 값은 & · # · " 앞까지(공백 포함, r4)
    (re.compile(r'(Bearer[ \t]+)[\w.~+/=-]+', re.I | re.A), r'\1***'),
    # DSN (r45 F208) — scheme://사용자:비밀번호@호스트 의 비밀번호. 호스트에 점이 없어도(db:3306 · rabbit) — 이메일 규칙보다 먼저
    (re.compile(r'\b([a-z][a-z0-9+.\-]*://[^ \t\r\n\f\v:/@]*:)[^ \t\r\n\f\v/@]+@', re.I | re.A), r'\1***@'),   # 빈칸 집합은 적어서 — JS \s 는 유니코드 빈칸까지라 두 판이 갈린다
    (re.compile(r'[\w.+-]+(?:@|%40|＠)[\w-]+\.[\w.-]+', re.I | re.A), '***@***'),
    # 1.0.42 F202 — 주민등록번호(6-7) · 휴대전화 · 카드 번호는 통째로, 그다음 막대(core.js maskBits)와 같은 긴 숫자(5자리 이상 이어진 숫자)
    #   카드(r45 F206): 4-4-4-3 · 4-4-4-4 · 19자리(4-4-4-4-1~3, 뒤 묶음은 하이픈만 — 빈칸 · 쉼표 뒤 전화 앞자리를 먹지 않게) · 뒤 하이픈 · Amex 4-6-5. 앞뒤는 숫자만 아니면.
    #   (휴대전화는 카드보다 먼저 본다) 묶음이 이어진 네 자리 넷이면 버전 꼴이라도 카드로 가린다(v1.2026.1127.1234.5678 → v1.***). 날짜 · IP · v0.17.1234.5678 · 묶음 셋(포트 목록)은 남는다
    (re.compile(r'(?<![\d-])\d{6}-\d{7}(?![\d-])', re.A), '***'),
    # 휴대전화 — 카드보다 먼저(r45 — 4-4-4-3 카드 꼴이 「8210 1854 0823 011」 처럼 전화 앞자리를 먹지 않게) · 괄호 친 꼴도 (F207): (010)1234-5678 · (010) 1234 5678 · +82 (0)10-1234-5678
    (re.compile(r'(?<!\d)(?:\+?82[-. ]?(?:\(0\)[-. ]?)?|\(0(?=1[016789]\))|0)1[016789]\)?[-. ]?\d{3,4}[-. ]?\d{4}(?!\d)', re.A), '***'),
    (re.compile(r'(?<!\d)\d{4}(?:' + _SEP + r'\d{4}){2}' + _SEP + r'\d{3,4}(?:-\d{1,3})?(?!\d)', re.A), '***'),
    (re.compile(r'(?<!\d)\d{4}' + _SEP + r'\d{6}' + _SEP + r'\d{5}(?!\d)', re.A), '***'),
    # 긴 숫자 — 시각의 소수 초만 남긴다 (r45 R1): 앞이 진짜 시각 HH:MM:SS(시 00~23 · 분 · 초 00~59, r45 검토 2차) 와 . , : 이고 9자리까지 · 뒤에 숫자 없음일 때만.
    #   issuer:12:4111… · shop:12:88231234 · 10:00:00,9001011234567 · amount:12.4111… 는 가린다
    (re.compile(r'(?<!\d)(?!(?<=(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d[.,:])\d{5,9}(?!\d))\d{5,}', re.A), '***'),
)
MONTHS = {m: i + 1 for i, m in enumerate(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'))}
TS_ISO = re.compile(r'(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})', re.A)
TS_CLF = re.compile(r'(\d{2})/(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/(\d{4}):(\d{2}):(\d{2}):(\d{2})', re.A)


def _soft(text):
    for rx, to in SOFT:
        text = rx.sub(to, text)
    return text


def _indent(line):
    return len(line) - len(line.lstrip(' \t'))


def mask(line):
    """한 줄 — 비밀 이름 조각이 있으면 줄 전체, 아니면 SOFT"""
    if SECRET_ANY.search(line):
        return line[:_indent(line)] + MASKED
    return _soft(line)


def mask_lines(lines):
    """여러 줄 — mask 에 더해, 값 없이 끝난 비밀 이름 줄 다음의 더 깊은 들여쓰기 블록(최대 20줄)도 가린다"""
    out, base, left = [], None, 0
    for line in lines:
        if base is not None and left > 0 and line.strip(BLANK) and _indent(line) > base:
            out.append(line[:_indent(line)] + MASKED_CONT)
            left -= 1
            continue
        base = None
        if SECRET_ANY.search(line):
            out.append(line[:_indent(line)] + MASKED)
            if OPEN_END.search(line):
                base, left = _indent(line), BLOCK_MAX
            continue
        out.append(_soft(line))
    return out


def clamp_lines(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return DEFAULT_LINES
    return max(1, min(MAX_LINES, n))


def project_root(asks_dir, toml_dir=None):
    d = os.path.realpath(os.path.abspath(os.path.expanduser(asks_dir)))
    if toml_dir:
        t = os.path.realpath(str(toml_dir))
        if d == t or d.startswith(t + os.sep):
            return t
    p = d
    while True:
        if os.path.exists(os.path.join(p, '.git')):
            return p
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    return os.path.dirname(d)


def _glob_re(name):
    out = ''
    for ch in name:
        out += '[^/]*' if ch == '*' else '[^/]' if ch == '?' else re.escape(ch)
    return re.compile('^' + out + '$')


def _inside(path, root):
    return path == root or path.startswith(root + os.sep)


def resolve(spec, root):
    """설정 한 칸 → (읽을 파일 | None, 이유). 이유: '' · '파일 없음' · '비어 있음' · '프로젝트 폴더 밖'"""
    p = os.path.expanduser(str(spec))
    if not os.path.isabs(p):
        p = os.path.join(root, p)
    p = os.path.normpath(p)
    folder, name = os.path.split(p)
    if '*' in name or '?' in name:
        rfolder = os.path.realpath(folder)
        if not _inside(rfolder, root):
            return None, '프로젝트 폴더 밖'
        try:
            rx = _glob_re(name)
            cands = [os.path.join(folder, n) for n in os.listdir(folder) if rx.match(n)]
        except OSError:
            cands = []
        cands = [c for c in cands if os.path.isfile(c)]
        if not cands:
            return None, '파일 없음'
        p = max(cands, key=lambda c: (os.stat(c).st_mtime_ns, c))
    real = os.path.realpath(p)
    if not _inside(real, root):
        return None, '프로젝트 폴더 밖'
    if not os.path.isfile(real):
        return None, '파일 없음'
    if os.path.getsize(real) == 0:
        return None, '비어 있음(회전된 듯)'
    return real, ''


def check(specs, root):
    """doctor · 시작 때 — [(설정, 파일|None, 이유)]"""
    return [(s, *resolve(s, root)) for s in specs]


def _stamp_ms(line):
    m = TS_ISO.search(line)
    if m:
        y, mo, d, h, mi, s = (int(x) for x in m.groups())
    else:
        m = TS_CLF.search(line)
        if not m:
            return None
        d, mo, y, h, mi, s = int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)), int(m.group(4)), int(m.group(5)), int(m.group(6))
    try:
        return datetime.datetime(y, mo, d, h, mi, s).timestamp() * 1000
    except (ValueError, OverflowError, OSError):
        return None


def _is_binary(data):
    """NUL 이 있거나 제어 문자(탭 · 줄바꿈 · CR · ESC 빼고)가 10% 넘으면 이진"""
    if not data:
        return False
    if b'\x00' in data:
        return True
    bad = sum(1 for c in data if (c < 32 and c not in (9, 10, 13, 27)) or c == 127)
    return bad * 10 > len(data)


def _read_tail(path):
    """→ (줄, 긴 줄 여부). 끝 256KB 만 — 앞이 잘린 첫 줄은 버리되, 그러면 남는 게 없을 때(아주 긴 마지막 줄)는 잘린 줄을 남긴다"""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        start = max(0, size - MAX_READ)
        f.seek(start)
        data = f.read(MAX_READ)
    if _is_binary(data):
        raise BinaryFile()
    long_line = False
    if start > 0:
        i = data.find(b'\n')
        rest = data[i + 1:] if i >= 0 else b''
        if rest.strip(b'\r\n'):
            data = rest
        else:
            long_line = True
    lines = data.decode('utf-8', 'replace').split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    return [l[:-1] if l.endswith('\r') else l for l in lines], long_line


class BinaryFile(Exception):
    pass


def pick(lines, fails, n):
    """→ (고른 줄, 고른 방법 글)"""
    if fails:
        lo, hi = min(fails) - BEFORE_MS, max(fails) + AFTER_MS
        cur, any_ts, hit = None, False, []
        for l in lines:
            t = _stamp_ms(l)
            if t is not None:
                cur, any_ts = t, True
            if cur is not None and lo <= cur <= hi:
                hit.append(l)
        if hit:
            return hit[-n:], f'실패 시각 근처(−{BEFORE_MS // 1000}초 ~ +{AFTER_MS // 1000}초) {min(len(hit), n)}줄'
        why = '그 시각 줄 없음' if any_ts else '시각을 못 읽음'
        return lines[-n:], f'마지막 {min(len(lines), n)}줄({why})'
    return lines[-n:], f'마지막 {min(len(lines), n)}줄(실패한 요청 없음)'


def _clip(lines):
    out = mask_lines([l[:MAX_LINE] for l in lines])
    while len(out) > 1 and len('\n'.join(out).encode('utf-8')) > MAX_FILE_OUT:
        out.pop(0)
    return out


def _hms(ms):
    return datetime.datetime.fromtimestamp(ms / 1000).strftime('%H:%M:%S')


def valid_fails(v):
    if not isinstance(v, list):
        return []
    return [float(x) for x in v[:5] if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x < 1e14]


def attach(specs, root, n, folder, ask_id, now, fails):
    """문의 하나에 붙인다 → (문의 글 줄, 쓴 txt 경로 | None). 붙인 게 있으면 <folder>/asks/<날짜시각>-<id>-server-log.txt 를 쓴다"""
    n = clamp_lines(n)
    parts, skipped, total = [], [], 0
    for spec in specs:
        path, why = resolve(spec, root)
        if not path:
            skipped.append(f'{spec} {why}')
            continue
        try:
            lines, long_line = _read_tail(path)
        except BinaryFile:
            skipped.append(f'{spec} 이진 파일이라 건너뜀')
            continue
        except OSError as e:
            skipped.append(f'{spec} 못 읽음({e.__class__.__name__})')
            continue
        if not lines:
            skipped.append(f'{spec} 비어 있음(회전된 듯)')
            continue
        got, how = pick(lines, fails, n)
        if long_line:
            how += f' · 줄이 너무 김(끝 {MAX_READ // 1024}KB · 한 줄 {MAX_LINE}자까지)'
        got = _clip(got)
        total += len(got)
        parts.append((spec, how, got))
    if not parts:
        return '서버 로그 없음: ' + (' · '.join(skipped) if skipped else '설정 없음'), None
    head = ['콕바 서버 로그 꼬리 — 문의 ' + ask_id, '만든 때: ' + now.strftime('%Y-%m-%d %H:%M:%S'),
            '실패한 요청 시각: ' + (', '.join(_hms(x) for x in sorted(fails)) if fails else '없음'),
            '가림: 이메일 · 전화 · 토큰 · Authorization · 비밀 이름 값 · 주민 · 카드 번호 · 5자리 이상 숫자', '']
    body = []
    for spec, how, got in parts:
        body += [f'== {spec} — {how} ==', *got, '']
    shot_dir = os.path.join(folder, 'asks')
    os.makedirs(shot_dir, exist_ok=True)
    out = os.path.join(shot_dir, now.strftime('%Y%m%d-%H%M%S') + f'-{ask_id}-server-log.txt')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(head + body))
    line = f'서버 로그: {out} ({total}줄 · {", ".join(os.path.basename(str(s)) for s, _, _ in parts)})'
    if skipped:
        line += ' · 건너뜀: ' + ' · '.join(skipped)
    return line, out
