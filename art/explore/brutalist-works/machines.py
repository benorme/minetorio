"""Assemblers, furnaces, the drill and the lab."""
from kit import Model, anim
from kit.paint import Paint, bevel, emit, rect, ribs, solid
from painters import CONC, ERA, glass, lit, louvre, mass, panel, plinth, reveal, slots, soot, stack_rows   # noqa: F401


# ---- assemblers: a gantry mill in a concrete cradle -------------------------------
def gantry(m, name, deck, z, heads, travel, era):
    """A tall steel portal that travels the bay on the wall tops, carrying one
    or two spindle heads. `z` is its rest place, `travel` the slide at the two
    ends of a cycle."""
    g = m.part(name, anim=anim("slide", (0, 0, 0), (0, 0, 1), "progress", scale=travel[1] - travel[0], offset=travel[0], wave="tri"))
    line = {"e": Paint(lambda f: None), "m": rect(0, 2, 99, 1, "galv", 1), "l": lit(1, 2, 32, 1, "sodium", 0)}[era]
    for x in (9, 35):
        mass(g, (x - 1, deck, z - 1), (x + 5, deck + 3, z + 5), "steel", 2)      # end truck on the rail
        mass(g, (x, deck + 3, z), (x + 4, deck + 24, z + 4), "steel", 1)         # leg
    beam = bevel("steel", 1) + line
    g.box((7, deck + 24, z), (41, deck + 29, z + 4), bevel("steel", 1), south=beam, north=beam, up=solid("steel", 2), down=solid("steel", 0))
    if len(heads) == 1:                                                         # knee braces where there is room
        g.box((13, deck + 17, z + 1), (21, deck + 19, z + 3), bevel("steel", 2), rot=("z", 45, (13, deck + 18, z + 2)))
        g.box((27, deck + 17, z + 1), (35, deck + 19, z + 3), bevel("steel", 2), rot=("z", -45, (35, deck + 18, z + 2)))
    for x in heads:
        front = bevel("steel", 2) + louvre(None, 2, 4, 3) + lit(None, 6, 2, 1, "sodium", 1)
        g.box((x, deck + 22, z - 1), (x + 8, deck + 31, z + 5), bevel("steel", 2), south=front, north=front, up=solid("steel", 2), down=solid("steel", 0))
        mass(g, (x + 3, 18, z + 1), (x + 5, deck + 22, z + 3), "galv", 2)        # spindle ram, bright
        lamp = bevel("steel", 2) + lit(None, -1, 2, 1, "sodium", 1)
        g.box((x + 2, 14, z), (x + 6, 18, z + 4), lamp, up=solid("steel", 2), down=solid("steel", 0) + lit(None, None, 2, 2, "sodium", 1))
        mass(g, (x + 3, 12, z + 1), (x + 5, 14, z + 3), "galv", 3)               # tool
    return g


def assembler(n):
    name = "assembling-machine-%d" % n
    era = "eml"[n - 1]
    ERA[name] = era
    c = CONC[era]
    top = 11 if n < 3 else 13                                                    # wall top
    deck = top + 3                                                               # rail top
    m = Model(name, (3, 3), "none", pose={"progress": .25})
    b = m.part("body")
    plinth(b, (1, 0, 1), (47, 3, 47), c)
    end = bevel(c, 2) + slots(n, None, None, w=1, h=6, gap=1, across=False)
    for x, outer, sx, edge in ((2, "west", 1, 11), (36, "east", 5, 0)):
        b.box((x, 3, 3), (x + 10, top, 45), bevel(c, 2), up=solid(c, 2), south=end,
              **{outer: panel(c, "blue", top=1, foot=2, inset=3)})               # cradle wall, blue panel outside
        cap = solid("blue", 1) + slots(n, sx, -3, w=2, h=5, gap=1)
        if n == 3:
            cap = cap + lit(edge, 1, 1, 42, "sodium", 0)                         # runway light along the bay
        mass(b, (x - 1, top, 2), (x + 11, top + 2, 46), "blue", 1, up=cap)       # blue cap slab
    mass(b, (10, top + 2, 3), (12, deck, 45), "steel", 1)                        # rails
    mass(b, (36, top + 2, 3), (38, deck, 45), "steel", 1)
    b.box((15, 3, 5), (33, 9, 43), bevel("steel", 1), up=ribs("steel", [1, 1, 2]))   # machine bed with T-slots
    work = bevel("galv", 1)
    spark = solid("galv", 2) + lit(None, None, 2, 2, "sodium", 1)                # the tool's light on the work
    if n >= 2:                                                                   # fluid ports and a control cabinet
        for x0, x1 in ((46, 47), (1, 2)):
            mass(b, (x0, 4, 21), (x1, 10, 27), "steel", 1)
        mass(b, (47, 5, 22), (48, 9, 26), "galv", 2)
        mass(b, (0, 5, 22), (1, 9, 26), "galv", 2)
        screen = bevel("gunmetal", 1) + lit(None, 2, 4, 2, "sodium", 0)
        b.box((3, top + 2, 4), (9, top + 10, 12), bevel("gunmetal", 1), south=screen, east=screen, up=solid("gunmetal", 2))
    if n == 1:
        b.box((20, 9, 15), (28, 12, 23), work, up=spark)                         # the work
        gantry(m, "gantry", deck, 6, (20,), (0, 24), era)
    elif n == 2:
        b.box((17, 9, 15), (31, 12, 23), work, up=solid("galv", 2) + lit(2, None, 2, 2, "sodium", 1) + lit(-3, None, 2, 2, "sodium", 1))
        gantry(m, "gantry", deck, 6, (13, 27), (0, 24), era)
    else:
        b.box((17, 9, 12), (31, 12, 20), work, up=solid("galv", 2) + lit(2, None, 2, 2, "sodium", 1) + lit(-3, None, 2, 2, "sodium", 1))
        b.box((20, 9, 27), (28, 12, 35), work, up=spark)
        gantry(m, "gantry", deck, 6, (13, 27), (4, 14), era)
        gantry(m, "gantry2", deck, 38, (20,), (-4, -14), era)
    return m


