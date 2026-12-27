"""Furnaces: a masonry shaft kiln, then an electric arc furnace."""
from rig import *


def soot(y0, h, x0=0, w=999, d=2):
    """Smoke stain rising from an opening, fading upward."""
    return Paint(lambda f: [f.step(x, y, -d if y > y0 + h // 2 else -d + 1) for y in range(max(0, y0), min(f.h, y0 + h))
                            for x in range(max(0, x0 + abs(hash_(x0, y) % 3)), min(f.w, x0 + w - hash_(y, 3) % 3))])


def blaze(w, h):
    """Burning fuel seen through a mouth: dark roof, flame, coals."""
    def fn(f):
        for x in range(f.w):
            top = 3 + hash_(x // 2, 5) % 4
            for y in range(f.h):
                if y < top - 2:
                    f.set(x, y, T("firebrick", -4))
                elif y < top:
                    f.set(x, y, T("ember", -1) + (1,))
                else:
                    k = hash_(x // 2, y // 2, 8) % 5 + (y - top) // 3
                    f.set(x, y, (("fire", min(2, k // 2)) if y < f.h - 3 else ("ember", 2 - k % 2)) + (1,))
    return Paint(fn)


def stone():
    m = Plant("stone-furnace", (2, 2), "early")
    b = m.part("body")
    st, ox, iron = stonework(), flat("oxide"), flat("cast")
    b.box((2, 0, 2), (62, 4, 62), stonework(-1, 20, 4), up=stonework(0, 14, 12))
    b.box((5, 4, 5), (59, 32, 48), st, up=stonework(0, 14, 12), south=firebrick(-1))
    b.box((5, 4, 48), (22, 32, 58), st, up=stonework(0, 14, 12), east=firebrick(-1))                # mouth cheeks
    b.box((42, 4, 48), (59, 32, 58), st, up=stonework(0, 14, 12), west=firebrick(-1))
    lint = flat("stone", 1) + Paint(lambda f: (seam_v(6, 14, d=-3).fn(f), soot(2, 6, 0, 99, 2).fn(f)))
    b.box((22, 24, 48), (42, 32, 58), st, south=lint, up=stonework(0, 14, 12), down=firebrick(-2))
    b.box((22, 4, 48), (42, 7, 59), flat("cast", 0), up=machined(-3))                                # hearth plate
    fire = m.part("fire")
    fire.box((22, 7, 50), (42, 24, 51), blaze(20, 17), only=("south",), solid=False)
    b.box((20, 24, 58), (44, 26, 59), iron)                                                        # iron lintel bar, door on its hinge
    door_ = iron + rib_h(3, 12, w=1) + rib_v(5, w=1)
    b.box((43, 7, 58), (44, 23, 63), door_, only=("east", "west", "up", "south"))
    b.box((7, 4, 58), (16, 9, 63), iron, up=flat("rubber", -1) + Paint(lambda f: [f.step(x, y, hash_(x, y) % 4 - 1) for y in range(f.h) for x in range(f.w)]))   # fuel tub
    for y in (13, 27):                                                                             # tie bands round the hearth
        b.box((4, y, 4), (60, y + 1, 47), iron, only=("east", "west", "north", "up", "down"))
    # cased shaft
    c = (32, 32, 29)
    sh = ox + rivet_row(4, 4, 1) + rivet_row(-5, 4, 1) + weld_v(0)
    drum(b, c, 23, 22, sh, on={k: sh + soot(8, 14) for k in (11, 12, 13)})
    disc(b, (32, 32, 29), 25, 2, flat("cast", 1), under=False), disc(b, (32, 43, 29), 24, 2, iron, under=False)
    cone(b, (32, 54, 29), 23, 10, 12, ox + rivet_row(-3, 4, 1), 16)
    disc(b, (32, 53, 29), 24, 2, iron, under=False)
    st_ = ox + rivet_col(0, 5) + soot(0, 9, 0, 99, 3)
    drum(b, (32, 65, 29), 8, 26, st_, n=12)
    disc(b, (32, 74, 29), 9, 1, iron), disc(b, (32, 89, 29), 10, 3, iron + soot(0, 9))
    glow = m.part("throat")
    glow.box((26, 92, 23), (38, 93, 35), round_cut(flat("rubber", -3) + emit(at(3, 3, 6, 6, flat("ember", -1) + px(1, 1, "ember", 0, 4, 4)))), only=("up",), solid=False)
    # charging chute and its door, damper chain
    with b.rotated("z", -38, (52, 50, 29)):
        b.box((44, 46, 21), (62, 48, 37), machined(-3), up=machined(-2))
        b.box((44, 48, 21), (62, 52, 23), iron), b.box((44, 48, 35), (62, 52, 37), iron)
    b.box((49, 32, 24), (52, 42, 34), iron)
    plate = ox + bars(1, x=3, y=3, w=2, h=7) + text("K1", 7, 4) + bolts(1)
    b.box((23, 38, 52), (41, 50, 54), ox, south=plate)
    b.box((14, 66, 28), (24, 67, 29), iron), b.box((14, 40, 28), (15, 66, 29), flat("steel", -3))
    return m


def electric():
    m = Plant("electric-furnace", (3, 3), "middle", pose={"work": .3})
    b = m.part("body")
    ox, dark = flat("oxide"), flat("charcoal")
    slab(b, 1, 1, 95, 95, 4, joint=48)
    b.box((14, 4, 84), (74, 5, 94), concrete(-1), up=concrete(-1) + hazard(0, 0, 60, 2) + soot(3, 9, 18, 24, 3))
    # cradle rockers and platform
    for x in (22, 60):
        beam(b, (x, 4, 24), (x + 6, 12, 80))
    b.box((12, 12, 20), (78, 16, 84), dark, up=chequer("charcoal"))
    c = (44, 16, 52)
    shell = ox + rib_v(5, w=1) + weld_h(20) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h - 9, f.h) for x in range(f.w)])
    plated = ox + rib_v(5, w=1) + weld_h(20)
    drum(b, c, 29, 30, shell, on={14: plated + bars(3, x=1, y=6, w=2, h=8, gap=1), 16: plated + warning(4, 8)}, n=20)
    disc(b, (44, 24, 52), 30, 3, dark, side=dark + rivet_row(1, 5, 2, 1), n=20, under=False)       # cooling ring
    disc(b, (44, 44, 52), 31, 3, flat("charcoal", 1), n=20)
    # roof: water-cooled ring, refractory delta
    cone(b, (44, 47, 52), 29, 17, 7, ox + rib_v(None, w=1), 16)
    delta = m.part("roof")

    def heat(f):
        firebrick(-1).fn(f)
        for y in range(f.h):
            for x in range(f.w):
                for ex, ey in ((17, 7), (9, 21), (25, 21)):
                    r = math.hypot(x - ex, y - ey)
                    if r < 5.4:
                        f.set(x, y, ("fire", 1, 1) if r < 4.9 else ("fire", 0, 1))
                    elif r < 7 + hash_(x, y) % 2:
                        f.set(x, y, ("ember", 2 if r < 6.6 else 1, 1))
    delta.box((27, 53, 35), (61, 54, 69), round_cut(Paint(heat)), only=("up",), solid=False)
    # gantry and electrode arms
    gx = flat("oxide", 0)
    for x in (28, 54):
        b.box((x, 4, 5), (x + 8, 78, 15), gx, south=gx + rib_v(3, w=1) + weld_h(30), east=gx + panel(2, 8, 6, 18, False))
        b.box((x - 2, 4, 3), (x + 10, 7, 17), dark)
    b.box((26, 78, 3), (64, 88, 17), gx, south=gx + rivet_row(2, 6) + text("ARC 40T", None, 3), up=gx + bars(3, x=4, y=2) + panel(18, 2, 14, 9))
    for i, (x, z) in enumerate(((44, 42), (36, 56), (52, 56))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=5, rate=1, offset=-3 + i, wave="tri"))
        el = flat("graphite", 0) + seam_h(17) + Paint(lambda f: [f.set(x, y, ("arc", 1, 1) if y == f.h - 1 else ("fire", 1, 1)) for y in range(f.h - 3, f.h) for x in range(f.w)])
        drum(e, (x, 53, z), 4, 38, el, n=8, cap=flat("graphite", 1))
        e.box((x - 6, 74, z - 6), (x + 6, 80, z + 6), dark, up=flat("charcoal", 1) + bolts(1, "steel"), side=dark + px(1, 2, "copper", 0, 10, 2))
        e.box((x - 3, 75, 12), (x + 3, 80, z - 6), gx, up=gx + px(1, 0, "copper", 0, 1, 99) + px(4, 0, "copper", 0, 1, 99))
        e.box((x - 4, 70, 15), (x + 4, 84, 19), dark)
    # fume elbow: roof to duct
    fume = galv(-1) + seam_h(6, 12)
    drum(b, (24, 50, 40), 6, 20, fume, n=10)
    drum(b, (6, 70, 40), 6, 24, galv(-1) + seam_h(8, 16), "x", n=10, cap=flat("galv", -2))
    disc(b, (24, 62, 40), 7, 2, flat("steel", -1), n=10)
    drum(b, (10, 4, 40), 6, 72, galv(-1) + seam_h(12, 24, 36, 48, 60), n=10, cap=flat("galv", 0))
    b.box((3, 4, 33), (17, 8, 47), dark)
    # transformer vault
    v = ox
    b.box((71, 4, 4), (93, 50, 40), v, south=v + door(4, -1, 14, 32) + warning(None, 3), east=v + louvre(4, 6, 28, 12) + panel(4, 22, 28, 18), north=v + louvre(3, 8, 16, 12), up=v + panel(3, 22, 16, 12))
    b.box((69, 50, 2), (95, 52, 42), flat("charcoal", 1))
    for z in (8, 16, 24):
        drum(b, (82, 52, z + 2), 2, 10, porcelain(), n=6, cap=flat("copper", 0))
        with b.rotated("z", 63, (82, 62, z + 2)):
            b.box((81, 62, z + 1), (83, 84, z + 3), flat("rubber", 1))
    # tapping spout and slag side
    with b.rotated("x", 14, (44, 28, 78)):
        b.box((37, 26, 78), (51, 34, 92), dark, up=firebrick(-1) + emit(px(5, 0, "fire", -1, 4, 14)), side=ox)
    spill = m.part("tap")
    spill.box((43, 17, 86), (46, 25, 87), emit(flat("fire", -1)), only=("south", "east", "west"))
    b.box((36, 5, 81), (52, 17, 94), flat("cast", 0), up=flat("cast", -2) + emit(px(None, None, "fire", 0, 11, 6)), side=flat("cast", 0) + rib_h(1, 7, w=1))   # ladle
    cabinet(b, (80, 4, 74), (93, 30, 84), lamp="go")
    rail(b, 77, 20, 77, 84, 16), rail(b, 12, 48, 12, 84, 16)
    return m


def models():
    return [stone(), electric()]
