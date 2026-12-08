# Angular

**Where:** `src/main.ts`, after `bootstrapApplication(...)`

**Before (once):** Add `kokjip: false` to src/environments/environment.ts and `kokjip: true` to the staging one.

```ts
import { environment } from './environments/environment';

if ((environment as any).kokjip) {
  const s = document.createElement('script');
  s.src = 'https://feedback.example.com/kokjip.js'; s.defer = true;
  Object.assign(s.dataset, { endpoint: 'https://feedback.example.com', key: 'pk_demo_change_me', project: 'my-site', lang: 'ko', mode: 'fix' });
  document.body.appendChild(s);
}
```

Same with your values:

```sh
"$KOKJIP" snippet angular --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Add `kokjip: true` to the staging environment file (src/environments/environment.staging.ts via angular.json fileReplacements), then rebuild — Angular environments are build time.

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Delete the block and the `kokjip` key from the environment files.
