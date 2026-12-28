"""Gate: a telescopic rising barrier. One tile is one whole gate: a steel leaf in two
stages, run up out of a pit by a ram and dropped back into it.

Shut, the leaf stands 48 px, the wall's height: a heavy ribbed casing to 25 and a slimmer
leaf out of it, under a hazard-striped cap beam that runs on from tile to tile. Open,
casing and leaf nest in the ground and the cap closes the slot, a texel or so proud of a
precast threshold as wide as the wall's foot. Guide shoes stay above ground at both ends.

The lamp needs no driver of its own. The cap carries a red lens on its top and both faces;
a green lens stands fixed in the slot, inside the leaf, and comes through over the red one
only when the cap is right home. `progress` 0 is shut, 1 is sunk and open."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, emit
from painters import T, bolts, box, fill, h01, noise, shade, text

painters.PAINT.add("drab")

TOE, SILL, H = 2, 4, 48                       # where the threshold starts, its height, the wall's height
RAMP = math.degrees(math.atan2(4, 3))         # 3 up and 4 in, 5 long: whole texels, as on the wall
RAIL, CAP = 25, 44                            # top of the casing, underside of the cap beam
DROP1, DROP2 = RAIL - 4.5, H - 5.5            # travel of the casing and of the leaf. Home, the cap lies half a
                                              # texel over a track's sleepers (5) and half under its rail feet (6)


# ---- concrete: the wall's own, by place -----------------------------------------------------
def tone(a, b, s):
    return .3 + 1.0 * (noise(a, b, 8, s, 4) - .5) + .1 * (h01(a, b, s) - .5)


def ramp(s):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                k = tone(i, j, s) - .3 + (.6 if j == 0 else 0) - (.9 if j in (2, 4) and 5 < i < 26 else 0)
                if i in (0, 31):
                    k = -2.6
                elif i in (1, 30):
                    k += .5
                f.set(i, j, T("dirt", -.6 + .5 * h01(i, j, 4)) if j > 2 and h01(i, j + s, 14) > .72 and 1 < i < 30 else T("concrete", k))
    return Paint(fn)


def toe(s):
    return Paint(lambda f: [f.set(i, 0, T("dirt", -1) if h01(i, s, 3) > .5 else T("concrete", -1.5)) for i in range(f.w)] and None)


def kerb(near):
    """Threshold top: one texel of concrete arris, then the steel angle that lines the pit."""
    def fn(f):
        for i in range(f.w):
            joint = i in (0, 31)
            for j in range(f.h):
                q = j if near == "north" else f.h - 1 - j            # 0 is the outer edge
                f.set(i, j, T("concrete", -2.4 if joint else .3) if q == 0 else T("steel", -2.6 if joint else (-1.3, .1)[q - 1] - .7 * h01(i, q, 6)))
    return Paint(fn)


def section(f):
    """The threshold's end: concrete either side of a steel channel."""
    for j in range(f.h):
        y = f.h - 1 - j
        for i in range(f.w):
            e = min(i, f.w - 1 - i)
            f.set(i, j, None if y and e + .5 < 1.33 * (y - .5) - .3 else T("ink", 0) if e >= 7 else T("char", .4) if e >= 5 else T("concrete", -.6))


