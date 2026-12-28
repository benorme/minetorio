"""python3 view.py: a run with a corner, a tee, a doubled stretch and ends, with an assembler behind."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parents[1] / "_shared2"))
import present as P
import render as R
lib = P.load(H.parent.name)
cells = {(x, 9) for x in range(2, 15)} | {(14, z) for z in range(3, 10)} | {(x, 10) for x in range(2, 8)} | {(10, z) for z in range(5, 9)} | {(5, 13), (8, 13), (9, 13)}
its = [("stone-wall", (x, z), 0, sum(b for b, q in ((1, (x, z-1)), (2, (x+1, z)), (4, (x, z+1)), (8, (x-1, z))) if q in cells), None) for x, z in sorted(cells)]
its += [("assembling-machine-2", (5, 5), 0, 0, None), ("electric-furnace", (11, 5), 0, 0, None)]
pl = P.Place(lib, "wv", (17, 16), lambda x, z: "grass", its, [(9, 11.2), (12, 11)])
out = P.OUT / H.parent.name / "sheets"
out.mkdir(exist_ok=True)
from PIL import Image
eyes = [dict(pos=(12.6*16, 12.8, 13.2*16), yaw=-35, pitch=3), dict(pos=(8.7*16, 12.8, 7.2*16), yaw=130, pitch=3), dict(pos=(3.2*16, 12.8, 12.6*16), yaw=50, pitch=3), dict(pos=(16.4*16, 12.8, 11*16), yaw=-40, pitch=4)]
im = Image.new("RGB", (2010, 1130))
for i, e in enumerate(eyes):
    im.paste(pl.eye(e, 1000, 560).convert("RGB"), (i % 2 * 1010, i // 2 * 570))
im.save(out / "wall-eye.png")
pl.iso(2).save(out / "wall-iso.png")
top = R.top(5); c = R.Canvas(17*80, 16*80); c.quads(lib, top, P.ground_quads(lib, pl.key, pl.kind, 0, 0, 17, 16, dark=pl.dark)+P.group(lib, its)); c.image().convert("RGB").save(out / "wall-top.png")
