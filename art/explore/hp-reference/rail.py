"""Rail: ballasted track, a bonnet diesel shunter, an open bogie wagon, a halt
platform and a three-aspect signal. Freight Maroon over black running gear."""
from rig import *

TOP = 12                                                            # rail head above the ground
AX = (18, 43)                                                       # rail heads, 3 wide


def track():
    m = Plant("straight-rail", (2, 2), "middle")
    p = m.part("track")
    bl = ballast()
    p.box((3, 0, 0), (61, 2, 64), bl, only=("north", "south"))
    p.box((7, 0, 0), (57, 4, 64), bl, only=("up", "north", "south"))
    for x, a, lo, hi in ((7, 32, (1, 3), (8, 4)), (57, -32, (56, 3), (63, 4))):    # shoulders of the bed
        p.box((lo[0], lo[1], 0), (hi[0], hi[1], 64), bl, only=("up",), solid=False, rot=("z", a, (x, 4, 0)))
    for z in range(3, 64, 16):
        p.box((10, 3, z), (54, 6, z + 7), timber(0, True), up=timber(0, True) + px(9, 1, "steel", -2, 7, 5) + px(34, 1, "steel", -2, 7, 5) + px(9, 1, "rust", 0) + px(40, 5, "rust", 0))
    for x in AX:
        p.box((x - 1, 6, 0), (x + 4, 8, 64), flat("rust", -1), up=flat("rust", 0) + Paint(lambda f: [f.set(q, y, T("steel", -1)) for q in (0, 4) for y in range(6, f.h, 16)]))
        p.box((x + 1, 8, 0), (x + 2, 10, 64), flat("rust", -2))
        p.box((x, 10, 0), (x + 3, TOP, 64), flat("rust", 0), up=flat("steel", 1) + px(1, 0, "steel", 2, 1, 64))
    return [m]


