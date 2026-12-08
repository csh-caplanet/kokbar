# GitHub issues

One issue per report: title `[kokjip] Change request: <first line>`, then Summary → Where → Pins → Steps → Images →
Browser → Client text (untrusted) → Machine JSON in `<details>`. Made so a coding agent can fix from it — and so a
visitor cannot start one: see [ai-fix.md](../ai-fix.md).

```toml
[destinations.github]
type = "github"
repo = "owner/name"
token_env = "KOKJIP_GITHUB_TOKEN"
labels = ["kokjip"]
mode_labels = { fix = "bug", question = "question" }   # optional, added by mode
images = "link"            # "link" | "commit" | "none"   ("upload" = old name, still works)
# branch = "kokjip-assets"        # for images = "commit" (made once from the default branch)
# upload_path = "reports/{id}/"   # for images = "commit"; "upload" keeps ".kokjip/{id}/" (letters, digits, - _ . / {id}; no "..")
# images_repo = "owner/pictures"  # for images = "commit": put the pictures in this repo instead (recommended)
# assign_copilot = false          # see ai-fix.md — skips the person in between
# base_branch = "main"            # for assign_copilot
# assignees = ["someone"]
# include_contact = false         # client name/email stay out of the issue (repos can be public)
# api_url = "https://api.github.com"   # GitHub Enterprise: https://<host>/api/v3
# lang = "ko"                     # "ko" | "en" for headings
```

## Pictures

| `images` | How | Needs |
|---|---|---|
| `link` (default) | `![](https://<public_url>/i/…?e=<expiry>&s=<signature>)` — the picture stays on your relay; the link stops working after `server.image_ttl_days` (90), `/inbox` keeps showing it | `server.public_url`, reachable by people reading the issue |
| `commit` | Each picture is committed to branch `kokjip-assets` as `reports/<ticket>/<n>.png` (Contents API); the issue lists the paths and `git fetch` / `git show` lines and links them (`?raw=true`). An agent in Actions reads them from git | token with **Contents: write**. Adds commits to that branch. On a public repo they are public forever |
| `upload` | Old name of `commit` with the old layout: `.kokjip/<ticket>/<file>` on `branch` or the default branch | same |
| `none` | No pictures in the issue; they stay in `/inbox` | — |

GitHub has no public API to attach images to an issue, so these are the options.

With `commit` the token needs write access to repository contents, which also lets it push to any branch the rules do not
protect. Prefer `images_repo`: a separate repository only for pictures, so the token for kokjip has no write access to your
code at all. If you keep the pictures in the code repository, protect the default branch with a ruleset (pull request and
review required) so the token can only write the `kokjip-assets` branch. `kokjip doctor` warns when `commit` has no `images_repo`.
`branch`, `base_branch`, `repo`, `images_repo` and `upload_path` are checked at load (no `..`, no leading `-` or `/`).

## Token

GitHub → your avatar → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**

```
Token name        kokjip
Expiration        90 days (put a reminder)
Repository access Only select repositories → owner/name
Permissions       Issues: Read and write
                  Contents: Read and write   (only for images = "commit")
```

Then on the relay host: `export KOKJIP_GITHUB_TOKEN=...` (or the systemd `EnvironmentFile`, see `docs/self-host.md`).
Never put `ai-fix`, `claude`, `codex`, `copilot`, `fix-me` or `openhands` in `labels` — `doctor` fails: a person adds
the trigger label after reading the issue.
Labels that do not exist are created by GitHub when the token may do so; otherwise create `kokjip` once in **Issues → Labels**.

## Test

```sh
kokjip test-send github      # creates one real issue titled "[kokjip] … kokjip test-send …" — close it afterwards
```

## When it fails

| Error in /inbox | Meaning | Retried? |
|---|---|---|
| `HTTP 401` | token wrong or expired | no — fix the token, press **Retry** |
| `HTTP 403` / `404` | token cannot see the repo or lacks Issues permission | no |
| `HTTP 422` | bad label / assignee | no |
| `HTTP 5xx`, `429`, network | GitHub busy | yes, automatically |