# ---- furnaces: a ziggurat with something tall on it ----------------------------------
def stone_furnace():
    """A stepped kiln: fire mouth with a raised door, steel deck with a charge
    hatch, a stack at the back corner."""
    ERA["stone-furnace"] = "e"
    m = Model("stone-furnace", (2, 2), "none")
    b = m.part("body")
    ember = solid("board", 2) + emit(rect(9, 25, 12, 4, "fire", 0) + rect(11, 25, 8, 2, "fire", 1))
    plinth(b, (1, 0, 1), (31, 2, 31), "board", up=ember)
    sooty = solid("soot", 0)
    vent = bevel("board", 2) + reveal(None, 3, 8, 2) + lit(None, 4, 6, 1, "fire", 1)          # draught slits: the fire shows on every side
    b.box((2, 2, 2), (10, 10, 30), bevel("board", 2), up=solid("board", 2), east=sooty, west=vent)       # first step, round the mouth
    b.box((22, 2, 2), (30, 10, 30), bevel("board", 2), up=solid("board", 2), west=sooty, east=vent)
    fire = solid("fire", 1) + rect(1, 1, 10, 4, "fire", 2) + rect(0, 0, 12, 1, "fire", 0)
    b.box((10, 2, 2), (22, 10, 26), bevel("board", 2), up=solid("board", 2), south=emit(fire), north=vent)
    b.box((10, 8, 26), (22, 10, 30), bevel("board", 1), up=solid("board", 2), down=sooty)     # lintel
    b.box((4, 10, 4), (28, 16, 28), bevel("board", 2), up=solid("board", 2), south=bevel("board", 2) + soot(6, 12, 2))
    hatch = solid("red", 1) + rect(11, 9, 8, 8, "steel", 1) + rect(12, 10, 6, 6, "void", 0) + emit(rect(13, 11, 4, 4, "fire", 0) + rect(14, 12, 2, 2, "fire", 1))
    b.box((6, 16, 6), (26, 20, 26), bevel("board", 2), up=hatch, south=bevel("board", 2) + soot(4, 12, 1))
    for x in (9, 22):                                                            # door guides, door raised
        mass(b, (x, 2, 30), (x + 1, 19, 31), "steel", 1)
    mass(b, (9, 19, 29), (23, 21, 31), "steel", 1)
    door = bevel("red", 1) + rect(0, 3, 12, 1, "red", 0) + rect(None, 5, 4, 1, "steel", 1)
    b.box((10, 9, 30), (22, 19, 31), bevel("red", 1), south=door)
    b.box((7, 20, 7), (15, 36, 15), bevel("board", 2), south=bevel("board", 2) + stack_rows([("board", 0), ("board", 1), ("board", 1), ("board", 2)]),
          east=bevel("board", 2) + stack_rows([("board", 0), ("board", 1), ("board", 1), ("board", 2)]))    # stack, sooty at the top
    b.box((6, 36, 6), (16, 40, 16), bevel("steel", 1), up=solid("steel", 0) + rect(2, 2, 6, 6, "void", 0) + emit(rect(3, 3, 4, 4, "fire", 0)))
    return m


