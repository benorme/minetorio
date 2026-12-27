"""Mining drill, lab, chemical plant, beacon."""
from kit import Model, anim
import painters as P


# ---- Kit: a bolted derrick over a pit in a yellow deck; the chute is the output (north) -
def mining_drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3})
    b = m.part("frame")
    for z in (4, 36):
        b.box((2, 0, z), (46, 2, z + 8), P.CONCRETE, up=P.PAD)
    b.box((15, 0, 15), (33, 1, 33), P.plain("soot", 0))             # the pit
    skirt = P.rows("iron", [1, 1, 1, 1, 0]) + P.rect(0, 0, 99, 1, "yellow", 2) + P.rect(0, 1, 99, 1, "yellow", 1)
    deck = P.plates("yellow")
    b.box((2, 2, 2), (46, 7, 15), skirt, up=deck)                   # deck, four pieces round the pit
    b.box((2, 2, 33), (46, 7, 46), skirt, up=deck + P.tier(2, "kit", 18, None, bar=(2, 5)))
    b.box((2, 2, 15), (15, 7, 33), skirt, up=deck)
    b.box((33, 2, 15), (46, 7, 33), skirt, up=deck)
    # derrick: four legs leaning to the crown
    for fx, fz, axis in ((10, 10, (1, 0, -1)), (38, 10, (1, 0, 1)), (10, 38, (-1, 0, -1)), (38, 38, (-1, 0, 1))):
        b.box((fx - 1, 7, fz - 1), (fx + 1, 48, fz + 1), P.angle(), rot=(axis, 19.5, (fx, 7, fz)))
        b.box((fx - 2, 7, fz - 2), (fx + 2, 8, fz + 2), P.plain("iron", 2))     # foot plate
    for y, a in ((20, 13), (33, 16)):                               # girts
        c = 48 - a
        b.box((a, y, a), (c, y + 2, a + 2), P.angle())
        b.box((a, y, c - 2), (c, y + 2, c), P.angle())
        b.box((a, y, a + 2), (a + 2, y + 2, c - 2), P.angle())
        b.box((c - 2, y, a + 2), (c, y + 2, c - 2), P.angle())
    b.box((18, 44, 18), (30, 49, 30), P.sheet("yellow", 1) + P.rect(None, 1, 4, 3, "iron", 0), up=P.plain("yellow", 1))    # crown block
    house = P.pressed("yellow", 6, rib=False)
    b.box((4, 7, 35), (16, 21, 45), house, south=house + P.louvres(None, 5, 8, 3, "iron", 0),
          east=house + P.tier(2, "kit", None, 4, bar=(1, 4), gap=1), up=P.plates("yellow", 6))      # motor house
    b.box((7, 21, 38), (9, 23, 40), P.plain("iron", 1))
    b.box((6, 26, 37), (10, 27, 41), P.plain("iron", 1), up=P.plain("iron", 2))        # lamp under a guard cap
    m.part("lamp").box((7, 23, 38), (9, 26, 40), P.lit("amber"), glow=True)
    with b.rotated("x", -9, (24, 7, 2)):                            # discharge chute, worn bright
        b.box((19, 7, 2), (29, 9, 15), P.plain("zinc", 1), up=P.cols("zinc", [1, 3, 3, 3, 3, 3, 3, 3, 3, 1]))
        for x in (18, 29):
            b.box((x, 7, 2), (x + 1, 12, 15), P.IRON)

    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-6, wave="tri"))
    head.box((20, 32, 20), (28, 38, 28), P.sheet("yellow", 1) + P.rect(0, -2, 99, 2, "iron", 1), up=P.plain("yellow", 1))  # rotary head
    head.box((23, 38, 23), (25, 46, 25), P.plain("iron", 1))
    pipe = m.part("pipe", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=720))
    pipe.box((22, 1, 22), (26, 34, 26), P.diagonal(("zinc", 3), ("zinc", 1), 2))
    return m


