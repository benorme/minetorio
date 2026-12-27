"""Assemblers: a straight-side power press with roller feed tables, from three
generations of press shop. Tier 1 mechanical (cast frame, open flywheel, flat
belt), tier 2 hydraulic (welded frame, cylinder, oil unit on the crown), tier 3
servo-electric (sealed housings, twin drives, light curtain)."""
from rig import *


def table(p, x0, z0, x1, z1, y, m="charcoal", bright=0):
    """A roller feed table: side channels, rollers, legs, open underneath."""
    p.box((x0, y - 4, z0), (x0 + 3, y + 1, z1), flat(m, 1))
    p.box((x1 - 3, y - 4, z0), (x1, y + 1, z1), flat(m, 1))
    p.box((x0 + 3, y - 3, z0 + 1), (x1 - 3, y, z1), flat(m, -1), up=rollers(bright))
    out = z1 - 4 if z1 > 48 else z0 + 1
    for x in (x0, x1 - 3):
        p.box((x, 4, out), (x + 3, y - 4, out + 3), flat(m, 0))
        p.box((x - 1, 4, out - 1), (x + 4, 5, out + 4), flat("steel", -2))
    p.box((x0 + 3, 9, out + 1), (x1 - 3, 11, out + 2), flat(m, -1))


def am2():
    m = Plant("assembling-machine-2", (3, 3), "middle", pose={"work": .3})
    b = m.part("body")
    blue, dark = flat("blue"), flat("charcoal")
    slab(b, 2, 2, 94, 94, 4, [(5, 26), (5, 68), (89, 26), (89, 68)], 46)
    # bed: a welded box on two beams
    beam(b, (4, 4, 28), (92, 10, 35))
    beam(b, (4, 4, 61), (92, 10, 68))
    front = dark + panel(4, 4, 16, 13) + panel(24, 4, 28, 13) + panel(56, 4, 16, 13) + nameplate(33, 7, 10, 5) + hazard(16, 0, 44, 2)
    b.box((10, 9, 25), (86, 30, 71), dark, south=front, north=front, east=dark + louvre(6, 5, 20, 11) + panel(30, 4, 12, 13), west=dark + panel(6, 4, 34, 13))
    b.box((8, 28, 23), (88, 31, 73), flat("charcoal", 1))                         # bed cap plate
    table(b, 26, 74, 70, 93, 27)
    table(b, 26, 3, 70, 22, 27)
    b.box((28, 31, 30), (68, 34, 66), machined(-1), up=machined(0) + slots())      # bolster
    b.box((36, 34, 38), (60, 38, 58), machined(0), up=machined(1) + panel(4, 4, 16, 12, False))   # lower die
    # uprights: box columns with machined guide ways inside
    for x0, x1, inner in ((14, 28, "east"), (68, 82, "west")):
        side = blue + panel(3, 9, 8, 16) + weld_h(3, 30)
        way = blue + px(6, 0, "steel", 1, 3, 36) + px(9, 0, "steel", -3, 1, 36) + px(23, 0, "steel", 1, 3, 36) + px(26, 0, "steel", -3, 1, 36)
        b.box((x0, 31, 32), (x1, 67, 64), blue + panel(6, 8, 20, 18), south=side, north=side, **{inner: way})
        b.box((x0 - 2, 31, 30), (x1 + 2, 33, 66), flat("blue", -1))                # foot flange
    # crown
    face = blue + weld_v(17, 62) + louvre(24, 8, 32, 12) + bars(2, x=4, y=5) + text("PH2", 4, 17) + panel(65, 5, 12, 15) + rib_h(-3) + warning(-5, -7)
    end = blue + rib_v(12, 34) + panel(17, 6, 14, 14)
    b.box((8, 67, 24), (88, 92, 72), blue, south=face, north=blue + weld_v(17, 62) + panel(24, 6, 32, 14) + rib_h(-3), east=end, west=end,
          up=blue + weld_v(17, 62) + bars(2, x=4, y=-4), down=flat("blue", -1) + lit(None, 6, "lamp", 26, 2) + lit(None, -6, "lamp", 26, 2))
    b.box((6, 66, 22), (90, 68, 74), flat("blue", -1))
    b.box((6, 91, 22), (90, 93, 74), blue, up=blue + weld_v(19, 64) + bars(2, x=5, y=-5))
    # on the crown: cylinder, oil unit, lines
    drum(b, (48, 93, 48), 12, 15, flat("charcoal", 1), cap=None)
    disc(b, (48, 93, 48), 15, 3, flat("charcoal", 0))
    disc(b, (48, 106, 48), 14, 3, flat("charcoal", 1), side=flat("steel", -1))
    disc(b, (48, 109, 48), 6, 2, machined(0))
    tank = flat("blue", 0)
    b.box((13, 95, 32), (29, 108, 66), tank, south=tank + px(4, 3, "glass", 2, 2, 7) + px(3, 3, "steel", 0, 1, 7), east=tank + rib_v(10, 22), west=tank + rib_v(10, 22), up=tank + panel(3, 18, 10, 12))
    b.box((14, 93, 34), (28, 95, 38), dark), b.box((14, 93, 60), (28, 95, 64), dark)
    drum(b, (21, 108, 40), 3, 3, flat("steel", 0), cap=flat("steel", 1))                 # filler cap
    motor(b, (74, 100, 32), 6, 22, "z")
    drum(b, (74, 100, 54), 4, 7, flat("steel", -1), "z", cap=flat("steel", 0))           # pump
    pipe(b, [(72, 98, 61), (72, 98, 65), (47, 98, 65), (47, 98, 60)], 3)
    pipe(b, [(29, 97, 47), (34, 97, 47)], 3, flange=flat("steel", -1))
    pipe(b, [(72, 101, 55), (59, 101, 55)], 2, flat("copper"))
    # riser from the coolant tank, control desk, ladder
    ct = flat("charcoal", 1)
    b.box((5, 4, 76), (22, 24, 92), ct, south=ct + px(3, 4, "glass", 2, 2, 11) + panel(7, 3, 9, 13), up=ct + panel(2, 2, 12, 11))
    pipe(b, [(9, 24, 74), (9, 98, 74), (9, 98, 60), (13, 98, 60)], 3)
    b.box((8, 50, 73), (13, 52, 78), flat("steel", -1))
    cabinet(b, (76, 4, 80), (91, 26, 91), lamp=None)
    with b.rotated("x", 28, (84, 26, 91)):
        b.box((76, 26, 79), (91, 28, 91), flat("charcoal", 1), up=flat("steel", -2) + lit(2, 2, "amber", 2, 1) + lit(6, 2, "go", 2, 1) + px(10, 2, "signal", 0, 3, 3) + px(2, 6, "ink", 0, 11, 1) + px(2, 8, "ink", 0, 7, 1))
    rungs(b, 91, 44, 4, 108, "east", 8)
    for y in (30, 60, 88):
        b.box((88, y, 45), (91, y + 1, 46), flat("steel", -1)), b.box((88, y, 50), (91, y + 1, 51), flat("steel", -1))
    rail(b, 6, 22, 90, 22, 93), rail(b, 89, 23, 89, 43, 93), rail(b, 89, 53, 89, 73, 93), rail(b, 6, 23, 6, 73, 93), rail(b, 7, 73, 89, 73, 93)
    # moving slide
    ram = m.part("ram", anim=stroke(9))
    sl = flat("charcoal", 1) + rib_h(3) + rib_v(10, 34) + text("120T", None, 9)
    ram.box((29, 52, 34), (67, 66, 62), flat("charcoal", 1), south=sl, north=sl)
    ram.box((36, 47, 38), (60, 52, 58), machined(0))
    for x in (38, 58):
        drum(ram, (x, 66, 48), 3, 14, machined(2, True), n=8)
    return m


