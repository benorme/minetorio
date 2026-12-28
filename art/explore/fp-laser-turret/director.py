"""Laser turret: a ship's beam director on the gun turret's jacked steel cross.
A fat telescope drum hangs on trunnions between the two arms of a yoke and looks
out through one round window more than two blocks across. It takes nothing but
current: four sealed capacitor cans stand round the pedestal, and a gauge up the
back of each arm shows the charge. The base is the same on every side, and the
whole head turns inside the footprint."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, brushed, fan, fill, frame, hseam, light, louvre, shade, slots, text, vseam
from shapes import _cross, cone, hcyl, lug, ring_, round_cap, sheet, vcyl

painters.PAINT.add("drab")                    # the gun turret's field drab (paints.json)
painters.ERA["laser-turret"] = painters.LATE  # clean and sealed

C = (32, 32)
AX = 54                                       # height of the trunnions
D, GR = fill("drab"), fill("graphite", 1)
FACES = ("up", "north", "south", "east", "west")
FLAT = FACES[1:]


def drum(p, r0, r1, z0, z1, paint, n=16, only=None, c=(32, AX)):
    """A lying shell of n flat gores, r0 at z0 (north) to r1 at z1. `paint` is a
    Paint or a function of the gore, its first row at the north end. Gore 0 is on top."""
    L = math.hypot(z1 - z0, r1 - r0)
    k = math.tan(math.pi / n)
    w, h = 2 * math.ceil(max(r0, r1) * k + .01), max(1, round(L + .3))   # even, so that it sits true on the grid
    for i in range(n):
        if only and i not in only:
            continue
        a = math.tau * i / n
        e = (math.sin(a), math.cos(a), 0)
        u = tuple((e[j] * (r0 - r1) - (z1 - z0 if j == 2 else 0)) / L for j in range(3))
        t = (math.cos(a), -math.sin(a), 0)
        nn = _cross(t, u)
        rm = (r0 + r1) / 2
        mid = [(c[0], c[1], (z0 + z1) / 2)[j] + e[j] * rm - nn[j] * .5 for j in range(3)]

        def fn(f, i=i):
            (paint if isinstance(paint, Paint) else paint(i))(f)
            for y in range(f.h):
                half = (r0 + (y + .5) / f.h * (r1 - r0)) * k + .5
                for x in range(f.w):
                    if abs(x + .5 - f.w / 2) > half:
                        f.set(x, y, None)
        sheet(p, mid, t, u, w, h, Paint(fn))


def disc(p, r, z, d, paint, c=(32, AX), n=16):
    """A flat round plate facing north or south; its face lies at z."""
    lo, hi = (z, z + 1) if d == "north" else (z - 1, z)
    p.box((c[0] - r, c[1] - r, lo), (c[0] + r, c[1] + r, hi), None, solid=False, **{d: round_cap(paint, r, n)}).facet = "lrtb"


def rim(p, r, z, d, tone, r0=0, c=(32, AX), n=16):
    """The exact edge of a round end: flat strips across it, open inside r0. The
    drawn plate stands a pixel proud of it, so its stepped edge is not seen."""
    h = math.ceil(r * math.tan(math.pi / n) - .15)
    lo, hi = (z, z + 1) if d == "north" else (z - 1, z)

    def strip(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, None if min(abs(y + .5 - f.h / 2) if f.h > f.w else 99, abs(x + .5 - f.w / 2) if f.w > f.h else 99) < r0 else tone)
    for a in (0, 22.5, 45, -22.5) if n == 16 else (0, 45):
        for w, v in ((h, r), (r, h)):
            p.box((c[0] - w, c[1] - v, lo), (c[0] + w, c[1] + v, hi), None, solid=False, rot=("z", a, (c[0], c[1], z)), **{d: Paint(strip)}).raw = True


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


# ---- the head ----------------------------------------------------------------------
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


def window(f):
    """The aperture: dark coated glass, the beam's annulus round the hub, three vanes."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            vane = min(abs(dx * math.sin(a) - dy * math.cos(a)) + (99 if dx * math.cos(a) + dy * math.sin(a) < 0 else 0) for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)) < .8
            if vane or r > 14.2:
                f.set(x, y, T("graphite", .4) if vane and r < 14.2 else T("ink", 0))
            elif 5.8 < r < 9.6:
                f.set(x, y, ("cold", 5 if 6.8 < r < 8.4 else 3, 1))
            else:
                q = (x + y) % 34
                sky = 1 if 6 <= q < 12 or 14 <= q < 16 else 0
                f.set(x, y, ("cold", 1, 1) if 9.6 < r < 10.8 else ("glass", 1 + sky + (r > 12.8 and dy < 0)))


