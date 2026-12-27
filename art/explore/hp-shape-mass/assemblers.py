"""Assemblers: one great press each. A gate of thick plate over a dark bed,
one ram in the window. Tier 1 is cast and driven by a flywheel, tier 2 is
welded and driven by one hydraulic cylinder, tier 3 is a sealed servo press."""
from kit import Model, anim
from kit.paint import Paint
from painters import (NONE, T, bars, concrete, cyl, door, fins, flat, grille, hazard, lamp, panel, px, rollers, seam, shift, slots, studs, weld)


def stroke(depth):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, wave="tri")


def slide_face(m, d=0, gib=5):
    """The ram: one blank slab between two bright slideways."""
    return flat(m, d) + px(0, 0, "steel", 1, gib, 99) + px(-gib, 0, "steel", 1, gib, 99) + shift(gib, 0, 1, 99, -2) + shift(-gib - 1, 0, 1, 99, -2) + hazard(0, -5, 99, 5)


def wheel_face(f):
    """A solid cast flywheel: deep rim, dished web with five openings, boss."""
    import math
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x - c, y - c)
            a = math.atan2(y - c, x - c) * 5 / (2 * math.pi) % 1
            d = 1 if r > c - 5 else -1
            if c - 6 < r <= c - 5 or 6 < r <= 7:
                d = -3
            if 9 < r < c - 7 and .22 < a < .78:
                d = -3
            f.set(x, y, T("cast", d) if r > 3 else T("steel", 0))


def am1():
    m = Model("assembling-machine-1", (3, 3), "none", pose={"work": .42}, res=32, contact=0)
    b = m.part("body")
    blue = flat("blue")
    b.box((2, 0, 6), (94, 5, 90), concrete())                                       # foundation, in two lifts
    b.box((8, 5, 18), (84, 9, 78), concrete(1), up=concrete())
    b.box((12, 9, 24), (80, 27, 72), flat("cast"))                                  # one-piece bed
    b.box((24, 5, 72), (68, 25, 88), flat("cast"), up=slots(), south=flat("cast") + panel(12, 5, 20, 10, 1))
    b.box((24, 5, 8), (68, 25, 24), flat("cast"), up=slots())
    b.box((30, 27, 30), (62, 30, 66), flat("steel"), up=slots())                    # bolster
    b.box((36, 30, 38), (56, 34, 58), flat("steel", 1))                             # lower die
    b.box((12, 27, 30), (30, 66, 66), blue, south=blue + studs(-5, 7, 2, 2))        # uprights
    b.box((62, 27, 30), (80, 66, 66), blue, south=blue + studs(-5, 7, 2, 2), east=blue + studs(-5, 8, 2, 6))
    b.boxes[-2].paint["west"] = blue + panel(8, 8, 20, 22) + studs(-5, 8, 2, 6)
    crown = blue + studs(3, 9) + studs(-5, 9)
    b.box((6, 64, 24), (86, 86, 72), blue, south=crown + bars(1, 8, 6, 5, 11), north=crown, west=blue + weld(v=(24,)), up=blue + studs(2, 9) + studs(-4, 9))
    b.box((16, 86, 32), (76, 92, 64), blue, up=blue + seam(v=(29,)) + bars(1, 6, -6, 5, 11))   # crankcase lid
    cyl(b, (86, 72, 48), 8, 2, flat("cast", 1), axis="x")                           # crank boss
    b.box((76, 5, 74), (93, 20, 88), flat("cast", 1), south=flat("cast") + fins("cast"), east=flat("cast", 1))   # motor on the slab
    cyl(b, (93, 13, 81), 5, 2, flat("steel", -1), axis="x")
    for deg, z in ((-17, 86), (-43, 75)):                                           # one broad drive belt
        with b.rotated("x", deg, (90, 13, 81)):
            b.box((89, 13, z), (93, 73, z + 1), flat("rubber", 1))
    ram = m.part("ram", anim=stroke(9))
    ram.box((31, 44, 31), (61, 66, 65), flat("cast", 1), south=slide_face("cast", 1), north=slide_face("cast", 1))
    ram.box((36, 40, 38), (56, 44, 58), flat("steel", 1))
    ram.box((38, 66, 40), (54, 78, 56), flat("steel", -1))
    w = m.part("flywheel", anim=anim("spin", (90, 72, 48), (1, 0, 0), "work", scale=120))
    cyl(w, (88, 72, 48), 21, 7, flat("cast", 1), axis="x", cap=Paint(wheel_face))
    return m


