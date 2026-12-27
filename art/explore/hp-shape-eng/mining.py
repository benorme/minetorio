"""Mining: a skid-mounted rotary drill rig. Lattice mast over the hole on the
east, drill floor round it, machine house and driller's cabin down the west.
Ore leaves on the chute to the north."""
from kit import Model, anim
from kit.paint import Paint, at, diagonal, emit, rect
from painters import (NOTHING, T, bare, bars, chequer, door, flat, galv, glass, grating, hatch, hazard, iron, lamp, louvre, nameplate, on, placard, plate, px,
                      ribbed, rows, seam, spokes, xbrace, noise)
from parts import (ALL5, beam, bolts, cabinet, deck, drum, edgebolts, handwheel, motor, pipe, post, rail, rung, slab, strut)


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    yel, dark = plate("yellow", 0, 0), flat("charcoal")
    # skid: two runners, cross beams, tread-plate deck, four jacks on sole plates
    for x in (6, 82):
        b.box((x, 3, 4), (x + 8, 11, 92), dark, side=beam("charcoal", 0, False))
    b.box((14, 6, 8), (82, 11, 90), beam("charcoal", -1, False), up=chequer("charcoal", 0))
    for x in (1, 86):
        for z in (2, 85):
            b.box((x, 0, z), (x + 9, 2, z + 9), flat("steel", -2), only=ALL5)
            b.box((x + 2, 2, z + 2), (x + 7, 16, z + 7), flat("yellow", -1), side=flat("yellow", -1) + on(lambda f: f.rect(0, 10, f.w, 4, T("steel", 1))))
    # mast: lattice tower on a raised drill floor
    mx, mz = 50, 16
    b.box((mx - 2, 11, mz - 4), (mx + 26, 17, mz + 24), dark, side=dark + hazard(0, 0, 28, 3), up=grating("charcoal", 1) + rect(None, None, 14, 14, "grime", 0) + edgebolts(9))
    top = 122
    brace, levels = flat("yellow", -1), (17, 43, 69, 95, top)
    for k, (y0, y1) in enumerate(zip(levels, levels[1:])):                                                     # diagonals, reversed panel by panel
        flip = k % 2
        for z in (mz, mz + 19):
            x0, x1 = (mx + 2, mx + 22) if flip else (mx + 22, mx + 2)
            strut(b, "xy", z, (x0, y0), (x1, y1), 1, 2, brace, only=("north", "south"), solid=False)
        for x in (mx, mx + 23):
            z0, z1 = (mz + 2, mz + 18) if flip else (mz + 18, mz + 2)
            strut(b, "yz", x, (y0, z0), (y1, z1), 1, 2, brace, only=("east", "west"), solid=False)
        if k:                                                                                                  # girts
            for lo, hi, f in (((mx, y0 - 1, mz), (mx + 24, y0 + 1, mz + 1), ("north", "south", "up")), ((mx, y0 - 1, mz + 19), (mx + 24, y0 + 1, mz + 20), ("north", "south", "up")),
                              ((mx, y0 - 1, mz), (mx + 1, y0 + 1, mz + 20), ("east", "west", "up")), ((mx + 23, y0 - 1, mz), (mx + 24, y0 + 1, mz + 20), ("east", "west", "up"))):
                b.box(lo, hi, brace, only=f, solid=False)
    for x in (mx, mx + 21):
        for z in (mz, mz + 17):
            q = b.box((x, 17, z), (x + 3, top, z + 3), flat("yellow"))
    b.box((mx - 2, top, mz - 2), (mx + 26, top + 7, mz + 22), yel, up=plate("yellow", 0, 0) + rect(None, None, 10, 12, "grime", 0) + edgebolts(10),
          south=yel + lamp(5, 5, "lamp", 0, 6, 1) + lamp(17, 5, "lamp", 0, 6, 1))                              # crown block, two floodlights
    for x in (mx + 1, mx + 21):                                                                                # raking backstays to the skid
        strut(b, "yz", x, (11, 84), (top - 14, mz + 19), 2, 3, flat("yellow", -1))
    strut(b, "xy", mz + 9, (32, 48), (mx, 96), 3, 2, flat("yellow", -1))
    # machine house: radiator louvres, doors, vents on the roof, gantry of pipes to the mast
    b.box((8, 11, 24), (40, 48, 66), plate("yellow", 0, 24), east=yel + door(3, -1, 14, 32) + louvre(20, 5, 13, 24, "yellow") + bars(2, x=1, y=1, w=1, h=3) ,
          north=yel + louvre(5, 6, 22, 16, "yellow") + hatch(9, 25, 14, 10), west=yel + louvre(4, 6, 12, 16, "yellow") + louvre(20, 6, 12, 16, "yellow") + hatch(8, 26, 20, 9),
          up=plate("yellow", 0, 18) + bars(2, x=2, y=-4, w=2, h=6))
    b.cyl((17, 48, 41), 7, 5, flat("charcoal", 0), cap=grating("charcoal", 0))                                 # cooling-air outlet
    b.box((27, 48, 35), (37, 55, 47), flat("charcoal"), north=dark + louvre(1, 1, 8, 5), south=dark + louvre(1, 1, 8, 5))     # filter box
    # driller's cabin
    cab = plate("yellow", 0, 0)
    frame = on(lambda f: [f.rect(*r, T("yellow", -1)) for r in ((0, 0, f.w, 1), (0, f.h - 1, f.w, 1), (0, 0, 1, f.h), (f.w - 1, 0, 1, f.h), (f.w // 2, 0, 1, f.h))])
    b.box((8, 11, 68), (36, 44, 90), cab, south=cab + at(2, 4, 24, 15, glass() + frame) + nameplate(17, 23, 8, 5) + hatch(3, 22, 10, 8),
          east=cab + door(2, -1, 13, 30, window=True) + at(16, 4, 5, 13, glass()), west=cab + at(3, 4, 16, 13, glass() + frame))
    b.box((7, 44, 67), (38, 46, 92), flat("yellow", 1), side=flat("yellow", -1))                               # roof with a sun lip
    b.box((8, 11, 66), (36, 40, 68), flat("charcoal", -1), only=("east", "west"))                              # gaiter between house and cabin
    b.box((14, 46, 78), (22, 50, 86), flat("white", -2), east=flat("white", -2) + louvre(1, 1, 6, 3, "white", -2), up=flat("white", -1) + rect(None, None, 5, 5, "charcoal", 0))    # cabin air unit
    # access: steps up the south side, handrails round the open deck
    b.box((40, 0, 90), (52, 8, 92), flat("charcoal", 1), up=grating("charcoal", 1), only=ALL5)
    b.box((40, 0, 92), (52, 4, 95), flat("charcoal", 1), up=grating("charcoal", 1), only=ALL5)
    rail(b, (54, 89), (88, 89), 11)
    rail(b, (89, 44), (89, 90), 11)
    # hydraulics: power pack on the deck, hose loop to the rotary head, hose reel
    b.box((66, 11, 64), (84, 24, 80), dark, south=dark + px(13, 2, "glass", 2, 2, 7) + nameplate(2, 3, 7, 4), up=dark + hatch(2, 3, 7, 7))
    motor(b, (78, 30, 65), 13, "z", 4, "charcoal")
    b.box((68, 24, 68), (73, 33, 74), bare(-1))
    pipe(b, [(70, 33, 71), (70, 40, 71), (70, 40, 37), (70, 64, 37)], 1, "rubber", 2)
    drum(b, (46, 21, 62), 9, 8, rows("charcoal", (1, -1), 1), axis="x", cap=flat("charcoal", 1) + rect(None, None, 6, 6, "steel", -1))      # trailing-cable reel
    for x in (44, 54):
        b.box((x, 11, 58), (x + 2, 23, 66), flat("yellow", -1), only=ALL5)
    # ore chute to the north
    b.box((54, 11, 1), (70, 12, 12), bare(0, True))
    for x in (53, 70):
        b.box((x, 10, 1), (x + 1, 19, 12), bare(-2))
    b.box((53, 3, 6), (71, 10, 9), flat("charcoal", -1))
    # mast ladder
    rung(b, "east", mz + 5, mx + 25, 17, 128, 10)
    # moving: sheave, rotary head on its guides, drill string and bit
    sheave = m.part("sheave", anim=anim("spin", (mx + 12, top + 7, mz + 10), (1, 0, 0), "work", scale=90))
    sheave.cyl((mx + 10, top + 7, mz + 10), 7, 4, flat("steel", -1), axis="x", cap=spokes("charcoal", 1, 2, 2))
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=52, rate=.1, wave="tri"))
    head.box((mx + 4, 84, mz + 3), (mx + 20, 98, mz + 17), flat("charcoal", 1), south=flat("charcoal", 1) + hatch(2, 3, 12, 9) + rect(0, 0, 16, 2, "steel", 0))
    motor(head, (mx + 12, 98, mz + 10), 10, "y", 4, "charcoal")
    head.box((mx + 1, 87, mz + 8), (mx + 23, 92, mz + 12), bare(-1))                                           # guide shoes
    string = m.part("string", parent="head", anim=anim("spin", (mx + 12, 0, mz + 10), (0, 1, 0), "work", scale=180))
    drum(string, (mx + 12, 28, mz + 10), 2, 56, bare(0, True))
    flight = Paint(lambda f: [f.set(x, y, T("steel", 1 if (x + y) % 9 < 2 else -2 if (x + y) % 9 > 6 else -1)) for y in range(f.h) for x in range(f.w)])
    string.cyl((mx + 12, 12, mz + 10), 6, 30, flight, cap=flat("steel", -1))
    return m


def models():
    return [drill()]
