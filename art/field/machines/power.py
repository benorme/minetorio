"""Power: olive plant that burns, turns, or stores."""
import math
import painters
from kit import anim, Model
from kit.paint import emit, Face, Paint
from painters import (
    add, bolts, box, chequer, door, fill, frame, grate, h01, hseam, light, louvre, noise, planks, plate, pocket, porcelain, recess, ribs, run,
    shade, smudge, T, text, vseam, wheel)
from shapes import bar, handrail, hcyl, ladder_at, lamp, lug, pipe, round_cap, sheet, skid, vcyl


# ==== boiler ==== from fp-boiler/boiler.py
# Boiler: a locomotive-type portable boiler, set down on its hauling sledge.
#
# A tall round-topped firebox at the west, the barrel, a black smokebox and its
# chimney at the east. It is fired from the long side, so that boilers can stand
# end to end: the water main runs into the firebox's water legs at the west and
# out along the barrel at the east. Steam leaves the dome northward.


def fire(f):
    """A coal fire seen through the hole: white at the grate, red under the arch."""
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, f.w - 1 - x) / f.w
            k = .6 + 3.4 * y / f.h + 2.2 * (noise(x, y, 4, 8) - .5) + min(0, (e - .2) * 5)
            f.set(x, y, ("fire", max(0, min(4, round(k))), 1))
    for x in range(f.w):                                         # the bed: lumps of coal burning from below
        for y in range(f.h - 2 - round(4 * noise(x, 1, 5, 2)), f.h):
            if h01(x // 2, y // 2, 13) > .45:
                f.set(x, y, T("oil", 0) if h01(x // 2, y // 2, 13) > .7 else ("fire", 1, 1))


def coal(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("rubber", 2.6 * (h01(x // 2, y // 2, 4) - .4)))


def staybolts(x0, y0, x1, y1, pitch=4):
    """The grid of stay heads that marks a locomotive firebox."""
    def fn(f):
        for y in range(y0, min(f.h, y1), pitch):
            for x in range(x0, min(f.w, x1), pitch):
                add(f, x, y, 1.1), add(f, x, y + 1, -.8)
    return Paint(fn)


def dial(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .2 else T("steel", -.8) if r > c - 1 else T("stencil", 0))
    for i in range(2):
        f.set(int(c) + i, int(c) - i, T("ink"))


def handwheel(f):
    """Thin rim, four spokes, daylight between them."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            on = c - 1.7 < r <= c + .2 or r < c and min(abs(x + .5 - c), abs(y + .5 - c)) < 1
            f.set(x, y, T("char", .8) if r < 2 else T("valve", .4 if y < c else -.4) if on else None)


def boiler():
    m = Model("boiler", (3, 2), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    ol = lambda d=.1: fill("kiosk", d)                           # noqa: E731
    CY, CZ = 36, 32
    # sledge: two timber runners shod with steel, three bearers, hauling eyes
    for z in (4, 52):
        b.box((3, 1, z), (93, 6, z + 8), planks(-1.1), up=planks(-.6))
        b.box((1, 0, z + 1), (95, 1, z + 7), fill("steel", -1.4))
        for x in (1, 93):
            b.box((x, 1, z), (x + 2, 6, z + 8), fill("char", .6) + box(3, 2, 2, 2, "ink"))
    for x in (8, 44, 78):
        b.box((x, 2, 12), (x + 10, 6, 52), planks(-1), up=planks(-.6))
    # firebox: flat water legs under a round crown
    leg = ol() + bolts(y=-3, pitch=4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4)
    south = leg + staybolts(5, 3, 30, 24) + shade(5, 0, 24, 26, -.8) + box(7, 23, 20, 4, "ink") + light(8, 24, 18, 2, "fire", 1) + light(12, 24, 9, 1, "fire", 2) + Paint(lambda f: [f.rect(x, 23, 1, 4, T("iron", -.5)) for x in range(10, 27, 4)] and None)
    b.box((2, 8, 7), (37, CY, 57), leg, south=south, north=leg + staybolts(5, 3, 30, 14) + text("B1", 5, 17) + text("9 T", 18, 17) + run(12, 3, 12),
          east=leg, west=leg + staybolts(5, 3, 46, 24), up=None)
    crown = lambda a: ("kiosk", 1.0 if a in (1, 30) else -1.0 if a in (3, 28) else .15)          # noqa: E731
    back = ol(.1) + bolts(y=3, pitch=4, start=18) + staybolts(9, 8, 42, 24)
    hcyl(b, "x", (CY, CZ), 25, 4, 36, crown, (back, back), n=16)
    b.box((6, 6, 10), (34, 8, 54), fill("char", -.6))
    # firehole: a cast ring proud of the plate, doors slid open, a charging shelf below
    m.part("fire").box((13, 18, 57), (27, 32, 58), Paint(fire), only=("south",), solid=False)
    ir = fill("iron", .5)
    b.box((10, 32, 57), (30, 36, 61), ir + bolts(y=1, pitch=4), down=fill("iron", -1))
    for x in (10, 27):
        b.box((x, 17, 57), (x + 3, 32, 61), ir + bolts(x=1, pitch=5))
    for x in (3, 31):
        b.box((x, 18, 57), (x + 6, 32, 59), fill("iron", .9) + frame("iron", .3, 1) + box(2 if x > 9 else 3, 6, 1, 4, "steel", .8))
    b.box((10, 14, 57), (30, 17, 64), ir + bolts(y=1, pitch=5), up=ir + box(1, 0, 18, 6, "ink") + Paint(lambda f: [f.set(x, y, T("rubber", 2.6 * (h01(x // 2, y // 2, 4) - .3))) for x in range(1, 19) for y in range(0, 6)] and None))
    b.box((14, 17, 58), (26, 19, 62), Paint(coal))
    # barrel, lagged and banded
    hcyl(b, "x", (CY, CZ), 20, 36, 74, lambda a: ("steel", -1) if a in (2, 3, 19, 20, 35, 36) else ("kiosk", -1.1 if a in (4, 21, 37) else .25), n=16)
    # smokebox, chimney with its folding joint, stays
    sb = lambda a: ("char", .9 if a in (0, 1, 17) else -.9 if a == 2 else -.1)                    # noqa: E731
    dr = fill("char", .1) + bolts(y=2, pitch=4, start=14)
    hcyl(b, "x", (CY, CZ), 20, 74, 92, sb, (None, dr), n=16)
    b.box((92, 24, 20), (94, 48, 44), Paint(lambda f: [f.set(x, y, T("iron", 1.2 if r > 10.8 else .3)) for x in range(f.w) for y in range(f.h) for r in [math.hypot(x - 11.5, y - 11.5)] if r < 12.2] and None), only=("east",), solid=False)
    b.box((94, 32, 28), (95, 40, 36), wheel("steel", 1, 1, 4, 0), only=("east",), solid=False)
    b.box((77, 6, 21), (90, 19, 41), fill("char", 0) + bolts(y=-3, pitch=4))
    vcyl(b, (83, CZ), 10, 53, 60, fill("char", .3) + bolts(y=5, pitch=4), fill("char", .4))
    st = fill("iron", .5) + hseam(18) + smudge(24, 0, 60, 16, -2.4) + run(10, 6, 24) + run(31, 14, 18) + run(44, 3, 26)
    vcyl(b, (83, CZ), 7, 60, 107, st, n=8)
    vcyl(b, (83, CZ), 9, 68, 71, fill("char", .8) + bolts(y=1, pitch=3), fill("char", .7), n=8, down=("char", -1))
    b.box((73, 67, 29), (76, 73, 35), fill("steel", -.8))
    vcyl(b, (83, CZ), 9, 105, 108, fill("char", .6), fill("char", .4) + smudge(9, 9, 10, 10, -2) + Paint(lambda f: [f.set(x, y, T("oil", -2)) for x in range(18) for y in range(18) if math.hypot(x - 8.5, y - 8.5) < 5.6] and None), n=8, down=("char", -1))
    for z0, z1 in ((27, 9), (37, 55)):
        bar(b, (89, 86, z0), (92, 7, z1), fill("steel", -.9), 2, 1)
    # dome and the steam main, down to the north port
    vcyl(b, (48, CZ), 10, 53, 66, ol(.2) + bolts(y=10, pitch=4), ol(.4) + bolts(y=2, pitch=4, start=6), n=16)
    vcyl(b, (48, CZ), 7, 66, 70, ol(.3), ol(.7), n=8)
    pipe(b, [(48, 61, 25), (48, 61, 7), (48, 12, 7)], 7, "galv", .2)
    for y in (24, 46):
        b.box((43, y, 2), (53, y + 2, 12), fill("char", .6))
    hcyl(b, "z", (12, 48), 6, 2, 11, lambda a: ("galv", .2), n=8)
    fl = fill("steel", -.8) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5)
    b.box((40, 4, 0), (56, 20, 2), fl)
    b.box((44, 32, 3), (52, 40, 11), fill("char", .7) + bolts(y=1, pitch=5))
    b.box((41, 29, 1), (55, 43, 2), Paint(handwheel), only=("north", "south"), solid=False)
    # water main along the south side
    hcyl(b, "x", (12, 48), 6, 0, 4, lambda a: ("alu", -.4), n=8)
    hcyl(b, "x", (12, 48), 6, 37, 95, lambda a: ("alu", -.4 if a % 19 else -1.8), n=8)
    for x in (0, 94):
        b.box((x, 4, 40), (x + 2, 20, 56), fl)
    b.box((37, 4, 40), (39, 20, 56), fl)
    b.box((66, 5, 41), (68, 19, 55), fill("char", .6))
    # feed pump: steam cylinder over water cylinder, the rod showing between
    vcyl(b, (62, 57), 5, 6, 21, fill("char", .4) + bolts(y=1, pitch=3) + bolts(y=12, pitch=3), fill("char", .7), n=8)
    vcyl(b, (62, 57), 5, 33, 47, ol(.4) + bolts(y=1, pitch=3) + bolts(y=11, pitch=3), fill("char", .8), n=8)
    for x in (58, 65):
        b.box((x, 21, 56), (x + 1, 33, 58), fill("steel", -.5))
    b.box((57, 37, 49), (67, 43, 53), fill("char", .3))
    pipe(b, [(62, 47, 57), (62, 52, 57), (62, 52, 42)], 3, "char", 1.1)
    pipe(b, [(66, 16, 57), (71, 16, 57), (71, 32, 57), (71, 32, 51)], 3, "alu", -.4)
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, wave="tri"))
    r.box((61, 18, 56), (63, 36, 58), fill("steel", 1.2)), r.box((59, 25, 55), (65, 27, 59), fill("steel", 0))
    # what the fireman reads: pressure on the crown, water level on the barrel
    b.box((16, 42, 55), (24, 50, 58), fill("char", .3), south=None, up=fill("char", .6))
    b.box((16, 42, 58), (24, 50, 59), Paint(dial), only=("south",), solid=False)
    b.box((41, 28, 50), (45, 46, 54), fill("char", .5), south=fill("char", .5) + box(1, 3, 2, 12, "glass", 1.5) + box(1, 9, 2, 6, "glass", 0))
    # lever safety valve
    b.box((14, 60, 27), (26, 64, 37), fill("char", .5) + bolts(y=1, pitch=4), up=fill("char", .7))
    b.box((17, 64, 29), (23, 71, 35), fill("steel", -.9) + hseam(3) + box(0, 0, 6, 1, "copper", 0), up=fill("copper", -.4))
    b.box((11, 64, 31), (13, 75, 33), fill("steel", -.6)), b.box((11, 60, 30), (14, 64, 34), fill("char", .4))
    b.box((10, 72, 31), (39, 74, 33), fill("steel", -.7)), b.box((19, 71, 31), (21, 72, 33), fill("steel", 0))
    b.box((33, 68, 29), (38, 76, 35), fill("iron", .8), up=fill("iron", 1))
    lug(b, 7, 61, CZ - 1, "z", "char", 1.4, 8), lug(b, 68, 56, CZ - 1, "z", "char", 1.4, 8)
    for q in b.boxes:                                            # the vessel's own shoulder is not a corner: no dirt band there
        if getattr(q, "facet", None) == "tb" and q.rot and q.hi[0] - q.lo[0] < 40:
            q.plain = True
    return m


# ==== steam-engine ==== from fp-steam-engine/engine.py
# Steam engine: an inverted vertical compound engine direct-coupled, through an
# open flywheel, to an alternator. One shaft runs the length of the machine:
# steam end, two cylinders, wheel, alternator. The steam main passes it by.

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


def wheel_engine(m):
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
    wheel_engine(m)
    hw = m.part("valve")
    hw.box((95, 46, 22), (96, 58, 34), Paint(handwheel_engine), only=("east", "west"), solid=False)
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


def handwheel_engine(f):
    for y in range(f.h):
        for x in range(f.w):
            a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
            r = (a * a + c * c) ** .5
            f.set(x, y, ("valve", 2 if r > 5 else 1) if 4 < r < 6.2 or (r <= 4 and min(abs(a), abs(c)) < 1) else None)


# ==== steam-turbine ==== from fp-steam-turbine/turbine.py
# Steam turbine: a skid-mounted condensing turbo-generator. The steam engine's
# order, two generations on: steam end north, one shaft, generator south. The
# steam main runs straight through the skid under the shaft, so sets stand end to
# end and share it; twin leads rise from it to the valve chest on the hot end.
#
# Everything round is laid from flat gores with straight edges, mitred at bends.

CX_TURBINE, CY_TURBINE = 48, 48                                     # the shaft: x and y
MY = 12                                             # the main's height, as the pipe's
UP, EAST, SOUTH = (0, 1, 0), (1, 0, 0), (0, 0, 1)
UPPER = range(-4, 5)
# the casing's outline: (z, radius), hot end to exhaust
CASE = [(27, 15), (43, 15), (56, 17.6), (69, 23), (80, 27.65), (95, 27.65), (99, 22.6)]
LIP = 5                                             # how far the joint flange stands out


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _x(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _mix(*kv):
    return tuple(sum(k * v[i] for k, v in kv) for i in range(3))


# ---- round work ----------------------------------------------------------------------
def gore_turbine(b, C, a, top, lat, phi, r0, r1, L, n, tone, half=None, grow=0):
    """One flat of a barrel or cone about the axis `a`, middle at C. phi runs
    from `top` toward `lat`. `tone(along, s)`: along from the low end, s round
    from the top. `half(l)` cuts the ends to a mitre at radial distance l."""
    k = math.tan(math.pi / n)
    phi += .004                                     # off the exact diagonal, where which way a face looks is a toss-up
    e, tp = _mix((math.cos(phi), top), (math.sin(phi), lat)), _mix((-math.sin(phi), top), (math.cos(phi), lat))
    H = math.hypot(L, r1 - r0)
    u = _mix(((r1 - r0) / H, e), (L / H, a))
    t = tp if _dot(_x(tp, u), e) > 0 else _mix((-1, tp))
    sg = 1 if t is tp else -1
    nn = _x(t, u)
    w, h, rm = math.ceil(2 * max(r0, r1) * k + .2), max(1, round(H + (1 if r0 != r1 else grow))), (r0 + r1) / 2

    def fn(f):
        for j in range(f.h):
            al = (f.h / 2 - j - .5)
            for i in range(f.w):
                q = sg * (i + .5 - f.w / 2)
                if abs(q) > (rm + al / H * (r1 - r0)) * k + (.6 if r0 == r1 else .8) or half and abs(al) > half(rm * math.cos(phi) - q * math.sin(phi)) + .8:
                    continue
                f.set(i, j, T(*tone(al + L / 2, phi * rm + q)))
    x = sheet(b, _mix((1, C), (rm, e), (-.5, nn)), t, u, w, h, Paint(fn))
    x.clean, x.plain = True, False
    return x


def lathe(b, z0, r0, z1, r1, tone, n=16, keep=None, y=CY_TURBINE, x=CX_TURBINE, grow=0):
    """A barrel or cone along z. `tone(z, s)`. `grow` 1 laps it half a pixel over
    the flat ends it meets, so that no daylight shows in the joint."""
    for k in keep if keep is not None else range(n):
        gore_turbine(b, (x, y, (z0 + z1) / 2), SOUTH, UP, EAST, math.tau * k / n, r0, r1, z1 - z0, n, lambda a, s: tone(z0 + a, s), grow=grow)


def column(b, x, z, y0, y1, r, tone, n=8, keep=None, top=EAST):
    """A barrel standing up."""
    lat = _x(top, UP)
    for k in keep if keep is not None else range(n):
        gore_turbine(b, (x, (y0 + y1) / 2, z), UP, top, lat, math.tau * k / n, r, r, y1 - y0, n, lambda a, s: tone(y0 + a, s))


def bend(b, x, y, z, sg, R, r, tone, segs=2, n=8):
    """From rising at (x, y) round to running inward, toward the shaft."""
    step = math.pi / 2 / segs
    for i in range(segs):
        th = (i + .5) * step
        out = (sg * math.cos(th), math.sin(th), 0)
        a = (-sg * math.sin(th), math.cos(th), 0)
        rad = R * math.cos(step / 2)
        C = (x - sg * R + out[0] * rad, y + out[1] * rad, z)
        for k in range(n):
            phi = math.tau * k / n
            half = lambda l: (rad + l) * math.tan(step / 2)                      # noqa: E731
            q = max(1, math.ceil(2 * half(r * math.cos(phi) + r * .42 * abs(math.sin(phi)))))
            gore_turbine(b, C, a, out, SOUTH, phi, r, r, q, n, lambda al, s, i=i, q=q: tone(9 * i + al - q / 2, s), half)


def disc(b, face, z, r, paint, n=16, y=CY_TURBINE, y0=None, slack=-.2):
    """A flat round end, one quad, cut off below y0. `slack` keeps it inside its barrel."""
    lo = y - r if y0 is None else y0

    def fn(f):
        f.px = round_cap(paint, r + slack, n)(Face(2 * r, 2 * r, pal=f.pal)).px[:f.h]
    q = b.box((CX_TURBINE - r, lo, z), (CX_TURBINE + r, y + r, z + 1), None, solid=False, **{face: Paint(fn)})
    q.facet, q.clean = "lrtb", True
    return q


def rim(b, face, z, r, tone, keep=None, n=16, depth=5, y=CY_TURBINE):
    """The straight-edged border of a flat end: a plate to each facet, so that
    no cut corner shows. The drawn disc sits a pixel in front."""
    w = 2 * r * math.tan(math.pi / n)
    for k in keep if keep is not None else range(n):
        phi = math.tau * k / n
        e = (math.sin(phi), math.cos(phi), 0)
        nn = (0, 0, 1 if face == "south" else -1)
        t = _x(e, nn)
        C = _mix((1, (CX_TURBINE, y, z)), (r + .25 - depth / 2, e), (-.5, nn))
        q = sheet(b, C, t, e, math.ceil(w), depth, fill(*tone))
        q.clean, q.raw = True, True


# ---- surfaces ------------------------------------------------------------------------
def olive(z, s):
    """The lid: quiet paint, a double-bolted joint between hot casing and exhaust."""
    d = .45
    if 78 <= z < 79:
        d -= 1.4
    elif 79 <= z < 80:
        d += .6
    elif int(z) in (76, 82) and int(s) % 4 == 1:
        d += 1.4
    return "kiosk", d


def cladding(z, s):
    """Bright sheet over the lagging, strapped and lapped: the hot end."""
    q = int(z - 27) % 8
    d = .1 - (1.3 if q == 0 else 0) + (.5 if q == 1 else 0)
    if q == 1 and int(s) % 6 == 2:
        d += .8
    return "stainless", d


def lead(a, s):
    q = int(math.floor(a)) % 7
    return "stainless", .1 - (1.3 if q == 0 else 0) + (.4 if q == 1 else 0)


def pipe_wall(z, s):
    turn = (s - 2 * z + 12) % 64                    # the same spiral weld as the pipe
    return "alu", .3 + (1.0 if turn < 2 else -1.1 if turn < 4 else 0)


def clamp(b, z0, open_, inner):
    """The pipe's own clamp, so that a line and a set couple like two pipes."""
    lathe(b, z0, 12, z0 + 3, 12, lambda z, s: ("char", 1.1), n=12, keep=range(-4, 5), y=MY)

    def disc_(r, m, d=0):
        return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r] and None)
    z = z0 if open_ == "north" else z0 + 2
    disc(b, open_, z, 12, fill("char", .6) + disc_(10, "rubber") + disc_(8.6, "ink"), 12, MY, 3, .25)
    disc(b, inner, z0 + 1, 12, fill("char", .8), 12, MY, 3, .25)
    split = fill("char", 1.8) + box(2, 0, 2, 3, "ink") + box(1, 1, 4, 1, "steel", 1.4)
    b.box((CX_TURBINE - 3, MY + 11, z0), (CX_TURBINE + 3, MY + 14, z0 + 3), fill("char", 1.4), up=split, only=("up", "east", "west", inner), solid=False, rot=("z", -50, (CX_TURBINE, MY, z0))).facet = "lrtb"


# ---- the horizontal joint -------------------------------------------------------------
def joint(b):
    """A flange down each side at shaft height, following the casing, its nuts
    standing on it."""
    for sg in (1, -1):
        pts = [(z, r + LIP) for z, r in CASE]
        dirs = []
        for (z0, r0), (z1, r1) in zip(pts, pts[1:]):
            L = math.hypot(z1 - z0, r1 - r0)
            dirs.append(((r1 - r0) / L, (z1 - z0) / L, L))
        for i, ((z0, r0), (z1, r1)) in enumerate(zip(pts, pts[1:])):
            dr, dz, L = dirs[i]
            d = (sg * dr, 0, dz)                    # along, hot end to exhaust
            o = (sg * dz, 0, -dr)                   # outward
            turn = [0, 0]                           # half the bend at each end
            if i:
                turn[0] = (math.atan2(dr, dz) - math.atan2(dirs[i - 1][0], dirs[i - 1][1])) / 2
            if i < len(dirs) - 1:
                turn[1] = (math.atan2(dirs[i + 1][0], dirs[i + 1][1]) - math.atan2(dr, dz)) / 2
            mid = (CX_TURBINE + sg * (r0 + r1) / 2, 0, (z0 + z1) / 2)
            nut = max(1, round(L / 5))
            W, h = 8, math.ceil(L) + 2

            def flat(paint, y, down=False, d=d, o=o, L=L, turn=turn):
                C = _mix((1, mid), (-W / 2, o), (1, (0, y + (.5 if down else -.5), 0)))
                n = (0, -1, 0) if down else UP
                t = _x(d, n)
                way = 1 if _dot(t, o) > 0 else -1

                def fn(f):
                    for j in range(f.h):
                        al = f.h / 2 - j - .5       # along d from the middle
                        for k in range(f.w):
                            q = f.w / 2 - way * (k + .5 - f.w / 2)     # in from the edge
                            if al < -L / 2 - q * math.tan(turn[0]) - .55 or al > L / 2 + q * math.tan(-turn[1]) + .55:
                                continue
                            v = paint(al + L / 2, q)
                            if v:
                                f.set(k, j, T(*v))
                x = sheet(b, C, t, d, W, h, Paint(fn))
                x.clean = True

            def on(a):                              # is there a nut at this place along?
                p = (a / L * nut) % 1 * L / nut
                return abs(p - L / nut / 2) < 1
            flat(lambda a, q: ("stainless", (.3 if q < 1 else -.5) - (1.5 if q > 4.6 else 0)), CY_TURBINE + 2)
            flat(lambda a, q: ("stainless", -1.5), CY_TURBINE - 2, True)
            flat(lambda a, q: ("steel", 1.1) if on(a) and 1 < q < 3 else None, CY_TURBINE + 5)
            t = _x(UP, o)
            edge = sheet(b, _mix((1, mid), (-.5, o), (1, (0, CY_TURBINE, 0))), t, UP, max(1, round(L + .4)), 4, Paint(lambda f: [f.set(x, y, T("stainless", (.6, -.9, .1, -.4)[y])) for y in range(f.h) for x in range(f.w)] and None))
            edge.clean = True
            way = 1 if _dot(t, d) > 0 else -1

            def nuts(f):
                for x in range(f.w):
                    if on(L / 2 + way * (x + .5 - f.w / 2)):
                        for y in range(f.h):
                            f.set(x, y, T("steel", .8 - .9 * (y == f.h - 1)))
            sheet(b, _mix((1, mid), (-1.5, o), (1, (0, CY_TURBINE + 3.5, 0))), t, UP, max(1, round(L)), 3, Paint(nuts)).clean = True
        for z, r0, face in ((CASE[0][0], CASE[0][1], "north"), (CASE[-1][0] - 1, CASE[-1][1], "south")):
            x0, x1 = sorted((CX_TURBINE + sg * int(r0 - 2), CX_TURBINE + sg * round(r0 + LIP)))
            b.box((x0, CY_TURBINE - 2, z), (x1, CY_TURBINE + 2, z + 1), fill("stainless", -.2), only=(face,), solid=False).facet = "lrtb"


# ---- the machine ---------------------------------------------------------------------
def web(f):
    fill("graphite", .5)(f)
    for x in range(f.w):
        add(f, x, 0, 1.2), add(f, x, 1, -1), add(f, x, f.h - 1, .5)


def base(b):
    """Two box girders either side of the main, floated on six screw jacks."""
    deck = fill("graphite", 1) + chequer() + frame("kiosk", .2, 2)
    for x0, x1, out, sg in ((12, 35, "west", -1), (61, 84, "east", 1)):
        side = Paint(web) + pocket(24, 48, 90, 114, y=3, h=4, c="kiosk")
        b.box((x0, 3, 8), (x1, 14, 152), Paint(web), only=("up", "north", "south", "east", "west"), up=deck, **{out: side})
        for z in (13, 76, 139):
            j0, j1 = sorted((84 * (sg > 0) + 12 * (sg < 0), 84 * (sg > 0) + 12 * (sg < 0) + sg * 8))
            b.box((j0, 5, z), (j1, 12, z + 8), fill("kiosk", .2), up=fill("kiosk", .5) + box(None, None, 4, 4, "steel", .8), only=("up", "north", "south", out))
            b.box((j0, 0, z), (j1, 5, z + 8), Paint(foot), only=("north", "south", out))
    lathe(b, 2, 10, 77, 10, pipe_wall, keep=range(-5, 6), y=MY)
    lathe(b, 140, 10, 158, 10, pipe_wall, keep=range(-5, 6), y=MY)
    clamp(b, 0, "north", "south"), clamp(b, 157, "south", "north")
    b.box((35, 0, 77), (61, 14, 140), fill("ink"), only=("north", "south"))


def foot(f):
    """A jack's thread over its pad: cut round, so the ground shows beside it."""
    for y in range(f.h):
        for x in range(f.w):
            if y >= f.h - 2:
                f.set(x, y, T("char", .8 if y == f.h - 2 else 0))
            elif 2 <= x < f.w - 2:
                f.set(x, y, T("steel", (.9, -.9)[y % 2]))
            else:
                f.set(x, y, None)


def portal(b, z0, z1, top, side=None):
    """A cross-beam on two posts, clear over the main."""
    s = fill("graphite", .8)
    b.box((24, 24, z0), (72, 30, z1), Paint(web), up=fill("graphite", 1.2) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6))
    for x in (24, 64):
        b.box((x, 14, z0 + 1), (x + 8, 24, z1 - 1), s, only=("north", "south", "east", "west"))
    b.box((CX_TURBINE - 10, 30, z0 + 1), (CX_TURBINE + 10, top, z1 - 1), s, up=fill("graphite", 1), north=side or s)


def turbine():
    m = Model("steam-turbine", (3, 5), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    base(b)
    # --- hot end
    portal(b, 10, 20, 50, fill("graphite", .8) + frame("graphite", 1.6, 1) + emit(box(4, 4, 12, 3, "cold", 0)) + emit(box(4, 4, 8, 3, "cold", 3)) + bolts(y=11, pitch=5, start=3))
    b.box((CX_TURBINE - 8, 50, 11), (CX_TURBINE + 8, 55, 19), fill("kiosk", .3), up=fill("kiosk", .6) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4))
    lathe(b, 18, 8, 24, 8, lambda z, s: ("steel", -.6), n=8)
    lathe(b, 23, 10, 27, 15, cladding)
    disc(b, "north", 23, 10, fill("stainless", -1.6))
    full, up = range(16), UPPER                     # the exhaust's lower half is square, below
    case = [(cladding, full), (olive, full), (olive, full), (olive, full), (olive, up), (olive, up)]
    for (z0, r0), (z1, r1), (tone, keep) in zip(CASE, CASE[1:], case):
        lathe(b, z0, r0, z1, r1, tone, keep=keep)
        q = int(min(r0, r1) * .66)
        b.box((CX_TURBINE - q, CY_TURBINE - q, z0), (CX_TURBINE + q, CY_TURBINE + q, z1), None)
    rim(b, "south", 98, 22.6, ("kiosk", .2), UPPER)
    end = fill("kiosk", .2) + round_bolts(20, 18) + round_ring(12, "steel", -.6) + round_ring(9, "graphite", 1)
    disc(b, "south", 98, 22, end, y0=CY_TURBINE)
    joint(b)
    # exhaust: the lower half goes down square to the condenser in the skid
    h = fill("kiosk", .15) + vseam(3, -4) + bolts(y=2, pitch=5)
    b.box((CX_TURBINE - 28, 14, 77), (CX_TURBINE + 28, CY_TURBINE - 2, 99), h, only=("north", "south", "east", "west"), east=h + Paint(manhole) + text("T2", 7, 5), west=h + Paint(manhole))
    b.box((CX_TURBINE - 32, 14, 74), (CX_TURBINE + 32, 18, 102), fill("graphite", 1) + bolts(y=1, pitch=5), up=fill("graphite", 1.3) + bolts(y=1, pitch=5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5))
    column(b, CX_TURBINE, 88, 74, 78, 9, lambda y, s: ("char", 1 + (.6 if y > 77 else 0)))
    b.box((CX_TURBINE - 9, 77, 79), (CX_TURBINE + 9, 78, 97), None, solid=False, up=round_cap(Paint(rupture), 9.2, 8)).facet = "lrtb"
    # twin leads from the main to the valve chest
    LZ = 33
    for sg in (1, -1):
        x = CX_TURBINE + sg * 27
        column(b, x, LZ, 14, 57, 5, lead, top=(sg, 0, 0))
        column(b, x, LZ, 14, 17, 7.24, lambda y, s: ("graphite", 1.5 if y > 16 else .8), top=(sg, 0, 0))
        b.box((x - 7, 16, LZ - 7), (x + 7, 17, LZ + 7), None, solid=False, up=round_cap(fill("graphite", 1.4) + round_bolts(8, 5.8), 7.3, 8)).facet = "lrtb"
        bend(b, x, 57, LZ, sg, 8, 5, lead)
        s0, s1 = sorted((CX_TURBINE + sg * 9, x - sg * 8))
        for i in range(8):
            gore_turbine(b, ((s0 + s1) / 2, 65, LZ), EAST, UP, SOUTH, math.tau * i / 8, 5, 5, s1 - s0, 8, lead)
    ch = fill("graphite", 1.4) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5)
    b.box((CX_TURBINE - 9, 58, 25), (CX_TURBINE + 9, 72, 41), ch, up=fill("graphite", 1.7) + frame("graphite", 2, 1))
    for z in (27, 34):
        b.box((CX_TURBINE - 4, 72, z), (CX_TURBINE + 4, 81, z + 5), fill("kiosk", .5) + hseam(3), up=fill("steel", .2), only=("up", "north", "south", "east", "west"))
    generator(b)
    for q in b.boxes:                               # undersides that rest on the deck or are sunk in a casing
        if q.paint and q.lo[1] in (14, 50, 58, 64) and not q.rot:
            q.paint = {d: v for d, v in q.paint.items() if d != "down"}
    # lubricating-oil set on the west deck: tank, twin filters, a lit sight glass
    t = fill("kiosk", .2)
    b.box((13, 14, 46), (24, 27, 68), t, west=t + bolts(y=1, pitch=5) + frame("kiosk", .3, 1) + box(15, 3, 4, 8, "ink") + emit(box(16, 5, 2, 5, "amber")) + louvre(3, 4, 9, 6), only=("up", "north", "south", "west"), up=fill("graphite", 1.4) + bolts(y=1, pitch=4))
    for z in (49, 58):
        b.box((15, 27, z), (21, 36, z + 6), fill("stainless", -.3) + hseam(2), up=fill("steel", .4) + box(None, None, 2, 2, "ink"), only=("up", "north", "south", "west", "east"))
    for z in (62, 84):
        lug(b, CX_TURBINE - 14, 69 if z == 84 else 63, z, "x", "stainless", 0), lug(b, CX_TURBINE + 14, 69 if z == 84 else 63, z, "x", "stainless", 0)
    # --- what turns
    s = m.part("shaft", anim=anim("spin", (CX_TURBINE, CY_TURBINE, 105), (0, 0, 1), "work", scale=720))
    lathe(s, 98, 4, 113, 4, lambda z, q: ("steel", 1.2), n=6)
    lathe(s, 101, 10, 109, 10, lambda z, q: ("ink", 0) if 4 <= z - 101 < 5 else ("stencil", 1) if abs(q) < 3 else ("steel", .5 + (.8 if int(z) in (102, 107) and int(q) % 5 == 2 else 0)), n=12)
    hub = fill("steel", .1) + round_bolts(6, 7) + box(9, 0, 3, 5, "stencil", 1)
    disc(s, "north", 101, 10, hub, 12), disc(s, "south", 108, 10, hub, 12)
    f = m.part("fan", anim=anim("spin", (CX_TURBINE, CY_TURBINE, 150), (0, 0, 1), "work", scale=720))
    f.box((CX_TURBINE - 8, CY_TURBINE - 8, 150), (CX_TURBINE + 8, CY_TURBINE + 8, 151), None, south=Paint(blades), solid=False).facet = "lrtb"
    return m


def generator(b):
    # coupling: a bearing pedestal and an open cage
    z0, z1, R = 112, 140, 22.6
    b.box((CX_TURBINE - 12, 14, 101), (CX_TURBINE + 12, 34, 111), fill("graphite", .8), up=fill("graphite", 1.2), only=("up", "east", "west"))
    for i in UPPER:
        wire(b, i, 14, 99, z0)
    # stator: a smooth loaf on straight walls
    I = 22                                          # half the wall-to-wall width, whole pixels
    skin = lambda z, s: ("kiosk", .45 + (-1.4 if int(z) in (119, 132) else .5 if int(z) in (120, 133) else 0))      # noqa: E731
    lathe(b, z0, R, z1, R, skin, keep=UPPER, grow=1)
    b.box((CX_TURBINE - I + 3, 14, z0 + 1), (CX_TURBINE + I - 3, CY_TURBINE + I - 6, z1 - 1), None)
    n = z1 - z0
    lit = emit(Paint(lambda f: f.rect(3, 8, f.w - 6, 2, ("cold", 6))))
    wall = fill("kiosk", .3) + vseam(7, 20) + hseam(6) + lit + louvre(9, 24, 10, 9)
    b.box((CX_TURBINE - I - 1, 14, z0), (CX_TURBINE + I + 1, CY_TURBINE + 4, z1), wall, only=("east", "west"), west=wall + text("T2", 9, 13) + text("62T", 9, -7))
    end = fill("kiosk", .2) + round_bolts(18, 19)

    def loaf(f):
        g = round_cap(end, I)(Face(f.w, f.w, pal=f.pal)).px
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, g[y + 1][x] if y < I - 4 else T("kiosk", .2 + (1.3 if x in (3, f.w - 4) and y % 5 == 0 else 0)))
    for face, z in (("north", z0), ("south", z1 - 1)):
        rim(b, face, z + (face == "south"), R, ("kiosk", .2), UPPER)
        b.box((CX_TURBINE - I - 1, 14, z), (CX_TURBINE + I + 1, CY_TURBINE + I, z + 1), None, solid=False, **{face: Paint(loaf)}).facet = "lrtb"
    k = fill("kiosk", .4)
    b.box((CX_TURBINE - 15, 64, 117), (CX_TURBINE + 15, 75, 135), k + hseam(2), east=k + louvre(3, 4, 10, 3), west=k + louvre(3, 4, 10, 3), up=fill("kiosk", .5) + frame("kiosk", .7, 1))
    for x in (38, 48, 58):
        b.box((x - 2, 75, 124), (x + 2, 83, 128), porcelain(), up=fill("copper", .3), only=("up", "north", "south", "east", "west"))
    # exciter
    portal(b, 141, 151, 40)
    lathe(b, z1 - 1, 10.06, 152, 10.06, lambda z, s: ("graphite", 1.4 + (.8 if int(z) in (141, 150) else -1.4 if int(z) in (143, 145, 147) else 0)), keep=range(-6, 7), grow=1)
    rim(b, "south", 152, 10.06, ("graphite", 2.2), depth=2)
    disc(b, "south", 149, 10, fill("ink"))
    disc(b, "south", 151, 9, Paint(grille))
    # local panel, facing whoever stands on the east side
    p = fill("graphite", 1.1)
    b.box((75, 14, 113), (84, 44, 135), p, only=("up", "north", "south", "east", "west"), east=p + Paint(panel), up=fill("graphite", 1.5))
    b.box((75, 44, 112), (87, 46, 136), fill("kiosk", .5), up=fill("kiosk", .6))


def wire(b, i, r, z0, z1):
    def tone(a, s):
        return "safety", .3
    phi = math.tau * i / 16
    x = gore_turbine(b, (CX_TURBINE, CY_TURBINE, (z0 + z1) / 2), SOUTH, UP, EAST, phi, r, r, z1 - z0, 16, tone)
    old = x.paint["south"]

    def cut(f):
        old(f)
        for y in range(f.h):
            for q in range(f.w):
                if not (y % 4 == 1 or y in (0, f.h - 1) or q in (0, f.w - 1) and i % 2 == 0):
                    f.set(q, y, None)
    x.paint["south"] = Paint(cut)


def round_bolts(n, R):
    def fn(f):
        for k in range(n):
            a = math.tau * (k + .5) / n
            x, y = int(f.w / 2 + R * math.cos(a)), int(f.h / 2 + R * math.sin(a))
            add(f, x, y, 1.6), add(f, x, y + 1, -.8)
    return Paint(fn)


def round_ring(r, m, d):
    return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r] and None)


