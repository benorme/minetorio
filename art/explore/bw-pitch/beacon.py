"""Beacon: a high-voltage insulator stack with grading rings. No front: the
same from every side, with a bus bar out to the middle of all four edges, so a
row of them joins into one line."""
import math
from kit import Model
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, chequer, fill, hseam, light, louvre, pool, porcelain, ribs, shade, slots, vseam)
from shapes import beam, cone, lamp, ring, ring_cap, vcyl


def ring_line(r1, r0, m, d, lit=False):
    """A painted circle round the middle of the face."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = max(abs(x + .5 - f.w / 2) * c + abs(y + .5 - f.h / 2) * s for c, s in ((1, 0), (.924, .383), (.707, .707), (.383, .924), (0, 1)))
                if r0 <= q <= r1:
                    f.set(x, y, (m, d, 1) if lit else T(m, d))
    return Paint(fn)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0)
    b = m.part("body")
    g = lambda d=1: fill("graphite", d)                          # noqa: E731
    C = (48, 48)
    b.box((0, 0, 0), (96, 6, 96), g(1.4) + shade(0, -2, 96, 2, -1.4), up=g(1) + hseam(24, 71) + vseam(24, 71) + pool(48, 48, 60, .95))
    # bus bars along both centre lines, edge to edge
    cu = fill("copper", -.3)
    b.box((44, 6, 0), (52, 9, 96), cu, up=cu + shade(2, 0, 1, 96, 1) + shade(6, 0, 1, 96, -1.4) + bolts(x=4, pitch=8))
    b.box((0, 6, 44), (96, 9, 52), cu, up=cu + shade(0, 2, 96, 1, 1) + shade(0, 6, 96, 1, -1.4) + bolts(y=4, pitch=8))
    # equipment drum with a module bay on each diagonal
    vcyl(b, C, 30, 6, 12, g(1.6))
    vcyl(b, C, 27, 12, 28, fill("mauve", .2) + vseam(27, 81, 135, 189) + hseam(12) + ribs(27, 2, .5, start=12))
    cone(b, C, 28, 13, 28, 36, fill("mauve", .5) + bolts(y=1, pitch=6), 16)
    for x, z in ((14, 14), (66, 14), (14, 66), (66, 66)):
        s = g(1.8) + louvre(2, 8, 12, 9) + light(3, 4, 6, 1, "corona", 2) + bars(1, 11, 3, 2, 3)
        b.box((x, 6, z), (x + 16, 26, z + 16), s, up=fill("mauve", .4) + box(3, 3, 10, 10, "graphite", 1) + light(5, 6, 6, 1, "corona", 2) + light(5, 9, 6, 1, "corona", 2))
    # the stack: brown porcelain sheds
    sheds = porcelain()
    for y in (36, 62, 88):
        vcyl(b, C, 7, y, y + 22, Paint(lambda f: [f.set(x, j, T("porcelain", (1.4, .4, -1.6)[j % 3])) for j in range(f.h) for x in range(f.w)] and None), n=8)
        vcyl(b, C, 9, y + 21, y + 26, brushed(-.4, "h"), fill("stainless", -.2), n=8, rim=False, down=("stainless", -2))
    # raking porcelain stays from the deck to the first collar
    stay = Paint(lambda f: [f.set(x, j, T("porcelain", (1.2, .2, -1.6)[j % 3])) for j in range(f.h) for x in range(f.w)] and None)
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(b, (48 + 25 * sx, 26, 48 + 25 * sz), (48 + 7 * sx, 60, 48 + 7 * sz), 4, stay)
    # grading rings: spun alloy tube, painted above, corona in the hollow of each
    rim = fill("stainless", -1.4) + shade(0, 0, 400, 1, 1.4) + shade(0, 3, 400, 1, -1)
    for R, r, y in ((45, 37, 56), (30, 24, 86)):
        top = fill("mauve", .5) + ring_line(R, R - 1.5, "stainless", -.6) + ring_line(r + 1.5, r - 1, "corona", 1, True) + pool(R, R, R + 2, 1.3)
        ring(b, C, R, r, y, y + 4, rim, top, inner=light(0, 0, 60, 4, "corona", 1), down=fill("mauve", -1.2))
        for a in (0, 90, 180, 270) if R == 45 else (45, 135, 225, 315):
            s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
            beam(b, (48 + 7 * s, y + 2, 48 + 7 * c), (48 + (r + 2) * s, y + 2, 48 + (r + 2) * c), 3, brushed(-1.2))
    # crown: a dished corona shield, the discharge glowing under its lip
    cone(b, C, 17, 9, 112, 117, fill("mauve", .6), 16)
    b.box((31, 111, 31), (65, 112, 65), None, down=ring_cap(Paint(lambda f: f.rect(0, 0, f.w, f.h, ("corona", 2, 1))), 17, 7), solid=False)
    vcyl(b, C, 9, 114, 119, g(1.8) + bolts(y=2, pitch=4), g(2) + light(6, 6, 6, 6, "corona", 3), n=8, rim=False)
    return m


def models():
    return [beacon()]
