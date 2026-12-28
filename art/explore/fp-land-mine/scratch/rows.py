"""Rows of mines before a wall, from above, at an angle, on foot and by night."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R
lib = P.load("fp-land-mine")
W, D = 16, 12
items = [("land-mine", (x, z), 0, 1, None) for z in (4, 6, 8) for x in range(1, 15)] + [("land-mine", (x, 10), 0, 0, None) for x in range(3, 9, 2)]
items += [("stone-wall", (x, 2), 0, 8 * (x > 0) + 2 * (x < 15), None) for x in range(16)]
pl = P.Place(lib, "rows", (W, D), lambda x, z: "dirt" if x > 11 else "grass", items, [(6, 9), (10.5, 5)])
out = Path(__file__).parent
pl.iso(2).save(out / "rows-iso.png")
pl.eye(dict(pos=(6.5 * 16, 1.6 * 8, 11.8 * 16), yaw=8, pitch=-16), 1280, 720).save(out / "rows-eye.png")
night = R.iso(2)
c = R.Canvas(W * 64 + D * 64 + 40, (W + D) * 32 + 80)
cam = R.iso(2).to(D * 64 + 20, 60)
c.quads(lib, cam, P.ground_quads(lib, pl.key, pl.kind, 0, 0, W, D, dark=pl.dark))
for n, at, dr, sh, pose in items:
    R.place(c, lib, cam, n, at, dr, sh, pose, exact=True)
c.settle()
c.night(P.GRASS).save(out / "rows-night.png")
qs = P.group(lib, items) + P.ground_quads(lib, pl.key, pl.kind, 0, 0, W, D, dark=pl.dark)
R.render(lib, R.top(3), qs)[0].convert("RGB").save(out / "rows-top.png")
