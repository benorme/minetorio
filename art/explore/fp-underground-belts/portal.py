"""Underground belts: the prefabricated steel portal of a conveyor drift.

A plated hood stands over the belt and its roof runs down into the ground like a
storm-cellar door. Shape 0, the entry, and shape 1, the exit, both carry north:
the entry's roof falls away north, the exit's climbs north to its mouth.
  Way in:  loading skirts on the rails, a striped lip, rubber strips in the mouth.
  Way out: an open mouth, and the drive on the lintel, for a belt is pulled from
           its head end.
The rails, the rubber and the tier marks are the approved belts'; the hood ages
with them: riveted black plate, then a galvanised-edged weldment, then a stainless
shell with a light in the mouth, then the same shell with a linear motor's fins."""
import math
import painters
from kit import Model, belt
from kit.paint import Paint, hash_
from painters import T, add, bars, bolts, brushed, fill, light

NAMES = ("underground-belt", "fast-underground-belt", "express-underground-belt", "turbo-underground-belt")
painters.ERA.update(zip(NAMES, (painters.EARLY, painters.MIDDLE, painters.LATE, painters.LATE)))
painters.TILES.update(NAMES)
LO, HI, TOP, R = 5, 27, 10, 32
FRONT, BACK, SPRING, DEG, LONG = 20, 15, 24, 54, 26       # the portal frame in z; the roof's top edge, fall and length
SLOPE = math.tan(math.radians(DEG))


def rubber(tier):
    """The approved belts' chevrons (fast and turbo: twice over, and raked)."""
    W, pitch = HI - LO, (16, 16, 8, 16)[tier - 1]

    def texel(lat, s):
        i, k, a = int(lat), int(s) % R, abs(lat - W / 2)
        t = 1
        if 2 < lat < W - 2:
            q = (s + a * (1.7 if tier == 4 else .8)) % pitch
            if q < 2 or tier == 2 and 4 <= q < 6:
                t = 3
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1
        if lat < 1 or lat > W - 1:
            t = 0
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def arrow(y, m, d):
    """The way the belt runs, the full width of the roof: 14 wide, 13 long."""
    def fn(f):
        c = f.w // 2
        for j in range(13):
            half = j + 1 if j < 7 else 3
            for i in range(c - half, c + half):
                f.set(i, y + j, T(m, d - .8 * (hash_(i, j, 5) % 9 == 0)))
    return Paint(fn)


