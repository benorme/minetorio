"""Medium electric pole: a rolled-steel-joist pole with two crossed steel arms
(line arm over buck arm), gusseted to a base plate on one iron ballast block."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, bars, bolts, box, fill, porcelain, run, shade, text
from shapes import sheet

SIDES = ("north", "south", "east", "west")
FOOT, TOP = 11, 142                                               # where the joist starts and stops
LOW, HIGH = 118, 134                                              # undersides of the buck arm and the line arm


def splice(f):
    """Fishplate where the two lengths of joist bolt together."""
    f.rect(0, 57, 6, 13, T("galv", -.2)), f.rect(0, 57, 6, 1, T("galv", .7)), f.rect(0, 69, 6, 1, T("galv", -1.4))
    for y in (59, 62, 65, 67):
        for x in (1, 4):
            f.set(x, y, T("steel", 1.6)), f.set(x, y + 1, T("char", .2))


def flash(y):
    """Danger plate, the joist's full width."""
    def fn(f):
        f.rect(0, y, 6, 10, T("safety", .4)), f.rect(0, y + 9, 6, 1, T("safety", -1))
        for j, r in enumerate(("....#.", "...#..", "..#...", ".####.", "...#..", "..#...", ".#....")):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(i, y + 1 + j, T("ink", 0))
    return Paint(fn)


def gusset(left):
    """A plate standing on the foot, cut to an even slope of two in one."""
    def fn(f):
        for y in range(f.h):
            n = min(f.w, 1 + y // 2)
            for i in range(n):
                f.set(f.w - 1 - i if left else i, y, T("kiosk", 2.4 if i == n - 1 else 1.1))
    return Paint(fn)


def brace(b, axis, s, y):
    """A flat steel strap from the joist's side out to the arm above it."""
    r0, r1, h = (2, 11, 12) if axis == "x" else (3, 11, 12)
    L = math.hypot(r1 - r0, h)
    u, t = (s * (r1 - r0) / L, h / L), (h / L, -s * (r1 - r0) / L)
    put = (lambda a, v: (a, v, 0)) if axis == "x" else (lambda a, v: (0, v, a))
    c = put(s * (r0 + r1) / 2, y - h / 2 + .5)
    p = fill("galv", -.3)
    sheet(b, (16 + c[0], c[1], 16 + c[2]), put(*t), put(*u), 2, round(L) + 1, p, p)


def steps(f):
    """Step bolts, out to alternate sides; the lowest above a man's reach."""
    for k, y in enumerate(range(3, f.h - 1, 7)):
        for x in range(5) if k % 2 else range(f.w - 5, f.w):
            f.set(x, y, T("steel", .4))
        f.set(0 if k % 2 else f.w - 1, y - 1, T("steel", .9))


def eye(f):
    """Lifting eye: a bent bar."""
    for y in range(f.h):
        for x in range(f.w):
            if (y == 0 and 0 < x < f.w - 1) or (y and x in (0, f.w - 1)):
                f.set(x, y, T("galv", .5))


def pole():
    m = Model("medium-electric-pole", (1, 1), "none", res=32, contact=0)
    m.attach = {"wire": [16, 151, 16]}
    b = m.part("body")
    # one ballast block, with the base plate bolted on it
    iron = fill("iron", .3) + shade(0, 0, 22, 1, .8)
    mark = iron + text("1T", 8, 1, "stencil", .9)
    b.box((5, 0, 5), (27, FOOT, 27), iron, north=mark, south=mark,
          up=fill("iron", .5) + box(3, 3, 16, 16, "char", .9) + shade(3, 19, 16, 1, -1.2) + bolts(y=4, pitch=11, start=5) + bolts(y=16, pitch=11, start=5))
    for z in (6, 25):
        b.box((13, FOOT, z), (19, FOOT + 4, z + 1), None, north=Paint(eye), south=Paint(eye), solid=False)
    for s in (0, 1):                                              # s = 1: east and south of the joist
        x, z = (19, 20) if s else (6, 7)
        b.box((x, FOOT, 15), (x + 7, FOOT + 14, 16), None, south=gusset(not s), north=gusset(s), solid=False)
        b.box((15, FOOT, z), (16, FOOT + 14, z + 5), None, west=gusset(not s), east=gusset(s), solid=False)
    # the joist: two flanges and a web
    paint = fill("kiosk", .5)
    flange = paint + Paint(splice) + flash(74) + bars(2, 1, 88, 1, 6, 2) + run(2, 70, 4)
    for z, out, inn in ((12, "north", "south"), (18, "south", "north")):
        b.box((13, FOOT, z), (19, TOP, z + 2), paint, only=SIDES, **{out: flange, inn: fill("kiosk", -.6)})
    b.box((15, FOOT, 14), (17, TOP, 18), fill("kiosk", -.9), only=("east", "west"))
    b.box((10, 46, 15), (22, 116, 16), None, north=Paint(steps), south=Paint(steps), solid=False)
    # arms, each braced both ways
    arm, up = fill("galv", .2) + shade(0, 1, 28, 2, -.8), fill("galv", .7)
    b.box((2, HIGH, 14), (30, HIGH + 4, 18), arm, up=up)
    b.box((14, LOW, 2), (18, LOW + 4, 30), arm, up=up)
    for s in (-1, 1):
        brace(b, "x", s, HIGH), brace(b, "z", s, LOW)
    # insulators: four pins and the head
    cap = fill("copper", 0)
    for x, y, z in ((2, HIGH + 4, 14), (26, HIGH + 4, 14), (14, LOW + 4, 2), (14, LOW + 4, 26)):
        b.box((x, y, z), (x + 4, y + 9, z + 4), porcelain(), up=cap, only=("up", *SIDES))
    b.box((12, TOP, 11), (20, TOP + 2, 21), fill("char", .6), up=fill("char", .9))
    b.box((14, TOP + 2, 14), (18, TOP + 12, 18), porcelain(), up=cap, only=("up", *SIDES))
    return m


def models():
    return [pole()]
