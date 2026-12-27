"""Chemical: one fat reactor, one tall column, one drum, joined by one great
overhead pipe. Fluid ports at x 16 and x 80 on the north and south edges."""
from kit import Model, anim
from kit.paint import Paint
from painters import T, chequer, concrete, cyl, flat, lamp, panel, px, seam, weld


def flange(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            q = max(abs(x + .5 - c), abs(y + .5 - f.h / 2))
            f.set(x, y, T("steel", -2 if q > c - 4 else 0 if q > c - 5 else -3))
    for x in (2, f.w - 3):
        for y in (2, f.h - 3):
            f.set(x, y, T("steel", 2))


def port(b, x, z0, z1, m="alu"):
    cyl(b, (x, 12, z0), 6, z1 - z0, flat(m), axis="z")
    z = 0 if z0 == 0 else 93
    b.box((x - 9, 3, z), (x + 9, 21, z + 3), flat("steel", -2), north=Paint(flange), south=Paint(flange))


def plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    green, alu, dark = flat("green"), flat("alu"), flat("charcoal")
    b.box((2, 0, 2), (94, 6, 94), dark, up=chequer("green", -2))                    # tray
    cyl(b, (24, 6, 28), 17, 10, dark)                                               # column skirt
    cyl(b, (24, 16, 28), 14, 88, alu + seam(h=(28, 58)), cap=alu)
    cyl(b, (24, 104, 28), 10, 4, flat("alu", -1))
    cyl(b, (62, 6, 58), 24, 8, dark)                                                # reactor skirt
    vessel = green + weld(h=(20,))
    cyl(b, (62, 12, 58), 28, 42, vessel, cap=green)                                 # the reactor
    cyl(b, (62, 44, 58), 30, 5, dark)                                               # its one bolted flange
    cyl(b, (62, 54, 58), 21, 6, green, cap=green)
    b.box((52, 60, 48), (72, 78, 68), dark, up=dark + panel(4, 4, 12, 12, -1))      # agitator drive
    cyl(b, (17, 20, 48), 12, 42, green, axis="z", cap=green + panel(6, 6, 12, 12, 0))        # receiver drum
    b.box((8, 6, 54), (26, 12, 60), dark)
    b.box((8, 6, 78), (26, 12, 84), dark)
    cyl(b, (36, 92, 28), 5, 45, alu, axis="x")     # overhead main ...
    cyl(b, (80, 54, 28), 5, 43, alu)                                                # ... down to the reactor
    cyl(b, (80, 49, 24), 5, 14, alu, axis="z")
    b.box((44, 6, 6), (64, 34, 24), green, south=green, east=green + panel(3, 3, 12, 22) + lamp(6, 6, "amber", 0, 5, 1), up=green)      # switch cabinet
    port(b, 16, 0, 16), port(b, 80, 0, 38), port(b, 16, 88, 96), port(b, 80, 76, 96)
    d = m.part("coupling", anim=anim("spin", (62, 0, 58), (0, 1, 0), "work", scale=240))
    d.box((57, 78, 53), (67, 82, 63), flat("steel"))
    return m


def models():
    return [plant()]
