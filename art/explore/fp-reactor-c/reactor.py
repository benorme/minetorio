"""Nuclear reactor, the split block. A critical-assembly machine: four corner
masses of shielding stand round a cross-shaped core and are held together by tie
bars across the gap. Each corner carries a sliding jaw, an L of pale steel that a
ram pushes in on the diagonal; together the four narrow and widen the glowing
cross. Heat leaves through twelve dark couplings, three to a side; fuel goes in
at two breeches on every side. The same from all four sides."""
import math
import painters
from kit import Model, anim
from kit.paint import Face, Paint, at
from painters import T, add, bolts, box, brushed, fill, frame, h01, hseam, noise, pocket, shade, text, vseam
from shapes import _cross, _dot, sheet

painters.ERA["nuclear-reactor"] = painters.LATE
painters.PAINT.add("uranium")
W, C = 160, 80
FRONT = ("south", "east", "north", "west")
G = 17                                  # half the gap between the corner masses
R0, Y0, Y1, RISE = 71, 22, 90, 17       # half width of the block, its foot, its shoulder, the slope above
CH = 17                                 # the chamfer up each corner
CT = round(CH - (2 - math.sqrt(2)) * RISE)              # what is left of it at the head of the slope
CD = CT - 2                                             # and round the deck
R1, Y2 = R0 - RISE, Y1 + RISE           # half width and height at the head of the slope
RD, YD = R1 - 3, 113                    # the deck
HUB = 48                                # x + z of the hub's cut corner
JG, JT, JR, JS, JY, JH = 5, 16, 60, 148, 107, 32       # jaw at rest: half gap, thickness, reach, slope (r + y), top, hub cut
TRAVEL = 6
LR, LS, LY, LH, LG = 55, 140, 99, 62, 12              # the core: reach, slope (r + y), water level, hub cut, half width
OPEN = .7 * TRAVEL                      # where the sheets show the jaws


# ---- one side drawn, four sides made -------------------------------------------------
def turned(paint, k):
    """An upward face drawn for the south side, as it lies on side k."""
    if not k:
        return paint

    def fn(f):
        w, h = (f.h, f.w) if k % 2 else (f.w, f.h)
        px = paint(Face(w, h, pal=f.pal)).px
        for _ in range(k):                          # a point at (x, z) goes to (z, -x)
            px = [[px[i][len(px[0]) - 1 - j] for i in range(len(px))] for j in range(len(px[0]))]
        f.px = px
    return Paint(fn)


def spin(k, x, z):
    for _ in range(k):
        x, z = z, W - x
    return x, z


ALL = ("south", "east", "west", "up")


def put(p, k, lo, hi, paint, only=ALL, solid=True, glow=False, **faces):
    """A box drawn on the south side, carried round to side k."""
    (a, c), (b, d) = spin(k, lo[0], lo[2]), spin(k, hi[0], hi[2])
    name = lambda s: FRONT[(FRONT.index(s) + k) % 4] if s in FRONT else s        # noqa: E731
    f = {s: faces.get(s, paint) for s in only}
    f = {name(s): turned(v, k) if s == "up" and v else v for s, v in f.items()}
    return p.box((min(a, b), lo[1], min(c, d)), (max(a, b), hi[1], max(c, d)), None, solid=solid, glow=glow, **f)


