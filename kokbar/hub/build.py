"""콕바 한 파일 만들기 — src/transport.js + src/bar.js + src/chat.js (+ kinds.json) → dist/kokbar.js

    python3 <forge 폴더>/kokbar/hub/build.py

정본은 hub/src/ 와 ../kinds.json 이다. dist/kokbar.js 는 만들어지는 파일 — 손으로 고치지 않는다.
node 가 있으면 node --check 로 문법을 본다(실패하면 dist 를 바꾸지 않고 종료 코드 1). legacy/ 는 보지 않는다.
허브가 켜져 있으면 /kokbar.js 는 파일이 바뀐 것을 스스로 알아챈다(ETag).
"""
import json
import pathlib
import shutil
import subprocess
import sys

H = pathlib.Path(__file__).resolve().parent
SRC = H / 'src'
KINDS = H.parent / 'kinds.json'   # 종류 규칙 정본은 kokbar/kinds.json (코어 kinds.py 와 같이 쓴다)
OUT = H / 'dist' / 'kokbar.js'
KINDS_MARK = "/*__KOKBAR_KINDS__*/{ kinds: ['요청', '답변', '질문', '기타'], default: '요청', rules: [] }"


def build():
    kinds = json.loads((KINDS).read_text(encoding='utf-8'))
    spec = {'kinds': kinds['kinds'], 'default': kinds.get('default', kinds['kinds'][0]),
            'rules': [{'kind': r['kind'], 're': r['re'], 'last_line': bool(r.get('last_line'))} for r in kinds['rules']]}
    bar = (SRC / 'bar.js').read_text(encoding='utf-8')
    if bar.count(KINDS_MARK) != 1:
        sys.exit('bar.js 에 종류 규칙 자리(__KOKBAR_KINDS__)가 없다')
    bar = bar.replace(KINDS_MARK, json.dumps(spec, ensure_ascii=False))
    parts = [
        '/* kokbar.js — 콕바 막대 + 채팅 + 통로 한 파일. 만들어지는 파일이다: <forge 폴더>/kokbar/hub/build.py 가\n'
        ' * src/transport.js + src/bar.js + src/chat.js + kinds.json 을 붙인다. 손으로 고치지 않는다. */\n',
        (SRC / 'transport.js').read_text(encoding='utf-8').rstrip(),
        bar.rstrip(),
        (SRC / 'chat.js').read_text(encoding='utf-8').rstrip(),
    ]
    text = '\n\n'.join(parts) + '\n'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_name('.kokbar.tmp.js')
    tmp.write_text(text, encoding='utf-8')
    if shutil.which('node'):
        r = subprocess.run(['node', '--check', str(tmp)], capture_output=True, text=True)
        if r.returncode:
            tmp.unlink()
            sys.stderr.write(r.stderr)
            sys.exit('node --check 실패 — dist 를 바꾸지 않았다')
    tmp.replace(OUT)
    return OUT


if __name__ == '__main__':
    out = build()
    print(f'{out} {out.stat().st_size} bytes' + (' · node --check 통과' if shutil.which('node') else ' · node 없음(문법 검사 건너뜀)'))
