"""Train stop, variation C: one bolted module of a temporary steel platform.

Grating deck at wagon-floor height on screw jacks, a yellow tactile edge on the
track side, a stair, a cantilever canopy that carries the station's name as a
lit sign box, a help point and a two-sided matrix display.

The track is on the west and the train runs north. Shape 0 idle, 1 a train is
expected: only `edge@n`, `crown@n`, `screen@n` and `runner` differ."""
import painters
from kit import Model, anim
from kit.paint import Paint, emit
from painters import (T, add, bolts, box, door, fill, h01, hseam, louvre, pocket, rail, shade, text, vseam)
from shapes import bar, lug, tube

painters.PAINT.add("railred")
painters.ERA["train-stop"] = painters.NEW                        # galvanised and kept up: chips less, hardly rusts

RED = lambda d=.1: fill("railred", d)                            # noqa: E731
NAME = (40, 10)                                                  # texels the game may write on


# ---- surfaces ----------------------------------------------------------------------
def web(m="char", d=.1):
    """A rolled channel seen from outside: lit flanges, a dark web."""
    return fill(m, d) + shade(0, 0, 99, 1, .9) + shade(0, 1, 99, 1, -1.1) + shade(0, -1, 99, 1, .5) + shade(0, -2, 99, 1, -.5)


