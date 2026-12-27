"""Assembling machine 1: a mechanical straight-side press, belt-driven from a
single-cylinder oil engine. Cast iron, riveted blue plate, open wheel."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, chequer, door, fill, hazard, hseam, light, louvre, plate, polish, recess, ribs,
                      riveted, run, shade, slots, smudge, text, vseam, wheel)
from shapes import FACES, bolt_heads, round_cap, hcyl, lamp, pipe, slab, strut, vcyl

ROLL = slots((.9, .3, -.6, -2.2))


def table(b, z0, z1, end):
    """Feed table: a roller bed on an angle-iron frame."""
    apron = fill("iron", .1) + bolts(y=2, pitch=9, start=3)
    b.box((24, 24, z0), (62, 30, z1), apron, up=fill("steel", -.9) + ROLL + box(0, 0, 2, z1 - z0, "iron", .3) + box(-1, 0, 2, z1 - z0, "iron", .3))
    z = z1 - 5 if end == "south" else z0 + 1
    for x in (25, 57):
        b.box((x, 4, z), (x + 4, 24, z + 4), fill("iron", -.2))
        b.box((x - 1, 4, z - 1), (x + 5, 5, z + 5), fill("iron", .2))
    b.box((29, 10, z + 1), (57, 12, z + 3), fill("iron", -.4))


def assembler():
    m = Model("assembling-machine-1", (3, 3), "none", res=32, contact=0, pose={"work": .3, "progress": .3})
    b = m.part("body")
    slab(b, 2, 4, 94, 92)
    # bed: one casting, ribbed, on a bolted flange
    b.box((10, 4, 26), (76, 8, 70), fill("iron", .1), up=fill("iron", .2) + bolts(y=2, pitch=10, start=3, d=2) + bolts(y=-3, pitch=10, start=3, d=2))
    bed = fill("iron", -.1) + ribs(16, 3, .6, start=7) + hseam(3)
    b.box((14, 8, 30), (72, 32, 66), bed, south=bed + recess(24, 8, 11, 12) + plate(46, 6),
          east=fill("iron", -.1) + ribs(12, 3, .6, start=4) + smudge(20, 14, 9, 14, -1.6, "oil"), up=fill("iron", 0) + smudge(29, 18, 24, 14, -1.2, "oil"))
    table(b, 66, 92, "south"), table(b, 4, 30, "north")
    # bolster and lower die
    b.box((28, 32, 34), (58, 36, 62), fill("steel", -.9), south=fill("steel", -.9) + hazard(0, 1, 30, 3), up=fill("steel", -.3) + slots((0, 0, 0, 0, -1.5, 0), "v"))
    b.box((35, 36, 40), (51, 40, 56), fill("steel", -.2), up=fill("steel", .7))
    # uprights: riveted box columns
    up = fill("blue", .1) + riveted(5)
    for x in (14, 58):
        b.box((x, 32, 32), (x + 14, 68, 64), up, south=up + run(3, 6, 16) + run(10, 20, 14),
              east=fill("blue", 0) + riveted(5) + vseam(16) + door(4, 12, 11, 17) + run(22, 4, 22, w=2))
        b.box((x - 2, 32, 30), (x + 16, 36, 66), fill("iron", .3) + bolts(y=1, pitch=5, d=1.6))
    # crown
    crown = fill("blue", .1) + riveted(5)
    b.box((10, 68, 28), (76, 88, 68), crown,
          south=crown + vseam(20, 45) + bars(1, 5, 6) + text("07", 11, 7) + recess(26, 6, 14, 9, "iron") + bolts(y=8, pitch=11, start=28) + run(24, 3, 14) + run(47, 3, 11),
          east=crown + smudge(20, 12, 13, 12, -1.8, "oil"),
          up=fill("blue", .1) + riveted(5) + vseam(20, 45) + bars(1, 5, -6) + smudge(46, 18, 18, 14, -.9), down=fill("blue", -.8))
    b.box((9, 66, 27), (77, 69, 69), fill("iron", .2) + bolts(y=0, pitch=6, d=1.4))
    bolt_heads(b, [(17, 34), (17, 62), (69, 34), (69, 62)], 88, 3, h=4)
    b.box((28, 88, 38), (60, 95, 58), fill("iron", .1) + bolts(y=5, pitch=6), up=fill("blue", .2) + hseam(10) + bolts(y=1, pitch=6))     # crank cover
    b.box((41, 95, 46), (45, 98, 50), fill("steel", -.8))             # oil cup
    lamp(b, (36, 65, 64), (50, 66, 66))
    # wheel shaft and outboard bearing
    hcyl(b, "x", (84, 48), 5, 76, 80, lambda a: ("steel", -.6), n=8)
    # oil engine on its own plinth
    b.box((78, 4, 34), (94, 12, 64), fill("concrete", -.5))
    case = fill("iron", 0)
    b.box((80, 12, 38), (92, 30, 60), case + bolts(y=2, pitch=5) + hseam(9), east=case + door(5, 3, 11, 11) + hseam(1) + run(14, 13, 5, "oil"))
    b.box((82, 30, 40), (91, 42, 52), fill("iron", .4) + slots((.5, -1.9)), up=fill("iron", .2) + bolts(y=1, pitch=3))     # finned barrel
    vcyl(b, (87, 12), 3, 4, 116, fill("rust", -.9) + smudge(12, 0, 40, 60, -2), cap=fill("oil", -1), n=8)               # exhaust
    b.box((84, 24, 14), (90, 29, 38), fill("rust", -.3))
    b.box((83, 115, 7), (91, 116, 16), fill("char", .3), rot=("x", 32, (87, 116, 7)))                                  # rain flap
    hcyl(b, "x", (13, 80), 7, 79, 93, lambda a: ("char", .3 if a in (2, 11) else -.2), (None, fill("char", 0) + bars(1, 6, 4, 2, 5)), n=8)   # fuel drum
    b.box((80, 4, 75), (92, 7, 85), fill("iron", 0))
    pipe(b, [(86, 20, 80), (86, 24, 80), (86, 24, 60)], 2, "copper", -1)
    # flat belt, engine pulley to wheel
    belt = fill("rubber", 1.1)
    strut(b, "x", (81, 85), (26, 40), (80, 23), belt, 1)
    strut(b, "x", (81, 85), (26, 58), (80, 73), belt, 1)
    # ram and slides
    b.box((28, 40, 44), (30, 66, 52), fill("steel", .2)), b.box((56, 40, 44), (58, 66, 52), fill("steel", .2))
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-10, rate=2, wave="tri"))
    r.box((31, 56, 38), (55, 70, 58), fill("iron", .5) + bolts(y=3, pitch=6, d=1.6) + hseam(9), down=fill("iron", -.5))
    r.box((36, 50, 42), (50, 56, 54), fill("steel", .2))
    w = m.part("wheel", anim=anim("spin", (83, 84, 48), (1, 0, 0), "work", scale=60))
    spokes = wheel("iron", 6, 6, 6, .6)

    face = round_cap(spokes, 29.8, 16)
    hcyl(w, "x", (84, 48), 30, 80, 87, lambda a: ("iron", 1.7 if a in (1, 2, 4, 5) else .4), n=16)
    for d, x in (("west", 80), ("east", 86)):
        w.box((x, 54, 18), (x + 1, 114, 78), None, solid=False, **{d: face}).facet = "lrtb"
    hcyl(w, "x", (84, 48), 5, 78, 91, lambda a: ("steel", 0), (None, fill("steel", .8) + bolts(y=2, pitch=3)), n=8)
    return m


def models():
    return [assembler()]
