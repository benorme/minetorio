"""Conveyors: a quarry belt conveyor on channel stringers. Shape 0 straight,
1 fed from the west, 2 fed from the east."""
from .common import FL, Model, belt_surface

LO, HI, TOP = 6, 26, 10


def conveyor(name, late):
    m = Model(name, (1, 1), "belt")
    belt_surface(m, TOP, LO, HI)
    y0, y1 = (0, 14) if late else (4, 12)
    p = m.part("rails", shapes=[0])
    for x in (2, 26):
        p.box((x, y0, 0), (x + 4, y1, 32), "rail", only=FL)
        if not late:
            p.box((x, 0, 12), (x + 4, 4, 20), "foot", only=FL[:4])
    p.box((LO, 2, 0), (HI, TOP - 2, 32), "underbelt", only=("north", "south"))

    def bend(m, code):
        p = m.part("rails")

        def f(x0, x1):
            return (x0, x1) if code == 1 else (32 - x1, 32 - x0)

        def bx(x0, z0, x1, z1, name="rail_bend", ya=y0, yb=y1):
            a, b = f(x0, x1)
            p.box((a, ya, z0), (b, yb, z1), name)
        bx(0, 26, 26, 30)               # outer run along the south
        bx(26, 0, 30, 26)               # outer run along the far side
        bx(18, 18, 26, 26)              # gusset that rounds the corner
        bx(0, 0, 6, 6)                  # hub post
        if not late:
            bx(26, 10, 30, 18, "foot", 0, 4)
            bx(10, 26, 18, 30, "foot", 0, 4)
        a, b = f(6, 26)
        p.box((a, 2, 0), (b, TOP - 2, 2), "underbelt", only=("north",))
        a, b = f(0, 2)
        p.box((a, 2, 6), (b, TOP - 2, 26), "underbelt", only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [conveyor("transport-belt", False), conveyor("express-transport-belt", True)]
