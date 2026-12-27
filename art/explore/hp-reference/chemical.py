"""Chemical works: a skid-mounted reactor-and-column unit, and a crude
distillation unit. Process Green vessels, clad aluminium columns, dark decks."""
from rig import *


def clad(d=0, every=16):
    """Insulation cladding: strapped sheets, a lap joint down one side."""
    def fn(f):
        for y in range(f.h):
            if y % every == every - 1:
                for x in range(f.w):
                    f.step(x, y, -2)
            elif y % every == 0:
                for x in range(f.w):
                    f.step(x, y, 1)
    return flat("alu", d) + Paint(fn)


def platform(p, c, r0, half, y, ladder_side=None, t=2):
    """A square grating platform round a column, handrailed."""
    x, _, z = c
    lo, hi = (x - half, y, z - half), (x + half, y + t, z + half)
    p.box(lo, hi, flat("charcoal", 1), up=grate("steel", -1), down=grate("steel", -2))
    rail(p, x - half, z - half, x + half, z - half, y + t), rail(p, x - half, z + half - 1, x + half, z + half - 1, y + t)
    rail(p, x - half, z - half + 1, x - half, z + half - 1, y + t), rail(p, x + half - 1, z - half + 1, x + half - 1, z + half - 1, y + t)


def nozzle(p, x, z, side, m="steel"):
    """A blank-flanged connection at the edge of the footprint, 12 high."""
    ax = "z" if side in "ns" else "x"
    lo, k = [x, 12, z], 0 if ax == "x" else 2
    lo[k] -= 0 if side in "nw" else 14
    drum(p, lo, 5, 14, galv(), ax, n=8, arc=(0, 1, 2, 3, 5, 6, 7))
    lo[k] += 0 if side in "nw" else 11
    disc(p, lo, 8, 3, flat(m, 0) + bolt_ring(8), ax, n=8)


def bolt_ring(r):
    def fn(f):
        c = (f.w - 1) / 2
        for k in range(8):
            a = math.pi * (k + .5) / 4
            f.step(round(c + (r - 2) * math.cos(a)), round(c + (r - 2) * math.sin(a)), -3)
        for y in range(f.h):
            for x in range(f.w):
                if math.hypot(x - c, y - c) < r - 4:
                    f.step(x, y, -1)
    return Paint(fn)


