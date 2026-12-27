"""Process plant: vessels, columns, crucibles, rotors. Each machine is the
thing it does, standing on a common skid with common ports and feed slots."""
from tp_art import paint as P
from tp_art.kit import FIT, PIPEWORK, DARK, DECK, HULL, SLATE, STEEL, band, hot_ports, lamp, plinth, ports, slot, stack
from tp_art.model import Model, anim


def vessel(p, x, z, r, y0, y1, m="iron", tier=None, dome=True):
    """Pressure vessel: shell, hoop, domed lid."""
    p.cyl((x, y0, z), r, y1 - y0, P.barrel(m))
    if tier:
        p.cyl((x, y1 - 8, z), r + 1, 3, P.enamel(tier), cap=P.solid("t%d" % tier, 3))
    if dome:
        p.cyl((x, y1, z), r - 2, 2, HULL if m == "iron" else P.plate(m, seam=0))
        p.cyl((x, y1 + 2, z), max(2, r - 5), 2, FIT)


def pipe_run(p, pts, r=2, m="rust"):
    """Axis-aligned pipe through a list of points, with elbow blocks."""
    for a, b in zip(pts, pts[1:]):
        k = [i for i in range(3) if a[i] != b[i]][0]
        lo = [min(a[i], b[i]) - (r if i != k else -r) for i in range(3)]
        hi = [max(a[i], b[i]) + (r if i != k else -r) for i in range(3)]
        if hi[k] > lo[k]:
            p.box(lo, hi, P.barrel(m, vertical=k == 1))
    for q in pts:
        p.box([v - r for v in q], [v + r for v in q], P.plate(m, seam=0))


def chemical():
    m = Model("chemical-plant", (3, 3), "none")
    b = m.part("skid")
    plinth(b, 3, 3)
    slot(b, 4, 4, 44, 44)
    b.box((4, 4, 4), (44, 8, 44), STEEL)
    b.box((4, 16, 4), (44, 19, 44), P.enamel(2), up=DECK)
    vessel(b, 15, 15, 9, 19, 42, "sage")
    vessel(b, 34, 16, 8, 19, 36, "ochre")
    vessel(b, 24, 34, 9, 19, 32, "iron")
    pipe_run(b, [(15, 48, 15), (34, 48, 15), (34, 42, 15)])
    pipe_run(b, [(34, 28, 26), (34, 28, 34), (33, 28, 34)])
    b.box((38, 19, 34), (43, 30, 42), DARK + P.spot(None, 2, "t2", 2) + P.vent(None, 5, 3, 4))
    ports(b, 3, 3, "N-1 N1 S-1 S1", 4)
    m.rotor("stirrer", 24, 36, 34, 7, 2, speed=120)
    return m


def refinery():
    """Three fractionating columns by height, a furnace, and a flare."""
    m = Model("oil-refinery", (5, 5), "none")
    b = m.part("plant")
    plinth(b, 5, 5)
    for x, z, r, h in ((22, 24, 11, 92), (50, 22, 9, 70), (22, 56, 8, 52)):
        b.cyl((x, 4, z), r + 2, 5, P.ashlar())
        vessel(b, x, z, r, 9, h, "iron", 2)
        for y in range(22, h - 14, 14):                 # tray hoops with walkway rims
            b.cyl((x, y, z), r + 1, 2, P.plate("gun", seam=0))
    b.box((40, 4, 42), (74, 24, 72), P.brick("brick", ("coal", 1)), up=DECK,       # pre-heater
          south=P.brick("brick", ("coal", 1)) + P.arch(5, 1, 10, 12) + P.arch(-6, 1, 10, 12))
    stack(b, 64, 46, 6, 24, 58, "gun", "conc")
    b.box((66, 4, 8), (70, 100, 12), P.barrel("iron"))                            # flare
    b.box((65, 100, 7), (71, 103, 13), FIT)
    b.box((66, 103, 8), (70, 108, 12), P.solid("glow", 3), glow=True)
    pipe_run(b, [(35, 62, 24), (42, 62, 24)]), pipe_run(b, [(22, 40, 38), (22, 40, 46)])
    pipe_run(b, [(50, 40, 33), (50, 40, 56), (50, 26, 56)])
    pipe_run(b, [(32, 16, 56), (38, 16, 56)])
    b.box((8, 4, 68), (28, 14, 76), P.plate("worn", seam=0) + P.windows("water", 3, 3, 3, 3, 3))
    ports(b, 5, 5, "N-2 N0 N2 S-1 S1", 8)
    return m


