"""Brow: a freight diesel drawn as one wedge driven into a level hull.

The wedge is the brow. Its thick end overhangs the windscreens; its two crests
run straight back, falling and closing in, until they die on the hull's deck at
the height of the wagons' rim. Between the crests lies a dark spine of cooling
gear, under them two dark air intakes. No plane is cut on the slant: each is the
face of a solid box turned into place, so every crease is a true edge.
The locomotive faces north."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters as PT
from painters import (T, add, bolts, box, chequer, door, fan, fill, frame, h01, hseam, light, louvre, noise, pocket, shade, slots, smudge,
                      text, vseam)

PT.PAINT.add("railred")
from rail import track                                           # noqa: E402  (Field Plant's own, unchanged)

RED = "railred"
RAIL, TOP, R = (18, 43), 11, 8                                   # west edge of each rail head, rail top, wheel radius
AX = TOP + R
SILL, WAIST = 29, 53                                             # where the red hull starts and stops, on engine and wagon alike
LEAN, SHOULDER = 9, 30                                           # degrees in from upright: hull side, and the dark band over it
r_ = lambda d=0.: fill(RED, d)                                   # noqa: E731
k_ = lambda d=0.: fill("char", d)                                # noqa: E731
rust = lambda d=0.: fill("rust", d)                              # noqa: E731


# ---- solid boxes, turned -------------------------------------------------------------
def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def turn(pitch=0, yaw=0, roll=0):
    """Roll about z, then yaw about y, then pitch about x, as one (axis, angle)."""
    def m(k, d):
        c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
        i, j = (k + 1) % 3, (k + 2) % 3
        o = [[float(a == b) for b in range(3)] for a in range(3)]
        o[i][i], o[i][j], o[j][i], o[j][j] = c, -s, s, c
        return o
    q = _mul(m(0, pitch), _mul(m(1, yaw), m(2, roll)))
    a = math.acos(max(-1, min(1, (q[0][0] + q[1][1] + q[2][2] - 1) / 2)))
    s = 2 * math.sin(a)
    if abs(s) < 1e-9:
        return None
    return ((q[2][1] - q[1][2]) / s, (q[0][2] - q[2][0]) / s, (q[1][0] - q[0][1]) / s), round(math.degrees(a), 5)


def flip(p):
    """The same drawing seen from the other side of the machine."""
    def fn(f):
        p(f)
        f.px = [row[::-1] for row in f.px]
    return Paint(fn)


def block(b, side, corner, size, pitch=0, yaw=0, roll=0, at=(0, 0, 0), hang=False, solid=False, clean=True, up=None, down=None, front=None, back=None, outer=None, inner=None,
          marks=None):
    """A solid box on one side of the machine, drawn for the west (side -1) and
    mirrored for the east. `corner` is the outer front corner it turns about, `size`
    is inward, high (down from the corner if `hang`), back; `at` moves the box off
    the corner before it turns, in those same directions. Angles are for the west.
    `marks` go on the outer face unmirrored: [(text, from the front, from the top)]."""
    (x, y, z), (w, h, n), (dx, dy, dz) = corner, size, at
    e = side > 0
    X = 64 - x if e else x
    x0 = X - dx - w if e else X + dx
    y0 = y - dy - h if hang else y + dy
    t = turn(pitch, -yaw if e else yaw, roll if e else -roll)
    f = {"up": up, "down": down, "north": front, "south": back, "east" if e else "west": outer, "west" if e else "east": inner}
    f = {d: flip(p) if e else p for d, p in f.items() if p}
    for s, a, c in marks or ():
        f["east" if e else "west"] += text(s, n - a - 4 * len(s) + 1 if e else a, c)
    q = b.box((x0, y0, z + dz), (x0 + w, y0 + h, z + dz + n), None, solid=solid, rot=(t[0], t[1], (X, y, z)) if t else None, **f)
    q.clean = clean
    return q


def both(fn):
    for s in (-1, 1):
        fn(s)


# ---- paint ---------------------------------------------------------------------------
def grime(h, d=1.):
    """Road dirt off the wheels: a dulling film that thickens to bare dirt along the foot."""
    def fn(f):
        for x in range(f.w):
            top = h * (.75 + .5 * noise(x, 0, 13, 14))
            crust = 1 + 2.6 * noise(x, 5, 7, 15)
            for y in range(max(0, f.h - int(top) - 1), f.h):
                up = f.h - 1 - y
                if up < crust * d and h01(x, y, 15) > .25:
                    f.set(x, y, T("rust", -1.5 + .6 * h01(x, y, 16)))
                else:
                    add(f, x, y, -1.3 * d * (1 - up / max(1, top)))
    return Paint(fn)


def wear(seed=1, n=.80, m="steel"):
    """Bare metal rubbed through along the top edge: short, few, in clumps."""
    def fn(f):
        for x in range(f.w):
            if noise(x, seed, 9, 33) > n:
                f.set(x, 0, T(m, .4))
                if h01(x, seed, 34) > .6:
                    f.set(x, 1, T("rust", -.2))
    return Paint(fn)


def streaks(y, every):
    """Rain has washed soot down from the pressed line: soft, uneven, one tone at most."""
    def fn(f):
        for k in range(every // 2, f.w, every):
            x, n = k + int(9 * h01(k, 1, 42)) - 4, 6 + int(8 * h01(k, 2, 43))
            for j in range(n):
                add(f, x, y + j, -.8 * (1 - j / n)), add(f, x + 1, y + j, -.4 * (1 - j / n))
    return Paint(fn)


def edge(top=.8, bottom=0.):
    """A lit upper edge, and a shaded lower one."""
    return Paint(lambda f: [(add(f, x, 0, top), add(f, x, f.h - 1, bottom)) for x in range(f.w)] and None)


def swage(y):
    """A pressed line running the length of a panel."""
    return Paint(lambda f: [(add(f, x, y, -1.1), add(f, x, y + 1, .8)) for x in range(f.w)] and None)


def slats(pitch=4, d=0.):
    """Cooling elements across a spine: bright fin, body, slot."""
    return Paint(lambda f: [add(f, x, y, d + ((1.3, .1, -1.6, -1.9)[y % pitch] if 0 < x < f.w - 1 else .5)) for y in range(f.h) for x in range(f.w)] and None)


def win(x, y, w, h, wiper=0):
    """Glazing in a black rubber: sky in the lower half, for it leans out over the ground light."""
    def fn(f):
        X = x if x >= 0 else f.w + x - w + 1
        f.rect(X - 1, y - 1, w + 2, h + 2, T("rubber", -.6))
        for j in range(h):
            for i in range(w):
                q = (i + j) % 24
                f.set(X + i, y + j, ("glass", 1 + (j > h * .2) + (j > h * .6) + (1 if 4 <= q < 9 or q == 11 else 0)))
        for k in range(wiper):
            f.set(X + (w // 2 - k // 2 if x >= 0 else w // 2 + k // 2), y + h - 1 - k, T("ink", 0))
    return Paint(fn)


# ---- running gear -----------------------------------------------------------------------
def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            q = math.hypot(x + .5 - c, y + .5 - c)
            a = math.degrees(math.atan2(y + .5 - c, x + .5 - c)) % 90
            f.set(x, y, None if q > c + .1 else T("steel", -.7) if q > c - 1.4 else T("char", -1.4) if q > c - 2.6 else T("steel", .3) if q < 2 else T("char", -.8 if 30 < a < 60 and q > 2.6 else .5))


def axle(m, name, z):
    a = m.part(name, anim=anim("spin", (32, AX, z), (1, 0, 0), "travel", scale=-360))
    for x, d in ((RAIL[0], "west"), (RAIL[1], "east")):
        a.box((x, AX - R, z - R), (x + 3, AX + R, z + R), None, solid=False, **{d: Paint(wheel)}).facet = "lrtb"
        a.box((x, AX - 3, z - R), (x + 3, AX + 3, z + R), fill("steel", -.8), only=("north", "south"), solid=False)
    a.box((20, AX - 2, z - 2), (44, AX + 2, z + 2), fill("steel", -1.4), only=("down", "north", "south"))


def bogie(b, z, axles):
    """A cast frame outside the wheels: a level top bar, springs between bright axle boxes."""
    z0, z1 = z - axles[-1] - 12, z + axles[-1] + 12
    for x0, x1, d in ((8, 13, "west"), (51, 56, "east")):
        n = z1 - z0
        c = n / 2
        side = k_(.3) + edge(.8, -.6) + bolts(y=2, pitch=6, start=3)
        gaps = [a for a in range(int(-axles[-1] - 1), int(axles[-1]) + 1) if all(abs(a - q) > 5 for q in (*axles, *[-q for q in axles]))]
        side += Paint(lambda f, g=gaps: [f.set(int(c + a), j, T("steel" if j % 2 else "ink", -.9 if j % 2 else .4)) for a in g for j in range(5, f.h)] and None)
        b.box((x0, 17, z0), (x1, 26, z1), k_(.1), only=(d, "north", "south", "down"), **{d: side})
        for q in sorted({*axles, *[-q for q in axles]}):
            a0, a1 = (x0 - 1, x0 + 2) if d == "west" else (x1 - 2, x1 + 1)
            b.box((a0, 15, z + q - 4), (a1, 23, z + q + 4), k_(.8), only=(d, "north", "south", "up", "down"), **{d: k_(.8) + frame("char", 1.4, 1) + box(2, 2, 4, 4, "steel", -.4) + box(3, 3, 2, 2, "steel", .8)})


def coupler(b, z, d):
    """A knuckle coupler reaching half way to the next vehicle, an air hose each side."""
    a, c = sorted((z, z + d * 9))
    b.box((29, 21, a), (35, 27, c), k_(.2), up=k_(.6))
    a, c = sorted((z + d * 8, z + d * 16))
    f = k_(.6) + frame("char", 1.2, 1) + box(4, 2, 2, 6, "ink", 0)
    b.box((27, 19, a), (37, 29, c), f, up=k_(1) + box(4, 3, 2, 2, "ink", 0))
    a, c = sorted((z + d * 1, z + d * 3))
    for x in (17, 45):
        b.box((x, 18, a), (x + 2, 25, c), fill("rubber", 1.2) + box(0, -1, 2, 2, "steel", -.4), only=("north", "south", "east", "west"))


# ---- the engine ------------------------------------------------------------------------
NOSE = (9, 91, 12)                                               # the wedge's outer front top corner; it turns about this point
FALL, CLOSE, TUCK = 8.9, 4.1, 8                                  # degrees: down to the tail, in to the tail, in to the top
LONG, DEEP, VISOR, CAB = 185, 34, 20, 53                         # its length; its depth behind the cab and over the glass; where the cab ends
SPINE = (32, 91, 7)                                             # the dark spine between the crests, on the same fall


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    for i, z in enumerate((25, 44, 63, 137, 156, 175)):
        axle(m, "axle%d" % i, z)
    bogie(b, 44, (0, 19)), bogie(b, 156, (0, 19))
    both(lambda s: engine_half(b, s))
    # frame, tank and what hangs from it
    sill = k_(.1) + edge(1.1, -.8) + bolts(y=3, pitch=8, start=5) + pocket(82, 100, y=2, w=12, h=3)
    b.box((5, 24, 9), (59, 30, 198), k_(), east=sill, west=sill, south=k_() + edge(.8), only=("east", "west", "south", "up", "down"))
    t = k_(.4) + frame("char", .8, 1) + vseam(13, 30) + text("DIESEL", 4, 3) + box(-7, 2, 3, 6, "ink", 0) + box(-6, 3, 1, 4, "cream", .4) + smudge(37, 7, 6, 7, -1.2, "oil")
    b.box((9, 13, 79), (55, 24, 121), k_(.2) + frame("char", .6, 1), east=t, west=t, only=("east", "west", "north", "south", "down"))
    # windscreens: two square lights in one red front, leaning out under the brow
    front = r_(-.2) + win(3, 4, 16, 18, 9) + win(-4, 4, 16, 18, 9) + edge(-1, 0)
    pillar = r_(-.2) + box(5, 0, 12, 30, "rubber", -.6)
    b.box((11, 50, 23), (53, 74, 37), None, north=front, east=pillar, west=pillar, rot=("x", -14, (11, 50, 23)), solid=False).clean = True
    b.box((7, 44, 11), (57, 51, 27), None, up=r_(-.1) + hseam(2) + chequer(8, 6, 42, 10) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6)).clean = True       # muzzle deck
    spine(m, b)
    tail(b)
    coupler(b, -3, -1), coupler(b, 194, 1)
    return m


def engine_half(b, s):
    # hull side: one plane from the muzzle to the tail
    n = 189
    side = r_() + edge(.9) + swage(5) + vseam(92, 140, y0=7) + grime(9) + wear(4, .86) + door(51, 0, 15, 22) + streaks(7, 21)
    side += Paint(lambda f: [f.set(74, j, T("ink", 0)) for j in (12, 13)] and None) + box(72, 10, 5, 6, "char", -.2) + box(73, 11, 3, 4, "steel", -.9)
    block(b, s, (3, SILL, 9), (12, 24, n), roll=LEAN, up=r_(.4) + edge(.3), outer=side, front=r_(-.3), back=r_(-.1) + grime(6), marks=[("128T", 168, 10)])
    # the shoulder: air for the engines, drawn in through one long louvred band
    band = k_(-.3) + edge(.9, -.4) + Paint(lambda f: [add(f, x, y, (-2, -.3, .8)[y % 3]) for x in range(f.w - 4) if x % 14 > 1 for y in range(2, f.h - 1)] and None)
    block(b, s, (8, 52, 82), (8, 10, 115), roll=SHOULDER, up=k_(.4), outer=band, back=k_(-.2))
    # the wedge: the brow over the glass, and behind the cab the full depth
    top = r_(.15) + edge(.5) + Paint(lambda f: [add(f, 0, y, .9) for y in range(f.h)] and None) + smudge(24, 95, 16, 26, -1.1) + smudge(24, 143, 14, 22, -1)
    seams = hseam(CAB, 105, 149)
    o = r_(.05) + Paint(lambda f: [add(f, x, 0, .9) for x in range(f.w)] and None)
    lip = Paint(lambda f: [(f.set(x, f.h - 1, T("char", -.6)), f.set(x, f.h - 2, T("char", 1.1)), add(f, x, f.h - 3, -.8)) for x in range(f.w)] and None)
    w = 24
    block(b, s, NOSE, (w, VISOR, CAB), FALL, CLOSE, TUCK, hang=True, solid=True, up=top + shade(0, 0, 24, 1, .8), outer=o + lip, down=k_(-.8),
          front=r_(.05) + edge(1) + lip + shade(0, 0, 1, 40, .8) + bolts(x=3, pitch=5) + bolts(y=2, pitch=6, start=6), marks=[("07", 9, 7)])
    back = top + seams
    block(b, s, NOSE, (w, DEEP, LONG - CAB), FALL, CLOSE, TUCK, at=(0, 0, CAB), hang=True, solid=True, up=shift(back, CAB), front=r_(-.9),
          outer=o + vseam(105 - CAB, 149 - CAB) + door(1, 20, 15, 40) + wear(9, .86))
    glass = r_(-.2) + Paint(lambda f: [f.set(x, y, T("rubber", -.6) if x in (4, f.w - 3) or y > f.h - 4 else ("glass", 1 + (y > 8) + (1 if 5 <= (x + y) % 17 < 9 else 0)))
                                        for x in range(4, f.w - 2) for y in range(f.h)] and None)
    block(b, s, NOSE, (20, 22, CAB - 13), FALL, CLOSE, TUCK, at=(2, VISOR, 13), hang=True, solid=True, outer=glass)
    # muzzle: a shallow prow, calm and level, its lamps out in the corners of the beam below
    face = r_(-.1) + bolts(y=2, pitch=6) + hseam(6) + door(13, 8, 11, 11, handle=False) + grime(5)
    block(b, s, (7, 28, 5), (26, 23, 12), pitch=8, yaw=14, front=face, outer=r_(-.3) + grime(5))
    block(b, s, (6, 49, 6), (27, 3, 13), yaw=14, up=r_(.3) + edge(.5), outer=r_(.2), front=r_(.4) + edge(.6), down=k_(-1))
    beam = k_(.2) + edge(1, -.6) + bolts(y=3, pitch=6, start=8) + box(-12, 1, 11, 6, "ink", 1) + twin(-11, 2)
    block(b, s, (4, 23, 3), (29, 8, 9), yaw=14, up=k_(.5) + chequer(), outer=k_(.2), front=beam)
    plough = k_(-.1) + Paint(lambda f: [add(f, x, y, .8 if x % 7 == 0 else -.9 if x % 7 == 1 else 0) for x in range(2, f.w) for y in range(f.h)] and None) \
        + Paint(lambda f: [f.set(x, y, T("steel", -.2 - .8 * h01(x, y, 3))) for x in range(f.w) for y in (f.h - 1, f.h - 2)] and None)
    block(b, s, (6, 13, 2), (27, 13, 4), pitch=12, yaw=14, front=plough, outer=k_(.1))
    # cab steps and grab irons
    X = 3 if s < 0 else 57
    for y in (14, 20):
        b.box((X, y, 62), (X + 4, y + 1, 74), k_(.8), up=fill("steel", -.6) + chequer())
    for z in (61, 74):
        b.box((X + (0 if s < 0 else 3), 13, z), (X + (1 if s < 0 else 4), 26, z + 1), k_(.7), only=("east", "west", "north", "south"))
        block(b, s, (1, SILL, z - 1), (1, 19, 1), roll=LEAN, at=(0, 3, 0), outer=fill("steel", .6), front=fill("steel", .4), back=fill("steel", 0))


def shift(p, n):
    """A drawing continued n texels further down."""
    from kit.paint import Face

    def fn(f):
        q = Face(f.w, f.h + n, pal=f.pal)
        p(q)
        f.px = q.crop(0, n, f.w, f.h).px
    return Paint(fn)


def twin(x, y):
    """Two sealed-beam lamps, 25 cm each: a steel bezel at the corners, brightest in the middle."""
    def fn(f):
        for a in (0, 5):
            for i in range(4):
                for j in range(4):
                    p = f.w + x + a + i, y + j
                    if i in (0, 3) and j in (0, 3):
                        f.set(*p, T("steel", -.4))
                    else:
                        f.set(*p, ("sodium", 2 if i in (1, 2) and j in (1, 2) else 1, 1))
    return Paint(fn)


def spine(m, b):
    """Radiators, two fans and two exhausts in one dark strip from the headlamp to the tail."""
    x, y, z = SPINE
    rot = ("x", FALL, SPINE)
    top = k_(-.3) + slats() + Paint(lambda f: [f.rect(0, j, f.w, 2, T("char", .6)) for j in (0, 28, 50, 83, 93, 121, 131, 156, 188)] and None)
    head = k_(.2) + frame("char", .7, 1) + box(1, 3, 10, 6, "ink", 1) + twin(-11, 4) \
        + louvre(2, 11, 8, 9)
    q = b.box((x - 6, y - 22, z), (x + 6, y, z + 193), None, up=top, down=k_(-1), side=k_(-.1), north=head, south=k_(0), rot=rot, solid=False)
    q.clean = True
    for i, (n, r) in enumerate(((71, 12), (111, 10))):
        cowl = k_(.5) + frame("char", .9, 1) + well(r - 2)
        b.box((x - r, y - 3, z + n - r), (x + r, y + 2, z + n + r), None, up=cowl, side=k_(.2) + edge(.6), rot=rot, solid=False).clean = True
        a = math.radians(FALL)
        c = (x, y + 2, z + n)
        o = (x, round(y + (2 * math.cos(a) - n * math.sin(a)), 4), round(z + (2 * math.sin(a) + n * math.cos(a)), 4))
        f = m.part("fan%d" % i, anim=anim("spin", o, (0, round(math.cos(a), 6), round(math.sin(a), 6)), "work", scale=400))
        f.box((x - r + 3, y + 2, z + n - r + 3), (x + r - 3, y + 3, z + n + r - 3), None, up=fan("steel", -.6, 7), rot=rot, solid=False)
    for n in (89, 127):                                          # exhausts, flush with the crests
        b.box((x - 4, y - 2, z + n - 4), (x + 4, y + 3, z + n + 4), None, up=k_(.6) + box(1, 1, 6, 6, "rust", -1.2) + box(2, 2, 4, 4, "ink", 0), side=k_(-.2) + smudge(4, 0, 6, 4, -1, "rust"), rot=rot, solid=False)


def well(r):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if q <= r + .3:
                    f.set(x, y, T("ink", 0))
                elif q <= r + 1.4:
                    f.set(x, y, T("steel", -.3))
    return Paint(fn)


def tail(b):
    end = r_(-.1) + edge(.7) + vseam(12, 33) + door(16, 2, 14, 21) + grime(7) + light(8, 4, 3, 3, "red", 0) + light(-9, 4, 3, 3, "red", 0)
    b.box((9, 30, 150), (55, 53, 197), None, south=end).clean = True
    b.box((13, 50, 84), (51, 61, 196), None, up=k_(.1) + chequer(), south=k_(-.1) + louvre(4, 3, 30, 6))


# ---- the wagon -------------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    for i, z in enumerate((18, 40, 120, 142)):
        axle(m, "axle%d" % i, z)
    bogie(b, 29, (11,)), bogie(b, 131, (11,))
    sill = k_(.1) + edge(1.1, -.8) + bolts(y=3, pitch=8, start=5) + pocket(64, 92, y=2, w=12, h=3)
    b.box((5, 24, -4), (59, 30, 164), k_(), east=sill, west=sill, north=k_() + edge(.8), south=k_() + edge(.8))
    b.box((6, 30, -3), (58, 32, 163), None, up=rust(-.7) + hseam(41, 83, 125) + smudge(26, 82, 24, 80, -.8))
    b.box((26, 14, 62), (38, 24, 98), k_(.2) + frame("char", .6, 1), only=("east", "west", "north", "south", "down"))
    both(lambda s: wagon_half(b, s))
    end = r_(-.1) + edge(.7) + swage(6) + grime(7)
    inn = rust(-.4) + shade(0, 12, 60, 14, -.6)
    lip = k_(.1) + edge(1.3)
    for z0, z1, o, i in ((-4, -1, "north", "south"), (161, 164, "south", "north")):
        b.box((6, 30, z0), (58, 53, z1), None, **{o: end, i: inn}).clean = True
        b.box((11, 52, z0 + (1 if z0 < 0 else 0)), (53, 60, z1 - (0 if z0 < 0 else 1)), lip, up=fill("steel", -.4), **{i: rust(-.4)})
        for x in (17, 31, 45):
            a, c = (z0 - 2, z0) if z0 < 0 else (z1, z1 + 2)
            b.box((x, 29, a), (x + 3, 52, c), r_(.1) + edge(.6), only=(o, "east", "west", "up")).clean = True
    coupler(b, 0, -1), coupler(b, 160, 1)
    load(m)
    return m


def wagon_half(b, s):
    side = r_() + edge(.9) + swage(6) + grime(9) + wear(7, .8) + streaks(7, 25)
    inner = rust(-.4) + shade(0, 14, 200, 14, -.6) + vseam(42, 84, 126)
    block(b, s, (3, SILL, -5), (3, 24, 170), roll=LEAN, up=r_(.4), outer=side, inner=inner, front=r_(-.1), back=r_(-.1), marks=[("W14", 91, 11), ("45T", 112, 11)])
    band = k_(0) + edge(1.2, -.5) + bolts(y=6, pitch=7, start=4) + Paint(lambda f: [f.set(x, 0, T("steel", .2 + .6 * noise(x, 2, 6, 8))) for x in range(f.w) if noise(x, 1, 7, 9) > .3] and None)
    block(b, s, (7, 51, -4), (2, 11, 168), roll=SHOULDER, up=fill("steel", 0), outer=band, inner=rust(-.2) + edge(.6), front=k_(.2), back=k_(.2))
    for z in (-5, 16, 37, 58, 79, 100, 121, 142, 161):
        block(b, s, (1, SILL, z), (2, 24, 4), roll=LEAN, up=r_(.6), outer=r_(.15) + edge(.6) + Paint(lambda f: [add(f, 0, y, .4) for y in range(f.h)] and None) + bolts(y=2, pitch=2, start=1) + grime(8),
              front=r_(-.1), back=r_(-.2))
    block(b, s, (1, SILL, 146), (1, 24, 12), roll=LEAN, at=(0, -3, 0), outer=Paint(ladder)).facet = "lrtb"


def ladder(f):
    """Two stiles and rungs a boot apart, cut from one sheet."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", -.2 if x in (0, f.w - 1) else .3) if x in (0, f.w - 1) or y % 5 == 3 else None)


