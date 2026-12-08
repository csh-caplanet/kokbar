# Flask

**Where:** `templates/base.html` (Jinja), before `</body>`

**Before (once):** In the app factory: `app.config['KOKJIP_ENABLED'] = os.environ.get('KOKJIP_ENABLED') == '1'`.

```jinja
{% if config.KOKJIP_ENABLED %}
<script src="https://feedback.example.com/kokjip.js" data-endpoint="https://feedback.example.com" data-key="pk_demo_change_me" data-project="my-site" data-lang="ko" data-mode="fix" defer></script>
{% endif %}
```

Same with your values:

```sh
"$KOKJIP" snippet flask --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Set KOKJIP_ENABLED=1 in the server environment and restart the app.

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Remove the block.
