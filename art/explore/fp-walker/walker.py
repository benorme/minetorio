"""The walker: a six-legged walking harvester grown to plant size. A low cab
slung over the front edge of a slewing frame, a power pack behind it, and three
legs down each side: an excavator's boom out to a knee, and a jack-up rig's leg
standing in it, with a sliding inner leg and a wide foot. Boom, knee and
sliding leg are each worked by a ram you can see. Belly five blocks up."""
import math
import painters
import shapes
from kit import Model, anim
from kit.paint import Paint
from painters import (T, _G, add, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, recess,
                      shade, slots, text, vseam)
from shapes import lamp, lug, round_cap

painters.PAINT.add("drab")
painters.ERA["spidertron"] = painters.NEW          # late, but its feet are in the mud

UP = (0, 1, 0)
HAIR = .06                                         # each wall sits this far inside its place: neighbours cross and no light shows between
CR, DR, CH = fill("cream"), fill("drab"), fill("char", .2)


# ---- vectors and three solids any way up -------------------------------------------
def vec(a, b, k=1):
    return tuple(p + q * k for p, q in zip(a, b))


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def sheet(b, C, t, u, w, h, out=None, inn=None):
    """`shapes.sheet`, but exact for walls that stand nearly upright. There the
    turn's axis is nearly vertical, and the box, which starts on the grid, can end
    up half a pixel high; starting it further off along the grid cancels that."""
    n = cross(t, u)
    R = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)))
    if ang < 1e-3 or ang > math.pi - 1e-3:
        return shapes.sheet(b, C, t, u, w, h, out, inn)
    s = 2 * math.sin(ang)
    ax = (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s
    m = max(range(3), key=lambda k: abs(ax[k]))                  # solve for the axis' own direction, try the other two
    i, j = [k for k in range(3) if k != m]
    half, best = (w / 2, h / 2, .5), None
    base = [round(C[k] - half[k]) for k in range(3)]
    for far in (3, 40):
        for di in range(-far, far + 1):
            for dj in range(-far, far + 1):
                lo = list(base)
                lo[i] += di
                lo[j] += dj
                e = [C[k] - lo[k] - half[k] for k in range(3)]
                off = round((e[i] * ax[i] + e[j] * ax[j]) / ax[m] + e[m])
                lo[m], e[m] = lo[m] + off, e[m] - off
                miss = abs(sum(a * c for a, c in zip(e, ax))) + .0002 * math.hypot(di, dj)
                if best is None or miss < best[0]:
                    best = miss, tuple(lo), e
        if best[0] < .012:
            break
    _, lo, e = best
    al = sum(a * c for a, c in zip(e, ax))
    e = [a - al * c for a, c in zip(e, ax)]
    q, f = cross(ax, e), 1 / (2 * math.tan(ang / 2))
    rot = ax, round(math.degrees(ang), 5), tuple(round(lo[k] + half[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    x = b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + 1), None, south=out, north=inn, solid=False, rot=rot)
    x.facet, x.plain = "lrtb", True
    return x


def beam(b, p, q, t, w, d, out=None, inn=None, right=None, left=None, head=None, tail=None):
    """A box beam from p to q. `t` runs across it (w wide); `out` is the side
    t x (q - p) and `inn` the other, drawn with q at the top; the flanks `right`
    (+t) and `left` are drawn lying down, `out` at the top. head closes q."""
    v = vec(q, p, -1)
    L = math.sqrt(sum(k * k for k in v))
    u = tuple(k / L for k in v)
    n = cross(t, u)
    C = tuple((j + k) / 2 for j, k in zip(p, q))
    neg = lambda a: tuple(-k for k in a)                         # noqa: E731
    made = []
    for paint, nn, off, a, e, W, H in ((out, n, d / 2, t, u, w, L), (inn, neg(n), d / 2, neg(t), u, w, L), (right, t, w / 2, u, n, L, d),
                                       (left, neg(t), w / 2, neg(u), n, L, d)):
        if paint:
            made.append(sheet(b, vec(C, nn, off - .5 - HAIR), a, e, max(1, round(W)), max(1, round(H)), paint))
    if head:
        made.append(sheet(b, vec(q, u, -.5 - HAIR), neg(t), n, round(w), round(d), head))
    if tail:
        made.append(sheet(b, vec(p, u, .5 + HAIR), t, n, round(w), round(d), tail))
    return made


def corners_off(paint, c):
    """Half an octagon: a square less its corners. Two of them, an eighth of a
    turn apart, close the end of a drum exactly, with straight edges."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if min(x, f.w - 1 - x) < c and min(y, f.h - 1 - y) < c:
                    f.set(x, y, None)
    return Paint(fn)


def octagon(b, C, a, u, w, paint, under=None):
    """An octagon with flats w wide, facing a x u. Closes exactly for w 7, 10 and 14."""
    n, s = round(w / math.tan(math.pi / 8)), math.sqrt(.5)
    nn = cross(a, u)
    a2 = tuple((p + q) * s for p, q in zip(a, u))
    u2 = tuple((q - p) * s for p, q in zip(a, u))
    return [sheet(b, vec(C, nn, -.5), a, u, n, n, corners_off(paint, (n - w) // 2)),
            sheet(b, vec(C, nn, -.56), a2, u2, n, n, corners_off(under or paint, (n - w) // 2))]


def drum(b, C, k, up, w, L, side, cap=None, skip=(), under=None):
    """An eight-sided drum on axis k, its flats w wide."""
    r = w / 2 / math.tan(math.pi / 8)
    e2 = cross(k, up)
    for i in range(8):
        if i in skip:
            continue
        a = math.tau * i / 8
        e = tuple(math.cos(a) * p + math.sin(a) * q for p, q in zip(up, e2))
        sheet(b, vec(C, e, r - .5 - HAIR), k, cross(e, k), round(L), w, side)
    if cap:
        for s in (1, -1):
            kk = tuple(s * c for c in k)
            octagon(b, vec(C, kk, L / 2 - HAIR), cross(up, kk), up, w, cap, under)


# ---- paint for the legs ------------------------------------------------------------
def lit(top=.8, low=-1.0):
    """Box-section edges: the top one catches the sky, the bottom one is in shade."""
    return shade(0, 0, 400, 1, top) + shade(0, -1, 400, 1, low)


def long(top=.5, low=-.7):
    return shade(0, 0, 1, 400, top) + shade(-1, 0, 1, 400, low)


def rod(d=0):
    """A chromed rod: one bright line, one dark."""
    def fn(f):
        n = min(f.w, f.h)
        for y in range(f.h):
            for x in range(f.w):
                k = y if f.w >= f.h else x
                f.set(x, y, T("stainless", d + (1.9 if k == n // 3 else -.9 if k == n - 1 else .5)))
    return Paint(fn)


def barrel(f):
    """A cylinder: dark paint, a lit line along it, a steel gland at the rod end."""
    fill("char", .3)(f)
    lying = f.w >= f.h
    n, L = (f.h, f.w) if lying else (f.w, f.h)
    for a in range(L):
        for k in range(n):
            x, y = (a, k) if lying else (k, a)
            add(f, x, y, 1.0 if k == 1 else -1.1 if k == n - 1 else 0)


def ram(bp, rp, p, q, t, k=.58, w=6):
    m = vec(p, vec(q, p, -1), k)
    B = Paint(barrel)
    for x in beam(bp, p, m, t, w, w, B, B, B, B, head=fill("steel", 0) + box(None, None, 3, 3, "stainless", 1), tail=fill("char", 0)) \
            + beam(rp, vec(p, vec(q, p, -1), k - .04), q, t, 3, 3, rod(), rod(-1), rod(), rod()):
        x.clean = True


def boss(x, y, r=5):
    """A pin end drawn on a flank: keeper plate, two bolts, a grease nipple."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - X, j + .5 - Y)
                if q < r + 1.2:
                    f.set(i, j, T("char", -1.2 if q > r else .9 if q > r - 1.3 else .2))
                if q < 2.4:
                    f.set(i, j, T("steel", .9 if j < Y else -.4))
    return Paint(fn)


def hoses(x, n=2, d=0, gap=2):
    """Hydraulic hoses strapped along a beam's length."""
    def fn(f):
        for k in range(n):
            for y in range(f.h):
                f.set(x + k * gap, y, T("rubber", 1.4 + d)), add(f, x + k * gap + 1, y, -.9)
        for y in range(5, f.h, 11):
            f.rect(x - 1, y, n * gap + 1, 2, T("steel", -.6))
    return Paint(fn)


def mud(depth, seed=0, top=False):
    """Dried mud splashed up from the bottom edge."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = (f.h - 1 - y) / depth + .8 * (noise(x, y, 4, seed) - .5)
                if q < .75 and f.get(x, y):
                    f.set(x, y, T("dirt", -.2 + 1.2 * (noise(x, y, 3, seed + 3) - .5)))
    return Paint(fn)


def holes(pitch=9, w=4):
    """The jacking holes down an inner leg."""
    def fn(f):
        for y in range(4, f.h - 3, pitch):
            f.rect((f.w - w) // 2, y, w, 4, T("ink", 0))
            for i in range(w):
                add(f, (f.w - w) // 2 + i, y + 4, .9)
    return Paint(fn)


# ---- one leg -----------------------------------------------------------------------
HIPS = {"l1": (10, 8, -135), "l2": (10, 32, 180), "l3": (10, 56, 135), "r1": (54, 8, -45), "r2": (54, 32, 0), "r3": (54, 56, 45)}
ROOT, BEND, KNEE, FOOT = (17, 92), (37, 108), (57, 117.5), (62, 0)       # out from the hip, up from the ground


def tidy(boxes):
    """Late plate: no chips, no rust, next to no grain."""
    for x in boxes:
        x.clean = True


def marks(f):
    """How far the inner leg is out, painted up its edge like a ship's draught."""
    for y in range(2, f.h, 3):
        for x in range(3 if y % 9 == 2 else 2):
            f.set(x, y, T("stencil", .3))


def leg(m, name, k):
    x, z, deg = HIPS[name]
    o = (round(math.cos(math.radians(deg)), 9), 0, round(math.sin(math.radians(deg)), 9))
    t = (-o[2], 0, o[0])                                         # across the leg, so that t x o is up
    ti = tuple(-c for c in t)                                    # and so that ti x up is outward
    P = lambda r, y: (x + o[0] * r, y, z + o[2] * r)             # noqa: E731
    tag = name.upper()
    at_ = lambda r, y: [round(c, 3) for c in P(r, y)]            # noqa: E731
    hinge = [round(c, 6) for c in t]
    m.attach[name] = {"hip": [x, 91, z], "root": at_(*ROOT), "knee": at_(*KNEE), "ankle": at_(FOOT[0], 10), "hinge": hinge,
                      "lift": [at_(18, 79), at_(37, 101)], "crowd": [at_(18, 107), at_(46.5, 130.5)]}

    # hip: a slewing post held between the two deck plates, and the knuckle it carries
    h = m.part(name + "_hip", anim=anim("swing", (x, 0, z), UP, "travel", scale=16 if name in ("l1", "r2", "l3") else -16, rate=.25, wave="tri"))
    drum(h, (x, 91, z), UP, o, 6, 14, fill("steel", .1) + shade(0, 0, 40, 2, 1.0) + shade(0, -2, 40, 2, -1), skip=(0, 4))
    web = CH + lit(.9)
    tidy(beam(h, P(4, 91), P(12, 91), t, 10, 13, web, fill("char", -1.4), web, web))
    kn = DR + long() + hseam(5) + bolts(x=2, pitch=6)
    kf = DR + lit(.6) + boss(-8, 5, 4) + boss(5, 5, 3)
    tidy(beam(h, P(17, 74), P(17, 101), ti, 12, 12, kn + box(3, 4, 6, 9, "ink"), DR + long() + hseam(4) + box(3, -4, 6, 8, "ink"), kf, kf,
              head=fill("drab", .7) + bolts(y=2, pitch=4), tail=fill("drab", -1.2) + frame("drab", -.4, 1)))

    # thigh: the boom, in two box sections, the second let into the first
    g = m.part(name + "_thigh", parent=name + "_hip", anim=anim("swing", at_(*ROOT), hinge, "travel", scale=0))
    top = CR + long(.5, -.5) + hoses(4, 2) + hseam(3, 5)
    fl = CR + lit(1, -1.2) + shade(0, 2, 90, 1, -.9) + shade(0, -4, 90, 1, -.9) + shade(0, -3, 90, 1, .5)
    tidy(beam(g, P(*ROOT), P(*BEND), t, 14, 16, top, fill("cream", -1) + hseam(8), fl + boss(4, 8, 4) + text(tag, 14, 6, "ink", .2) + vseam(-3), fl + boss(-4, 8, 4) + text(tag, 5, 6, "ink", .2) + vseam(2),
              head=fill("cream", -.4), tail=fill("cream", -1.5)))
    tidy(beam(g, P(BEND[0] - 5, BEND[1] - 2.2), P(*KNEE), t, 12, 12, CR + long(.5, -.5) + hoses(3, 2), fill("cream", -1), fl, fl))
    ear = Paint(lambda f: (fill("char", .9)(f), f.rect(2, 1, f.w - 4, 3, T("steel", .2)), f.rect(3, 2, f.w - 6, 1, T("ink", 0))) and None)
    tidy(beam(g, P(19, 98), P(17, 110), ti, 9, 7, fill("char", .4), fill("char", .8), ear, ear, head=fill("char", 1.4)))

    # shin: the sleeve of a jack-up leg, standing through the knee
    s = m.part(name + "_shin", parent=name + "_thigh", anim=anim("swing", at_(*KNEE), hinge, "travel", scale=0))
    lean = lambda y: KNEE[0] + (FOOT[0] - KNEE[0]) * (KNEE[1] - y) / KNEE[1]                          # noqa: E731
    Q = lambda y, dr=0: P(lean(y) + dr, y)                       # noqa: E731
    y0, y1 = 48, 138
    band = box(0, -16, 40, 8, "cream", .3) + shade(0, -9, 40, 1, -1)
    face = DR + long(.6, -.8) + hseam(5, 33) + bolts(y=2, pitch=4) + band
    side = DR + lit(.7, -.9) + vseam(57) + shade(0, 0, 400, 3, .2)
    right, left = side + box(8, 0, 8, 40, "cream", .3) + shade(8, 0, 1, 40, -1), side + box(-16, 0, 8, 40, "cream", .3) + shade(-9, 0, 1, 40, -1)
    outer = face + text(tag, 5, 37) + door(4, 46, 8, 12, False) + louvre(6, 49, 4, 6, 2)
    grease = shade(2, 28, 2, 9, -.8) + shade(-3, 28, 2, 6, -.8)
    dust = lambda n: Paint(lambda q: [q.set(i, j, T("dirt", -.1)) for j in range(q.h - 22, q.h) for i in range(q.w) if h01(i, j, n) < ((j - q.h + 22) / 22) ** 2 * .3] and None)     # noqa: E731
    tidy(beam(s, Q(y0), Q(y1), ti, 16, 14, outer + grease + dust(k) + hazard(0, -4, 40, 5, 3), face + hoses(5, 3) + dust(k + 7), right, left, head=fill("drab", .7) + frame("drab", .9, 1) + bolts(y=2, pitch=4) + light(None, None, 4, 3, "sodium", 1), tail=fill("char", -1.5)))
    cap = fill("char", .9)
    drum(s, P(*KNEE), t, UP, 7, 22, fill("char", .5) + slots((.9, 0, 0, 0, -1), "v"),
         cap + smooth(4.6, "steel", -.7) + smooth(2, "ink", 0) + ring_bolts(6.4), under=cap)
    collar = CH + bolts(y=1, pitch=4)
    beam(s, Q(y0 - 3), Q(y0 + 3), ti, 18, 16, collar, collar, CH + bolts(x=1, pitch=4), CH + bolts(x=1, pitch=4), head=fill("char", 1), tail=fill("char", -1.6))
    tidy(beam(s, Q(130.5, -13), Q(130.5, -5), t, 9, 7, fill("char", 1), fill("char", -.5), ear, ear, tail=fill("char", .4)))

    B = Paint(barrel)
    tidy(beam(s, Q(56, -10), Q(94, -10), t, 6, 6, B, None, B, B, head=fill("char", 1), tail=fill("steel", 0)))

    # inner leg and foot
    i = m.part(name + "_slide", parent=name + "_shin", anim=anim("slide", (0, 0, 0), UP, "travel", scale=0))
    col = fill("steel", .2) + long(.8, -1) + holes()
    flank = fill("steel", .1) + lit(.8, -1)
    tidy(beam(i, Q(8), Q(y0), ti, 10, 9, col + Paint(marks), col, flank, flank))
    tidy(beam(i, Q(15, -9.5), Q(60, -10), t, 3, 3, rod(), None, rod(), rod()))
    tidy(beam(i, Q(12, -11.5), Q(12, -4), t, 7, 6, fill("char", .9), fill("char", -.5), ear, ear, tail=fill("char", .4)))
    f = m.part(name + "_foot", parent=name + "_slide", anim=anim("swing", at_(FOOT[0], 10), hinge, "travel", scale=0))
    c = tuple(round(v) for v in P(lean(6), 0))                   # whole pixels: its sides close without a gap
    ff = DR + bolts(y=2, pitch=4)
    yk = DR + frame("drab", .4, 1) + boss(6, 6, 3)
    beam(f, (c[0], 4, c[2]), (c[0], 16, c[2]), ti, 14, 13, ff + mud(6, k), ff + mud(6, k + 9), quarter(yk) + mud(5, k), quarter(yk) + mud(5, k), head=fill("drab", .5) + frame("drab", .8, 1))
    tread = Paint(lambda q: [q.set(i, j, T("dirt", .1 + .9 * (noise(i, j, 4, k) - .5))) for j in range(q.h) for i in range(q.w)] and None)
    for j in range(8):
        e = (math.sin(math.tau * j / 8), 0, math.cos(math.tau * j / 8))
        sheet(f, vec((c[0], 2.5, c[2]), e, 11.5), (e[2], 0, -e[0]), UP, 10, 5, CH + shade(0, 0, 20, 1, 1.2) + mud(6, k + j))
    octagon(f, (c[0], 5, c[2]), (1, 0, 0), (0, 0, -1), 10, tread + smooth(9.5, "char", .4))
    sheet(f, (c[0], .5, c[2]), (1, 0, 0), (0, 0, 1), 24, 24, round_cap(fill("char", -1) + slots((0, 0, 0, 1.2, -1)), 11.8, 8))

    # rams, each in two parts so that the game can aim them at one another
    lb = m.part(name + "_lift_barrel", parent=name + "_hip")
    lr = m.part(name + "_lift_rod", parent=name + "_thigh")
    ram(lb, lr, P(18, 79), P(37, 101), t)
    kb = m.part(name + "_crowd_barrel", parent=name + "_thigh")
    kr = m.part(name + "_crowd_rod", parent=name + "_shin")
    ram(kb, kr, P(18, 107), Q(130.5, -10), t, .56)
    # hoses loop slack from the deck to the boom, to let the hip turn
    hz = Paint(lambda f: [f.set(i, j, T("rubber", 2.2 if i in (0, 9) else .6) if min(i, 10 - i) < 2 else None) for j in range(f.h) for i in range(f.w)] and None)
    pts = [P(5, 101), P(8, 107), P(14, 108.5), P(21, 103)]
    for p, q in zip(pts, pts[1:]):
        v = vec(q, p, -1)
        L = math.sqrt(sum(c * c for c in v))
        tidy([sheet(h, tuple((i + j) / 2 for i, j in zip(p, q)), t, tuple(c / L for c in v), 11, round(L + .6), hz, hz)])


def smooth(r, m, d):
    """A disc in the middle of a face."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if q < r:
                    f.set(x, y, T(m, d + (.7 if y < f.h / 2 - r * .5 else 0)))
                elif q < r + 1 and f.get(x, y):
                    add(f, x, y, -1.3)
    return Paint(fn)


def ring_bolts(r, n=8):
    def fn(f):
        for i in range(n):
            a = math.tau * (i + .5) / n
            add(f, int(f.w / 2 + r * math.sin(a)), int(f.h / 2 + r * math.cos(a)), 1.4)
    return Paint(fn)


def quarter(paint):
    """A paint drawn upright on a flank, whose own picture lies on its side."""
    def fn(f):
        g = painters.Face(f.h, f.w, pal=f.pal)
        paint(g)
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, g.px[f.w - 1 - x][y])
    return Paint(fn)


# ---- the body ----------------------------------------------------------------------
def big(s, x, y, k=3, m="stencil", d=0):
    """Stencil letters k times size, bridged, to be read from the ground."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        for a in range(k):
                            for e in range(k):
                                f.set(X + i * k + a, y + j * k + e, T(m, d - .8 * (h01(X + i * k + a, j * k + e, 8) > .85)))
            X += 4 * k
    return Paint(fn)


def cut(paint, pts):
    """Keep what lies inside a convex outline given in face texels, clockwise."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                    if (x1 - x0) * (y + .5 - y0) - (y1 - y0) * (x + .5 - x0) < -.3:
                        f.set(x, y, None)
                        break
    return Paint(fn)


def glazing(x, y, w, h, seed=0):
    """Dark cab glass with the lit panels showing through it."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", -.5))
        for j in range(h):
            for i in range(w):
                r = (i + j + seed) % 26
                f.set(x + i, y + j, ("glass", 4 if 4 <= r < 8 else 3 if j < h * .35 or r == 10 else 2))
        for i in range(2, w - 2):
            f.set(x + i, y + 1, ("cold", 5, 1))
    return Paint(fn)


