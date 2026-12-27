"""Assemblers: a straight-side power press with feed tables front and back.
A tall shallow gate (crown on two uprights over a dark bed) across the middle
of the footprint, tables to the north and south, plant in the corners.
Tier 1 is mechanical (open flywheel, cast and riveted), tier 2 hydraulic
(cylinder and oil tank on a welded crown), tier 3 servo-electric (twin drives,
twin rams, moulded housings and stainless)."""
from kit import Model, anim
from kit.paint import Paint, rect
from painters import (T, bare, bars, cast, chequer, cols, concrete, flat, galv, hazard, iron, ladder, lamp, louvre, moulded,
                      plate, px, railing, ribbed, rivets, rows, spokes, stainless, fan)


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def rollers(d=0):
    """A roller table from above: rollers lie east to west."""
    return rows("steel", (1, 0, -1), d)


def slots(d=-1):
    """A bolster plate with T-slots."""
    return bare(d) + Paint(lambda f: [f.rect(0, y, f.w, 1, T("steel", d - 1)) for y in range(2, f.h, 4)])


def am1():
    m = Model("assembling-machine-1", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    blue = cast("blue")
    b.box((2, 0, 6), (46, 2, 42), concrete(-1))                         # foundation block
    b.box((6, 2, 12), (42, 4, 36), iron(-1), up=iron(-1) + rivets(4, 2, True, True))    # foot flange, bolted down
    b.box((8, 4, 14), (40, 14, 34), iron(), south=iron() + px(13, 3, "steel", -1, 6, 3))  # bed, with a maker's plate
    b.box((16, 2, 34), (32, 13, 42), iron(), up=slots())                # feed tables
    b.box((16, 2, 6), (32, 13, 14), iron(), up=slots())
    b.box((13, 14, 16), (35, 15, 32), bare(-1), up=slots())             # bolster
    b.box((19, 15, 20), (29, 17, 28), bare(0))                          # lower die
    b.box((10, 14, 16), (16, 30, 32), blue)                             # uprights
    b.box((32, 14, 16), (38, 30, 32), blue)
    b.box((6, 30, 13), (42, 38, 35), blue, south=blue + bars(1) + px(17, -3, "cast", 1, 4, 1) + lamp(17, -2, "lamp", 0, 4, 2), up=blue + rivets(4, 1, True, True) + bars(1, y=-3))  # crown
    for x in (8, 38):
        for z in (15, 31):
            b.box((x, 38, z), (x + 2, 39, z + 2), flat("steel"))        # tie-rod nuts
    b.box((42, 33, 23), (43, 35, 25), flat("steel"))                    # crankshaft stub
    b.box((38, 2, 36), (45, 8, 42), iron(1), south=iron(1) + rows("cast", (0, 1), 0), east=iron(1) + rows("cast", (0, 1), 0))  # floor motor, finned
    b.box((43, 8, 38), (45, 10, 40), flat("steel", -1))                 # its pulley
    with b.rotated("x", -24, (44, 8, 39)):                              # flat drive belt up to the wheel
        b.box((44, 8, 38), (45, 30, 40), flat("rubber", 1))
    ram = m.part("ram", anim=stroke(5))
    ram.box((17, 22, 18), (31, 28, 30), iron(1), south=iron(1) + cols("steel", (0,), -1).__class__(lambda f: (f.rect(0, 0, 1, f.h, T("steel", 0)), f.rect(f.w - 1, 0, 1, f.h, T("steel", 0)))))
    ram.box((20, 20, 21), (28, 22, 27), bare(0))                        # upper die
    ram.box((21, 28, 21), (27, 31, 27), flat("steel", -1))              # connecting rod
    wheel = m.part("flywheel", anim=anim("spin", (44, 34, 24), (1, 0, 0), "work", scale=120))
    wheel.cyl((43, 34, 24), 10, 3, bare(-1, m="cast"), axis="x", cap=spokes("cast", 0, 3, 3))
    return m


def am2():
    m = Model("assembling-machine-2", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    blue, dark = plate("blue", 0, 9), plate("charcoal", 0, 12)
    beam = flat("charcoal", -1) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("charcoal", 0)), f.rect(0, f.h - 1, f.w, 1, T("charcoal", 0))))
    b.box((1, 0, 13), (47, 3, 17), beam)                                # skid runners
    b.box((1, 0, 31), (47, 3, 35), beam)
    door = px(4, 3, "charcoal", -1, 9, 7) + px(11, 6, "steel", 0) + px(28, 3, "steel", -1, 5, 2)
    b.box((5, 3, 12), (43, 15, 36), dark, south=dark + door + hazard(11, 0, 16, 2))   # bed: access door, hazard lip
    b.box((12, 3, 36), (36, 14, 46), dark, up=rollers())               # roller tables
    b.box((12, 3, 2), (36, 14, 12), dark, up=rollers())
    b.box((11, 15, 14), (37, 16, 34), bare(-1), up=slots())            # bolster
    b.box((18, 16, 19), (30, 18, 29), bare(0))                         # lower die
    b.box((8, 15, 16), (15, 33, 32), blue)                             # uprights
    b.box((33, 15, 16), (40, 33, 32), blue)
    front = blue + louvre(14, 5, 14, 5, "blue", 0) + bars(2) + px(17, -3, "charcoal", 0, 8, 1) + lamp(18, -2, "lamp", 0, 6, 1)
    b.box((3, 33, 11), (45, 45, 37), blue, south=front, up=plate("blue", 0, 14) + bars(2, y=-3))   # crown
    for x, z in ((4, 12), (42, 12), (4, 34), (42, 34)):
        b.box((x, 45, z), (x + 2, 47, z + 2), flat("steel", -1))       # lifting lugs
    cyl = flat("charcoal", 1) + Paint(lambda f: f.rect(0, 2, f.w, 1, T("steel", 0)))
    b.cyl((24, 45, 24), 6, 9, cyl, cap=flat("charcoal", 1) + rect(None, None, 4, 4, "steel", 1))   # main cylinder
    tank = plate("blue", -1, 0)
    b.box((6, 45, 15), (15, 50, 33), tank, south=tank + px(4, 1, "glass", 1, 1, 3), up=tank + px(3, 3, "steel", 0, 2, 2))  # oil reservoir
    motor = flat("charcoal") + cols("charcoal", (0, 1), 0)
    b.box((33, 45, 18), (41, 50, 30), motor, up=flat("charcoal") + rows("charcoal", (0, 1), 0), north=flat("charcoal"), south=flat("charcoal") + px(3, 1, "steel", -1, 2, 2))  # pump and motor
    pipe = galv()
    b.box((15, 46, 23), (18, 48, 25), pipe)                             # oil lines along the roof
    b.box((30, 46, 23), (33, 48, 25), pipe)
    b.box((7, 10, 37), (9, 45, 39), pipe)                               # riser from the coolant tank
    b.box((7, 45, 33), (9, 47, 39), pipe)
    b.box((3, 0, 38), (12, 10, 46), dark, south=dark + px(2, 2, "glass", 1, 1, 5), up=dark + px(5, 4, "steel", -1, 2, 2))  # coolant tank: sight glass, filler
    desk = plate("charcoal", 1, 0)
    b.box((38, 0, 39), (44, 9, 45), desk)                               # control desk
    b.box((38, 9, 39), (44, 11, 42), desk)
    with b.rotated("x", 25, (41, 9, 45)):                               # its raked panel
        b.box((38, 9, 39), (44, 10, 45), flat("steel", -1), up=flat("steel", -1) + lamp(1, 1, "amber") + px(3, 1, "ink", 0, 2, 1) + px(1, 3, "ink", 0, 4, 2))
    b.box((45, 3, 21), (46, 50, 26), ladder(), only=("east", "west", "north", "south", "up"))     # ladder to the roof
    b.box((16, 45, 11), (44, 50, 12), railing(), only=("north", "south", "up", "east", "west"))    # roof handrail
    ram = m.part("ram", anim=stroke(5))
    slide = plate("charcoal", 1, 0) + Paint(lambda f: (f.rect(0, 0, 1, f.h, T("steel", 0)), f.rect(f.w - 1, 0, 1, f.h, T("steel", 0))))
    ram.box((16, 25, 17), (32, 33, 31), plate("charcoal", 1, 0), south=slide, north=slide)
    ram.box((19, 23, 20), (29, 25, 28), bare(0))                       # upper die
    return m


