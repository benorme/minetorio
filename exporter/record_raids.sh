#!/bin/bash
# Record how creatures march on a wall in the real game, for the test
# crates/tp-import/tests/raids.rs. Everything stands on an empty map of its own.
#
#   record_raids.sh <out-dir> [ticks] [x of the turrets]
#
# The test looks for two recordings:
#
#   record_raids.sh local/export/trace-raids 4500 20
#   record_raids.sh local/export/trace-raids-near 3000 8
#
# The game runs headless, like in run_export.sh: with its own config and write
# folder under $TP_WORK (default <repo>/local/factorio-run).
set -euo pipefail
die() { echo "record_raids: $*" >&2; exit 1; }

here="$(cd "$(dirname "$0")" && pwd)"
work="${TP_WORK:-$here/../local/factorio-run}"
factorio="${FACTORIO:-$HOME/Library/Application Support/Steam/steamapps/common/Factorio/factorio.app/Contents/MacOS/factorio}"
[ $# -ge 1 ] || { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
ticks="${2:-4500}"; turret="${3:-20}"

[ -x "$factorio" ] || die "no Factorio binary at $factorio (set FACTORIO)"
[ -f "$work/config.ini" ] || die "no $work/config.ini; run_export.sh writes one"
work="$(cd "$work" && pwd -P)"
grep -qF "write-data=$work/data" "$work/config.ini" || die "$work/config.ini does not write to $work/data"
mkdir -p "$1"; out="$(cd "$1" && pwd -P)"

lock="$work/export.lock"
mkdir "$lock" 2>/dev/null || die "another export is using $work (if not, remove $lock)"
own="$(mktemp -d)"; mods="$own/mods"; mkdir "$mods"
trap 'rmdir "$lock"; rm -rf "$own"' EXIT
cp -R "$here/arena" "$mods/throughput-arena"
echo "return { turret_x = $turret }" > "$mods/throughput-arena/config.lua"
game=("$factorio" --config "$work/config.ini" --mod-directory "$mods" --disable-audio)
rm -rf "$work/data/script-output/arena"
"${game[@]}" --create "$own/empty.zip" > "$out/run.log" 2>&1 || die "no map; see $out/run.log"
"${game[@]}" --benchmark "$own/empty.zip" --benchmark-ticks "$ticks" --benchmark-sanitize >> "$out/run.log" 2>&1 || die "it failed; see $out/run.log"
for f in things units moves hits; do mv "$work/data/script-output/arena/$f.txt" "$out/"; done
echo "$out: $ticks ticks"
