#!/bin/sh
# build, both shapes large, and the rows
S=art/explore/fp-land-mine
nice python3 $S/build.py | grep quads
for k in 0 1; do nice python3 art/explore/_shared2/present.py fp-land-mine --model land-mine --shape $k >/dev/null; cp local/art-directions/fp-land-mine/sheets/model-land-mine.png $S/scratch/s$k.png; done
nice python3 $S/scratch/rows.py