def poly(p, k, bl, br, tr, tl, paint, lap=.5, over=0, wide=-.1, glow=False):
    """A flat plate with four corners, as seen from outside, given on the south side."""
    q = [(lambda s: (s[0], v[1], s[1]))(spin(k, v[0], v[2])) for v in (bl, br, tr, tl)]
    sub = lambda a, b: tuple(i - j for i, j in zip(a, b))                          # noqa: E731
    t = sub(q[1], q[0])
    n = math.sqrt(_dot(t, t))
    t = tuple(v / n for v in t)
    u = sub(q[3], q[0])
    e = _dot(u, t)
    u = tuple(v - e * s for v, s in zip(u, t))
    L = math.sqrt(_dot(u, u))
    u = tuple(v / L for v in u)
    if .7 < u[1] < .7075 and abs(t[1]) < 1e-6:      # at exactly 45 degrees the light level is a toss-up: lean every slope to the sky
        v = (u[0], u[1] * .999, u[2])
        n = math.sqrt(_dot(v, v))
        u = tuple(c / n for c in v)
    a = [_dot(sub(v, q[0]), t) for v in q]
    a0, a1 = min(a), max(a)
    w, h = max(1, math.ceil(a1 - a0 + wide)), max(1, round(L + over))
    nn = _cross(t, u)
    mid = [q[0][i] + t[i] * (a0 + a1) / 2 + u[i] * L / 2 - nn[i] * .5 for i in range(3)]

    def cut(f):
        paint(f)
        for y in range(f.h):
            b = min(1, max(0, (L / 2 + h / 2 - y - .5) / L))
            l, r = a[0] + (a[3] - a[0]) * b, a[1] + (a[2] - a[1]) * b
            for x in range(f.w):
                s = (a0 + a1) / 2 - w / 2 + x + .5
                if s < l - lap or s > r + lap:
                    f.set(x, y, None)
    return sheet(p, mid, t, u, w, h, Paint(cut), glow=glow)


def strip(p, k, total, far, y, w, paint):
    """A narrow plate along the edge x + z = total of a flat at height y, w wide, inward (w > 0: away from the middle)."""
    a, c, e = C + far, C + total - far, abs(w) * math.sqrt(.5)
    y += .12
    if w > 0:
        poly(p, k, (a, y, c), (c, y, a), (c + e, y, a + e), (a + e, y, c + e), paint, lap=0)
    else:
        poly(p, k, (c, y, a), (a, y, c), (a - e, y, c - e), (c - e, y, a - e), paint, lap=0)


def plan(fn):
    """An upward face as fn(east, south) of the middle, for a face whose near corner is (x0, z0)."""
    return lambda x0, z0: Paint(lambda f: [f.set(i, j, fn(x0 + i + .5, z0 + j + .5)) for j in range(f.h) for i in range(f.w)] and None)


def section(fn, r0, r1, y1, out):
    """A face that looks across the gap, as fn(distance from the middle, height)."""
    return Paint(lambda f: [f.set(i, j, fn(r0 + i + .5 if out else r1 - i - .5, y1 - j - .5)) for j in range(f.h) for i in range(f.w)] and None)


# ---- light ---------------------------------------------------------------------------
def U(t):
    """The uranium glow. Dark to bright; the last tone is kept for the hottest points."""
    return "uglow", max(0, min(4, int(t + .5))), 1