def am1():
    m = Plant("assembling-machine-1", (3, 3), "early", pose={"work": .3})
    b = m.part("body")
    blue, iron = flat("blue"), flat("cast")
    slab(b, 3, 5, 95, 91, 5, [(8, 24), (8, 68), (62, 24), (62, 68)], 44, -1)
    # cast bed on splayed feet
    b.box((10, 5, 26), (74, 9, 70), flat("cast", -1), up=flat("cast", 0) + rivet_row(2, 9, 4, 1))
    b.box((14, 9, 29), (70, 27, 67), iron, south=iron + rib_v(12, 41) + nameplate(None, 5, 15, 7) + px(3, 7, "cast", -3, 6, 6),
          east=iron + rib_v(9, 27), west=iron + rib_v(9, 27), north=iron + rib_v(12, 41))
    b.box((11, 27, 26), (73, 31, 70), flat("cast", 1))
    for z0, z1, q0, q1 in ((70, 91, 74, 86), (5, 26, 10, 22)):                      # cast feed tables on a pedestal
        b.box((26, 23, z0), (58, 28, z1), flat("cast", 1), up=machined(-1) + slots(5), side=flat("cast", 0) + rib_h(1, w=1))
        b.box((34, 9, q0), (50, 23, q1), iron, south=iron + rib_v(4, 10, w=1), north=iron + rib_v(4, 10, w=1))
        b.box((30, 5, q0 - 2), (54, 9, q1 + 2), flat("cast", -1))
    b.box((26, 31, 32), (58, 34, 64), machined(-2), up=machined(-1) + slots(5))
    b.box((33, 34, 40), (51, 38, 56), machined(-1), up=machined(0))
    # cast uprights, ribbed at the edges, with bright gibs
    for x0, x1, inner in ((14, 26, "east"), (58, 70, "west")):
        side = blue + rib_v(1, 9, w=1) + rivet_col(6, 7, 4)
        gib = blue + px(9, 0, "steel", 0, 3, 40) + px(12, 0, "steel", -3, 1, 40) + px(20, 0, "steel", 0, 3, 40) + px(23, 0, "steel", -3, 1, 40)
        b.box((x0, 31, 32), (x1, 62, 64), blue + rib_v(4, 26) + rivet_row(3, 5) + rivet_row(-4, 5), south=side, north=side, **{inner: gib})
        b.box((x0 - 2, 31, 30), (x1 + 2, 34, 66), flat("blue", -1), up=flat("blue", 0) + rivet_row(1, 6))
    # crown: a deep casting, waisted under two crank bearings
    f = blue + rib_h(2, w=1) + rib_h(-3, w=1) + rivet_row(4, 6, 3) + bars(1, x=5, y=7, h=9) + text("ML1", 9, 9)
    f = f + nameplate(None, 7, 15, 7, "steel") + lit(None, -1, "lamp", 9, 1)
    b.box((8, 62, 27), (76, 80, 69), blue, south=f, north=blue + rib_h(2, w=1) + rib_h(-3, w=1) + rivet_row(4, 6, 3),
          east=blue + rib_v(9, 30) + rivet_row(4, 6), west=blue + rib_v(9, 30) + rivet_row(4, 6), up=blue + rivet_row(2, 6, 3) + rivet_row(-3, 6, 3) + bars(1, x=4, y=-5, w=3, h=10))
    for x in (13, 65):
        for z in (32, 60):
            drum(b, (x + 3, 80, z + 2), 3, 4, flat("steel", -2), n=6, cap=flat("steel", 0))      # tie-rod nuts
    for x in (22, 54):                                                             # plummer blocks
        b.box((x, 80, 38), (x + 10, 84, 58), flat("blue", -1))
        b.box((x, 84, 41), (x + 10, 92, 55), blue, south=blue + px(2, 2, "steel", -1), up=blue + px(4, 6, "copper", 1, 2, 2))
        b.box((x + 1, 92, 43), (x + 9, 95, 53), flat("blue", 1))
        b.box((x + 4, 95, 47), (x + 6, 98, 49), flat("copper", 0))                 # oil cup
    # floor motor and flat belt
    b.box((76, 5, 70), (92, 8, 88), flat("timber", 0))
    motor(b, (74, 16, 79), 7, 13, "x", "cast")
    drum(b, (87, 16, 79), 4, 5, machined(-2), "x", cap=flat("steel", -1))
    for z0, ang in ((82, 33), (69, 26)):
        with b.rotated("x", -ang, (88, 16, z0)):
            b.box((88, 16, z0), (91, 78 if ang == 33 else 74, z0 + 1), flat("rubber", 1), side=flat("rubber", 0))
    # crank, wheel and connecting rod
    w = m.part("flywheel", anim=anim("spin", (80, 88, 48), (1, 0, 0), "work", scale=120))
    drum(w, (18, 88, 48), 4, 74, machined(0), "x", n=8, cap=flat("steel", -1))
    drum(w, (37, 90, 48), 8, 12, flat("cast", 1), "x", cap=flat("cast", 0))
    drum(w, (86, 88, 48), 24, 6, machined(-2, m="cast"), "x", n=20)
    w.box((86, 64, 24), (92, 112, 72), spokes("cast", 1, 4, 6, 6, 2.2), only=("east", "west"), solid=False)
    w.box((87, 66, 26), (91, 110, 70), spokes("cast", -1, 4, 6, 6, 2.2), only=("east", "west"), solid=False)
    ram = m.part("ram", anim=stroke(8))
    ram.box((27, 47, 34), (57, 60, 62), flat("cast", 1), south=flat("cast", 1) + rib_v(5, 23, w=1) + rib_h(9, w=1), north=flat("cast", 1) + rib_v(5, 23, w=1))
    ram.box((33, 43, 40), (51, 47, 56), machined(-1))
    ram.box((38, 60, 42), (48, 64, 54), flat("steel", -2))
    return m


