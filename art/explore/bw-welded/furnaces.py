"""Furnaces: one idea in three eras. A round oxide shell stands over a square
hearth with a tapping arch on every side; a ring main feeds it at the waist; the
shell narrows to an open, glowing crown. Stone: a cupola on dressed stone.
Steel: the same shaft in welded plate on a hot-blast main. Electric: a
submerged-arc smelter, three electrodes standing in the glow."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, clad, dial, door, embers, fill, h01, hazard, hseam, lagging, light, louvre,
                      masonry, noise, plate, ribs, run, shade, smudge, text, vseam)
from shapes import cone, edge_of, lamp, polar, ringmain, round_cap, strut, turned, vcyl


def crown(r, rim, m="iron"):
    """The open top: a lining, and the charge glowing inside it."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = ((x + .5 - c) ** 2 + (y + .5 - c) ** 2) ** .5
                if q > r - rim:
                    f.set(x, y, T(m, .5 if q > r - 1.5 else -.4))
                elif q > r - rim - 1.6:
                    f.set(x, y, ("fire", 0, 1))
                else:
                    k = 3.0 - 1.9 * q / (r - rim) + 3 * (noise(x, y, 3.4, 5) - .5)
                    f.set(x, y, ("fire", max(0, min(4, int(k + .5))), 1))
    return Paint(fn)


def hearth(b, S, h, pier, m, lining, lip, inset=3):
    """Four corner piers with an arch between each pair and the melt behind them."""
    a, z = inset, S - inset
    gap = (a + pier, z - pier)
    for x0, x1 in ((a, a + pier), (z - pier, z)):
        for z0, z1 in ((a, a + pier), (z - pier, z)):
            b.box((x0, 0, z0), (x1, h, z1), m)
    w = gap[1] - gap[0]

    def glow(f):
        for y in range(f.h):
            for x in range(f.w):
                arch = (abs(x + .5 - f.w / 2) / (f.w / 2)) ** 2.4 * 5
                if y < arch:
                    f.set(x, y, T(lining, -2))
                else:
                    k = -.3 + 3.2 * (y - arch) / f.h + 1.9 * (noise(x, y, 3.4, 8) - .5) - 1.4 * abs(x + .5 - f.w / 2) / (f.w / 2)
                    f.set(x, y, ("fire", max(0, min(4, int(k + .4))), 1))
    k = a + 5
    b.box((k, 0, k), (S - k, h, S - k), fill(lining, -1), only=("north", "south", "east", "west"), side=Paint(lambda f: _mid(f, gap[0] - k, w, glow)))
    return gap


def _mid(f, x0, w, fn):
    from kit.paint import Face
    f.rect(0, 0, f.w, f.h, T("iron", -2))
    q = Face(w, f.h, pal=f.pal)
    fn(q)
    for y in range(f.h):
        for x in range(w):
            f.px[y][x0 + x] = q.px[y][x]


def lips(b, S, gap, y, m, d=0, reach=2):
    """A tapping sill on each side, a runnel of metal down its middle."""
    c = S // 2
    for side in ("south", "north", "east", "west"):
        lo, hi = {"south": ((c - 5, 0, S - 8), (c + 5, y, S - reach + 1)), "north": ((c - 5, 0, reach - 1), (c + 5, y, 8)),
                  "east": ((S - 8, 0, c - 5), (S - reach + 1, y, c + 5)), "west": ((reach - 1, 0, c - 5), (8, y, c + 5))}[side]
        ns = side in ("south", "north")
        b.box(lo, hi, fill(m, d), up=fill(m, d) + (light(3, 0, 4, 9, "fire", 2) + light(4, 0, 2, 9, "fire", 3) if ns else light(0, 3, 9, 4, "fire", 2) + light(0, 4, 9, 2, "fire", 3)),
              **{side: fill(m, d + .2) + light(3, 0, 4, 2, "fire", 2)})