def load(m):
    """Iron ore, heaped along the middle. A part of its own: an empty wagon leaves it out."""
    p = m.part("load")

    def ore(d=0., q=0):
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    u, v = x + int(4 * noise(x, y, 5, 1 + q)), y + int(4 * noise(x, y, 5, 2 + q))
                    a, c = u // 3, v // 3
                    k = h01(a, c, 5 + q)
                    lit = .6 if u % 3 == 0 or v % 3 == 0 else -.5 if v % 3 == 2 else 0
                    f.set(x, y, T("rust" if h01(a, c, 6 + q) > .82 else "iron", d + 1 + 1.3 * k + lit * (.3 + k) + 1.6 * (noise(x, y, 12, 7 + q) - .5)))
        return Paint(fn)
    for s in (-1, 1):
        for z0, n, lift in ((0, 61, 0), (59, 45, 1), (102, 58, 0)):
            block(p, s, (12, 48 + lift, z0), (18, 5, n), roll=-18, up=ore(0, z0 + 20 * s), front=ore(-.8), back=ore(-.8), clean=True)
    for z0, n, y in ((3, 57, 58), (56, 50, 59), (104, 53, 58)):
        p.box((25, 44, z0), (39, y, z0 + n), None, up=ore(.1, z0 + 50), side=ore(.8), solid=False).clean = True


def models():
    return [track(), loco(), wagon()]
