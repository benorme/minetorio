"""Scratch: hard angles, looking for holes; and the shutter open."""
import sys
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(E / "_shared2"))
import present as P                     # noqa: E402
from PIL import Image                   # noqa: E402
lib = P.load("fp-robot-chests-c")
out = P.OUT / "fp-robot-chests-c" / "sheets"
row = [("storage-chest", (4, 4), 0, 0, None), ("requester-chest", (5, 4), 0, 0, {"work": .5}), ("steel-chest", (6, 4), 0, 0, None), ("buffer-chest", (4, 5), 0, 0, None)]
p = P.Place(lib, "near", (10, 10), lambda x, z: "grass", row, [])
ims = []
for pos, yaw, pitch in (((6.1, 1.6, 7.0), 325, 18), ((3.2, 1.6, 3.6), 145, 20), ((4.6, 1.6, 7.2), 4, 12), ((5.5, 3.2, 6.6), 340, 48), ((5.4, 3.2, 2.6), 175, 48), ((3.7, .6, 6.3), 35, 0)):
    ims.append(p.eye(dict(pos=(pos[0] * 16, pos[1] * 8, pos[2] * 16), yaw=yaw, pitch=-pitch, fov=70), 960, 640))
o = Image.new("RGB", (1920, 1920))
for i, im in enumerate(ims):
    o.paste(im, (i % 2 * 960, i // 2 * 640))
o.save(out / "look-near.png")
