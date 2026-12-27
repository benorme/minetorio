"""Electric mining drill: a twin-leader auger rig. Two box leaders stand
astride a screw as wide as a man is tall; the rotary head rides between them
with its bull wheel turning on top. A stub conveyor carries the ore north."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING, T, bars, bolts, box, chequer, door, fill, hazard, hseam, light, louvre, ribs, run, shade, slots, smudge, text, vseam, wheel)
from shapes import handrail, hcyl, ladder_at, lamp, pipe, round_cap, strut, vcyl
from forms import cone, flat_ring, ore

C = (48, 48)


def flight(pitch=16, lead=2):
    """A screw flight wound round the stem: a worn bright edge over a dark hollow."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y + x * pitch * lead / f.w) % pitch
                f.set(x, y, T("steel", 2.2 if k < 2 else .8 if k < 5 else -.4 if k < 8 else -1.8 if k < 13 else -1.0))
    return Paint(fn)


def rubbed(f):
    """A flight from above: polished to its cutting edge, dirt packed at the stem."""
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
            f.set(x, y, T("steel", 2 if r > 12 else .6 if r > 9 else -.6) if r > 7 else T("dirt", -.4))


def arrow(x, y, s, m="stencil"):
    """A stencilled arrow pointing up the face: north on a roof, up on a wall."""
    def fn(f):
        for j in range(s):
            for i in range(-j, j + 1):
                if abs(i) >= j - 3:
                    f.set(x + i, y + j, T(m, .2))
    return Paint(fn)


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    ye = lambda d=.1: fill("yellow", d)                          # noqa: E731
    # skid: two runners and a tread-plate deck
    for x in (4, 78):
        b.box((x, 0, 2), (x + 14, 6, 94), fill("char", 0) + shade(0, 1, 92, 3, -1) + bolts(y=2, pitch=10, d=1.8))
    b.box((3, 6, 3), (93, 10, 93), fill("char", 0) + hseam(1), up=fill("char", .1) + chequer() + smudge(45, 45, 42, 42, -1.6, "dirt"))
    # collar: a ring of rubber curtain and a painted rim round the open hole
    cone(b, C, 27, 27, 10, 17, fill("rubber", .5) + slots((.4, 0, 0, -1), "v"), core=False)
    cone(b, C, 28, 28, 17, 22, ye(.2) + bolts(y=1, pitch=6), core=False)
    flat_ring(b, C, 28, 21, 22, up=ye(.3) + bolts(y=3, pitch=8)), cone(b, C, 21, 21, 11, 22, fill("char", -1), inside=True)
    flat_ring(b, C, 21, 0, 11, up=ore(3))
    # leaders: box columns with a greased rack on the inner face
    for x, s in ((8, 1), (74, -1)):
        lead = ye() + bolts(x=1, pitch=8, start=5) + bolts(x=-2, pitch=8, start=5) + hseam(30, 64)
        out = lead + vseam(11) + text("03", 8, 12) + run(4, 31, 26) + run(18, 65, 20, w=2)
        inner = lead + box(8, 0, 8, 110, "char", -.6) + Paint(lambda f: [f.rect(9, y, 6, 1, T("steel", .6)) for y in range(1, f.h, 3)] and None)
        b.box((x, 10, 36), (x + 14, 114, 60), lead, south=lead + run(6, 31, 30), east=inner if s > 0 else out, west=out if s > 0 else inner)
        b.box((x - 2, 10, 33), (x + 16, 15, 63), fill("char", .4) + bolts(y=1, pitch=5, d=1.6))
        strut(b, "x", (x + 4, x + 10), (10, 84), (92, 60), ye(-.1) + bolts(x=1, pitch=12), 6)             # raking stays
    # crown: two beams with daylight between, and the pull-down sheaves
    for z in (34, 56):
        be = ye() + hseam(2) + bolts(y=9, pitch=6)
        b.box((5, 112, z), (91, 124, z + 6), be, south=be + bars(2, 5, 3, 3, 6) + run(40, 4, 8), north=be + bars(2, 5, 3, 3, 6), up=ye(.3) + bolts(y=2, pitch=6))
    for x in (5, 78):
        b.box((x, 113, 40), (x + 13, 120, 56), fill("char", .2), up=fill("char", .4) + chequer())
        hcyl(b, "x", (122, 48), 5, x + 4, x + 9, lambda a: ("steel", .5 if a in (0, 4) else -1.2), (fill("steel", -.4), fill("steel", -.4)))
    lamp(b, (30, 109, 60), (66, 112, 62))
    # discharge: a stub conveyor out of the collar to the north, between painted cheeks
    b.box((35, 10, 1), (61, 14, 28), fill("char", .2), north=fill("char", .2) + bolts(y=1, pitch=4))
    b.box((36, 14, 2), (60, 17, 28), fill("rubber", .5), up=ore(1))
    for x in (30, 61):
        ck = ye(.2) + bolts(y=2, pitch=6)
        b.box((x, 6, 1), (x + 5, 24, 26), ck, north=hazard(0, 0, 5, 18, 3), up=ye(.4))
    for x, z, w, h, k in ((40, 5, 7, 3, 1), (49, 12, 8, 4, 2), (39, 18, 6, 3, 3)):                        # lumps riding out
        b.box((x, 17, z), (x + w, 17 + h, z + 6), fill("stone", k % 2 + .4), up=fill("rust" if k == 2 else "stone", 1.6))
    b.box((30, 24, 8), (66, 32, 18), ye(.2) + hseam(6), north=hazard(0, 0, 36, 8, 4), up=ye(.5) + arrow(18, 2, 7), down=fill("char", -1))      # portal
    lamp(b, (42, 22, 9), (54, 24, 12))
    # two low houses at the back corners, transformer and hydraulics, with a clear way in to the screw between them
    h = ye() + hseam(3)
    for x, k in ((6, 0), (62, 1)):
        fr = h + (louvre(4, 7, 20, 14) if k else door(7, 5, 15, 18) + box(11, 9, 5, 5, "safety", 1) + box(13, 10, 1, 3, "ink")) + run(24, 5, 14)
        b.box((x, 10, 68), (x + 28, 34, 93), h, south=fr, north=h, east=h + bars(2, 4, 6, 3, 9) + louvre(13, 7, 9, 11), west=h + bars(2, 4, 6, 3, 9) + louvre(13, 7, 9, 11))
        b.box((x - 1, 33, 67), (x + 29, 36, 94), fill("char", .3), up=ye(.3) + bolts(y=2, pitch=6) + (bars(2, 4, -5, 3, 7) if not k else NOTHING))
        b.box((x + 6, 36, 72), (x + 23, 40, 86), fill("char", .1) + slots((.5, -1.4)), up=fill("char", -.2) + slots((.6, -1.5)))
    handrail(b, (34, 10, 92), (62, 27, 93))
    ladder_at(b, (2, 10, 45), (3, 112, 52)), ladder_at(b, (93, 10, 45), (94, 112, 52))
    pipe(b, [(27, 38, 74), (27, 38, 65), (27, 78, 65)], 3, "rubber", .8)
    # head: gearbox on slides, two motors, bull wheel; the screw hangs under it
    hd = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-22, rate=1, wave="tri"))
    g = fill("char", .5) + bolts(y=2, pitch=5)
    hd.box((23, 76, 38), (73, 92, 58), g + hseam(5), up=fill("char", .5) + bolts(y=2, pitch=5), south=g + hseam(5) + box(None, 7, 14, 6, "yellow", .2))
    for x in (30, 66):
        vcyl(hd, (x, 64), 5, 74, 96, ye(.2) + hseam(5, 16), fill("char", .3), n=8, rim=False)
        hd.box((x - 5, 80, 57), (x + 5, 86, 62), fill("char", .3))
    s = m.part("screw", parent="head", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=360))
    vcyl(s, C, 5, 8, 70, fill("steel", -1) + slots((.6, 0, -.6), "v"), n=8)
    blade = round_cap(fill("steel", .2) + Paint(rubbed), 14, 16)
    for k in range(6):                                  # each turn of the screw is one tilted plate
        y = 13 + 10 * k
        s.box((34, y, 34), (62, y + 2, 62), None, up=blade, down=blade + shade(0, 0, 28, 28, -1.4), side=NOTHING, only=("up", "down"), solid=False, rot=("z", 17, (48, y, 48))).facet = "lrtb"
    vcyl(s, C, 5, 69, 76, fill("steel", .4), n=8)
    q = 17
    s.box((48 - q, 95, 48 - q), (48 + q, 98, 48 + q), None, up=wheel("steel", 4, 5, 6, .2), down=wheel("steel", 4, 5, 6, -1), solid=False)
    cone(s, C, q, q, 95, 98, fill("steel", .8) + slots((.8, -1.4), "v"), core=False)
    vcyl(s, C, 5, 92, 101, fill("steel", .2), fill("char", .6) + bars(1, 4, 0, 2, 4), n=8, rim=False)
    return m


def models():
    return [drill()]
