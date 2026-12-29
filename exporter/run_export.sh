#!/bin/bash
# Export a save into a Throughput bundle, or trace a few entities over time.
#
#   run_export.sh <save.zip> <bundle-out-dir>
#   run_export.sh <save.zip> <out-dir> --trace <box|units|robots> --ticks <n> --every <k>
#   run_export.sh <save.zip> <bundle-dir> --charted   adds charted.jsonl to a bundle of that save
#
#   box    surface:x0,y0,x1,y1   in tiles, e.g. nauvis:-20,-20,20,20
#   units  units:12,34,56        unit numbers
#   robots                       what the robots of every network do
#
# The save is copied first and never written. The game runs headless with its
# own config, mod folder and write folder under $TP_WORK (default
# <repo>/local/factorio-run). FACTORIO overrides the binary.
set -euo pipefail

usage() { sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
die() { echo "run_export: $*" >&2; exit 1; }

here="$(cd "$(dirname "$0")" && pwd)"
work="${TP_WORK:-$here/../local/factorio-run}"
factorio="${FACTORIO:-$HOME/Library/Application Support/Steam/steamapps/common/Factorio/factorio.app/Contents/MacOS/factorio}"
timeout_s="${TP_TIMEOUT:-3600}"

[ $# -ge 2 ] || usage
save="$1"; bundle="$2"; shift 2
target=""; ticks=600; every=1; charted=""
while [ $# -gt 0 ]; do
  if [ "$1" = --charted ]; then charted=--charted; shift; continue; fi
  [ $# -ge 2 ] || usage
  case "$1" in
    --trace) target="$2" ;;
    --ticks) ticks="$2" ;;
    --every) every="$2" ;;
    *) usage ;;
  esac
  shift 2
done

[ -f "$save" ] || die "no such save: $save"
[ -x "$factorio" ] || die "no Factorio binary at $factorio (set FACTORIO)"
save="$(cd "$(dirname "$save")" && pwd -P)/$(basename "$save")"
case "$save" in
  "$HOME/Library/Application Support/factorio/"*|"$HOME/.factorio/"*)
    die "that is the live saves folder; copy the save somewhere else first" ;;
esac

[ -z "$charted" ] || [ -f "$bundle/manifest.json" ] || die "no bundle to add to: $bundle"
mkdir -p "$work/data" "$work/mods" "$work/saves" "$bundle"
work="$(cd "$work" && pwd -P)"
bundle="$(cd "$bundle" && pwd -P)"
data_dir="$(cd "$(dirname "$factorio")/../data" && pwd -P)"
[ -f "$work/config.ini" ] || printf '[path]\nread-data=__PATH__system-read-data__\nwrite-data=%s\n' "$work/data" > "$work/config.ini"
grep -qF "write-data=$work/data" "$work/config.ini" || die "$work/config.ini does not write to $work/data"

script_output="$work/data/script-output"
raw="$script_output/throughput"
log="$work/export.log"
lock="$work/export.lock"
mkdir "$lock" 2>/dev/null || die "another export is using $work (if not, remove $lock)"
trap 'rmdir "$lock"' EXIT
rm -rf "$raw" "$work/mods/throughput-exporter"
cp "$save" "$work/saves/export-input.zip"
cp -R "$here/mod" "$work/mods/throughput-exporter"

python3 -I "$here/stage.py" --save "$work/saves/export-input.zip" --data "$data_dir" \
  --mods "$work/mods" --trace "$target" --ticks "$ticks" --every "$every" $charted

pid=""
# Stop the game this script started, and nothing else. It only notices a plain
# TERM between ticks, and the export is one long tick.
stop() {
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid"; sleep 2
    kill -9 "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  pid=""
}
trap 'stop; rmdir "$lock"' EXIT
trap 'exit 130' INT TERM

game=("$factorio" --config "$work/config.ini" --mod-directory "$work/mods" --disable-audio)

if [ -n "$target" ]; then run_ticks=$((ticks + 2)); else run_ticks=2; fi
started=$(date +%s)
"${game[@]}" --benchmark "$work/saves/export-input.zip" --benchmark-ticks "$run_ticks" > "$log" 2>&1 &
pid=$!
while [ ! -f "$raw/done.json" ]; do
  kill -0 "$pid" 2>/dev/null || break
  [ $(($(date +%s) - started)) -lt "$timeout_s" ] || die "timed out after ${timeout_s}s, see $log"
  sleep 0.5
done
if [ ! -f "$raw/done.json" ]; then
  tail -25 "$log" >&2
  die "the game stopped before the export finished, see $log"
fi
# The benchmark ends by itself a tick later; do not wait forever for it.
for _ in $(seq 1 60); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
stop
echo "run_export: game finished in $(($(date +%s) - started))s"

if [ -z "$target$charted" ]; then
  "${game[@]}" --dump-data > "$work/dump-data.log" 2>&1 || die "--dump-data failed, see $work/dump-data.log"
  "${game[@]}" --dump-prototype-locale > "$work/dump-locale.log" 2>&1 || die "--dump-prototype-locale failed, see $work/dump-locale.log"
fi

python3 -I "$here/assemble.py" --raw "$raw" --script-output "$script_output" --bundle "$bundle"
rm -rf "$raw"
echo "run_export: wrote $bundle in $(($(date +%s) - started))s"
