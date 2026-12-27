"""Defence: a twin-barrel mounting in an armoured ring, a beam director on a
sealed pedestal, a search radar. Field Drab, plain armour, white stencils."""
from rig import *


def armour(d=0):
    return flat("drab", d)


def gun():
    m = Plant("gun-turret", (2, 2), "early", pose={"aim": .08})
    b = m.part("body")
    dr, dk = armour(), flat("charcoal")
    disc(b, (32, 0, 32), 29, 8, concrete(0), n=16, under=False)
    disc(b, (32, 8, 32), 27, 2, concrete(1), n=16)
    ring = dr + rivet_row(3, 4) + rivet_row(-3, 4) + weld_v(0)
    drum(b, (32, 10, 32), 22, 18, ring, n=16, on={13: dr + rivet_row(3, 4) + rivet_row(-3, 4) + warning(None, 6), 14: ring + bars(1, x=3, y=5, w=2, h=8)})
    disc(b, (32, 26, 32), 23, 3, dk, side=ribbed("steel", (0, -3), -1), n=16)
    b.box((47, 0, 49), (62, 12, 61), flat("drab", -1), up=flat("drab", 0) + panel(1, 1, 13, 10, False), south=flat("drab", -1) + text("20", None, 3))   # ready ammunition
    b.box((3, 0, 51), (15, 8, 61), flat("drab", -1), up=flat("drab", 0) + panel(1, 1, 8, 8, False))
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    disc(t, (32, 29, 32), 19, 3, dk, n=16)
    side = dr + rivet_col(2, 5) + rivet_col(-3, 5) + panel(8, 5, 14, 12) + px(12, 10, "charcoal", -3, 6, 1)
    t.box((12, 32, 22), (18, 54, 54), dr, east=side, west=side), t.box((46, 32, 22), (52, 54, 54), dr, east=side, west=side)
    t.box((18, 32, 40), (46, 52, 54), dr, south=dr + door(None, -1, 14, 18, 1, False) + rivet_row(1, 5))
    t.box((17, 52, 34), (47, 56, 55), dr, up=dr + panel(3, 3, 11, 13) + bars(1, x=-4, y=3, w=2, h=8))
    with t.rotated("x", 30, (32, 33, 13)):                                           # raked shield, slotted for the guns
        sh = dr + rivet_row(1, 5) + px(9, 3, "charcoal", -3, 8, 14) + px(25, 3, "charcoal", -3, 8, 14)
        t.box((11, 33, 13), (53, 58, 16), dr, north=sh, south=armour(-2))
    drum(t, (52, 42, 38), 8, 7, armour(-1) + seam_h(3), "x", n=12, cap=dr + bolts(3) + px(None, None, "steel", 0, 2, 2))      # drum magazines
    drum(t, (5, 42, 38), 8, 7, armour(-1) + seam_h(3), "x", n=12, cap=dr + px(None, None, "steel", 0, 2, 2))
    g = m.part("guns", parent="turret")
    for x in (24, 40):
        drum(g, (x, 44, -14), 2, 44, machined(-2), "z", n=8)
        drum(g, (x, 44, 2), 4, 22, flat("steel", -3) + Paint(lambda f: [f.set(f.w // 2, y, T("steel", -4)) for y in range(2, f.h, 4)] and None), "z", n=8, cap=flat("steel", -2))
        drum(g, (x, 44, -18), 3, 7, flat("steel", -3) + seam_h(2, 4), "z", n=8, cap=flat("rubber", -3))
        g.box((x - 4, 39, 22), (x + 4, 49, 40), dk)
        g.box((x - 1, 37, 6), (x + 1, 39, 26), machined(1))
    t.box((29, 56, 36), (35, 62, 44), dk, north=dk + px(1, 1, "glass", 2, 4, 3))
    return m


def laser():
    m = Plant("laser-turret", (2, 2), "late", pose={"aim": .08})
    b = m.part("body")
    dr, gr, ss = armour(), flat("graphite"), stainless(0)
    slab(b, 1, 1, 63, 63, 3)
    b.box((5, 3, 5), (59, 6, 59), flat("graphite", -3))
    f = dr + seam_v(18, 37, d=-2)
    b.box((4, 6, 4), (60, 26, 60), dr, south=f + bars(3, x=4, y=5, w=2, h=9) + mesh(22, 6, 12, 9, "graphite") + warning(-5, 6), east=f + panel(20, 3, 16, 14, False), west=f + louvre(21, 4, 14, 12), north=f + mesh(22, 6, 12, 9, "graphite"))
    b.box((3, 26, 3), (61, 29, 61), ss, up=flat("drab", 0) + bolts(4) + seam_v(28, d=-1))
    drum(b, (32, 29, 32), 17, 6, ss, n=16), disc(b, (32, 35, 32), 15, 2, gr, n=16)
    for x, z in ((9, 9), (55, 9), (9, 55)):                                           # capacitor pots at the corners
        drum(b, (x, 29, z), 4, 11, gr + px(0, 2, "stainless", 0, 9, 1), n=8, cap=flat("graphite", 1))
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    disc(t, (32, 37, 32), 17, 4, dr, side=dr + seam_h(1, d=-1), n=16)
    for x0, x1, o in ((11, 18, "west"), (46, 53, "east")):                             # fork
        t.box((x0, 39, 21), (x1, 76, 44), dr, **{o: dr + panel(4, 14, 15, 18, False) + seam_h(8, d=-2) + (text("L3", 8, 2) if o == "east" else NOTHING)})
        t.box((x0, 76, 25), (x1, 79, 40), dr)
        disc(t, (x0 - 2 if x0 < 30 else x1, 64, 32), 8, 2, ss, "x", n=12)
    drum(t, (32, 64, 6), 13, 42, flat("graphite", 1) + seam_h(8, 28, d=-2), "z", n=16)
    disc(t, (32, 64, 4), 15, 6, ss, "z", n=16)
    lens = flat("graphite", -3) + Paint(lambda f: [f.set(x, y, ("screen", 2 if math.hypot(x - 9, y - 9) < 4 else 1 if math.hypot(x - 12, y - 12) < 8.5 else 0, 1)) for y in range(f.h) for x in range(f.w) if math.hypot(x - 11.5, y - 11.5) < 11])
    t.box((20, 52, 3), (44, 76, 4), round_cut(lens), only=("north",), solid=False)
    t.box((19, 78, 2), (45, 80, 16), gr), drum(t, (32, 64, 48), 15, 9, ribbed("graphite", (1, -1, -3)), "z", n=16, cap=flat("graphite", 1) + mesh(8, 8, 14, 14, "graphite"))
    t.box((27, 77, 22), (37, 85, 38), dr, north=dr + lit(2, 2, "red", 3, 3) + px(-2, 2, "glass", 2, 2, 3))
    for x in (24, 38):
        pipe(t, [(x, 41, 52), (x, 58, 52)], 3, flat("rubber", 1))
    t.box((22, 39, 46), (42, 44, 56), gr)
    return m


def radar():
    m = Plant("radar", (3, 3), "middle", pose={"work": .06})
    b = m.part("body")
    dr, dk = armour(), flat("charcoal")
    slab(b, 1, 1, 95, 95, 4, [(5, 5), (89, 5), (5, 89), (89, 89)], 48)
    for x in (16, 70):
        beam(b, (x, 4, 14), (x + 10, 10, 82))
    s = dr + rib_v(22, 44, w=2)
    b.box((14, 10, 16), (82, 44, 80), dr, south=s + door(4, -1, 14, 32) + mesh(27, 6, 14, 10) + bars(2, x=52, y=6) + text("RX2", 51, 18), north=s + louvre(26, 6, 16, 14), east=dr + rib_v(20, 42, w=2) + louvre(25, 6, 14, 14) + panel(46, 6, 14, 20), west=dr + rib_v(20, 42, w=2) + panel(3, 6, 14, 20))
    b.box((12, 44, 14), (84, 47, 82), dr, up=chequer("drab") + bars(2, x=5, y=-5, w=3, h=9))
    b.box((16, 3, 80), (32, 7, 90), dk, up=grate("steel", -1))
    for a in ((12, 14, 84, 14), (12, 81, 84, 81), (12, 15, 12, 81), (83, 15, 83, 60)):
        rail(b, *a, 47)
    rungs(b, 85, 64, 4, 64, "east", 8)
    drum(b, (48, 47, 48), 14, 10, dr + rivet_row(2, 4), n=16), disc(b, (48, 57, 48), 15, 2, flat("steel", -1), n=16)
    motor(b, (62, 54, 62), 4, 12, "x")
    # turning head
    h = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=360))
    disc(h, (48, 59, 48), 12, 3, dk, n=12)
    h.box((42, 62, 42), (54, 80, 54), dr, north=dr + panel(2, 3, 8, 12)), h.box((38, 76, 44), (58, 84, 58), dk)
    n, R, st = 9, 52, 10.4
    zc = 58 - R                                                                    # focus is north of the reflector
    for i in range(n):
        a = math.radians((i - n // 2) * st)
        hh = (24, 34, 42, 46, 48, 46, 42, 34, 24)[i]

        def net(f, hh=hh, i=i):
            for y in range(f.h):
                for x in range(f.w):
                    e = y in (0, 1, f.h - 1, f.h - 2) or (i in (0, n - 1) and x in ((0, 1) if i == n - 1 else (f.w - 1, f.w - 2)))
                    f.set(x, y, T("drab", 1) if e else T("steel", -1) if y % 4 == 0 or x % 4 == 0 else None)
        P_ = (48 + R * math.sin(a), 90, zc + R * math.cos(a))
        facet(h, P_, (-math.sin(a), .0001, -math.cos(a)), 10, hh, Paint(net), both=True)
        if i in (1, 3, 5, 7):                                                      # ribs behind the net
            with h.rotated("y", (i - n // 2) * st, (48, 0, zc)):
                h.box((47, 90 - hh // 2 + 2, zc + R + 1), (49, 90 + hh // 2 - 2, zc + R + 4), dr)
    for y in (80, 98):
        h.box((20, y, 54), (76, y + 3, 57), dr)
    with h.rotated("x", 14, (48, 64, 44)):                                         # feed boom and horn
        h.box((46, 64, 8), (50, 67, 46), dr)
    h.box((43, 70, 8), (53, 80, 14), dk, south=dk + px(None, None, "rubber", -2, 7, 6))
    h.box((41, 66, 62), (55, 78, 70), dk, south=dk + bolts(2))                       # counterweight
    m.part("lamp", parent="scanner").box((47, 115, 57), (49, 118, 59), flat("red"), glow=True)
    return m


def models():
    return [gun(), laser(), radar()]