# ---- The intact module: Works finish standing on Wreck cribbing ------------------------
def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    for x in (3, 37):
        for z in (3, 37):
            b.box((x, 0, z), (x + 8, 6, z + 8), P.cribbing(), up=P.plain("timber", 1))
    white = P.enamel("white")
    shell = white + P.livery(3) + P.rect(0, 11, 99, 1, "white", 0)
    door = P.rect(17, 5, 1, 15, "white", 0) + P.rect(27, 5, 1, 15, "white", 0) + P.rect(17, 5, 11, 1, "white", 0) + P.rect(20, 7, 5, 3, "glass", 1)
    b.box((2, 6, 2), (46, 26, 34), shell, east=shell + P.slot(11, 12, 10, 5) + P.strip(11, 11, 10, 1), south=white, north=shell + door)
    b.box((3, 26, 3), (45, 27, 33), P.plain("white", 1), up=P.plain("white", 2) + P.rect(None, 0, 1, 99, "white", 1))   # eased roof
    b.box((2, 6, 34), (46, 14, 46), white, south=white + P.strip(None, -2, 40, 1))      # sill, a light under it
    dark = P.plain("glass", 0)
    cheek = P.sheet("white", 1)
    b.box((2, 14, 34), (46, 18, 42), dark, east=cheek, west=cheek)  # stepped console behind the glass
    b.box((2, 18, 34), (46, 22, 38), dark, east=cheek, west=cheek)
    b.box((2, 26, 34), (46, 27, 51), P.plain("white", 1), up=P.glass(3), rot=("x", 45, (24, 26, 34)))
    unit = P.GRAPHITE + P.louvres(None, 1, 8, 2, "graphite", 0)
    b.box((5, 27, 5), (19, 32, 15), unit, up=P.plain("graphite", 2) + P.disc(None, None, 8, "graphite", 0))     # air unit
    b.box((41, 27, 5), (42, 41, 6), P.plain("zinc", 2))             # whip mast
    m.part("tip").box((41, 41, 5), (42, 42, 6), P.lit("cyan", 1), glow=True)
    fan = m.part("fan", anim=anim("spin", (12, 0, 10), (0, 1, 0), "work", scale=720))
    fan.box((8, 32, 9), (16, 33, 11), P.plain("zinc", 1))
    drawer = m.part("drawer", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=3, wave="tri"))
    drawer.box((42, 10, 14), (47, 13, 22), P.sheet("zinc", 2), east=P.sheet("zinc", 2) + P.rect(None, 1, 4, 1, "iron", 1))
    return m


