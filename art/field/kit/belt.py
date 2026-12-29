"""Scrolling belt surfaces. The direction supplies the look as a function
`texel(lat, s)`: `lat` is the position across the belt from its left edge, 0 to
`width` (px, .5 at a texel's centre), and `s` the distance along it, 0 to `res`,
increasing in the direction of travel. It must repeat every `res`. The kit
scrolls it into 16 frames for the straight and both curves.

    belt.strips(m, texel, lo=1, hi=15)
    belt.surface(m, y=4, lo=1, hi=15)
"""
import math
from .paint import solid


def strips(m, texel, lo=1, hi=15, curves=("west", "east"), under=0):
    """`under`: how much further a curve is drawn on both sides, under the rails: its edge is made of whole texels, theirs is not."""
    R = m.res

    def draw(curve):
        def frame(f, k):
            off = k * R / 16
            for z in range(R):
                for x in range(R):
                    if curve:
                        a, b = (x if curve == "west" else R - 1 - x) + .5, z + .5
                        r = math.hypot(a, b)
                        if not lo - under <= r < hi + under:
                            continue
                        # Both leave at z=0. The bend's centre is on the left hand
                        # of a belt from the west, the right hand of one from the east.
                        lat = r - lo if curve == "west" else hi - r
                        s = math.atan2(a, b) / (math.pi / 2) * R
                    else:
                        if not lo <= x < hi:
                            continue
                        lat, s = x + .5 - lo, R - .5 - z
                    f.set(x, z, texel(lat, (s - off) % R))
        return frame
    m.strip("straight", draw(None))
    for c in curves:
        m.strip("curve_" + c[0], draw(c))


def surface(m, y=4, lo=1, hi=15, curves=("west", "east")):
    """The parts that show the strips. Shape 0 straight, 1 fed from the west,
    2 fed from the east. Sets `attach.item_y`."""
    R = m.res
    m.attach["item_y"] = y
    m.part("surface", strip="straight", shapes=[0] if curves else None).box((lo, y - 1, 0), (hi, y, R), None, up=solid(None))
    for c in curves:
        m.part("surface_" + c[0], strip="curve_" + c[0], shapes=[1 if c == "west" else 2]).box((0, y - 1, 0), (R, y, R), None, up=solid(None))

