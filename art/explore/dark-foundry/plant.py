"""Middle-era plant: the drill rig, the chemical unit and the storage tank."""
from kit import Model, anim
from kit.paint import solid
import painters as P

SIDES4 = ("north", "south", "east", "west")
SIDES5 = ("up",) + SIDES4


def drill():
    """A rotary blast-hole rig: engine house, lattice mast over an open well,
    back-stays, a kelly bar that spins and a top drive that travels. Ore leaves north."""
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    for x in (2, 40):                                                                 # skid runners
        b.box((x, 0, 0), (x + 6, 4, 48), P.runner())
    for lo, hi, lit in (((1, 4, 1), (47, 6, 20), (12, 10, 22, 9)), ((1, 4, 28), (47, 6, 47), (12, 0, 22, 4)),
                        ((1, 4, 20), (20, 6, 28), (11, 0, 8, 8)), ((28, 4, 20), (47, 6, 28), (0, 0, 7, 8))):
        b.box(lo, hi, P.sheet("iron", P.IRON), up=P.deck(lit))                        # deck, round an open well; the flood's pool on it
    b.box((2, 6, 32), (46, 24, 46), P.drill_house(), up=P.drill_roof(), south=P.drill_house("s"))
    b.box((36, 24, 36), (42, 28, 42), P.sheet("iron", P.IRON), up=P.vent_top())       # roof vent
    mast = m.part("mast")
    lat = P.lattice("yellow", 1, leg=2, bay=10)
    for x0, x1, y0, y1 in ((17, 31, 6, 36), (19, 29, 36, 64)):                       # two stages, stepping in
        mast.box((x0, y0, x1 - 1), (x1, y1, x1), lat, only=("north", "south"), solid=False)
        mast.box((x0, y0, x0), (x1, y1, x0 + 1), lat, only=("north", "south"), solid=False)
        mast.box((x0, y0, x0), (x0 + 1, y1, x1), lat, only=("east", "west"), solid=False)
        mast.box((x1 - 1, y0, x0), (x1, y1, x1), lat, only=("east", "west"), solid=False)
    b.box((18, 64, 18), (30, 68, 30), P.livery("yellow", 2), up=P.crown_block_top(), down=P.crown_block_under())
    for x in (19, 27):                                                                # back-stays to the house roof
        b.box((x, 35, 31), (x + 2, 37, 48), P.sheet("yellow", 1), rot=("x", 45, (x + 1, 36, 31)))
    b.box((19, 6, 4), (29, 8, 20), solid("iron", P.SHADE), up=P.chute(), rot=("x", -22.5, (24, 7, 20)))   # spoil chute
    kelly = m.part("kelly", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=720))
    kelly.box((22, 1, 22), (26, 52, 26), P.kelly())
    drive = m.part("topdrive", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=14, wave="tri"))
    drive.box((21, 42, 21), (27, 49, 27), P.topdrive(), up=P.iron_top(P.IRON, 2, seam=0))
    return m


