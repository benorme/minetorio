"""Mining: a continuous-flight-auger drilling rig. Ore leaves to the north.
The mast and auger stand to the east, the machine house runs down the west."""
from kit import Model, anim
from kit.paint import Paint, diagonal
from painters import (T, bare, bars, chequer, flat, glass, hazard, ladder, lamp, louvre, placard, plate, px, railing, rows, spokes, xbrace)


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    yel = plate("yellow", 0, 10)
    beam = plate("charcoal", 0, 0) + Paint(lambda f: f.rect(0, 0, f.w, 1, T("charcoal", 1)))
    b.box((2, 0, 1), (8, 4, 47), beam)                              # skid runners
    b.box((40, 0, 1), (46, 4, 47), beam)
    b.box((8, 2, 1), (40, 4, 47), flat("charcoal", -1), up=chequer("charcoal", -1))    # deck
    east = yel + louvre(3, 5, 9, 6, "yellow", 0) + px(14, 4, "yellow", -2, 6, 14) + px(18, 10, "steel", 0) + bars(2)
    b.box((3, 4, 16), (21, 22, 38), yel, east=east, up=plate("yellow", 0, 9) + bars(2, y=-3))    # machine house: louvres, door
    for x, z in ((4, 18), (18, 18), (4, 35), (18, 35)):
        b.box((x, 22, z), (x + 2, 24, z + 2), flat("steel", -1))    # lifting lugs
    cab = plate("yellow", 0, 0)
    b.box((3, 4, 38), (19, 14, 46), cab, east=cab + placard(3, 3), south=cab + louvre(3, 4, 10, 3, "yellow", 0))    # control cab, lower half
    pane = glass() + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("yellow", -1)), f.rect(0, 0, 1, f.h, T("yellow", -1)), f.rect(f.w - 1, 0, 1, f.h, T("yellow", -1))))
    for lo, hi in (((3, 14, 38), (19, 18, 44)), ((3, 18, 38), (19, 22, 41))):
        b.box(lo, hi, cab, east=cab + px(1, 1, "glass", 0, 99, 2), west=cab + px(0, 1, "glass", 0, 99, 2)).noedge = True       # stepped sides under the screen
    with b.rotated("x", -35, (11, 14, 45.5)):                       # raked windscreen
        b.box((4, 14, 45), (18, 24, 46), flat("yellow", -1), south=pane)
    skirt = bare(-1)
    b.box((25, 4, 7), (39, 7, 21), skirt, side=skirt + hazard(0, 0, 14, 3), up=flat("graphite", -1) + Paint(lambda f: [f.set(x, y, T("steel", -1)) for y in range(f.h) for x in range(f.w) if x in (0, f.w - 1) or y in (0, f.h - 1)]))   # collar skirt
    leg = plate("yellow", 0, 0)
    for x in (24, 36):
        b.box((x, 4, 12), (x + 4, 60, 16), leg)                     # mast legs
    b.box((22, 60, 10), (42, 64, 18), yel, south=yel + px(7, -2, "charcoal", 0, 6, 1) + lamp(8, -1, "lamp", 0, 4, 1))   # crown block, floodlights
    for x in (25, 37):                                              # backstays
        with b.rotated("x", -30, (x + 1, 52, 15)):
            b.box((x, -2, 14), (x + 2, 52, 16), flat("yellow", -1))
    b.box((28, 4, 1), (36, 5, 7), bare(0, True))                    # spoil lip
    b.box((28, 5, 1), (29, 7, 7), bare(-1))
    b.box((35, 5, 1), (36, 7, 7), bare(-1))
    drum = flat("charcoal", 1) + rows("charcoal", (1, 0), 0)
    b.cyl((27, 9, 36), 4, 10, drum, axis="x", cap=flat("charcoal", 0) + px(3, 3, "steel", -1, 2, 2))    # cable reel
    b.box((26, 4, 33), (27, 10, 39), flat("charcoal"))
    b.box((37, 4, 33), (38, 10, 39), flat("charcoal"))
    b.box((45, 4, 22), (46, 9, 46), railing(), only=("east", "west", "up", "north", "south"))     # handrail
    sheave = m.part("sheave", anim=anim("spin", (32, 64, 14), (1, 0, 0), "work", scale=90))
    sheave.cyl((31, 64, 14), 3, 2, flat("charcoal", 1), axis="x", cap=spokes("charcoal", 1, 1, 1))
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=28, rate=.1, wave="tri"))
    gear = plate("charcoal", 1, 0)
    head.box((27, 44, 9), (37, 52, 19), gear, south=gear + px(0, 0, "yellow", 0, 10, 3), east=gear + px(0, 0, "yellow", 0, 10, 3), west=gear + px(0, 0, "yellow", 0, 10, 3))
    head.box((29, 52, 11), (35, 55, 17), plate("charcoal", 0, 0))   # motor on the head
    auger = m.part("auger", parent="head", anim=anim("spin", (32, 0, 14), (0, 1, 0), "work", scale=180))
    flight = diagonal(T("steel", -1), T("steel", 1), 2)
    auger.cyl((32, 6, 14), 3, 38, flight)
    return m


def models():
    return [drill()]
