"""The supporting set in the same heavy language: pole, substation, chest,
pipe, tank, beacon."""
from kit import Model, anim
from kit.paint import Paint
from chemical import flange, port
from painters import T, bars, concrete, cyl, fins, flat, grille, hazard, lamp, panel, px, seam, shift, weld


def pole():
    m = Model("small-electric-pole", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    b.box((9, 0, 9), (23, 6, 23), concrete())
    b.box((13, 6, 13), (19, 98, 19), flat("timber"))
    b.box((2, 84, 14), (30, 90, 18), flat("timber", 1))
    for x in (3, 23):
        b.box((x, 90, 13), (x + 6, 99, 19), flat("porcelain"), side=flat("porcelain") + fins("porcelain", 3, False), up=flat("copper", 1))
    return m


def substation():
    m = Model("substation", (2, 2), "none", res=32, contact=0)
    b = m.part("body")
    k = flat("kiosk")
    b.box((1, 0, 1), (63, 6, 63), concrete())
    b.box((13, 6, 12), (51, 46, 52), k, south=k + panel(6, 8, 26, 26), up=k + weld(v=(18,)))      # one tank
    for x in (4, 51):
        b.box((x, 12, 15), (x + 9, 40, 49), k, side=fins("kiosk", 5), up=fins("kiosk", 5, False))     # one radiator bank a side
    p = flat("porcelain") + fins("porcelain", 4, False)
    for x in (18, 32, 46):
        cyl(b, (x, 46, 24), 5, 24, p, cap=flat("copper"))
    b.box((14, 46, 38), (50, 58, 50), k)                                            # conservator
    b.box((26, 18, 52), (38, 32, 57), flat("kiosk", 1), south=flat("kiosk", 1) + lamp(8, 3, "go", 0, 2, 1))
    return m


def chest():
    m = Model("steel-chest", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    s = flat("steel", -1)
    for x in (3, 23):
        b.box((x, 0, 4), (x + 6, 4, 28), flat("charcoal", -1))
    b.box((3, 4, 3), (29, 23, 29), s, side=s + weld(v=(8, 16)))
    b.box((2, 23, 2), (30, 28, 30), s, up=s + bars(3, 5, -5, 3, 8, 3, "ink", 0))
    b.box((12, 17, 29), (20, 25, 31), flat("charcoal"))
    return m


def pipe():
    """A straight is one clean run on a saddle with a single bolted flange; a
    bend or a branch is one cast block with the pipe let into it."""
    m = Model("pipe", (1, 1), "pipe", res=32, contact=0)
    a, st = flat("alu"), flat("steel", -2)
    R = [(2, 0), (0, 2)]

    def run(p, z, s, e, ends=()):
        lo, hi = ((9, 5, s), (23, 19, e)) if z else ((s, 5, 9), (e, 19, 23))
        n = len(p.boxes)
        p.round(lo, hi, R, a, axis="z" if z else "x", only=(("east", "west") if z else ("north", "south")) + ("up",) + ends)
        for b in p.boxes[n:]:
            b.cyl = (2, (16, 12, 0), 7) if z else (0, (0, 12, 16), 7)

    def shape(m, c):
        p = m.part("run")
        if c in (5, 10):
            z = c == 5
            run(p, z, 0, 32, ("north", "south") if z else ("east", "west"))
            p.box((7, 0, 11), (25, 6, 21), concrete()) if z else p.box((11, 0, 7), (21, 6, 25), concrete())
            p.box((7, 3, 13), (25, 21, 19), st) if z else p.box((13, 3, 7), (19, 21, 25), st)
            return
        p.box((8, 0, 8), (24, 4, 24), concrete())
        p.box((6, 4, 6), (26, 21, 26), st, up=st + panel(4, 4, 12, 12, 1))
        for bit, z, s, e, side in ((1, True, 0, 6, "north"), (2, False, 26, 32, "east"), (4, True, 26, 32, "south"), (8, False, 0, 6, "west")):
            if c & bit:
                run(p, z, s, e, (side,))
    m.by_shape(range(16), shape)
    return m


def tank():
    m = Model("storage-tank", (3, 3), "none", res=32, contact=0)
    b = m.part("body")
    a = flat("alu")
    b.box((1, 0, 1), (95, 4, 95), concrete())
    cyl(b, (48, 4, 48), 44, 14, flat("charcoal"))
    cyl(b, (48, 18, 48), 44, 52, a + weld(h=(25,)), cap=flat("alu", -1))
    cyl(b, (48, 70, 48), 37, 5, a, cap=a + weld(v=(24, 49)))
    cyl(b, (56, 75, 56), 9, 6, flat("steel", -2))
    ports = (("z", (16, 12, 0), 20, (7, 3, 0), (25, 21, 3)), ("z", (80, 12, 76), 20, (71, 3, 93), (89, 21, 96)),
             ("x", (0, 12, 16), 20, (0, 3, 7), (3, 21, 25)), ("x", (76, 12, 80), 20, (93, 3, 71), (96, 21, 89)))
    for ax, c, n, lo, hi in ports:
        cyl(b, c, 6, n, a, axis=ax)
        b.box(lo, hi, flat("steel", -2), **({"north": Paint(flange), "south": Paint(flange)} if ax == "z" else {"east": Paint(flange), "west": Paint(flange)}))
    b.box((40, 22, 91), (56, 40, 94), flat("steel", -2), south=flat("steel", -2) + panel(3, 3, 10, 12, 1))     # one manway
    return m


def beacon():
    m = Model("beacon", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    r = flat("radome")
    b.box((6, 0, 6), (90, 4, 90), flat("graphite", -1))
    b.box((3, 4, 3), (93, 30, 93), r, south=r + seam(v=(30, 60)) + lamp(8, 10, "litglass", 2, 44, 2), east=r + seam(v=(30, 60)) + panel(38, 4, 14, 21))
    b.box((6, 30, 6), (90, 36, 90), r, up=r + seam(v=(42,), h=(42,)))
    cyl(b, (48, 36, 48), 20, 8, flat("graphite", 1))
    cyl(b, (48, 44, 48), 14, 28, flat("stainless"))
    s = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=360))
    s.box((36, 72, 36), (60, 80, 60), flat("graphite", 1))
    o = flat("orange")
    s.box((18, 80, 39), (78, 98, 57), r, south=r + px(0, 6, "graphite", 0, 99, 8))            # one open-array bar
    s.box((4, 80, 39), (18, 98, 57), o, south=o + px(0, 6, "graphite", 0, 99, 8))
    s.box((78, 80, 39), (92, 98, 57), o, south=o + px(0, 6, "graphite", 0, 99, 8))
    s.box((45, 98, 45), (51, 103, 51), flat("red"), glow=True)
    return m


def models():
    return [pole(), substation(), chest(), pipe(), tank(), beacon()]
