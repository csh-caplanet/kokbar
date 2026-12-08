#!/bin/sh
# kokbar installer — puts the `kokbar` command on your PATH.
#   sh install.sh            (from a clone, or after downloading this file and reading it)
# Uses pipx when available; otherwise clones into ~/.local/share/kokbar and links ~/.local/bin/kokbar.
# Env: KOKBAR_REPO (git URL) · KOKBAR_REF (branch/tag, default main) · KOKBAR_HOME (clone folder)
set -eu
repo=${KOKBAR_REPO:-https://github.com/csh-caplanet/kokbar}
sub=${KOKBAR_SUBDIR:-kokbar}
ref=${KOKBAR_REF:-main}

command -v python3 >/dev/null 2>&1 || { echo "kokbar needs python3 (3.8+)" >&2; exit 1; }

if command -v pipx >/dev/null 2>&1; then
    pipx install --force "git+$repo@$ref#subdirectory=$sub"
    echo "installed with pipx — run: kokbar --help"
    exit 0
fi

command -v git >/dev/null 2>&1 || { echo "need git (or install pipx)" >&2; exit 1; }
home=${KOKBAR_HOME:-$HOME/.local/share/kokbar}
if [ -d "$home/.git" ]; then
    git -C "$home" fetch --depth 1 origin "$ref"
    git -C "$home" checkout -q FETCH_HEAD
else
    git clone --depth 1 --branch "$ref" "$repo" "$home"
fi
mkdir -p "$HOME/.local/bin"
ln -sf "$home/$sub/bin/kokbar" "$HOME/.local/bin/kokbar"
echo "linked ~/.local/bin/kokbar → $home/$sub/bin/kokbar"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "add ~/.local/bin to PATH (e.g. in ~/.zshrc: export PATH=\"\$HOME/.local/bin:\$PATH\")" ;;
esac