def am2():
    m = Model("assembling-machine-2", (3, 3), "none", pose={"work": .42}, res=32, contact=0)
    b = m.part("body")
    blue, dark = flat("blue"), flat("charcoal")
    b.box((2, 0, 12), (94, 6, 84), flat("charcoal", -1))                            # box-section skid
    b.box((8, 6, 22), (88, 28, 74), dark, east=dark + weld(v=(26,)))
    b.box((20, 0, 74), (76, 25, 93), dark, up=rollers(), south=dark + panel(6, 6, 20, 14) + weld(v=(33,)))   # roller tables
    b.box((20, 0, 3), (76, 25, 22), dark, up=rollers())
    b.box((28, 28, 30), (68, 31, 66), flat("steel"), up=slots())
    b.box((37, 31, 38), (59, 35, 58), flat("steel", 1))
    b.box((8, 28, 28), (28, 64, 68), blue)                                          # uprights
    b.box((68, 28, 28), (88, 64, 68), blue, east=blue + panel(13, 8, 14, 28) + px(23, 21, "steel", 1, 2, 1))
    front = blue + weld(v=(39,)) + bars(2, 26, 5, 5, 12) + lamp(-26, 14, "lamp", 0, 8, 1) + shift(-26, 13, 8, 1, -3)
    b.box((5, 62, 18), (91, 84, 78), blue, south=front, up=blue + weld(v=(66,)) + bars(2, 25, -4, 5, 12))    # crown
    for x in (12, 74):                                                              # full-height stiffeners, front and back
        for z0, z1 in ((68, 83), (13, 28)):
            b.box((x, 28, z0), (x + 10, 84, z1), blue)
    cyl(b, (52, 84, 48), 19, 5, dark, cap=flat("charcoal", 1))                      # one main cylinder
    cyl(b, (52, 89, 48), 14, 19, flat("charcoal", 1), cap=flat("charcoal") + px(9, 9, "steel", 0, 10, 10))
    tank = blue + weld(v=(21,))
    b.box((8, 84, 26), (27, 97, 70), blue, east=tank, west=tank)                    # oil tank
    b.box((27, 87, 42), (39, 95, 50), flat("charcoal"))                             # the one oil main
    ram = m.part("ram", anim=stroke(9))
    ram.box((29, 45, 29), (67, 64, 67), flat("charcoal", 1), south=slide_face("charcoal", 1), north=slide_face("charcoal", 1))
    ram.box((37, 41, 38), (59, 45, 58), flat("steel", 1))
    cyl(ram, (48, 64, 48), 10, 14, flat("steel", 2))
    return m


def am3():
    m = Model("assembling-machine-3", (3, 3), "none", pose={"work": .42}, res=32, contact=0)
    b = m.part("body")
    blue, dark, st = flat("blue"), flat("graphite", 1), flat("stainless")
    b.box((6, 0, 6), (90, 3, 90), flat("graphite", -2))                             # shadow gap at the floor
    b.box((3, 3, 14), (93, 28, 82), dark, side=dark + px(0, 0, "stainless", 0, 99, 3) + seam(v=(-24,)))
    b.box((14, 3, 82), (82, 25, 95), st, up=rollers(6, "stainless"), south=st + seam(v=(22, 45)))
    b.box((14, 3, 1), (82, 25, 14), st, up=rollers(6, "stainless"))
    b.box((26, 28, 28), (70, 31, 68), flat("stainless", -1), up=slots("stainless"))
    b.box((36, 31, 38), (60, 35, 58), flat("steel", 1))
    glow = lamp(18, 4, "led", 0, 3, 26)
    b.box((5, 28, 16), (25, 60, 80), blue, east=blue + glow)                        # uprights, lit inside
    b.box((71, 28, 16), (91, 60, 80), blue, west=blue + glow, east=blue + seam(v=(31,)))
    b.box((4, 58, 11), (92, 80, 85), blue, south=blue + seam(v=(30, 61)) + bars(3, 5, 5, 5, 12), north=blue + seam(v=(30, 61)))
    for k in range(3):                                                              # the shoulder is rolled, not square
        b.box((4, 80 + 3 * k, 13 + 3 * k + k * k), (92, 83 + 3 * k, 83 - 3 * k - k * k), blue,
              up=blue + (seam(v=(30, 61)) + bars(3, 5, -6, 5, 12) if k == 2 else NONE))
    for x in (39, 73):                                                              # twin sealed drives, let into the roof
        cyl(b, (x, 89, 48), 14, 14, flat("graphite", 1) + px(0, 1, "stainless", -1, 99, 2), cap=flat("graphite", 1) + panel(8, 8, 12, 12, -1))
    ram = m.part("ram", anim=stroke(9))
    ram.box((26, 42, 24), (70, 60, 72), flat("stainless", -1), south=flat("stainless", -1) + seam(v=(21,)) + hazard(0, -4, 99, 4), north=flat("stainless", -1))
    ram.box((36, 39, 38), (60, 42, 58), flat("steel", 1))
    ram.box((36, 60, 40), (60, 68, 56), flat("stainless"))
    return m


def models():
    return [am1(), am2(), am3()]
