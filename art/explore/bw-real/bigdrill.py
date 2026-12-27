"""The big mining drill: a blind-shaft boring machine. A cutterhead as wide as
a house turns in the ground under a bull gear with six drives; a four-legged
frame carries it, twin towers and a crosshead feed it down, and a covered
conveyor lifts the ore out over the north edge. The electric drill's towers,
paint and layout, two classes heavier and a generation newer."""
import math
from kit import anim
from kit.paint import Paint, hash_
from mining import auger, holes, ore, spoil
from painters import (T, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, louvre, panel, plate, px, recess, rotor, rubbed, seam,
                      stiff, text, tone, warning, weld)
from parts import climb, drum, machine, motor, pipe, rail
from rounds import bar, cone, core, cut_round, ringplate, shell, strut


def big_drill():
    m = machine("big-mining-drill", (5, 5), pose={"work": .3})
    b = m.part("body")
    yel, dark, g = flat("yellow", .3), flat("charcoal"), flat("graphite", 1)
    st = lambda d=0: brushed("stainless", d, True)                                     # noqa: E731
    C = (80, 84)
    # the shaft mouth: spoil thrown up round a cast kerb
    b.box((6, 0, 10), (154, 1, 158), None, up=cut_round(spoil(4, -1.2), 73, 0, 16), solid=False).nochip = True
    cone(b, C, 72, 55, 1, 6, spoil(2, -.6), n=16)
    drum(b, (80, 4, 84), 54, 5, flat("concrete", -.6) + hazard(0, 1, 30, 3, 4), sides=16, proxy=False)
    ringplate(b, C, 54, 48, 9, flat("concrete", -.4))
    shell(b, (80, 0, 84), "y", [(49, 1), (49, 9)], 16, None, flat("cast", -2.4))
    # cutterhead: a dished wheel of rock cutters on six arms
    k = m.part("cutter", anim=anim("spin", (80, 0, 84), (0, 1, 0), "work", scale=60))
    face = lambda f: [f.set(x, y, T("cast", -1.8 if min(abs(((math.atan2(y - 45.5, x - 45.5) * 6 / math.tau) % 1) - .5), 1) < .28 and 14 < math.hypot(x - 45.5, y - 45.5) < 38 else .6)) for y in range(f.h) for x in range(f.w)] and None   # noqa: E731
    drum(k, (80, 2, 84), 46, 9, flat("cast", .2) + tone(0, 0, 99, 2, 1.4), sides=16, cap=Paint(face), proxy=False)
    for i in range(6):
        with k.rotated("y", 60 * i, (80, 0, 84)):
            k.box((76, 11, 39), (84, 17, 70), flat("yellow", -.6), side=flat("yellow", -.8) + weld(ys=(4,)), up=flat("yellow", -.2) + seam(ys=(10, 20), d=-1.2))
            for z in (38, 47, 56):
                k.box((74, 10, z), (86, 15, z + 5), rubbed("steel", -.8), side=rubbed("steel", -1.4) + px(5, 0, "ink", 0, 2, 9))
    drum(k, (80, 11, 84), 20, 8, flat("cast", .6) + boltline(1, 4), sides=16, cap=flat("cast", .8), proxy=False)
    drum(k, (80, 19, 84), 14, 38, rubbed("steel", -1.2, True) + seam(ys=(12, 25), d=-1.6) + px(1, 0, "steel", 1, 2, 99), sides=16, proxy=False)
    # four legs on spread feet, plate girders between them
    for x in (6, 130):
        for z in (16, 130):
            b.box((x - 2, 0, z - 2), (x + 26, 4, z + 26), flat("cast", .4), up=flat("cast", .6) + boltline(2, 7, 3, 2) + boltline(-3, 7, 3, 2))
            leg = yel + weld(ys=(18,)) + stiff((4, 16), 2)
            b.box((x + 1, 4, z + 1), (x + 23, 48, z + 23), yel, side=leg + tone(0, 0, 99, 2, -1), up=yel)
            b.box((x + 5, 4, z + 5), (x + 19, 14, z + 19), dark)
            for q in ((x - 1, z + 8), (x + 23, z + 8)):                                 # levelling rams
                b.box((q[0], 4, q[1]), (q[0] + 2, 30, q[1] + 8), rubbed("steel", -.6, True) + tone(0, 0, 9, 14, -3)).nochip = True
    gird = yel + tone(0, 3, 199, 12, -.7) + boltline(1, 7) + boltline(-3, 7) + stiff((20, 48, 76, 104, 130), 2)
    for lo, hi in (((4, 48, 12), (32, 66, 158)), ((128, 48, 12), (156, 66, 158)), ((32, 48, 130), (128, 66, 158)), ((32, 48, 30), (128, 66, 46))):
        b.box(lo, hi, yel, side=gird, up=chequer("charcoal", .4), down=flat("yellow", -2))
    b.box((32, 62, 46), (128, 64, 130), dark, up=grating("galv", -1.2), down=flat("charcoal", -2))
    # bull gear and its six drives, seen from above as a wheel in a frame
    drum(b, (80, 56, 84), 44, 12, flat("graphite", 1.6) + seam(ys=(4,), d=-1), sides=16, proxy=True)
    ringplate(b, C, 44, 0, 69, Paint(lambda f: [f.set(x, y, T("stainless", .2 if int(math.atan2(y - 43.5, x - 43.5) * 30) % 2 else -1.4) if 38 < math.hypot(x - 43.5, y - 43.5) < 42 else T("graphite", 1.4)) for y in range(f.h) for x in range(f.w)] and None))
    gear = m.part("gear", anim=anim("spin", (80, 0, 84), (0, 1, 0), "work", scale=60))
    drum(gear, (80, 69, 84), 21, 4, st(-.2), sides=16, proxy=False, cap=flat("yellow") + Paint(lambda f: [f.set(x, y, T("graphite", 1)) for y in range(f.h) for x in range(f.w) if (int(math.atan2(y - 20.5, x - 20.5) * 6 / math.pi) % 2 == 0 and 12 < math.hypot(x - 20.5, y - 20.5) < 18)] and None))
    for i in range(6):
        a = math.tau * (i + .5) / 6
        x, z = round(80 + 31 * math.sin(a)), round(84 + 31 * math.cos(a))
        drum(b, (x, 69, z), 8, 4, st(-.4), sides=8, proxy=False)
        drum(b, (x, 73, z), 7, 15, fins("graphite", 2.4, True, 3), sides=8, cap=flat("graphite", 2) + px(None, None, "yellow", 0, 6, 6))
    # twin towers, the crosshead and the kelly
    for x in (24, 124):
        b.box((x - 2, 66, 70), (x + 14, 72, 98), dark, up=dark + boltline(1, 5) + boltline(-3, 5))
        b.box((x, 66, 74), (x + 12, 178, 94), yel, side=yel + weld(ys=(36, 72)), east=holes("yellow", .3, 16) + weld(ys=(36, 72)), west=holes("yellow", .3, 16) + weld(ys=(36, 72)))
        q = x + 12 if x < 80 else x - 3
        b.box((q, 70, 80), (q + 3, 176, 88), rubbed("steel", -.4, True)).nochip = True
        for z0, z1 in ((48, 74), (130, 94)):
            strut(b, (x + 6, 66, z0), (x + 6, 150, z1), bar("yellow", -.2), 6)
    head = yel + boltline(1, 7, 3) + boltline(-3, 7, 3) + seam(xs=(40, 84), d=-1.2)
    b.box((18, 170, 68), (142, 188, 100), yel, side=head, north=head + text("B-02", 12, 6) + bars(2, -6, 4, 4, 10) + lamp(46, 13, "led", 1, 32, 2), south=head + text("B-02", 12, 6) + bars(2, -6, 4, 4, 10) + lamp(46, 13, "led", 1, 32, 2),
          up=flat("yellow", .6) + seam(xs=(28, 94), d=-1.2) + bars(2, 6, 6, 4, 10), down=flat("yellow", -1.6))
    b.box((50, 168, 74), (110, 170, 78), flat("led", 1), only=("down", "north", "south"), glow=True)
    b.box((54, 188, 72), (106, 200, 96), g, side=g + louvre(6, 3, 40, 6), up=flat("graphite", 1.6) + px(4, 4, "graphite", 0, 20, 16) + px(28, 4, "graphite", 0, 20, 16))
    f = m.part("fan", anim=anim("spin", (68, 0, 84), (0, 1, 0), "work", scale=360, rate=3))
    f.box((59, 201, 75), (77, 202, 93), rotor("stainless", -1, 5), only=("up",), solid=False)
    f = m.part("fan2", anim=anim("spin", (92, 0, 84), (0, 1, 0), "work", scale=-360, rate=3))
    f.box((83, 201, 75), (101, 202, 93), rotor("stainless", -1, 5), only=("up",), solid=False)
    for x in (30, 130):
        drum(b, (x - 2, 194, 84), 9, 4, flat("steel", -1.2), axis="x", sides=12, cap=flat("steel", -1.2) + px(None, None, "charcoal", 0, 5, 5), proxy=False)
        b.box((x - 5, 188, 80), (x + 5, 195, 88), dark)
    h = m.part("feed", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-14, wave="tri"))
    h.box((39, 122, 70), (121, 138, 98), g, side=g + boltline(1, 7) + boltline(-3, 7) + px(6, 6, "stencil", -1, 8, 2), south=g + hazard(0, 12, 82, 3, 4), north=g + hazard(0, 12, 82, 3, 4), up=flat("graphite", 1.6) + seam(xs=(22, 58), d=-1))
    for x in (52, 108):
        drum(h, (x, 138, 84), 8, 18, st(-.2) + seam(ys=(4,), d=-1), sides=12, cap=flat("graphite", 1.4), proxy=False)
        h.box((x - 2, 156, 82), (x + 2, 178, 86), rubbed("steel", .6, True))
    s = m.part("kelly", anim=anim("spin", (80, 0, 84), (0, 1, 0), "work", scale=60))
    drum(s, (80, 73, 84), 10, 52, rubbed("steel", -.4, True) + px(1, 0, "ink", 0, 1, 99) + seam(ys=(24,), d=-1.6), sides=8, proxy=False)
    # ore side: a wide loaded belt rising from the kerb and out over the edge, with its hood
    ang, L = 9, 40
    b.box((56, 14, 2), (104, 18, 46), flat("rubber"), up=ore("v", .2), north=flat("rubber", 1))
    for x in (50, 104):
        side = yel + stiff((10, 26, 40), 2) + hazard(0, 0, 60, 4, 5)
        b.box((x, 6, 1), (x + 6, 26, 46), yel, east=side, west=side, north=hazard(0, 0, 6, 20, 4), up=hazard(0, 0, 6, 60, 5))
        for z in (4, 34):
            b.box((x, 0, z), (x + 6, 6, z + 6), dark)
    drum(b, (56, 12, 7), 6, 48, rubbed("steel", -1), axis="x", sides=8, proxy=False)
    with b.rotated("x", -20, (80, 18, 46)):
        b.box((56, 15, 40), (104, 18, 62), flat("rubber"), up=ore("v", -.6))
    b.box((50, 26, 28), (110, 42, 46), yel, side=yel + boltline(1, 7), north=yel + boltline(1, 7) + bars(2, 5, 4, 3, 8) + lamp(20, 11, "led", 1, 20, 1), up=flat("yellow", .5), down=flat("yellow", -2))
    motor(b, (32, 16, 12), 7, 18, "x", "graphite", 2)
    # control cabin on the north-east corner, power modules along the south girder
    b.box((126, 66, 14), (154, 70, 44), g)
    b.box((126, 70, 14), (154, 98, 44), flat("white", -.6), side=flat("white", -.6) + seam(ys=(22,), d=-1))
    win = Paint(lambda f: [f.set(x, y, T("graphite", 1) if x in (0, f.w - 1, f.w // 2) or y in (0, f.h - 1) else ("room", 3 if y < 2 else 1 + (hash_(x // 4, y // 5) % 2), 1)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((124, 78, 12), (156, 92, 42), g, only=("north", "west", "east", "up", "down"), north=win, west=win, east=win)
    b.box((123, 98, 11), (156, 101, 47), g, up=flat("graphite", 1.6), down=flat("graphite", 0))
    for x, w in ((36, 40), (84, 40)):
        mod = g + panel(2, 3, 11, 24, .2, "r") + panel(14, 3, 11, 24, .2, "r") + louvre(27, 5, 11, 18) + lamp(5, 6, "go") + lamp(17, 6, "cold", 5, 5, 2)
        b.box((x, 66, 134), (x + w, 96, 156), g, side=g + seam(ys=(27,), d=-1), south=mod, up=flat("graphite", 1.8) + seam(xs=(20,), d=-1))
        b.box((x - 1, 96, 133), (x + w + 1, 98, 157), st(-.4), up=flat("yellow", .4) + seam(xs=(21,), d=-1.2) + louvre(4, 5, 14, 14, 2))
    for x in (56, 104):
        pipe(b, [(x, 82, 134), (x, 82, 122), (x, 76, 122)], "rubber", 2, 2)
    # access: rails round the deck, ladder up a leg and a tower
    for lo, hi in (((4, 66, 157), (36, 83, 158)), ((124, 66, 157), (156, 83, 158)), ((4, 66, 12), (5, 83, 157)), ((155, 66, 47), (156, 83, 157)), ((5, 66, 12), (32, 83, 13)), ((36, 66, 30), (124, 83, 31))):
        rail(b, lo, hi, "safety", -.8)
    climb(b, 9, 4, 158, 19, 80, 159, "safety", -.8)
    climb(b, 137, 72, 80, 138, 170, 88, "safety", -.8)
    m.part("lamp").box((79, 200, 83), (81, 204, 85), flat("red"), glow=True)
    return m


def models():
    return [big_drill()]