def grating(pw=18, ph=20, d=0):
    """Galvanised bar grating in bolted panels: bearing bars, a cross rod every
    fourth pixel, a bright frame round each panel, a clip in each corner."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                u, v = x % pw, y % ph
                if u == 0 or v == 0:
                    k = .9
                elif u == pw - 1 or v == ph - 1:
                    k = -1.9
                elif y % 2:
                    k = .35 if x % 4 != 2 else .7
                else:
                    k = -1.7 if x % 4 != 2 else -.5
                if (u, v) in ((2, 2), (pw - 3, 2), (2, ph - 3), (pw - 3, ph - 3)):
                    k = 1.6
                f.set(x, y, T("galv", d + k + .3 * (h01(x // pw, y // ph, 3) - .5)))
    return Paint(fn)


def tactile(along="v"):
    """Yellow warning strip: cast tiles with raised studs, worn where feet cross it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if along == "v" else (y, x)
                k = 1.1
                if b % 13 == 0:
                    k = -.9
                elif a % 2 and b % 13 % 2:
                    k = 1.9
                elif a % 2 == 0 and b % 13 % 2:
                    k = .7
                if h01(x // 2, y // 2, 14) > .88:
                    k -= .8
                f.set(x, y, T("safety", k))
    return Paint(fn)


def roofing(f):
    """Folded steel roof sheet, ribs running down to the gutter."""
    for y in range(f.h):
        for x in range(f.w):
            q = y % 6
            f.set(x, y, T("char", (.9, 1.3, .2, .3, .3, -.9)[q]))
            u, v = abs(x - f.w // 2 + .5), y - 13                 # which way the train runs, for whoever is above
            if 0 <= v < 21 and (u < v + 1 if v < 8 else u < 3) and h01(x, y, 23) > .04:
                f.set(x, y, T("stencil", (.3, .8, -.2, -.1, -.1, -1)[q]))


def screw(n):
    """A leg: tube above, the bright thread of its jack for the last n pixels."""
    def fn(f):
        fill("char", .5)(f)
        for y in range(f.h):
            add(f, 0, y, .4), add(f, f.w - 1, y, -.6)
            if y >= f.h - n:
                for x in range(f.w):
                    f.set(x, y, T("steel", (1.0, -1.4)[y % 2]) if 0 < x < f.w - 1 else T("ink", 0))
            elif y >= f.h - n - 2:
                for x in range(f.w):
                    f.set(x, y, T("galv", .6))
    return Paint(fn)


def signbox(name=True, h=20):
    """The sign: a folded case, a flat back-lit panel (left plain for the
    station's name) and a red valance under it."""
    def fn(f):
        fill("graphite", .9)(f)
        for x in range(f.w):
            add(f, x, 0, .9)
        x0, y0, w, h = 2, 2, f.w - 4, NAME[1] + 2
        for y in range(h):
            for x in range(w):
                e = min(x, y, w - 1 - x, h - 1 - y)
                f.set(x0 + x, y0 + y, ("room", 2 if e == 0 else 3, 1))
        for y in range(y0 + h + 1, f.h):
            for x in range(f.w):
                f.set(x, y, T("railred", .3 + (.7 if y == y0 + h + 1 else -.8 if y == f.h - 1 else 0)))
    return Paint(fn)


def lens(on):
    """A lamp strip in eight-pixel lens modules, joint to joint, lit or dark."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = max(x, y) if max(f.w, f.h) > 8 else 3
                if q % 8 == 0:
                    f.set(x, y, T("graphite", 0))
                elif on:
                    f.set(x, y, ("sodium", 0 if q % 8 in (1, 7) else 1, 1))
                else:
                    f.set(x, y, T("safety", -1 if q % 8 == 2 else -2))
    return Paint(fn)


WAGON = ("############", "#..........#", "#..........#", "############", "..##....##..")


def matrix(on, flip):
    """What the display says, without words: a wagon and arrows running toward the
    stop when a train is due, a row of dashes when none is."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("ink", 0) if (x + y) % 2 else ("rubber", 1))
        put = lambda x, y, t: f.set(f.w - 1 - x if flip else x, y, ("sodium", t, 1))    # noqa: E731
        if on:
            for j, r in enumerate(WAGON):
                for i, c in enumerate(r):
                    if c == "#":
                        put(f.w - 13 + i, 2 + j, 1)
            for k in range(2):
                for j, i in enumerate((0, 1, 2, 1, 0)):
                    put(2 + 4 * k + i, 2 + j, 2), put(1 + 4 * k + i, 2 + j, 0)
            for x in range(1, f.w - 1):
                put(x, f.h - 2, 2 if x < f.w * .7 else 0)
        else:
            for k in range(4):
                for i in range(3):
                    put(3 + 5 * k + i, f.h // 2, 0)
    return Paint(fn)


def caseof(d, side):
    """The display's casing round its window."""
    return fill("graphite", d) + shade(0, 0, 99, 1, 1) + bolts(y=1, pitch=8, start=2)


def helppoint(f):
    """Stainless intercom plate: speaker, lit call button, a small screen."""
    f.rect(1, 6, 6, 14, T("stainless", .4))
    for y in (7, 9):
        for x in (2, 4):
            f.set(x, y, T("ink", 0)), f.set(x + 1, y + 1, T("ink", 0))
    f.rect(2, 12, 4, 3, ("cold", 3, 1))
    f.rect(3, 16, 2, 2, T("safety", 2))


INFO = ("####", "####", "....", "###.", ".##.", ".##.", ".##.", "####")


def picto(rows, x0, y0, m="stencil", d=1):
    return Paint(lambda f: [f.set(x0 + i, y0 + j, T(m, d)) for j, r in enumerate(rows) for i, c in enumerate(r) if c == "#"] and None)


def flat(paint, only, b, lo, hi, **kw):
    x = b.box(lo, hi, paint, only=only, solid=False, **kw)
    x.clean = True
    return x


def stanchions(way):
    """Upright posts between the stair's string and its rail."""
    def fn(f):
        for i in range(f.w):
            z = 24 + (i if way > 0 else f.w - 1 - i)
            if z in (27, 43, 59):
                for y in range(int((59 - z) * .7536) + 5, int((59 - z) * .7536) + 21):
                    f.set(i, f.h - 1 - y, T("galv", .7))
    return Paint(fn)


# ---- the module --------------------------------------------------------------------
def stop():
    m = Model("train-stop", (2, 2), "expected", res=32, contact=0)
    b = m.part("body")
    D = 32                                                       # the deck: two blocks up, a wagon's floor

    # eight legs on screw jacks, braced
    for x, z in ((5, 5), (5, 32), (5, 59), (42, 5), (42, 32), (42, 59), (59, 5), (59, 21)):
        b.box((x - 4, 0, z - 4), (x + 4, 2, z + 4), fill("galv", -.6), up=fill("galv", -.2) + bolts(y=1, pitch=5, start=1) + bolts(y=-2, pitch=5, start=1))
        b.box((x - 2, 2, z - 2), (x + 2, D - 8, z + 2), screw(7), only=("north", "south", "east", "west"))
    br = tube("galv", -.2)
    for p, q in (((5, 9, 7), (5, 23, 30)), ((5, 9, 57), (5, 23, 34)), ((42, 9, 57), (42, 23, 34)), ((7, 9, 59), (40, 23, 59)), ((7, 9, 5), (40, 23, 5)), ((59, 9, 7), (59, 23, 19))):
        bar(b, p, q, br, 2, 1)

    # deck frame, bolted channel; grating laid in it
    end = web() + pocket(5, 24, y=2, w=11, h=4, c="railred")
    b.box((2, D - 8, 1), (46, D, 63), web(), up=grating(), down=fill("char", -1.2) + vseam(14, 29) + hseam(15, 31, 47),
          west=web(), south=end, north=end)
    b.box((46, D - 8, 1), (63, D, 24), web(), up=grating(17, 23), down=fill("char", -1.2), east=web() + text("MP-4", 4, 2), north=web() + text("2.1T", 1, 2))

    # the platform edge: yellow studs, a lens along the lip
    b.box((2, D, 0), (11, D + 1, 64), fill("safety", .9), up=tactile(), only=("up", "east", "north", "south"))
    b.box((1, D - 5, 0), (2, D - 2, 64), fill("safety", .9), only=("west", "north", "south"))

    # stair on the plant side
    for k in range(5, 0, -1):
        y, z = round(D * k / 6), 24 + round((5 - k) * 7.1)
        b.box((49, y - 2, z), (61, y, z + 8), fill("galv", -.4), up=grating(12, 8) + box(0, -2, 99, 2, "safety", 1), south=fill("safety", .9), only=("up", "south", "down")).clean = True
    for x in (47, 61):
        st = web("char", .3)
        b.box((x, 0, 13), (x + 2, 5, 59), st, only=("east", "west", "up", "south"), rot=("x", 37, (x, 0, 59)))
        rx = x if x < 50 else x + 1
        b.box((rx, 17, 3), (rx + 1, 18, 50), fill("galv", 1.3), only=("east", "west", "up"), solid=False, rot=("x", 37, (x, 0, 59)))
        flat(fill("galv", .5), ("east", "west"), b, (rx, 9, 9), (rx + 1, 10, 53), rot=("x", 37, (x, 0, 59)))
        flat(None, ("east", "west"), b, (rx, 0, 24), (rx + 1, 50, 62), west=stanchions(1), east=stanchions(-1))

    # handrails round the other three sides
    hr = rail("galv", .7, 12)
    flat(hr, ("north", "south"), b, (11, D, 1), (62, D + 17, 2))
    flat(hr, ("north", "south"), b, (11, D, 62), (47, D + 17, 63))
    flat(hr, ("east", "west"), b, (62, D, 2), (63, D + 17, 24))
    flat(hr, ("east", "west"), b, (46, D, 24), (47, D + 17, 62))

    # canopy: two posts, two raked arms, one folded sheet draining to a gutter
    for z in (16, 46):
        b.box((39, D, z - 4), (47, D + 1, z + 4), fill("char", .8), up=fill("char", .9) + bolts(y=1, pitch=5, start=1) + bolts(y=-2, pitch=5, start=1))
        b.box((41, D + 1, z - 2), (45, D + 32, z + 2), fill("char", .5), only=("north", "south", "east", "west"))
    P = (47, D + 30, 0)
    with b.rotated("z", -12, P):
        for z in (16, 46):
            b.box((16, D + 26, z - 1), (45, D + 30, z + 1), fill("char", .4), only=("north", "south", "down"))
        b.box((14, D + 30, 9), (47, D + 33, 55), fill("char", .3), up=Paint(roofing), down=fill("galv", -.4) + vseam(11, 22), north=RED(.2), south=RED(.2)).clean = True
        b.box((26, D + 28, 11), (31, D + 30, 53), fill("graphite", .5), only=("down", "north", "south", "east", "west"), down=fill("graphite", .5) + emit(box(1, 1, 3, 40, "room", 4)))
    b.box((46, D + 27, 8), (50, D + 33, 56), web("char", .4), up=fill("ink", 0))
    b.box((45, D, 50), (47, D + 27, 52), tube("galv", 0), only=("north", "south", "east", "west"))
    for z in (14, 50):
        lug(b, 21, 69, z), lug(b, 40, 65, z)

    # the sign box, read over the top of a standing wagon and from the plant behind
    s = b.box((11, 66, 9), (15, 86, 55), fill("graphite", .7), east=signbox(), west=signbox(), up=fill("graphite", 1), down=fill("char", -.6))
    s.clean = True

    # display between the posts, a mesh screen under it
    b.box((40, D + 11, 18), (45, D + 26, 44), fill("graphite", .5), east=caseof(.5, "east"), west=caseof(.5, "west"))
    flat(painters.mesh("galv", -.2), ("east", "west"), b, (42, D + 1, 18), (43, D + 11, 44))

    # help point
    hood = shade(0, 2, 8, 1, -1.5) + emit(box(0, 3, 8, 1, "cold", 1)) + shade(0, 4, 8, 1, .5)
    b.box((35, D, 53), (43, D + 26, 61), RED(), west=RED() + Paint(helppoint) + hood, south=RED() + picto(INFO, 2, 7) + hseam(19) + hood, east=RED() + picto(INFO, 2, 7) + hseam(19) + hood, north=RED() + louvre(1, 8, 6, 9) + hseam(19) + hood, up=RED(.6)).clean = True

    # stopping mark for the driver
    b.box((6, D + 1, 2), (8, D + 31, 4), tube("galv", .4), only=("north", "south", "east", "west"))
    flat(None, ("north", "south"), b, (1, D + 19, 4), (11, D + 31, 5), north=fill("galv", -.3), south=fill("stencil", 1) + big("S", 2, 1, "ink", 0))

    # supply cabinet, under the deck out of the rain
    b.box((12, 0, 40), (34, 21, 57), fill("char", .6), south=fill("char", .7) + door(1, 2, 20, 16) + louvre(4, 11, 10, 5) + box(9, 5, 5, 4, "safety", .8) + box(11, 6, 1, 2, "ink", 0), east=fill("char", .6) + louvre(3, 4, 11, 9), up=fill("char", .9)).clean = True

    # ---- what tells a train is due ----
    for c in (0, 1):
        run_ = lens(c)
        m.part("edge@%d" % c, shapes=[c]).box((0, D - 2, 0), (2, D + 1, 64), run_, only=("up", "west", "north", "south"))
        m.part("crown@%d" % c, shapes=[c]).box((12, 86, 11), (14, 88, 53), run_, only=("up", "west", "east", "north", "south"))
        q = m.part("screen@%d" % c, shapes=[c])
        q.box((39, D + 13, 20), (40, D + 23, 42), None, west=matrix(c, True), solid=False)
        q.box((45, D + 13, 20), (46, D + 23, 42), None, east=matrix(c, False), solid=False)
    r = m.part("runner", shapes=[1], anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=50))
    r.box((-1, D - 1, 52), (1, D + 2, 62), fill("sodium", 1), glow=True, only=("up", "west", "north", "south", "east"))

    # only a sample: the game writes the station's name here
    n = m.part("sample_name")
    n.box((10, 73, 12), (11, 83, 52), None, west=big("PIT 3", 2, 0, "ink", 1), solid=False).raw = True
    n.box((15, 73, 12), (16, 83, 52), None, east=big("PIT 3", 2, 0, "ink", 1), solid=False).raw = True
    return m


def big(s, x, y, m="ink", d=.5):
    """The stencil letters at twice the size."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(painters._G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.rect(X + 2 * i, y + 2 * j, 2, 2, T(m, d))
            X += 4 if c == " " else 8
    return Paint(fn)


def models():
    return [stop()]
