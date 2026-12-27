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
    k = 1 + (hi[s] - lo[s]) // 20
    for ins, d in circle((hi[s] - lo[s]) // 2):
        l, h = list(lo), list(hi)
        l[s] += ins + k; h[s] -= ins + k; l[t] += d + k; h[t] -= d + k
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
    if r <= 5:                                      # small bars do not close exactly: a dark core shows in the joints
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


# ---- turned twice: cones, horns, ring mains ------------------------------------------
def _compose(rots):
    """One axis and angle for several turns about the same point, first to last."""
    from kit.model import AXES
    M = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    for ax, deg in rots:
        x, y, z = AXES[ax]
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        k = 1 - c
        R = [[c + x * x * k, x * y * k - z * s, x * z * k + y * s], [y * x * k + z * s, c + y * y * k, y * z * k - x * s], [z * x * k - y * s, z * y * k + x * s, c + z * z * k]]
        M = [[sum(R[i][q] * M[q][j] for q in range(3)) for j in range(3)] for i in range(3)]
    a = math.acos(max(-1, min(1, (M[0][0] + M[1][1] + M[2][2] - 1) / 2)))
    if a < 1e-6:
        return (0, 1, 0), 0
    if math.pi - a < 1e-4:
        v = [math.sqrt(max(0, (M[i][i] + 1) / 2)) for i in range(3)]
        i = max(range(3), key=lambda q: v[q])
        for j in range(3):
            if j != i and M[i][j] < 0:
                v[j] = -v[j]
        return tuple(v), 180
    s = 2 * math.sin(a)
    return ((M[2][1] - M[1][2]) / s, (M[0][2] - M[2][0]) / s, (M[1][0] - M[0][1]) / s), math.degrees(a)


def turned(p, lo, hi, rots, pivot, facet="lrtb", plain=True, **faces):
    ax, a = _compose(rots)
    b = p.box(lo, hi, None, solid=False, rot=(ax, a, pivot), **faces)
    b.facet, b.plain = facet, plain
    return b


def _taper(paint, half):
    """Cut a plate to a trapezium: `half(j)` is its half width at row j."""
    def fn(f):
        paint(f)
        for j in range(f.h):
            w = half(j) + .35
            for i in range(f.w):
                if abs(i + .5 - f.w / 2) > w:
                    f.set(i, j, None)
    return Paint(fn)


def cone(p, c, r0, r1, y0, y1, side, n=16, inside=None):
    """A frustum of flat plates, r0 at y0 to r1 at y1. `side` is a paint, or a
    function from the plate's number (0 south, then toward the east) to one."""
    x, z = c
    t = math.tan(math.pi / n)
    up = r0 > r1                                    # the apex is above
    ya = y0 + r0 * (y1 - y0) / (r0 - r1)
    th = math.degrees(math.atan2(r0, abs(ya - y0)))
    s0, s1 = math.hypot(r0, ya - y0), math.hypot(r1, ya - y1)
    lo, hi = (math.floor(ya - s0 + .3), math.ceil(ya - s1 - .3)) if up else (math.floor(ya + s0 + .3), math.ceil(ya + s1 - .3))
    h = math.ceil(max(r0, r1) * t)
    sn = math.sin(math.radians(th))
    for i in range(n):
        q = side if isinstance(side, Paint) else side(i)
        w = lambda j: abs(ya - (hi - 1 - j + .5)) * sn * t   # noqa: E731
        kw = {"south": _taper(q, w)}
        if inside:
            kw["north"] = _taper(inside, w)
        turned(p, (x - h, lo, z - 1), (x + h, hi, z), [("x", -th if up else th), ("y", 360 / n * i)], (x, ya, z), **kw)
    for y in range(y0, y1, 3):
        r = r0 + (r1 - r0) * (y - y0) / (y1 - y0) - 2
        k = int(r * .72)
        if not inside and k > 1:
            p.box((x - k, y, z - k), (x + k, min(y1, y + 3), z + k), None)


def horn(p, c, az, r0, r1, hh, hw, top, wall, mouth):
    """A pyramid horn pointing away from c at `az` degrees (0 south, toward the
    east). hh and hw are the half height and width of its mouth, at r1."""
    x, y, z = c
    a, b = math.degrees(math.atan2(hh, r1)), math.degrees(math.atan2(hw, r1))
    L0, L1 = math.floor(r0), math.ceil(math.hypot(r1, hh))
    M1 = math.ceil(math.hypot(r1, hw))
    along = lambda j: (L0 + j + .5) / L1                      # noqa: E731
    turned(p, (x - hw, y - 1, z + L0), (x + hw, y, z + L1), [("x", -a), ("y", az)], c, up=_taper(top, lambda j: hw * along(j)))
    turned(p, (x - hw, y, z + L0), (x + hw, y + 1, z + L1), [("x", a), ("y", az)], c, down=_taper(wall, lambda j: hw * (L1 - j - .5) / L1))

    def cut(flip):
        def fn(f):
            wall(f)
            for i in range(f.w):
                k = (L0 + (f.w - 1 - i if flip else i) + .5) / M1 * hh + .35
                for j in range(f.h):
                    if abs(j + .5 - f.h / 2) > k:
                        f.set(i, j, None)
        return Paint(fn)
    turned(p, (x - 1, y - hh, z + L0), (x, y + hh, z + M1), [("y", b), ("y", az)], c, east=cut(True))
    turned(p, (x, y - hh, z + L0), (x + 1, y + hh, z + M1), [("y", -b), ("y", az)], c, west=cut(False))
    turned(p, (x - hw, y - hh, z + r1 - 2), (x + hw, y + hh, z + r1), [("y", az)], c, south=mouth)


def ringmain(p, c, R, y, w, paint, top=None, n=16, skip=(), under=True):
    """A square pipe bent into a ring: outside radius R, w wide and high."""
    x, z = c
    h = math.ceil(R * math.tan(math.pi / n))
    for i in range(n):
        if i in skip:
            continue
        kw = {"south": paint, "up": top or paint}
        if under:
            kw["down"] = paint
        turned(p, (x - h, y, z + R - w), (x + h, y + w, z + R), [("y", 360 / n * i)], (x, y, z), **kw)


def fence(p, x0, z0, x1, z1, y, h=16, sides="nsew", m="safety"):
    """Handrail along the edge of a deck, one thin panel a side."""
    for d, lo, hi in (("n", (x0, y, z0), (x1, y + h, z0 + 1)), ("s", (x0, y, z1 - 1), (x1, y + h, z1)),
                      ("w", (x0, y, z0), (x0 + 1, y + h, z1)), ("e", (x1 - 1, y, z0), (x1, y + h, z1))):
        if d in sides:
            p.box(lo, hi, rail(m), only=("north", "south") if d in "ns" else ("east", "west"), solid=False)


def polar(c, r, deg):
    """x, z at distance r from c; 0 is south, toward the east."""
    return c[0] + r * math.sin(math.radians(deg)), c[1] + r * math.cos(math.radians(deg))


def swanneck(p, x, y, z, h, out=(0, 1), m="galv"):
    """A lamp on a bent post: post, arm, hood, sodium light below."""
    ox, oz = out
    p.box((x, y, z), (x + 2, y + h, z + 2), fill(m, -.3), only=FACES[1:])
    a = sorted((0, 9 * ox)), sorted((0, 9 * oz))
    p.box((x + a[0][0], y + h, z + a[1][0]), (x + 2 + a[0][1], y + h + 2, z + 2 + a[1][1]), fill(m, 0))
    hx, hz = x + 9 * ox, z + 9 * oz
    p.box((hx - 1, y + h - 1, hz - 1), (hx + 3, y + h + 1, hz + 3), fill("char", .3), down=fill("char"))
    lamp(p, (hx - 1, y + h - 3, hz - 1), (hx + 3, y + h - 1, hz + 3))


def caged(p, lo, hi, axis="z", m="safety"):
    """A ladder in a cage: rungs on the wall side, hoops and straps standing 8 off it. lo, hi: the ladder's plane."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    ladder_at(p, lo, hi, m)

    def cage(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, -.6 + (.4 if y % 12 == 0 else 0)) if y % 12 == 0 or x in (0, f.w - 1, f.w // 2) else None)
    q = y0 + 34
    if axis == "z":
        p.box((x0 - 1, q, z1), (x1 + 1, y1, z1 + 7), Paint(cage), only=("east", "west", "south"), solid=False)
    else:
        p.box((x1, q, z0 - 1), (x1 + 7, y1, z1 + 1), Paint(cage), only=("east", "north", "south"), solid=False)
