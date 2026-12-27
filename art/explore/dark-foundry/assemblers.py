"""Assembling machines: a gap-frame (C-frame) press used as an assembly cell.

One skeleton for all three: a bed, a column at the rear, and a heavy head that
overhangs the bed, with the work done in the daylight under it. Tier 1 is open
with a bare flywheel, tier 2 guarded, tier 3 glazed and sealed. The number of
towers on the head is the tier. Front is south.
"""
from kit import Model, anim
from kit.paint import solid
import painters as P

SIDES4 = ("north", "south", "east", "west")
SIDES5 = ("up",) + SIDES4
HEAD = {1: ((7, 32, 3), (41, 46, 38)), 2: ((3, 32, 3), (45, 48, 40)), 3: ((2, 32, 2), (46, 46, 41))}
COLUMN = {1: ((9, 13, 3), (39, 32, 17)), 2: ((5, 13, 3), (43, 32, 17)), 3: ((2, 13, 2), (46, 32, 14))}
TOWERS = {1: [(18, 30)], 2: [(9, 21), (27, 39)], 3: [(6, 16), (19, 29), (32, 42)]}


def assembler(n):
    m = Model("assembling-machine-%d" % n, (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    (hx0, hy0, hz0), (hx1, hy1, hz1) = HEAD[n]
    cz1 = COLUMN[n][1][2]
    e = 2 if n == 1 else 1                                                            # the bed's inset from the footprint

    # ground contact: sleepers, skid, plinth
    if n == 1:
        for z in (3, 21, 39):
            b.box((1, 0, z), (47, 3, z + 6), P.timber())
    elif n == 2:
        for x in (2, 40):
            b.box((x, 0, 1), (x + 6, 3, 47), P.runner())
    else:
        b.box((3, 0, 3), (45, 2, 45), solid("graphite", 0))
    y0 = 2 if n == 3 else 3
    bed = b.box((e, y0, e), (48 - e, 13, 48 - e), P.am_bed(n), up=P.am_bed_top(n, hx0 + 2 - e, hx1 - 2 - e, cz1 - e, 47 - 2 * e))
    if n < 3:
        bed.tag, bed.oil = "oily", (7, 15)                                            # oil runs down from the crank bearing

    b.box(*COLUMN[n], P.am_column(n), south=P.am_column(n, "s"))
    b.box((hx0, hy0, hz0), (hx1, hy1, hz1), P.am_head_side(n, "ew"), up=P.am_head_top(n),
          south=P.am_head_side(n, "s"), north=P.am_head_side(n), down=P.am_head_under(n))
    b.box((16, 13, 20), (32, 15, 36), P.sheet(P._frame(n), 1), up=P.am_jig(n))       # the jig on the bed

    th = 4 if n == 3 else 6                                                           # towers on the head: one, two, three
    for x0, x1 in TOWERS[n]:
        b.box((x0, hy1, 22), (x1, hy1 + th, 34), P.am_tower(n), up=P.am_tower_top(n))

    if n == 1:
        b.box((40, 13, 24), (46, 21, 34), P.motor(), up=P.iron_top(P.IRON, 1, seam=0))   # motor on the bed, below the flywheel
        b.box((10, 46, 5), (18, 50, 15), P.iron(P.IRON, 1, seam=0), up=P.iron_top(P.IRON, 1, seam=0))   # crank housing
        b.box((44, 19, 10), (46, 21, 30), solid("rubber", 1), up=solid("rubber", 2), rot=("x", 53, (45, 20, 30)))   # drive belt, motor to flywheel
    if n == 2:
        b.box((18, 48, 5), (36, 53, 17), P.motor(), up=P.iron_top(P.IRON, 2, seam=0))    # hydraulic pack
        for x in (5, 11):                                                             # accumulator bottles
            b.box((x, 48, 6), (x + 4, 60, 10), P.bottle(), up=solid("steel", 1))
        guard = P.mesh("iron", P.EDGE)
        b.box((3, 13, 39), (45, 23, 40), guard, only=("north", "south"), solid=False)
        b.box((44, 13, 17), (45, 23, 39), guard, only=("east", "west"), solid=False)
        b.box((3, 13, 17), (4, 23, 39), guard, only=("east", "west"), solid=False)
        b.box((45, 40, 1), (48, 51, 22), P.livery("blue", 2, seed=4), only=("up", "north", "south", "east"))    # flywheel guard
    if n == 3:
        glass = P.glazing("graphite", 2, bay=11)
        b.box((2, 13, 40), (46, 32, 41), glass, only=("north", "south"), solid=False)
        b.box((45, 13, 14), (46, 32, 40), glass, only=("east", "west"), solid=False)
        b.box((2, 13, 14), (3, 32, 40), glass, only=("east", "west"), solid=False)
        b.box((26, 46, 4), (44, 52, 18), P.graphite(1, 0), up=P.chiller_top())       # roof chiller
        b.box((4, 28, 24), (44, 32, 30), P.sheet("graphite", 0))                     # gantry rail under the head

    # moving parts
    if n < 3:
        for i, cx in enumerate([24] if n == 1 else [15, 33]):
            r = m.part("ram%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-5, rate=1 + i * .5, wave="tri"))
            r.box((cx - 3, 24, 25), (cx + 3, 42, 31), P.ram_rod())
            r.box((cx - 6, 20, 22), (cx + 6, 24, 34), P.am_platen(n), up=solid("iron", P.IRON), down=solid("iron", P.PIT))
        wx = 41 if n == 1 else 45
        fly = m.part("flywheel", anim=anim("spin", (wx, 39, 11), (1, 0, 0), "work", scale=1200))
        fly.cyl((wx, 39, 11), 10, 3 if n == 1 else 2, solid("iron", P.SHADE), axis="x", cap=P.flywheel())
    else:
        car = m.part("carriage", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=16, offset=-8, wave="tri"))
        car.box((17, 21, 22), (31, 28, 32), P.am_platen(n), up=solid("graphite", 2), down=solid("graphite", 0))
        fan = m.part("fan", anim=anim("spin", (35, 0, 11), (0, 1, 0), "work", scale=900))
        fan.box((29, 52, 10), (41, 53, 12), solid("graphite", 3))
        fan.box((34, 52, 5), (36, 53, 17), solid("graphite", 3))
    return m


def models():
    return [assembler(1), assembler(2), assembler(3)]
