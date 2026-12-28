"""The laser turret's mount: the same in each of the three proposals. A jacked
steel cross with a sealed capacitor can on each side, a pedestal, and a yoke that
turns a full circle, its charge gauges up the back of each arm. `turret(head)`
hangs a head between the arms, 30 px apart at the trunnions."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, hseam, light, louvre, shade, slots, text, vseam
from shapes import _cross, boom, cone, hcyl, lug, round_cap, sheet, vcyl

painters.PAINT.add("drab")                    # the gun turret's field drab (paints.json)
painters.ERA["laser-turret"] = painters.LATE  # clean and sealed

C = (32, 32)
AX = 54                                       # height of the trunnions
D, GR = fill("drab"), fill("graphite", 1)
FACES = ("up", "north", "south", "east", "west")
FLAT = FACES[1:]
ALL = (*FACES, "down")


# ---- shapes along the barrel ---------------------------------------------------------
def across(m, n=8):
    """Half the width, flat to flat, of a tube whose flats are 2m wide: never more
    than closes, and a whole number where it can be, so that its end plate fits."""
    r = m / math.tan(math.pi / n)
    return min(r - .1, round(r))


def tube(p, m, z0, z1, paint, m0=None, n=8, c=(32, AX), glow=False):
    """A lying tube of n flats, each 2m wide, so that it closes exactly; `m0` is
    the half width at the north end if it tapers. `paint` is a Paint or a function
    of the flat, its first row at the north end. Flat 0 is on top."""
    m0 = m if m0 is None else m0
    r0, r1 = across(m0, n), across(m, n)
    L = math.hypot(z1 - z0, r1 - r0)
    w, h = 2 * math.ceil(max(m, m0)), max(1, round(L))
    for i in range(n):
        a = math.tau * i / n
        e = (math.sin(a), math.cos(a), 0)
        u = tuple((e[j] * (r0 - r1) - (z1 - z0 if j == 2 else 0)) / L for j in range(3))
        t = (math.cos(a), -math.sin(a), 0)
        nn = _cross(t, u)
        mid = [(c[0], c[1], (z0 + z1) / 2)[j] + e[j] * (r0 + r1) / 2 - nn[j] * .5 for j in range(3)]

        def fn(f, i=i):
            (paint if isinstance(paint, Paint) else paint(i))(f)
            if m0 != m:
                for y in range(f.h):
                    half = m0 + (y + .5) / f.h * (m - m0) + .3
                    for x in range(f.w):
                        if abs(x + .5 - f.w / 2) > half:
                            f.set(x, y, None)
        sheet(p, mid, t, u, w, h, Paint(fn), glow=glow).plain = True


def plate(p, m, z, d, paint, n=8, c=(32, AX)):
    """The exact flat end of such a tube, facing north or south at z
    (a hair inside it, so that no light shows along the edge)."""
    s = -1 if d == "north" else 1
    h = 2 * round(m / math.tan(math.pi / n))
    for k in range(n // 2):
        a = math.tau * k / n
        t, u = (s * math.cos(a), -s * math.sin(a), 0), (math.sin(a), math.cos(a), 0)
        sheet(p, (c[0], c[1], z - s * .62), t, u, 2 * m, h, paint, raw=True)


def disc(p, r, z, d, paint, c=(32, AX), n=8, glow=False):
    """A drawn round plate facing north or south; its face lies at z."""
    lo, hi = (z, z + 1) if d == "north" else (z - 1, z)
    b = p.box((c[0] - r, c[1] - r, lo), (c[0] + r, c[1] + r, hi), None, solid=False, glow=glow, **{d: round_cap(paint, r, n)})
    b.facet, b.raw = "lrtb", True


def cable(p, pts, w=5):
    """A heavy armoured cable through points."""
    jacket = fill("char", 1.1) + Paint(lambda f: [add(f, x, y, (.8, 0, -1.3)[y % 3]) for y in range(f.h) for x in range(f.w)] and None)
    for a, b in zip(pts, pts[1:]):
        boom(p, a, b, w, w, jacket, up=(1, 0, 0))


def lit(tone=5):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", tone, 1)))


def camera(g, x, y, z):
    """The tracking camera, its lens to the north."""
    g.box((x, y, z), (x + 9, y + 9, z + 16), fill("graphite", 1.6) + hseam(2), up=fill("drab", .5) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), only=FACES,
          north=fill("graphite", .8) + box(2, 2, 5, 5, "ink", 0) + box(3, 3, 3, 3, "glass", 2) + box(3, 3, 1, 1, "glass", 4))


# ---- base --------------------------------------------------------------------------
def base(b):
    beam = GR + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.2) + shade(0, -1, 80, 1, .5)
    for k, a in enumerate((45, -45)):
        b.box((28, 5, -4), (36, 13 - k, 68), beam, up=GR + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7), only=FACES, rot=("y", a, (32, 5, 32)), solid=False)
    for x in (8, 56):
        for z in (8, 56):
            b.box((x - 6, 0, z - 6), (x + 6, 2, z + 6), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES)
            b.box((x - 2, 2, z - 2), (x + 2, 5, z + 2), fill("stainless", .2), only=FLAT)
            b.box((x - 4, 5, z - 4), (x + 4, 16, z + 4), D + hseam(3) + shade(0, -2, 8, 2, -.8), up=fill("drab", .6) + box(None, None, 4, 4, "stainless", .3), only=FACES)
    side = D + shade(0, 0, 200, 1, .6) + hseam(3) + shade(0, -3, 200, 3, -1.2) + vseam(*range(3, 128, 16))
    vcyl(b, C, 20, 3, 18, side, None)
    b.box((12, 17, 12), (52, 18, 52), None, up=round_cap(fill("graphite", .6), 20), solid=False).facet = "lrtb"
    # a sealed capacitor can on each side, strapped to the pedestal in copper
    def can(g):
        q = fill("drab", -.1) + box(0, 0, 9, 3, "graphite", 1.6) + shade(0, 3, 9, 1, -1.2) + shade(0, -2, 9, 2, -1)
        return q + Paint(lambda f: [f.set(1 + i, 6 + j, T("ink", 0) if i == 2 and j in (2, 3) else T("safety", .6)) for j in range(5) for i in range(5) if abs(i - 2) <= j * .5 + .1] and None) if g else q
    lid = fill("graphite", 1.2) + frame("graphite", 1.5, 1) + box(None, None, 6, 6, "porcelain", .4)
    for x, z, g in ((32, 56, 0), (56, 32, 2), (32, 8, 4), (8, 32, 6)):
        cone(b, (x, z), 7, 7, 1, 16, lambda i, g=g: can(i == g), n=8, only=[(g + k) % 8 for k in (-2, -1, 0, 1, 2)])
        for a in (0, 45):
            for w, v in ((3, 7), (7, 3)):
                b.box((x - w, 15, z - v), (x + w, 16, z + v), None, up=fill("graphite", 1.9), solid=False, rot=("y", a, (x, 16, z))).raw = True
        b.box((x - 7, 16, z - 7), (x + 7, 17, z + 7), None, up=round_cap(lid, 6.4, 8), solid=False).facet = "lrtb"
        dx, dz = (32 - x) // 24, (32 - z) // 24                # outward is minus this
        lo = [min(x, x + 7 * dx) - 2 * abs(dz), min(z, z + 7 * dz) - 2 * abs(dx)]
        hi = [max(x, x + 7 * dx) + 2 * abs(dz), max(z, z + 7 * dz) + 2 * abs(dx)]
        b.box((lo[0] - (dx > 0) * 2, 17, lo[1] - (dz > 0) * 2), (hi[0] + (dx < 0) * 2, 19, hi[1] + (dz < 0) * 2), fill("copper", .1), up=fill("copper", .8) + bolts(y=1, pitch=3), only=FACES)
    cone(b, C, 17, 17, 18, 21, fill("steel", -.2) + slots((.6, .6, -1.4), "v"), n=8)


# ---- the yoke ----------------------------------------------------------------------
def arm(t, x0, x1, out):
    """One arm of the yoke: a plate box with a round head on the trunnion."""
    r, h = 12, 5
    y0 = 31

    def cut(p):
        def fn(f):
            p(f)
            for j in range(f.h):
                for i in range(f.w):
                    a, b = abs(i + .5 - f.w / 2), r - j - .5
                    if (a + b) / math.sqrt(2) > r + .1:
                        f.set(i, j, None)
        return Paint(fn)
    top = AX + r
    warn = Paint(lambda f: [f.set(3 + k, f.h - 11 + j, T("ink", 0) if j in (2, 3) and k == 3 or j == 5 and k == 3 else T("safety", .6)) for j in range(6) for k in range(7) if abs(k - 3) <= j * .6 + .2] and None)
    face = D + shade(0, 0, 24, 1, .6) + frame("drab", .35, 1) + hseam(-4) + bolts(y=-2, pitch=5) + warn + text("4T", 14, -10)
    q = t.box((x0, y0, 20), (x1, top, 44), None, solid=False, **{out: cut(face), "west" if out == "east" else "east": cut(fill("drab", -.6))})
    q.facet = "lrt"
    w = x1 - x0

    def gauge(f):                              # a barred slot; the light stands behind it
        (D + frame("drab", .35, 1) + box(None, 1, 5, 22, "graphite", 1.4))(f)
        for y in range(2, 22):
            for x in range(2, w - 2):
                f.set(x, y, None if y % 4 != 1 else T("graphite", 0))
    t.box((x0, y0, 20), (x1, AX + h, 44), None, south=Paint(gauge), north=D + frame("drab", .35, 1) + louvre(None, 3, 3, 18), solid=False)
    t.box((x0, y0, 41), (x1, AX + h, 42), None, south=fill("ink", 0), solid=False).raw = True
    t.box((x0, y0, 20), (x1, AX, 41), None)
    crown = fill("drab", .3)
    for a in (45, -45):
        t.box((x0, AX, 32 - h), (x1, top, 32 + h), None, up=crown + (box(None, 2, 5, 6, "graphite", 0) + light(None, 3, 3, 4, "cold", 5) if a > 0 else bolts(y=2, pitch=4)), rot=("x", a, (x0, AX, 32)), solid=False).facet = "tb"
    t.box((x0, top - 1, 32 - h), (x1, top, 32 + h), None, up=crown, solid=False)
    lug(t, x0 + 3, top, 32, "z", "drab", .8)
    # the trunnion bearing, a pixel or two proud, and its shaft inside
    a0, a1 = (x1, x1 + 2) if out == "east" else (x0 - 2, x0)

    def hub(f):
        fill("graphite", 2)(f)
        for y in range(f.h):
            for x in range(f.w):
                a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
                r = math.hypot(a, c)
                k = math.atan2(c, a) / math.tau * 8
                if 4.3 < r < 5.7 and abs(k - round(k)) < .16:
                    f.set(x, y, T("stainless", 1))
                elif r < 3:
                    f.set(x, y, T("stainless", .3 if r > 1.5 else -1.5))
    hub = Paint(hub)
    hcyl(t, "x", (AX, 32), 7, a0, a1, lambda k: ("stainless", -.4), (hub, None) if out == "west" else (None, hub), n=8)
    s0, s1 = (x0 - 2, x0) if out == "east" else (x1, x1 + 2)
    t.box((s0, AX - 5, 27), (s1, AX + 5, 37), fill("stainless", -.6), only=("up", "north", "south"))


def yoke(m):
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    vcyl(t, C, 20, 21, 24, fill("drab", .1) + shade(0, 0, 200, 1, .7), fill("graphite", 1) + bolts(y=3, pitch=5))
    sill = D + shade(0, 0, 60, 1, .6) + hseam(-2) + bolts(y=2, pitch=6)
    t.box((8, 24, 20), (56, 31, 44), sill, up=fill("graphite", .8) + frame("drab", .4, 2), only=FACES)
    arm(t, 8, 15, "west")
    arm(t, 49, 56, "east")
    q = m.part("charge", parent="turret", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-8, rate=4, wave="tri"))
    for x in (10, 51):                        # full when it is ready; it drops with every shot and climbs again
        q.box((x, AX - 18, 42), (x + 3, AX + 3, 43), None, south=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), glow=True)
    return t


# ---- the whole ---------------------------------------------------------------------
def turret(head, aim=.56):
    m = Model("laser-turret", (2, 2), "none", res=32, contact=0, pose={"aim": aim, "work": 0})
    base(m.part("body"))
    yoke(m)
    head(m, m.part("emitter", parent="turret", anim=anim("swing", (32, AX, 32), (1, 0, 0), "aim", scale=0, offset=12)))
    return m


def models():
    return []                                 # only the mount: head.py has the turret
