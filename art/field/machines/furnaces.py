"""Furnaces: a fire you can look down on, fed from any side. Brick, plate, coil; and the
foundry, which pours."""
import math
from kit import anim, Model
from kit.model import _share
from kit.paint import Paint
from painters import (
    add, bars, bolts, box, chequer, door, fill, frame, h01, hazard, hseam, light, louvre, noise, planks, plate, pocket, recess, run, shade, slots,
    smudge, T, text, vseam)
from shapes import annulus, bar, boom, cone, handrail, hcyl, ladder_at, lamp, lug, round_cap, skid, vcyl


# ==== stone-furnace ==== from fp-stone-furnace-b/stonefurnace.py
# Stone furnace B: a corbelled brick stack. Every course of firebrick is a real
# one-texel stair, set in a little from the course below; an arched fire mouth low
# on each side, a soldier course round the open throat.

C, FOOT = 32, 7                                                  # centre, top of the hearth plate
SIDES = ("south", "north", "east", "west")
# half-width of each three-texel course, foot to throat: in by one, with a plumb course now and then
COURSES = [27, 26, 25, 25, 24, 23, 22, 22, 21, 20, 20, 19, 18, 18, 17, 16, 16, 15, 14, 14, 13, 13]
LOW = 6                                                          # courses the mouths cut through
TOP = FOOT + 3 * len(COURSES)


def clay(i, j, seed, hot=.3):
    """One brick's own colour: red-brown, or burnt buff near the heat."""
    q = h01(i, j, seed)
    m = "firebrick" if h01(i, j, seed + 1) < hot else "brick"
    return m, (q - .5) * 1.2 + (.8 if m == "brick" else .15) - (1.1 if h01(i, j, seed + 2) > .93 else 0)


