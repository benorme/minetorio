"""Furnaces: one idea in three eras. A round pot in a square carrying frame, a
shoulder, and an open throat that shows its fire to the sky. Four mouths, one to
a side: anyone can load it from anywhere.

Stone: a sectional cupola, dry-laid blocks inside bolted iron hoops.
Steel: the same shaft all in plate, with a hot-blast main round its waist.
Electric: a coreless induction furnace, coil and melt between four power towers."""
import math
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
from painters import (T, add, bars, bolts, box, brushed, castings, chequer, door, fill, frame, grate, h01, hazard, hseam, light, louvre, masonry, noise,
                      pocket, ribs, run, shade, slots, smudge, text, vseam)
from shapes import annulus, bar, cone, jack, lamp, lug, pipe, round_cap, skid, vcyl


def coals(f):
    """A fire bed: white-hot core, dark cinders."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - f.h / 2) / c
            k = 3.9 - 1.7 * r + 2.4 * (noise(x, y, 4, 8) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def melt(f):
    """Liquid metal: bright, with thin skins of slag drawn round by the coil's stirring."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            a = math.atan2(dy, dx) + r * .09
            n = noise(a * 6 + 40, r * 1.1, 4, 5)
            k = 4 if n < .3 else 3 if n < .55 else 2 if n < .72 else 1
            f.set(x, y, ("fire", k - (1 if r > c * .8 else 0), 1))


