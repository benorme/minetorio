"""Steam engine: an inverted vertical compound engine direct-coupled, through an
open flywheel, to an alternator. One shaft runs the length of the machine:
steam end, two cylinders, wheel, alternator. The steam main passes it by."""
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import (T, add, bolts, box, chequer, door, fill, frame, grate, h01, hseam, louvre, planks, plate, pocket, porcelain, recess, ribs, run,
                      shade, smudge, text, vseam)
from shapes import (bolt_heads, handrail, hcyl, ladder_at, lamp, lug, ring_, round_cap, skid, vcyl)

painters.ERA["steam-engine"] = painters.EARLY
CX, CY = 44, 46                                     # the shaft: x and y
MAIN = 88                                           # the steam main's x


def steam_main(b):
    lag = lambda a: ("alu", -1.8 if a % 16 == 0 else -.3)                       # noqa: E731
    fl = fill("steel", -.8) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5)
    for z, a0, a1, f0, inner in ((8, 0, 4, 0, "south"), (152, 156, 160, 158, "north")):
        hcyl(b, "z", (12, 48), 6, a0, a1, lag, n=8, under=False)
        b.box((40, 4, f0), (56, 20, f0 + 2), fl)
        for x in (48, MAIN):
            vcyl(b, (x, z), 7, 5, 19, fill("steel", -.8) + bolts(y=1, pitch=3) + bolts(y=11, pitch=3), fill("steel", -.4) + bolts(y=3, pitch=4), n=8, rim=False)
        hcyl(b, "x", (12, z), 6, 53, 85, lag, n=8, under=False)
    hcyl(b, "z", (12, MAIN), 6, 11, 149, lag, n=8, under=False)
    for z in (56, 96, 126):
        b.box((84, 5, z - 3), (92, 7, z + 3), fill("char", 0))
    # riser, stop valve, and over to the high-pressure chest
    vcyl(b, (MAIN, 28), 6, 17, 82, fill("alu", -.3) + hseam(14, 30, 46), n=8)
    vcyl(b, (MAIN, 28), 7, 78, 90, fill("steel", -.8) + bolts(y=1, pitch=3), fill("steel", -.4) + bolts(y=3, pitch=4), n=8, rim=False)
    hcyl(b, "x", (84, 28), 6, 66, 84, lag, n=8)
    b.box((81, 46, 21), (94, 58, 35), fill("iron", .5) + bolts(y=1, pitch=5, d=1.6) + bolts(y=-3, pitch=5, d=1.6))


def wheel(m):
    z0, z1, R = 76, 88, 40
    w = m.part("wheel", anim=anim("spin", (CX, CY, 82), (0, 0, 1), "work", scale=360))
    r = R - 9
    tread = Paint(lambda f: [f.set(x, y, T("steel", .1) if 2 <= (y if f.h == z1 - z0 else x) < 10 else T("iron", .8)) for y in range(f.h) for x in range(f.w)] and None)
    inn = fill("iron", -.7)
    for n, a in enumerate((0, 22.5, 45, -22.5)):    # sixteen rim segments, mitred
        for d, lo, hi, out, in_ in (("n", (-8, r), (8, R), "up", "down"), ("s", (-8, -R), (8, -r), "down", "up"),
                                    ("e", (r, -8), (R, 8), "east", "west"), ("w", (-R, -8), (-r, 8), "west", "east")):
            q = w.box((CX + lo[0], CY + lo[1], z0), (CX + hi[0], CY + hi[1], z1), None, solid=False, rot=("z", a, (CX, CY, z0)),
                      **{out: tread, in_: inn, "south": gore(d, n == 0 and d in "ew"), "north": gore({"e": "w", "w": "e"}.get(d, d), n == 0 and d in "ew")})
            q.facet = "lrtb"
    for a in (0, 60, 120):
        s = fill("iron", .3) + box(2, 0, 2, 64, "iron", 1.1)
        w.box((CX - 3, CY - r - 1, z0 + 2), (CX + 3, CY + r + 1, z1 - 2), s, only=("north", "south", "east", "west"), solid=False, rot=("z", a, (CX, CY, z0)))
    hcyl(w, "z", (CY, CX), 12, z0 - 1, z1 + 1, lambda a: ("iron", .5), (None, fill("iron", .6) + bolts(y=4, pitch=5)), n=8)


