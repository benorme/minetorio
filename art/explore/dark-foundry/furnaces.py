"""Furnaces: a hot vessel with verticals out of its crown. Stone: a banded
stack over a fire mouth. Electric: three electrodes through the lid of an arc
furnace. Front is south."""
from kit import Model, anim
from kit.paint import solid
import painters as P

SIDES4 = ("north", "south", "east", "west")
SIDES5 = ("up",) + SIDES4


def stone_furnace():
    """A stone-built foundry furnace under an iron hood and a banded stack."""
    m = Model("stone-furnace", (2, 2), "none")
    b = m.part("body")
    b.box((0, 0, 0), (32, 4, 32), P.stone(seed=1), up=P.stone_top() + P.pool("fire", 9, 29, 14, 3, glow=1))
    # the body is built round the fire mouth: a core, then the front wall in pieces
    b.box((2, 4, 2), (30, 20, 26), P.furnace_side(), south=P.fire_back(), up=P.stone_top())
    b.box((2, 4, 26), (10, 20, 30), P.stone(seed=3), east=P.mouth_reveal(), up=P.stone_top())
    b.box((22, 4, 26), (30, 20, 30), P.stone(seed=4), west=P.mouth_reveal(), up=P.stone_top())
    b.box((10, 15, 26), (22, 20, 30), P.stone_lintel(), down=P.mouth_reveal(), up=P.stone_top())
    b.box((10, 13, 26), (12, 15, 30), P.firebrick(), east=P.mouth_reveal(), down=P.mouth_reveal())    # the arch's haunches
    b.box((20, 13, 26), (22, 15, 30), P.firebrick(), west=P.mouth_reveal(), down=P.mouth_reveal())
    b.box((10, 4, 26), (22, 5, 30), solid("iron", P.SHADE), up=P.hearth())           # hearth plate
    b.box((10, 5, 29), (22, 10, 30), P.grate(), only=("north", "south"), solid=False)
    b.box((3, 5, 30), (9, 15, 31), P.furnace_door(), only=SIDES5)                    # door leaves, folded back
    b.box((23, 5, 30), (29, 15, 31), P.furnace_door(), only=SIDES5)
    # the iron hood and the stack
    b.box((5, 20, 5), (27, 26, 27), P.hood(), up=P.hood_top(), south=P.hood("s"))
    b.box((11, 26, 6), (21, 44, 16), P.stack())
    b.box((10, 44, 5), (22, 46, 17), P.stack_rim(), up=P.throat(), down=solid("iron", P.PIT))
    return m


def electric_furnace():
    """An electric arc furnace: three electrodes through the lid, held by arms from a mast at the rear."""
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((3, 0, 3), (45, 2, 45), solid("graphite", 0), up=P.graphite_top(1, 14))    # inset plinth
    b.box((2, 2, 2), (46, 20, 11), P.vault("ew"), up=P.vault_top(), south=P.vault("s"), north=P.vault())   # transformer vault
    b.round((7, 2, 13), (41, 24, 47), P.octagon(34), P.vessel(), cap=solid("graphite", 0))
    b.box((18, 7, 47), (30, 15, 48), P.slag_door(), only=SIDES5)                     # slag door on the front
    b.round((7, 24, 13), (41, 27, 47), P.octagon(34), P.lid_side(), cap=P.lid_top())
    b.round((11, 27, 17), (37, 29, 43), P.octagon(26), P.lid_side(), cap=P.lid_top(True))
    b.box((20, 20, 3), (28, 44, 11), P.graphite(1, 0), up=P.graphite_top(1, 0))      # mast
    b.box((13, 43, 5), (35, 47, 11), P.arm_side(), up=P.bus_top(True), down=solid("graphite", 0))   # crosshead
    e = m.part("electrodes", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-3, wave="tri"))
    for x, z in ((12, 28), (22, 28), (32, 28)):                                      # three in line, one phase each
        b.box((x - 1, 29, z - 1), (x + 5, 30, z + 5), P.port(), only=SIDES5)         # port collar, glowing at the gap
        b.box((x + 1, 44, 11), (x + 3, 47, z + 5), P.arm_side(), up=P.bus_top(), down=solid("graphite", 0))   # arm and bus bar
        e.box((x, 28, z), (x + 4, 58, z + 4), P.electrode(), up=solid("graphite", 2))
    return m


def models():
    return [stone_furnace(), electric_furnace()]
