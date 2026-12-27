"""Assembling machine 3: a servo press sealed in its own cell. Graphite below,
flat blue shell above, white light on the work; no rail, no rust, no fuel."""
from kit import Model, anim
from kit.paint import Paint
from kit.paint import at
from dpaint import (T, add, bars, bolts, box,  brushed, door, fill, hseam, light, louvre, recess, shade, slots, text, vseam)
from dshapes import hcyl, lamp, pipe, slope, vcyl


def cell(f):
    """The lit back wall of the work cell: tool racks and a light bar."""
    for y in range(f.h):
        for x in range(f.w):
            k = 4 - 3.4 * y / f.h + (.8 if 10 < x < f.w - 10 else 0)
            f.set(x, y, ("cold", max(1, min(5, int(k))), 1))
    f.rect(3, 1, f.w - 6, 2, ("cold", 6, 1))
    for x in range(2, f.w, 8):
        f.rect(x, 0, 1, f.h, ("graphite", 2))
    for x, y, w, h in ((4, 18, 5, 9), (12, 21, 3, 6), (f.w - 14, 17, 6, 10), (f.w - 6, 22, 3, 5)):
        f.rect(x, y, w, h, ("graphite", 1))
    f.rect(0, 27, f.w, 1, ("graphite", 4))


def cut(x, y, w, h):
    """Press parts seen dark against the light through the side window, and a raking reflection."""
    def fn(f):
        f.rect(x + 12, y, 12, 13, T("stainless", 0)), f.rect(x + 9, y + 13, 18, 4, T("stainless", -1.2)), f.rect(x + 6, y + 21, 24, 4, T("graphite", 1))
        for j in range(h):
            for i in range(w):
                if (i + j) % 29 in (3, 4, 5, 8):
                    q = f.get(x + i, y + j)
                    if len(q) > 2:
                        f.set(x + i, y + j, (q[0], min(6, q[1] + 1), 1))
    return Paint(fn)


