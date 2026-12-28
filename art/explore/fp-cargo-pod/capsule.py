"""Cargo pod: an uncrewed re-entry capsule, landed. A blunt charred shield, a
steep tiled cone, four crush legs folded out of their bays; on the flat nose a
berthing ring and, off to one side as on the real ones, the parachute can. The
hatch in the south face drops to make the steps.

Its place is a point, so the footprint is one tile and the pod overhangs it: 48
pixels square on the ground, 48 tall, centred on (16, 16)."""
import math
from kit import Model, anim
from kit.paint import Paint, emit, solid
import painters
from painters import NOTHING, T, add, bolts, box, brushed, fill, frame, h01, hseam, light, noise, shade, text
from shapes import bar, boom, cone, lamp, round_cap, sheet, vcyl

NAME = "cargo-pod"
painters.ERA[NAME] = painters.LATE                      # built in orbit: no rust, no mud; the scorching is drawn here
C = (16, 16)
R0, Y0, R1, Y1 = 21, 13, 13, 38                         # the tiled cone
LEAN = math.degrees(math.atan2(R0 - R1, Y1 - Y0))
RADIATOR = (3, 4, 5, 11, 12, 13)
HATCH = (9, 23, 16, 36)                                 # x0, x1 and heights up the slope from the hinge line


# ---- surfaces ----------------------------------------------------------------------
def foil(d=0, seed=0):
    """Thermal blanket: small crumpled facets, quilted every ten."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = noise(x + y * .5, y, 2.6, seed), noise(x - y, y * 1.3 + 40, 4, seed + 1)
                f.set(x, y, T("foil", d + 3.4 * (a - .5) + 1.6 * (b - .5) + (1.2 if a > .78 else 0)))
    return Paint(fn)


def soot(az):
    """How far up the cone the plasma licked, by bearing (0 to 16, 0 south): most at the north-west."""
    return 9 + 4 * math.cos((az - 10) / 16 * math.tau) + 8 * (noise(az * 5, 0, 3, 8) - .35)


def scorch(f, x, y, h, az):
    """Darken a texel h above the shield."""
    H = soot(az)
    k = (H - h) / max(H, 1) + .7 * (noise(az * 9, h * .22, 2.2, 11) - .5)
    if k <= 0 or not f.get(x, y):
        return
    if k > .62:
        f.set(x, y, T("char", -1.2 + 1.2 * noise(az * 6, h, 3, 12)))
    elif k > .3:
        f.set(x, y, T("dirt", -2.2 + 1.5 * (.62 - k) / .32))
    else:
        add(f, x, y, -3.4 * k - .5)


def gore(i):
    """One of sixteen: foil at the neck, bare panels, white tiles, soot from below."""
    def fn(f):
        L = f.h
        a = math.tau * i / 16
        for y in range(L):
            h = L - 1 - y
            r = R0 + (R1 - R0) * (h + .5) / L
            for x in range(f.w):
                q = x + .5 - f.w / 2
                edge = r * math.tan(math.pi / 16) - abs(q) < .8 and q > 0
                past = abs(q) > r * math.tan(math.pi / 16) - .35   # laps the next gore: a frame between black and white
                if 4 <= y < 13 and past and i in (2, 3, 5, 6, 10, 11, 13, 14):
                    f.set(x, y, T("stainless", -1.4))
                elif y < 4:
                    f.set(x, y, T("foil", 3 * (noise(i * 9 + x, y, 2.2, 3) - .5) + (-1.6 if y == 3 else 0)))
                elif y < 13 and i in RADIATOR:                  # finned panels, black, in a bright frame
                    f.set(x, y, T("stainless", -1.4) if y in (4, 12) else T("graphite", (0, 1.3)[y % 2] - 1.2 * edge))
                else:                                           # tiles, on a plain grid
                    joint = (y - 4) % 5 == 4 or edge or abs(q) < .6 and y > 8
                    f.set(x, y, T("white", 1.1 + .5 * (h01(i * 2 + (q > 0), (y - 4) // 5, 6) - .5) - .95 * joint))
                    if i in (3, 5, 11, 13) and y in (15, 16) and abs(q) < 2.6 and abs(q) > .6:
                        f.set(x, y, T("graphite", -1 + .8 * (y == 16)))     # thruster ports, in pairs
                scorch(f, x, y, h, i + q / (2 * r * math.tan(math.pi / 16)))
        # the hatch opening
        e, t = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))
        if i in (15, 0, 1):
            for y in range(L):
                h = L - y - .5
                r = R0 + (R1 - R0) * h / L
                for x in range(f.w):
                    X = 16 + e[0] * r + t[0] * (x + .5 - f.w / 2)
                    if HATCH[0] - .5 < X < HATCH[1] + .5 and h >= HATCH[2] - 13:
                        f.set(x, y, None)
    return Paint(fn)


def char(d=0, seed=0, along=True):
    """Ablated shield: charcoal with ash-grey streaks along the flow."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                s = noise(x * 2 + seed * 7, y * .3, 3, seed % 5)
                f.set(x, y, T("char", d - 1 + 2.2 * (s - .5) + (1.3 if s > .74 else 0)))
    return Paint(fn)