def bogie(m, b, z, name, wb=30):
    """A two-axle bogie centred at `z`: wheels, axleboxes, side frames, springs."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, TOP + 7, q), (1, 0, 0), "travel", scale=-360))
        drum(a, (AX[0] + 2, TOP + 7, q), 2, 25, flat("steel", -2), "x", n=6)
        for x in AX:
            wh = flat("steel", -1) + Paint(lambda f: [f.set(x, y, T("charcoal", -1 if math.hypot(x - 6.5, y - 6.5) > 2 else 1)) for y in range(f.h) for x in range(f.w) if math.hypot(x - 6.5, y - 6.5) < 5.3])
            disc(a, (x, TOP + 7, q), 7, 3, wh, "x", side=machined(1), n=12)
    dk = flat("charcoal")
    for x0, x1 in ((11, 15), (49, 53)):
        fr = dk + Paint(lambda f: [f.rect(0, 0, f.w, 1, T("charcoal", 2))] and None)
        b.box((x0, 19, z - wb // 2 - 8), (x1, 25, z + wb // 2 + 8), dk, east=fr, west=fr)
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0 - 1, 15, q - 4), (x1 + 1, 24, q + 4), flat("charcoal", 1), east=flat("charcoal", 1) + bolts(1, "steel"), west=flat("charcoal", 1) + bolts(1, "steel"))
        b.box((x0, 14, z - 6), (x1, 23, z + 6), dk, east=ribbed("steel", (0, -3), -1, False), west=ribbed("steel", (0, -3), -1, False))


def ends(b, z0, z1, m="maroon"):
    """Buffer beams, sprung buffers and screw couplings."""
    beam_ = hazard(0, 0, 48, 8, 5)
    for z, o in ((z0, -1), (z1 - 3, 1)):
        b.box((8, 23, z), (56, 31, z + 3), flat(m), **{"north" if o < 0 else "south": flat(m) + beam_})
        for x in (16, 48):
            if o < 0:
                drum(b, (x, 27, z - 4), 2, 4, machined(0), "z", n=6), disc(b, (x, 27, z - 6), 5, 2, flat("steel", -1), "z", n=8)
            else:
                drum(b, (x, 27, z + 3), 2, 4, machined(0), "z", n=6), disc(b, (x, 27, z + 7), 5, 2, flat("steel", -1), "z", n=8)
        zz = (z - 4, z) if o < 0 else (z + 3, z + 7)
        b.box((30, 22, zz[0]), (34, 28, zz[1]), flat("steel", -2))


def loco():
    m = Plant("locomotive", (2, 6), "middle")
    b = m.part("body")
    mr, dk = flat("maroon"), flat("charcoal")
    bogie(m, b, 46, "axle_a"), bogie(m, b, 146, "axle_b")
    ends(b, 8, 184)
    val = dk + Paint(lambda f: f.rect(0, 0, f.w, 2, T("stencil", -1)))
    b.box((8, 26, 11), (56, 31, 181), dk, east=val, west=val, up=chequer("charcoal"))
    # tanks and battery boxes slung between the bogies
    drum(b, (22, 18, 76), 7, 40, dk + seam_h(12, 26), "z", n=12, cap=flat("charcoal", 1)), drum(b, (42, 18, 76), 7, 40, dk + seam_h(12, 26), "z", n=12, cap=flat("charcoal", 1))
    b.box((9, 14, 80), (13, 26, 112), dk, west=dk + panel(1, 1, 14, 10) + panel(17, 1, 14, 10)), b.box((51, 14, 80), (55, 26, 112), dk, east=dk + panel(1, 1, 14, 10) + panel(17, 1, 14, 10))
    # bonnet: radiator at the nose, a row of engine doors, cream-lined sill
    L = 104
    doors = mr + layers(*[panel(8 + 16 * i, 4, 15, 24, False) + px(20 + 16 * i, 15, "steel", 0, 1, 3) for i in range(5)]) + louvre(10, 8, 11, 9) + louvre(42, 8, 11, 9) + louvre(58, 8, 11, 9) + text("D8-14", 26, 10)
    nose = mr + mesh(6, 7, 20, 17) + Paint(lambda f: [f.step(x, y, 1) for y in range(7, 24) for x in (12, 19)] and None)
    b.box((16, 31, 14), (48, 60, 14 + L), mr, east=doors + px(0, -2, "stencil", -1, 200, 1), west=doors + px(0, -2, "stencil", -1, 200, 1), north=nose)
    b.box((18, 60, 14), (46, 62, 14 + L), mr, up=mr + seam_h(24, 52, 80) + mesh(4, 58, 20, 16) + bars(2, x=4, y=84, w=3, h=10))
    disc(b, (32, 62, 30), 11, 2, dk, n=16, under=False)
    f = m.part("fan", anim=anim("spin", (32, 0, 30), (0, 1, 0), "work", scale=360, rate=2))
    f.box((23, 64, 21), (41, 65, 39), rotor("steel", -1, 6), only=("up",), solid=False)
    drum(b, (40, 62, 58), 3, 7, flat("rust", -1), n=8, cap=flat("rubber", -3)), drum(b, (24, 62, 58), 3, 7, flat("rust", -1), n=8, cap=flat("rubber", -3))
    b.box((28, 62, 88), (36, 65, 112), dk)
    b.box((26, 54, 12), (38, 60, 14), dk, north=dk + lit(None, 1, "lamp", 8, 3) + px(1, None, "glass", 1, 1, 2))
    # cab: big side lights, drip strip, a shallow arched roof
    z0, z1 = 118, 162
    side = mr + window(5, 5, 15, 15) + window(24, 5, 15, 15) + text("0814", 15, 27) + px(0, -2, "stencil", -1, 99, 1)
    end = mr + window(3, 5, 11, 14) + window(-3, 5, 11, 14)
    b.box((10, 31, z0), (54, 70, z1), mr, east=side, west=side, north=end, south=end + door(None, -1, 13, 34, 1, False))
    b.box((8, 70, z0 - 3), (56, 73, z1 + 3), dk), b.box((13, 73, z0 - 2), (51, 76, z1 + 2), dk, up=flat("charcoal", 1) + seam_h(22, d=-2) + panel(14, 8, 12, 12))
    pipe(b, [(24, 76, z0 + 4), (24, 76, z0 + 12)], 3, flat("steel", 0))
    b.box((16, 31, z1), (48, 50, 181), mr, south=mr + louvre(8, 5, 16, 8) + lit(3, 3, "red", 2, 2), up=mr + panel(5, 3, 22, 12), east=mr + panel(3, 4, 12, 12) + px(0, -2, "stencil", -1, 99, 1), west=mr + panel(3, 4, 12, 12) + px(0, -2, "stencil", -1, 99, 1))
    # running-board rails and corner steps
    for x in (8, 55):
        rail(b, x, 14, x, z0, 31)
    rail(b, 8, 12, 24, 12, 31), rail(b, 40, 12, 56, 12, 31)
    for z in (13, 172):
        for x in (6, 54):
            b.box((x, 14, z), (x + 4, 15, z + 9), dk, up=grate("steel", -1)), b.box((x, 20, z), (x + 4, 21, z + 9), dk, up=grate("steel", -1))
            for q in (z, z + 8):
                b.box((x, 14, q), (x + 4, 27, q + 1), dk)
    return m


def wagon():
    m = Plant("cargo-wagon", (2, 5), "middle")
    b = m.part("body")
    mr, dk = flat("maroon"), flat("charcoal")
    bogie(m, b, 34, "axle_a"), bogie(m, b, 126, "axle_b")
    ends(b, 8, 152)
    for x in (16, 44):
        beam(b, (x, 24, 11), (x + 4, 31, 149))
    b.box((9, 29, 11), (55, 32, 149), dk, up=flat("rust", -1) + seam_h(34, 69, 104, d=-2) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if hash_(x // 5, y // 4) % 4 == 0]))
    ribs = [2 + 16 * i for i in range(9)]
    plain = mr + rib_h(1) + layers(*[rib_v(x, w=3) for x in ribs]) + px(0, -1, "charcoal", 1, 200, 2)
    side = plain + text("40T", 23, 9) + text("W-2207", 72, 9) + text("TARE 18", 72, 16) + hazard(38, 27, 13, 4, 3)
    inner = flat("rust", 0) + layers(*[seam_v(x, d=-2) for x in ribs]) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h // 2, f.h) for x in range(f.w)])
    b.box((9, 32, 11), (12, 66, 149), mr, west=side, east=inner), b.box((52, 32, 11), (55, 66, 149), mr, east=side, west=inner)
    end = mr + rib_v(10, 32, w=3) + rib_h(16) + rib_h(1)
    b.box((12, 32, 11), (52, 66, 14), mr, north=end, south=inner), b.box((12, 32, 146), (52, 66, 149), mr, south=end, north=inner)
    rim = flat("maroon", 0)
    b.box((8, 66, 10), (13, 68, 150), rim), b.box((51, 66, 10), (56, 68, 150), rim), b.box((13, 66, 10), (51, 68, 15), rim), b.box((13, 66, 145), (51, 68, 150), rim)
    for z in (52, 104):
        b.box((12, 61, z), (52, 64, z + 3), dk)                                     # cross ties
    rungs(b, 56, 14, 22, 66, "east", 8, "steel"), rungs(b, 7, 138, 22, 66, "west", 8, "steel")
    handwheel(b, (5, 24, 80), "x", 5, "stencil"), b.box((6, 23, 79), (16, 25, 81), flat("steel", -1))
    return m


def halt():
    m = Plant("train-stop", (2, 2), "middle")
    b = m.part("body")
    mr, gv = flat("maroon"), galv()
    b.box((2, 0, 4), (62, 12, 60), concrete(-1), south=concrete(-1) + seam_v(30, d=-3), east=concrete(-1) + seam_v(28, d=-3))
    paving = concrete(1, 0) + Paint(lambda f: [f.step(x, y, -3) for y in range(f.h) for x in range(f.w) if x % 16 == 15 or y % 15 == 14])
    b.box((1, 12, 3), (63, 15, 61), concrete(1), up=paving + px(4, 0, "stencil", 0, 2, 64))
    b.box((2, 0, 60), (22, 5, 63), concrete(0)), b.box((2, 5, 60), (22, 10, 62), concrete(0))
    # cantilever shelter: posts at the back, roof reaching over the platform
    for z in (10, 48):
        b.box((52, 15, z), (56, 62, z + 4), gv), b.box((50, 15, z - 2), (58, 16, z + 6), flat("steel", -1))
        with b.rotated("z", 52, (53, 46, z + 1)):
            b.box((52, 46, z + 1), (54, 72, z + 3), gv)
    with b.rotated("z", 7, (54, 62, 32)):
        b.box((14, 62, 4), (62, 65, 60), mr, up=mr + ribbed("maroon", (1, 0, 0, 0, 0, -2, 0, 0), 0, False) + bars(1, x=3, y=4, w=3, h=9), down=flat("maroon", -2) + lit(None, None, "led", 3, 36, -1))
    b.box((54, 20, 14), (55, 48, 48), flat("glass"), west=glass() + seam_v(17), east=glass() + seam_v(17))
    b.box((44, 22, 18), (52, 24, 44), timber(1), up=timber(1)), b.box((46, 15, 20), (48, 22, 22), gv), b.box((46, 15, 40), (48, 22, 42), gv)
    # name board, clock, starting signal
    sign = flat("maroon", -1) + px(1, 1, "stencil", 0, 34, 1) + px(1, -1, "stencil", 0, 34, 1) + text("HALT 1", None, None, d=0)
    b.box((14, 15, 57), (16, 44, 59), gv), b.box((46, 15, 57), (48, 44, 59), gv)
    b.box((13, 32, 56), (49, 43, 57), flat("maroon", -1), south=sign, north=sign)
    b.box((8, 15, 8), (11, 92, 11), gv)
    b.box((4, 72, 11), (15, 94, 15), flat("graphite", -1), south=flat("graphite", -1) + lit(None, 4, "red", 4, 4, -1) + lit(None, 13, "go", 4, 4), north=flat("graphite", -1) + lit(None, 4, "red", 4, 4, -1) + lit(None, 13, "go", 4, 4))
    cabinet(b, (4, 15, 14), (13, 41, 26), "maroon", "east", 0)
    return m


def signal():
    m = Plant("rail-signal", (1, 1), "middle")
    b = m.part("body")
    gv = galv()
    b.box((8, 0, 8), (24, 4, 24), concrete(0)), b.box((11, 4, 11), (21, 5, 21), gv, up=gv + bolts(1, "steel"))
    drum(b, (16, 5, 16), 2, 82, gv, n=8)
    b.box((9, 48, 18), (23, 88, 20), flat("graphite", 0), south=flat("graphite", 0) + Paint(lambda f: [f.rect(0, 0, f.w, 1, T("stencil", -1)), f.rect(0, f.h - 1, f.w, 1, T("stencil", -1)), f.rect(0, 0, 1, f.h, T("stencil", -1)), f.rect(f.w - 1, 0, 1, f.h, T("stencil", -1))] and None))
    for y, c, on in ((76, "red", False), (64, "amber", False), (52, "go", True)):
        lens = flat("graphite", -2) + (lit(None, None, c, 6, 6) + lit(None, None, c, 4, 4, 0) if on else px(None, None, {"red": "signal", "amber": "safety"}.get(c), -2, 6, 6))
        b.box((12, y, 20), (20, y + 8, 21), flat("graphite", 1), south=lens)
        b.box((11, y + 7, 21), (21, y + 9, 25), flat("graphite", 1)), b.box((11, y + 2, 21), (12, y + 7, 24), flat("graphite", 1)), b.box((20, y + 2, 21), (21, y + 7, 24), flat("graphite", 1))
    b.box((12, 38, 18), (20, 44, 19), flat("stencil", 0), south=flat("stencil", 0) + text("S7", None, None, "ink", 0))
    rungs(b, 12, 11, 5, 86, "north", 8, "steel"), b.box((10, 44, 7), (22, 45, 14), grate("steel", -1), only=("up", "down", "north", "east", "west"))
    cabinet(b, (22, 4, 9), (30, 26, 22), "maroon", "east", 0)
    return m


def models():
    return [*track(), loco(), wagon(), halt(), signal()]
