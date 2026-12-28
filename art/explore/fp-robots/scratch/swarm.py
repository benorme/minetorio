"""A hundred robots over the small factory with two roboports: at an angle, from
straight above, from high up, and from a player's eyes; and docked in the roboport."""
import math, random, sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import layout as L, present as P, render as R
from PIL import Image
OUT = ROOT / "local/art-directions/fp-robots/sheets"
lib, port = P.load("fp-robots"), P.load("fp-roboport-b")
B = 8                                           # units to a block
LOG, CON = "logistic-robot", "construction-robot"


def fly(n, sh, x, y, z, yaw=0, pose=None, roll=0):
    """A robot's middle at x, z and its feet at y, all in blocks; yaw in degrees clockwise from north."""
    t = R.mul(R.shift(x * B, y * B, z * B), R.mul(R.rotate((0, -1, 0), yaw, (0, 0, 0)), R.shift(-8, 0, -8)))
    if roll:                                    # nose down into the wind
        t = R.mul(R.shift(x * B, y * B, z * B), R.mul(R.rotate((0, -1, 0), yaw, (0, 0, 0)), R.mul(R.rotate((1, 0, 0), -roll, (0, 4, 0)), R.shift(-8, 0, -8))))
    return [(R.point(t, p), R.turn(t, u), R.turn(t, v), *r) for p, u, v, *r in lib.mesh(n, sh, pose)]


def swarm(count=100, seed=4, area=(1, 1, 55, 41), high=(8, 13)):
    rnd, out = random.Random(seed), []
    while len(out) < count:
        k = len(out)
        n = CON if k % 3 == 2 else LOG
        x, z = rnd.uniform(area[0], area[2]), rnd.uniform(area[1], area[3])
        if any((x - o[2]) ** 2 + (z - o[4]) ** 2 < 5 for o in out):
            continue
        out.append((n, 3 if n == LOG and k % 2 else 0, x, rnd.uniform(*high), z, rnd.choice((0, 45, 90, 135, 180, 225, 270, 315)) + rnd.uniform(-12, 12),
                    {"progress": 0 if n == CON or not k % 2 else 1, "work": rnd.random()}, 8))
    return out


def world():
    pl = P.small_factory(lib)
    extra = [q for at in ((22, 14), (13.0, 17.5)) for q in []]
    ports = [("roboport", (22, 14)), ("roboport", (0, 1))]
    return pl, [q for n, at in ports for q in R.placed(port.mesh(n), 4, 4, at)] + extra


