"""옛 파일 → DB. `kb migrate --from <폴더> [--dry-run]`

읽는 것 (있는 것만): asks/asks.md 또는 asks.md · notes.jsonl · state.json · cancels.json · proposals.json · data.json(Atelier 카드 원천)
원본은 **읽기만** 한다. 실제로 넣을 때는 먼저 data/import/<날짜>/ 에 사본을 남긴다(원본은 그 자리에 그대로).
--dry-run 은 건수만 센다 — DB 도 사본도 건드리지 않는다. 여러 번 돌려도 같은 것은 두 번 들어가지 않는다.
"""
import datetime
import hashlib
import json
import re
import shutil
from pathlib import Path

from . import asks_md
from .store import parse_ts

YEAR = datetime.date.today().year


def _utc(s):
    """옛 로컬 시각 → UTC ISO. 연도가 없는 값('09-30 10:51', 옛 투표)은 올해로 본다. 못 읽으면 원문 그대로 둔다
    (지금 시각으로 채우면 다시 돌릴 때마다 값이 달라져 같은 것이 두 번 들어간다)."""
    s = str(s or '').strip()
    if not s:
        return ''
    if re.fullmatch(r'\d{2}-\d{2} \d{2}:\d{2}(:\d{2})?', s):
        s = f'{YEAR}-{s}'
    d = parse_ts(s)
    return d.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if d else s

SOURCES = {
    'asks': ['asks/asks.md', 'asks.md'],
    'notes': ['notes.jsonl'],
    'state': ['state.json'],
    'cancels': ['cancels.json'],
    'proposals': ['proposals.json'],
    'cards': ['data.json'],
}


def locate(src):
    src = Path(src).expanduser()
    found = {}
    for key, names in SOURCES.items():
        for n in names:
            p = src / n
            if p.is_file():
                found[key] = p
                break
    return found


def _read_json(p, default):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def _text_without_result(raw):
    """asks.md 본문에서 끝의 「결과:」(옛 「처리:」) 부터는 뗀다 — 결과는 따로 칸에 둔다."""
    lines = raw.split('\n')
    for i, ln in enumerate(lines):
        if ln.startswith(('결과:', '처리:')):
            return '\n'.join(lines[:i]).rstrip()
    return raw.rstrip()


def build_payload(found, board, kinds=None):
    payload = {'asks': [], 'replies': [], 'states': [], 'proposals': [], 'votes': [], 'cancels': []}
    if 'asks' in found:
        items = asks_md.parse_asks(found['asks'].read_text(encoding='utf-8'), kinds)
        seen = {}
        for it in items:
            aid = it['id']
            if aid in seen:   # 옛 항목(id 없음)이 같은 분에 둘 — 뒤에 번호를 붙인다
                seen[aid] += 1
                aid = f'{aid}-{seen[it["id"]]}'
            else:
                seen[aid] = 1
            payload['asks'].append({
                'id': aid, 'created_at': _utc(f'{it["date"]} {it["time"]}'), 'kind': it['kind'],
                'kind_guess': it['kind_guess'], 'status': 'done' if it['done'] else 'open',
                'text': _text_without_result(it['raw']), 'request': it['request'], 'url': it['url'],
                'screen': it['screen'], 'width': it['width'], 'selected': it['selected'], 'pins': it['pins'],
                'board': board, 'card_id': it['card'] or None, 'result': it['result'], 'source': 'import:asks.md',
                'images': [{'n': i + 1, 'path': p} for i, p in enumerate(it['images'])],
            })
    if 'notes' in found:
        for ln in found['notes'].read_text(encoding='utf-8').splitlines():
            if not ln.strip():
                continue
            try:
                n = json.loads(ln)
            except ValueError:
                continue
            rid = str(n.get('id') or hashlib.sha256(ln.encode()).hexdigest()[:16])
            payload['replies'].append({
                'id': rid, 'ts': _utc(n.get('ts')), 'ask_id': n.get('ask') or None, 'card_id': n.get('card') or None,
                'board': board, 'kind': n.get('kind') or '진행', 'actor': '세션', 'text': str(n.get('text') or ''),
            })
    if 'state' in found:
        for cid, st in _read_json(found['state'], {}).items():
            payload['states'].append({'board': board, 'card_id': cid, 'state': st.get('state', '새로'), 'by': st.get('by'),
                                      'at': _utc(st.get('at')), 'note': st.get('note') or ''})
    if 'cancels' in found:
        for aid, c in _read_json(found['cancels'], {}).items():
            payload['cancels'].append({'id': aid, 'at': _utc((c or {}).get('at')),
                                       'note': f'no={c.get("no")}' if isinstance(c, dict) and c.get('no') is not None else ''})
    if 'proposals' in found:
        for cid, p in _read_json(found['proposals'], {}).items():
            obj = {k: v for k, v in p.items() if k not in ('chosen', 'by', 'at', 'votes')}
            payload['proposals'].append({'board': board, 'card_id': cid, 'json': obj, 'chosen': p.get('chosen'),
                                         'by': p.get('by'), 'at': _utc(p.get('at'))})
            for v in p.get('votes') or []:
                payload['votes'].append({'board': board, 'card_id': cid, 'voter': str(v.get('who') or '?'),
                                         'pick': v.get('pick'), 'why': v.get('why') or '', 'at': _utc(v.get('at'))})
    return payload