def centrifuge():
    """An armoured bowl; three sealed pots whirl on the rotor above it."""
    m = Model("centrifuge", (3, 3), "none")
    b = m.part("bowl")
    plinth(b, 3, 3)
    slot(b, 4, 4, 44, 44)
    b.box((4, 4, 4), (44, 8, 44), STEEL)
    b.box((4, 16, 4), (44, 19, 44), P.enamel(3), up=DECK)
    b.cyl((24, 19, 24), 19, 10, STEEL + P.rivets(), cap=P.plate("gun", seam=0) + P.ring(None, None, 30, "leaf", ("gun", 0), 2))
    for x, z in ((5, 5), (39, 5), (5, 39), (39, 39)):
        b.box((x, 19, z), (x + 4, 34, z + 4), P.plate("worn", seam=0), up=P.plate("t3", seam=0))
    r = m.part("rotor", anim=anim("spin", (24, 0, 24), (0, -1, 0), "work", scale=720))
    r.cyl((24, 29, 24), 4, 14, P.barrel("worn"))
    for dx, dz in ((0, -11), (-11, 0), (11, 0), (0, 11)):
        x, z = 24 + dx, 24 + dz
        r.box((x - 4, 31, z - 4), (x + 4, 42, z + 4), HULL + P.panel(None, 3, 4, 5, "leaf", 3))
        r.box((min(24, x) + (4 if dx else -1), 35, min(24, z) + (4 if dz else -1)),
              (max(24, x) - (4 if dx else -1), 38, max(24, z) - (4 if dz else -1)), DARK)
    return m


def foundry():
    """Ladle, runner and casting wheel: hot metal goes in high and out low."""
    m = Model("foundry", (5, 5), "none")
    b = m.part("house")
    plinth(b, 5, 5, 4)
    slot(b, 4, 4, 76, 76, m="basalt")
    b.box((4, 4, 4), (76, 8, 76), P.crag("basalt"))
    b.box((4, 16, 4), (76, 24, 76), P.brick("basalt", ("basalt", 0)), up=P.deck("basalt"))
    band(b, 4, 4, 76, 76, 18, 4)
    b.cyl((26, 24, 28), 19, 24, P.brick("brick", ("coal", 1)))
    b.cyl((26, 48, 28), 20, 4, P.plate("conc", seam=0), cap=P.plate("conc", seam=0) + P.ring(None, None, 30, "gun"))
    b.cyl((26, 52, 28), 13, 1, P.solid("glow", 2), cap=P.embers(), glow=True)
    b.box((44, 24, 24), (50, 34, 32), P.plate("conc", seam=0), up=P.embers())      # runner
    b.box((50, 24, 25), (54, 29, 31), P.solid("glow", 2), up=P.embers(), glow=True)
    stack(b, 8, 58, 9, 24, 66, "basalt", "worn")
    stack(b, 24, 62, 7, 24, 54, "basalt", "worn")
    b.box((58, 24, 8), (72, 38, 22), DARK + P.vent(None, 3, 8, 7))
    ports(b, 5, 5, "N-1 N1 S-1 S1", 8)
    w = m.rotor("wheel", 58, 25, 54, 16, 4, "iron", speed=40)
    for dx, dz in ((0, -9), (9, 0), (0, 9), (-9, 0)):   # moulds riding the wheel
        w.box((56 + dx, 29, 52 + dz), (60 + dx, 31, 56 + dz), P.solid("glow", 2), glow=True)
    return m