def rupture(f):
    """The exhaust's relief diaphragm: a bolted ring round a thin scored disc."""
    fill("char", 1.2)(f), round_bolts(10, 7.3)(f), round_ring(5.6, "stainless", 0)(f)
    for i in range(f.w):
        for x, y in ((i, i), (i, f.h - 1 - i)):
            if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 5:
                add(f, x, y, -1)


def manhole(f):
    cx, cy = f.w / 2, f.h / 2 + 3
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - cx, y + .5 - cy)
            if r < 7.6:
                f.set(x, y, T("graphite", 1.6 if r > 5 else 1))
    for k in range(10):
        a = math.tau * k / 10
        f.set(int(cx + 6.2 * math.cos(a)), int(cy + 6.2 * math.sin(a)), T("steel", 1))


def grille(f):
    """A guard over the exciter's fan: a plain cross."""
    for y in range(f.h):
        for x in range(f.w):
            a, c = abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)
            f.set(x, y, T("graphite", 2.4) if min(a, c) < 1 and math.hypot(a, c) > 2.5 else None)


def blades(f):
    """Five broad blades on a hub, one of them marked."""
    for y in range(f.h):
        for x in range(f.w):
            a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
            r, q = math.hypot(a, c), (math.atan2(c, a) / math.tau * 5 + 5) % 5
            if r < 2.3:
                f.set(x, y, T("steel", 1))
            else:
                f.set(x, y, (T("stencil", 1) if q < 1 and r > 5.6 else T("steel", -.6 if q % 1 < .4 else -1.6)) if r < 8 and q % 1 < .62 else None)


