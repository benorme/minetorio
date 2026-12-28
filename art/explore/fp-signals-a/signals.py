"""A present-day LED main signal, and the same post with its distant repeater
hung below the main head: the chain signal.

The track is on the west and the train runs north, so its driver sees the south
faces. Shape codes: 0 green, 1 amber, 2 red; only the parts `lamp@n` differ."""
import math
import painters
from kit import Model
from kit.paint import Paint
from painters import T, add, bolts, box, door, fill, pocket, shade, text

painters.PAINT.add("railred")                                    # it chips and weathers like the other paints
ASPECTS = ("ledgo", "ledamber", "ledred")
X = 16                                                           # the post's middle, and the heads'
FIVE = ("up", "down", "north", "east", "west")


def cut_rim(paint, k, m, d):
    """A plate with its corners taken off and a pale line round what is left."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                i, j = min(x, f.w - 1 - x), min(y, f.h - 1 - y)
                if i + j < k:
                    f.set(x, y, None)
                elif min(i, j) == 0 or i + j == k:
                    f.set(x, y, T(m, d))
    return Paint(fn)


def rim(m, d):
    return Paint(lambda f: [f.set(x, y, T(m, d)) for y in range(f.h) for x in range(f.w) if min(x, y, f.w - 1 - x, f.h - 1 - y) == 0] and None)


def matrix(a):
    """One round window of LEDs: points two apart on a lit lens, falling off to
    the rim. The board behind the bezel is dark, and a pixel wider than the
    housing, so that nobody looking in from the side sees through."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("ink", 0))
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - f.w / 2, y + .5 - 6)
                if r < 4.8:
                    f.set(x, y, (a, (5 if (x + y) % 2 else 6) if r < 2 else (4 if (x + y) % 2 else 5) if r < 3.1 else 3, 1))
    return Paint(fn)


def strip(a, d):
    """A moulded lens in a dark extrusion: open to the sky on top, a band round the sides."""
    def fn(f):
        fill("graphite", .8)(f)
        if d == "up":
            f.rect(1, 1, f.w - 2, f.h - 2, (a, 4, 1)), f.rect(2, 2, f.w - 4, f.h - 4, (a, 5, 1))
        elif d == "down":
            f.rect(1, f.h - 2, f.w - 2, 1, (a, 3, 1))
        else:
            f.rect(0, 1, f.w, f.h - 1, (a, 4, 1))
    return Paint(fn)


def post(b, z, y0, y1, paint):
    """A round tube 19 cm across, its middle at z + .5: eight flats, no core."""
    for a in (0, 45, 90, 135):
        b.box((X - 1, y0, z - 1), (X + 1, y1, z + 2), paint, only=("north", "south"), solid=False, rot=("y", a, (X, y0, z + .5))).facet = "lr"
    for q in b.boxes[-4:]:
        q.clean = True
    b.box((X - 1, y0, z - 1), (X + 1, y1, z + 2), None)


def head(b, lamps, y, z):
    """The LED unit: a backplate with a pale edge, a sealed housing in front of
    it, the window sunk behind its bezel, the strip light along the top."""
    fins = fill("char", 0) + Paint(lambda f: [add(f, i, j, (.6, -.9)[i % 2]) for j in range(4, f.h - 3) for i in range(3, f.w - 3)] and None)
    b.box((X - 8, y, z), (X + 8, y + 15, z + 1), None, solid=False, south=cut_rim(fill("graphite", -.4), 1, "cream", 1.6), north=cut_rim(fins, 1, "cream", .8)).clean = True
    hole = Paint(lambda f: [f.set(i + 2, j + 2, None) for j in range(8) for i in range(8) if min(i, 7 - i) + min(j, 7 - j) > 1] and None)
    front = fill("graphite", .9) + hole + box(2, 11, 3, 1, "stencil", -.5)
    b.box((X - 6, y + 1, z + 1), (X + 6, y + 15, z + 4), fill("graphite", .9), south=front, only=("south", "east", "west", "down"), solid=False).clean = True
    b.box((X - 6, y + 1, z + 1), (X + 6, y + 15, z + 2), None)
    for p, a in zip(lamps, ASPECTS):
        p.box((X - 7, y + 1, z + 2), (X + 7, y + 15, z + 3), None, south=matrix(a), solid=False)
        p.box((X - 7, y + 15, z - 1), (X + 7, y + 18, z + 5), None, solid=False, **{d: strip(a, d) for d in (*FIVE, "south")}).clean = True


def signal(name, tag, chain):
    m = Model(name, (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    lamps = [m.part("lamp@%d" % k, shapes=[k]) for k in range(3)]
    top = 35 if chain else 27                                    # the underside of the main head
    # a pressed steel sleeper of its own, laid along the track; longer where it carries two heads
    web = fill("char", .1) + shade(0, 0, 40, 1, .8)
    b.box((11, 0, 3), (21, 4, 31 if chain else 25), web, east=web + pocket(-15, y=1, w=8, h=2), west=web + pocket(7, y=1, w=8, h=2),
          up=fill("char", .3) + shade(1, 0, 1, 40, .5) + shade(-2, 0, 1, 40, -.6) + bolts(x=2, pitch=4, start=16) + bolts(x=-3, pitch=4, start=16))
    post(b, 13, 4, top + 9, fill("galv", -.9) + box(0, 10, 2, 4, "railred", .8))
    case = fill("char", .4) + box(0, 0, 20, 2, "railred", .6)     # its lid: red from the ground, dark from above, where only the lamps may be red
    b.box((10, 4, 3), (22, 15, 11), case, up=fill("char", .6) + rim("char", 1.2), north=case + door(1, 2, 10, 8), east=case + text(tag, 0, 5), west=case + text(tag, 1, 5))
    b.box((X - 1, 15, 11), (X, top + 8, 12), fill("rubber", 1), only=("north", "east", "west"))
    b.box((13, top + 8, 11), (19, top + 12, 15), fill("char", .6) + bolts(x=1, pitch=2, start=1), only=FIVE)
    head(b, lamps, top, 15)
    if chain:
        head(b, lamps, 13, 25)
        b.box((14, 18, 11), (18, 22, 25), fill("char", .6), only=FIVE)
    return m


def models():
    return [signal("rail-signal", "S7", False), signal("rail-chain-signal", "C7", True)]
