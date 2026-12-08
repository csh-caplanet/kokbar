"""Where the one <script> line goes, per stack. `kokjip snippet <stack>` prints it; docs/recipes/ is made from this.

kokjip runs on staging / production (the opposite of kokbar), so the guard is an env flag
(KOKJIP_ENABLED or the framework's equivalent), not "development only".
"""

TAG = ('<script src="{endpoint}/kokjip.js" data-endpoint="{endpoint}" data-key="{key}" '
       'data-project="{project}" data-lang="{lang}" data-mode="{mode}" defer></script>')

STACKS = {
    'html': ('Every page that should have the button, just before `</body>` — only in the staging copy if production must not have it',
             'html', '{tag}', 'Remove the line and redeploy.'),
    'react': ('`src/main.tsx` (TypeScript) or `src/main.jsx` (JavaScript) — Vite entry, after the app mounts', 'tsx', '''if (import.meta.env.VITE_KOKJIP === "1") {{
  const s = document.createElement("script");
  s.src = "{endpoint}/kokjip.js"; s.defer = true;
  Object.assign(s.dataset, {{ endpoint: "{endpoint}", key: "{key}", project: "{project}", lang: "{lang}", mode: "{mode}" }});
  document.body.appendChild(s);
}}''', 'Delete the block; unset VITE_KOKJIP.'),
    'next': ('`app/layout.tsx` (App Router) — or `pages/_document.tsx` for Pages Router', 'tsx', '''import Script from "next/script";
// inside <body>, after {{children}}
{{process.env.NEXT_PUBLIC_KOKJIP === "1" && (
  <Script src="{endpoint}/kokjip.js" strategy="afterInteractive"
    data-endpoint="{endpoint}" data-key="{key}" data-project="{project}" data-lang="{lang}" data-mode="{mode}" />
)}}''', 'Delete the <Script>; unset NEXT_PUBLIC_KOKJIP.'),
    'vue': ('`src/main.ts`', 'ts', '''if (import.meta.env.VITE_KOKJIP === "1") {{
  const s = document.createElement("script");
  s.src = "{endpoint}/kokjip.js"; s.defer = true;
  Object.assign(s.dataset, {{ endpoint: "{endpoint}", key: "{key}", project: "{project}", lang: "{lang}", mode: "{mode}" }});
  document.body.appendChild(s);
}}''', 'Delete the block.'),
    'nuxt': ('`nuxt.config.ts` → `app.head.script` (or a `plugins/kokjip.client.ts`)', 'ts', '''export default defineNuxtConfig({{
  app: {{ head: {{ script: process.env.NUXT_PUBLIC_KOKJIP === "1" ? [{{
    src: "{endpoint}/kokjip.js", defer: true,
    "data-endpoint": "{endpoint}", "data-key": "{key}", "data-project": "{project}", "data-lang": "{lang}", "data-mode": "{mode}",
  }}] : [] }} }},
}})''', 'Remove the script entry.'),
    'sveltekit': ('`src/routes/+layout.svelte`', 'svelte', '''<script>
  import {{ env }} from '$env/dynamic/public';
</script>

<svelte:head>
  {{#if env.PUBLIC_KOKJIP === '1'}}
    {tag}
  {{/if}}
</svelte:head>

<slot />''', 'Remove the <svelte:head> block and the import.'),
    'astro': ('the shared layout, e.g. `src/layouts/Layout.astro`, before `</body>`', 'astro', '''{{import.meta.env.PUBLIC_KOKJIP === "1" && (
  <script is:inline src="{endpoint}/kokjip.js" data-endpoint="{endpoint}" data-key="{key}" data-project="{project}" data-lang="{lang}" data-mode="{mode}" defer></script>
)}}''', 'Remove the block.'),
    'angular': ('`src/main.ts`, after `bootstrapApplication(...)`', 'ts', '''import {{ environment }} from './environments/environment';

if ((environment as any).kokjip) {{
  const s = document.createElement('script');
  s.src = '{endpoint}/kokjip.js'; s.defer = true;
  Object.assign(s.dataset, {{ endpoint: '{endpoint}', key: '{key}', project: '{project}', lang: '{lang}', mode: '{mode}' }});
  document.body.appendChild(s);
}}''', 'Delete the block and the `kokjip` key from the environment files.'),
    'remix': ('`app/root.tsx`, inside `<body>` after `<Scripts />`', 'tsx', '''// in the root loader:  return json({{ ENV: {{ KOKJIP: process.env.KOKJIP }} }});
// in the component:    const {{ ENV }} = useLoaderData<typeof loader>();
{{ENV.KOKJIP === "1" && (
  <script src="{endpoint}/kokjip.js" data-endpoint="{endpoint}" data-key="{key}" data-project="{project}" data-lang="{lang}" data-mode="{mode}" defer />
)}}''', 'Remove the block and the KOKJIP entry from the root loader.'),
    'laravel': ('`resources/views/layouts/app.blade.php`, before `</body>`', 'blade', '''@if (config('services.kokjip.enabled'))
{tag}
@endif''', "Remove the block and the 'kokjip' entry in config/services.php."),
    'django': ('`templates/base.html`, before `</body>`', 'django', '''{{% if KOKJIP_ENABLED %}}
{tag}
{{% endif %}}''', 'Remove the block, the context processor and the KOKJIP_ENABLED setting.'),
    'rails': ('`app/views/layouts/application.html.erb`, before `</body>`', 'erb', '''<% if ENV["KOKJIP_ENABLED"] == "1" %>
{tag}
<% end %>''', 'Remove the block.'),
    'express': ('your layout template (EJS / Pug / Handlebars) before `</body>`', 'ejs', '''<% if (process.env.KOKJIP_ENABLED === "1") {{ %>
{tag}
<% }} %>''', 'Remove the block.'),
    'flask': ('`templates/base.html` (Jinja), before `</body>`', 'jinja', '''{{% if config.KOKJIP_ENABLED %}}
{tag}
{{% endif %}}''', 'Remove the block.'),
    'wordpress': ('a mu-plugin `wp-content/mu-plugins/kokjip.php`', 'php', '''<?php
add_action('wp_footer', function () {{
  if (getenv('KOKJIP_ENABLED') !== '1') return;
  echo '{tag}';
}});''', 'Delete the mu-plugin file.'),
    'spring': ('the shared Thymeleaf fragment / layout, before `</body>`', 'html', '''<th:block th:if="${{@environment.getProperty('kokjip.enabled') == 'true'}}">
{tag}
</th:block>''', 'Remove the block.'),
    'aspnet': ('`Pages/Shared/_Layout.cshtml` (or `Views/Shared/_Layout.cshtml`), before `</body>`', 'cshtml', '''@inject Microsoft.Extensions.Configuration.IConfiguration Configuration
@if (Configuration["Kokjip:Enabled"] == "true")
{{
{tag}
}}''', 'Remove the block and the @inject line.'),
    'go': ('your base `html/template`, before `</body>`', 'gotmpl', '''{{{{ if .KokjipEnabled }}}}
{tag}
{{{{ end }}}}''', 'Remove the block.'),
    'php': ('the shared footer include, before `</body>`', 'php', '''<?php if (getenv('KOKJIP_ENABLED') === '1'): ?>
{tag}
<?php endif; ?>''', 'Remove the block.'),
}

