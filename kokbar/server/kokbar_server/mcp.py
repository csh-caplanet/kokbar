"""kokbar mcp — 콕바 기록을 MCP(stdio, JSON-RPC 2.0 한 줄씩)로 내준다. 표준 라이브러리만.

    kokbar mcp --dir <기록 폴더> [--also 이름=문의폴더[:답폴더]] …

도구 넷:
  kokbar_pending  처리 전 문의 목록 (최신부터)
  kokbar_get      문의 하나의 전부 — 부르면 읽음(reads.json)으로 남긴다
  kokbar_reply    답 남기기 — kokbar say 와 같은 길(say.say)이라 notes.jsonl · asks.md 결과 줄이 똑같다. kind 안 함(1.0.39) · images(전 · 후 사진)
  kokbar_watch    새 문의가 올 때까지 기다린다 (1.0.39) — 시간 제한 · 짧은 모으기 창 · 받은 것은 읽음으로 남겨 두 번 주지 않는다
--also 로 섞은 기록은 읽기만 한다 (reply 는 거절).
"""
import json
import os
import queue
import sys
import threading
import time

from . import __version__, records, say as say_mod

PROTOCOL_DEFAULT = '2025-06-18'
HINT = ('문의를 처리하면 kokbar_reply 로 답하고(진행 · 완료 · 안 함=하지 않기로 한 이유), 사용자 결정이 필요하면 kind=질문 (또는 need=true). '
        '고친 화면을 보여 주려면 images 에 전 · 후 캡처 파일.')
WATCH_MAX = 3600

TOOLS = [
    {'name': 'kokbar_pending',
     'description': '콕바(로컬 화면 문의 막대)의 처리 전 문의 목록, 최신부터. 줄마다 id · 시각 · 화면 · 종류 · 요청 첫 줄 · 상태'
                    '(안 읽음/읽음/진행/확인 필요) · 짚은 곳 수 · 사진 수. 하나를 맡으면 kokbar_get 으로 가져간다. ' + HINT,
     'inputSchema': {'type': 'object', 'properties': {
         'limit': {'type': 'integer', 'description': '몇 건 (기본 20)', 'minimum': 1},
         'unread_only': {'type': 'boolean', 'description': '아직 안 가져간(안 읽음) 것만'}}}},
    {'name': 'kokbar_get',
     'description': '콕바 문의 하나의 전부 — 요청 글 · 화면 · 주소 · 짚은 곳 · 사진 절대 경로 · 앞선 대화(이어 묻기 사슬) · 이 문의의 세션 답들. '
                    '부르면 그 문의를 읽음으로 남긴다(막대에 「읽음」). ' + HINT,
     'inputSchema': {'type': 'object', 'properties': {
         'id': {'type': 'string', 'description': '문의 id'},
         'src': {'type': 'string', 'description': '--also 로 섞은 기록의 이름 (기본: 주 기록)'}}, 'required': ['id']}},
    {'name': 'kokbar_reply',
     'description': '콕바 문의에 답한다 (kokbar say 와 같다). kind: 진행 = 채팅에만 · 완료 = 문의를 [x] + 결과 줄 · 질문 = 결과 줄만, '
                    '사용자 답을 기다림. need=true = 사용자 결정을 기다린다(「확인 필요」). ' + HINT,
     'inputSchema': {'type': 'object', 'properties': {
         'id': {'type': 'string', 'description': '문의 id'},
         'kind': {'type': 'string', 'enum': list(records.SAY_KINDS)},
         'text': {'type': 'string', 'description': '무엇을 했나 · 무엇을 묻나'},
         'need': {'type': 'boolean', 'description': '사용자 결정을 기다린다'},
         'images': {'type': 'array', 'maxItems': 4, 'description': '답에 붙일 사진 파일(PNG · JPEG, 한 장 5MB · 4장까지) — 막대 기록 판 답 상자에 썸네일. 문자열 경로 또는 {path, tag: 전|후}',
                    'items': {'anyOf': [{'type': 'string'}, {'type': 'object', 'properties': {'path': {'type': 'string'}, 'tag': {'type': 'string', 'enum': ['전', '후']}}, 'required': ['path']}]}}},
      'required': ['id', 'kind', 'text']}},
    {'name': 'kokbar_watch',
     'description': '새 콕바 문의가 올 때까지 기다린다 — 오면 짧게(window_ms) 더 모아 한 묶음으로 돌려주고 그 문의들을 읽음으로 남긴다(다음 watch 가 같은 것을 주지 않는다). '
                    '시간이 다하면 「새 문의 없음」 — 다시 부른다. 받기 → kokbar_get → 고치기 → kokbar_reply → 다시 kokbar_watch. ' + HINT,
     'inputSchema': {'type': 'object', 'properties': {
         'timeout_s': {'type': 'integer', 'description': '최대 기다림(초, 기본 300 · 최대 3600)', 'minimum': 1},
         'window_ms': {'type': 'integer', 'description': '첫 문의 뒤 더 모으는 시간(ms, 기본 1500)', 'minimum': 0},
         'source': {'type': 'string', 'description': '이 출처(포트 · 호스트:포트 · 이름) 문의만'}}}},
]


