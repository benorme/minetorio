"""Assemblers: straight-side power presses. One tall blue press stands on the
west two thirds of the slab; its drive and service gear stand on the east.
Tier 1 is mechanical (flywheel, belts, open tables), tier 2 hydraulic (main
cylinder, power pack under a service platform), tier 3 servo (twin torque
motors, a bank of drive cabinets, stainless)."""
import math
from kit import Model, anim
from kit.paint import Paint, at, rect
from painters import (NOTHING, T, bare, bars, cast, chequer, cols, door, drips, fan, flat, galv, grating, hatch, hazard, iron, lamp, louvre, mesh, moulded,
                      nameplate, on, placard, plate, px, railing, ribbed, rivets, rows, seam, spokes, stainless)
from parts import (ALL5, beam, bolts, cabinet, deck, drum, edgebolts, handwheel, motor, pipe, post, rail, rung, slab, strut)


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def rollers(d=0):
    """Roller table from above: each roller lit along its top, dark between."""
    return rows("steel", (0, 1, 0, -3), d)


def slots():
    """Bolster plate: T-slots front to back."""
    return bare(0) + on(lambda f: [(f.rect(x, 0, 1, f.h, T("steel", -3)), f.rect(x + 1, 0, 1, f.h, T("steel", 1))) for x in range(5, f.w - 1, 8)])


def table(b, x0, x1, z0, z1, y, m="charcoal", top=None, legs=True):
    """A free-standing roller table: side channels, bed, four legs."""
    b.box((x0, y - 4, z0), (x1, y, z1), flat(m), up=(top or rollers()) + on(lambda f: (f.rect(0, 0, 2, f.h, T(m, 1)), f.rect(f.w - 2, 0, 2, f.h, T(m, 1)))))
    if legs:
        for x in (x0 + 1, x1 - 4):
            for z in ((z0 + 1, z1 - 4)):
                b.box((x, 3, z), (x + 3, y - 4, z + 3), beam(m), only=("north", "south", "east", "west"))


