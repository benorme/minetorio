"""The three furnaces as approved, with this one in the middle: iso, above, at eye level."""
import shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True
A = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(A / "_shared2"))
import present as P, render as R
O = P.OUT
S = "fp-steel-furnace-f"
for f in (O / "fp-stone-furnace-b/models").glob("stone-furnace*"):
    shutil.copyfile(f, O / S / "models" / f.name)
lib = P.load(S)
items = [("stone-furnace", (2, 3), 0, 0, None), ("stone-furnace", (2, 6), 0, 0, None)]
items += [("steel-furnace", (5 + 2 * i, z), 0, 0, None) for i in range(3) for z in (3, 6)]
items += [("electric-furnace", (12, 2), 0, 0, None), ("electric-furnace", (12, 6), 0, 0, None)]
for x in range(1, 16):
    items.append(("transport-belt", (x, 5), 4, 0, None))
pl = P.Place(lib, "co", (17, 11), lambda x, z: "grass", items, [(9.2, 8.8)])
d = O / S / "sheets"
P.save(pl.iso(2), d / "company-iso.png")
P.save(pl.eye(dict(pos=(9.6 * 16, 12.8, 12.6 * 16), yaw=0, pitch=8), 1600, 800), d / "company-eye.png")
P.save(pl.eye(dict(pos=(8 * 16, 170, 5.6 * 16), yaw=0, pitch=-89.9, fov=60), 1400, 900), d / "company-top.png")