# How the switch really works per stack. Build-time flags need a rebuild; run-time flags a restart.
ON = {
    'html': 'There is no switch in plain HTML: the button is live wherever this file is served. Turn off = remove the line and redeploy.',
    'react': 'Set VITE_KOKJIP=1 when building (e.g. `.env.staging` or the CI build env), then rebuild and redeploy — Vite bakes it into the bundle at build time; changing it on the server does nothing.',
    'next': 'Set NEXT_PUBLIC_KOKJIP=1 when building, then rebuild and redeploy — NEXT_PUBLIC_* values are baked in at build time; changing them on the running server does nothing.',
    'vue': 'Set VITE_KOKJIP=1 when building, then rebuild and redeploy — Vite bakes it in at build time.',
    'nuxt': 'Set NUXT_PUBLIC_KOKJIP=1 when running the build (nuxt.config.ts is read at build time), then rebuild and redeploy.',
    'sveltekit': 'Set PUBLIC_KOKJIP=1 in the server environment and restart — $env/dynamic/public is read at run time, no rebuild needed (adapter-static: it is fixed at build time, so rebuild).',
    'astro': 'Set PUBLIC_KOKJIP=1 when building, then rebuild and redeploy — import.meta.env is replaced at build time, also in SSR.',
    'angular': 'Add `kokjip: true` to the staging environment file (src/environments/environment.staging.ts via angular.json fileReplacements), then rebuild — Angular environments are build time.',
    'remix': 'Set KOKJIP=1 in the server environment and restart (the root loader reads it at run time).',
    'laravel': "Set KOKJIP_ENABLED=true in .env, then `php artisan config:clear` (or config:cache again) — cached config ignores .env changes.",
    'django': 'Set KOKJIP_ENABLED=1 in the server environment and restart the app server.',
    'rails': 'Set KOKJIP_ENABLED=1 in the server environment and restart (Puma / Passenger).',
    'express': 'Set KOKJIP_ENABLED=1 in the server environment and restart the Node process.',
    'flask': 'Set KOKJIP_ENABLED=1 in the server environment and restart the app.',
    'wordpress': 'Set KOKJIP_ENABLED=1 in the PHP environment (php-fpm pool `env[KOKJIP_ENABLED] = 1`, or SetEnv in Apache) and reload php-fpm / Apache.',
    'spring': 'Set KOKJIP_ENABLED=true (or kokjip.enabled=true in application-staging.properties) and restart.',
    'aspnet': 'Set the environment variable Kokjip__Enabled=true (or "Kokjip": {"Enabled": "true"} in appsettings.Staging.json) and restart.',
    'go': 'Set KOKJIP_ENABLED=1 in the server environment and restart the binary.',
    'php': 'Set KOKJIP_ENABLED=1 in the PHP environment (php-fpm `env[KOKJIP_ENABLED] = 1`; php-fpm clears env by default) and reload php-fpm.',
}

