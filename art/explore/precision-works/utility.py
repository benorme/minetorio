"""Substation, storage tank, beacon."""
from kit import Model, anim
from kit.paint import Paint, bands, bolts, disc, emit, frame, rect, ribs, solid
from painters import (NOP, cladding, deck, door, grille, hline, label, lagged, matte, plate, plinth, px, sheet, shell, spoked, tag,
                      vline)
from parts import beam, octagon

SIDES = ("north", "south", "east", "west")


def substation():
    """A pad transformer: finned tank on a poured pad, conservator, three fanned bushings."""
    m = Model("substation", (2, 2), "none")
    p = m.part("body")
    pad = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("concrete", 2)), f.rect(0, 0, f.w, 1, ("concrete", 3)), f.rect(0, f.h - 1, f.w, 1, ("concrete", 1))))
    p.box((0, 0, 0), (32, 3, 32), solid("concrete", 2) + frame("concrete", 3, 1), side=pad)
    tk = sheet("pebble", seam=False) + hline(17, "orange", 1)
    p.box((6, 3, 6), (26, 26, 26), deck("pebble", 1, "pebble", 2), side=tk,
          south=tk + door(1, 2, 9, 14, "pebble", 0, "right") + door(10, 2, 9, 14, "pebble", 0, "left") + tag(3, 4) + plate(3, 9, 0, 0),
          north=tk + rect(None, 5, 8, 8, "graphite", 1))
    fin = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("pebble", 1)), f.rect(0, 0, f.w, 1, ("pebble", 2)), f.rect(0, f.h - 1, f.w, 1, ("pebble", 0))))
    for x in (1, 3, 5, 26, 28, 30):
        p.box((x, 6, 7), (x + 1, 24, 25), solid("pebble", 2), side=fin, north=solid("pebble", 0), south=solid("pebble", 1))
    for x in (1, 26):                                              # radiator headers
        p.box((x, 21, 15), (x + 5, 23, 17), solid("pebble", 0))
        p.box((x, 8, 15), (x + 5, 10, 17), solid("pebble", 0))
    for x in (9, 21):
        p.box((x, 26, 8), (x + 2, 28, 10), solid("pebble", 0))
    end = solid("pebble", 1) + disc(None, None, 4, "pebble", 0) + px(None, None, "litglass", 2)
    p.cyl((7, 31, 9), 3, 18, solid("pebble", 1), axis="x", side=lagged("pebble"), cap=end)      # conservator
    for i, x in enumerate((8, 14, 20)):
        r = {"rot": ("z", (10, 0, -10)[i], (x + 2, 26, 22))} if i != 1 else {}
        p.box((x, 26, 20), (x + 4, 32, 24), solid("porcelain", 1), side=ribs("porcelain", [1, 0], vertical=True), **r)
        p.box((x + 1, 32, 21), (x + 3, 43, 23), solid("copper", 1), side=ribs("porcelain", [1, 1, 0], vertical=True), **r)
    f = m.part("fan", anim=anim("spin", (16, 16, 0), (0, 0, 1), "work", scale=720))
    f.box((13, 13, 5), (19, 19, 6), solid("graphite", 0), north=spoked("steel", "graphite"), only=("north",))
    return m


def tank():
    """One fat upright drum of bolted panels on a poured pad: level gauge, caged ladder, four flanged ports."""
    m = Model("storage-tank", (3, 3), "none")
    p = m.part("body")
    pad = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("concrete", 2)), f.rect(0, 0, f.w, 1, ("concrete", 3))))
    p.box((1, 0, 1), (47, 2, 47), solid("concrete", 2) + frame("concrete", 3, 1), side=pad)
    wall = cladding("galv", 6, rings=(10, 21))
    gaugep = rect(3, 4, 4, 26, "graphite", 1) + rect(4, 5, 2, 24, "litglass", 0) + emit(rect(4, 15, 2, 14, "litglass", 2)) + emit(rect(4, 14, 2, 1, "status", 1))
    front = wall + gaugep + label(-3, 6, 7, 4, 1)
    octagon(p, (24, 24), 42, 2, 35, wall, solid("galv", 2))
    p.box((15, 2, 44), (33, 35, 45), NOP, south=front, only=("south",))                 # the front panel carries the gauge and label
    octagon(p, (24, 24), 34, 35, 37, matte("galv", 1), solid("galv", 1) + frame("galv", 2, 1))
    p.box((20, 37, 20), (28, 39, 28), solid("steel", 1) + frame("steel", 0, 1) + rect(None, None, 2, 2, "steel", 2), side=matte("steel", 0))   # hatch
    rung = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("yellow", 1)), [f.rect(1, j, f.w - 2, 1, ("graphite", 0)) for j in range(0, f.h, 3)], [f.rect(1, j + 1, f.w - 2, 2, ("galv", 0)) for j in range(0, f.h, 3)]))
    p.box((45, 2, 22), (46, 36, 26), solid("yellow", 1), east=rung)                     # ladder
    for y in (14, 22, 30):
        p.box((45, y, 21), (47, y + 1, 27), solid("yellow", 1), side=solid("yellow", 0))  # cage hoops
    p.box((44, 36, 21), (45, 40, 22), solid("yellow", 1))                               # handrail at the roof
    p.box((44, 36, 26), (45, 40, 27), solid("yellow", 1))
    p.box((44, 39, 22), (45, 40, 26), solid("yellow", 1))
    fl = solid("graphite", 2) + bolts("steel", 1, 1)
    stub_z = dict(up=bands("galv", [1, 2, 2, 2, 2, 1]), side=lagged())
    stub_x = dict(up=bands("galv", [1, 2, 2, 2, 2, 1], vertical=True), side=lagged())
    p.box((5, 3, 1), (11, 9, 11), NOP, **stub_z)                                        # north port, x 8
    p.box((4, 2, 0), (12, 10, 1), solid("graphite", 2), north=fl, south=fl)
    p.box((37, 3, 37), (43, 9, 47), NOP, **stub_z)                                      # south port, x 40
    p.box((36, 2, 47), (44, 10, 48), solid("graphite", 2), north=fl, south=fl)
    p.box((37, 3, 37), (47, 9, 43), NOP, **stub_x)                                      # east port, z 40
    p.box((47, 2, 36), (48, 10, 44), solid("graphite", 2), east=fl, west=fl)
    p.box((1, 3, 5), (11, 9, 11), NOP, **stub_x)                                        # west port, z 8
    p.box((0, 2, 4), (1, 10, 12), solid("graphite", 2), east=fl, west=fl)
    f = m.part("float", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=10))
    f.box((19, 14, 45), (21, 15, 46), solid("status", 1), glow=True)
    return m


