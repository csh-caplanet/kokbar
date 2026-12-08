"""프로젝트 어댑터 견본 — `<프로젝트>/.devtools/adapters.py` 로 복사해 고친다. 설정: `[atelier] adapter = "adapters.py"`.

코어가 이 파일을 불러 register(app, cfg) 를 부른다. 여기서 붙인 GET 주소(/__x/… 와 이 파일의 라우트)는
Atelier 화면에 「있는 기능」 으로 알려진다(data 의 ui.features) — 화면은 있는 것만 보인다:

  GET /__x/outbox       {rows:[{channel, title, content, to:[…], at}]}   「보낸 편지함 (로컬)」 — 앱이 실제로 안 보내고 남긴 발송
  GET /__x/admin-menu   {trees:{<cat>:[{group, items:[{label, href}]}]}, labels:{<cat>:"이름"}, links:[{href, label}]}
                        구분 트리 순서 · 메뉴 이름 · 「원래 자료」 링크
  GET /shot/{path*}     캡처 파일 (카드의 shots 가 파일 경로일 때 화면이 /shot/<경로> 로 부른다)
  GET /report/{path*}   원래 보고서 같은 정적 파일 (links 로 연다)

지킬 것: 표준 라이브러리만 · 이 컴퓨터 안의 파일 · 도구만 · 고객 데이터(이메일 · 전화 · 회원 ID · 세션 ID)는 응답 · 로그에 싣지 않는다.
auth 는 기록을 읽는 것이면 'origin'(같은 출처 화면 · 허용 출처) 이상. 'public' 은 파비콘 같은 것만.
"""
from pathlib import Path
from urllib.parse import unquote

from devhub.http import HttpError, json_response


def register(app, cfg):
    base = cfg.root / 'example-files'          # 프로젝트 폴더(.devtools 의 부모) 기준

    def admin_menu(req):
        return json_response({'trees': {'app': [{'group': '설정', 'items': [{'label': '일반', 'href': '/settings'}]}]},
                              'labels': {'app': '앱 화면'}, 'links': []})

    def shot(req):
        rel = unquote(req.params['path'])
        f = (base / rel).resolve()
        if base.resolve() not in f.parents or f.suffix.lower() not in ('.png', '.jpg', '.jpeg') or not f.is_file():
            raise HttpError(404, 'shot')
        etag, body = app.cache.file(f)
        return req.cached(etag, body, 'image/png' if f.suffix.lower() == '.png' else 'image/jpeg')

    app.route('GET', '/__x/admin-menu', admin_menu, auth='origin')
    app.route('GET', '/shot/{path*}', shot, auth='origin')


__all__ = ['register', 'Path']
