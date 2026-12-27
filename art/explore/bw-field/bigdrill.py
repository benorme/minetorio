"""Big mining drill: a blind-shaft borer. Four jacked towers and a ring of
girders, brought in as sections, hold a cutterhead six blocks across face down on
the ore. Eight motors turn it, a ram thrusts it, a conveyor lifts the muck north."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from mining import grille
from painters import (T, add, arrow, bars, bolts, box, brushed, castings, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, plate,
                      pocket, rack, readout, recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import annulus, bar, boom, cone, handrail, hcyl, jack, ladder_at, lamp, lug, opening, pipe, round_cap, skid, stub_conveyor, strut, vcyl

C = (80, 82)


def cutter(f):
    """The head from above: six box spokes, muck slots between, roller cutters in pairs."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), math.atan2(dy, dx) % (math.pi / 3) - math.pi / 6
            off, along = r * math.sin(a), int(r * math.cos(a))
            if abs(off) < 7 and r <= c - 4:                       # a box spoke with disc cutters let into it
                t = T("steel", -.5 + (1.1 if abs(off) > 6 else 0))
                k = along % 10
                if k < 6 and abs(off) < 5 and along > 20:
                    t = T("oil", 0) if k in (0, 5) or abs(off) > 4 else T("steel", 2.2 if k in (2, 3) else .8)
            elif r > c - 4:
                t = T("yellow", .3)
            elif abs(off) < 9:
                t = T("oil", -1)
            else:
                t = T("dirt", -1.2 + 2.2 * (noise(x, y, 4, 3) - .5)) if (r + 40 * a) % 13 > 3 else T("char", .2)
            f.set(x, y, t)


def ground(f):
    c = (f.w / 2, C[1] - 28)
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x - c[0], y - c[1])
            f.set(x, y, T("oil", -.5) if r < 49 else T("dirt", -.4 + 2.4 * (noise(x, y, 5, 3) - .5)))


