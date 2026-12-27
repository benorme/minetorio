"""The defensive wall: one poured concrete section, a plain stem on a splayed
foot. The same section runs through every shape, so any plan is one pour."""
from rig import *


def models():
    m = Plant("stone-wall", (1, 1), "middle", "wall")

    def pour(f):
        """Marks of the shutter: tie holes on a wide grid, one soft lift line, damp and drips."""
        concrete(0).fn(f)
        W = f.w
        for x in range(W):
            if hash_(x // 5, 3) % 3:
                f.step(x, f.h - 17, -2)
            f.step(x, 1, -1) if hash_(x, 8) % 4 else None
        for x in range(W):
            if W == 16 and x == 7:
                for y in (8, 25):
                    f.step(x, y, -5), f.step(x, y + 1, 1), f.step(x, y + 2, -1), f.step(x, y + 3, -1)
    top = concrete(1) + Paint(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if hash_(x // 5, y // 5, 6) % 9 == 0])
    stem = Paint(pour)
    p = m.part("hub")
    p.box((8, 4, 8), (24, 40, 24), stem, up=top)
    p.box((6, 2, 6), (26, 5, 26), concrete(0)), p.box((4, 0, 4), (28, 2, 28), concrete(-1))

    def arm(p, side):
        r = lambda a, b, y0, y1: {"north": ((a, y0, 0), (b, y1, a)), "south": ((a, y0, b), (b, y1, 32)), "west": ((0, y0, a), (a, y1, b)), "east": ((b, y0, a), (32, y1, b))}[side]      # noqa: E731
        p.box(*r(8, 24, 4, 40), stem, up=top)
        p.box(*r(6, 26, 2, 5), concrete(0)), p.box(*r(4, 28, 0, 2), concrete(-1))
    m.connect(None, arm)
    return [m]