def chemical_plant():
    """A skid process unit: reactor, receiver drum and column, each joined to the
    next by a pipe. Ports at x 8 and x 40, north and south."""
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    b.box((1, 0, 1), (47, 4, 47), P.skid(), up=P.grating())
    # reactor, front-left
    b.round((4, 4, 24), (24, 34, 44), P.octagon(20), P.reactor(), cap=P.vessel_cap("green"))
    b.round((7, 34, 27), (21, 37, 41), P.octagon(14), P.sheet("green", 1), cap=P.vessel_cap("green", port=(9, 9)))
    b.box((11, 37, 31), (17, 43, 37), P.motor(), up=P.iron_top(P.IRON, 2, seam=0))    # agitator motor
    # receiver drum along the east side
    k = len(b.boxes)
    b.round((30, 9, 8), (44, 23, 40), P.octagon(14), P.drum(), axis="z", cap=P.drum_end())
    for bx in b.boxes[k:]:
        bx.tag = "drum"
    for z in (12, 32):
        b.box((31, 4, z), (43, 12, z + 4), P.sheet("iron", P.IRON))                   # saddles
    # column, rear-left
    b.box((5, 4, 5), (13, 64, 13), P.column(), south=P.column("s"), up=P.vessel_cap("green"))
    for y in (24, 40, 56):
        b.box((3, y, 3), (15, y + 1, 15), P.collar(), down=solid("iron", P.PIT))      # grating collars
    b.box((8, 64, 8), (10, 66, 10), P.lamp("reagent"), glow=True)
    b.box((14, 25, 14), (16, 27, 16), P.lamp("sodium"), glow=True)                    # work lamp on the first collar
    # pipes, each joining two vessels
    tube = P.pipe_tube()
    b.box((13, 29, 8), (38, 32, 11), tube)                                            # column to drum
    b.box((35, 23, 8), (38, 29, 11), tube)
    b.box((8, 37, 13), (11, 40, 30), tube)                                            # reactor head to column
    b.box((24, 12, 32), (31, 15, 35), tube)                                           # drum to reactor
    # port stubs; the last two rise into the drum's ends
    for lo, hi in (((5, 3, 38), (11, 9, 47)), ((37, 3, 41), (43, 9, 47)), ((5, 3, 1), (11, 9, 5)), ((37, 3, 1), (43, 9, 7)),
                   ((38, 9, 41), (42, 15, 45)), ((38, 9, 3), (42, 15, 7))):
        b.box(lo, hi, tube)
    for lo, hi in (((4, 2, 47), (12, 10, 48)), ((36, 2, 47), (44, 10, 48)), ((4, 2, 0), (12, 10, 1)), ((36, 2, 0), (44, 10, 1))):
        b.box(lo, hi, P.pipe_collar(), up=P.pipe_collar_top())                        # flanges at the ports
    stir = m.part("stirrer", anim=anim("spin", (14, 0, 34), (0, 1, 0), "work", scale=900))
    stir.box((10, 43, 33), (18, 44, 35), solid("steel", 0))
    stir.box((13, 43, 30), (15, 44, 38), solid("steel", 0))
    return m


def storage_tank():
    """A riveted vertical tank on a concrete ring. Ports: north at x 8, east at z 40, south at x 40, west at z 8."""
    m = Model("storage-tank", (3, 3), "none", pose={"progress": .6})
    b = m.part("body")
    b.round((1, 0, 1), (47, 2, 47), P.octagon(46), P.pad(), cap=P.pad_top())
    b.round((3, 2, 3), (45, 36, 45), P.octagon(42), P.tank_shell(), cap=P.tank_roof())
    for across, y in ((38, 36), (26, 38), (12, 40)):                                  # the roof, a shallow cone in steps
        lo, hi = 24 - across // 2, 24 + across // 2
        b.round((lo, y, lo), (hi, y + 2, hi), P.octagon(across), P.tank_roof_side(), cap=P.tank_roof())
    b.box((22, 42, 22), (26, 45, 26), P.sheet("iron", P.IRON), up=P.vent_top())       # vent
    b.box((16, 2, 45), (20, 40, 47), P.ladder(), only=SIDES5, solid=False)            # caged ladder
    b.box((17, 40, 43), (19, 42, 45), P.lamp("sodium"), glow=True)                    # lamp at the ladder head
    b.box((29, 4, 45), (33, 34, 46), P.gauge_board(), only=SIDES5)                    # gauge board
    tube = P.pipe_tube()
    for lo, hi in (((5, 3, 1), (11, 9, 12)), ((36, 3, 37), (47, 9, 43)), ((37, 3, 36), (43, 9, 47)), ((1, 3, 5), (12, 9, 11))):
        b.box(lo, hi, tube)                                                           # port stubs
    for lo, hi in (((4, 2, 0), (12, 10, 1)), ((47, 2, 36), (48, 10, 44)), ((36, 2, 47), (44, 10, 48)), ((0, 2, 4), (1, 10, 12))):
        b.box(lo, hi, P.pipe_collar(), up=P.pipe_collar_top())                        # flanges at the ports
    mark = m.part("marker", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=24))
    mark.box((29, 6, 46), (33, 8, 47), P.lamp("sodium"), glow=True)
    return m


def models():
    return [drill(), chemical_plant(), storage_tank()]
