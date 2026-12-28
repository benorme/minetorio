"""Foundry: a tilting induction furnace over a casting wheel.

The ancestor is the copper smelter's casting wheel: a flat ring of moulds that
turns past a ladle, is filled at one station, and carries its castings round
until they are cold enough to lift off. The furnace above it is the electric
furnace's own pot, coil, oxide collar and all, hung on trunnions so that it can
be tipped. The ring passes every side, so anyone can pick a casting up anywhere.

South: melt comes in, metal is poured. The wheel turns south, east, north, west,
from white hot, through the quench hood on the north, to cold plate."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at, emit
from painters import (T, add, bars, bolts, box, brushed, castings, chequer, cloth, door, fill, frame, grate, h01, hazard, hseam, light, louvre, noise,
                      pocket, rack, readout, recess, ribs, run, shade, slots, smudge, text, vseam)
from shapes import annulus, bar, boom, cone, handrail, hcyl, ladder_at, lamp, lug, pipe, ring_, round_cap, sheet, skid, vcyl

painters.ERA["foundry"] = painters.NEW          # as the electric furnace: a late machine that works in dirt

C = (80, 80)
RO, RI, RM = 70, 46, 58                         # the wheel: outside, inside, middle of the moulds
WY = 23                                         # top of the wheel
TY = 106                                        # height of the trunnions
LEAN = 33                                       # the furnace's lean halfway through a pour
N = 16                                          # stations


def ox(d=.1):
    return fill("oxide", d)


def ch(d=.3):
    return fill("char", d)


# ---- the wheel ------------------------------------------------------------------------
def _hole(k, u, v):
    """Is this texel inside mould k's hole? u across the sector, v along the radius, both from its middle."""
    a, b = abs(u), abs(v)
    if k % 2 == 0:                              # a plate
        return a < 7 and b < 7 and a + b < 13
    r = math.hypot(u, v)
    if k % 4 == 1:                              # a gear blank
        return 2.3 < r < (8.6 if math.cos(8 * math.atan2(v, u)) > -.1 else 6.6)
    return 2 < a < 7 and b < 9                  # two pipes