def am3():
    m = Plant("assembling-machine-3", (3, 3), "late", pose={"work": .3})
    b = m.part("body")
    blue, dark, ss = flat("blue"), flat("graphite"), stainless(0)
    slab(b, 1, 16, 95, 80, 3, joint=48), slab(b, 16, 1, 80, 95, 3)
    b.box((6, 3, 21), (90, 7, 75), flat("graphite", -3))                           # recessed kick
    bed = dark + seam_v(28, 58) + px(0, 0, "stainless", 0, 88, 3) + seam_h(3, d=-2)
    b.box((4, 7, 19), (92, 30, 77), dark, south=bed + nameplate(8, 9, 11, 5, "stainless") + louvre(62, 12, 20, 6),
          north=bed, east=flat("graphite") + seam_v(29) + px(0, 0, "stainless", 0, 58, 3) + louvre(34, 10, 18, 9), west=flat("graphite") + seam_v(29) + px(0, 0, "stainless", 0, 58, 3))
    for z0, z1 in ((77, 94), (2, 19)):                                             # belt-through tables in stainless
        b.box((22, 7, z0), (74, 24, z1), ss, up=flat("stainless", -1), south=ss + panel(4, 4, 20, 11, False) + panel(28, 4, 20, 11, False), north=ss + panel(4, 4, 44, 11, False))
        b.box((26, 24, z0), (70, 27, z1), flat("graphite", -1), up=rollers(1, 5))
        b.box((22, 24, z0), (26, 29, z1), stainless(1, True)), b.box((70, 24, z0), (74, 29, z1), stainless(1, True))
    b.box((30, 30, 30), (66, 33, 66), machined(0), up=machined(1) + slots())
    b.box((36, 33, 38), (60, 38, 58), machined(1), up=machined(2) + panel(5, 4, 14, 12, False))
    side = blue + seam_h(12, 24)
    for x0, x1, inner in ((12, 28, "east"), (68, 84, "west")):                     # sealed columns, work light inside
        strip = flat("blue", -1) + lit(8, 3, "led", 2, 30) + lit(-9, 3, "led", 2, 30)
        b.box((x0, 30, 27), (x1, 67, 69), blue + seam_h(12, 24) + seam_v(21), south=side + warning(4, 5), north=side, **{inner: strip})
    # crown: moulded housing over a stainless ledge
    b.box((4, 66, 17), (92, 69, 79), stainless(0, True))
    f = blue + seam_v(28, 59) + bars(3, x=5, y=5) + text("SV3", 5, 15) + panel(63, 5, 20, 12, False) + lit(32, 16, "led", 24, 1)
    b.box((5, 69, 18), (91, 90, 78), blue, south=f, north=blue + seam_v(28, 59) + louvre(33, 6, 22, 9), east=blue + seam_v(20, 40) + louvre(24, 6, 12, 9), west=blue + seam_v(20, 40))
    b.box((8, 90, 21), (88, 94, 75), blue, up=blue + seam_v(26, 53) + bars(3, x=5, y=-5) + panel(28, 38, 14, 12))
    for x, z, h in ((30, 40, 18), (64, 58, 12)):                                   # main servo drive, and the smaller cushion drive
        r = 12 if h > 14 else 9
        disc(b, (x, 94, z), r + 2, 3, stainless(0))
        drum(b, (x, 97, z), r, h, ribbed("graphite", (1, -1, -3)))
        disc(b, (x, 97 + h, z), r + 1, 3, flat("graphite", 1) + Paint(lambda f: [f.step(x_, y_, -2) for y_ in range(f.h) for x_ in range(f.w) if 4 < math.hypot(x_ - (f.w - 1) / 2, y_ - (f.h - 1) / 2) < f.w / 2 - 3 and y_ % 3]), side=stainless(0))
        b.box((x + r - 1, 98, z - 3), (x + r + 5, 106, z + 4), flat("graphite", 1), east=flat("graphite", 1) + px(2, 2, "stencil", -1, 3, 1))
    pipe(b, [(46, 94, 38), (52, 94, 38), (52, 94, 47), (60, 94, 47)], 3, flat("rubber", 1))
    b.box((52, 94, 24), (84, 103, 36), ss, up=ss + mesh(3, 2, 26, 8, "graphite"), south=ss + seam_v(10, 21, d=-2), north=ss + louvre(4, 2, 24, 6))   # drive cooler
    drum(b, (83, 94, 69), 2, 8, stainless(0), n=8)
    s = m.part("status")
    drum(s, (83, 102, 69), 2, 4, flat("go", 0), n=8, cap=flat("go", 0))
    for x in s.boxes:
        x.glow = True
    for x in (14, 79):                                                             # light-curtain posts
        for z in (4, 89):
            e = "east" if x == 14 else "west"
            b.box((x, 3, z), (x + 3, 50, z + 3), stainless(0), **{e: flat("safety", 0) + px(1, 3, "ink", 0, 1, 41) + lit(1, 1, "amber")})
            b.box((x - 1, 3, z - 1), (x + 4, 4, z + 4), flat("graphite", 0))
    b.box((82, 3, 83), (93, 32, 91), dark, south=dark + lit(1, 3, "screen", 9, 8, -1) + lit(2, 4, "screen", 5, 1) + lit(2, 6, "screen", 7, 1) + lit(2, 8, "screen", 4, 2) + px(2, 14, "stainless", 0, 7, 1) + px(8, 17, "signal", 0, 2, 2) + seam_h(20))
    for i, x in enumerate((30, 50)):
        ram = m.part("ram%d" % i, anim=stroke(9, 2, 0 if i == 0 else -5))
        ram.box((x, 52, 32), (x + 16, 65, 64), stainless(0), south=stainless(0) + seam_h(5) + text("A" if i == 0 else "B", None, 7, "ink", 0))
        ram.box((x + 2, 47, 38), (x + 14, 52, 58), machined(1))
    return m


def models():
    return [am1(), am2(), am3()]
