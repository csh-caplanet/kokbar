#!/bin/sh
# Build the browser bundle, copy the released kokbar.js into the Chrome extension, zip the extension.
#   scripts/build.sh            # uses the version in web/VERSION (must already be released)
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
version=$(cat "$root/web/VERSION")
python3 "$root/web/build.py"
sh "$root/scripts/sync_skill.sh"
rel="$root/server/kokbar_server/releases/$version"
if [ ! -f "$rel/kokbar.js" ]; then
    echo "release $version not found — run: bin/kokbar release $version" >&2
    exit 1
fi
rm -f "$root/extension/kokbar.js"
cp "$rel/kokbar.js" "$root/extension/kokbar.js"
chmod 644 "$root/extension/kokbar.js"
mkdir -p "$root/dist"
rm -f "$root/dist/kokbar-extension-$version.zip"
(cd "$root/extension" && zip -qr "$root/dist/kokbar-extension-$version.zip" . -x '.*')
echo "dist/kokbar-extension-$version.zip"
