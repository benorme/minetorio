"""Train stop: a trackside reader gantry (an automatic equipment identification
portal). A plate-girder cantilever reaches over the track and carries the
station's name, two wagon-number cameras, a light bar and a row of lamps.

The track is on the west and the train runs north, so its driver sees the south
face of the board. Shape 0 idle, 1 a train is expected: only the parts that end
in @0 and @1 differ. Trains are at most 79 px tall; nothing over the track hangs
below 88."""
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, chequer, door, fill, frame, hseam, ladder, louvre, pocket, recess, shade, text
from shapes import lug, skid, strut

painters.PAINT.add("railred")                                    # it chips and weathers like the other paints
painters.ERA["train-stop"] = painters.NEW                        # late plant working in dirt: few chips, little rust

STEEL = ("char", .4)
LO, HI = 102, 118                                                # underside and top of the arm
TIP = -56


def lit(m, k):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, (m, k)))


def girder(every, d=-.2):
    """The web of a plate girder: welded top and bottom, a stiffener now and then."""
    def fn(f):
        fill("char", d)(f)
        for i in range(f.w):
            add(f, i, 0, -.8), add(f, i, f.h - 1, -.3)
        for x in range(every // 2, f.w - 2, every):
            for j in range(f.h):
                add(f, x, j, 1.2), add(f, x + 1, j, .5), add(f, x + 2, j, -.9)
    return Paint(fn)


def staff(f, flip=False):
    """The height gauge: metres above the rail, a tick every quarter."""
    fill("white", -.3)(f)
    for j in range(f.h):
        up = f.h - 1 - j
        n = f.w if up % 16 == 0 else 2 if up % 4 == 0 else 0
        for i in range(n):
            f.set(f.w - 1 - i if flip else i, j, T("ink", 1))
    for k in range(1, f.h // 16 + 1):
        text(str(k), 1 if flip else 4, f.h - 16 * k + 2, "ink", 1)(f)


def lens(on):
    """A lamp unit: a dark cast bezel round its glass."""
    def fn(f):
        fill("char", -.3)(f)
        for j in range(1, f.h - (0 if f.h < 4 else 1)):
            for i in range(1, f.w - 1):
                rib = i % 3 == 0 and f.w > 7
                f.set(i, j, ("cold", 5 if rib else 6, 1) if on else ("glass", 2 if rib else 1))
        if not on:
            f.rect(2, 1, 2, 1, ("glass", 4))
    return Paint(fn)


def cables(along):
    """Three cables clamped in a galvanised tray."""
    def fn(f):
        W, L = (f.w, f.h) if along == "v" else (f.h, f.w)
        for a in range(W):
            for b in range(L):
                t = T("galv", -1.1) if a in (0, W - 1) else T("galv", -.7) if b % 18 < 2 else T(*((("rubber", 2.2), ("rubber", .9), ("ink", 0))[(a - 1) % 3]))
                f.set(*((a, b) if along == "v" else (b, a)), t)
    return Paint(fn)


def chevrons(w=5):
    """Red and white clearance stripes."""
    return Paint(lambda f: [f.set(i, j, T("railred", .3) if (i + j) // w % 2 else T("white", -.4)) for j in range(f.h) for i in range(f.w)] and None)


def big(s, x, y, m="ink", d=1):
    """The stencil letters at twice the size."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(painters._G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.rect(X + 2 * i, y + 2 * j, 2, 2, T(m, d))
            X += 4 if c == " " else 8
    return Paint(fn)


def camera(m, name, x, south):
    """A camera in its housing, looking down the train; it pans while it reads."""
    c = m.part(name, anim=anim("swing", (x, 0, 32), (0, 1, 0), "work", scale=36, offset=-18, rate=.08, wave="tri"))
    c.box((x - 1, 95, 31), (x + 1, 99, 33), fill("steel", -.6), only=("north", "south", "east", "west"))
    z0, z1, s, n, a = (28, 40, "south", "north", 20) if south else (24, 36, "north", "south", -20)
    eye = fill("char", -.6) + box(1, 1, 4, 4, "ink", 0) + Paint(lambda f: (f.set(2, 2, ("glass", 4)), f.set(3, 3, ("glass", 2))) and None)
    with c.rotated("x", a, (x, 96, 32)):
        c.box((x - 3, 90, z0), (x + 3, 95, z1), fill("galv", .4), **{s: eye, n: fill("char", 0)})
        c.box((x - 4, 95, z0 - (1 if south else 3)), (x + 4, 96, z1 + (3 if south else 1)), fill("char", .4), down=fill("char", -1))


def reader(m, b, z):
    """A flat reader antenna on its own stand beside the rail, a light bar down each side."""
    b.box((7, 7, z - 2), (11, 30, z + 2), fill("galv", -.4), only=("north", "south", "east", "west"))
    b.box((5, 7, z - 4), (13, 9, z + 4), fill("char", .4), up=fill("char", .5) + bolts(y=0, pitch=5, start=1))
    face = fill("char", -.4) + box(3, 3, 8, 20, "radome", .4) + Paint(lambda f: [add(f, i, j, -.7) for j in (9, 16) for i in range(3, 11)] and None)
    b.box((6, 27, z - 7), (11, 53, z + 7), fill("char", .1), west=face, east=fill("char", .3) + recess(2, 3, 10, 18) + Paint(lambda f: [add(f, i, j, 1.5) for i in range(3, 12, 2) for j in range(5, 21)] and None))
    for k in (0, 1):
        g = m.part("bar%d@%d" % (z, k), shapes=[k])
        for q in (z - 7, z + 5):
            g.box((5, 29, q), (6, 51, q + 2), lit("cold", 5) if k else fill("glass", -1.5), only=("west", "north", "south"), glow=bool(k), solid=False)


def stop():
    m = Model("train-stop", (2, 2), "expected", overhang=True, res=32, contact=0)
    b = m.part("body")
    steel = fill(*STEEL)

    # skid, with the ballast that holds the arm up
    skid(b, (3, 4), (62, 60), h=7, up=fill("char", -.2) + chequer() + frame("char", .7, 2), ns=text("12T", 5, 1, "steel", 2.2), ew=pocket(9, 36, y=2, w=11, h=3, c="railred"))
    # cast-iron kentledge, four slabs strapped down in two lifts
    for y0, y1, x0, z0, z1 in ((7, 21, 37, 36, 59), (21, 33, 39, 37, 58)):
        s = fill("iron", .9) + shade(0, 0, 40, 1, .8) + hseam(6)
        strap = lambda *xs: Paint(lambda f: [f.set(x + i, y, T("steel", -.7 + .8 * (i == 0))) for x in xs for i in (0, 1) for y in range(f.h)] and None)      # noqa: E731
        b.box((x0, y0, z0), (61, y1, z1), s, south=s + strap(2, 58 - x0) + text("4T", 8, 7, "steel", 1.8), east=s + text("4T", 8, 7, "steel", 1.8),
              up=fill("iron", 1.1) + frame("iron", .7, 2) + strap(4, 58 - x0))
    for z in (41, 52):
        lug(b, 50, 33, z, m="steel", d=-.4)

    # the post: two flanges and a web, on a bolted foot
    b.box((8, 7, 20), (36, 9, 44), fill("char", .4), up=fill("char", .5) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6))
    edge = steel + Paint(lambda f: [add(f, i, j, .5) for j in range(f.h) for i in (0, f.w - 1)] and None)
    b.box((14, 9, 26), (17, LO, 38), edge)
    b.box((27, 9, 26), (30, HI, 38), edge)
    b.box((17, 9, 30), (27, LO, 34), None, north=girder(99) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j0 in (12, 58) for j, v in ((j0, 1.1), (j0 + 1, .4), (j0 + 2, -1))] and None),
          south=girder(99) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j0 in (12, 58) for j, v in ((j0, 1.1), (j0 + 1, .4), (j0 + 2, -1))] and None))
    for x0, x1, e in ((8, 14, False), (30, 36, True)):
        b.box((x0, 9, 31), (x1, 26, 33), None, north=Paint(lambda f, e=e: _foot(f, not e)), south=Paint(lambda f, e=e: _foot(f, e)), solid=False)
    b.box((12, 58, 24), (32, 62, 40), fill("char", .5), north=fill("char", .5) + hseam(1), south=fill("char", .5) + hseam(1), up=fill("char", .5) + bolts(y=0, pitch=4, start=1) + bolts(y=-1, pitch=4, start=1))

    # the arm
    b.box((TIP, LO, 26), (27, LO + 2, 38), edge, down=fill("char", -.2))
    b.box((TIP, HI - 2, 26), (27, HI, 38), edge, up=fill("char", .3))
    b.box((TIP, LO + 2, 30), (27, HI - 2, 34), None, north=girder(14), south=girder(14))
    b.box((-3, LO - 2, 24), (1, HI + 2, 40), fill("char", .5) + bolts(x=1, pitch=4, start=1))       # the site joint
    tip = fill("railred", .2)
    b.box((TIP - 3, LO - 2, 24), (TIP, HI + 2, 40), tip, west=chevrons())
    # haunch
    b.box((-8, 82, 31), (14, LO, 33), None, south=Paint(lambda f: _knee(f, False)), north=Paint(lambda f: _knee(f, True)), solid=False)
    strut(b, "z", (26, 38), (82, 14), (102, -8), edge)
    for z in (26, 36):
        lug(b, 20, HI, z, m="steel", d=-.2)

    # cables: cabinet to post, up the back, along the arm to the lamps
    b.box((30, 9, 28), (33, HI + 3, 36), fill("galv", -1), east=cables("v"))
    b.box((-4, HI, 28), (33, HI + 3, 36), fill("galv", -1), up=cables("h"))
    b.box((33, 12, 26), (37, 18, 32), fill("galv", -.8))

    # height gauge
    b.box((6, 11, 31), (14, 80, 33), None, north=Paint(lambda f: staff(f, True)), south=Paint(staff), west=fill("white", -.6), up=fill("white", -.6), solid=False).clean = True
    # rungs up the web
    b.box((18, 13, 36), (26, 100, 37), ladder("steel", -.7), only=("north", "south"), solid=False)

    # the name, both ways along the track
    for z0, z1, d in ((38, 40, "south"), (24, 26, "north")):
        b.box((-53, LO, z0), (-7, HI, z1), fill("railred", 0), **{d: fill("railred", .2) + box(2, 2, 42, 12, "white", -.1)}).clean = True
    for k in (0, 1):
        g = m.part("board@%d" % k, shapes=[k])
        for z, d in ((40, "south"), (23, "north")):
            g.box((-51, LO + 2, z), (-9, HI - 2, z + 1), None, solid=False, glow=bool(k), **{d: lit("room", 3) if k else fill("white", .2)}).clean = True
    n = m.part("sample_name")                                    # only a sample: the game writes the station's name here
    n.box((-51, LO + 2, 41), (-9, HI - 2, 42), None, south=big("PIT 3", 4, 1), solid=False).raw = True
    n.box((-51, LO + 2, 22), (-9, HI - 2, 23), None, north=big("PIT 3", 4, 1), solid=False).raw = True

    # lamps along the top, a light bar and two cameras underneath
    b.box((-54, HI, 28), (-5, HI + 2, 36), fill("char", -.2))
    b.box((-50, LO - 3, 28), (-10, LO, 36), fill("char", -.2))
    for k in (0, 1):
        g = m.part("lamps@%d" % k, shapes=[k])
        for x in (-53, -41, -29, -17):
            g.box((x, HI + 2, 27), (x + 10, HI + 5, 37), lens(k), only=("up", "north", "south", "east", "west"))
        g.box((-48, LO - 4, 30), (-12, LO - 3, 34), lit("cold", 5) if k else fill("glass", -1.5), only=("down", "north", "south", "east", "west"), glow=bool(k))
    camera(m, "camera_s", -40, True)
    camera(m, "camera_n", -20, False)

    # equipment cabinet, its back to the wind and its doors to the plant
    c = fill("galv", -.7)
    b.box((38, 7, 7), (61, 47, 32), c, up=None, east=c + door(1, 4, 12, 33, vent=8) + door(13, 4, 11, 33, handle=False, vent=8) + box(0, 0, 25, 2, "railred", .2),
          south=c + box(0, 0, 23, 2, "railred", .2) + louvre(4, 5, 15, 6), north=c + box(0, 0, 23, 2, "railred", .2) + door(4, 5, 15, 26), west=c + box(0, 0, 25, 2, "railred", .2) + louvre(4, 5, 15, 9))
    b.box((36, 47, 5), (63, 50, 34), fill("railred", .1), up=fill("char", .3) + frame("railred", .3, 2), down=fill("char", -1))
    b.box((42, 50, 10), (49, 54, 17), fill("radome", -.2))
    b.box((56, 50, 28), (57, 68, 29), fill("steel", -.5), only=("north", "south", "east", "west"), solid=False)

    for z, z0, z1 in ((12, 16, 20), (52, 44, 48)):
        reader(m, b, z)
        b.box((8, 7, z0), (10, 9, z1), fill("galv", -.4))        # its conduit
    w = m.part("work_lamps")                                     # always on: over the doors and at the joint, so an idle stop can be found at night
    for lo, hi, d in (((61, 43, 17), (63, 45, 22), "east"), ((27, 53, 38), (31, 58, 40), "south"), ((27, 53, 24), (31, 58, 26), "north")):
        w.box(lo, hi, fill("char", .3), **{d: Paint(lambda f: f.rect(1, 0, f.w - 2, f.h - (f.h > 3), ("room", 3, 1)))}, down=lit("room", 3))
    for x, y in ((TIP - 3, HI + 2), (29, HI + 3)):               # and one at each end of the arm, for whoever looks down
        w.box((x, y, 30), (x + 3, y + 2, 34), lit("room", 3), only=("up", "north", "south", "east", "west"), glow=True)
    return m


def _foot(f, left):
    """A foot gusset, tall against the post. `left`: the post is on the left."""
    fill("char", 0)(f)
    for j in range(f.h):
        for i in range(f.w):
            x = i if left else f.w - 1 - i
            if x + .5 > (j + 2) / (f.h + 2) * f.w:
                f.set(i, j, None)


def _knee(f, left):
    """The haunch plate, full at the top beside the post. `left`: the post is on the left."""
    fill("char", -.1)(f)
    for j in range(f.h):
        for i in range(f.w):
            x = i if left else f.w - 1 - i
            if (x + .5) / f.w + (j + .5) / f.h > 1:
                f.set(i, j, None)


def models():
    return [stop()]
