"""Bodies: shells, limbs and broken stone out of flat facets, each one quad.

A `hull` is what is left between planes, like a cut stone: every facet is flat, so its corners meet exactly and one quad
draws it, however many corners it has. A beetle's back takes about a dozen. A skin is `skin(p, n, e)`: the texel at place
p of a facet that faces n, e pixels from its nearest edge. It is drawn in space and not on the facet, so that a pattern
runs on over the edges."""
import math
from kit.model import DIRS, spin
from kit.paint import Face, Paint
from painters import h01, noise
from growth import tone
from shapes import _cross, _dot, sheet

TOL = .6                                            # how far a facet reaches over its edges, so that no light shows between two


def unit(v):
    k = math.sqrt(_dot(v, v))
    return tuple(c / k for c in v)


def minus(a, b):
    return tuple(p - q for p, q in zip(a, b))


def plus(a, b, k=1):
    return tuple(p + k * q for p, q in zip(a, b))


def facet(b, pts, skin, n=None, both=False, tol=TOL):
    """One flat polygon. `pts` are its corners in order, `n` the side it is seen from; `both` draws the back too."""
    c = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
    if n is None:
        n = unit(_cross(minus(pts[1], pts[0]), minus(pts[2], pts[0])))
    up = (0, 1, 0) if abs(n[1]) < .985 else (0, 0, -1)
    u = unit(plus(up, n, -_dot(up, n)))
    t = _cross(u, n)
    flat = [(_dot(minus(p, c), t), _dot(minus(p, c), u)) for p in pts]
    if sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(flat, flat[1:] + flat[:1])) < 0:
        flat.reverse()
    x0, x1, y0, y1 = min(p[0] for p in flat), max(p[0] for p in flat), min(p[1] for p in flat), max(p[1] for p in flat)
    w, h = max(1, math.ceil(x1 - x0 - .15)), max(1, math.ceil(y1 - y0 - .15))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    lines = []
    for (ax, ay), (bx, by) in zip(flat, flat[1:] + flat[:1]):
        dx, dy = bx - ax, by - ay
        k = math.hypot(dx, dy)
        if k > 1e-6:
            lines.append((-dy / k, dx / k, (ay * dx - ax * dy) / k))      # inside is where this is positive

    def draw(back):
        def fn(f):
            for j in range(h):
                for i in range(w):
                    x, y = mx + (w - 1 - i if back else i) + .5 - w / 2, my + h / 2 - j - .5
                    e = min(a * x + d * y - g for a, d, g in lines)
                    f.set(i, j, skin(tuple(c[k] + t[k] * x + u[k] * y for k in range(3)), tuple(-v for v in n) if back else n, max(0, e)) if e > -tol or w == 1 or h == 1 else None)
        return Paint(fn)
    mid = tuple(c[k] + t[k] * mx + u[k] * my - n[k] * .5 for k in range(3))
    return sheet(b, mid, t, u, w, h, draw(False), draw(True) if both else None, raw=True)


