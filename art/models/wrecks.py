"""Old stones and fresh scrap: ruins, the lost lander, debris heaps."""
from tp_art import paint as P
from tp_art.kit import FIT, PIPEWORK, DARK, HULL, STEEL
from tp_art.model import Model

STONE = P.crag("conc")
OLD = P.brick("conc", ("conc", 0), 10, 7)


def ruin(name, w, d, h, kind):
    """Buildings of a vanished port: limestone frames with corroded copper
    ribs. `kind` picks the plan: stub, arch, circle or hall."""
    m = Model(name, (w, d), "none")
    b = m.part("ruin")
    W, D = w * 16, d * 16
    green = P.plate("scale", 2, seam=0)
    if kind == "stub":
        b.box((3, 0, 3), (W // 2, h, D // 2), OLD, up=STONE), b.box((W // 2, 0, 5), (W - 4, h // 2, D // 2 - 2), OLD, up=STONE)
        b.box((5, 0, D // 2), (9, h - 6, D - 5), green), b.box((W - 12, 0, D - 11), (W - 3, 4, D - 3), STONE)
    elif kind == "arch":
        t = max(8, W // 7)
        for x in (3, W - 3 - t):
            b.box((x, 0, 4), (x + t, h, D - 4), OLD, up=STONE)
        b.box((3 + t, h - 8, 6), (W - 3 - t, h, D - 6), OLD, up=STONE)
        b.box((3 + t, 0, D // 2 - 2), (W // 2, h // 3, D // 2 + 2), green), b.box((W // 2, 0, D // 2), (W // 2 + 10, 5, D // 2 + 12), STONE)
    elif kind == "circle":
        for i, (x, z, k) in enumerate(((.1, .15, 1), (.42, .05, .8), (.75, .15, .9), (.8, .65, .6), (.42, .75, 1), (.08, .65, .45))):
            x, z = round(W * x), round(D * z)
            b.box((x, 0, z), (x + 9, round(h * k), z + 8), OLD, up=STONE)
            if k == 1:
                b.box((x + 2, round(h * k), z + 2), (x + 7, round(h * k) + 5, z + 6), green)
    else:
        n = max(2, w // 2)
        for i in range(n + 1):                          # ribs of a fallen hall
            x = 3 + i * (W - 13) // n
            k = h - (i * 13) % max(9, h // 2)
            b.box((x, 0, 3), (x + 7, k, 10), OLD, up=STONE), b.box((x, 0, D - 10), (x + 7, max(6, k - 9), D - 3), OLD, up=STONE)
            if i % 2 == 0:
                b.box((x + 1, k - 6, 10), (x + 6, k - 1, D - 10), green)
        b.box((10, 0, 3), (W - 10, h // 4, 7), OLD, up=STONE), b.box((W // 3, 0, D // 3), (W // 3 + 16, 6, D // 3 + 14), STONE)
    return m


def lander():
    """The lost survey lander: a barrel hull broken in two, nose down."""
    m = Model("crash-site-spaceship", (16, 8), "none")
    b = m.part("hull")
    skin = P.plate("sage") + P.rivets("gun")
    b.cyl((20, 30, 64), 30, 88, skin, axis="x", cap=HULL + P.ring(None, None, 40, "worn", ("rubber", 0)))
    b.cyl((128, 24, 58), 24, 70, skin, axis="x", cap=HULL + P.ring(None, None, 30, "worn", ("rubber", 0)))
    b.cyl((198, 20, 58), 17, 22, P.plate("ochre"), axis="x", cap=P.plate("ochre", seam=0) + P.ring(None, None, 20, "glass", ("gun", 1)))
    for x in (34, 76, 140, 176):
        b.cyl((x, 32 if x < 120 else 26, 64 if x < 120 else 58), 31 if x < 120 else 25, 5, P.enamel(4), axis="x")
    for z in (22, 90):
        b.cyl((4, 14, z), 12, 40, PIPEWORK, axis="x", cap=PIPEWORK + P.ring(None, None, 18, "gun", ("coal", 0)))
    b.box((108, 0, 44), (128, 14, 80), P.spoil("earth")), b.box((112, 6, 50), (124, 26, 54), P.solid("rust", 1))
    b.box((216, 0, 36), (240, 9, 84), P.spoil("earth"))
    return m


def debris(name, w, d, virtual=False, m1="t1"):
    """Torn plate, a rib, a spilled pipe."""
    m = Model(name, (w, d), "none", virtual=virtual)
    b = m.part("heap")
    W, D = w * 16, d * 16
    b.box((2, 0, 3), (W * 5 // 8, 3, D - 3), P.plate("gun", 1, seam=0), up=P.scatter("iron", W * D // 60, w, "gun"))
    b.box((3, 3, 4), (W // 2, 6 + 2 * w, 7), P.plate(m1, 1, seam=0) + P.rivets("gun"))
    b.box((W // 2 - 1, 0, D // 3), (W - 3, 4, D // 3 + 4), P.barrel("rust", 1, False))
    b.box((W - 7, 0, D - 8), (W - 2, 5, D - 3), P.plate("worn", 1, seam=0))
    return m


def carcass():
    m = Model("kit-carcass", (1, 1), "none", virtual=True, overhang=True)
    b = m.part("shell")
    b.box((0, 0, 2), (16, 3, 17), P.shell("chitin", 1, 4)), b.box((3, 3, 5), (13, 5, 15), P.shell("chitin", 1, 4))
    b.box((1, 0, -2), (15, 4, 2), P.shell("bone", 1, 3))
    return m


def slag():
    m = Model("kit-slag", (3, 3), "none", virtual=True)
    m.part("trail").box((2, 0, 2), (46, 1, 46), P.pool("basalt", "coal"), only=("up",), solid=False)
    return m


def attractor():
    """An ancient mast that still draws lightning."""
    m = Model("fulgoran-ruin-attractor", (3, 3), "none")
    b = m.part("mast")
    b.box((6, 0, 6), (42, 8, 42), OLD, up=STONE), b.box((14, 8, 14), (34, 22, 34), OLD, up=STONE)
    b.box((20, 22, 20), (28, 64, 28), P.plate("scale", 2, seam=0) + P.vent(None, 4, 4, 30))
    for y, r in ((34, 12), (46, 9), (58, 7)):
        b.cyl((24, y, 24), r, 3, P.plate("rust", 1, seam=0))
    b.box((22, 64, 22), (26, 72, 26), P.solid("glow", 2), glow=True)
    return m


def models():
    out = [ruin("fulgoran-ruin-small", 2, 2, 16, "stub"), ruin("fulgoran-ruin-medium", 3, 2, 28, "arch"), ruin("fulgoran-ruin-stonehenge", 4, 3, 30, "circle"),
           ruin("fulgoran-ruin-big", 4, 3, 36, "hall"), ruin("fulgoran-ruin-huge", 6, 5, 48, "hall"), ruin("fulgoran-ruin-colossal", 7, 6, 62, "hall"),
           ruin("fulgoran-ruin-vault", 14, 8, 54, "hall"), ruin("fulgora-sunk-ruin-big", 5, 4, 14, "circle"), attractor(), lander(), carcass(), slag()]
    for n, w, d in (("big-1", 3, 2), ("big-2", 3, 3), ("medium-1", 3, 2), ("medium-2", 3, 2), ("medium-3", 2, 3), ("small-1", 2, 2), ("small-2", 2, 1)):
        out.append(debris("crash-site-spaceship-wreck-" + n, w, d))
    return out + [debris("kit-debris-%d" % n, n, n, True, "iron") for n in (1, 2, 3)]
