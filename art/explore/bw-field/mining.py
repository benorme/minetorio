"""Electric mining drill: a blast-hole rig on a skid. Everything lies on one
line, back to front: power pack at the south, mast and turning auger over an open
hole, and a stub conveyor carrying the ore out over the north edge."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, arrow, bars, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, lattice, light, louvre, noise, plate, pocket,
                      recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import annulus, bar, cone, hcyl, lamp, lug, opening, pipe, skid, stub_conveyor, strut, vcyl

C = (48, 42)


def flight(pitch=14, k0=14):
    """A screw flight: polished edge, dark hollow, packed with dirt."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y + x * k0 / f.w) % pitch
                f.set(x, y, T("steel", 2 if k < 1.6 else .5 if k < 4 else -.7) if k < 6 else T("dirt", -1.6 if k < 11 else -.6))
    return Paint(fn)


def pit(f):
    """Torn ground round a black hole."""
    c, d = f.w / 2, f.h / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - d)
            f.set(x, y, T("oil", -1) if r < 13 else T("dirt", -.6 + 2.4 * (noise(x, y, 4, 3) - .5) + (.5 if h01(x // 2, y // 2, 8) > .85 else 0)))


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = lambda d=.1: fill("yellow", d)                          # noqa: E731
    # skid: two runners, turned up at the noses, and a deck with a hole in it
    for x in (4, 78):
        skid(b, (x, 6), (x + 14, 90), 0, 8, "char", up=fill("char", .4), ew=pocket(20, 52, c="yellow"))
        for z, s in ((6, -1), (90, 1)):
            b.box((x, 1, min(z, z + s * 7)), (x + 14, 6, max(z, z + s * 7)), fill("char", .1), rot=("x", s * -28, (x, 1, z)))
    deck = fill("char", .2) + chequer()
    for lo, hi in (((18, 5, 62), (78, 11, 92)), ((18, 5, 6), (28, 11, 62)), ((68, 5, 6), (78, 11, 62))):
        b.box(lo, hi, fill("char", 0) + hazard(0, 0, 60, 3), up=deck)
    b.box((4, 8, 6), (18, 11, 92), fill("char", 0), up=deck), b.box((78, 8, 6), (92, 11, 92), fill("char", 0), up=deck)
    b.box((28, 0, 16), (68, 1, 62), None, up=Paint(pit))
    cone(b, C, 19, 13, 1, 7, fill("dirt", .2), n=8)
    # corner jacks: the rig is levelled on these before it drills
    for x in (8, 88):
        for z in (15, 86):
            b.box((x - 5, 11, z - 5), (x + 5, 36, z + 5), fill("char", .4) + hazard(0, 0, 10, 6, 3) + bolts(y=9, pitch=4) + bolts(y=-3, pitch=4), up=fill("char", .5) + box(3, 3, 4, 4, "steel", .8))
    # mast: splayed legs below, so the cutting shows; laced box above
    for x, x1, z, z1 in ((24, 34, 20, 28), (72, 62, 20, 28), (24, 34, 64, 56), (72, 62, 64, 56)):
        bar(b, (x, 11, z), (x1, 50, z1), y_(.3) + bolts(x=2, pitch=8), 5)
    for x in (32, 60):
        for z in (26, 54):
            leg = y_(.1) + bolts(x=1, pitch=9, start=4, d=.9)
            b.box((x, 48, z), (x + 4, 128, z + 4), leg, south=leg + run(2, 12, 30), east=leg + run(2, 30, 30))
    b.box((30, 46, 24), (66, 50, 60), y_(.3) + bolts(y=1, pitch=5), up=opening(y_(.3), 5, 5, 26, 26), down=opening(y_(-1), 5, 5, 26, 26), solid=False)
    for x in (33, 62):
        b.box((x, 50, 30), (x + 1, 126, 54), lattice("yellow", -.2, 19), only=("east", "west"), solid=False)
    b.box((36, 50, 55), (60, 126, 56), lattice("yellow", -.2, 19), only=("north", "south"), solid=False)
    top = opening(y_(.4) + frame("yellow", .7, 1) + bolts(y=-3, pitch=6), 7, 12, 26, 20)
    b.box((28, 126, 22), (68, 133, 62), y_(.2) + hseam(2) + bolts(y=5, pitch=6) + text("D2", 16, 1), up=top, down=opening(y_(-1), 7, 8, 26, 20), solid=False)
    for x in (42, 54):
        hcyl(b, "z", (131, x), 4, 36, 48, lambda k: ("steel", .4 if k in (2, 9) else -1.2), (fill("steel", -.4), fill("steel", -.4)), n=8)
    lug(b, 34, 133, 58), lug(b, 62, 133, 58)
    b.box((41, 133, 23), (55, 134, 32), None, up=Paint(lambda f: [f.set(i, j, T("stencil", .6)) for j in range(9) for i in range(14) if abs(i - 6.5) < (j + 1 if j < 6 else 3)] and None), solid=False)
    lamp(b, (40, 122, 58), (56, 125, 61))
    for x in (30, 63):                                           # backstays to the power pack
        strut(b, "x", (x, x + 3), (40, 80), (112, 59), y_(.1) + bolts(x=1, pitch=10), 4)
    # power pack: a low canopy right across the back
    h = y_(.1) + hseam(4)
    s = h + recess(5, 8, 26, 17, "char", 0) + grille(5, 8, 26, 17) + door(35, 6, 15, 22, vent=6) + door(51, 6, 15, 22) + run(33, 5, 18) + text("9.6 T", 37, 23)
    b.box((14, 11, 68), (82, 40, 92), h, south=s, east=h + door(5, 6, 14, 22, vent=9), west=h + louvre(5, 7, 14, 15),
          up=y_(.2) + vseam(34) + frame("yellow", .4, 1) + bolts(y=2, pitch=6) + at(38, 2, 20, 20, fill("char", -1)) + at(4, 7, 9, 9, arrow(1, 1)) + bars(2, 17, 7, 3, 9))
    b.box((12, 11, 66), (84, 15, 94), fill("char", .2) + bolts(y=1, pitch=7))
    vcyl(b, (76, 74), 3, 40, 62, fill("rust", -.6) + smudge(12, 0, 40, 18, -2), fill("oil", -1), n=8)
    hcyl(b, "x", (46, 86), 6, 16, 40, lambda k: ("yellow", .1) if k not in (4, 19) else ("char", .3), (y_(.2), y_(.2)), n=8)      # hydraulic oil
    f = m.part("fan", anim=anim("spin", (62, 0, 80), (0, 1, 0), "work", scale=400))
    f.box((53, 41, 71), (71, 42, 89), None, up=fan("steel", -.6), solid=False)
    # ore: up the conveyor, over the edge, down the chute
    stub_conveyor(b, 34, 62, (16, 30), (31, 10), "yellow")
    ch = y_(.2) + hseam(2)
    b.box((32, 15, 1), (35, 34, 11), ch), b.box((61, 15, 1), (64, 34, 11), ch)
    b.box((35, 14, 1), (61, 27, 3), fill("steel", -.6), north=hazard(0, 0, 26, 13) + box(8, 1, 11, 11, "ink") + arrow(10, 3, False, d=.8), south=fill("steel", -.8))
    for x in (32, 61):
        b.box((x, 1, 4), (x + 3, 15, 9), fill("char", .2))
    # hoses, pack to top drive
    pipe(b, [(70, 34, 66), (70, 74, 66), (64, 74, 66), (64, 74, 58)], 3, "rubber", .9)
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-22, rate=1, wave="tri"))
    head.box((36, 88, 30), (60, 104, 54), fill("char", .5) + hseam(5) + bolts(y=2, pitch=5), up=fill("char", .4) + bolts(y=2, pitch=5), south=fill("char", .5) + hazard(0, 12, 24, 4))
    vcyl(head, (48, 42), 6, 104, 112, fill("steel", -.4), fill("steel", .2), n=8)
    a = m.part("auger", parent="head", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=720))
    vcyl(a, C, 13, 15, 32, flight(9, 9) + shade(0, 0, 200, 2, .8), fill("steel", -.6) + smudge(13, 13, 12, 12, -.8, "dirt"), n=8, down=("steel", -1))
    vcyl(a, C, 7, 32, 88, flight(), None, n=8)
    for k in (0, 45, 90, 135):                                   # cutting teeth stand past the drum
        a.box((C[0] - 16, 15, C[1] - 1), (C[0] + 16, 19, C[1] + 1), fill("steel", 1.2), solid=False, rot=("y", k, (C[0], 15, C[1])))
    return m


def grille(x, y, w, h):
    def fn(f):
        for j in range(h):
            for i in range(w):
                add(f, x + i, y + j, 1.7 if i % 4 == 0 else (-.6 if j % 2 else -.1))
    return Paint(fn)


def models():
    return [drill()]
