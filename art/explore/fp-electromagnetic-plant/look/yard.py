"""The plant at work: two of them fed by inserters and pipes beside the assemblers.
    nice python3 art/explore/fp-electromagnetic-plant/look/yard.py [iso eye top]   -> sheets/yard-*.png"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                       # noqa: E402
import render as R                        # noqa: E402

SLUG, E = "fp-electromagnetic-plant", "electromagnetic-plant"
lib = P.load(SLUG)
out = ROOT / "local/art-directions" / SLUG / "sheets"
W, D = 24, 15
it = [(E, (6, 5), 0, 0, None), (E, (11, 5), 0, 0, {"work": .55}), ("assembling-machine-3", (1, 6), 0, 0, None), ("assembling-machine-2", (17, 6), 0, 0, None),
      ("electric-furnace", (20, 6), 0, 0, None), ("beacon", (1, 1), 0, 0, None), ("big-mining-drill", (18, 9), 0, 0, None), ("lab", (14, 0), 0, 0, None), ("substation", (4, 1), 0, 0, None)]
it += [("transport-belt", (x, 3), 4, 0, None) for x in range(0, 24) if x < 14 or x > 16]
it += [("express-transport-belt", (x, 10), 4, 0, None) for x in range(0, 17)]
it += [("fast-inserter", (x, 4), 0 if x % 2 else 8, 0, {"arm_rot": a}) for x, a in ((2, .4), (8, .1), (13, .5), (18, .2))]
it += [("fast-inserter", (x, 9), 8, 0, {"arm_rot": a}) for x, a in ((2, .4), (7, .3), (12, .1))]
it += [("pipe", (8, 9), 0, 1, None), ("pipe", (10, 6), 0, 10, None), ("pipe", (15, 6), 0, 8, None)]
place = P.Place(lib, "emyard", (W, D), lambda x, z: "stone" if 5 <= z < 10 and 5 <= x < 16 else "grass", it, [(9.6, 11.7), (5.4, 9.5)])


def shot(cam, w, h, name):
    c = R.Canvas(w, h, (*P.SKY, 255) if cam.persp else (0, 0, 0, 0), persp=cam.persp)
    k = 48 if cam.persp else 0
    c.quads(lib, cam, P.ground_quads(lib, "e%d" % k, place.kind, -k, -k, W + k, D + k, dark=place.dark) + place.extra + P.group(lib, it))
    im = c.image(P.BG)
    n = c.night(P.BG)
    P.save(im, out / ("yard-%s.png" % name))
    if cam.persp:
        P.save(n, out / ("yard-%s-night.png" % name))


which = sys.argv[1:] or ["iso", "eye", "top"]
if "iso" in which:
    shot(R.iso(2).to(D * 64 + 10, 260), (W + D) * 64 + 20, (W + D) * 32 + 300, "iso")
if "eye" in which:
    shot(R.Eye(1500, 860, (5.0 * 16, 12.8, 13.2 * 16), 32, 10), 1500, 860, "eye")
if "top" in which:
    shot(R.top(2).to(0, 0), W * 32, D * 32, "top")
