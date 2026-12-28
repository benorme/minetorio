"""Small works: pumps, valves, loaders, circuit cabinets, lamps, masts."""
from tp_art import paint as P
from tp_art.kit import FIT, DARK, HULL, ports
from tp_art.model import Model
from models.belts import FAMILY, RIDE, _rail, _strips, _surface, tag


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


def models():
    return [valve("one-way-valve", 1, ("..#..", ".###.", "#####")), valve("overflow-valve", 2, ("#####", "..#..", "..#..")),
            valve("top-up-valve", 3, ("..#..", "..#..", "#####")), lane_splitter()] + [loader(t) for t in FAMILY]
