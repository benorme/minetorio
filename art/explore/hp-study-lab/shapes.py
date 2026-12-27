"""Forms the study shares. Round work is built from flat facets turned about the
axis, one sheet each, the way rolled plate and dome gores really are; it is
smoother and far cheaper than stepped boxes."""
import math
from kit.paint import Face, at
from painters import T, Paint, cols, flat, lines, pane, poured, railing, ring


def pad(b, lo=1, hi=95, d=0, drain=(6, 88)):
    """Foundation: a pour with a chamfered edge, a drain grate, joints."""
    top = poured(d) + lines("concrete", (47,), (47,), d - 1)
    if drain:
        top = top + at(drain[0], drain[1], 14, 3, cols("graphite", (-1, 2)))
    b.box((lo, 0, lo), (hi, 2, hi), poured(d - 1), up=poured(d))
    b.box((lo + 1, 2, lo + 1), (hi - 1, 3, hi - 1), poured(d), up=top)


def rail(b, x0, x1, z0, z1, y, h=17, m="safety", d=-1):
    """A handrail along x or z, one sheet thick."""
    b.box((x0, y, z0), (x1, y + h, z1), railing(m, d), only=("north", "south") if x1 - x0 > z1 - z0 else ("east", "west"), solid=False)


def glaze(b, lo, hi, **kw):
    """A sheet of glazing: its outward face only, as translucent faces want."""
    dx, dz = hi[0] - lo[0], hi[2] - lo[2]
    b.box(lo, hi, pane(**kw), only=(("south" if lo[2] > 40 else "north") if dx > dz else "east" if lo[0] > 48 else "west",), solid=False)


# ---- placing one sheet anywhere ---------------------------------------------------------
def dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _turn(v, rot):
    from kit.model import spin
    return spin(v, (rot[0], rot[1], (0, 0, 0)))


