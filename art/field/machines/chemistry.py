"""Chemistry: green process plant on skids."""
import math
from kit import anim, Model
from kit.model import DIRS, spin
from kit.paint import Paint
from painters import (
    _G, add, bars, bolts, box, brushed, door, fan, fill, frame, grate, h01, hseam, lattice, light, louvre, noise, pocket, rack, recess, ribs, run,
    shade, slots, smudge, T, text, vseam)
from shapes import bar, cone, handrail, hcyl, ladder_at, lamp, lug, pipe, round_cap, skid, strut, vcyl


# ==== chemical-plant ==== from bw-field/chemical.py
# Chemical plant: a skid-mounted process unit. A tall lagged column, a
# jacketed green reactor on legs, a receiver drum, and the pipework between.


def valve(p, x, y, z, axis="up"):
    p.box((x - 1, y, z - 1), (x + 1, y + 4, z + 1), fill("steel", 0))
    p.box((x - 3, y + 4, z - 3), (x + 3, y + 5, z + 3), None, up=Paint(lambda f: [f.set(i, j, T("valve", 0) if (i in (0, 5) or j in (0, 5) or i in (2, 3) or j in (2, 3)) and not (i in (0, 5) and j in (0, 5)) else None) for j in range(6) for i in range(6)] and None),
          down=fill("valve"), south=fill("valve"), east=fill("valve", -.5), north=fill("valve"), west=fill("valve", -.5), solid=False)


