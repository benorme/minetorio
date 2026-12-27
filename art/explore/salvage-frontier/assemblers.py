"""Assemblers: a bed and a travelling bridge (a gantry machine).

Skeleton, the same in all three: a low blue bed with a bare work plate, rails
down its east and west edges, a slender bridge spanning east-west that travels
north-south along them, and a head that travels along the bridge and plunges.
The bridge is authored at the north end of its travel (centre z = ZC) and
slides south with `work`.
"""
from kit import Model, anim
import painters as P

ZC = 10
POSE = {"work": .04}


def _moving(m, travel=22):
    bridge = m.part("bridge", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=travel, wave="tri"))
    head = m.part("head", parent="bridge", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=14, offset=-7, rate=3, wave="tri"))
    tool = m.part("tool", parent="head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-5, rate=7, wave="tri"))
    return bridge, head, tool


# ---- Wreck: a hull-plate bench, a trestle of scaffold tube and one hull rib -----------
def assembler_1():
    m = Model("assembling-machine-1", (3, 3), "none", pose=POSE)
    bed = m.part("bed")
    for z in (5, 22, 39):
        bed.box((2, 0, z), (46, 3, z + 4), P.TIMBER)                # sleepers
    bed.box((4, 3, 4), (44, 8, 44), P.IRON)                         # bench frame
    top = (P.brushed("blue", P.hull(3, rivets=False), bare=2, side="bottom", fade=1, seed=5)      # sun-faded all over
           + P.rect(13, 0, 1, 39, "blue_f", 0) + P.rect(29, 0, 1, 39, "blue_f", 0)                # the plate seams under the paint
           + P.rect(15, 15, 12, 10, "hull", 2) + P.tier(1, "wreck", 34, 26))                      # a bare work plate
    bed.box((3, 8, 3), (45, 10, 45), P.hull(1), up=top)
    for x in (4, 42):
        bed.box((x, 10, 2), (x + 2, 12, 46), P.tube())              # rails
    bed.box((20, 10, 20), (28, 13, 26), P.IRON, up=P.plain("iron", 2) + P.rect(None, None, 4, 2, "iron", 0))   # jig
    cover = P.rect(0, 0, 99, 2, "canvas", 1) + P.rect(0, 2, 99, 1, "canvas", 0)
    bed.box((8, 10, 36), (18, 16, 43), P.TIMBER + cover, up=P.plain("canvas", 2) + P.rect(0, 3, 99, 1, "iron", 1))   # tool crate under canvas

    br, head, tool = _moving(m)
    for a in (17, -17):                                             # west: an A-frame
        br.box((4, 12, ZC - 1), (6, 40, ZC + 1), P.tube(), rot=("x", a, (5, 40, ZC)))
    br.box((6, 24, ZC - 6), (8, 26, ZC + 6), P.tube())              # tie, clamped to the side of the legs
    for z in (ZC - 10, ZC + 6):
        br.box((3, 11, z), (7, 14, z + 4), P.coupler())             # its shoes on the rail
    br.box((41, 14, ZC - 3), (45, 37, ZC + 3), P.hull(2), east=P.hull(2) + P.livery(5))    # east: one hull rib
    br.box((40, 11, ZC - 6), (46, 14, ZC + 10), P.IRON)             # its truck
    br.box((42, 13, ZC + 7), (44, 31, ZC + 9), P.tube(), rot=("x", -19, (43, 13, ZC + 8)))
    iron = P.sheet("iron", 1)
    br.box((2, 37, ZC - 2), (46, 40, ZC + 2), P.brushed("blue", iron, bare=5, side="right", fade=0, seed=2),
           north=P.brushed("blue", iron, bare=5, side="left", fade=0, seed=2),
           up=P.brushed("blue", P.plain("iron", 2), bare=5, side="right", fade=.6, seed=2, lift=False),
           rot=("z", -3, None))
    br.box((36, 31, ZC + 2), (37, 37, ZC + 3), P.plain("iron", 0))  # wire
    br.box((35, 30, ZC + 1), (38, 31, ZC + 4), P.plain("iron", 1))  # tin shade
    m.part("bulb", parent="bridge").box((36, 28, ZC + 2), (37, 30, ZC + 3), P.lit("bulb"), glow=True)

    head.box((21, 35, ZC - 3), (27, 37, ZC + 3), P.IRON)            # trolley
    tool.box((23, 24, ZC - 1), (25, 35, ZC + 1), P.stripes(("zinc", 2), ("zinc", 0), 2))    # chain
    tool.box((21, 18, ZC - 3), (27, 24, ZC + 3), P.sheet("iron", 1), up=P.plain("iron", 2))  # drop-press block
    return m


# ---- Kit: bolted end frames with knee braces, a pressed box girder --------------------
def assembler_2():
    m = Model("assembling-machine-2", (3, 3), "none", pose=POSE)
    bed = m.part("bed")
    for z in (5, 35):
        bed.box((2, 0, z), (46, 2, z + 8), P.CONCRETE, up=P.PAD)    # strip footings
    bed.box((2, 2, 2), (46, 6, 46), P.bolted())                     # skid
    bed.box((3, 6, 3), (45, 13, 45), P.pressed("blue"),
            up=P.plates("blue"))
    grooves = P.rect(0, 6, 99, 1, "zinc", 0) + P.rect(0, 13, 99, 1, "zinc", 0) + P.rect(0, 20, 99, 1, "zinc", 0)
    bed.box((12, 13, 8), (34, 14, 36), P.plain("zinc", 1), up=P.plain("zinc", 2) + grooves)     # T-slot table
    for x in (3, 42):
        bed.box((x, 13, 2), (x + 3, 15, 46), P.plain("iron", 1), up=P.plain("iron", 2))         # rails
    screen = P.rect(1, 2, 2, 2, "glass", 2) + P.emit(P.px(1, 5, "amber", 0)) + P.emit(P.px(2, 5, "reagent", 0))
    bed.box((37, 13, 40), (41, 24, 44), P.IRON, south=P.IRON + screen, up=P.plain("iron", 2))    # control pedestal

    br, head, tool = _moving(m)
    gusset = P.sheet("iron", 1) + P.rect(0, -1, 99, 3, "iron", 2) + P.px(1, -2, "iron", 3)
    for x in (2, 41):
        br.box((x, 15, ZC - 7), (x + 5, 19, ZC + 7), P.bolted())    # end truck
        br.box((x + 1, 19, ZC - 2), (x + 4, 36, ZC + 2), gusset)    # column
        br.box((x + 2, 19, ZC - 7), (x + 3, 32, ZC - 5), P.angle(), rot=("x", 18, (x + 2.5, 19, ZC - 6)))
        br.box((x + 2, 19, ZC + 5), (x + 3, 32, ZC + 7), P.angle(), rot=("x", -18, (x + 2.5, 19, ZC + 6)))
    side = P.pressed("blue", 8, rib=False)
    br.box((2, 36, ZC - 4), (46, 42, ZC + 4), side, south=side + P.tier(2, "kit", -3, None, bar=(1, 2), gap=1),
           up=P.plates("blue") + P.tier(2, "kit", -3, None, bar=(1, 4), gap=1))             # girder
    br.box((4, 42, ZC - 1), (6, 45, ZC + 1), P.plain("iron", 1))    # lamp stalk
    br.box((3, 48, ZC - 2), (7, 49, ZC + 2), P.plain("iron", 1), up=P.plain("iron", 2))     # its guard cap
    m.part("lamp", parent="bridge").box((4, 45, ZC - 1), (6, 48, ZC + 1), P.lit("amber"), glow=True)

    head.box((19, 29, ZC - 5), (29, 36, ZC + 5), P.sheet("iron", 1) + P.rect(0, 0, 99, 2, "blue", 1))    # press head
    tool.box((22, 22, ZC - 2), (26, 29, ZC + 2), P.cols("zinc", [3, 2, 2, 1]))              # ram
    return m


# ---- Works: a sealed arch on an enamel bed --------------------------------------------
def assembler_3():
    m = Model("assembling-machine-3", (3, 3), "none", pose=POSE)
    bed = m.part("bed")
    bed.box((3, 0, 3), (45, 1, 45), P.plain("graphite", 0))         # toe-kick
    bed.box((2, 1, 2), (46, 5, 46), P.GRAPHITE)
    blue = P.enamel("blue")
    bed.box((3, 5, 3), (45, 12, 45), P.enamel("blue", seam=True))
    top = (P.plain("blue", 1) + P.rect(8, 6, 24, 26, "graphite", 0) + P.rect(9, 7, 22, 24, "zinc", 1)
           + P.rect(9, 18, 22, 1, "zinc", 0) + P.rect(19, 7, 1, 24, "zinc", 0)
           + P.strip(2, 5, 1, 30) + P.strip(-3, 5, 1, 30) + P.tier(3, "works", 27, -2, bar=(1, 4), gap=1))
    bed.box((4, 12, 4), (44, 13, 44), P.plain("blue", 2), up=top)

    br, head, tool = _moving(m)
    slit = blue + P.strip(None, 5, 1, 14)
    br.box((3, 13, ZC - 4), (7, 37, ZC + 4), blue, east=slit)       # pylons, a lit slit on each inner face
    br.box((41, 13, ZC - 4), (45, 37, ZC + 4), blue, west=slit)
    br.box((3, 37, ZC - 4), (45, 43, ZC + 4), blue, south=blue + P.tier(3, "works", -3, None, bar=(1, 2), gap=1),
           down=P.plain("blue", 0) + P.strip(3, None, 36, 2))       # bridge housing, light under it
    br.box((4, 43, ZC - 3), (44, 44, ZC + 3), P.plain("blue", 2),
           up=P.plain("blue", 1) + P.rect(None, None, 12, 4, "graphite", 0) + P.rect(None, None, 10, 2, "graphite", 2))

    head.box((19, 32, ZC - 5), (29, 37, ZC + 5), P.GRAPHITE, south=P.GRAPHITE + P.strip(None, -2, 6, 1))   # carriage
    for x in (20, 26):
        tool.box((x, 25, ZC - 1), (x + 2, 31, ZC + 1), P.cols("zinc", [3, 1]))              # spindles
    return m


def models():
    return [assembler_1(), assembler_2(), assembler_3()]