def plant():
    m = Plant("chemical-plant", (3, 3), "middle", pose={"work": .3})
    b = m.part("body")
    gr, dk = flat("green"), flat("charcoal")
    slab(b, 1, 1, 95, 95, 3, joint=48)
    b.box((2, 3, 2), (94, 6, 5), concrete(1)), b.box((2, 3, 91), (94, 6, 94), concrete(1))          # bund kerb
    b.box((2, 3, 5), (5, 6, 91), concrete(1)), b.box((91, 3, 5), (94, 6, 91), concrete(1))
    b.box((6, 3, 6), (90, 5, 90), flat("green", -2), up=chequer("green", -2) + Paint(lambda f: [grate("steel", -2).fn(g) or [f.set(x + 38, y, g.px[y][x]) for y in range(f.h) for x in range(9)] for g in (Face(9, f.h, pal=f.pal),)]))
    # distillation column with skirt, platform, caged ladder, overhead line
    c = (27, 5, 28)
    drum(b, c, 12, 8, dk + px(None, 2, "charcoal", -3, 3, 4), n=12)
    drum(b, (27, 13, 28), 11, 92, clad(), n=14, on={3: clad() + px(None, 62, "steel", -2, 4, 5)})
    for y in (36, 78):
        disc(b, (27, y, 28), 13, 2, flat("steel", -1), n=14)
    dome(b, (27, 105, 28), 11, flat("alu", 0), ((0, 2), (3, 2), (6, 1)))
    platform(b, (27, 0, 28), 11, 19, 66)
    for x, z in ((14, 28), (39, 28)):
        with b.rotated("z", 42 if x < 20 else -42, (x + 1, 66, z)):
            b.box((x, 50, z - 1), (x + 2, 66, z + 1), dk)
    rungs(b, 22, 48, 5, 84, "south", 9)
    m.part("beacon").box((26, 110, 27), (28, 113, 29), flat("red", 0), glow=True)
    pipe(b, [(38, 98, 26), (43, 98, 26), (43, 20, 26), (43, 20, 60)], 4, galv(), flat("steel", 0))
    # reactor on legs, agitator drive on a bridge
    r = (66, 17, 62)
    for x, z in ((51, 47), (76, 47), (51, 72), (76, 72)):
        b.box((x, 5, z), (x + 5, 26, z + 5), dk), b.box((x - 1, 5, z - 1), (x + 6, 6, z + 6), flat("steel", -2))
    cone(b, (66, 11, 62), 8, 18, 7, gr, 16)
    vessel = gr + weld_h(13) + weld_v(0)
    drum(b, r, 20, 32, vessel, n=16, on={12: gr + bars(2, x=None, y=5, w=2, h=8) , 13: gr + text("R1", None, 6) + weld_h(16), 14: gr + px(None, 6, "steel", 1, 4, 5) + px(None, 7, "charcoal", -3, 2, 3)})
    disc(b, (66, 47, 62), 22, 2, flat("steel", -1) + bolt_ring(21), n=16), disc(b, (66, 49, 62), 22, 2, gr, n=16)
    dome(b, (66, 51, 62), 19, gr, ((0, 3), (4, 2), (9, 2)))
    b.box((59, 58, 55), (73, 62, 69), dk, up=dk + bolts(1, "steel"))
    drum(b, (66, 62, 62), 5, 6, flat("steel", -1), n=8)
    motor(b, (66, 72, 62), 6, 17, "y")
    sh = m.part("agitator", anim=anim("spin", (66, 0, 62), (0, 1, 0), "work", scale=360, rate=2))
    sh.box((61, 68, 60), (71, 71, 64), flat("safety", -1)), sh.box((64, 68, 57), (68, 71, 67), flat("safety", -1))
    for x, z in ((58, 54), (72, 54), (58, 68), (72, 68)):
        b.box((x, 62, z), (x + 2, 73, z + 2), dk)
    b.box((57, 72, 53), (75, 74, 71), dk)
    drum(b, (54, 53, 52), 3, 7, flat("steel", 0), n=8, cap=flat("steel", 1)), drum(b, (80, 53, 70), 2, 9, flat("steel", 0), n=6, cap=flat("signal", 0))
    # receiver drum on saddles
    for z in (58, 78):
        b.box((12, 5, z), (32, 17, z + 4), dk)
    drum(b, (22, 22, 52), 10, 36, gr + seam_h(10, 25, d=-1), "z", n=12, on={0: gr + weld_h(12, 24)})
    for z0, t, r1 in ((88, 2, 10), (50, 2, 10)):
        disc(b, (22, 22, z0), r1, t, gr, "z", n=12)
    disc(b, (22, 22, 90), 5, 1, flat("green", 1), "z", n=8)
    drum(b, (22, 32, 62), 4, 5, gr, n=8, cap=flat("steel", 0)), pipe(b, [(20, 32, 76), (20, 40, 76), (45, 40, 76)], 3, galv(), flat("steel", 0))
    b.box((31, 20, 68), (33, 31, 70), flat("charcoal", -1), east=flat("glass", 2))                       # level glass
    # pump set and panel
    b.box((60, 5, 14), (88, 8, 30), concrete(0))
    motor(b, (62, 15, 22), 5, 13, "x"), drum(b, (76, 15, 22), 6, 7, gr, "x", cap=flat("green", 1))
    pipe(b, [(78, 20, 21), (78, 30, 21), (78, 30, 44)], 3, galv(), flat("steel", 0))
    handwheel(b, (80, 33, 34), "y", 4), b.box((79, 32, 33), (81, 34, 35), flat("steel", 0))
    cabinet(b, (54, 5, 8), (66, 33, 14), "green", "north", 0)
    for x in (16, 80):
        nozzle(b, x, 1, "n"), nozzle(b, x, 95, "s")
    rail(b, 89, 34, 89, 84, 5)
    return m


