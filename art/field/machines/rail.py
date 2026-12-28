"""Rail: panel track and the trestle that lifts it."""
import math
from kit import Model
from kit.paint import Paint
from painters import add, bolts, box, fill, frame, h01, ladder, pocket, shade, smudge, T, text
from shapes import lug, sheet


# ==== straight-rail ==== from bw-field/rail.py
# Rail: portable track panels on pressed-steel sleepers, a centre-cab field
# shunter with lift-off bonnets, and a skeleton wagon carrying three demountable
# tubs. Wine red over black running gear, a cream band and a cream cab roof.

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


MODELS = {
    "straight-rail": track,
    "rail-support": support,
}
