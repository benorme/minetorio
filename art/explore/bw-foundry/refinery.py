"""Oil refinery: one crude unit. Crude goes in at the south through a brick pipe
still braced with girders, up into a riveted fractionating tower, and leaves at the
north as three products. The tower and the still's stack are the tallest things here."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bead, blaze, bolts, box, brick, chequer, cored, door, flange, fill, grate, hazard, hseam, light, louvre, maker, plate, rail, ribs,
                      riveted, run, shade, slots, smudge, vseam)
from shapes import handrail, hcyl, hoop, ladder_at, lamp, lathe, nuts, pipe, ring, slab, strut, vcyl

G = lambda d=.1: fill("green", d)                                # noqa: E731


def courses(w, seams, rows):
    """Riveted shell courses: staggered plate joints and double rows of rivets."""
    def fn(f):
        G()(f)
        for k, y in enumerate(rows):
            (hseam(y) + bolts(y=y - 2, pitch=4) + bolts(y=y + 3, pitch=4))(f)
        ys = [0, *rows, f.h]
        for k in range(len(ys) - 1):
            vseam(*[int((s + (k % 2) * .5) * f.w / seams) for s in range(seams)], y0=ys[k] + 1, y1=ys[k + 1])(f)
    return Paint(fn)


def deck(b, c, r0, r, y, n=8):
    """A round gallery: grating, a toe ring, a handrail, brackets under."""
    ring(b, c, r, r0, y, fill("char", .6) + grate(), n=n), ring(b, c, r, r0, y - 3, fill("char", -.5), end=0, n=n)
    lathe(b, c, [(r, y - 3), (r, y)], n, fill("char", .6), core=False)
    for inward in (False, True):
        lathe(b, c, [(r - .5, y), (r - .5, y + 17)], n, rail("safety", -.3, 9), core=False, inward=inward)


def refinery():
    m = Model("oil-refinery", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    slab(b, 1, 1, 159, 159, 4, 1)
    b.box((8, 4, 8), (152, 5, 152), None, up=fill("concrete", -.4) + vseam(46, 96) + hseam(44, 90) + smudge(60, 46, 44, 40, -1.1), only=("up",))
    # pipe still: a long brick setting, buckstayed, fired from the south and both ends
    bk = brick()
    st = bk + smudge(70, 0, 90, 14, -1) + run(33, 4, 26) + run(98, 4, 22)
    b.box((8, 4, 98), (152, 52, 148), bk, south=st, up=fill("brick", -.8))
    b.box((6, 4, 96), (154, 10, 150), fill("concrete", -.4), up=fill("concrete", 0))
    for x in (8, 31, 62, 93, 124, 146):
        b.box((x, 10, 148), (x + 6, 58, 152), fill("char", .3) + shade(2, 0, 2, 60, -1) + bolts(y=3, pitch=4)), b.box((x, 10, 94), (x + 6, 58, 98), fill("char", .1))
    for z in (106, 134):
        for x in (4, 152):
            b.box((x, 10, z), (x + 4, 58, z + 6), fill("char", .3) + shade(2, 0, 2, 60, -1))
    b.box((6, 52, 96), (154, 58, 150), fill("char", .3) + hseam(1) + bolts(y=3, pitch=6), up=fill("char", .2) + chequer() + vseam(48, 98))
    for k, x in enumerate((16, 74, 131)):                    # firing doors with peepholes
        b.box((x, 12, 148), (x + 13, 27, 150), fill("iron", .3) + bead(.6, 1), south=fill("iron", .3) + bead(.6, 1) + light(3, 4, 7, 5, "fire", 2) + light(4, 6, 5, 2, "fire", 3) + shade(3, 12, 7, 1, -1.5))
    for z in (114,):
        for x, d in ((6, "west"), (152, "east")):
            b.box((x, 12, z), (x + 2, 30, z + 18), fill("iron", .3), **{d: fill("iron", .3) + bead(.6, 1) + light(5, 5, 8, 5, "fire", 2) + light(6, 7, 6, 2, "fire", 3)})
    b.box((74, 36, 148), (89, 45, 149), None, only=("south",), south=maker("R2", 2, 0), solid=False)
    # its stack: brick, iron banded, a third of it soot
    S = (132, 122)
    b.box((114, 58, 104), (150, 74, 140), bk, up=fill("concrete", 0)), b.box((112, 72, 102), (152, 76, 142), fill("concrete", 0))
    lathe(b, S, [(16, 76), (11, 184)], 8, bk + smudge(40, 0, 200, 46, -1.6) + run(38, 8, 40, "oil"))
    for y, r in ((100, 15.6), (128, 14.3), (156, 13)):
        hoop(b, S, r - 2, r, y, y + 4, fill("iron", .4) + bolts(y=1, pitch=6, d=1.6), fill("iron", .6), fill("iron", -1), n=8)
    hoop(b, S, 7, 13.5, 184, 190, fill("concrete", -.6) + smudge(40, 0, 90, 8, -1), fill("concrete", -1), fill("concrete", -1.5), n=8)
    ring(b, S, 7.5, 0, 189, fill("oil", -1), n=8)
    # fractionating tower
    C = (62, 50)
    lathe(b, C, [(30, 4), (27, 8), (27, 26)], 16, [fill("iron", .2), fill("iron", .2) + ribs(9, 2, .7) + bolts(y=2, pitch=5)])
    lathe(b, C, [(24, 26), (24, 110)], 16, courses(1, 5, (18, 38, 58, 76)) + bars(2, 68, 24, 3, 12) + run(50, 38, 20) + run(90, 18, 30) + run(120, 58, 16))
    lathe(b, C, [(24, 110), (18, 120), (18, 196)], 16, [G(.2) + bolts(y=2, pitch=4) + bolts(y=8, pitch=4), courses(1, 4, (18, 38, 58)) + run(40, 18, 22) + run(72, 38, 26)])
    lathe(b, C, [(18, 196), (15, 203), (8, 207)], 16, [G(.3) + bolts(y=1, pitch=4), G(.4)], cap=G(.5))
    for y, r in ((26, 25.5), (108, 25.5), (194, 19.5)):
        hoop(b, C, r - 3, r, y, y + 4, fill("char", .4) + bolts(y=1, pitch=4, d=1.6), fill("char", .6), fill("char", -1))
    deck(b, C, 23, 37, 82, 16), deck(b, C, 17, 30, 160, 16)
    ladder_at(b, (57, 5, 75), (66, 98, 76)), ladder_at(b, (57, 85, 71), (66, 176, 72))
    lamp(b, (61, 207, 49), (64, 211, 52), "red", 0)
    for x, z in ((38, 74), (84, 74)):
        lamp(b, (x, 96, z), (x + 3, 99, z + 3))
    # side stripper: the same tower, half the size, on the same deck level
    V = (126, 48)
    lathe(b, V, [(19, 4), (17, 7), (17, 20)], 8, [fill("iron", .2), fill("iron", .2) + ribs(9, 2, .7)])
    lathe(b, V, [(15, 20), (15, 112), (11, 119), (5, 122)], 12, [courses(1, 3, (22, 46, 70)) + run(30, 22, 24), G(.3) + bolts(y=1, pitch=4), G(.4)], cap=G(.5))
    for y in (20, 64):
        hoop(b, V, 14, 16.5, y, y + 4, fill("char", .4) + bolts(y=1, pitch=4, d=1.6), fill("char", .6), fill("char", -1), n=12)
    b.box((98, 79, 42), (112, 82, 56), fill("char", .4), up=fill("char", .6) + grate())
    handrail(b, (98, 82, 55), (112, 99, 56)), handrail(b, (98, 82, 42), (112, 99, 43))
    # reflux drum across the still's roof
    hcyl(b, "x", (77, 122), 15, 14, 96, lambda a: ("char", .5) if a in (14, 15, 16, 66, 67, 68) else ("green", -1.3 if a in (30, 52) else 1.1 if a % 4 == 0 and (28 < a < 34 or 50 < a < 56) else .1),
         (G() + bolts(y=14, pitch=3, start=3) + bead(.5, 1), G() + bolts(y=14, pitch=3, start=3) + box(10, 10, 10, 10, "iron", .4)), n=16)
    for x in (26, 76):
        b.box((x, 58, 110), (x + 8, 70, 134), fill("char", .1) + bead(.5, 1))
    # the big lines: overhead vapour, crude feed, and three products to the north
    A = ("alu", -.6)
    pipe(b, [(77, 190, 50), (98, 190, 50), (98, 100, 50)][:2], 8, *A), pipe(b, [(98, 190, 50), (98, 190, 78), (98, 104, 78)], 8, *A), pipe(b, [(98, 104, 78), (98, 104, 104), (90, 104, 104)][:2], 8, *A)
    pipe(b, [(98, 108, 104), (98, 104, 110), (88, 104, 110)][1:], 8, *A), pipe(b, [(88, 104, 110), (88, 104, 122), (88, 90, 122)], 8, *A)
    pipe(b, [(50, 66, 100), (50, 66, 88), (50, 34, 88), (50, 34, 72)], 7, "iron", .8)
    pipe(b, [(112, 45, 98), (112, 45, 84), (126, 45, 84), (126, 45, 62)], 6, "iron", .8)
    pipe(b, [(62, 60, 26), (62, 60, 12), (16, 60, 12), (16, 14, 12)][1:], 6, *A), pipe(b, [(62, 60, 28), (62, 60, 12)], 6, *A)
    pipe(b, [(80, 100, 34), (80, 100, 12), (80, 14, 12)], 6, *A)
    pipe(b, [(126, 90, 34), (126, 90, 14), (144, 90, 14), (144, 14, 14)], 6, *A)
    for x, z0, z1, s in ((16, 0, 14, 1), (80, 0, 14, 1), (144, 0, 14, 1), (48, 148, 160, 0), (112, 148, 160, 0)):
        hcyl(b, "z", (12, x), 7, z0 + 2 * s, z1 - 2 * (1 - s), lambda a: ("steel", -.6), n=8)
        z = 0 if s else 158
        b.box((x - 10, 3, z), (x + 10, 22, z + 2), fill("steel", -.6), **{"north" if s else "south": flange(7)})
    # charge pump by the feed, its motor
    b.box((128, 5, 74), (152, 10, 90), fill("concrete", -.4)), hcyl(b, "x", (18, 82), 7, 132, 150, lambda a: ("green", (.6, -1)[a % 2] if 3 < a < 14 else .1), (G(), G() + bolts(y=6, pitch=3)), n=8)
    return m


def models():
    return [refinery()]
