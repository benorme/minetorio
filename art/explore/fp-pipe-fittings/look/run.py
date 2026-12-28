"""Working views: tank, corner, pump, a crossing under two belts, chemical plant."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P, render as R                                 # noqa
from kit.heroes import OUT                                       # noqa
S = "fp-pipe-fittings"
out = OUT / S
lib = P.load(S)
G, U, B = "pipe-to-ground", "pump", "transport-belt"


def pipe(x, z, code):
    return ("pipe", (x, z), 0, code, None)


it = [("storage-tank", (1, 1), 0, 0, None), pipe(4, 3, 10), pipe(5, 3, 12), pipe(5, 4, 5), pipe(5, 5, 3), (U, (6, 5), 4, 0, None), pipe(8, 5, 10),
      (G, (9, 5), 12, 0, None), (G, (13, 5), 4, 0, None), pipe(14, 5, 10), ("chemical-plant", (15, 3), 4, 0, None)]
it += [(B, (x, z), 0, 0, None) for x in (11, 12) for z in range(9)]
W, D = 19, 9
pl = P.Place(lib, "u", (W, D), lambda x, z: "grass", it, [(9.5, 6.9)])
which = sys.argv[1:] or ["iso", "top", "eye"]
if "iso" in which:
    pl.iso(2).save(out / "run-iso.png")
if "top" in which:
    qs = P.group(lib, it) + P.ground_quads(lib, "u", pl.kind, 0, 0, W, D, dark=pl.dark)
    R.render(lib, R.top(4), qs)[0].convert("RGB").save(out / "run-top.png")
EYES = {"eye1": (5.6, 7.7, 38, 9), "eye2": (10.6, 7.6, -35, 9), "eye3": (14.6, 7.4, -72, 9)}
for n, (x, z, yaw, pitch) in EYES.items():
    if n in which or "eye" in which:
        pl.eye(dict(pos=(16 * x, 12.8, 16 * z), yaw=yaw, pitch=pitch), 1100, 660).save(out / ("run-%s.png" % n))