def panel(f):
    """A lit trend, three meters, a row of lamps, a locker below."""
    f.rect(2, 2, 18, 10, T("ink"))
    f.rect(3, 3, 16, 8, ("cold", 2, 1))
    for x in range(1, 15):
        f.set(3 + x, 8 - (0, 0, 1, 2, 4, 4, 3, 3, 4, 4, 4, 3, 3, 4)[x - 1], ("cold", 6, 1))
    f.rect(4, 9, 9, 1, ("cold", 4, 1))
    for x, at in ((3, 1), (9, 2), (15, 3)):         # edgewise meters, each needle in its own place
        f.rect(x, 13, 5, 5, T("stencil", 1))
        f.rect(x, 17, 5, 1, T("steel", -1))
        f.rect(x + at, 14, 1, 3, T("ink"))
    for i, t in enumerate((("go", 0, 1), ("go", 0, 1), ("amber", 0, 1), ("cold", 4, 1))):
        f.set(4 + 4 * i, 20, t), f.set(5 + 4 * i, 20, t)
    door(2, 23, 18, 6)(f)


# ==== solar-panel ==== from fp-solar-panel/tracker.py
# Solar panel: a single-axis tracker. Eight framed modules on one torque tube
# that runs north to south through every tile, held by ballasted skids. The table
# rolls from east to west with the day.