def assembler():
    m = Model("assembling-machine-3", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = fill("graphite", .2)
    kick = lambda w: shade(0, -1, w, 3, -1.6)                    # noqa: E731
    b.box((4, 0, 16), (92, 9, 80), g + kick(90)), b.box((20, 0, 2), (76, 9, 94), g + kick(90))
    low = fill("graphite", 1)
    b.box((9, 9, 21), (87, 38, 75), low + vseam(19, 39, 58) + hseam(7), east=low + vseam(17, 36) + hseam(7) + door(20, 9, 13, 18, vent=0),
          south=low + hseam(7) + vseam(12, 65) + light(4, 12, 4, 1, "cold", 5), up=fill("steel", -.4))
    b.box((8, 38, 20), (88, 41, 76), brushed(.1, "h"))
    # feed tables: sealed stainless troughs
    for z0, z1 in ((75, 94), (2, 21)):
        b.box((24, 9, z0), (72, 34, z1), low + hseam(5) + vseam(24), up=brushed(.2, "h") + box(0, 0, 4, 19, "graphite", 1) + box(-1, 0, 4, 19, "graphite", 1) + Paint(lambda f: [add(f, x, y, -1.4) for y in range(1, f.h, 5) for x in range(4, f.w - 4)] and None))
        for x in (24, 69):
            b.box((x, 34, z0 + (13 if z0 > 40 else 2)), (x + 3, 58, z0 + (16 if z0 > 40 else 5)), brushed(0), south=brushed(0) + light(1, 3, 1, 18, "amber", 0), north=brushed(0) + light(1, 3, 1, 18, "amber", 0))
    # shell towers and the lit cell between them
    t = fill("blue", .8)
    glass = Paint(lambda f: [f.set(x, y, T("graphite", 1.2) if x in (0, f.w // 2, f.w - 1) or y in (0, f.h - 1) else ("window", 1 if (x + y) % 41 < 6 else 0)) for y in range(f.h) for x in range(f.w)] and None)
    for x, d in ((10, "west"), (66, "east")):                       # each tower is a frame round a tall pane
        for z0, z1 in ((22, 32), (64, 74)):
            b.box((x, 41, z0), (x + 20, 80, z1), t)
        b.box((x, 41, 32), (x + 20, 47, 64), t, up=brushed(-.4, "h")), b.box((x, 74, 32), (x + 20, 80, 64), t, down=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 6, 1))))
        g0 = x if d == "west" else x + 19
        b.box((g0, 47, 32), (g0 + 1, 74, 64), glass, only=(d,), solid=False)
    b.box((11, 44, 46), (85, 80, 50), None, south=Paint(cell), north=Paint(cell), only=("north", "south"))
    for z in (36, 53):                                              # tool magazines standing in the side bays
        for x in (14, 72):
            b.box((x, 47, z), (x + 9, 62, z + 7), brushed(-.4), side=brushed(-.4) + box(1, 2, 7, 3, "graphite", 1) + light(2, 7, 4, 1, "cold", 5) + box(1, 10, 7, 3, "graphite", 1))
    b.box((33, 41, 28), (63, 44, 68), brushed(0, "h"), up=brushed(.4, "h"))
    # crown: a deep flat-sided hood with sloping shoulders
    c = fill("blue", .8)
    b.box((6, 80, 17), (90, 101, 79), c, south=c + vseam(28, 56) + hseam(15) + bars(3, 6, 3, 3, 10) + light(30, 17, 24, 2, "cold", 6),
          east=c + vseam(20, 41) + hseam(15) + louvre(24, 5, 14, 6), west=c + vseam(20, 41) + hseam(15), north=c + vseam(28, 56) + hseam(15) + light(30, 17, 24, 2, "cold", 6), down=fill("graphite", 0))
    b.box((5, 78, 16), (91, 80, 80), brushed(0, "h"), down=fill("graphite", 0))
    slope(b, (6, 17), (90, 79), 101, 9, (9, 9), fill("blue", .8))
    b.box((15, 109, 26), (81, 110, 70), None, up=fill("blue", .8) + vseam(33) + bars(3, -5, -4, 3, 7), south=None)
    for x in (32, 64):
        vcyl(b, (x, 48), 12, 110, 122, fill("graphite", 1) + slots((.6, .6, -1.6)), None, n=8)
        vcyl(b, (x, 48), 12, 122, 125, brushed(.4, "h"), fill("graphite", .8) + hseam(4, 18), n=8)
        vcyl(b, (x, 48), 7, 125, 126, Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), fill("graphite", 1) + slots((.6, -1)), n=8)
    b.box((16, 110, 27), (24, 116, 58), brushed(-.4), up=brushed(-.2) + slots((0, 0, -1.4)))       # chiller
    b.box((84, 9, 30), (91, 34, 44), brushed(-.8), up=brushed(0), east=brushed(-.8) + door(1, 2, 12, 21, vent=9) + light(3, 1, 3, 1, "go", 0))    # drive cabinet
    pipe(b, [(89, 34, 37), (89, 43, 37)], 3, "stainless", -.6)
    b.box((78, 9, 80), (90, 32, 90), low, up=low), b.box((78, 32, 80), (90, 42, 83), low, south=low + light(2, 2, 8, 6, "cold", 4) + light(3, 3, 5, 1, "cold", 6) + light(3, 5, 3, 1, "cold", 6))    # operator station
    b.box((17, 110, 62), (20, 118, 65), brushed(0))
    lamp(b, (17, 118, 62), (20, 121, 65), "go", 0), b.box((17, 121, 62), (20, 124, 65), fill("graphite", 1))
    lamp(b, (32, 77, 62), (64, 78, 65), "cold", 6), lamp(b, (32, 77, 31), (64, 78, 34), "cold", 6)
    for k, z in enumerate((57, 31)):
        r = m.part("ram%d" % k, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-12, rate=2, wave="tri", offset=0))
        r.box((41, 62, z), (55, 90, z + 8), brushed(.9))
        r.box((37, 56, z - 2), (59, 62, z + 10), brushed(.2, "h") + shade(0, 4, 22, 2, -1.2))
    return m


def models():
    return [assembler()]
