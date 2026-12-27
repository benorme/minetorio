"""Lab: a glasshouse over a turning brass orrery and bench instruments."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, BRASS, DECK, band, slot, lamp
from tp_art.model import Model, anim


def lab():
    m = Model("lab", (3, 3), "none")
    b = m.part("base")
    b.box((1, 0, 1), (47, 5, 47), P.ashlar(), up=P.ashlar())
    b.box((3, 5, 3), (45, 8, 45), P.plate("lime"))
    slot(b, 3, 3, 45, 45, m="lime")
    b.box((2, 16, 2), (46, 19, 46), P.enamel(2), up=P.planks())
    b.box((8, 19, 8), (18, 24, 14), P.plate("wood", seam=0))        # benches
    b.box((9, 24, 9), (12, 29, 12), P.glazed("glass"))
    b.box((14, 24, 9), (17, 27, 12), P.solid("glow", 2), glow=True)
    b.box((34, 19, 9), (39, 28, 15), P.plate("slate", seam=0) + P.spot(None, 2, "t2", 2))
    b.box((9, 19, 34), (15, 26, 39), P.coil(), up=BRASS)
    b.box((33, 19, 33), (39, 23, 39), P.plate("wood", seam=0))
    b.box((34, 23, 34), (38, 30, 38), P.glazed("water"))
    b.box((21, 19, 21), (27, 24, 27), P.plate("brass", seam=0))
    # glasshouse: brass ribs with cut-out panes, stepping in to a cupola
    for lo, hi, y0, y1 in ((4, 44, 19, 33), (9, 39, 33, 39), (15, 33, 39, 42)):
        g = P.pane("glass", "brass", 10 if hi - lo > 35 else 0)
        b.box((lo, y0, lo), (hi, y1, hi), g, only=("north", "south", "east", "west"), solid=False)
    b.box((4, 32, 4), (44, 33, 44), P.pane("glass", "brass", 20), only=("up",), solid=False)
    b.box((9, 38, 9), (39, 39, 39), P.pane("glass", "brass"), only=("up",), solid=False)
    for lo, hi in (((15, 42, 15), (33, 44, 17)), ((15, 42, 31), (33, 44, 33)), ((15, 42, 17), (17, 44, 31)), ((31, 42, 17), (33, 44, 31))):
        b.box(lo, hi, P.plate("brass", seam=0))         # cupola ring, open to the sky
    o = m.part("orrery", anim=anim("spin", (24, 0, 24), (0, -1, 0), "work", scale=60))
    o.box((23, 24, 23), (25, 37, 25), P.solid("brass", 3))
    o.box((20, 27, 20), (28, 34, 28), P.solid("glow", 2) + P.spot(1, 1), glow=True)
    o.box((12, 29, 23), (20, 30, 25), P.solid("brass", 2))
    o.box((28, 30, 23), (33, 31, 25), P.solid("brass", 2))
    o.box((10, 28, 22), (14, 32, 26), P.plate("t3", seam=0))
    o.box((33, 29, 22), (36, 32, 26), P.plate("t2", seam=0))
    return m


def models():
    return [lab()]
