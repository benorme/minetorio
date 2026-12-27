"""Things that move freely: buggies, crawlers, walkers, robots, pods."""
from tp_art import paint as P
from tp_art.kit import DARK, DECK, FIT, HULL, PIPEWORK, SLATE, STEEL, lamp, painted, stack
from tp_art.model import Model, anim


def wheel(m, name, x, y, z, r, w):
    p = m.part(name, anim=anim("spin", (x, y, z), (-1, 0, 0), "travel", scale=round(16 * 57.3 / r)))
    p.cyl((x, y, z), r, w, P.solid("rubber", 2) + P.hoop(0, "rubber", 2, 2), axis="x", cap=P.solid("rubber", 1) + P.ring(None, None, 2 * r - 4, "worn", ("gun", 1)))


def car():
    """An open utility truck: welded tub, bull bar, one exhaust up the side."""
    m = Model("car", (2, 2), "none", overhang=True)
    b = m.part("body")
    b.box((7, 6, -6), (25, 10, 38), DARK)
    b.box((7, 10, -4), (25, 17, 12), painted("ochre"), north=painted("ochre") + P.vent(None, 1, 12, 5), up=painted("ochre") + P.vent(None, 4, 10, 6))
    b.box((6, 10, 12), (26, 16, 38), painted("ochre"), up=P.deck("iron"))
    b.box((6, 16, 12), (26, 24, 14), P.pane("glass", "iron", 9)), b.box((5, 24, 12), (27, 26, 28), DARK)
    for x in (5, 25):
        b.box((x, 16, 26), (x + 2, 24, 28), STEEL)
    b.box((8, 16, 29), (24, 23, 37), P.planks("wood")), stack(b, 26, 14, 3, 12, 30)
    b.box((5, 7, -9), (27, 15, -7), P.fins("gun", False)), b.box((8, 12, -5), (11, 14, -4), P.solid("glow", 2), glow=True), b.box((21, 12, -5), (24, 14, -4), P.solid("glow", 2), glow=True)
    for i, (x, z) in enumerate(((3, 2), (25, 2), (3, 30), (25, 30))):
        wheel(m, "wheel%d" % i, x, 6, z, 6, 4)
    return m


def tank():
    """A tracked crawler with a riveted drum turret."""
    m = Model("tank", (2, 3), "none", overhang=True)
    b = m.part("hull")
    for x in (0, 24):
        b.round((x, 1, 0), (x + 8, 13, 48), [(5, 0), (2, 2), (0, 5)], P.fins("rubber"), axis="x", cap=P.solid("rubber", 1) + P.windows("iron", 5, 5, 3, None, 2))
        b.box((x - 1 if x == 0 else x, 13, 3), (x + 8 if x == 0 else x + 9, 15, 45), P.plate("t3", seam=0))
    b.box((8, 5, 3), (24, 18, 46), HULL + P.rivets(), up=DECK)
    stack(b, 10, 38, 4, 18, 27)
    t = m.part("head", anim=anim("swing", (16, 0, 22), (0, -1, 0), "aim", scale=360))
    t.cyl((16, 18, 22), 10, 9, HULL + P.rivets("worn"), cap=HULL + P.ring(None, None, 10, "t3"))
    t.cyl((16, 23, -14), 2, 28, P.barrel("gun", 2, False), axis="z"), t.box((13, 20, -18), (19, 26, -14), FIT)
    return m


def walker():
    """Survey platform: a round brass gondola slung between six stilts."""
    m = Model("spidertron", (2, 2), "none", overhang=True)
    b = m.part("gondola")
    b.cyl((16, 34, 16), 13, 8, P.plate("worn", seam=0) + P.rivets("gun"))
    b.cyl((16, 42, 16), 11, 8, P.plate("gun", seam=0) + P.windows("glow", 2, 2, 4, 3, 1), cap=DECK)
    b.cyl((16, 50, 16), 12, 3, P.enamel(4), cap=P.plate("t4", seam=0))
    b.cyl((16, 29, 16), 8, 5, DARK)
    b.box((14, 53, 14), (18, 58, 18), FIT)
    for i, (x, z) in enumerate(((-6, 0), (-10, 14), (-6, 28), (34, 0), (38, 14), (34, 28))):
        p = m.part("leg%d" % i, anim=anim("swing", (16, 34, 16), (1, 0, 0), "travel", scale=16, offset=-8, rate=.5 if i % 2 else -.5, wave="tri"))
        p.box((x, 0, z), (x + 4, 38, z + 4), P.barrel("iron")), p.box((x - 1, 0, z - 1), (x + 5, 3, z + 5), DARK)
        lo, hi = (x + 4, 6) if x < 0 else (26, x)
        p.box((lo, 34, z + 1), (hi, 37, z + 3), FIT)
    return m


def robot(name, tier, tool):
    """A thumb-sized flyer: body, four fan arms, one job underneath."""
    m = Model(name, (1, 1), "none", overhang=True)
    b = m.part("body")
    b.box((5, 4, 5), (11, 8, 11), P.plate("iron", seam=0), up=P.plate("t%d" % tier, seam=0))
    b.box((7, 5, 4), (9, 7, 5), P.solid("glow", 3), glow=True)
    if tool == "claw":
        b.box((5, 1, 7), (6, 4, 9), FIT), b.box((10, 1, 7), (11, 4, 9), FIT)
    else:
        b.box((7, 1, 7), (9, 4, 9), PIPEWORK), b.box((7, 2, 3), (9, 4, 7), FIT)
    m.attach = {"hand": {"part": "body", "pos": [8, 1, 8]}}
    for i, (x, z) in enumerate(((4, 4), (12, 4), (4, 12), (12, 12))):
        f = m.part("fan%d" % i, anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=1440))
        f.box((x - 3, 8, z - 1), (x + 3, 9, z + 1), P.solid("worn", 2), only=("up", "down"))
    return m


def pod(name="cargo-pod", size=16):
    fly = name == "cargo-pod"                           # the container is the same pod, landed
    m = Model(name, (1, 1) if fly else (1, 2), "lit" if fly else "none", overhang=True)
    c = 8, 8 * m.footprint[1]
    b = m.part("shell", anim=anim("slide", (0, 0, 0), (0, 1, 0), "travel", scale=16) if fly else None)
    if fly:
        m.part("fire", parent="shell", shapes=[1]).box((4, -9, 4), (12, 0, 12), P.solid("glow", 2) + P.panel(None, 0, 4, 6, "glow", 3), glow=True)
    b.cyl((c[0], 3, c[1]), 10, 14, P.plate("sage", seam=0) + P.rivets("gun"))
    b.cyl((c[0], 17, c[1]), 8, 4, P.plate("ochre", seam=0)), b.cyl((c[0], 21, c[1]), 4, 3, FIT)
    b.cyl((c[0], 8, c[1]), 11, 3, P.enamel(4)), b.cyl((c[0], 0, c[1]), 8, 3, P.solid("coal", 1))
    return m


def models():
    return [car(), tank(), walker(), robot("logistic-robot", 2, "claw"), robot("construction-robot", 4, "tool"), pod(), pod("cargo-pod-container")]
