#!/bin/zsh
# build, the model sheet, then the scenes named
cd "${0:A:h}/../../../.." && nice python3 art/explore/fp-train-stop-b/build.py | head -1 && nice python3 art/explore/_shared2/present.py fp-train-stop-b --model train-stop --shape ${1:-0} >/dev/null
for m in ${@:2}; do nice python3 art/explore/fp-train-stop-b/scratch/look.py $m; done
