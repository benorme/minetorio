#!/bin/sh
# build and draw the model views
cd "$(dirname "$0")/../../../.." || exit 1
nice python3 art/explore/fp-cryogenic-plant/build.py | head -2 && nice python3 art/explore/_shared2/present.py fp-cryogenic-plant --model cryogenic-plant
