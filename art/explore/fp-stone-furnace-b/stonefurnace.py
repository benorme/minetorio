"""Stone furnace B: a corbelled brick stack. Every course of firebrick is a real
one-texel stair, set in a little from the course below; an arched fire mouth low
on each side, a soldier course round the open throat."""
import math
from kit import Model, anim
from kit.model import _share
from kit.paint import Paint
from palette import PALETTE, ramp
from painters import T, add, bolts, fill, frame, h01, noise, planks, smudge

EARTH = {"firebrick": "#8f6243"}
PALETTE.ramps.update({k: ramp(v, .05) for k, v in EARTH.items()})   # painters hold their own copy of the palette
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


def models():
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
    return [m]