def course(y0, h):
    """A face of coursed brick: six-texel stretchers, broken bond, counted from the middle."""
    def fn(f):
        for y in range(f.h):
            Y = y0 + h - 1 - y
            row = (Y - FOOT) // 3
            for x in range(f.w):
                u = x - f.w // 2 + 600 + (3 if row % 2 else 0)
                m, d = clay(u // 6, row, 5, .28 + .35 * max(0, (Y - 48) / 25))
                a = abs(x + .5 - f.w / 2)
                if (Y - FOOT) % 3 == 0:
                    d -= 1.2                                     # bed joint, in the shade of the brick above
                elif u % 6 == 0:
                    d = -1.7
                n = noise(x + 90, Y, 5, 7)
                d -= max(0, 1 - a / 9) * max(0, 1 - (Y - 25) / 26) * (1.2 + 1.8 * n) if Y >= 25 else 0      # soot over the arch
                d -= max(0, (Y - TOP + 15) / 15) * (.7 + 1.8 * n)                                          # and under the throat
                f.set(x, y, T(m, d))
    return Paint(fn)


def ledge(y):
    """The upper side of a course: arrises, with a header joint now and then."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                m, d = clay((i if j in (0, f.h - 1) else j) // 6, y, 5)
                f.set(i, j, T(m, d * .6 - .2 - max(0, (y - TOP + 15) / 15) * 1.2))
    return Paint(fn)


def arch(f):
    """The mouth's face, 22 wide and 20 high: seven voussoirs on brick jambs, the key buff and proud."""
    spring = 16 - FOOT
    for y in range(f.h):
        Y = f.h - 1 - y + .5
        for x in range(f.w):
            u = x + .5 - f.w / 2
            if Y < spring:
                r = int(Y) // 3
                m, d = clay(r, u > 0, 31, .75)
                d -= 1.4 if int(Y) % 3 == 0 else 0
            else:
                a = math.atan2(Y - spring, u) / math.pi * 7
                i = min(6, int(a))
                r = math.hypot(u, Y - spring)
                e = min(a - i, i + 1 - a) * math.pi / 7 * r
                m, d = 'firebrick', (.9, .1, .7, 0, .5, .2, .8)[i]
                if i == 3:
                    m, d = "firebrick", 1.7
                if e < .6 and i:
                    d = -2.2
                elif r > 11 and i != 3:
                    d -= 1.8
            hole = max(0, abs(u) - 6) if Y < spring else max(0, math.hypot(u, Y - spring) - 6)
            d -= max(0, 1 - hole / 3.2) * (.5 + .9 * noise(x, y, 3, 9))
            f.set(x, y, T(m, d))


def reveal(out):
    """The lining of a mouth: glowing at the back, sooted at the front. `out` is the side the daylight comes from."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = {"r": x, "l": f.w - 1 - x, "b": y, "t": f.h - 1 - y}[out]
                n = h01(x, y, 6)
                f.set(x, y, ("fire", 1 if q > 4 else 0, 1) if q + n > 3.2 else T("firebrick", -1.4 + .6 * n))
    return Paint(fn)


def blaze(f):
    """Fire in the mouth: a white bed, licking up into red."""
    for y in range(f.h):
        for x in range(f.w):
            k = 4.6 * (y + 1) / f.h + 2.2 * (noise(x * 1.7, y * .7, 4, 3) - .5) - .35 * max(0, abs(x + .5 - f.w / 2) - 4)
            f.set(x, y, ("fire", max(0, min(4, int(k + .3))), 1))


def bed(f):
    """Burden seen down the throat: bright between dark lumps."""
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)) / (f.w / 2)
            k = 3.9 - 1.5 * r * r + 3 * (noise(x, y, 3, 8) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def soldiers(f):
    """Bricks on end round the throat: three wide, tight joints."""
    for y in range(f.h):
        for x in range(f.w):
            u = x - f.w // 2 + 301
            m, d = clay(u // 3, 9, 41, .8)
            f.set(x, y, T(m, d * .7 + (-1.5 if u % 3 == 0 else .2) - (.9 if y == f.h - 1 else 0)))


def crown(f):
    """Their tops, laid square to each side; soot thickest at the inner edge."""
    for y in range(f.h):
        for x in range(f.w):
            a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
            along = y if abs(a) > abs(b) else x
            u = along - f.w // 2 + 301
            m, d = clay(u // 3, 9, 41, .8)
            q = f.w / 2 - max(abs(a), abs(b))
            f.set(x, y, T(m, d * .6 + (-1.5 if u % 3 == 0 else .2) - .55 * max(0, q - 1)))


def throat(f):
    for y in range(f.h):
        for x in range(f.w):
            n = h01(x // 2, 1, 2)
            f.set(x, y, ("fire", 2 if y > 5 + n else 1 if y > 3 else 0, 1) if y + n > 2 else T("firebrick", -2))


def turn(s, x0, x1, y0, y1, r0, r1):
    """A box given across (x from the middle), up, and out from the centre, on side s."""
    if s == "south":
        return (C + x0, y0, C + r0), (C + x1, y1, C + r1)
    if s == "north":
        return (C - x1, y0, C - r1), (C - x0, y1, C - r0)
    if s == "east":
        return (C + r0, y0, C - x1), (C + r1, y1, C - x0)
    return (C - r1, y0, C + x0), (C - r0, y1, C + x1)
RIGHT = {"south": "east", "north": "west", "east": "north", "west": "south"}
LEFT = {v: k for k, v in RIGHT.items()}


def mouth(b, s):
    """Porch, stepped arch, hearth lip. Everything is real depth: the fire is six texels in."""
    front, back = 29, 23
    R, L = RIGHT[s], LEFT[s]
    whole = turn(s, -11, 11, FOOT, 27, back, front)

    def piece(x0, x1, y0, y1, faces):
        lo, hi = turn(s, x0, x1, y0, y1, 12 if y0 >= 22 else back, front)
        up = Paint(lambda f: [f.set(i, j, T("firebrick", .1 - 1.4 * (h01(i // 3, j // 3, y0) > .7))) for j in range(f.h) for i in range(f.w)] and None)
        look = {s: _share(Paint(arch), *whole, lo, hi, s)}
        for d in faces:
            look[d] = up if d == "up" else reveal({"south": "b", "north": "t", "east": "r", "west": "l"}[s]) if d == "down" else (
                course(y0, y1 - y0) if (x0 >= 0) == (d == R) or x0 < 0 < x1 else reveal("l" if d == L else "r"))
        b.box(lo, hi, fill("brick", -.5), only=(s, *faces), **look)
    piece(-11, -6, FOOT, 18, (L, R))
    piece(6, 11, FOOT, 18, (L, R))
    piece(-11, -5, 18, 20, (L, R, "up", "down"))
    piece(5, 11, 18, 20, (L, R, "up", "down"))
    piece(-10, -3, 20, 22, (L, R, "up", "down"))
    piece(3, 10, 20, 22, (L, R, "up", "down"))
    piece(-8, 8, 22, 25, (L, R, "up", "down"))
    piece(-5, 5, 25, 27, (L, R, "up"))
    lo, hi = turn(s, -6, 6, FOOT, 22, back - 1, back)
    b.box(lo, hi, Paint(blaze), only=(s,))
    lo, hi = turn(s, -6, 6, FOOT, FOOT + 1, back, front)
    b.box(lo, hi, None, up=Paint(lambda f: [f.set(i, j, ("fire", max(0, min(4, int(5.5 * noise(i, j, 2, 3)))), 1) if noise(i, j, 2, 4) > .42 else T("oil", 1)) for j in range(f.h) for i in range(f.w)] and None))
    lo, hi = turn(s, -9, 9, FOOT - 1, FOOT + 1, front, front + 2)
    b.box(lo, hi, fill("steel", -1.3), up=fill("steel", -.4) + smudge(9, 1, 7, 5, -1.2) if s in ("south", "north") else fill("steel", -.4) + smudge(1, 9, 5, 7, -1.2))


def stone_furnace():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    # carried on two sleepers and a bolted hearth plate
    end = fill("crate", -.6) + frame("crate", -1.6, 1)
    for x in (3, 49):
        b.box((x, 0, 1), (x + 12, 4, 63), planks(-1), north=end, south=end, up=planks(-.4, "v", 6))

    def ash(f):
        fill("iron", .1)(f)
        for y in range(f.h):
            for x in range(f.w):
                r = min(math.hypot(x - C + 2, y - q) for q in (4, 56)), min(math.hypot(x - q, y - C + 2) for q in (4, 56))
                if min(r) + 10 * noise(x, y, 4, 5) < 24:
                    f.set(x, y, T("concrete", -.5 + 1.4 * h01(x, y, 8)))
    b.box((2, 4, 2), (62, FOOT, 62), fill("char", .5) + bolts(y=1, pitch=7), up=Paint(ash) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8))
    b.box((12, FOOT, 12), (52, FOOT + 3 * LOW, 52), None)        # the unseen heart of it
    k = 0
    while k < len(COURSES):
        n = 1
        while k + n < len(COURSES) and COURSES[k + n] == COURSES[k] and k + n != LOW:
            n += 1
        h, y0, y1 = COURSES[k], FOOT + 3 * k, FOOT + 3 * (k + n)
        lo, hi = (C - h, y0, C - h), (C + h, y1, C + h)
        face, top = course(y0, y1 - y0), ledge(y1)
        if k < LOW:
            for sx in (0, 1):
                for sz in (0, 1):
                    l = (C + 6 if sx else C - h, y0, C + 6 if sz else C - h)
                    u = (C + h if sx else C - 6, y1, C + h if sz else C - 6)
                    a, c = "east" if sx else "west", "south" if sz else "north"
                    b.box(l, u, None, **{a: _share(face, lo, hi, l, u, a), c: _share(face, lo, hi, l, u, c)}, up=_share(top, lo, hi, l, u, "up"))
        else:
            b.box(lo, hi, face, up=top, down=None)
        k += n
    for s in SIDES:
        mouth(b, s)
    # throat: a soldier course round an open eye
    r, i, y0, y1 = 12, 7, TOP, TOP + 6
    lo, hi = (C - r, y0, C - r), (C + r, y1, C + r)
    for l, u, inner in (((C - r, y0, C + i), (C + r, y1, C + r), "north"), ((C - r, y0, C - r), (C + r, y1, C - i), "south"),
                              ((C + i, y0, C - i), (C + r, y1, C + i), "west"), ((C - r, y0, C - i), (C - i, y1, C + i), "east")):
        look = {d: _share(Paint(soldiers), lo, hi, l, u, d) for d in SIDES}
        look[inner] = Paint(throat)
        b.box(l, u, None, **look, up=_share(Paint(crown), lo, hi, l, u, "up"))
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box(
        (C - i, TOP, C - i), (C + i, TOP + 1, C + i), None, up=Paint(bed), solid=False)
    # clinker raked out on the plate
    for x, z, w, h, d in ((46, 59, 4, 2, 3), (59, 14, 3, 2, 3), (2, 45, 3, 2, 4), (15, 2, 4, 2, 3)):
        b.box((x, FOOT, z), (x + w, FOOT + h, z + d), fill("oil", 1.4), up=fill("stone", -1.3))
    return m


# ==== steel-furnace ==== from fp-steel-furnace-d/cabinet.py
# Steel furnace, variation D: the upright box. A cabinet stove at plant size:
# a plain vertical casing of blacked plate stiffened with flat bars, a glazed
# fire door on every side, a flat top with the throat glowing in its red collar.

R = 24                                         # half width of the casing
Y0, YB, Y1 = 7, 43, 74                         # skid top, red joint, underside of the top plate
SIDE = ("south", "east", "north", "west")


def turned(k, x, y, d):
    """A place on side k (south, east, north, west): x across as seen from
    outside, 32 in the middle; d out from the centre."""
    return ((x, y, 32 + d), (32 + d, y, 64 - x), (64 - x, y, 32 - d), (32 - d, y, x))[k]


def put(p, k, lo, hi, paint, front=None, up=None, flank=None, **kw):
    a, b = turned(k, *lo), turned(k, *hi)
    f = {SIDE[k]: front or paint, SIDE[(k + 1) % 4]: flank or paint, SIDE[(k + 3) % 4]: flank or paint}
    return p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, up=up or paint, **f, **kw)


def each(fn):
    return Paint(lambda f: [fn(f, x, y) for y in range(f.h) for x in range(f.w)] and None)


def sheen(m="blacked", d=.4, seed=5):
    """Rolled plate: long soft vertical bands, no grain."""
    return each(lambda f, x, y: f.set(x, y, T(m, d + 2 * (noise(x, y * .1, 5, seed) - .5))))


def tempered(f):
    """The hood plate, coloured by its own heat from the bottom up: black, a
    line of straw, purple, then blue, and grey under the top."""
    for y in range(f.h):
        for x in range(f.w):
            t = 1 - y / f.h + .16 * (noise(x, y, 9, 4) - .5) + .04 * (h01(x, y, 6) - .5)
            m, d = ("blacked", 1.2) if t > .86 else ("blued", 1.0) if t > .66 else ("blued", .5) if t > .46 else \
                   ("purpled", .4) if t > .36 else ("strawed", -.4) if t > .28 else ("blacked", .5)
            f.set(x, y, T(m, d + 2 * (noise(x, y * .1, 5, 11) - .5)))


def flames(f):
    """Fire behind a mica pane: a white bed with dark coal on it, tongues above,
    soot in the upper corners, and the grille cast into the door."""
    for y in range(f.h):
        for x in range(f.w):
            tongue = noise(x, y * .35, 3, 15)
            v = y / (f.h - 1)
            k = .4 + 3.6 * v + 2.4 * (tongue - .5)
            if v > .72 and h01(x // 3, y // 2, 8) > .68:
                k -= 2
            if min(x, f.w - 1 - x) + y < 3:
                k = 0
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
    for x in (5, 11, 16):
        f.rect(x, 0, 1, f.h, T("char", -1))
    f.rect(0, 0, f.w, 1, T("char", -2))


def draught(f):
    """A stove's spin draught: a turned disc with four air slots."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            q = math.hypot(dx, dy)
            slot = 2 < q < c - 1.2 and min(abs(dx), abs(dy)) < 1
            f.set(x, y, None if q > c + .1 else T("ink", 0) if slot else T("steel", 1.4 if q < 1.5 else .7 if q > c - 1 and dy < 0 else -.4))


def coals(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c)) / c
            f.set(x, y, ("fire", max(0, min(4, int(4.2 - 1.9 * r + 2.6 * (noise(x, y, 4, 8) - .5)))), 1))