def magnetics():
    """A levitating ring turning between four wound poles."""
    m = Model("electromagnetic-plant", (4, 4), "none")
    b = m.part("frame")
    plinth(b, 4, 4)
    slot(b, 4, 4, 60, 60)
    b.box((4, 4, 4), (60, 8, 60), STEEL)
    b.box((4, 16, 4), (60, 22, 60), STEEL + P.rivets(), up=DECK)
    band(b, 4, 4, 60, 60, 18, 3)
    for x in (7, 43):
        for z in (7, 43):
            b.box((x, 22, z), (x + 14, 25, z + 14), DARK)
            b.cyl((x + 7, 25, z + 7), 6, 21, P.coil("raw"))
            b.cyl((x + 7, 46, z + 7), 5, 3, FIT)
            b.box((x + 5, 49, z + 5), (x + 9, 54, z + 9), P.solid("conc", 2), up=P.solid("conc", 3))
    b.cyl((32, 22, 32), 9, 8, P.plate("gun", seam=0), cap=DARK + P.ring(None, None, 12, "raw"))
    ports(b, 4, 4, "W0.5 E-0.5 S0.5 N-0.5", 8)
    r = m.part("ring", anim=anim("spin", (32, 0, 32), (0, 1, 0), "work", scale=300))
    for lo, hi in (((22, 34, 22), (42, 38, 26)), ((22, 34, 38), (42, 38, 42)), ((22, 34, 26), (26, 38, 38)), ((38, 34, 26), (42, 38, 38))):
        r.box(lo, hi, P.plate("t3", seam=0))
    r.box((29, 33, 29), (35, 39, 35), P.solid("glow", 2), glow=True)
    return m


def cryo():
    """Insulated dewars in a cold frame, one big condenser fan."""
    m = Model("cryogenic-plant", (5, 5), "none")
    b = m.part("frame")
    plinth(b, 5, 5)
    slot(b, 4, 4, 76, 76)
    b.box((4, 4, 4), (76, 8, 76), P.plate("sage"))
    b.box((4, 16, 4), (76, 24, 76), P.plate("sage") + P.rivets("iron"), up=DECK)
    band(b, 4, 4, 76, 76, 18, 4)
    for x, z, h in ((19, 19, 60), (61, 19, 52), (19, 61, 46)):
        b.cyl((x, 24, z), 12, h - 24, P.barrel("frost", 1))
        b.cyl((x, h - 10, z), 13, 3, P.enamel(4), cap=P.solid("t4", 3))
        b.cyl((x, h, z), 10, 3, P.plate("sage", seam=0))
        b.cyl((x, h + 3, z), 4, 4, FIT)
    pipe_run(b, [(19, 40, 34), (19, 40, 46)], 2, "iron"), pipe_run(b, [(34, 40, 19), (46, 40, 19)], 2, "iron")
    b.cyl((56, 24, 56), 19, 12, P.fins("iron", True), cap=P.plate("iron", seam=0) + P.ring(None, None, 34, "gun", ("rubber", 0)))
    ports(b, 5, 5, "S-2 S0 S2 N-2 N0 N2", 8)
    f = m.part("fan", anim=anim("spin", (56, 0, 56), (0, -1, 0), "work", scale=540))
    f.box((53, 36, 53), (59, 40, 59), FIT)
    f.box((41, 37, 54), (53, 38, 58), P.plate("sage", seam=0)), f.box((59, 37, 54), (71, 38, 58), P.plate("sage", seam=0))
    f.box((54, 37, 41), (58, 38, 53), P.plate("sage", seam=0)), f.box((54, 37, 59), (58, 38, 71), P.plate("sage", seam=0))
    return m


def biochamber():
    """A culture tank in a timber cradle, with a planted top."""
    m = Model("biochamber", (3, 3), "none")
    b = m.part("cradle")
    b.box((1, 0, 1), (47, 4, 47), P.planks())
    slot(b, 4, 4, 44, 44, m="wood")
    b.box((4, 4, 4), (44, 8, 44), P.planks())
    b.box((4, 16, 4), (44, 19, 44), P.enamel(3), up=P.planks())
    b.cyl((24, 19, 24), 17, 18, P.glazed("scrub", 1), cap=P.glazed("scrub", 1))
    b.cyl((24, 26, 24), 18, 2, FIT)
    b.cyl((24, 37, 24), 13, 3, P.plate("scrub", seam=0), cap=P.leaves("scrub"))
    for x, z in ((3, 3), (39, 3), (3, 39), (39, 39)):
        b.box((x, 19, z), (x + 6, 41, z + 6), P.planks(vertical=True), up=FIT)
    b.box((16, 40, 17), (22, 49, 23), P.leaves("leaf", 1)), b.box((26, 40, 24), (31, 46, 29), P.leaves("leaf", 2))
    ports(b, 3, 3, "N-1 N1 S-1 S1", 4)
    s = m.part("float", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.4, wave="tri"))
    s.box((28, 39, 14), (33, 43, 19), P.solid("glow", 2), glow=True)
    return m


