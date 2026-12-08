# Nuxt

**Where:** `nuxt.config.ts` → `app.head.script` (or a `plugins/kokjip.client.ts`)

```ts
export default defineNuxtConfig({
  app: { head: { script: process.env.NUXT_PUBLIC_KOKJIP === "1" ? [{
    src: "https://feedback.example.com/kokjip.js", defer: true,
    "data-endpoint": "https://feedback.example.com", "data-key": "pk_demo_change_me", "data-project": "my-site", "data-lang": "ko", "data-mode": "fix",
  }] : [] } },
})
```

Same with your values:

```sh
"$KOKJIP" snippet nuxt --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Set NUXT_PUBLIC_KOKJIP=1 when running the build (nuxt.config.ts is read at build time), then rebuild and redeploy.

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Remove the script entry.
