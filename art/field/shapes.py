"""Round vessels, slopes, struts and the fittings a person uses.

Vessels are real eight or sixteen sided prisms: thin boxes turned in steps of
22.5 degrees, each showing two faces, with a round cap cut out of one square
face. Radii of 5, 7, 12, 17 (eight sides) and 10, 15, 20 ... (sixteen) close exactly."""
import math
from kit.model import circle
from kit.paint import Face, Paint, at, emit
from painters import NOTHING, T, add, bolts, box, fill, ladder, rail, shade

FACES = ("up", "north", "south", "east", "west")


def _facets(r, n):
    k = 2 * r * math.tan(math.pi / n)
    s = 2 * math.floor(k / 2)
    if k - s > (.5 if r <= 4 else .15):
        s += 2
    return max(2, s) // 2, (0, 22.5, 45, -22.5) if n == 16 else (0, 45)


def _fill(p, lo, hi, axis):
    """Unseen solid inside a vessel, so neighbours are shaded by it."""
    a = "xyz".index(axis)
    s, t = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[a]
    for ins, d in circle((hi[s] - lo[s]) // 2):
        l, h = list(lo), list(hi)
        l[s] += ins + 1; h[s] -= ins + 1; l[t] += d + 1; h[t] -= d + 1
        if l[s] < h[s] and l[t] < h[t]:
            p.box(l, h, None)


def round_cap(paint, r, n=16):
    """The vessel's end: a polygon cut from a square, matching its sides."""
    ang = [(math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)) for k in range(n)]

    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
                if max(a * c + b * s for c, s in ang) > r + .1:
                    f.set(x, y, None)
    return Paint(fn)


def edge_of(paint, r):
    """One flat tone, taken from the cap's own edge."""
    def fn(f):
        t = paint(Face(2 * r, 2 * r, pal=f.pal)).px[r][0]
        f.rect(0, 0, f.w, f.h, t if len(t) > 2 else (t[0], t[1] + .1))
    return Paint(fn)


