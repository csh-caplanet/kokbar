# File

Appends each report to a local file. Good as a second copy, or as the only destination for small teams.

```toml
[destinations.file]
type = "file"
path = "data/reports.md"     # .md → Markdown sections; .jsonl → one JSON object per line
# format = "md"              # or "jsonl"; default from the extension
# images = "link"            # link (signed URLs) | path (local file paths)
# include_contact = true
```

Each Markdown section starts with `<!-- kokjip:<ticket> -->`; a report already in the file is not written again, so retries never duplicate.
`data/reports.jsonl` (the relay's own record) is always kept, whatever destinations you choose.

## Test

```sh
kokjip test-send file && tail -30 data/reports.md
```
