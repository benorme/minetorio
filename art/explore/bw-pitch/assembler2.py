"""Assembling machine 2: a hydraulic press on a steel deck. Welded box
columns, one big cylinder, a power pack, guards, a ladder: plant with a safety officer."""
from kit import Model, anim
from kit.paint import Paint
from assembler1 import ROLL
from painters import (coat, pool, worn, T, add, bars, bolts, box, chequer, door, fill, hazard, hseam, light, louvre, mesh, plate, recess, ribs, run,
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
    col = coat("blue", .4, .2, seed=3, ragged=10)
    for x in (12, 62):
        s = col + vseam(3, 11) + shade(5, 6, 6, 22, -.8) + bolts(x=1, pitch=6)
        b.box((x, 38, 30), (x + 16, 76, 66), s, south=s + run(9, 28, 9), east=col + ribs(12, 2, .7, start=6) + hseam(18) + box(8, 22, 6, 6, "steel", -.5) + run(9, 28, 10),
              west=col + ribs(12, 2, .7, start=6) + hseam(18))
        b.box((x - 2, 38, 28), (x + 18, 41, 68), fill("char", .6) + bolts(y=1, pitch=5, d=1.5))
    cr = coat("blue", .7, .25, seed=6, ragged=9) + hseam(5)
    b.box((8, 76, 22), (82, 100, 74), cr,
          south=cr + vseam(24, 50) + bars(2, 5, 9, 3, 11) + louvre(28, 9, 19, 9) + text("14", 58, 9) + run(26, 6, 15) + run(70, 5, 18, w=2),
          east=cr + vseam(17, 35) + door(20, 7, 12, 15) + run(18, 6, 12), west=cr + vseam(17, 35) + louvre(20, 9, 12, 9), north=cr + vseam(24, 50),
          up=worn("blue", .3, seed=4, k=.8) + pool(16, 40, 26, 1.0) + pool(66, 34, 22, .9) + chequer(2, 2, 70, 48) + bars(2, 5, -5) + vseam(37), down=fill("blue", -1))
    b.box((7, 74, 21), (83, 77, 75), fill("char", .5) + bolts(y=1, pitch=6, d=1.5))
    # on the crown: cylinder, side cylinders, tank, pump
    vcyl(b, (42, 50), 15, 100, 112, fill("char", .3) + bolts(y=9, pitch=6, d=1.5) + hseam(3), fill("char", .5) + bolts(y=3, pitch=6, start=9), n=16)
    vcyl(b, (42, 50), 10, 112, 120, fill("steel", -.6) + hseam(4), fill("steel", -.2) + smudge(10, 10, 5, 5, -2), n=16)
    b.box((56, 100, 26), (80, 112, 42), fill("blue", 0) + hseam(3) + vseam(12), up=fill("blue", .4) + pool(12, 8, 16, 1.0) + box(4, 5, 5, 5, "steel", -.6) + run(9, 7, 6, "oil"))
    hcyl(b, "x", (106, 62), 5, 60, 80, lambda a: ("char", (.7, -1.1)[a % 2] if 3 < a < 17 else .2), (fill("char", .4), fill("char", .4)), n=8)
    b.box((62, 100, 58), (78, 102, 67), fill("char", 0))
    pipe(b, [(62, 107, 40), (62, 107, 47), (54, 107, 47)], 3, "steel", -.3)
    pipe(b, [(66, 106, 58), (66, 106, 41)], 3, "steel", -.6)
    for z in (30, 39):
        vcyl(b, (16, z), 3, 100, 116, fill("steel", -.4) + shade(0, 0, 40, 3, -1), fill("steel", 0), n=8)          # accumulators
    # people: ladder, rail, console, guard
    ladder_at(b, (83, 7, 26), (84, 116, 36))
    for y in (52, 88):
        b.box((82, y, 27), (83, y + 1, 35), fill("char", 0))
    handrail(b, (9, 100, 23), (82, 116, 24)), handrail(b, (9, 100, 24), (10, 116, 73)), handrail(b, (9, 100, 72), (56, 116, 73))
    cab = fill("char", .3)
    b.box((79, 7, 72), (92, 40, 86), cab + hseam(2), south=cab + door(1, 3, 11, 27) + light(3, 1, 2, 1, "go", 0) + light(8, 1, 2, 1, "amber", 0),
          east=cab + door(2, 3, 11, 27, vent=9), up=cab)
    pipe(b, [(86, 40, 78), (86, 86, 78), (82, 86, 78)][:2] , 2, "galv", -.4)
    pipe(b, [(86, 87, 78), (86, 87, 70), (82, 87, 70)], 2, "galv", -.4)
    b.box((29, 60, 68), (61, 76, 69), mesh("safety", 0), only=("north", "south"), solid=False)
    lamp(b, (35, 73, 74), (55, 75, 78), "arc", 2), lamp(b, (35, 73, 18), (55, 75, 22), "arc", 2)
    b.box((28, 46, 44), (31, 74, 52), fill("steel", .4)), b.box((59, 46, 44), (62, 74, 52), fill("steel", .4))
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-10, rate=2, wave="tri"))
    vcyl(r, (45, 48), 7, 66, 84, fill("steel", 1.4), n=8)
    r.box((32, 58, 37), (58, 68, 59), fill("char", .6) + bolts(y=2, pitch=6) + hazard(0, 8, 26, 2))
    return m


def models():
    return [assembler()]
