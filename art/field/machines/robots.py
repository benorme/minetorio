"""Robots and their port."""
import math
import painters
from kit import anim, Model
from kit.paint import Face, Paint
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


# ==== logistic-robot, construction-robot ==== from fp-robots/robots.py
# The roboport's two aircraft: small working drones, not toys.
#
# `logistic-robot`: a heavy-lift cargo quadcopter. Square, four rotors on an X,
# tall gear that straddles the load, two jaws under the belly.
# `construction-robot`: a contact-inspection drone. Long and low, its four rotors
# in two stacked pairs, two folded tool arms past the nose, a lamp under the chin.
#
# Shapes: 0 in flight; 1 the same from far off, 8 quads; 2 folded up for a cell of
# the roboport; 3 as 0 with a sample load, for pictures only (the game hangs the
# real item at `attach.hand`, the middle of its top face).

C_ROBOT = 16                                          # the middle of the one-tile footprint
NEAR, FAR, FOLDED, SAMPLE = [0, 3], [1], [2], [3]
DOWN = 1.4                                      # tones added to what faces the ground, where the light is half


def art(rows, key):
    """A small face drawn texel by texel, a letter each; `.` is clear."""
    def fn(f):
        assert len(rows) == f.h and all(len(r) == f.w for r in rows), (rows, f.w, f.h)
        for y, r in enumerate(rows):
            for x, c in enumerate(r):
                f.set(x, y, None if c == "." else key[c])
    return Paint(fn)


def flip(rows):
    return [r[::-1] for r in rows]


def inks(trim, lift=0):
    t = lambda m, d=0: T(m, d + lift)                                  # noqa: E731
    return {"C": t("cream", 1.9), "c": t("cream", 1), "k": t("cream", -.2), "s": t("cream", -1.6), "g": t("graphite", 1), "G": t("graphite", 2.8), "i": T("ink"),
            "T": t(trim, 1), "t": t(trim), "d": t(trim, -1.4), "S": t("stainless", .8), "m": t("steel", .2), "M": t("steel", -1.4), "u": t("copper", 1.2),
            "b": ("cold", 2), "B": ("cold", 4), "O": ("go", 0, 1), "L": ("room", 4, 1), "l": ("room", 3, 1), "r": t("rubber", 1.4)}


