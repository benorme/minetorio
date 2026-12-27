"""Chemical plant, substation, storage tank, beacon."""
from kit import Model, anim
from kit.paint import Paint, bevel, emit, rect, ribs, solid
from painters import ERA, glass, lit, mass, plinth, reveal, rings, slots, stack_rows


def vessel(p, cx, cz, r, y0, h, shell="green"):
    """A round vessel: precast skirt, enamel shell with plate rings, flat cap."""
    p.cyl((cx, y0, cz), r, 5, bevel("precast", 2))
    p.cyl((cx, y0 + 5, cz), r, h - 5, rings(shell, 1, 8, (h - 5) % 8, seam=("galv", 1)),
          cap=solid(shell, 2) + Paint(lambda f: f.rect(f.w // 2 - 2, f.h // 2 - 2, 4, 4, ("steel", 1))))


def chemical_plant():
    """A bunded batch unit: reactor column, mixing tank with an agitator,
    receiver, pump skid, and the pipes that join them."""
    ERA["chemical-plant"] = "m"
    m = Model("chemical-plant", (3, 3), "none")
    b = m.part("body")
    floor = solid("precast", 0) + rect(28, 24, 6, 3, "precast", 1) + rect(6, 20, 4, 5, "precast", 1)
    plinth(b, (1, 0, 1), (47, 2, 47), "precast", up=floor)
    for lo, hi in (((1, 2, 1), (47, 5, 3)), ((1, 2, 45), (47, 5, 47)), ((1, 2, 3), (3, 5, 45)), ((45, 2, 3), (47, 5, 45))):
        mass(b, lo, hi, "precast")                                               # bund wall
    b.box((1, 2, 45), (47, 5, 47), bevel("precast", 2), up=solid("precast", 2), south=bevel("precast", 2) + slots(1, 4, None, w=5, h=1))
    vessel(b, 12, 13, 6, 2, 42)                                                  # column, north-west
    vessel(b, 33, 33, 10, 2, 26)                                                 # mixing tank, south-east
    vessel(b, 12, 36, 7, 2, 18)                                                  # receiver, south-west
    pipe = bevel("galv", 2)
    flange = bevel("steel", 1)
    # ports: x 8 and x 40 on the north and south edges, at pipe height
    mass(b, (5, 3, 1), (11, 9, 8), "galv", 2), mass(b, (4, 2, 1), (12, 10, 2), "steel", 1)        # north-west port into the column
    mass(b, (37, 3, 1), (43, 9, 8), "galv", 2), mass(b, (36, 2, 1), (44, 10, 2), "steel", 1)      # north-east port into the pump
    mass(b, (5, 3, 42), (11, 9, 47), "galv", 2), mass(b, (4, 2, 46), (12, 10, 47), "steel", 1)    # south-west port from the receiver
    mass(b, (37, 3, 42), (43, 9, 47), "galv", 2), mass(b, (36, 2, 46), (44, 10, 47), "steel", 1)  # south-east port from the tank
    # pump skid, north-east: motor, pump casing, a riser to the pipe bridge
    b.box((34, 2, 8), (46, 4, 18), bevel("precast", 2), up=solid("precast", 2))
    b.box((35, 4, 10), (41, 10, 16), ribs("steel", [1, 2, 1, 0]), up=solid("steel", 2), south=bevel("steel", 1) + rect(None, None, 2, 2, "galv", 1))     # motor
    b.box((41, 4, 9), (45, 12, 17), bevel("galv", 1), up=solid("galv", 2))       # pump casing
    b.box((42, 12, 12), (44, 30, 14), pipe)                                      # riser
    # pipe bridge: from the riser west to the column, and south down into the mixing tank
    b.box((18, 28, 12), (44, 30, 14), pipe, up=solid("galv", 3))
    b.box((32, 28, 14), (34, 30, 30), pipe, up=solid("galv", 3))
    b.box((31, 27, 11), (35, 31, 15), flange)                                    # tee
    b.box((18, 27, 11), (19, 31, 15), flange)
    b.box((11, 20, 19), (13, 22, 29), pipe, up=solid("galv", 3))                 # low line, column to receiver
    b.box((10, 44, 11), (14, 49, 15), bevel("steel", 1), up=solid("steel", 0) + emit(rect(None, None, 2, 2, "fire", 1)))   # vent with a pilot flame
    b.box((30, 28, 30), (36, 33, 36), ribs("steel", [1, 2, 1, 0]), up=solid("steel", 2))      # agitator motor
    a = m.part("agitator", anim=anim("spin", (33, 0, 33), (0, 1, 0), "work", scale=90))
    mass(a, (26, 28, 32), (40, 29, 34), "galv", 1)
    return m


def substation():
    """A transformer in front of its blast wall: radiator bank, three bushings."""
    ERA["substation"] = "m"
    m = Model("substation", (2, 2), "none")
    b = m.part("body")
    plinth(b, (1, 0, 1), (31, 3, 31), "precast", up=solid("precast", 1))
    strip = bevel("precast", 2) + reveal(2, 4, 2, 28) + lit(2, 5, 1, 26, "sodium", 0) + reveal(-3, 4, 2, 28) + lit(-3, 5, 1, 26, "sodium", 0)
    b.box((2, 3, 2), (30, 39, 7), bevel("precast", 2), up=solid("precast", 2), south=strip)     # blast wall, lit at its edges
    for x in (2, 27):
        mass(b, (x, 3, 7), (x + 3, 11, 30), "precast")                           # low bund walls
    tank = bevel("verdigris", 1)
    b.box((8, 3, 10), (24, 23, 26), tank, up=solid("verdigris", 1) + rect(1, 1, 14, 1, "verdigris", 2))     # transformer tank
    fins = ribs("steel", [2, 0])
    b.box((9, 5, 26), (23, 21, 29), bevel("steel", 1), south=fins, up=ribs("steel", [2, 0]), east=bevel("steel", 1), west=bevel("steel", 1))      # radiator bank
    b.box((10, 20, 11), (22, 25, 15), bevel("galv", 1), up=solid("galv", 2))     # conservator
    rib = stack_rows([("copper", 1), ("porcelain", 1), ("porcelain", 0), ("porcelain", 1), ("porcelain", 0), ("porcelain", 1), ("porcelain", 0), ("porcelain", 1), ("porcelain", 0), ("porcelain", 1), ("porcelain", 0)])
    for x in (10, 15, 20):
        b.box((x, 23, 19), (x + 2, 34, 21), rib, up=solid("copper", 1))          # bushings
    return m


def storage_tank():
    """One drum on a ring beam."""
    ERA["storage-tank"] = "m"
    m = Model("storage-tank", (3, 3), "none")
    b = m.part("body")
    plinth(b, (1, 0, 1), (47, 3, 47), "precast")
    drum = [(15, 0), (10, 2), (6, 5), (3, 9), (0, 14)]                             # a rounder plan than the kit's
    b.round((2, 3, 2), (46, 7, 46), drum, solid("bitumen", 0))
    roof = solid("galv", 2)
    b.round((2, 7, 2), (46, 37, 46), drum, rings("galv", 2, 8, 6), cap=roof)
    b.cyl((24, 37, 24), 15, 2, bevel("galv", 2), cap=solid("galv", 3))
    mass(b, (21, 39, 21), (27, 41, 27), "steel", 1)                              # hatch
    gauge = solid("steel", 0) + emit(rect(0, 12, 2, 16, "sodium", 0) + rect(0, 12, 2, 1, "sodium", 1))
    b.box((23, 7, 46), (25, 35, 47), solid("steel", 1), south=gauge)             # sight gauge
    # ports: north at x 8, east at z 40, south at x 40, west at z 8
    for (lo, hi), (f0, f1) in ((((5, 3, 1), (11, 9, 12)), ((4, 2, 1), (12, 10, 2))), (((37, 3, 36), (43, 9, 47)), ((36, 2, 46), (44, 10, 47))),
                               (((36, 3, 37), (47, 9, 43)), ((46, 2, 36), (47, 10, 44))), (((1, 3, 5), (12, 9, 11)), ((1, 2, 4), (2, 10, 12)))):
        mass(b, lo, hi, "galv", 2)
        mass(b, f0, f1, "steel", 1)
    return m


def beacon():
    """A transmitter: black-glass floor with a cross of light, a needle, a lit lantern."""
    ERA["beacon"] = "l"
    m = Model("beacon", (3, 3), "none")
    b = m.part("body")
    cross = emit(rect(None, 0, 2, 99, "violet", 0) + rect(0, None, 99, 2, "violet", 0) + rect(None, 2, 2, 6, "violet", 1) + rect(None, -3, 2, 6, "violet", 1) + rect(2, None, 6, 2, "violet", 1) + rect(-3, None, 6, 2, "violet", 1))
    floor = glass(glint=False) + cross
    frame_top = solid("white", 2) + slots(2, 3, -2, w=2, h=1, light="violet")
    plinth(b, (1, 0, 1), (47, 3, 47), "white", up=frame_top)
    b.box((5, 2, 5), (43, 4, 43), solid("glass", 0), up=floor)                   # black glass floor, 1 px proud
    shaft = bevel("white", 2) + reveal(None, 3, 2, 30) + lit(None, 4, 2, 28, "violet", 0)
    b.box((20, 4, 20), (28, 40, 28), shaft, up=solid("white", 2))
    slab = bevel("white", 2)
    b.box((13, 40, 13), (35, 42, 35), slab, up=solid("white", 2), down=solid("white", 1))
    lantern = solid("glass", 0) + emit(rect(0, 1, 99, 3, "violet", 0) + rect(0, 2, 99, 1, "violet", 1))
    b.box((15, 42, 15), (33, 47, 33), lantern)
    b.box((13, 47, 13), (35, 49, 35), slab, up=solid("white", 3), down=solid("white", 1))
    mass(b, (23, 49, 23), (25, 52, 25), "galv", 2)
    aerial = m.part("aerial", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=90))
    aerial.box((16, 52, 23), (32, 54, 25), bevel("steel", 1), up=solid("steel", 2) + lit(0, 0, 2, 2, "violet", 1) + lit(-1, 0, 2, 2, "violet", 1))
    return m


def models():
    return [chemical_plant(), substation(), storage_tank(), beacon()]
