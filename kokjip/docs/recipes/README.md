# Recipes — where the widget line goes

Made by `python3 -m kokjip.snippets docs/recipes` from `kokjip/snippets.py`; `"$KOKJIP" snippet <stack>` prints the same with your values (`KOKJIP` = the full path to `bin/kokjip`, see AGENTS.md).
kokjip is for staging / production, so the guard is an on/off flag, not "development only".
**Read the "Turn on" line:** in Next, Vite (React / Vue), Nuxt, Astro and Angular the flag is fixed at build time — changing it needs a rebuild and redeploy.

**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.

| Stack | File | Flag read at |
|---|---|---|
| [Plain HTML](html.md) | Every page that should have the button, just before `</body>` — only in the staging copy if production must not have it | no flag — remove the line |
| [React (Vite)](react.md) | `src/main.tsx` (TypeScript) or `src/main.jsx` (JavaScript) — Vite entry, after the app mounts | build time (rebuild to change) |
| [Next.js](next.md) | `app/layout.tsx` (App Router) — or `pages/_document.tsx` for Pages Router | build time (rebuild to change) |
| [Vue (Vite)](vue.md) | `src/main.ts` | build time (rebuild to change) |
| [Nuxt](nuxt.md) | `nuxt.config.ts` → `app.head.script` (or a `plugins/kokjip.client.ts`) | build time (rebuild to change) |
| [SvelteKit](sveltekit.md) | `src/routes/+layout.svelte` | run time (adapter-static: build time) |
| [Astro](astro.md) | the shared layout, e.g. `src/layouts/Layout.astro`, before `</body>` | build time (rebuild to change) |
| [Angular](angular.md) | `src/main.ts`, after `bootstrapApplication(...)` | build time (rebuild to change) |
| [Remix / React Router 7](remix.md) | `app/root.tsx`, inside `<body>` after `<Scripts />` | run time (restart to change) |
| [Laravel](laravel.md) | `resources/views/layouts/app.blade.php`, before `</body>` | run time (restart to change) |
| [Django](django.md) | `templates/base.html`, before `</body>` | run time (restart to change) |
| [Rails](rails.md) | `app/views/layouts/application.html.erb`, before `</body>` | run time (restart to change) |
| [Express](express.md) | your layout template (EJS / Pug / Handlebars) before `</body>` | run time (restart to change) |
| [Flask](flask.md) | `templates/base.html` (Jinja), before `</body>` | run time (restart to change) |
| [WordPress](wordpress.md) | a mu-plugin `wp-content/mu-plugins/kokjip.php` | run time (restart to change) |
| [Spring (Thymeleaf)](spring.md) | the shared Thymeleaf fragment / layout, before `</body>` | run time (restart to change) |
| [ASP.NET Core](aspnet.md) | `Pages/Shared/_Layout.cshtml` (or `Views/Shared/_Layout.cshtml`), before `</body>` | run time (restart to change) |
| [Go (html/template)](go.md) | your base `html/template`, before `</body>` | run time (restart to change) |
| [PHP](php.md) | the shared footer include, before `</body>` | run time (restart to change) |
