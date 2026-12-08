#!/bin/sh
# Copy the kokbar skill to the monorepo's .agents/skills/ so Codex · Cursor pick it up (R3-11).
# The source of truth is skills/kokbar/SKILL.md (the Claude Code plugin). A copy, not a symlink — symlinks break on Windows clones.
# tests/server/test_packaging.py fails when the copy differs.
#   sh scripts/sync_skill.sh            # no-op when kokbar/ is not inside the monorepo
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
top=$(dirname -- "$root")
[ -f "$top/AGENTS.md" ] || { echo "not in the monorepo — nothing to copy"; exit 0; }
mkdir -p "$top/.agents/skills/kokbar"
cp "$root/skills/kokbar/SKILL.md" "$top/.agents/skills/kokbar/SKILL.md"
echo ".agents/skills/kokbar/SKILL.md"