def electric_furnace():
    """An arc furnace: three graphite electrodes on masts over a red deck."""
    ERA["electric-furnace"] = "m"
    m = Model("electric-furnace", (3, 3), "none")
    b = m.part("body")
    plinth(b, (1, 0, 1), (47, 3, 47), "precast")
    door = bevel("precast", 2) + rect(None, 1, 20, 7, "steel", 1) + rect(None, 2, 18, 5, "red", 1) + rect(None, 2, 18, 1, "red", 2) + reveal(None, 4, 14, 2) + lit(None, 5, 12, 1, "fire", 1)
    bays = bevel("precast", 2) + reveal(None, 3, 30, 3) + lit(None, 4, 28, 1, "fire", 1)     # one long heat slit a side
    b.box((2, 3, 2), (46, 12, 46), bevel("precast", 2), up=solid("precast", 2), south=door, east=bays, west=bays)
    spots = ((13, 27), (24, 27), (35, 27))
    deck = solid("red", 1)
    for x, z in spots:
        deck = deck + rect(x - 7 - 5, z - 7 - 5, 10, 10, "steel", 0) + emit(rect(x - 7 - 4, z - 7 - 4, 8, 8, "fire", 1))
    side = panel("precast", "red", top=1, foot=1, inset=2)
    b.box((7, 12, 7), (41, 20, 41), side, up=deck)
    fins = ribs("galv", [1, 1, 0])
    b.box((10, 20, 8), (38, 27, 14), bevel("galv", 1), south=fins, north=fins, up=solid("galv", 2) + rect(3, 2, 2, 2, "porcelain", 1) + rect(13, 2, 2, 2, "porcelain", 1) + rect(23, 2, 2, 2, "porcelain", 1))
    rods = m.part("rods", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=3, wave="tri"))
    hot = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("rubber", 1)), f.rect(0, 0, 1, f.h, ("rubber", 2)), f.rect(0, f.h - 10, f.w, 2, ("fire", 0, 1)), f.rect(0, f.h - 8, f.w, 2, ("fire", 1, 1)), f.rect(0, f.h - 6, f.w, 6, ("fire", 2, 1))))
    for x, z in spots:
        mass(b, (x - 1, 27, 10), (x + 1, 37, 12), "steel", 1)                    # mast
        mass(b, (x - 1, 35, 12), (x + 1, 37, z - 4), "steel", 1, up=solid("copper", 1))      # arm with its bus bar
        mass(b, (x - 4, 33, z - 4), (x + 4, 38, z + 4), "steel", 2)              # clamp
        rods.box((x - 3, 17, z - 3), (x + 3, 44, z + 3), hot, up=solid("rubber", 2))         # graphite electrode
    return m