def rotor_robot(trim, r, lift=0):
    """Two pale blades on the grey of their own wake; the painted tips draw a dim ring."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x, y = i + .5 - f.w / 2, j + .5 - f.h / 2
                q = math.hypot(x, y)
                a = (math.atan2(y, x) / math.pi + .1 * q / r) % 1          # 0 to 1 over each half turn, a blade at 0
                blade = min(a, 1 - a) * math.pi * q < 1
                f.set(i, j, None if q > r + .1 else T("graphite", 1.6 + lift) if q < 1.5 else T(trim, (.7 if a < .22 else -1) + lift) if q > r - 1.05
                      else T("steel", 1.7 + lift) if blade else T("steel", .3 - 1.1 * a + lift))
    return Paint(fn)


def spinner(m, name, x, z, y, r, trim, way):
    p = m.part(name, shapes=NEAR, anim=anim("spin", (C_ROBOT + x, 0, C_ROBOT + z), (0, 1, 0), "work", scale=900 * way))
    raw(p, (C_ROBOT + x - r, y, C_ROBOT + z - r), (C_ROBOT + x + r, y + 1, C_ROBOT + z + r), None, up=rotor_robot(trim, r), down=rotor_robot(trim, r, DOWN), solid=False)


def raw(b, *a, **k):
    x = b.box(*a, **k)
    x.raw = True
    return x


def plan(discs, trim, r, lift=0, more=()):
    """All the rotors on one sheet, for the far shape; `more` is (x, z, w, h, texel) from its middle."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, None)
        for x, z, w, h, t in more:
            f.rect(f.w // 2 + x, f.h // 2 + z, w, h, t)
        for x, z in discs:
            d = rotor_robot(trim, r, lift)(Face(2 * r, 2 * r, pal=f.pal))
            for j, row in enumerate(d.px):
                for i, t in enumerate(row):
                    if t:
                        f.set(f.w // 2 + x - r + i, f.h // 2 + z - r + j, t)
        if lift:                                # a face seen from below has south at its top
            f.px.reverse()
    return Paint(fn)


def hull(b, lo, hi, front, rear, flank, roof, belly, k, u):
    raw(b, lo, hi, None, north=art(front, k), south=art(rear, k), east=art(flip(flank), k), west=art(flank, k), up=art(roof, k), down=art(belly, u))


def logistic():
    m = Model("logistic-robot", (1, 1), "robot", res=32, contact=0, pose={"work": 0, "progress": 1})
    k, u = inks("freight"), inks("freight", DOWN)
    front = ["CCCCCCCCCC", "ciiiiiiiic", "kiiiiiibBk", "ttggggggtt"]
    rear = ["CCCCCCCCCC", "ciiiiiitTc", "kimmmmitOk", "sggggggggs"]
    flank = ["CCCCCCTTCC", "iiicccTTmc", "iiikkkTTmk", "ggggggddgg"]
    roof = ["cccccccccc", "cccccccccc", "gcssssssck", "ccsttttscc", "kksttttskk", "ccsMSSMscc", "ccsttttscc", "gcssssssck", "cccccccccc", "cccmccmccc"]
    belly = ["cccccccccc", "ccccsscccc", "ccgiiiigcc", "ctiuuuuitc", "ctiuiiuitc", "ctiuiiuitc", "ctiuuuuitc", "ccgiiiigcc", "ccccsscccc", "cccccccccc"]
    b = m.part("body", shapes=NEAR + FAR)
    hull(b, (11, 7, 11), (21, 11, 21), front, rear, flank, roof, belly, k, u)

    D, Q = 7, 4                                  # rotor centres from the middle, and their radius: the roboport's own
    M = round(D * 2 ** .5) - 2                   # inner side of the motor, along the diagonal

    def boom(f):                                 # a sheet to each diagonal, 30 long, 12 high: boom, motor, leg, charging foot
        f.rect(0, 0, f.w, f.h, None)
        for s in (0, 1):
            X = lambda r, w=1: 15 + r if s else 15 - r - w             # noqa: E731
            f.rect(X(4, M - 4), 2, M - 4, 1, T("graphite", 2.8)), f.rect(X(4, M - 4), 3, M - 4, 1, T("graphite", 1.2))
            f.rect(X(M, 4), 1, 4, 3, T("graphite", 1.4)), f.rect(X(M, 4), 2, 4, 1, T("freight", .5)), f.rect(X(M + 1, 2), 0, 2, 1, T("steel", 1))
            f.rect(X(M + 2, 1), 4, 1, 7, T("steel", .2)), f.rect(X(M + 1, 3), 11, 3, 1, T("copper", 1.2))
    g = m.part("gear", shapes=NEAR)
    for a in (45, -45):
        raw(g, (1, 0, 16), (31, 12, 17), None, north=Paint(boom), south=Paint(boom), solid=False, rot=("y", a, (16, 0, 16.5)))
    at = [(-D, -D), (D, -D), (D, D), (-D, D)]
    for i, (x, z) in enumerate(at):
        spinner(m, "rotor-" + "abcd"[i], x, z, 12, Q, "freight", 1 if i % 2 else -1)
    # the grab: flat under the belly when empty, down round the load when not
    jaw = art(["gGGGGGGg", ".M....M.", ".m....m.", ".m....m.", ".TTTTTT.", ".rrrrrr."], k)
    for s, x in ((-1, 11), (1, 20)):
        j = m.part("jaw-" + "w e"[s + 1], shapes=NEAR, anim=anim("swing", (x + (s > 0), 7, 16), (0, 0, 1), "progress", scale=84 * s, offset=-84 * s))
        raw(j, (x, 1, 12), (x + 1, 7, 20), None, east=jaw, west=jaw, solid=False)
    m.attach = {"hand": {"part": "body", "pos": [16, 6, 16]}}          # up to 8 across and 8 tall
    f = m.part("far", shapes=FAR)
    e = D + Q
    raw(f, (16 - e, 11, 16 - e), (16 + e, 12, 16 + e), None, up=plan(at, "freight", Q), down=plan(at, "freight", Q, DOWN), solid=False)
    # folded: booms swung in, blades stopped, gear up. At y 1, as the roboport's own noses hang; the kit drops an underside at y 0
    f = m.part("folded", shapes=FOLDED)
    low = "gggmggmggg"
    hull(f, (11, 1, 11), (21, 6, 21), front + [low], rear + [low], flank + ["gggggggggg"], roof, belly, k, u)
    pack = ["gggg..gggg", "gSSg..gSSg", "gSSg..gSSg", "gggg..gggg"]
    raw(f, (11, 6, 11), (21, 7, 21), None, up=art(pack + ["....gg...."] * 2 + pack, k), solid=False)
    s = m.part("sample", shapes=SAMPLE, anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=0))
    raw(s, (12, -2, 12), (20, 6, 20), painters.planks(1.4, w=4) + painters.frame("crate", 1, 1), up=painters.planks(1.5, "v", 4))
    return m


def construction():
    m = Model("construction-robot", (1, 1), "robot", res=32, contact=0, pose={"work": 0, "progress": 0})
    k, u = inks("works"), inks("works", DOWN)
    front = ["CCCCCCCC", "ciiiiiic", "kibBiiik", "gggggLLL"]
    rear = ["CCCCCCCC", "ciiiitTc", "kimmitOk", "sggggggs"]
    flank = ["CCCCCCCCCCCCCC", "iiiccTTTTccmcm", "iiikkttttkkmkm", "gggggggggggggg"]
    roof = ["ccsTTscc", "ccsTTscc", "ccsttscc", "gcsttscg", "kksddskk", "ccsttscc", "ccsMMscc", "ccsSSscc", "ccsttscc", "kksddskk", "gcsttscg", "cmsttsmc", "cmsttsmc", "kkkkkkkk"]
    belly = ["cccccccc", "ccggggcc", "ctgiigtc", "ctiuuitc", "ctuuuutc", "ctuiiutc", "ctuiiutc", "ctuuuutc", "ctiuuitc", "ccgiigcc", "cccccccc", "cggggggc", "ggLLLLgg", "ggllllgg"]
    b = m.part("body", shapes=NEAR + FAR)
    hull(b, (12, 6, 9), (20, 10, 23), front, rear, flank, roof, belly, k, u)

    def boom(f):                                 # one sheet across, 26 wide, 15 high: boom, two motors on a mast, leg, foot
        f.rect(0, 0, f.w, f.h, None)
        for s in (0, 1):
            X = lambda r, w=1: 13 + r if s else 13 - r - w             # noqa: E731
            f.rect(X(3, 5), 6, 5, 1, T("graphite", 2.8)), f.rect(X(3, 5), 7, 5, 1, T("graphite", 1.2))
            f.rect(X(7, 2), 0, 2, 8, T("steel", .4)), f.rect(X(6, 4), 5, 4, 3, T("graphite", 1.4)), f.rect(X(6, 4), 6, 4, 1, T("works", .5)), f.rect(X(6, 4), 2, 4, 1, T("graphite", 1.4))
            f.rect(X(9, 1), 8, 1, 6, T("steel", .2)), f.rect(X(8, 3), 14, 3, 1, T("copper", 1.2))
    g = m.part("gear", shapes=NEAR)
    raw(g, (3, 0, 16), (29, 15, 17), None, north=Paint(boom), south=Paint(boom), solid=False)
    for n, x, y, w in (("a", -8, 14, 1), ("b", 8, 14, -1), ("c", -8, 10, -1), ("d", 8, 10, 1)):
        spinner(m, "rotor-" + n, x, 0, y, 4, "works", w)
    # tool arms, folded: out to the elbow and back underneath to the tool
    grip = ["TTTTSSSSSSgg", "TTTTSSSSSSgg", "TggTMMMMMMgg", "tttt......g.", "tttmmmmM.S..", "..MmmmmMSS.."]
    torch = ["TTTTSSSSSSgg", "TTTTSSSSSSgg", "TggTMMMMMMgg", "tttt......g.", "tttmmmmgguu.", "..Mmmmmgg..."]
    for n, s, rows in (("w", -1, grip), ("e", 1, torch)):
        x = 9 if s < 0 else 21
        j = m.part("arm-" + n, shapes=NEAR, anim=anim("swing", (x + 1, 7, 12), (1, 0, 0), "progress", scale=-55))
        raw(j, (x, 3, 1), (x + 2, 9, 13), None, west=art(rows, k), east=art(flip(rows), k), up=art([[c] * 2 for c in rows[0]], k),
            down=art([[c] * 2 for c in rows[5][::-1]], u), solid=False, rot=("y", 8 * s, (x + 1, 0, 13)))
    def far(d):
        bits = [(q, -15, 2, 11, T("stainless", .4 + d)) for q in (-6, 4)] + [(q, -15, 2, 3, T("works", .6 + d)) for q in (-6, 4)]
        return plan([(-8, 0), (8, 0)], "works", 4, d, bits)
    f = m.part("far", shapes=FAR)
    raw(f, (4, 10, 1), (28, 11, 31), None, up=far(0), down=far(DOWN), solid=False)
    f = m.part("folded", shapes=FOLDED)
    hull(f, (12, 1, 10), (20, 6, 22), ["CCCCCCCC", "TiiiiiiT", "TibBiiiT", "tggggLLt", "dgmggmgd"], rear + ["gggggggg"],
         ["CCCCCCCCCCCC", "TccccccccccS", "TSSSSSSSSSgg", "TkkkkkkkkkkS", "dmmmmmmMgggg"], roof[1:13], belly[1:13], k, u)
    pack = [".gggggg."] + [".gSSSSg."] * 2 + [".gggggg."]
    raw(f, (12, 6, 10), (20, 7, 22), None, up=art(pack + ["...gg..."] * 4 + pack, k), solid=False)
    return m


MODELS = {
    "roboport": roboport,
    "logistic-robot": logistic,
    "construction-robot": construction,
}