def fuel(f):
    """Fuel elements behind thick glass: bright rods, dark gaps, a spacer grid now and then."""
    for y in range(f.h):
        for x in range(f.w):
            r = abs(x + .5 - f.w / 2) / (f.w / 2)
            t = 2.35 - 1.5 * r * r + .5 * (noise(x // 4, y, 13, 6) - .5) - .9 * max(0, 1 - (f.h - y) / 30) * (f.h > 40)
            t += (.6, .3, -.2, -1.5)[(x + 2) % 4]
            if (f.h - y) % 14 < 2:
                t = .4 - (f.h - y) % 14 * .5
            f.set(x, y, U(t))


RODS = {(2, 1): 1, (1, 2): -1, (3, 2): -1, (2, 3): 1}            # control rods: which cells, and on which pair of quarters


def pool(x, z):
    """The core from above, under its water: a round lattice in the hub, fuel plates along the arms."""
    a, b = abs(x), abs(z)
    if min(a, b) > LG and a + b > LH:
        return None
    r = math.hypot(x, z)
    i, j = int(math.floor(x + 2.5)) % 5, int(math.floor(z + 2.5)) % 5
    if r < 25:
        cx, cz = math.floor((x + 2.5) / 5), math.floor((z + 2.5) / 5)
        if i == 0 or j == 0:                                    # 5 to a fuel element
            return U(.9)
        if (abs(cx), abs(cz)) in RODS and RODS[abs(cx), abs(cz)] * cx * cz >= 0:                   # a control rod in its channel
            return U(0)
        return U(2.45 - .02 * r + (.75 + (r < 8) * .6 if i in (2, 3) and j in (2, 3) else 0))
    if r < 27:
        return U(.4)
    if min(a, b) > LG:
        return U(1.6 - .06 * (r - 27))
    s, l = min(a, b), max(a, b)
    if l < 29:
        return U(1.4)
    q = math.floor(l) % 4                                       # plates across the arm
    return U(2.4 - .9 * (s / LG) ** 2 + (.4, .2, -.1, -1.4)[q])


def lit(d):
    """Pale steel lit by the core: d is how far this texel stands from the glow."""
    return U(2.4 - d * .5) if d < 4.5 else None


# ---- steel ---------------------------------------------------------------------------
def m_(d=0.0):
    """Shield plate: dark, clean, satin."""
    return fill("char", 1.35 + d)


def slab(right, mark=None):
    """The flat of a corner mass: thick plates stacked and studded; the edge along the gap is a machined frame."""
    def fn(f):
        m_()(f)
        joints(f)
        e = (lambda i: i) if right else (lambda i: f.w - 1 - i)
        for y in range(f.h):
            for i in range(7):
                add(f, e(i), y, .55)
            add(f, e(7), y, -1.5)
        for y in range(4, f.h - 3, 10):
            plug(f, min(e(2), e(3)), y)
        if mark:
            mark(f)
    return Paint(fn)


def joints(f):
    """The thick plates the block is stacked from, and a row of plugs in every one."""
    for y in (22, 45):
        for x in range(f.w):
            add(f, x, y, -1.7), add(f, x, y + 1, .7)


def chamfer(f):
    m_(.15)(f)
    joints(f)
    for y in range(f.h):
        add(f, 0, y, .5), add(f, f.w - 1, y, .3)
    text("96T", 6, 35, "stencil", -1.2)(f)
    for x in (3, f.w - 5):
        for y in (6, 28, 51, 62):
            plug(f, x, y)


def slope(side=0):
    """A sloping plate; `side` says on which edge the gap lies (1 left, -1 right, 0 neither)."""
    def fn(f):
        m_(.3)(f)
        for x in range(f.w):
            add(f, x, 0, .5), add(f, x, f.h - 1, -1)
        e = (lambda i: i) if side > 0 else (lambda i: f.w - 1 - i)
        if side:
            for y in range(f.h):
                for i in range(7):
                    add(f, e(i), y, .4)
                add(f, e(7), y, -1.4)
            for y in (5, 15):
                plug(f, min(e(2), e(3)), y)
        for x in range(12, f.w - 6, 10) if side > 0 else range(f.w - 14, 5, -10) if side else (f.w // 2 - 9, f.w // 2 + 7):
            plug(f, x, f.h - 6)
    return Paint(fn)


def plug(f, x, y):
    """A flush bolt two pixels across."""
    f.rect(x, y, 2, 1, T("steel", .3)), f.rect(x, y + 1, 2, 1, T("steel", -.9))
    add(f, x, y + 2, -1.1), add(f, x + 1, y + 2, -1.1)


def jamb(r, y):
    """The cut through a corner mass."""
    if r > R0 or r + y > R0 + Y1 and y < Y2 or y >= Y2 and r > RD:
        return None
    return T("char", -.6)


def deck(x, z):
    if x < G or z < G or x + z < HUB + 1 or x + z > 2 * RD - CD - 1:
        return None
    return T("char", 1.5)


def shoulder(x, z):
    if x < G or z < G or x + z < HUB + 6 or x > R1 or z > R1 or x + z > 2 * R1 - CT - 1:
        return None
    return T("char", .4)


def pale(d=0.0, along="h"):
    return brushed(d, along)


def jaw_face(r, y):
    """The side of a jaw that looks across the gap: steel, green where the core lights it."""
    if r > JR or r + y > JS - 1:
        return None
    if (JS - r - y) * .7071 < 7.3 and .8 < (JR - r + y - JS + JR) * .7071 < (JY - JS + JR) * 1.4142 - .8:
        return None                                 # the strip along the slope covers this
    r += OPEN
    d = max(r - LR, y - LY, (r + y - LS) * .7) if r + y > LS or r > LR or y > LY else 0
    if r < 34 and y > LY:
        d = y - LY
    return lit(max(0, d)) or T("stainless", .2 - .03 * d)


def jaw_top(x, z):
    if x + z < JH + 1 or x < JG or z < JG or x >= JG + JT and z >= JG + JT and x + z > 60:
        return None
    d = min(x - JG if z > 27 else 9, z - JG if x > 27 else 9, 9)
    return T("stainless", 1.2 if d < 1.2 else .65)


def coupling(f):
    """The end of a contact: a bolted plate and the four bars of the heat pipe in it, all dark metal."""
    fill("char", .9)(f)
    frame("char", 1.0, 1)(f)
    for x in (1, f.w - 3):
        for y in (2, f.h - 4):
            f.rect(x, y, 2, 2, T("steel", -.2))
    for j in range(14):
        for i in range(18):
            x, y = abs(i - 8.5), abs(j - 6.5)
            f.set(2 + i, 2 + j, T("char", -2) if x < 1 or y < 1 or x < 3 and y < 3 else T("steel", -1.2 if x > 7.6 or y > 5.6 else -1.8))


def bars_top(f):
    for y in range(f.h):
        for x in range(f.w):
            r = abs(x + .5 - f.w / 2)
            f.set(x, y, T("ink", 0) if r < 2 else T("steel", -1.8 if r < 3 else -.2 if r > 8 else -1.0))


def bars_side(f):
    fill("steel", -1.1)(f)
    for x in range(f.w):
        for y, d in ((0, .8), (5, -.6), (6, -9), (7, -9), (8, .7), (f.h - 1, -1)):
            add(f, x, y, d)


def forged(d=0.0):
    """Tie bars and trunnions: bare forged steel, darker than the jaws."""
    return fill("steel", -1.1 + d) + shade(0, 0, 99, 1, .9) + shade(0, -1, 99, 1, -1)


def pin(f):
    """The head of a pin: eight-sided, with a centre mark."""
    for y in range(f.h):
        for x in range(f.w):
            a, b = abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)
            f.set(x, y, T("char", -1) if a + b > 4.5 else T("steel", -1.4) if a < 1 and b < 1 else T("steel", -.2 if y < 2 else -.7))


def breech(f):
    """A fuel breech: a round shielded plug in a square housing, a grab bar across it."""
    fill("char", .5)(f)
    f.rect(0, 0, f.w, 3, T("uranium", .9)), f.rect(0, 3, f.w, 1, T("char", -1.4))
    cx, cy = f.w / 2, f.h / 2 + 1.5
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - cx, y + .5 - cy)
            if r < 5.8:
                f.set(x, y, T("ink", 0) if r > 4.7 else T("char", 2.2 if y < cy else 1.4))
    f.rect(int(cx) - 3, int(cy) - 1, 6, 2, T("steel", .5)), f.rect(int(cx) - 3, int(cy) + 1, 6, 1, T("char", -1))
    for x, y in ((1, 5), (f.w - 3, 5), (1, f.h - 3), (f.w - 3, f.h - 3)):
        f.rect(x, y, 2, 1, T("steel", 0)), f.rect(x, y + 1, 2, 1, T("char", -1))


def trunnion(b, k):
    """The stub a cask is lifted by, on the chamfer."""
    s = math.sqrt(.5)
    d0 = (2 * R0 - CH) * s
    y = 73
    at_ = lambda d: (C + d * s, y, C + d * s)                                       # noqa: E731
    for r, a0, a1, paint in ((9, 0, 3, fill("char", 1.8)), (6, 3, 10, fill("steel", -.5) + shade(0, 0, 99, 1, -1))):
        p, q = (spin(k, at_(d0 + a)[0], at_(d0 + a)[2]) for a in (a0, a1))
        p, q = (p[0], y, p[1]), (q[0], y, q[1])
        u = [(j - i) / (a1 - a0) for i, j in zip(p, q)]
        side = _cross((0, 1, 0), u)
        half = r * math.tan(math.pi / 8)
        w = math.ceil(2 * half + .4)
        for i in range(8):
            a = math.tau * i / 8
            e = tuple((1 if j == 1 else 0) * math.cos(a) + side[j] * math.sin(a) for j in range(3))
            t = _cross(u, e)
            sheet(b, [(p[j] + q[j]) / 2 + e[j] * (r - .5) for j in range(3)], t, u, w, a1 - a0, paint)

        def cap(f, r=r):
            fill("char" if r > 7 else "steel", 1.8 if r > 7 else -.1)(f)
            for j in range(f.h):
                for i in range(f.w):
                    x, z = abs(i + .5 - f.w / 2), abs(j + .5 - f.h / 2)
                    if max(x, z, (x + z) * s) > r + .2:
                        f.set(i, j, None)
                    elif r < 7 and math.hypot(x, z) < 2.6:
                        f.set(i, j, T("char", -.5))
        t = _cross((0, 1, 0), u)
        sheet(b, [q[j] - u[j] * .5 for j in range(3)], t, (0, 1, 0), 2 * r, 2 * r, Paint(cap))


def ram(b, j, k):
    """What pushes a jaw: a cylinder bolted to the deck on the diagonal, its rod pinned to the jaw."""
    turn = ("y", 45 + 90 * k, (C, 0, C))            # east of the middle becomes the corner of side k... drawn along +z
    d = [fill("char", 1.8) + shade(0, 0, 99, 1, .8), fill("steel", .8)]

    def bx(p, w, y0, y1, a0, a1, paint, up=None, only=ALL):
        p.box((C - w, y0, C + a0), (C + w, y1, C + a1), None, solid=False, rot=turn, **{s: (up or paint) if s == "up" else paint for s in only})
    bx(b, 7, YD, YD + 1, 41, 61, d[0], fill("char", 1.2) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5))
    bx(b, 5, YD + 1, YD + 6, 44, 60, d[0], fill("char", 2) + shade(0, 0, 2, 99, .6), ("east", "west", "south", "north", "up"))
    cap = b.boxes[-1]                               # its outer end is round
    cap.paint["south"] = Paint(lambda f: [f.set(x, y, T("graphite", .5) if math.hypot(x + .5 - f.w / 2, (y + .5 - f.h / 2) * 1.5) > 4 else T("steel", -.6)) for x in range(f.w) for y in range(f.h)] and None)
    bx(b, 6, YD + 1, YD + 7, 41, 44, forged(.4), fill("steel", 0), ("east", "west", "south", "north", "up"))
    bx(j, 2, YD + 1, YD + 4, 26, 44, d[1], None, ("east", "west", "up"))
    bx(j, 4, JY, YD + 5, 24, 28, forged(.2), fill("steel", -.2), ("east", "west", "south", "north", "up"))


