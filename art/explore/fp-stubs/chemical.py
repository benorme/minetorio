"""Chemical plant: a skid-mounted process unit. A tall lagged column, a
jacketed green reactor on legs, a receiver drum, and the pipework between."""
import fit
from kit import Model, anim
from kit.paint import Paint
from painters import (pocket, T, add, bars, bolts, box, brushed, chequer, door, fill, grate, h01, hazard, hseam, light, louvre, plate, ribs, run,
                      shade, slots, smudge, text, vseam)
from shapes import cone, lug, skid, bolt_heads, handrail, hcyl, ladder_at, lamp, pipe, strut, vcyl


def valve(p, x, y, z, axis="up"):
    p.box((x - 1, y, z - 1), (x + 1, y + 4, z + 1), fill("steel", 0))
    p.box((x - 3, y + 4, z - 3), (x + 3, y + 5, z + 3), None, up=Paint(lambda f: [f.set(i, j, T("valve", 0) if (i in (0, 5) or j in (0, 5) or i in (2, 3) or j in (2, 3)) and not (i in (0, 5) and j in (0, 5)) else None) for j in range(6) for i in range(6)] and None),
          down=fill("valve"), south=fill("valve"), east=fill("valve", -.5), north=fill("valve"), west=fill("valve", -.5), solid=False)


