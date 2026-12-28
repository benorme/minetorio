#!/bin/sh
# scratch: crop the model sheet for a close look
cd "$(dirname "$0")/../../../.."
python3 - "$@" <<'P'
import sys
from PIL import Image
im=Image.open("local/art-directions/fp-thruster/sheets/model-thruster.png")
x0,y0,x1,y1=[int(v) for v in sys.argv[1:5]]
im.crop((x0,y0,x1,y1)).save("local/art-directions/fp-thruster/crop.png")
P
