"""Robots and their port."""
import math
from kit import anim, Model
from kit.paint import Paint
from painters import add, bolts, box, fill, frame, hseam, light, louvre, pocket, T, text, vseam
from shapes import annulus, bar, boom, cone, jack, round_cap, skid, vcyl


# ==== roboport ==== from fp-roboport-b/roboport_b.py
# Roboport, B: the comms hub. A cellular head (four sectors of flat panel
# aerials, whips, a discone) on a mast over a hive of open docking cells; four
# stayed booms each hold out a fat copper charging coil. The same from every side.

C = (64, 64)
FRONT = ("south", "east", "north", "west")
COILS = ((108, 108), (108, 20), (20, 20), (20, 108))
A0, B0 = 34, 94                                   # the hive
COLS = (37, 51, 65, 79)                           # left edge of each cell, 12 wide
ROWS = (10, 22, 34, 46)                           # floor of each cell, 10 high
RING = 73                                         # middle of the coils
HOME = {0: (1, 2, 0, 1), 1: (1, 1, 1, 0), 2: (0, 1, 2, 1), 3: (1, 0, 1, 1)}   # row: parked (1), empty (0), backing out (2)


def cr(d=0.0):
    return fill("cream", d + 1.2)


def turn(k, lo, hi):
    """A box drawn on the south side, carried round to side k."""
    pts = [(lo[0], lo[2]), (hi[0], hi[2])]
    for _ in range(k):
        pts = [(z, 128 - x) for x, z in pts]
    (a, c), (b, d) = pts
    return (min(a, b), lo[1], min(c, d)), (max(a, b), hi[1], max(c, d))


def back(f):
    """The back wall of the cells: a pale strip under each shelf, two contacts and a lamp."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("graphite", .3))
    for r in range(4):
        for c in range(4):
            x, y = f.w // 2 - 27 + 14 * c, 2 + 12 * r
            f.rect(x + 1, y, 10, 1, ("room", 4, 1)), f.rect(x + 1, y + 1, 10, 1, ("room", 2, 1)), f.rect(x + 1, y + 2, 10, 2, ("room", 1, 1))
            f.rect(x + 3, y + 6, 2, 2, T("copper", 1.4)), f.rect(x + 7, y + 6, 2, 2, T("copper", 1.4))


def nose(seed):
    """A parked robot from the front: a cream shell, a dark visor, one lamp, folded rotors."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, None)
        f.rect(0, 0, 4, 1, T("steel", 2)), f.rect(6, 0, 4, 1, T("steel", 2))
        f.rect(1, 1, 2, 1, T("graphite", 1)), f.rect(7, 1, 2, 1, T("graphite", 1))
        f.rect(1, 1, 8, 1, T("cream", 3)), f.rect(0, 2, 10, 3, T("cream", 2))
        f.rect(2, 3, 6, 1, T("ink"))
        f.rect(3 if seed % 2 else 6, 3, 1, 1, ("go" if seed % 5 else "amber", 0, 1))
        f.rect(1, 5, 8, 1, T("graphite", .4)), f.rect(2, 6, 1, 1, T("steel", 0)), f.rect(7, 6, 1, 1, T("steel", 0))
    return Paint(fn)


