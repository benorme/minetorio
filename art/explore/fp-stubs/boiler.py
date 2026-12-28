"""Boiler: a locomotive-type portable boiler, set down on its hauling sledge.

A tall round-topped firebox at the west, the barrel, a black smokebox and its
chimney at the east. It is fired from the long side, so that boilers can stand
end to end: the water main runs into the firebox's water legs at the west and
out along the barrel at the east. Steam leaves the dome northward."""
import math
import fit
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import (T, add, bolts, box, fill, frame, h01, hseam, light, noise, planks, plate, run, shade, smudge, text, timber, vseam, wheel)
from shapes import bar, hcyl, lug, pipe, vcyl

painters.ERA["boiler"] = painters.EARLY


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
        for x in (1, 93):                                        # the south runner's shoes stand a pixel back from the clamps' faces
            s = z == 52
            b.box((x + (s and x == 1), 1, z), (x + 2 - (s and x == 93), 6, z + 8), fill("char", .6) + box(3, 2, 2, 2, "ink"))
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
    fl = fill("steel", -.8) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5)
    fit.half(b, "north", 48, 64, fit.metal("galv", .2, 4), 14, cover=fit.plate("galv", 0))
    b.box((44, 32, 3), (52, 40, 11), fill("char", .7) + bolts(y=1, pitch=5))
    b.box((41, 29, 1), (55, 43, 2), Paint(handwheel), only=("north", "south"), solid=False)
    # water main along the south side
    fit.half(b, "west", 48, 96)                                  # straight onto the firebox's water leg
    hcyl(b, "x", (12, 48), 6, 37, 88, lambda a: ("alu", -.4 if a % 19 else -1.8), n=8)
    fit.half(b, "east", 48, 96, fit.metal("alu", -.4, 5), 12, cover=fit.plate("alu", -.6))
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
    fit.off_the_deck(b, 2)                                       # the sledge lies on the ground
    return m


def models():
    return [boiler()]