def refinery():
    m = Plant("oil-refinery", (5, 5), "middle", pose={"work": .3})
    b = m.part("body")
    gr, dk = flat("green"), flat("charcoal")
    slab(b, 1, 1, 159, 159, 4, joint=53)
    b.box((6, 4, 6), (154, 5, 154), concrete(-1), up=concrete(-1, 0) + Paint(lambda f: [f.step(x, y, -5) for x in range(f.w) for y in (72, 73)] and None))
    # main fractionator
    X, Z = 46, 52
    drum(b, (X, 4, Z), 19, 14, dk + rivet_row(3, 5), n=12)
    drum(b, (X, 18, Z), 17, 62, clad(), n=14)
    cone(b, (X, 80, Z), 17, 13, 7, clad(-1), 14)
    drum(b, (X, 87, Z), 13, 48, clad(), n=14)
    dome(b, (X, 135, Z), 13, flat("alu", 0), ((0, 2), (5, 2)))
    platform(b, (X, 0, Z), 17, 27, 66), platform(b, (X, 0, Z), 13, 21, 112)
    rungs(b, X - 5, Z + 29, 5, 84, "south", 9), rungs(b, X - 5, Z + 16, 68, 130, "south", 9)
    for q in (-22, 18):
        for zz in (-23, 19):
            b.box((X + q, 5, Z + zz), (X + q + 4, 66, Z + zz + 4), dk + weld_h(20, 40), only=("north", "south", "east", "west"))
    m.part("light").box((X - 1, 140, Z - 1), (X + 1, 143, Z + 1), flat("red"), glow=True)
    # overhead line down to the receiver
    pipe(b, [(X + 12, 128, Z - 11), (X + 32, 128, Z - 11), (X + 32, 62, Z - 11)], 5, galv())
    # vacuum column, shorter and fatter
    V = (120, 44)
    drum(b, (V[0], 4, V[1]), 14, 22, dk + px(None, 6, "charcoal", -3, 3, 8), n=16)
    cone(b, (V[0], 26, V[1]), 13, 22, 10, gr, 16)
    drum(b, (V[0], 36, V[1]), 22, 40, gr + weld_h(14, 28) + weld_v(0), n=20, on={13: gr + text("V2", None, 8) + weld_h(28), 12: gr + bars(2, x=None, y=7, w=2, h=9), 14: gr + px(None, 10, "steel", 0, 5, 6) + px(None, 11, "charcoal", -3, 3, 4)})
    disc(b, (V[0], 74, V[1]), 23, 2, flat("green", -1), n=16)
    cone(b, (V[0], 76, V[1]), 22, 10, 8, gr, 16)
    drum(b, (V[0], 84, V[1]), 10, 16, clad(), n=12), dome(b, (V[0], 100, V[1]), 10, flat("alu"), ((0, 2), (4, 1)))
    platform(b, (V[0], 0, V[1]), 10, 17, 84)
    rungs(b, V[0] - 4, V[1] + 24, 5, 102, "south", 9)
    # fired heater: a refractory box with a stack, burners glowing under it
    hx = flat("charcoal", 0) + rib_v(12, 26, w=2) + rib_h(20, w=1)
    for x in (100, 142):
        for z in (100, 142):
            b.box((x, 5, z), (x + 5, 18, z + 5), dk)
    b.box((98, 18, 98), (150, 54, 150), flat("charcoal"), south=hx + panel(32, 4, 14, 11) + text("H1", 6, 5) + bars(2, x=16, y=4, w=2, h=8), north=hx, east=hx, west=hx, down=flat("firebrick", -2) + emit(px(None, None, "ember", 0, 30, 30)))
    m.part("burners").box((108, 13, 108), (140, 17, 140), emit(ribbed("ember", (0, -1, 0, -2, -1, -2), 0)), only=("north", "south", "east", "west"), solid=False)
    b.box((104, 54, 104), (144, 64, 144), flat("charcoal", 1), side=flat("charcoal", 1) + louvre(6, 3, 28, 6), up=flat("charcoal", 0))
    cone(b, (124, 64, 124), 18, 8, 8, dk, 10)
    drum(b, (124, 72, 124), 8, 52, flat("alu", -1) + seam_h(16, 32) + Paint(lambda f: [f.set(x, y, T("safety" if (y // 6) % 2 else "stencil", -1)) for y in range(4, 10) for x in range(f.w)]) , n=10)
    disc(b, (124, 122, 124), 9, 3, flat("rubber", -3), side=flat("steel", -1), n=10)
    # exchangers: two stacked shells, channel heads to the south
    for y in (18, 40):
        for z in (104, 136):
            b.box((10, y - 13 if y < 20 else y - 11, z), (30, y, z + 4), dk)
        drum(b, (20, y, 94), 9, 54, gr + seam_h(9, 45, d=-1), "z", n=10)
        disc(b, (20, y, 146), 11, 3, flat("steel", -1), "z", n=10, under=False), disc(b, (20, y, 149), 10, 5, gr, "z", n=10, under=False)
    pipe(b, [(18, 48, 104), (18, 58, 104), (40, 58, 104), (40, 58, 74)], 4, galv(), flat("steel", 0))
    # overhead receiver on a steel frame between the columns
    for x in (64, 88):
        for z in (92, 130):
            b.box((x, 5, z), (x + 4, 50, z + 4), dk)
    b.box((62, 48, 90), (94, 51, 136), dk, up=grate("steel", -1))
    drum(b, (78, 62, 96), 10, 34, gr + weld_h(16), "z", n=10), disc(b, (78, 62, 130), 10, 2, gr, "z", n=10), disc(b, (78, 62, 94), 10, 2, gr, "z", n=10)
    for z in (100, 122):
        b.box((69, 51, z), (87, 56, z + 3), dk)
    pipe(b, [(76, 62, 41), (76, 78, 41), (76, 78, 108), (76, 70, 108)], 5, galv())
    rail(b, 62, 135, 94, 135, 51), rail(b, 93, 91, 93, 135, 51), rail(b, 62, 91, 62, 135, 51)
    # pumps under the frame
    for z in (100, 116):
        b.box((60, 5, z - 6), (92, 8, z + 6), concrete(1))
        motor(b, (62, 14, z), 5, 14, "x"), drum(b, (78, 14, z), 6, 7, gr, "x", cap=flat("green", 1))
    # connections, as the plot plan has them
    for x in (16, 80, 144):
        nozzle(b, x, 1, "n")
    for x in (48, 112):
        nozzle(b, x, 159, "s")
    pipe(b, [(14, 10, 14), (14, 10, 44), (30, 10, 44)], 5, galv()), pipe(b, [(78, 10, 14), (78, 10, 44), (98, 10, 44), (98, 24, 44)], 5, galv())
    pipe(b, [(142, 10, 14), (142, 10, 40), (133, 10, 40)], 5, galv())
    pipe(b, [(46, 10, 146), (46, 10, 82)], 5, galv()), pipe(b, [(110, 10, 146), (110, 10, 92), (94, 10, 92)], 5, galv())
    cabinet(b, (134, 5, 72), (152, 37, 82), "green", d=0)
    return m


def models():
    return [plant(), refinery()]
