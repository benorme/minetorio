"""Lightning rod and lightning collector: one idea in two eras. A steel needle that
stands on porcelain, not on the ground, so a strike has one way down: through the
machine that keeps it.

Rod: a tubular lightning mast on a station surge arrester, the arrester's grading
ring hung round its head. Collector: an insulated mast on four raking porcelain
posts, with a braced crown of needles, and under its deck the sphere gap of a
high-voltage test hall: a strike jumps from ball to ball into four impulse capacitors."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, brushed, chequer, door, fill, frame, grate, h01, hseam, light, pocket, run, shade, text
from shapes import annulus, bar, cone, lug, skid, vcyl

SIDES = ("north", "south", "east", "west")
T8 = math.tan(math.pi / 8)
painters.ERA["lightning-collector"] = painters.LATE


# ---- porcelain and rings -----------------------------------------------------------
def stem(pitch, first, foot=0):
    """The post between its sheds: a shadow under each, a lit glaze above the next.
    `foot` rows at the bottom are its cast fitting."""
    def fn(f):
        for y in range(f.h):
            k = (y - first) % pitch
            for x in range(f.w):
                f.set(x, y, T("porcelain", (-1.9 if k == 0 else -1.2 if k == 1 else .5 if k == pitch - 1 else 0) + (.7 if x == f.w // 3 else 0)))
        if foot:
            f.rect(0, f.h - foot, f.w, foot, T("galv", 0)), f.rect(0, f.h - foot, f.w, 1, T("galv", 1))
    return Paint(fn)


def shed(up, cut=1):
    """A porcelain skirt from above, wet and rounded; from below, dark. A square with its corners off."""
    def fn(f):
        n = f.w - 1
        for y in range(f.h):
            for x in range(f.w):
                a, b = min(x, n - x), min(y, n - y)
                e = min(a, b, (a + b - cut) / 1.4)
                f.set(x, y, None if a + b < cut else T("porcelain", (1.4 if e < 1 else .5 if e < 2 else -.5) if up else (-1.0 if e < 1 else -2)))
    return Paint(fn)


def sheds(b, c, r, ys, low=0):
    """Skirts at heights `ys`; nobody sees under those below `low`."""
    for y in ys:
        b.box((c[0] - r, y, c[1] - r), (c[0] + r, y + 1, c[1] + r), None, up=shed(True), down=shed(False) if y >= low else None, solid=False).facet = "lrtb"


def ring(b, c, r, wide, y, h, m="galv", d=.4, inside=True):
    """A tubular grading ring: eight straight lengths, mitred and welded, rounded by their paint."""
    n = round(r * T8 + .3)

    def top(flip, along):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    s, e = (i, j) if along == "x" else (j, i)
                    e = e if flip else wide - 1 - e
                    f.set(i, j, None if abs(s + .5 - n) > (r - e - .5) * T8 + .6 else T(m, d + (.3 if e == 0 else 1 if e < wide - 1 else -.5)))
        return Paint(fn)
    out = Paint(lambda f: [f.set(i, j, T(m, d + (.6, 0, -.7, -1.3)[min(3, j * 4 // f.h)])) for j in range(f.h) for i in range(f.w)] and None)
    inn = fill(m, d - 1.2)
    x, z = c
    for a in (0, 45):
        rot = ("y", a, (x, y, z))
        for s, lo, hi in (("south", (x - n, y, z + r - wide), (x + n, y + h, z + r)), ("north", (x - n, y, z - r), (x + n, y + h, z - r + wide)),
                          ("east", (x + r - wide, y, z - n), (x + r, y + h, z + n)), ("west", (x - r, y, z - n), (x - r + wide, y + h, z + n))):
            back = {"south": "north", "north": "south", "east": "west", "west": "east"}[s]
            q = b.box(lo, hi, None, solid=False, rot=rot, up=top(s in ("north", "west"), "x" if s in ("north", "south") else "z"), **{s: out, back: inn if inside else None})
            q.facet = "lrtb"
    annulus(b, c, r, r - wide, y + 1, down=fill(m, d - 1.7), n=8)              # up inside the walls, which hide its stepped edge


def flash(x, y):
    """Danger plate, 7 by 8."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y
        f.rect(X, Y, 7, 8, T("safety", -.2)), f.rect(X, Y + 7, 7, 1, T("safety", -1.6))
        for j, r in enumerate(("...#.", "..#..", ".###.", "...#.", "..#..", ".#...")):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + 1 + i, Y + 1 + j, T("ink"))
    return Paint(fn)