def curtain(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, None if x % 5 == 4 or y > f.h - 1 - hash_(x // 5, 3, 1) % 3 else T("rubber", 2.6 if x % 5 == 0 else 1.6))


def underground(tier):
    late, name = tier > 2, NAMES[tier - 1]
    m = Model(name, (1, 1), "underground", res=32, contact=0)
    belt.strips(m, rubber(tier), LO, HI, ())
    m.attach["item_y"] = TOP
    mark, md = ("ink", 0) if late else ("stencil", .6)
    web = brushed(-1.4, "h") if tier == 3 else brushed(-1.0, "h") if late else fill("char", 0)
    lip = brushed(-.4, "v") if tier == 3 else brushed(.1, "v") if late else fill("galv", -.9) if tier == 2 else fill("char", .6)
    shell = brushed(-1.2, "v") if late else fill("char", .15)
    trim = lip if tier > 1 else fill("char", .9)
    base = fill("graphite", .6) if late else fill("iron", .2) if tier == 2 else fill("timber", .4)

    def build(m, code):
        entry = code == 0
        mouth, back = ("south", "north") if entry else ("north", "south")
        Z = (lambda a, b: (a, b)) if entry else (lambda a, b: (R - b, R - a))
        swap = {"mouth": mouth, "back": back}
        p = m.part("frame")

        def bx(lo, hi, paint, only=None, rot=None, facet=None, **kw):
            a, b = Z(lo[2], hi[2])
            if rot:
                a_, piv = rot
                kw["rot"] = ("x", a_ if entry else -a_, (16, piv[0], piv[1] if entry else R - piv[1]))
            b = p.box((lo[0], lo[1], a), (hi[0], hi[1], b), paint, only=only and [swap.get(k, k) for k in only],
                      **{swap.get(k, k): v for k, v in kw.items()})
            if facet:
                b.facet = facet
            return b

        a, b = Z(8, R)
        m.part("surface", strip="straight").box((LO, TOP - 1, a), (HI, TOP, b), None, up=painters.NOTHING)

        # ---- the belt's own rails, out to the next tile
        def web_marks(f):
            for x in range(f.w):
                if late:
                    add(f, x, 1, -1.6), add(f, x, f.h - 1, -2), add(f, x, f.h - 2, -1)
                else:
                    add(f, x, 0, .8), add(f, x, 1, -1.6), add(f, x, 2, -.8), add(f, x, f.h - 1, .7), add(f, x, f.h - 2, -.4)
            if not late:
                for x in range(4):
                    for y in range(1, f.h - 1):
                        f.set(x, y, T("steel", -1.4 + (.9 if y == 1 else 0)))
                f.set(1, 3, T("steel", 1.4)), f.set(1, 6, T("ink", 0))

        def outer(d):
            def fn(f):
                web_marks(f)
                if (d == "west") == entry:                       # the coupling plate belongs at the open end
                    f.px = [r[::-1] for r in f.px]
            return web + Paint(fn)

        def dots(f):
            f0 = 4 if entry else f.h - 4 - (3 * tier - 1)
            for k in range(tier):
                f.rect(0, f0 + 3 * k, f.w, 2 if tier == 1 else 1, T(mark, 0 if tier != 2 else 1))
        y0, y1, y2 = ((3, 12, 13), (2, 13, 14), (0, 14, 15), (0, 14, 15))[tier - 1]
        bx((LO, 1, FRONT), (HI, TOP, R), fill("rubber", -1.5), only=("mouth",))
        for x in (2, 27):
            c, w = ((1 if x == 2 else 27), 4) if tier == 1 else (x, 3)
            bx((x, y0, FRONT), (x + 3, y1, R), web, only=("mouth", "east", "west"), east=outer("east"), west=outer("west"), facet="lrtb")
            bx((c, y1, FRONT), (c + w, y2, R), lip,
               only=("up", "east", "west", "mouth"), up=lip + Paint(dots), facet="lrtb")
            o = 1 if x == 2 else 30
            if tier == 2:                                        # the bolted flange to the next length
                bx((o, 2, 30), (o + 1, 13, R), fill("char", .8), only=("up", "east", "west", "mouth", "back"))
            if tier == 4:                                        # stators, hung outside as on the belt
                fin = lambda axis: Paint(lambda f: [f.set(i, j, T("graphite", 1.8 if (i if axis else j) % 2 == 0 else -.8)) for j in range(f.h) for i in range(f.w)] and None)   # noqa: E731
                o = 0 if x == 2 else 30
                bx((o, 4, 21), (o + 2, 12, 31), fin(1), up=fin(0))
            if tier == 1:
                bx((x - 1, 0, 23), (x + 4, 3, 29), fill("iron", .3), only=("up", "east", "west", "mouth"))

        if tier == 2:
            bx((1, 0, FRONT), (31, 3, 25), fill("iron", .1), only=("up", "mouth", "east", "west"))

        # ---- the hood
        n = bars(tier, (22 - (5 * tier - 2)) // 2 + 5, 1, 3, 4, 2, mark, .4)
        stripe = painters.hazard(0, -1, 32, 2, 3) if entry else painters.NOTHING
        glow = light(9, -1 if not entry else -3, 14, 1, "cold", 5) if late else painters.NOTHING
        for x in (0, 26):
            bx((x, 0, BACK), (x + 6, 21, FRONT), trim if tier != 2 else fill("char", .4), only=("east", "west", "mouth", "back"),
               mouth=(trim if tier != 2 else fill("char", .5)) + (bolts(x=2, pitch=5) if not late else painters.NOTHING))
        bx((0, 20, BACK - 1), (32, 27, FRONT + 1), trim, mouth=trim + n + stripe + glow, up=trim + (bolts(y=1, pitch=6) if not late else painters.box(2, 2, 4, 3, "ink", 0) + painters.box(26, 2, 4, 3, "ink", 0)), down=fill("char", -2))

        def cheek(d):
            def fn(f):
                for i in range(f.w):
                    z = i if d == "west" else f.w - 1 - i
                    z = (z if entry else f.w - 1 - z) + 2
                    top = SPRING - (BACK + 1 - z) * SLOPE + .5
                    for j in range(f.h):
                        if f.h - 1 - j > top:
                            f.set(i, j, None)
            joint = painters.vseam(6) if not late else painters.NOTHING
            return shell + joint + (bolts(x=5, pitch=4) + bolts(x=9, pitch=4) if tier == 1 else painters.NOTHING) + painters.text("2T", 6 if (d == "west") == entry else 0, 16, mark, md) + Paint(fn)
        for x in (2, 27):
            bx((x, 0, 2), (x + 3, 23, BACK), shell, only=("east", "west"), east=cheek("east"), west=cheek("west"), solid=False)
        z1 = BACK + 1
        top = shell
        if tier == 1:
            top = shell + painters.riveted(4)
        elif tier == 2:
            top = shell + painters.ribs(22, 2, .7, "h", start=1)
        a_y, b_y = (2, 18) if entry else (12, 4)
        top = top + arrow(a_y, mark, md) + bars(tier, (22 - (5 * tier - 2)) // 2, b_y, 3, 5, 2, mark, .4)
        bx((LO, SPRING - 2, z1 - LONG), (HI, SPRING, z1), top, only=("up", "down"), down=fill("ink", 0), rot=(-DEG, (SPRING, z1)))
        for x in (1, 27):                                        # the roof's edge beams
            bx((x, SPRING - 3, z1 - LONG), (x + 4, SPRING + 1, z1), trim, only=("up", "east", "west"), rot=(-DEG, (SPRING, z1)), facet="lrtb")
        bx((0, 0, 0), (32, 3, 5), base, only=("up", "back", "mouth", "east", "west"),
           up=base + (Paint(lambda f: [f.rect(x, 1, 2, 2, T("steel", .4)) for x in (2, 28)] and None)))

        if entry:                                                # loading skirts, and strips to keep the dust below
            for x in (3, 27):
                def rake(d):
                    def fn(f):
                        for i in range(f.w):
                            z = i if (d == "west") == entry else f.w - 1 - i
                            for j in range(f.h):
                                if y2 + f.h - j > 21.6 - .8 * (z + .5):
                                    f.set(i, j, None)
                    return trim + Paint(fn)
                bx((x, y2, FRONT + 1), (x + 2, 22, 31), trim, only=("east", "west"), east=rake("east"), west=rake("west"), solid=False)
                bx((x, 20, FRONT + 1), (x + 2, 22, FRONT + 1 + round((22 - y2) * 1.6)), trim, only=("up", "east", "west"), rot=(math.degrees(math.atan(.8)), (22, FRONT + 1)), facet="lrtb")
            for x in (4, 23) if not late else ():                # lifting eyes; the late hood has slots cast in its corners
                eye = fill("steel", -.6) + Paint(lambda f: [f.set(i, j, None) for i, j in ((0, 0), (4, 0))] + [f.rect(2, 1, 1, 2, T("ink"))] and None)
                bx((x, 27, 17), (x + 5, 31, 18), eye, only=("mouth", "back"), solid=False)
                bx((x + 1, 30, 17), (x + 4, 31, 18), fill("steel", 0), only=("up",))
            bx((6, 12, 18), (26, 20, 19), Paint(curtain), only=("mouth",), solid=False)
        else:
            drive(bx, tier, trim)
    m.by_shape((0, 1), build)
    return m


def drive(bx, tier, trim):
    """What pulls the belt: a flange motor and gearbox; a bigger finned one; a
    flat enclosed servo; a linear motor's stator, which needs neither."""
    fins = Paint(lambda f: [f.set(x, y, T("char", .9 if x % 2 else -1.2)) for y in range(f.h) for x in range(f.w)] and None)
    if tier < 3:
        r = 2 if tier == 1 else 3
        x1 = 21 if tier == 1 else 26
        bx((5, 27, 14), (11, 34, 21), fill("steel", -1), up=fill("steel", -.8) + bolts(1, pitch=4, start=1), only=("up", "east", "west", "mouth", "back"))
        for ins, h in ((1, 0), (0, 1)):
            bx((11, 27 + h, 17 - r + ins - 0), (x1, 27 + 2 * r + 1 - h, 18 + r - ins), fins, only=("up", "east", "mouth", "back"))
        bx((x1, 28, 18 - r), (x1 + 2, 26 + 2 * r, 17 + r), fill("steel", -.4), only=("up", "east", "mouth", "back"))
    else:
        g = Paint(lambda f: [f.set(x, y, T("graphite", 1.8 if x % 2 else -.6)) for y in range(f.h) for x in range(f.w)] and None)
        if tier == 3:
            bx((6, 27, 15), (26, 31, 20), brushed(-.6, "v"), up=brushed(-.2, "v") + painters.louvre(11, 1, 7, 3, 2))
        else:
            for x in (4, 18):
                bx((x, 27, 14), (x + 10, 32, 21), g)


def models():
    return [underground(t) for t in (1, 2, 3, 4)]
