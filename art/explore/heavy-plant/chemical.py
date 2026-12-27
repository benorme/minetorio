"""Chemical: a skid-mounted reactor-and-column process unit. Round vessels at
three heights; fluid ports at x 8 and x 40 on the north and south edges."""
from kit import Model, anim
from kit.paint import Paint, rect
from painters import (T, bare, chequer, cols, flat, galv, grating, ladder, lamp, louvre, plate, px, railing, rows, strapped)

FL = ("north", "south", "east", "west", "up")


def flange(m="charcoal"):
    """A bolted flange face: bolts round the rim, the bore blanked in the middle."""
    def fn(f):
        for y in range(1, f.h, 3):
            for x in range(1, f.w, 3):
                f.set(x, y, T("steel", -1))
        if f.w >= 8 and f.h >= 8:
            f.rect(2, 2, f.w - 4, f.h - 4, T("alu", -1))
    return flat(m, 0) + Paint(fn)


def plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    green = plate("green", 0, 0)
    deck = chequer("green", -2) + Paint(lambda f: [f.set(x, y, T("galv", -2 + (x + y) % 2)) for y in range(f.h) for x in range(22, 26)])
    beam = plate("charcoal", 0, 0) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("charcoal", 1)), f.rect(0, f.h - 1, f.w, 1, T("charcoal", -1))))
    b.box((1, 0, 1), (47, 3, 47), beam, up=deck)                    # skid, painted deck, grating walkway
    b.cyl((12, 3, 12), 6, 48, strapped("alu", 8), cap=flat("alu", 1) + rect(None, None, 4, 4, "alu", -1))    # column
    b.cyl((12, 51, 12), 4, 2, flat("alu", -1), cap=flat("alu", 0))
    m.part("toplamp").box((11, 53, 11), (13, 55, 13), flat("red"), glow=True)                                 # obstruction lamp
    b.box((2, 33, 2), (22, 34, 22), grating(), down=flat("galv", -2))                                         # platform
    for lo, hi in (((2, 34, 2), (22, 39, 3)), ((2, 34, 21), (22, 39, 22)), ((2, 34, 3), (3, 39, 21))):
        b.box(lo, hi, railing(), only=FL)                           # handrail on three sides
    b.box((19, 3, 10), (20, 34, 15), ladder(), only=FL)             # ladder to the platform
    for x, z in ((21, 21), (2, 21)):
        m.part("lamp%d" % x).box((x, 39, z), (x + 1, 41, z + 1), flat("lamp"), glow=True)    # platform lights
    for x in (26, 38):
        for z in (26, 38):
            b.box((x, 3, z), (x + 2, 9, z + 2), flat("charcoal"))   # reactor legs
    vessel = green + Paint(lambda f: (f.rect(0, 1, f.w, 1, T("green", 1)), f.rect(0, f.h - 5, f.w, 1, T("green", -1))))
    b.cyl((33, 8, 33), 10, 20, vessel, cap=plate("green", -1, 0))   # reactor
    b.cyl((33, 28, 33), 7, 2, flat("green", -1), cap=flange("green"))
    b.box((31, 30, 31), (35, 33, 35), flat("green", 1))             # gearbox
    fins = flat("charcoal") + cols("charcoal", (0, 1), 0)
    b.box((30, 34, 30), (36, 40, 36), fins, up=flat("charcoal", 1) + px(2, 2, "charcoal", -1, 2, 2))   # agitator motor
    ends = flange("steel")
    b.cyl((3, 9, 40), 4, 18, green + rows("green", (0,), 0), axis="x", cap=bare(-1) + px(3, 3, "steel", 1, 2, 2))   # drum
    for x in (6, 16):
        b.box((x, 3, 37), (x + 2, 7, 43), flat("charcoal"))         # saddles
    pipe = flat("alu", 0)
    b.box((18, 49, 11), (26, 51, 13), pipe)                         # overhead line: column top ...
    b.box((24, 12, 11), (26, 49, 13), strapped("alu", 8))           # ... down ...
    b.box((24, 10, 11), (26, 12, 40), pipe)                         # ... and along to the drum
    b.box((21, 8, 39), (24, 10, 41), pipe)                          # drum to reactor
    cab = plate("green", 0, 0)
    b.box((38, 3, 4), (45, 14, 9), cab, south=cab + louvre(1, 6, 5, 3, "green", 0) + lamp(1, 2, "amber") + px(3, 2, "ink", 0, 3, 2))   # motor control cabinet
    b.box((30, 3, 5), (36, 8, 9), flat("charcoal") + cols("charcoal", (0, 1), 0), up=flat("charcoal", 1))    # pump
    stub = flat("alu", -1)
    for x, z0, z1 in ((8, 0, 6), (40, 0, 4), (8, 44, 48), (40, 43, 48)):                                      # port stubs
        b.cyl((x, 6, z0), 3, z1 - z0, stub, axis="z", only=("up", "east", "west", "north", "south"))
        zf = 0 if z0 == 0 else 47
        b.box((x - 4, 2, zf), (x + 4, 10, zf + 1), flange(), only=("up", "east", "west", "north", "south"))
    drive = m.part("coupling", anim=anim("spin", (33, 0, 33), (0, 1, 0), "work", scale=240))
    drive.box((32, 33, 32), (34, 34, 34), flat("steel", 1))
    return m


def models():
    return [plant()]