def recycler():
    """A hopper over two toothed rollers; shreds leave by the north chute."""
    m = Model("recycler", (2, 4), "none")
    b = m.part("hopper")
    plinth(b, 2, 4)
    b.box((3, 4, 14), (29, 20, 62), STEEL + P.rivets(), east=STEEL + P.vent(6, 5, 12, 7), west=STEEL + P.vent(6, 5, 12, 7), up=P.solid("rubber", 0))
    band(b, 3, 14, 29, 62, 16, 3)
    for lo, hi in (((2, 20, 13), (30, 30, 17)), ((2, 20, 59), (30, 30, 63)), ((2, 20, 17), (6, 30, 59)), ((26, 20, 17), (30, 30, 59))):
        b.box(lo, hi, P.hazard("t3"), up=HULL)
    b.box((3, 4, 2), (17, 8, 14), DARK, up=P.solid("iron", 1) + P.glyph(("...##...", "..####..", ".##..##."), "worn", 2, shade=False))
    b.box((3, 8, 2), (4, 13, 14), HULL), b.box((16, 8, 2), (17, 13, 14), HULL)
    b.box((19, 4, 3), (29, 16, 14), DARK + P.spot(None, 2, "glow", 2) + P.vent(None, 6, 6, 4))
    for x, way in ((11, 1), (21, -1)):
        r = m.part("roller%d" % x, anim=anim("spin", (x, 24, 0), (0, 0, way), "work", scale=200))
        r.box((x - 3, 21, 18), (x + 3, 27, 58), P.plate("gun", seam=0))
        for i, z in enumerate(range(20, 56, 6)):
            r.box((x - 5, 23, z), (x - 3, 25, z + 3), FIT), r.box((x + 3, 23, z + 2), (x + 5, 25, z + 5), FIT)
    return m


def crusher():
    """A swinging jaw driven by a flywheel."""
    m = Model("crusher", (2, 3), "none")
    b = m.part("frame")
    plinth(b, 2, 3)
    slot(b, 2, 2, 30, 46, 3)
    b.box((2, 4, 2), (30, 8, 46), STEEL)
    b.box((2, 16, 2), (30, 20, 46), P.enamel(2), up=DECK)
    b.box((3, 20, 4), (8, 38, 30), HULL + P.rivets()), b.box((24, 20, 4), (29, 38, 30), HULL + P.rivets())
    b.box((8, 20, 4), (24, 34, 9), P.fins("iron"))
    b.box((8, 20, 9), (24, 22, 30), P.spoil("stone"))
    b.box((10, 20, 34), (22, 30, 45), DARK + P.vent(None, 3, 6, 5))
    j = m.part("jaw", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=7, rate=1.5, wave="tri"))
    j.box((9, 23, 21), (23, 36, 26), P.fins("worn"))
    m.rotor("wheel", 29, 30, 38, 8, 2, "rust", axis="x", speed=540)
    return m


def heat_pipe():
    """Same mask as pipes: a wound copper bar on ceramic feet."""
    m = Model("heat-pipe", (1, 1), "pipe")
    bar = P.coil("rust", 3)
    for n, bit, lo, hi in (("n", 1, (5, 3, 0), (11, 8, 5)), ("e", 2, (11, 3, 5), (16, 8, 11)), ("s", 4, (5, 3, 11), (11, 8, 16)), ("w", 8, (0, 3, 5), (5, 8, 11))):
        v = n in "ew"
        m.part("arm_" + n, shapes=[s for s in range(16) if s & bit]).box(lo, hi, P.coil(vertical=True), up=P.coil(vertical=v))
    b = m.part("core")
    b.box((5, 2, 5), (11, 9, 11), PIPEWORK, up=PIPEWORK + P.spot(None, None, "glow", 2))
    b.box((4, 0, 4), (12, 2, 12), P.plate("conc", seam=0))
    return m


