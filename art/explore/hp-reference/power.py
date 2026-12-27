"""Power lines and stores: poles from timber to lattice steel, a pad
transformer, a tilted solar array, a capacitor bank. Kiosk Green housings,
brown porcelain, copper."""
from rig import *


def insulator(p, x, y, z, h=6, r=2):
    """A stack of brown sheds on a pin, copper cap."""
    drum(p, (x, y, z), r, h, porcelain(), n=6)
    p.box((x - 1, y + h, z - 1), (x + 1, y + h + 1, z + 1), flat("copper", 1), only=("up", "north", "south", "east", "west"))


def small():
    m = Plant("small-electric-pole", (1, 1), "early")
    b = m.part("body")
    b.box((11, 0, 11), (21, 3, 21), concrete(0))
    wood = timber()
    tag = wood + px(1, 48, "steel", 1, 2, 3) + px(1, 54, "stencil", -1, 1, 5) + px(None, 74, "rust", 0, 4, 1)
    b.box((14, 3, 14), (18, 90, 18), wood, south=tag, up=flat("galv", 0))
    arm = timber(1, True)
    b.box((3, 78, 18), (29, 82, 21), arm, up=timber(1, True)), b.box((15, 79, 21), (17, 81, 22), flat("steel", 0))
    for a in (-38, 38):
        with b.rotated("z", a, (16, 67, 19)):
            b.box((15, 67, 18), (17, 81, 19), flat("galv", -1), only=("north", "south", "east", "west"))
    for x in (5, 27):
        insulator(b, x, 82, 20)
    insulator(b, 16, 90, 16)
    return m


def tower(p, x0, z0, x1, z1, y0, y1, inset, m="galv", panel=None):
    """A tapering lattice leg section: four faces of angle iron, leaning in."""
    H = y1 - y0
    lean = math.degrees(math.atan2(inset, H))
    L = round(math.hypot(H, inset))
    lat = lattice(m, 0, panel, 2 if x1 - x0 > 24 else 1)
    q = Paint(lambda f: (lat.fn(f), [f.set(x, y, None) for y in range(f.h) for x in range(f.w) if x < (f.h - 1 - y) * inset / f.h - .5 or x >= f.w - (f.h - 1 - y) * inset / f.h + .5]))
    edge = Paint(lambda f: [f.set(x, y, T(m, 1 if x == round((f.h - 1 - y) * inset / f.h) else 0)) for y in range(f.h) for x in range(f.w)
                            if 0 <= x - round((f.h - 1 - y) * inset / f.h) < 2 or 0 <= f.w - 1 - x - round((f.h - 1 - y) * inset / f.h) < 2])
    q = q + edge
    p.box((x0, y0, z1 - 1), (x1, y0 + L, z1), q, only=("south", "north"), solid=False, rot=("x", -lean, (x0, y0, z1)))
    p.box((x0, y0, z0), (x1, y0 + L, z0 + 1), q, only=("south", "north"), solid=False, rot=("x", lean, (x0, y0, z0)))
    p.box((x1 - 1, y0, z0), (x1, y0 + L, z1), q, only=("east", "west"), solid=False, rot=("z", lean, (x1, y0, z0)))
    p.box((x0, y0, z0), (x0 + 1, y0 + L, z1), q, only=("east", "west"), solid=False, rot=("z", -lean, (x0, y0, z0)))


def medium():
    m = Plant("medium-electric-pole", (1, 1), "middle")
    b = m.part("body")
    b.box((6, 0, 6), (26, 3, 26), concrete(0)), b.box((8, 3, 8), (24, 4, 24), galv(-1), up=galv(-1) + bolts(1, "steel"))
    st = galv(0) + seam_h(34, 68, d=-2)
    drum(b, (16, 4, 16), 4, 76, st, n=8), drum(b, (16, 80, 16), 3, 32, galv(0), n=8, cap=galv(1))
    b.box((13, 24, 19), (19, 34, 23), flat("kiosk"), south=flat("kiosk") + warning(None, 2))
    for i, (y, w) in enumerate(((82, 15), (98, 11))):
        b.box((16 - w, y, 14), (16 + w, y + 3, 18), galv(1), south=galv(1) + (bars(2, x=4, y=0, w=2, h=3, gap=1) if i == 0 else NOTHING), north=galv(1))
        for x in (16 - w + 2, 16 + w - 2):
            insulator(b, x, y + 3, 16, 8)
    insulator(b, 16, 113, 16, 6)
    for k in range(6):
        b.box((11 if k % 2 else 20, 36 + 7 * k, 15), (13 if k % 2 else 22, 37 + 7 * k, 17), flat("steel", 0), only=("up", "south", "north", "east", "west"))
    return m


