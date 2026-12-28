#!/bin/sh
# build, card, then the scratch views named on the command line
cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-reactor-c/build.py | grep "nuclear" || exit 1
nice python3 art/explore/_shared2/present.py fp-reactor-c --model nuclear-reactor >/dev/null
nice python3 art/explore/fp-reactor-c/tools/look.py /private/tmp/claude-501/s/968901999538/scratchpad/rc "$@"