# ---- the machine ---------------------------------------------------------------------
def reactor():
    m = Model("nuclear-reactor", (5, 5), "none", res=32, contact=0, pose={"work": .35})
    b, g = m.part("body"), m.part("core")
    gr = fill("graphite", .8)
    b.box((0, 0, 0), (W, 3, W), gr, up=fill("graphite", .2))
    far = C + LR + 1
    for k in range(4):
        # plinth: black, square, forked
        pl = gr + shade(0, 0, 99, 1, .9)
        put(b, k, (C + G, 3, C + G), (153, Y0, 153), pl, only=("south", "west", "up"), south=pl + pocket(8, y=11, w=14, h=5) + text("FUEL", 8, 3, "steel", .5), up=fill("graphite", 1.2) + bolts(y=-3, pitch=8) + bolts(x=-3, pitch=8))
        put(b, k, (7, 3, C + G), (C - G, Y0, 153), pl, only=("south", "east"), south=pl + pocket(56 - 22, y=11, w=14, h=5) + text("FUEL", 34, 3, "steel", .5))
        # contacts
        for x in (16, 80, 144):
            z = 153 if x != C else far
            put(b, k, (x - 9, 5 if x == C else 3, z), (x + 9, 19, 157), Paint(bars_side), only=("east", "west", "up"), up=Paint(bars_top) + (Paint(lambda f: f.rect(7, 0, 4, f.h, None)) if x == C else painters.NOTHING), solid=False)
            put(b, k, (x - 11, 3, 157), (x + 11, 21, 160), fill("char", .8), only=("south", "north", "east", "west", "up"), south=Paint(coupling), up=fill("char", 1.2) + bolts(y=1, pitch=5))
        put(g, k, (C - 2, 17, far), (C + 2, 18, 157), None, only=("up",), solid=False, glow=True, up=Paint(lambda f: [f.set(i, j, U(2.1 if 0 < i < 3 else 1)) for i in range(4) for j in range(f.h)] and None))
        # the corner masses: flats, chamfer, slopes, deck
        z = C + R0
        put(b, k, (C + G, Y0, C + G), (C + R0 - CH, Y1, z), None, only=("south",), south=slab(True))
        put(b, k, (C - R0 + CH, Y0, C + G), (C - G, Y1, z), None, only=("south",), south=slab(False))
        x1, x2 = C + R0 - CH, C + R1 - CH + 2 * RISE * (1 - .7071) * 1.0
        x2 = 2 * C + (2 * R0 - CH) - RISE * math.sqrt(2) - (C + R1)               # where the head of the slope meets the chamfer
        poly(b, k, (x1, Y0, z), (z, Y0, x1), (z, Y1, x1), (x1, Y1, z), Paint(chamfer), lap=.9, wide=.4)
        poly(b, k, (C + G, Y1, z), (x1, Y1, z), (x2, Y2, C + R1), (C + G, Y2, C + R1), slope(1), over=.9)
        poly(b, k, (W - x1, Y1, z), (C - G, Y1, z), (C - G, Y2, C + R1), (W - x2, Y2, C + R1), slope(-1), over=.9)
        poly(b, k, (x1, Y1, z), (z, Y1, x1), (C + R1, Y2, x2), (x2, Y2, C + R1), slope(), lap=.9, over=.9)
        put(b, k, (C + G, Y2 - 1, C + G), (C + R1, Y2, C + R1), None, only=("up",), solid=False, up=plan(shoulder)(G, G))
        # straight strips where a flat is cut across the corner, so that no edge is stepped
        strip(b, k, 2 * RD - CD, RD, YD, -4, fill("char", 1.75))
        strip(b, k, 2 * R1 - CT, R1, Y2, -4, fill("char", .65))
        strip(b, k, HUB, HUB - G, YD, 4, fill("char", 1.75))
        dk = fill("uranium", .3) + shade(0, 0, 99, 1, .6) + shade(0, -1, 99, 1, -1)
        put(b, k, (C + G, Y2, C + G + 14), (C + RD - CD, YD, C + RD), None, only=("south",), south=dk)
        put(b, k, (C - RD + CD, Y2, C + G + 14), (C - G, YD, C + RD), None, only=("south",), south=dk)
        put(b, k, (C + G, YD - 1, C + G), (C + RD, YD, C + RD), None, only=("up",), solid=False, up=plan(deck)(G, G))
        poly(b, k, (C + RD - CD, Y2, C + RD), (C + RD, Y2, C + RD - CD), (C + RD, YD, C + RD - CD), (C + RD - CD, YD, C + RD), dk, lap=.9, wide=.4)
        poly(b, k, (C + HUB - G, 96, C + G), (C + G, 96, C + HUB - G), (C + G, YD, C + HUB - G), (C + HUB - G, YD, C + G), m_(.2))
        lo = C + HUB - G
        put(b, k, (C + G, 3, lo), (C + G + 1, YD, z), None, only=("west",), solid=False, west=section(jamb, HUB - G, R0, YD, True))
        put(b, k, (C - G - 1, 3, lo), (C - G, YD, z), None, only=("east",), solid=False, east=section(jamb, HUB - G, R0, YD, False))
        # fuel breeches, either side of the gap
        for x in (48, 112):
            put(b, k, (x - 9, 24, z), (x + 9, 40, z + 5), fill("char", .6), south=Paint(breech), up=fill("char", 1.6))
        # tie bars: an eye at each end, a pin through it into a cleat on the block
        for y in (43, 75):
            for x in (C - G - 19, C + G + 1):
                put(b, k, (x, y - 3, z), (x + 18, y + 13, z + 2), fill("char", 1.9) + shade(0, -1, 99, 1, -1))
                put(b, k, (x + 3, y - 1, z + 2), (x + 15, y + 11, z + 7), forged(.3), only=(*ALL, "down"), up=fill("steel", 0))
                put(b, k, (x + 6, y + 2, z + 7), (x + 12, y + 8, z + 9), fill("char", 1.2) + shade(0, 0, 99, 1, 1), only=(*ALL, "down"), south=Paint(pin))
            put(b, k, (C - G - 4, y + 1, z + 3), (C + G + 4, y + 9, z + 7), forged(), only=("south", "up", "down"), up=fill("steel", -.2))
        # the foot of the gap, black
        put(b, k, (C - G, 3, C + G), (C + G, 20, C + LR - 1), fill("graphite", -1), only=("south", "up"))
        trunnion(b, k)
        # the core
        put(g, k, (C - LG, 18, C + LR - 1), (C + LG, LS - LR, C + LR), None, only=("south",), solid=False, glow=True, south=Paint(fuel))
        poly(g, k, (C - LG, LS - LR, C + LR), (C + LG, LS - LR, C + LR), (C + LG, LY, C + LS - LY), (C - LG, LY, C + LS - LY), Paint(fuel), glow=True)
        # the jaw in this corner and the ram that drives it
        s = math.sqrt(.5)
        ax = spin(k, C + 1, C + 1)
        j = m.part("jaw%d" % k, anim=anim("slide", (0, 0, 0), ((ax[0] - C) * s, 0, (ax[1] - C) * s), "work", scale=round(TRAVEL * math.sqrt(2), 3), wave="tri"))
        e = JG + JT
        f1 = pale(.4) + shade(0, 0, 99, 1, .6)
        put(j, k, (C + JG, 20, C + 27), (C + e, JS - JR, C + JR), None, only=("south",), south=f1 + shade(0, 0, 1, 99, .9))
        put(j, k + 1, (C - e, 20, C + 27), (C - JG, JS - JR, C + JR), None, only=("south",), south=f1 + shade(-1, 0, 1, 99, .9))
        top = C + JS - JY
        poly(j, k, (C + JG, JS - JR, C + JR), (C + e, JS - JR, C + JR), (C + e, JY, top), (C + JG, JY, top), pale(.7))
        poly(j, k + 1, (C - e, JS - JR, C + JR), (C - JG, JS - JR, C + JR), (C - JG, JY, top), (C - e, JY, top), pale(.7))
        put(j, k, (C + JG, JY - 1, C + JG), (top, JY, top), None, only=("up",), solid=False, up=plan(jaw_top)(JG, JG))
        lo = C + JH - JG
        put(j, k, (C + JG, 20, lo), (C + JG + 1, JY, C + JR), None, only=("west",), solid=False, west=section(jaw_face, JH - JG, JR, JY, True))
        put(j, k + 1, (C - JG - 1, 20, lo), (C - JG, JY, C + JR), None, only=("east",), solid=False, east=section(jaw_face, JH - JG, JR, JY, False))
        poly(j, k, (lo, 93, C + JG), (C + JG, 93, lo), (C + JG, JY, lo), (lo, JY, C + JG), section(lambda r, y: lit(y - LY) or T("stainless", -.2), 0, 38, JY, True))
        strip(j, k, JH, JH - JG, JY, 4, fill("stainless", .9) + shade(0, -1, 99, 1, .7))
        ra, ya, rb, yb, q = JR, JS - JR, JS - JY, JY, 8 * math.sqrt(.5)
        edge = Paint(lambda f: [f.set(i, n, lit(8.6 - n) or T("stainless", .5 if n == 0 else 0)) for i in range(f.w) for n in range(f.h)] and None)
        x_ = C + JG
        poly(j, k, (x_, yb - q, C + rb - q), (x_, ya - q, C + ra - q), (x_, ya, C + ra), (x_, yb, C + rb), edge, lap=.2, over=.6)
        x_ = C - JG
        poly(j, k + 1, (x_, ya - q, C + ra - q), (x_, yb - q, C + rb - q), (x_, yb, C + rb), (x_, ya, C + ra), edge, lap=.2, over=.6)
        ram(b, j, k)
    g.box((C - LS + LY, LY - 1, C - LS + LY), (C + LS - LY, LY, C + LS - LY), None, up=plan(pool)(LY - LS, LY - LS), solid=False, glow=True)
    return m


def models():
    return [reactor()]
