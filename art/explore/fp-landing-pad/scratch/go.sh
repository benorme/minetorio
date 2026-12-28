#!/bin/sh
cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-landing-pad/build.py | head -2 && nice python3 art/explore/_shared2/check.py fp-landing-pad | grep -i 'landing\|FAIL\|pass' ; nice python3 art/explore/fp-landing-pad/scratch/look.py "$1" $2 $3 $4