def needle(m, tip, tip_d=.4):
    """A drawn rod with a copper point let into its end."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("copper", tip_d + (.6 if x == 0 else -.6)) if y < tip else T("steel", -1.6) if y < tip + 1 else T(m, .5 if x == 0 else -.6))
    return Paint(fn)


# ---- the rod -----------------------------------------------------------------------
def rod():
    m = Model("lightning-rod", (1, 1), "none", res=32, contact=0, pose={"progress": .8})
    b, c = m.part("body"), (16, 16)
    # a ballast frame with fork slots, and the box that takes the charge
    foot = fill("char", .3) + shade(0, 0, 28, 1, .8) + pocket(4, 17, y=1, w=7, h=2)
    b.box((2, 0, 2), (30, 5, 30), foot, up=fill("char", .5) + chequer() + frame("kiosk", .4, 2) + bolts(y=4, pitch=20, start=4) + bolts(y=-6, pitch=20, start=4))
    s = fill("kiosk", .4) + door(1, 3, 16, 14, handle=False) + flash(3, 6) + bars(1, 12, 6, 2, 4) + light(11, 13, 4, 1, "cold", 4)
    b.box((7, 5, 7), (25, 23, 25), s, up=fill("kiosk", .7) + box(None, None, 14, 14, "galv", .3) + bolts(y=3, pitch=10, start=3) + bolts(y=-4, pitch=10, start=3))
    # surge arrester, its grading ring hung from the live end
    cone(b, c, 5, 5, 23, 76, stem(8, 7, 4), n=8)
    sheds(b, c, 9, range(28, 74, 8))
    b.box((10, 76, 10), (22, 79, 22), fill("galv", .3) + bolts(y=1, pitch=3), up=fill("galv", .7) + bolts(y=1, pitch=9, start=1) + bolts(y=-3, pitch=9, start=1))
    ring(b, c, 14, 3, 63, 3, inside=False)

    def hanger(f):
        for x in range(f.w):
            e = min(x, f.w - 1 - x)
            if e < 10:
                f.rect(x, 9 - e, 1, 2, T("galv", -.2))
    b.box((3, 65, 15), (29, 76, 16), None, north=Paint(hanger), south=Paint(hanger), solid=False)
    b.box((15, 65, 3), (16, 76, 29), None, east=Paint(hanger), west=Paint(hanger), solid=False)
    # mast tube, swaged down to the needle
    skin = fill("galv", .2) + hseam(31) + bolts(y=34, pitch=2, start=1) + bolts(y=38, pitch=2, start=1)
    cone(b, c, 3, 3, 79, 122, skin, n=8)
    b.box((13, 121, 13), (19, 124, 19), fill("kiosk", .6) + shade(0, 0, 8, 1, .8), up=fill("kiosk", 1), only=("up", *SIDES))
    b.box((15, 124, 15), (17, 178, 17), needle("stainless", 9), only=("up", *SIDES))
    # charge indicator: an yellow sleeve that rises round the foot of the porcelain while a strike is held
    t = m.part("sleeve", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=5))
    t.box((10, 18, 10), (22, 22, 22), fill("safety", .6) + box(0, 2, 12, 1, "ink"), up=fill("safety", .9), only=("up", *SIDES))
    return m


# ---- the collector -----------------------------------------------------------------
def leg(b, sx, sz):
    """One raking post: two porcelain units bolted end to end, leaning in to the deck."""
    x, z, a = 32 + sx * 23, 32 + sz * 23, 14.5
    with b.rotated((-sz, 0, sx), a, (x, 6, z)):
        cap = fill("galv", .1) + shade(0, 0, 12, 1, .7)
        b.box((x - 5, 6, z - 5), (x + 5, 10, z + 5), cap + bolts(y=1, pitch=3), up=fill("galv", .6))
        b.box((x - 3, 10, z - 3), (x + 3, 82, z + 3), stem(7, 2), only=SIDES)
        sheds(b, (x, z), 6, [*range(14, 42, 7), *range(52, 80, 7)], 30)
        b.box((x - 4, 43, z - 4), (x + 4, 48, z + 4), cap + hseam(2), up=fill("galv", .6), down=fill("galv", -1.5))


def ball(p, c, r, y, top, m="copper", d=.3):
    """A sphere-gap electrode, polished; only the half that shows is rounded."""
    q = round(r * .45)

    def lay(t0, t1):
        return Paint(lambda f: [f.set(i, j, T(m, t0 + (t1 - t0) * j / max(1, f.h - 1))) for j in range(f.h) for i in range(f.w)] and None)
    if top:
        cone(p, c, r, r, y - r + 2, y + q, lay(d + .6, d - 1.4), n=8)
        cone(p, c, r, r - 4, y + q, y + r, lay(d + 1.4, d + .7), n=8)
        annulus(p, c, r - 3, 0, y + r - 1, up=fill(m, d + 1.6), n=8)
    else:
        cone(p, c, r, r, y - q, y + r - 2, lay(d + .6, d - .6), n=8)
        cone(p, c, r - 4, r, y - r, y - q, lay(d - .7, d - 1.5), n=8)
        annulus(p, c, r - 3, 0, y - r, down=fill(m, d - 1.2), n=8)


def swage(f):
    """Capacitor can: two pressed panels either side of a plain strap."""
    for x0 in (2, f.w // 2 + 1):
        for x in range(x0, x0 + f.w // 2 - 3):
            for y in range(3, f.h - 2):
                e = min(x - x0, x0 + f.w // 2 - 4 - x)
                add(f, x, y, -.9 if y == 3 or e == 0 and x == x0 else .7 if y == f.h - 3 else -.25)


def collector():
    m = Model("lightning-collector", (2, 2), "lit", res=32, contact=0, pose={"progress": .5})
    b, c = m.part("body"), (32, 32)
    pk = pocket(12, -23, y=1, w=11, h=3, c="kiosk")
    skid(b, (1, 1), (63, 63), 0, 6, "graphite", up=fill("graphite", .8) + grate() + frame("kiosk", .4, 3), ns=pk, ew=pk, d=.6)
    for sx in (-1, 1):
        for sz in (-1, 1):
            leg(b, sx, sz)
    # four impulse capacitors, a side each: the strike is kept here
    can = fill("kiosk", .4) + Paint(swage) + shade(0, 0, 40, 1, .8)
    face = (fill("kiosk", .4) + hseam(3) + shade(0, 0, 40, 1, .8) + text("90KA", 2, 6) + bars(2, 2, 14, 2, 6)
            + flash(10, 14) + box(18, 5, 3, 16, "ink") + light(19, 11, 1, 9, "cold", 4))
    for d in SIDES:
        ns, far = d in ("north", "south"), d in ("south", "east")
        lo, hi = ((21, 46), (43, 59)) if far else ((21, 5), (43, 18))
        if not ns:
            lo, hi = lo[::-1], hi[::-1]
        b.box((lo[0], 6, lo[1]), (hi[0], 30, hi[1]), can, **{d: face}, up=fill("kiosk", .7) + frame("kiosk", 1.1, 1))
        x, z = (lo[0] + hi[0]) // 2, (lo[1] + hi[1]) // 2
        b.box((x - 3, 30, z - 3), (x + 3, 39, z + 3), stem(3, 1), only=("up", *SIDES), up=box(None, None, 9, 9, "porcelain", .6) + box(None, None, 4, 4, "copper", .8))
    # discharge pot, and the sphere gap over it
    vcyl(b, c, 12, 6, 24, fill("stainless", -.9) + hseam(4, 13), fill("stainless", -.4) + bolts(y=4, pitch=4), n=8, rim=False)
    low = m.part("low_ball", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=8))
    low.box((30, 14, 30), (34, 45, 34), fill("stainless", .6) + box(0, 0, 4, 9, "copper", .9), only=SIDES)
    ball(low, c, 7, 39, True)
    b.box((30, 57, 30), (34, 82, 34), fill("copper", -.2), only=SIDES)
    ball(b, c, 7, 62, False)
    # deck, a square of grating that the four posts carry, and the grading ring on its spider
    b.box((17, 82, 17), (47, 87, 47), fill("galv", .2) + hseam(2) + bolts(y=1, pitch=4) + shade(0, 4, 40, 1, -.6),
          up=fill("char", .1) + grate() + frame("galv", .4, 2), down=fill("galv", -1.6) + frame("galv", -.8, 2))
    ring(b, c, 26, 4, 78, 4)

    def spider(f):
        for y in range(f.h):
            for x in range(f.w):
                if min(abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)) < 1.1:
                    f.set(x, y, T("galv", .1))
    b.box((8, 80, 8), (56, 81, 56), None, up=Paint(spider), down=Paint(spider) + shade(0, 0, 60, 60, -1), solid=False).facet = "lrtb"
    for x in (20, 43):
        lug(b, x, 87, 31, "z", "kiosk", 1.6)
    # mast, flanged where it steps, a ladder from the deck to the head
    cone(b, c, 6, 4, 87, 160, fill("galv", .1) + hseam(22, 49) + bolts(y=20, pitch=2, start=1) + bolts(y=25, pitch=2, start=1) + bolts(y=47, pitch=2, start=1) + bolts(y=52, pitch=2, start=1), n=8)
    b.box((25, 133, 25), (39, 135, 39), fill("galv", .2) + bolts(y=0, pitch=3, start=1), up=fill("galv", .6) + bolts(y=1, pitch=4, start=1) + bolts(y=-3, pitch=4, start=1), down=fill("galv", -1.6))

    def steps(f):
        for k, y in enumerate(range(3, f.h - 1, 6)):
            for x in range(6) if k % 2 else range(f.w - 6, f.w):
                f.set(x, y, T("steel", .4))
            f.set(0 if k % 2 else f.w - 1, y - 1, T("steel", .9))
    b.box((22, 90, 31), (42, 158, 32), None, north=Paint(steps), south=Paint(steps), solid=False)
    # head: the streamer pod, status lights, and a crown of eight needles braced by a hoop
    cone(b, c, 4, 9, 160, 166, brushed(-1.2), n=8)
    lit = Paint(lambda f: [f.rect(x, 9, 2, 1, ("cold", 5, 1)) for x in range(3, f.w, 8)] and None)
    cone(b, c, 9, 9, 166, 178, brushed(-.3) + box(0, 3, 9, 5, "kiosk", .7) + lit, n=8)
    cone(b, c, 9, 3, 178, 186, brushed(.3), n=8)
    at = lambda r, y, a: (32 + r * math.sin(a), y, 32 + r * math.cos(a))    # noqa: E731
    for i in range(8):
        a = math.tau * (i + .5) / 8
        bar(b, at(7, 177, a), at(28, 214, a), needle("stainless", 5), 2)
    hoop = fill("galv", .3)
    cone(b, c, 17, 17, 196, 198, hoop, n=8, inside=hoop)
    b.box((31, 185, 31), (33, 238, 33), needle("stainless", 9), only=("up", *SIDES))
    # the strike itself, only while one is passing (shape 1)
    arc = m.part("arc", shapes=[1])

    def spark(f):
        x = f.w / 2
        for y in range(f.h):
            x += (h01(y // 2, 5, 9) - .5) * 3
            x = max(1, min(f.w - 2, x))
            f.set(int(x), y, ("arc", 1, 1)), f.set(int(x) + 1, y, ("arc", 0, 1))
    arc.box((28, 47, 31), (36, 56, 32), None, north=Paint(spark), south=Paint(spark), solid=False)
    arc.box((31, 47, 28), (32, 56, 36), None, east=Paint(spark), west=Paint(spark), solid=False)
    return m


def models():
    return [rod(), collector()]
