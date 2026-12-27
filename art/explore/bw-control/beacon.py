"""Beacon: a high-voltage field column. A brown glazed insulator stack stands on
a sealed module house and carries two grading rings, with a tuning ring that
rides up and down between them. The same from all four sides."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, box, brushed, fill, h01, hseam, light, porcelain, recess, shade, slots, vseam)
from shapes import FACES, lamp, vcyl
from forms import cone, flat_ring, torus

C = (48, 48)


def bays(f):
    """Four identical faces: a door of eight module slots, lit where one is fitted."""
    fill("radome", 0)(f)
    for x0 in range(0, f.w, 60):
        recess(x0 + 3, 3, 24, 20, "graphite")(f)
        for r in range(2):
            for c in range(4):
                x, y = x0 + 5 + 5 * c, 5 + 9 * r
                f.rect(x, y, 4, 7, T("graphite", 2)), f.rect(x + 1, y + 1, 2, 3, ("cold", 5, 1)), f.set(x + 1, y + 5, ("go", 0, 1))
        for k in range(5):
            f.rect(x0 + 34, 6 + 3 * k, 22, 1, T("radome", -2)), f.rect(x0 + 34, 7 + 3 * k, 22, 1, T("radome", .7))


def sheds(p, r, y0, y1):
    """An insulator: a glazed post whose skirts are painted, two texels each."""
    vcyl(p, C, r, y0, y1, Paint(lambda f: [f.set(x, y, T("porcelain", (1.5, .3, -1.6)[y % 3] + (.9 if x % 32 in (13, 14) else 0))) for y in range(f.h) for x in range(f.w)] and None), n=8)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((1, 0, 1), (95, 2, 95), fill("concrete", 0))
    b.box((3, 2, 3), (93, 4, 93), fill("concrete", .4), up=fill("alu", 0) + vseam(29, 60) + hseam(29, 60))
    st = lambda d=0: fill("stainless", d)                         # noqa: E731
    # module house, eight-sided, with a sloping roof and a lit seam under it
    vcyl(b, C, 36, 4, 8, fill("graphite", 0), n=8)
    vcyl(b, C, 36, 8, 34, Paint(bays), n=8)
    vcyl(b, C, 36, 34, 36, Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), n=8)
    cone(b, C, 37, 17, 36, 45, fill("radome", .2) + vseam(*range(16, 260, 32)), 8)
    vcyl(b, C, 17, 45, 49, fill("graphite", 1), fill("graphite", 1) + shade(0, 0, 40, 40, 0), n=8)
    # the stack: three insulators and their bright flanges
    for y0, y1 in ((49, 66), (70, 90), (94, 110)):
        sheds(b, 10, y0, y1)
    # corner posts carry the lower ring
    for x in (15, 75):
        for z in (15, 75):
            b.box((x, 4, z), (x + 6, 9, z + 6), st(-.8))
            b.box((x + 1, 9, z + 1), (x + 5, 58, z + 5), porcelain(), only=FACES[1:])
    torus(b, C, 58, 45, 9, 9, st(.2), st(.9), st(-.9), bev=3)
    for lo, hi in (((44, 66, 7), (52, 70, 89)), ((7, 66, 44), (89, 70, 52))):               # spokes, through the first flange
        b.box(lo, hi, st(-.8), up=st(.2))
    vcyl(b, C, 12, 66, 71, st(-.2), st(.4), n=8, rim=False)
    vcyl(b, C, 12, 90, 94, st(-.2), st(.4), n=8, rim=False, down=("graphite", 1))
    # upper ring and the domed cap inside it, with a cold discharge line between
    torus(b, C, 108, 29, 8, 9, st(.3), st(1), st(-.8), bev=3)
    flat_ring(b, C, 21, 14, 112, up=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), down=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))))
    cone(b, C, 15, 7, 112, 119, fill("radome", .4), 8, core=False)
    vcyl(b, C, 7, 118, 122, fill("graphite", 1), fill("radome", .6), n=8, rim=False)
    lamp(b, (47, 122, 47), (49, 126, 49), "red", 0)
    # tuning ring
    t = m.part("tuner", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=13, wave="tri"))
    vcyl(t, C, 17, 72, 76, Paint(lambda f: [f.set(x, y, ("cold", 6 if y else 5, 1) if 0 < y < f.h - 1 else T("stainless", .5)) for y in range(f.h) for x in range(f.w)] and None), n=8)
    flat_ring(t, C, 17, 11, 76, up=st(.6), n=8), flat_ring(t, C, 17, 11, 72, down=st(-.8), n=8)
    return m


def models():
    return [beacon()]
