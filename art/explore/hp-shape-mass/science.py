"""Lab: a sealed white block with one band of lit glass wrapped round its
corner, under a deep flat roof. New, plain and spotless."""
from kit import Model, anim
from kit.paint import Paint
from painters import T, cyl, door, fins, flat, lamp, lay, panel, px, seam


def interior(f):
    """Looking in: bright ceiling light, equipment in outline, three screens."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("litglass", 3 if y < 2 else 2 if y < 5 else 1, 1))
    for x0, w, h in ((3, 12, 7), (17, 7, 11), (29, 16, 6), (48, 8, 10), (59, 12, 7)):
        f.rect(x0, f.h - h, w, h, ("litglass", 0, 1))
        if h < 8:
            f.rect(x0 + 2, f.h - h - 5, w - 5, 4, ("screen", 0, 1))
    for x in range(26, f.w, 27):
        f.rect(x, 0, 2, f.h, T("stainless", -2))


def rotor(f):
    import math
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            r, a = math.hypot(x - c, y - c), math.atan2(y - c, x - c)
            on = r < 4 or (r < c and (a * 6 / 6.2832 + r / 40) % 1 < .55)
            f.set(x, y, T("graphite", 1) if on else None)


def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    white = flat("white")
    b.box((8, 0, 8), (88, 4, 90), flat("graphite", -1))                             # shadow gap
    b.box((5, 4, 5), (91, 20, 93), white, north=white + seam(v=(28, 58)), south=white + seam(v=(30, 60)), east=white + seam(v=(30, 58)))      # lower wall
    b.box((5, 20, 5), (91, 38, 47), white, north=white + seam(v=(28, 58)), east=white + seam(v=(30,)))              # solid back half
    glass = Paint(interior)
    b.box((8, 20, 47), (86, 38, 88), glass, only=("south", "east", "west"))         # the glass, set well back
    b.box((5, 38, 5), (91, 48, 93), white, north=white + seam(v=(28, 58)), south=white + seam(v=(30, 60)), east=white + seam(v=(30, 58)))
    b.box((3, 48, 3), (93, 55, 95), white, up=flat("white") + seam(v=(56,), h=(44,)))   # roof slab
    b.box((91, 0, 10), (93, 38, 30), flat("stainless"), east=flat("stainless") + door(3, 6) + lamp(6, 11, "litglass", 2, 8, 5) + lamp(14, 2, "go", 0, 3, 1))     # sealed door
    b.box((8, 55, 50), (50, 59, 88), flat("stainless"), up=flat("stainless") + Paint(lambda f: [f.set(x, y, ("litglass", 2 if (x + y) % 40 < 9 else 1, 1)) for y in range(3, f.h - 3) for x in range(3, f.w - 3) if (x - 3) % 18 < 16] and None))       # one rooflight
    b.box((8, 55, 10), (50, 72, 42), white, south=white + seam(v=(20,)), up=white + panel(6, 6, 30, 20, 0))     # air plant, boxed in
    st = flat("stainless")
    cyl(b, (74, 55, 68), 17, 10, st, cap=st + Paint(lambda f: [f.set(x, y, T("graphite", -2)) for y in range(f.h) for x in range(f.w) if (x - 16.5) ** 2 + (y - 16.5) ** 2 < 196] and None))    # extract fan
    cyl(b, (74, 55, 26), 8, 61, st)                                                 # one flue
    cyl(b, (74, 108, 26), 9, 5, flat("graphite", 1))
    r = m.part("rotor", anim=anim("spin", (74, 0, 68), (0, 1, 0), "work", scale=200))
    r.box((61, 65, 55), (87, 66, 81), Paint(rotor), only=("up",))
    return m


def models():
    return [lab()]
