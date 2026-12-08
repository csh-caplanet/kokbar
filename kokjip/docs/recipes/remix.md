# Remix / React Router 7

**Where:** `app/root.tsx`, inside `<body>` after `<Scripts />`

**Before (once):** Return `ENV: { KOKJIP: process.env.KOKJIP }` from the root loader (see the comment in the snippet).

```tsx
// in the root loader:  return json({ ENV: { KOKJIP: process.env.KOKJIP } });
// in the component:    const { ENV } = useLoaderData<typeof loader>();
{ENV.KOKJIP === "1" && (
  <script src="https://feedback.example.com/kokjip.js" data-endpoint="https://feedback.example.com" data-key="pk_demo_change_me" data-project="my-site" data-lang="ko" data-mode="fix" defer />
)}
```

Same with your values:

```sh
"$KOKJIP" snippet remix --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Set KOKJIP=1 in the server environment and restart (the root loader reads it at run time).

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Remove the block and the KOKJIP entry from the root loader.
