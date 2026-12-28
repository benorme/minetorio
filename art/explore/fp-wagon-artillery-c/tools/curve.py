"""Do this wagon's square ends stay off its neighbours on the tightest curve? The track and the placing are the
approved train's own check (fp-loco-b/tools/curve.py); only this wagon's outline is new."""
import importlib.util, sys
from pathlib import Path
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location("trains", Path(__file__).resolve().parents[2] / "fp-loco-b/tools/curve.py")
c = importlib.util.module_from_spec(s)
s.loader.exec_module(c)
t = c.t


def train(z0, z1):
    return lambda spot, y: c.outline(spot, z0, z1, y, 1.2)


def mine(spot, y):
    """Headstock to headstock; the stowed jacks stand wider but well inside the ends."""
    return [c.world(spot, x, z) for x, z in ((-24, -8 - 96), (24, -8 - 96), (24, 190 - 96), (-24, 190 - 96))]


def gun(spot, y):
    """The muzzle brake, level, seen from above, against whatever is ahead."""
    return [c.world(spot, x, z) for x, z in ((-11, -11 - 96), (11, -11 - 96), (11, 7 - 96), (-11, 7 - 96))]


track, straight = c.quarter(), [(0, 9000 - i) for i in range(9000)]
E, W = train(t.Z0, t.Z1), train(t.W0, t.W1)
for name, a, b, ys in (("engine ahead", E, mine, range(26, 46, 3)), ("cargo wagon ahead", W, mine, range(26, 46, 3)), ("cargo wagon behind", mine, W, range(26, 46, 3)), ("engine behind", mine, E, range(26, 46, 3)),
                       ("one behind another", mine, mine, (30,)), ("muzzle, over a cargo wagon", W, gun, (59,)), ("muzzle, over an engine", E, gun, (65,))):
    out = []
    for k in (straight, track):
        out.append(min(c.apart(a(c.place(k, f), y), b(c.place(k, f - 1792), y)) for f in range(3000, len(k) - 10, 32) for y in ys))
    print("%-28s %5.1f px on the straight, %5.1f on the curve" % (name, *out))