def plant():
    m = Model("chemical-plant", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = lambda d=.1: fill("green", d)                            # noqa: E731
    # skid: I-beam frame, grating, drip curb
    skid(b, (2, 2), (94, 94), 0, 6, "char", ns=pocket(22, -33, y=1, h=3, c="green"), ew=pocket(22, -33, y=1, h=3, c="green"), up=fill("char", .5) + grate() + box(0, 0, 92, 4, "green") + box(0, -1, 92, 4, "green") + box(0, 0, 4, 92, "green") + box(-1, 0, 4, 92, "green") + box(43, 0, 6, 92, "green") + box(0, 39, 92, 6, "green"))
    # column: green skirt, lagged shell, green head
    C = (24, 26)
    lag = (fill("alu", 0) + hseam(9, 21, 33, 45, 57, 69) + slots((0,) * 11 + (-.8,), "v") + shade(0, 0, 64, 1, 1) + run(30, 21, 16) + run(43, 45, 20) + run(12, 33, 18))
    vcyl(b, C, 12, 6, 22, g() + bolts(y=2, pitch=4) + bolts(y=12, pitch=4), g(0), n=8, rim=False)
    vcyl(b, C, 10, 22, 104, lag)
    vcyl(b, C, 10, 104, 118, g(.2) + hseam(2) + bolts(y=10, pitch=4), g(.3) + bolts(y=3, pitch=5), rim=False)
    lamp(b, (22, 119, 29), (26, 123, 33), "red", 0)
    # platform round the column, ladder up the south side
    b.box((6, 80, 8), (42, 82, 46), fill("char", .2), up=fill("char", .6) + grate() + box(0, 0, 36, 2, "char", .3) + box(0, -1, 36, 2, "char", .3), down=fill("char", -.4))
    handrail(b, (6, 82, 45), (32, 99, 46)), handrail(b, (41, 82, 8), (42, 99, 46)), handrail(b, (6, 82, 8), (7, 99, 46)), handrail(b, (6, 82, 8), (42, 99, 9))
    for x in (8, 38):
        strut(b, "x", (x, x + 2), (66, 33), (80, 43), fill("char", .1), 2)
    ladder_at(b, (33, 6, 44), (41, 97, 45))
    # reactor: unrolled 128 wide, south at 64
    R = (64, 62)
    for x, z in ((49, 47), (75, 47), (49, 73), (75, 73)):
        b.box((x, 6, z), (x + 4, 22, z + 4), fill("char", .3)), b.box((x - 1, 6, z - 1), (x + 5, 8, z + 5), fill("char", .1))
    sh = (g() + vseam(16, 48, 80, 112) + hseam(8) + box(0, 28, 160, 4, "char", .3) + bolts(y=29, pitch=5) + text("R2", 65, 13) + text("8T", 65, 20) + bolts(y=2, pitch=5) + run(90, 9, 16) + run(74, 9, 12, w=2) + run(104, 9, 18) + run(40, 9, 15))
    vcyl(b, R, 20, 18, 60, sh, down=("green", -1.6))
    vcyl(b, R, 21, 58, 62, fill("char", .4) + bolts(y=1, pitch=4, d=1.6), fill("char", .2) + bolts(y=2, pitch=4), down=("char", -1.5), rim=False)
    cone(b, R, 20, 12, 62, 70, g(.3) + bolts(y=2, pitch=4)), vcyl(b, R, 12, 69, 71, g(.3), g(.5), n=8, rim=False)
    lug(b, 48, 62, 61, "z", "char", 1.4, 8), lug(b, 78, 62, 61, "z", "char", 1.4, 8), lug(b, 24, 118, 25, "x", "char", 1.4, 8)
    b.box((58, 70, 56), (70, 78, 68), fill("char", .4) + bolts(y=1, pitch=4) + hseam(5))
    vcyl(b, R, 5, 80, 94, fill("char", .3) + slots((.6, -1.2), "v"), fill("char", .6), n=8)
    b.box((69, 82, 60), (72, 89, 65), fill("char", .5))
    # receiver drum on saddles, along the west side
    hcyl(b, "z", (30, 17), 10, 52, 90, lambda a: ("char", .5) if a in (9, 10, 27, 28) else ("green", -1.2 if a in (4, 33) else .1), (g(), g() + bolts(y=9, pitch=3, start=3) + box(6, 5, 8, 6, "steel", -.4)), n=16)
    for z in (59, 77):
        b.box((9, 6, z), (25, 23, z + 5), fill("char", .2))
    # pipework
    pipe(b, [(32, 111, 26), (46, 111, 26), (46, 88, 26), (46, 88, 62)][:3], 4, "alu", -.6)
    pipe(b, [(46, 88, 26), (46, 72, 26), (62, 72, 26), (62, 72, 50)], 4, "alu", -.6)
    pipe(b, [(24, 30, 48), (24, 30, 36)], 4, "alu", -.5)
    pipe(b, [(27, 24, 70), (38, 24, 70), (38, 24, 62), (45, 24, 62)], 4, "steel", -.8)
    pipe(b, [(80, 12, 9), (80, 12, 30), (80, 40, 30), (76, 40, 30), (76, 40, 48)], 4, "steel", -.6)
    pipe(b, [(80, 12, 88), (80, 12, 82), (72, 12, 82), (72, 12, 76)][:3], 4, "steel", -.6)
    pipe(b, [(16, 12, 88), (16, 12, 50), (32, 12, 50), (32, 12, 38)][:3], 4, "steel", -.6)
    valve(b, 80, 14, 20), valve(b, 80, 42, 30), valve(b, 24, 14, 50)
    # pump and panel
    hcyl(b, "x", (13, 20), 5, 56, 72, lambda a: ("green", (.6, -1.0)[a % 2] if 2 < a < 12 else 0), (g(), g()), n=8)
    b.box((55, 6, 15), (73, 9, 25), fill("char", 0)), b.box((48, 7, 14), (56, 20, 26), fill("iron", .4) + bolts(y=2, pitch=3))
    cab = fill("char", .5)
    b.box((84, 6, 46), (92, 36, 64), cab, east=cab + door(1, 2, 16, 26) + light(4, 5, 3, 1, "go", 0) + light(9, 5, 3, 1, "amber", 0) + box(4, 9, 9, 4, "glass", 0), south=cab + louvre(1, 4, 6, 9))
    for x, z0, z1 in ((16, 1, 9), (80, 1, 9), (16, 87, 95), (80, 87, 95)):
        hcyl(b, "z", (12, x), 6, z0, z1, lambda a: ("steel", -.5), n=8, under=False)
        z = 0 if z0 == 1 else 94
        b.box((x - 8, 4, z), (x + 8, 20, z + 2), fill("steel", -.7) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    lamp(b, (6, 97, 44), (9, 100, 47)), lamp(b, (39, 97, 44), (42, 100, 47))
    s = m.part("agitator", anim=anim("spin", (R[0], 0, R[1]), (0, 1, 0), "work", scale=360))
    s.box((R[0] - 3, 78, R[1] - 3), (R[0] + 3, 80, R[1] + 3), fill("steel", .6))
    return m


# ==== oil-refinery ==== from bw-field/refinery.py
# Oil refinery: a skid-mounted crude unit. The column travels lying in a lattice
# strongback and is stood up in it; the fired heater, the air cooler and the
# receiver come as three more lifts, and one pipe run ties them together.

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


# ==== cryogenic-plant ==== from fp-cryogenic-plant/coldbox.py
# Cryogenic plant: a packaged air-separation cold box. The insulated box stands
# bolted together from two lifts with the head of its distillation column coming
# out of the roof; two vacuum-jacketed vessels on its west side feed it, a
# turbo-expander makes the cold, and a bank of finned vaporizers, furred with
# frost, sends the products out warm.

NAME = "cryogenic-plant"
DECK = 8
BOX = (48, 16, 112, 80)                                  # the cold box: x0, z0, x1, z1
TOP, NECK = 136, 186                                     # its roof; the column's shoulder
COL = (80, 48)
FRONT = (50, 80, 110, 112)                               # the exchanger box before it
LOW = 84
LINE = 92                                                # height of the cold lines between box, vessels and vaporizers
VES = ((23, 48), (23, 104))
VR, VTOP = 20, 100
FIN = (120, 16, 152, 80)                                 # vaporizer bank
AX, AY = 138, 34                                         # expander shaft
g = lambda d=.15: fill("green", d)                       # noqa: E731
dk = lambda d=.6: fill("graphite", d)                    # noqa: E731


def w(d=.5):
    """Cold white enamel, laid on in large quiet sheets."""
    return Paint(lambda f: [f.set(x, y, T("enamel", d + .55 + .25 * (noise(x, y, 13, f.w) - .5))) for y in range(f.h) for x in range(f.w)] and None)


def prune(b, n, keep):
    """Drop faces nobody can see: `keep(normal)` for every box added since n."""
    for q in b.boxes[n:]:
        for d in q.paint:
            v = DIRS[d][0]
            if q.rot:
                o = q.rot[2]
                p = spin((o[0] + v[0], o[1] + v[1], o[2] + v[2]), q.rot)
                v = [p[k] - o[k] for k in range(3)]
            if q.paint[d] and not keep(v):
                q.paint[d] = None


# ---- frost and marks ---------------------------------------------------------------
def rime(edge, deep, seed=1, x0=0, x1=None, start=0, keep=0.0):
    """Frost growing from one edge of a face: solid where the cold is, then a
    ragged fringe. From the top it hangs in runs, from the bottom it climbs."""
    def fn(f):
        across = f.w if edge in "tb" else f.h
        for a in range(x0, across if x1 is None else x1):
            reach = deep * (.35 + .9 * noise(a, 0, 5, seed) + .25 * (h01(a, 3, seed) - .5))
            for e in range(start, min(f.h if edge in "tb" else f.w, start + int(reach) + 3)):
                x, y = {"t": (a, e), "b": (a, f.h - 1 - e), "l": (e, a), "r": (f.w - 1 - e, a)}[edge]
                if not (0 <= x < f.w and 0 <= y < f.h) or not f.get(x, y):
                    continue
                k = (e - start) / max(1, reach)
                if k < 1 and h01(x, y, seed + 9) > max(0, k - .7) * 1.8 + keep:
                    f.set(x, y, T("frost", 2.5 - 1.3 * k + .8 * (noise(x, y, 4, seed + 4) - .5)))
    return Paint(fn)


def furred(d=0, seed=1):
    """A line too cold to touch: frost all over, thin where it has flaked."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                n = noise(x, y, 4, seed)
                f.set(x, y, T("frost", d + 1.5 + 1.4 * (n - .5)) if n > .1 else T("stainless", .8))
    return Paint(fn)


def big(s, x, y, k=2, m="green", d=.4):
    """Unit numbers, k pixels to a stencil dot, with the stencil's bridges."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        for a in range(k):
                            for b_ in range(k):
                                f.set(X + i * k + a, y + j * k + b_, T(m, d + .4 * (h01(X + i, j, 6) - .5)))
            X += 4 * k
    return Paint(fn)


def gauge(x, y, h, full=.6, wide=3, d=0):
    """A lit sight glass: pale cold liquid to its level, dark above, in a steel channel."""
    def fn(f):
        f.rect(x - 2, y - 2, wide + 4, h + 4, T("graphite", .4))
        for j in range(h):
            wet = j >= h * (1 - full)
            for i in range(wide):
                f.set(x + i, y + j, ("cold", (6 if j == int(h * (1 - full)) + (h * (1 - full) % 1 > 0) else 5 if i < 2 else 4) + d if wet else 1, 1))
            if j % 6 == 0:
                f.set(x + wide + 1, y + j, T("stencil", 0))
    return Paint(fn)


# ---- the cold box ------------------------------------------------------------------
def panel(rows, cols):
    """Welded casing: large flat sheets, each stiffened by two rolled channels."""
    def fn(f):
        w(.6)(f)
        for c in range(1, cols):
            x = round(f.w * c / cols)
            for y in range(f.h):
                add(f, x - 1, y, .5), add(f, x, y, -1.4)
        for r in range(1, rows):
            y = round(f.h * r / rows)
            for x in range(f.w):
                add(f, x, y - 1, .6), add(f, x, y, .2), add(f, x, y + 1, -1.5), add(f, x, y + 2, -.4)
    return Paint(fn)


def manway(cx, cy, r=7, m="stainless", d=.6):
    """A round bolted cover: how the insulation goes in and comes out."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, c = x + .5 - cx, y + .5 - cy
                q = math.hypot(a, c)
                if q < r + 1.2:
                    f.set(x, y, T(m, d + (-2.2 if q > r else .5 if c < -r * .55 else -.5 if c > r * .6 else 0) + (1.3 if r - 2.2 < q < r - .8 and int(math.atan2(a, c) * 12 / math.tau + 12.5) % 2 else 0)))
        f.rect(int(cx) - 3, int(cy) - 1, 6, 1, T("char", 0))
    return Paint(fn)


def coldspot(cx, cy, r, seed):
    """Rime where something cold comes through the casing."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot((x + .5 - cx), (y + .5 - cy) * (.7 if y > cy else 1.1)) / r
                if q + .8 * (noise(x, y, 5, seed) - .5) < .8:
                    f.set(x, y, T("frost", 2.6 - 1.2 * q))
    return Paint(fn)


def hatch(x, y, wide=16, tall=34):
    """A walk-in door in the family green, with a pane and a lamp over it."""
    return box(x, y, wide, tall, "green", .5) + door(x, y, wide, tall, d=0) + box(x + 5, y + 5, 6, 7, "glass", 1) + light(x + 4, y - 4, 8, 2, "room", 4)


def cold_box(b, m):
    x0, z0, x1, z1 = BOX
    H = TOP - DECK
    skin = panel(6, 2)
    south = skin + big("CB1", 7, 10, 2) + rime("t", 6, 3)
    east = skin + big("CB1", 7, 10, 2) + manway(48, 18) + coldspot(32, TOP - 92, 11, 7) + text("-196 C", 8, 28, "ink") + rime("t", 6, 4)
    north = skin + hatch(8, H - 35) + big("CB1", 35, 10, 2) + text("-196 C", 35, 28, "ink") + text("38 T", 35, 35, "ink") + manway(16, 18) + rime("b", 18, 6, 18, 46) + rime("t", 6, 5)
    west = skin + big("CB1", 35, 10, 2) + manway(16, 18) + coldspot(32, TOP - 92, 11, 8) + rime("t", 6, 6)
    b.box((x0, DECK, z0), (x1, TOP, z1), skin, south=south, east=east, north=north, west=west,
          up=w(.5) + frame("green", .5, 3) + ring_shadow(32, 32, 20))
    for x in (x0 - 2, x1 - 4):                           # corner posts, the lifting frame of each half
        for z in (z0 - 2, z1 - 4):
            b.box((x, DECK, z), (x + 6, TOP + 2, z + 6), g(.2) + bolts(x=2, pitch=8, start=4), up=g(.7))
    for y in (TOP - 5, 70):                              # the roof girt and the joint between the lifts
        b.box((x0 - 1, y, z0 - 1), (x1 + 1, y + (4 if y > 100 else 6), z1 + 1), g(.25) + (bolts(y=1, pitch=5) + hseam(3) if y < 100 else bolts(y=1, pitch=8)))
    # column head: out of the roof through a frosted boot
    vcyl(b, COL, VR, TOP, NECK, brushed(.5) + hseam(8, 34) + box(0, 9, 200, 10, "green", .3) + hseam(18) + bolts(y=10, pitch=5) + rime("b", 20, 8) + sum_text("C1", 12), n=16)
    head(b, COL, NECK, 11)
    vcyl(b, COL, 5, NECK + 11, NECK + 18, dk(.8) + bolts(y=2, pitch=3), dk(1.2) + box(None, None, 4, 4, "steel", 1), n=8, rim=False)
    for x, z in ((54, 21), (104, 33), (54, 62), (104, 74)):
        lug(b, x + 2, TOP, z, "x", "green", .9, 8)
    # relief vents: tall, bent over, choked with rime
    for x, z, s in ((53, 73, -1), (107, 21, 1)):
        vent(b, x, z, TOP, 40, s)
    handrail(b, (x0, TOP, z1 - 1), (x1, TOP + 17, z1), "steel", .6), handrail(b, (x0, TOP, z0), (x1, TOP + 17, z0 + 1), "steel", .6)
    handrail(b, (x0, TOP, z0), (x0 + 1, TOP + 17, z1), "steel", .6), handrail(b, (x1 - 1, TOP, z0), (x1, TOP + 17, z1), "steel", .6)


def sum_text(s, y, m="stencil"):
    """The same stencil on the four square faces of a vessel."""
    a = text(s, 60, y, m) + text(s, 28, y, m) + text(s, 92, y, m)
    return a + text(s[0], 124, y, m) + text(s[1], 0, y, m)


def tread():
    """Raised tread bars, so that a roof reads as something to walk on."""
    return Paint(lambda f: [add(f, x, y, -1) for y in range(f.h) for x in range(f.w) if (x + 2 * (y // 3 % 2)) % 4 == 0 and y % 3 < 2] and None)


def ring_shadow(cx, cy, r):
    """Frost on the plate round a cold vessel's foot."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                d = math.hypot(x + .5 - cx, y + .5 - cy) - r
                if 0 < d < 9 * (.3 + noise(x, y, 5, 14)):
                    f.set(x, y, T("frost", 2.2 - .16 * d))
    return Paint(fn)


def vent(b, x, z, y, h, s):
    b.box((x - 2, y, z - 2), (x + 2, y + h, z + 2), None, side=fill("stainless", .3) + rime("t", 20, x))
    lo, hi = (x - 2, x + 9) if s > 0 else (x - 9, x + 2)
    b.box((lo, y + h, z - 2), (hi, y + h + 4, z + 2), furred(.4, x))
    m = hi - 4 if s > 0 else lo
    b.box((m, y + h - 7, z - 2), (m + 4, y + h, z + 2), None, side=furred(.8, x + 1) + icicles(), only=("north", "south", "east", "west"), solid=False)


def icicles():
    return Paint(lambda f: [f.set(x, y, None) for x in range(f.w) for y in range(f.h) if y > f.h * (.45 + .55 * h01(x, f.w, 12))] and None)


def head(b, c, y, tall, r=VR, seed=2):
    """A dished head in two rings of gores and a flat crown."""
    a, d = round(tall * .55), tall - round(tall * .55)
    low = lambda i: brushed(0) + hseam(1) + rime("t", 7, seed + i)            # noqa: E731
    cone(b, c, r, r - 4, y, y + a, low, n=16)
    cone(b, c, r - 4, 9, y + a, y + tall, lambda i: furred(.3, seed + i), n=16)
    q = b.box((c[0] - 9, y + tall - 1, c[1] - 9), (c[0] + 9, y + tall, c[1] + 9), None, up=round_cap(furred(.5, seed), 9.4, 16), solid=False)
    q.facet = "lrtb"


# ---- lines --------------------------------------------------------------------------
def cold(seed, end=0):
    """A bare cold line: rime all round it, a clean clamp every so often."""
    def fn(a):
        return ("stainless", .9) if a % 14 == 13 else ("frost", 1.5 + .8 * h01(a, seed, 2))
    return fn


def elbow(b, c, r=6):
    """A forged corner block, bolted, white on top."""
    q = brushed(.5, "h") + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3)
    b.box([v - r for v in c], [v + r for v in c], q + rime("t", 5, c[0]), up=furred(.6, c[2]))


# ---- the exchanger box, the front -----------------------------------------------------
def exchanger(b, m):
    x0, z0, x1, z1 = FRONT
    H = LOW - DECK
    skin = panel(4, 1)
    front = skin + hatch(7, H - 35) + text("CB-2", 7, 9, "ink") + text("21 T", 7, 16, "ink") + rime("b", 14, 21, 20, 44) + rime("t", 5, 27)
    b.box((x0, DECK, z0), (x1, LOW, z1), skin, south=front, east=skin + coldspot(15, LOW - 66, 10, 22) + rime("t", 5, 26) + rime("b", 8, 24), west=skin + coldspot(12, LOW - 50, 9, 23),
          up=fill("enamel", .3) + tread() + frame("green", .5, 3))
    for x in (x0 - 2, x1 - 4):
        b.box((x, DECK, z1 - 4), (x + 6, LOW + 2, z1 + 2), g(.2) + bolts(x=2, pitch=8, start=4), up=g(.7))
    b.box((x0 - 1, LOW - 5, z0), (x1 + 1, LOW - 1, z1 + 1), g(.25) + bolts(y=1, pitch=8))
    for lo, hi in (((x0, z1 - 1), (x1, z1)), ((x0, z0), (x0 + 1, z1)), ((x1 - 1, z0), (x1, z1))):
        handrail(b, (lo[0], LOW, lo[1]), (hi[0], LOW + 17, hi[1]), "steel", .6)
    # level column with its follower
    b.box((95, 24, z1), (103, 78, z1 + 3), dk(.8), south=dk(.8) + gauge(3, 4, 46, 1, 2, -1))
    m.part("follower", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=40)).box((94, 28, z1 + 1), (104, 32, z1 + 5), fill("orange", .6) + box(0, 1, 10, 1, "stencil", 1))
    ladder_at(b, (x1 + 1, DECK, 82), (x1 + 2, LOW + 14, 90), "safety", .3)
    ladder_at(b, (92, LOW, BOX[3] + 1), (100, TOP + 14, BOX[3] + 2), "safety", .3)


# ---- vacuum-jacketed vessels ----------------------------------------------------------
def vessels(b):
    for k, c in enumerate(VES):
        H = VTOP - DECK
        lv = (.72, .45)[k]
        s = (brushed(.4) + hseam(12, 50) + box(0, H - 18, 200, 18, "green", .1) + hseam(H - 19) + bolts(y=H - 4, pitch=5) + bolts(y=H - 15, pitch=5) + box(0, 12, 200, 10, "green", .2)
             + sum_text("V%d" % (k + 1), 15) + gauge(62, 28, 38, lv) + gauge(30, 28, 38, lv) + rime("t", 9, 31 + k))
        n = len(b.boxes)
        vcyl(b, c, VR, DECK, VTOP, s, n=16)
        prune(b, n, lambda v: not (v[0] > -.1 and abs(v[2]) < (.5 if k else .2)) or v[0] < 0)
        head(b, c, VTOP, 10, seed=40 + 20 * k)
        vcyl(b, c, 5, VTOP + 9, VTOP + 15, brushed(.8) + rime("b", 4, 5), dk(1.3) + box(None, None, 4, 4, "steel", 1), n=8, rim=False)
        for x in (-15, 15):
            lug(b, c[0] + x, VTOP + 3, c[1], "x", "green", .8, 6)
    for y in (32, 88):                                   # between the vessels, and from each into the boxes
        hcyl(b, "z", (y, 23), 5, 67, 85, cold(1), n=8)
    hcyl(b, "x", (LINE, 48), 5, 42, 48, cold(2), n=8)
    hcyl(b, "x", (50, 100), 5, 42, 50, cold(3), n=8)


# ---- finned vaporizers -----------------------------------------------------------------
def fin(seed, cuts=()):
    """One extruded aluminium fin, white with rime from the foot up."""
    def fn(f):
        for x in range(f.w):
            top = f.h * (.5 + .35 * noise(x + seed * 5, 0, 5, seed))
            for y in range(f.h):
                if x in cuts:
                    f.set(x, y, None)
                    continue
                e = f.h - 1 - y
                if e < top - 6 * h01(x, y, seed) * (e > top - 9):
                    f.set(x, y, T("frost", 2.3 - 1.3 * e / top + .8 * (noise(x, y, 5, seed) - .5)))
                else:
                    f.set(x, y, T("alu", .5 + .5 * (h01(x, 2, seed) - .5)))
    return Paint(fn)


def stars(f):
    for y in range(f.h):
        for x in range(f.w):
            a, c = x % 16 - 7.5, y % 16 - 7.5
            r = math.hypot(a, c)
            on = r < 7.4 and (min(abs(a), abs(c)) < 1 or abs(abs(a) - abs(c)) < .6)
            f.set(x, y, T("char", 0) if r < 1.6 else T("stainless", 2.4) if r < 3.4 else T("alu", 2) if on else None)


def vaporizers(b):
    x0, z0, x1, z1 = FIN
    y0, y1 = 16, LINE - 5
    b.box((x0, DECK, z0), (x1, y0, z1), g(.1) + bolts(y=2, pitch=7) + rime("t", 5, 50), up=dk(.2) + grate() + spill(16, 32, 17, 36, 96))
    for i, x in enumerate((x0 + 8, x0 + 24)):            # the long fins, both rows
        b.box((x, y0, z0 + 1), (x + 1, y1, z1 - 1), fin(60 + i, (14, 15, 30, 31, 46, 47)), only=("east", "west"), solid=False).facet = "lr"
    for j in range(4):
        z = z0 + 8 + 16 * j
        b.box((x0 + 1, y0, z), (x1 - 1, y1, z + 1), fin(64 + j, (14, 15)), only=("north", "south"), solid=False).facet = "lr"
        for i in range(2):
            x = x0 + 8 + 16 * i
            for a in (45, -45):
                b.box((x - 7, y0, z), (x + 7, y1, z + 1), fin(70 + i + 2 * j), only=("north", "south"), solid=False, rot=("y", a, (x, y0, z + .5))).facet = "lr"
    b.box((x0, y1 - 1, z0), (x1, y1, z1), None, up=Paint(stars), solid=False).facet = "lrtb"
    for x in (x0, x1 - 3):                               # the frame it travelled in
        for z in (z0, z1 - 3):
            b.box((x, y0, z), (x + 3, y1 + 2, z + 3), g(.3), up=g(.8))
    for y in (52, y1 - 2):
        b.box((x0, y, z0), (x1, y + 3, z1), g(.4), only=("north", "south", "east", "west"), solid=False)
    hcyl(b, "z", (LINE, 136), 4, z0 + 5, z1 - 5, lambda a: ("green", .5) if a % 16 in (2, 3) else ("stainless", .8), (brushed(.8), brushed(.8)), n=8)
    hcyl(b, "x", (LINE, 48), 5, 112, 133, cold(7), n=8)


# ---- the turbo-expander -----------------------------------------------------------------
def expander(b, m):
    b.box((120, DECK, 90), (156, 14, 146), g(.1) + bolts(y=2, pitch=7), up=dk(1.2) + frame("green", .3, 3))
    # brake generator: finned green drum on its feet
    b.box((127, 14, 94), (149, 24, 112), dk(.6), only=("north", "south", "east", "west"))
    hcyl(b, "z", (AY, AX), 12, 92, 113, lambda a: ("green", (.9, -.9)[a % 2] if 3 < a < 17 else .4), (g(.3) + bolts(y=3, pitch=4), g(.3) + bolts(y=3, pitch=4)), n=8)
    # cold end: a scroll casing, white over, bolted up from two rings
    b.box((130, 14, 124), (146, 20, 136), dk(.6), only=("north", "south", "east", "west"))
    hcyl(b, "z", (AY, AX), 15, 123, 135, lambda a: ("graphite", 1.6) if a in (5, 6) else ("frost", 1.5 + 1.0 * h01(a, 4, 8)), (frosted_disc(81), frosted_disc(82)), n=16)
    hcyl(b, "z", (AY, AX), 7, 135, 143, cold(4), (None, dk(1.2) + disc(4, "stainless", 1) + disc(1.5, "char", 0)), n=8)
    # the shaft between, turning, behind mesh
    s = m.part("shaft", anim=anim("spin", (AX, AY, 0), (0, 0, 1), "work", scale=720))
    turn = Paint(lambda f: [f.set(x, y, T("safety", 1) if (x + y) % 8 < 3 else T("steel", 1.4)) for x in range(f.w) for y in range(f.h)] and None)
    s.box((AX - 4, AY - 4, 113), (AX + 4, AY + 4, 123), None, side=turn, up=turn, down=turn, only=("up", "down", "east", "west"))
    hcyl(s, "z", (AY, AX), 12, 116, 120, lambda a: ("steel", 1.2), n=8)
    rim = round_cap(fill("steel", .6) + disc(9, "steel", -.6) + sector(), 12, 8)
    s.box((AX - 12, AY - 12, 116), (AX + 12, AY + 12, 120), None, north=rim, south=rim, solid=False).facet = "lrtb"
    b.box((AX - 15, 14, 114), (AX + 15, 50, 122), wire(), only=("east", "west", "up"), solid=False)
    # discharge: up, back over the generator and into the exchanger box
    vcyl(b, (AX, 129), 5, 48, 60, brushed(.6) + rime("b", 12, 9), n=8)
    elbow(b, (AX, 66, 129))
    hcyl(b, "z", (66, AX), 5, 105, 123, cold(5), n=8)
    elbow(b, (AX, 66, 99))
    hcyl(b, "x", (66, 99), 5, 110, 132, cold(6), n=8)


def sector():
    """Quarters in safety yellow, so that a turning disc is seen to turn."""
    return Paint(lambda f: [f.set(x, y, T("safety", .8)) for y in range(f.h) for x in range(f.w)
                            if 5 < math.hypot(x - 11.5, y - 11.5) < 12 and (x < 12) != (y < 12)] and None)


def wire():
    """An open guard: rods along the shaft, so that what turns behind it shows."""
    return Paint(lambda f: [f.set(x, y, T("safety", .4) if x in (0, f.w - 1) or y in (0, f.h - 1) or (x if f.h > f.w else y) % 7 == 3 else None) for y in range(f.h) for x in range(f.w)] and None)


def frosted_disc(seed):
    return brushed(.6) + bolts(y=4, pitch=4) + rime("t", 13, seed) + rime("b", 5, seed + 1) + disc(6, "graphite", 1.2)


# ---- ports, valves, panel ------------------------------------------------------------------
def port(b, x, south, inner):
    """A stub of the approved pipe, bore 20, ending in a bolted steel flange at the tile edge."""
    a0, a1 = (inner, 157) if south else (3, inner)
    band = 150 if south else 9
    n = len(b.boxes)
    hcyl(b, "z", (12, x), 10, a0, a1, lambda a: ("green", .9) if band <= a + a0 < band + 3 else ("alu", .5), n=16)
    prune(b, n, lambda v: v[1] > -.1)
    mouth = fill("steel", .4) + nuts(10.6, 12) + disc(9.2, "steel", 1.6) + disc(8.4, "ink", 0) + Paint(lambda f: [f.set(i, j, T("alu", -2.3 + .12 * (j - 12))) for j in range(13, f.h) for i in range(f.w) if 6.5 < math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) < 8.4] and None)
    lo, hi = (156, 159) if south else (1, 4)            # the kit adds the drawn face a pixel out
    back = fill("steel", .2)
    hcyl(b, "z", (12, x), 12, lo, hi, lambda a: ("steel", .3 if a in (1, 2) else .9), (back, mouth) if south else (mouth, back), n=8)


def nuts(r, n):
    def fn(f):
        for k in range(n):
            q = math.tau * (k + .5) / n
            x, y = int(f.w / 2 + r * math.sin(q)), int(f.h / 2 + r * math.cos(q))
            f.set(x, y, T("char", -.5))
    return Paint(fn)


def disc(r, m, d):
    return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r] and None)


def valve_cryogenic(b, x, z):
    """A cryogenic valve: the long bonnet keeps the wheel out of the cold."""
    b.box((x - 4, 20, z - 4), (x + 4, 26, z + 4), dk(1.2) + bolts(y=1, pitch=3), up=dk(1.5))
    b.box((x - 1, 26, z - 1), (x + 1, 42, z + 1), None, side=fill("stainless", .9) + rime("b", 7, x))
    b.box((x - 5, 42, z - 5), (x + 5, 43, z + 5), None, up=Paint(hand), down=Paint(hand), solid=False)


def hand(f):
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x - 4.5, y - 4.5)
            f.set(x, y, T("valve", .6) if 3.6 < r < 5.2 or r < 1.2 or (r < 4 and (x in (4, 5) or y in (4, 5))) else None)


def deck():
    d = dk(1.3) + vseam(45, 116) + box(0, 0, 156, 4, "green", .2) + box(0, -1, 156, 4, "green", .2) + box(0, 0, 4, 156, "green", .2) + box(-1, 0, 4, 156, "green", .2)
    walk = Paint(lambda f: [add(f, x, y, .5 if y % 3 == 0 else (-.6 if x % 2 else -1.4)) for y in range(112, 150) for x in range(4, 114)] and None)
    return d + walk + spill(78, 114, 26, 14, 92) + spill(78, 8, 24, 9, 93) + spill(21, 74, 16, 14, 94)


def spill(cx, cy, rx, ry, seed):
    """Where cold air pours on to the deck it leaves a white patch."""
    def fn(f):
        for y in range(max(0, cy - ry), min(f.h, cy + ry)):
            for x in range(max(0, cx - rx), min(f.w, cx + rx)):
                r = math.hypot((x - cx) / rx, (y - cy) / ry)
                if r + .7 * (noise(x, y, 5, seed) - .5) < .8:
                    f.set(x, y, T("frost", 1.8 - 1.4 * r))
    return Paint(fn)


def plant_cryogenic():
    m = Model(NAME, (5, 5), "none", res=32, contact=0, pose={"work": .3, "progress": .7})
    b = m.part("body")
    mk = pocket(33, 50, -61, -44, y=2, w=11, c="green")
    skid(b, (2, 2), (158, 158), 0, DECK, "graphite", up=deck(), ns=mk + text("65 T", 71, 1), ew=mk + text("65 T", 71, 1), d=1)
    cold_box(b, m), exchanger(b, m), vessels(b), vaporizers(b), expander(b, m)
    port(b, 16, True, 112), port(b, 80, True, 112), port(b, 144, True, 143)
    port(b, 16, False, 40), port(b, 80, False, 16), port(b, 144, False, 16)
    valve_cryogenic(b, 16, 138), valve_cryogenic(b, 80, 134)
    b.box((32, DECK, 128), (50, 44, 144), dk(1), south=rack(3), east=dk(1) + louvre(3, 6, 10, 14), up=dk(1.5))
    lamp(b, (107, LOW + 17, 109), (110, LOW + 20, 112), "room", 4), lamp(b, (50, LOW + 17, 109), (53, LOW + 20, 112), "room", 4)
    m.part("beacon").box((79, NECK + 17, 47), (82, NECK + 21, 50), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0, 1))), glow=True)
    return m


MODELS = {
    "chemical-plant": plant,
    "oil-refinery": refinery,
    "cryogenic-plant": plant_cryogenic,
}
