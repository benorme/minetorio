"""Electric mining drill: a rotary rig under a braced derrick. The legs lean in
over an open pit where a toothed reamer turns; the ore leaves north on a short
conveyor under a floodlight."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING, T, add, bars, bolts, box, chequer, coat, door, fill, grate, h01, hazard, hseam, light, louvre, noise, pool, ribs, run,
                      shade, slots, smudge, text, vseam, worn)
from shapes import beam, cone, handrail, hcyl, lamp, ladder_at, ring, ring_cap, vcyl


def pit(f):
    """The hole: broken ground falling away to black."""
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) / (f.w / 2)
            k = 1.2 * (h01(x // 2, y // 2, 5) - .5) + 2.6 * (r - .75)
            f.set(x, y, T("dirt", k) if k > -1.6 else T("oil", 0))


def gear(r, n, m="yellow", d=.3, hub=8, arms=6):
    """A bull gear seen flat: toothed rim, painted spokes, open between."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                q, a = math.hypot(dx, dy), math.atan2(dy, dx)
                if q > r or (q > r - 2.5 and math.sin(a * n) < -.2):
                    f.set(x, y, None)
                elif q > r - 3:
                    f.set(x, y, T("steel", .9))
                elif q > r - 7:
                    f.set(x, y, T(m, d - (.9 if q < r - 6 else 0)))
                elif q < hub:
                    f.set(x, y, T("char", .8 if q < hub - 1 else 1.6))
                else:
                    s = abs(math.sin(a * arms / 2)) * q
                    f.set(x, y, T(m, d - .2) if s < 3.2 else T("char", -1.2) if s < 4.4 else None)
    return Paint(fn)


