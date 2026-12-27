"""Roboport C: four wireless-charging coils on insulated plinths round an
aircraft lift. A robot sinks through a coil's open ring to charge; the lift in
the middle takes it down to the racks. A low ring gantry joins the plinths and
carries the comms panels. The same from every side; from above four copper
rings round a pale square with a dark eye."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, bolts, box, castings, door, fill, frame, hazard, hseam, light, louvre, pocket, text
from shapes import annulus, bar, cone, jack, round_cap, skid

painters.ERA["roboport"] = painters.LATE
SPOTS = ((23, 23), (105, 23), (105, 105), (23, 105))
R, RI = 21, 14                                    # the winding, outside and inside
LOW, TOP = 41, 57                                 # and its height
CAB = 26                                          # top of the plinths
DECK, HOLE = 29, 14
SIDE = ("north", "south", "east", "west")
cr = lambda d=.0: fill("cream", d + 1.1)           # noqa: E731
gr = fill("graphite", 1)


def turns(inner):
    """Copper tube wound edge to edge; the gaps glow while it charges."""
    def fn(f):
        for j in range(f.h):
            k = (j + 2) % 4
            for i in range(f.w):
                if k == 3 and 1 < j < f.h - 2:
                    f.set(i, j, ("cold", 5 if inner else 3, 1))
                else:
                    f.set(i, j, T("copper", (1.9, 1.0, -.2, -1.6)[k] + (.3 if inner else 0)))
    return Paint(fn)


def flat(lit):
    """The end of the winding: three turns side by side."""
    def fn(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                r = math.hypot(i + .5 - c, j + .5 - c)
                q = r - RI
                if lit and 3 <= q < 4.6:
                    f.set(i, j, ("cold", 4, 1))
                else:
                    f.set(i, j, T("copper", (.6 if q < 1 else 1.9 if q < 3 else -.9 if q < 4 else 1.2)))
    return Paint(fn)


def receiver(f):
    """What shows through a ring from above: a flat spiral in a dark tray."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = math.hypot(x, y)
            t = T("graphite", .3)
            if max(abs(x), abs(y)) > c - 2:
                t = T("cream", 1.7)
            elif r < 12:
                p = (r + math.atan2(y, x) / math.tau * 3) % 3
                t = T("copper", .3) if p < 1.4 else ("cold", 3, 1) if r > 9.6 else T("graphite", -.4)
            f.set(i, j, t)


def stack(f):
    """Post insulator: glazed sheds over a dark core."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("steel", .3) if j < 2 or j >= f.h - 2 else T("radome", (1.4, .4, -2)[j % 3] + (.5 if i == 1 else 0)))


def dipoles(f):
    c = f.w // 2
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("stainless", 1.2 if i == c else .2) if i in (c - 1, c) or j % 6 == 2 else None)


def racks(f):
    """The store: lit bays of folded robots behind the module's open side."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, ("room", 3 if j < 3 else 2 if j < 9 else 1, 1))
    for y in (8, 16):
        for x in range(1, f.w - 8, 10):
            f.rect(x + 1, y - 5, 7, 4, T("graphite", .8)), f.rect(x + 2, y - 5, 5, 2, T("cream", 2))
            f.rect(x, y - 6, 3, 1, T("steel", 1)), f.rect(x + 6, y - 6, 3, 1, T("steel", 1))
            f.set(x + 4, y - 2, ("go", 0, 1) if (x + y) % 3 else ("amber", 0, 1))
        f.rect(0, y - 1, f.w, 1, T("graphite", 1.8)), f.rect(0, y, f.w, 1, T("graphite", -1))
    for x in range(0, f.w, 10):
        f.rect(x, 0, 1, f.h, T("graphite", .8))


