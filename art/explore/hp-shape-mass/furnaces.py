"""Furnaces: a shaft kiln on a stone hearth, then an electric arc furnace.
One huge round vessel each, one glowing mouth to the south."""
from kit import Model, anim
from kit.paint import Paint, emit
from painters import (T, bars, concrete, cyl, firebrick, flat, grille, hazard, panel, px, seam, shift, stonework, studs, weld)


def fire(f):
    """The view into a lit furnace: dark crown, banked bright bed."""
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            q = y / (f.h - 1) - (abs(x - c) / c) ** 2 * .35 + ((x * 7 + y * 3) % 5 - 2) * .03
            if q > .28:
                k = 0 if q < .42 else 1 if q < .55 else 2 if q < .67 else 0
                f.set(x, y, ("ember", 1, 1) if q < .4 else ("ember", 2, 1) if q < .52 else ("fire", min(3, int((q - .52) * 9)), 1))


def soot(f):
    """Smoke staining that climbs from the mouth."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            k = (y / f.h) * 1.3 - abs(x - c) / f.w * 1.6
            if k > .1:
                f.step(x, y, -1 if k < .5 else -2)


def stone():
    m = Model("stone-furnace", (2, 2), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    S = stonework()
    top = flat("stone", 1)
    b.box((2, 0, 2), (62, 28, 50), S, up=top, south=firebrick(-2) + Paint(lambda f: _in(f, 18, 6, 24, 20)))
    b.box((2, 0, 50), (20, 28, 62), S, up=top, east=firebrick(-1))
    b.box((44, 0, 50), (62, 28, 62), S, up=top, west=firebrick(-1))
    b.box((20, 21, 50), (44, 28, 62), S, up=top, down=firebrick(-1), south=S + Paint(soot))      # lintel
    b.box((20, 0, 50), (44, 3, 64), flat("stone", 1))                               # hearth stone
    for x in (20, 40):
        b.box((x, 17, 50), (x + 4, 21, 62), firebrick())
    ox = flat("oxide")
    cyl(b, (32, 28, 30), 24, 25, ox + studs(3, 6, 2, 2), cap=flat("oxide", -1))   # iron-cased shaft
    cyl(b, (32, 36, 30), 25, 4, flat("cast", 1))                                    # one deep hoop
    cyl(b, (32, 53, 30), 19, 6, ox, cap=ox)
    stack = ox + Paint(lambda f: [f.step(x, y, -2 if y < 9 else -1) for y in range(min(f.h, 18)) for x in range(f.w)] and None)
    cyl(b, (32, 59, 30), 9, 25, stack)
    lip = flat("cast") + Paint(lambda f: [f.set(x, y, ("ember", 2 if (x - 9.5) ** 2 + (y - 9.5) ** 2 < 9 else 1 if (x - 9.5) ** 2 + (y - 9.5) ** 2 < 26 else 0, 1)) for x in range(20) for y in range(20) if (x - 9.5) ** 2 + (y - 9.5) ** 2 < 42] and None)
    cyl(b, (32, 84, 30), 10, 4, flat("cast"), cap=lip)
    b.box((52, 28, 18), (63, 45, 42), flat("cast", 1), up=flat("cast", -2) + px(0, 0, "cast", 2, 99, 2) + px(0, -2, "cast", 2, 99, 2) + px(-2, 0, "cast", 2, 2, 99), east=flat("cast", 1) + studs(2, 6, 2, 2))    # charging hopper
    return m


def _in(f, x, y, w, h):
    from kit.paint import Face
    g = Face(w, h, pal=f.pal)
    fire(g)
    for j, r in enumerate(g.px):
        for i, t in enumerate(r):
            if t:
                f.set(x + i, y + j, t)


def electric():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    ox, dark = flat("oxide"), flat("charcoal")
    b.box((1, 0, 1), (95, 5, 95), concrete(), up=concrete() + hazard(30, -5, 36, 5))
    for x in (9, 73):                                                               # rocker beams that carry the shell
        b.box((x, 5, 32), (x + 14, 20, 84), dark)
    vessel = ox + weld(h=(9,))
    cyl(b, (48, 7, 57), 35, 31, vessel, cap=flat("oxide", -1))                      # the shell
    cyl(b, (48, 28, 57), 37, 6, dark)                                               # one trunnion ring
    cyl(b, (48, 38, 57), 29, 11, ox, cap=ox)                                        # roof
    hot = firebrick() + Paint(lambda f: [f.set(x, y, ("ember", 2 if q < 34 else 1 if q < 62 else 0, 1)) for y in range(f.h) for x in range(f.w)
                                         for q in [min((x + 34.5 - a) ** 2 + (y + 43.5 - c) ** 2 for a, c in RODS)] if q < 80] and None)
    cyl(b, (48, 49, 57), 14, 2, flat("firebrick", -1), cap=hot)
    b.box((34, 13, 88), (62, 33, 94), dark, south=dark + Paint(lambda f: _in(f, 4, 4, 20, 13)) + shift(3, 3, 22, 1, -2) + px(0, -3, "steel", 0, 99, 3))   # hearth door
    b.box((34, 5, 3), (62, 92, 19), ox, up=ox, south=ox + weld(h=(30,)), east=ox + weld(h=(30,)))    # one mast
    vault = ox + weld(v=(14,))
    b.box((66, 5, 2), (94, 46, 27), vault, south=vault + bars(3, 4, 4, 4, 10), up=ox + bars(3, 4, -5, 4, 10), east=ox + grille(4, 8, 17, 21))   # transformer vault
    with b.rotated("z", 38, (74, 46, 10)):                                          # one bundle of power cable
        b.box((70, 44, 7), (78, 68, 15), flat("rubber", 1))
    g = m.part("gantry", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, wave="tri"))
    beam = ox + weld(v=(20,))
    g.box((35, 73, 19), (61, 84, 74), ox, east=beam, west=beam, up=ox + px(6, 0, "copper", 0, 4, 99) + shift(10, 0, 1, 99, -2) + px(16, 0, "copper", 0, 4, 99) + shift(20, 0, 1, 99, -2))    # one arm, copper bus on its back
    for x, z in RODS:
        rod = flat("graphite", 1) + Paint(lambda f: [f.set(x, f.h - 1 - y, ("fire", 1 - y, 1) if y < 2 else ("ember", 2 if y < 4 else 1, 1)) for y in range(6) for x in range(f.w)] and None)
        cyl(g, (x, 49, z), 5, 24, rod)
        cyl(g, (x, 84, z), 5, 7, flat("graphite", 1))
        g.box((x - 7, 68, z - 7), (x + 7, 73, z + 7), flat("charcoal", 1))
    return m


RODS = ((40, 47), (56, 47), (48, 64))


def models():
    return [stone(), electric()]
