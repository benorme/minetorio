"""Stone furnace: a small blast furnace. A dressed stone hearth with a mouth on
every side, a belted iron-plate stack narrowing to an open burning throat, and
a hot-blast ring round its waist."""
from kit import Model
from kit.paint import Paint
from painters import (add, bars, bolts, fill, h01, hseam, masonry, noise, ribs, run, shade, smudge, vseam)
from shapes import vcyl
from forms import cone, embers, flat_ring, throat

C = (32, 32)


def fire(f):
    """Coals below, flame above, white where the blast enters; the arch is cut by brick."""
    for y in range(f.h):
        for x in range(f.w):
            u = abs(x + .5 - f.w / 2) / (f.w / 2)
            k = 1.4 + 3.0 * (y / f.h) - 1.4 * u + 2.0 * (noise(x, y, 4, 5) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def mouth(b, d, r0=22, r1=30, y0=4, cx=32, cz=32, frame="iron", wall=None):
    """A tapping arch on side d: two jambs, a lintel, an iron sill, fire behind."""
    wall = wall or masonry(bw=9, bh=6, seed=2)
    s = 1 if d in ("south", "east") else -1

    def put(u0, u1, y0_, y1_, r0_, r1_, paint, **kw):
        a, c = sorted((s * r0_, s * r1_))
        lo, hi = ((cx + u0, y0_, cz + a), (cx + u1, y1_, cz + c)) if d in ("north", "south") else ((cx + a, y0_, cz + u0), (cx + c, y1_, cz + u1))
        return b.box(lo, hi, paint, **kw)
    put(-11, -7, y0, y0 + 20, r0, r1, wall), put(7, 11, y0, y0 + 20, r0, r1, wall)
    put(-11, 11, y0 + 20, y0 + 26, r0, r1, wall, **{d: wall + shade(3, 3, 16, 3, -1.6)}, up=fill("stone", .3))
    put(-7, 7, y0 + 18, y0 + 20, r1 - 2, r1 - 1, fill(frame, .5) + bolts(y=0, pitch=3))
    put(-7, 7, y0, y0 + 3, r0, r1 + 1, fill(frame, .4) + bolts(y=1, pitch=4), up=fill(frame, .2) + smudge(7, 3, 7, 5, -1.4))
    put(-7, 7, y0 + 3, y0 + 20, r0, r1 - 4, None, **{d: Paint(fire)})


def furnace():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    b.box((2, 0, 2), (62, 4, 62), masonry(bh=9, seed=3), up=fill("stone", -.3) + smudge(30, 30, 34, 34, -1.0))
    # hearth
    vcyl(b, C, 25, 4, 34, masonry(bw=10, bh=10), fill("stone", .4) + smudge(25, 25, 25, 25, -1.2))
    for d in ("north", "east", "south", "west"):
        mouth(b, d)
    # plate stack: a straight belly, then the taper
    sh = fill("oxide", .3) + vseam(12, 44, 76, 108) + bolts(y=1, pitch=4) + bolts(x=14, pitch=4) + bolts(x=78, pitch=4)
    vcyl(b, C, 20, 34, 66, sh + hseam(16) + bolts(y=14, pitch=4) + bars(1, 69, 6, 3, 7) + bars(1, 5, 6, 3, 7) + run(40, 17, 13) + run(84, 17, 12, w=2) + run(118, 17, 10) + run(8, 17, 13))
    flat_ring(b, C, 22, 19, 66, up=fill("iron", .4)), cone(b, C, 22, 22, 62, 66, fill("iron", .4) + bolts(y=1, pitch=5, d=1.6), core=False), flat_ring(b, C, 22, 19, 62, down=fill("iron", -1.4))
    cone(b, C, 20, 12, 66, 84, fill("oxide", .5) + vseam(*range(8, 128, 16)) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + smudge(64, 0, 200, 11, -1.4))
    # hot-blast ring with its downcomers and peep sights
    cone(b, C, 26, 26, 39, 45, fill("iron", .3) + hseam(4) + ribs(20, 2, .8, start=9), core=False)
    flat_ring(b, C, 26, 19, 45, up=fill("iron", .5) + smudge(26, 26, 26, 26, -.5)), flat_ring(b, C, 26, 19, 39, down=fill("iron", -1))
    for x, z in ((12, 12), (48, 12), (12, 48), (48, 48)):
        b.box((x, 30, z), (x + 4, 41, z + 4), fill("iron", .5) + bolts(y=6, pitch=2, start=1), down=fill("fire", 0))
        b.box((x + (4 if x < 32 else -4), 31, z + (4 if z < 32 else -4)), (x + (8 if x < 32 else 0), 35, z + (8 if z < 32 else 0)), fill("iron", .1))
    # open throat
    throat(b, C, 12, 83, 95, fill("iron", .4) + hseam(6) + bolts(y=2, pitch=4) + bolts(y=9, pitch=4) + smudge(40, 0, 90, 10, -1.5), fill("iron", .9), embers(), wall=2, deep=4)
    # blower in one corner, coal in another
    b.box((50, 4, 3), (61, 16, 14), fill("iron", .2) + bolts(y=1, pitch=3), east=fill("iron", .2) + smudge(5, 6, 5, 5, -3) + bolts(y=1, pitch=3))
    b.box((53, 16, 6), (58, 42, 11), fill("iron", .5) + hseam(8) + bolts(y=10, pitch=3)), b.box((45, 39, 6), (53, 44, 11), fill("iron", .4))
    b.box((3, 4, 50), (13, 11, 61), fill("timber", .3), up=fill("oil", 0) + Paint(lambda f: [add(f, x, y, 3 * h01(x, y, 3)) for y in range(f.h) for x in range(f.w)] and None))
    return m


def models():
    return [furnace()]