# ---- mining drill: an A-frame over a shaft ------------------------------------------
def drill():
    ERA["electric-mining-drill"] = "e"
    m = Model("electric-mining-drill", (3, 3), "none")
    b = m.part("body")

    def deck(lo, hi):
        """Plinth top: a yellow steel deck plate round the collar, concrete outside it."""
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    x, z = lo[0] + i, lo[2] + j
                    f.set(i, j, ("yellow", 1) if 7 <= x < 41 and 7 <= z < 41 else ("board", 2))
                    if 2 <= x < 6 and 37 <= z < 44:
                        f.set(i, j, ("sodium", 1, 1) if 3 <= x < 5 and 38 <= z < 43 else ("void", 0))    # the tier slot
        return Paint(fn)
    for lo, hi in (((1, 0, 1), (47, 4, 14)), ((1, 0, 34), (47, 4, 47)), ((1, 0, 14), (14, 4, 34)), ((34, 0, 14), (47, 4, 34))):
        plinth(b, lo, hi, "board", up=deck(lo, hi))                              # plinth round the collar
    for lo, hi in (((12, 4, 12), (36, 6, 14)), ((12, 4, 34), (36, 6, 36)), ((12, 4, 14), (14, 6, 34)), ((34, 4, 14), (36, 6, 34))):
        mass(b, lo, hi, "steel", 1)                                              # collar ring
    for z in (17, 29):
        mass(b, (14, 3, z), (34, 5, z + 2), "steel", 1)                          # beams across the shaft
    mass(b, (19, 3, 19), (29, 6, 29), "steel", 2, up=solid("steel", 2) + rect(None, None, 6, 6, "steel", 0))    # rotary table
    b.box((3, 4, 20), (11, 37, 28), bevel("board", 2), rot=("z", -22, (7, 4, 24)))      # raking legs
    b.box((37, 4, 20), (45, 37, 28), bevel("board", 2), rot=("z", 22, (41, 4, 24)))
    front = bevel("yellow", 1) + louvre(None, 4, 14, 4)
    b.box((14, 32, 18), (34, 44, 30), bevel("yellow", 1), south=front, north=front, up=solid("yellow", 1), down=solid("yellow", 0))     # head-house
    mass(b, (19, 44, 19), (29, 49, 29), "steel", 1, up=solid("steel", 2) + rect(None, None, 4, 4, "galv", 1))    # top drive
    b.box((20, 4, 1), (28, 8, 12), bevel("steel", 1), up=solid("steel", 1) + rect(2, 0, 4, 11, "steel", 0) + rect(3, 1, 2, 3, "rust", 1) + rect(2, 6, 3, 2, "rust", 0))  # chute, north
    d = m.part("string", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=360))
    twist = Paint(lambda f: [f.set(i, j, ("steel", 3 if (i + j) % 4 == 0 else 1)) for j in range(f.h) for i in range(f.w)])
    d.box((22, 1, 22), (26, 33, 26), twist)
    flight = bevel("steel", 2)
    d.box((17, 8, 23), (31, 10, 25), flight, rot=("z", 16, (24, 9, 24)))
    d.box((23, 14, 17), (25, 16, 31), flight, rot=("x", 16, (24, 15, 24)))
    d.box((17, 20, 23), (31, 22, 25), flight, rot=("z", -16, (24, 21, 24)))
    d.box((23, 26, 17), (25, 28, 31), flight, rot=("x", -16, (24, 27, 24)))
    return m


# ---- lab: a white slab floating over a glass base ------------------------------------
def lab():
    ERA["lab"] = "l"
    m = Model("lab", (3, 3), "none")
    b = m.part("body")
    plinth(b, (1, 0, 1), (47, 2, 47), "white")
    base = glass() + lit(0, -3, 99, 1, "cyan", 0)
    b.box((8, 2, 8), (40, 14, 40), base)                                         # recessed glass base
    mass(b, (1, 14, 1), (47, 18, 47), "white")                                   # floor slab
    band = solid("glass", 0) + emit(rect(0, 1, 99, 4, "cyan", 0) + rect(0, 2, 99, 1, "cyan", 1)) + Paint(lambda f: [f.rect(x, 0, 1, f.h, ("glass", 0)) for x in range(10, f.w, 11)])
    well = glass(glint=False) + emit(Paint(lambda f: (f.rect(13, 13, 18, 1, ("cyan", 0)), f.rect(13, 30, 18, 1, ("cyan", 0)), f.rect(13, 13, 1, 18, ("cyan", 0)), f.rect(30, 13, 1, 18, ("cyan", 0)))))
    b.box((2, 18, 2), (46, 24, 46), band, up=well)                               # the ribbon window, lit
    for lo, hi in (((1, 24, 1), (47, 30, 14)), ((1, 24, 34), (47, 30, 47)), ((1, 24, 14), (14, 30, 34)), ((34, 24, 14), (47, 30, 34))):
        mass(b, lo, hi, "white", up=solid("white", 3))                           # roof slab round a well
    for z, h in ((5, 10), (9, 7)):
        mass(b, (39, 30, z), (41, 30 + h, z + 2), "galv", 2)                     # flues
    mass(b, (5, 30, 38), (11, 33, 44), "white", 1, up=solid("white", 1) + slots(1, None, None, w=2, h=4))       # roof plant with the status slot
    car = m.part("carousel", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=90))
    mass(car, (22, 24, 22), (26, 29, 26), "galv", 1)                             # sample carousel in the roof well
    mass(car, (15, 25, 23), (33, 26, 25), "galv", 2)
    mass(car, (23, 25, 15), (25, 26, 33), "galv", 2)
    for x, z in ((15, 23), (31, 23), (23, 15), (23, 31)):
        car.box((x, 26, z), (x + 2, 31, z + 2), solid("cyan", 0), up=solid("cyan", 1), glow=True)     # vials
    return m


def models():
    return [assembler(1), assembler(2), assembler(3), stone_furnace(), electric_furnace(), drill(), lab()]
