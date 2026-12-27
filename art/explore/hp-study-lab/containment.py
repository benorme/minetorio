"""Design C, Containment. A high-containment laboratory: a sealed inner cell
inside a glazed gallery, carried on a plain shielded base, with canister filters
and one tall exhaust stack. Beacon: a high-voltage shield-ring stack.
Assembler: a yoke-frame isostatic press."""
import math
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
from painters import (T, bars, brushed, cabinet, cols, door, flat, framed, hatch, hazard, ladder, lines, lit, louvre, mesh, panels, poured, px, radial, readout, rotor, rows, turned)
from shapes import cyl, disc, glaze, hoop, pad, plate, rail, shell, strut, tube


def ports(n, w, seed=0):
    """The cell's wall: stainless plate, a row of round-cornered windows, glove ports below, all lit from inside."""
    def fn(f):
        brushed("stainless", 1)(f)
        p = f.w // n
        for i in range(n):
            x = i * p + (p - w) // 2
            f.rect(x - 1, 9, w + 2, 13, T("stainless", -2))
            f.rect(x, 10, w, 11, ("beam", 1, 1))
            f.rect(x, 10, w, 2, ("beam", 2, 1))
            f.rect(x + 2, 16, 4, 5, ("beam", 0, 1)), f.rect(x + w - 5, 14, 3, 7, ("beam", 0, 1))
            for c in ((x, 10), (x + w - 1, 10), (x, 20), (x + w - 1, 20)):
                f.set(*c, T("stainless", -2))
            for gx in (x + 1, x + w - 6):
                f.rect(gx, 24, 5, 5, T("graphite", 0)), f.rect(gx + 1, 25, 3, 3, T("graphite", 2))
            if i:
                f.rect(i * p, 0, 1, f.h, T("stainless", -1))
    return Paint(fn)


