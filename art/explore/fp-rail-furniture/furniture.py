"""What stands beside the track: a colour-light signal, a chain signal with two
staggered searchlight heads, and a field halt with a flag arm.

The track is on the west of all three and the train runs north, so its driver
sees the south faces. Only the lamps (and the halt's arm) differ by shape code.
Signals: 0 green, 1 amber, 2 red. Halt: 0 idle, 1 a train is expected."""
import math
import painters
from kit import Model
from kit.paint import Paint, emit
from painters import (T, bolts, box, door, fill, frame, grate, h01, hseam, ladder, planks, plate, pocket, rail, recess, run, shade, smudge, text)
from shapes import crate, lug, vcyl

painters.PAINT.add("railred")                                    # it chips and weathers like the other paints

RED = lambda d=.1: fill("railred", d)                            # noqa: E731
ASPECTS = ("go", "amber", "red")
OFF = {"go": ("green", -2.2), "amber": ("yellow", -2.2), "red": ("valve", -1)}


def disc(f, cx, cy, r, t):
    for y in range(f.h):
        for x in range(f.w):
            if math.hypot(x + .5 - cx, y + .5 - cy) < r:
                f.set(x, y, t)


def lens(kind, cx, cy, r=5):
    """An unlit lens in its bezel."""
    def fn(f):
        disc(f, cx, cy, r + 1.2, T("ink", 0))
        disc(f, cx, cy, r, T(*OFF[kind]) if kind else ("glass", 1))
        f.set(int(cx) - 2, int(cy) - 3, ("glass", 4)), f.set(int(cx) - 1, int(cy) - 3, ("glass", 3))
    return Paint(fn)


def lit(kind, r=5):
    """A burning lens: a pale filament behind stepped glass, deeper at the rim."""
    def fn(f):
        for q, t in ((r, 2), (r - 1.2, 3), (r - 2, 4), (r - 3.2, 6)):
            disc(f, f.w / 2, f.h / 2, q, ("lamp" + kind, t))
    return emit(Paint(fn))