def am3():
    m = Model("assembling-machine-3", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    blue = moulded("blue", 0, 11)
    kick = Paint(lambda f: f.rect(0, f.h - 1, f.w, 1, T("charcoal", -2)))
    base = flat("charcoal", -1) + kick
    b.box((1, 0, 9), (47, 3, 39), base)                                 # flush plinth, shadow kick
    b.box((8, 0, 1), (40, 3, 47), base)
    trim = moulded("charcoal", 0, 14) + Paint(lambda f: f.rect(0, 0, f.w, 2, T("stainless", 0)))
    b.box((3, 3, 11), (45, 15, 37), trim, up=stainless(-1))            # bed with a stainless rail
    table = stainless(-1)
    b.box((10, 3, 37), (38, 14, 46), table, up=rollers(1))             # roller tables
    b.box((10, 3, 2), (38, 14, 11), table, up=rollers(1))
    b.box((16, 15, 18), (32, 17, 30), bare(0), up=slots(0))            # lower die
    led = lamp(None, 4, "led", 0, 1, 9)
    b.box((7, 15, 15), (15, 33, 33), blue, east=flat("blue", -1) + led)    # uprights, work lamps inside
    b.box((33, 15, 15), (41, 33, 33), blue, west=flat("blue", -1) + led)
    b.box((2, 33, 9), (46, 44, 39), blue, south=blue + bars(3), up=stainless(0))        # crown, stainless ledge
    b.box((4, 44, 11), (44, 46, 37), flat("blue"), south=flat("blue") + lamp(None, 1, "led", 0, 30, 1), up=moulded("blue", 0, 13) + bars(3, y=-3))   # cap
    post = stainless(0)
    for x in (8, 38):
        for z in (2, 44):
            b.box((x, 3, z), (x + 2, 24, z + 2), post, **{("east" if x == 8 else "west"): flat("safety") + lamp(0, 2, "amber")})   # light-curtain posts
    drive = flat("graphite") + Paint(lambda f: (f.rect(0, 1, f.w, 1, T("stainless", 0)), f.rect(0, f.h - 2, f.w, 1, T("stainless", -1))))
    for x in (17, 31):
        b.cyl((x, 46, 24), 5, 10, drive, cap=flat("graphite", 1) + rect(None, None, 4, 4, "graphite", -1))   # servo drives
    b.box((40, 46, 33), (42, 52, 35), stainless(-1))                   # status stack
    m.part("status").box((40, 52, 33), (42, 54, 35), flat("go"), glow=True)
    station = flat("graphite")
    b.box((40, 3, 40), (45, 15, 45), station, south=station + lamp(1, 2, "screen", 1, 3, 3) + lamp(1, 2, "screen", 0, 3, 1) + px(1, 7, "stainless", 0, 3, 1))   # control station
    for i, x in enumerate((17, 25)):
        ram = m.part("ram%d" % i, anim=stroke(5, 2, 0 if i == 0 else -3))
        ram.box((x, 25, 17), (x + 6, 32, 31), stainless(-1))
        ram.box((x + 1, 23, 19), (x + 5, 25, 29), bare(0))
    return m


def models():
    return [am1(), am2(), am3()]
