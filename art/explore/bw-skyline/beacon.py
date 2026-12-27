"""Beacon: a resonant transformer. A copper coil on a round drum lifts a great
smooth terminal ring; the ring and its glow are the same from every side. Four
module lockers fill the corners, so a row of beacons makes an unbroken line."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, brushed, chequer, door, fill, h01, hseam, light, louvre, shade, slots, text, vseam
from shapes import beam, lamp, ring, round_cap, turned, vcyl

C = (48, 48)


def torus(R, r, y, k=6, start=-90):
    """Profile of a tube of radius r bent round at R, once round from below."""
    return [(R + r * math.cos(math.radians(start + 360 * i / k)), y + r * math.sin(math.radians(start + 360 * i / k))) for i in range(k + 1)]


def terminal(f):
    """Spun aluminium: plain bright skin outside, cold discharge on the inner lower flank."""
    brushed(.3, "h")(f)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    gr = fill("graphite", 1)
    b.box((0, 0, 0), (96, 4, 96), fill("graphite", -.4)), b.box((1, 4, 1), (95, 7, 95), gr, up=gr + vseam(31, 62) + hseam(31, 62))
    # corner lockers: the modules, lit, on the two outward faces of each
    for x in (3, 73):
        for z in (3, 73):
            k = fill("radome", .1)
            s = k + hseam(3) + box(3, 6, 14, 15, "graphite", 0) + Paint(lambda f: [f.rect(4, y, 12, 3, T("graphite", 2)) or f.rect(5, y + 1, 7, 1, ("cold", 5, 1)) or f.set(14, y + 1, ("go", 0, 1)) for y in (7, 11, 15)] and None)
            b.box((x, 7, z), (x + 20, 34, z + 20), k, south=s if z > 40 else k + louvre(4, 8, 12, 12), north=s if z < 40 else k + louvre(4, 8, 12, 12), east=s if x > 40 else k, west=s if x < 40 else k,
                  up=fill("radome", .4) + box(3, 3, 14, 14, "graphite", 1) + slots_in(4, 4, 12, 12))
    # drum, coil, collar
    turned(b, (48, 7, 48), [(30, 0), (30, 9), (22, 15)], fill("radome", -.2) + hseam(9) + bolts(y=8, pitch=7), 16)
    vcyl(b, C, 20, 22, 25, light(0, 0, 999, 99, "cold", 5), None)
    vcyl(b, C, 17, 25, 72, fill("copper", .3) + slots((.9, 0, -1.7)) + Paint(lambda f: [f.rect(x, 0, 2, f.h, T("graphite", 1)) for x in range(6, f.w, 16)] and None), None, n=8)
    ring(b, C, 21, 17, 25, gr, 16)
    # lower grading ring on four stand-offs
    turned(b, (48, 0, 48), torus(29, 4, 44, 4, -135), brushed(-.2, "h"), 16, core=False)
    for a, c in (((62, 44, 48), (76, 45, 48)), ((34, 44, 48), (20, 45, 48)), ((48, 44, 62), (48, 45, 76)), ((48, 44, 34), (48, 45, 20))):
        beam(b, a, c, 2, fill("graphite", 1.6))
    # terminal ring: the top of the machine and its sign from above
    turned(b, (48, 0, 48), torus(33, 11, 84, 6, -120), brushed(.2, "h"), 16, core=False)
    turned(b, (48, 71, 48), [(17, 0), (24, 5)], fill("graphite", 1.4), 16)
    ring(b, C, 24, 0, 81, Paint(glow), 16, down=fill("graphite", 1))
    vcyl(b, C, 10, 80, 86, gr + slots((.6, -1)), gr + bolts(y=2, pitch=4), n=16)
    # tuning slug: rises and falls through the middle of the coil
    s = m.part("slug", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=12, rate=1, wave="tri"))
    vcyl(s, C, 5, 78, 92, brushed(.4), fill("copper", 1), n=8)
    return m


def glow(f):
    """The dish under the ring: dark, with cold light standing round its edge."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, ("cold", 5 if 19 < r < 21.5 else 3, 1) if 17.5 < r < 22.5 else T("graphite", .6 + (.8 if int(r) % 4 == 0 else 0)))


def slots_in(x, y, w, h):
    return Paint(lambda f: [add(f, i, j, .6 if j % 3 else -1.2) for j in range(y, y + h) for i in range(x, x + w)] and None)


def models():
    return [beacon()]
