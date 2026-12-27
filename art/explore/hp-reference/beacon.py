"""Beacon: a broadcast relay station. An equipment shelter carrying a white
radome, with a ring of panel antennas on a short stainless mast."""
from rig import *


def models():
    m = Plant("beacon", (3, 3), "late", pose={"work": .3})
    b = m.part("body")
    rd, gr, ss = flat("radome"), flat("graphite"), stainless(0)
    slab(b, 1, 1, 95, 95, 3, joint=48)
    b.box((7, 3, 11), (89, 7, 85), flat("graphite", -3))
    led = Paint(lambda f: [f.set(x, 9 + 3 * k, (("go", 1, 1) if hash_(x, k) % 4 else ("amber", 1, 1)) if x % 3 == 0 and 34 <= x < 58 else None or f.get(x, 9 + 3 * k)) for x in range(f.w) for k in range(3)])
    s = rd + seam_v(28, 62, d=-2) + px(33, 7, "graphite", -2, 26, 11) + led + door(7, -1, 14, 31, 1, False) + louvre(66, 8, 12, 14)
    b.box((5, 7, 9), (91, 41, 87), rd, south=s, east=rd + seam_v(26, 52, d=-2) + mesh(30, 7, 19, 14, "graphite") + bars(3, "ink", x=6, y=6), north=rd + seam_v(28, 58, d=-2) + louvre(33, 8, 20, 14), west=rd + seam_v(26, 52, d=-2) + panel(30, 6, 18, 22))
    b.box((4, 41, 8), (92, 44, 88), ss, up=flat("radome", 0) + seam_v(30, 60, d=-1))
    # radome on a stainless ring
    band = flat("orange")
    drum(b, (36, 44, 48), 25, 6, flat("radome", 2), n=20, on={k: band for k in range(0, 20, 2)})
    c = (36, 62, 48)
    pan = flat("radome", 1) + Paint(lambda f: ([f.step(x, 0, -1) for x in range(f.w)], [f.step(0, y, -1) for y in range(f.h)]) and None)
    sphere(b, c, 27, pan, ((-28, 4), (4, 34), (34, 62)), 16)
    b.rounds.append(([c[0] - 24, 50, c[2] - 24], [c[0] + 24, 74, c[2] + 24], 1, 24))
    # mast with two tiers of panel antennas and a dish
    M = (74, 26)
    disc(b, (M[0], 44, M[1]), 8, 2, gr, n=12), drum(b, (M[0], 46, M[1]), 4, 70, ss, n=8, cap=gr)
    a = m.part("antennas", anim=anim("swing", (M[0], 0, M[1]), (0, 1, 0), "work", scale=90, wave="tri"))
    for y in (76, 98):
        disc(a, (M[0], y + 3, M[1]), 9, 2, gr, n=12), disc(a, (M[0], y + 12, M[1]), 9, 2, gr, n=12)
        for k in range(6):
            with a.rotated("y", 60 * k + (30 if y > 90 else 0), (M[0], y, M[1])):
                a.box((M[0] + 9, y, M[1] - 4), (M[0] + 12, y + 18, M[1] + 4), flat("radome", 2), east=flat("radome", 2) + px(None, 2, "orange", 0, 8, 3) + px(None, -2, "graphite", 1, 2, 1))
    drum(b, (M[0], 60, M[1] + 5), 9, 5, rd, "z", n=12, cap=flat("radome", 1) + px(None, None, "radome", -1, 4, 4))
    m.part("lamp").box((M[0] - 1, 116, M[1] - 1), (M[0] + 1, 120, M[1] + 1), flat("red"), glow=True, only=("up", "north", "south", "east", "west"))
    # roof plant: condensers, cable tray
    b.box((68, 44, 56), (88, 54, 82), gr, east=gr + mesh(3, 2, 20, 6, "graphite"), south=gr + mesh(3, 2, 14, 6, "graphite"), up=gr)
    for i, z in enumerate((57, 70)):
        f = m.part("fan%d" % i, anim=anim("spin", (78, 0, z + 6), (0, 1, 0), "work", scale=360, rate=2))
        f.box((72, 54, z), (84, 55, z + 12), rotor("stainless", -1), only=("up",), solid=False)
    pipe(b, [(66, 44, 46), (74, 44, 46), (74, 44, 34)], 3, flat("rubber", 1))
    b.box((10, 3, 87), (28, 6, 94), gr, up=grate("steel", -1))
    return [m]
