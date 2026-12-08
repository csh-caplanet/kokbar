---
description: Start the kokbar receiver for this project and watch for new asks
argument-hint: "[app-origin, e.g. http://localhost:3000] [port, default 8790]"
---

Start a kokbar receiver for the current project and keep watching it.

Arguments: `$ARGUMENTS` — first the app origin(s) the bar runs on (scheme + host + port), then an optional port. If no origin is given, look at the project (package.json dev script, vite/next config, Procfile, README) to guess the dev server origin, and say which one you picked.

0. If the app has no kokbar block yet (`kokbar doctor --app .`), follow `AGENTS.md` (`kokbar init`) first.
1. Pick the command: `kokbar` if it is on PATH, otherwise `"${CLAUDE_PLUGIN_ROOT}/bin/kokbar"` (needs `python3`).
2. Run it **in the background** (Bash `run_in_background: true`), from the project root:
   ```
   <kokbar> serve <port> --mode continuous --allow-origin <origin> --dir ./.kokbar --project <folder name> --version 1.0.17
   ```
   Add both `http://localhost:<p>` and `http://127.0.0.1:<p>` as `--allow-origin` when the app is opened either way.
3. Wait for the `READY` line. If the port is busy, stop and tell the user — do not pick another port silently.
4. Make sure `.kokbar/` is in `.gitignore` (add it if missing — ask before touching other files).
5. Tell the user, in two short lines, how to show the bar:
   - script tag for the app's dev layout: `<script src="http://127.0.0.1:<port>/kokbar.js" data-enabled="true" data-project="<name>" defer></script>` (`<kokbar> snippet react|next --port <port> --project <name>` prints framework versions), **or**
   - the kokbar Chrome extension: switch it on for the app's origin.
6. Watch the background output with the Monitor tool for lines starting with `ASK `. For each one, handle it with the `kokbar` skill.
