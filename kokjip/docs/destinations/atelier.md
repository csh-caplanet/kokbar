# Atelier board

Each report becomes a card in an Atelier source file (`{"cards": [...]}`) — Atelier picks up changed cards within a second.

```toml
[destinations.atelier]
type = "atelier"
path = "/path/to/project/.devtools/kokjip-cards.json"
# cat = "kokjip"           # Atelier left menu group
# open_url = false         # true: card gets "open" = page URL (only if Atelier's proxy serves that origin)
# include_contact = true
```

In the project's `.devtools/config.toml`:

```toml
[atelier]
enabled = true
source = "kokjip-cards.json"
[atelier.labels]
kokjip = "Client requests"
```

Card fields used: `id` (ticket), `title`, `cat`, `group` (project), `sub` (mode), `url`, `status` (`ask` for questions, `open` for change requests),
`plain` (message), `location`, `steps` (pins), `sels` (selectors — Atelier highlights them in the preview), `texts`, `shots` (signed picture links), `at`, `from`.

Writes are atomic (temp file + rename) under a lock, and a card with the same id is replaced, so retries never duplicate.
The relay and Atelier must be on the same machine (or share the folder).

## Test

```sh
kokjip test-send atelier     # adds a card KJ-TEST-…; delete it from the file afterwards
```