def am1():
    m = Model("assembling-machine-1", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    slab(b, 3, 4, 93, 92, stain=on(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if (x - 74) ** 2 + (y - 74) ** 2 < 90 or 25 < x < 50 and 64 < y < 70]))
    blue = cast("blue")
    # press: bed, bolster, uprights, crown
    b.box((8, 3, 22), (68, 6, 70), iron(-1), up=iron(-1) + edgebolts(11))                                       # sole plate, bolted down
    b.box((11, 6, 25), (65, 25, 67), iron(), south=iron() + hatch(20, 5, 16, 10) + nameplate(4, 4, 9, 6) + drips(20, 15, 16, 5), east=iron() + hatch(12, 5, 18, 10))      # bed
    b.box((17, 25, 30), (59, 28, 62), bare(-1), up=slots())                                                    # bolster
    b.box((29, 28, 38), (47, 32, 54), bare(0), up=bare(0) + rect(None, None, 8, 6, "steel", 0))               # lower die
    side = blue + on(lambda f: (f.rect(4, 6, f.w - 8, f.h - 12, T("blue", -1)), f.rect(4, 6, f.w - 8, 1, T("blue", -3)), f.rect(4, f.h - 7, f.w - 8, 1, T("blue", 1))))   # cast web, recessed
    b.box((9, 25, 28), (22, 74, 64), blue, east=blue + rect(-1, 0, 4, 49, "steel", 0) + rect(0, 0, 4, 49, "steel", 0), west=side)       # uprights, gib strips on the inner faces
    b.box((54, 25, 28), (67, 74, 64), blue, west=blue + rect(-1, 0, 4, 49, "steel", 0) + rect(0, 0, 4, 49, "steel", 0), east=side)
    b.box((5, 74, 24), (71, 97, 68), blue, south=blue + bars(1) + hatch(22, 5, 22, 12) + nameplate(48, 6, 10, 6),
          up=blue + rivets(6, 1, True, True) + bars(1, x=3, y=-4, w=2, h=6))                                    # crown
    drum(b, (18, 97, 46), 14, 36, flat("blue"), axis="x", cap=flat("blue"))                  # bull-gear housing over the crown
    b.box((30, 110, 43), (36, 114, 49), iron(1))                                                               # breather and oil filler
    for x in (7, 63):
        for z in (27, 60):
            b.box((x, 97, z), (x + 5, 101, z + 5), bare(-1), up=bare(0) + rect(None, None, 2, 2, "steel", 2))   # tie-rod nuts
    # drive: flywheel on the crankshaft, floor motor, two belts
    b.box((71, 80, 42), (76, 90, 52), iron(0))                                                                 # crankshaft bearing
    b.box((71, 3, 70), (91, 6, 90), iron(-1), up=iron(-1) + edgebolts(8))                                      # motor bedplate
    motor(b, (70, 14, 80), 13, "x", 7, "cast")
    b.box((83, 12, 78), (85, 16, 82), flat("steel"))
    drum(b, (85, 14, 80), 4, 5, flat("cast", 1), axis="x", cap=bare(-1))                                        # motor pulley
    for (y0, z0), (y1, z1) in (((15, 84), (90, 66)), ((10, 78), (69, 32))):
        strut(b, "yz", 85, (y0, z0), (y1, z1), 4, 1, flat("rubber", 1))                                        # drive belt, tight and slack side
    # service: starter, lubricator, operator's stand
    b.box((71, 34, 34), (78, 56, 46), flat("charcoal"), east=flat("charcoal") + hatch(1, 1, 10, 20, False) + lamp(3, 4, "red") + lamp(6, 4, "go") + rect(7, 11, 1, 4, "steel", 1),
          south=flat("charcoal") + placard(1, 3))                                                              # starter box
    b.box((67, 36, 36), (71, 38, 44), iron(), only=ALL5)
    pipe(b, [(74, 34, 40), (74, 4, 40), (74, 4, 70)], 1, "galv")                                              # its conduit, down and along to the motor
    b.box((56, 48, 64), (62, 57, 68), flat("cast", 1), south=flat("cast", 1) + px(2, 2, "glass", 2, 2, 5), up=flat("steel"))    # lubricator with sight glass
    for x in (57, 60):
        b.box((x, 57, 65), (x + 1, 74, 66), flat("copper"), only=("south", "east", "west"))                    # oil lines up to the crank bearings
    b.box((14, 3, 76), (20, 22, 82), iron(0))                                                                  # two-hand control stand
    b.box((11, 22, 75), (23, 26, 83), flat("charcoal", 1), up=flat("charcoal", 1) + rect(2, 3, 2, 2, "go", 0) + rect(-3, 3, 2, 2, "go", 0) + rect(5, 3, 2, 2, "valve", 2))
    table(b, 26, 50, 70, 91, 24, "cast")
    table(b, 26, 50, 5, 22, 24, "cast")
    b.box((26, 24, 72), (50, 25, 88), bare(1), up=bare(1) + on(lambda f: [seam(f, 0, y, f.w, 1) for y in (5, 11)]))        # strip stock on the infeed
    rung(b, "west", 36, 3, 3, 114, 10)                                                                        # ladder to the crown
    for y in (30, 76, 94):
        b.box((4, y, 40), (9 if y < 74 else 5, y + 1, 41), flat("safety"), only=("up", "north", "south", "down"))
    ram = m.part("ram", anim=stroke(12))
    slide = iron(1) + rect(0, 0, 3, 99, "steel", 0) + rect(-1, 0, 3, 99, "steel", 0)
    ram.box((22, 52, 32), (54, 68, 60), iron(1), south=slide + hatch(9, 3, 14, 9), north=slide)
    ram.box((30, 47, 39), (46, 52, 53), bare(0))
    drum(ram, (38, 68, 46), 5, 14, bare(0))                                                                    # pitman screw
    w = m.part("flywheel", anim=anim("spin", (82, 85, 46), (1, 0, 0), "work", scale=120))
    drum(w, (76, 85, 46), 5, 16, bare(0), axis="x")
    rim = flat("cast", 1)
    for k in range(12):                                                                                        # rim in twelve segments, turned face outward
        w.box((82, 102, 40), (89, 107, 52), rim, up=bare(0, m="cast"), only=("east", "west", "up", "down"), rot=("x", 30 * k, (82, 85, 46)))
    for k in range(3):                                                                                         # six spokes, as three bars through the hub
        w.box((84, 67, 44), (87, 103, 48), flat("cast", 0), only=("east", "west", "north", "south"), rot=("x", 60 * k, (84, 85, 46)))
    return m