def reactor():
    """A sunken core under a rod deck, braced by a containment ring."""
    m = Model("nuclear-reactor", (5, 5), "none")
    b = m.part("containment")
    b.box((1, 0, 1), (79, 6, 79), P.plate("stone") + P.rivets("iron"), up=P.plate("stone"))
    b.cyl((40, 6, 40), 35, 22, P.plate("stone") + P.rivets("iron"))
    b.cyl((40, 20, 40), 36, 3, P.enamel(3), cap=P.solid("t3", 3))
    b.cyl((40, 28, 40), 29, 6, P.plate("gun", seam=0), cap=DECK)
    b.cyl((40, 34, 40), 21, 3, FIT)
    b.cyl((40, 37, 40), 18, 1, P.solid("acid", 1), cap=P.solid("acid", 1) + P.ring(None, None, 34, "acid", ("acid", 2), 1))
    for i in range(3):                                  # control rods
        for j in range(3):
            x, z = 29 + i * 11, 29 + j * 11
            h = (46, 52, 48, 54, 58, 50, 47, 53, 46)[i * 3 + j]
            b.box((x - 2, 38, z - 2), (x + 2, h, z + 2), P.barrel("iron", 3), up=P.plate("gun", seam=0))
    for x, z in ((5, 5), (65, 5), (5, 65), (65, 65)):   # vent towers
        b.box((x, 6, z), (x + 10, 36, z + 10), P.fins("iron", False), up=P.solid("coal", 0))
        b.box((x - 1, 36, z - 1), (x + 11, 39, z + 11), P.plate("iron", seam=0), up=HULL + P.panel(None, None, 8, 8, "coal", 0))
    hot_ports(b, 5, 5, "N-2 N0 N2 E-2 E0 E2 S-2 S0 S2 W-2 W0 W2", 7)
    return m


def exchanger():
    """The boiler's big brother: a tube bundle over a heat bus."""
    m = Model("heat-exchanger", (3, 2), "none")
    b = m.part("body")
    b.box((3, 0, 2), (45, 5, 31), DARK, up=DECK)
    b.box((8, 5, 18), (40, 14, 30), P.coil(vertical=True), up=P.coil(vertical=True))
    for y, z in ((12, 5), (12, 13), (20, 5), (20, 13)):
        b.round((5, y, z), (43, y + 8, z + 8), [(2, 0), (0, 2)], P.barrel("iron", vertical=False), axis="x", cap=HULL + P.ring(None, None, 4, "worn"))
    for x in (9, 34):
        b.box((x, 10, 3), (x + 5, 30, 23), P.enamel(3))
    b.box((20, 28, 8), (28, 36, 16), P.barrel("worn"), up=FIT + P.ring(None, None, 4, "gun"))
    ports(b, 3, 2, "W0.5 E0.5 N0", 3)
    hot_ports(b, 3, 2, "S0", 3)
    return m


def turbine():
    """Casing in three rising stages, a spinning shaft, a wound dynamo."""
    m = Model("steam-turbine", (3, 5), "none")
    b = m.part("casing")
    b.box((3, 0, 3), (45, 6, 77), SLATE + P.rivets(), up=DECK)
    for z, n, r in ((8, 10, 10), (18, 10, 13), (28, 14, 16)):
        b.cyl((24, 24, z), r, n, P.plate("iron", seam=0) + P.rivets(), axis="z", cap=HULL + P.ring(None, None, 14, "iron", ("gun", 1)))
    b.cyl((24, 24, 26), 17, 3, P.enamel(3), axis="z"), b.cyl((24, 24, 38), 17, 2, P.enamel(3), axis="z")
    b.box((10, 6, 10), (38, 13, 40), DARK)
    b.cyl((24, 22, 54), 13, 18, P.coil(vertical=True), axis="z", cap=HULL + P.ring(None, None, 16, "rust", ("gun", 1)))
    b.box((12, 6, 55), (36, 12, 71), DARK)
    b.box((7, 6, 44), (13, 22, 50), FIT), b.box((35, 6, 44), (41, 22, 50), FIT)
    pipe_run(b, [(8, 10, 14), (8, 34, 14), (18, 34, 14)])
    ports(b, 3, 5, "N0 S0", 5)
    s = m.part("shaft", anim=anim("spin", (24, 23, 0), (0, 0, 1), "work", scale=720))
    s.box((21, 20, 42), (27, 26, 54), P.barrel("iron", 3, vertical=False))
    s.box((16, 21, 45), (32, 25, 49), P.plate("rust", seam=0)), s.box((22, 15, 45), (26, 21, 49), PIPEWORK), s.box((22, 25, 45), (26, 31, 49), PIPEWORK)
    return m