# One-time setup the guard depends on (not part of the snippet itself)
PREP = {
    'laravel': "Add to config/services.php: `'kokjip' => ['enabled' => env('KOKJIP_ENABLED', false)],`",
    'django': "Add a context processor, e.g. `def kokjip(request): return {'KOKJIP_ENABLED': settings.KOKJIP_ENABLED}` with "
              "`KOKJIP_ENABLED = os.environ.get('KOKJIP_ENABLED') == '1'` in settings, and list it in TEMPLATES OPTIONS context_processors.",
    'flask': "In the app factory: `app.config['KOKJIP_ENABLED'] = os.environ.get('KOKJIP_ENABLED') == '1'`.",
    'remix': 'Return `ENV: { KOKJIP: process.env.KOKJIP }` from the root loader (see the comment in the snippet).',
    'go': 'Pass `KokjipEnabled: os.Getenv("KOKJIP_ENABLED") == "1"` in the data you give the base template.',
    'angular': 'Add `kokjip: false` to src/environments/environment.ts and `kokjip: true` to the staging one.',
    'spring': 'Spring maps KOKJIP_ENABLED to kokjip.enabled automatically (relaxed binding); nothing else to add.',
}

ALIASES = {'vite': 'react', 'nextjs': 'next', 'svelte': 'sveltekit', 'django-templates': 'django', 'jinja': 'flask',
           'asp.net': 'aspnet', 'dotnet': 'aspnet', 'node': 'express', 'wp': 'wordpress', 'golang': 'go', 'rr7': 'remix'}


def render(stack, endpoint='https://feedback.example.com', key='pk_demo_change_me', project='my-site', lang='ko', mode='fix'):
    stack = ALIASES.get(stack.lower(), stack.lower())
    if stack not in STACKS:
        raise KeyError(stack)
    where, code_lang, tmpl, undo = STACKS[stack]
    tag = TAG.format(endpoint=endpoint, key=key, project=project, lang=lang, mode=mode)
    code = tmpl.format(tag=tag, endpoint=endpoint, key=key, project=project, lang=lang, mode=mode)
    return stack, where, code_lang, code, undo


