"""Mining drills. The family's mark is the mast over an open hole, with the ore
leaving on a stub conveyor to the north. The electric drill is a rotary
blast-hole rig: one upright laced mast. The big drill is a blind-shaft borer:
four splayed legs over a turning cutterhead as wide as a house."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, chequer, door, fan, fill, h01, hazard, hseam, lattice, light, louvre, noise, plate,
                      recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import _fill, beam, bolt_heads, handrail, hcyl, ladder_at, lamp, pipe, ring, round_cap, slope, strut, turned, vcyl


def flight(f):
    """A screw flight wound round the stem: bright edge, dark hollow."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y + x * 14 / f.w) % 14
            f.set(x, y, T("steel", 1.6 if k < 1.5 else .2 if k < 4 else -.8 if k < 6 else -2.2 if k < 11 else -1.3))


def spoil(r0, hole):
    """Broken ground inside the collar, going down to a black hole."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - c)
                f.set(x, y, T("oil", -2) if r < hole else T("dirt", -1.6 + 2.2 * noise(x, y, 5, 3) + 1.2 * (h01(x, y, 5) - .5) - 1.5 * max(0, (r - r0 + 4) / 4)))
    return Paint(fn)


def cutter(n, d=0):
    """A drag bit from above: steel arms, bright teeth, dark throats between."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                r, a = math.hypot(dx, dy), (math.atan2(dy, dx) / math.tau * n + math.hypot(dx, dy) * .018) % 1
                if r > c:
                    f.set(x, y, None)
                elif a < .42 or r < c * .34:
                    f.set(x, y, T("steel", 1.8 if a < .1 and int(r) % 4 < 2 else (-.4 if a > .32 else .3)))
                else:
                    f.set(x, y, T("oil", -1 + (h01(x, y, 2) > .8)))
    return Paint(fn)


