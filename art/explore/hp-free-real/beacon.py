"""Beacon: a modern surveillance radar. A sealed equipment shelter, a stainless
pedestal, and a turning reflector on a tubular back frame."""
from kit import anim
from kit.paint import Paint
from painters import (T, bars, brushed, flat, grating, lamp, lattice, louvre, mesh, panel, px, rotor, seam, stiff, text, tone, warning)
from parts import climb, drum, machine, pipe, rail


def beacon():
    m = machine("beacon", pose={"work": .3})
    b = m.part("body")
    sh, dark, st = flat("radome"), flat("charcoal"), brushed()
    b.box((0, 0, 0), (96, 2, 96), flat("concrete", 1), up=flat("concrete", 1) + seam(xs=(48,), ys=(48,), d=-.8))
    b.box((8, 2, 16), (88, 7, 80), flat("charcoal", -1))
    side = sh + seam(xs=(26, 53), d=-1.3)
    b.box((5, 7, 13), (91, 40, 83), sh, south=side + panel(8, 4, 13, 28, 0, "r") + louvre(32, 14, 16, 12) + text("RDR", 60, 6, "ink", 1) + lamp(60, 16, "go") + lamp(63, 16, "go") + lamp(66, 16, "led") + lamp(69, 16, "go") + px(60, 15, "ink", 0, 14, 1),
          east=side + louvre(6, 12, 15, 14) + louvre(32, 12, 15, 14) + warning(60, 8), west=side + louvre(6, 12, 15, 14), north=side)
    b.box((3, 40, 11), (93, 43, 85), flat("radome", 1), up=flat("radome", .6) + seam(xs=(45,), ys=(37,), d=-1))
    b.box((11, 2, 83), (28, 6, 92), dark, up=grating("stainless", -1))
    # pedestal
    b.box((30, 43, 32), (66, 46, 64), dark)
    drum(b, (48, 46, 48), 13, 8, flat("radome", -.6), sides=16, cap=flat("radome"))
    drum(b, (48, 54, 48), 10, 12, st, sides=16, gloss=1.2)
    drum(b, (48, 66, 48), 13, 3, flat("charcoal", .6), sides=16, cap=flat("charcoal"))
    for x, z in ((8, 60), (70, 60)):                                                                   # condensers
        b.box((x, 43, z), (x + 18, 53, z + 18), flat("charcoal", .6), side=flat("charcoal", .6) + louvre(1, 2, 16, 6), up=flat("charcoal", .6) + px(1, 1, "ink", 0, 16, 16))
        f = m.part("fan%d" % x, anim=anim("spin", (x + 9, 0, z + 9), (0, 1, 0), "work", scale=90, rate=4))
        f.box((x + 2, 54, z + 2), (x + 16, 55, z + 16), rotor("stainless", -1, 5), only=("up",))
    b.box((10, 43, 18), (34, 50, 30), flat("radome", -.6), up=flat("radome", -.4) + seam(xs=(12,)))
    b.box((82, 43, 18), (84, 92, 20), st)
    b.box((83, 92, 19), (84, 112, 20), flat("charcoal")).nochip = True
    pipe(b, [(66, 44, 38), (76, 44, 38), (76, 44, 14)], "stainless", 1, -.8)
    # the scanner
    s = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=360))
    s.box((40, 69, 42), (56, 78, 54), flat("radome"), side=flat("radome") + seam(ys=(5,), d=-1))
    face = lambda w: Paint(lambda f: [f.set(x, y, T("orange", .2) if y < 5 else T("radome", .8 if y % 4 else -.6)) for y in range(f.h) for x in range(f.w)] and None)      # noqa: E731
    back = flat("radome", -1.6) + stiff((5, 13), 2) + seam(ys=(16, 32), d=1)
    for k, (deg, dz) in enumerate(((-36, 11), (-18, 3), (0, 0), (18, 3), (36, 11))):
        cx = (15, 30, 48, 66, 81)[k]
        s.box((cx - 9, 72, 58 - dz), (cx + 9, 112, 60 - dz), back, north=face(18), up=flat("orange", .4), rot=("y", deg, (cx, 0, 59 - dz)) if deg else None)
    s.box((30, 90, 60), (66, 93, 63), flat("stainless", -.8)), s.box((46, 78, 52), (50, 104, 58), flat("stainless", -.8))
    s.box((46, 78, 26), (50, 81, 44), flat("stainless", -.4)), s.box((43, 78, 20), (53, 92, 27), flat("charcoal", .8), south=flat("ink", 1), north=flat("charcoal", 1))
    s.box((47, 112, 58), (49, 116, 60), flat("red"), glow=True)
    return m


def models():
    return [beacon()]