def beacon():
    """A needle mast carrying a wide thin halo over a low slab with four module hatches."""
    m = Model("beacon", (3, 3), "none")
    p = m.part("body")
    p.box((5, 0, 5), (43, 7, 43), solid("graphite", 1), side=plinth("graphite", 1))
    p.box((2, 7, 2), (46, 8, 46), solid("violet", 0), only=SIDES, glow=True)
    slab = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("graphite", 1)), f.rect(0, 0, f.w, 1, ("graphite", 3)), f.rect(0, 2, f.w, 1, ("graphite", 0)), f.rect(0, f.h - 1, f.w, 1, ("graphite", 0)),
                            f.rect(f.w // 2, 3, 1, f.h - 3, ("graphite", 0))))
    p.box((2, 8, 2), (46, 16, 46), solid("graphite", 1) + frame("graphite", 2, 1) + frame("graphite", 0, 1, 4), side=slab, south=slab + plate(3, 5, 0, 0))
    hatch = solid("shell", 1) + frame("shell", 2, 1) + frame("mgrey", 0, 1, 2) + emit(rect(None, None, 4, 4, "violet", 0)) + emit(rect(None, None, 2, 2, "violet", 1))
    for x in (7, 29):
        for z in (7, 29):
            p.box((x, 16, z), (x + 12, 17, z + 12), hatch, side=solid("shell", 0))
    p.box((19, 16, 19), (29, 19, 29), solid("graphite", 2), side=matte("graphite", 1))    # mast foot
    seg = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("shell", 1)), [f.rect(0, j, f.w, 1, ("mgrey", 0)) for j in range(f.h - 4, 0, -10)], f.rect(0, 0, 1, f.h, ("shell", 2))))
    line = Paint(lambda f: [f.set(f.w // 2 - (j % 2 == 0 and 0), j, ("violet", 1 if j % 10 < 3 else 0, 1)) for j in range(2, f.h - 1)])
    p.box((21, 19, 21), (27, 52, 27), NOP, side=seg, south=seg + line)                    # mast
    p.box((20, 52, 20), (28, 55, 28), solid("graphite", 2), side=matte("graphite", 1))    # head
    p.box((23, 55, 23), (25, 59, 25), solid("graphite", 1), side=matte("graphite", 1))
    m.part("tip").box((23, 59, 23), (25, 60, 25), solid("violet", 1), glow=True)
    h = m.part("halo", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=90))
    ring = solid("shell", 1)
    inner = emit(solid("violet", 0))
    edge = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("shell", 1)), f.rect(0, 0, f.w, 1, ("shell", 2))))
    glow_s, glow_n = ring + emit(hline(-1, "violet", 0)), ring + emit(hline(0, "violet", 0))
    h.box((16, 44, 6), (32, 46, 9), glow_s, side=edge, south=inner, down=solid("shell", 0))
    h.box((16, 44, 39), (32, 46, 42), glow_n, side=edge, north=inner, down=solid("shell", 0))
    h.box((6, 44, 16), (9, 46, 32), ring + emit(vline(-1, "violet", 0)), side=edge, east=inner, down=solid("shell", 0))
    h.box((39, 44, 16), (42, 46, 32), ring + emit(vline(0, "violet", 0)), side=edge, west=inner, down=solid("shell", 0))
    for sx, sz, a in ((1, -1, 45), (1, 1, -45), (-1, 1, 45), (-1, -1, -45)):
        cx, cz = 24 + sx * 12, 24 + sz * 12
        kw = {("south" if sz < 0 else "north") if (sx * sz * a) else "south": inner}
        h.box((cx - 6, 44, cz - 1), (cx + 6, 46, cz + 2), glow_s if sz < 0 else glow_n, side=edge, down=solid("shell", 0), rot=("y", -a, None), **kw)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        beam(h, (24 + 3 * dx, 34, 24 + 3 * dz), (24 + 15 * dx, 44, 24 + 15 * dz), 2, 2, solid("graphite", 1))
    return m


def models():
    return [substation(), tank(), beacon()]
