"""Inserters: one loader crane on four outriggers, six hands. All share the parts `base`
and `arm`, the pivot and the `arm_rot` drive, so the game drives them alike."""
import math
from kit import anim, Model
from kit.paint import Paint
from painters import add, bars, bolts, box, fill, hazard, light, louvre, plate, riveted, run, shade, slots, smudge, T, text, timber
from shapes import hcyl, round_cap, strut, vcyl


# ==== inserter, fast-inserter ==== from bw-field/handlers.py
# Handlers: a loader crane on a cross of outriggers. Four feet on bare ground,
# a slewing post, a knuckle boom, a two-jaw grab. The arm stands over the pickup
# tile (north) and everything above the turntable slews. Placed by the thousand,
# so nothing round is modelled that paint can carry.

SIDES4 = ("north", "south", "east", "west")


def bare(b, *keep):
    """Drop the faces of a box nobody sees."""
    b.paint = {k: v for k, v in b.paint.items() if k in keep}
    return b


def bands(n, end):
    """White tier bands round the boom, close to the elbow."""
    return Paint(lambda f: [f.rect(0, end + 5 * k, f.w, 3, T("stencil", .2)) for k in range(n)] and None)


def pin(d, m="steel", k=.2):
    """A pivot boss drawn on a cheek plate."""
    x, y, r = d

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - x, j + .5 - y)
                if q < r:
                    f.set(i, j, T(m, k + (1 if q < 1.2 else -.9 if q > r - 1 else 0)))
    return Paint(fn)


