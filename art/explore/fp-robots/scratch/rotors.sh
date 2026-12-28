#!/bin/sh
# rotor drawings side by side
cd "$(dirname "$0")/../../../.."
for r in A B C D; do ROTOR=$r nice python3 art/explore/fp-robots/build.py logistic-robot construction-robot >/dev/null; nice python3 art/explore/fp-robots/scratch/large.py; cp local/art-directions/fp-robots/sheets/look-large.png art/explore/fp-robots/scratch/r$r.png; done