def plant():
    m = Model("chemical-plant", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = lambda d=.1: fill("green", d)                            # noqa: E731
    # skid: I-beam frame, grating, drip curb
    skid(b, (2, 2), (94, 94), 0, 6, "char", ns=pocket(22, -33, y=1, h=3, c="green"), ew=pocket(22, -33, y=1, h=3, c="green"), up=fill("char", .5) + grate() + box(0, 0, 92, 4, "green") + box(0, -1, 92, 4, "green") + box(0, 0, 4, 92, "green") + box(-1, 0, 4, 92, "green") + box(43, 0, 6, 92, "green") + box(0, 39, 92, 6, "green"))
    # column: green skirt, lagged shell, green head
    C = (24, 26)
    lag = (fill("alu", 0) + hseam(9, 21, 33, 45, 57, 69) + slots((0,) * 11 + (-.8,), "v") + shade(0, 0, 64, 1, 1) + run(30, 21, 16) + run(43, 45, 20) + run(12, 33, 18))
    vcyl(b, C, 12, 6, 22, g() + bolts(y=2, pitch=4) + bolts(y=12, pitch=4), g(0), n=8, rim=False)
    vcyl(b, C, 10, 22, 104, lag)
    vcyl(b, C, 10, 104, 118, g(.2) + hseam(2) + bolts(y=10, pitch=4), g(.3) + bolts(y=3, pitch=5), rim=False)
    lamp(b, (22, 119, 29), (26, 123, 33), "red", 0)
    # platform round the column, ladder up the south side
    b.box((6, 80, 8), (42, 82, 46), fill("char", .2), up=fill("char", .6) + grate() + box(0, 0, 36, 2, "char", .3) + box(0, -1, 36, 2, "char", .3), down=fill("char", -.4))
    handrail(b, (6, 82, 45), (32, 99, 46)), handrail(b, (41, 82, 8), (42, 99, 46)), handrail(b, (6, 82, 8), (7, 99, 46)), handrail(b, (6, 82, 8), (42, 99, 9))
    for x in (8, 38):
        strut(b, "x", (x, x + 2), (66, 33), (80, 43), fill("char", .1), 2)
    ladder_at(b, (33, 6, 44), (41, 97, 45))
    # reactor: unrolled 128 wide, south at 64
    R = (64, 62)
    for x, z in ((49, 47), (75, 47), (49, 73), (75, 73)):
        b.box((x, 6, z), (x + 4, 22, z + 4), fill("char", .3)), b.box((x - 1, 6, z - 1), (x + 5, 8, z + 5), fill("char", .1))
    sh = (g() + vseam(16, 48, 80, 112) + hseam(8) + box(0, 28, 160, 4, "char", .3) + bolts(y=29, pitch=5) + text("R2", 65, 13) + text("8T", 65, 20) + bolts(y=2, pitch=5) + run(90, 9, 16) + run(74, 9, 12, w=2) + run(104, 9, 18) + run(40, 9, 15))
    vcyl(b, R, 20, 18, 60, sh)
    vcyl(b, R, 21, 58, 62, fill("char", .4) + bolts(y=1, pitch=4, d=1.6), fill("char", .2) + bolts(y=2, pitch=4), rim=False)
    fit.underside(b, R, 20, 18, fill("green", -1.6)), fit.underside(b, R, 21, 58, fill("char", -1.5))
    cone(b, R, 20, 12, 62, 70, g(.3) + bolts(y=2, pitch=4)), vcyl(b, R, 12, 69, 71, g(.3), g(.5), n=8, rim=False)
    lug(b, 48, 62, 61, "z", "char", 1.4, 8), lug(b, 78, 62, 61, "z", "char", 1.4, 8), lug(b, 24, 118, 25, "x", "char", 1.4, 8)
    b.box((58, 70, 56), (70, 78, 68), fill("char", .4) + bolts(y=1, pitch=4) + hseam(5))
    vcyl(b, R, 5, 80, 94, fill("char", .3) + slots((.6, -1.2), "v"), fill("char", .6), n=8)
    b.box((69, 82, 60), (72, 89, 65), fill("char", .5))
    # receiver drum on saddles, along the west side
    hcyl(b, "z", (30, 17), 10, 52, 90, lambda a: ("char", .5) if a in (9, 10, 27, 28) else ("green", -1.2 if a in (4, 33) else .1), (g(), g() + bolts(y=9, pitch=3, start=3) + box(6, 5, 8, 6, "steel", -.4)), n=16)
    for z in (59, 77):
        b.box((9, 6, z), (25, 23, z + 5), fill("char", .2))
    # pipework
    pipe(b, [(32, 111, 26), (46, 111, 26), (46, 88, 26), (46, 88, 62)][:3], 4, "alu", -.6)
    pipe(b, [(46, 88, 26), (46, 72, 26), (62, 72, 26), (62, 72, 50)], 4, "alu", -.6)
    pipe(b, [(24, 30, 48), (24, 30, 36)], 4, "alu", -.5)
    pipe(b, [(27, 24, 70), (38, 24, 70), (38, 24, 62), (45, 24, 62)], 4, "steel", -.8)
    pipe(b, [(80, 12, 9), (80, 12, 30), (80, 40, 30), (76, 40, 30), (76, 40, 48)], 4, "steel", -.6)
    pipe(b, [(80, 12, 88), (80, 12, 82), (72, 12, 82), (72, 12, 76)][:3], 4, "steel", -.6)
    pipe(b, [(16, 12, 88), (16, 12, 50), (32, 12, 50), (32, 12, 38)][:3], 4, "steel", -.6)
    valve(b, 80, 14, 20), valve(b, 80, 42, 30), valve(b, 24, 14, 50)
    # pump and panel
    hcyl(b, "x", (13, 20), 5, 56, 72, lambda a: ("green", (.6, -1.0)[a % 2] if 2 < a < 12 else 0), (None, g()), n=8)         # its west end is inside the motor
    b.box((55, 6, 15), (73, 9, 25), fill("char", 0)), b.box((48, 7, 14), (56, 20, 26), fill("iron", .4) + bolts(y=2, pitch=3))
    cab = fill("char", .5)
    b.box((84, 6, 46), (92, 36, 64), cab, east=cab + door(1, 2, 16, 26) + light(4, 5, 3, 1, "go", 0) + light(9, 5, 3, 1, "amber", 0) + box(4, 9, 9, 4, "glass", 0), south=cab + louvre(1, 4, 6, 9))
    for side, x, reach in (("north", 16, 20), ("north", 80, 10), ("south", 16, 5), ("south", 80, 10)):
        fit.half(b, side, x, 96, fit.metal("steel", -.5, x), reach, under=5, cover=fit.plate("steel", -.7), lugs=(4, 2))      # the receiver sits over the third: a short neck
    lamp(b, (6, 97, 44), (9, 100, 47)), lamp(b, (39, 97, 44), (42, 100, 47))
    fit.off_the_deck(b)
    s = m.part("agitator", anim=anim("spin", (R[0], 0, R[1]), (0, 1, 0), "work", scale=360))
    s.box((R[0] - 3, 78, R[1] - 3), (R[0] + 3, 80, R[1] + 3), fill("steel", .6))
    return m


def models():
    return [plant()]