# ---- parts -------------------------------------------------------------------------
def polar(a, r, y):
    return 16 + r * math.sin(a), y, 16 + r * math.cos(a)


def leg(b, k):
    a = math.radians(45 + 90 * k)
    e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    x, z = (round(16 + 18 * s) for s in (math.copysign(1, e[0]), math.copysign(1, e[2])))
    b.box((x - 5, 0, z - 5), (x + 5, 2, z + 5), fill("alu", -.3), up=fill("alu", -.4) + frame("alu", .6, 1) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5))
    # the bay the leg folds into: a fairing proud of the cone
    s = math.radians(LEAN)
    u = (-e[0] * math.sin(s), math.cos(s), -e[2] * math.sin(s))
    n = (e[0] * math.cos(s), math.sin(s), e[2] * math.cos(s))
    mid = polar(a, 23.2 - 6 * math.sin(s), 14 + 6 * math.cos(s))

    def bay(f):
        fill("white", .9)(f)
        f.rect(2, 3, f.w - 4, f.h - 3, T("graphite", -.6))
        for y in range(f.h):
            for q in range(f.w):
                if q in (0, 1, f.w - 2, f.w - 1):
                    scorch(f, q, y, f.h - 1 - y, 2 + 4 * k + q / 8)
    cheek = fill("white", .2) + Paint(lambda f: [scorch(f, q, y, f.h - 1 - y, 2 + 4 * k) for y in range(f.h) for q in range(f.w)] and None)
    neg = lambda v: tuple(-c for c in v)                                 # noqa: E731
    sheet(b, [mid[j] - n[j] * .5 for j in range(3)], t, u, 8, 12, Paint(bay))
    for sg in (1, -1):
        ax = tuple(c * sg for c in t)
        sheet(b, [mid[j] - n[j] * 2.5 + ax[j] * 3.5 for j in range(3)], neg(tuple(c * sg for c in n)), u, 5, 12, cheek)
    sheet(b, [mid[j] - n[j] * 2.5 + u[j] * 5.5 for j in range(3)], t, neg(n), 8, 5, fill("white", 1.4))

    def strut(f):
        foil(.4, k)(f)
        f.rect(0, f.h - 7, f.w, 7, T("stainless", .8))
        for y in range(f.h - 7, f.h - 2, 2):
            f.rect(0, y, f.w, 1, T("stainless", -1.6))           # the crush cartridge, already concertinaed
    foot = (x + .01, 2, z + .01)
    boom(b, foot, polar(a, 19.4, 20), 4, 4, Paint(strut))
    b.boxes.remove(b.boxes[-4])                                 # the side against the shield, never seen
    for sg in (1, -1):
        bar(b, (x, 3, z), polar(a + sg * .42, 21.4, 14), fill("stainless", .2), 1, 2)


