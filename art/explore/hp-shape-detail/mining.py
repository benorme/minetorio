"""Mining: a continuous-flight-auger rig. Dominant line: the lattice mast.
Machine house and cab down the west side; ore leaves to the north."""
from kit import Model, anim
from kit.paint import Paint, diagonal, emit, rect
from fit import (ALL5, EW, NS, climb, deckplate, drum, floodlight, handwheel, jbox, lug, motor, rail, tray, valve)
from painters import (T, bars, beam, boltrow, chequer, conduit, disc, door, fan, finned, flat, gauge, glass, grating, hazard, lamp, lattice,
                      louvre, mesh, plateplate, px, rows, sign, weld, words)


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    yel, dark = flat("yellow"), flat("charcoal")
    for x in (6, 80):                                                                                    # skid runners with towing eyes
        b.box((x, 0, 3), (x + 10, 6, 93), beam("charcoal", 0), up=flat("charcoal", 1))
    for z in (8, 44, 82):
        b.box((16, 1, z), (80, 6, z + 4), beam("charcoal", -1))
    b.box((5, 6, 5), (91, 9, 92), dark, side=beam("charcoal", 1), up=chequer("charcoal", 0))
    # machine house: one long yellow box with doors, louvres, a radiator and an exhaust
    east = yel + weld("v", 24) + door(27, 6, 14, 31, sign="safety") + louvre(4, 8, 16, 15) + words("DRILL", 3, 27) + plateplate(4, 34, 7, 4)
    west = yel + weld("v", 16) + weld("v", 32) + louvre(3, 6, 10, 21) + door(18, 6, 13, 31, vent=3) + door(34, 6, 12, 31, vent=3)
    b.box((7, 9, 26), (37, 50, 74), yel, east=east, west=west, north=yel + px(5, 6, "ink", 1, 20, 22) + rect(6, 7, 18, 20, "charcoal", 2) + Paint(lambda f: [f.set(x, y, T("ink", 1)) for x in range(7, 24, 2) for y in range(8, 26)]),
          up=flat("yellow", 0) + weld("h", 24) + bars(2, x=22, y=34, w=4, h=11) + px(3, 28, "yellow", -1, 12, 14))
    b.box((10, 50, 29), (28, 54, 45), dark, up=flat("charcoal", 1) + Paint(lambda f: [f.set(x, y, T("ink")) for y in range(f.h) for x in range(f.w) if (x - 8.5) ** 2 + (y - 7.5) ** 2 < 44]))
    rot = m.part("fan", anim=anim("spin", (19, 0, 37), (0, 1, 0), "work", scale=400))
    rot.box((13, 54, 31), (25, 55, 43), fan("steel", -1), only=("up",))
    drum(b, (32, 50, 33), 2, 16, flat("cast", 1), n=8, cap=disc("ink", 0), core=False)
    for q in (((7, 26), (37, 26)), ((7, 27), (7, 74)), ((7, 73), (37, 73))):
        rail(b, *q, 50, h=15)
    # control cab: glazed on three sides under a visor
    cab = flat("yellow", 0)
    b.box((8, 9, 75), (34, 24, 92), cab, south=cab + louvre(4, 4, 12, 8) + bars(2, x=19, y=3, w=2, h=7), east=cab + weld("v", 4), up=dark)
    pane = glass(0) + Paint(lambda f: [f.rect(x, 0, 1, f.h, T("yellow", -1)) for x in (0, f.w // 2, f.w - 1)])
    b.box((9, 24, 75), (33, 40, 91), glass(), side=pane)
    b.box((8, 40, 75), (34, 44, 92), cab, up=flat("yellow", 1) + px(6, 5, "charcoal", 0, 9, 6))
    b.box((34, 9, 77), (35, 39, 89), cab, east=glass() + Paint(lambda f: (f.rect(0, 16, f.w, 14, T("yellow", 0)), f.rect(0, 0, f.w, 1, T("yellow", -1)), f.rect(0, 0, 1, f.h, T("yellow", -1)), f.rect(f.w - 1, 0, 1, f.h, T("yellow", -1)), f.rect(2, 18, 1, 3, T("steel", 2)))))
    floodlight(b, 17, 44, 88)
    # mast: a lattice tower of four cut-out sides, crown block, backstays
    x0, x1, z0, z1, H = 53, 75, 17, 39, 112
    for z in (z0, z1 - 1):
        b.box((x0, 9, z), (x1, H, z + 1), lattice("yellow", 0 if z > z0 else 0), only=NS, solid=False)
    for x in (x0, x1 - 1):
        b.box((x, 9, z0), (x + 1, H, z1), lattice("yellow", 0), only=EW, solid=False)
    b.box((50, H, 14), (78, H + 9, 42), yel, side=yel + weld("h", 2) + boltrow(3, 5, 6, 4), up=flat("yellow", 1) + px(9, 9, "ink", 0, 10, 10))
    rail(b, (50, 14), (78, 14), H + 9, h=13), rail(b, (50, 15), (50, 42), H + 9, h=13), rail(b, (77, 15), (77, 42), H + 9, h=13)
    m.part("mastlamp").box((74, H + 22, 14), (76, H + 24, 16), flat("red"), glow=True)
    for x in (54, 71):
        b.box((x, -2, 36), (x + 3, 101, 39), flat("yellow", -1), rot=("x", -27, (x + 1, 100, 38)), only=NS + EW)
    climb(b, 75, 24, 9, H + 4, "east", caged=True)
    for y in (46, 80):
        b.box((74, y, 25), (78, y + 1, 31), dark, only=("up", "down", "north", "south"))
    floodlight(b, 60, H - 5, 40)
    b.box((55, 9, 40), (57, H - 6, 41), flat("rubber", 1), only=("south", "east", "west"), solid=False)           # power cable up the mast
    # collar, dust shroud, suction hose, spoil chute
    drum(b, (64, 9, 28), 12, 6, hazard(0, 0, 99, 99), cap=disc("graphite", 0, rim=2))
    b.box((56, 9, 2), (72, 11, 17), flat("steel", 0), up=flat("steel", 1) + px(4, 0, "dirt", 0, 8, 15))
    b.box((55, 9, 2), (57, 16, 17), flat("yellow", -1)), b.box((71, 9, 2), (73, 16, 17), flat("yellow", -1))
    # dust collector, north-west: fan box, cyclone, duct to the shroud
    drum(b, (22, 22, 14), 8, 22, flat("galv", 0) + px(0, 4, "galv", 1, 99, 1), cap=disc("galv", 1, rim=1), n=8)
    drum(b, (22, 9, 14), 4, 13, flat("galv", -1), n=8, core=False)
    b.box((29, 34, 11), (50, 39, 16), flat("galv", 0), up=flat("galv", 1), only=ALL5 + ("down",))
    b.box((46, 12, 12), (50, 34, 16), flat("galv", 0), only=NS + EW), b.box((46, 10, 12), (56, 14, 16), flat("galv", 0))
    motor(b, (17, 44, 9), (27, 52, 19), "y")
    # deck south-east: winch, cable reel, rod rack, rail, step
    drum(b, (44, 20, 66), 7, 14, rows("steel", (0, -1), -1), axis="x", cap=disc("yellow", -1, rim=2, bolts=6), n=8)
    b.box((42, 9, 62), (44, 28, 70), yel), b.box((58, 9, 62), (60, 28, 70), yel)
    motor(b, (61, 14, 62), (71, 22, 70), "x"), b.box((61, 9, 62), (71, 14, 70), dark)
    b.box((44, 9, 82), (78, 13, 90), dark), 
    b.box((46, 13, 83), (76, 16, 89), flat("steel", 0), up=rows("steel", (0, 1, -2)), side=flat("steel", -1))
    rail(b, (90, 20), (90, 92), 9), rail(b, (44, 91), (91, 91), 9)
    jbox(b, (80, 9, 44), (88, 39, 54), "charcoal", 1, lampm="go")
    b.box((37, 22, 50), (53, 24, 53), flat("galv", -1), only=ALL5 + ("down",))
    valve(b, (41, 26, 34)), b.box((37, 22, 32), (53, 26, 36), flat("galv", 0))
    # moving: rotary head on its guides, and the auger with its flights
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=52, rate=.1, wave="tri"))
    head.box((55, 80, 19), (73, 94, 37), flat("charcoal", 1), side=flat("charcoal", 1) + hazard(0, 11, 18, 3) + boltrow(2, 2, 4, 4))
    motor(head, (58, 94, 22), (70, 106, 34), "y")
    a = m.part("auger", parent="head", anim=anim("spin", (64, 0, 28), (0, 1, 0), "work", scale=180))
    drum(a, (64, 8, 28), 3, 72, flat("steel", -1), n=8, core=False)
    for y in range(12, 80, 8):
        a.box((56, y, 20), (72, y + 1, 36), disc("steel", 1, rim=1), only=("up", "down"), rot=("z", 14, None), solid=False)
    return m


def models():
    return [drill()]
