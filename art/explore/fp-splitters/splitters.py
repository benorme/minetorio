"""Splitters: a swing-gate belt diverter. An open-topped plate box stands over
two strands; at the exit end a pivot carries the gate, which swings across both
strands over a polished transfer plate. The gate drive is what changes by era:
a tumbler weight, a pair of air rams, twin servo gates, a plough on a linear motor."""
import painters
from conveyors import HI, LO, TOP, rubber as approved
from kit import Model, anim, belt
from kit.paint import Paint, hash_
from painters import NOTHING, T, add, bars, bolts, box, brushed, fill, hazard, light, pocket, polish, shade
from shapes import hcyl, vcyl

NAMES = ("splitter", "fast-splitter", "express-splitter", "turbo-splitter")
painters.ERA.update(zip(NAMES, (painters.EARLY, painters.MIDDLE, painters.LATE, painters.LATE)))
Z0, Z1, WALL, H0, H1 = 5, 27, 5, 19, 26          # the box, and the headers over its two mouths
PX, PZ = 32, 8                                    # the gate's pivot


def rubber(tier):
    """The belts' own rubber: tiers 1 and 3 as approved, 2 and 4 as `fp-belt-tiers` draws them."""
    if tier % 2:
        return approved(16 if tier == 1 else 8)
    W = HI - LO

    def texel(lat, s):
        i, k, a, t = int(lat), int(s) % 32, abs(lat - W / 2), 1
        q = (s + a * (.8 if tier == 2 else 1.7)) % 16
        if 2 < lat < W - 2 and (q < 2 or tier == 2 and 4 <= q < 6):
            t = 3
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1
        if lat < 1 or lat > W - 1:
            t = 0
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def fins(along):
    """Stator fins, as the turbo belt wears them."""
    return Paint(lambda f: [f.set(x, y, T("char", (1.8, .6, -2)[(x if along == "x" else y) % 3])) for y in range(f.h) for x in range(f.w)])


def marks(tier, late):
    """The belts' own tier mark: bars across the top flange."""
    def fn(f):
        n, w = tier, 2 if tier == 1 else 1
        y = (f.h - (3 * n - (3 - w))) // 2
        for k in range(n):
            f.rect(0, y + 3 * k, f.w, w, T("ink" if late else "stencil", 0))
    return Paint(fn)