def sector(k):
    """One of the wheel's sixteen segments: a mould block bolted into the ring."""
    def fn(f):
        for y in range(f.h):
            half = (RI + y + .5) * math.tan(math.pi / N)
            for x in range(f.w):
                u, v = x + .5 - f.w / 2, y + .5 - f.h / 2
                a = abs(u)
                if a > half + .3:
                    f.set(x, y, None)
                elif _hole(k, u, v):
                    f.set(x, y, None)
                elif a < half - 2 and abs(v) < 10.6:
                    lip = any(_hole(k, u + i, v + j) for i, j in ((0, -1), (-1, 0)))
                    rim = a > half - 3.2 or abs(v) > 9.6
                    f.set(x, y, T("graphite", 2.2 if lip else 1.9 if rim else 1.1))
                else:
                    f.set(x, y, T("char", -1.6 if a > half - .8 else .9 if y > f.h - 2 else .2))
        for x in (f.w // 2 - 11, f.w // 2 + 10):
            f.set(x, f.h - 3, T("steel", 1.2))
    return Paint(fn)


def heat(f):
    """What shows through the holes. It stands still while the holes pass over
    it, so a casting skins over and cools as it goes round."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dz = x + .5 - c, y + .5 - c
            t = (math.atan2(dx, dz) / math.tau + .04) % 1
            n = noise(x, y, 3, 8)
            if t < .53:
                q = 4.6 - t * 9.2
                k = int(q) - (n > .97 - .5 * (q % 1 < .5) * .5)
                f.set(x, y, ("fire", max(0, min(4, k)), 1))
            elif t < .9:
                f.set(x, y, T("steel", 2.1 - (t - .53) * 1.2 + 1.0 * (n - .5)))
            else:
                f.set(x, y, T("ink", 0))        # empty: washed and waiting


def wheel(m):
    w = m.part("wheel", anim=anim("spin", (80, 0, 80), (0, 1, 0), "work", scale=9))

    def rim(f):
        fill("oxide", .2)(f)
        n = f.w // N
        for x in range(f.w):
            add(f, x, 0, .8), add(f, x, 7, -1.2)
            for y in range(8, f.h):             # the rack it is driven by
                f.set(x, y, T("steel", -.2 if x % 4 < 2 else -2.4))
        for k in range(N):
            text("%02d" % (k + 1), k * n + n // 2 - 3, 1)(f)
            vseam(k * n, y1=7)(f)
            for x in (4, n - 5):
                add(f, k * n + x, 3, 1.4), add(f, k * n + x, 4, -1)
    vcyl(w, C, RO, 10, WY, Paint(rim))
    for k in range(N):
        w.box((66, WY - 1, 80 + RI), (94, WY, 80 + RO), None, up=sector(k), solid=False, rot=("y", k * 360 / N, (80, 0, 80))).facet = "lrtb"
    annulus(m.part("castings"), C, RO - 2, RI + 1, WY - 4, up=Paint(heat))


# ---- the furnace ----------------------------------------------------------------------
def pool(slope):
    """Level metal in a leaning pot, running out at the south."""
    def fn(f):
        cx, cy = f.w / 2, f.h / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = (x + .5 - cx) / cx, (y + .5 - cy) / cy
                r = math.hypot(dx, dy)
                if r > 1:
                    f.set(x, y, None)
                    continue
                n = noise(x * (1.4 - .5 * dy) + 30, y * .45, 5, 5)
                k = 4 if n < .34 else 3 if n < .6 else 2 if n < .76 else 1
                if dy > .45 and abs(dx) < .5:
                    k += 1
                f.set(x, y, ("fire", max(1, min(4, k - (r > .88))), 1))
    return Paint(fn)


def coil(f):
    for y in range(f.h):
        for x in range(f.w):
            k = y % 5
            post = x % 24 < 4
            f.set(x, y, T("char", .8 if x % 24 == 0 else .2) if post else T("copper", (1.7, 1.1, .1, -1.1, -2.7)[k]))


def furnace(m):
    p = m.part("furnace", anim=anim("swing", (80, TY, 80), (1, 0, 0), "progress", scale=10, offset=LEAN - 8, wave="tri"))
    y = lambda k: TY + k                                         # noqa: E731
    cone(p, C, 17, 30, y(-44), y(-34), fill("brick", -.2) + bolts(y=2, pitch=4) + hseam(6))
    p.box((63, y(-45), 63), (97, y(-44), 97), None, down=round_cap(ch(.2) + bolts(y=5, pitch=5) + box(None, None, 12, 12, "char", 1), 17), solid=False).facet = "lrtb"
    vcyl(p, C, 30, y(-34), y(14), Paint(coil))
    for a, b, d in ((-36, -31, .6), (10, 15, .6)):
        vcyl(p, C, 32, y(a), y(b), ch(d) + bolts(y=1, pitch=4), ch(.4) if a < 0 else None, down=("char", -1.2), rim=False)
    # trunnion ring, a box girder round the pot's waist, and its two stub shafts
    ring = ox(.2) + text("40T", 91, 6) + text("40T", 4, 6) + hseam(1, -2) + vseam(28, 84, 140, 196) + bolts(y=4, pitch=6)
    vcyl(p, C, 34, y(-9), y(8), ring)
    annulus(p, C, 35, 29, y(7), up=ox(.4)), annulus(p, C, 35, 29, y(-9), down=ox(-1.6))
    for x0, x1 in ((30, 47), (113, 130)):
        hcyl(p, "x", (TY, 80), 8, x0, x1, lambda a: ("steel", .3 if 4 < a < 13 else -.4))
    # collar: the family's oxide ring round a fire
    vcyl(p, C, 36, y(14), y(26), ox(.2) + hseam(2) + bolts(y=9, pitch=4) + vseam(56, 168) + bars(4, 105, 2, 2, 7, 1) + bars(4, 225, 2, 2, 7, 1))
    annulus(p, C, 37, 29, y(14), down=ox(-1.5))
    cone(p, C, 36, 27, y(26), y(35), ox(.35) + bolts(y=2, pitch=5) + hseam(6), only=range(1, 16))
    lip = ch(.7) + slots((0,) * 7 + (-1,)) + smudge(27, 27, 30, 30, -1)
    annulus(p, C, 28, 23, y(34), up=lip + Paint(lambda f: f.rect(f.w // 2 - 6, f.h - 10, 12, 10, None)))

    def glow(k):                                # the lining, hottest just above the metal
        level = 28 - (25 - 24 * math.cos(math.tau * k / 16)) * math.tan(math.radians(LEAN))

        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    d = 35 - j - level + 9 * (noise(k * f.w - i, j * .7, 7, 6, 23) - .5)
                    f.set(i, j, T("brick", -1.2 - .06 * (d - 21)) if d > 21 else ("fire", 0 if d > 13 else 1 if d > 5 else 2, 1))
        return Paint(fn)
    cone(p, C, 24, 24, y(-10), y(35), None, inside=glow)
    # the pool is level in the world, so it is turned back by the lean
    s = math.radians(LEAN)
    L = round(24 / math.cos(s))
    p.box((80 - 24, y(28), 80 + 24 - 2 * L), (80 + 24, y(29), 80 + 24), None, up=pool(LEAN), solid=False, rot=("x", -LEAN, (80, y(29), 80 + 25)))
    # pouring lip: a lined trough through the collar
    def trough(f):
        ch(.4)(f)
        for j in range(f.h):
            for i in range(3, f.w - 3):
                f.set(i, j, ("fire", 4 if 5 <= i < f.w - 5 else 3, 1))
    p.box((73, y(22), 101), (87, y(27), 129), ch(.2) + bolts(y=1, pitch=5), up=Paint(trough), down=ch(-.6))
    for x in (71, 86):
        p.box((x, y(22), 103), (x + 3, y(33), 129), ch(.5) + bolts(y=2, pitch=5), up=ch(.9))
    lug(p, 48, y(26), 80, "z", "char", 1.2, 8), lug(p, 110, y(26), 80, "z", "char", 1.2, 8)


def stream(m, name, x, z, y0, y1, r, rate):
    """Falling metal: a bar whose streaks wind down it, turning, so that they run."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = (i / f.w - j / 34) % 1
                f.set(i, j, ("fire", 3 if q < .3 else 2 if q < .4 and noise(i, j, 6, 2) > .5 else 4, 1))
    p = m.part(name, anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=rate))
    for a in (0, 45):
        p.box((x - r, y0, z - r), (x + r, y1, z + r), Paint(fn), only=("north", "south", "east", "west"), solid=False, rot=("y", a, (x, 0, z)) if a else None)


