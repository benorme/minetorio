#!/bin/sh
# build, then draw both models
cd "$(dirname "$0")/../../.." || exit 1
nice python3 art/explore/fp-space-hub/build.py "$@" | head -4
for m in ${*:-space-platform-hub cargo-bay}; do nice python3 art/explore/_shared2/present.py fp-space-hub --model $m >/dev/null; done
