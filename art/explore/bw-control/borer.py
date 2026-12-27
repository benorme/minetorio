"""Big mining drill: a blind-shaft boring machine. The auger rig's twin leaders
grown to a headframe over a cutterhead five metres across, with a six-motor
slewing drive on the deck and an enclosed ore gallery out to the north."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, bars, bolts, box, brushed, chequer, door, fill, hazard, hseam, light, louvre, recess, ribs, shade, slots, smudge, text, vseam, wheel)
from shapes import handrail, hcyl, ladder_at, lamp, strut, vcyl
from forms import cone, flat_ring, ore
from auger import arrow, flight

C = (80, 84)


def glazing(w, h, x=3, y=4):
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("graphite", 0))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 26
                f.set(x + i, y + j, ("cold", 2 + (j < h * .35) + (1 if 5 <= r < 9 else 0), 1) if j < h - 4 else T("graphite", 1.5))
        for i in range(w // 12 + 1):
            f.rect(x + i * 12, y, 1, h, T("graphite", 1))
    return Paint(fn)


def cutters(f):
    """The cutterhead's edge: gauge cutters in their saddles."""
    fill("graphite", 1)(f)
    for x in range(f.w):
        for y in range(f.h):
            k = x % 20
            if 5 <= k < 15 and 1 <= y < f.h - 1:
                f.set(x, y, T("steel", 1.8 if k in (9, 10) else -.2 if k in (5, 14) else .6))


