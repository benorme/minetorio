#!/bin/zsh
# build, draw, look, check
cd "${0:A:h}/../../../.."
nice python3 art/explore/fp-train-stop-a/build.py | grep train-stop
nice python3 art/explore/_shared2/present.py fp-train-stop-a --model train-stop > /dev/null
nice python3 art/explore/fp-train-stop-a/scratch/look.py
nice python3 art/explore/_shared2/check.py fp-train-stop-a | grep "train-stop\|FAIL\|pass"