def big():
    m = Plant("big-electric-pole", (2, 2), "middle", overhang=True)
    b = m.part("body")
    for x in (3, 49):
        for z in (3, 49):
            b.box((x, 0, z), (x + 12, 6, z + 12), concrete(0)), b.box((x + 3, 6, z + 3), (x + 9, 8, z + 9), galv(-1))
    tower(b, 6, 6, 58, 58, 6, 54, 14, "galv", 28)
    tower(b, 20, 20, 44, 44, 54, 126, 7, "galv", 18)
    b.box((20, 53, 20), (44, 55, 44), flat("galv", 0), up=lattice("galv", 0, 24), down=lattice("galv", -1, 24), solid=False)
    for y, w in ((84, 34), (108, 26)):
        for z in (27, 36):
            b.box((32 - w, y, z), (32 + w, y + 7, z + 1), turned(lattice("galv", 0, 9)), only=("south", "north"), solid=False)
        b.box((32 - w, y, 27), (32 + w, y + 1, 37), turned(lattice("galv", 0, 10)), only=("up", "down"), solid=False)
        for x in (32 - w + 2, 32 + w - 3):
            drum(b, (x, y - 13, 32), 2, 13, porcelain(), n=6)
            b.box((x - 2, y - 15, 30), (x + 2, y - 13, 34), flat("copper", 0))
    b.box((30, 124, 30), (34, 134, 34), galv(1)), insulator(b, 32, 134, 32, 5)
    b.box((24, 30, 50), (40, 42, 51), flat("safety", -1), south=flat("stencil", 0) + warning(None, 2) + text("33KV", None, 7, "ink", 0), only=("south", "north", "up", "east", "west"))
    rungs(b, 47, 28, 10, 54, "east", 8, "steel")
    return m


def substation():
    m = Plant("substation", (2, 2), "middle")
    b = m.part("body")
    gr, gv = flat("kiosk"), galv()
    slab(b, 1, 1, 63, 63, 4, joint=32)
    b.box((4, 4, 4), (60, 5, 60), flat("ballast"), up=ballast())
    b.box((12, 5, 16), (52, 9, 20), concrete(1)), b.box((12, 5, 38), (52, 9, 42), concrete(1))
    body = gr + weld_h(4, -5) + rib_v(None)
    b.box((14, 9, 14), (50, 47, 44), gr, south=body + nameplate(4, 14, 9, 6) + bars(2, x=-4, y=8), north=body)
    b.box((12, 46, 12), (52, 49, 46), gr, up=gr + bolts(2) + bolts(5) + panel(4, 4, 12, 8))
    for i in range(6):                                                              # radiator banks, both ends
        for x0, x1 in ((3, 13), (51, 61)):
            z = 15 + 5 * i
            b.box((x0, 14, z), (x1, 42, z + 2), gr, only=("north", "south", "east" if x0 > 30 else "west", "up"))
    for x0, x1 in ((3, 14), (50, 61)):
        for y in (40, 14):
            b.box((x0 + 1, y, 14), (x1 - 1, y + 3, 43), flat("kiosk", -1))
    drum(b, (12, 60, 20), 6, 34, gr + weld_h(17), "x", cap=flat("kiosk", 1), n=12)                  # conservator
    b.box((16, 49, 18), (19, 56, 22), gr), b.box((40, 49, 18), (43, 56, 22), gr), b.box((46, 58, 19), (47, 62, 22), flat("glass", 2))
    pipe(b, [(30, 49, 26), (30, 57, 26), (30, 57, 22)], 3, gr)
    for x in (20, 32, 44):                                                          # high-voltage bushings, raked
        disc(b, (x, 49, 36), 4, 2, flat("steel", 0), n=8)
        drum(b, (x, 51, 36), 3, 15, porcelain(), n=8), drum(b, (x, 66, 36), 1, 4, flat("copper", 1), n=6, cap=flat("copper", 1))
    # take-off gantry
    for x in (7, 53):
        b.box((x, 5, 50), (x + 4, 88, 54), gv, south=lattice("galv", 0, 5) + Paint(lambda f: [f.set(q, y, T("galv", -3)) for y in range(f.h) for q in range(f.w) if f.get(q, y) is None]))
    b.box((3, 84, 49), (61, 89, 55), gv, south=gv + seam_h(2, d=-2))
    for x in (20, 32, 44):
        drum(b, (x, 72, 52), 2, 12, porcelain(), n=6)
        b.box((x - 1, 70, 51), (x + 1, 72, 53), flat("copper", 1))
        b.box((x, 69, 36), (x + 1, 70, 52), flat("copper", 0), only=("up", "east", "west", "down"))
    cabinet(b, (24, 5, 48), (40, 31, 57), "kiosk", d=0)
    b.box((23, 31, 47), (41, 33, 58), gr)
    return m