def windings(d=0.0, strap=0):
    """Fat copper turns over the ring, a dark clamp in the middle of some gores."""
    def fn(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                k = math.floor(i + .5 - c) % 5
                f.set(i, j, T("graphite", 1.4) if abs(i + .5 - c) < strap else T("copper", d + (-1.6, .5, 1.5, .8, 0)[k]))
    return Paint(fn)


def crown(r, n=12):
    """The top of the ring: turns run in to the middle."""
    def fn(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                x, y = i + .5 - c, j + .5 - c
                a = math.atan2(y, x) / math.tau
                k = (a * 24) % 1
                t = T("copper", -1.3 if k < .24 else 1.7 if .4 < k < .68 else .9)
                if min(abs(x), abs(y)) < 1.6:
                    t = T("graphite", 1.5)
                f.set(i, j, t)
    return Paint(fn)


def coil(b, x, z):
    y0, y1 = RING - 5, RING + 5
    cone(b, (x, z), 18, 18, y0, y1 - 3, lambda i: windings(.1, strap=2 if i % 3 == 0 else 0), n=12)
    cone(b, (x, z), 18, 15, y1 - 3, y1, lambda i: windings(.7, strap=2 if i % 3 == 0 else 0), n=12)
    glow = Paint(lambda f: [f.set(i, j, ("cold", 5 if 3 <= j < 6 else 4, 1) if 2 <= j < 7 else T("graphite", 1)) for j in range(f.h) for i in range(f.w)] and None)
    cone(b, (x, z), 9, 9, y0, y1, None, n=8, inside=glow)
    annulus(b, (x, z), 16, 9, y1 - 1, up=crown(16), n=12)   # a pixel over the chamfer, to close its corners
    annulus(b, (x, z), 18, 9, y0, down=crown(18), n=12)


def panel(f):
    """A sector aerial: a plain pale radome with its end caps."""
    fill("cream", 2.6)(f)
    for j in range(f.h):
        add(f, 0, j, -.9), add(f, f.w - 1, j, -.9)
    f.rect(0, 0, f.w, 2, T("graphite", 1.4)), f.rect(0, f.h - 2, f.w, 2, T("graphite", 1.4))
    f.rect(2, f.h - 6, f.w - 4, 1, T("orange", 1))


def rotor(f):
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            r = math.hypot(i + .5 - c, j + .5 - c)
            f.set(i, j, T("graphite", 1) if r < 1.5 else T("steel", 1.8 if abs(i - j) < 2 else .6) if r <= c else None)


def folded(f):
    """A docked robot from above: a cream shell between four folded rotors."""
    cr(1.2)(f)
    for x in (0, f.w - 4):
        for y in (0, f.h - 4):
            f.rect(x, y, 4, 4, T("graphite", 1)), f.rect(x + 1, y + 1, 2, 2, T("steel", 1.6))
    f.rect(f.w // 2 - 1, f.h // 2 - 1, 2, 2, T("copper", 1))


def robot(p, x, y, z):
    """One in the air: a flat shell, visor all round, four rotors on dark arms."""
    vis = cr(.4) + box(1, 1, 8, 2, "ink") + light(None, 1, 2, 1, "go", 0)
    p.box((x - 5, y, z - 5), (x + 5, y + 4, z + 5), vis, up=cr(1) + frame("cream", 1, 1) + box(None, None, 4, 4, "graphite", 1), down=fill("graphite", .5) + box(None, None, 6, 6, "copper", 1))
    for dx, dz in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
        p.box((x + dx - 4, y + 5, z + dz - 4), (x + dx + 4, y + 6, z + dz + 4), None, up=Paint(rotor), down=Paint(rotor), solid=False)
    for a in (45, -45):
        p.box((x - 10, y + 3, z - 1), (x + 10, y + 5, z + 1), fill("graphite", 1.2), rot=("y", a, (x, y, z)), only=("north", "south", "up"), solid=False)


def roboport():
    m = Model("roboport", (4, 4), "none", res=32, contact=0, pose={"work": .55})
    b = m.part("body")
    gr = fill("graphite", 1)
    # skid, and four outriggers on jacks: nothing is poured
    pk = pocket(10, -21, y=2, h=4, c="cream")
    skid(b, (30, 30), (98, 98), 0, 8, "graphite", up=fill("graphite", 1.4), ns=pk + text("24T", 29, 2), ew=pk + text("RP", 30, 2), d=1)
    for x, z in COILS:
        boom(b, (64 + (x - 64) * .72, 5, 64 + (z - 64) * .72), (x, 9, z), 8, 6, gr + bolts(y=2, pitch=3))
        jack(b, x, z, 14, 7, "char")
        b.box((x - 3, 14, z - 3), (x + 3, 15, z + 3), None, up=fill("steel", .6), solid=False)
    # the hive: a core, five shelves, three fins a side, four posts
    b.box((46, 8, 46), (82, 58, 82), None, side=Paint(back))
    for k, y in enumerate((8, 20, 32, 44)):
        b.box((A0, y, A0), (B0, y + 2, B0), cr(.8), up=fill("graphite", 1.6), down=gr)
    for k in range(4):
        d = FRONT[k]
        for x in (49, 63, 77):
            lo, hi = turn(k, (x, 10, 82), (x + 2, 56, B0 - 1))
            b.box(lo, hi, cr(-.2), **{d: cr(.5)})
        for r, y in enumerate(ROWS):
            for c, x in enumerate(COLS):
                if HOME[r][(c + k) % 4] == 1:
                    lo, hi = turn(k, (x + 1, y, 84), (x + 11, y + 8, B0 - 2))
                    b.box(lo, hi, None, solid=False, **{d: nose(r * 4 + c + k * 3)}).raw = True
    for x in (A0 - 1, B0 - 3):
        for z in (A0 - 1, B0 - 3):
            b.box((x, 8, z), (x + 4, 56, z + 4), cr(.4) + bolts(y=2, pitch=2) + hseam(24))
    # robots backing out of their cells, one on each side
    for k in range(4):
        d = FRONT[k]
        s = m.part("out-" + d, anim=anim("slide", (0, 0, 0), ((0, 0, 1), (1, 0, 0), (0, 0, -1), (-1, 0, 0))[k], "work", scale=16, rate=1, wave="tri"))
        r, c = next((r, c) for r in HOME for c in range(4) if HOME[r][(c + k) % 4] == 2 and r == 2 * (k % 2))
        lo, hi = turn(k, (COLS[c] + 1, ROWS[r] + 1, 84), (COLS[c] + 11, ROWS[r] + 7, B0))
        s.box(lo, hi, cr(.4) + box(1, 2, 8, 2, "ink") + light(4, 2, 2, 1, "go", 0), up=Paint(folded), down=gr)
    # lid: a cream plate with a dark edge, lifted by four eyes
    roof = cr(.4) + vseam(20, 43) + hseam(20, 43) + frame("graphite", 1.4, 2)
    b.box((A0 - 2, 56, A0 - 2), (B0 + 2, 61, B0 + 2), cr(.7) + bolts(y=1, pitch=6, start=4) + box(0, 4, 80, 1, "graphite", 1), up=roof, down=gr)
    for x in (A0 + 4, B0 - 5):
        for z in (A0 + 4, B0 - 5):
            b.box((x - 3, 61, z), (x + 3, 67, z + 2), fill("stainless", .3) + box(2, 1, 2, 2, "ink"), only=("north", "south"), solid=False)
            q = (88, 88) if x > 64 and z > 64 else (88, 40) if x > 64 else (40, 88) if z > 64 else (40, 40)
            b.box((q[0] - 8, 10, q[1]), (q[0] + 8, 56, q[1] + 1), cr(-1.2), only=("north", "south"), solid=False, rot=("y", -45 if (x > 64) == (z > 64) else 45, (*[q[0], 10, q[1] + .5],)))   # closes the corner between two sides
    # hub drum: the radios
    vcyl(b, C, 17, 61, 80, cr(.2) + louvre(None, 5, 200, 9) + hseam(2, 16), cr(.6), n=8, rim=False)
    # booms, their hangers and coils
    for x, z in COILS:
        ex, ez = (1 if x > 64 else -1) / 2 ** .5, (1 if z > 64 else -1) / 2 ** .5
        at = lambda r, y: (64 + ex * r, y, 64 + ez * r)
        boom(b, at(15, RING - 1), at(46, RING - 1), 10, 8, cr(.6) + box(None, 0, 2, 99, "graphite", 1.2) + hseam(3, -4), cr(.1) + box(None, 0, 2, 99, "ink"))
        bar(b, at(5, 100), at(45, RING + 5), fill("stainless", .3), 2)
        coil(b, x, z)
    # mast and head frame
    vcyl(b, C, 5, 80, 128, fill("stainless", .2) + hseam(10, 24), gr, n=8, rim=False)
    def spider(f):
        for j in range(f.h):
            for i in range(f.w):
                e, q = min(i, j, f.w - 1 - i, f.h - 1 - j), min(abs(i - 20.5), abs(j - 20.5))
                f.set(i, j, T("graphite", 1.4 if e < 1 else .9) if e < 2 or q < 1 else None)
    for y in (90, 108):
        b.box((43, y, 43), (85, y + 2, 85), gr, up=Paint(spider), down=Paint(spider), solid=False)
    for k in range(4):
        for x in (46, 60, 74):
            lo, hi = turn(k, (x, 85, 85), (x + 8, 115, 89))
            t = 5
            rot = (("x", t), ("z", -t), ("x", -t), ("z", t))[k]
            b.box(lo, hi, cr(.6), **{FRONT[k]: Paint(panel)}, up=cr(1), rot=(*rot, tuple((i + j) / 2 for i, j in zip(lo, hi)))).facet = "lrtb"
    # whips on the frame's corners
    for x in (43, 83):
        for z in (43, 83):
            b.box((x, 92, z), (x + 2, 113, z + 2), gr, only=FRONT, solid=False)
            b.box((x, 112, z), (x + 1, 142, z + 1), fill("stainless", 1.2), only=FRONT, solid=False)
    # discone: a spoked disc over a skirt of rods
    cone(b, C, 13, 2, 126, 142, lambda i: box(None, 0, 1, 99, "stainless", 1.4), n=6, inside=lambda i: box(None, 0, 1, 99, "stainless", 0))
    spoke = Paint(lambda f: [f.set(i, j, T("stainless", 1.6)) for j in range(f.h) for i in range(f.w)
                             if i in (9, 10) or j in (9, 10) or abs(i - j) < 1 or abs(i + j - 19) < 1 or 8.4 < math.hypot(i - 9.5, j - 9.5) < 9.6] and None)
    b.box((54, 143, 54), (74, 144, 74), None, up=round_cap(spoke, 10, 16), down=round_cap(spoke, 10, 16), solid=False).facet = "lrtb"
    b.box((62, 128, 62), (66, 146, 66), gr, only=FRONT)
    b.box((63, 146, 63), (65, 149, 65), fill("red", 0), glow=True)
    # two robots over two of the coils
    h = m.part("hover", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=1, wave="tri"))
    robot(h, *(COILS[0][0], RING + 9, COILS[0][1]))
    robot(h, *(COILS[2][0], RING + 9, COILS[2][1]))
    return m


MODELS = {
    "roboport": roboport,
}
