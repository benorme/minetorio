"""Electric mining drill: a flight-auger rig. Laced mast over the hole, a
machine house and a glazed cab behind it, winch and rope, a chute to the north."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, chequer, cloth, door, fill, h01, hazard, hseam, lattice, light, louvre, noise, plate, recess,
                      ribs, run, shade, slots, smudge, text, vseam)
from shapes import FACES, bolt_heads, handrail, hcyl, ladder_at, lamp, pipe, slope, strut, vcyl

AX = (70, 34)


def flight(f):
    """A screw flight wound round the stem: bright edge, dark hollow."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y + x * 14 / f.w) % 14
            f.set(x, y, T("steel", 1.6 if k < 1.5 else .2 if k < 4 else -.8 if k < 6 else -2.2 if k < 11 else -1.3))


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = fill("yellow", .1)
    for x in (5, 79):
        b.box((x, 0, 2), (x + 12, 7, 94), fill("char", 0) + shade(0, 1, 92, 4, -1) + bolts(y=3, pitch=10, d=1.8))
    b.box((3, 7, 4), (93, 11, 92), fill("char", 0) + hseam(1), up=fill("char", .1) + chequer() + vseam(48) + smudge(67, 32, 26, 24, -1.8, "dirt"))
    # mast: four legs, laced on three sides, open to the south
    for x in (54, 80):
        for z in (22, 42):
            leg = y_ + bolts(x=1, pitch=10, start=6, d=.9)
            b.box((x, 11, z), (x + 6, 122, z + 5), leg, south=leg + run(3, 20, 30), east=leg + run(2, 40, 34))
        b.box((x + 2, 16, 27), (x + 3, 120, 42), lattice("yellow", -.3, 21), only=("east", "west"), solid=False)
    b.box((60, 16, 24), (80, 120, 25), lattice("yellow", -.5, 21), only=("north", "south"), solid=False)
    b.box((52, 11, 20), (88, 14, 49), fill("char", .4) + hazard(0, 0, 36, 3), up=fill("char", .2) + bolts(y=2, pitch=6) + smudge(18, 14, 13, 13, -4))
    crown = fill("yellow", .1) + hseam(2) + bolts(y=6, pitch=6)
    b.box((50, 121, 18), (90, 131, 51), crown, south=crown + text("03", 5, 3) + light(24, 7, 12, 2, "sodium", 1), up=fill("yellow", .2) + shade(12, 8, 16, 17, -1.8) + bolts(y=2, pitch=6))
    hcyl(b, "x", (131, 34), 5, 63, 77, lambda a: ("steel", .5 if a in (3, 10) else -1.2), (fill("steel", -.4), fill("steel", -.4)))
    for x in (55, 82):
        strut(b, "x", (x, x + 3), (12, 7), (116, 22), y_ + bolts(x=1, pitch=12), 4)                      # backstays
    # machine house
    h = y_ + hseam(4)
    b.box((7, 11, 26), (45, 52, 90), h, south=h + recess(5, 9, 28, 23, "char", 0) + at_grille(5, 9, 28, 23) + bars(2, 5, -1, 3, 5) + run(33, 12, 16),
          east=h + vseam(21, 43) + door(3, 9, 15, 30) + louvre(25, 9, 15, 15) + door(46, 9, 15, 30, vent=9) + run(23, 6, 18) + text("03", 26, 28),
          west=h + vseam(21, 43) + louvre(4, 9, 14, 15) + door(24, 9, 15, 30) + louvre(46, 9, 14, 15), north=h + door(12, 9, 15, 30),
          up=y_ + vseam(19) + hseam(20, 42) + bars(2, 4, -5) + bolts(y=2, pitch=6))
    b.box((6, 50, 25), (46, 53, 91), fill("char", .3), up=y_ + vseam(20) + hseam(21, 43) + bars(2, 5, -5) + bolts(y=2, pitch=6) + smudge(30, 16, 10, 12, -1.8))
    b.box((6, 11, 25), (46, 15, 91), fill("char", .1) + bolts(y=1, pitch=7))
    for z in (36, 44):
        vcyl(b, (37, z), 3, 53, 78, fill("rust", -.6) + smudge(12, 0, 40, 18, -2), fill("oil", -1), n=8)              # exhausts
    b.box((12, 53, 34), (28, 60, 50), fill("char", .4) + louvre(2, 2, 12, 3), up=fill("char", .5) + hseam(8))         # air filter
    b.box((14, 53, 64), (34, 57, 82), fill("char", .1) + slots((.5, -1.4)), up=fill("char", 0) + slots((.7, -1.5)))    # radiator fan box
    # cab
    c = y_
    glazing = lambda w, h_: box(2, 3, w - 4, h_, "glass", -.6)  # noqa: E731
    b.box((50, 11, 62), (76, 48, 88), c + hseam(24), south=c + hseam(26) + win(3, 5, 20, 18) + plate(16, 29),
          east=c + hseam(26) + win(3, 5, 10, 18) + door(14, 4, 11, 32) + win(16, 6, 7, 14), north=c + win(3, 5, 20, 12), west=c + win(3, 5, 20, 12))
    b.box((48, 48, 60), (78, 51, 91), fill("yellow", .2) + shade(0, 2, 40, 1, -1), up=fill("yellow", .1) + bolts(y=2, pitch=6))
    lamp(b, (54, 51, 87), (72, 53, 90))
    # winch and rope
    hcyl(b, "x", (20, 56), 6, 51, 67, lambda a: ("iron", .8) if a in (0, 1, 14, 15) else ("steel", (.1, -1.4)[a % 2]), (fill("iron", .3), fill("iron", .3)))
    b.box((51, 11, 50), (67, 15, 60), fill("char", .1))
    strut(b, "x", (64, 65), (24, 52), (128, 40), fill("steel", -.4), 1)
    handrail(b, (91, 11, 52), (92, 28, 91)), handrail(b, (78, 11, 90), (92, 28, 91))
    # chute to the north, spoil round the collar
    b.box((36, 7, 1), (60, 16, 18), fill("char", .4) + ribs(8, 1, .6), up=fill("steel", -.6) + shade(0, 0, 2, 17, -1) + shade(-1, 0, 2, 17, -1))
    slope(b, (84, 14), (92, 44), 11, 5, (3, 12), fill("dirt", -.2)), slope(b, (62, 6), (80, 20), 11, 6, (7, 6), fill("dirt", -.1))
    pipe(b, [(48, 17, 66), (48, 17, 24), (48, 60, 24), (54, 60, 24)], 3, "rubber", .8)
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-34, rate=1, wave="tri"))
    head.box((60, 88, 27), (80, 104, 41), fill("char", .4) + hseam(5) + bolts(y=2, pitch=5), south=fill("char", .4) + hseam(5) + louvre(4, 7, 12, 6), up=fill("char", .2))
    hcyl(head, "z", (97, 70), 5, 41, 47, lambda a: ("yellow", .1), (None, fill("yellow", .1) + bolts(y=2, pitch=3)))
    a = m.part("auger", parent="head", anim=anim("spin", (AX[0], 0, AX[1]), (0, 1, 0), "work", scale=720))
    vcyl(a, AX, 7, 14, 74, Paint(flight), fill("steel", -.4), n=8)
    vcyl(a, AX, 3, 74, 88, fill("steel", .4), n=8)
    return m


def win(x, y, w, h):
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 26
                f.set(x + i, y + j, ("glass", 1 + (j < h * .4) + (1 if 5 <= r < 10 or r == 12 else 0)))
        f.rect(x + w // 2, y, 1, h, T("rubber", 1)) if w > 14 else None
    return Paint(fn)


def at_grille(x, y, w, h):
    """Radiator grille: dark core behind upright bars."""
    def fn(f):
        for j in range(h):
            for i in range(w):
                add(f, x + i, y + j, 1.7 if i % 4 == 0 else (-.6 if j % 2 else -.1))
    return Paint(fn)


def models():
    return [drill()]