def solar():
    m = Plant("solar-panel", (3, 3), "middle")
    b = m.part("body")
    for x in (14, 74):
        for z in (20, 70):
            b.box((x - 1, 0, z - 1), (x + 9, 3, z + 9), concrete(0))
        b.box((x + 2, 3, 22), (x + 6, 38, 26), galv()), b.box((x + 2, 3, 72), (x + 6, 20, 76), galv())

    def cells(f):
        """Six modules: dark cells, silver busbars, white grid gaps."""
        for y in range(f.h):
            for x in range(f.w):
                mx, my = x % 30, y % 46
                if mx in (0, 29) or my in (0, 45):
                    f.set(x, y, T("alu", 1 if mx == 0 or my == 0 else -1))
                    continue
                cx, cy = (mx - 1) % 7, (my - 1) % 9
                k = hash_(x // 30, y // 46, (mx - 1) // 7, (my - 1) // 9) % 4
                t = T("cell", (0, 1, 0, -1)[k])
                if cx == 0 or cy == 0:
                    t = T("cell", 2) if (cx == 0 and cy == 0) else T("cell", -2)
                elif cx == 4:
                    t = T("cell", 2)
                if 20 <= (x + y) % 71 < 27:
                    t = (t[0], min(6, t[1] + 1))
                f.set(x, y, t)
    with b.rotated("x", 20, (48, 30, 48)):
        for z in (14, 40, 70):
            b.box((4, 27, z), (92, 30, z + 3), galv(-1))
        b.box((3, 30, 1), (93, 32, 93), flat("alu", 0), up=Paint(cells), down=flat("charcoal", 0) + seam_v(30, 60) + seam_h(46))
    b.box((36, 4, 14), (60, 28, 22), flat("kiosk"), north=flat("kiosk") + panel(2, 2, 20, 20) + lit(5, 5, "go") + louvre(5, 13, 14, 6), south=flat("kiosk") + louvre(4, 4, 16, 9), up=flat("kiosk", 1), east=flat("kiosk") + warning(None, 5))
    b.box((34, 0, 12), (62, 4, 24), concrete(0))
    pipe(b, [(47, 28, 17), (47, 36, 17)], 2, flat("rubber", 1))
    return m


def accumulator():
    m = Plant("accumulator", (2, 2), "middle")
    b = m.part("body")
    gr, dk = flat("kiosk"), flat("charcoal")
    slab(b, 1, 1, 63, 63, 4)
    beam(b, (3, 4, 8), (61, 9, 14)), beam(b, (3, 4, 50), (61, 9, 56))
    b.box((4, 9, 4), (60, 12, 60), dk, up=grate("steel", -2))
    cellbar = emit(flat("go", -1)) + Paint(lambda f: [f.rect(0, y, f.w, 1, T("ink")) for y in range(3, f.h, 4)] and None)
    can = gr + seam_h(5, 44, d=-2)
    for i, (x, z) in enumerate(((18, 18), (46, 18), (18, 46), (46, 46))):           # four capacitor cans
        chg = m.part("charge%d" % i)
        lab = can + px(None, 14, "ink", 0, 3, 24)
        drum(b, (x, 12, z), 12, 50, can, n=16, on={12: lab, 0: lab, 13: can + text(str(i + 1), None, 8), 11: can + (bars(2, x=0, y=8, w=2, h=8, gap=1) if i == 2 else NOTHING)})
        disc(b, (x, 12, z), 13, 3, flat("steel", -2), n=16, under=False), disc(b, (x, 60, z), 13, 3, flat("kiosk", 1) + bolt(13), n=16)
        chg.box((x + 12, 26, z - 1), (x + 13, 46 - 5 * (i % 2), z + 1), cellbar, only=("east",))
        chg.box((x - 1, 26, z + 12), (x + 1, 46 - 5 * (i % 2), z + 13), cellbar, only=("south",))
        disc(b, (x, 63, z), 5, 2, flat("steel", 0), n=8), drum(b, (x, 65, z), 4, 8, porcelain(), n=8), drum(b, (x, 73, z), 2, 5, flat("copper", 1), n=6, cap=flat("copper", 2))
    bus = flat("copper", 0) + px(0, 0, "copper", 1, 99, 1)
    for z in (16, 44):
        b.box((14, 75, z), (50, 77, z + 4), bus)
    b.box((30, 77, 16), (34, 79, 48), bus)
    for x in (2, 58):                                                               # tie posts and clamp straps
        b.box((x, 12, 30), (x + 4, 66, 34), dk)
    b.box((2, 36, 31), (62, 40, 33), flat("steel", -2)), b.box((31, 36, 2), (33, 40, 62), flat("steel", -2))
    b.box((30, 12, 2), (34, 66, 6), dk), b.box((30, 12, 58), (34, 66, 62), dk)
    return m


def bolt(r):
    return Paint(lambda f: [f.step(round((f.w - 1) / 2 + (r - 2) * math.cos(a * math.pi / 6)), round((f.h - 1) / 2 + (r - 2) * math.sin(a * math.pi / 6)), -2) for a in range(12)])


def models():
    return [small(), medium(), big(), substation(), solar(), accumulator()]