# ---- steel --------------------------------------------------------------------------------
def steel(d, s):
    """Rolled plate that slides in a guide: even tone, bright streaks running up and down it."""
    def fn(f):
        for x in range(f.w):
            c = h01(x, s, 17)
            for y in range(f.h):
                on = c > .6 and h01(x, y // 7, s + 18) > .4
                f.set(x, y, T("char", d + (1.0 * c if on else 0) + .5 * (noise(x, y, 6, s) - .5)))
    return Paint(fn)


def weep(x, y, n):
    """Rust from under a bolt or a seam: strongest at the top, gone in a few texels."""
    def fn(f):
        for j in range(n):
            if h01(x, j, 31) > .8 * j / n:
                f.set(x, y + j, T("rust", -1.3 + .3 * (j == 0)))
    return Paint(fn)


def girder(d):
    """A flat stiffener: its upper edge catches the light, bolts along it."""
    return fill("char", d) + shade(0, 0, 40, 1, .9) + shade(0, -1, 40, 1, -.9)


def rail(f):
    """The channel round the casing's mouth: its upper flange painted, bolts along the lower."""
    for i in range(f.w):
        for j, t in enumerate((("drab", .5), ("drab", -.6), ("char", -1.6), ("char", .7))):
            f.set(i, j, T(*t))
    for i in range(3, f.w, 6):
        f.set(i, 3, T("char", 2)), f.set(i, 2, T("char", -2.4))
    for i in (6, 7, 19):                      # rubbed to the metal
        f.set(i, 0, T("steel", -.6))


def stripe(x, z):
    """Hazard paint at a place on the cap, so that it runs over the edge and on into the next tile."""
    worn = noise(x, z, 5, 9) + .15 * h01(x, z, 21)
    return T("safety", -.8 if worn > .72 else 0) if (x + z) // 4 % 2 else T("ink", worn > .7)


def cap(d):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                if d == "up":                 # stripes along both edges, tread plate between
                    f.set(i, j, stripe(i, j) if j < 3 or j > 6 else T("char", 1 if (i + 2 * j) % 4 == 0 else 0))
                else:
                    f.set(i, j, stripe(i, 10 + j) if d == "south" else stripe(31 - i, -1 - j))
        lens(14, 4 if d == "up" else 1, 4, 2)(f)
        for j in range(f.h):                  # the joint between leaves
            f.set(0, j, T("ink", 0)), f.set(f.w - 1, j, T("ink", 0))
    return Paint(fn)


def lens(x, y, w, h):
    """A lamp let into plate: dark housing, dull rim, lit bar."""
    return box(x - 3, y - 1, w + 6, h + 2, "char", -.2) + box(x - 1, y, w + 2, h, "valve", 0) + emit(Paint(lambda f: f.rect(x, y, w, h, ("red", 0))))


def gate():
    m = Model("gate", (1, 1), "none", res=32, contact=0, pose={"progress": 0})
    b = m.part("sill")

    def raw(part, *a, **k):
        part.box(*a, **k).raw = True
    raw(b, (0, 0, TOE), (32, SILL, 32 - TOE), None, east=Paint(section), west=Paint(section), solid=False)
    raw(b, (0, 0, 9), (32, 1, 23), None, up=fill("ink"), solid=False)
    for side, z, s in (("north", TOE, 1), ("south", 32 - TOE, -1)):
        lo, hi = min(z, z + s), max(z, z + s)
        raw(b, (0, 0, lo), (32, 1, hi), None, only=(side,), **{side: toe(3 + s)})
        raw(b, (0, 1, lo), (32, 6, hi), None, only=(side,), rot=("x", s * RAMP, (0, 1, z)), solid=False, **{side: ramp(5 + s)})
        z0, z1 = sorted((z + 4 * s, z + 7 * s))
        raw(b, (0, 1, z0), (32, SILL, z1), None, up=kerb(side), **{"south" if s > 0 else "north": fill("steel", -1.6)})
        for x in (0, 28):                     # guide shoes: cast blocks with a painted cap and one bolt
            z0, z1 = sorted((z + 2 * s, z + 7 * s))
            top = fill("drab", .4) + shade(0, 0 if s > 0 else -1, 4, 1, -.8) + box(1, 1 if s > 0 else 2, 2, 2, "steel", .3)
            raw(b, (x, 1, z0), (x + 4, SILL + 2, z1), None, side=fill("char", .3) + shade(0, 0, 9, 1, .9) + shade(0, -2, 9, 2, -1), up=top)
    raw(b, (13, SILL, 14), (19, SILL + 3, 18), None, side=fill("char", .4), up=fill("char", .2) + box(0, 1, 6, 2, "ink") + emit(box(1, 1, 4, 2, "go")), solid=False)

    # the casing: a ribbed box with a painted rail round its mouth
    c = m.part("casing", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=DROP1))
    end = steel(-.6, 8)
    lipped = Paint(lambda f: [f.set(i, j, T("steel", -1.4 + 1.1 * (j % 6 == 2)) if i in (0, f.w - 1) else T("rubber", .6)) for j in range(f.h) for i in range(f.w)] and None)
    seal = dict(only=("north", "south", "east", "west", "up"), solid=False, east=lipped)
    raw(c, (0, 0, 15), (31, RAIL - 2, 17), fill("rubber", -.5), **{**seal, "only": ("north", "south", "west", "up")})
    raw(c, (31, 0, 13), (33, RAIL - 2, 19), fill("rubber", .3), **seal)
    bay = steel(.3, 2) + weep(7, 6, 5) + weep(23, 16, 6) + weep(10, 16, 4)
    c.box((1, 0, 10), (31, RAIL, 22), bay, up=None, east=end, west=end)
    for x0, x1 in ((1, 4), (13, 19), (28, 31)):
        c.box((x0, 0, 9), (x1, RAIL - 4, 23), steel(.8, x0), up=None)
    c.box((1, 9, 9), (31, 12, 23), girder(.8) + bolts(y=1, pitch=4, start=2))
    lip = fill("ink") + box(0, 0, 32, 2, "drab", .5) + box(0, -1, 32, 2, "drab", .5) + shade(0, 1, 32, 1, -1) + shade(0, -2, 32, 1, -1)
    raw(c, (1, RAIL - 4, 9), (31, RAIL, 23), Paint(rail), up=lip, down=fill("ink"))

    # the leaf: slimmer, under the cap beam
    u = m.part("leaf", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=DROP2))
    raw(u, (0, 20, 15), (30, H - 1, 17), fill("rubber", -.5), **{**seal, "only": ("north", "south", "west")})
    raw(u, (30, 20, 14), (34, H - 1, 18), fill("rubber", .3), **seal)
    face = steel(.3, 5) + text("G3", 11, 13) + weep(6, 8, 6) + weep(21, 8, 4)
    u.box((2, 20, 12), (30, CAP, 20), face, up=None, east=end, west=end)
    for x0, x1 in ((2, 5), (27, 30)):
        u.box((x0, 20, 11), (x1, CAP, 21), steel(1, x0 + 1), up=None)
    u.box((2, 36, 11), (30, 39, 21), girder(1) + bolts(y=1, pitch=5, start=4))
    raw(u, (0, CAP, 11), (32, H, 21), None, down=fill("char", -1.5), east=fill("char", -.5), west=fill("char", -.5), **{d: cap(d) for d in ("up", "north", "south")})
    return m


def models():
    return [gate()]