def am2():
    m = Model("assembling-machine-2", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    slab(b, 2, 2, 94, 94, stain=on(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if (x - 78) ** 2 + (y - 66) ** 2 < 60]))
    blue, dark = plate("blue", 0, 0), plate("charcoal", 0, 0)
    # press: welded bed and frame
    b.box((6, 3, 20), (70, 6, 74), flat("charcoal", -1), up=flat("charcoal", -1) + edgebolts(12))
    b.box((8, 6, 22), (68, 27, 72), plate("charcoal", 0, 30), south=dark + hatch(5, 4, 14, 13) + hatch(41, 4, 14, 13) + hazard(21, 0, 18, 3))     # bed, crush-edge tape
    b.box((18, 27, 30), (58, 30, 64), bare(-1), up=slots())                                                    # bolster
    b.box((27, 30, 38), (49, 34, 56), bare(0))                                                                 # lower die
    rib = blue + on(lambda f: [seam(f, 0, y, f.w, 1) for y in (14, 32)])
    leg = blue + on(lambda f: [(f.rect(x, 0, 2, f.h, T("blue", 1)), f.rect(x + 2, 0, 2, f.h, T("blue", -1))) for x in (10, 26)])
    for x in (8, 54):                                                                                          # uprights, stiffener ribs outside
        b.box((x, 27, 26), (x + 14, 76, 68), rib, **{"west" if x == 8 else "east": leg, "east" if x == 8 else "west": blue + rect(0, 0, 4, 49, "steel", 0) + rect(-1, 0, 4, 49, "steel", 0)})
    b.box((4, 76, 22), (72, 101, 72), plate("blue", 0, 34), south=plate("blue", 0, 34) + louvre(26, 7, 18, 11, "blue") + bars(2) + nameplate(50, 5, 10, 6) + lamp(None, -1, "lamp", 0, 14, 1),
          up=plate("blue", 0, 34) + bars(2, x=3, y=-4, w=2, h=6) + hatch(6, 8, 14, 14))                         # crown, work light under its lip
    # main cylinder, prefill valve, lifting lugs
    drum(b, (38, 101, 47), 17, 2, flat("charcoal", -1), cap=flat("charcoal", -1) + edgebolts(7, 6))              # cylinder flange
    drum(b, (38, 103, 47), 13, 13, flat("charcoal", 1), cap=flat("charcoal", 1) + edgebolts(6, 5))
    drum(b, (38, 116, 47), 6, 6, flat("steel", -1), cap=flat("steel"))                                         # prefill valve
    for x in (6, 66):
        for z in (24, 66):
            b.box((x, 101, z), (x + 4, 105, z + 3), flat("steel", -1), only=ALL5)
    # service side: platform on posts, power pack under it, ladder through the rail
    deck(b, (72, 74, 20), (93, 76, 72))
    for z in (21, 68):
        post(b, 89, z, 3, 74)
    b.box((73, 3, 24), (91, 5, 64), flat("charcoal", -1), only=ALL5)                                           # drip tray
    b.box((74, 5, 26), (90, 21, 62), dark, east=dark + hatch(4, 3, 12, 10) + px(28, 3, "glass", 2, 2, 9) + placard(20, 4), up=dark + hatch(2, 4, 9, 9))   # hydraulic reservoir
    motor(b, (82, 27, 28), 15, "z", 5, "blue")                                                                 # pump motor
    b.box((78, 22, 45), (86, 31, 52), iron(1))                                                                 # pump
    b.box((75, 21, 54), (89, 33, 61), bare(-1), east=bare(-1) + on(lambda f: [f.rect(x, 3, 3, 5, T("charcoal", 0)) for x in (0, 4)]))     # valve manifold
    for z in (30, 38):
        b.box((72, 40, z), (77, 66, z + 5), flat("blue", -1), up=flat("steel")).cylinder = (1, (74.5, 0, z + 2.5), 3)       # accumulators
    pipe(b, [(80, 33, 57), (80, 88, 57), (72, 88, 57)], 1, "steel")                                            # pressure line into the crown
    pipe(b, [(85, 33, 58), (85, 109, 58), (50, 109, 58)], 2, "galv")                                           # main line up to the cylinder
    rung(b, "south", 76, 73, 3, 93, 10)
    rail(b, (92, 20), (92, 72), 76)
    rail(b, (72, 20), (92, 20), 76)
    rail(b, (87, 72), (93, 72), 76)
    # control cabinet, operator's console, light curtain
    cabinet(b, (4, 3, 77), (20, 39, 87), "charcoal")
    pipe(b, [(12, 5, 77), (12, 5, 74)], 1, "galv")
    b.box((58, 3, 79), (64, 23, 85), flat("charcoal"))
    b.box((55, 23, 78), (67, 25, 88), flat("charcoal", 1))
    with b.rotated("x", 25, (61, 25, 87)):
        b.box((55, 25, 78), (67, 27, 88), flat("steel", -1), up=flat("steel", -1) + lamp(2, 2, "screen", 0, 4, 3) + rect(8, 2, 2, 2, "go", 0) + rect(8, 6, 2, 2, "valve", 2) + px(2, 7, "ink", 0, 4, 1))
    table(b, 24, 52, 74, 92, 25, "charcoal")
    table(b, 24, 52, 4, 20, 25, "charcoal")
    ram = m.part("ram", anim=stroke(12))
    slide = flat("blue", -1) + rect(0, 0, 3, 99, "steel", 0) + rect(-1, 0, 3, 99, "steel", 0)
    ram.box((22, 55, 31), (54, 70, 63), flat("blue", -1), south=slide + hatch(10, 3, 12, 8), north=slide)
    ram.box((28, 49, 39), (48, 55, 55), bare(0))
    drum(ram, (38, 70, 47), 8, 12, bare(1))                                                                    # main ram
    return m


