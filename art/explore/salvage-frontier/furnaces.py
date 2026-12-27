"""Furnaces: two battered steps, a glowing mouth low in the south face, verticals
rising from the crown. Kiln red sits on the upper mass."""
from kit import Model, anim
import painters as P

FIRE = ("..........", "..........", "....ff....", "...ffff...", "..ffFFff..", ".ffFFFFff.", ".fFFFFFFf.", ".FFFFFFFF.", ".FFFFFFFF.", "..........")


def fire():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("soot", 0))
        for j, row in enumerate(FIRE):
            for i, c in enumerate(row):
                if c != ".":
                    f.set(i, j, ("flame", 1 if c == "F" else 0, 1))
    return P.Paint(fn)


# ---- Wreck: fieldstone, a riveted smoke hood, one flue --------------------------------
def stone_furnace():
    m = Model("stone-furnace", (2, 2), "none", pose={"work": .45})
    b = m.part("body")
    # lower step, built round the fire mouth (x 11..21, y 2..10, 3 deep)
    b.box((2, 0, 2), (11, 10, 30), P.rubble(1))
    b.box((21, 0, 2), (30, 10, 30), P.rubble(2))
    b.box((11, 0, 2), (21, 10, 27), P.rubble(3), south=fire())
    b.box((11, 0, 27), (21, 2, 30), P.rubble(4), up=P.plain("soot", 0))
    b.box((4, 10, 4), (28, 18, 28), P.rubble(5))                    # upper step
    b.box((9, 10, 27), (23, 12, 31), P.plain("hull", 2), up=P.plain("hull", 3))     # lintel
    hood = P.brushed("red", P.hull(2), bare=2, side="bottom", fade=0, seed=1)
    b.box((5, 18, 5), (27, 26, 27), hood, south=hood + P.tier(1, "wreck", -3, 1, bar=(2, 4)))   # smoke hood
    b.box((6, 26, 23), (26, 28, 26), P.plain("hull", 1))            # fascia under the high edge
    b.box((4, 26, 4), (28, 28, 28), P.plain("red", 1),
          up=P.brushed("red", P.hull(1, rivets=False), bare=1, side="top", fade=0, seed=7, lift=False)
          + P.rect(0, 2, 99, 3, "red_f", 1) + P.tier(1, "wreck", -4, -5),      # faded along the low edge, where rain stands
          rot=("x", -8, (16, 26, 4)))
    b.box((6, 24, 6), (12, 39, 12), P.sheet("iron", 1) + P.rect(0, 0, 99, 4, "soot", 0) + P.rect(0, 8, 99, 1, "zinc", 1), up=P.plain("soot", 0) + P.emit(P.rect(None, None, 2, 2, "flame", 0)))   # embers in the flue
    for x, z in ((7, 7), (10, 10)):
        b.box((x, 39, z), (x + 1, 41, z + 1), P.plain("iron", 1))
    b.box((5, 41, 5), (13, 42, 13), P.plain("hull", 1), up=P.plain("hull", 2))      # rain cap

    door = m.part("door", anim=anim("slide", (0, 0, 0), (-1, 0, 0), "work", scale=8, wave="tri"))
    straps = P.rect(1, 0, 1, 4, "iron", 1) + P.rect(-2, 0, 1, 4, "iron", 1) + P.rect(-3, 5, 1, 2, "iron", 0)
    door.box((11, 1, 30), (22, 11, 31), P.sheet("hull", 1), south=P.hull(4) + straps)       # a plate hung from the lintel; slides west
    return m


# ---- Works: a sealed enamel vessel, three electrodes ------------------------------------
def electric_furnace():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((3, 0, 3), (45, 1, 45), P.plain("graphite", 0))
    b.box((2, 1, 2), (46, 5, 46), P.GRAPHITE)
    red = P.enamel("red")
    mouth = red + P.rect(12, 2, 16, 10, "plate", 0) + P.emit(P.rect(13, 7, 14, 3, "heat", 0)) + P.emit(P.rect(15, 8, 10, 2, "heat", 1))
    vents = red + P.louvres(None, 3, 18, 3, "red", 0)
    b.box((4, 5, 4), (44, 17, 44), red, south=mouth, east=vents, west=vents, up=P.plain("red", 1))
    b.box((9, 17, 9), (39, 29, 39), red, south=red + P.tier(3, "works", -4, 2, bar=(1, 4), gap=1),
          up=P.plain("red", 1) + P.ring(4, "heat", 0, glow=True))
    b.box((14, 29, 14), (34, 32, 34), P.GRAPHITE, up=P.plain("graphite", 2))        # crown
    for x, z in ((16, 26), (28, 26), (22, 16)):
        b.box((x - 1, 32, z - 1), (x + 5, 34, z + 5), P.plain("iron", 1), up=P.plain("iron", 2) + P.ring(0, "heat", 0, glow=True))    # collars, hot where the electrode enters
    b.box((18, 5, 44), (30, 7, 47), P.plain("zinc", 1), up=P.plain("zinc", 3))      # pouring lip
    b.box((22, 29, 9), (26, 51, 13), P.cols("graphite", [3, 2, 2, 1]), up=P.plain("graphite", 2))    # the mast the electrode yoke rides on

    e = m.part("electrodes", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-6, wave="tri"))
    for x, z in ((16, 26), (28, 26), (22, 16)):
        e.box((x, 30, z), (x + 4, 49, z + 4), P.cols("graphite", [3, 2, 2, 1]))
        e.box((x - 1, 46, z - 1), (x + 5, 49, z + 5), P.sheet("zinc", 2), up=P.plain("zinc", 2) + P.rect(None, None, 2, 2, "iron", 1))  # clamp head
    e.box((23, 47, 13), (25, 49, 28), P.plain("iron", 2), up=P.plain("iron", 3))    # yoke: one arm from the mast, one across the front pair
    e.box((21, 47, 27), (27, 49, 29), P.plain("iron", 2), up=P.plain("iron", 3))
    e.box((21, 43, 8), (27, 50, 14), P.sheet("iron", 1), up=P.plain("iron", 2))     # its carriage on the mast

    door = m.part("door", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=6, wave="tri"))
    door.box((16, 7, 44), (32, 15, 45), P.plain("graphite", 2), south=P.sheet("graphite", 2, 1, 1) + P.strip(None, 2, 8, 1, "heat", 1))
    return m


def models():
    return [stone_furnace(), electric_furnace()]
