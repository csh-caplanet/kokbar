#!/bin/sh
# Atelier 고정 판 — sh atelier/release.sh <버전> "<바뀐 내용 한 줄>"
# 콕바 releases/<버전>/ 과 같은 규칙: 한 번 만든 판은 덮어쓰지 않는다(읽기 전용). 판 규칙은 forge/VERSIONS.md.
#
# releases/<버전>/
#   web/            atelier.html · favicon.svg · ledger.html · trace.html · usage.html(콕바 판 복사)
#   server/atelier/ routes · link · v1 · ledger · vote · trace · usage(콕바 판 복사) · adapters/example.py
#   server/core/devhub/  허브 코어 (Python 표준 라이브러리만)
#   VERSION · CHANGELOG.md(이 판 조각) · LINK(tool · version · link · kokbar>= · caps) · SHA256SUMS
# 1.0.0 · 1.0.1 은 화면만 사본(atelier.html · favicon.svg · ledger.html) — 그대로 둔다.
#
# 먼저 atelier/VERSION 을 낼 번호로 올린다(/__at/ping 의 version 이 이 파일을 읽는다). 번호는 올라가기만.
# KOKBAR_MIN=<X.Y.Z> 로 LINK 의 kokbar>= 를 정할 수 있다. 없으면 kokbar/releases 에서 LINK 가 있는 가장 낮은 판,
# 그것도 없으면 가장 높은 콕바 판의 다음 PATCH.
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
forge=$(dirname -- "$here")
ver=${1:?버전}
note=${2:?바뀐 내용 한 줄}

semver() { printf '%s\n' "$1" | grep -Eq '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'; }
# a > b 면 0
newer() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -t. -k1,1n -k2,2n -k3,3n | tail -1)" = "$1" ]; }

semver "$ver" || { echo "버전은 MAJOR.MINOR.PATCH 숫자만: $ver" >&2; exit 2; }
want=$(tr -d ' \n\r' < "$here/VERSION" 2>/dev/null || true)
[ "$want" = "$ver" ] || { echo "atelier/VERSION($want)과 다르다 — atelier/VERSION 을 $ver 로 올리고 다시" >&2; exit 2; }
dst=$here/releases/$ver
[ -e "$dst" ] && { echo "이미 있다(덮어쓰지 않음): $dst" >&2; exit 1; }
top=''
for d in "$here"/releases/*/; do
    [ -d "$d" ] || continue
    v=$(basename "$d"); semver "$v" || continue
    if [ -z "$top" ] || newer "$v" "$top"; then top=$v; fi
done
if [ -n "$top" ] && ! newer "$ver" "$top"; then
    echo "버전은 올라가기만 — 가장 높은 낸 판 $top 보다 커야 한다: $ver" >&2; exit 2
fi

# 콕바 최소 판
kmin=${KOKBAR_MIN:-}
if [ -n "$kmin" ]; then
    semver "$kmin" || { echo "KOKBAR_MIN 은 MAJOR.MINOR.PATCH: $kmin" >&2; exit 2; }
else
    klow='' khigh=''
    for d in "$forge"/kokbar/releases/*/; do
        [ -d "$d" ] || continue
        v=$(basename "$d"); semver "$v" || continue
        if [ -z "$khigh" ] || newer "$v" "$khigh"; then khigh=$v; fi
        if [ -f "$d/LINK" ] && { [ -z "$klow" ] || newer "$klow" "$v"; }; then klow=$v; fi
    done
    if [ -n "$klow" ]; then kmin=$klow
    elif [ -n "$khigh" ]; then kmin=$(printf '%s\n' "$khigh" | awk -F. '{printf "%d.%d.%d", $1, $2, $3 + 1}')
    else kmin=1.0.0
    fi
fi
link=$(sed -n 's/^LINK = \([0-9][0-9]*\).*/\1/p' "$forge/core/devhub/link.py" | head -1)
[ -n "$link" ] || { echo "core/devhub/link.py 에서 LINK 를 못 읽었다" >&2; exit 2; }
caps=ask,cards,activity   # Atelier 쪽 연동 기능 — v1 채팅 · 카드 칩(card-links.json) · 활동 링크

tmp=$here/releases/.$ver.tmp
rm -rf "$tmp"
mkdir -p "$tmp/web" "$tmp/server/atelier/adapters" "$tmp/server/core"
trap 'chmod -R u+w "$tmp" 2>/dev/null; rm -rf "$tmp"' EXIT
cp "$here/web/atelier.html" "$here/web/favicon.svg" "$here/web/ledger.html" "$here/web/trace.html" "$tmp/web/"
for f in routes.py link.py v1.py ledger.py vote.py trace.py; do cp "$here/$f" "$tmp/server/atelier/"; done
# 토큰 · 계정 기록(usage) — Atelier 에는 자기 사본이 없다: 콕바 판(kokbar/server/kokbar_server/)을 같이 담는다. 없으면 건너뛴다(화면은 「꺼짐」)
for f in usage.py usage.html; do
    if [ -f "$here/$f" ]; then cp "$here/$f" "$tmp/server/atelier/"
    elif [ -f "$forge/kokbar/server/kokbar_server/$f" ]; then cp "$forge/kokbar/server/kokbar_server/$f" "$tmp/server/atelier/"; fi
done
if [ -f "$tmp/server/atelier/usage.html" ]; then cp "$tmp/server/atelier/usage.html" "$tmp/web/usage.html"; fi
cp "$here/adapters/example.py" "$tmp/server/atelier/adapters/"
cp -R "$forge/core/devhub" "$tmp/server/core/devhub"
find "$tmp" \( -name __pycache__ -o -name '*.pyc' -o -name .DS_Store \) -prune -exec rm -rf {} +
printf '%s\n' "$ver" > "$tmp/VERSION"
printf '## %s — %s\n\n%s\n' "$ver" "$(date +%F)" "$note" > "$tmp/CHANGELOG.md"
printf '# 연동 판 — bin/compat 가 읽는다 (release.sh 가 만든다, 손으로 고치지 않음)\ntool=atelier\nversion=%s\nlink=%s\nkokbar>=%s\ncaps=%s\n' \
    "$ver" "$link" "$kmin" "$caps" > "$tmp/LINK"
sums=$here/releases/.$ver.sums
( cd "$tmp" && find . -type f | sed 's|^\./||' | LC_ALL=C sort | while IFS= read -r f; do shasum -a 256 "$f"; done ) > "$sums"
mv "$sums" "$tmp/SHA256SUMS"
( cd "$tmp" && shasum -a 256 -c SHA256SUMS > /dev/null ) || { echo "체크섬 확인 실패" >&2; exit 1; }
mv "$tmp" "$dst"
trap - EXIT
chmod -R a-w "$dst"

log=$here/CHANGELOG.md
[ -f "$log" ] || printf '# Atelier 버전 (atelier/releases/<버전>/ — release.sh 가 만든다, 덮어쓰지 않음)\n\n' > "$log"
entry=$(printf -- '- %s — %s (%s)' "$ver" "$note" "$(date +%F)")
E="$entry" awk 'BEGIN{d=0; e=ENVIRON["E"]} !d && /^- /{print e; d=1} {print} END{if(!d) print e}' "$log" > "$log.tmp" && mv "$log.tmp" "$log"
echo "냈다 $dst (읽기 전용) · 파일 $(find "$dst" -type f | wc -l | tr -d ' ')개 · LINK link=$link kokbar>=$kmin"
