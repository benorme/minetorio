"""Small works: pumps, valves, loaders, circuit cabinets, lamps, masts."""
from tp_art import paint as P
from tp_art.kit import FIT, PIPEWORK, DARK, DECK, HULL, SLATE, STEEL, band, lamp, plinth, ports, slot
from tp_art.model import Model, anim
from models.belts import FAMILY, RIDE, _rail, _strips, _surface, tag


def pump():
    m = Model("pump", (1, 2), "none")
    b = m.part("body")
    b.box((2, 0, 3), (14, 3, 29), P.plate("gun", seam=0))
    b.cyl((8, 8, 8), 6, 16, HULL, axis="z", cap=HULL + P.ring(None, None, 8, "worn"))
    b.box((1, 11, 13), (15, 14, 19), P.enamel(2), up=P.plate("t2", seam=0) + P.glyph(("..#..", ".###.", "#####"), "gun", 0, shade=False))
    ports(b, 1, 2, "N0 S0", 8)
    m.rotor("wheel", 8, 14, 16, 5, 2, way=-1, speed=240)
    return m


def valve(name, tier, rows):
    m = Model(name, (1, 1), "none")
    b = m.part("body")
    b.box((5, 0, 5), (11, 2, 11), DARK)
    b.box((3, 2, 4), (13, 12, 12), P.enamel(tier), up=P.plate("t%d" % tier, seam=0) + P.glyph(rows, "gun", 0, shade=False))
    ports(b, 1, 1, "N0 S0", 4)
    b.box((7, 12, 7), (9, 15, 9), FIT)
    b.box((4, 15, 7), (12, 16, 9), FIT)
    return m


def loader(tier):
    """A belt that runs into a rubber-flapped hatch at its north end."""
    m = Model(FAMILY[tier] + "loader", (1, 2), "none")
    _strips(m, tier, ("straight",))
    m.attach = {"item_y": RIDE}
    _surface(m, "surface", "straight", (1, 0), (15, 16))
    s = m.part("surface_s", strip="straight").box((1, RIDE - 1, 16), (15, RIDE, 32), None, up=P.solid("rubber"))
    s.uv_override = [1, 0, 15, 16]
    p = m.part("frame")
    p.box((1, 0, 0), (15, 3, 32), P.plate("gun", 1, seam=0), only=("north", "south"))
    _rail(p, (0, 14), (1, 32)), _rail(p, (15, 14), (16, 32), tier)
    p.box((0, 0, 0), (2, 12, 14), HULL), p.box((14, 0, 0), (16, 12, 14), HULL)
    p.box((2, 4, 9), (14, 12, 11), P.flaps())
    p.box((2, 0, 0), (14, 12, 2), HULL + P.vent(None, 3, 8, 5))
    p.box((0, 12, 0), (16, 16, 15), P.plate("iron", 1, seam=0) + tag(tier, None, 0, 4, 3), up=P.plate("gun", seam=0) + P.glyph(("...##...", "..####..", ".######.", "...##...", "...##..."), "coal", 0, y=2, shade=False) + tag(tier, None, -3, 6, 3))
    return m


def lane_splitter():
    m = Model("lane-splitter", (1, 1), "none")
    _strips(m, 1, ("straight",))
    m.attach = {"item_y": RIDE}
    _surface(m, "surface", "straight", (1, 0), (15, 16))
    p = m.part("frame")
    p.box((1, 0, 0), (15, 3, 16), P.plate("gun", 1, seam=0), only=("north", "south"))
    _rail(p, (0, 0), (1, 16)), _rail(p, (15, 0), (16, 16), 1)
    p.box((7, 4, 3), (9, 10, 13), HULL)
    p.box((0, 6, 5), (1, 10, 11), HULL), p.box((15, 6, 5), (16, 10, 11), HULL)
    p.box((0, 10, 4), (16, 13, 12), P.plate("iron", 1, seam=0), up=P.plate("gun", seam=0) + P.glyph(("#..#", "#..#", "#..#"), "coal", 0, x=2, shade=False) + tag(1, -3, None))
    return m


# ---- circuit cabinets: one desk, four faces ----------------------------------
DIALS = {
    "arithmetic-combinator": ("t2", (".#.....", "###.###", ".#.....", ".......", "#.#..#.", ".#.....", "#.#..#.")),
    "decider-combinator": ("t4", ("...#...", "..#.#..", ".#...#.", "#..#..#", ".#...#.", "..#.#..", "...#...")),
    "selector-combinator": ("t3", ("#.#####", ".......", "#.####.", ".......", "#.###..", ".......", "#.##...")),
    "constant-combinator": ("t1", ("#####", "#...#", "#.#.#", "#...#", "#####")),
}