def cut_by(planes):
    """The polygon of each plane [(n, d)] that is left inside all the others, or None."""
    out = []
    for i, (n, d) in enumerate(planes):
        a = unit(_cross(n, (0, 1, 0) if abs(n[1]) < .9 else (1, 0, 0)))
        c, o, R = _cross(n, a), tuple(k * d for k in n), 4096
        poly = [plus(plus(o, a, R * p), c, R * q) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for j, (m, g) in enumerate(planes):
            if j == i or not poly:
                continue
            side = [_dot(m, p) - g for p in poly]
            new = []
            for k, p in enumerate(poly):
                q, s, r = poly[(k + 1) % len(poly)], side[k], side[(k + 1) % len(poly)]
                if s <= 1e-7:
                    new.append(p)
                if (s < -1e-7 and r > 1e-7) or (s > 1e-7 and r < -1e-7):
                    new.append(plus(p, minus(q, p), s / (s - r)))
            poly = new
        out.append(poly if len(poly) > 2 else None)
    return out


def hull(b, planes, skin, keep=None, tol=TOL, least=1.0):
    """The solid between planes [(n, d)], a quad a facet. `keep(n)` says which facets are drawn; slivers under `least`
    square pixels are left out."""
    planes = [(unit(n), d) for n, d in planes]
    for (n, _), poly in zip(planes, cut_by(planes)):
        if not poly or keep and not keep(n):
            continue
        if max(abs(v) for p in poly for v in p) > 1500:
            raise ValueError("a solid that is open below or behind runs on for ever: give it a plane to end at")
        area = tuple(sum(v) / 2 for v in zip(*(_cross(minus(p, poly[0]), minus(q, poly[0])) for p, q in zip(poly[1:], poly[2:]))))
        if math.sqrt(_dot(area, area)) >= least:
            facet(b, poly, skin, n, tol=tol)


def around(c, r, dirs, power=2.0):
    """Planes that touch an egg with its middle at c and half-axes r, one to each direction. A higher `power` makes it boxier."""
    out, q = [], power / (power - 1)
    for n in dirs:
        n = unit(n)
        out.append((n, _dot(n, c) + sum(abs(n[k] * r[k]) ** q for k in range(3)) ** (1 / q)))
    return out


def ring(n, lift, turn=0.0, half=False):
    """Directions round the y axis, tipped up by `lift` degrees. 0 is ahead (north), then clockwise seen from above."""
    a = math.radians(lift)
    return [(math.sin(t) * math.cos(a), math.sin(a), -math.cos(t) * math.cos(a)) for t in (math.tau * (i + turn) / n for i in range(n))]


def mirrored(planes, cx):
    """The same on the other side of the plane x = cx."""
    return [((-n[0], n[1], n[2]), d - 2 * n[0] * cx) for n, d in planes]


def flip(p, cx):
    return 2 * cx - p[0], p[1], p[2]


def tilted(planes, deg, pivot):
    """The same solid with its rear end (south) raised by `deg` degrees about `pivot`."""
    return [((v := raised(n, deg)), _dot(v, pivot) + d - _dot(n, pivot)) for n, d in ((unit(n), d) for n, d in planes)]


def raised(v, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return v[0], v[1] * c + v[2] * s, v[2] * c - v[1] * s


def at_rest(skin, deg, pivot):
    """A skin that was thought out before its solid was tilted."""
    return lambda p, n, e: skin(plus(pivot, raised(minus(p, pivot), -deg)), n, e)


# ---- limbs -----------------------------------------------------------------------------
def limb(b, p, q, r0, r1, skin, n=4, turn=.5, flat=1.0, end=False, across=None, inside=None, keep=None):
    """A tapered shaft from p to q, r0 thick at p and r1 at q (radii), with n long facets. `flat` squashes it, `end` caps q.
    `across` is the direction its corners are counted from, for shafts that must meet; `inside` paints it as a pipe is seen from
    within instead; `keep(n)` says which facets are drawn."""
    d = unit(minus(q, p))
    s = across or unit(_cross(d, (0, 1, 0) if abs(d[1]) < .95 else (0, 0, 1)))
    t = _cross(s, d)
    k = 1 / math.cos(math.pi / n)

    def rim(o, r):
        return [plus(plus(o, s, r * k * math.cos(a)), t, r * k * flat * math.sin(a)) for a in (math.tau * (i + turn) / n for i in range(n))]
    a, c = rim(p, r0), rim(q, r1)
    for i in range(n):
        j = (i + 1) % n
        m = plus(plus(a[i], a[j]), plus(c[i], c[j]), 1)
        out = _out(a[i], a[j], c[i], minus(tuple(v / 4 for v in m), tuple((x + y) / 2 for x, y in zip(p, q))))
        if keep and not keep(out):
            continue
        facet(b, [a[i], c[i], c[j], a[j]], inside or skin, tuple(-v for v in out) if inside else out)
    if end:
        facet(b, c, skin, d)


def _out(a, b, c, away):
    n = unit(_cross(minus(b, a), minus(c, a)))
    return n if _dot(n, away) > 0 else tuple(-v for v in n)


def blade(b, pts, wide, skin, lean, both=True, spurs=()):
    """A limb or a jaw as one flat drawing seen from both sides: a line through `pts`, `wide` its half width at each.
    `lean` is a direction in its plane, together with that from the first point to the last. `spurs` are (from, to, half width)."""
    d = unit(minus(pts[-1], pts[0]))
    e = unit(plus(lean, d, -_dot(lean, d)))
    n = _cross(d, e)
    o = pts[0]
    lines = [(*((_dot(minus(p, o), d), _dot(minus(p, o), e)) for p in (a, c)), r, s) for a, c, r, s in zip(pts, pts[1:], wide, wide[1:])]
    lines += [(*((_dot(minus(p, o), d), _dot(minus(p, o), e)) for p in (a, c)), r, .3) for a, c, r in spurs]

    def near(x, y):
        """How deep inside the line a place is, where along it, and on which side of its middle."""
        best = None
        for i, ((ax, ay), (bx, by), r, s) in enumerate(lines):
            dx, dy = bx - ax, by - ay
            k = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / max(1e-6, dx * dx + dy * dy)))
            g = r + (s - r) * k - math.hypot(x - ax - dx * k, y - ay - dy * k)
            if best is None or g > best[0]:
                best = g, i + k if i < len(pts) - 1 else .5 + .6 * k, (y - ay - dy * k)
        return best
    ends = [p for a, c, *_ in lines for p in (a, c)]
    m = max(max(s[2], s[3]) for s in lines) + .5
    x0, x1, y0, y1 = min(p[0] for p in ends) - m, max(p[0] for p in ends) + m, min(p[1] for p in ends) - m, max(p[1] for p in ends) + m
    corners = [plus(plus(o, d, x), e, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]

    def cut(p, _, __):
        g = near(_dot(minus(p, o), d), _dot(minus(p, o), e))
        return skin(p, g[1], g[0], g[2]) if g[0] > 0 else None
    return facet(b, corners, cut, n, both, tol=9)


# ---- how they walk ---------------------------------------------------------------------
DUTY = .6                                           # the share of a step in which a foot stands on the ground


def step(m, name, hip, foot, phase, swing, lift, parent=None):
    """A leg's part. In the first DUTY of a step the leg turns evenly about an upright axis through `hip`, from `swing`
    degrees ahead to as many behind; then it comes back, lifted by up to `lift` degrees about an axis along the body.
    `rate` is steps to a tile: just so many that a standing foot does not slide."""
    side = 1 if foot[0] > hip[0] else -1
    reach = math.hypot(foot[0] - hip[0], foot[2] - hip[2])
    a = math.atan2(foot[2] - hip[2], (foot[0] - hip[0]) * side)
    s = math.radians(swing)
    back = reach * (math.sin(a + s) - math.sin(a - s))
    return m.part(name, parent=parent, anim={"kind": "step", "pivot": [round(v, 2) for v in hip], "axis": [0, side, 0], "driver": "travel", "scale": round(swing, 2),
                                             "rate": round(DUTY * 32 / back, 4), "phase": phase, "lift": lift, "lift_axis": [0, 0, side]})


def stride(a, travel):
    """(turn about the upright axis, turn about `lift_axis`) of a leg, in degrees. The game's shader does the same."""
    t = (travel * a["rate"] + a["phase"]) % 1
    if t < DUTY:
        return a["scale"] * (1 - 2 * t / DUTY), 0.0
    k = (t - DUTY) / (1 - DUTY)
    return a["scale"] * (2 * k * k * (3 - 2 * k) - 1), a["lift"] * math.sin(math.pi * k)


# ---- skins -----------------------------------------------------------------------------
def grain(p, size, s=0):
    """Smooth noise in space."""
    k = p[1] * .83
    return (noise(p[0] + k, p[2] - .4 * k, size, s) + noise(p[0] * .6 - p[2] * .7 + 31, k * 1.3 + 17, size, s + 1)) / 2


def speck(p, s=0):
    return h01(math.floor(p[0] * 1.01 + .37), math.floor(p[1] * 1.03 + .61) * 131 + math.floor(p[2] * .99 + .23), s)


def lit(n):
    """Light by the way a facet faces, beside the game's own: from above, a little from ahead."""
    return 1.5 * max(0, n[1]) - .9 * max(0, -n[1]) - .15 * abs(n[0])


# ---- the far version -------------------------------------------------------------------
def cast(b, parts, pal, plane, at):
    """One sheet that shows `parts` as they look from above ("top": seen from there only, lying at height `at`) or from
    the side ("side", in the plane x = `at`, seen from both) or from ahead ("front", z = `at`, both too). Each spot shows the texel nearest to the viewer."""
    seen = {}
    for p in parts:
        for x in p.boxes:
            for d, paint in x.paint.items():
                if paint is None:
                    continue
                w, h = x.dims(d)
                f, n = paint(Face(w, h, pal=pal)), DIRS[d][0]
                for j in range(h):
                    for i in range(w):
                        t = f.px[j][i]
                        if not t:
                            continue
                        q = tuple(v + .5 for v in x.texel_pos(d, i, j))
                        q = spin(q, x.rot) if x.rot else q
                        u, v, near = {"top": (q[0], q[2], q[1]), "side": (q[2], -q[1], q[0]), "front": (q[0], -q[1], -q[2])}[plane]
                        k = math.floor(u), math.floor(v)
                        if k not in seen or near > seen[k][0]:
                            seen[k] = near, t
    x0, x1, y0, y1 = min(k[0] for k in seen), max(k[0] for k in seen) + 1, min(k[1] for k in seen), max(k[1] for k in seen) + 1

    def draw(back):
        return Paint(lambda f: [f.set(x1 - 1 - x if back else x - x0, y - y0, t) for (x, y), (_, t) in seen.items()] and None)
    if plane == "top":
        b.box((x0, at - 1, y0), (x1, at, y1), None, up=draw(False), solid=False).raw = True
    elif plane == "front":                          # seen from the south, east is on the right
        b.box((x0, -y1, at), (x1, -y0, at + 1), None, north=draw(True), south=draw(False), solid=False).raw = True
    else:                                           # seen from the west, south is on the right
        b.box((at, -y1, x0), (at + 1, -y0, x1), None, west=draw(False), east=draw(True), solid=False).raw = True
