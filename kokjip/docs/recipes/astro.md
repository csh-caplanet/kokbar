# Astro

**Where:** the shared layout, e.g. `src/layouts/Layout.astro`, before `</body>`

```astro
{import.meta.env.PUBLIC_KOKJIP === "1" && (
  <script is:inline src="https://feedback.example.com/kokjip.js" data-endpoint="https://feedback.example.com" data-key="pk_demo_change_me" data-project="my-site" data-lang="ko" data-mode="fix" defer></script>
)}
```

Same with your values:

```sh
"$KOKJIP" snippet astro --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Set PUBLIC_KOKJIP=1 when building, then rebuild and redeploy — import.meta.env is replaced at build time, also in SSR.

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Remove the block.
