#!/bin/sh
# build, present each model, check, and draw the working views named
cd "$(dirname "$0")/../../../.." || exit 1
nice python3 art/explore/fp-pipe-fittings/build.py | grep quads || exit 1
for m in pipe-to-ground pump; do nice python3 art/explore/_shared2/present.py fp-pipe-fittings --model $m >/dev/null; done
nice python3 art/explore/_shared2/check.py fp-pipe-fittings | grep -E "^pump|^pipe-|FAIL|pass"
[ -n "$1" ] && nice python3 art/explore/fp-pipe-fittings/look/run.py "$@"