def sheet(b, C, t, u, n, w, h, out=None, inn=None, glow=False):
    """A sheet w wide, h high and 1 thick with its middle at C, its width along
    t, its height along u, facing n (t x u = n). `out` paints the front, `inn`
    the back. Boxes must sit on the pixel grid, so the box is put on a nearby
    grid place from which one turn about one axis brings it exactly home."""
    if b._rot:
        from kit.model import spin
        C, t, u, n = spin(C, b._rot), *(_turn(v, b._rot) for v in (t, u, n))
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
                if ang < 1e-3:
                    k = dot(e, e)
                else:
                    k = abs(dot(e, ax)) + .002 * math.sqrt(dot(e, e))
                if best is None or k < best[0]:
                    best = k, lo, e
    _, lo, e = best
    mid = [lo[0] + w / 2, lo[1] + h / 2, lo[2] + .5]
    if ang < 1e-3:
        rot = None
    else:
        al = dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        rot = ax, round(math.degrees(ang), 5), tuple(round(mid[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    old, b._rot = b._rot, None
    b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + 1), None, south=out, north=inn, solid=False, glow=glow, rot=rot).raw = True
    b._rot = old


BASIS = {"y": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "x": ((0, 0, 1), (1, 0, 0), (0, 1, 0)), "z": ((0, 1, 0), (0, 0, 1), (1, 0, 0))}


def tint(n):
    """The renderer has one light level per direction; lean the paint a tone so facets turn smoothly."""
    x, y, z = abs(n[0]), n[1], abs(n[2])
    if abs(y) >= max(x, z):
        return 0 if y < 0 or y > .88 else -1
    d = 2 if y > .55 and x > z else 1 if y > .35 else -1 if y < -.4 else 0
    if z >= x:
        return d - (1 if x > .6 else 0)
    return d + (1 if z > .5 else 0)


def shaded(paint, k):
    """`paint`, moved k tones."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                f.step(x, y, k) if k else None
    return Paint(fn)


def shell(b, c, axis, prof, n, out=None, inn=None, mask=None, start=0.0, skip=(), seam=False, narrow="in"):
    """A body of revolution: `prof` lists (radius, distance along the axis). Each
    stretch is a ring of n flat gores, cut to their taper. `out` and `inn` are
    paints or functions (stretch, gore) -> Paint; the `narrow` one is cut back a
    little, so that it never shows between the gores of the other; `mask(p)` False opens a hole."""
    P, A, Q = BASIS[axis]
    for k, ((r0, y0), (r1, y1)) in enumerate(zip(prof, prof[1:])):
        L = math.hypot(r1 - r0, y1 - y0)
        h = max(1, round(L + (.8 if len(prof) > 2 else 0)))
        w = math.ceil(2 * max(r0, r1) * math.tan(math.pi / n) + .2)
        for i in range(n):
            if i in skip:
                continue
            a = math.tau * (i / n + start)
            e = [P[j] * math.sin(a) + Q[j] * math.cos(a) for j in range(3)]
            t = [P[j] * math.cos(a) - Q[j] * math.sin(a) for j in range(3)]
            u = [(e[j] * (r1 - r0) + A[j] * (y1 - y0)) / L for j in range(3)]
            nn = cross(t, u)
            rm, ym = (r0 + r1) / 2, (y0 + y1) / 2
            C = [c[j] + e[j] * rm + A[j] * ym - nn[j] * .5 for j in range(3)]

            def cut(paint, back, C=C, t=t, u=u, k=k, i=i, rm=rm, r0=r0, r1=r1, L=L):
                if paint is None:
                    return None
                p0 = paint(k, i) if callable(paint) and not isinstance(paint, Paint) else paint

                def fn(f):
                    p0(f)
                    for y in range(f.h):
                        v = (f.h / 2 - y - .5)
                        half = (rm + v * (r1 - r0) / L) * math.tan(math.pi / n) + .6
                        for x in range(f.w):
                            q = (x + .5 - f.w / 2) * (-1 if back else 1)
                            if seam and abs(q) > half - 1.4 and not back:
                                f.step(x, y, -1)                    # the joint between gores
                            if abs(q) > half - (2.2 if out and inn and back == (narrow == "in") else 0) + (.5 if r0 == r1 else 0) or (mask and not mask([C[j] + t[j] * q + u[j] * v for j in range(3)])):
                                f.set(x, y, None)
                return shaded(Paint(fn), tint([-c for c in nn] if back else nn))
            sheet(b, C, t, u, nn, w, h, cut(out, False), cut(inn, True))


def sides(r):
    return 8 if r < 6 else 12 if r < 16 else 16 if r < 30 else 24


ENDS = {"y": ("down", "up"), "x": ("west", "east"), "z": ("north", "south")}


def _span(c, r, axis, t0, t1):
    a = "xyz".index(axis)
    return tuple(c[k] + t0 if k == a else c[k] - r for k in range(3)), tuple(c[k] + t1 if k == a else c[k] + r for k in range(3))


def plate(b, c, r, r0, axis, t, paint, end=1):
    """A flat disc or ring facing along the axis (end 1) or against it (0)."""
    lo, hi = _span(c, r, axis, t - 1 if end else t, t if end else t + 1)
    b.box(lo, hi, None, solid=False, **{ENDS[axis][end]: ring(r + .5, r0, paint)})


def cyl(b, c, r, length, paint, axis="y", cap=None, down=None, n=None):
    """A solid round bar from c along the axis, with its ends."""
    shell(b, c, axis, [(r, 0), (r, length)], n or sides(r), paint)
    q = round(r * .38)
    a = "xyz".index(axis)
    for i in (0, 1):                                    # an unseen core, so that it shades what is near
        w = [q, q, q]
        w[(a + 1 + i) % 3] = round(r * .92)
        b.box(tuple(c[k] if k == a else c[k] - w[k] for k in range(3)), tuple(c[k] + length - 1 if k == a else c[k] + w[k] for k in range(3)), None) if length > 1 else None
    if cap:
        plate(b, c, r, 0, axis, length, cap)
    if (down or cap) and (axis != "y" or c[1] > 8):
        plate(b, c, r, 0, axis, 0, down or cap, 0)


def tube(b, c, ro, ri, length, axis, out, inn, face, n=None):
    """A thick-walled ring: outside, bore and both faces."""
    n = n or sides(ro)
    shell(b, c, axis, [(ro, 0), (ro, length)], n, out)
    if inn:
        shell(b, c, axis, [(ri + 1, 0), (ri + 1, length)], n, None, inn)
    plate(b, c, ro, ri, axis, length, face)
    plate(b, c, ro, ri, axis, 0, face, 0)


def elbow(b, c, r, paint, turn=-45, axis="z"):
    """The mitred middle of a duct bend: a short length at 45 degrees about `c`."""
    with b.rotated(axis, turn, c):
        cyl(b, (c[0], c[1] - r // 2, c[2]), r, 2 * (r // 2), paint, cap=paint)


def disc(b, c, r, r0, y, paint, under=None):
    """A flat plate cut to a true circle, y its underside."""
    b.box((c[0] - r, y, c[1] - r), (c[0] + r, y + 1, c[1] + r), None, up=ring(r, r0, paint), down=ring(r, r0, under or paint), solid=False)


def hoop(b, c, r, y0, y1, paint, inn=None):
    shell(b, (c[0], 0, c[1]), "y", [(r, y0), (r, y1)], sides(r), paint, inn)


def strut(b, p, q, paint, w=1):
    """A thin bar from p to q: two crossed sheets, each seen from both sides."""
    d = [k - j for j, k in zip(p, q)]
    L = math.sqrt(dot(d, d))
    u = [k / L for k in d]
    s = cross(u, (0, 1, 0) if abs(u[1]) < .9 else (1, 0, 0))
    l = math.sqrt(dot(s, s))
    t = [k / l for k in s]
    n = cross(t, u)
    C = [(j + k) / 2 for j, k in zip(p, q)]
    sheet(b, C, t, u, n, w, round(L), paint, paint)
    sheet(b, C, n, u, [-k for k in t], w, round(L), paint, paint)


def crop_of(paint, size, x, y):
    """Part of a bigger drawing, so that one drawing runs over many boxes."""
    def fn(f):
        f.px = paint(Face(size, size, pal=f.pal)).crop(x, y, f.w, f.h).px
    return Paint(fn)