def body(m):
    b = m.part("body")
    # slewing frame: two plates with the hip posts between them
    belly = fill("char", .6) + frame("drab", .6, 3) + hseam(16, 46) + vseam(14, 48) + big("W6", 19, 19, 4, d=.4)
    for x, y in ((5, 5), (-6, 5), (5, -6), (-6, -6)):
        belly = belly + box(x if x > 0 else x + 1, y if y > 0 else y + 1, 8, 8, "char", 1.2) + light(x + 2 if x > 0 else x - 1, y + 2 if y > 0 else y - 1, 4, 4, "cold", 6)
    e = DR + lit(.8, -.6) + bolts(y=1, pitch=6)
    b.box((2, 80, 0), (62, 84, 64), e, up=fill("char", -1), down=belly)
    b.box((2, 98, 0), (62, 102, 64), e, up=fill("char", .5) + chequer() + frame("drab", .5, 1), down=fill("char", -1))
    b.box((18, 84, 2), (46, 98, 62), CH + slots((0, 0, 0, 0, 0, -.7), "v") + hseam(4, 9), up=None)
    # pump group under the belly, its strainers let down
    pg = CH + frame("char", .9, 1) + louvre(4, 3, 10, 6, 2)
    b.box((24, 74, 6), (40, 80, 20), pg, down=fill("char", -.4) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5))
    # power pack
    side = CR + vseam(14, 27) + hseam(-3) + louvre(3, 4, 9, 9) + louvre(16, 4, 9, 9) + door(-2, 1, 11, 13)
    b.box((11, 102, 20), (53, 117, 61), side, up=fill("char", -1), south=CR + frame("cream", .3, 1) + recess(5, 3, 32, 11, "char", 0) + grille(5, 3, 32, 11))
    hole = Paint(lambda f: [f.set(i, j, T("ink", 0) if math.hypot(i + .5 - 14, j + .5 - 28) < 11 else T("char", 1.2)) for j in range(f.h) for i in range(f.w) if math.hypot(i + .5 - 14, j + .5 - 28) < 12.2] and None)
    b.box((18, 117, 20), (46, 125, 61), fill("char", 0), up=CR + vseam(1, -3) + hseam(14) + bolts(y=39, pitch=5) + hole, south=CR + frame("cream", .4, 1) + louvre(4, 2, 20, 4, 2))
    sh = CR + lit(.4, -.5) + vseam(14, 30) + bolts(y=2, pitch=5)
    for sx in (1, -1):
        L = math.hypot(7, 8)
        sheet(b, (32 + sx * 17.1, 120.6, 40.5), (0, 0, -sx), (-sx * 7 / L, 8 / L, 0), 45, 11, sh + text("W6", 19, 3, "ink"))
    # counterweight
    dr = DR + frame("drab", .4, 1)
    b.box((8, 82, 64), (56, 106, 73), dr, south=dr + text("24T", 5, 5, d=.2) + vseam(23) + hazard(1, -2, 46, 6) + bolts(y=2, pitch=9) + box(27, 5, 12, 6, "steel", .3) + box(28, 7, 10, 1, "char") + box(28, 9, 7, 1, "char"),
          up=fill("drab", .5) + vseam(23) + bolts(y=3, pitch=11), down=fill("drab", -.8))
    for x in (9, 52):
        lamp(b, (x, 101, 73), (x + 3, 104, 74), "red", 0)
    cab(b)
    # what it is commanded through: a radome and two whips
    dome = fill("radome", 1)
    drum(b, (32, 128, 28), UP, (0, 0, 1), 7, 6, fill("radome", .3) + shade(0, 0, 1, 40, .8) + shade(-2, 0, 2, 40, -.8), dome)
    drum(b, (32, 132, 28), UP, (0, 0, 1), 4, 2, fill("radome", .4), fill("radome", 2))
    for x in (13, 48):
        b.box((x, 102, 61), (x + 3, 121, 64), fill("char", .6) + slots((0, 0, 0, -1)), up=fill("char", 1))
        b.box((x + 1, 121, 62), (x + 2, 164, 63), fill("char", 1), only=("north", "south", "east", "west"), solid=False)
    fn = m.part("fan", anim=anim("spin", (32, 0, 48), UP, "work", scale=400))
    fn.box((22, 126, 38), (42, 127, 58), None, up=fan("steel", -.8, 7), solid=False)
    for x in (3, 60):
        b.box((x, 102, 16), (x + 1, 119, 60), painters.rail(), only=("east", "west"), solid=False)
    for x in (20, 42):
        lug(b, x, 125, 22, "z", "char", 1.2)
    # hydraulic oil on one front corner, tools on the other
    b.box((48, 102, 2), (60, 113, 14), DR + frame("drab", .5, 1) + bolts(y=1, pitch=4), east=DR + frame("drab", .5, 1) + box(3, 3, 2, 6, "ink") + box(3, 6, 2, 3, "yellow", .6), up=fill("drab", .7) + smooth(3, "char", .6) + frame("drab", 1, 1))
    b.box((4, 102, 2), (16, 109, 14), CH + frame("char", .9, 1) + box(None, 2, 3, 2, "steel", .2), up=fill("char", .7) + vseam(5) + frame("char", 1.2, 1))
    # boarding ladder off the left deck: the machine kneels to be climbed
    b.box((1, 58, 39), (2, 102, 49), painters.ladder(), only=("east", "west"), solid=False)
    tidy(q for q in b.boxes)


