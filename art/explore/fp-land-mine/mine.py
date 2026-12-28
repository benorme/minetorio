"""Land mine: a pressed-steel anti-vehicle disc of the 1940s, outside only. A
low dished pan, a ribbed lid, a round plate standing proud in the middle, a
marker lamp in the rim. Shape 0 lies on the ground with its carrying bail up
over the plate and its lamp dark; shape 1 is dug in to the lid, bail gone, a
ring of turned earth round it and the lamp lit."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, fill, h01
from shapes import cone, round_cap

painters.PAINT.add("drab")
painters.ERA["land-mine"] = painters.NEW        # late, but it lives in the dirt

C, N = (16, 16), 12
R, P = 9, 4                                     # radius of the lid and of the plate


def polar(f, x, y):
    a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
    return math.hypot(a, b), math.degrees(math.atan2(a, b)) % 360


def lid(dug):
    """Rolled rim, four pressed ribs with a clip at the end of each, the dark
    well of the plate; dug in, soil has fallen over the rim."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r, a = polar(f, x, y)
                q = abs((a + 45) % 90 - 45) * math.pi / 180 * r
                m, d = "drab", -.3
                if r > R - .8:
                    d = 1.1
                elif r > R - 1.7:
                    d = -1.5
                elif r < P + 1:
                    m, d = "char", -1.8
                elif q < 1.2:
                    d = 1
                elif q < 2.2:
                    d = -1.3
                if r > R - 1.7 and q < 1.2:
                    m, d = "steel", -.4
                if dug and r > R - 1.9 + 1.2 * h01(x // 2, y // 2, 4) and h01(x, y, 3) > .5:
                    m, d = "dirt", -.7 + h01(x, y, 9)
                f.set(x, y, T(m, d))
    return Paint(fn)


def plate(f):
    """A dished plate rubbed bright at the rim, a steel plug in the middle."""
    for y in range(f.h):
        for x in range(f.w):
            r, _ = polar(f, x, y)
            f.set(x, y, T("drab", 1.4 if r > P - 1 else .3 if x + y < f.w - 1 else .7))
    c = f.w // 2
    f.rect(c - 1, c - 1, 3, 3, T("drab", -1.4))
    f.rect(c - 1, c - 1, 2, 2, T("steel", .3))


def earth(i):
    """Turned soil: clods, and a ragged foot."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = .6 * h01(x // 2 + 31 * i, y // 2, 7) + .4 * h01(x + 31 * i, y, 8)
                f.set(x, y, T("dirt", -1.3 + 1.9 * k))
        for x in range(f.w):
            if h01(x // 2 + 17 * i, 0, 5) > .55:
                f.set(x, f.h - 1, None)
    return Paint(fn)


def bail(f):
    """The carrying bail: a bent rod, a taped grip, a red tag hung on it."""
    f.rect(0, 0, f.w, f.h, None)
    f.rect(1, 0, f.w - 2, 1, T("steel", .2))
    f.rect(0, 1, 1, f.h - 1, T("steel", -.6)), f.rect(f.w - 1, 1, 1, f.h - 1, T("steel", -.6))
    f.rect(f.w // 2 - 3, 0, 6, 1, T("rubber", 1))
    f.rect(f.w // 2 + 1, 1, 2, 2, T("valve", 1))


def pan(f):
    """The side of the pan: a lit shoulder, darker toward the ground."""
    for y in range(f.h):
        f.rect(0, y, f.w, 1, T("drab", (.4, -.4, -1, -1.6)[min(3, y)]))


pan = Paint(pan)


def lamp(p, y, lit):
    """A hooded marker lamp: seen from the side and from above."""
    x, z = 19, 10
    glass = ("red", 0, 1) if lit else T("valve", -.6)

    def side(f):
        fill("char", 0)(f)
        f.rect(0, 0, f.w, 1, T("char", 1.2))
        f.rect(0, 1, f.w, 1, glass)

    def top(f):
        fill("char", 1)(f)
        f.set(1, 1, glass)
    b = p.box((x, y, z), (x + 3, y + 3, z + 3), Paint(side), up=Paint(top), only=("up", "north", "south", "east", "west"))
    b.clean = True


def disc(p, r, y, paint, n):
    b = p.box((15 - r, y - 1, 15 - r), (17 + r, y, 17 + r), None, up=round_cap(paint, r + .4, n), solid=False)
    b.facet, b.clean = "lrtb", True


def land_mine():
    m = Model("land-mine", (1, 1), "lit", res=32, contact=0, pose={"work": 0})
    for code, top in ((0, 3), (1, 2)):
        b = m.part("body@%d" % code, shapes=[code])
        if code:
            cone(b, C, 13, R - .5, .6, top - .1, earth, n=N)
        else:
            cone(b, C, R + .9, R - .1, .1, top - .1, pan, n=N)
            for q in b.boxes:
                q.clean = True
        disc(b, R, top, lid(code), N)
        lamp(b, top, code)
        if not code:
            b.box((9, top, 16), (23, top + 5, 17), Paint(bail), only=("up", "north", "south"), solid=False,
                  up=Paint(lambda f: (fill("steel", .8)(f), f.rect(4, 0, 6, 1, T("rubber", 2))) and None)).clean = True
        p = m.part("plate@%d" % code, shapes=[code], anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=1))
        cone(p, C, P + .3, P, top, top + 1, fill("drab", -1), n=8)
        disc(p, P, top + 1, Paint(plate), 8)
    return m


def models():
    return [land_mine()]
