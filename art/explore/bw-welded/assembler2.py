"""Assembling machine 2: a hydraulic press on a steel deck. Welded box
columns, one big cylinder, a power pack, guards, a ladder: plant with a safety officer."""
from kit import Model, anim
from kit.paint import Paint
from assembler1 import ROLL
from painters import (T, add, bars, bolts, box, chequer, clad, door, fill, hazard, hseam, light, louvre, mesh, plate, recess, ribs, run,
                      shade, slots, smudge, text, tray, vseam)
from shapes import FACES, bolt_heads, caged, fence, handrail, hcyl, ladder_at, lamp, pipe, strut, swanneck, vcyl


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
    col = fill("blue", .1)
    for x in (12, 62):
        s = col + vseam(3, 11) + shade(5, 6, 6, 22, -.8) + bolts(x=1, pitch=6)
        b.box((x, 38, 30), (x + 16, 76, 66), s, south=s + run(9, 28, 9), east=col + ribs(12, 2, .7, start=6) + hseam(18) + box(8, 22, 6, 6, "steel", -.5) + run(9, 28, 10),
              west=col + ribs(12, 2, .7, start=6) + hseam(18))
        b.box((x - 2, 38, 28), (x + 18, 41, 68), fill("char", .6) + bolts(y=1, pitch=5, d=1.5))
    # the crown: a sheet-clad house, longer than it is high, under one long ridge ventilator
    cr = clad("blue", .3, 5, (15,))
    f0 = fill("blue", .3)
    b.box((7, 76, 20), (83, 102, 76), cr, south=cr + bars(2, 5, 4, 3, 10) + louvre(20, 5, 36, 6) + text("14", 62, 6) + run(26, 12, 13) + run(70, 5, 18, w=2),
          east=cr + louvre(8, 5, 40, 6) + run(18, 6, 12), west=cr + louvre(8, 5, 40, 6), down=fill("blue", -1))
    b.box((5, 101, 18), (85, 104, 78), f0 + shade(0, 2, 90, 1, -1), up=fill("blue", .5) + vseam(20, 40, 60) + bars(2, 5, -4, 3, 9))
    b.box((6, 74, 19), (84, 77, 77), fill("char", .5) + bolts(y=1, pitch=6, d=1.5))
    b.box((14, 104, 38), (76, 111, 58), fill("char", .3), south=fill("char", .3) + light(3, 2, 56, 3, "sodium", 0) + Paint(lambda f: [f.rect(x, 1, 1, 5, T("char", 0)) for x in range(10, 60, 8)] and None), north=fill("char", .3) + light(3, 2, 56, 3, "sodium", 0) + Paint(lambda f: [f.rect(x, 1, 1, 5, T("char", 0)) for x in range(10, 60, 8)] and None), east=f0, west=f0)
    b.box((12, 111, 35), (78, 114, 61), f0, up=fill("blue", .6) + vseam(16, 32, 48) + hseam(12), down=fill("blue", -1))
    b.box((12, 104, 24), (76, 106, 30), fill("galv", 0), up=tray())
    # people: ladder, rail, console, guard
    caged(b, (85, 7, 28), (86, 118, 38), "x")
    for y in (52, 88):
        b.box((84, y, 29), (85, y + 1, 37), fill("char", 0))
    fence(b, 6, 19, 84, 77, 104, 14, "sw"), swanneck(b, 14, 7, 84, 42, (1, 0))
    cab = fill("char", .3)
    b.box((79, 7, 72), (92, 40, 86), cab + hseam(2), south=cab + door(1, 3, 11, 27) + light(3, 1, 2, 1, "go", 0) + light(8, 1, 2, 1, "amber", 0),
          east=cab + door(2, 3, 11, 27, vent=9), up=cab)
    pipe(b, [(86, 40, 78), (86, 86, 78), (82, 86, 78)][:2] , 2, "galv", -.4)
    pipe(b, [(86, 87, 78), (86, 87, 70), (82, 87, 70)], 2, "galv", -.4)
    b.box((29, 60, 68), (61, 76, 69), mesh("safety", 0), only=("north", "south"), solid=False)
    lamp(b, (34, 73, 62), (56, 74, 65))
    b.box((28, 46, 44), (31, 74, 52), fill("steel", .4)), b.box((59, 46, 44), (62, 74, 52), fill("steel", .4))
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-10, rate=2, wave="tri"))
    vcyl(r, (45, 48), 7, 66, 84, fill("steel", 1.4), n=8)
    r.box((32, 58, 37), (58, 68, 59), fill("char", .6) + bolts(y=2, pitch=6) + hazard(0, 8, 26, 2))
    return m


def models():
    return [assembler()]
