"""Rail: panel track, the trestle that lifts it, and what stands beside it."""
import math
import painters
from kit import anim, Model
from kit.paint import Paint
from painters import add, bolts, box, chequer, door, fill, finish, frame, h01, hseam, ladder, louvre, pocket, recess, shade, smudge, T, text, Wear
from shapes import lug, sheet, skid, strut
from palette import PALETTE
from functools import lru_cache


# ==== straight-rail ==== from bw-field/rail.py
# Straight track: portable panels on pressed-steel sleepers.

RAIL, TOP, R = (18, 43), 11, 7                                   # west edge of each rail head, rail top, wheel radius


def track():
    m = Model("straight-rail", (2, 2), "none", res=32, contact=0)
    b = m.part("track")

    def stones(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                if e < 5 and h01(x // 2, y // 2, 3) > .25 + e * .16:
                    f.set(x, y, None)
                    continue
                s = (y % 16)
                f.set(x, y, T("concrete", -1.1 + 1.7 * (h01(x // 2 + (y // 2 % 2), y // 2, 6) - .5) - (.8 if 12 < x < f.w - 12 and s in (0, 11) else 0) - (.5 if abs(x - f.w / 2) < 12 else 0)))
    b.box((2, 0, 0), (62, 2, 64), None, up=Paint(stones), solid=False).facet = "lrtb"
    for z in range(3, 64, 16):                                   # pressed steel troughs, shoulders turned down
        sl = fill("char", -.5) + smudge(25, 5, 17, 6, -1.4, "rust") + box(6, 1, 9, 7, "rust", -.9) + box(-7, 1, 9, 7, "rust", -.9) + bolts(y=2, pitch=3, start=6) + shade(0, 4, 60, 1, .6)
        q = b.box((7, 1, z), (57, 5, z + 10), fill("char", -1.2), up=sl, east=fill("char", -.4), west=fill("char", -.4))
        q.facet = "lr"
    for x in RAIL:
        web = fill("rust", -.6) + shade(0, 0, 64, 1, .8) + shade(0, 1, 64, 1, -1.2) + box(27, 2, 10, 3, "char", .2) + bolts(y=3, pitch=3, start=28)
        q = b.box((x - 2, 5, 0), (x + 5, 6, 64), None, up=fill("rust", -.3), solid=False)
        q.facet = "lrtb"
        q = b.box((x, 5, 0), (x + 3, TOP, 64), fill("rust", -.8), east=web, west=web, up=fill("steel", .9) + shade(0, 0, 1, 64, -1.6) + Paint(lambda f: [add(f, i, 31, -2) for i in range(3)] and None))
        q.facet = "lrtb"
    return m


# ==== rail-support ==== from fp-rail-support/trestle.py
# Rail support: a unit trestle, two bolted steel bents side by side.
#
# The track runs north. Each bent stands across it: a channel sill, two raking
# legs, one cross of bracing and a red crosshead wider than the deck. Two pairs of
# shores run out along the track, so the plan is a plus and all four corners of
# the footprint stay open. The deck sits on two corbels, one under each rail, at
# y = TOP. Every foot is a base plate and a screw jack on bare ground.

C, TOP_SUPPORT = 48, 80                                                  # the middle of the footprint; underside of the deck
SILL, CAP = 16, 64                                               # top of the sill, underside of the crosshead
BENTS = (38, 58)                                                 # the two bents, by their middles
RAILS = (36, 60)                                                 # middles of the rails overhead
FOOT, HEAD = 37, 20                                              # half spread of the legs at the sill and at the crosshead
FIVE = ("up", "north", "south", "east", "west")                   # nobody gets under it
RED = lambda d=.1: fill("railred", d)                            # noqa: E731


def section(m="char", d=.2, n=0):
    """The open side of a rolled column: two flange edges, a dark web between."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                f.set(x, y, T(m, d + (1.1 if e == 0 else .3 if e == 1 else -1.5 if x == 2 else -1)))
        for y in ([f.h // 2] if n else []):                      # splice plate, eight bolts
            for j in range(-5, 5):
                for x in range(1, f.w - 1):
                    f.set(x, y + j, T(m, d + (.9 if j == -5 else -.6 if j == 4 else .4)))
                    if x in (2, f.w - 3) and j in (-3, -1, 1, 3):
                        f.set(x, y + j, T("steel", .6))
    return Paint(fn)


def flange(m="char", d=.3, splice=True):
    """The flat side of the same column."""
    def fn(f):
        fill(m, d)(f)
        for y in range(f.h):
            add(f, 0, y, .5), add(f, f.w - 1, y, -.5)
        if splice:
            for j in range(-5, 5):
                for x in range(f.w):
                    add(f, x, f.h // 2 + j, .7 if j == -5 else -1 if j == 4 else .3)
                    if x in (1, f.w - 2) and j in (-3, -1, 1, 3):
                        f.set(x, f.h // 2 + j, T("steel", .6))
    return Paint(fn)


def beam(m, d=0, every=0):
    """A rolled beam from the side: lit top flange, its shadow, web, bottom flange."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                v = .7 if y == 0 else .2 if y == 1 else -1.3 if y == 2 else .4 if y == f.h - 2 else -.2 if y == f.h - 1 else -.5
                f.set(x, y, T(m, d + v))
        for x in range(every // 2, f.w - 1, every) if every else ():        # web stiffeners
            for y in range(2, f.h - 2):
                f.set(x, y, T(m, d + .5)), f.set(x + 1, y, T(m, d - 1.4))
    return Paint(fn)


def screw(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", (.5 if y % 2 else -1.3) + (.3 if x == 1 else -.6 if x == f.w - 1 else 0)))


def foot(b, x0, z0, x1, z1, *jacks):
    """A spread base plate, ribbed, with a screw jack or two standing on it."""
    b.box((x0, 0, z0), (x1, 3, z1), fill("char", 0) + shade(0, 0, 99, 1, .8), up=fill("char", .1) + frame("char", .5, 1) + bolts(y=2, pitch=6, start=3) + bolts(y=-4, pitch=6, start=3))
    for x, z in jacks:
        b.box((x - 3, 3, z - 3), (x + 3, 9, z + 3), Paint(screw), only=("north", "south", "east", "west"))


def brace(b, z, lo, hi, w=3):
    """One diagonal of the cross, from (x, y) to (x, y): an angle iron 2 thick."""
    dx, dy = hi[0] - lo[0], hi[1] - lo[1]
    L = round(math.hypot(dx, dy))

    def flat(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("galv", -.9 + (.8 if x == 0 else -.8 if x == f.w - 1 else 0)))
    x, y = round((lo[0] + hi[0]) / 2), round((lo[1] + hi[1]) / 2)
    b.box((x - w // 2, y - L // 2, z), (x + w // 2, y - L // 2 + L, z + 2), Paint(flat), only=("north", "south", "west" if dx > 0 else "east"),
          rot=("z", -math.degrees(math.atan2(dx, dy)), (x, y, z)), solid=False).facet = "tb"
TIP, HAUNCH = 5, 16                                              # rise and length of the crosshead's tapered ends


def crosshead(b, z, out):
    """A red plate girder, its ends cut back underneath: a web between two real
    flanges, the lower one cranked. `out` is the side with the stencils."""
    x0, x1, y1 = 4, 92, 75

    def web(marks):
        def fn(f):
            f.rect(0, 0, f.w, f.h, T("railred", -.4)), f.rect(0, 2, f.w, 1, T("railred", -1.5))
            for x in (30, 57, 44):                               # stiffeners, by the legs and in the middle
                f.rect(x, 2, 1, f.h - 4, T("railred", .7)), f.rect(x + 1, 2, 1, f.h - 4, T("railred", -1.5))
            marks(f)
            for x in range(HAUNCH):                              # the cut edge stays behind the flange
                for i in (x, f.w - 1 - x):
                    for j in range(round((HAUNCH - x - .5) * TIP / HAUNCH - .1)):
                        f.set(i, f.h - 1 - j, None)
        return Paint(fn)
    marks = web(text("5.0M", 13, 3) + text("40T", 60, 3))
    plain = web(Paint(lambda f: None))
    b.box((x0, CAP, z - 4), (x1, y1, z + 4), None, north=marks if out == "north" else plain, south=marks if out == "south" else plain).facet = "lrb"
    lip = fill("railred", .4) + shade(0, 1, 99, 1, -.7)
    b.box((x0, y1 - 2, z - 5), (x1, y1, z + 5), None, up=RED(.2) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), north=lip, south=lip)
    b.box((x0 + HAUNCH, CAP, z - 5), (x1 - HAUNCH, CAP + 2, z + 5), None, down=RED(.1), north=lip, south=lip)
    L, a = round(math.hypot(HAUNCH, TIP)), math.degrees(math.atan2(TIP, HAUNCH))
    for lo, hi, x, s in ((x1 - HAUNCH, x1 - HAUNCH + L, x1 - HAUNCH, 1), (x0 + HAUNCH - L, x0 + HAUNCH, x0 + HAUNCH, -1)):
        b.box((lo, CAP, z - 5), (hi, CAP + 2, z + 5), None, down=RED(.1), north=lip, south=lip, rot=("z", s * a, (x, CAP, z)), solid=False).facet = "lr"

    def end(f):                                                  # the girder's own section: two flanges and a web
        for y in range(f.h):
            for x in range(f.w):
                on = y < 2 or y >= f.h - 2
                f.set(x, y, T("railred", .8 if y == 0 else .1) if on else T("railred", .3) if x in (4, 5) else None if x in (0, f.w - 1) else T("railred", -2.4))
    b.box((x0, CAP + TIP, z - 5), (x1, y1, z + 5), None, east=Paint(end), west=Paint(end), solid=False)


def post(b, axis, mid, w, d, L, lean, ns, ew):
    """A raking member as one turned box, so its corners close exactly. `mid` is its
    middle, `w` by `d` its section along x and z, `lean` its angle about `axis`."""
    lo = [round(mid[0] - w / 2), round(mid[1] - L / 2), round(mid[2] - d / 2)]
    b.box(lo, (lo[0] + w, lo[1] + L, lo[2] + d), None, north=ns, south=ns, east=ew, west=ew, solid=False, rot=(axis, lean, mid)).facet = "tb"


def support():
    m = Model("rail-support", (3, 3), "none", res=32, contact=0)
    b = m.part("trestle")
    # feet: a plate at each end of the plus
    foot(b, 1, 32, 20, 64, *((11, z) for z in BENTS))
    foot(b, 76, 32, 95, 64, *((85, z) for z in BENTS))
    foot(b, 32, 1, 64, 17, (C, 9))
    foot(b, 32, 79, 64, 95, (C, 87))
    # sills: one channel under each bent
    for z in BENTS:
        s = beam("char", .2) + pocket(25, 54, y=2, w=11, h=3, c="railred")
        b.box((4, 9, z - 3), (92, SILL, z + 3), beam("char", .2), north=s, south=s, up=fill("char", .3) + bolts(x=12, pitch=3, start=1) + bolts(x=-13, pitch=3, start=1), only=FIVE)
    # raking legs, a shoe at each foot, one cross between them
    for z in BENTS:
        for s in (-1, 1):
            post(b, "z", (C + s * (FOOT + HEAD) / 2, 40, z), 7, 6, 54, s * math.degrees(math.atan2(FOOT - HEAD, 52)), section(n=1), flange())
            x = C + s * FOOT
            b.box((x - 5, SILL, z - 4), (x + 5, SILL + 3, z + 4), fill("char", .5) + bolts(y=1, pitch=3), only=FIVE, solid=False)
        brace(b, z - 2, (C - FOOT + 6, SILL + 1), (C + HEAD - 4, CAP))
        brace(b, z, (C + FOOT - 6, SILL + 1), (C - HEAD + 4, CAP))
    x0 = C - (FOOT + HEAD) // 2                                  # a tie between the bents, half way up
    for x in (x0 - 1, 2 * C - x0 - 3):
        b.box((x, 38, BENTS[0] + 3), (x + 4, 42, BENTS[1] - 3), beam("char", .3), only=("up", "east", "west"))
    # shores along the track, a pair each way
    for s in (-1, 1):
        z0 = C + s * 39
        b.box((33, 9, z0 - 4), (63, 14, z0 + 4), beam("char", .2), up=fill("char", .3) + bolts(y=1, pitch=4) + bolts(y=-2, pitch=4), only=FIVE)
        for x in RAILS:
            post(b, "x", (x, 38.5, C + s * 25.5), 6, 5, 59, -s * math.degrees(math.atan2(27, 53)), flange(), section())
    # crossheads
    for z, d in zip(BENTS, ("north", "south")):
        crosshead(b, z, d)
        for x in (10, 86):
            lug(b, x, 75, z - 1)
    for x in (18, 75):
        b.box((x, CAP + 2, BENTS[0] + 4), (x + 3, 74, BENTS[1] - 4), RED(-.2), only=("up", "down", "east", "west"))
    # corbels under the rails: what the deck sits on
    for x in RAILS:
        b.box((x - 4, 75, 27), (x + 4, TOP_SUPPORT, 69), beam("char", .4), up=fill("char", .5) + box(1, 4, 6, 9, "steel", .7) + box(1, -4, 6, 9, "steel", .7) + bolts(x=1, pitch=5, start=16))
    # rungs up the east side, between the two bents
    k = (FOOT - HEAD) / (CAP - SILL)
    x0, x1 = C + FOOT + 3 + k * (SILL - 3), C + HEAD + 3
    L = math.hypot(CAP - 3, x0 - x1)
    sheet(b, ((x0 + x1) / 2, (3 + CAP) / 2, C), (0, 0, -1), ((x1 - x0) / L, (CAP - 3) / L, 0), 9, round(L), ladder("cream", -.3), ladder("cream", -.8))
    return m


# ==== train-stop ==== from fp-train-stop-b/gantry.py
# Train stop: a trackside reader gantry (an automatic equipment identification
# portal). A plate-girder cantilever reaches over the track and carries the
# station's name, two wagon-number cameras, a light bar and a row of lamps.
#
# The track is on the west and the train runs north, so its driver sees the south
# face of the board. Shape 0 idle, 1 a train is expected: only the parts that end
# in @0 and @1 differ. Trains are at most 79 px tall; nothing over the track hangs
# below 88.

STEEL = ("char", .4)
LO, HI = 102, 118                                                # underside and top of the arm
TIP_STOP = -56


def lit(m, k):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, (m, k)))


def girder(every, d=-.2):
    """The web of a plate girder: welded top and bottom, a stiffener now and then."""
    def fn(f):
        fill("char", d)(f)
        for i in range(f.w):
            add(f, i, 0, -.8), add(f, i, f.h - 1, -.3)
        for x in range(every // 2, f.w - 2, every):
            for j in range(f.h):
                add(f, x, j, 1.2), add(f, x + 1, j, .5), add(f, x + 2, j, -.9)
    return Paint(fn)


def staff(f, flip=False):
    """The height gauge: metres above the rail, a tick every quarter."""
    fill("white", -.3)(f)
    for j in range(f.h):
        up = f.h - 1 - j
        n = f.w if up % 16 == 0 else 2 if up % 4 == 0 else 0
        for i in range(n):
            f.set(f.w - 1 - i if flip else i, j, T("ink", 1))
    for k in range(1, f.h // 16 + 1):
        text(str(k), 1 if flip else 4, f.h - 16 * k + 2, "ink", 1)(f)


def lens(on):
    """A lamp unit: a dark cast bezel round its glass."""
    def fn(f):
        fill("char", -.3)(f)
        for j in range(1, f.h - (0 if f.h < 4 else 1)):
            for i in range(1, f.w - 1):
                rib = i % 3 == 0 and f.w > 7
                f.set(i, j, ("cold", 5 if rib else 6, 1) if on else ("glass", 2 if rib else 1))
        if not on:
            f.rect(2, 1, 2, 1, ("glass", 4))
    return Paint(fn)


def cables(along):
    """Three cables clamped in a galvanised tray."""
    def fn(f):
        W, L = (f.w, f.h) if along == "v" else (f.h, f.w)
        for a in range(W):
            for b in range(L):
                t = T("galv", -1.1) if a in (0, W - 1) else T("galv", -.7) if b % 18 < 2 else T(*((("rubber", 2.2), ("rubber", .9), ("ink", 0))[(a - 1) % 3]))
                f.set(*((a, b) if along == "v" else (b, a)), t)
    return Paint(fn)


def chevrons(w=5):
    """Red and white clearance stripes."""
    return Paint(lambda f: [f.set(i, j, T("railred", .3) if (i + j) // w % 2 else T("white", -.4)) for j in range(f.h) for i in range(f.w)] and None)


def big(s, x, y, m="ink", d=1):
    """The stencil letters at twice the size."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(painters._G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.rect(X + 2 * i, y + 2 * j, 2, 2, T(m, d))
            X += 4 if c == " " else 8
    return Paint(fn)


def camera(m, name, x, south):
    """A camera in its housing, looking down the train; it pans while it reads."""
    c = m.part(name, anim=anim("swing", (x, 0, 32), (0, 1, 0), "work", scale=36, offset=-18, rate=.08, wave="tri"))
    c.box((x - 1, 95, 31), (x + 1, 99, 33), fill("steel", -.6), only=("north", "south", "east", "west"))
    z0, z1, s, n, a = (28, 40, "south", "north", 20) if south else (24, 36, "north", "south", -20)
    eye = fill("char", -.6) + box(1, 1, 4, 4, "ink", 0) + Paint(lambda f: (f.set(2, 2, ("glass", 4)), f.set(3, 3, ("glass", 2))) and None)
    with c.rotated("x", a, (x, 96, 32)):
        c.box((x - 3, 90, z0), (x + 3, 95, z1), fill("galv", .4), **{s: eye, n: fill("char", 0)})
        c.box((x - 4, 95, z0 - (1 if south else 3)), (x + 4, 96, z1 + (3 if south else 1)), fill("char", .4), down=fill("char", -1))


def reader(m, b, z):
    """A flat reader antenna on its own stand beside the rail, a light bar down each side."""
    b.box((7, 7, z - 2), (11, 30, z + 2), fill("galv", -.4), only=("north", "south", "east", "west"))
    b.box((5, 7, z - 4), (13, 9, z + 4), fill("char", .4), up=fill("char", .5) + bolts(y=0, pitch=5, start=1))
    face = fill("char", -.4) + box(3, 3, 8, 20, "radome", .4) + Paint(lambda f: [add(f, i, j, -.7) for j in (9, 16) for i in range(3, 11)] and None)
    b.box((6, 27, z - 7), (11, 53, z + 7), fill("char", .1), west=face, east=fill("char", .3) + recess(2, 3, 10, 18) + Paint(lambda f: [add(f, i, j, 1.5) for i in range(3, 12, 2) for j in range(5, 21)] and None))
    for k in (0, 1):
        g = m.part("bar%d@%d" % (z, k), shapes=[k])
        for q in (z - 7, z + 5):
            g.box((5, 29, q), (6, 51, q + 2), lit("cold", 5) if k else fill("glass", -1.5), only=("west", "north", "south"), glow=bool(k), solid=False)


def stop():
    m = Model("train-stop", (2, 2), "expected", overhang=True, res=32, contact=0)
    b = m.part("body")
    steel = fill(*STEEL)

    # skid, with the ballast that holds the arm up
    skid(b, (3, 4), (62, 60), h=7, up=fill("char", -.2) + chequer() + frame("char", .7, 2), ns=text("12T", 5, 1, "steel", 2.2), ew=pocket(9, 36, y=2, w=11, h=3, c="railred"))
    # cast-iron kentledge, two blocks with crowbar notches
    for y0, y1, x0, z0, z1 in ((7, 21, 37, 36, 59), (21, 33, 39, 37, 58)):
        s = fill("char", .7) + shade(0, 0, 40, 1, 1) + shade(0, 1, 40, 1, .4) + box(3, -1, 4, 2, "ink", 0) + box(-4, -1, 4, 2, "ink", 0)
        s = s + text("4T", 8, 5, "steel", 2.2)
        b.box((x0, y0, z0), (61, y1, z1), s, up=fill("char", .8) + frame("char", 1.5, 1) + recess(4, 4, 14, 13, None, -.7))
    for z in (41, 52):
        lug(b, 50, 33, z, m="steel", d=-.4)

    # the post: two flanges and a web, on a bolted foot
    b.box((8, 7, 20), (36, 9, 44), fill("char", .4), up=fill("char", .5) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6))
    edge = steel + Paint(lambda f: [add(f, i, j, .5) for j in range(f.h) for i in (0, f.w - 1)] and None)
    b.box((14, 9, 26), (17, LO, 38), edge)
    b.box((27, 9, 26), (30, HI, 38), edge)
    b.box((17, 9, 30), (27, LO, 34), None, north=girder(99) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j0 in (12, 58) for j, v in ((j0, 1.1), (j0 + 1, .4), (j0 + 2, -1))] and None),
          south=girder(99) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j0 in (12, 58) for j, v in ((j0, 1.1), (j0 + 1, .4), (j0 + 2, -1))] and None))
    for x0, x1, e in ((8, 14, False), (30, 36, True)):
        b.box((x0, 9, 31), (x1, 26, 33), None, north=Paint(lambda f, e=e: _foot(f, not e)), south=Paint(lambda f, e=e: _foot(f, e)), solid=False)
    b.box((12, 58, 24), (32, 62, 40), fill("char", .5), north=fill("char", .5) + hseam(1), south=fill("char", .5) + hseam(1), up=fill("char", .5) + bolts(y=0, pitch=4, start=1) + bolts(y=-1, pitch=4, start=1))

    # the arm
    b.box((TIP_STOP, LO, 26), (27, LO + 2, 38), edge, down=fill("char", -.2))
    b.box((TIP_STOP, HI - 2, 26), (27, HI, 38), edge, up=fill("char", .3))
    b.box((TIP_STOP, LO + 2, 30), (27, HI - 2, 34), None, north=girder(14), south=girder(14))
    b.box((-3, LO - 2, 24), (1, HI + 2, 40), fill("char", .5) + bolts(x=1, pitch=4, start=1))       # the site joint
    tip = fill("railred", .2)
    b.box((TIP_STOP - 3, LO - 2, 24), (TIP_STOP, HI + 2, 40), tip, west=chevrons())
    # haunch
    b.box((-8, 82, 31), (14, LO, 33), None, south=Paint(lambda f: _knee(f, False)), north=Paint(lambda f: _knee(f, True)), solid=False)
    strut(b, "z", (26, 38), (82, 14), (102, -8), edge)
    for z in (26, 36):
        lug(b, 20, HI, z, m="steel", d=-.2)

    # cables: cabinet to post, up the back, along the arm to the lamps
    b.box((30, 9, 28), (33, HI + 3, 36), fill("galv", -1), east=cables("v"))
    b.box((-4, HI, 28), (33, HI + 3, 36), fill("galv", -1), up=cables("h"))
    b.box((33, 12, 26), (37, 18, 32), fill("galv", -.8))

    # height gauge
    b.box((6, 11, 31), (14, 80, 33), None, north=Paint(lambda f: staff(f, True)), south=Paint(staff), west=fill("white", -.6), up=fill("white", -.6), solid=False).clean = True
    # rungs up the web
    b.box((18, 13, 36), (26, 100, 37), ladder("steel", -.7), only=("north", "south"), solid=False)

    # the name, both ways along the track
    for z0, z1, d in ((38, 40, "south"), (24, 26, "north")):
        b.box((-53, LO, z0), (-7, HI, z1), fill("railred", 0), **{d: fill("railred", .2) + box(2, 2, 42, 12, "white", -.1)}).clean = True
    for k in (0, 1):
        g = m.part("board@%d" % k, shapes=[k])
        for z, d in ((40, "south"), (23, "north")):
            g.box((-51, LO + 2, z), (-9, HI - 2, z + 1), None, solid=False, glow=bool(k), **{d: lit("room", 3) if k else fill("white", .2)}).clean = True
    n = m.part("sample_name")                                    # only a sample: the game writes the station's name here
    n.box((-51, LO + 2, 41), (-9, HI - 2, 42), None, south=big("PIT 3", 4, 1), solid=False).raw = True
    n.box((-51, LO + 2, 22), (-9, HI - 2, 23), None, north=big("PIT 3", 4, 1), solid=False).raw = True

    # lamps along the top, a light bar and two cameras underneath
    b.box((-54, HI, 28), (-5, HI + 2, 36), fill("char", -.2))
    b.box((-50, LO - 3, 28), (-10, LO, 36), fill("char", -.2))
    for k in (0, 1):
        g = m.part("lamps@%d" % k, shapes=[k])
        for x in (-53, -41, -29, -17):
            g.box((x, HI + 2, 27), (x + 10, HI + 5, 37), lens(k), only=("up", "north", "south", "east", "west"))
        g.box((-48, LO - 4, 30), (-12, LO - 3, 34), lit("cold", 5) if k else fill("glass", -1.5), only=("down", "north", "south", "east", "west"), glow=bool(k))
    camera(m, "camera_s", -40, True)
    camera(m, "camera_n", -20, False)

    # equipment cabinet, its back to the wind and its doors to the plant
    c = fill("galv", -.7)
    b.box((38, 7, 7), (61, 47, 32), c, up=None, east=c + door(1, 4, 12, 33, vent=8) + door(13, 4, 11, 33, handle=False, vent=8) + box(0, 0, 25, 2, "railred", .2),
          south=c + box(0, 0, 23, 2, "railred", .2) + louvre(4, 5, 15, 6), north=c + box(0, 0, 23, 2, "railred", .2) + door(4, 5, 15, 26), west=c + box(0, 0, 25, 2, "railred", .2) + louvre(4, 5, 15, 9))
    b.box((36, 47, 5), (63, 50, 34), fill("railred", .1), up=fill("char", .3) + frame("railred", .3, 2), down=fill("char", -1))
    b.box((42, 50, 10), (49, 54, 17), fill("radome", -.2))
    b.box((56, 50, 28), (57, 68, 29), fill("steel", -.5), only=("north", "south", "east", "west"), solid=False)

    for z, z0, z1 in ((12, 16, 20), (52, 44, 48)):
        reader(m, b, z)
        b.box((8, 7, z0), (10, 9, z1), fill("galv", -.4))        # its conduit
    w = m.part("work_lamps")                                     # always on: over the doors and at the joint, so an idle stop can be found at night
    for lo, hi, d in (((61, 43, 17), (63, 45, 22), "east"), ((27, 53, 38), (31, 58, 40), "south"), ((27, 53, 24), (31, 58, 26), "north")):
        w.box(lo, hi, fill("char", .3), **{d: Paint(lambda f: f.rect(1, 0, f.w - 2, f.h - (f.h > 3), ("room", 3, 1)))}, down=lit("room", 3))
    for x, y in ((TIP_STOP - 3, HI + 2), (29, HI + 3)):               # and one at each end of the arm, for whoever looks down
        w.box((x, y, 30), (x + 3, y + 2, 34), lit("room", 3), only=("up", "north", "south", "east", "west"), glow=True)
    return m


def _foot(f, left):
    """A foot gusset, tall against the post. `left`: the post is on the left."""
    fill("char", 0)(f)
    for j in range(f.h):
        for i in range(f.w):
            x = i if left else f.w - 1 - i
            if x + .5 > (j + 2) / (f.h + 2) * f.w:
                f.set(i, j, None)


def _knee(f, left):
    """The haunch plate, full at the top beside the post. `left`: the post is on the left."""
    fill("char", -.1)(f)
    for j in range(f.h):
        for i in range(f.w):
            x = i if left else f.w - 1 - i
            if (x + .5) / f.w + (j + .5) / f.h > 1:
                f.set(i, j, None)


# ==== rail-ramp ==== from fp-track/ramp.py
# The ramp: ground track to raised track in 4 by 16 tiles.
#
# The first four tiles are ballast held between bolted steel plates; then the
# raised track's own girders climb at one in four over three bents of the approved
# support's making, each taller than the last. It is authored climbing north.
#
# Every kind of track the approved straight lacks.
#
# One rule draws them all: the approved `straight-rail` is baked once, and its own
# rails, sleepers and ballast are laid again along the centre line of each piece.
# Rails become short chords between points on the line, sleepers stand square to
# it, ballast is painted along it. The raised straight is made the same way, and
# the raised curves are that deck laid along the same lines. See notes.md.

RED_RAMP = "railred"
H = 96                                                           # how far raised track is lifted: three tiles
SECT = ((-14, -11), (11, 14))                                    # the two rail heads, across the line (18..21 and 43..46 of 64)
PLATE, PLAIN = 5, [*range(0, 27), *range(38, 64)]                # half a fishplate; the rows of the approved rail that have none


# ---- the approved straight, baked, as the stock everything is cut from -------------
@lru_cache(None)
def stock():
    """Faces of the approved straight, by what they belong to."""
    m = track()
    m.wear = Wear()
    m.bake(PALETTE, finish)
    b = m.parts[0].boxes
    return {"ballast": b[0].face, "sleepers": [q.face for q in b[1:5]], "foot": [b[5].face, b[7].face], "rail": [b[6].face, b[8].face]}


# ---- centre lines ------------------------------------------------------------------
def ramp_y(s):
    """The ramp's height at a distance from its foot, and its grade: four tiles of
    easing, eight tiles at one in four, four of easing."""
    return (s * s / 1024, s / 512) if s < 128 else (16 + (s - 128) / 4, .25) if s < 384 else (96 - (512 - s) ** 2 / 1024, (512 - s) / 512)


class Climb:
    """The ramp as a line running north, which also rises."""
    length, sleepers, pitch = 512, 32, 16

    def at(self, s):
        return 0, 256 - s, 0


# ---- laying boxes along a line -----------------------------------------------------
def turned(b, mid, size, axis, deg, faces, solid=False):
    """A whole-pixel box of `size` whose middle stands at `mid`, turned about "x" or "y"."""
    lo = [round(mid[k] - size[k] / 2 + 1e-6) for k in range(3)]
    e = [mid[k] - lo[k] - size[k] / 2 for k in range(3)]
    a = "xyz".index(axis)
    assert abs(e[a]) < .02, (mid, size)
    rot = None
    if abs(deg) > 1e-3:
        i, j = {0: (1, 2), 1: (2, 0)}[a]                         # the plane it turns in
        k = 1 / (2 * math.tan(math.radians(deg) / 2))
        o = [lo[n] + size[n] / 2 for n in range(3)]
        o[i], o[j] = o[i] + e[i] / 2 - e[j] * k, o[j] + e[j] / 2 + e[i] * k
        rot = (axis, round(deg, 5), tuple(round(v, 4) for v in o))
    else:
        assert max(map(abs, e)) < .02, (mid, size)
    q = b.box(lo, [lo[k] + size[k] for k in range(3)], None, solid=solid, rot=rot, **faces)
    q.facet, q.raw = "lrtb", True
    return q


def along(face, d, f, src):
    """Fill face f, which runs along the line, from `face`; src(a) is the row for row a, both counted from the front."""
    for j in range(f.h):
        for i in range(f.w):
            if d in ("up", "down"):
                a = src(j if d == "up" else f.h - 1 - j)
                f.set(i, j, face.px[a if d == "up" else face.h - 1 - a][i])
            else:
                a = src(i if d == "west" else f.w - 1 - i)
                f.set(i, j, face.px[j][a if d == "west" else face.w - 1 - a])


class Way:
    """Lays members and sleepers on one model along one line."""

    def __init__(self, m, b, line, cuts, y=0, grade=None):
        self.m, self.b, self.line, self.cuts, self.y, self.grade = m, b, line, cuts, y, grade
        self.cx, self.cz = m.footprint[0] * 16, m.footprint[1] * 16

    def spot(self, s, u, v):
        x, z, h = self.line.at(s)
        y, g = self.grade(s) if self.grade else (self.y, 0)
        n = math.atan(g)
        return self.cx + x + u * math.cos(h), y + v * math.cos(n), self.cz + z + u * math.sin(h) + v * math.sin(n)

    def member(self, u, v, faces, k, joints=None, ends=False):
        """The k-th chord of a member whose section is u by v (ranges across and up). `faces` are its approved faces."""
        s0, s1 = self.cuts[k], self.cuts[k + 1]
        um, vm = sum(u) / 2, sum(v) / 2
        p, q = self.spot(s0, um, vm), self.spot(s1, um, vm)
        d = [q[i] - p[i] for i in range(3)]
        L = math.dist(p, q)
        n = math.ceil(L - .02)
        slip = (n - L) / 2 / L * ((k == 0) - (k == len(self.cuts) - 2))          # the outer end of a piece is exact
        mid = [(p[i] + q[i]) / 2 + slip * d[i] for i in range(3)]
        size = u[1] - u[0], v[1] - v[0], n
        w = 16 / self.line.pitch                                 # a sleeper's bay is always 16 rows of texture

        def src(a):
            t = (s0 + (n - a - .5) / n * (s1 - s0)) * w          # distance from the start, in rows
            if joints is None:
                return 63 - int(t % 64)
            for j in joints:
                if abs(t - j * w) < PLATE:
                    return 63 - int(32 + t - j * w)
            return PLAIN[int(t % len(PLAIN))]
        made = {d_: Paint(lambda f, d_=d_: along(faces[d_], d_, f, src)) for d_ in faces if d_ in ("up", "down", "east", "west")}
        if ends:
            made.update({d_: Paint(lambda f, d_=d_: f.px.__setitem__(slice(None), [r[:] for r in faces[d_].px])) for d_ in ("north", "south")
                         if (d_ == "south" and k == 0 or d_ == "north" and k == len(self.cuts) - 2) and d_ in faces})
        axis, deg = ("x", math.degrees(math.atan2(d[1], -d[2]))) if self.grade else ("y", -math.degrees(math.atan2(d[0], -d[2])))
        return turned(self.b, mid, size, axis, deg, made)

    def sleeper(self, i, only, part=None):
        s = (i + .5) * self.line.pitch
        x, z, h = self.line.at(s)
        g = self.grade(s)[1] if self.grade else 0
        f = stock()["sleepers"][3 - i % 4]
        made = {d: Paint(lambda q, d=d: q.px.__setitem__(slice(None), [r[:] for r in f[d].px])) for d in only}
        axis, deg = ("x", math.degrees(math.atan(g))) if self.grade else ("y", -math.degrees(h))
        turned(part or self.b, self.spot(s, 0, 3), (50, 4, 10), axis, deg, made)

    def rails(self, k, joints, ends=True):
        for i, (a, c) in enumerate(SECT):
            self.member((a - 2, c + 2), (5, 6), {"up": stock()["foot"][i]["up"]}, k, joints)
            self.member((a, c), (5, 11), {d: v for d, v in stock()["rail"][i].items() if d != "down"}, k, joints, ends)


# ---- the raised deck ----------------------------------------------------------------
def girder_ramp(f):
    """A plate girder from the side: top flange, web stiffened under every sleeper, a splice every two tiles."""
    for y in range(f.h):
        for x in range(f.w):
            v = .9 if y == 0 else .3 if y == 1 else -1.5 if y in (2, 3) else -.55
            q = x % 16
            if y > 1:
                v += .95 if q == 8 else -.9 if q == 9 else 0
            f.set(x, y, T("char", v))
    for x in (*range(0, 5), *range(f.w - 5, f.w)):               # the splice plate, half on each piece
        for y in range(3, f.h):
            f.set(x, y, T("char", .5 if y > 3 else 1))
            if x in (2, f.w - 3) and y % 3 == 2:
                f.set(x, y, T("steel", .4))


def fascia(inner=False):
    """The kerb that keeps the sleepers square: dark steel, a red line along its top edge."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(RED_RAMP, .3 - .3 * y) if y < 2 else T("char", .1 + (-1.1 if y == 2 else -.8 if y == f.h - 1 else 0) - (.7 if inner else 0)))
        for x in range(8, f.w, 16):                              # bolted to every sleeper
            for q in (x - 3, x + 2):
                f.set(q, 4, T("steel", .3)), add(f, q, 5, -1.2)
        for x in (0, f.w - 1):
            for y in range(1, f.h):
                add(f, x, y, -1.4)
    return Paint(fn)


def lattice(f):
    """Flat bracing between the girders: a strut at every tile, one stay between, leaning turn about."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y % 32 + .5) / 32 * f.w
            k = f.w - k if y // 32 % 2 else k
            f.set(x, y, T("char", .2) if y % 32 in (0, 1, 31) or abs(x + .5 - k) < 2 else None)


def undersides(f):
    """The sleepers and the kerb from below, in one face; daylight between."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", -1.1) if 3 <= y % 16 < 13 or x < 2 or x > f.w - 3 else None)


def grating(f):
    """Open steel flooring between the sleepers, dark, level with the top of the ballast on the ground."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", -1.2 + (.7 if x % 6 == 0 else .4 if y % 4 == 1 else -.6 * h01(x // 6, y // 4, 5)) - (.7 if y % 16 in (2, 13) else 0)))

GIRDER, FLANGE, EDGE = ((-15, -10), (10, 15)), ((-17, -8), (8, 17)), ((-27, -25), (25, 27))
LEVEL = {"girder": (-14, 1), "flange": (-16, -14), "edge": (0, 8), "lattice": (-12, -11), "under": (1, 2)}      # above the lifted ground


@lru_cache(None)
def deck_stock():
    """The raised straight's own steelwork, painted and worn once, straight; curves are cut from it."""
    m = Model("elevated-straight-rail", (2, 2), "none", res=32, contact=0)
    b = m.part("deck")

    def one(u, v, **kw):
        q = b.box((32 + u[0], H + v[0], 0), (32 + u[1], H + v[1], 64), None, solid=False, **kw)
        q.facet = "lr"
        return q
    out = {"girder": [], "flange": [], "edge": []}
    end = fill("char", -.2) + shade(0, 0, 9, 2, .8)
    for u, w in zip(GIRDER, FLANGE):
        out["girder"].append(one(u, LEVEL["girder"], east=Paint(girder_ramp), west=Paint(girder_ramp), north=end, south=end))
        lip = fill("char", .6) + shade(0, 1, 64, 1, -.7)
        out["flange"].append(one(w, LEVEL["flange"], east=lip, west=lip, up=fill("char", -.4), down=fill("char", .7) + bolts(x=1, pitch=8, start=4) + bolts(x=-2, pitch=8, start=4)))
    tip = fill("char", .1) + box(0, 0, 2, 2, RED_RAMP, .2)
    for i, u in enumerate(EDGE):
        o, n = ("west", "east") if i == 0 else ("east", "west")
        out["edge"].append(one(u, LEVEL["edge"], up=fill(RED_RAMP, .5), down=fill("char", 0), south=tip, north=tip, **{o: fascia(), n: fascia(True)}))
    out["lattice"] = [one((-10, 10), LEVEL["lattice"], down=Paint(lattice))]
    out["under"] = [one((-27, 27), LEVEL["under"], up=Paint(grating), down=Paint(undersides))]
    m.wear = Wear()
    m.bake(PALETTE, finish)
    return {k: [q.face for q in v] for k, v in out.items()}

SECTS = {"girder": GIRDER, "flange": FLANGE, "edge": EDGE, "lattice": ((-10, 10),), "under": ((-27, 27),)}


def deck(way, k, skip=(("edge", "north"), ("edge", "south"), ("edge", "down")), ends=True):
    for name, sects in SECTS.items():
        for u, faces in zip(sects, deck_stock()[name]):
            way.member(u, LEVEL[name], {d: f for d, f in faces.items() if (name, d) not in skip}, k, None, ends)
C_RAMP = 64                                                           # the middle, across
FOOT_CUTS, RISE = [0, 43, 86, 128], [128, 384, 427, 470, 512]    # chords, in pixels from the foot
BENTS_RAMP = ((224, 20), (352, 52), (480, 75))                        # distance from the foot; top of the crosshead
red = lambda d=.1: fill(RED_RAMP, d)                                  # noqa: E731
SHOWN = ("up", "north", "south", "east", "west")


def column(m="char", d=.2):
    """The open side of a rolled column."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                f.set(x, y, T(m, d + (1.1 if e == 0 else .3 if e == 1 else -1.5 if x == 2 else -1)))
    return Paint(fn)


def beam_ramp(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", .2 + (.7 if y == 0 else .2 if y == 1 else -1.3 if y == 2 else .4 if y == f.h - 2 else -.2 if y == f.h - 1 else -.5)))


def bent(b, z, top, marks):
    """One bent of the approved support, cut to height: plates, jacks, sill, raking legs, a red crosshead."""
    cap = top - 11
    tall = cap > 20
    head, foot = 20, round(20 + .354 * (cap - 16)) if tall else 20
    for s in (-1, 1):
        x = C_RAMP + s * foot
        b.box((x - 9, 0, z - 10), (x + 9, 3, z + 10), fill("char", 0) + shade(0, 0, 99, 1, .8), up=fill("char", .1) + frame("char", .5, 1) + bolts(y=2, pitch=6, start=3) + bolts(y=-3, pitch=6, start=3))
        b.box((x - 3, 3, z - 3), (x + 3, 9, z + 3), Paint(screw), only=("north", "south", "east", "west"))
    if tall:
        side = Paint(beam_ramp) + pocket(foot - 11, foot + 14, y=2, w=11, h=3, c=RED_RAMP)
        b.box((C_RAMP - foot - 7, 9, z - 3), (C_RAMP + foot + 7, 16, z + 3), Paint(beam_ramp), north=side, south=side, up=fill("char", .3), only=SHOWN)
        w, h = foot - head, cap - 16 + 4
        L = round(math.hypot(w, h))
        for s in (-1, 1):
            m = (C_RAMP + s * (foot + head) / 2, (16 + cap) / 2, z)
            lo = round(m[0] - 3.5), round(m[1] - L / 2), z - 3
            q = b.box(lo, (lo[0] + 7, lo[1] + L, z + 3), None, north=column(), south=column(), east=fill("char", .3), west=fill("char", .3),
                      solid=False, rot=("z", s * math.degrees(math.atan2(w, h)), m))
            q.facet = "tb"
    if cap > 60:                                                 # the tall one is braced
        flat = Paint(lambda f: [f.set(x, y, T("galv", -.9 + (.8 if x == 0 else -.8 if x == 2 else 0))) for x in range(f.w) for y in range(f.h)] and None)
        dx, dy = foot + head - 10, cap - 17
        L = round(math.hypot(dx, dy))
        for s, k in ((1, -2), (-1, 0)):
            q = b.box((C_RAMP - 1, 40 - L // 2, z + k), (C_RAMP + 2, 40 - L // 2 + L, z + k + 2), flat, only=("north", "south"), solid=False,
                      rot=("z", -s * math.degrees(math.atan2(dx, dy)), (C_RAMP, 40, z)))
            q.facet = "tb"

    def web(on):
        def fn(f):
            f.rect(0, 0, f.w, f.h, T(RED_RAMP, -.4)), f.rect(0, 2, f.w, 1, T(RED_RAMP, -1.5))
            for x in (22, 64, 43):
                f.rect(x, 2, 1, f.h - 4, T(RED_RAMP, .7)), f.rect(x + 1, 2, 1, f.h - 4, T(RED_RAMP, -1.5))
            if on:
                (text("40T", 27, 3) + text(marks, 49, 3))(f)
            for x in range(16):                                  # the haunch: the cut edge stays behind its flange
                for i in (x, f.w - 1 - x) if tall else ():
                    for j in range(round((16 - x - .5) * 5 / 16 - .1)):
                        f.set(i, f.h - 1 - j, None)
        return Paint(fn)
    b.box((C_RAMP - 44, cap, z - 4), (C_RAMP + 44, top, z + 4), None, north=web(False), south=web(True), solid=False).facet = "lrb"
    lip = fill(RED_RAMP, .4) + shade(0, 1, 99, 1, -.7)
    b.box((C_RAMP - 44, top - 2, z - 5), (C_RAMP + 44, top, z + 5), None, up=red(.2) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), north=lip, south=lip, solid=False)
    w = 28 if tall else 44
    b.box((C_RAMP - w, cap, z - 5), (C_RAMP + w, cap + 2, z + 5), None, down=red(.1), north=lip, south=lip, solid=False)
    if tall:
        L, a = round(math.hypot(16, 5)), math.degrees(math.atan2(5, 16))
        for lo, hi, x, k in ((C_RAMP + 28, C_RAMP + 28 + L, C_RAMP + 28, 1), (C_RAMP - 28 - L, C_RAMP - 28, C_RAMP - 28, -1)):
            b.box((lo, cap, z - 5), (hi, cap + 2, z + 5), None, down=red(.1), north=lip, south=lip, solid=False, rot=("z", k * a, (x, cap, z))).facet = "lr"
    end = fill(RED_RAMP, -2.4) + box(4, 0, 2, 11, RED_RAMP, .3) + shade(0, 0, 10, 2, 2.6) + shade(0, -2, 10, 2, 2.4)
    b.box((C_RAMP - 44, cap + (5 if tall else 0), z - 5), (C_RAMP + 44, top, z + 5), None, east=end, west=end, solid=False)
    b.box((C_RAMP - 18, top, z - 4), (C_RAMP + 18, top + 5, z + 4), fill("char", .2) + shade(0, 0, 99, 1, .8), only=("north", "south", "east", "west"), solid=False)     # the rocker the girders sit on

END = 136                                                        # where the plates stop, a little past the first girder


def plates(f):
    """The side of the ramp's foot: bolted sheets staked to the ground, under the kerb."""
    for x in range(f.w):
        top = ramp_y(x + .5)[0] + 1.5
        for y in range(f.h):
            v = f.h - 1 - y
            q = x % 32
            f.set(x, y, T("char", -.3 + (.7 if q == 1 else -1.6 if q == 0 else .5 if q in (14, 15) else -1 if q == 16 else 0)) if v < top else None)
            if q in (4, 27) and v % 6 == 3 and v < top - 3:
                f.set(x, y, T("steel", .2))


def flipped(f):
    """The same plates from the west, stencil still the right way round."""
    g = type(f)(f.w, f.h, pal=f.pal)
    plates(g)
    for y in range(f.h):
        f.px[y] = g.px[y][::-1]


def ramp():
    m = Model("rail-ramp", (4, 16), "none", res=32, contact=0)
    b = m.part("ramp")
    line = Climb()
    # the foot: ballast between plates
    low = Way(m, b, line, FOOT_CUTS, grade=ramp_y)
    for k in range(3):
        low.member((-26, 26), (0, 2), packed(), k)
        low.rails(k, [32, 96], ends=False)
        for u, faces in zip(EDGE, deck_stock()["edge"]):
            low.member(u, LEVEL["edge"], {d: f for d, f in faces.items() if d != "down"}, k, None, k == 0)
    for x, d in ((C_RAMP - 27, "west"), (C_RAMP + 26, "east")):
        b.box((x, 0, 512 - END), (x + 1, 20, 512), None, solid=False, **{d: Paint(plates) + text("1 IN 4", 104, 10) if d == "east" else Paint(flipped) + text("1 IN 4", 9, 10)}).facet = "lrt"
    b.box((C_RAMP - 27, 0, 512 - END), (C_RAMP + 27, 17, 513 - END), None, north=fill("char", -.3) + bolts(y=3, pitch=8) + bolts(y=12, pitch=8), solid=False)
    # the climb
    high = Way(m, b, line, RISE, grade=ramp_y)
    for k in range(4):
        high.rails(k, [160 + 64 * i for i in range(6)], ends=False)
        deck(high, k, ends=False)
    for i in range(32):
        low.sleeper(i, ("up", "north", "south"))
    for (s, top), marks in zip(BENTS_RAMP, ("0.8M", "1.8M", "2.5M")):
        bent(b, 512 - s, top, marks)
    return m


@lru_cache(None)
def packed():
    """The approved ballast as it lies between two plates: no ragged shoulders."""
    f = stock()["ballast"]["up"]
    g = type(f)(52, 64, pal=f.pal)
    for y in range(64):
        for x in range(52):
            g.set(x, y, f.px[y][x + 4] or f.px[y][(x * 7 + y * 3) % 20 + 20])
    return {"up": g}


MODELS = {
    "straight-rail": track,
    "rail-support": support,
    "train-stop": stop,
    "rail-ramp": ramp,
}
