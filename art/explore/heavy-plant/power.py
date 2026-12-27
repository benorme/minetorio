"""Power: a timber distribution pole and a pad-mounted oil transformer.
Brown insulators stand proud of both."""
from kit import Model
from kit.paint import Paint
from painters import T, bars, concrete, flat, galv, lamp, louvre, placard, plate, porcelain, px, rows, timber


def insulator(b, x, y, z, h=3):
    b.box((x, y, z), (x + 2, y + h, z + 2), porcelain(), up=flat("copper", 0))


def pole():
    m = Model("small-electric-pole", (1, 1), "none")
    m.attach = {"wire": [8, 46, 8]}
    b = m.part("body")
    b.box((6, 0, 6), (10, 2, 10), flat("concrete"))
    post = timber() + Paint(lambda f: f.rect(0, f.h - 4, f.w, 4, T("timber", -1)))
    b.box((7, 2, 7), (9, 44, 9), post, south=post + px(0, 28, "galv", 1, 2, 1) + px(0, 30, "stencil", 0, 1, 3))   # tag and one bar
    b.box((2, 40, 7), (14, 42, 9), timber(1))                       # crossarm
    for x, deg in ((4, 45), (11, -45)):
        b.box((x, 35, 8), (x + 1, 41, 9), flat("galv", -1), rot=("z", deg, (x + .5, 38, 8.5)))    # braces
    for x in (2, 12):
        insulator(b, x, 42, 7)
    insulator(b, 7, 44, 7)
    return m


def substation():
    m = Model("substation", (2, 2), "none")
    m.attach = {"wire": [16, 46, 14]}
    b = m.part("body")
    b.box((1, 0, 1), (31, 2, 31), concrete(-1))
    k = plate("kiosk", 0, 0)
    b.box((7, 2, 9), (25, 22, 23), k, south=k + px(2, 3, "steel", -1, 3, 2) + px(14, 3, "glass", 1, 1, 4))    # tank: nameplate, oil gauge
    b.box((6, 22, 8), (26, 23, 24), flat("kiosk", 1))               # lid
    fin = flat("kiosk", -1)
    for z in (10, 13, 17, 20):
        b.box((1, 4, z), (7, 20, z + 1), fin)                       # radiator fins
        b.box((25, 4, z), (31, 20, z + 1), fin)
    for x in (1, 25):
        b.box((x, 19, 10), (x + 6, 20, 21), flat("kiosk", 0))       # fin headers
    b.cyl((9, 26, 11), 2, 14, flat("kiosk", 0), axis="x")           # conservator
    for x in (11, 19):
        b.box((x, 23, 10), (x + 1, 24, 12), flat("kiosk", -1))
    for x in (9, 15, 21):
        insulator(b, x, 23, 19, 8)                                  # bushings
        insulator(b, x, 43, 13)
    b.box((15, 23, 13), (17, 43, 15), galv())                       # take-off post
    b.box((9, 41, 13), (23, 43, 15), galv())
    cab = plate("kiosk", 1, 0)
    b.box((13, 2, 23), (19, 10, 26), cab, south=cab + placard(1, 1) + lamp(-2, 5, "go"))      # cabinet
    return m


def models():
    return [pole(), substation()]
