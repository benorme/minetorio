"""Things the arms are judged against, not part of the study: Heavy Plant's
belt at double scale, a crate to drop into, and an item."""
from kit import Model, belt
from painters import T, flat, grain, px
from kit.paint import Paint


def ctx_belt():
    m = Model("ctx-belt", (1, 1), "belt", res=32)
    belt.strips(m, lambda lat, s: T("rubber", 0 if (s + abs(lat - 10)) % 16 < 1.5 and 2 < lat < 18 else -1), 6, 26, curves=())
    belt.surface(m, 10, 6, 26, curves=())
    p = m.part("rails")
    roll = Paint(lambda f: [f.rect(4 + 8 * k, 4, 2, 2, T("steel", 0)) for k in range(4)])
    for x in (2, 26):
        p.box((x, 4, 0), (x + 4, 12, 32), grain("charcoal") + roll, up=grain("charcoal", 1), only=("up", "east", "west", "north", "south"))
        p.box((x + 1, 0, 14), (x + 3, 4, 18), flat("charcoal", -2), only=("east", "west", "north", "south"))
    p.box((6, 5, 0), (26, 9, 32), flat("rubber", -1), only=("north", "south"))
    return m


def ctx_crate():
    m = Model("ctx-crate", (1, 1), "none", res=32)
    p = m.part("body")
    p.box((3, 0, 3), (29, 17, 29), grain("galv", -1) + px(2, 0, "galv", -3, 1, 17) + px(-3, 0, "galv", -3, 1, 17), up=flat("graphite", -1))
    for a in ((3, 3, 5, 29), (27, 3, 29, 29), (5, 3, 27, 5), (5, 27, 27, 29)):
        p.box((a[0], 17, a[1]), (a[2], 19, a[3]), flat("galv"))
    return m


def ctx_item():
    m = Model("ctx-item", (1, 1), "none", res=32)
    m.part("item").box((12, 0, 12), (20, 8, 20), grain("steel", 1, 3, 4) + px(0, 3, "steel", -1, 8, 2), up=grain("steel", 2, 3) + px(3, 0, "steel", 0, 2, 8))
    return m


def models():
    return [ctx_belt(), ctx_crate(), ctx_item()]