def deck(f):
    """Cream plates, a coaming round the well, approach lights in to it."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            q, p = max(abs(x), abs(y)), min(abs(x), abs(y))
            if q < HOLE:
                f.set(i, j, None)
                continue
            t = T("cream", 1.8)
            if abs(p - 8.5) < .6 and q > 18:
                t = T("cream", .5)
            if q < HOLE + 3:
                t = T("safety", .6) if int(i + j) // 4 % 2 else T("ink")
            if HOLE + 4 < q < HOLE + 5.1:
                t = T("graphite", 1)
            if HOLE + 6 < q < HOLE + 8.1 and int(p) % 6 in (2, 3) and p < 20:
                t = ("cold", 6, 1)
            if q > c - 2:
                t = T("graphite", 1.6)
            f.set(i, j, t)


def well(f):
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, ("room", 4, 1) if j in (5, 12) and 2 < i < f.w - 3 else T("graphite", 2 if i in (6, 7, f.w - 7, f.w - 8) else .5 - j * .05))


def roboport():
    m = Model("roboport", (4, 4), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # the store: a module on a skid
    pk = pocket(9, -20, y=1, h=3, c="cream")
    skid(b, (42, 42), (86, 86), 0, 6, "graphite", up=fill("graphite", 1.3), ns=pk, ew=pk, d=1)
    face = Paint(racks) + frame("cream", 1.4, 2)
    b.box((40, 6, 40), (88, 26, 88), None, side=face, down=gr, solid=False)
    b.box((37, 26, 37), (91, DECK, 91), None, side=cr(.5) + box(0, 1, 54, 1, "graphite", 1), up=Paint(deck), down=gr, solid=False)
    lo, hi = 64 - HOLE, 64 + HOLE
    for p, q, d in (((lo - 1, 8, lo), (lo, DECK - 1, hi), "east"), ((hi, 8, lo), (hi + 1, DECK - 1, hi), "west"),
                    ((lo, 8, lo - 1), (hi, DECK - 1, lo), "south"), ((lo, 8, hi), (hi, DECK - 1, hi + 1), "north")):
        b.box(p, q, None, **{d: Paint(well)}, solid=False).raw = True
    b.box((lo, 7, lo), (hi, 8, hi), None, up=fill("graphite", -.5), solid=False)
    # four charging stations
    for k, (x, z) in enumerate(SPOTS):
        n = str(k + 1)
        sx, sz = (1 if x < 64 else -1), (1 if z < 64 else -1)
        jack(b, x - 5 * sx, z - 5 * sz, 6, 8, "char")
        bar(b, (x + 8 * sx, 4, z + 8 * sz), (x + 26 * sx, 4, z + 26 * sz), fill("graphite", 1.6), 4)
        b.box((x - 14, 5, z - 14), (x + 14, 9, z + 14), fill("graphite", 1.2) + hazard(0, 1, 28, 2, 3))
        cab = cr(.3) + castings("graphite", 1, 5) + door(14, 3, 9, 13) + text("C" + n, 5, 7, "ink") + louvre(4, 12, 8, 3) + light(16, 1, 6, 1, "cold", 5)
        b.box((x - 14, 9, z - 14), (x + 14, CAB, z + 14), cab, up=Paint(receiver))
        cone(b, (x, z), R, R, LOW, TOP - 3, turns(0))
        cone(b, (x, z), R, R - 4, TOP - 3, TOP, fill("copper", 1.1) + hseam(2))
        cone(b, (x, z), RI, RI, LOW, TOP, None, inside=turns(1))
        annulus(b, (x, z), R - 4, RI, TOP - 1, up=flat(0))
        annulus(b, (x, z), R, RI, LOW, down=flat(1))
        # four clamps on four post insulators
        for sa in (1, -1):
            for sb in (1, -1):
                px, pz = x + 12 * sa, z + 12 * sb
                b.box((px - 3, CAB, pz - 3), (px + 3, LOW - 1, pz + 3), None, side=Paint(stack), solid=False)
                a = math.degrees(math.atan2(sa, sb))
                b.box((x - 2, LOW - 1, z + RI - 1), (x + 2, TOP + 1, z + R + 1), gr + bolts(y=2, pitch=2, start=1), up=fill("graphite", 1.8), only=("up", *SIDE), solid=False, rot=("y", a, (x, LOW, z)))
    # ring gantry, a walkway truss resting on the plinths, and its aerials
    def web(f):
        for j in range(f.h):
            for i in range(f.w):
                on = j in (0, f.h - 1) or i % 8 == 0 or (i % 8 == j if i // 8 % 2 else 8 - i % 8 == j)
                f.set(i, j, T("stainless", 1 if j == 0 else 0) if on else None)
    for q in range(4):
        def P(u, y, v, q=q):                       # u along the side, v in from the edge
            return ((u, y, v), (128 - v, y, u), (128 - u, y, 128 - v), (v, y, 128 - u))[q]
        def bx(lo, hi, *a, **k):
            p, r = P(*lo), P(*hi)
            return b.box(tuple(map(min, p, r)), tuple(map(max, p, r)), *a, **k)
        ns = q % 2 == 0
        top = Paint(lambda f: [f.set(i, j, T("graphite", 2 if (i + j) % 2 else .6)) for j in range(f.h) for i in range(f.w)] and None)
        bx((35, CAB, 18), (93, CAB + 7, 28), None, solid=False, up=top + frame("stainless", .6, 1), down=gr,
           **{d: Paint(web) for d in (("north", "south") if ns else ("east", "west"))})
        # mast: three sector panels fanned outward, and a whip
        bx((62, CAB, 21), (66, 66, 25), fill("stainless", .2), only=("up", *SIDE))
        c = P(64, 66, 23)                           # stacked crossed dipoles, two drawn sheets
        for a in (45, -45):
            b.box((c[0] - 5, 66, c[2]), (c[0] + 5, 92, c[2] + 1), None, north=Paint(dipoles), south=Paint(dipoles), solid=False, rot=("y", a, (c[0], 66, c[2] + .5))).facet = "lrtb"
        for t in (-1, 0, 1):
            out = (0, 90, 180, 270)[q]
            c = P(64, 50, 23)
            lo_ = (c[0] - 3, 39, c[2] - 7), (c[0] + 3, 65, c[2] - 4)
            b.box(*lo_, cr(1.2) + frame("graphite", 1.2, 1) + light(2, 22, 2, 1, "go", 0), up=cr(1.4), solid=False, rot=("y", -out + t * 62, (c[0], 39, c[2])))
    # the lift, with a robot on it
    L = m.part("lift", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=14, rate=1, wave="tri"))
    robot(L, 11)
    return m


def robot(L, y):
    L.box((51, y, 51), (77, y + 2, 77), fill("graphite", .5), up=fill("graphite", 1.5) + frame("safety", .4, 2))
    L.box((60, y + 3, 58), (68, y + 8, 70), gr + box(0, 0, 12, 2, "cream", 1.2) + light(None, 3, 2, 1, "go", 0), up=cr(.9) + box(None, None, 4, 6, "graphite", 1))
    for x in (56, 72):
        for z in (57, 71):
            L.box((x - 4, y + 8, z - 4), (x + 4, y + 9, z + 4), None, up=round_cap(fill("steel", .9) + box(3, 3, 2, 2, "graphite", 0), 4, 8), solid=False)


def models():
    return [roboport()]
