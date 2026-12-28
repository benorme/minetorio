"""Close views for finding faults: nice python3 .../look/zoom.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                       # noqa: E402
import render as R                        # noqa: E402
from PIL import Image                     # noqa: E402

lib = P.load("fp-laser-turret")
N = "laser-turret"
ims = []
for d, pose in ((12, {"aim": .08}), (8, {"aim": .08}), (0, {"aim": 0}), (0, {"aim": .31})):
    ims.append(R.render(lib, R.iso(6), R.placed(lib.mesh(N, 0, pose), 2, 2, (0, 0), d))[0])
ims = [i.crop((0, 0, i.width, round(i.height * .72))) for i in ims]
W, H = max(i.width for i in ims) + 10, max(i.height for i in ims) + 10
im = Image.new("RGB", (W * 2, H * 2), (255, 60, 255))
for n, i in enumerate(ims):
    im.paste(i.convert("RGB"), (n % 2 * W, n // 2 * H), P.mask_of(i))
im.save(ROOT / "local/art-directions/fp-laser-turret/sheets/zoom.png")
print(im.size)
