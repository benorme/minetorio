"""Chemical: a skid-mounted process unit. A stirred reactor inside a steel
operating deck, a distillation column behind it, a receiver drum, a heat
exchanger and a pump, joined by pipe that goes where the fluid goes.
Fluid ports at x 16 and x 80 on the north and south edges, centre line y 12."""
from kit import Model, anim
from kit.paint import Paint, at, emit, rect
from painters import (NOTHING, T, bare, chequer, cols, flat, galv, grating, hatch, hazard, lamp, louvre, nameplate, on, placard, plate, px, rows, seam, strapped, drips)
from parts import (ALL5, beam, bolts, cabinet, deck, drum, edgebolts, handwheel, motor, pipe, post, rail, rung, slab, strut)


def plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    dark = flat("charcoal")
    b.box((2, 0, 2), (94, 5, 94), dark, side=beam("charcoal", 0, False), up=chequer("green", -2) + on(lambda f: [f.rect(*r, T("charcoal", 1)) for r in ((0, 0, f.w, 2), (0, f.h - 2, f.w, 2), (0, 0, 2, f.h), (f.w - 2, 0, 2, f.h))]))        # skid
    # reactor: legs, dished ends, jacket, top flange, agitator
    rx, rz = 62, 58
    green = flat("green")
    for x in (rx - 14, rx + 10):
        for z in (rz - 14, rz + 10):
            b.box((x, 5, z), (x + 4, 22, z + 4), beam("charcoal"), only=ALL5[:4])
    drum(b, (rx, 14, rz), 15, 5, flat("green", -1), cap=flat("green"), under=True)
    drum(b, (rx, 19, rz), 21, 42, green + on(lambda f: [seam(f, 0, y, f.w, 1) for y in (9, 30)]), cap=flat("green", 0))
    drum(b, (rx, 61, rz), 17, 4, flat("green", 0), cap=flat("green", 0) + edgebolts(7, 5))
    drum(b, (rx, 65, rz), 8, 3, flat("steel", -1), cap=bare(-1) + edgebolts(5, 3))
    b.box((rx - 5, 68, rz - 5), (rx + 5, 75, rz + 5), flat("green", 1))                                        # gearbox on its stool
    motor(b, (rx, 78, rz), 14, "y", 5, "charcoal")
    b.box((rx + 9, 65, rz - 4), (rx + 15, 70, rz + 4), flat("green", -1), up=flat("green", 0) + edgebolts(4, 1))     # manway
    # operating deck round the reactor's shoulder
    for x, z in ((41, 82), (87, 82), (87, 34)):
        post(b, x, z, 5, 46, foot=False)
    for lo, hi in (((38, 46, 78), (92, 48, 90)), ((82, 46, 32), (92, 48, 78))):
        deck(b, lo, hi)
    rail(b, (48, 89), (92, 89), 48)
    rail(b, (91, 32), (91, 90), 48)
    rail(b, (82, 32), (92, 32), 48)
    rung(b, "south", 38, 90, 5, 65, 10)
    strut(b, "xy", 84, (89, 26), (74, 46), 2, 2, dark, only=ALL5[:4])
    # column: skirt, shell with insulation straps, platform, overhead line
    cx, cz = 20, 26
    drum(b, (cx, 5, cz), 13, 7, dark, cap=dark)
    drum(b, (cx, 12, cz), 11, 106, strapped("alu", 18, -1) + drips(3, 40, 10, 14, "grime"), cap=flat("alu"))
    drum(b, (cx, 118, cz), 7, 4, flat("alu", -1), cap=flat("alu"))
    m.part("toplamp").box((cx + 5, 122, cz + 4), (cx + 7, 125, cz + 6), flat("red"), glow=True)
    deck(b, (4, 78, 10), (36, 80, 42))
    for lo, hi in ((((4, 10)), ((36, 10))), ((4, 41), (36, 41)), ((4, 10), (4, 42))):
        rail(b, lo, hi, 80)
    rail(b, (35, 10), (35, 22), 80)
    rung(b, "east", 24, 37, 5, 97, 10)
    # overhead vapour line: column head, down, to the exchanger
    pipe(b, [(cx, 120, 23), (43, 120, 23), (43, 34, 23), (54, 34, 23)], 3, "alu", 0)
    # shell-and-tube exchanger on saddles
    drum(b, (52, 34, 18), 7, 32, flat("green", 0) + on(lambda f: [seam(f, x, 0, 1, f.h) for x in (6, 25)]), axis="x", cap=flat("steel", -1) + edgebolts(4, 2))
    b.box((84, 26, 10), (87, 42, 26), dark, side=dark + edgebolts(5, 2))
    for x in (56, 76):
        b.box((x, 5, 13), (x + 4, 28, 23), beam("charcoal"), only=ALL5[:4])
    pipe(b, [(66, 27, 18), (66, 10, 18), (66, 10, 30), (30, 10, 30), (30, 10, 62)], 2, "alu", 0)
    # receiver drum, south-west, gauge glass, line up to the reactor
    drum(b, (5, 22, 72), 9, 30, green, axis="x", cap=flat("green", 0) + rect(None, None, 6, 6, "steel", -1))
    for x in (9, 27):
        b.box((x, 5, 65), (x + 4, 14, 79), beam("charcoal"), only=ALL5[:4])
    b.box((31, 15, 80), (32, 29, 82), flat("glass", 2), only=ALL5)
    pipe(b, [(20, 31, 72), (20, 40, 72), (20, 40, 58), (42, 40, 58)], 2, "alu", 0, (True, True))
    handwheel(b, (24, 43, 58), "y", 3)
    # feed pump and its cabinet
    motor(b, (70, 12, 80), 11, "x", 4, "charcoal")
    drum(b, (64, 12, 80), 5, 6, flat("green", 1), axis="x", cap=bare(-1))
    cabinet(b, (76, 5, 32), (88, 34, 42), "green", "east", plinth=False)
    # ports: stub, isolating valve, flange
    for x, z0, z1 in ((16, 0, 10), (80, 0, 11), (16, 86, 96), (80, 86, 96)):
        drum(b, (x, 12, z0), 6, z1 - z0, flat("alu", -1), axis="z", only=ALL5)
        zf = 0 if z0 == 0 else 93
        b.box((x - 8, 4, zf), (x + 8, 20, zf + 3), dark, side=dark + on(lambda f: (at(3, 3, 10, 10, flat('alu', -1))(f), bolts([(1, 1), (-2, 1), (1, -3), (-2, -3)])(f)) if f.w > 4 else None), only=ALL5)
        z = 7 if z0 == 0 else 88
        b.box((x - 1, 18, z - 1), (x + 1, 23, z + 1), flat("steel"), only=("north", "south", "east", "west"))
        handwheel(b, (x, 23, z), "y", 3)
    c = m.part("coupling", anim=anim("spin", (rx, 0, rz), (0, 1, 0), "work", scale=240))
    c.box((rx - 2, 75, rz - 2), (rx + 2, 78, rz + 2), bare(1))
    return m


def models():
    return [plant()]