def read_cards(p):
    """카드 원천 → 카드 목록 ({"cards":[…]} · […] · {id:{…}}). 못 읽으면 [] (옮기기를 막지 않는다 — serve 가 다시 읽는다)."""
    d = _read_json(p, None)
    if isinstance(d, dict) and isinstance(d.get('cards'), list):
        d = d['cards']
    elif isinstance(d, dict):
        d = [dict(v, id=k) for k, v in d.items() if isinstance(v, dict)]
    if not isinstance(d, list):
        return []
    return [dict(c, id=str(c['id'])) for c in d if isinstance(c, dict) and str(c.get('id') or '').strip()]


def count(payload, store=None):
    """건수표 — 원본 건수와 (store 를 주면) 이미 DB 에 있는 수."""
    a = payload['asks']
    out = {
        'asks': len(a), 'asks_done': sum(1 for x in a if x['status'] == 'done'),
        'asks_open': sum(1 for x in a if x['status'] == 'open'),
        'replies': len(payload['replies']), 'states': len(payload['states']), 'cancels': len(payload['cancels']),
        'proposals': len(payload['proposals']), 'proposals_chosen': sum(1 for p in payload['proposals'] if p['chosen']),
        'votes': len(payload['votes']),
    }
    if store is not None:
        ask_ids, rep_ids = store.known_ids('asks'), store.known_ids('replies')
        out['asks_already'] = sum(1 for x in a if x['id'] in ask_ids)
        out['replies_already'] = sum(1 for x in payload['replies'] if x['id'] in rep_ids)
    return out


def copy_sources(found, data_dir, when=None):
    when = when or datetime.datetime.now()
    dest = Path(data_dir) / 'import' / when.strftime('%Y-%m-%d')
    if dest.exists() and any(dest.iterdir()):
        dest = dest / when.strftime('%H%M%S')
    for key, p in found.items():
        rel = 'asks.md' if key == 'asks' else p.name
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest / rel)
    return dest


def run(store, cfg, src, dry_run=False, board=None, kinds=None):
    found = locate(src)
    board = board or cfg.section('atelier').get('board') or cfg.project or 'default'
    payload = build_payload(found, board, kinds)
    cards = read_cards(found['cards']) if 'cards' in found else []
    report = {'source': str(Path(src).expanduser()), 'files': {k: p.name for k, p in found.items()}, 'board': board,
              'counts': dict(count(payload, store), cards=len(cards)), 'dry_run': dry_run}
    if dry_run or not found:
        return report
    report['copy'] = str(copy_sources(found, cfg.data_dir))
    report['inserted'] = store.import_batch(payload, source=report['source'])
    if cards:
        report['inserted']['cards'] = store.upsert_cards(board, cards, title=board, source_path=str(found['cards']))[0]
    return report
