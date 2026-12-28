"""Do coupled ends touch on the tightest curve?
    python3 curve.py            distances, and sheets/curve.png
Track, joints and placing are the simulation's (crates/tp-sim/src/rail_geom.rs, rail.rs):
a quarter turn is ease, bend, bend, ease; a vehicle hangs between two points 4 tiles
apart on the track, and the next one's first point is 3 tiles behind its second."""
import math
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(ROOT / "art/explore/bw-field"), str(ROOT / "art/explore/_shared2")]
import json                                                       # noqa: E402
import palette                                                    # noqa: E402
palette.PAINTS.update(json.loads((HERE / "paints.json").read_text())["PAINTS"])
palette.PALETTE = palette.make()
import train as t                                                 # noqa: E402

PX = 32 / 256                                                     # model pixels to a simulation unit
UNIT = {0: (0, -1), 1: (5 / 13, -12 / 13), 2: (.5 ** .5, -.5 ** .5), 3: (12 / 13, -5 / 13), 4: (1, 0)}


def cubic(p, a, q, b, n):
    """Points of one piece, as `point_on`: from p heading a to q heading b, n units long."""
    out = []
    for i in range(n + 1):
        s = i / n
        o = []
        for k in (0, 1):
            d, m, e = q[k] - p[k], a[k] * n, b[k] * n
            c, w = 3 * d - 2 * m - e, m + e - 2 * d
            o.append(p[k] + s * (m + s * (c + s * w)))
        out.append(tuple(o))
    return out


def quarter():
    """North, a quarter turn right, then east; one point to a unit."""
    pts, at = [(0, 4096 - i) for i in range(4096)], (0, 0)
    for (dx, dy), a, b, n in (((256, -1280), 0, 1, 1314), ((768, -1024), 1, 2, 1300), ((1024, -768), 2, 3, 1300), ((1280, -256), 3, 4, 1314)):
        q = at[0] + dx, at[1] + dy
        pts += cubic(at, UNIT[a], q, UNIT[b], n)[:-1]
        at = q
    return pts + [(at[0] + i, at[1]) for i in range(4096)]


def place(track, front):
    """A vehicle's middle and heading (a unit vector), its first joint at `front`."""
    a, b = track[front], track[front - 1024]
    l = math.dist(a, b)
    return ((a[0] + b[0]) / 2 * PX, (a[1] + b[1]) / 2 * PX), ((a[0] - b[0]) / l, (a[1] - b[1]) / l)


def world(spot, x, z):
    """x across from the centre line, z back from the vehicle's middle, in model pixels."""
    (cx, cz), (hx, hz) = spot
    return cx - hz * x - hx * z, cz + hx * x - hz * z


def outline(spot, z0, z1, y, grow):
    h = t.half(y) + grow
    a, b = t.cut(z0, y) - 96 - .3, t.cut(z1, y) - 96 + .3
    return [world(spot, x, z) for x, z in ((-h, a), (h, a), (h, b), (-h, b))]


def seg(p, a, b):
    d = b[0] - a[0], b[1] - a[1]
    k = max(0, min(1, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)))
    return math.dist(p, (a[0] + k * d[0], a[1] + k * d[1]))


def apart(A, B):
    """Distance between two convex outlines; below 0 if they overlap."""
    deep = -1e9
    for P, Q in ((A, B), (B, A)):
        for i in range(4):
            e = P[(i + 1) % 4][0] - P[i][0], P[(i + 1) % 4][1] - P[i][1]
            l = math.hypot(*e)
            n = e[1] / l, -e[0] / l
            side = 1 if sum((p[0] - P[i][0]) * n[0] + (p[1] - P[i][1]) * n[1] for p in P) < 0 else -1
            deep = max(deep, min(side * ((q[0] - P[i][0]) * n[0] + (q[1] - P[i][1]) * n[1]) for q in Q))
    if deep <= 0:
        return deep
    return min(seg(p, Q[i], Q[(i + 1) % 4]) for P, Q in ((A, B), (B, A)) for p in P for i in range(4))


def worst(track, first, second, top):
    """The closest the first vehicle's tail and the second's front come, anywhere on the way."""
    best = (1e9,)
    for f in range(3000, len(track) - 10, 16):
        A, B = place(track, f), place(track, f - 1792)
        for y in range(26, top + 1, 3):
            d = apart(outline(A, *first, y, 1.2), outline(B, *second, y, 1.2))
            if d < best[0]:
                turn = math.degrees(math.acos(min(1, A[1][0] * B[1][0] + A[1][1] * B[1][1])))
                best = d, y, f, turn
    return best


def heads(track):
    """How far coupler heads part sideways at the worst place."""
    out = 0
    for f in range(3000, len(track) - 10, 16):
        A, B = place(track, f), place(track, f - 1792)
        out = max(out, math.dist(world(A, 0, t.W1 + 14 - 96), world(B, 0, t.W0 - 14 - 96)))
    return out


if __name__ == "__main__":
    tr = quarter()
    E, W = (t.Z0, t.Z1), (t.W0, t.W1)
    straight = [(0, 9000 - i) for i in range(9000)]
    for name, a, b in (("engine to wagon", E, W), ("wagon to wagon", W, W)):
        for where, k in (("straight", straight), ("curve", tr)):
            d, y, f, turn = worst(k, a, b, 65)
            print("%-16s %-9s nearest %5.1f px at height %d, %4.1f degrees between them" % (name, where, d, y, turn))
    print("coupler heads: middles at most %.1f px apart on the curve, %.1f on the straight" % (heads(tr), heads(straight)))
    import present as P, render as R                               # noqa: E401
    from PIL import Image
    lib = P.load(sys.argv[1] if len(sys.argv) > 1 else HERE.name)
    keys = ("locomotive", "cargo-wagon", *(sys.argv[2:] or ["cargo-wagon"]))
    f = worst(tr, W, W, 60)[2] + 1792

    def spot(front):
        (cx, cz), (hx, hz) = place(tr, front)
        return cx / 2, cz / 2, math.degrees(math.atan2(hx, -hz))

    qs = []
    for i, k in enumerate(keys):
        x, z, a = spot(f - 1792 * i)
        m = R.mul(R.shift(x, 0, z), R.mul(R.rotate((0, -1, 0), a, (0, 0, 0)), R.shift(-16, 0, -48)))
        qs += [(R.point(m, p), R.turn(m, u), R.turn(m, v), *r) for p, u, v, *r in lib.mesh(k, 0, None)]
    ims = []
    for cam in (R.top(3), R.iso(2)):
        c = R.render(lib, cam, qs)[0]
        im = Image.new("RGB", c.size, P.BG)
        im.paste(c.convert("RGB"), (0, 0), P.mask_of(c))
        ims.append(im)
    o = Image.new("RGB", (sum(i.width for i in ims) + 60, max(i.height for i in ims) + 40), P.BG)
    x = 20
    for i in ims:
        o.paste(i, (x, 20))
        x += i.width + 20
    out = ROOT / "local/art-directions" / lib.slug / "sheets/curve.png"
    o.save(out)
    print(out, o.size)
