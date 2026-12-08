# SvelteKit

**Where:** `src/routes/+layout.svelte`

```svelte
<script>
  import { env } from '$env/dynamic/public';
</script>

<svelte:head>
  {#if env.PUBLIC_KOKJIP === '1'}
    <script src="https://feedback.example.com/kokjip.js" data-endpoint="https://feedback.example.com" data-key="pk_demo_change_me" data-project="my-site" data-lang="ko" data-mode="fix" defer></script>
  {/if}
</svelte:head>

<slot />
```

Same with your values:

```sh
"$KOKJIP" snippet sveltekit --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko
```

**Turn on:** Set PUBLIC_KOKJIP=1 in the server environment and restart — $env/dynamic/public is read at run time, no rebuild needed (adapter-static: it is fixed at build time, so rebuild).

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` to `img-src` (needed by "Capture page"). See AGENTS.md step 4.

**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.
If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` means the page address is not in `origins`.

**Undo:** Remove the <svelte:head> block and the import.