def ore(f):
    """Belt with ore on it: black rubber, brown lumps down the middle."""
    for y in range(f.h):
        for x in range(f.w):
            u = abs(x + .5 - f.w / 2) / (f.w / 2)
            k = .6 * noise(x, y, 2.6, 8) + .4 * h01(x // 2, y // 2, 6)
            f.set(x, y, T("dirt", 5 * k - 3.0) if k > .22 + .75 * u ** 2 else T("rubber", 1 if (y + abs(x - f.w // 2)) % 8 < 2 else 0))


def conveyor(b, x0, x1, z0, y0, y1, paint, wall=5, lift=8):
    """The discharge: a troughed belt climbing north between painted side plates,
    over a head pulley, with a striped lip so that the way out is plain."""
    L = round(math.hypot(z0 - 6, y1 - y0))
    a = math.degrees(math.atan2(y1 - y0, z0 - 6))
    piv = (x0, y0, z0)
    with b.rotated("x", a, piv):
        z = z0 - L
        b.box((x0 + wall, y0 - 3, z), (x1 - wall, y0 + 1, z0), fill("rubber", -.6), up=Paint(ore))
        for x in (x0, x1 - wall):
            b.box((x, y0 - 6, z), (x + wall, y0 + lift, z0), paint + bolts(y=2, pitch=6) + hseam(-6), up=paint + hazard(0, 0, wall, 99, 4))
    b.box((x0, y1 - 8, 1), (x1, y1 + lift - 1, 6), paint, north=paint + hazard(0, 0, 99, 4) + box(wall, 6, x1 - x0 - 2 * wall, 8, "oil", 0), up=paint + hazard(0, 0, 99, 5),
          south=paint)
    for x in (x0 + 1, x1 - 5):
        b.box((x, 0, 3), (x + 4, y1 - 8, 8), fill("char", 0))


def frame(b, lo, hi, y0, y1, w, paint, over, top):
    """An open square of beams: from above, the hole stays in view."""
    (x0, z0), (x1, z1) = lo, hi
    b.box((x0, y0, z0), (x1, y1, z0 + w), paint, up=top), b.box((x0, y0, z1 - w), (x1, y1, z1), paint, up=top, **over)
    b.box((x0, y0, z0 + w), (x0 + w, y1, z1 - w), paint, up=top), b.box((x1 - w, y0, z0 + w), (x1, y1, z1 - w), paint, up=top)


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    o = lambda d=.1: fill("yellow", d)                           # noqa: E731
    C = (48, 47)
    # two long pontoons carry it; the ground between them is open to the bit
    for x in (3, 77):
        b.box((x, 0, 3), (x + 16, 10, 93), fill("char", 0) + shade(0, 1, 92, 4, -.8) + bolts(y=4, pitch=9, d=1.8), up=fill("char", .1) + chequer() + smudge(8 if x > 40 else 8, 44, 20, 30, -1.2, "dirt"))
    b.box((19, 0, 72), (77, 10, 93), fill("char", 0) + bolts(y=4, pitch=9), up=fill("char", .1) + chequer())
    # collar round the hole
    turned(b, (48, 0, 47), [(28, 1), (28, 9), (24, 9), (24, 1)], fill("char", .4) + hazard(0, 9, 400, 4, 5) + bolts(y=16, pitch=6), 16, core=False)
    b.box((24, 1, 23), (72, 2, 71), None, up=round_cap(spoil(24, 15), 24), solid=False)
    # mast: four legs and lacing, open low down so that the string is seen
    X, Z = (31, 60), (32, 57)
    for x in X:
        for z in Z:
            leg = o() + bolts(x=1, pitch=10, start=6, d=.9)
            b.box((x, 0, z), (x + 5, 158, z + 5), leg, south=leg + run(3, 20, 30), east=leg + run(2, 40, 34))
        b.box((x + 2, 24, 37), (x + 3, 156, 57), lattice("yellow", -.3, 20, 1.7), only=("east", "west"), solid=False)
    for z in (34, 59):
        b.box((36, 66, z), (60, 156, z + 1), lattice("yellow", -.3, 24, 1.7), only=("north", "south"), solid=False)
    gd = o(.2) + hseam(3) + bolts(y=5, pitch=6)
    frame(b, (28, 29), (68, 65), 58, 65, 7, gd, {"south": gd + bars(2, 17, 1, 2, 5)}, fill("char", .3) + chequer())
    # crown block and its sheave
    crown = o() + hseam(2) + bolts(y=8, pitch=5)
    frame(b, (28, 29), (68, 65), 154, 164, 6, crown, {"south": crown + text("03", 5, 4) + light(16, 9, 14, 1, "sodium", 1)}, o(.2) + bolts(y=2, pitch=6))
    for x in (39, 55):
        b.box((x, 158, 35), (x + 2, 162, 59), fill("char", .4)), b.box((x, 162, 43), (x + 2, 169, 51), o())
    hcyl(b, "x", (166, 47), 7, 42, 54, lambda a: ("steel", .5 if a in (1, 8) else -1.2), (fill("steel", -.4), fill("steel", -.4)))
    lamp(b, (32, 164, 33), (35, 167, 36), "red", 0)
    # raking backstays to the house
    for x in (31, 60):
        strut(b, "x", (x, x + 5), (40, 88), (132, 61), o() + bolts(x=2, pitch=12), 5)
    # machine house across the south
    h = o() + hseam(4)
    b.box((8, 10, 73), (88, 42, 93), h, south=h + vseam(26, 53) + louvre(4, 8, 18, 15) + door(31, 5, 16, 27) + louvre(58, 8, 18, 15) + run(24, 12, 16) + run(51, 5, 12),
          east=h + door(3, 5, 14, 27) + run(17, 6, 16), west=h + louvre(3, 8, 14, 15), north=h, up=o())
    b.box((7, 41, 72), (89, 45, 94), fill("char", .3), up=o() + vseam(27, 54) + bolts(y=2, pitch=6) + bars(2, 5, -4, 3, 7) + smudge(70, 8, 12, 9, -1.6))
    b.box((60, 45, 76), (84, 50, 91), fill("char", .1) + slots((.5, -1.4)), up=fill("char", -.2) + slots((.7, -1.5)))
    vcyl(b, (18, 81), 5, 45, 66, fill("char", .4) + slots((0, 0, 0, -1)), None, n=8), vcyl(b, (18, 81), 7, 64, 70, fill("char", .6), fill("char", .3) + bolts(y=3, pitch=3), n=8, down=("char", -1))
    vcyl(b, (46, 86), 3, 45, 68, fill("rust", -.6) + smudge(12, 0, 40, 18, -2), fill("oil", -1), n=8)
    # driver's cabin on the west pontoon, dust collector on the east
    c = o()
    b.box((3, 10, 42), (22, 44, 66), c, north=c + win(2, 4, 15, 15), west=c + win(3, 4, 18, 15) + door(12, 3, 11, 30), east=c + win(3, 4, 18, 14), south=c + win(2, 4, 15, 15), up=c)
    b.box((2, 44, 40), (24, 47, 67), o(.2), up=o(.1) + bolts(y=2, pitch=6)), lamp(b, (6, 44, 38), (18, 46, 40))
    vcyl(b, (85, 56), 7, 24, 52, fill("galv", -.8) + hseam(6, 20) + run(17, 8, 14), fill("galv", -.6), n=8), slope(b, (78, 49), (92, 63), 12, 12, (0, 0), fill("galv", -1.1))
    pipe(b, [(85, 54, 56), (85, 58, 56), (85, 58, 40), (85, 16, 40), (74, 16, 40)], 4, "galv", -.9)
    # discharge, north
    conveyor(b, 28, 68, 26, 9, 22, o())
    ladder_at(b, (66, 10, 50), (67, 154, 57), "yellow", -1)
    # the string: head slides, bit turns
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-12, rate=1, wave="tri"))
    head.box((37, 104, 38), (59, 122, 56), fill("char", .4) + hseam(5) + bolts(y=2, pitch=5), up=fill("char", .2))
    vcyl(head, (43, 47), 4, 122, 132, fill("oxide", -.6), fill("char", .4), n=8), vcyl(head, (53, 47), 4, 122, 132, fill("oxide", -.6), fill("char", .4), n=8)
    a = m.part("string", parent="head", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=360))
    vcyl(a, C, 5, 34, 104, fill("steel", .2) + hseam(18, 44), None, n=8)
    vcyl(a, C, 10, 14, 58, Paint(flight), fill("steel", -.4), n=8)
    bit = m.part("bit", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=360))
    vcyl(bit, C, 20, 4, 11, fill("steel", -.8) + slots((1.4, 0, -1.6, -1.6), "v"), None, n=16)
    bit.box((28, 10, 27), (68, 11, 67), None, up=cutter(5), solid=False).facet = "lrtb"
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


def big():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    o = lambda d=.1: fill("yellow", d)                           # noqa: E731
    g = lambda d=.4: fill("graphite", d)                         # noqa: E731
    C = (80, 76)
    # ring foundation: a deep steel collar and four feet
    turned(b, (80, 0, 76), [(56, 1), (56, 10), (53, 13), (47, 13), (47, 1)], g(.8) + hseam(18) + hazard(0, 12, 900, 5, 6) + Paint(lambda f: [f.rect(x, 21, 5, 2, ("cold", 5, 1)) for x in range(9, f.w, 24)] and None), 16, core=False)
    _fill(b, (24, 0, 20), (136, 4, 132), "y")
    b.box((33, 1, 29), (127, 2, 123), None, up=round_cap(spoil(47, 30), 47), solid=False)
    feet = ((13, 17), (147, 17), (13, 135), (147, 135))
    for x, z in feet:
        b.box((x - 12, 0, z - 13), (x + 12, 9, z + 13), g(.6) + hseam(3), up=g(.6) + bolts(y=3, pitch=6, d=1.8) + bolts(y=-4, pitch=6, d=1.8))
        b.box((x - 8, 9, z - 8), (x + 8, 15, z + 8), o(.1) + bolts(y=2, pitch=4))
    # four splayed box legs to the crown
    top = ((66, 62), (94, 62), (66, 90), (94, 90))
    leg = o() + vseam(4) + bolts(x=2, pitch=9) + bolts(x=-3, pitch=9) + hseam(40, 88) + Paint(lambda f: f.rect(0, f.h - 20, f.w, 6, T("stencil", -.6)))
    for (x, z), (p, q) in zip(feet, top):
        beam(b, (x, 12, z), (p, 168, q), 11, leg)
    # deck at mid height, tying the legs, railed
    y = 84
    b.box((36, y, 36), (124, y + 6, 46), o() + hseam(2), up=g(.6) + chequer()), b.box((36, y, 106), (124, y + 6, 116), o() + hseam(2) + bars(3, 36, 1, 3, 4), up=g(.6) + chequer())
    b.box((36, y, 46), (46, y + 6, 106), o() + hseam(2), up=g(.6) + chequer()), b.box((114, y, 46), (124, y + 6, 106), o() + hseam(2) + bars(3, 24, 1, 3, 4), up=g(.6) + chequer())
    for lo, hi in (((36, y + 6, 36), (124, y + 23, 37)), ((36, y + 6, 115), (124, y + 23, 116)), ((36, y + 6, 36), (37, y + 23, 116)), ((123, y + 6, 36), (124, y + 23, 116))):
        handrail(b, lo, hi)
    for p, q in (((46, y + 2, 41), (69, 24, 41)),):
        pass
    # crown house and the two winding sheaves above it
    cr = o() + hseam(4) + bolts(y=16, pitch=8)
    b.box((52, 162, 50), (108, 184, 102), cr, south=cr + vseam(28) + text("21", 5, 8) + bars(3, 33, 7, 3, 9) + light(8, 19, 40, 1, "cold", 6), east=cr + vseam(26) + louvre(30, 7, 16, 9) + bars(3, 6, 7, 3, 9),
          north=cr + light(8, 19, 40, 1, "cold", 6), up=o(.2) + vseam(28) + box(6, 10, 44, 32, "graphite", .6) + bars(3, 4, -2, 3, 6), down=g(-.4))
    for x in (60, 94):
        b.box((x, 184, 70), (x + 6, 202, 82), o() + bolts(x=1, pitch=5))
    sh = m.part("sheaves", anim=anim("spin", (80, 204, 76), (1, 0, 0), "work", scale=180))
    for x in (68, 82):
        hcyl(sh, "x", (204, 76), 17, x, x + 9, lambda a: ("steel", (.9, -1.6, -1.8, -1.6, -1.6, -1.8, -1.6, .9, 0)[a % 9]), (Paint(sheave), Paint(sheave)), n=8)
    hcyl(sh, "x", (204, 76), 3, 62, 98, lambda a: ("steel", .3), (fill("steel", .8), fill("steel", .8)), n=8)
    # winder and power house across the south
    h = o() + hseam(5)
    b.box((28, 0, 134), (132, 8, 158), g(.4))
    b.box((29, 8, 135), (131, 44, 157), h, south=h + vseam(25, 51, 77) + door(5, 5, 15, 30) + recess(30, 8, 17, 18, "graphite", .4) + louvre(56, 8, 17, 18) + louvre(82, 8, 16, 18) + light(30, 30, 17, 1, "cold", 5),
          east=h + door(4, 5, 14, 30), west=h + louvre(3, 8, 15, 18), up=o())
    b.box((27, 43, 133), (133, 47, 159), g(1), up=o(.2) + vseam(26, 53, 80) + bars(3, 4, -4, 3, 9))
    for i, x in enumerate((67, 93, 119)):
        turned(b, (x, 47, 146), [(10, 0), (10, 4)], g(1.2), 8), b.box((x - 10, 47, 136), (x + 10, 48, 156), None, up=round_cap(g(-1), 10, 8), solid=False)
        q = m.part("fan%d" % i, anim=anim("spin", (x, 0, 146), (0, 1, 0), "work", scale=360, rate=2))
        q.box((x - 9, 49, 137), (x + 9, 50, 155), fan("steel", -.6), only=("up",), solid=False)
    # glazed control cabin on the deck, east; dust ducts up the west legs
    b.box((112, y + 6, 58), (134, y + 34, 94), o(), east=o() + win(3, 4, 30, 15), south=o() + win(3, 4, 16, 15), north=o() + win(3, 4, 16, 15), west=o() + door(4, 3, 12, 25), up=o(.2) + vseam(17), down=g(0))
    b.box((110, y + 34, 56), (136, y + 37, 96), g(1.2), up=o(.2))
    ladder_at(b, (125, 6, 98), (126, y + 6, 106), "yellow", -.8)
    for z in (62, 90):
        vcyl(b, (18, z), 12, 22, 58, fill("galv", -.4) + hseam(4, 30) + ribs(10, 1, .4), fill("galv", -.2) + bolts(y=4, pitch=5), n=8)
        turned(b, (18, 6, z), [(4, 0), (12, 16)], fill("galv", -.7), 8)
        for q in (z - 8, z + 6):
            b.box((8, 0, q), (10, 24, q + 2), g(.8)), b.box((26, 0, q), (28, 24, q + 2), g(.8))
    pipe(b, [(18, 58, 62), (18, 66, 62), (18, 66, 90), (18, 58, 90)], 7, "galv", -.5)
    # discharge, north: the same striped conveyor, twice the size
    conveyor(b, 52, 108, 30, 14, 34, o(), 7, 11)
    # string and cutterhead
    kelly = m.part("drive", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-14, rate=.5, wave="tri"))
    kelly.box((62, 118, 58), (98, 142, 94), g(1.2) + hseam(6, 18) + bolts(y=3, pitch=6), up=g(1), south=g(1.2) + hseam(6, 18) + bolts(y=3, pitch=6) + light(6, 11, 24, 2, "cold", 5))
    for x, z in ((68, 64), (92, 64), (68, 88), (92, 88)):
        vcyl(kelly, (x, z), 5, 142, 154, fill("oxide", -.4), g(1.4), n=8)
    st = m.part("cutterhead", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=60))
    vcyl(st, C, 12, 34, 118, fill("steel", .1) + hseam(20, 48, 76) + bolts(y=22, pitch=4) + bolts(y=50, pitch=4) + slots((0,) * 11 + (-1.2,), "v"), None, n=8)
    turned(st, (80, 5, 76), [(44, 0), (45, 7), (36, 14), (16, 24), (13, 34)], head_skin, 16)
    return m


def head_skin(f):
    """Back of a tunnelling head: painted segments between black muck slots, disc cutters round the rim."""
    W = f.w // 16
    for y in range(f.h):
        for x in range(f.w):
            g, i = x // W, x % W
            if g % 2 and 10 < y < f.h - 9:
                f.set(x, y, T("oil", -1) if 4 < i < W - 5 else T("steel", .4))
            else:
                f.set(x, y, T("yellow", .1 + (.4 if i in (0, W - 1) else 0)) if y < f.h - 9 else T("steel", 1.2 if i % 6 < 2 else -.6 if i % 6 < 4 else -1.8))


head_skin = Paint(head_skin)


def sheave(f):
    """Spoked winding wheel, cut right through between its spokes."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            sp = any(abs(dx * math.sin(math.pi * k / 4) - dy * math.cos(math.pi * k / 4)) < 1.4 for k in range(4))
            f.set(x, y, T("steel", .7 if r > c - 3 else .2) if r > c - 4 or r < 5 or sp else T("oil", 0))


def models():
    return [drill(), big()]
