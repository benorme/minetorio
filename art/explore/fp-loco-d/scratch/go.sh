#!/bin/sh
# build, then look, only if the build is sound
cd "$(dirname "$0")/../../../.." || exit 1
L=art/explore/fp-loco-d/scratch/build.log
nice -n 19 python3 art/explore/fp-loco-d/build.py > $L 2>&1 || { tail -5 $L; exit 1; }
grep quads $L
nice -n 19 python3 art/explore/fp-loco-d/scratch/look.py "$@"
