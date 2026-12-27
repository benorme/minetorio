"""Mining. The electric drill is a rotary blast-hole rig: a mast astride the
hole, a rotary head that rides down it turning a flighted drill string, a power
house behind, and in front a stub conveyor that carries the ore out over the
north edge. Everything is laid out on that line, so the ore side is plain."""
import math
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, lattice, louvre, mesh, panel, plate, px, recess, rotor,
                      rubbed, seam, stiff, text, tone, warning, weld)
from parts import climb, drum, machine, motor, pipe, rail
from rounds import bar, cone, core, cut_round, ringplate, shell, strut


def spoil(seed=0, d=0):
    """Broken ground and cuttings."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                h = hash_(x // 3, y // 3, seed)
                q = (h % 5 - 2) * .7 + (hash_(x, y, seed + 1) % 3 - 1) * .6
                f.set(x, y, T("stone" if h % 4 else "soil", d + q))
    return Paint(fn)


def ore(along="v", d=0):
    """A loaded belt: black rubber, a heap of broken ore down the middle."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, s = (x, y) if along == "v" else (y, x)
                W = f.w if along == "v" else f.h
                e = min(a, W - 1 - a)
                h = hash_(a // 2, (s + a % 4) // 2, 5)
                if e > 2 + hash_(s // 3, 9) % 3:
                    top = (s + a % 4) % 2 == 0                                  # each lump has a lit crown
                    f.set(x, y, T(("rust" if h % 23 == 0 else "soil" if h % 3 == 0 else "stone"), d - .5 + (h // 5 % 5 - 2) * .6 + (.9 if top else -.5) + min(2, e * .25)))
                else:
                    f.set(x, y, T("rubber", 1.4))
    return Paint(fn)


def holes(m, d=0, pitch=12, vertical=True):
    """A pressed box girder with lightening holes down its web."""
    def fn(f):
        flat(m, d)(f)
        n, L = (f.w, f.h) if vertical else (f.h, f.w)
        for s in range(L):
            for a in range(n):
                k = s % pitch - pitch / 2 + .5
                r = math.hypot(k, a + .5 - n / 2)
                q = -3.2 if r < n * .26 else -1.8 if r < n * .26 + 1 and k < 0 else .8 if r < n * .26 + 1 else 0
                f.step(*((a, s) if vertical else (s, a)), q)
    return Paint(fn)


def auger(p, c, y0, y1, r, stem, pitch=9, m="steel", d=-1.8):
    """Flighted drill string: a stem with tilted flights; it reads as a screw when it turns."""
    x, z = c
    drum(p, (x, y0, z), stem, y1 - y0, rubbed(m, d - .6, True), sides=8, cap=flat(m, d))
    k = 0
    y = y0 + 2
    while y < y1 - 2:
        a = math.radians(k * 90)
        with p.rotated((math.cos(a), 0, math.sin(a)), 17, (x, y + .5, z)):
            q = cut_round(rubbed(m, d + .8), r, 0, 12)
            p.box((x - r, y, z - r), (x + r, y + 1, z + r), None, up=q, down=cut_round(flat(m, d - 1.4), r, 0, 12), solid=False).nochip = True
        y += pitch
        k += 1


def electric_drill():
    m = machine("electric-mining-drill", (3, 3), pose={"work": .3})
    b = m.part("body")
    yel, dark, iron = flat("yellow"), flat("charcoal"), flat("cast")
    C = (48, 46)
    # broken ground, and the skid that stands over it on four jacks
    cone(b, C, 34, 15, 1, 5, spoil(3, -.6), n=16)
    b.box((14, 0, 12), (82, 1, 80), None, up=cut_round(spoil(7, -1), 34, 0, 12), solid=False).nochip = True
    for x in (4, 82):
        b.box((x, 6, 4), (x + 10, 16, 92), dark, side=ibeam("charcoal", .5, every=14), up=chequer("charcoal", .2))
        for z in (6, 80):
            b.box((x - 1, 0, z - 1), (x + 11, 2, z + 11), iron)
            b.box((x + 2, 2, z + 2), (x + 8, 6, z + 8), rubbed("steel", -1, True))
            b.box((x + 1, 16, z + 1), (x + 9, 26, z + 9), dark, side=dark + boltline(1, 5), up=flat("charcoal", .8) + px(2, 2, "steel", -.4, 4, 4))
    b.box((14, 8, 62), (82, 16, 70), dark, side=ibeam("charcoal", .3))
    for x0, x1 in ((14, 30), (66, 82)):                                                 # walkways either side of the hole
        b.box((x0, 13, 28), (x1, 16, 62), dark, side=ibeam("charcoal", .3), up=grating("galv", -1.4))
    # collar and dust ring round the hole
    drum(b, (48, 5, 46), 17, 8, flat("yellow", -.4) + boltline(1, 3, 1) + hazard(0, 5, 9, 3, 3), sides=16, proxy=False)
    ringplate(b, C, 17, 12.6, 13, flat("steel", -1))
    shell(b, (48, 0, 46), "y", [(14, 4), (14, 13)], 16, None, flat("cast", -2))
    ringplate(b, C, 14, 0, 6, spoil(9, -1.8))
    # mast: two box girders astride the hole, tied at the head, raked stays behind
    for x in (24, 64):
        b.box((x, 16, 42), (x + 8, 124, 52), yel, side=yel + weld(ys=(36, 72)), east=holes("yellow", 0) + weld(ys=(36, 72)), west=holes("yellow", 0) + weld(ys=(36, 72)))
        b.box((x - 2, 16, 40), (x + 10, 20, 54), dark, up=dark + boltline(1, 9, 1, 2))
        g = x + 8 if x < 40 else x - 2
        b.box((g, 20, 45), (g + 2, 122, 49), rubbed("steel", -.6, True)).nochip = True
        strut(b, (x + 4, 50, 80), (x + 4, 116, 52), bar("yellow", -.4), 4)
        strut(b, (x + 4, 83, 66), (x + 4, 60, 52), bar("yellow", -.8), 2)
    head = yel + boltline(1, 6, 2) + boltline(-3, 6, 2)
    b.box((20, 116, 39), (76, 128, 55), yel, side=head, north=head + text("D-12", 8, 4) + bars(1, -5, 2, 3, 8), south=head, up=flat("yellow", .4) + seam(xs=(16, 38), d=-1.2) + bars(1, 4, 4, 3, 8))
    b.box((30, 114, 41), (66, 116, 44), flat("lamp", 0), only=("down", "north"), glow=True)
    for x in (30, 60):                                                                  # crown sheaves and the feed cables
        b.box((x, 128, 43), (x + 6, 132, 51), dark)
        with b.rotated("x", 0, (x + 3, 134, 47)):
            drum(b, (x + 2, 134, 47), 6, 2, flat("steel", -1.4), axis="x", sides=8, cap=flat("steel", -1.4) + px(None, None, "charcoal", 0, 4, 4), proxy=False)
    # rotary head on the guides, turning the string
    h = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-14, wave="tri"))
    h.box((34, 84, 38), (62, 98, 54), flat("charcoal", .6), side=flat("charcoal", .6) + boltline(1, 5) + boltline(-3, 5) + px(2, 5, "stencil", -1, 5, 2))
    for x in (36, 53):
        drum(h, (x + 4 - 1, 98, 46), 5, 12, fins("charcoal", .8, True, 2), sides=8, cap=flat("charcoal", 1) + px(None, None, "steel", -1, 3, 3))
    for x in (32, 62):
        h.box((x, 86, 43), (x + 2, 96, 51), flat("steel", -1))
    s = m.part("string", anim=anim("spin", (48, 0, 46), (0, 1, 0), "work", scale=360, rate=2))
    auger(s, C, 4, 84, 12, 4, 8)
    drum(s, (48, 78, 46), 7, 5, rubbed("steel", .4, True), sides=8, cap=flat("steel", 0), proxy=False, ends=(2, 1))
    # discharge: apron from the collar on to a stub conveyor, out over the north edge
    b.box((36, 9, 2), (60, 12, 32), flat("rubber", 0), up=ore("v"), north=flat("rubber", 1))
    for x in (33, 60):
        b.box((x, 6, 1), (x + 3, 17, 34), yel, east=yel + hazard(0, 0, 40, 3, 4) + stiff((11, 22)), west=yel + hazard(0, 0, 40, 3, 4) + stiff((11, 22)), north=hazard(0, 0, 3, 11, 3), up=hazard(0, 0, 3, 40, 4))
    drum(b, (36, 9, 5), 4, 24, rubbed("steel", -1), axis="x", sides=8, proxy=False)
    for x in (33, 60):
        for z in (4, 24):
            b.box((x, 0, z), (x + 3, 6, z + 4), dark)
    with b.rotated("x", 34, (48, 12, 30)):
        b.box((36, 12, 29), (60, 13, 37), rubbed("steel", -1.4), up=ore("v", -.6))
    b.box((36, 17, 16), (60, 18, 20), dark), b.box((30, 9, 12), (33, 15, 20), dark)
    motor(b, (22, 12, 16), 4, 9, "x", "charcoal", .6)
    # power house across the back: profiled sheet, radiator, exhausts, a roof fan
    wall = corr("yellow", 0, True, 4)
    b.box((8, 16, 66), (88, 48, 92), wall, south=wall + Paint(lambda f: f.rect(26, 4, 30, 23, T("charcoal", -.6))) + louvre(27, 5, 28, 21) + px(8, 6, "yellow", .4, 13, 26) + panel(8, 6, 13, 26, 0, "r") + px(62, 8, "yellow", .4, 11, 8) + bars(1, 66, 8, 3, 8),
          north=wall + px(28, 6, "yellow", 0, 24, 26) + panel(28, 6, 24, 26, 0, "r"), east=wall + px(5, 6, "charcoal", 0, 16, 13) + louvre(5, 6, 16, 13), west=wall + px(5, 6, "charcoal", 0, 16, 13) + louvre(5, 6, 16, 13), up=flat("yellow"))
    b.box((6, 48, 64), (90, 51, 94), flat("yellow", .2), side=flat("yellow", -.6), up=flat("yellow", .5) + seam(xs=(20, 42, 63), d=-1.2) + boltline(1, 7) + boltline(-2, 7) + bars(1, 4, -5, 3, 8))
    b.box((30, 51, 68), (54, 55, 90), dark, up=flat("graphite", -1), side=dark + louvre(0, 1, 99, 3))
    b.box((60, 51, 70), (68, 54, 88), dark, up=flat("charcoal", .5) + boltrow(1, 1, 2, 5, 0))
    f = m.part("fan", anim=anim("spin", (42, 0, 79), (0, 1, 0), "work", scale=360, rate=3))
    f.box((32, 56, 69), (52, 57, 89), rotor("steel", -1, 5), only=("up",), solid=False)
    for z in (72, 83):
        drum(b, (76, 51, z), 3, 16, flat("rust", 0) + tone(0, 0, 9, 5, -2), sides=8, cap=flat("rubber", -2))
    for x in (10, 82):                                                                  # yard lamps on the house corners
        b.box((x, 51, 65), (x + 4, 54, 68), flat("lamp"), only=("up", "north", "south", "east", "west"), glow=True)
    # rails to the walks, ladder up the mast
    rail(b, (14, 16, 28), (15, 33, 64), "safety", -.8), rail(b, (81, 16, 28), (82, 33, 64), "safety", -.8)
    climb(b, 74, 20, 45, 75, 118, 52, "safety", -.8)
    for y in (40, 70, 100):
        b.box((72, y, 45), (74, y + 1, 46), dark), b.box((72, y, 51), (74, y + 1, 52), dark)
    pipe(b, [(28, 50, 66), (28, 50, 56), (28, 60, 56), (28, 60, 53)], "rubber", 1, 1)
    return m


def models():
    return [electric_drill()]