def am3():
    m = Model("assembling-machine-3", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    slab(b, 1, 1, 95, 95, 2, joint=False)
    blue, dark, ss = moulded("blue", 0, 0), moulded("charcoal", 0, 0), stainless()
    b.box((4, 2, 14), (92, 5, 80), flat("graphite", -1))                                                       # recessed kick
    b.box((3, 5, 13), (72, 26, 81), moulded("charcoal", 0, 23), up=stainless(-1),
          south=moulded("charcoal", 0, 23) + on(lambda f: f.rect(0, 0, f.w, 2, T("stainless", 0))), east=dark + on(lambda f: f.rect(0, 0, f.w, 2, T("stainless", 0))))     # bed, stainless rail
    b.box((17, 26, 30), (55, 29, 64), bare(0), up=slots())
    b.box((25, 29, 38), (47, 33, 56), stainless(0))
    led = lamp(4, 6, "led", 0, 1, 38)
    for x in (5, 55):
        b.box((x, 26, 22), (x + 13, 78, 72), moulded("blue", 0, 0), south=blue + on(lambda f: seam(f, 0, 26, f.w, 1)), **{"east" if x == 5 else "west": flat("blue", -1) + rect(0, 0, 2, 99, "stainless", 0) + led})
    b.box((2, 78, 18), (72, 81, 77), stainless(0))                                                             # sealed ledge
    top = moulded("blue", 0, 24)
    b.box((3, 81, 19), (71, 103, 76), top, south=moulded("blue", 0, 23) + bars(3) + lamp(None, -3, "led", 0, 40, 1),
          up=top + bars(3, x=3, y=-4, w=2, h=6) + on(lambda f: [f.rect(*r, T("stainless", -1)) for r in ((0, 0, f.w, 2), (0, f.h - 2, f.w, 2), (0, 0, 2, f.h), (f.w - 2, 0, 2, f.h))]))      # crown in a stainless coaming
    for x in (22, 52):                                                                                         # twin torque motors
        drum(b, (x, 103, 47), 13, 2, stainless(-1), cap=stainless(-1))
        drum(b, (x, 105, 47), 11, 14, flat("graphite", 1) + on(lambda f: [f.rect(0, y, f.w, 1, T("graphite", -1)) for y in (3, 6, 9)] and f.rect(0, 1, f.w, 1, T("stainless", 0))),
             cap=flat("graphite", 1) + rect(None, None, 12, 12, "graphite", 0) + rect(None, None, 6, 6, "stainless", -1))
    b.box((33, 105, 44), (41, 110, 50), flat("graphite", 1))                                                   # brake and encoder housing between them
    # drive cabinets on the service side, cable tray over to the motors
    front = moulded("white", -2, 0) + on(lambda f: [door(x, 4, 17, 50)(f) for x in (1, 19, 37)] and [louvre(x + 4, 40, 9, 9, "white", -2)(f) for x in (1, 19, 37)] and None)
    b.box((74, 5, 20), (92, 63, 76), moulded("white", -2, 0), east=front + lamp(5, 8, "screen", 1, 5, 3) + lamp(24, 8, "go") + lamp(42, 8, "go"), up=moulded("white", -2, 18))
    for z in (26, 54):                                                                                         # roof coolers
        b.box((77, 63, z), (89, 68, z + 14), flat("graphite", 1), up=grating("graphite", 1), only=ALL5)
    deckfloor = stainless(-1)
    b.box((72, 60, 44), (74, 63, 50), stainless(-2), only=ALL5)
    pipe(b, [(83, 68, 47), (83, 108, 47), (63, 108, 47)], 3, "stainless", -1)                                  # cable duct
    # feed conveyors, light curtains, console on an arm
    for z0, z1 in ((82, 95), (1, 12)):
        table(b, 20, 54, z0, z1, 25, "stainless")
        zz = z1 - 3 if z0 > 40 else z0
        for x in (15, 56):
            b.box((x, 2, zz), (x + 2, 54, zz + 2), flat("graphite", 1), **{"east" if x == 15 else "west": flat("safety", 1) + rect(0, 2, 1, 28, "ink", 0) + lamp(0, 0, "go")})
    b.box((65, 2, 89), (68, 34, 92), stainless(0))
    b.box((60, 34, 87), (73, 45, 90), flat("graphite"), south=flat("graphite", 1) + lamp(1, 1, "litglass", 1, 11, 7) + lamp(2, 2, "screen", 1, 4, 1) + lamp(2, 4, "screen", 0, 7, 1) + lamp(9, 2, "go") + rect(2, 9, 2, 1, "valve", 2))
    b.box((66, 103, 68), (69, 112, 71), stainless(-1))
    m.part("stack").box((66, 112, 68), (69, 116, 71), flat("go"), glow=True)
    b.box((66, 116, 68), (69, 118, 71), flat("graphite", 1))
    # crown access
    rung(b, "west", 42, 1, 2, 120, 10)
    rail(b, (3, 19), (71, 19), 103, "stainless", 15)
    for i, x in enumerate((19, 37)):
        ram = m.part("ram%d" % i, anim=stroke(12, 2, 0 if i == 0 else -6))
        ram.box((x, 54, 32), (x + 16, 72, 62), moulded("graphite", 1, 0), south=flat("graphite", 1) + rect(0, 0, 2, 99, "stainless", 0) + rect(-1, 0, 2, 99, "stainless", 0) + nameplate(5, 4, 6, 4, "stainless"))
        ram.box((x + 2, 47, 38), (x + 14, 54, 56), stainless(0))
        drum(ram, (x + 8, 72, 47), 5, 12, stainless(1))
    return m


def models():
    return [am1(), am2(), am3()]
