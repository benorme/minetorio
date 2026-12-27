"""Extraction: a continuous-flight-auger drilling rig, and a nodding-donkey
beam pump. Quarry Yellow on a dark skid."""
from rig import *


def flight(f):
    """An auger's flights: bright edge, dark undercut, winding round."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y * 2 + x) % 14
            f.set(x, y, T("steel", 1 if k < 2 else 0 if k < 5 else -2 if k < 9 else -4))


def drill():
    m = Plant("electric-mining-drill", (3, 3), "middle", pose={"work": .3})
    b = m.part("body")
    ye, dark = flat("yellow"), flat("charcoal")
    for x in (3, 81):                                                               # skid beams, deck
        beam(b, (x, 0, 2), (x + 12, 8, 94), "charcoal", 0)
    b.box((15, 3, 60), (81, 8, 66), dark), b.box((15, 3, 88), (81, 8, 93), dark)
    b.box((3, 8, 34), (93, 10, 94), dark, up=chequer("charcoal"))
    b.box((3, 8, 3), (42, 10, 34), dark, up=chequer("charcoal"))
    # collar: casing and spoil hopper at the foot of the mast
    cx, cz = 66, 34
    drum(b, (cx, 0, cz), 13, 12, flat("charcoal", 1) + hazard(0, 0, 99, 4, 4), n=16)
    b.box((cx - 13, 11, cz - 13), (cx + 13, 12, cz + 13), round_cut(flat("ballast", -2) + Paint(lambda f: [f.step(x, y, hash_(x // 2, y // 2) % 4 - 2) for y in range(f.h) for x in range(f.w)]), 6), only=("up",), solid=False)
    with b.rotated("x", -20, (48, 12, 14)):                                         # discharge chute to the north
        b.box((34, 8, 1), (62, 10, 26), machined(-3), up=machined(-2) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if hash_(x // 3, y // 3) % 3 == 0]))
        b.box((32, 8, 1), (34, 14, 26), ye), b.box((62, 8, 1), (64, 14, 26), ye)
    # mast: two box legs tied by lattice, crown, backstays
    H = 118
    leg = ye + weld_h(40, 72) + rib_v(None, w=1)
    for x in (cx - 16, cx + 9):
        b.box((x, 10, 28), (x + 7, H, 40), ye + weld_h(40, 72), south=leg, north=leg, **{"east" if x < cx else "west": ye + px(2, 0, "steel", 0, 2, 999) + px(8, 0, "steel", 0, 2, 999)})
        b.box((x - 2, 10, 26), (x + 9, 13, 42), dark)
    b.box((cx - 9, 24, 28), (cx + 9, H, 29), lattice("yellow", -1, 18, 0, 1), only=("north", "south"), solid=False)
    b.box((cx - 18, H, 24), (cx + 18, H + 9, 44), ye, south=ye + rib_h(1, w=1) + text("D2", 4, 3) + lit(-5, 5, "lamp", 6, 2), up=ye + panel(2, 2, 9, 16) + panel(25, 2, 9, 16), north=ye + rib_h(1, w=1))
    sheave = m.part("sheave", anim=anim("spin", (cx, H + 10, 34), (1, 0, 0), "work", scale=180))
    drum(sheave, (cx - 2, H + 10, 34), 6, 4, flat("steel", -2), "x", n=12, cap=flat("steel", -1) + px(None, None, "charcoal", 0, 4, 4))
    for x in (cx - 15, cx + 11):
        with b.rotated("x", -24, (x + 2, H - 2, 40)):
            b.box((x, 0, 38), (x + 4, H - 4, 42), ye + rib_v(None, w=1))
        b.box((x - 1, 10, 84), (x + 5, 14, 94), dark)
    for y, z in ((44, 73), (78, 57)):
        b.box((cx - 11, y, z), (cx + 11, y + 3, z + 3), ye)
    rungs(b, cx + 16, 30, 10, H, "east", 8, "charcoal")
    # rotary head and auger
    t = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=52, offset=-4, wave="tri"))
    t.box((cx - 9, 84, 26), (cx + 9, 102, 44), dark, south=dark + louvre(3, 4, 12, 8) + px(3, 14, "steel", 0, 2, 2), up=flat("charcoal", 1))
    drum(t, (cx, 102, 35), 5, 10, ribbed("charcoal", (1, -1, -3)), n=10, cap=flat("charcoal", 1))
    drum(t, (cx, 78, 34), 6, 6, flat("steel", 0), n=10, cap=flat("steel", 0))
    a = m.part("auger", parent="head", anim=anim("spin", (cx, 0, 34), (0, 1, 0), "work", scale=360, rate=2))
    drum(a, (cx, 10, 34), 6, 68, Paint(flight), n=8)
    # machine house: engine, radiator, exhaust
    house = ye + seam_v(20) + rib_h(1, w=1)
    b.box((5, 10, 14), (40, 46, 56), ye, east=house + louvre(4, 8, 14, 16) + door(24, -1, 14, 31), west=house + louvre(4, 8, 32, 14) + panel(4, 24, 16, 10), north=ye + mesh(5, 6, 25, 22), south=ye,
          up=ye + seam_v(17) + panel(3, 5, 12, 16) + bars(2, x=22, y=5) + mesh(21, 20, 10, 14))
    b.box((4, 46, 13), (41, 48, 57), ye, up=ye + seam_v(18) + panel(3, 5, 12, 16) + bars(2, x=23, y=5) + mesh(22, 20, 10, 14))
    drum(b, (12, 48, 22), 3, 18, flat("rust", 0), n=8, cap=flat("charcoal", -3))
    drum(b, (30, 48, 21), 5, 7, flat("charcoal", 1) + seam_h(2), n=10, cap=flat("charcoal", 1))
    # driver's cab
    cab = ye + px(0, -9, "yellow", 0, 99, 9)
    b.box((7, 10, 58), (38, 28, 84), ye, south=ye + mesh(6, 10, 19, 5) + text("QX-2", 4, 3), east=ye + seam_v(9) + px(11, 5, "steel", 0, 3, 1), west=ye)
    gl = lambda w: flat("yellow") + window(2, 2, w - 4, 16, mull=0)      # noqa: E731
    b.box((7, 28, 58), (38, 48, 78), ye, east=gl(20), west=gl(20), up=ye)
    with b.rotated("x", -17, (22, 28, 84)):
        b.box((7, 28, 80), (38, 49, 84), ye, south=flat("yellow") + window(2, 2, 27, 16, mull=13), only=("south", "east", "west"), solid=False)
    b.box((5, 48, 57), (40, 50, 82), ye, up=ye + bars(2, x=4, y=4))
    b.box((14, 50, 74), (32, 53, 78), dark, south=dark + lit(2, 0, "lamp", 14, 2))
    # cable reel, handrail
    drum(b, (48, 20, 76), 9, 10, ribbed("rubber", (2, 0, -2)), "x", n=12)
    disc(b, (47, 20, 76), 11, 2, flat("charcoal", 1), "x", n=12), disc(b, (57, 20, 76), 11, 2, flat("charcoal", 1), "x", n=12)
    rail(b, 92, 44, 92, 94, 10), rail(b, 44, 93, 78, 93, 10)
    return m


def pumpjack():
    m = Plant("pumpjack", (3, 3), "middle", pose={"work": .3})
    b = m.part("body")
    ye, dark = flat("yellow"), flat("charcoal")
    slab(b, 22, 2, 74, 94, 5, [(26, 40), (68, 40), (26, 86), (68, 86)], 46)
    for x in (30, 58):
        beam(b, (x, 5, 28), (x + 8, 13, 93))
    b.box((38, 5, 60), (58, 9, 92), dark)
    # samson post: four raking legs to a saddle bearing
    top = 78
    for x, ax in ((31, 9), (61, -9)):
        for z, az in ((36, 10), (62, -10)):
            with b.rotated("x", az, (x, 13, z)):
                b.box((x, 13, z - 2), (x + 4, top - 1, z + 3), ye + rib_v(None, w=1))
    for y in (32, 52):
        s = (y - 13) * .176
        b.box((33, y, round(35 + s)), (63, y + 3, round(35 + s) + 3), ye), b.box((33, y, round(60 - s)), (63, y + 3, round(60 - s) + 3), ye)
    b.box((29, top - 4, 42), (67, top, 55), ye, up=machined(-2))
    b.box((33, top, 45), (38, top + 9, 52), dark), b.box((58, top, 45), (63, top + 9, 52), dark)
    rungs(b, 44, 57, 13, top - 4, "south", 8)
    # gearbox, motor, belt guard
    b.box((38, 13, 66), (58, 33, 84), dark, east=dark + bolts(2) + px(None, 4, "steel", -1, 6, 6), west=dark + bolts(2), up=flat("charcoal", 1) + bolts(2) + panel(6, 5, 8, 7))
    motor(b, (62, 15, 86), 5, 16, "x", "charcoal")
    b.box((58, 13, 62), (61, 26, 92), ye, east=ye + rib_h(3, w=1) + warning(5, 5), solid=True)
    cabinet(b, (24, 5, 82), (33, 30, 92), "yellow", d=0)
    # wellhead
    drum(b, (48, 3, 12), 7, 7, flat("steel", -2), cap=flat("steel", -2), n=12)
    drum(b, (48, 10, 12), 4, 16, flat("steel", -1), n=8)
    for y in (13, 21):
        disc(b, (48, y, 12), 7, 2, flat("steel", 0), n=12)
    pipe(b, [(47, 16, 14), (47, 16, 22), (70, 16, 22), (70, 6, 22)], 3, flat("steel", -1))
    handwheel(b, (56, 18, 12), "x", 4)
    b.box((52, 17, 11), (56, 19, 13), flat("steel", 0))
    drum(b, (48, 26, 12), 3, 5, flat("copper", -1), n=8, cap=flat("steel", 0))
    rail(b, 23, 3, 23, 30, 5), rail(b, 72, 3, 72, 20, 5)
    # walking beam and horsehead
    py = top + 6
    w = m.part("beam", anim=anim("swing", (48, py, 48), (1, 0, 0), "work", scale=24, offset=-12, wave="tri"))
    side = ye + Paint(lambda f: [f.step(x, y, 1 if y in (0, f.h - 2) else -1 if y in (1, f.h - 1) else -1) for y in range(f.h) for x in range(f.w)]) + text("PJ-2", None, 3)
    w.box((44, py + 2, 16), (52, py + 13, 82), ye, east=side, west=side, up=ye + bars(2, x=None, y=30))
    drum(w, (36, py, 48), 4, 24, machined(-1), "x", n=8, cap=flat("steel", -1))
    for k, (z0, z1, y0, y1) in enumerate(((4, 20, -6, 11), (6, 17, -14, -6), (9, 15, -20, -14), (6, 18, 11, 19), (10, 15, 19, 24))):     # curved head from stepped plates
        w.box((43, py + y0, z0), (53, py + y1, z1), ye, up=ye, east=ye + (rib_v(-3, w=1) if k == 0 else NOTHING), west=ye)
    w.box((42, py - 2, 72), (54, py + 6, 80), dark)
    rod = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=17, offset=-8, wave="tri"))
    for x in (45, 50):
        rod.box((x, 44, 9), (x + 1, py + 2, 10), flat("steel", -1))
    rod.box((43, 42, 8), (53, 45, 14), dark), rod.box((47, 22, 11), (49, 48, 13), machined(2))
    # cranks with counterweights, pitman arms
    cr = m.part("crank", anim=anim("spin", (48, 24, 75), (1, 0, 0), "work", scale=360))
    drum(cr, (30, 24, 75), 3, 36, machined(0), "x", n=8)
    wt = flat("charcoal", 1) + rib_h(3, w=1) + bolts(2, "steel")
    for x in (31, 60):
        cr.box((x, 10, 71), (x + 5, 46, 79), ye)
        cr.box((x - 1, 10, 66), (x + 6, 24, 84), flat("charcoal", 1), east=wt, west=wt)
    p = m.part("pitman", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-24, offset=12, wave="tri"))
    for x in (26, 68):
        p.box((x, 18, 74), (x + 3, py + 2, 78), ye, east=ye + rib_v(None, w=1), west=ye + rib_v(None, w=1))
        p.box((x - 1, 18, 72), (x + 4, 28, 80), dark)
    p.box((26, py - 1, 73), (71, py + 3, 79), dark)
    return m


def models():
    return [drill(), pumpjack()]
