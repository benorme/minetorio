"""Burner inserter: an early petrol-engined loader crane, worked by rope where
the later ones are hydraulic. Same stance, pivots, reach and grab as
bw-field/handlers.py; everything above the ring slews with `arm_rot`, and the
flywheel turns with `work`."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, hazard, riveted, run, shade, slots, smudge, timber
from shapes import hcyl, round_cap, strut, vcyl

SIDES4 = ("north", "south", "east", "west")
painters.ERA["burner-inserter"] = painters.EARLY


def bare(b, *keep):
    """Drop the faces of a box nobody sees."""
    b.paint = {k: v for k, v in b.paint.items() if k in keep}
    return b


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


def models():
    return [burner()]
