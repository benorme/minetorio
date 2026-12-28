#!/bin/sh
# build, card, chosen scratch views
cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-nuclear-reactor/build.py | grep "nuclear"
nice python3 art/explore/_shared2/present.py fp-nuclear-reactor --model nuclear-reactor >/dev/null
nice python3 art/explore/fp-nuclear-reactor/tools/look.py /private/tmp/claude-501/s/968901999538/scratchpad/fpnr "$@"