# ---- what carries it --------------------------------------------------------------------
def _cover(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if r < 6:
                f.set(x, y, T("char", .9 if r > 4.8 else .2 if r > 2.4 else 1.4))
            elif r < 7.2:
                add(f, x, y, -1.4)
            elif 11.5 < r < 12.6:
                add(f, x, y, -1.0)
    for k in range(12):
        x, y = int(c + 14.6 * math.sin(k * math.tau / 12)), int(c + 14.6 * math.cos(k * math.tau / 12))
        add(f, x, y, 1.6), add(f, x, y + 1, -1)


gear_cover = Paint(_cover)


def stands(b):
    leg = ox(.15) + Paint(lambda f: [add(f, i, j, v) for j in range(f.h) for i, v in ((0, .7), (1, -.7), (f.w - 2, -.7), (f.w - 1, .5))] and None)
    for s in (-1, 1):
        x = 80 + s * 44
        b.box((x - 7, 30, 50), (x + 7, 37, 110), ch(.4) + bolts(y=2, pitch=6), up=ch(.6) + bolts(y=2, pitch=6))
        for z0, z1 in ((58, 73), (102, 87)):
            boom(b, (x, 36, z0), (x, TY - 4, z1), 10, 14, leg + bolts(x=5, pitch=8), leg + hseam(12, 40) + bolts(y=9, pitch=3) + bolts(y=43, pitch=3))
        b.box((x - 3, 56, 66), (x + 3, 63, 94), ox(0) + bolts(y=3, pitch=5), up=ox(.3))
        b.box((x - 6, TY - 12, 67), (x + 6, TY + 12, 93), ox(.2) + frame("char", .5, 2) + bolts(y=4, pitch=5) + bolts(y=-6, pitch=5), up=ch(.6) + bolts(y=2, pitch=4))
        lug(b, x - 1, TY + 12, 80, "z", "char", 1.3, 8)
        lamp(b, (x - 3, TY + 5, 93), (x + 3, TY + 8, 95))
    # east: the tipping gear in its case, motor under it. West: the rotary joint for power and water
    case = ox(.25) + bolts(y=3, pitch=6) + bolts(y=-5, pitch=6) + gear_cover
    hcyl(b, "x", (TY, 80), 18, 130, 138, lambda a: ("oxide", -.9 if a in (3, 4) else .2), (fill("char", -.4), case), n=16)
    b.box((129, TY - 34, 70), (141, TY - 15, 90), ch(.4) + hseam(3), up=ch(.6), east=ch(.4) + louvre(None, 4, 14, 9))
    hcyl(b, "x", (TY, 80), 10, 24, 30, lambda a: ("char", .6 if a % 3 else -.8), (ch(.6) + bolts(y=4, pitch=4), None), n=8)


def core(b):
    side = ch(.1) + louvre(100, 6, 24, 9) + louvre(240, 6, 24, 9) + vseam(44, 88, 132, 176, 220, 264) + bolts(y=2, pitch=6)
    vcyl(b, C, 44, 8, 29, side)
    vcyl(b, C, 45, 27, 30, ch(.8), ch(.4) + chequer() + smudge(45, 70, 24, 22, -1.8), rim=False)


def tundish(b, m):
    """The trough between furnace and wheel: keeps the fall short and splits it over two moulds."""
    b.box((72, 30, 116), (88, 37, 146), ch(.4) + bolts(y=2, pitch=6), up=ch(.6), down=ch(-.8))
    wall = fill("brick", -.4) + hseam(3) + box(0, -1, 60, 3, "char", .5) + bolts(y=-2, pitch=5)

    def bath(f):
        fill("brick", .5)(f)
        add_ = slots((0,) * 7 + (-1,), "v")
        add_(f)
        for j in range(4, f.h - 4):
            for i in range(4, f.w - 4):
                e = min(i - 4, f.w - 5 - i, j - 4, f.h - 5 - j)
                n = noise(i, j, 5, 2)
                f.set(i, j, ("fire", 2 if e == 0 else 4 if n < .5 else 3, 1))
    b.box((55, 37, 124), (105, 50, 152), wall, up=Paint(bath), south=wall + hazard(0, 0, 50, 3) + text("T1", 5, 5, "ink"), down=ch(-.8))
    for x in (54, 104):
        lug(b, x, 44, 138, "z", "char", 1.2, 8)
    for x in (68, 92):
        b.box((x - 4, 33, 134), (x + 4, 37, 142), fill("brick", 0), down=fill("brick", -1))
        stream(m, "drop%d" % x, x, 138, WY - 3, 33, 2, -300)


def hood(b):
    """The quench: castings go in red and come out black. Its roof is the way in."""
    st = fill("galv", -.7)
    s = st + frame("galv", 0, 1) + vseam(20, 40)
    b.box((50, 26, 3), (110, 39, 35), s, north=s + louvre(4, 4, 14, 6) + louvre(42, 4, 14, 6) + text("H1", 26, 4, "ink"), up=st + frame("galv", .2, 2) + box(22, 0, 16, 32, "char", .6) + chequer(22, 0, 16, 32), down=ch(-1))
    for x in (62, 94):
        b.box((x, 8, 3), (x + 4, 26, 7), ch(.4))
    ladder_at(b, (72, 0, 1), (88, 39, 2))
    handrail(b, (70, 39, 3), (71, 56, 35)), handrail(b, (89, 39, 3), (90, 56, 35))
    b.box((72, 30, 35), (88, 35, 42), ch(.5), up=ch(.7) + chequer())
    # steam off-take
    vcyl(b, (100, 19), 7, 39, 52, fill("galv", -.8) + hseam(8), None, n=8)
    vcyl(b, (100, 19), 8, 50, 53, ch(.6), fill("oil", -1) + frame("char", .8, 2), n=8, down=("char", -1))


def corners(b):
    """Two power towers behind, as the electric furnace carries; before them a pulpit and the hydraulics, both low."""
    tw = ox() + hseam(5) + vseam(12)
    for i, x in enumerate((3, 133)):
        s = tw + louvre(3, 9, 7, 24) + door(13, 8, 9, 34) + bars(4, 2, 40, 2, 7, 1) + light(16, 46, 3, 1, "go", 0) + run(14, 46, 9)
        t = tw + louvre(3, 9, 8, 15) + louvre(14, 9, 8, 15) + text(("F1", "F2")[i], 9, 32) + run(4, 7, 15)
        b.box((x, 8, 3), (x + 24, 74, 27), tw, south=s, north=s, east=t, west=t)
        b.box((x - 1, 72, 2), (x + 25, 76, 28), ch(.5) + bolts(y=1, pitch=5), up=ox(.3) + frame("char", .6, 3) + box(7, 7, 12, 12, "graphite", -.5) + light(9, 9, 8, 3, "cold", 5) + light(9, 14, 8, 3, "cold", 5))
        lug(b, x + 12, 76, 22, "x")
    def hose(f):
        for j in range(f.h):
            for i in range(f.w):
                f.set(i, j, T("rubber", (3, 2.2, 1.2, .4)[i * 4 // f.w] - .9 * (j % 5 == 0)))
    for i, x in enumerate((9, 19)):             # water-cooled leads, slack enough to follow the pot
        way = [(x, 64, 27), (x + 1, 50, 36), (20 + 3 * i, 43, 48), (24 + i, 48, 61), (26, 66, 70 + 2 * i), (27, TY - 8, 74 + 5 * i)]
        for q0, q1 in zip(way, way[1:]):
            bar(b, q0, q1, Paint(hose), 4, 2)
        b.box((x - 3, 61, 27), (x + 4, 68, 29), fill("copper", 0) + bolts(y=1, pitch=4))
    # pulpit: a glazed cab with its back to the corner
    cab = ox(.15) + hseam(5)
    win = lambda x, w: recess(x, 8, w, 14, "glass", -1) + Paint(lambda f: [f.set(i, j, ("glass", 3 if (i + j) % 17 in (3, 4, 5, 8) else 2 if j < 13 else 1)) for i in range(x, x + w) for j in range(9, 21)] and None)     # noqa: E731
    b.box((4, 8, 134), (27, 46, 157), cab, north=cab + win(3, 17) + text("3T", 8, 27), east=cab + win(3, 17), south=cab + win(3, 17) + bars(4, 6, 27, 2, 7, 1),
          west=cab + door(5, 6, 13, 31) + Paint(lambda f: [f.set(i, j, ("glass", 2)) for i in range(8, 15) for j in range(10, 19)] and None))
    b.box((3, 46, 133), (28, 49, 158), ch(.5) + bolts(y=1, pitch=6), up=ox(.3) + frame("char", .6, 2) + bolts(y=4, pitch=6))
    lamp(b, (24, 49, 135), (27, 52, 138)), lug(b, 14, 49, 146, "x")
    # hydraulics: tank, pump motor, two accumulators
    tk = ox(.1) + hseam(4) + bolts(y=2, pitch=5)
    b.box((133, 8, 133), (157, 21, 157), tk, east=tk + box(3, 6, 6, 4, "steel", -.4) + text("OIL", 11, 6), south=tk + text("OIL", 3, 6) + louvre(15, 6, 7, 4), up=ch(.4) + frame("oxide", .4, 2) + chequer(2, 2, 20, 20))
    hcyl(b, "x", (26, 150), 5, 136, 153, lambda a: ("char", (.9, -.8)[a % 2] if 3 < a < 14 else .5), (ch(.6), ch(.6)), n=8, under=False)
    for x in (140, 151):
        vcyl(b, (x, 140), 4, 21, 35, fill("steel", -.5) + hseam(3, -4) + box(0, 7, 40, 3, "oxide", .3), fill("steel", 0), n=8)


def ports(b):
    """Molten metal: lagged, flanged stubs that drop into the skid under the wheel."""
    end = ch(.7) + bolts(y=2, pitch=5) + Paint(lambda f: [f.set(i, j, T("ink", 0) if math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) < 7 else T("steel", -.2)) for i in range(f.w) for j in range(f.h) if math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) < 9] and None)
    for x in (48, 112):
        for a0, a1, e in ((1, 13, (end, ch(-.5))), (147, 159, (ch(-.5), end))):
            hcyl(b, "z", (12, x), 10, a0, a1, lambda a, a0=a0: ("char", .7) if (a < 3 if a0 == 1 else a > 8) else ("alu", -.3), e, n=16, under=False)


def foundry():
    m = Model("foundry", (5, 5), "none", res=32, contact=0, pose={"work": 1.2, "progress": .4})
    b = m.part("body")
    mk = pocket(20, -31, 73, y=2, w=14, h=4, c="oxide") + vseam(52, 104)
    skid(b, (2, 2), (158, 158), 0, 8, "char", up=ch(.1) + chequer() + vseam(52, 104) + smudge(78, 78, 80, 80, -.8), ns=mk, ew=mk, d=.2)
    core(b), stands(b), hood(b), corners(b), ports(b)
    tundish(b, m)
    wheel(m)
    furnace(m)
    stream(m, "pour", 80, 133, 47, TY - 6, 3, -420)
    return m


def models():
    return [foundry()]