def ram(p, x0, x1, a, b, k=.55, t=3):
    """Hydraulic ram: oily barrel, bright rod."""
    c = tuple(u + (v - u) * k for u, v in zip(a, b))
    bare(strut(p, "x", (x0, x1), a, c, fill("char", -.3) + bolts(y=1, pitch=2, start=1, d=.8), t), *SIDES4)
    bare(strut(p, "x", (x0 + 1, x1 - 1), c, b, fill("steel", 1.6), max(1, t - 2)), *SIDES4)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b = m.part("base")
    fm = "char" if fast else "iron"
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    for a in (45, -45):                                          # outrigger cross
        bare(b.box((13, 1, -2), (19, 5, 34), fill(fm, .1) + shade(0, 1, 40, 2, -.8), up=fill(fm, .4) + hazard(0, 0, 6, 5, 2) + hazard(0, -1, 6, 5, 2), solid=False, rot=("y", a, (16, 1, 16))), "up", *SIDES4)
    for x in (4, 28):
        for z in (4, 28):
            b.box((x - 4, 0, z - 4), (x + 4, 2, z + 4), fill(fm, .1), up=fill(fm, .5) + box(2, 2, 4, 4, "steel", .3), down=None)
    vcyl(b, (16, 16), 8, 2, 9, fill(fm, .5) + bolts(y=2, pitch=3), n=8)
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    if fast:
        vcyl(a, (16, 16), 11, 9, 13, o(0) + bolts(y=1, pitch=5), o(.2) + bolts(y=2, pitch=5), n=8, rim=False)
        pk = fill("char", .3)
        a.box((6, 13, 20), (26, 27, 29), pk, south=pk + louvre(2, 3, 11, 8) + light(16, 3, 2, 2, "go", 0) + plate(15, 8, 4, 2),
              up=pk + bars(2, 3, 2, 3, 5) + box(11, 2, 7, 5, "steel", -.8), east=pk + louvre(2, 3, 5, 6), west=pk)
    else:
        vcyl(a, (16, 16), 11, 9, 12, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", .1) + bolts(y=2, pitch=4), n=8, rim=False)      # open toothed ring
        w = fill("iron", .4)
        a.box((6, 12, 21), (26, 23, 29), w + bolts(y=2, pitch=6), south=w + bars(1, 4, 2, 3, 7) + text("9", 13, 3), up=w + bars(1, 9, 1, 3, 4))      # counterweight
    ck = o(.1) + (riveted(4) if not fast else shade(3, 4, 3, 8, -1)) + pin((5.5, 5, 3.4))
    for x in (9, 20):                                            # cheek plates of the post
        a.box((x, 12, 10), (x + 3, 28, 21), ck, up=o(.3))
    a.box((12, 12, 11), (20, 17, 20), fill("iron", -.6), only=("up", "north"))
    n = 2 if fast else 1
    foot, elbow, wrist = (24, 16), (42, -6), (23, -16)
    boom = o(.15) + (shade(2, 0, 1, 40, -1.0) + shade(5, 0, 1, 40, .5) if fast else Paint(lambda f: [add(f, i, j, 1.2) for i in (1, f.w - 2) for j in range(3, f.h, 5)] and None))
    strut(a, "x", (13, 19), foot, elbow, boom + bands(n, 6), 7)
    st = fill("steel", 0) + shade(2, 0, 1, 40, -.9) + Paint(lambda f: f.rect(0, 0, f.w, 6, T("orange", .1))) if fast else o(0) + bolts(x=1, pitch=5) + shade(0, 0, 9, 7, -1.4)
    strut(a, "x", (14, 18), wrist, (45, -4), st, 5)
    kn = fill("iron", .5) + pin((4, 4, 3), "steel", -.2)
    a.box((11, 38, -10), (21, 46, -2), kn, solid=False, rot=("x", 40, (16, 42, -6)))                     # knuckle
    ram(a, 14, 18, (16, 9), (33, 4), .5, 4)
    ram(a, 14, 18, (34, 12), (47, -4), .6, 4 if fast else 3)
    bare(strut(a, "x", (12, 13), (27, 14), (41, -3), fill("rubber", .7), 1), "west", "south", "north")  # hose
    a.box((12, 19, -20), (20, 23, -12), fill("iron", .2) + bolts(y=1, pitch=3), up=fill("iron", .5))
    jaw = fill("steel", -.6) + shade(0, -1, 8, 2, 1.4) + shade(3, 0, 2, 6, -1)
    a.box((12, 12, -22), (20, 21, -19), jaw), a.box((12, 12, -13), (20, 21, -10), jaw)
    return m


# ==== burner-inserter ==== from fp-burner-inserter/burner.py
# Burner inserter: an early petrol-engined loader crane, worked by rope where
# the later ones are hydraulic. Same stance, pivots, reach and grab as
# bw-field/handlers.py; everything above the ring slews with `arm_rot`, and the
# flywheel turns with `work`.


def disc(rim, web, hub, spokes=0, r_rim=2, twist=0):
    """A wheel drawn on a square: rim, web or open spokes, and a boss."""
    def fn(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                x, y = i + .5 - c, j + .5 - c
                q = math.hypot(x, y)
                if q < 2:
                    t = T(*hub)
                elif max(abs(x), abs(y), (abs(x) + abs(y)) * .7071) > c - r_rim:
                    t = T(*rim)
                elif spokes and abs(math.sin(spokes / 2 * (math.atan2(y, x) - twist))) * q * 2 / spokes > 1.1:
                    t = None
                else:
                    t = T(*web)
                f.set(i, j, t)
    return Paint(fn)


def wheel(p, x0, x1, c, r, tread, face):
    """An upright wheel turning about x: eight flats and two drawn sides."""
    y, z = c
    hcyl(p, "x", (y, z), r, x0, x1, lambda a: tread, n=8)
    cut = round_cap(face, r - .1, 8)
    b = p.box((x0, y - r, z - r), (x1, y + r, z + r), cut, only=("east", "west"), solid=False)
    b.facet = "lrtb"


def pinned(x, y, r=3):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - x, j + .5 - y)
                if q < r:
                    f.set(i, j, T("steel", 1 if q < 1.2 else -.9 if q > r - 1 else -.1))
    return Paint(fn)


def cooling(f):
    """Cast fins either side of the crankcase door."""
    for y in range(3, 8):
        for x in range(1, f.w - 1):
            add(f, x, y, .7 if y % 2 else -1.6)


def hoop(f):
    """The barrel's end, cut to eight sides, with its rolled rim."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = abs(i + .5 - c), abs(j + .5 - c)
            q = max(x, y, (x + y) * .7071)
            if q > c + .1:
                f.set(i, j, None)
            elif q > c - 1:
                f.set(i, j, T("iron", .5))


def burner():
    m = Model("burner-inserter", (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    iron = lambda d=0: fill("iron", d)                           # noqa: E731

    b = m.part("base")
    for a in (45, -45):                                          # the family's cross of outriggers
        bare(b.box((13, 2, -2), (19, 6, 34), iron(.1) + shade(0, 1, 40, 2, -.8), up=iron(.4) + hazard(0, 1, 6, 4, 2) + hazard(0, -2, 6, 4, 2), solid=False, rot=("y", a, (16, 2, 16))), "up", *SIDES4)
    for x in (4, 28):                                            # on timber, not on steel feet
        for z in (4, 28):
            b.box((x - 4, 0, z - 4), (x + 4, 3, z + 4), timber("h") + shade(0, 0, 9, 1, .5), up=timber("h") + shade(0, 3, 8, 1, -1.6), down=None)
    vcyl(b, (16, 16), 8, 3, 9, iron(.4) + bolts(y=2, pitch=3), n=8)

    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    vcyl(a, (16, 16), 11, 9, 12, fill("steel", -1) + slots((.8, -1.6), "v"), iron(.1) + smudge(16, 18, 9, 7, -2, "oil"), n=8, rim=False)
    for x in (9, 20):                                            # cheeks of the post, and the winch lugs over them
        a.box((x, 12, 10), (x + 3, 28, 21), o(.1) + riveted(4) + pinned(5.5, 5, 3.2), up=o(.3))
        a.box((x, 28, 13), (x + 3, 35, 19), o(0) + pinned(3, 3, 2.2), up=o(.3), only=("up", "north", "south", "west" if x == 9 else "east"))
    # engine: crankcase, flywheel east, stack west, barrel of fuel across the top
    ek = iron(.4)
    bare(a.box((8, 12, 22), (22, 27, 29), ek + bolts(y=1, pitch=4), south=ek + bolts(y=1, pitch=3) + Paint(cooling) + bolts(y=9, pitch=4) + smudge(8, 12, 6, 4, -2, "oil"), up=ek), "up", "south", "east", "west")
    fuel = lambda k: ("iron", .3) if k in (2, 3, 10, 11) else ("orange", .2)      # noqa: E731
    hcyl(a, "x", (31, 25), 5, 8, 22, fuel, n=8, under=False)
    bare(a.box((9, 27, 22), (21, 35, 28), fill("char", -2), solid=False), "up", "south").raw = True      # dark behind the staves
    end = fill("orange", 0) + bolts(y=2, pitch=3, start=3) + run(6, 4, 6, "oil") + run(3, 5, 4, "rust")
    for d, x in (("west", 8), ("east", 21)):
        b = a.box((x, 26, 20), (x + 1, 36, 30), None, solid=False, **{d: Paint(lambda f: (end(f), hoop(f)) and None)})
        b.facet = "lrtb"
    # exhaust: a burnt silencer, a stack above the elbow's shoulder, a rain flap
    bare(a.box((4, 22, 21), (9, 33, 26), fill("char", -.2) + smudge(2.5, 2, 5, 5, -1.2, "rust") + shade(0, 1, 9, 1, .9) + shade(0, -2, 9, 1, .7), up=fill("rust", .2)), "up", *SIDES4)
    bare(a.box((5, 33, 22), (8, 45, 25), fill("rust", .1) + smudge(1.5, 0, 6, 8, -2.6)), *SIDES4)
    bare(a.box((5, 44, 22), (9, 45, 25), fill("char", .3), rot=("z", 24, (5, 45, 23))), "up", "down", "south")
    # winch: laps of rope between the lugs
    bare(a.box((12, 29, 13), (20, 34, 19), fill("steel", -.5) + slots((.5, -1.2), "v")), "up", "north", "south")

    foot, elbow, wrist = (24, 16), (42, -6), (23, -16)
    for x in (12, 18):                                           # boom: two channels with daylight between
        b = strut(a, "x", (x, x + 2), foot, (45, -9), o(.1) + shade(3, 6, 1, 20, -1.1) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), 7)
        bare(b, "up", *SIDES4)
    bare(strut(a, "x", (14, 18), wrist, elbow, o(0) + bolts(x=1, pitch=4) + shade(0, 0, 9, 7, -1.4), 5), *SIDES4)
    wheel(a, 15, 17, elbow, 7, ("steel", .4), disc(("steel", .3), ("iron", .2), ("steel", 1)))
    for b in a.boxes[-9:]:                                       # its lower half is buried in the boom
        b.paint.pop("down", None)
        if b.rot and b.rot[1] == 0:
            b.paint.pop("south", None)
    rope = fill("steel", .2) + slots((.6, -.8))
    for p, q, out in (((34, 16), (49, -6), "south"), ((43, -13), (24, -18), "south")):
        bare(strut(a, "x", (15, 17), p, q, rope, 1), "east", "west", out)
    # the family's grab
    bare(a.box((12, 19, -19), (20, 23, -13), iron(.2) + bolts(y=1, pitch=3), up=iron(.5)), "up", "down", "east", "west", "north", "south")
    jaw = fill("steel", -.8) + shade(0, -1, 8, 2, 1.4) + shade(3, 0, 2, 6, -1)
    a.box((12, 12, -22), (20, 21, -19), jaw), a.box((12, 12, -13), (20, 21, -10), jaw)

    w = m.part("flywheel", parent="arm", anim=anim("spin", (25, 19, 22), (1, 0, 0), "work", scale=360))
    wheel(w, 24, 26, (19, 22), 7, ("steel", -1), disc(("steel", -.5), ("iron", 1.3), ("steel", .8), spokes=4))
    w.boxes[-1].paint.pop("west")
    return m


# ==== long-handed-inserter ==== from fp-long-handed-inserter/longreach.py
# Long-handed inserter: the approved inserter's crane with a lattice jib let
# into its boom, hung on stays from a mast and balanced by a deeper stack of
# weights. Outriggers, post, slew ring, stick, grab, pivot and driver are the
# inserter's own; the grab hangs one tile further out. Local axes on the jib:
# y runs out along it, +z is its top.

NAME = "long-handed-inserter"
FOOT, ELBOW, WRIST = (24, 16), (54, -32), (23, -48)  # (y, z) of the three pins


def lacing(d=0, bays=3, chord=2):
    """One side of a lattice: two chords and a zigzag, the rest cut away."""
    def fn(f):
        q, p = f.w - 2 * chord, f.h / bays / 2
        for j in range(f.h):
            for i in range(f.w):
                if i < chord or i >= f.w - chord:
                    f.set(i, j, T("orange", d + (.6 if i in (0, f.w - 1) else -.5)))
                else:
                    k = (j + .5) % (2 * p)
                    at = (k if k < p else 2 * p - k) / p * (q - 1) + .5
                    f.set(i, j, T("orange", d) if abs(i - chord + .5 - at) < .9 else None)
    return Paint(fn)


def long_handed_inserter():
    m = handler(NAME)                               # its base, attach part and swing, untouched
    m.attach["hand"]["pos"] = [16, 14, -48]
    a = next(p for p in m.parts if p.name == "arm")
    a.boxes.clear()
    o = lambda d=0: fill("orange", d)               # noqa: E731

    vcyl(a, (16, 16), 11, 9, 12, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", .1) + bolts(y=2, pitch=4), n=8, rim=False)
    w = fill("iron", .4)                            # three cast slabs on a tie bolt, deeper and taller than the inserter's one block
    slabs = w + Paint(lambda f: [add(f, i, j + k, d) for j in (5, 11) for k, d in ((0, -1.5), (1, .7)) for i in range(f.w)] and None) + bolts(y=2, pitch=6)
    a.box((5, 12, 21), (27, 29, 32), slabs, south=slabs + bars(1, 4, 2, 3, 7) + text("14", 13, 6), up=w + bolts(y=8, pitch=6) + bars(1, 4, 2, 3, 5))
    ck = o(.1) + riveted(4) + pin((5.5, 5, 3.4))
    for x in (9, 20):
        a.box((x, 12, 10), (x + 3, 28, 21), ck, up=o(.3))
    a.box((12, 12, 11), (20, 17, 20), fill("iron", -.6), only=("up", "north"))

    dy, dz = ELBOW[0] - FOOT[0], ELBOW[1] - FOOT[1]
    L, ang = round(math.hypot(dy, dz)), math.degrees(math.atan2(dz, dy))
    y, z = FOOT
    skin = o(.15) + Paint(lambda f: [add(f, i, j, 1.2) for i in (1, f.w - 2) for j in range(3, f.h, 5)] and None)
    r, h = y + 13, y + L - 11                       # root box, lattice, head box
    with a.rotated("x", ang, (16, y, z)):
        bare(a.box((13, y, z - 3), (19, r, z + 4), skin), *SIDES4)
        bare(a.box((13, h, z - 3), (19, y + L, z + 4), skin + bands(1, 3)), *SIDES4)
        a.box((11, r, z - 5), (21, r + 2, z + 6), fill("iron", .5) + bolts(y=0, pitch=4, start=1))
        a.box((9, h - 2, z - 5), (23, h, z + 6), fill("iron", .5) + bolts(y=0, pitch=4, start=1))      # the stays pin to its ears
        bare(a.box((12, r + 2, z - 4), (20, h - 2, z + 5), lacing(.2), solid=False), *SIDES4)

    top = (50, 25)                                  # mast head: (y, z)
    for x in (9, 21):
        bare(strut(a, "x", (x, x + 2), (26, 18), top, o(.1), 3), *SIDES4)
    a.box((8, 48, 23), (24, 52, 27), fill("iron", .4) + bolts(y=1, pitch=3))
    rope = fill("steel", .4)
    q = h - 1 - y                                   # the ears, turned with the jib
    c, d = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    ear = (y + q * c - 4 * d, z + q * d + 4 * c)
    for x in (10, 21):
        bare(strut(a, "x", (x, x + 1), top, ear, rope, 1), *SIDES4)
    bare(strut(a, "x", (14, 18), (28, 30), top, fill("steel", -.3) + shade(1, 0, 2, 40, -1.2), 2), *SIDES4).solid = False      # back-stay

    bare(strut(a, "x", (14, 18), WRIST, (57, -30), o(0) + bolts(x=1, pitch=5), 5), *SIDES4)
    a.box((11, 50, -36), (21, 58, -28), fill("iron", .5) + pin((4, 4, 3), "steel", -.2), solid=False, rot=("x", 40, (16, 54, -32)))
    ram(a, 14, 18, (49, -16), (60, -30), .6, 3)
    for b in a.boxes[-2:]:                          # its underside lies on the jib
        b.paint.pop("north")
    a.box((12, 19, -52), (20, 23, -44), fill("iron", .2) + bolts(y=1, pitch=3), up=fill("iron", .5))
    jaw = fill("steel", -.6) + shade(0, -1, 8, 2, 1.4) + shade(3, 0, 2, 6, -1)
    a.box((12, 12, -54), (20, 21, -51), jaw), a.box((12, 12, -45), (20, 21, -42), jaw)
    return m


# ==== bulk-inserter, stack-inserter ==== from fp-bulk-inserters/loaders.py
# The two late inserters: Field Plant's loader crane (bw-field/handlers.py) with
# a wider hand. Same four outriggers, slewing post, raised elbow, parts, pivot and
# hand point as the approved pair, so the mod drives all four alike.
# bulk-inserter: a clamshell grab loader, twin booms and a two-shell bucket.
# stack-inserter: a palletising arm, levelling rods and a flat vacuum platen.


def bare_bulk(b, *keep):
    b.paint = {k: v for k, v in b.paint.items() if k in keep}
    return b


def bands_bulk(n, end, pitch=5, w=3):
    return Paint(lambda f: [f.rect(0, end + pitch * k, f.w, w, T("stencil", .2)) for k in range(n)] and None)


def pin_bulk(x, y, r, m="steel", k=.2):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - x, j + .5 - y)
                if q < r:
                    f.set(i, j, T(m, k + (1 if q < 1.2 else -.9 if q > r - 1 else 0)))
    return Paint(fn)


def ram_bulk(p, x0, x1, a, b, k=.55, t=4):
    c = tuple(u + (v - u) * k for u, v in zip(a, b))
    bare_bulk(strut(p, "x", (x0, x1), a, c, fill("graphite", .8) + bolts(y=1, pitch=2, start=1, d=.8), t), *SIDES4)
    bare_bulk(strut(p, "x", (x0 + 1, x1 - 1), c, b, fill("stainless", 1), t - 2), *SIDES4)


def frame(name):
    """Everything below the boom's foot: the family's stance."""
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b, g = m.part("base"), "graphite"
    for a in (45, -45):
        bare_bulk(b.box((13, 1, -2), (19, 5, 34), fill(g, 1) + shade(0, 1, 40, 2, -.8), solid=False, rot=("y", a, (16, 1, 16)),
                   up=fill(g, 1.4) + hazard(0, 0, 6, 5, 2) + hazard(0, -1, 6, 5, 2)), "up", *SIDES4)
    for x in (4, 28):
        for z in (4, 28):
            bare_bulk(b.box((x - 4, 0, z - 4), (x + 4, 2, z + 4), fill(g, 1), up=fill(g, 1.5) + box(2, 2, 4, 4, "stainless", 0)), "up", *SIDES4)
    vcyl(b, (16, 16), 8, 2, 9, fill(g, 1.2) + bolts(y=2, pitch=3), n=8)
    a = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    vcyl(a, (16, 16), 11, 9, 13, fill("orange", 0) + box(0, -1, 200, 1, "stainless", .3), fill("orange", .2) + bolts(y=2, pitch=5), n=8, rim=False)
    return m, a


def cheeks(a, xs):
    ck = fill("orange", .1) + shade(3, 4, 3, 8, -1) + pin_bulk(5.5, 5, 3.4, "stainless", 0)
    for x in xs:
        bare_bulk(a.box((x, 13, 10), (x + 3, 29, 21), ck, up=fill("orange", .3)), "up", *SIDES4)


def bulk():
    m, a = frame("bulk-inserter")
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    pk = fill("graphite", 1.2)
    a.box((5, 13, 20), (27, 28, 30), pk,
          south=pk + louvre(2, 3, 12, 8) + light(17, 3, 3, 2, "go", 0) + plate(16, 8, 4, 2) + box(0, -1, 22, 2, "stainless", 0),
          up=pk + bars(3, 4, 2, 3, 5), east=pk + louvre(2, 3, 6, 8) + box(0, -1, 22, 2, "stainless", 0), west=pk + louvre(2, 3, 6, 8) + box(0, -1, 22, 2, "stainless", 0))
    cheeks(a, (6, 23))
    foot, elbow = (25, 16), (43, -6)
    boom = o(.15) + shade(2, 0, 1, 40, -1) + shade(5, 0, 1, 40, .5) + bands_bulk(3, 5, 4, 2)
    for x in (9, 19):                                            # twin booms, the ram between them
        bare_bulk(strut(a, "x", (x, x + 4), foot, elbow, boom, 7), *SIDES4)
    ram_bulk(a, 14, 18, (16, 10), (37, -1), .5, 4)
    kn, eye = fill("graphite", 1.4), fill("graphite", 1.4) + pin_bulk(4, 4, 3, "stainless", 0)
    a.box((8, 39, -10), (24, 47, -2), kn, east=eye, west=eye, solid=False, rot=("x", 40, (16, 43, -6)))
    st = fill("stainless", -.4) + shade(3, 0, 2, 40, -.8)
    bare_bulk(strut(a, "x", (12, 20), (27, -16), (45, -5), st, 6), *SIDES4)
    # the hand: a clamshell as wide as the belt between its rails, lips just
    # apart and just above the belt
    hinge = o(.1) + pin_bulk(3, 2.5, 2.2, "stainless", 0)
    a.box((4, 25, -19), (28, 30, -13), o(.1), up=o(.1) + bolts(y=2, pitch=4), east=hinge, west=hinge)

    def cheek(f):
        for j in range(f.h):
            y = 23 - j - .5                                      # above the lips, plus 9
            hi = 11 if y > 18 else 3 + 8 * (y - 9) / 9
            lo = 0 if y > 19 else (19 - y) * .13
            for i in range(f.w):
                q = abs(i + .5 - 11)
                if lo <= q <= hi:
                    f.set(i, j, T("orange", .3 - .9 * (j == 2)) if j < 3 else T("steel", .9 if hi - q < 1.5 else -2.2 if q - lo < 1 and y < 20 else -.2))
    c = Paint(cheek)
    for x in (4, 27):
        a.box((x, 11, -27), (x + 1, 25, -5), None, east=c, west=c, solid=False)
    up = fill("steel", 0) + shade(0, 0, 40, 1, .8) + Paint(lambda f: [add(f, i, j, -1.1) for i in (5, 11, 17) for j in range(f.h)] and None)
    lip = fill("steel", 1.3) + Paint(lambda f: [f.rect(i, 0, 2, 3, T("stainless", 1)) for i in range(2, f.w, 5)] and None)
    dark = fill("steel", -1.6)
    for s in (-1, 1):
        inn = "north" if s > 0 else "south"
        z = -16 + 10 * s
        a.box((5, 19, z - 1), (27, 25, z + 1), up, **{inn: dark}, only=("north", "south", "up"), solid=False)
        b = bare_bulk(strut(a, "x", (5, 27), (11, -16 + 3 * s), (20.5, -16 + 10.5 * s), Paint(lambda f: (lip(f), f.px.reverse())[0]), 2), "north", "south")
        b.paint[inn] = dark
    return m


def stack():
    m, a = frame("stack-inserter")
    o = lambda d=0: fill("orange", d)                            # noqa: E731
    pk = fill("graphite", 1.2)
    side = pk + louvre(2, 3, 6, 5) + box(0, -1, 22, 2, "stainless", 0)
    a.box((6, 13, 20), (26, 24, 30), pk, east=side, west=side,
          south=pk + bars(4, 2, 2, 2, 6, 1) + light(15, 3, 3, 2, "go", 0) + box(0, -1, 22, 2, "stainless", 0))
    hcyl(a, "x", (26, 25), 4, 5, 27, lambda i: ("stainless", -1.4 if i in (5, 16) else 0), (fill("stainless", -.6) + pin_bulk(4, 4, 2.6, "graphite", 1),) * 2, under=False)   # vacuum receiver
    cheeks(a, (9, 20))
    foot, elbow = (24, 16), (42, -6)
    boom = o(.15) + shade(2, 0, 1, 40, -1) + shade(5, 0, 1, 40, .5) + bands_bulk(4, 5, 3, 1)
    bare_bulk(strut(a, "x", (13, 19), foot, elbow, boom, 7), *SIDES4)
    ram_bulk(a, 14, 18, (16, 9), (33, 4), .5, 4)
    kn, eye = fill("graphite", 1.4), fill("graphite", 1.4) + pin_bulk(4, 4, 3, "stainless", 0)
    a.box((11, 38, -10), (21, 46, -2), kn, east=eye, west=eye, solid=False, rot=("x", 40, (16, 42, -6)))
    st = fill("stainless", -.4) + shade(2, 0, 1, 40, -.8)
    bare_bulk(strut(a, "x", (14, 18), (28, -16), (44, -5), st, 5), *SIDES4)
    rod = fill("stainless", .8)                                  # levelling rods: they keep the platen flat
    bare_bulk(strut(a, "x", (15, 17), (28, 20), (47, -3), rod, 2), *SIDES4)
    bare_bulk(strut(a, "x", (15, 17), (28, -22), (46, -10), rod, 2), *SIDES4)
    bare_bulk(strut(a, "x", (12, 13), (28, 18), (41, -3), fill("rubber", .7), 2), "west", "south", "north")      # vacuum hose
    eye = o(.1) + pin_bulk(6, 3, 2.6, "stainless", 0)
    a.box((12, 23, -24), (20, 29, -12), o(.1), east=eye, west=eye)
    # the hand: a flat platen on black foam, a squaring comb down each side
    pl = fill("stainless", -.2)
    lines = Paint(lambda f: [f.rect(x, y, w, h, T("graphite", .8)) for x, y, w, h in ((4, 3, 1, 18), (19, 3, 1, 18), (4, 11, 16, 1))] and None)
    a.box((4, 20, -28), (28, 23, -4), pl + bolts(y=1, pitch=4), up=pl + lines)
    bare_bulk(a.box((5, 17, -27), (27, 20, -5), fill("rubber", .4)), "down", *SIDES4)

    def comb(f):
        f.rect(0, 0, f.w, 5, T("orange", .1))
        for q in range(0, f.w, 5):
            f.rect(q, 5, 3, f.h - 5, T("stainless", .5))
    for x in (3, 28):
        a.box((x, 13, -25), (x + 1, 23, -7), None, east=Paint(comb), west=Paint(comb), up=o(.4), solid=False,
              north=o(.1) + box(0, -1, 1, 5, "stainless", .5), south=o(.1) + box(0, -1, 1, 5, "stainless", .5))
    return m


MODELS = {
    "inserter": lambda: handler("inserter"),
    "fast-inserter": lambda: handler("fast-inserter", True),
    "burner-inserter": burner,
    "long-handed-inserter": long_handed_inserter,
    "bulk-inserter": bulk,
    "stack-inserter": stack,
}
