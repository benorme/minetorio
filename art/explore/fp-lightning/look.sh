#!/bin/sh
# build, draw both models, shrink into the folder given
cd "$(dirname "$0")/../../.."
nice python3 art/explore/fp-lightning/build.py | head -2
for k in lightning-rod lightning-collector; do nice python3 art/explore/_shared2/present.py fp-lightning --model $k >/dev/null; done
nice python3 art/explore/_shared2/check.py fp-lightning | grep -E 'lightning|FAIL|pass|fail'
nice python3 - "$1" <<'P'
import sys
from PIL import Image
for k in ('rod','collector'):
    im=Image.open('local/art-directions/fp-lightning/sheets/model-lightning-%s.png'%k).convert('RGB')
    im.thumbnail((2000,1900));im.save(sys.argv[1]+'/%s.png'%k)
P
