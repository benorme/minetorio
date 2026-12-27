"""Round and slanting work the drums cannot do: tapered shells, rings, dished
ends, thin bars at any angle. Each gore is one sheet turned to its true place;
the finishing pass gives it the light of its true angle."""
import math
from kit.paint import Paint
from painters import NOTHING, T, flat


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
    b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + 1), None, south=out, north=inn, solid=False, glow=glow, rot=rot).nochip = True
    b._rot = old


BASIS = {"y": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "x": ((0, 0, 1), (1, 0, 0), (0, 1, 0)), "z": ((0, 1, 0), (0, 0, 1), (1, 0, 0))}


def shell(b, c, axis, prof, n, out=None, inn=None, mask=None, start=0.0, over=None, skip=(), seam=False, narrow="in"):
    """A body of revolution: `prof` lists (radius, distance along the axis). Each
    stretch is a ring of n flat gores, cut to their taper. `out` and `inn` are
    paints or functions (stretch, gore) -> Paint; the `narrow` one is cut back a
    little, so that it never shows between the gores of the other; `mask(p)` False opens a hole."""
    P, A, Q = BASIS[axis]
    for k, ((r0, y0), (r1, y1)) in enumerate(zip(prof, prof[1:])):
        L = math.hypot(r1 - r0, y1 - y0)
        h = max(1, round(L + (.8 if len(prof) > 2 else 0)))
        w = math.ceil(2 * max(r0, r1) * math.tan(math.pi / n) + 1)
        for i in range(n):
            if i in skip:
                continue
            a = math.tau * (i / n + start)
            if abs(abs(math.sin(a)) - abs(math.cos(a))) < 1e-6:     # exactly between two light levels: lean to the darker, the lighter tones being closer together
                a += 1e-3 * math.copysign(1, math.sin(a) * math.cos(a))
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
                        half = (rm + v * (r1 - r0) / L) * math.tan(math.pi / n) + (over if over is not None else .6 if n > 16 else 1)
                        for x in range(f.w):
                            q = (x + .5 - f.w / 2) * (-1 if back else 1)
                            if seam and abs(q) > half - 1.4 and not back:
                                f.step(x, y, -1.3)                  # the joint between gores
                            if abs(q) > half - (2.2 if out and inn and back == (narrow == "in") else 0) + (.5 if r0 == r1 else 0) or (mask and not mask([C[j] + t[j] * q + u[j] * v for j in range(3)])):
                                f.set(x, y, None)
                return Paint(fn)
            sheet(b, C, t, u, nn, w, h, cut(out, False), cut(inn, True))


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


def core(b, c, r, y0, y1):
    """Unseen solid, so that a shell shades what is near it."""
    q = max(1, round(r * .36))
    w = max(1, int(r * .86))
    for a, d in ((w, q), (q, w), (int(r * .62), int(r * .62))):
        b.box((c[0] - a, y0, c[1] - a), (c[0] + a, y1, c[1] + a), None)


def cut_round(paint, r, r0=0, sides=16):
    """Any paint, cut to a many-sided plate or ring."""
    ns = [(math.sin(math.tau * k / sides), math.cos(math.tau * k / sides)) for k in range(sides)]

    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
                m = max(a * s + b * c for s, c in ns)
                if m > r - .1 or (r0 and m < r0):
                    f.set(x, y, None)
    return Paint(fn)


def ringplate(b, c, r, r0, y, paint, under=None, sides=16, glow=False):
    """A flat ring or disc, its top at y."""
    f = {"up": cut_round(paint, r, r0, sides)} if paint else {}
    if under:
        f["down"] = cut_round(under, r + .5, r0, sides)
    q = b.box((c[0] - r, y - 1, c[1] - r), (c[0] + r, y, c[1] + r), None, solid=False, glow=glow, only=tuple(f), **f)
    q.nochip = True
    return q


def cone(b, c, r0, r1, y0, y1, paint, n=16, seam=False, solid=True, **kw):
    """A tapered shell standing on y0."""
    shell(b, (c[0], 0, c[1]), "y", [(r0, y0), (r1, y1)], n, paint, seam=seam, **kw)
    if solid:
        k = max(1, (y1 - y0) // 6)
        for i in range(k):
            a, z = i / k, (i + 1) / k
            core(b, c, .84 * min(r0 + (r1 - r0) * a, r0 + (r1 - r0) * z), round(y0 + (y1 - y0) * a), round(y0 + (y1 - y0) * z))


def bar(m="charcoal", d=0):
    """Paint for a thin bar: lit down one side."""
    return Paint(lambda f: [f.set(x, y, T(m, d + (.8 if x == 0 else -.5 if x == f.w - 1 and f.w > 1 else 0))) for y in range(f.h) for x in range(f.w)] and None)