def stones(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("concrete", -1.2 + 2.2 * (h01(x // 2 + (y // 2 % 2), y // 2, 6) - .5)))


def cut(paint, k):
    """Take the corners off a plate."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if min(x, f.w - 1 - x) + min(y, f.h - 1 - y) < k:
                    f.set(x, y, None)
    return Paint(fn)


def round_plate(paint):
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) > f.w / 2 + .1:
                    f.set(x, y, None)
    return Paint(fn)


def hood(b, x, y, z, w=12, deep=6, drop=5, top=("char", .3)):
    """A sheet cowl over a lens: a lid and two cheeks."""
    c = fill("char", -.5)
    b.box((x - w // 2, y - 1, z), (x + w // 2, y, z + deep), c, up=fill(*top), only=("up", "down", "south"))
    for a, s in ((x - w // 2, "west"), (x + w // 2 - 1, "east")):
        def cheek(f, s=s):
            for j in range(f.h):
                for i in range(f.w):
                    back = i if s == "west" else f.w - 1 - i     # distance from the board
                    f.set(i, j, T("char", 0) if back < f.w - j * .8 else None)
        rev = Paint(lambda f, g=cheek: (g(f), [r.reverse() for r in f.px]) and None)
        b.box((a, y - 1 - drop, z), (a + 1, y - 1, z + deep), None, solid=False, **{s: Paint(cheek), "east" if s == "west" else "west": rev})


def base(b, tag):
    """A pressed-steel tray of ballast with fork pockets, a relay cabinet on it."""
    s = fill("char", 0) + shade(0, 0, 32, 1, .8) + shade(0, 1, 32, 1, -1)
    b.box((2, 0, 3), (30, 6, 29), s, east=s + pocket(4, 15, y=2, w=7, h=3), west=s + pocket(4, 15, y=2, w=7, h=3), up=Paint(stones) + frame("char", .6, 2))
    b.box((21, 6, 7), (29, 28, 24), RED(), up=None, east=RED() + door(2, 2, 13, 17, vent=4) + text(tag, 4, 13))
    b.box((20, 28, 6), (30, 30, 25), RED(.5), down=fill("char", -1.2))


def mast(b, x, z, top, ladder_x):
    galv = fill("galv", -.7)
    b.box((x - 5, 6, z - 5), (x + 5, 8, z + 5), fill("char", .5), up=fill("char", .6) + bolts(y=1, pitch=7, start=1) + bolts(y=-2, pitch=7, start=1))
    vcyl(b, (x, z), 3, 8, top, galv + hseam(24, 50), cap=None, n=8)
    b.box((x - 3, 6, z - 9), (x + 3, top - 4, z - 8), ladder("steel", -.6), only=("north", "south"), solid=False)


def standoff(b, x, z, *ys):
    for y in ys:
        b.box((x - 1, y, z - 8), (x + 1, y + 2, z - 3), fill("steel", -.8), only=("up", "east", "west"))


def telltale(m, c, y):
    """The aspect again on the masthead, for whoever is behind or above."""
    for k, a in enumerate(ASPECTS):
        def glass(f, a=a):
            f.rect(0, 0, f.w, f.h, ("lamp" + a, 3)), f.rect(1, 1, f.w - 2, f.h - 2, ("lamp" + a, 5))
        m.part("telltale@%d" % k, shapes=[k]).box((c[0] - 2, y, c[1] - 2), (c[0] + 2, y + 5, c[1] + 2), Paint(glass), glow=True, only=("up", "north", "south", "east", "west"))


def signal():
    m = Model("rail-signal", (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    x, z = 13, 15
    base(b, "S7")
    mast(b, x, z, 90, x)
    board = fill("graphite", -.2) + frame("cream", -.2, 1)
    front = board
    for k, cy in zip(("red", "amber", "go"), (8, 22, 36)):
        front = front + lens(k, 9, cy)
    b.box((x - 9, 44, z + 6), (x + 9, 88, z + 7), None, south=cut(front, 5), north=cut(fill("char", -.2) + hseam(14, 28), 5), solid=False)
    b.box((x - 6, 47, z + 1), (x + 6, 86, z + 6), fill("char", 0), east=fill("char", 0) + hseam(13, 26), west=fill("char", 0) + hseam(13, 26))
    for cy in (80, 66, 52):
        hood(b, x, cy + 7, z + 7)
    b.box((x - 5, 34, z + 4), (x + 5, 41, z + 5), None, solid=False, south=fill("cream", .2) + text("7", 4, 1, "ink"))
    # fitter's step behind the head, with a rail
    b.box((x - 7, 42, z - 8), (x + 7, 43, z - 3), None, up=grate(), down=grate(), north=fill("steel", -.6), solid=False)
    standoff(b, x, z, 80)
    b.box((x - 4, 90, z - 4), (x + 4, 91, z + 8), fill("char", .2), up=fill("char", .5))
    for k, (a, y) in enumerate(zip(ASPECTS, (52, 66, 80))):
        m.part("lamp@%d" % k, shapes=[k]).box((x - 5, y - 5, z + 7), (x + 5, y + 5, z + 8), None, south=lit(a), solid=False)
    telltale(m, (x, z), 91)
    return m


def chain():
    m = Model("rail-chain-signal", (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    x, z = 16, 13
    base(b, "C7")
    mast(b, x, z, 98, x)
    lamps = {k: m.part("lamp@%d" % k, shapes=[k]) for k in range(3)}
    for cx, cy in ((9, 84), (23, 60)):                           # one head either side of the mast, one below the other
        b.box((min(cx, x), cy - 2, z - 2), (max(cx, x), cy + 2, z + 2), fill("char", .4))
        b.box((cx - 5, cy - 6, z - 1), (cx + 5, cy + 6, z + 7), fill("char", 0), north=fill("char", 0) + door(1, 1, 8, 9, d=.2))
        tgt = fill("graphite", -.2) + Paint(lambda f: [f.set(i, j, T("cream", .1)) for j in range(f.h) for i in range(f.w) if math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) > f.w / 2 - 1.3] and None)
        b.box((cx - 9, cy - 9, z + 7), (cx + 9, cy + 9, z + 8), None, south=round_plate(tgt + lens(None, 9, 9)), north=round_plate(fill("char", -.3)), solid=False)
        hood(b, cx, cy + 7, z + 8, top=("cream", .1))
        for k, a in enumerate(ASPECTS):
            lamps[k].box((cx - 5, cy - 5, z + 8), (cx + 5, cy + 5, z + 9), None, south=lit(a), solid=False)
    b.box((x - 5, 36, z + 4), (x + 5, 43, z + 5), None, solid=False, south=fill("cream", .2) + text("C7", 2, 1, "ink"))
    standoff(b, x, z, 88)
    b.box((x - 4, 98, z - 4), (x + 4, 99, z + 4), fill("char", .3))
    telltale(m, (x, z), 99)
    return m


def big(s, x, y, m="cream", d=.5):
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


def halt():
    m = Model("train-stop", (2, 2), "expected", res=32, contact=0)
    b = m.part("body")
    # crib sleepers, a channel frame, a plank deck
    for z in (5, 28, 50):
        b.box((1, 0, z), (63, 5, z + 9), planks(-.3), up=planks(0))
    ch = fill("char", .1) + shade(0, 0, 64, 1, .9) + shade(0, 1, 64, 1, -1.2)
    ew = ch + pocket(16, 34, y=2, w=10, h=3, c="railred")
    b.box((2, 5, 2), (62, 12, 62), ch, east=ew, west=ew, south=ch + text("2.4T", 5, 1), down=fill("char", -1.5))
    b.box((1, 12, 1), (63, 15, 63), planks(.2), up=planks(.4, "h", 6) + box(0, 0, 3, 62, "cream", .5) + box(3, 0, 1, 62, "ink", 0) + smudge(24, 34, 16, 12, -.9), west=fill("railred", .3), east=fill("railred", .2), north=fill("railred", .1), south=fill("railred", .1))
    b.box((26, 0, 60), (42, 8, 64), planks(.4), up=planks(.8) + box(0, -1, 16, 1, "cream", .3))
    # telephone box
    glass = lambda x, w: Paint(lambda f: [f.set(x + i, 9 + j, T("railred", -.8) if i % 5 == 4 or j % 7 == 6 else ("room", 0 + (j < 7) + ((i + j) % 11 < 2))) for i in range(w) for j in range(20)] and None)    # noqa: E731
    top = emit(Paint(lambda f: f.rect(2, 1, f.w - 4, 7, ("room", 2))))
    wall = RED() + bolts(x=0, pitch=9) + box(0, -3, 18, 3, "char", 0)
    bills = Paint(lambda f: [f.set(x, y, T("ink", 0)) for y in (9, 11, 13, 15, 17, 19) for x in range(5, 12) if h01(x, y, 8) > .3] and None)    # the timetable
    kd = wall + door(2, 7, 14, 32, handle=True) + glass(4, 9) + top + text("TEL", 3, 2, "ink", 0)
    b.box((44, 15, 3), (61, 57, 20), wall, west=kd, south=wall + glass(4, 9), east=wall + glass(4, 9), up=None,
          north=wall + recess(3, 6, 11, 16) + box(4, 7, 9, 14, "cream", 0) + bills + text("T4", 5, 28))
    b.box((42, 57, 1), (63, 60, 22), RED(.4), up=fill("cream", -.4) + frame("railred", .4, 2), down=fill("char", -1))
    lug(b, 52, 60, 10)
    # name board on two posts at the back: read from the train and from the plant
    for z in (25, 57):
        b.box((57, 15, z), (60, 66, z + 3), fill("char", .5))
    face = fill("graphite", 0) + frame("railred", .4, 2) + Paint(lambda f: [f.set(i, j, T("cream", 0)) for j in range(3, f.h - 3) for i in range(3, f.w - 3) if i in (3, f.w - 4) or j in (3, f.h - 4)] and None)
    b.box((56, 44, 22), (61, 64, 63), RED(.2), east=face, west=face).clean = True
    n = m.part("sample_name")                                    # only a sample: the game writes the station's name here
    n.box((55, 48, 25), (56, 60, 60), None, west=big("PIT 3", 1, 1), solid=False).raw = True
    n.box((61, 48, 25), (62, 60, 60), None, east=big("PIT 3", 1, 1), solid=False).raw = True
    # back rail, bench, a crate waiting
    b.box((61, 15, 22), (62, 32, 62), rail("cream", -.2, 13), only=("east", "west"), solid=False)
    b.box((46, 22, 27), (55, 24, 48), planks(.6)), b.box((48, 15, 29), (53, 22, 32), fill("char", 0)), b.box((48, 15, 43), (53, 22, 46), fill("char", 0))
    crate(b, 20, 14, 42, 15, 12, 13, text("T4", 4, 4)), crate(b, 23, 25, 45, 9, 7, 8)
    # mast at the front corner: flag arm and lantern
    vcyl(b, (9, 9), 3, 15, 92, fill("galv", -.6) + hseam(26, 52), n=8)
    b.box((4, 15, 4), (14, 17, 14), fill("char", .5))
    b.box((8, 17, 3), (14, 88, 4), ladder("steel", -.6), only=("north", "south"), solid=False)
    b.box((5, 76, 12), (13, 84, 14), fill("char", .3))           # pivot bracket
    b.box((3, 92, 3), (15, 94, 15), fill("char", .3)), b.box((3, 103, 3), (15, 106, 15), RED(.5), down=fill("char", -1))
    b.box((6, 106, 6), (12, 108, 12), RED(.2))
    for c, ang in ((0, 78), (1, 0)):
        a = m.part("arm@%d" % c, shapes=[c])
        blade = RED(.5) + box(-6, 0, 4, 9, "cream", .6)
        a.box((5, 76, 14), (45, 85, 16), RED(), south=blade, north=fill("cream", 0) + box(5, 0, 4, 9, "ink", 0), rot=("z", -ang, (9, 80, 15)))
        g = m.part("lantern@%d" % c, shapes=[c])
        if c:
            g.box((5, 94, 5), (13, 103, 13), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("sodium", 1))), only=("north", "south", "east", "west"), glow=True)
        else:
            g.box((5, 94, 5), (13, 103, 13), fill("rubber", .6) + box(1, 1, 2, 4, "steel", -.6), only=("north", "south", "east", "west"))
    return m


def models():
    return [halt(), signal(), chain()]