def head(m):
    g = m.part("director", parent="turret", anim=anim("swing", (32, AX, 32), (1, 0, 0), "aim", scale=0, offset=12))
    shell = lambda i: fill("drab", .25) + shade(0, 0, 9, 1, .5) + hseam(9) + bolts(y=2, pitch=3, start=3) + (box(0, 13, 9, 13, "graphite", 1) + Paint(lambda f: [add(f, x, y, (1.1, -.2, -1.4)[y % 3]) for y in range(13, f.h) for x in range(f.w)] and None))     # noqa: E731
    drum(g, 15, 15, 15, 41, shell)
    drum(g, 18, 18, 6, 15, lambda i: fill("graphite", 1.4) + shade(0, 0, 9, 1, 1) + hseam(6) + bolts(y=3, pitch=3, start=3))
    # each end plate lies a pixel inside its shell, so no stepped edge or gap shows
    step = fill("drab", -.2) + Paint(lambda f: [add(f, x, y, 1.6) for y in range(f.h) for x in range(f.w) for a in [math.atan2(y + .5 - 15, x + .5 - 15) / math.tau * 16] if abs(a - round(a)) < .11 and 12.2 < math.hypot(x + .5 - 15, y + .5 - 15) < 13.4] and None)
    disc(g, 15, 40, "south", step)
    drum(g, 10, 10, 40, 48, fill("graphite", 1.5) + hseam(2) + shade(0, -1, 9, 1, .9))
    rim(g, 18, 15, "south", T("graphite", .6))
    rim(g, 18, 7, "north", T("stainless", .2), 14.6)
    flange = brushed(.4) + Paint(lambda f: [add(f, x, y, -2.2) for y in range(f.h) for x in range(f.w) for a in [math.atan2(y + .5 - 18, x + .5 - 18) / math.tau * 16] if abs(a - round(a)) < .1 and 15.5 < math.hypot(x + .5 - 18, y + .5 - 18) < 16.8] and None)
    g.box((14, AX - 18, 6), (50, AX + 18, 7), None, solid=False, north=ring_(round_cap(flange, 17.5), 14.4)).facet = "lrtb"
    g.box((14, AX - 18, 8), (50, AX + 18, 9), None, solid=False, north=round_cap(Paint(window), 18)).raw = True
    hcyl(g, "z", (AX, 32), 4, 5, 8, lambda k: ("graphite", 1.4), (fill("graphite", 1.8) + box(None, None, 2, 2, "stainless", 1), None), n=8)
    # cooler at the back, a fan behind a bolted ring
    def end(f):
        fill("graphite", 1.5)(f)
        for y in range(f.h):
            for x in range(f.w):
                a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
                r, k = math.hypot(a, c), math.atan2(c, a) / math.tau * 8
                if r < 7.3:
                    f.set(x, y, T("ink", 0))
                elif r < 8.3 or abs(k - round(k)) < .1:
                    add(f, x, y, 1.3)
    disc(g, 10, 47, "south", Paint(end))
    # what a shot looks like: a full bright annulus that stands behind the glass and jumps in front of it
    q = m.part("shot", parent="director", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=2, rate=4, wave="tri"))
    q.box((18, AX - 14, 9), (46, AX + 14, 10), None, solid=False, glow=True, north=Paint(lambda f: [f.set(x, y, ("cold", 6 if 6 < r < 11 else 4) if 4.5 < r < 13 else None) for y in range(28) for x in range(28) for r in [math.hypot(x - 13.5, y - 13.5)]] and None))
    # tracking camera on the shoulder
    cam = fill("graphite", 1.6) + hseam(2)
    g.box((36, AX + 11, 14), (45, AX + 21, 30), cam, up=fill("drab", .5) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), north=fill("graphite", .8) + box(2, 2, 5, 5, "ink", 0) + box(3, 3, 3, 3, "glass", 2) + box(3, 3, 1, 1, "glass", 4), only=FACES)
    s = m.part("fan", parent="director", anim=anim("spin", (32, AX, 0), (0, 0, 1), "work", scale=720))
    s.box((25, AX - 7, 47), (39, AX + 7, 48), None, south=fan("steel", -1.3, 5), solid=False)


def laser_turret():
    m = Model("laser-turret", (2, 2), "none", res=32, contact=0, pose={"aim": .31, "work": 0})
    base(m.part("body"))
    yoke(m)
    head(m)
    return m


def models():
    return [laser_turret()]
