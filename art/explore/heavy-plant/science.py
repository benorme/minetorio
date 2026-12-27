"""Lab: a prefabricated analyser house on a skid. Clean, pale, glazed, and
the one thing on site with no wear at all."""
from kit import Model, anim
from kit.paint import Paint, emit, rect
from painters import T, bare, fan, flat, galv, glass, lamp, louvre, moulded, px, rows, stainless


def screens(f):
    """Lit glass with instrument screens behind it: a few panels, each a plain readout."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("litglass", 0, 1))
    for x0, w in ((2, 5), (9, 3), (14, 6), (22, 4)):
        for x in range(x0, min(f.w - 1, x0 + w)):
            for y in range(1, f.h - 1):
                f.set(x, y, ("screen", 0, 1))
        for x in range(x0 + 1, min(f.w - 1, x0 + w - 1)):
            f.set(x, 2 + (x * 5 + x0) % 2, ("screen", 1, 1))
    f.set(0, 0, ("litglass", 2, 1))


def skylight(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("stainless", -1) if x % 5 == 4 else ("litglass", 1 if (x + y) % 7 else 2, 1))


def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    white = moulded("white", 0, 11)
    for x in (3, 40):
        for z in (15, 43):
            b.box((x, 0, z), (x + 3, 3, z + 3), flat("charcoal", -1), up=flat("steel", -1))   # jack legs
    b.box((1, 3, 13), (45, 5, 47), flat("charcoal"))                # skid frame
    # the south wall is built round a recessed ribbon window
    b.box((2, 5, 14), (44, 25, 45), white, up=flat("white") + Paint(lambda f: [f.set(x, y, T("white", -1)) for y in range(f.h) for x in range(f.w) if x in (0, f.w - 1) or y in (0, f.h - 1)]))
    pane = glass() + Paint(screens)
    side = flat("stainless", 0) + Paint(lambda f: _lay(f, glass() + Paint(screens), 1, 1, f.w - 2, f.h - 2))
    b.boxes[-1].paint["east"] = white + Paint(lambda f: _lay(f, side, 3, 7, 16, 8))    # the glazing turns the corner
    b.boxes[-1].paint["south"] = flat("stainless", -1) + Paint(lambda f: f.rect(4, 4, 30, 8, T("stainless", 0))) + Paint(lambda f: _lay(f, pane, 5, 5, 28, 6))
    for lo, hi in (((2, 5, 45), (44, 12, 46)), ((2, 19, 45), (44, 25, 46)), ((2, 12, 45), (5, 19, 46)), ((37, 12, 45), (44, 19, 46))):
        q = b.box(lo, hi, flat("white"))
        q.noedge = True
    door = px(1, 1, "white", -1, 1, 11) + px(5, 1, "white", -1, 1, 11) + px(1, 1, "white", -1, 5, 1) + px(4, 6, "stainless", 1) + px(2, 3, "glass", 0, 3, 3) + lamp(3, -1, "go")
    b.boxes[-4].paint["south"] = flat("white") + Paint(lambda f: [f.rect(x, 0, 1, f.h, T("white", -2)) for x in (10, 21)])
    b.boxes[-1].paint["south"] = flat("white") + Paint(lambda f: (f.rect(0, 0, 7, 7, T("white", -1)), f.rect(1, 0, 5, 7, T("white", 0)), f.set(4, 4, T("stainless", 1)), f.rect(2, 1, 3, 2, T("glass", 0))))
    b.box((38, 19, 46), (41, 20, 47), flat("stainless", -1))        # door canopy
    m.part("doorlamp").box((39, 20, 46), (40, 21, 47), flat("go"), glow=True)
    b.box((37, 3, 46), (43, 5, 48), galv(-1), up=galv(0))           # steps
    b.box((37, 0, 47), (43, 3, 48), galv(-1), only=("south", "east", "west", "up"))
    unit = galv()
    b.box((4, 25, 16), (20, 32, 28), unit, south=unit + louvre(2, 2, 12, 4, "galv", 0), up=galv(0) + px(3, 3, "galv", -2, 10, 6) + px(4, 4, "galv", -1, 8, 4))   # air handler
    b.box((20, 26, 20), (37, 30, 24), unit, up=galv(0) + Paint(lambda f: [f.rect(x, 0, 1, f.h, T("galv", -1)) for x in range(5, f.w, 6)]))   # duct
    b.box((26, 25, 30), (38, 28, 42), unit, up=galv(-1) + px(1, 1, "graphite", 0, 10, 10))      # fan-filter unit
    sky = Paint(skylight)
    b.box((4, 25, 33), (22, 27, 43), flat("stainless", -1), up=flat("stainless", 0) + Paint(lambda f: _lay(f, sky, 1, 1, 16, 8)))   # rooflight
    for x, top in ((37, 48), (32, 42)):                             # fume stacks, a tall and a short
        b.box((x, 25 if x == 37 else 30, 19), (x + 3, top, 22), stainless(0))
        b.box((x - 1, top - 2, 18), (x + 4, top - 1, 23), flat("stainless", -1))
    with b.rotated("z", 40, (37, 36, 21)):
        b.box((36, 26, 20), (37, 37, 21), flat("stainless", -2))    # stay
    cyl = bare(0, True) + Paint(lambda f: (f.rect(0, 0, f.w, 2, T("charcoal", 0)), f.rect(0, 6, f.w, 1, T("safety", 0))))
    for z in (18, 22, 26, 30):
        b.box((44, 2, z), (47, 16, z + 3), cyl, up=flat("charcoal", 1))   # gas cylinders
    b.box((44, 0, 17), (47, 2, 34), flat("charcoal", -1))
    b.box((43, 17, 19), (44, 18, 34), flat("stainless", 0))         # gas line into the cabin
    rotor = m.part("rotor", anim=anim("spin", (32, 0, 36), (0, 1, 0), "work", scale=200))
    rotor.box((27, 28, 31), (37, 29, 41), fan("galv", 0), only=("up",))
    return m


def _lay(f, paint, x, y, w, h):
    from kit.paint import Face
    g = paint(Face(w, h, pal=f.pal))
    for j, row in enumerate(g.px):
        for i, t in enumerate(row):
            if t:
                f.set(x + i, y + j, t)


def models():
    return [lab()]
