"""The biochamber at work among Field Plant's machines: iso, eye level, night, silhouettes."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
A = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(A / "_shared2"))
import present as P, render as R
from PIL import Image
S = "fp-biochamber"
d = P.OUT / S / "sheets"
lib = P.load(S)
B = "biochamber"
items = [(B, (2, 3), 0, 0, None), (B, (6, 3), 0, 0, {"work": 9}), (B, (10, 3), 0, 0, {"work": 4}), ("chemical-plant", (14, 3), 0, 0, None), ("lab", (18, 3), 0, 0, None),
         ("assembling-machine-3", (4, 9), 0, 0, None), ("electric-furnace", (8, 9), 0, 0, None), ("storage-tank", (12, 9), 0, 0, None), ("beacon", (16, 9), 0, 0, None)]
items += [("transport-belt", (x, 7), 4, 0, None) for x in range(0, 23)]
items += [("inserter", (x, 6), 0, 0, {"arm_rot": r}) for x, r in ((3, .1), (7, .45), (11, .3))] + [("inserter", (x, 8), 8, 0, {"arm_rot": r}) for x, r in ((5, .3), (9, .1))]
for x in (2, 4, 6, 8, 10, 12):
    items += [("pipe", (x, z), 0, 5, None) for z in (1, 2)]
pl = P.Place(lib, "co", (23, 13), lambda x, z: "grass" if z > 1 else "stone", items, [(4.9, 6.6), (13.2, 6.5)])
P.save(pl.iso(2), d / "company-iso.png")
E_ = lambda x, z, yaw, pitch: pl.eye(dict(pos=(x * 16, 12.8, z * 16), yaw=yaw, pitch=pitch), 1200, 750)
im = Image.new("RGB", (2400, 1500))
for i, e in enumerate((E_(9.0, 8.9, 318, 14), E_(5.6, 6.7, 28, 26), E_(1, 8.4, 60, 6), E_(12.7, .6, 235, 16))):
    im.paste(e, (i % 2 * 1200, i // 2 * 750))
P.save(im, d / "company-eye.png")
row = [B, "chemical-plant", "lab", "storage-tank", "electric-furnace", "beacon", "assembling-machine-3"]
im = Image.new("RGB", (len(row) * 420, 1200), (232, 233, 234))
for i, n in enumerate(row):
    for j, cam in enumerate((R.iso(2), R.top(4))):
        c, _, x, y = R.render(lib, cam, P.group(lib, [(n, (0, 0), 0, 0, None)]))
        im.paste((18, 19, 20) if j == 0 else c.convert("RGB"), (i * 420 + 10, 10 + j * 640), P.mask_of(c))
P.save(im, d / "company-shapes.png")
c = R.Canvas(1000, 1100)
c.quads(lib, R.iso(5).to(500, 420), P.group(lib, [(B, (0, 0), 0, 0, None)]))
P.save(c.night((70, 95, 50)), d / "night.png")
P.save(pl.eye(dict(pos=(8.05 * 16, 30, 7.6 * 16), yaw=0, pitch=16, fov=55), 1300, 1100), d / "close.png")