def flight(f):
    """A screw flight round the stem: bright edge, dark hollow."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y + x * 14 / f.w) % 14
            f.set(x, y, T("steel", 1.8 if k < 2 else .3 if k < 4 else -.8 if k < 6 else -2.2 if k < 11 else -1.3))


def conveyor(b, x0, x1, z0, z1, y0, y1, m="yellow"):
    """Discharge conveyor to the north: belt between painted skirts, falling from y0 at z0's far end to y1 at the lip."""
    w = x1 - x0
    belt = Paint(lambda f: [f.set(x, y, T("rubber", (1.6 if (y + abs(x - f.w / 2) * .8) % 8 < 2 else .4) if 1 < x < f.w - 2 else -1)) if h01(x // 2, y // 2, 8) < .74 else f.set(x, y, T("dirt", 1.6 * h01(x, y, 4)))
                             for y in range(f.h) for x in range(f.w)] and None)
    b.box((x0, y1 - 6, z0), (x1, y1, z1), fill("char", 0), up=belt, north=hazard(0, 0, w, 6))
    for x in (x0 - 4, x1):
        b.box((x, y1 - 8, z0), (x + 4, y1 + 6, z1), fill(m, .1) + hseam(6), up=fill(m, .6))


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    A = (48, 47)
    # skid frame round an open pit
    b.box((2, 0, 2), (94, 1, 94), None, up=fill("dirt", -.5) + Paint(lambda f: [add(f, x, y, 1.6 * (h01(x // 2, y // 2, 3) - .5)) for y in range(f.h) for x in range(f.w)] and None))
    b.box((20, 1, 19), (76, 2, 75), None, up=Paint(pit))
    ch = fill("char", -.1) + shade(0, 1, 99, 5, -.9) + bolts(y=4, pitch=10, d=1.8)
    for lo, hi in (((2, 0, 2), (18, 9, 94)), ((78, 0, 2), (94, 9, 94)), ((18, 0, 76), (78, 9, 94)), ((18, 0, 2), (34, 9, 18)), ((62, 0, 2), (78, 9, 18))):
        b.box(lo, hi, ch, up=fill("char", .1) + chequer() + smudge(0, 0, 12, 12, -1, "oil"))
    # collar: a steel throat round the hole
    ring(b, A, 30, 25, 6, 14, fill("char", .3) + bolts(y=2, pitch=6) + ribs(12, 2, .7), worn("yellow", .3) + bolts(y=2, pitch=6) + pool(30, 4, 26, 1.2, 16), inner=fill("rust", -.4) + smudge(0, 8, 90, 7, -1.5))
    conveyor(b, 38, 58, 1, 26, 0, 14)
    # derrick: four leaning legs, girts and one brace a side
    leg = coat("yellow", .5, .2, seed=2, ragged=10) + bolts(x=1, pitch=9) + bolts(x=-2, pitch=9, start=6)
    foot, head, y0, y1 = 40, 9, 9, 116
    at_ = lambda y: foot + (head - foot) * (y - y0) / (y1 - y0)   # noqa: E731
    P = lambda sx, sz, y: (48 + sx * at_(y), y, 48 + sz * at_(y))  # noqa: E731
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(b, P(sx, sz, y0), P(sx, sz, y1), 7, leg)
            b.box((round(48 + sx * 40) - 6, 9, round(48 + sz * 40) - 6), (round(48 + sx * 40) + 6, 13, round(48 + sz * 40) + 6), fill("char", .6) + bolts(y=1, pitch=4))
    gt = fill("char", .5)
    for y in (46, 80):
        for s in (-1, 1):
            beam(b, P(-1, s, y), P(1, s, y), 4, gt), beam(b, P(s, -1, y), P(s, 1, y), 4, gt)
    br = fill("char", .6)
    for (ya, yb) in ((14, 45), (47, 79)):
        for a, c in (((1, 1), (-1, 1)), ((-1, 1), (-1, -1)), ((1, -1), (1, 1)))[:3]:
            beam(b, P(*a, ya if ya > 20 else 14), P(*c, yb), 2, br)
    # crown block with its sheave, floodlights looking down the discharge side
    cr = fill("yellow", .3) + hseam(2) + bolts(y=6, pitch=5)
    b.box((35, 115, 35), (61, 125, 61), cr + bars(2, 5, 3, 3, 5), up=worn("yellow", .4, seed=3) + shade(6, 6, 14, 14, -1.4) + bolts(y=2, pitch=5) + pool(13, 13, 20, 1.2))
    hcyl(b, "x", (126, 48), 5, 43, 53, lambda a: ("steel", .8 if a in (0, 1, 8, 9) else -1.2), (fill("steel", -.2), fill("steel", -.2)), n=8)
    lamp(b, (38, 109, 31), (58, 113, 35))
    # power house across the south, roof in family paint
    h = coat("yellow", .42, .2, seed=5) + hseam(4)
    b.box((14, 9, 74), (82, 37, 93), h, south=h + vseam(22, 45) + louvre(3, 9, 16, 14) + door(26, 6, 15, 21) + louvre(49, 9, 16, 14) + run(23, 4, 14) + text("03", 28, 0 + 1),
          up=worn("yellow", .4, seed=6) + vseam(22, 45) + bolts(y=1, pitch=6) + bars(2, 5, 6) + pool(34, 0, 34, 1.0, 14))
    b.box((50, 37, 78), (76, 43, 90), fill("char", .3) + louvre(1, 1, 24, 4), up=fill("char", .5) + slots((.6, -1.6), "v"))
    for x in (30, 40):
        vcyl(b, (x, 85), 3, 37, 58, fill("rust", -.8) + smudge(10, 0, 40, 12, -2), fill("oil", -.6), n=8)
    lamp(b, (22, 26, 93), (30, 28, 95)), lamp(b, (62, 26, 93), (70, 28, 95))
    # rotary table: the bull gear that is seen turning from above, and the string
    t = m.part("table", anim=anim("spin", (A[0], 0, A[1]), (0, 1, 0), "work", scale=240))
    t.box((A[0] - 23, 21, A[1] - 23), (A[0] + 23, 22, A[1] + 23), gear(22.5, 28), only=("up", "down"), solid=False)
    vcyl(t, A, 17, 3, 19, Paint(lambda f: [f.set(x, y, T("steel", 1.4 if (x + y) % 9 < 2 else -.2 if (x + y) % 9 < 5 else -2.2)) for y in range(f.h) for x in range(f.w)] and None), fill("char", 0), n=8, rim=False)
    vcyl(t, A, 5, 22, 96, Paint(flight), n=8)
    hd = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-12, rate=1, wave="tri"))
    s = fill("char", .5) + bolts(y=2, pitch=5) + hseam(6)
    hd.box((37, 78, 37), (59, 94, 58), s + louvre(4, 8, 14, 6), up=fill("yellow", .3) + bolts(y=2, pitch=5))
    return m


def models():
    return [drill()]
