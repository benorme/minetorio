"""Assembling machine 3: a yoke-frame servo press. The crown has become a
closed arch of flat blue plate that takes the load round in one piece; under it
a sealed, lit cell. No rail, no rust, no fuel."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, add, bars, bolts, box, brushed, door, fill, hseam, light, louvre, shade, slots, text, vseam
from shapes import hcyl, lamp, pipe, ring, turned, vcyl

R, CX, CY, Z0, Z1 = 41, 48, 78, 26, 70                          # the arch: radius, centre, front and back


def cell(f):
    """The lit back wall of the work cell: tool racks and a light bar."""
    for y in range(f.h):
        for x in range(f.w):
            k = 5 - 3.2 * y / f.h + (.6 if 8 < x < f.w - 8 else 0)
            f.set(x, y, ("cold", max(1, min(6, int(k))), 1))
    for x in range(2, f.w, 8):
        f.rect(x, 0, 1, f.h, ("graphite", 2))
    f.rect(4, 26, 6, 10, ("graphite", 1)), f.rect(f.w - 10, 24, 6, 12, ("graphite", 1))


def arch(f):
    """Face of the yoke, cut to its curve and open in the middle."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - R
            r = math.hypot(dx, dy) if dy < 0 else abs(dx)
            inner = math.hypot(dx, dy) if dy < 0 else abs(dx)
            if r > R - .4 or inner < 21:
                f.set(x, y, None)
                continue
            d = .8 + (.8 if R - 1.6 < r else -1.5 if abs(r - 36) < .6 else .5 if abs(r - 35) < .5 else -1.4 if abs(inner - 24) < .6 else 0)
            f.set(x, y, T("blue", d))
            if inner < 22.5:
                f.set(x, y, ("cold", 6, 1) if dy < 6 else T("stainless", .4))
    for i in range(3):
        f.rect(int(c) - 7 + 5 * i, 6, 3, 10, T("stencil", 1))


arch = Paint(arch)


def assembler():
    m = Model("assembling-machine-3", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = fill("graphite", .3)
    b.box((2, 0, 14), (94, 6, 82), g), b.box((20, 0, 2), (76, 6, 94), g)
    low = fill("graphite", 1)
    b.box((5, 6, 20), (91, 34, 76), low + vseam(21, 43, 64) + hseam(6), east=low + vseam(18, 37) + hseam(6) + door(21, 7, 14, 18), up=fill("steel", -.6),
          south=low + hseam(6) + vseam(14, 71) + light(5, 11, 5, 1, "cold", 5))
    b.box((4, 34, 19), (92, 37, 77), brushed(.1, "h"))
    # feed tables: sealed stainless troughs
    for z0, z1 in ((76, 94), (2, 20)):
        b.box((24, 6, z0), (72, 30, z1), low + hseam(5) + vseam(24), up=brushed(.2, "h") + box(0, 0, 4, 19, "graphite", 1) + box(-1, 0, 4, 19, "graphite", 1) + Paint(lambda f: [add(f, x, y, -1.4) for y in range(1, f.h, 5) for x in range(4, f.w - 4)] and None))
    # the yoke: two flat faces, a skin rolled over the top, straight flanks below
    H = CY + R - 37
    q = b.box((CX - R, 37, Z0), (CX + R, CY + R, Z1), None, south=arch, north=arch, solid=False)
    q.facet = "lrtb"
    skin = fill("blue", .8) + hseam(8, 36) + shade(0, 0, 999, 1, .7) + shade(0, -1, 999, 1, .7) + bars(3, 164, 17, 3, 9)
    turned(b, (CX, CY, Z1), [(R, 0), (R, Z1 - Z0)], skin, 16, axis="z", gores=(0, 1, 2, 3, 4, 12, 13, 14, 15))
    fl = fill("blue", .8) + vseam(8, 36)
    for x0, x1, d in ((CX - R, CX - 21, "west"), (CX + 21, CX + R, "east")):
        b.box((x0, 37, Z0 + 1), (x1, CY, Z1 - 1), None, **{d: fl + louvre(12, 14, 20, 12), "east" if d == "west" else "west": Paint(cell)})
    for x0, x1, d in ((CX - 30, CX - 21, "east"), (CX + 21, CX + 30, "west")):
        b.box((x0, CY, Z0 + 1), (x1, 99, Z1 - 1), None, only=(d,), **{d: light(0, 0, 99, 99, "cold", 5)})
    # soffit of the opening, and the back of the cell seen through it
    b.box((CX - 21, 99, Z0 + 1), (CX + 21, CY + R - 6, Z1 - 1), None, down=light(0, 0, 99, 99, "cold", 5))
    for a in (-1, 1):
        b.box((CX - 21 if a < 0 else CX + 12, 92, Z0 + 1), (CX - 12 if a < 0 else CX + 21, 99, Z1 - 1), None, down=light(0, 0, 99, 99, "cold", 4), **{"east" if a < 0 else "west": light(0, 0, 99, 99, "cold", 5)})
    b.box((CX - 21, 37, 47), (CX + 21, 101, 49), None, south=Paint(cell), north=Paint(cell))
    b.box((33, 37, 28), (63, 41, 68), brushed(0, "h"), up=brushed(.4, "h"))
    # servo drives in white housings, one at each flank, and the oil cooler above
    vcyl(b, (48, 48), 12, CY + R - 3, CY + R + 5, fill("graphite", 1) + slots((.6, .6, -1.6)), brushed(.2, "h"), n=8)
    vcyl(b, (48, 48), 7, CY + R + 5, CY + R + 7, light(0, 0, 99, 9, "cold", 5), fill("graphite", 1.2) + slots((.6, -1)), n=8)
    for z0, z1 in ((8, 24), (72, 88)):
        w = fill("blue", .6)
        for x in (4, 76):
            if z0 == 72 and x == 76:                             # operator's station
                b.box((x, 6, z0 + 6), (92, 40, z1 + 2), low, south=low + light(2, 3, 12, 8, "cold", 4) + light(4, 5, 7, 1, "cold", 6) + light(4, 7, 4, 1, "cold", 6) + light(3, 14, 2, 1, "go", 0), up=low)
            else:
                b.box((x, 6, z0), (x + 16, 52, z1), w + hseam(4) + louvre(3, 9, 10, 9), up=fill("graphite", 1.2) + louvre(3, 3, 10, 9))
    lamp(b, (89, 37, 72), (92, 47, 75), "go", 0)
    for k, z in enumerate((57, 31)):
        r = m.part("ram%d" % k, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-12, rate=2, wave="tri", offset=0))
        r.box((41, 66, z), (55, 95, z + 8), brushed(.9))
        r.box((34, 58, z - 2), (62, 66, z + 10), brushed(.2, "h") + shade(0, 5, 28, 2, -1.2))
    return m


def models():
    return [assembler()]