def port(d=0):
    """A round sight glass with the light of the process behind it."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - f.h / 2) / c
                f.set(x, y, ("beam", 2, 1) if r < .35 else ("beam", 1, 1) if r < .62 else T("stainless", -2) if r < .8 else T("stainless", d))
    return Paint(fn)


def lab():
    m = Model("lab-containment", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, drain=(6, 90))
    # shielded base: one smooth pour, set back under the gallery
    cast = poured(1) + lines("concrete", (26, 53), (), 0)
    b.box((12, 3, 10), (84, 42, 82), cast, south=cast + at(50, 4, 16, 35, door()) + at(6, 6, 30, 28, hatch("white", 0, False)) + at(8, 8, 26, 24, panels("white", 13, 0)) + hazard(6, 34, 30, 2),
          east=cast + at(8, 10, 24, 12, louvre("galv")) + at(44, 14, 14, 20, hatch("white")))
    b.box((58, 40, 82), (82, 42, 90), flat("stainless", 1), down=emit(solid("led", 1)))
    for x, z in ((6, 84), (84, 84), (84, 6), (6, 6), (46, 85)):                          # columns carry the overhang
        cyl(b, (x + 3, 3, z + 3), 3, 39, flat("white", 1), cap=flat("white"))
        b.box((x - 1, 3, z - 1), (x + 7, 5, z + 7), flat("steel"))
    # gallery storey
    b.box((2, 42, 2), (94, 47, 94), panels("white", 23, 0, 1), up=mesh("room", 0), down=panels("white", 23, 23, -1))
    wall = panels("white", 23, 0)
    b.box((2, 47, 2), (94, 80, 12), wall, south=emit(solid("room", 3)))                 # service wall north
    b.box((2, 47, 12), (12, 80, 94), wall, east=emit(solid("room", 3)))                 # and west
    b.box((12, 47, 12), (74, 80, 74), brushed("stainless", 1), south=ports(3, 14), east=ports(3, 14, 2))
    b.box((12, 44 + 3, 74), (75, 49, 76), flat("graphite")), b.box((74, 47, 12), (76, 49, 76), flat("graphite"))
    b.box((91, 47, 91), (94, 80, 94), flat("white", 1))
    glaze(b, (12, 47, 92), (91, 80, 93), mull=20, trans=16)
    glaze(b, (92, 47, 12), (93, 80, 91), mull=20, trans=16)
    for x, k in ((16, 1), (56, 2)):                                                     # gallery desks
        b.box((x, 47, 82), (x + 14, 56, 90), flat("white", 1), up=flat("graphite", 1))
        b.box((x + 2, 56, 87), (x + 12, 63, 88), flat("graphite"), south=framed("graphite", 0, readout(k), 1), north=framed("graphite", 0, readout(k), 1))
    for z, k in ((20, 3), (56, 4)):
        b.box((83, 47, z), (90, 70, z + 14), flat("graphite", 1), east=cabinet(seed=k))
    # roof
    b.box((1, 80, 1), (95, 86, 95), panels("white", 24, 0, 1) + lit(0, 5, "led", 0, 94, 1), up=panels("white", 31, 31, 1), down=emit(solid("room", 5)))
    b.box((4, 86, 4), (92, 87, 92), flat("stainless"), up=panels("white", 29, 29, 1))
    # bag-out filter canisters in two ranks on a header, one stack
    b.box((8, 87, 22), (74, 93, 34), panels("galv", 16, 0, 2)), b.box((8, 87, 52), (74, 93, 64), panels("galv", 16, 0, 2))
    for z in (28, 58):
        for x in (16, 32, 48, 64):
            cyl(b, (x, 91, z), 7, 12, turned("white", 1, 8), cap=radial("stainless", 1, 8, -2, (4,)))
    b.box((74, 87, 20), (86, 97, 66), panels("galv", 0, 23, 2), up=panels("galv", 0, 23, 2))
    cyl(b, (80, 97, 28), 6, 38, turned("stainless", 1, 13), cap=framed("stainless", 1, flat("graphite", -2), 3))
    cyl(b, (80, 129, 28), 7, 3, flat("orange"), cap=flat("orange"))
    b.box((78, 97, 34), (82, 131, 35), ladder("stainless", 1), only=("south", "north"), solid=False)
    for p in ((72, 87, 46), (92, 87, 46)):
        strut(b, (80, 122, 28), p, flat("stainless"), 1)
    m.part("lamp").box((79, 135, 27), (81, 137, 29), flat("red"), glow=True)
    b.box((14, 87, 72), (50, 100, 88), panels("white", 18, 0), south=panels("white", 18, 0) + at(3, 3, 12, 7, louvre("galv")) + at(21, 3, 12, 7, louvre("galv")), up=framed("white", 1, flat("graphite", -1), 2))
    for i, x in enumerate((15, 32)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 8.5, 0, 80), (0, 1, 0), "work", scale=300))
        r.box((x, 100, 72), (x + 17, 101, 88), rotor("stainless", -2), only=("up",))
    return m


def beacon():
    m = Model("beacon-containment", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b)
    b.box((4, 3, 4), (92, 9, 92), panels("charcoal", 22), up=panels("charcoal", 29, 29))
    disc(b, (48, 48), 36, 34, 9, flat("copper", 1))                                      # earth ring let into the deck
    cyl(b, (48, 9, 48), 20, 10, turned("radome", 0), cap=flat("radome", -1))
    cyl(b, (48, 19, 48), 16, 3, brushed("stainless", 1, True), cap=flat("stainless"))
    # three insulator legs lean together, a fourth stands in the middle
    def sheds(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, T("ceramic", (1, 0, -2)[y % 3]))
    for i in range(3):
        cyl(b, (48, 22 + i * 21, 48), 7, 19, Paint(sheds), cap=flat("ceramic"))
        cyl(b, (48, 41 + i * 21, 48), 8, 2, brushed("stainless", 1, True), cap=flat("stainless", 1), down=flat("stainless", -1))
    for a in (45, 135, 225, 315):
        x, z = math.sin(math.radians(a)), math.cos(math.radians(a))
        strut(b, (48 + 30 * x, 9, 48 + 30 * z), (48 + 9 * x, 63, 48 + 9 * z), Paint(sheds), 3)
        b.box((round(48 + 30 * x) - 3, 9, round(48 + 30 * z) - 3), (round(48 + 30 * x) + 3, 12, round(48 + 30 * z) + 3), flat("steel"))
    # shield rings: polished tubes, the lower one open, the upper closed by a dish
    def torus(part, y, R, r, d=1):
        prof = [(R + r * math.cos(math.radians(t)), y + r * math.sin(math.radians(t))) for t in (-90, -30, 30, 90)]
        shell(part, (48, 0, 48), "y", prof, 24, lambda k, i: flat("stainless", (0, 1, 2)[k]))
        inn = [(R - r * math.cos(math.radians(t)), y + r * math.sin(math.radians(t))) for t in (-90, 0, 90)]
        shell(part, (48, 0, 48), "y", inn, 24, None, lambda k, i: flat("stainless", (-1, 1)[k]))
    torus(b, 50, 24, 5)
    for a in (0, 90, 180, 270):
        x, z = math.sin(math.radians(a)), math.cos(math.radians(a))
        strut(b, (48 + 8 * x, 43, 48 + 8 * z), (48 + 20 * x, 50, 48 + 20 * z), flat("stainless"), 2)
        strut(b, (48 + 8 * x, 84, 48 + 8 * z), (48 + 28 * x, 89, 48 + 28 * z), flat("stainless"), 2)
    torus(b, 90, 33, 8)
    shell(b, (48, 0, 48), "y", [(26, 92), (16, 96), (0.6, 98)], 24, flat("radome", 1))
    disc(b, (48, 48), 26, 9, 88, emit(solid("beam", 1)), emit(solid("beam", 1)))         # glow discharge between plate and ring
    cyl(b, (48, 98, 48), 5, 5, flat("orange"), cap=flat("obswhite", 1))
    cyl(b, (48, 103, 48), 2, 14, flat("obswhite", 1), cap=flat("obswhite"))
    m.part("lamp").box((47, 117, 47), (49, 120, 49), flat("red"), glow=True)
    # resonator and cabinets on the deck
    cyl(b, (18, 9, 20), 9, 26, turned("radome", 0, 9), cap=radial("radome", 0, 8, -1, (5,)))
    cyl(b, (18, 35, 20), 3, 8, Paint(sheds), cap=flat("copper", 1))
    strut(b, (18, 42, 20), (41, 42, 44), flat("copper"), 1)
    b.box((70, 9, 72), (88, 36, 88), flat("radome"), south=flat("radome") + at(1, 1, 16, 25, cabinet(seed=4)), east=flat("radome") + at(3, 4, 10, 14, louvre("radome")), up=framed("radome", 0, mesh(), 2))
    b.box((78, 9, 10), (88, 27, 34), flat("graphite", 1), east=flat("graphite", 1) + at(3, 4, 18, 10, louvre("graphite", 1)), up=framed("graphite", 1, mesh(), 2))
    rail(b, 5, 66, 90, 91, 9), rail(b, 5, 6, 40, 91, 9)
    return m


def assembler():
    m = Model("assembling-machine-3-containment", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, d=-1)
    b.box((6, 3, 12), (90, 14, 84), panels("charcoal", 21, 0, 0), up=panels("charcoal", 28, 24, 1))
    # the yoke: a closed ring of blue plate standing across the machine, wound at its waist
    Z0, Z1 = 32, 62
    blue = panels("blue", 0, 0, 0)
    wound = Paint(lambda f: [f.rect(0, y, f.w, 1, T("stainless", -1 if y % 3 else -2)) for y in range(f.h)])
    b.box((10, 14, Z0), (26, 88, Z1), blue, south=flat("blue") + lines("blue", (3, 12), (), -1), east=flat("blue", -1) + lit(6, 16, "led", 0, 1, 42))
    b.box((70, 14, Z0), (86, 88, Z1), blue, south=flat("blue") + lines("blue", (3, 12), (), -1), west=flat("blue", -1) + lit(23, 16, "led", 0, 1, 42))
    for x in (9, 69):
        b.box((x, 34, Z0 - 1), (x + 18, 72, Z1 + 1), wound)
    b.box((26, 14, Z0), (70, 24, Z1), flat("blue", -1))
    # rounded crown of the yoke: a half drum on its side
    shell(b, (48, 88, 0), "z", [(38, Z0), (38, Z1)], 24, lambda k, i: flat("blue") + Paint(lambda f: [f.rect(x, 18, 2, 9, T("stencil")) for x in (1, 5, 9)] if i == 6 else None),
          None, lambda p: p[1] >= 87.5)
    arch = Paint(lambda f: [f.set(x, y, T("blue", -1 if abs(math.hypot(x + .5 - 38, 38 - y - .5) - 30) < .6 or abs(math.hypot(x + .5 - 38, 38 - y - .5) - 23) < .6 else 0) if math.hypot(x + .5 - 38, 38 - y - .5) < 38.7 else None) for y in range(f.h) for x in range(f.w)])
    b.box((10, 88, Z0), (86, 126, Z1), None, south=arch + bars(3, 31, 16), north=arch, down=flat("blue", -2), solid=False)
    b.box((20, 88, Z0 + 1), (76, 112, Z1 - 1), None)
    # pressure vessel between the arms
    cyl(b, (48, 24, 47), 19, 5, flat("charcoal", 1), cap=flat("charcoal", 1))
    cyl(b, (48, 29, 47), 17, 40, brushed("stainless", 1), cap=flat("stainless", 1))
    for y in (34, 61):
        cyl(b, (48, y, 47), 18, 3, flat("stainless", -1), cap=flat("stainless"), down=flat("stainless", -1))
    b.box((40, 40, 63), (56, 56, 66), flat("stainless", 0), south=framed("stainless", 1, port()) + px(1, 1, "steel", 0) + px(14, 1, "steel", 0) + px(1, 14, "steel", 0) + px(14, 14, "steel", 0))
    p = m.part("ram", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=8, wave="tri"))
    cyl(p, (48, 74, 47), 13, 14, brushed("stainless", 2), cap=flat("stainless", 1), down=flat("stainless", -1))
    cyl(p, (48, 78, 47), 16, 3, flat("orange"), cap=flat("orange"), down=flat("orange"))
    # service deck at the waist, front and back, with stairs' ladder
    b.box((8, 28, 66), (88, 31, 84), flat("charcoal", 1), up=mesh("galv"))
    rail(b, 8, 88, 83, 84, 31), rail(b, 87, 88, 66, 84, 31), rail(b, 8, 9, 66, 84, 31)
    for x in (12, 80):
        b.box((x, 14, 80), (x + 3, 28, 83), flat("charcoal", 1))
    b.box((74, 3, 84), (83, 48, 85), ladder(), only=("north", "south"), solid=False)
    # feed tables north and south
    b.box((32, 3, 84), (64, 22, 95), flat("charcoal", 1), south=flat("charcoal", 1) + at(3, 5, 26, 10, louvre("charcoal", 1)), up=rows("steel", (1, 0, -1)))
    b.box((32, 3, 1), (64, 22, 12), flat("charcoal", 1), up=rows("steel", (1, 0, -1)))
    # pressure intensifiers behind, pipework over to the vessel
    for x in (16, 34):
        cyl(b, (x, 14, 20), 7, 34, turned("white", 0, 11), cap=radial("stainless", 0, 8, -2, (4,)))
    b.box((58, 14, 14), (86, 46, 29), panels("white", 14, 0), north=panels("white", 14, 0) + at(3, 4, 8, 18, louvre("galv")), east=flat("white") + at(2, 4, 11, 18, louvre("galv")), up=framed("white", 0, mesh(), 2))
    b.box((15, 48, 19), (17, 58, 21), flat("stainless", 1)), b.box((33, 48, 19), (35, 58, 21), flat("stainless", 1))
    b.box((15, 56, 19), (49, 58, 21), flat("stainless", 1)), b.box((47, 56, 21), (49, 58, 31), flat("stainless", 1))
    # control desk
    b.box((76, 31, 70), (86, 44, 78), flat("graphite", 1), south=cabinet(screen=False, seed=2))
    b.box((76, 44, 73), (86, 54, 75), flat("graphite", 1), south=framed("graphite", 1, readout(5), 1), rot=("x", -14, (81, 44, 74)))
    m.part("go").box((84, 44, 75), (86, 47, 77), flat("go"), glow=True)
    return m


def models():
    return [lab(), beacon(), assembler()]