# ---- Kit: a column and a stirred reactor on a bunded skid ------------------------------
def chemical_plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3})
    b = m.part("skid")
    for z in (4, 36):
        b.box((2, 0, z), (46, 2, z + 8), P.CONCRETE, up=P.PAD)
    b.box((2, 2, 2), (46, 6, 46), P.bolted(), up=P.grating())
    kerb = P.pressed("green", 8, rib=False, bolts=False)
    b.box((2, 6, 2), (46, 10, 4), kerb, up=P.plain("green", 2))
    b.box((2, 6, 44), (46, 10, 46), kerb, up=P.plain("green", 2))
    b.box((2, 6, 4), (4, 10, 44), kerb, up=P.plain("green", 2))
    b.box((44, 6, 4), (46, 10, 44), kerb, up=P.plain("green", 2))
    for x in (5, 37):                                               # ports: x 8 and x 40, north and south
        b.box((x, 2, 0), (x + 6, 8, 2), P.flange(), north=P.pipe_end())
        b.box((x, 2, 46), (x + 6, 8, 48), P.flange(), south=P.pipe_end())
    body = P.vessel("green", hoops=(5, 13))
    sight = body + P.rect(None, 6, 4, 8, "iron", 0) + P.strip(None, 7, 2, 6, "reagent")
    b.cyl((32, 6, 32), 12, 20, body, cap=P.plain("green", 1), south=sight)      # reactor
    b.cyl((32, 26, 32), 10, 2, P.plain("green", 1), cap=P.plain("green", 2) + P.disc(None, None, 20, "iron", 1, hole=17))
    b.box((29, 28, 29), (35, 32, 35), P.IRON, up=P.plain("iron", 2))            # gearbox
    b.box((30, 33, 30), (34, 39, 34), P.stripes(("green", 0), ("green", 1), 2, vertical=True), up=P.plain("green", 2))  # motor
    b.cyl((12, 6, 12), 7, 40, P.vessel("green", hoops=(3, 11, 19, 27, 35)), cap=P.plain("green", 2))    # column
    b.cyl((12, 36, 12), 9, 2, P.plain("zinc", 1), cap=P.grating("zinc"))        # platform collar
    b.box((11, 46, 11), (13, 51, 13), P.plain("zinc", 1))
    b.box((10, 51, 10), (14, 52, 14), P.plain("zinc", 2))
    b.box((11, 6, 19), (14, 36, 20), P.ladder())
    ew, ns = P.pipe_top(False), P.pipe_top(True)
    b.box((19, 30, 10), (34, 34, 14), P.pipe_side(), up=ew)         # bridge pipe: column to reactor lid
    b.box((30, 30, 14), (34, 34, 26), P.pipe_side(), up=ns)
    b.box((30, 28, 22), (34, 30, 26), P.plain("zinc", 1))
    b.box((6, 6, 32), (14, 13, 40), P.IRON, up=P.plain("iron", 2) + P.disc(None, None, 4, "zinc", 2))     # pump
    b.box((6, 6, 24), (13, 12, 32), P.stripes(("green", 0), ("green", 1), 2), up=P.plain("green", 2))    # its motor
    cab = P.IRON + P.rect(None, 2, 1, 10, "iron", 0)
    b.box((36, 6, 6), (42, 20, 11), cab, south=cab + P.emit(P.px(1, 3, "amber", 0)) + P.emit(P.px(1, 5, "reagent", 0)), up=P.plain("iron", 2))
    b.box((37, 23, 6), (41, 24, 10), P.plain("iron", 1), up=P.plain("iron", 2))
    m.part("lamp").box((38, 20, 7), (40, 23, 9), P.lit("amber"), glow=True)
    disc = m.part("coupling", anim=anim("spin", (32, 0, 32), (0, 1, 0), "work", scale=720))
    disc.box((30, 32, 30), (34, 33, 34), P.cols("zinc", [3, 3, 1, 1]))
    return m


# ---- Works: a scanner bar on a stepped mast --------------------------------------------
def beacon():
    m = Model("beacon", (3, 3), "none", pose={"work": .125})
    b = m.part("body")
    b.box((3, 0, 3), (45, 1, 45), P.plain("graphite", 0))
    side = P.GRAPHITE + P.louvres(None, 2, 14, 3, "graphite", 0)
    drawers = P.GRAPHITE
    for x in (6, 26):
        drawers = drawers + P.rect(x, 1, 12, 5, "zinc", 0) + P.rect(x + 1, 2, 10, 3, "plate", 0) + P.strip(x + 2, 3, 3, 1, "uv")
    roof = P.plain("graphite", 1) + P.rect(2, 2, 40, 40, "violet", 1) + P.ring(8, "uv", 0, glow=True)
    b.box((2, 1, 2), (46, 8, 46), side, south=drawers, up=roof)
    b.box((19, 8, 19), (29, 20, 29), P.GRAPHITE, up=P.plain("graphite", 2))
    violet = P.enamel("violet")
    b.box((20, 20, 20), (28, 34, 28), violet + P.strip(0, -1, 99, 1, "uv"), up=P.plain("violet", 2))
    b.box((21, 34, 21), (27, 44, 27), P.GRAPHITE + P.strip(0, -1, 99, 1, "uv"))
    head = m.part("head", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=360))
    head.box((21, 44, 21), (27, 47, 27), P.GRAPHITE)
    bar = P.sheet("graphite", 1, 2, 1)
    head.box((6, 47, 22), (42, 51, 26), bar, south=bar + P.strip(None, 1, 30, 2, "uv"), up=P.plain("violet", 1) + P.rect(0, 0, 99, 1, "violet", 2))
    return m


def models():
    return [mining_drill(), lab(), chemical_plant(), beacon()]
