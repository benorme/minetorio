#!/bin/sh
# build and draw some models: sh view.sh lab beacon
cd "$(dirname "$0")/../../.."
python3 art/explore/bw-real/build.py "$@" | grep quads
for m in "$@"; do python3 art/explore/_shared2/present.py bw-real --model $m >/dev/null; done
