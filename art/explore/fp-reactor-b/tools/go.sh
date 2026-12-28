#!/bin/sh
# build this model and draw the chosen views: tools/go.sh card alone quad ...
cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-reactor-b/build.py nuclear-reactor | grep "nuclear"
[ "$1" = card ] && { shift; nice python3 art/explore/_shared2/present.py fp-reactor-b --model nuclear-reactor >/dev/null; }
[ $# -gt 0 ] && nice python3 art/explore/fp-reactor-b/tools/look.py local/art-directions/fp-reactor-b/scratch "$@"