# ---------------------------------------------------------------- docs/recipes (the only generator)
NAMES = {'html': 'Plain HTML', 'react': 'React (Vite)', 'next': 'Next.js', 'vue': 'Vue (Vite)', 'nuxt': 'Nuxt',
         'sveltekit': 'SvelteKit', 'astro': 'Astro', 'angular': 'Angular', 'remix': 'Remix / React Router 7',
         'laravel': 'Laravel', 'django': 'Django', 'rails': 'Rails', 'express': 'Express', 'flask': 'Flask',
         'wordpress': 'WordPress', 'spring': 'Spring (Thymeleaf)', 'aspnet': 'ASP.NET Core', 'go': 'Go (html/template)', 'php': 'PHP'}
READ_AT = {'html': 'no flag — remove the line', 'sveltekit': 'run time (adapter-static: build time)',
           **{k: 'build time (rebuild to change)' for k in ('react', 'next', 'vue', 'nuxt', 'astro', 'angular')}}
NO_FILTER = ('**Do not filter by page address in the site** (no `if (location.host === …)` loader, no list of allowed hosts in the page). '
             'Which sites may send is checked by the relay (`origins` in `kokjip.toml`); the page only decides on/off with the flag above.')


def recipe_doc(k):
    stack, where, lang, code, undo = render(k)
    prep = PREP.get(k)
    out = [f'# {NAMES[k]}', '', f'**Where:** {where}', '']
    if prep:
        out += [f'**Before (once):** {prep}', '']
    out += [f'```{lang}', code, '```', '', 'Same with your values:', '', '```sh',
            f'"$KOKJIP" snippet {k} --endpoint https://feedback.example.com --key pk_... --project my-site --lang ko', '```', '',
            f'**Turn on:** {ON[k]}', '', NO_FILTER, '',
            '**Content-Security-Policy:** if the site sends one, add the relay to `script-src` and `connect-src`, and `data: blob:` '
            'to `img-src` (needed by "Capture page"). See AGENTS.md step 4.', '',
            '**Check:** open the page → the button is at the bottom right → pick something → Send → a ticket `KJ-…` appears.',
            'If the button does not show, open the browser console: a CSP error means step 4 above; a 403 on `/api/reports` '
            'means the page address is not in `origins`.', '', f'**Undo:** {undo}', '']
    return '\n'.join(out)


def recipe_docs():
    """{file name: text} for docs/recipes/. `python3 -m kokjip.snippets docs/recipes` writes them."""
    docs = {f'{k}.md': recipe_doc(k) for k in STACKS}
    idx = ['# Recipes — where the widget line goes', '',
           'Made by `python3 -m kokjip.snippets docs/recipes` from `kokjip/snippets.py`; '
           '`"$KOKJIP" snippet <stack>` prints the same with your values (`KOKJIP` = the full path to `bin/kokjip`, see AGENTS.md).',
           'kokjip is for staging / production, so the guard is an on/off flag, not "development only".',
           '**Read the "Turn on" line:** in Next, Vite (React / Vue), Nuxt, Astro and Angular the flag is fixed at build time — '
           'changing it needs a rebuild and redeploy.', '', NO_FILTER, '',
           '| Stack | File | Flag read at |', '|---|---|---|']
    idx += [f'| [{NAMES[k]}]({k}.md) | {STACKS[k][0]} | {READ_AT.get(k, "run time (restart to change)")} |' for k in STACKS]
    docs['README.md'] = '\n'.join(idx) + '\n'
    return docs


if __name__ == '__main__':
    import os
    import sys
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'recipes')
    for name, text in recipe_docs().items():
        with open(os.path.join(folder, name), 'w') as f:
            f.write(text)
    print(f'wrote {len(STACKS) + 1} files to {folder}')
