#!/bin/bash
# Let the game make maps and write down what lies where, for survey.py.
#
#   survey_maps.sh <out-dir> <jobs.lua>
#
# jobs.lua returns a list of maps:
#
#   return {{name = "usual-1", seed = 1, radius = 1600,
#            controls = {["iron-ore"] = {frequency = 2, size = 1, richness = 1}}}}
#
# x and y move the middle of what is looked at. A folder of text files for each
# map lands in <out-dir>. The game runs headless, like in run_export.sh: with its
# own config and write folder under $TP_WORK (default <repo>/local/factorio-run).
set -euo pipefail
die() { echo "survey_maps: $*" >&2; exit 1; }

here="$(cd "$(dirname "$0")" && pwd)"
work="${TP_WORK:-$here/../local/factorio-run}"
factorio="${FACTORIO:-$HOME/Library/Application Support/Steam/steamapps/common/Factorio/factorio.app/Contents/MacOS/factorio}"
[ $# -eq 2 ] || { sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

[ -x "$factorio" ] || die "no Factorio binary at $factorio (set FACTORIO)"
[ -f "$work/config.ini" ] || die "no $work/config.ini; run_export.sh writes one"
work="$(cd "$work" && pwd -P)"
grep -qF "write-data=$work/data" "$work/config.ini" || die "$work/config.ini does not write to $work/data"
mkdir -p "$1"; out="$(cd "$1" && pwd -P)"
count="$(grep -c 'name = ' "$2")"

lock="$work/export.lock"
mkdir "$lock" 2>/dev/null || die "another export is using $work (if not, remove $lock)"
own="$(mktemp -d)"; mods="$own/mods"; mkdir "$mods"
trap 'rmdir "$lock"; rm -rf "$own"' EXIT
cp -R "$here/survey" "$mods/throughput-survey"
cp "$2" "$mods/throughput-survey/config.lua"
game=("$factorio" --config "$work/config.ini" --mod-directory "$mods" --disable-audio)
rm -rf "$work/data/script-output/survey"
"${game[@]}" --create "$own/empty.zip" > "$out/run.log" 2>&1 || die "no map; see $out/run.log"
"${game[@]}" --benchmark "$own/empty.zip" --benchmark-ticks "$((count + 1))" --benchmark-sanitize >> "$out/run.log" 2>&1 || die "it failed; see $out/run.log"
[ -d "$work/data/script-output/survey" ] || die "nothing came out; see $out/run.log"
for d in "$work/data/script-output/survey"/*/; do rm -rf "$out/$(basename "$d")"; mv "$d" "$out/"; done
echo "$out: $count maps"