def channel(tier):
    """Rail ends, in each belt's own section: a pinned coupling plate, a pressed
    channel under a galvanised cap, a closed skirt, a hull on a black plinth."""
    late = tier > 2

    def welded(f):
        f.rect(0, 0, f.w, f.h, T("char", 0))
        for x in range(f.w):
            f.set(x, 0, T("galv", -.3)), f.set(x, 1, T("galv", -1.2)), add(f, x, 2, -1.6)
            add(f, x, f.h - 1, .8), add(f, x, f.h - 2, -.8)
    if tier == 2:
        return Paint(welded)

    def hull(f):
        brushed(-.7, "h")(f)
        for x in range(f.w):
            add(f, x, 1, -1.4), add(f, x, f.h - 3, .8)
            f.rect(x, f.h - 2, 1, 2, T("graphite", -.6))
    if tier == 4:
        return Paint(hull)

    def fn(f):
        for x in range(f.w):
            if late:
                add(f, x, 1, -1.6), add(f, x, f.h - 1, -2), add(f, x, f.h - 2, -1)
            else:
                f.rect(x, 1, 1, f.h - 2, T("steel", -1.4)), f.set(x, 1, T("steel", -.5))
                add(f, x, 0, .8), add(f, x, f.h - 1, .7)
        if not late:
            f.set(f.w // 2, 3, T("steel", 1.4)), f.set(f.w // 2, 6, T("ink", 0))
    return (brushed(-1.4, "h") if late else fill("char", 0)) + Paint(fn)


def blade(tier):
    """A worn gate: bright where stock rubs, striped along its upper edge."""
    m = "steel" if tier < 3 else "stainless"
    return fill(m, .3) + shade(0, 7, 64, 2, -.9) + hazard(0, 0, 64, 2, 3)


def gate(m, name, x, r, tier, rate, tiller=None, turn=50):
    g = m.part(name, anim=anim("swing", (x, 0, PZ), (0, 1, 0), "work", scale=2 * turn, offset=-turn, rate=rate, wave="tri"))
    g.box((x - 1, 11, PZ + 1), (x + 1, 20, PZ + r), blade(tier), up=fill("steel", .9))
    g.box((x - 2, 11, PZ - 2), (x + 2, H1 + 1, PZ + 2), fill("steel", -.6), only=("north", "south", "east", "west"))
    if tiller:
        tiller(g)
    return g


def splitter(tier):
    late, name = tier > 2, NAMES[tier - 1]
    m = Model(name, (2, 1), res=32, contact=0, pose={"work": 0})
    belt.strips(m, rubber(tier), LO, HI, ())
    m.attach["item_y"] = TOP
    for i in (0, 32):
        m.part("surface_%d" % i, strip="straight").box((i + LO, TOP - 1, 0), (i + HI, TOP, 32), None, up=NOTHING)
    p = m.part("frame")
    body = brushed(-1.0, "h") if late else fill("char", .2)
    lip = brushed(-.4 if tier == 3 else .1, "v") if late else fill("char", .6) if tier == 1 else fill("galv", -.5) + shade(0, 0, 64, 1, .5)

    # the strands, exactly the belts' section, running on out of both mouths
    for z, end in ((0, "north"), (Z1, "south")):
        for x in (2, 27, 34, 59):
            y0, y1 = ((3, 12), (2, 14), (0, 15), (0, 15))[tier - 1]
            p.box((x, y0, z), (x + 3, y1, z + 5), channel(tier), up=lip, only=("up", "east", "west", end)).facet = "lrtb"
            if tier == 1:
                a = x - 1 if x in (2, 34) else x
                p.box((a, 12, z), (a + 4, 13, z + 5), fill("char", .5), up=fill("char", .7), only=("up", "east", "west", end)).facet = "lrtb"
        for x in (LO, 32 + LO):
            p.box((x, 1, z), (x + 22, TOP, z + 5), fill("rubber", -1.5), only=(end,))
    # transfer plate between them, polished by what crosses it
    p.box((27, 2, Z0), (37, TOP, Z1), fill("char", -1), up=fill("steel", .2) + polish(1, 5, 8, 13, .6) + bolts(y=1, pitch=7, start=1) + bolts(y=-2, pitch=7, start=1), only=("up", "north", "south"))

    # cheeks and headers: the wide box
    def cheek(f):
        for x in range(f.w):
            add(f, x, 0, .8), add(f, x, H1 - H0, -1.2), add(f, x, H1 - H0 + 1, .5)
        for x in (3, f.w - 4) if not late else ():
            for y in range(6, f.h - 8):
                add(f, x, y, .7), add(f, x + 1, y, -1.3)
    c = body + Paint(cheek) + bars(tier, 11 - (5 * tier - 2) // 2 if not late else 11 - (3 * tier - 1) // 2, 8, 3 if not late else 2, 6, 2 if not late else 1, "ink" if late else "stencil", .2)
    c += pocket(7, y=18, w=8, h=3)
    if late:
        c += light(6, 2, 10, 1, "cold", 5) + (Paint(lambda f: f.rect(0, f.h - 2, f.w, 2, T("graphite", -.6))) if tier == 4 else NOTHING)
    else:
        c += bolts(y=2, pitch=5, start=3)
    for x0, x1 in ((0, WALL), (64 - WALL, 64)):
        p.box((x0, 0, Z0), (x1, H1, Z1), body, east=c, west=c, up=lip + marks(tier, late))
    web = body + Paint(lambda f: [add(f, x, y, v) for x in range(f.w) for y, v in ((0, .8), (1, -1), (f.h - 1, -.8))] and None)
    front = web + (bolts(y=2, pitch=6, start=3) if not late else light(4, 2, 8, 1, "cold", 5) + light(42, 2, 8, 1, "cold", 5))
    for z in (Z0, Z1 - 4):
        p.box((WALL, H0, z), (64 - WALL, H1, z + 4), web, north=front, south=front, up=lip, down=fill("char", -2), only=("up", "down", "north", "south"))
    p.box((30, TOP, Z0), (34, H0, Z0 + 2), body, only=("north", "south", "east", "west"))
    if not late:
        for x in (9, 55):
            p.box((x - 2, H1, Z1 - 3), (x + 2, H1 + 4, Z1 - 1), fill("char", 1.2) + box(1, 1, 2, 2, "ink", 0), up=fill("char", 1.7), east=fill("char", .8), west=fill("char", .8))    # lifting eyes
    DRIVE[tier](m, p, body, lip)
    return m


def tumbler(m, p, body, lip):
    """Early: a geared motor throws the gate; a cast weight on the tiller holds it over."""
    p.box((25, H1, 3), (39, 31, 13), fill("iron", .3) + bolts(y=1, pitch=4, start=2), up=fill("iron", .5) + bolts(y=1, pitch=5) + bolts(y=-2, pitch=5))
    hcyl(p, "x", (31, 8), 4, 39, 54, lambda a: ("char", (.9, -.7)[a % 2] if 2 < a < 11 else .4), (fill("char", 0), fill("char", .2) + shade(3, 3, 2, 2, -2)), n=8)
    p.box((42, H1, 5), (50, 28, 11), fill("iron", 0), only=("north", "south", "east", "west"))

    def arm(g):
        g.box((30, 32, 6), (34, 34, 24), fill("steel", 0), up=fill("steel", .4))
        g.box((29, 31, 5), (35, 35, 11), fill("iron", .8))
        vcyl(g, (32, 21), 5, 31, 38, fill("iron", .8) + shade(0, 0, 64, 1, .9) + shade(0, 3, 64, 1, -1.2), fill("iron", 1) + box(3, 3, 4, 4, "steel", .4), n=8, rim=False)
    gate(m, "gate", PX, 21, 1, 1, arm)


def rams(m, p, body, lip):
    """Middle: two air rams, nose to nose, shove one yoke."""
    for a, b in ((7, 23), (41, 57)):
        hcyl(p, "x", (30, 7), 4, a, b, lambda k: ("galv", -.8 if k in (2, 13) else .3), (fill("char", .4), fill("char", .4)), n=8)
        for x in (a + 1, b - 4):
            p.box((x, H1, 4), (x + 3, 31, 10), fill("char", .3), only=("north", "south", "east", "west"))
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=10, offset=-5, rate=1.5, wave="tri"))
    r.box((18, 29, 6), (46, 31, 8), fill("steel", 1.6), only=("up", "north", "south"))
    r.box((28, 27, 4), (36, 33, 11), fill("steel", -.8) + bolts(y=1, pitch=5, start=1))

    def arm(g):
        g.box((30, 33, 6), (34, 35, 22), fill("steel", 0), up=fill("steel", .2) + hazard(0, 10, 4, 6, 3))
    gate(m, "gate", PX, 21, 2, 1.5, arm)


