"""Two biolabs among the labs, on a belt: the shared scenes do not place this item."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P
lib = P.load("fp-biolab")
s = [("biolab", (2, 7), 0, 0, None), ("biolab", (9, 7), 0, 0, {"work": .55})]
s += [("lab", (2, 1), 0, 0, None), ("lab", (6, 1), 0, 0, None), ("lab", (10, 1), 0, 0, None), ("beacon", (14, 3), 0, 0, None), ("electric-furnace", (15, 8), 0, 0, None), ("assembling-machine-3", (15, 12), 0, 0, None)]
s += [("express-transport-belt", (x, 5), 4, 0, None) for x in range(0, 14)]
s += [("fast-inserter", (4, 6), 8, 0, {"arm_rot": .2}), ("fast-inserter", (11, 6), 8, 0, {"arm_rot": .45}), ("fast-inserter", (3, 4), 0, 0, {"arm_rot": .3}), ("fast-inserter", (7, 4), 0, 0, {"arm_rot": .1}), ("substation", (7, 13), 0, 0, None)]
place = P.Place(lib, "bio", (19, 17), lambda x, z: "stone" if 1 <= x < 18 and z < 13 else "grass", s, [(4.2, 12.6), (8.0, 9.5)])
out = ROOT / "local/art-directions/fp-biolab/sheets"
want = sys.argv[1:] or ["iso", "eye"]
if "iso" in want:
    place.iso(2).save(out / "scene-biolab.png")
if "eye" in want:
    place.eye(dict(pos=(6.2 * 16, 1.6 * 8, 15.6 * 16), yaw=-14, pitch=14), 1600, 900).save(out / "scene-biolab-eye.png")
if "top" in want:
    pass