def drill():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = lambda d=.1: fill("yellow", d)                          # noqa: E731
    b.box((26, 0, 28), (134, 1, 136), None, up=Paint(ground))
    # base ring: four box girders between the towers, bolted at the corners
    g = y_(-.1) + hseam(3) + bolts(y=1, pitch=6)
    top = fill("char", .4) + chequer() + frame("yellow", .4, 2)
    for lo, hi in (((4, 6, 30), (22, 20, 130)), ((138, 6, 30), (156, 20, 130))):
        b.box(lo, hi, g, east=g + pocket(24, 66, y=5, w=14, h=5) + text("BD-1", 44, 5), west=g + pocket(24, 66, y=5, w=14, h=5) + text("BD-1", 44, 5), up=top, down=fill("char", -1))
    b.box((30, 6, 134), (130, 20, 156), g, up=top, down=fill("char", -1)), b.box((30, 6, 6), (130, 14, 20), g, up=top, north=g + hazard(0, 3, 100, 4), down=fill("char", -1))
    # corner towers on jacks, short, each the foot of a raking leg
    tw = y_(.1) + hseam(4) + bolts(y=6, pitch=5) + bolts(x=2, pitch=7)
    for i, (x, z) in enumerate(((4, 4), (130, 4), (4, 130), (130, 130))):
        b.box((x - 2, 0, z - 2), (x + 28, 4, z + 28), fill("char", .1) + bolts(y=1, pitch=7), up=fill("char", .5) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8))
        vcyl(b, (x + 13, z + 13), 10, 4, 14, fill("steel", 1) + slots((.4, -1.2)), n=8)
        o = tw + run(4, 8, 18) + (bars(3, 6, 14, 4, 12) if i > 1 else text("T%d" % (i + 1), 9, 17))
        b.box((x, 14, z), (x + 26, 48, z + 26), tw, south=o, north=o, east=tw + door(6, 9, 14, 18, vent=9), west=tw + run(7, 10, 20) + louvre(6, 12, 14, 12), up=fill("char", .4) + bolts(y=2, pitch=7) + bolts(y=-3, pitch=7))
        b.box((x - 1, 44, z - 1), (x + 27, 47, z + 27), fill("char", .6) + bolts(y=1, pitch=6, d=1.5))
    # four box legs lean in to the thrust head
    leg = y_(.2) + bolts(x=2, pitch=7) + bolts(x=-3, pitch=7) + hseam(26, 28, 56, 58) + shade(5, 6, 6, 60, -.7)
    fl = y_(.1) + bolts(x=2, pitch=7) + hseam(26, 28, 56, 58)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p, q = (80 + sx * 62, 46, 80 + sz * 62), (C[0] + sx * 15, 106, C[1] + sz * 15)
            boom(b, p, q, 16, 14, leg, fl)
            lug(b, 80 + sx * 62, 48, 80 + sz * (70 if sz > 0 else 71), "x", "char", 1.4, 8)
            bar(b, (80 + sx * 66, 48, 80 + sz * 48), (C[0] + sx * 20, 92, C[1] + sz * 14), fill("steel", .6), 2)
    # the thrust head they carry: block, cylinder, walkway round it
    vcyl(b, C, 27, 96, 114, y_(.2) + hseam(3, 14) + bolts(y=2, pitch=6) + bolts(y=16, pitch=6) + bars(3, 78, 5, 3, 8) + run(40, 5, 10), fill("char", .4) + chequer() + frame("yellow", .5, 1), n=8, down=("yellow", -1.4))
    vcyl(b, C, 17, 114, 138, y_(.2) + hseam(4, 19) + bolts(y=2, pitch=5) + bars(3, 48, 8, 3, 8), fill("char", .4) + frame("yellow", .4, 2) + at(8, 10, 9, 9, arrow(1, 1)))
    vcyl(b, C, 11, 138, 146, fill("char", .6) + bolts(y=2, pitch=4), fill("char", .5) + bolts(y=6, pitch=5), n=8)
    for x in (68, 90):
        pipe(b, [(x, 124, 99), (x, 124, 113), (x, 70, 113), (x, 70, 132)], 3, "steel", -.2)
    # the head: gearcase, eight motors, guide rams; all of it rides down on the thrust
    h = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-6, rate=1, wave="tri"))
    vcyl(h, C, 12, 48, 104, fill("steel", 1.7) + shade(0, 0, 100, 60, 0), n=16)
    vcyl(h, C, 31, 24, 34, fill("char", .5) + hseam(3) + bolts(y=9, pitch=5), fill("char", .4) + bolts(y=4, pitch=6))
    vcyl(h, C, 15, 34, 50, y_(.1) + hseam(4) + bolts(y=1, pitch=4), y_(.3) + bolts(y=3, pitch=5))
    for k in range(8):
        a = math.tau * (k + .5) / 8
        x, z = round(C[0] + 24 * math.sin(a)), round(C[1] + 24 * math.cos(a))
        vcyl(h, (x, z), 5, 34, 54, y_(.2) + slots((.5, -1.2)) + box(0, 0, 60, 4, "char", .3), fill("char", .7) + bolts(y=2, pitch=3), n=8, rim=False)
    s = m.part("cutter", parent="head", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=120))
    rim = fill("steel", -.6) + slots((.8,) + (0,) * 6 + (-2.4, -2.4, -2.4), "v") + box(0, 0, 400, 3, "yellow", .3)
    vcyl(s, C, 48, 10, 24, rim, Paint(cutter), down=("steel", -1.5))
    for k in range(6):                                           # bucket lips stand past the rim
        s.box((C[0] - 5, 8, C[1] + 46), (C[0] + 5, 20, C[1] + 51), fill("steel", .8) + hseam(3), up=fill("steel", 1.4), rot=("y", k * 60 + 30, (C[0], 8, C[1])))
    # ore: twin-cheeked conveyor out of the gearcase, over the north girder, down a chute
    stub_conveyor(b, 62, 98, (38, 52), (54, 10), "yellow")
    c = y_(.2) + hseam(3) + bolts(y=1, pitch=4)
    b.box((59, 16, 1), (63, 56, 15), c), b.box((97, 16, 1), (101, 56, 15), c)
    b.box((63, 16, 1), (97, 44, 4), fill("steel", -.6), north=hazard(0, 0, 34, 28, 6) + box(8, 5, 18, 17, "ink") + Paint(lambda f: [f.set(9 + i, 5 + j, T("stencil", .4)) for j in range(16) for i in range(16) if (abs(i - 7.5) < 3 and j < 8) or (j >= 8 and abs(i - 7.5) < 16 - j)] and None), south=fill("steel", -.8))
    for x in (62, 94):
        b.box((x, 14, 22), (x + 4, 44, 26), fill("char", .3))
    # power house at the back, a control cab on its shoulder
    p = y_(.1) + hseam(5)
    b.box((34, 20, 128), (98, 66, 158), p, south=p + vseam(32) + recess(4, 10, 24, 28, "char", 0) + grille(4, 10, 24, 28) + door(36, 9, 14, 32, vent=9) + door(51, 9, 12, 32) + run(33, 8, 26),
          west=p + louvre(5, 10, 20, 24), up=y_(.2) + vseam(32) + frame("yellow", .5, 1) + at(3, 4, 24, 24, fill("char", -1)) + at(36, 4, 24, 24, fill("char", -1)))
    b.box((32, 20, 126), (100, 25, 159), fill("char", .3) + bolts(y=2, pitch=7))
    for i, x in enumerate((37, 70)):
        f = m.part("fan%d" % i, anim=anim("spin", (x + 12, 0, 144), (0, 1, 0), "work", scale=400))
        f.box((x, 67, 132), (x + 24, 68, 156), None, up=fan("steel", -.4, 6), solid=False)
    k = fill("graphite", 1.4)
    b.box((102, 20, 132), (126, 56, 159), k, south=k + glazed(2, 4, 20, 16) + text("BD-1", 4, 25), east=k + glazed(2, 4, 22, 16), west=k, up=k + frame("graphite", 2, 2))
    lamp(b, (105, 56, 155), (123, 58, 158), "cold", 6)
    for x, z in ((26, 60), (134, 60), (26, 104), (134, 104)):     # floodlights on the girders, looking in
        b.box((x - 2, 20, z - 2), (x + 2, 34, z + 2), fill("char", .3))
        lamp(b, (x + (2 if x < 80 else -4), 28, z - 4), (x + (4 if x < 80 else -2), 34, z + 4))
    for x0, x1 in ((4, 5), (155, 156)):
        handrail(b, (x0, 20, 32), (x1, 37, 128))
    return m


def glazed(x, y, w, h):
    """Cab glass, lit from inside."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 24
                f.set(x + i, y + j, ("cold", 4 if j < 3 else 2 if j < h * .6 else 1, 1) if not 5 <= r < 9 else ("cold", 3, 1))
        f.rect(x + 4, y + h - 5, 6, 5, T("graphite", -1)), f.rect(x + w // 2, y, 1, h, T("rubber", 1))
    return Paint(fn)


def models():
    return [drill()]
