"""One model very large, from one corner: zoom.py key direction scale out.png"""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P, render as R                                 # noqa
key, d, k, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
lib = P.load("fp-pipe-fittings")
w, h = lib.footprint(key)
c = R.render(lib, R.iso(k), R.placed(lib.mesh(key, 0), w, h, (0, 0), d))[0]
from PIL import Image                                            # noqa
im = Image.new("RGB", c.size, (255, 0, 255)); im.paste(c.convert("RGB"), (0, 0), P.mask_of(c)); im.save(out)