def iso(k=2, far=False):
    pl, ports = world()
    (w, d), up = pl.size, 330
    cam = R.iso(k).to(d * 32 * k + 20, up * k // 2)
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up * k // 2 + 20)
    c.quads(lib, cam, P.ground_quads(lib, pl.key, pl.kind, 0, 0, w, d, dark=pl.dark) + pl.extra)
    for n, at, dr, sh, pose in pl.items:
        R.place(c, lib, cam, n, at, dr, sh, pose, exact=True)
    c.quads(port, cam, ports)
    for b in swarm():
        c.quads(lib, cam, fly(b[0], 1 if far else b[1], *b[2:]))
    return c.image(P.BG)


def top(s, far):
    pl, ports = world()
    (w, d) = pl.size
    cam = R.top(s)
    c = R.Canvas(round(w * 16 * s), round(d * 16 * s))
    c.quads(lib, cam, P.ground_quads(lib, pl.key, pl.kind, 0, 0, w, d, dark=pl.dark) + P.group(lib, pl.items)).quads(port, cam, ports)
    for b in swarm():
        c.quads(lib, cam, fly(b[0], 1 if far else b[1], *b[2:]))
    return c.image(P.BG)


def eye(pos, yaw, pitch, w=1600, h=900, fov=70, near=24, bots=None, night=False):
    pl, ports = world()
    (sw, sd), reach = pl.size, 48
    c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
    p = pos[0] * B, pos[1] * B, pos[2] * B
    e = R.Eye(w, h, p, yaw, pitch, fov)
    c.quads(lib, e, P.group(lib, pl.items) + pl.extra + P.ground_quads(lib, pl.key + "e", pl.kind, -reach, -reach, sw + reach, sd + reach, dark=pl.dark)).quads(port, e, ports)
    for b in (swarm() if bots is None else bots):
        far = math.dist((b[2], b[3], b[4]), pos) > near
        c.quads(lib, e, fly(b[0], 1 if far else b[1], *b[2:]))
    return c.night((40, 60, 90)) if night else c.image()


def cells(facing_yaw=26, w=1500, h=1000, dist=6.4):
    """The roboport's own hive with real folded robots in its cells, more hovering over the rings and leaving."""
    qs = R.placed(port.mesh("roboport"), 4, 4, (4, 4))
    # drop the painted noses and stand-ins: keep the hive, put ours in every other cell
    e = R.Eye(w, h, (12 * B + 2.2 * B, 3.1 * B, 14.9 * B + 2.0 * B), -14, 3, 62)
    c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
    c.quads(port, e, [q for q in qs if not standin(q)])
    c.quads(lib, e, P.ground_quads(lib, "cells", lambda x, z: "grass", -20, -20, 40, 40) + P.person(lib, 3.2, 8.6))
    ox, oz = 8, 8                               # the roboport's corner, in blocks
    for r, y in enumerate((10, 22, 34, 46)):
        for k, x in enumerate((37, 51, 65, 79)):
            if (r, k) in ((0, 2), (2, 1), (3, 3)):
                continue
            n = CON if (r + k) % 2 else LOG
            c.quads(lib, e, fly(n, 2, ox + (x + 6) / 16, y / 16, oz + (88 if (r, k) != (1, 2) else 96) / 16, 180))
            m = LOG if (r + k) % 2 else CON
            z = 128 - x - 6
            c.quads(lib, e, fly(m, 2, ox + 88 / 16, y / 16, oz + z / 16, 90))
    c.quads(lib, e, fly(LOG, 0, ox + 108 / 16, 78 / 16, oz + 108 / 16, 200, {"progress": 0}))
    c.quads(lib, e, fly(CON, 0, ox + 20 / 16, 78 / 16, oz + 108 / 16, 160))
    c.quads(lib, e, fly(LOG, 3, 12.0, 4.4, 16.6, 170, None, 6))
    c.quads(lib, e, fly(CON, 0, 17.2, 2.6, 15.6, 215, {"progress": 1}))
    return c.image()


def standin(q):
    """The roboport's own robots, by place: noses in the cells, the four backing out, the two over the rings."""
    p, u, v, w, h, *_ = q
    m = [(p[i] + u[i] * w / 2 + v[i] * h / 2) * 2 - 128 * (i != 1) for i in range(3)]     # its middle, in the model's pixels
    x, y, z = m
    if y > RING_TOP and math.hypot(abs(x - 64) - 44, abs(z - 64) - 44) < 14:
        return True
    a = max(abs(x - 64), abs(z - 64))
    return 8 < y < 56 and w <= 10 and h <= 10 and a > 27.5 and not (max(abs(x - 64), abs(z - 64)) < 29.2 and w <= 2)


RING_TOP = 78.6
WHAT = {
    "iso": lambda: iso(2), "top": lambda: top(4, False), "far": lambda: top(1, True),
    "eye": lambda: eye((22, 1.6, 24), 25, 24), "eye2": lambda: eye((38, 1.6, 40), 330, 12), "cells": cells,
    "high": lambda: iso(1, True)}
for n in sys.argv[1:] or ("iso", "top", "far", "eye", "eye2", "cells", "high"):
    im = WHAT[n]()
    im.save(OUT / ("look-%s.png" % n))
    print(n, im.size, flush=True)
