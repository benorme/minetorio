"""Oil refinery: a skid-mounted crude unit. The column travels lying in a lattice
strongback and is stood up in it; the fired heater, the air cooler and the
receiver come as three more lifts, and one pipe run ties them together."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from chemical import valve
from painters import (T, add, bars, bolts, box, brushed, castings, chequer, door, fan, fill, frame, grate, h01, hazard, hseam, lattice, light, louvre, noise,
                      pocket, rack, recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import annulus, bar, cone, handrail, hcyl, ladder_at, lamp, lug, opening, pipe, skid, strut, vcyl

C, H = (50, 58), (120, 116)


def refinery():
    m = Model("oil-refinery", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = lambda d=.1: fill("green", d)                            # noqa: E731
    ch = lambda d=.2: fill("char", d)                            # noqa: E731
    # base: three skids bolted side by side
    deck = ch(.5) + grate()
    for x in (0, 52, 104):
        deck = deck + box(x, 0, 4, 156, "green", 0) + box(x + 48, 0, 4, 156, "green", 0) + box(x, 0, 52, 4, "green", 0) + box(x, -1, 52, 4, "green", 0) + box(x, 76, 52, 4, "green", 0)
    mk = pocket(11, 30, 63, 82, 115, 134, y=2, w=11) + vseam(52, 104)
    skid(b, (2, 2), (158, 158), 0, 8, "green", up=deck, ns=mk, ew=pocket(24, 118, y=2, w=14), d=-.4)
    # ---- column in its strongback ----
    x, z = C
    lag = fill("alu", .1) + slots((0,) * 11 + (-.8,), "v")
    vcyl(b, C, 19, 8, 24, g(-.1) + bolts(y=2, pitch=4) + bolts(y=13, pitch=4) + hseam(4), None)
    vcyl(b, C, 17, 24, 126, lag + hseam(12, 24, 36, 48, 60, 72, 84, 96) + box(0, 0, 200, 5, "green", .2) + box(0, 46, 200, 6, "green", .2) + bolts(y=48, pitch=4) + bolts(y=2, pitch=4) + run(60, 13, 24) + run(100, 49, 26) + run(20, 25, 30) + text("C-1", 47, 78, "ink") + bars(2, 48, 66, 3, 8, 2, "ink", 0))
    cone(b, C, 17, 13, 126, 137, g(.2), n=16)
    vcyl(b, C, 13, 137, 196, lag + hseam(12, 24, 36, 48) + run(40, 13, 22) + run(70, 25, 24))
    vcyl(b, C, 13, 196, 208, g(.2) + hseam(2) + bolts(y=9, pitch=4), g(.4) + bolts(y=3, pitch=5))
    vcyl(b, C, 6, 208, 214, g(.3), g(.5), n=8)
    lamp(b, (48, 214, 56), (52, 218, 60), "red", 0)
    for px in (25, 71):
        for pz in (33, 79):
            b.box((px, 8, pz), (px + 4, 142, pz + 4), g(.1) + bolts(x=1, pitch=10))
        b.box((px + 1, 8, 37), (px + 2, 140, 79), lattice("green", 0, 34, 2), only=("east", "west"), solid=False)
    b.box((29, 8, 35), (71, 140, 36), lattice("green", 0, 34, 2), only=("north", "south"), solid=False)
    for y, lo, hi in ((78, (22, 30), (78, 92)), (142, (24, 32), (76, 84))):
        b.box((lo[0], y, lo[1]), (hi[0], y + 2, hi[1]), g(.2), up=ch(.6) + grate() + frame("green", .3, 2), down=ch(-.8))
        handrail(b, (lo[0], y + 2, hi[1] - 1), (hi[0], y + 19, hi[1])), handrail(b, (lo[0], y + 2, lo[1]), (hi[0], y + 19, lo[1] + 1))
        handrail(b, (lo[0], y + 2, lo[1]), (lo[0] + 1, y + 19, hi[1])), handrail(b, (hi[0] - 1, y + 2, lo[1]), (hi[0], y + 19, hi[1]))
        lamp(b, (hi[0] - 4, y + 19, hi[1] - 4), (hi[0], y + 22, hi[1]))
    b.box((40, 186, 48), (60, 188, 80), ch(.4), up=ch(.6) + grate(), down=ch(-.8)), handrail(b, (40, 188, 79), (60, 205, 80))
    ladder_at(b, (30, 8, 90), (39, 92, 91)), ladder_at(b, (34, 78, 82), (43, 156, 83)), ladder_at(b, (46, 142, 73), (54, 202, 74))
    lug(b, 41, 208, 57, "z", "char", 1.4, 8), lug(b, 57, 208, 57, "z", "char", 1.4, 8)
    # ---- fired heater: a black drum over open burners, cone and stack ----
    for a in range(8):
        q = math.tau * (a + .5) / 8
        hx, hz = round(H[0] + 24 * math.sin(q)), round(H[1] + 24 * math.cos(q))
        b.box((hx - 2, 8, hz - 2), (hx + 2, 24, hz + 2), ch(.4), only=("north", "south", "east", "west"))
    m.part("burner").box((106, 12, 102), (134, 17, 130), Paint(lambda f: [f.set(i, j, ("fire", 3 if i % 7 in (2, 3, 4) and j > 0 else 1, 1)) for i in range(f.w) for j in range(f.h)] and None), only=("north", "south", "east", "west"), solid=False)
    hs = ch(.3) + vseam(22, 66, 110, 154) + hseam(4, 32) + bolts(y=6, pitch=5) + bolts(y=34, pitch=5) + recess(81, 12, 8, 8) + light(83, 14, 4, 4, "fire", 3) + recess(101, 12, 8, 8) + light(103, 14, 4, 4, "fire", 3) + text("H1", 81, 42) + run(30, 34, 20) + run(120, 34, 20)
    vcyl(b, H, 27, 22, 82, hs + box(0, 26, 200, 6, "green", .1), down=("brick", -.4))
    vcyl(b, H, 29, 80, 85, ch(.7) + bolts(y=1, pitch=5), ch(.4), down=("char", -1.3))
    cone(b, H, 27, 12, 85, 102, g(.1) + bolts(y=2, pitch=5) + smudge(5, 0, 14, 12, -1.2), n=16)
    vcyl(b, H, 11, 102, 172, fill("alu", -.5) + hseam(18, 36, 54) + box(0, 3, 100, 4, "orange", .3) + smudge(36, 0, 90, 16, -1.6), None, n=8)
    vcyl(b, H, 13, 170, 174, ch(.7), fill("oil", -1) + frame("char", .8, 3), n=8, down=("char", -1))
    for q in ((96, 85, 92), (144, 85, 92), (120, 85, 144)):
        bar(b, (H[0], 150, H[1]), q, fill("steel", 0), 1, 1)
    # ---- air cooler on its rack, exchangers underneath ----
    for px in (86, 118, 150):
        for pz in (12, 62):
            b.box((px, 8, pz), (px + 5, 64, pz + 5), g(0) + bolts(x=1, pitch=9))
    b.box((86, 40, 14), (155, 44, 18), g(0)), b.box((86, 40, 62), (155, 44, 66), g(0))
    ac = g(.1) + vseam(18, 36, 54) + ribs(6, 1, .5) + hseam(3)
    b.box((84, 62, 8), (157, 80, 70), ac, south=ac + box(22, 6, 27, 8, "green", -.6) + text("AC-1", 28, 8), up=g(.3) + vseam(36) + frame("green", .6, 2) + round_holes(((18, 31), (55, 31)), 16) + bolts(y=3, pitch=6), down=fill("alu", -1.4) + slots((0, -1.4)))
    for i, fx in enumerate((102, 139)):
        f = m.part("fan%d" % i, anim=anim("spin", (fx, 0, 39), (0, 1, 0), "work", scale=300))
        f.box((fx - 16, 81, 23), (fx + 16, 82, 55), None, up=fan("steel", 0, 6), solid=False)
    for px, y in ((106, 24), (136, 24)):
        hcyl(b, "z", (y, px), 10, 12, 74, lambda a: ("char", .6) if a in (8, 9, 10, 52, 53, 54) else ("green", .1), (None, g(.2) + bolts(y=4, pitch=4) + box(6, 6, 8, 6, "steel", -.4)), n=16)
        for pz in (24, 56):
            b.box((px - 8, 8, pz), (px + 8, 17, pz + 5), ch(.2))
    # ---- receiver drum over the pumps, south-west ----
    for px in (12, 66):
        for pz in (108, 136):
            b.box((px, 8, pz), (px + 5, 42, pz + 5), g(0) + bolts(x=1, pitch=9))
    b.box((10, 40, 104), (74, 44, 146), g(.1) + bolts(y=1, pitch=6), up=ch(.5) + grate() + frame("green", .3, 3), down=ch(-.8))
    hcyl(b, "x", (60, 125), 14, 12, 72, lambda a: ("char", .6) if a in (12, 13, 14, 45, 46, 47) else ("green", .1), (g(.2) + bolts(y=5, pitch=5), g(.2) + bolts(y=5, pitch=5) + box(9, 9, 10, 8, "steel", -.4)), n=16)
    for px in (24, 56):
        b.box((px, 44, 112), (px + 5, 54, 138), ch(.3))
    handrail(b, (10, 44, 145), (74, 61, 146)), ladder_at(b, (76, 8, 128), (77, 60, 137))
    for px in (24, 48):
        hcyl(b, "z", (15, px), 5, 112, 130, lambda a: ("char", (.8, -1)[a % 2] if 2 < a < 15 else .4), (None, ch(.5)), n=8)
        b.box((px - 6, 8, 130), (px + 6, 24, 138), g(.2) + bolts(y=2, pitch=4))
    # ---- pipework: big lines in lagging, small in bare steel ----
    pipe(b, [(50, 204, 45), (50, 204, 24), (82, 204, 24), (82, 90, 24), (94, 90, 24), (94, 80, 24)], 8, "alu", -.3)      # overhead vapour
    pipe(b, [(148, 72, 72), (148, 34, 72)][:2], 5, "alu", -.4), pipe(b, [(90, 58, 72), (90, 96, 72), (90, 96, 125), (66, 96, 125), (66, 74, 125)], 6, "alu", -.4)
    pipe(b, [(92, 50, 116), (82, 50, 116), (82, 50, 58), (66, 50, 58)], 8, "alu", -.3)                                 # transfer line, heater to column
    pipe(b, [(150, 12, 80), (150, 12, 98), (150, 60, 98), (140, 60, 98)], 5, "steel", -.4)
    for px in (16, 80, 144):                                     # couplings where the neighbours connect
        hcyl(b, "z", (12, px), 6, 1, 12, lambda a: ("steel", -.4), n=8, under=False)
        b.box((px - 8, 4, 0), (px + 8, 20, 2), fill("steel", -.6) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    for px in (48, 112):
        hcyl(b, "z", (12, px), 6, 146, 159, lambda a: ("steel", -.4), n=8, under=False)
        b.box((px - 8, 4, 158), (px + 8, 20, 160), fill("steel", -.6) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    pipe(b, [(16, 12, 10), (16, 12, 58), (31, 12, 58)], 6, "steel", -.5), pipe(b, [(80, 12, 10), (80, 12, 52), (69, 12, 52)], 6, "steel", -.5)
    pipe(b, [(48, 12, 148), (48, 12, 139)], 6, "steel", -.5)
    valve(b, 16, 15, 30), valve(b, 80, 15, 30), valve(b, 144, 15, 8)
    k = ch(.4)
    b.box((84, 8, 136), (98, 40, 152), k, south=k + rack_door(), east=k + louvre(3, 5, 10, 12), up=k)
    return m


def rack_door():
    return door(1, 2, 12, 28) + light(3, 6, 3, 1, "go", 0) + light(8, 6, 3, 1, "amber", 0) + text("P1", 3, 12)


def round_holes(cs, r):
    """Fan throats: dark, with a rolled lip."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                for cx, cy in cs:
                    d = math.hypot(x + .5 - cx, y + .5 - cy)
                    if d < r:
                        f.set(x, y, T("oil", -.5))
                    elif d < r + 1.5:
                        f.set(x, y, T("steel", .4))
    return Paint(fn)


def models():
    return [refinery()]