def grille(x, y, w, h):
    """Radiator core behind a wire guard."""
    def fn(f):
        for j in range(1, h):
            for i in range(1, w):
                add(f, x + i, y + j, .8 if j % 4 == 2 or i % 8 == 4 else -.6 if i % 2 else .1)
    return Paint(fn)


def cab(b):
    """Hung over the front edge, glass down to the floor: the driver must see the feet."""
    prof = [(20, 122), (-6, 122), (-18, 105), (-9, 84), (0, 84), (20, 84)]
    east = [(20 - z, 122 - y) for z, y in prof]                   # u runs north on the east side
    west = [(z + 18, 122 - y) for z, y in prof][::-1]

    def skin(e):                                                 # a door each side, its window as big as it will go
        g = CR + (door(3, 1, 18, 19, False) if e else door(17, 1, 18, 19, False)) + (glazing(6, 3, 26, 17, 3) if e else glazing(6, 3, 26, 17, 9))
        g = g + (box(19, 3, 2, 17, "char", .4) if e else box(17, 3, 2, 17, "char", .4)) + hseam(21) + text("W6", 25 if e else 7, 26, "ink")
        return g + (box(14, 18, 3, 1, "ink") if e else box(21, 18, 3, 1, "ink"))
    b.box((18, 84, -18), (46, 122, 20), None, east=cut(skin(1), east), west=cut(skin(0), west), solid=False)
    # windscreens
    up_ = fill("rubber", 0) + glazing(2, 2, 24, 17, 0) + console()
    lo_ = fill("rubber", 0) + glazing(2, 1, 24, 20, 7) + shade(0, 12, 28, 12, -1)
    beam(b, (32, 105, -18), (32, 122, -6), (-1, 0, 0), 28, 2, up_)
    beam(b, (32, 84, -9), (32, 105, -18), (-1, 0, 0), 28, 2, lo_)
    p = fill("char", .5) + long()
    pf = fill("char", .5) + lit()
    for x in (18, 46):
        for a, c in (((x, 104, -18), (x, 123, -5)), ((x, 83, -8), (x, 106, -18))):
            beam(b, a, c, (-1, 0, 0), 4, 4, p, p, pf, pf)
    b.box((18, 82, -9), (46, 84, 0), fill("char", 0), down=fill("char", -1))
    b.box((16, 121, -9), (48, 125, 20), CR + shade(0, -1, 60, 1, -1), up=CR + frame("cream", .5, 1) + door(8, 9, 16, 14) + bolts(y=2, pitch=6),
          north=fill("char", 0) + light(3, 1, 4, 2, "cold", 6) + light(10, 1, 4, 2, "cold", 6) + light(18, 1, 4, 2, "cold", 6) + light(25, 1, 4, 2, "cold", 6), down=fill("char", -1))
    for x in (13, 47):                                           # work lamps low on the frame, aimed at the front feet
        b.box((x, 85, -3), (x + 4, 91, 0), fill("char", .6), north=fill("char", .4) + light(None, None, 4, 4, "cold", 6))


def console():
    """Seen through the windscreen: the seat, the lever stand, one screen beside it."""
    def fn(f):
        f.rect(12, 9, 7, 10, T("rubber", 1.6)), f.rect(13, 6, 5, 3, T("rubber", 1.3))
        f.rect(4, 14, 7, 5, T("char", -.6)), f.rect(5, 15, 5, 3, ("cold", 1, 1)), f.rect(6, 16, 3, 1, ("cold", 3, 1))
        f.rect(20, 12, 2, 7, T("char", .2)), f.rect(20, 11, 2, 1, T("safety", 0))
    return Paint(fn)


def walker():
    m = Model("spidertron", (2, 2), "none", overhang=True, res=32, contact=0, pose={"work": .3})
    body(m)
    for k, n in enumerate(HIPS):
        leg(m, n, k)
    return m


def models():
    return [walker()]