def face(f):
    """The head from above: spokes, muck windows, worn plate."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), (math.atan2(dy, dx) / math.tau * 8) % 1
            f.set(x, y, T("steel", .3) if r > 45 or r < 22 or a < .34 else T("oil", 0) if r < 41 and .42 < a < .92 else T("steel", -.8))


def drill():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    ye = lambda d=.4: fill("yellow", d)                          # noqa: E731
    gr = lambda d=1.4: fill("graphite", d)                       # noqa: E731
    # the hole and its spoil
    cone(b, C, 63, 54, 1, 7, fill("dirt", .2) + slots((.3, 0, -.4)), core=False)
    flat_ring(b, C, 55, 0, 3, up=fill("oil", .4))
    # four jacking legs on graphite shoes
    for x in (4, 132):
        for z in (6, 132):
            b.box((x, 0, z), (x + 24, 6, z + 24), gr(1) + bolts(y=2, pitch=6))
            lg = ye() + hseam(12, 34) + recess(6, 16, 12, 15, "graphite", 0)
            b.box((x + 2, 6, z + 2), (x + 22, 52, z + 22), lg)
            b.box((x + 1, 6, z + 1), (x + 23, 11, z + 23), brushed(-.6))
    # deck: a box-girder square, eight feet deep, open in the middle under the drive
    gd = ye() + hseam(3) + hseam(-4) + vseam(38, 76, 114)
    lit = light(4, 17, 144, 1, "cold", 6)
    b.box((4, 52, 4), (156, 72, 156), gd, south=gd + lit + text("05", 8, 6) + bars(3, 20, 5, 3, 9), east=gd + lit + text("05", 8, 6) + bars(3, 20, 5, 3, 9), west=gd + lit, north=gd,
          up=gr(1.6) + chequer() + box(0, 0, 152, 5, "yellow", .5) + box(0, -1, 152, 5, "yellow", .5) + box(0, 0, 5, 152, "yellow", .5) + box(-1, 0, 5, 152, "yellow", .5), down=gr(.5) + vseam(38, 76, 114) + hseam(38, 76, 114))
    # slewing drive: a sealed drum, six motors round a ring gear
    vcyl(b, C, 50, 72, 78, brushed(-.4, "h"))
    vcyl(b, C, 45, 78, 92, ye(.5) + vseam(*range(0, 288, 36)) + light(0, 10, 300, 1, "cold", 5), ye(.6) + shade(0, 0, 90, 90, 0) + slots((0,) * 17 + (-1.2,), "v"))
    for k in range(6):
        a = math.tau * (k + .5) / 6
        q = round(C[0] + 35 * math.sin(a)), round(C[1] + 35 * math.cos(a))
        vcyl(b, q, 7, 92, 112, gr(2) + slots((.6, -.8), "v") + box(0, 0, 60, 4, "yellow", .5), ye(.6) + bolts(y=6, pitch=4), n=8, rim=False)
    # leaders and crown, as on the small rig
    for x, s in ((8, 1), (134, -1)):
        lead = ye() + hseam(24, 60) + bolts(x=2, pitch=10, start=5) + bolts(x=-3, pitch=10, start=5)
        out = lead + vseam(16, y0=2) + text("05", 12, 12) + light(8, 30, 1, 26, "cold", 5)
        inner = lead + box(11, 0, 14, 100, "graphite", 0) + Paint(lambda f: [f.rect(12, y, 12, 1, T("stainless", .4)) for y in range(1, f.h, 4)] and None)
        b.box((x, 72, 66), (x + 18, 164, 102), lead, east=inner if s > 0 else out, west=out if s > 0 else inner)
        b.box((x - 2, 72, 62), (x + 20, 79, 106), gr() + bolts(y=2, pitch=6))
        for z0, z1 in ((132, 100), (36, 68)):
            strut(b, "x", (x + 5, x + 13), (72, z0), (146, z1), ye(.2) + shade(3, 0, 2, 100, -1), 8)
    for z in (62, 96):
        be = ye() + hseam(3)
        b.box((5, 162, z), (155, 178, z + 10), be, south=be + bars(3, 8, 4, 3, 9) + light(52, 13, 46, 1, "cold", 6), north=be + bars(3, 8, 4, 3, 9), up=ye(.6) + vseam(38, 111) + shade(2, 4, 146, 2, -1))
    for x in (7, 133):
        b.box((x, 163, 72), (x + 20, 174, 96), gr(), up=gr(1.8) + slots((.6, -.8)))
        for x1 in (x + 3, x + 11):
            hcyl(b, "x", (176, 84), 10, x1, x1 + 5, lambda a: ("steel", .8 if a in (0, 4) else -1), (fill("steel", -.2) + smudge(10, 10, 5, 5, -2), fill("steel", -.2) + smudge(10, 10, 5, 5, -2)), n=8)
    # ore gallery to the north
    ck = ye(.5) + hseam(4)
    for x in (54, 98):
        b.box((x, 0, 1), (x + 8, 40, 36), ck + louvre(6, 12, 22, 9), north=ye(.5) + hazard(0, 0, 8, 40, 5), south=ck)
    b.box((62, 0, 2), (98, 14, 36), gr(1), up=ore(6), north=gr(1) + bolts(y=2, pitch=5) + hseam(6))
    for x, z, w, h, k in ((66, 6, 10, 5, 1), (82, 10, 11, 6, 2), (70, 20, 9, 4, 3), (86, 26, 8, 5, 5)):
        b.box((x, 14, z), (x + w, 14 + h, z + 8), fill("stone", k % 2 + .4), up=fill("rust" if k == 2 else "stone", 1.6))
    b.box((52, 40, 1), (108, 53, 40), ye(.5) + hseam(4), north=ye(.5) + hazard(0, 0, 56, 6, 5) + text("05", 24, 7), down=gr(0))
    lamp(b, (64, 38, 3), (96, 40, 6), "cold", 6)
    b.box((56, 72, 5), (104, 73, 30), None, up=ye(.5) + arrow(24, 4, 15), only=("up", "south", "east", "west"), south=ye(0), east=ye(0), west=ye(0))
    # deck houses: a power house on the west, a glazed cab on the south-east corner
    h = ye() + hseam(4)
    b.box((30, 72, 134), (92, 104, 155), h, south=h + vseam(20, 41) + louvre(3, 8, 15, 20) + louvre(24, 8, 15, 20) + door(44, 1, 15, 30), up=ye(.6) + vseam(20, 41), west=h + louvre(3, 8, 14, 20), north=h)
    b.box((34, 104, 137), (64, 109, 152), gr(1.6) + slots((.6, -1)), up=gr(1.4) + slots((.8, -1)))
    cb = ye(.5)
    b.box((108, 72, 126), (155, 80, 156), cb), b.box((108, 80, 126), (155, 104, 156), cb, south=cb + glazing(41, 18), east=cb + glazing(24, 18), north=cb + glazing(41, 14), west=cb + door(8, -1, 14, 23))
    b.box((106, 104, 124), (156, 108, 157), brushed(-.2), up=ye(.6) + vseam(24))
    lamp(b, (110, 102, 156), (153, 104, 158), "cold", 6)
    handrail(b, (4, 72, 4), (54, 89, 5)), handrail(b, (106, 72, 4), (156, 89, 5)), handrail(b, (155, 72, 4), (156, 89, 64)), handrail(b, (4, 72, 4), (5, 89, 64)), handrail(b, (4, 72, 108), (5, 89, 156)), handrail(b, (4, 72, 155), (30, 89, 156))
    ladder_at(b, (96, 0, 156), (106, 90, 157))
    # cutterhead: turns in the hole under the deck
    c = m.part("cutter", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=90))
    vcyl(c, C, 50, 8, 18, Paint(cutters), Paint(face), down=("graphite", 0))
    cone(c, C, 24, 14, 19, 30, fill("steel", 0) + ribs(12, 2, .8), 8)
    for k in range(4):
        a = 45 * (2 * k + 1)
        c.box((C[0] - 4, 19, C[1] + 18), (C[0] + 4, 27, C[1] + 44), fill("yellow", .3), up=ye(.6), rot=("y", a, (C[0], 19, C[1])))
    vcyl(c, C, 14, 30, 52, flight(16, 2), n=8)
    # rotary head riding between the leaders, bull wheel on top
    hd = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-18, wave="tri"))
    g = gr(1.8) + hseam(5)
    hd.box((26, 126, 70), (134, 144, 98), g, south=g + box(None, 6, 40, 8, "yellow", .5) + text("05", 50, 8, "ink", .3), north=g + box(None, 6, 40, 8, "yellow", .5), up=gr(1.8) + vseam(20, 87))
    s = m.part("kelly", parent="head", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=90))
    vcyl(s, C, 12, 93, 126, brushed(.3), n=8)
    q = 35
    s.box((C[0] - q, 147, C[1] - q), (C[0] + q, 151, C[1] + q), None, up=wheel("steel", 7, 11, 6, .3), down=wheel("steel", 7, 11, 6, -1), solid=False)
    cone(s, C, q, q, 147, 151, fill("steel", .8) + slots((.8, -1.4), "v"), core=False)
    vcyl(s, C, 12, 144, 156, brushed(.2), gr(2) + bolts(y=6, pitch=4) + bars(1, 11, 1, 3, 7), n=8, rim=False)
    lamp(b, (13, 186, 83), (16, 189, 86), "red", 0), lamp(b, (144, 186, 83), (147, 189, 86), "red", 0)
    return m


def models():
    return [drill()]