def combinator(name):
    """Signals come in at the south rail, leave at the north rail."""
    m1, rows = DIALS[name]
    long = name != "constant-combinator"
    d = 32 if long else 16
    m = Model(name, (1, 2 if long else 1), "none")
    b = m.part("cabinet")
    b.box((2, 0, 2), (14, 3, d - 2), DARK)
    b.box((3, 3, 5 if long else 4), (13, 12, d - 5 if long else 13), HULL + P.vent(None, 4, 6, 4), up=HULL)
    b.box((2, 12, 4 if long else 3), (14, 14, d - 4 if long else 14), P.plate(m1, seam=0), up=P.plate(m1, seam=0) + P.raised(None, None, 10, 10 if long else 9, "gun", 1) + P.glyph(rows, m1 if m1 != "t1" else "glow", 3, shade=False))
    for x in (3, 10):                                   # terminals
        b.box((x, 3, 1), (x + 3, 8, 3), PIPEWORK)
        if long:
            b.box((x, 3, d - 3), (x + 3, 8, d - 1), PIPEWORK)
    lamp(b, 7, 14, 5 if long else 4, m1 if m1 != "t1" else "glow")
    return m


def lamp_post():
    """Shape 1 is lit."""
    m = Model("small-lamp", (1, 1), "lit")
    b = m.part("post")
    b.box((4, 0, 4), (12, 3, 12), DARK)
    b.box((6, 3, 6), (10, 7, 10), FIT)
    b.box((3, 13, 3), (13, 15, 13), DARK, up=DARK + P.ring(None, None, 4, "worn"))
    m.part("dark", shapes=[0]).box((4, 7, 4), (12, 13, 12), P.glazed("glass"))
    m.part("lit", shapes=[1]).box((4, 7, 4), (12, 13, 12), P.solid("glow", 3) + P.panel(None, None, 4, 3, "t1", 3), glow=True)
    return m


def speaker():
    m = Model("programmable-speaker", (1, 1), "none")
    b = m.part("mast")
    b.box((4, 0, 4), (12, 3, 12), DARK)
    b.box((7, 3, 7), (9, 22, 9), HULL)
    b.box((5, 9, 5), (11, 15, 11), P.enamel(2))
    b.box((6, 20, 5), (10, 24, 9), DARK)
    b.box((5, 19, 9), (11, 25, 12), FIT)              # horn, flaring south
    b.box((3, 17, 12), (13, 27, 15), FIT, south=FIT + P.ring(None, None, 8, "gun", ("rubber", 0)))
    return m


def display():
    m = Model("display-panel", (1, 1), "none")
    b = m.part("panel")
    b.box((3, 0, 5), (13, 2, 11), DARK)
    b.box((6, 2, 7), (10, 5, 9), HULL)
    b.box((1, 5, 6), (15, 17, 10), HULL, south=HULL + P.panel(None, 2, 11, 8, "cell", 0) + P.glyph(("####.###", "........", "######..", "........", "###.####"), "t2", 3, None, 3, False))
    return m


def switch():
    """A knife switch; `progress` 1 closes the blades."""
    m = Model("power-switch", (2, 2), "none")
    m.attach = {"wire": [5, 26, 16]}
    b = m.part("base")
    b.box((2, 0, 2), (30, 5, 30), P.plate("stone", seam=0), up=P.plate("conc", seam=0) + P.rivets("gun"))
    for x in (5, 27):
        b.box((x - 3, 5, 12), (x + 3, 9, 20), DARK)
        b.box((x - 1, 9, 15), (x + 1, 26, 17), FIT)
        for y in (11, 16, 21):
            b.box((x - 3, y, 13), (x + 3, y + 3, 19), P.plate("conc", seam=0))
    b.box((10, 5, 20), (22, 14, 28), P.enamel(2), south=P.enamel(2) + P.spot(None, 3, "glow", 2))
    a = m.part("blade", anim=anim("swing", (7, 24, 16), (0, 0, -1), "progress", scale=55, offset=-55))
    a.box((6, 23, 14), (26, 25, 15), PIPEWORK), a.box((6, 23, 17), (26, 25, 18), PIPEWORK)
    a.box((15, 22, 13), (18, 27, 19), P.plate("t4", seam=0))
    return m