def gore(d, joint):
    """One segment of the rim's face, cut to its mitre; `joint` is where the
    wheel comes apart in halves for moving."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                out, along = {"n": (f.h - 1 - y, x), "s": (y, x), "e": (x, y), "w": (f.w - 1 - x, y)}[d]
                e = abs(along - 7.5)
                if e > (31 + out + .5) * .1989 + .3:
                    f.set(x, y, None)
                else:
                    f.set(x, y, T("iron", .5 + (.8 if out == 8 else -.7 if out == 0 else 0) + (-2.4 if joint and e < 1 else 1.7 if joint and e in (3.5, 4.5) and out in (3, 6) else 0)))
    return Paint(fn)


def face(b, d, r, z, paint):
    """A flat end on the shaft line, one quad."""
    b.box((CX - r, CY - r, z), (CX + r, CY + r, z + 1), None, solid=False, **{d: round_cap(paint, r)}).facet = "lrtb"


def cylinder(b, z, r, y1):
    k = fill("kiosk", .2)
    side = k + hseam(5, y1 - 64 - 6) + bolts(y=2, pitch=4) + box(0, 15, 300, 2, "steel", -.6) + run(r * 6, 6, 16) + run(r * 3, 6, 12)
    vcyl(b, (CX, z), r, 64, y1, side)
    vcyl(b, (CX, z), r + 2, y1, y1 + 4, fill("iron", .5) + bolts(y=1, pitch=3, d=1.8), fill("kiosk", .5) + Paint(lambda f: ring_bolts(f, r)))
    b.box((CX - r - 2, y1, z - r - 2), (CX + r + 2, y1 + 1, z + r + 2), None, down=round_cap(fill("iron", -1), r + 2.2), solid=False).raw = True
    b.box((CX - 4, y1 + 4, z - 4), (CX + 4, y1 + 8, z + 4), fill("iron", .4), up=fill("steel", -.3))


def ring_bolts(f, r):
    import math
    n, R = 12, f.w / 2 - 3
    for k in range(n):
        a = math.tau * (k + .5) / n
        x, y = int(f.w / 2 + R * math.cos(a)), int(f.h / 2 + R * math.sin(a))
        add(f, x, y, 2), add(f, x, y + 1, -1)


def engine():
    m = Model("steam-engine", (3, 5), "none", res=32, contact=0, pose={"work": .05})
    b = m.part("body")
    k, iron = fill("kiosk", .1), fill("iron", 0)
    for z in (4, 24, 52, 94, 124, 148):
        b.box((1, 0, z), (95, 5, z + 8), planks(-.7), east=planks(-.2, "v"), west=planks(-.2, "v"))
    # two skids with the wheel pit between them, bolted together by side girders
    for z0, z1 in ((16, 74), (90, 144)):
        skid(b, (12, z0), (76, z1), 5, 8, "char", up=fill("char", .2) + chequer() + frame("kiosk", .3, 3) + smudge(32, 26, 26, 24, -1.2, "oil"),
             ns=pocket(10, -21, y=2, h=4, c="kiosk"), ew=pocket(10, -21, y=2, h=4, c="kiosk"))
    for x in (12, 70):
        b.box((x, 5, 74), (x + 6, 13, 90), k + bolts(y=1, pitch=4) + bolts(y=5, pitch=4), only=("up", "east", "west"))
    steam_main(b)
    # crankcase: enclosed, a door to each crank
    case = k + bolts(y=1, pitch=5) + vseam(25)
    b.box((22, 13, 18), (66, 17, 72), fill("iron", .2) + bolts(y=1, pitch=6, d=1.6))
    b.box((26, 17, 19), (62, 40, 71), case,
          east=case + door(5, 4, 17, 16) + door(30, 4, 17, 16) + smudge(26, 26, 20, 8, -1.3, "oil"),
          west=case + door(5, 4, 17, 16) + door(30, 4, 17, 16),
          north=case + text("E1", 4, 5) + text("14T", 4, 13) + plate(24, 6), up=fill("iron", .1) + smudge(18, 26, 16, 24, -1.5, "oil"))
    # open standards, so that the rods are seen at work
    for z in (19, 41, 65):
        for x in (26, 56):
            b.box((x, 40, z), (x + 6, 60, z + 6), k + shade(0, 0, 1, 16, .6))
    b.box((24, 60, 16), (64, 64, 72), k + bolts(y=1, pitch=4, d=1.5), up=fill("kiosk", .2))
    cylinder(b, 27, 10, 86), cylinder(b, 56, 15, 98)
    # valve chests on the steam side
    ch = fill("iron", .4) + bolts(y=1, pitch=4, d=1.6) + bolts(y=-3, pitch=4, d=1.6)
    b.box((52, 66, 21), (66, 90, 35), ch, up=fill("iron", .6) + bolts(y=2, pitch=4) + bolts(y=-4, pitch=4))
    b.box((56, 66, 46), (68, 92, 64), ch + recess(4, 6, 10, 13), up=fill("iron", .6) + bolts(y=2, pitch=4) + bolts(y=-4, pitch=4))
    b.box((58, 70, 35), (64, 78, 46), fill("alu", -.6))                           # receiver between them
    # gallery on the driver's side, ladder at its end
    b.box((6, 58, 18), (24, 60, 72), fill("char", .3) + bolts(y=0, pitch=6), up=fill("char", .5) + grate())
    handrail(b, (6, 60, 18), (7, 76, 72))
    b.box((7, 60, 18), (24, 76, 19), painters.rail(), only=("north", "south"), solid=False)
    for z in (20, 66):
        b.box((8, 13, z), (11, 58, z + 3), fill("char", .6))
    ladder_at(b, (13, 13, 72), (22, 74, 73))
    b.box((14, 30, 30), (17, 50, 50), iron, west=iron + Paint(gauges), up=fill("iron", .8))
    b.box((14, 13, 38), (17, 30, 42), iron)
    # main bearings each side of the wheel
    for z0, z1 in ((71, 75), (89, 94)):
        b.box((32, 13, z0), (56, 40, z1), k + ribs(8, 2, .6)), b.box((35, 40, z0), (53, 56, z1), fill("iron", .4) + bolts(y=2, pitch=4, d=1.6), up=fill("iron", .8))
    # alternator
    for x in (16, 60):
        b.box((x, 13, 97), (x + 12, 30, 129), k + ribs(8, 2, .6) + bolts(y=-3, pitch=4))
    fin = lambda a: ("kiosk", .9 if a in (0, 1, 34, 35) else (.7, .3, -1.9, -.4)[a % 4])      # noqa: E731
    end = fill("kiosk", .3) + bolts(y=6, pitch=6) + bolts(y=-8, pitch=6)
    hcyl(b, "z", (CY, CX), 25, 95, 131, fin, (None, end), n=16)
    face(b, "north", 25, 95, end)
    slot = fill("iron", .3) + louvre(8, 6, 24, 9) + louvre(8, 25, 24, 9)
    hcyl(b, "z", (CY, CX), 20, 131, 136, lambda a: ("iron", .3), (None, None), n=16)
    face(b, "south", 20, 135, slot)
    hcyl(b, "z", (CY, CX), 7, 136, 143, lambda a: ("copper", .3 if a % 3 else -2), (None, fill("iron", .5) + bolts(y=5, pitch=5)), n=8)
    b.box((40, 13, 137), (48, 40, 142), iron)
    b.box((28, 69, 103), (60, 80, 123), fill("kiosk", .3), east=fill("kiosk", .3) + louvre(3, 4, 14, 6), south=fill("kiosk", .3) + box(4, 3, 5, 5, "safety", 1) + box(6, 4, 1, 3, "ink"), up=fill("kiosk", .4) + frame("kiosk", .5, 1))
    for x in (34, 44, 54):
        b.box((x - 2, 80, 111), (x + 2, 91, 115), porcelain(), up=fill("copper", .3))
    for z in (98, 126):
        lug(b, CX, 70, z, "x", "kiosk", 1.6)
    lamp(b, (14, 55, 36), (18, 58, 44))
    # the two rods work in opposite step, once to each turn of the wheel
    for i, z in enumerate((27, 56)):
        r = m.part("rod%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(8, -8)[i], offset=(-4, 4)[i], wave="tri"))
        r.box((CX - 2, 38, z - 2), (CX + 2, 66, z + 2), fill("steel", 1.4), only=("north", "south", "east", "west"))
        r.box((CX - 7, 49, z - 4), (CX + 7, 54, z + 4), fill("steel", 0) + bolts(y=1, pitch=4))
    wheel(m)
    hw = m.part("valve")
    hw.box((95, 46, 22), (96, 58, 34), Paint(handwheel), only=("east", "west"), solid=False)
    for q in b.boxes:                               # nobody sees the undersides that rest on the skid or the timbers
        if q.lo[1] in (5, 13) and q.paint:
            q.paint = {d: v for d, v in q.paint.items() if d != "down"}
    return m


def gauges(f):
    for cx, cy in ((5, 5), (14, 5), (5, 14), (14, 14)):
        for y in range(-3, 4):
            for x in range(-3, 4):
                if x * x + y * y < 11:
                    f.set(cx + x, cy + y, T("stencil", 0) if x * x + y * y < 6 else T("steel", 0))
        f.set(cx, cy, T("ink")), f.set(cx + 1, cy - 1, T("ink"))


def handwheel(f):
    for y in range(f.h):
        for x in range(f.w):
            a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
            r = (a * a + c * c) ** .5
            f.set(x, y, ("valve", 2 if r > 5 else 1) if 4 < r < 6.2 or (r <= 4 and min(abs(a), abs(c)) < 1) else None)


def models():
    return [engine()]
