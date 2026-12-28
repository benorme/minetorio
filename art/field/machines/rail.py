"""Rail: panel track, the trestle that lifts it, and what stands beside it."""
import math
import painters
from kit import anim, Model
from kit.paint import Paint
from painters import add, bolts, box, chequer, door, fill, frame, h01, hseam, ladder, louvre, pocket, recess, shade, smudge, T, text
from shapes import lug, sheet, skid, strut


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


MODELS = {
    "straight-rail": track,
    "rail-support": support,
    "train-stop": stop,
}