def hatchway(b):
    """Coaming, and the lit hold behind it."""
    x0, x1, h0, h1 = HATCH

    def front(f):
        brushed(.5)(f)
        for (i, j, c) in ((0, 0, 1), (f.w - 1, 0, -1)):
            for y in range(f.h):
                add(f, i, y, .5 * c)
        f.rect(2, 3, x1 - x0, h1 - h0, None)
        f.rect(7, 1, 4, 1, ("go", 0, 1))
        for i in (0, f.w - 1):
            f.rect(i, 9, 1, 9, T("safety", .6))                  # grab rails
        for y in range(f.h - 5, f.h):
            for x in range(f.w):
                scorch(f, x, y, f.h - 1 - y, x / 9)
    unit = brushed(.1) + Paint(lambda f: [text(c, 1, 2 + 6 * j, "ink")(f) for j, c in enumerate("2T")] and None)
    with b.rotated("x", -LEAN, (16, Y0, 16 + R0)):
        b.box((x0 - 2, 14, 33), (x1 + 2, 39, 39), unit, south=Paint(front), up=brushed(.4), only=("south", "east", "west", "up"), solid=False)
        reveal = fill("white", .6) + shade(0, 0, 6, 30, -.4)
        b.box((x0 - 1, h0, 32), (x0, h1, 39), None, east=reveal, solid=False)
        b.box((x1, h0, 32), (x1 + 1, h1, 39), None, west=reveal, solid=False)
        b.box((x0, h1, 32), (x1, h1 + 1, 39), None, down=fill("white", .4), solid=False)
    slant = lambda y: 38.9 - .319 * (y - 13.6)                          # noqa: E731

    def wall(f, flip):
        for j in range(f.h):
            y = 36 - j
            for i in range(f.w):
                z = 21 + (f.w - 1 - i if flip else i)
                if z + 1 > slant(y) - 2.5:
                    f.set(i, j, None)
                else:
                    f.set(i, j, T("white", .8 - (1.6 if (z - 21) % 6 == 5 or j % 7 == 6 else 0)))
    b.box((x0, 16, 21), (x0 + 1, 37, 39), None, east=Paint(lambda f: wall(f, True)), solid=False)
    b.box((x1 - 1, 16, 21), (x1, 37, 39), None, west=Paint(lambda f: wall(f, False)), solid=False)
    b.box((x0, 16, 21), (x1, 37, 22), None, south=fill("white", .4) + hseam(9, 15) + light(None, 4, 10, 2, "cold", 6), solid=False)
    b.box((x0, 15, 21), (x1, 16, 38), None, up=fill("graphite", 1.6) + Paint(lambda f: [add(f, x, y, -1) for y in range(f.h) for x in range(f.w) if y % 3 == 2] and None), solid=False)
    b.box((x0, 36, 21), (x1, 37, 32), None, down=fill("white", .4) + light(None, None, 10, 3, "cold", 6), solid=False)
    # two soft cargo bags, strapped
    def bag(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("cream", .6 + 1.6 * (noise(x, y, 4, 2) - .5) - (y == f.h - 1)))
        for x in (2, f.w - 4):
            f.rect(x, 0, 2, f.h, T("orange", .6))
    b.box((10, 16, 22), (22, 24, 32), Paint(bag), only=("south", "up"))
    b.box((11, 24, 22), (21, 30, 30), Paint(bag), only=("south", "up"))


def door(m):
    """The hatch, hinged at its foot: treads inside, a port outside."""
    x0, x1, h0, h1 = HATCH
    s, c = math.sin(math.radians(-LEAN)), math.cos(math.radians(LEAN))
    dy, dz = h0 - Y0, 39 - 37
    hinge = (16, round(Y0 + dy * c - dz * s, 2), round(37 + dy * s + dz * c, 2))
    p = m.part("hatch", anim=anim("swing", hinge, (1, 0, 0), "progress", scale=round(LEAN + 90 + 35)))

    def outside(f):
        fill("white", 1.2)(f)
        frame("stainless", .4, 1)(f)
        for y in range(2, 8):
            for x in range(4, 10):
                r = math.hypot(x - 6.5, y - 4.5)
                if r < 3.2:
                    f.set(x, y, T("stainless", -.6) if r > 2 else ("glass", 3 if y < 4 else 1))
        text("CP7", 2, 13, "ink")(f)
        f.rect(2, 10, 10, 1, T("graphite", 0)), f.rect(3, 10, 3, 1, T("steel", 1.8))     # the latch bar and its handle

    def inside(f):
        fill("alu", .3)(f)
        for y in range(f.h):
            f.set(0, y, T("safety", .4)), f.set(f.w - 1, y, T("safety", .4))
        for y in range(1, f.h - 1, 5):
            f.rect(1, y, f.w - 2, 3, T("graphite", 1.6)), f.rect(1, y, f.w - 2, 1, T("steel", 1)), f.rect(1, y + 3, f.w - 2, 1, T("alu", -1.4))
    with p.rotated("x", -LEAN, (16, Y0, 16 + R0)):
        p.box((x0, h0, 38), (x1, h1, 40), fill("stainless", .3), south=Paint(outside), north=Paint(inside))


