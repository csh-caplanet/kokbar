# Next.js

**Where:** `app/layout.tsx` (App Router) — or `pages/_document.tsx` for Pages Router

```tsx
import Script from "next/script";
// inside <body>, after {children}
{process.env.NEXT_PUBLIC_KOKJIP === "1" && (
  <Script src="https://feedback.example.com/kokjip.js" strategy="afterInteractive"
    data-endpoint="https://feedback.example.com" data-key="pk_demo_change_me" data-project="my-site" data-lang="ko" data-mode="fix" />
)}
```

Same with your values:

```sh
"$KOKJIP" snippet next --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Set NEXT_PUBLIC_KOKJIP=1 when building, then rebuild and redeploy — NEXT_PUBLIC_* values are baked in at build time; changing them on the running server does nothing.

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Delete the <Script>; unset NEXT_PUBLIC_KOKJIP.