SEEN = ("up", "north", "south", "east", "west")               # nobody sees under these
AXIS = 36                                                        # height of the torque tube's centre
MODULE = 24                                                      # 22 of module and a 2 gap: four to a tile, even across the joint
TURN = 35                                                        # the table stops this far over, morning and evening


def modules(outer):
    """Four modules, 2.6 by 1.4 m: a bright frame, ten by five cells. `outer` is
    the side away from the tube, where rain leaves the dust."""
    def fn(f):
        for y in range(f.h):
            n, v = divmod(y, MODULE)
            for x in range(f.w):
                if v >= 22:
                    f.set(x, y, None)                            # the gap, right through
                    continue
                o = x if outer == "west" else f.w - 1 - x        # 0 at the outer edge
                if v in (0, 21) or x in (0, f.w - 1):
                    f.set(x, y, T("alu", 1.2 if v == 0 or o == 0 else .5))
                    continue
                cx, cy = (x - 1) % 4, (v - 1) % 4
                k = .36 * (h01((x - 1) // 4 + (50 if outer == "west" else 0), (v - 1) // 4 + 7 * n, 3) - .5) + .3 * (h01(n, outer == "west", 9) - .5)
                if cx == 3 and cy == 3:
                    k += 2.1                                     # the bare corner between four cells
                elif cx == 3 or cy == 3:
                    k += .95
                if x == f.w // 2:
                    k += .8                                      # the half-cut joint
                f.set(x, y, T("cell", k))
                if o < 3 and h01(o, y, 4) > .25 + .3 * o:        # a thin line of dust against the frame
                    f.set(x, y, T("dirt", -1.2 - .4 * o))
    return Paint(fn)


def backs(f):
    """Pale backsheet, frame returns, a junction box and its lead to the tube."""
    for y in range(f.h):
        v = y % MODULE
        for x in range(f.w):
            if v >= 22:
                f.set(x, y, None)
            else:
                e = v in (0, 1, 20, 21) or x in (0, 1, f.w - 2, f.w - 1)
                f.set(x, y, T("alu", -.2) if e else T("radome", -.4))
    for n in range(4):
        y = n * MODULE
        f.rect(f.w // 2 - 3, y + 4, 6, 3, T("rubber", 0))
        f.rect(4, y + 5, f.w - 8, 1, T("rubber", 0))


def panel_solar():
    m = Model("solar-panel", (3, 3), "none", res=32, contact=0, pose={"progress": .2})
    b = m.part("body")
    olive, char = fill("kiosk", .3), fill("char", 0)
    # cable trunks on the ground, meeting the next tile's on all four sides
    trunk = fill("char", -.3) + shade(0, 0, 96, 1, .8)
    for lo, hi in (((0, 0, 46), (96, 3, 50)), ((46, 0, 0), (50, 2, 96))):
        b.box(lo, hi, trunk, up=fill("char", .3) + Paint(lambda f: [add(f, i, j, -1.5) for j in range(f.h) for i in range(f.w) if max(i, j) % 32 == 16] and None))
    for z in (16, 80):
        skid(b, (12, z - 4), (84, z + 4), 0, 5, "kiosk", up=fill("kiosk", .5) + bolts(y=1, pitch=6), ns=pocket(24, -35, y=1, h=2), d=.1)
        for x in (14, 66):                                       # ballast, cast in a yard and set down here
            c = fill("concrete", -.2)
            b.box((x, 5, z - 7), (x + 16, 14, z + 7), c, north=c + text("1T", 4, 2, "ink", .5), south=c + text("1T", 4, 2, "ink", .5),
                  up=fill("concrete", .3) + box(4, 5, 8, 4, "concrete", -2.4) + box(4, 6, 8, 1, "steel", -.4), only=SEEN)
        b.box((45, 5, z - 3), (51, 30, z + 3), fill("galv", -.4) + shade(2, 0, 2, 25, -1.2) + bolts(y=22, pitch=3, start=1))
        b.box((42, 28, z - 4), (54, 33, z + 4), olive + bolts(y=1, pitch=3, start=1), only=SEEN)
    # the drive's cabinet: combiner box below, slewing gear on top
    side = olive + louvre(2, 4, 8, 6)
    front = olive + door(2, 2, 14, 20) + light(5, 5, 2, 1, "go", 0) + box(9, 5, 4, 3, "safety", 1) + plate(6, 11, 6, 3)
    b.box((39, 3, 42), (57, 27, 54), olive, north=front, south=front, east=side, west=side, up=fill("kiosk", .6))
    b.box((42, 27, 43), (54, 31, 53), char + hseam(1), only=SEEN[1:])

    t = m.part("table", anim=anim("swing", (48, AXIS, 48), (0, 0, 1), "progress", scale=2 * TURN, offset=-TURN))
    tube = fill("kiosk", .3) + bolts(x=1, pitch=24, start=0) + bolts(x=4, pitch=24, start=0)
    t.box((45, AXIS - 3, 0), (51, AXIS + 3, 96), fill("kiosk", .1), up=tube)
    t.box((43, AXIS - 5, 45), (53, AXIS + 5, 51), char + bolts(y=1, pitch=3, start=1))
    for n in range(4):
        z = n * MODULE + 11
        t.box((8, AXIS + 3, z), (88, AXIS + 5, z + 3), fill("galv", -.6))
    for x, o in ((4, "west"), (50, "east")):
        q = t.box((x, AXIS + 5, 1), (x + 42, AXIS + 7, 95), fill("alu", .4), up=modules(o), down=Paint(backs),
                  east=Paint(lambda f: [f.set(i, j, None if i % MODULE >= 22 else T("alu", .4)) for j in range(f.h) for i in range(f.w)] and None),
                  west=Paint(lambda f: [f.set(i, j, None if i % MODULE >= 22 else T("alu", .4)) for j in range(f.h) for i in range(f.w)] and None))
        q.clean = q.plain = True
    return m


# ==== accumulator, accumulator-full, accumulator-draining ==== from fp-accumulator/accumulator.py
# Accumulator: a tray-mounted station battery. Two steel trays of tall black cells,
# their copper links running on to the next unit on all four sides, and between them a
# breaker cabinet carrying a hydrometer: the lit float stands as high as the charge.

STATES = {"accumulator": ("cold", 4, .6),            # charging: blue, the float climbing
          "accumulator-full": ("go", 0, 1),          # full: green, at the top
          "accumulator-draining": ("amber", 0, .3)}  # draining: amber, sinking
CELLS = [(3, 16), (18, 31), (33, 46), (48, 61)]
TOP = 42


def jar(f):
    """Ebonite cell: moulded ribs, a filling line, a paler lid flange."""
    fill("graphite", .9)(f)
    for y in range(f.h):
        for x in range(f.w):
            if y > 6 and x % 4 == 1:
                add(f, x, y, .8)
            if y > 6 and x % 4 == 2:
                add(f, x, y, -.7)
    f.rect(0, 0, f.w, 3, T("char", .8))
    f.rect(0, 3, f.w, 1, T("ink"))


def lid(f):
    fill("char", .3)(f)
    frame("char", 1.2, 1)(f)


def vent(f):
    """Screw-in vent cap: round, slotted for a key."""
    fill("radome", .2)(f)
    for x in (0, f.w - 1):
        for y in (0, f.h - 1):
            f.set(x, y, T("char", -.5))
    f.rect(f.w // 2, 1, 1, f.h - 2, T("ink"))


def float_(mat, tone):
    """The lit float, graduated like a hydrometer stem."""
    return Paint(lambda f: [f.set(x, y, ("ink", 0) if y % 4 == 3 else (mat, tone - (mat == "cold" and x in (0, f.w - 1)), 1)) for y in range(f.h) for x in range(f.w)] and None)


def gauge(mat, tone, n):
    """The same reading for whoever looks down: one, two or three lit bars in the roof."""
    def fn(f):
        f.rect(2, 2, 12, 8, T("ink"))
        for i in range(3):
            f.rect(3 + 4 * i, 3, 2 + (i < 3), 6, (mat, tone, 1) if i < n else T("graphite", 1.5))
    return Paint(fn)


def cage(f):
    """Sight-glass guard: corner posts and two hoops, open between."""
    for y in range(f.h):
        for x in range(f.w):
            on = x < 2 or x >= f.w - 2 or y in (0, f.h - 1) or y == f.h // 2
            f.set(x, y, T("kiosk", 1.4 if x in (0, f.w - 1) else .4) if on else None)


def build(name):
    mat, tone, level = STATES[name]
    m = Model(name, (2, 2), "none", res=32, contact=0, pose={"progress": level})
    b = m.part("body")
    k = fill("kiosk", .3)
    fp = pocket(10, -21, y=2, h=3, c="kiosk")
    skid(b, (1, 1), (63, 63), 0, 7, "char", up=fill("char", .1) + chequer() + frame("kiosk", .6, 2), ns=fp, ew=fp)
    copper = fill("copper", -.3) + Paint(lambda f: [add(f, x, 0, .7) for x in range(f.w)] and None)
    strap = fill("copper", -.4)
    for r in (0, 1):
        z = lambda a, c: (a, c) if r == 0 else (64 - c, 64 - a)          # noqa: E731  the south rank mirrors the north
        z0, z1 = z(2, 27)
        side = k + ribs(15, 2, .6, start=14) + bolts(y=2, pitch=5) + hseam(4)
        long = side + text("48V" if r else "21T", 18, 9) + run(20, 4, 9) + run(47, 4, 7)
        b.box((2, 7, z0), (62, 27, z1), side, north=long, south=long, up=fill("kiosk", .7))
        z0, z1 = z(3, 26)
        for x0, x1 in CELLS:
            b.box((x0, 27, z0), (x1, TOP, z1), Paint(jar), up=Paint(lid))
            c0, c1 = z(12, 17)
            b.box((x0 + 4, TOP, c0), (x1 - 4, TOP + 3, c1), fill("radome", -.8), up=Paint(vent)).clean = True
        y0, y1 = TOP, TOP + 3
        o0, o1 = z(5, 9)
        i0, i1 = z(20, 24)
        for x0, x1 in ((0, 11), (23, 41), (53, 64)):
            b.box((x0, y0, o0), (x1, y1, o1), copper, up=strap + bolts(y=1, pitch=max(3, x1 - x0 - 5), d=2))
        for x0, x1 in ((8, 26), (38, 56)):
            b.box((x0, y0, i0), (x1, y1, i1), copper, up=strap + bolts(y=1, pitch=13, d=2))
        s0, s1 = z(0, 5)
        b.box((30, y0, s0), (34, y1, s1), copper, up=strap)
    # the breaker cabinet, standing out of the cells
    d = k + door(2, 6, 8, 34, handle=False) + box(4, 16, 4, 9, "ink") + box(5, 17, 2, 4, "valve", 1) + box(4, 28, 4, 4, "safety", .8)
    n = k + bolts(y=1, pitch=4) + box(3, 4, 8, 6, "ink") + box(5, 5, 2, 4, "valve", 1) + box(13, 4, 5, 5, "safety", 1) + box(15, 5, 1, 3, "ink")
    b.box((22, 7, 27), (42, 55, 37), k, east=d, west=d, north=n, south=n, up=fill("kiosk", .5) + bolts(y=1, pitch=4))
    b.box((26, 55, 27), (38, 69, 37), Paint(cage), only=("north", "south", "east", "west"), solid=False)
    b.box((24, 69, 26), (40, 71, 38), k, up=fill("kiosk", .7) + gauge(mat, tone, round(level * 3)))
    c = m.part("float", anim=anim("slide", (32, 55, 32), (0, 1, 0), "progress", scale=12))
    c.box((29, 43, 29), (35, 56, 35), float_(mat, tone), only=("north", "south", "east", "west", "up"))
    for x in (7, 55):
        lug(b, x, 7, 32, "z", "kiosk", 1.6, s=12)
    return m


MODELS = {
    "boiler": boiler,
    "steam-engine": engine,
    "steam-turbine": turbine,
    "solar-panel": panel_solar,
    "accumulator": lambda: build("accumulator"),
    "accumulator-full": lambda: build("accumulator-full"),
    "accumulator-draining": lambda: build("accumulator-draining"),
}