def beacon():
    """A stack of broadcasting rings round a lit mast, with a turning vane."""
    m = Model("beacon", (3, 3), "none")
    b = m.part("mast")
    plinth(b, 3, 3)
    b.box((5, 4, 5), (43, 12, 43), STEEL + P.rivets(), up=DECK)
    band(b, 5, 5, 43, 43, 7, 3)
    for x, z in ((6, 6), (32, 6), (6, 32), (32, 32)):   # module bays
        b.box((x, 12, z), (x + 10, 17, z + 10), DARK, up=DARK + P.panel(None, None, 6, 6, "t3", 2))
    b.box((20, 12, 20), (28, 46, 28), P.barrel("gun"))
    for y, r in ((20, 13), (28, 11), (36, 9)):
        b.cyl((24, y, 24), r, 3, PIPEWORK, cap=PIPEWORK + P.ring(None, None, 2 * r - 2, "rust", ("rust", 1)))
    b.box((21, 46, 21), (27, 50, 27), DARK), lamp(b, 19, 46, 23)
    v = m.part("vane", anim=anim("spin", (24, 0, 24), (0, -1, 0), "work", scale=60))
    v.box((23, 50, 23), (25, 58, 25), FIT)
    v.box((14, 53, 23), (23, 57, 25), P.plate("t3", seam=0)), v.box((25, 53, 23), (34, 57, 25), P.plate("t3", seam=0))
    return m


def radar():
    """A lattice dish that turns on a geared drum."""
    m = Model("radar", (3, 3), "none")
    b = m.part("base")
    plinth(b, 3, 3)
    b.box((8, 4, 8), (40, 14, 40), STEEL + P.rivets(), up=DECK, south=STEEL + P.windows("t2", 4, 3, 4, 3, 3))
    band(b, 8, 8, 40, 40, 10, 2)
    b.cyl((24, 14, 24), 10, 6, DARK)
    b.box((4, 4, 34), (12, 20, 44), DARK + P.vent(None, 3, 5, 6))
    d = m.part("dish", anim=anim("spin", (24, 0, 24), (0, -1, 0), "work", scale=45))
    d.cyl((24, 20, 24), 7, 3, FIT)
    d.box((21, 23, 21), (27, 32, 27), HULL)
    pane = P.fins("iron", False) + P.rivets("worn")
    d.box((10, 28, 17), (38, 46, 20), pane)             # dish: centre and two cheeks
    d.box((3, 30, 14), (10, 44, 17), pane), d.box((38, 30, 14), (45, 44, 17), pane)
    d.box((14, 46, 17), (34, 49, 20), HULL), d.box((14, 25, 17), (34, 28, 20), HULL)
    d.box((23, 36, 6), (25, 38, 17), FIT), d.box((22, 35, 3), (26, 39, 6), P.solid("glow", 2), glow=True)
    d.box((18, 26, 27), (30, 34, 34), DARK)             # counterweight
    return m


def rod(name, w, h, tier):
    """Lightning mast: braided earth straps, ball terminal."""
    m = Model(name, (w, w), "none")
    c = w * 8
    m.attach = {"wire": [c, h - 8, c]}
    b = m.part("mast")
    b.box((2, 0, 2), (w * 16 - 2, 4, w * 16 - 2), P.plate("stone", seam=0))
    b.box((c - 3, 4, c - 3), (c + 3, h // 2, c + 3), HULL)
    b.box((c - 4, h // 2 - 4, c - 4), (c + 4, h // 2, c + 4), P.enamel(tier))
    b.box((c - 1, h // 2, c - 1), (c + 1, h, c + 1), FIT)
    for k, y in enumerate(range(h // 2 + 3, h - 6, 6)):
        r = max(2, 5 * w - k * 2)
        b.cyl((c, y, c), r, 2, PIPEWORK)
    b.box((c - 2, h, c - 2), (c + 2, h + 4, c + 2), P.solid("glow", 2), glow=True)
    if w > 1:
        for x, z in ((4, 4), (w * 16 - 8, 4), (4, w * 16 - 8), (w * 16 - 8, w * 16 - 8)):
            b.box((x, 4, z), (x + 4, 18, z + 4), P.coil(), up=FIT)
    return m


def models():
    return [pump(), valve("one-way-valve", 1, ("..#..", ".###.", "#####")), valve("overflow-valve", 2, ("#####", "..#..", "..#..")),
            valve("top-up-valve", 3, ("..#..", "..#..", "#####")), lane_splitter(), lamp_post(), speaker(), display(), switch(), beacon(), radar(),
            rod("lightning-rod", 1, 58, 2), rod("lightning-collector", 2, 72, 3)] \
        + [loader(t) for t in FAMILY] + [combinator(n) for n in DIALS]