def square(b, r, y0, y1, paint, up=None, **kw):
    b.box((32 - r, y0, 32 - r), (32 + r, y1, 32 + r), paint, up=up or paint, **kw)


def steel_furnace():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    ox = lambda d=.2: fill("oxide", d)                           # noqa: E731
    under = fill("char", -1.2)
    mark = pocket(7, -18, w=11, c="oxide")
    skid(b, (2, 2), (62, 62), 0, Y0, "char", up=fill("char", .2) + chequer(), ns=mark, ew=mark)
    # the casing: one box, black below the red joint and tempered above it
    square(b, R, Y0, YB, sheen())
    square(b, R, YB, Y1, Paint(tempered) + bars(2, 20, 18, 3, 7, 2))
    square(b, R + 1, YB, YB + 4, ox(0) + bolts(y=1, pitch=5, start=3), ox(.1), down=under)
    # an angle iron closing each corner: nothing stands past it, so the edges are clean
    for x in (7, 52):
        for z in (7, 52):
            for y0, y1 in ((Y0, YB), (YB + 4, Y1)):
                b.box((x, y0, z), (x + 5, y1, z + 5), sheen("blacked", .9, 8) + bolts(x=2, pitch=7, start=3))
    for k in range(4):
        for y in (57, 66):                     # flat bars across the hood, corner to corner, as on any big steel duct
            put(b, k, (12, y, R), (52, y + 2, R + 2), sheen("blacked", 1.3, 9), front=sheen("blacked", 1.3, 9) + bolts(y=0, pitch=7, start=2), down=under)
        # the fire door: frame, pane, latch, hinges
        put(b, k, (19, 19, R), (45, 41, R + 2), sheen("blacked", 1, 21), front=sheen("blacked", 1, 21) + bolts(y=0, pitch=5) + bolts(x=0, pitch=5))
        put(b, k, (21, 23, R + 1), (43, 38, R + 3), None, front=Paint(flames))
        rim = fill("steel", .3)
        for lo, hi in (((20, 37, R), (44, 39, R + 5)), ((20, 21, R), (44, 23, R + 5)), ((20, 23, R), (22, 37, R + 5)), ((42, 23, R), (44, 37, R + 5))):
            put(b, k, lo, hi, rim)
        put(b, k, (44, 27, R + 3), (46, 34, R + 6), fill("steel", 1.4))
        for y in (23, 34):
            put(b, k, (18, y, R + 2), (20, y + 3, R + 5), fill("char", .8))
        # ash door below: spin draught, weight, hearth plate
        put(b, k, (14, 7, R), (50, 8, R + 6), fill("steel", -.7), up=fill("steel", -.3) + smudge(18, 2, 12, 4, -1))
        put(b, k, (15, 9, R), (49, 18, R + 1), sheen("blacked", .1, 23), front=sheen("blacked", .1, 23) + text("9T", 3, 2, d=.1) + plate(23, 3, 8))
        dr = m.part("draught-%d" % k, anim=anim("spin", turned(k, 32, 13, R + 2), (0, 0, 1) if k % 2 == 0 else (1, 0, 0), "work", scale=225))
        put(dr, k, (27, 8, R + 1), (37, 18, R + 2), None, front=Paint(draught), solid=False)
    # flat top, and the throat standing on it in its collar
    square(b, R + 3, Y1, Y1 + 4, fill("blacked", .8) + bolts(y=1, pitch=5, start=3), down=under,
           up=fill("blacked", .5) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6) + smudge(27, 27, 26, 26, -1.2))
    c0, c1 = Y1 + 4, Y1 + 15
    glow = each(lambda f, x, y: f.set(x, y, ("fire", 0 if y < 2 + 2 * h01(x // 2, 1, 3) else 1 if y < 5 else 2, 1)))
    for k in range(4):
        put(b, k, (17, c0, 12), (47, c1, 15), fill("blued", .6) + shade(0, 0, 40, 2, .5), **{SIDE[(k + 2) % 4]: glow})
    lip = Paint(lambda f: [f.rect(5, 5, f.w - 10, f.h - 10, T("steel", -.2)), f.rect(6, 6, f.w - 12, f.h - 12, None)] and None)
    b.box((14, c1 - 5, 14), (50, c1, 50), ox(.1) + bolts(y=1, pitch=5), solid=False, down=under,
          up=ox(-.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + lip)
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((20, c0 + 4, 20), (44, c0 + 5, 44), None, up=Paint(coals), solid=False)
    for x in (9, 55):
        for z in (9, 55):
            lug(b, x, Y1 + 4, z - 1, "x", "char", 1.6)
    return m


# ==== electric-furnace ==== from bw-field/furnaces.py
# Furnaces: one idea in three eras. A round pot in a square carrying frame, a
# shoulder, and an open throat that shows its fire to the sky. Four mouths, one to
# a side: anyone can load it from anywhere.
#
# Stone: a sectional cupola, dry-laid blocks inside bolted iron hoops.
# Steel: the same shaft all in plate, with a hot-blast main round its waist.
# Electric: a coreless induction furnace, coil and melt between four power towers.


def melt(f):
    """Liquid metal: bright, with thin skins of slag drawn round by the coil's stirring."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            a = math.atan2(dy, dx) + r * .09
            n = noise(a * 6 + 40, r * 1.1, 4, 5)
            k = 4 if n < .3 else 3 if n < .55 else 2 if n < .72 else 1
            f.set(x, y, ("fire", k - (1 if r > c * .8 else 0), 1))


def mouth_electric(w, h, m="iron", d=.2, grid=True):
    """A fire opening in a cast frame, arched, with bars across the fire."""
    def fn(f):
        fill(m, d)(f)
        bolts(y=1, pitch=4)(f)
        X, Y = (f.w - w) // 2, f.h - h - 1
        for j in range(h):
            for i in range(w):
                if j == 0 and i in (0, 1, w - 2, w - 1) or j == 1 and i in (0, w - 1):
                    continue
                e = min(i, w - 1 - i, j)
                k = 1 if e == 0 else 2 if e == 1 or j < h * .35 else 3
                if h01(i // 2, j // 2, 6) > .82:
                    k -= 1
                f.set(X + i, Y + j, ("fire", max(0, k + (1 if j > h * .7 and e > 2 else 0)), 1))
        if grid:
            for i in range(3, w - 2, 4):
                for j in range(h // 2, h):
                    f.set(X + i, Y + j, T("iron", -1.6))
    return Paint(fn)


def electric():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    C = (48, 48)
    ox = lambda d=.15: fill("oxide", d)                          # noqa: E731
    skid(b, (2, 2), (94, 94), 0, 8, "char", up=fill("char", .2) + chequer() + smudge(46, 46, 46, 46, -1), ns=pocket(26, -37, c="oxide"), ew=pocket(26, -37, c="oxide"), d=.2)
    # power towers: capacitor banks, bolted to the frame, a module socket in each lid
    tw = ox() + hseam(5) + vseam(11)
    for i, (x, z) in enumerate(((4, 4), (70, 4), (4, 70), (70, 70))):
        s = tw + louvre(3, 9, 7, 18) + door(12, 8, 9, 30) + bars(3, 3, 34, 2, 7, 1) + light(15, 41, 3, 1, "go", 0) + run(13, 40, 9)
        t = tw + vseam(7) + louvre(9, 9, 11, 9) + text(("E1", "E2", "E3", "E4")[i], 10, 24) + run(4, 7, 15)
        b.box((x, 8, z), (x + 22, 62, z + 22), tw, south=s, north=s, east=t, west=t)
        b.box((x - 1, 60, z - 1), (x + 23, 64, z + 23), fill("char", .5) + bolts(y=1, pitch=5), up=ox(.3) + frame("char", .6, 3) + box(6, 6, 12, 12, "graphite", -.5) + light(8, 8, 8, 3, "cold", 5) + light(8, 13, 8, 3, "cold", 5))
        lug(b, x + 11, 64, z + (1 if z > 40 else 19), "x")
    # crucible: refractory foot, copper coil, refractory lip
    vcyl(b, C, 34, 8, 16, fill("char", .4) + bolts(y=3, pitch=6), fill("char", .1))

    def coil(f):
        for y in range(f.h):
            for x in range(f.w):
                k = y % 5
                post = x % 26 < 4
                f.set(x, y, T("char", .8 if x % 26 == 0 else .2) if post else T("copper", (1.7, 1.1, .1, -1.1, -2.7)[k]))
    vcyl(b, C, 30, 16, 56, Paint(coil))
    vcyl(b, C, 34, 56, 68, fill("brick", .3) + hseam(4) + slots((0,) * 9 + (-1.2,), "v") + smudge(110, 0, 200, 5, -1.2), down=("brick", -1.6))
    annulus(b, C, 34, 25, 67, up=fill("brick", .5) + slots((0,) * 8 + (-1,)) + smudge(34, 34, 33, 33, -1.8))
    cone(b, C, 26, 26, 63, 68, None, inside=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 2, 1))))
    m.part("melt", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((22, 63, 22), (74, 64, 74), None, up=round_cap(Paint(melt), 26), solid=False)
    # lip-extraction hood on the towers: open in the middle, light all round under it
    for x, z in ((26, 26), (70, 26), (26, 70), (70, 70)):
        b.box((x - 3, 62, z - 3), (x + 3, 72, z + 3), fill("steel", -.4) + slots((.4, -.8)))
    vcyl(b, C, 45, 70, 77, ox(.1) + vseam(18, 54, 90, 126, 162, 198, 234, 270) + bolts(y=3, pitch=5) + bars(3, 153, 1, 2, 4, 2))
    annulus(b, C, 45, 32, 70, down=fill("oxide", -1.2) + slots((0,) * 5 + (-1.5,)))
    cone(b, C, 45, 32, 77, 82, ox(.25) + bolts(y=2, pitch=5) + hseam(8), inside=None)
    vcyl(b, C, 33, 80, 84, fill("char", .6) + bolts(y=1, pitch=4))
    annulus(b, C, 33, 28, 83, up=fill("char", .7) + slots((0,) * 7 + (-1,)))
    glow = Paint(lambda f: [f.set(x, y, ("fire", 2 if y > f.h * .8 else 1, 1) if y > f.h * .55 + 2 * h01(x // 3, 1, 2) else T("oxide", -2 + 1.5 * y / f.h)) for y in range(f.h) for x in range(f.w)] and None)
    cone(b, C, 34, 30, 70, 84, None, inside=glow)
    # four charge ports, one to a side, level with a hand's reach
    fr = mouth_electric(14, 14, "char", .5, grid=False) + shade(0, 0, 26, 2, .4)
    for lo, hi, s in (((35, 8, 76), (61, 29, 90), "south"), ((35, 8, 6), (61, 29, 20), "north"), ((76, 8, 35), (90, 29, 61), "east"), ((6, 8, 35), (20, 29, 61), "west")):
        b.box(lo, hi, fill("char", .3) + hseam(4), **{s: fr}, up=fill("char", .5) + bolts(y=2, pitch=7) + (hazard(0, -1, 26, 3) if s == "south" else hazard(0, 0, 26, 3) if s == "north" else hazard(-1, 0, 3, 26) if s == "east" else hazard(0, 0, 3, 26)))
        l, h = list(lo), list(hi)
        k = 2 if s in ("south", "north") else 0
        l[k], h[k] = (hi[k], hi[k] + 4) if s in ("south", "east") else (lo[k] - 4, lo[k])
        l[1], h[1] = 11, 14
        b.box(l, h, fill("steel", -.9), up=fill("steel", 0) + slots((0, -.8)))
    # water-cooled leads, tower to coil
    for x0, x1, z in ((26, 31, 29), (65, 70, 29), (26, 31, 65), (65, 70, 65)):
        for y in (24, 32):
            b.box((x0 - 2, y, z), (x1 + 2, y + 3, z + 3), fill("copper", .6))
    return m


# ==== foundry ==== from fp-foundry/foundry.py
# Foundry: a tilting induction furnace over a casting wheel.
#
# The ancestor is the copper smelter's casting wheel: a flat ring of moulds that
# turns past a ladle, is filled at one station, and carries its castings round
# until they are cold enough to lift off. The furnace above it is the electric
# furnace's own pot, coil, oxide collar and all, hung on trunnions so that it can
# be tipped. The ring passes every side, so anyone can pick a casting up anywhere.
#
# South: melt comes in, metal is poured. The wheel turns south, east, north, west,
# from white hot, through the quench hood on the north, to cold plate.

C_FOUNDRY = (80, 80)
RO, RI, RM = 70, 46, 58                         # the wheel: outside, inside, middle of the moulds
WY = 23                                         # top of the wheel
TY = 106                                        # height of the trunnions
LEAN = 33                                       # the furnace's lean halfway through a pour
N = 16                                          # stations


def ox(d=.1):
    return fill("oxide", d)


def ch(d=.3):
    return fill("char", d)


# ---- the wheel ------------------------------------------------------------------------
def _hole(k, u, v):
    """Is this texel inside mould k's hole? u across the sector, v along the radius, both from its middle."""
    a, b = abs(u), abs(v)
    if k % 2 == 0:                              # a plate
        return a < 7 and b < 7 and a + b < 13
    r = math.hypot(u, v)
    if k % 4 == 1:                              # a gear blank
        return 2.3 < r < (8.6 if math.cos(8 * math.atan2(v, u)) > -.1 else 6.6)
    return 2 < a < 7 and b < 9                  # two pipes


def sector(k):
    """One of the wheel's sixteen segments: a mould block bolted into the ring."""
    def fn(f):
        for y in range(f.h):
            half = (RI + y + .5) * math.tan(math.pi / N)
            for x in range(f.w):
                u, v = x + .5 - f.w / 2, y + .5 - f.h / 2
                a = abs(u)
                if a > half + .3:
                    f.set(x, y, None)
                elif _hole(k, u, v):
                    f.set(x, y, None)
                elif a < half - 2 and abs(v) < 10.6:
                    lip = any(_hole(k, u + i, v + j) for i, j in ((0, -1), (-1, 0)))
                    rim = a > half - 3.2 or abs(v) > 9.6
                    f.set(x, y, T("graphite", 2.2 if lip else 1.9 if rim else 1.1))
                else:
                    f.set(x, y, T("char", -1.6 if a > half - .8 else .9 if y > f.h - 2 else .2))
        for x in (f.w // 2 - 11, f.w // 2 + 10):
            f.set(x, f.h - 3, T("steel", 1.2))
    return Paint(fn)


def heat(f):
    """What shows through the holes. It stands still while the holes pass over
    it, so a casting skins over and cools as it goes round."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dz = x + .5 - c, y + .5 - c
            t = (math.atan2(dx, dz) / math.tau + .04) % 1
            n = noise(x, y, 3, 8)
            if t < .53:
                q = 4.6 - t * 9.2
                k = int(q) - (n > .97 - .5 * (q % 1 < .5) * .5)
                f.set(x, y, ("fire", max(0, min(4, k)), 1))
            elif t < .9:
                f.set(x, y, T("steel", 2.1 - (t - .53) * 1.2 + 1.0 * (n - .5)))
            else:
                f.set(x, y, T("ink", 0))        # empty: washed and waiting


def wheel(m):
    w = m.part("wheel", anim=anim("spin", (80, 0, 80), (0, 1, 0), "work", scale=9))

    def rim(f):
        fill("oxide", .2)(f)
        n = f.w // N
        for x in range(f.w):
            add(f, x, 0, .8), add(f, x, 7, -1.2)
            for y in range(8, f.h):             # the rack it is driven by
                f.set(x, y, T("steel", -.2 if x % 4 < 2 else -2.4))
        for k in range(N):
            text("%02d" % (k + 1), k * n + n // 2 - 3, 1)(f)
            vseam(k * n, y1=7)(f)
            for x in (4, n - 5):
                add(f, k * n + x, 3, 1.4), add(f, k * n + x, 4, -1)
    vcyl(w, C_FOUNDRY, RO, 10, WY, Paint(rim))
    for k in range(N):
        w.box((66, WY - 1, 80 + RI), (94, WY, 80 + RO), None, up=sector(k), solid=False, rot=("y", k * 360 / N, (80, 0, 80))).facet = "lrtb"
    annulus(m.part("castings"), C_FOUNDRY, RO - 2, RI + 1, WY - 4, up=Paint(heat))


# ---- the furnace ----------------------------------------------------------------------
def pool(slope):
    """Level metal in a leaning pot, running out at the south."""
    def fn(f):
        cx, cy = f.w / 2, f.h / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = (x + .5 - cx) / cx, (y + .5 - cy) / cy
                r = math.hypot(dx, dy)
                if r > 1:
                    f.set(x, y, None)
                    continue
                n = noise(x * (1.4 - .5 * dy) + 30, y * .45, 5, 5)
                k = 4 if n < .34 else 3 if n < .6 else 2 if n < .76 else 1
                if dy > .45 and abs(dx) < .5:
                    k += 1
                f.set(x, y, ("fire", max(1, min(4, k - (r > .88))), 1))
    return Paint(fn)


def coil(f):
    for y in range(f.h):
        for x in range(f.w):
            k = y % 5
            post = x % 24 < 4
            f.set(x, y, T("char", .8 if x % 24 == 0 else .2) if post else T("copper", (1.7, 1.1, .1, -1.1, -2.7)[k]))


def furnace(m):
    p = m.part("furnace", anim=anim("swing", (80, TY, 80), (1, 0, 0), "progress", scale=10, offset=LEAN - 8, wave="tri"))
    y = lambda k: TY + k                                         # noqa: E731
    cone(p, C_FOUNDRY, 17, 30, y(-44), y(-34), fill("brick", -.2) + bolts(y=2, pitch=4) + hseam(6))
    p.box((63, y(-45), 63), (97, y(-44), 97), None, down=round_cap(ch(.2) + bolts(y=5, pitch=5) + box(None, None, 12, 12, "char", 1), 17), solid=False).facet = "lrtb"
    vcyl(p, C_FOUNDRY, 30, y(-34), y(14), Paint(coil))
    for a, b, d in ((-36, -31, .6), (10, 15, .6)):
        vcyl(p, C_FOUNDRY, 32, y(a), y(b), ch(d) + bolts(y=1, pitch=4), ch(.4) if a < 0 else None, down=("char", -1.2), rim=False)
    # trunnion ring, a box girder round the pot's waist, and its two stub shafts
    ring = ox(.2) + text("40T", 91, 6) + text("40T", 4, 6) + hseam(1, -2) + vseam(28, 84, 140, 196) + bolts(y=4, pitch=6)
    vcyl(p, C_FOUNDRY, 34, y(-9), y(8), ring)
    annulus(p, C_FOUNDRY, 35, 29, y(7), up=ox(.4)), annulus(p, C_FOUNDRY, 35, 29, y(-9), down=ox(-1.6))
    for x0, x1 in ((30, 47), (113, 130)):
        hcyl(p, "x", (TY, 80), 8, x0, x1, lambda a: ("steel", .3 if 4 < a < 13 else -.4))
    # collar: the family's oxide ring round a fire
    vcyl(p, C_FOUNDRY, 36, y(14), y(26), ox(.2) + hseam(2) + bolts(y=9, pitch=4) + vseam(56, 168) + bars(4, 105, 2, 2, 7, 1) + bars(4, 225, 2, 2, 7, 1))
    annulus(p, C_FOUNDRY, 37, 29, y(14), down=ox(-1.5))
    cone(p, C_FOUNDRY, 36, 27, y(26), y(35), ox(.35) + bolts(y=2, pitch=5) + hseam(6), only=range(1, 16))
    lip = ch(.7) + slots((0,) * 7 + (-1,)) + smudge(27, 27, 30, 30, -1)
    annulus(p, C_FOUNDRY, 28, 23, y(34), up=lip + Paint(lambda f: f.rect(f.w // 2 - 6, f.h - 10, 12, 10, None)))

    def glow(k):                                # the lining, hottest just above the metal
        level = 28 - (25 - 24 * math.cos(math.tau * k / 16)) * math.tan(math.radians(LEAN))

        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    d = 35 - j - level + 9 * (noise(k * f.w - i, j * .7, 7, 6, 23) - .5)
                    f.set(i, j, T("brick", -1.2 - .06 * (d - 21)) if d > 21 else ("fire", 0 if d > 13 else 1 if d > 5 else 2, 1))
        return Paint(fn)
    cone(p, C_FOUNDRY, 24, 24, y(-10), y(35), None, inside=glow)
    # the pool is level in the world, so it is turned back by the lean
    s = math.radians(LEAN)
    L = round(24 / math.cos(s))
    p.box((80 - 24, y(28), 80 + 24 - 2 * L), (80 + 24, y(29), 80 + 24), None, up=pool(LEAN), solid=False, rot=("x", -LEAN, (80, y(29), 80 + 25)))
    # pouring lip: a lined trough through the collar
    def trough(f):
        ch(.4)(f)
        for j in range(f.h):
            for i in range(3, f.w - 3):
                f.set(i, j, ("fire", 4 if 5 <= i < f.w - 5 else 3, 1))
    p.box((73, y(22), 101), (87, y(27), 129), ch(.2) + bolts(y=1, pitch=5), up=Paint(trough), down=ch(-.6))
    for x in (71, 86):
        p.box((x, y(22), 103), (x + 3, y(33), 129), ch(.5) + bolts(y=2, pitch=5), up=ch(.9))
    lug(p, 48, y(26), 80, "z", "char", 1.2, 8), lug(p, 110, y(26), 80, "z", "char", 1.2, 8)


def stream(m, name, x, z, y0, y1, r, rate):
    """Falling metal: a bar whose streaks wind down it, turning, so that they run."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = (i / f.w - j / 34) % 1
                f.set(i, j, ("fire", 3 if q < .3 else 2 if q < .4 and noise(i, j, 6, 2) > .5 else 4, 1))
    p = m.part(name, anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=rate))
    for a in (0, 45):
        p.box((x - r, y0, z - r), (x + r, y1, z + r), Paint(fn), only=("north", "south", "east", "west"), solid=False, rot=("y", a, (x, 0, z)) if a else None)


# ---- what carries it --------------------------------------------------------------------
def _cover(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if r < 6:
                f.set(x, y, T("char", .9 if r > 4.8 else .2 if r > 2.4 else 1.4))
            elif r < 7.2:
                add(f, x, y, -1.4)
            elif 11.5 < r < 12.6:
                add(f, x, y, -1.0)
    for k in range(12):
        x, y = int(c + 14.6 * math.sin(k * math.tau / 12)), int(c + 14.6 * math.cos(k * math.tau / 12))
        add(f, x, y, 1.6), add(f, x, y + 1, -1)

gear_cover = Paint(_cover)


def stands(b):
    leg = ox(.15) + Paint(lambda f: [add(f, i, j, v) for j in range(f.h) for i, v in ((0, .7), (1, -.7), (f.w - 2, -.7), (f.w - 1, .5))] and None)
    for s in (-1, 1):
        x = 80 + s * 44
        b.box((x - 7, 30, 50), (x + 7, 37, 110), ch(.4) + bolts(y=2, pitch=6), up=ch(.6) + bolts(y=2, pitch=6))
        for z0, z1 in ((58, 73), (102, 87)):
            boom(b, (x, 36, z0), (x, TY - 4, z1), 10, 14, leg + bolts(x=5, pitch=8), leg + hseam(12, 40) + bolts(y=9, pitch=3) + bolts(y=43, pitch=3))
        b.box((x - 3, 56, 66), (x + 3, 63, 94), ox(0) + bolts(y=3, pitch=5), up=ox(.3))
        b.box((x - 6, TY - 12, 67), (x + 6, TY + 12, 93), ox(.2) + frame("char", .5, 2) + bolts(y=4, pitch=5) + bolts(y=-6, pitch=5), up=ch(.6) + bolts(y=2, pitch=4))
        lug(b, x - 1, TY + 12, 80, "z", "char", 1.3, 8)
        lamp(b, (x - 3, TY + 5, 93), (x + 3, TY + 8, 95))
    # east: the tipping gear in its case, motor under it. West: the rotary joint for power and water
    case = ox(.25) + bolts(y=3, pitch=6) + bolts(y=-5, pitch=6) + gear_cover
    hcyl(b, "x", (TY, 80), 18, 130, 138, lambda a: ("oxide", -.9 if a in (3, 4) else .2), (fill("char", -.4), case), n=16)
    b.box((129, TY - 34, 70), (141, TY - 15, 90), ch(.4) + hseam(3), up=ch(.6), east=ch(.4) + louvre(None, 4, 14, 9))
    hcyl(b, "x", (TY, 80), 10, 24, 30, lambda a: ("char", .6 if a % 3 else -.8), (ch(.6) + bolts(y=4, pitch=4), None), n=8)


def core(b):
    side = ch(.1) + louvre(100, 6, 24, 9) + louvre(240, 6, 24, 9) + vseam(44, 88, 132, 176, 220, 264) + bolts(y=2, pitch=6)
    vcyl(b, C_FOUNDRY, 44, 8, 29, side)
    vcyl(b, C_FOUNDRY, 45, 27, 30, ch(.8), ch(.4) + chequer() + smudge(45, 70, 24, 22, -1.8), rim=False)


def tundish(b, m):
    """The trough between furnace and wheel: keeps the fall short and splits it over two moulds."""
    b.box((72, 30, 116), (88, 37, 146), ch(.4) + bolts(y=2, pitch=6), up=ch(.6), down=ch(-.8))
    wall = fill("brick", -.4) + hseam(3) + box(0, -1, 60, 3, "char", .5) + bolts(y=-2, pitch=5)

    def bath(f):
        fill("brick", .5)(f)
        add_ = slots((0,) * 7 + (-1,), "v")
        add_(f)
        for j in range(4, f.h - 4):
            for i in range(4, f.w - 4):
                e = min(i - 4, f.w - 5 - i, j - 4, f.h - 5 - j)
                n = noise(i, j, 5, 2)
                f.set(i, j, ("fire", 2 if e == 0 else 4 if n < .5 else 3, 1))
    b.box((55, 37, 124), (105, 50, 152), wall, up=Paint(bath), south=wall + hazard(0, 0, 50, 3) + text("T1", 5, 5, "ink"), down=ch(-.8))
    for x in (54, 104):
        lug(b, x, 44, 138, "z", "char", 1.2, 8)
    for x in (68, 92):
        b.box((x - 4, 33, 134), (x + 4, 37, 142), fill("brick", 0), down=fill("brick", -1))
        stream(m, "drop%d" % x, x, 138, WY - 3, 33, 2, -300)


def hood(b):
    """The quench: castings go in red and come out black. Its roof is the way in."""
    st = fill("galv", -.7)
    s = st + frame("galv", 0, 1) + vseam(20, 40)
    b.box((50, 26, 3), (110, 39, 35), s, north=s + louvre(4, 4, 14, 6) + louvre(42, 4, 14, 6) + text("H1", 26, 4, "ink"), up=st + frame("galv", .2, 2) + box(22, 0, 16, 32, "char", .6) + chequer(22, 0, 16, 32), down=ch(-1))
    for x in (62, 94):
        b.box((x, 8, 3), (x + 4, 26, 7), ch(.4))
    ladder_at(b, (72, 0, 1), (88, 39, 2))
    handrail(b, (70, 39, 3), (71, 56, 35)), handrail(b, (89, 39, 3), (90, 56, 35))
    b.box((72, 30, 35), (88, 35, 42), ch(.5), up=ch(.7) + chequer())
    # steam off-take
    vcyl(b, (100, 19), 7, 39, 52, fill("galv", -.8) + hseam(8), None, n=8)
    vcyl(b, (100, 19), 8, 50, 53, ch(.6), fill("oil", -1) + frame("char", .8, 2), n=8, down=("char", -1))


def corners(b):
    """Two power towers behind, as the electric furnace carries; before them a pulpit and the hydraulics, both low."""
    tw = ox() + hseam(5) + vseam(12)
    for i, x in enumerate((3, 133)):
        s = tw + louvre(3, 9, 7, 24) + door(13, 8, 9, 34) + bars(4, 2, 40, 2, 7, 1) + light(16, 46, 3, 1, "go", 0) + run(14, 46, 9)
        t = tw + louvre(3, 9, 8, 15) + louvre(14, 9, 8, 15) + text(("F1", "F2")[i], 9, 32) + run(4, 7, 15)
        b.box((x, 8, 3), (x + 24, 74, 27), tw, south=s, north=s, east=t, west=t)
        b.box((x - 1, 72, 2), (x + 25, 76, 28), ch(.5) + bolts(y=1, pitch=5), up=ox(.3) + frame("char", .6, 3) + box(7, 7, 12, 12, "graphite", -.5) + light(9, 9, 8, 3, "cold", 5) + light(9, 14, 8, 3, "cold", 5))
        lug(b, x + 12, 76, 22, "x")
    def hose(f):
        for j in range(f.h):
            for i in range(f.w):
                f.set(i, j, T("rubber", (3, 2.2, 1.2, .4)[i * 4 // f.w] - .9 * (j % 5 == 0)))
    for i, x in enumerate((9, 19)):             # water-cooled leads, slack enough to follow the pot
        way = [(x, 64, 27), (x + 1, 50, 36), (20 + 3 * i, 43, 48), (24 + i, 48, 61), (26, 66, 70 + 2 * i), (27, TY - 8, 74 + 5 * i)]
        for q0, q1 in zip(way, way[1:]):
            bar(b, q0, q1, Paint(hose), 4, 2)
        b.box((x - 3, 61, 27), (x + 4, 68, 29), fill("copper", 0) + bolts(y=1, pitch=4))
    # pulpit: a glazed cab with its back to the corner
    cab = ox(.15) + hseam(5)
    win = lambda x, w: recess(x, 8, w, 14, "glass", -1) + Paint(lambda f: [f.set(i, j, ("glass", 3 if (i + j) % 17 in (3, 4, 5, 8) else 2 if j < 13 else 1)) for i in range(x, x + w) for j in range(9, 21)] and None)     # noqa: E731
    b.box((4, 8, 134), (27, 46, 157), cab, north=cab + win(3, 17) + text("3T", 8, 27), east=cab + win(3, 17), south=cab + win(3, 17) + bars(4, 6, 27, 2, 7, 1),
          west=cab + door(5, 6, 13, 31) + Paint(lambda f: [f.set(i, j, ("glass", 2)) for i in range(8, 15) for j in range(10, 19)] and None))
    b.box((3, 46, 133), (28, 49, 158), ch(.5) + bolts(y=1, pitch=6), up=ox(.3) + frame("char", .6, 2) + bolts(y=4, pitch=6))
    lamp(b, (24, 49, 135), (27, 52, 138)), lug(b, 14, 49, 146, "x")
    # hydraulics: tank, pump motor, two accumulators
    tk = ox(.1) + hseam(4) + bolts(y=2, pitch=5)
    b.box((133, 8, 133), (157, 21, 157), tk, east=tk + box(3, 6, 6, 4, "steel", -.4) + text("OIL", 11, 6), south=tk + text("OIL", 3, 6) + louvre(15, 6, 7, 4), up=ch(.4) + frame("oxide", .4, 2) + chequer(2, 2, 20, 20))
    hcyl(b, "x", (26, 150), 5, 136, 153, lambda a: ("char", (.9, -.8)[a % 2] if 3 < a < 14 else .5), (ch(.6), ch(.6)), n=8, under=False)
    for x in (140, 151):
        vcyl(b, (x, 140), 4, 21, 35, fill("steel", -.5) + hseam(3, -4) + box(0, 7, 40, 3, "oxide", .3), fill("steel", 0), n=8)


def ports(b):
    """Molten metal: lagged, flanged stubs that drop into the skid under the wheel."""
    end = ch(.7) + bolts(y=2, pitch=5) + Paint(lambda f: [f.set(i, j, T("ink", 0) if math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) < 7 else T("steel", -.2)) for i in range(f.w) for j in range(f.h) if math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) < 9] and None)
    for x in (48, 112):
        for a0, a1, e in ((1, 13, (end, ch(-.5))), (147, 159, (ch(-.5), end))):
            hcyl(b, "z", (12, x), 10, a0, a1, lambda a, a0=a0: ("char", .7) if (a < 3 if a0 == 1 else a > 8) else ("alu", -.3), e, n=16, under=False)


def foundry():
    m = Model("foundry", (5, 5), "none", res=32, contact=0, pose={"work": 1.2, "progress": .4})
    b = m.part("body")
    mk = pocket(20, -31, 73, y=2, w=14, h=4, c="oxide") + vseam(52, 104)
    skid(b, (2, 2), (158, 158), 0, 8, "char", up=ch(.1) + chequer() + vseam(52, 104) + smudge(78, 78, 80, 80, -.8), ns=mk, ew=mk, d=.2)
    core(b), stands(b), hood(b), corners(b), ports(b)
    tundish(b, m)
    wheel(m)
    furnace(m)
    stream(m, "pour", 80, 133, 47, TY - 6, 3, -420)
    return m


MODELS = {
    "stone-furnace": stone_furnace,
    "steel-furnace": steel_furnace,
    "electric-furnace": electric,
    "foundry": foundry,
}
