"""Chemical plant: one skid-mounted process unit inside its spill bund. A clad
column with two landings, a stirred reactor in a steel frame, a receiver drum,
an exchanger on the rack, and pipework that goes from each to the next."""
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, bars, boltline, boltrow, brushed, chequer, corr, disc, fins, flat, gauge, grating, hazard, ibeam, lamp, louvre, panel, plate, px,
                      recess, rubbed, seam, slab, spangle, stiff, text, tone, warning, weld)
from parts import climb, dome, drum, machine, motor, pipe, rail


def clad(every=12, d=0):
    """Aluminium lagging: sheets lapped every course, a strap at each lap."""
    return Paint(lambda f: [f.set(x, y, T("alu", d + (-1.4 if y % every == every - 1 else .5 if y % every == 0 else 0) + (hash_(x // 5, y // every, 3) % 3 - 1) * .2)) for y in range(f.h) for x in range(f.w)] and None)


def band(y):
    return Paint(lambda f: (f.rect(0, y, f.w, 2, T("steel", -1)), [f.step(x, y + 2, -1.5) for x in range(f.w)]) and None)


def chemical_plant():
    m = machine("chemical-plant", pose={"work": .3})
    b = m.part("body")
    grn, dark, st = flat("green"), flat("charcoal"), ibeam("green", .3)
    floor = Paint(lambda f: [f.set(x, y, T("green", .3)) for y in range(f.h) for x in range(f.w)] and None) + tone(30, 40, 30, 26, -.8) + px(44, 2, "ink", 0, 6, 86) + Paint(lambda f: [f.step(x, y, 3) for y in range(2, 88) for x in range(44, 50) if y % 2 == 0] and None)
    b.box((0, 0, 0), (96, 3, 96), flat("concrete", -.4))
    b.box((4, 3, 4), (92, 4, 92), flat("green", -1), up=floor)                                            # painted floor with a drain down it
    kerb = flat("concrete", -.2)
    for lo, hi in (((1, 3, 1), (95, 8, 4)), ((1, 3, 92), (95, 8, 95)), ((1, 3, 4), (4, 8, 92)), ((92, 3, 4), (95, 8, 92))):
        b.box(lo, hi, kerb)
    # column
    cx, cz = 27, 30
    drum(b, (cx, 4, cz), 12, 8, flat("cast"), sides=8, cap=flat("cast") + boltrow(4, 2, 5, 4, 0))
    drum(b, (cx, 12, cz), 10, 104, clad() + band(26) + band(74), sides=12, gloss=1)
    dome(b, (cx, 116, cz), 10, clad(20, -.2), ((1, 0, 2), (.7, 0, 3)), sides=12)
    b.box((cx - 1, 121, cz - 1), (cx + 1, 128, cz + 1), spangle(-.6))
    for y, (x0, z0, x1, z1) in ((58, (12, 15, 45, 47)), (100, (14, 17, 44, 45))):                          # landings, cut round the shell
        for lo, hi in (((x0, y, z0), (x1, y + 2, cz - 10)), ((x0, y, cz + 10), (x1, y + 2, z1)), ((x0, y, cz - 10), (cx - 10, y + 2, cz + 10)), ((cx + 10, y, cz - 10), (x1, y + 2, cz + 10))):
            b.box(lo, hi, dark, up=grating("green", .6), side=st, down=flat("charcoal", -.6))
        for lo, hi in (((x0, y + 2, z1 - 1), (x1, y + 19, z1)), ((x1 - 1, y + 2, z0), (x1, y + 19, z1 - 1)), ((x0, y + 2, z0), (x1 - 1, y + 19, z0 + 1)), ((x0, y + 2, z0 + 1), (x0 + 1, y + 19, z1 - 1))):
            rail(b, lo, hi, "safety", -.8)
    climb(b, 38, 4, 40, 46, 77, 41, "galv", -.3), climb(b, 16, 60, 42, 24, 119, 43, "galv", -.3)
    # reactor in its frame
    rx, rz = 66, 62
    for x in (43, 86):
        for z in (39, 82):
            b.box((x, 4, z), (x + 4, 62, z + 4), ibeam("charcoal", .3, True), up=dark)
    for lo, hi in (((47, 56, 39), (86, 62, 47)), ((47, 56, 78), (86, 62, 86)), ((43, 56, 43), (51, 62, 82)), ((82, 56, 43), (90, 62, 82))):
        b.box(lo, hi, st, up=grating("green", .6))
    rail(b, (43, 62, 39), (90, 79, 40), "safety", -.8), rail(b, (43, 62, 40), (44, 79, 86), "safety", -.8), rail(b, (44, 62, 85), (64, 79, 86), "safety", -.8), rail(b, (89, 62, 40), (90, 79, 60), "safety", -.8)
    drum(b, (rx, 14, rz), 13, 5, grn, sides=8)
    drum(b, (rx, 19, rz), 18, 43, grn + weld(ys=(14,)) + band(28) + tone(0, 34, 99, 9, -.4), sides=16, gloss=1.2)
    drum(b, (rx, 62, rz), 20, 3, flat("steel", -1) + boltline(1, 2, 1, 1.4), sides=12, cap=disc("steel", -1.2, 20, lambda q, x, y: 1.6 if 18 < q < 19.4 and int(x * 1.3 + y * 1.3) % 3 == 0 else 0))
    top = dome(b, (rx, 65, rz), 17, grn, ((1, 0, 3), (.74, 0, 3)), cap=grn, sides=12)
    for x, z, r in ((56, 58, 2), (74, 70, 3)):
        b.box((x - r, 66, z - r), (x + r, 74, z + r), spangle(-.6), up=flat("steel", -.6) + px(1, 1, "steel", -2, 2 * r - 2, 2 * r - 2))
    b.box((rx - 6, top, rz - 6), (rx + 6, top + 9, rz + 6), flat("charcoal", .8), side=flat("charcoal", .8) + boltline(1, 4, 1) + boltline(-3, 4, 1))              # gearbox
    motor(b, (rx, top + 13, rz), 5, 15, "y", "charcoal", .3)
    # receiver drum on saddles
    for x in (12, 30):
        b.box((x, 4, 70), (x + 4, 17, 88), dark)
    drum(b, (8, 22, 79), 9, 30, grn + seam(xs=(4, 25), d=-1), axis="x", sides=12, cap=grn + weld(ys=(9,)), gloss=1)
    drum(b, (6, 22, 79), 7, 34, grn, axis="x", sides=8, cap=grn + px(None, None, "steel", -.6, 4, 4))
    b.box((20, 31, 77), (26, 34, 82), flat("steel", -1), up=flat("steel", -.6) + boltrow(1, 1, 2, 3, 0))
    b.box((39, 13, 86), (40, 32, 88), flat("stencil", 0), south=flat("stencil"), east=flat("stencil") + Paint(lambda f: [f.set(0, y, T("ink")) for y in range(1, f.h, 3)] and None))
    # exchanger and pipe rack across the north
    for x in (46, 88):
        b.box((x, 4, 8), (x + 3, 50, 11), ibeam("charcoal", .3, True)), b.box((x, 4, 23), (x + 3, 50, 26), ibeam("charcoal", .3, True))
        for y in (47,):
            b.box((x, y, 11), (x + 3, y + 3, 23), st)
    drum(b, (46, 38, 17), 7, 46, grn + seam(xs=(5, 40), d=-1), axis="x", sides=12, cap=grn, gloss=1)
    # pipework: column top to exchanger, exchanger to receiver, receiver to reactor
    al = "alu"
    pipe(b, [(37, 110, 24), (48, 110, 24), (48, 50, 24), (48, 50, 17), (56, 50, 17), (56, 44, 17)], al, 2, -.2)
    pipe(b, [(82, 32, 17), (82, 12, 17), (82, 12, 32), (40, 12, 32)], al, 2, -.4)
    pipe(b, [(23, 32, 79), (23, 40, 79), (23, 40, 66), (46, 40, 66), (50, 40, 66)], al, 2, -.2)
    pipe(b, [(66, 13, 62), (66, 8, 62), (66, 8, 78), (42, 8, 78)], "steel", 2, -1)
    b.box((38, 14, 74), (41, 16, 76), flat("valve"))
    # transfer pump, switch post, tier-free nameplate
    b.box((70, 4, 86), (90, 6, 92), flat("concrete")), motor(b, (72, 11, 89), 4, 12, "x", "charcoal", .3)
    drum(b, (84, 11, 89), 5, 5, flat("green", -.4), axis="x", sides=12, cap=grn + px(None, None, "steel", -1, 3, 3))
    b.box((50, 4, 88), (58, 28, 92), flat("charcoal", 1), south=flat("charcoal", 1) + panel(0, 0, 8, 14) + gauge(1, 2, 4) + lamp(6, 3, "go") + px(2, 9, "stencil", -1, 4, 2))
    # ports
    for c, axis in (((16, 12, 0), "z"), ((80, 12, 0), "z"), ((16, 12, 86), "z"), ((80, 12, 86), "z")):
        b.box((c[0] - 4, 8, c[2]), (c[0] + 4, 16, c[2] + 10), flat("alu", -.4), only=("up", "east", "west"))
        z = 0 if c[2] == 0 else 93
        drum(b, (c[0], 12, z), 7, 3, flat("steel", -1) + boltline(1, 3, 1), axis="z", sides=8, facets=lambda n: n[1] > -.9, cap=flat("steel", -1) + boltrow(2, 3, 2, 8, 0) + boltrow(2, 9, 2, 8, 0))
        b.box((c[0] - 1, 17, c[2] + 4), (c[0] + 1, 22, c[2] + 6), flat("steel", -1)), b.box((c[0] - 3, 22, c[2] + 2), (c[0] + 3, 23, c[2] + 8), flat("valve"), only=("up", "down"), up=flat("valve") + px(1, 1, "ink", 0, 2, 2) + px(-2, -2, "ink", 0, 2, 2))
    b.box((60, 53, 86), (72, 55, 88), flat("lamp"), only=("south", "down"), glow=True), b.box((41, 119, 28), (43, 121, 32), flat("lamp"), only=("up", "east", "south"), glow=True)
    m.part("lamp").box((cx - 1, 128, cz - 1), (cx + 1, 130, cz + 1), flat("red"), glow=True)
    a = m.part("coupling", anim=anim("spin", (rx, 0, rz), (0, 1, 0), "work", scale=360))
    a.box((rx - 3, top + 9, rz - 3), (rx + 3, top + 13, rz + 3), rubbed("steel", 0))
    return m


def models():
    return [chemical_plant()]
