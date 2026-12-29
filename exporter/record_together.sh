#!/bin/bash
# Ask the real game which two things may stand where in regard to each other, for the test
# crates/tp-import/tests/together.rs. Everything stands on an empty map of its own.
#
#   record_together.sh <out-dir>       the test looks in local/export/together
#
# The game runs headless, like in run_export.sh: with its own config and write
# folder under $TP_WORK (default <repo>/local/factorio-run).
set -euo pipefail
die() { echo "record_together: $*" >&2; exit 1; }

here="$(cd "$(dirname "$0")" && pwd)"
work="${TP_WORK:-$here/../local/factorio-run}"
factorio="${FACTORIO:-$HOME/Library/Application Support/Steam/steamapps/common/Factorio/factorio.app/Contents/MacOS/factorio}"
[ $# -eq 1 ] || { sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

[ -x "$factorio" ] || die "no Factorio binary at $factorio (set FACTORIO)"
[ -f "$work/config.ini" ] || die "no $work/config.ini; run_export.sh writes one"
work="$(cd "$work" && pwd -P)"
grep -qF "write-data=$work/data" "$work/config.ini" || die "$work/config.ini does not write to $work/data"
mkdir -p "$1"; out="$(cd "$1" && pwd -P)"

lock="$work/export.lock"
mkdir "$lock" 2>/dev/null || die "another export is using $work (if not, remove $lock)"
own="$(mktemp -d)"; mods="$own/mods"; mkdir "$mods"
trap 'rmdir "$lock"; rm -rf "$own"' EXIT
cp -R "$here/together" "$mods/throughput-together"
echo "return { each = 4 }" > "$mods/throughput-together/config.lua"
game=("$factorio" --config "$work/config.ini" --mod-directory "$mods" --disable-audio)
rm -rf "$work/data/script-output/together"
"${game[@]}" --create "$own/empty.zip" > "$out/run.log" 2>&1 || die "no map; see $out/run.log"
"${game[@]}" --benchmark "$own/empty.zip" --benchmark-ticks "${TICKS:-600}" --benchmark-sanitize >> "$out/run.log" 2>&1 || die "it failed; see $out/run.log"
[ -f "$work/data/script-output/together/done.txt" ] || die "not all was asked; see $out/run.log and $work/data/script-output/together"
mv "$work/data/script-output/together/"*.txt "$out/"
wc -l "$out/"*.txt
