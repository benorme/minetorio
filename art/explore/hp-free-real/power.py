"""Power: a creosoted pole with a crossarm, and an oil transformer in its
gravel bay under a take-off gantry."""
from kit.paint import Paint, hash_
from painters import (T, bars, boltline, boltrow, disc, fins, flat, gauge, ibeam, lamp, lattice, louvre, panel, plate, porcelain, px, seam, spangle, stiff, text, timber, tone, warning, weld)
from parts import drum, machine, pipe


def pole():
    m = machine("small-electric-pole", (1, 1))
    b = m.part("body")
    b.box((11, 0, 11), (21, 2, 21), flat("concrete", -.8))
    b.box((13, 2, 13), (19, 96, 19), timber(), south=timber() + px(1, 52, "alu", 0, 4, 5) + px(2, 54, "ink", 0, 2, 1) + bars(1, 1, 60, 2, 6), up=timber(-1))
    b.box((2, 82, 11), (30, 86, 13), timber(.3)), b.box((12, 81, 10), (20, 87, 11), spangle(-1), only=("north", "up", "down"))
    for s in (1, -1):
        with b.rotated("z", 38 * s, (16, 70, 12)):
            b.box((15, 70, 11), (17, 84, 12), spangle(-1)).nochip = True
    for x in (3, 14, 25):
        z0, y = (10, 86) if x != 14 else (14, 96)
        b.box((x, y, z0), (x + 4, y + 8, z0 + 4), porcelain(), up=flat("copper", -.4))
    for i, y in enumerate((34, 48, 62)):
        b.box((19 if i % 2 else 10, y, 15), (22 if i % 2 else 13, y + 1, 16), flat("steel", -1.4), only=("south", "up")).nochip = True
    return m


def substation():
    m = machine("substation", (2, 2))
    b = m.part("body")
    grn, dark = flat("kiosk"), flat("charcoal")
    gravel = Paint(lambda f: [f.set(x, y, T("stone", (hash_(x, y, 4) % 5 - 1.5) * .55)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((0, 0, 0), (64, 4, 64), flat("concrete", -.4), up=flat("concrete"))
    b.box((4, 4, 4), (60, 5, 60), gravel, only=("up",))
    b.box((14, 4, 18), (50, 9, 22), dark), b.box((14, 4, 38), (50, 9, 42), dark)
    front = grn + stiff((9, 23), 2) + plate(13, 8, 7, 5) + warning(26, 7) + text("T1", 12, 16)
    b.box((15, 9, 16), (49, 42, 44), grn, south=front, north=grn + stiff((9, 23), 2), up=grn)
    b.box((13, 42, 14), (51, 45, 46), flat("kiosk", .4), side=flat("kiosk", .3) + boltline(1, 4, 1), up=flat("kiosk", .2) + seam(xs=(19,), d=-.8))
    for x0, x1 in ((4, 13), (51, 60)):                                                                 # radiator banks, headers top and bottom
        for z in range(17, 43, 5):
            b.box((x0, 12, z), (x1, 38, z + 2), flat("kiosk", -.2), only=("north", "south", "east", "west", "up"))
        a = (13, 15) if x0 < 20 else (49, 51)
        for y in (13, 34):
            b.box((a[0], y, 18), (a[1], y + 3, 42), flat("kiosk", -.6))
    drum(b, (18, 55, 20), 5, 28, grn, axis="x", sides=8, cap=grn + px(4, 3, "glass", 2, 2, 5))              # conservator
    for x in (22, 40):
        b.box((x, 45, 18), (x + 2, 50, 22), dark)
    for x in (20, 32, 44):                                                                             # HV bushings, raked stack of sheds
        drum(b, (x, 45, 36), 3, 3, flat("steel", -1), sides=8, cap=flat("steel", -1))
        drum(b, (x, 48, 36), 2, 16, porcelain(), sides=8, cap=flat("copper"))
        b.box((x - 1, 64, 35), (x + 1, 67, 37), flat("copper"))
        b.box((x, 67, 34), (x + 1, 82, 35), flat("rubber", 1)).nochip = True
    # gantry
    for x in (4, 56):
        b.box((x, 5, 32), (x + 4, 92, 36), ibeam("galv", -.8, True), up=spangle(-.6))
    b.box((2, 86, 31), (62, 92, 37), spangle(-.8), side=ibeam("galv", -.6, every=8), up=spangle(-.6))
    for x in (20, 32, 44):
        b.box((x - 2, 78, 32), (x + 2, 86, 36), porcelain())
        b.box((x - 2, 92, 32), (x + 2, 100, 36), porcelain(), up=flat("copper"))
    b.box((40, 5, 48), (54, 30, 57), flat("charcoal", 1), south=flat("charcoal", 1) + panel(1, 2, 12, 20, .1, "r") + gauge(4, 6, 4) + lamp(3, 13, "go") + warning(7, 12), up=flat("charcoal", 1.2))
    pipe(b, [(46, 26, 48), (46, 26, 43)], "galv", 1, -.5)
    return m


def models():
    return [pole(), substation()]