class ToolError(Exception):
    pass


def first_line(text, n=80):
    line = next((l.strip() for l in str(text or '').splitlines() if l.strip()), '')
    return line if len(line) <= n else line[:n - 1] + '…'


def notes_by_ask(ndir):
    out = {}
    for r in records.read_note_rows(ndir):
        if r.get('ask'):
            out.setdefault(str(r['ask']), []).append(r)
    for rows in out.values():
        rows.sort(key=lambda r: str(r.get('ts', '')))
    return out


def status_of(item, rows):
    """처리 전 문의의 상태 — 확인 필요(마지막 답이 질문 · need) > 진행(답이 있다) > 읽음 > 안 읽음"""
    if rows:
        last = rows[-1]
        return '확인 필요' if last.get('need') or last.get('kind') == '질문' else '진행'
    return '읽음' if item.get('read') else '안 읽음'


class Server:
    def __init__(self, folder, also=()):
        self.folder = os.path.abspath(os.path.expanduser(folder))
        self.also = [(l, os.path.abspath(a), os.path.abspath(n)) for l, a, n in also]
        self._undo = self._keep = None   # 마지막 watch 가 남긴 읽음 되돌리기(취소됐을 때) · 확정(답을 냈을 때)
        self._delivered = set()   # kokbar_watch 가 이 서버에서 이미 준 문의 — 읽음 기록을 못 써도 두 번 주지 않게

    def _src(self, src):
        if not src:
            return self.folder, self.folder
        for label, adir, ndir in self.also:
            if label == src:
                return adir, ndir
        raise ToolError(f'그런 기록이 없다: src={src}')

    # ── 도구 ──
    def pending(self, limit=20, unread_only=False):
        h = records.read_history(self.folder, also=self.also)
        notes = {'': notes_by_ask(self.folder)}
        for label, _, ndir in self.also:
            notes[label] = notes_by_ask(ndir)
        rows = []
        for x in h['items']:
            if x['done']:
                continue
            st = status_of(x, notes.get(x.get('src', ''), {}).get(x['id'], []))
            if unread_only and st != '안 읽음':
                continue
            rows.append({'id': x['id'], 'src': x.get('src', ''), 'at': x['at'], 'screen': x['screen'], 'kind': x['kind'],
                         'request': first_line(x['request']), 'status': st, 'pins': len(x['pins']), 'images': len(x['images'])})
        total = len(rows)
        rows = rows[:max(1, int(limit or 20))]
        if not rows:
            text = '처리 전 문의 없음'
        else:
            lines = [f'처리 전 {total}건' + (f' (최신 {len(rows)}건)' if total > len(rows) else '')]
            for r in rows:
                tag = f'[{r["src"]}] ' if r['src'] else ''
                lines.append(f'- {tag}{r["id"]} · {r["at"]} · {r["screen"] or "-"} · {r["kind"]} · {r["status"]}'
                             f' · 짚은 곳 {r["pins"]} · 사진 {r["images"]} — {r["request"]}')
            lines.append('하나를 맡으면 kokbar_get 으로 가져가고, 처리하면 kokbar_reply 로 답한다.')
            text = '\n'.join(lines)
        return text, {'total': total, 'items': rows}

    def get(self, ask_id, src=''):
        ask_id = str(ask_id or '').strip()
        if not ask_id:
            raise ToolError('id 가 없다')
        adir, ndir = self._src(src)
        item = next((x for x in records.read_asks(adir) if x['id'] == ask_id), None)
        if not item:
            raise ToolError(f'asks.md 에 그 문의 id 가 없다: {ask_id}')
        chain = records.ask_chain(adir, ask_id) or []
        answers = notes_by_ask(ndir).get(ask_id, [])
        if not src:   # --also 기록은 읽기만 — 그쪽 reads.json 도 건드리지 않는다
            try:
                records.mark_read(adir, [ask_id])
            except OSError:
                pass
        read = records.read_marks(adir).get(ask_id, '')
        images = [os.path.abspath(os.path.join(adir, p)) if not os.path.isabs(p) else p for p in item['images']]
        data = {'id': ask_id, 'src': src, 'at': item['at'], 'done': item['done'], 'kind': item['kind'], 'screen': item['screen'],
                'url': item['url'], 'width': item['width'], 'modal': item['modal'], 'selected': item['selected'],
                'request': item['request'], 'result': item['result'], 'pins': item['pins'], 'images': images,
                'parent': item['parent'], 'chain': chain, 'answers': answers, 'read': read,
                'status': '완료' if item['done'] else status_of({'read': read}, answers)}
        out = [f'문의 {ask_id} · {item["at"]} · {data["status"]} · 종류 {item["kind"]}']
        for k, v in (('화면', item['screen']), ('주소', item['url']), ('폭', item['width']), ('열린 창', item['modal']),
                     ('선택한 글자', item['selected'])):
            if v:
                out.append(f'{k}: {v}')
        if chain:
            out.append(f'앞선 대화 ({len(chain)})')
            for c in chain:
                a = c.get('answer') or {}
                out.append(f'  - {c["id"]} · {c["at"]} — {first_line(c["request"])}')
                if a:
                    out.append(f'    답({a.get("kind", "")}): {first_line(a.get("text", ""), 200)}')
        out.append('요청:')
        out += ['  ' + l for l in item['request'].splitlines()] or ['  (없음)']
        if item['pins']:
            out.append(f'짚은 곳 ({len(item["pins"])})')
            for i, p in enumerate(item['pins'], 1):
                out.append(f'  {i}. ' + p.replace('\n', '\n     '))
        if images:
            out.append('화면 사진:')
            out += ['  ' + p for p in images]
        if answers:
            out.append(f'세션 답 ({len(answers)})')
            for r in answers:
                out.append(f'  - {r.get("ts", "")} {r.get("kind", "")}{" · 확인 필요" if r.get("need") else ""}: {first_line(r.get("text", ""), 200)}')
        if item['result']:
            out.append(f'결과: {item["result"]}')
        out.append('처리하면 kokbar_reply 로 답한다 — 결정이 필요하면 kind=질문.')
        return '\n'.join(out), data

    def watch(self, timeout_s=300, window_ms=1500, source='', sleep=time.sleep, clock=time.monotonic, cancelled=lambda: False, peek=False):
        """새 문의(처리 전 · 안 읽음 · 이 서버가 아직 안 준 것)가 올 때까지 — 오면 window_ms 더 모아 돌려주고 읽음으로 남긴다.
        cancelled() 가 참이 되면(클라이언트가 notifications/cancelled · Esc) 읽음 · delivered 를 남기지 않고 None — 다음 watch 가 같은 문의를 받는다 (claude 1.0.39 게이트 1차)"""
        try:
            timeout_s = max(1, min(WATCH_MAX, int(timeout_s if timeout_s is not None else 300)))
            window_ms = max(0, min(60000, int(window_ms if window_ms is not None else 1500)))
        except (TypeError, ValueError):
            raise ToolError('timeout_s · window_ms 는 정수')
        source = str(source or '').strip()
        delivered = self._delivered
        end = clock() + timeout_s

        def fresh():
            h = records.read_history(self.folder, source=source or None)
            reads = records.read_marks(self.folder)
            return [x for x in reversed(h['items']) if not x['done'] and x['id'] not in delivered and not reads.get(x['id'])
                    and not records.CTRL_RE.match(x['request'])]
        if cancelled():
            return None
        got = fresh()
        if peek and not got:   # 입력이 닫힌 뒤 — 기다리지 않는다
            return '새 문의 없음 (입력이 닫혀 기다리지 않음)', {'items': [], 'timeout': True}
        if peek:
            window_ms = 0
        while not got and clock() < end:
            sleep(0.3)
            if cancelled():
                return None
            got = fresh()
        if not got:
            return f'새 문의 없음 ({timeout_s}초 기다림) — 다시 kokbar_watch', {'items': [], 'timeout': True}
        if window_ms:
            stop = clock() + window_ms / 1000
            while clock() < stop:   # 모으기 창도 잘게 — 그사이 취소를 본다
                sleep(min(0.1, max(0, stop - clock())))
                if cancelled():
                    return None
            got = fresh() or got
        if cancelled():
            return None
        ids = [x['id'] for x in got]
        rows = [{'id': x['id'], 'at': x['at'], 'screen': x['screen'], 'kind': x['kind'], 'request': first_line(x['request']),
                 'pins': len(x['pins']), 'images': len(x['images'])} for x in got]
        if peek:   # 입력이 닫힌 뒤 — 받을 사람이 없을 수 있다. 보여 주기만 하고 읽음 · delivered 를 남기지 않는다
            lines = [f'새 문의 {len(rows)}건 (입력이 닫혀 읽음은 남기지 않음)']
            lines += [f'- {r["id"]} · {r["at"]} · {r["screen"] or "-"} · {r["kind"]} — {r["request"]}' for r in rows]
            return '\n'.join(lines), {'items': rows, 'timeout': False}
        stamp = time.strftime('%Y-%m-%d %H:%M:%S')
        try:
            wrote = records.mark_read(self.folder, ids, stamp, hold=True)
        except OSError:
            wrote = []
        marks = {i: stamp for i in wrote}
        # 저장하는 사이 취소가 왔다 — 이 watch 가 새로 남긴 읽음만 되돌리고 답 없이 (codex 1.0.39 게이트 2 · 3차). 응답 직전 검사는 handle 이 undo 로
        self._undo = lambda: records.unmark_read(self.folder, marks)
        if cancelled():
            self.undo()
            return None
        delivered.update(ids)
        self._undo = lambda: (delivered.difference_update(ids), records.unmark_read(self.folder, marks))
        self._keep = lambda: records.release_hold(self.folder, marks)
        lines = [f'새 문의 {len(rows)}건 (읽음으로 남김)']
        lines += [f'- {r["id"]} · {r["at"]} · {r["screen"] or "-"} · {r["kind"]} · 짚은 곳 {r["pins"]} · 사진 {r["images"]} — {r["request"]}' for r in rows]
        lines.append('하나씩 kokbar_get 으로 가져가 처리하고 kokbar_reply 로 답한 뒤 다시 kokbar_watch.')
        return '\n'.join(lines), {'items': rows, 'timeout': False}

    def undo(self):
        """마지막 watch 가 남긴 읽음 · delivered 를 되돌린다(취소된 watch). 한 번만"""
        fn, self._undo = getattr(self, '_undo', None), None
        if fn:
            try:
                fn()
            except OSError:
                pass

    def reply(self, ask_id, kind, text, need=False, src='', images=None):
        ask_id = str(ask_id or '').strip()
        if src:
            raise ToolError(f'--also 기록({src})은 읽기만 한다 — 답은 그 기록의 세션이 남긴다')
        if not ask_id:
            raise ToolError('id 가 없다')
        if any(x['id'] == ask_id for _, adir, _ in self.also for x in records.read_asks(adir)) \
                and not any(x['id'] == ask_id for x in records.read_asks(self.folder)):
            raise ToolError(f'{ask_id} 는 --also 기록의 문의다 — 읽기만 한다')
        if not any(x['id'] == ask_id for x in records.read_asks(self.folder)):
            raise ToolError(f'asks.md 에 그 문의 id 가 없다: {ask_id}')
        if kind not in records.SAY_KINDS:
            raise ToolError('kind 는 진행 · 완료 · 질문 · 안 함')
        if not str(text or '').strip():
            raise ToolError('text 가 비었다')
        specs = []
        for x in ([] if images is None else images if isinstance(images, list) else [images]):
            if isinstance(x, str):
                specs.append(x)
            elif isinstance(x, dict) and isinstance(x.get('path'), str):
                specs.append((x['tag'] + '=' if x.get('tag') in ('전', '후') else '') + x['path'])
            else:
                raise ToolError('images 는 파일 경로 목록 (또는 {path, tag: 전|후})')
        try:
            r = say_mod.say(text, ask=ask_id, kind=kind, asks_dir=self.folder,
                            notes=os.path.join(self.folder, 'notes.jsonl'), need=bool(need), images=specs)
        except say_mod.SayError as e:
            raise ToolError(str(e))
        try:
            records.mark_read(self.folder, [ask_id])
        except OSError:
            pass
        lines = [f'남김 {r["row"]["ts"] if r["row"] else "-"} {kind} {ask_id}' + (' · 확인 필요' if need or kind == '질문' else '')]
        if kind in ('완료', '안 함'):
            lines.append('asks.md 에 [x] + 결과 줄' if r['marked'] else '경고: asks.md 결과 줄을 못 남겼다')
        if r['row'] and r['row'].get('images'):
            lines.append('사진 ' + ' · '.join((i.get('tag', '') + ' ' if i.get('tag') else '') + i['name'] for i in r['row']['images']))
        if kind == '질문':   # 사진과 따로 — 질문 + 사진이어도 안내 줄 (claude 1.0.39 게이트 1차 5)
            lines.append('asks.md 에 결과 줄 (답을 기다림)' if r['marked'] else '경고: asks.md 결과 줄을 못 남겼다')
        if kind == '진행' and not need and records.asks_back(text):
            lines.append('경고: 「진행」 인데 되묻는 말로 끝난다 — 사용자 결정을 기다리면 need=true (또는 kind=질문) 로 다시 남긴다. 막대의 「확인 필요」 에 뜬다')
        return '\n'.join(lines), {'row': r['row'], 'marked': r['marked']}

    # ── JSON-RPC ──
    def call(self, name, args, cancelled=lambda: False, peek=False):
        args = args if isinstance(args, dict) else {}
        if name == 'kokbar_pending':
            return self.pending(args.get('limit') or 20, bool(args.get('unread_only')))
        if name == 'kokbar_get':
            return self.get(args.get('id'), args.get('src') or '')
        if name == 'kokbar_reply':
            return self.reply(args.get('id'), args.get('kind') or '', args.get('text') or '', bool(args.get('need')), args.get('src') or '', args.get('images'))
        if name == 'kokbar_watch':
            return self.watch(args.get('timeout_s'), args.get('window_ms'), args.get('source') or '', cancelled=cancelled, peek=peek)
        raise ToolError(f'모르는 도구: {name}')

    def handle(self, msg, cancelled=lambda mid: False, closed=lambda: False):
        """요청 하나 → 응답 dict (알림 · 취소된 요청이면 None). cancelled(id) — 그 요청이 notifications/cancelled 로 취소됐나"""
        if not isinstance(msg, dict):
            return _err(None, -32600, 'Invalid Request')
        mid, method, params = msg.get('id'), msg.get('method'), msg.get('params') or {}
        if 'id' not in msg:            # 알림 — notifications/initialized 등
            return None
        if method == 'initialize':
            pv = params.get('protocolVersion') if isinstance(params, dict) else None
            return _ok(mid, {'protocolVersion': pv or PROTOCOL_DEFAULT, 'capabilities': {'tools': {'listChanged': False}},
                             'serverInfo': {'name': 'kokbar', 'version': __version__},
                             'instructions': '콕바 로컬 화면 문의. kokbar_watch 로 기다리거나 kokbar_pending 으로 보고, kokbar_get 으로 가져가고, ' + HINT})
        if method == 'ping':
            return _ok(mid, {})
        if method == 'tools/list':
            return _ok(mid, {'tools': TOOLS})
        if method == 'tools/call':
            if cancelled(mid):   # 차례가 오기 전에 취소됐다 — 돌지 않고 답도 없다(MCP 취소 규칙)
                return None
            # 기다리는 도구(watch)는 stdin 이 닫혀도(클라이언트 종료) 바로 끝낸다 — 그 뒤 온 문의를 읽음으로 남기지 않게 (claude 1.0.39 게이트 2차).
            #   다른 도구는 닫힌 뒤에도 답한다(echo … | kokbar mcp)
            #   이미 닫힌 뒤 차례가 온 watch(printf … | kokbar mcp)는 기다리지 않고 지금 것만 바로 답한다 — 읽음은 남기지 않는다 (사내 LLM 1.0.39 게이트 3차)
            peek = closed()
            stop = (lambda: cancelled(mid)) if peek else (lambda: cancelled(mid) or closed())
            self._undo = self._keep = None
            try:
                got = self.call(params.get('name'), params.get('arguments'), stop, peek)
                if got is None:   # 도는 중에 취소 — 답하지 않는다
                    return None
                if stop() and self._undo:   # 응답 직전에 취소 · 닫힘 — 남긴 읽음을 되돌리고 답하지 않는다
                    self.undo()
                    return None
                if self._keep:
                    try:
                        self._keep()
                    except OSError:
                        pass
                self._undo = self._keep = None
                text, data = got
            except ToolError as e:
                return _ok(mid, {'content': [{'type': 'text', 'text': str(e)}], 'isError': True})
            except Exception as e:   # noqa: BLE001 — 도구 실패를 서버 죽음으로 만들지 않는다
                return _ok(mid, {'content': [{'type': 'text', 'text': f'실패: {e.__class__.__name__}: {e}'}], 'isError': True})
            return _ok(mid, {'content': [{'type': 'text', 'text': text}], 'structuredContent': data})
        return _err(mid, -32601, f'Method not found: {method}')