def stack(name, late):
    m = Model(name, (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    C = (32, 32)
    ir = "char" if late else "iron"
    if late:
        gap = hearth(b, 64, 22, 18, fill("char", .1) + hseam(3) + ribs(7, 2, .6, start=2), "brick", ir)
    else:
        gap = hearth(b, 64, 22, 20, masonry("stone", 14, 11), "brick", ir)
    lips(b, 64, gap, 5, "iron", .2)
    dk = fill(ir, .3)
    b.box((2, 22, 2), (62, 26, 62), dk + bolts(y=1, pitch=5, d=1.6), up=fill("oxide", 0 if late else -.3) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6) + smudge(30, 30, 30, 30, -.8), down=fill(ir, -1))
    # the shell: unrolled 128 wide, south at 64
    ys = 54 if late else 50
    if late:
        sh = fill("oxide", .3) + vseam(16, 48, 80, 112) + hseam(2, 14) + bars(2, 58, 16, 3, 8) + run(86, 4, 14) + run(23, 4, 12) + run(107, 15, 10)
    else:
        sh = fill("oxide", .5) + vseam(0, 32, 64, 96) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + bolts(x=30, pitch=4) + bolts(x=94, pitch=4) + box(0, 17, 128, 3, "iron", .3) + bars(1, 62, 6, 3, 8) + run(75, 3, 15) + run(20, 3, 12) + run(52, 18, 9) + run(114, 4, 12)
    vcyl(b, C, 20, 26, ys + 1, sh)
    ringmain(b, C, 26, 34, 5, fill("alu", 0) + vseam(5) + shade(0, 4, 20, 2, -.8) if late else fill("iron", .4) + bolts(y=1, pitch=4), fill("alu", .3) + vseam(5) if late else fill("iron", .8))
    for a in (45, 135, 225, 315):                   # blast pipes down to the hearth
        x, z = (round(v) for v in polar(C, 25, a))
        b.box((x - 2, 26, z - 2), (x + 2, 34, z + 2), fill("alu" if late else "iron", -.3), only=("north", "south", "east", "west"))
    top = ys + (17 if late else 15)
    cone(b, C, 20, 11, ys, top, lambda i: (fill("oxide", .3) + hseam(3) if late else fill("oxide", .5) + bolts(y=-3, pitch=3)) + smudge(4, 0, 9, 13, -1.6) + (run(3 + i % 4, 5, 9) if i % 3 == 0 else fill_none()))
    vcyl(b, C, 11, top - 1, top + (12 if late else 8), fill(ir, .2) + hseam(3) + smudge(40, 0, 80, 8, -1.2), n=16)
    vcyl(b, C, 13, top + (9 if late else 5), top + (12 if late else 8), dk + bolts(y=1, pitch=4), Paint(crown(13, 4, ir)), n=16, down=(ir, -1), rim=False)
    if late:                                        # hot-blast riser and a gauge board
        b.box((50, 26, 50), (60, 46, 60), fill("char", .4) + hseam(2), south=fill("char", .4) + door(0, 0, 10, 19, False) + dial(3, 4, 2, 1), east=fill("char", .4) + louvre(2, 5, 6, 9))
    return m


def fill_none():
    return Paint(lambda f: None)


SPOTS = (90, 210, 330)


def smelter():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    C = (48, 48)
    g = fill("graphite", 1)
    gap = hearth(b, 96, 20, 33, g + hseam(4) + vseam(14), "brick", "graphite", inset=2)
    lips(b, 96, gap, 5, "graphite", 1.2, reach=1)
    b.box((1, 20, 1), (95, 24, 95), brushed(-.8, "h"), up=fill("char", .3) + vseam(31, 62) + hseam(31, 62) + smudge(47, 47, 50, 50, -.9), down=g)
    # corner cabinets: pumps and breakers, one gauge board each way
    for i, (x, z) in enumerate(((3, 3), (77, 3), (3, 77), (77, 77))):
        s = fill("oxide", .5) + hseam(3)
        f = s + door(1, 5, 14, 17, False, vent=5)
        g_ = s + dial(2, 6, 2, i) + dial(2, 13, 2, i + 4) + light(11, 7, 2, 2, "go", 0) + louvre(9, 12, 6, 10)
        b.box((x, 24, z), (x + 16, 48, z + 16), s, south=g_ if z > 40 else f, north=f if z > 40 else g_, east=f if x > 40 else g_, west=g_ if x > 40 else f, up=fill("oxide", .6) + louvre(3, 3, 10, 9))
    # shell: unrolled 224, south at 112
    sh = (fill("oxide", .5) + vseam(*range(14, 224, 28)) + hseam(3) + box(0, 20, 224, 4, "stainless", -.6) + bars(3, 105, 6, 3, 10) + bars(3, 217, 6, 3, 10)
          + text("E3", 82, 9) + smudge(112, 34, 224, 9, -.8))
    vcyl(b, C, 35, 24, 53, sh)
    ringmain(b, C, 42, 30, 6, brushed(-.4, "h") + vseam(8) + shade(0, 4, 20, 2, -.9), brushed(.3, "h") + vseam(8))
    cone(b, C, 35, 21, 52, 64, lambda i: fill("oxide", .5) + hseam(2) + shade(0, 0, 14, 3, -.9))
    vcyl(b, C, 21, 63, 71, brushed(-.7) + hseam(4), n=16)
    vcyl(b, C, 22, 69, 72, brushed(0, "h"), Paint(crown(22, 4, "graphite")), rim=False, down=("graphite", 0))
    # head frame: three masts between the electrodes carry one ring
    for a in (30, 150, 270):
        turned(b, (46, 64, 48 + 23), (50, 106, 48 + 27), [("y", a)], (48, 64, 48), facet="tb", south=fill("oxide", .5), north=fill("oxide", 0), east=fill("oxide", .2), west=fill("oxide", .2), up=fill("oxide", .7))
    ringmain(b, C, 27, 100, 5, fill("oxide", .5) + shade(0, 4, 20, 1, -1), fill("oxide", .7), n=8)
    for i, a in enumerate(SPOTS):
        x, z = (round(v) for v in polar(C, 10, a))
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(5, -6, 7)[i], rate=(1, 2, 1.5)[i], wave="tri"))
        hot = Paint(lambda f: [f.set(q, j, ("fire", min(3, max(0, 4 - (f.h - j) // 3)), 1)) for j in range(f.h - 12, f.h) for q in range(f.w) if h01(q, j, 2) > (f.h - j) / 13] and None)
        vcyl(e, (x, z), 5, 66, 120, fill("graphite", 1.4) + hseam(18, 36) + hot, fill("graphite", 2), n=8, rim=False)
        vcyl(e, (x, z), 7, 98, 107, brushed(0) + hseam(4), brushed(.3), n=8, rim=False, down=("graphite", 0))
        turned(e, (45, 98, 48 + 15), (51, 104, 48 + 25), [("y", a)], (48, 98, 48), facet="tb", south=fill("copper", 0), north=fill("copper", 0), east=fill("char", .8), west=fill("char", .8), up=fill("copper", .6))
    return m


def models():
    return [stack("stone-furnace", False), stack("steel-furnace", True), smelter()]
