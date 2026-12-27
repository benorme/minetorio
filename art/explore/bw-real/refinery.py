"""Oil refinery: an atmospheric crude unit. Everything hangs on one pipe rack:
the tall column stands on its north side with its stripper, the fired heater
beside it, air coolers on top, exchangers, receiver and pumps under and along
the south. Crude comes in from the south; products leave by the north."""
import math
from kit import anim
from kit.paint import Paint, hash_
from chemical import band, clad
from painters import (T, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, louvre, panel, plate, px, recess, rotor, rubbed, seam,
                      slab, spangle, stiff, text, tone, warning, weld)
from parts import climb, dome, drum, machine, motor, pipe, rail
from rounds import bar, cone, core, cut_round, ringplate, shell, strut


def landing(b, c, r, R, y, m="safety"):
    """A round platform on a column with its rail."""
    ringplate(b, c, R, r - 1, y, grating("galv", -1.2), under=flat("charcoal", -.4), sides=8)
    h = R * math.tan(math.pi / 8)
    from painters import railing
    w = 2 * math.ceil(h)
    for k in range(4):
        rot = ("y", 45 * k + (.06 if k % 2 else 0), (c[0], y, c[1]))
        b.box((c[0] - w // 2, y, c[1] + R - 1), (c[0] + w // 2, y + 17, c[1] + R), railing(m, -.8, 9), only=("north", "south"), solid=False, rot=rot).nochip = True
        b.box((c[0] - w // 2, y, c[1] - R), (c[0] + w // 2, y + 17, c[1] - R + 1), railing(m, -.8, 9), only=("north", "south"), solid=False, rot=rot).nochip = True


def refinery():
    m = machine("oil-refinery", (5, 5), pose={"work": .3})
    b = m.part("body")
    grn, dark, st = flat("green", .2), flat("charcoal"), ibeam("charcoal", .3)
    bore = "alu"
    # one paved, kerbed plot with its drains
    b.box((0, 0, 0), (160, 3, 160), flat("concrete", -.6), up=slab(6, [(40, 108, 34, 2.2), (118, 52, 40, 1.8), (96, 132, 30, 2), (44, 44, 30, 1.4)]) + seam(xs=(53, 106), ys=(53, 106), d=-1) + px(4, 78, "ink", 0, 152, 3))
    for lo, hi in (((1, 3, 1), (159, 6, 4)), ((1, 3, 156), (159, 6, 159)), ((1, 3, 4), (4, 6, 156)), ((156, 3, 4), (159, 6, 156))):
        b.box(lo, hi, flat("concrete", -.2))
    # atmospheric column: skirt, fat lower shell, waist, slimmer top
    C = (44, 44)
    drum(b, (44, 3, 44), 20, 13, flat("cast", .2) + boltline(1, 4, 1), sides=12, proxy=True)
    lagged = lambda every, d=0: clad(every, d)                                         # noqa: E731
    drum(b, (44, 16, 44), 18, 84, clad(14, -.5) + Paint(lambda f: [f.set(x, y, T("green", .2)) for y in list(range(20, 32)) for x in range(f.w)] and None) + band(44) + band(70), sides=16, gloss=1)
    cone(b, C, 18, 14, 100, 110, clad(10, -.5), n=16)
    drum(b, (44, 109, 44), 14, 83, clad(14, -.5) + Paint(lambda f: [f.set(x, y, T("green", .2)) for y in range(0, 16) for x in range(f.w)] and None) + band(40), sides=12, gloss=1)
    dome(b, (44, 192, 44), 14, flat("green", .2), ((1, 0, 2), (.78, 0, 4)), sides=12)
    landing(b, C, 18, 27, 66), landing(b, C, 14, 23, 118), landing(b, C, 14, 23, 164)
    climb(b, 40, 3, 72, 48, 82, 73, "safety", -.8), climb(b, 26, 66, 64, 34, 134, 65, "safety", -.8), climb(b, 48, 118, 61, 56, 180, 62, "safety", -.8)
    b.box((43, 199, 43), (45, 214, 45), spangle(-.6))
    m.part("lamp").box((43, 214, 43), (45, 217, 45), flat("red"), glow=True)
    # overhead vapour line: off the top, down the column's side to the coolers
    pipe(b, [(44, 201, 44), (44, 205, 44), (68, 205, 44), (68, 90, 44), (68, 90, 92)], bore, 3, -.1)
    # side stripper, tied to the column by its draws
    drum(b, (82, 3, 30), 11, 10, flat("cast", .2), sides=8)
    drum(b, (82, 13, 30), 9, 98, flat("green", 0) + weld(ys=(24, 50, 76)) + band(36) + band(70), sides=12, gloss=1)
    dome(b, (82, 111, 30), 9, grn, ((1, 0, 3),), sides=12)
    climb(b, 91, 3, 26, 92, 100, 34, "safety", -.8)
    for y in (54, 104):
        pipe(b, [(58, y, 34), (74, y, 34)], bore, 2, -.3)
    # fired heater: a cabin of plate on legs, burners under it, arch, and stack
    for x in (102, 146):
        for z in (14, 64):
            b.box((x, 3, z), (x + 4, 16, z + 4), dark)
    hx = grn + stiff((13, 26, 38), 2) + seam(ys=(22,), d=-1.2) + boltline(1, 5)
    b.box((100, 16, 12), (152, 60, 70), grn, side=hx, south=hx + bars(1, 4, 5, 4, 10) + text("H-1", 26, 8) + panel(16, 26, 9, 14, 0, "r"), up=grn, down=flat("brick", -1.6))
    for x0 in (108, 120, 132):                                                          # burner rows seen under the floor
        b.box((x0 + 1, 11, 16), (x0 + 9, 16, 66), flat("cast"), side=Paint(lambda f: [f.set(x, y, ("fire", 2 if y > 1 else 0, 1) if x % 6 in (2, 3) else ("ember", 1, 1) if x % 6 in (1, 4) else T("cast", 0)) for y in range(f.h) for x in range(f.w)] and None), only=("north", "south", "east", "west"))
    for z in (20, 38, 56):                                                              # peep doors, glowing
        b.box((152, 26, z), (153, 32, z + 6), flat("cast"), only=("east", "up"), east=flat("cast", .4) + lamp(2, 2, "fire", 1, 2, 2))
    for k, (ins, h) in enumerate(((5, 5), (11, 6))):
        b.box((100 + ins, 60 + 5 * k, 12 + ins), (152 - ins, 60 + 5 * k + h, 70 - ins), grn, up=flat("green", .4), side=flat("green", -.2) + boltline(0, 5, 2))
    b.box((112, 71, 28), (140, 86, 54), flat("green", 0), side=flat("green", -.1) + stiff((8, 17), 2) + boltline(1, 5), up=flat("green", .5))
    cone(b, (126, 41), 12, 8, 86, 94, flat("charcoal", .6), n=8)
    drum(b, (126, 94, 41), 8, 66, spangle(-1) + seam(ys=(16, 33, 50), d=-1.4) + Paint(lambda f: [f.set(x, y, T("rubber", 1.4)) for y in range(8) for x in range(f.w)] and None), sides=12, gloss=.8, cap=flat("rubber", -1))
    ringplate(b, (126, 41), 9, 6, 161, flat("rubber", 1.2), sides=8), drum(b, (126, 158, 41), 9, 3, flat("rubber", 1), sides=8, proxy=False)
    landing(b, (126, 41), 8, 15, 128)
    climb(b, 116, 86, 50, 124, 145, 51, "safety", -.8)
    # pipe rack from edge to edge: green bents, a full deck of pipes, coolers on top
    for x in (8, 54, 100, 146):
        for z in (84, 108):
            b.box((x, 3, z), (x + 6, 72, z + 6), ibeam("green", 0, True), up=dark)
        for y in (46, 66):
            b.box((x + 1, y, 88), (x + 5, y + 5, 110), ibeam("green", .2), up=grn)
    for z in (84, 108):
        for y in (46, 66):
            b.box((9, y + 1, z + 1), (151, y + 5, z + 5), ibeam("green", .2, every=23), up=grn)
    for i, z in enumerate((92, 97, 102)):                                               # process lines on the lower deck
        q, c = (("alu", 0), ("galv", -.8), ("alu", -.4))[i]
        b.box((2, 52, z), (158, 55 + i % 2, z + 4), flat(q, c) + Paint(lambda f: [f.step(x, 0, .8) for x in range(f.w)] and None) + seam(xs=(40, 86, 130), d=-1.6))
    for x0 in (10, 58, 106):                                                            # air coolers with their fans
        b.box((x0, 72, 82), (x0 + 44, 84, 116), flat("green", 0), side=flat("green", -.1) + boltline(1, 5) + Paint(lambda f: [f.set(x, y, T("alu", (-.4, -2.2)[x % 2])) for y in range(5, 10) for x in range(3, f.w - 3)] and None), up=flat("green", .6) + px(3, 3, "graphite", -1, 38, 28))
        ringplate(b, (x0 + 22, 99), 14, 12, 86, flat("green", .8))
        f = m.part("fan%d" % x0, anim=anim("spin", (x0 + 22, 0, 99), (0, 1, 0), "work", scale=360, rate=2))
        f.box((x0 + 11, 86, 88), (x0 + 33, 87, 110), rotor("steel", -.8, 6), only=("up",), solid=False)
    rail(b, (8, 72, 117), (152, 89, 118), "safety", -.8)
    b.box((8, 70, 114), (152, 72, 118), grn, up=grating("galv", -1.4))
    climb(b, 152, 3, 106, 153, 88, 114, "safety", -.8)
    # south side: a pair of exchangers one above the other, the receiver on its frame, two pumps
    for y in (16, 38):
        for z in (126, 146):
            b.box((12, y - 13 if y < 20 else y - 12, z), (34, y - 5, z + 3), dark)
        drum(b, (23, y, 116), 9, 36, grn + seam(ys=(5, 30), d=-1.2), axis="z", sides=12, cap=grn + px(None, None, "steel", -.6, 4, 4), gloss=1, proxy=True)
        drum(b, (23, y, 144), 11, 3, flat("steel", -1.2), axis="z", sides=12, cap=flat("steel", -1.2), ends=(1, 1), proxy=False)
    pipe(b, [(23, 47, 122), (23, 54, 122), (23, 54, 104)], bore, 2, -.2)
    for x in (62, 92):
        for z in (124, 144):
            b.box((x, 3, z), (x + 4, 26, z + 4), dark)
    b.box((60, 26, 122), (98, 30, 150), dark, side=st, up=grating("galv", -1.2))
    for x in (66, 86):
        b.box((x, 30, 128), (x + 4, 36, 146), dark)
    drum(b, (58, 45, 137), 11, 42, grn + seam(xs=(6, 35), d=-1.1), axis="x", sides=12, cap=grn + px(None, None, "steel", -.6, 6, 6), gloss=1)
    b.box((70, 55, 133), (78, 59, 141), flat("steel", -1.2), up=flat("steel", -.8) + boltrow(1, 1, 3, 2, 0) + boltrow(1, -2, 3, 2, 0))
    pipe(b, [(84, 56, 137), (84, 68, 137), (84, 68, 116)], bore, 2, -.2)
    b.box((108, 3, 122), (124, 6, 150), flat("concrete", 0))
    motor(b, (116, 13, 124), 6, 14, "z", "charcoal", .4)
    drum(b, (116, 13, 140), 7, 6, grn, axis="z", sides=12, cap=grn + px(None, None, "steel", -1, 4, 4))
    pipe(b, [(116, 20, 143), (116, 40, 143), (116, 40, 112)], bore, 2, -.2)
    # switch house in the south-east corner
    b.box((130, 3, 152), (154, 34, 156), flat("charcoal", 1), south=flat("charcoal", 1) + panel(1, 2, 11, 26, .1, "r") + panel(12, 2, 11, 26, .1, "r") + lamp(4, 6, "go") + lamp(15, 6, "amber") + warning(4, 14), up=flat("charcoal", 1.4))
    # connections: three products north, crude and water south
    fl = flat("steel", -1.1)
    for x, z in ((16, 0), (80, 0), (144, 0), (48, 150), (112, 150)):
        drum(b, (x, 12, z), 5, 10, flat("alu", -.4), axis="z", sides=8, proxy=False, facets=lambda n: n[1] > -.3)
        e = 0 if z == 0 else 157
        drum(b, (x, 12, e), 8, 3, fl + boltline(1, 3, 1), axis="z", sides=8, cap=fl + boltrow(3, 3, 2, 8, 0) + boltrow(3, 11, 2, 8, 0), ends=(1, 1))
        v = 7 if z == 0 else 153
        b.box((x - 1, 16, v - 1), (x + 1, 23, v + 1), rubbed("steel", -1), only=("north", "south", "east", "west")), b.box((x - 4, 23, v - 4), (x + 4, 24, v + 4), flat("valve"), only=("up", "down"), up=cut_round(flat("valve"), 4, 0, 8) + px(3, 3, "steel", 0, 2, 2), down=cut_round(flat("valve", -1), 4, 0, 8))
    pipe(b, [(16, 12, 10), (16, 12, 20), (16, 38, 20), (16, 38, 86), (16, 54, 86), (16, 54, 94)], bore, 2, -.2)
    pipe(b, [(80, 12, 10), (80, 12, 21)], bore, 3, -.2)
    pipe(b, [(144, 12, 10), (156, 12, 10), (156, 12, 76), (156, 54, 76), (156, 54, 94)], bore, 2, -.2)
    pipe(b, [(48, 12, 150), (48, 12, 116), (48, 36, 116), (48, 36, 98), (48, 52, 98)], bore, 2, -.2)
    pipe(b, [(112, 12, 150), (106, 12, 150), (106, 12, 118), (106, 54, 118), (106, 54, 104)], bore, 2, -.2)
    pipe(b, [(98, 54, 100), (98, 54, 62), (102, 54, 62)], bore, 3, 0)                    # crude to the heater, and back to the column's foot
    pipe(b, [(102, 26, 52), (70, 26, 52), (60, 26, 52)], bore, 4, .2)
    return m


def models():
    return [refinery()]