def vcyl(p, c, r, y0, y1, side, cap=None, n=16, down=None, rim=True):
    """Upright vessel. `side` is painted once, unrolled, south in the middle."""
    x, z = c
    h, turns = _facets(r, n)
    memo = {}

    def strip(phi):
        i = (round(phi / (360 / n)) + n // 2) % n

        def fn(f):
            if "f" not in memo:
                memo["f"] = side(Face(n * 2 * h, y1 - y0, pal=f.pal))
            f.px = memo["f"].crop(i * 2 * h, 0, f.w, f.h).px
        return Paint(fn)
    for a in turns:
        rot = ("y", a, (x, y0, z))
        for lo, hi, one, two in (((x - h, y0, z - r), (x + h, y1, z + r), ("south", a), ("north", a + 180)),
                                 ((x - r, y0, z - h), (x + r, y1, z + h), ("east", a + 90), ("west", a + 270))):
            b = p.box(lo, hi, NOTHING, only=(one[0], two[0]), solid=False, rot=rot, **{one[0]: strip(one[1]), two[0]: strip(two[1])})
            b.facet = "lr"
    _fill(p, (x - r, y0, z - r), (x + r, y1, z + r), "y")
    if r <= 4:                                      # small bars do not close exactly: a dark core shows in the joints
        p.box((x - r + 1, y0, z - r + 1), (x + r - 1, y1, z + r - 1), None, side=fill("char", -2), only=FACES[1:], solid=False).raw = True
    if cap:                                         # an exact flat rim, and the drawn cap a pixel above it
        for a in turns if rim else ():
            for lo, hi in (((x - h, y1 - 1, z - r), (x + h, y1, z + r)), ((x - r, y1 - 1, z - h), (x + r, y1, z + h))):
                p.box(lo, hi, None, up=edge_of(cap, r), solid=False, rot=("y", a, (x, y0, z))).raw = True
        up = y1 if rim else y1 - 1
        p.box((x - r, up, z - r), (x + r, up + 1, z + r), None, up=round_cap(cap, r - .5 if rim else r + .2, n), solid=False).facet = "lrtb"
    if down:                                        # an overhanging collar needs its underside
        for a in turns:
            for lo, hi in (((x - h, y0, z - r), (x + h, y0 + 1, z + r)), ((x - r, y0, z - h), (x + r, y0 + 1, z + h))):
                p.box(lo, hi, None, down=fill(*down), solid=False, rot=("y", a, (x, y0, z))).raw = True


def hcyl(p, axis, c, r, a0, a1, side, ends=(None, None), n=8, under=True):
    """Lying vessel along x or z; c is the other two coordinates (y first).
    `side(a)` gives the (material, tone) at a px from a0."""
    y, q = c
    h, turns = _facets(r, n)
    L = a1 - a0

    def lay(d):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    if axis == "x":
                        a = L - 1 - i if d == "north" else i
                    else:
                        a = j if d == "up" else L - 1 - j if d == "down" else L - 1 - i if d == "east" else i
                    t = side(a)
                    f.set(i, j, t if len(t) == 3 else T(*t))
        return Paint(fn)
    sides = ("south", "north") if axis == "x" else ("east", "west")
    for a in turns:
        rot = (axis, a, (a0, y, q) if axis == "x" else (q, y, a0))
        for dy, dq, fs in ((r, h, ("up", "down")), (h, r, sides)):
            if not under:                       # carried in thousands: leave out what faces the ground
                fs = fs[:1] if fs[0] == "up" else fs if a == 0 else fs[1:] if axis == "x" else fs[:1]
            lo, hi = ((a0, y - dy, q - dq), (a1, y + dy, q + dq)) if axis == "x" else ((q - dq, y - dy, a0), (q + dq, y + dy, a1))
            b = p.box(lo, hi, NOTHING, only=fs, solid=False, rot=rot, **{d: lay(d) for d in fs})
            b.facet = "tb" if axis == "x" else "lr" if dy == r else "tb"
    if axis == "x":
        _fill(p, (a0, y - r, q - r), (a1, y + r, q + r), "x")
    else:
        _fill(p, (q - r, y - r, a0), (q + r, y + r, a1), "z")
    if r <= 4:
        lo, hi = ((a0, y - r + 1, q - r + 1), (a1, y + r - 1, q + r - 1)) if axis == "x" else ((q - r + 1, y - r + 1, a0), (q + r - 1, y + r - 1, a1))
        p.box(lo, hi, fill("char", -2), only=("up", "down", *sides), solid=False).raw = True
    names = ("west", "east") if axis == "x" else ("north", "south")
    for k, e in enumerate(ends):
        if not e:
            continue
        for a in turns if r > 4 else ():
            rot = (axis, a, (a0, y, q) if axis == "x" else (q, y, a0))
            c0 = a0 if k == 0 else a1 - 1
            for dy, dq in ((r, h), (h, r)):
                lo, hi = ((c0, y - dy, q - dq), (c0 + 1, y + dy, q + dq)) if axis == "x" else ((q - dq, y - dy, c0), (q + dq, y + dy, c0 + 1))
                p.box(lo, hi, None, solid=False, rot=rot, **{names[k]: edge_of(e, r)}).raw = True
        c0 = (a0 if k == 0 else a1 - 1) if r <= 4 else a0 - 1 if k == 0 else a1
        lo, hi = ((c0, y - r, q - r), (c0 + 1, y + r, q + r)) if axis == "x" else ((q - r, y - r, c0), (q + r, y + r, c0 + 1))
        p.box(lo, hi, None, solid=False, **{names[k]: round_cap(e, r - (.5 if r > 4 else 0), n)}).facet = "lrtb"


def slope(p, lo, hi, y0, rise, inset, paint, sides=("north", "south", "east", "west")):
    """Four sloping plates over the rectangle lo to hi (x, z): a hood or hopper.
    `inset` is (x, z), how far each side leans in over `rise`."""
    (x0, z0), (x1, z1) = lo, hi
    ix, iz = inset
    for d in sides:
        lean, cross = (iz, ix) if d in ("north", "south") else (ix, iz)
        L = round(math.hypot(rise, lean))
        a = math.degrees(math.atan2(lean, rise))

        def cut(f, cross=cross, L=L):
            paint(f)
            for j in range(f.h):
                t = (f.h - 1 - j) / L * cross
                for i in range(f.w):
                    if i + 1.2 < t or f.w - i + .2 < t:
                        f.set(i, j, None)
        lo_, hi_, rot = {
            "south": ((x0, y0, z1 - 1), (x1, y0 + L, z1), ("x", -a, (x0, y0, z1))),
            "north": ((x0, y0, z0), (x1, y0 + L, z0 + 1), ("x", a, (x0, y0, z0))),
            "east": ((x1 - 1, y0, z0), (x1, y0 + L, z1), ("z", a, (x1, y0, z0))),
            "west": ((x0, y0, z0), (x0 + 1, y0 + L, z1), ("z", -a, (x0, y0, z0)))}[d]
        q = p.box(lo_, hi_, None, **{d: Paint(cut)}, solid=False, rot=rot)
        q.facet, q.plain = "lr", True
    for k in range(0, rise, 3):
        t = k / rise
        a, b = round(ix * t) + 2, round(iz * t) + 2
        if x0 + a < x1 - a and z0 + b < z1 - b:
            p.box((x0 + a, y0 + k, z0 + b), (x1 - a, min(y0 + rise, y0 + k + 3), z1 - b), None)


def strut(p, plane, at_, a, b, paint, t=2):
    """A bar from a to b. plane "x": a, b are (y, z) and at_ is (x0, x1);
    plane "z": a, b are (y, x) and at_ is (z0, z1)."""
    dy, dq = b[0] - a[0], b[1] - a[1]
    L = max(1, round(math.hypot(dy, dq)))
    y, q = round(a[0]), round(a[1])
    lo = q - t // 2
    if plane == "x":
        return p.box((at_[0], y, lo), (at_[1], y + L, lo + t), paint, rot=("x", math.degrees(math.atan2(dq, dy)), (at_[0], y, q)))
    return p.box((lo, y, at_[0]), (lo + t, y + L, at_[1]), paint, rot=("z", -math.degrees(math.atan2(dq, dy)), (q, y, at_[0])))


def tube(m="galv", d=0):
    """Paint for a small square pipe: lit along the top, dark along the bottom."""
    def fn(f):
        fill(m, d)(f)
        if f.w >= f.h:
            for x in range(f.w):
                add(f, x, 0, .7), add(f, x, f.h - 1, -.9)
        else:
            for y in range(f.h):
                add(f, 0, y, .4), add(f, f.w - 1, y, -.7)
    return Paint(fn)


def pipe(p, pts, w=3, m="galv", d=0):
    """Square pipe through points (centres), axis by axis, with a collar at each bend."""
    for a, b in zip(pts, pts[1:]):
        k = [i for i in range(3) if a[i] != b[i]][0]
        lo, hi = [c - w // 2 for c in map(min, a, b)], [c - w // 2 + w for c in map(max, a, b)]
        p.box(lo, hi, tube(m, d))
    for c in pts[1:-1]:
        lo = [v - w // 2 - 1 for v in c]
        p.box(lo, [v + w + 2 for v in lo], fill(m, d - .7))


def handrail(p, lo, hi, m="safety", d=-.3):
    p.box(lo, hi, rail(m, d), only=("north", "south", "east", "west"), solid=False)


def ladder_at(p, lo, hi, m="safety", d=-.5):
    p.box(lo, hi, ladder(m, d), only=("north", "south", "east", "west"), solid=False)


def slab(p, x0, z0, x1, z1, h=4, inset=2, m="concrete"):
    """Foundation: a pour with a chamfered edge, anchor bolts and its own stains."""
    p.box((x0, 0, z0), (x1, h - 2, z1), fill(m, -.3))
    p.box((x0 + inset, h - 2, z0 + inset), (x1 - inset, h, z1 - inset), fill(m, .1), up=fill(m, .1))


def lamp(p, lo, hi, m="sodium", tone=1):
    p.box(lo, hi, Paint(lambda f: f.rect(0, 0, f.w, f.h, (m, tone))), glow=True)


def bolt_heads(p, spots, y, r=2, m="steel", d=-1, h=2):
    for x, z in spots:
        p.box((x - r, y, z - r), (x + r, y + h, z + r), fill(m, d))


# ---- one sheet, placed anywhere ----------------------------------------------------
def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def sheet(b, C, t, u, w, h, out=None, inn=None, glow=False, raw=False):
    """A sheet w wide (along t) and h high (along u), 1 thick, its middle at C.
    `out` paints the side t x u, `inn` the other. The box sits on a grid place
    from which one turn about one axis brings it home."""
    n = _cross(t, u)
    R = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)))
    if ang < 1e-3:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-3:
        d = [math.sqrt(max(0, (R[k][k] + 1) / 2)) for k in range(3)]
        m = d.index(max(d))
        ax = tuple(d[k] if k == m else (R[m][k] + R[k][m]) / 4 / d[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s
    best = None
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            for dz in range(-3, 4):
                lo = round(C[0] - w / 2) + dx, round(C[1] - h / 2) + dy, round(C[2] - .5) + dz
                e = C[0] - lo[0] - w / 2, C[1] - lo[1] - h / 2, C[2] - lo[2] - .5
                k = _dot(e, e) if ang < 1e-3 else abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
                if best is None or k < best[0]:
                    best = k, lo, e
    _, lo, e = best
    rot = None
    if ang >= 1e-3:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        mid = [lo[0] + w / 2, lo[1] + h / 2, lo[2] + .5]
        rot = ax, round(math.degrees(ang), 5), tuple(round(mid[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    x = b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + 1), None, south=out, north=inn, solid=False, glow=glow, rot=rot)
    x.facet, x.plain, x.raw = "lrtb", True, raw
    return x


def cone(b, c, r0, r1, y0, y1, paint, n=16, inside=None, only=None, raw=False):
    """A tapered shell of n flat gores, r0 at y0 to r1 at y1 (radii across the
    flats). `paint` is a Paint, or a function of the gore. Gore 0 faces south."""
    L = math.hypot(y1 - y0, r1 - r0)
    k = math.tan(math.pi / n)
    w, h = math.ceil(2 * max(r0, r1) * k + (.4 if paint else 1.6)), max(1, round(L + .4))
    for i in range(n):
        if only and i not in only:
            continue
        a = math.tau * i / n
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        u = tuple((e[j] * (r1 - r0) + (y1 - y0 if j == 1 else 0)) / L for j in range(3))
        nn = _cross(t, u)
        rm = (r0 + r1) / 2
        C = [(c[0], 0, c[1])[j] + e[j] * rm + ((y0 + y1) / 2 if j == 1 else 0) - nn[j] * .5 for j in range(3)]

        def cut(p):
            if p is None:
                return None
            q = p if isinstance(p, Paint) else p(i)

            def fn(f):
                q(f)
                for y in range(f.h):
                    half = (rm + (f.h / 2 - y - .5) * (r1 - r0) / L) * k + (.55 if paint else 1.1)
                    for x in range(f.w):
                        if abs(x + .5 - f.w / 2) > half:
                            f.set(x, y, None)
            return Paint(fn)
        sheet(b, C, t, u, w, h, cut(paint), cut(inside), raw=raw)


def bar(b, p, q, paint, w=2, faces=2):
    """A thin bar between any two points: two crossed sheets."""
    d = [k - j for j, k in zip(p, q)]
    L = math.sqrt(_dot(d, d))
    u = [k / L for k in d]
    s = _cross(u, (0, 1, 0) if abs(u[1]) < .9 else (1, 0, 0))
    l = math.sqrt(_dot(s, s))
    t = [k / l for k in s]
    n = _cross(t, u)
    C = [(j + k) / 2 for j, k in zip(p, q)]
    sheet(b, C, t, u, w, round(L), paint, paint)
    if faces == 2:
        sheet(b, C, n, u, w, round(L), paint, paint)


def ring_(paint, r0, n=16):
    """Cut the middle out of a drawn disc."""
    ang = [(math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)) for k in range(n)]

    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
                if max(a * c + b * s for c, s in ang) < r0:
                    f.set(x, y, None)
    return Paint(fn)


def annulus(b, c, r, r0, y, up=None, down=None, n=16):
    """A flat ring at height y (its top is y + 1)."""
    x = b.box((c[0] - r, y, c[1] - r), (c[0] + r, y + 1, c[1] + r), None, solid=False,
              up=up and ring_(round_cap(up, r, n), r0, n), down=down and ring_(round_cap(down, r, n), r0, n))
    x.facet = "lrtb"


# ---- what makes it field plant -----------------------------------------------------
def lug(b, x, y, z, along="x", m="char", d=1.2, s=6):
    """A lifting eye: one plate with a hole through it."""
    def eye(f):
        fill(m, d)(f)
        for i, j in ((0, 0), (f.w - 1, 0)):
            f.set(i, j, None)
        f.rect(f.w // 2 - 1, 1, 2, 2, None)
    if along == "x":
        b.box((x - s // 2, y, z), (x + s // 2, y + s, z + 2), Paint(eye), only=("north", "south"), up=None, solid=False)
        b.box((x - s // 2 + 1, y + s - 1, z), (x + s // 2 - 1, y + s, z + 2), None, up=fill(m, d + .5), solid=False)
    else:
        b.box((x, y, z - s // 2), (x + 2, y + s, z + s // 2), Paint(eye), only=("east", "west"), solid=False)
        b.box((x, y + s - 1, z - s // 2 + 1), (x + 2, y + s, z + s // 2 - 1), None, up=fill(m, d + .5), solid=False)


def jack(b, x, z, y, pad=5, m="char"):
    """A screw jack: a foot on bare ground, a bright thread, a sleeve."""
    b.box((x - pad, 0, z - pad), (x + pad, 2, z + pad), fill(m, .2), up=fill(m, .5) + bolts(y=1, pitch=pad))
    b.box((x - 2, 2, z - 2), (x + 2, y, z + 2), None, side=fill("steel", .4) + Paint(lambda f: [add(f, i, j, -1.6) for j in range(0, f.h, 2) for i in range(f.w)] and None))


def skid(b, lo, hi, y=0, h=8, m="char", up=None, ns=None, ew=None, d=0):
    """A welded base: channel sides with a lit flange and a dark web, stencils
    and pockets laid over them by `ns` and `ew`."""
    def web(f):
        fill(m, d)(f)
        for x in range(f.w):
            add(f, x, 0, .9), add(f, x, 1, -1.3), add(f, x, f.h - 1, .5), add(f, x, f.h - 2, -.5)
    w = Paint(web)
    a, c = w + ns if ns else w, w + ew if ew else w
    b.box((lo[0], y, lo[1]), (hi[0], y + h, hi[1]), w, north=a, south=a, east=c, west=c, up=up or fill(m, .1))


def crate(b, x, y, z, w, h, d, mark=None):
    """A shipping crate on battens, left where it was opened."""
    from painters import frame, planks
    s = planks(0) + frame("crate", -.4, 2)
    b.box((x, y + 1, z), (x + w, y + h, z + d), s, south=s + mark if mark else s, up=planks(.5, "v") + frame("crate", .2, 2))


def opening(paint, x, y, w, h):
    """Cut a rectangular hole in a drawn face."""
    def fn(f):
        paint(f)
        f.rect(x, y, w, h, None)
    return Paint(fn)


def stub_conveyor(b, x0, x1, tail, head, m="yellow", ore="stone"):
    """An inclined stub conveyor running north: black belt heaped with ore between
    painted cheeks. `tail` and `head` are (y, z) of the belt's two ends."""
    from painters import arrow, h01, noise
    dy, dz = head[0] - tail[0], tail[1] - head[1]
    L, a = round(math.hypot(dy, dz)), math.degrees(math.atan2(dy, dz))
    piv = ((x0 + x1) / 2, tail[0], tail[1])

    def load(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                e = abs(x + .5 - c) / c
                if e < .74 + .2 * noise(x, y, 5, 4):
                    f.set(x, y, T(ore, 2.4 * (noise(x, y, 3, 9) - .5) + (.9 if h01(x // 2, y // 2, 4) > .8 else -.4)))
                else:
                    f.set(x, y, T("rubber", 1))
    z0, z1 = tail[1] - L, tail[1]
    y = tail[0]
    with b.rotated("x", a, piv):
        b.box((x0 + 2, y - 3, z0), (x1 - 2, y, z1), fill("rubber", .4), up=Paint(load), down=fill("char", -1))
        for lo, hi, s in ((x0, x0 + 3, "west"), (x1 - 3, x1, "east")):
            side = fill(m, .1) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j, v in ((0, .7), (1, -.8), (f.h - 1, -.9))] and None)
            b.box((lo, y - 6, z0), (hi, y + 4, z1), side + bolts(y=3, pitch=8), up=fill(m, .3))
        hcyl(b, "x", (y - 3, z0 + 1), 4, x0 - 1, x1 + 1, lambda k: ("steel", -.6), (fill("steel", .2), fill("steel", .2)), n=8)


def boom(b, p, q, w, d, front, side=None, up=(0, 1, 0), hidden=()):
    """A box beam between any two points: w across, d deep, four plates. `front`
    paints the top and bottom, `side` the flanks; both run head to foot. `hidden` names
    of the `front` pair the plates to leave out, as nobody sees them: 1 the one towards t x u, -1 the other."""
    v = [k - j for j, k in zip(p, q)]
    L = math.sqrt(_dot(v, v))
    u = tuple(k / L for k in v)
    s = _cross(up, u)
    l = math.sqrt(_dot(s, s))
    t = tuple(k / l for k in s)
    n = _cross(t, u)
    C = [(j + k) / 2 for j, k in zip(p, q)]
    for a, e, wide, deep, paint in ((t, n, w, d, front), (n, tuple(-k for k in t), d, w, side or front)):
        for s in (1, -1):
            if a is t and s in hidden:
                continue
            nn = [k * s for k in e]
            x = sheet(b, [C[k] + nn[k] * (deep / 2 - .5) for k in range(3)], tuple(k * s for k in a), u, wide, round(L), paint)
            x.facet = "tb"