def _ok(mid, result):
    return {'jsonrpc': '2.0', 'id': mid, 'result': result}


def _err(mid, code, message):
    return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': code, 'message': message}}


def serve(folder, also=(), stdin=None, stdout=None):
    for s in (sys.stdin, sys.stdout):
        try:
            s.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    srv = Server(folder, also)
    # stdin 은 따로 읽는다 (claude 1.0.39 게이트 1차) — kokbar_watch 가 기다리는 동안에도 notifications/cancelled 를 바로 본다.
    #   요청은 전처럼 한 번에 하나씩 차례로 처리한다. 취소 표는 id 로 — 처리 전에 취소된 요청은 돌지 않는다
    canceled, lock, inbox, END, closed = set(), threading.Lock(), queue.Queue(), object(), threading.Event()

    def take(m):
        if isinstance(m, dict) and m.get('method') == 'notifications/cancelled' and 'id' not in m:
            rid = (m.get('params') or {}).get('requestId') if isinstance(m.get('params'), dict) else None
            if isinstance(rid, (str, int)) and not isinstance(rid, bool):
                with lock:
                    canceled.add(rid)

    def reader():
        try:
            for line in stdin:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    inbox.put(('bad', None))
                    continue
                for m in (msg if isinstance(msg, list) else [msg]):
                    take(m)
                inbox.put(('msg', msg))
        finally:
            closed.set()   # 돌던 watch 가 보고 끝낸다
            inbox.put((END, None))

    def is_canceled(mid):
        with lock:
            return isinstance(mid, (str, int)) and not isinstance(mid, bool) and mid in canceled

    threading.Thread(target=reader, name='kokbar-mcp-stdin', daemon=True).start()
    while True:
        kind, msg = inbox.get()
        if kind is END:
            break
        if kind == 'bad':
            out = _err(None, -32700, 'Parse error')
        elif isinstance(msg, list):   # 묶음
            out = [r for r in (srv.handle(m, is_canceled, closed.is_set) for m in msg) if r is not None] or None
        else:
            out = srv.handle(msg, is_canceled, closed.is_set)
        if out is not None:
            stdout.write(json.dumps(out, ensure_ascii=False) + '\n')
            stdout.flush()
    return 0