def servos(m, p, body, lip):
    """Late: two gates in step, each on its own servo drum, make a channel across."""
    p.box((14, H1, 4), (50, 28, 13), fill("graphite", .6), up=fill("graphite", .9))
    for x in (22, 42):
        vcyl(p, (x, PZ), 5, 28, 34, fill("graphite", 1) + shade(0, 2, 64, 1, -1.5) + light(0, 3, 64, 1, "cold", 5), fill("stainless", -.6) + shade(3, 3, 4, 4, -1.4), n=8, rim=False)
        gate(m, "gate_%d" % x, x, 19, 3, 2,
             lambda g, x=x: g.box((x - 2, 34, PZ - 3), (x + 2, 36, PZ + 13), fill("stainless", -.4), up=fill("stainless", .2) + hazard(0, 12, 4, 4, 3)))


def plough(m, p, body, lip):
    """Last: a V plough hung from a linear motor beam, thrown from side to side."""
    for x in (0, 60):
        p.box((x, H1, 11), (x + 4, 32, 21), body, only=("north", "south", "east", "west"))
    rail_ = fill("graphite", .7) + light(3, 2, 58, 1, "cold", 5)
    p.box((0, 32, 13), (64, 37, 19), fill("graphite", .6), north=rail_, south=rail_, up=fins("x"), down=fill("graphite", -1))
    g = m.part("plough", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=22, offset=-11, rate=3, wave="tri"))
    g.box((26, 30, 11), (38, 39, 21), brushed(-.2), up=brushed(.2) + hazard(0, 0, 12, 2, 3) + hazard(0, 8, 12, 2, 3))
    g.box((30, 19, 14), (34, 30, 18), fill("graphite", 1), only=("north", "south", "east", "west"))
    for s in (1, -1):
        g.box((31, 11, 3), (33, 19, 25), blade(4), up=fill("steel", 1.2), rot=("y", s * 42, (32, 11, 24)))


DRIVE = {1: tumbler, 2: rams, 3: servos, 4: plough}


def models():
    return [splitter(t) for t in (1, 2, 3, 4)]