def cargo_pod():
    m = Model(NAME, (1, 1), "none", overhang=True, res=32, contact=0, pose={"progress": 1})
    b = m.part("body")
    # unseen solids, so that neighbouring faces are shaded; the hold stays open
    for lo, hi in (((2, 6, 2), (30, 13, 30)), ((6, 14, 5), (26, 34, 20)), ((9, 38, 9), (23, 39, 23))):
        b.box(lo, hi, None)
    # shield: a shallow dish and its rim
    cone(b, C, 9, 22, 4, 9, lambda i: char(-.4, i))
    b.box((7, 4, 7), (25, 5, 25), None, down=round_cap(char(-.6, 3), 9.2), solid=False)
    cone(b, C, 22, 22, 9, 13, lambda i: char(.3, i) + shade(0, 0, 12, 1, 1.2) + (box(None, 1, 2, 1, "stainless", .5) if i % 2 else NOTHING))
    b.box((-7, 12, -7), (39, 13, 39), None, up=round_cap(char(.4, 5), 22.6), solid=False)
    cone(b, C, R0, R1, Y0, Y1, gore)
    # nose: a flange, the berthing ring, the parachute can
    cone(b, C, 14, 14, 37, 40, brushed(.3) + bolts(y=1, pitch=3, start=1))
    for turn in (0, 22.5, 45, -22.5):                            # its exact edge, under the drawn deck
        for lo, hi in (((13, 39, 2), (19, 40, 30)), ((2, 39, 13), (30, 40, 19))):
            b.box(lo, hi, None, up=fill("stainless", 1), solid=False, rot=("y", turn, (16, 39, 16))).raw = True
    b.box((2, 40, 2), (30, 41, 30), None, up=round_cap(fill("alu", -.6) + Paint(lambda f: [add(f, x, y, -1.3) for y in range(f.h) for x in range(f.w) if 11 < math.hypot(x - 13.5, y - 13.5) < 12] and None), 13), solid=False)

    def berth(f):
        fill("graphite", .3)(f)
        for y in range(14):
            for x in range(14):
                r = math.hypot(x - 6.5, y - 6.5)
                if r > 5.2:
                    f.set(x, y, T("stainless", 1.2))
                elif abs(x - 6.5) < 1 or abs(y - 6.5) < 1:
                    f.set(x, y, T("stainless", -.4))
                elif r > 4:
                    f.set(x, y, T("graphite", -1.4))
    vcyl(b, (16, 21), 7, 41, 44, brushed(.6), Paint(berth), n=8, rim=False)

    def can(f):
        fill("alu", .6)(f)
        for y in (0, 1, 8, 9):
            f.rect(0, y, f.w, 1, T("stainless", 1.2 - 1.6 * (y % 8)))
        f.rect(0, 3, f.w, 3, T("orange", .2))
        for y in range(f.h - 13, f.h):
            for x in range(f.w):
                scorch(f, x, y, f.h - 1 - y + 7, 4 + 8 * x / f.w)
        for x in range(0, f.w, 6):
            f.rect(x, 2, 1, f.h, T("alu", -.6))

    def pack(f):
        for y in range(14):
            for x in range(14):
                r = math.hypot(x - 6.5, y - 6.5)
                f.set(x, y, T("stainless", .9) if r > 5.6 else T("graphite", -1) if r > 4.8 else T("cream" if y % 6 in (4, 5) else "orange", (.5, -.4, -1.3)[y % 3] + .9 * (h01(x // 3, y, 3) - .5)))
        f.rect(6, 2, 2, 10, T("graphite", 1.5)), f.rect(6, 6, 2, 2, T("stainless", 1.5))    # one lacing, one pin
    vcyl(b, (16, 5), 7, 22, 47, Paint(can), Paint(pack), n=8, rim=False)
    hatchway(b)
    for k in range(4):
        leg(b, k)
    def plate(f):
        for y in range(8):
            for x in range(8):
                r = math.hypot(x - 3.5, y - 3.5)
                f.set(x, y, T("alu", 2) if 1.5 < r < 3 else T("graphite", .4 if r > 3 else -.6))
    for s, a in ((1, math.pi / 2), (-1, -math.pi / 2)):          # grapple fixtures, east and west
        n = (s * math.cos(math.radians(LEAN)), math.sin(math.radians(LEAN)), 0)
        u = (-s * math.sin(math.radians(LEAN)), math.cos(math.radians(LEAN)), 0)
        P = polar(a, 20.4, 18.6)
        sheet(b, P, (0, 0, -s), u, 8, 8, round_cap(Paint(plate), 4, 8))
        bar(b, P, [P[j] + n[j] * 4 for j in range(3)], fill("stainless", 1.6), 2)
    # recovery whip and strobe
    bar(b, (6, 41, 14), (3, 56, 13), fill("stainless", .6), 1)
    b.box((24, 41, 12), (27, 42, 15), fill("graphite", .5))
    lamp(m.part("strobe"), (25, 42, 13), (26, 44, 14), "amber", 0)
    door(m)
    return m


def models():
    return [cargo_pod()]
