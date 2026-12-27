"""Assembling machine 2: a hydraulic press on a steel deck. Welded box
columns, one big cylinder, a power pack, guards, a ladder: plant with a safety officer."""
from kit import Model, anim
from kit.paint import Paint
from assembler1 import ROLL
from painters import (T, add, bars, bolts, box, chequer, door, fill, hazard, hseam, light, louvre, mesh, plate, recess, ribs, run,
                      shade, slots, smudge, text, vseam)
from shapes import FACES, bolt_heads, handrail, hcyl, ladder_at, lamp, pipe, strut, vcyl


def table(b, z0, z1, end):
    apron = fill("char", .1) + hseam(2)
    b.box((22, 26, z0), (68, 34, z1), apron + louvre(16, 4, 14, 3), up=fill("steel", -.7) + ROLL + box(0, 0, 3, z1 - z0, "char", .5) + box(-1, 0, 3, z1 - z0, "char", .5))
    z = z1 - 6 if end == "south" else z0 + 2
    for x in (24, 61):
        b.box((x, 6, z), (x + 5, 26, z + 4), fill("char", -.2))
    b.box((36, 14, z - 2), (52, 26, z + 6), fill("char", .1) + slots((.4, -1)))     # table drive


def assembler():
    m = Model("assembling-machine-2", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # skid: channel frame and tread plate
    b.box((2, 0, 4), (94, 7, 92), fill("char", -.1) + shade(0, 0, 92, 1, .8) + shade(0, 1, 92, 4, -1) + bolts(y=3, pitch=12, start=6, d=2),
          up=fill("char", .1) + chequer() + vseam(30, 62))
    bed = fill("char", .3) + hseam(4)
    b.box((12, 7, 26), (78, 38, 70), bed + vseam(22, 44), south=bed + vseam(22, 44) + door(3, 8, 16, 19, vent=6) + door(47, 8, 16, 19) + plate(50, 1),
          east=bed + door(6, 8, 14, 19) + door(24, 8, 14, 19, vent=9) + run(12, 2, 10), up=fill("char", 0) + smudge(33, 22, 26, 18, -1.3, "oil"))
    table(b, 70, 93, "south"), table(b, 3, 26, "north")
    b.box((30, 38, 34), (60, 42, 62), fill("steel", -.7), south=fill("steel", -.7) + hazard(0, 0, 30, 4), up=fill("steel", -.2) + slots((0, 0, 0, 0, -1.6, 0), "v"))
    b.box((36, 42, 39), (54, 46, 57), fill("steel", .2), up=fill("steel", 1))
    # four polished posts with daylight between them: the open frame of a press
    for x in (18, 72):
        for z in (32, 64):
            vcyl(b, (x, z), 5, 38, 82, fill("steel", .9) + shade(0, 0, 60, 6, -1.4) + hseam(38), None, n=8)
            vcyl(b, (x, z), 7, 38, 43, fill("char", .5) + bolts(y=2, pitch=3), fill("char", .6), n=8)
            vcyl(b, (x, z), 7, 98, 105, fill("char", .5) + bolts(y=2, pitch=3), fill("char", .4) + box(4, 4, 6, 6, "steel", -.6), n=8)
    cr = fill("blue", .1) + hseam(5)
    b.box((8, 80, 22), (82, 98, 74), cr,
          south=cr + vseam(24, 50) + bars(2, 5, 7, 3, 9) + text("14", 58, 8) + run(26, 6, 11) + run(70, 5, 12, w=2),
          east=cr + vseam(17, 35) + run(18, 6, 10), west=cr + vseam(17, 35), north=cr + vseam(24, 50),
          up=fill("blue", .4) + chequer(2, 2, 70, 48) + bars(2, 26, -3), down=fill("blue", -1))
    b.box((7, 78, 21), (83, 81, 75), fill("char", .5) + bolts(y=1, pitch=6, d=1.5))
    # the main cylinder, standing on the crown as tall as a man and a half
    cy = fill("blue", .2)
    vcyl(b, (45, 48), 20, 98, 103, fill("char", .4) + bolts(y=2, pitch=5, d=1.5), fill("char", .4) + bolts(y=3, pitch=6))
    vcyl(b, (45, 48), 17, 103, 134, cy + hseam(4, 27) + bolts(y=2, pitch=5) + bolts(y=29, pitch=5) + bars(2, 48, 10, 3, 9) + run(20, 5, 18) + run(66, 5, 15), None, n=8)
    vcyl(b, (45, 48), 18, 132, 137, fill("char", .5) + bolts(y=1, pitch=4), cy + bolts(y=3, pitch=5), n=16, down=("char", -1))
    vcyl(b, (45, 48), 10, 137, 148, fill("steel", -.5) + hseam(4), fill("steel", -.1) + smudge(10, 10, 5, 5, -2), n=16)
    # oil tank and pump beside it
    b.box((66, 98, 26), (81, 112, 44), fill("blue", 0) + hseam(3), up=fill("blue", .3) + box(4, 5, 5, 5, "steel", -.6) + run(9, 7, 6, "oil"))
    pipe(b, [(73, 112, 34), (73, 120, 34), (60, 120, 34), (60, 120, 38)], 4, "steel", -.3)
    for z in (30, 39):
        vcyl(b, (12, z), 3, 98, 116, fill("steel", -.4) + shade(0, 0, 40, 3, -1), fill("steel", 0), n=8)          # accumulators
    # people: ladder, rail, console, guard
    ladder_at(b, (83, 7, 44), (84, 115, 54))
    for y in (88,):
        b.box((82, y, 45), (83, y + 1, 53), fill("char", 0))
    handrail(b, (9, 98, 72), (81, 115, 73)), handrail(b, (81, 98, 56), (82, 115, 73))
    cab = fill("char", .3)
    b.box((79, 7, 72), (92, 40, 86), cab + hseam(2), south=cab + door(1, 3, 11, 27) + light(3, 1, 2, 1, "go", 0) + light(8, 1, 2, 1, "amber", 0),
          east=cab + door(2, 3, 11, 27, vent=9), up=cab)
    pipe(b, [(86, 40, 78), (86, 88, 78)] , 2, "galv", -.4)
    pipe(b, [(86, 89, 78), (86, 89, 70), (82, 89, 70)], 2, "galv", -.4)
    b.box((24, 64, 68), (66, 78, 69), mesh("safety", 0), only=("north", "south"), solid=False)
    lamp(b, (34, 77, 66), (56, 78, 68))
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-10, rate=2, wave="tri"))
    vcyl(r, (45, 48), 10, 68, 88, fill("steel", 1.4), n=16)
    r.box((11, 60, 26), (79, 69, 70), fill("blue", .2) + hseam(6) + bolts(y=2, pitch=7) + hazard(0, 7, 68, 2), up=fill("blue", 0))
    r.box((32, 54, 37), (58, 60, 59), fill("steel", -.2) + bolts(y=2, pitch=6))
    return m


def models():
    return [assembler()]