def mouth(w, h, m="iron", d=.2, grid=True):
    """A fire opening in a cast frame, arched, with bars across the fire."""
    def fn(f):
        fill(m, d)(f)
        bolts(y=1, pitch=4)(f)
        X, Y = (f.w - w) // 2, f.h - h - 1
        for j in range(h):
            for i in range(w):
                if j == 0 and i in (0, 1, w - 2, w - 1) or j == 1 and i in (0, w - 1):
                    continue
                e = min(i, w - 1 - i, j)
                k = 1 if e == 0 else 2 if e == 1 or j < h * .35 else 3
                if h01(i // 2, j // 2, 6) > .82:
                    k -= 1
                f.set(X + i, Y + j, ("fire", max(0, k + (1 if j > h * .7 and e > 2 else 0)), 1))
        if grid:
            for i in range(3, w - 2, 4):
                for j in range(h // 2, h):
                    f.set(X + i, Y + j, T("iron", -1.6))
    return Paint(fn)


def shaft(name, steel):
    m = Model(name, (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    C = (32, 32)
    ox = lambda d=.1: fill("oxide", d)                           # noqa: E731
    fm = "char" if steel else "iron"
    # carrying frame: sleepers or channel, posts with lifting eyes, tie bars
    if steel:
        skid(b, (2, 2), (62, 62), 0, 7, "char", up=fill("char", .2) + chequer(), ns=pocket(8, -19, w=11, c="oxide"), ew=pocket(8, -19, w=11, c="oxide"))
    else:
        from painters import planks
        for x in (3, 49):
            b.box((x, 0, 1), (x + 12, 4, 63), planks(-1), north=fill("crate", -.6) + frame("crate", -1.6, 1), south=fill("crate", -.6) + frame("crate", -1.6, 1), east=planks(-1), west=planks(-1), up=planks(-.4, "v", 6))
        b.box((3, 4, 3), (61, 7, 61), fill("iron", .2) + bolts(y=1, pitch=8), up=fill("iron", 0) + smudge(29, 29, 30, 30, -1.6) + bolts(y=2, pitch=9) + bolts(y=-3, pitch=9))
    H = 48 if steel else 40
    for x in (4, 55):
        for z in (4, 55):
            b.box((x, 7, z), (x + 5, H, z + 5), fill(fm, .5) + bolts(x=2, pitch=7), up=fill(fm, .8))
            lug(b, x + 2, H, z + 1, "x", fm, 1.4)
    for a in (45, -45):                                          # stays, post to post, clamped round the pot
        b.box((31, H - 7, -4), (33, H - 4, 68), fill(fm, .7), only=("up", "down", "east", "west"), solid=False, rot=("y", a, (32, H, 32)))
    # pot
    if steel:
        side = ox() + vseam(20, 60, 100, 140) + hseam(4) + bolts(y=6, pitch=5) + bolts(y=-3, pitch=5) + run(33, 9, 20) + run(82, 9, 26) + run(130, 8, 18)
        vcyl(b, C, 24, 7, 44, side)
        vcyl(b, C, 26, 42, 46, fill("char", .4) + bolts(y=1, pitch=4), fill("char", .3), down=("char", -1.4))
        cone(b, C, 24, 13, 46, 60, ox(.2) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4))
        vcyl(b, C, 14, 60, 63, fill("char", .5) + bolts(y=1, pitch=4), fill("char", .3), down=("char", -1.2))
        vcyl(b, C, 12, 63, 84, ox() + hseam(10) + bolts(y=8, pitch=4) + smudge(48, 0, 90, 14, -2.2))
        top, r = 84, 12
        # hot-blast main: a fat lagged ring with a down-leg between each pair of mouths
        vcyl(b, C, 28, 30, 36, fill("alu", -.5) + shade(0, 0, 200, 1, .9) + shade(0, 5, 200, 1, -1.2) + slots((0,) * 11 + (-1.6,), "v"), fill("alu", -.2) + frame("alu", .3, 1), down=("alu", -1.8), rim=False)
    else:
        st = masonry("stone", 14, 8) + shade(0, 0, 200, 40, .5)
        vcyl(b, C, 24, 7, 36, st + smudge(30, 29, 20, 12, -.8) + smudge(100, 29, 26, 12, -.8))
        for y in (17, 34):
            vcyl(b, C, 25, y, y + 4, ox(.3) + bolts(y=1, pitch=4), fill("iron", -.4) if y > 20 else None, down=("oxide", -1.6), rim=y > 20)
        cone(b, C, 24, 13, 38, 55, ox(.2) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4))
        vcyl(b, C, 14, 55, 58, fill("iron", .5) + bolts(y=1, pitch=4), fill("iron", .3), down=("iron", -1.2))
        vcyl(b, C, 11, 58, 72, ox(-.1) + smudge(44, 0, 90, 13, -2.2) + bolts(y=11, pitch=4), n=16)
        top, r = 72, 11
    vcyl(b, C, r + 2, top, top + 4, fill(fm, .3) + bolts(y=1, pitch=4), down=(fm, -1.2))
    annulus(b, C, r + 2, r - 4, top + 3, up=fill(fm, .5) + smudge(r + 2, r + 2, r + 3, r + 3, -1.5))
    cone(b, C, r - 2, r - 2, top - 5, top + 4, None, inside=Paint(lambda f: [f.set(x, y, ("fire", 1 if y > f.h * .55 else 0, 1) if y > 2 else T("oil", 0)) for y in range(f.h) for x in range(f.w)] and None))
    m.part("fire").box((32 - r + 1, top - 6, 32 - r + 1), (32 + r - 1, top - 5, 32 + r - 1), None, up=round_cap(Paint(coals), r - 1), solid=False)
    # four mouths, each with a hearth plate
    y0, y1 = 7, 28 if not steel else 29
    fr = mouth(12, 14, fm, .4)
    for lo, hi, s in (((22, y0, 50), (42, y1, 59), "south"), ((22, y0, 5), (42, y1, 14), "north"), ((50, y0, 22), (59, y1, 42), "east"), ((5, y0, 22), (14, y1, 42), "west")):
        b.box(lo, hi, fill(fm, .2) + smudge(5, 0, 9, 10, -1), **{s: fr}, up=fill(fm, .6) + bolts(y=2, pitch=6), down=None)
        l, h = list(lo), list(hi)
        k = 2 if s in ("south", "north") else 0
        l[k], h[k] = (hi[k], hi[k] + 4) if s in ("south", "east") else (lo[k] - 4, lo[k])
        h[1] = y0 + 3
        b.box(l, h, fill("steel", -1.2), up=fill("steel", -.4) + smudge(10, 2, 8, 5, -1))
    return m


def electric():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    C = (48, 48)
    ox = lambda d=.15: fill("oxide", d)                          # noqa: E731
    skid(b, (2, 2), (94, 94), 0, 8, "char", up=fill("char", .2) + chequer() + smudge(46, 46, 46, 46, -1), ns=pocket(26, -37, c="oxide"), ew=pocket(26, -37, c="oxide"), d=.2)
    # power towers: capacitor banks, bolted to the frame, a module socket in each lid
    tw = ox() + hseam(5) + vseam(11)
    for i, (x, z) in enumerate(((4, 4), (70, 4), (4, 70), (70, 70))):
        s = tw + louvre(3, 9, 7, 18) + door(12, 8, 9, 30) + bars(3, 3, 34, 2, 7, 1) + light(15, 41, 3, 1, "go", 0) + run(13, 40, 9)
        t = tw + vseam(7) + louvre(9, 9, 11, 9) + text(("E1", "E2", "E3", "E4")[i], 10, 24) + run(4, 7, 15)
        b.box((x, 8, z), (x + 22, 62, z + 22), tw, south=s, north=s, east=t, west=t)
        b.box((x - 1, 60, z - 1), (x + 23, 64, z + 23), fill("char", .5) + bolts(y=1, pitch=5), up=ox(.3) + frame("char", .6, 3) + box(6, 6, 12, 12, "graphite", -.5) + light(8, 8, 8, 3, "cold", 5) + light(8, 13, 8, 3, "cold", 5))
        lug(b, x + 11, 64, z + (1 if z > 40 else 19), "x")
    # crucible: refractory foot, copper coil, refractory lip
    vcyl(b, C, 34, 8, 16, fill("char", .4) + bolts(y=3, pitch=6), fill("char", .1))

    def coil(f):
        for y in range(f.h):
            for x in range(f.w):
                k = y % 5
                post = x % 26 < 4
                f.set(x, y, T("char", .8 if x % 26 == 0 else .2) if post else T("copper", (1.7, 1.1, .1, -1.1, -2.7)[k]))
    vcyl(b, C, 30, 16, 56, Paint(coil))
    vcyl(b, C, 34, 56, 68, fill("brick", .3) + hseam(4) + slots((0,) * 9 + (-1.2,), "v") + smudge(110, 0, 200, 5, -1.2), down=("brick", -1.6))
    annulus(b, C, 34, 25, 67, up=fill("brick", .5) + slots((0,) * 8 + (-1,)) + smudge(34, 34, 33, 33, -1.8))
    cone(b, C, 26, 26, 63, 68, None, inside=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 2, 1))))
    m.part("melt", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((22, 63, 22), (74, 64, 74), None, up=round_cap(Paint(melt), 26), solid=False)
    # lip-extraction hood on the towers: open in the middle, light all round under it
    for x, z in ((26, 26), (70, 26), (26, 70), (70, 70)):
        b.box((x - 3, 62, z - 3), (x + 3, 72, z + 3), fill("steel", -.4) + slots((.4, -.8)))
    vcyl(b, C, 45, 70, 77, ox(.1) + vseam(18, 54, 90, 126, 162, 198, 234, 270) + bolts(y=3, pitch=5) + bars(3, 153, 1, 2, 4, 2))
    annulus(b, C, 45, 32, 70, down=fill("oxide", -1.2) + slots((0,) * 5 + (-1.5,)))
    cone(b, C, 45, 32, 77, 82, ox(.25) + bolts(y=2, pitch=5) + hseam(8), inside=None)
    vcyl(b, C, 33, 80, 84, fill("char", .6) + bolts(y=1, pitch=4))
    annulus(b, C, 33, 28, 83, up=fill("char", .7) + slots((0,) * 7 + (-1,)))
    glow = Paint(lambda f: [f.set(x, y, ("fire", 2 if y > f.h * .8 else 1, 1) if y > f.h * .55 + 2 * h01(x // 3, 1, 2) else T("oxide", -2 + 1.5 * y / f.h)) for y in range(f.h) for x in range(f.w)] and None)
    cone(b, C, 34, 30, 70, 84, None, inside=glow)
    # four charge ports, one to a side, level with a hand's reach
    fr = mouth(14, 14, "char", .5, grid=False) + shade(0, 0, 26, 2, .4)
    for lo, hi, s in (((35, 8, 76), (61, 29, 90), "south"), ((35, 8, 6), (61, 29, 20), "north"), ((76, 8, 35), (90, 29, 61), "east"), ((6, 8, 35), (20, 29, 61), "west")):
        b.box(lo, hi, fill("char", .3) + hseam(4), **{s: fr}, up=fill("char", .5) + bolts(y=2, pitch=7) + (hazard(0, -1, 26, 3) if s == "south" else hazard(0, 0, 26, 3) if s == "north" else hazard(-1, 0, 3, 26) if s == "east" else hazard(0, 0, 3, 26)))
        l, h = list(lo), list(hi)
        k = 2 if s in ("south", "north") else 0
        l[k], h[k] = (hi[k], hi[k] + 4) if s in ("south", "east") else (lo[k] - 4, lo[k])
        l[1], h[1] = 11, 14
        b.box(l, h, fill("steel", -.9), up=fill("steel", 0) + slots((0, -.8)))
    # water-cooled leads, tower to coil
    for x0, x1, z in ((26, 31, 29), (65, 70, 29), (26, 31, 65), (65, 70, 65)):
        for y in (24, 32):
            b.box((x0 - 2, y, z), (x1 + 2, y + 3, z + 3), fill("copper", .6))
    return m


def models():
    return [shaft("stone-furnace", False), shaft("steel-furnace", True), electric()]