def heating_tower():
    m = Model("heating-tower", (3, 3), "none")
    b = m.part("tower")
    b.box((1, 0, 1), (47, 6, 47), P.ashlar(), up=P.ashlar())
    slot(b, 5, 5, 43, 43, m="conc")
    b.box((5, 6, 5), (43, 8, 43), P.ashlar())
    b.cyl((24, 16, 24), 18, 24, P.brick("brick", ("coal", 1)), south=P.brick("brick", ("coal", 1)) + P.arch(None, -1, 12, 14))
    b.cyl((24, 34, 24), 19, 3, P.enamel(3), cap=P.solid("t3", 3))
    b.cyl((24, 40, 24), 14, 16, P.brick("brick", ("coal", 1)))
    b.cyl((24, 56, 24), 16, 4, P.plate("conc", seam=0), cap=P.plate("conc", seam=0) + P.ring(None, None, 24, "gun"))
    b.cyl((24, 60, 24), 10, 1, P.solid("glow", 2), cap=P.embers(), glow=True)
    hot_ports(b, 3, 3, "N0 E0 S0 W0", 6)
    return m


def fusion_reactor():
    """A torus on its side, wound with field coils, one bright seam."""
    m = Model("fusion-reactor", (6, 6), "none")
    b = m.part("torus")
    plinth(b, 6, 6)
    b.cyl((48, 4, 48), 41, 12, STEEL + P.rivets(), cap=DECK)
    b.cyl((48, 16, 48), 38, 14, P.plate("sage", seam=0), cap=P.plate("sage", seam=0) + P.ring(None, None, 48, "iron", ("rubber", 0)))
    b.cyl((48, 21, 48), 39, 4, P.enamel(4), cap=P.solid("t4", 3))
    b.cyl((48, 30, 48), 9, 12, P.coil(), cap=FIT)
    for x, z in ((40, 5), (40, 73), (5, 40), (73, 40), (14, 14), (66, 14), (14, 66), (66, 66)):
        b.box((x, 12, z), (x + 16, 38, z + 16 if z < 80 else 91), P.coil(vertical=True), up=PIPEWORK + P.rivets("worn", 0))
    ports(b, 6, 6, "S-1.5 S1.5 N-1.5 N1.5 W-1.5 W1.5 E-1.5 E1.5", 9)
    r = m.part("plasma", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=180))
    for lo, hi in (((28, 31, 28), (68, 34, 32)), ((28, 31, 64), (68, 34, 68)), ((28, 31, 32), (32, 34, 64)), ((64, 31, 32), (68, 34, 64))):
        r.box(lo, hi, P.solid("glow", 2), glow=True)
    return m


def fusion_generator():
    m = Model("fusion-generator", (3, 5), "none")
    b = m.part("body")
    b.box((3, 0, 3), (45, 6, 77), SLATE + P.rivets(), up=DECK)
    b.cyl((24, 22, 8), 15, 64, P.plate("sage") + P.rivets("iron"), axis="z", cap=P.plate("sage", seam=0) + P.ring(None, None, 18, "raw", ("gun", 1)))
    for z in (12, 26, 48, 62):
        b.cyl((24, 22, z), 17, 6, P.coil(), axis="z") if z in (26, 48) else b.cyl((24, 22, z), 16, 4, P.enamel(4), axis="z")
    b.box((22, 37, 32), (26, 39, 48), P.solid("glow", 2), glow=True)
    b.box((10, 6, 10), (38, 10, 70), DARK)
    ports(b, 3, 5, "N-1 N0 N1 S-1 S1 W0 E0 W-1 E-1", 5)
    return m


def burner_generator():
    m = Model("burner-generator", (3, 5), "none")
    b = m.part("body")
    b.box((3, 0, 3), (45, 6, 77), P.ashlar(), up=P.ashlar())
    b.box((8, 6, 44), (40, 28, 74), P.brick("brick", ("coal", 1)), up=P.ashlar(), south=P.brick("brick", ("coal", 1)) + P.arch(None, -1, 14, 14))
    band(b, 8, 44, 40, 74, 22, 1)
    stack(b, 28, 48, 7, 28, 54, "gun", "conc")
    b.cyl((24, 20, 8), 13, 28, P.coil(vertical=True), axis="z", cap=HULL + P.ring(None, None, 16, "rust", ("gun", 1)))
    b.box((12, 6, 10), (36, 11, 34), DARK)
    m.rotor("fan", 24, 20, 38, 11, 3, axis="z", speed=360)
    return m


def models():
    return [chemical(), refinery(), centrifuge(), foundry(), magnetics(), cryo(), biochamber(), recycler(), crusher(), heat_pipe(),
            reactor(), exchanger(), turbine(), heating_tower(), fusion_reactor(), fusion_generator(), burner_generator()]
