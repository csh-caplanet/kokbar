"""The client's status page: /s/<ticket>?e=<expiry>&s=<signature> (R2-2, R2-3).

No login: the signed link is the key, so the page shows only what is safe to forward — the ticket, when it was sent,
the public status (four names, from Atelier) and the client's own replies. Not the report text, not the contact,
not who changed what. One form: 「아직 안 됨」 (reply + reopen) or a plain reply.
No script; CSP default-src 'none'.
"""
import html

from .render import PUBLIC_LABELS, public_label

T = {
    'ko': {'title': '문의', 'sent': '보낸 때', 'now': '지금 상태', 'history': '지난 상태', 'replies': '보낸 답글',
           'write': '답글', 'reopen': '아직 안 됨 — 다시 열기', 'reply': '답글만 보내기', 'pins': '화면에서 짚은 곳 보기',
           'hint': '고친 결과가 그대로면 「아직 안 됨」 을 눌러 주세요. 개인정보는 적지 마세요.', 'reopened': '다시 열기',
           'thanks': '보냈습니다.'},
    'en': {'title': 'Report', 'sent': 'Sent', 'now': 'Status', 'history': 'History', 'replies': 'Your replies',
           'write': 'Reply', 'reopen': 'Still broken — reopen', 'reply': 'Send reply only', 'pins': 'Show the pins on the page',
           'hint': 'If it is still not fixed, press "Still broken". Please do not write personal data.', 'reopened': 'reopened',
           'thanks': 'Sent.'},
}

CSS = """
:root{color-scheme:light dark;--bg:#fbfaf7;--fg:#1d1f24;--mut:#6b6f7a;--line:#e3e0d8;--acc:#9a7432}
@media (prefers-color-scheme:dark){:root{--bg:#14161b;--fg:#e6e3dc;--mut:#8b8f9a;--line:#2b2f3a;--acc:#c8a15a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 system-ui,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
main{max-width:640px;margin:0 auto;padding:32px 20px}h1{font-size:20px;margin:0 0 4px}small,.mut{color:var(--mut)}
.now{font-size:28px;font-weight:600;color:var(--acc);margin:8px 0 20px}ol,ul{padding-left:20px}
.steps{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 20px;padding:0;list-style:none}
.steps li{border:1px solid var(--line);border-radius:999px;padding:2px 10px;font-size:13px;color:var(--mut)}
.steps li.on{border-color:var(--acc);color:var(--fg)}
textarea{width:100%;min-height:96px;font:inherit;color:inherit;background:transparent;border:1px solid var(--line);border-radius:8px;padding:8px}
button{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid var(--line);background:transparent;color:inherit;cursor:pointer;margin:8px 8px 0 0}
button.main{border-color:var(--acc)}a{color:var(--acc)}section{border-top:1px solid var(--line);padding-top:12px;margin-top:20px}
.reply{white-space:pre-wrap;overflow-wrap:anywhere}
"""


def esc(v):
    return html.escape(str(v or ''), quote=True)


def page(report, history, replies, lang, e, sig, pins_href, sent=False):
    t = T.get(lang, T['ko'])
    rid = report['id']
    now = history[-1]['public'] if history else 'received'
    order = list(PUBLIC_LABELS)
    steps = ''.join(f'<li class="{"on" if k == now else ""}">{esc(public_label(k, lang))}</li>' for k in order)
    hist = ''.join(f'<li>{esc(public_label(h["public"], lang))} <small>{esc(h.get("at", ""))}</small></li>'
                   for h in reversed(history[-20:]))
    reps = ''.join(f'<li><div class="reply">{esc(r["text"])}</div><small>{esc(r.get("at", ""))}'
                   f'{" · " + esc(t["reopened"]) if r.get("reopen") else ""}</small></li>' for r in reversed(replies[-20:]))
    pins = f'<p><a href="{esc(pins_href)}" rel="noreferrer">{esc(t["pins"])}</a></p>' if pins_href else ''
    return f"""<!doctype html><html lang="{esc(lang)}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>{esc(t['title'])} {esc(rid)}</title><style>{CSS}</style></head><body><main>
<h1>{esc(t['title'])} {esc(rid)}</h1><small>{esc(t['sent'])} {esc(report.get('at', ''))}</small>
<div class="mut" style="margin-top:16px">{esc(t['now'])}</div><div class="now">{esc(public_label(now, lang))}</div>
<ul class="steps">{steps}</ul>{pins}
{f'<p role="status">{esc(t["thanks"])}</p>' if sent else ''}
<section><form method="post" action="/s/{esc(rid)}/reply?e={esc(e)}&amp;s={esc(sig)}">
<input type="hidden" name="e" value="{esc(e)}"><input type="hidden" name="s" value="{esc(sig)}">
<label for="text">{esc(t['write'])}</label><textarea id="text" name="text" maxlength="2000" required></textarea>
<small>{esc(t['hint'])}</small><br>
<button class="main" name="reopen" value="1">{esc(t['reopen'])}</button><button name="reopen" value="">{esc(t['reply'])}</button>
</form></section>
{f'<section><h2 style="font-size:15px">{esc(t["replies"])}</h2><ul>{reps}</ul></section>' if reps else ''}
{f'<section><h2 style="font-size:15px">{esc(t["history"])}</h2><ol>{hist}</ol></section>' if hist else ''}
</main></body></html>"""
