"""Storage: a steel stillage, the ribbed box that forklifts stack. Mill steel, no paint."""
from rig import *


def models():
    m = Plant("steel-chest", (1, 1), "middle")
    b = m.part("body")
    st, dk = flat("steel", -1), flat("charcoal", 1)
    for x in (3, 13, 23):
        b.box((x, 0, 3), (x + 6, 4, 29), dk, only=("north", "south", "east", "west"))                # skids, fork pockets between
    b.box((2, 4, 2), (30, 6, 30), dk)
    side = st + rib_v(6, 13, 20) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h - 4, f.h) for x in range(f.w)])
    front = side + nameplate(None, 9, 8, 5) + px(None, 0, "steel", 2, 4, 4) + px(None, 2, "charcoal", -3, 2, 1) + bars(3, "ink", x=2, y=-3, w=1, h=5, gap=1)
    b.box((3, 6, 3), (29, 25, 29), st, side=side, south=front)
    for x in (2, 27):
        for z in (2, 27):
            b.box((x, 6, z), (x + 3, 30, z + 3), dk, up=flat("charcoal", -3))                      # corner posts, stacking cups
    b.box((2, 25, 2), (30, 28, 30), dk, up=st + panel(2, 2, 24, 24, False) + bars(3, "ink", x=6, y=6, w=2, h=8) + seam_h(None, d=-1))
    b.box((14, 22, 29), (18, 27, 30), flat("steel", 1), south=flat("steel", 1) + px(1, 2, "charcoal", -3, 2, 2))
    return [m]
