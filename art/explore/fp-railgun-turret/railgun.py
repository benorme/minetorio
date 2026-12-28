"""Railgun turret: a naval laboratory's test launcher, brought to the field. A
square barrel of clamped steel sections lies in a cradle that pivots under its
breech and runs on a curved rail at the front, so it can only sweep a narrow
arc. The capacitor bank that drives it stands behind in two halves with a crew
gangway between, and four cables sweep from the bank into the breech."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import (T, bolts, box, chequer, door, fill, frame, hazard, hseam, light, louvre, pocket, recess, shade,
                      slots, smudge, text, vseam)
from shapes import FACES, boom, cone, handrail, hcyl, ladder_at, lamp, lug, sheet, skid, vcyl

painters.PAINT.add("drab")
painters.ERA["railgun-turret"] = painters.LATE

P = (48, 104)                                 # the pivot, under the breech
R = 80                                        # radius of the curved rail
Y = 76                                        # the bore's height at the trunnions
FLAT = ("north", "south", "east", "west")
D = fill("drab")
G = fill("graphite", .9)
S = fill("steel", .3)


# ---- what stays still ----------------------------------------------------------------
def foot(b, x, z, y=12):
    """A jack: a pad on bare ground, a bright screw, a drab sleeve."""
    b.box((x - 7, 0, z - 7), (x + 7, 2, z + 7), fill("char", .1), up=fill("char", .5) + bolts(y=1, pitch=10) + bolts(y=-3, pitch=10), only=FACES)
    b.box((x - 3, 2, z - 3), (x + 3, y + 8, z + 3), fill("steel", .2) + slots((.5, -1.3)), up=fill("steel", .4), only=FACES)
    b.box((x - 5, 5, z - 5), (x + 5, y + 4, z + 5), D + hseam(2) + shade(0, -2, 10, 2, -.8), up=fill("drab", .5), only=FACES)


def deck(f):
    """The front platform: tread plate, and the traverse scale round the rail."""
    (G + chequer() + frame("graphite", 1.5, 2))(f)
    for a in range(-25, 26, 5):
        for r in (69, 65) if a % 10 == 0 else (69,):
            x, y = P[0] - 2 + r * math.sin(math.radians(a)), P[1] - 10 - r * math.cos(math.radians(a))
            f.rect(round(x) - 1, round(y) - 1, 2, 2, T("stencil", -.3))


def base(b):
    # rear skid, spine, front platform: an I on the ground, open on both sides
    side = pocket(16, 47, y=3, w=12, h=5, c="drab")
    skid(b, (2, 84), (94, 159), 2, 10, "graphite", up=G + chequer(), ns=pocket(16, -28, y=3, w=12, h=5, c="drab"), ew=side, d=.8)
    skid(b, (32, 46), (64, 84), 4, 8, "graphite", up=G + vseam(6, -8) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6), d=.8)
    skid(b, (2, 10), (94, 46), 2, 10, "graphite", up=Paint(deck), ns=hazard(26, 2, 40, 6, 4), ew=pocket(12, y=3, w=12, h=5, c="drab"), d=.8)
    for x in (9, 87):
        foot(b, x, 8)
    # the curved rail, with a buffer at each end
    for k in range(6):
        a = -25 + 10 * k
        b.box((P[0] - 7, 12, P[1] - R - 3), (P[0] + 7, 16, P[1] - R + 3), fill("steel", -.7) + shade(0, 1, 20, 1, -1), only=("north", "south", "up"),
              up=fill("steel", -.4) + box(0, 1, 14, 4, "steel", 1.7) + bolts(y=0, pitch=5, start=3), rot=("y", a, (P[0], 12, P[1])), solid=False).facet = "lr"
    for a in (-29, 29):
        b.box((P[0] - 2, 12, P[1] - R - 5), (P[0] + 2, 23, P[1] - R + 5), hazard(0, 0, 12, 12, 3), only=FACES, rot=("y", a, (P[0], 12, P[1])), solid=False)
    vcyl(b, P, 22, 12, 17, fill("steel", -.2) + slots((.8, -1.5), "v"), fill("char", .3), n=8, rim=False)


def cans(cols, rows, w, h, mark=None):
    """Capacitor cans end on: a pressed lid, a handle, a lamp that says charged."""
    def fn(f):
        fill("ink", 0)(f)
        for r in range(rows):
            for c in range(cols):
                x, y = 2 + c * w, 2 + r * h
                g = painters.Face(w - 3, h - 3, pal=f.pal)
                (fill("drab", .1) + frame("drab", .5, 1) + (text(mark, 2, 4) if mark and r == 0 and c == 0 else recess(3, 3, w - 9, 4)) + box(None, -3, 6, 1, "steel", .6))(g)
                for j, row in enumerate(g.px):
                    f.px[y + j][x:x + len(row)] = row
                f.set(x + w - 6, y + h - 6, ("cold", 5, 1))
    return Paint(fn)


def cable(f):
    """An armoured cable as thick as an arm: braid, lit along the top, a drab gland at each end."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", (.9, 1.7, 1.2, .6, 1.2, .1)[x * 6 // f.w] + (-.8 if (x + y) % 4 == 0 else 0)))


def half(b, s):
    """One half of the capacitor bank: a rack of cans two tiers high, posts and
    shelves proud of them, the terminals on the roof strapped toward the gangway."""
    x0, x1 = (3, 35) if s < 0 else (61, 93)
    out, inn = ("west", "east") if s < 0 else ("east", "west")
    side = cans(2, 2, 14, 17, "HV")
    aisle = G + frame("graphite", 1.6, 1) + door(3, 3, 13, 27, vent=8) + box(18, 5, 9, 7, "ink") + light(19, 6, 7, 5, "cold", 1) + light(20, 8, 5, 1, "cold", 5) + box(18, 15, 9, 13, "graphite", -.6)
    for k, (m, t) in enumerate((("go", 0), ("cold", 5), ("amber", 0))):
        aisle = aisle + light(20 + 2 * k, 17, 1, 1, m, t)
    b.box((x0 + 2, 12, 128), (x1 - 2, 46, 156), side, only=FACES, up=G, north=G + louvre(4, 5, 20, 24), **{inn: aisle})
    for y in (27, 44):
        b.box((x0, y, 126), (x1, y + 3, 158), G, only=FACES if y == 44 else FLAT, up=G + frame("graphite", 1.7, 2), **({inn: None} if y == 27 else {}))
    for x in (x0, x0 + 15, x1 - 3):
        b.box((x, 12, 155), (x + 3, 44, 158), G + bolts(x=1, pitch=8), only=FLAT, solid=False)
    o = x0 if s < 0 else x1 - 3
    b.box((o, 12, 126), (o + 3, 44, 129), G + bolts(x=1, pitch=8), only=FLAT, solid=False), b.box((o, 12, 141), (o + 3, 44, 143), G, only=(out,), solid=False)
    lamp(b, (x1 if s < 0 else x0 - 1, 41, 134), (x1 + 1 if s < 0 else x0, 43, 152), "cold", 5)
    lug(b, (x0 + 4, x1 - 4)[s > 0], 47, 156, "x", "char", 1.5), lug(b, (x0 + 4, x1 - 4)[s > 0], 47, 126, "x", "char", 1.5)
    # four terminals; each row's pair strapped, and its cable swept up into the breech
    e = x1 if s < 0 else x0                                  # the gangway's edge
    for z, pts in ((134, ((-2, 59, 134), (4, 70, 125), (6, 73, 112))), (149, ((-2, 59, 149), (7, 67, 143), (12, 74, 128), (12, 76, 112)))):
        for x in (x0 + 9, x0 + 23):
            b.box((x - 6, 47, z - 6), (x + 6, 50, z + 6), D, only=FACES, up=fill("drab", .4) + frame("drab", .8, 1) + bolts(y=1, pitch=8))
            b.box((x - 3, 50, z - 3), (x + 3, 57, z + 3), painters.porcelain(), only=FLAT)
        lo, hi = (x0 + 5, x1 + 1) if s < 0 else (x0 - 1, x1 - 5)
        b.box((lo, 57, z - 2), (hi, 59, z + 2), fill("copper", -.5), only=(*FACES, "down"), up=fill("copper", -.2) + bolts(x=1, pitch=14, start=4))
        q = [(e - s * (dx if k else -4), y + 1, zz) for k, (dx, y, zz) in enumerate(pts)]
        b.box((min(q[0][0], q[0][0]) - 3, 57, z - 4), (q[0][0] + 3, 64, z + 4), D + hseam(3), up=fill("drab", .5) + bolts(y=1, pitch=3), only=FACES)
        for a, c in zip(q, q[1:]):
            v = [n - k for k, n in zip(a, c)]
            n = math.sqrt(sum(k * k for k in v))
            boom(b, [k - i / n for k, i in zip(a, v)], [k + i / n * 2 for k, i in zip(c, v)], 6, 6, Paint(cable))


def bank(b):
    half(b, -1), half(b, 1)
    b.box((36, 12, 154), (60, 13, 158), None, up=hazard(0, 0, 24, 4, 3), south=hazard(0, 0, 24, 1, 3))


def flank(b, s):
    """Each side of the breech: a locker of rounds and controls with a gunner's walkway on it."""
    x0, x1 = (3, 20) if s < 0 else (76, 93)
    out, inn = ("west", "east") if s < 0 else ("east", "west")
    f = D + frame("drab", .4, 1) + vseam(18)
    b.box((x0, 12, 88), (x1, 30, 122), D, only=FLAT, **{out: f + slugs(3, 4, 13, 11) + door(21, 2, 11, 15), inn: f},
          north=D + frame("drab", .4, 1))
    b.box((x0 - 1, 30, 86), (x1 + 1, 33, 124), fill("graphite", 1.4), up=G + chequer() + frame("graphite", 1.6, 1), only=(*FACES, "down"))
    handrail(b, (x0 - 1 if s < 0 else x1, 33, 87), (x0 if s < 0 else x1 + 1, 50, 123))
    ladder_at(b, (x0 + 4, 12, 86), (x0 + 13, 33, 87))


def slugs(x, y, w, h):
    """The ends of long steel slugs in a rack."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("ink"))
        for j in range(3):
            for i in range(w // 4):
                f.rect(x + 1 + i * 4, y + 1 + j * 4, 2, 2, T("steel", 1.5))
                f.set(x + 1 + i * 4, y + 1 + j * 4, T("copper", 1.5))
    return Paint(fn)


# ---- what turns ----------------------------------------------------------------------
def carriage(m):
    c = m.part("carriage", anim=anim("swing", (P[0], 0, P[1]), (0, -1, 0), "aim", scale=360))
    vcyl(c, P, 24, 17, 21, D + bolts(y=1, pitch=5), fill("char", .5) + chequer() + frame("drab", .3, 2), n=8, down=("char", -1), rim=False)
    # the traversing beam, from the pivot to the bogie on the rail
    web = D + frame("drab", .4, 2) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6)
    for k in range(4):
        web = web + recess(8 + 17 * k, 4, 11, 5, "char", -.6)
    c.box((39, 20, 16), (57, 33, 92), D, east=web, west=web, up=fill("drab", .4) + vseam(4, -6) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6), north=D + frame("drab", .4, 1) + hazard(2, 4, 14, 5, 3))
    c.box((30, 24, 16), (66, 30, 32), fill("char", .5) + bolts(y=1, pitch=5), only=(*FACES, "down"))
    for x in (38, 58):
        hcyl(c, "z", (20, x), 4, 19, 29, lambda k: ("steel", -1.2 if k in (0, 9) else .9), (fill("steel", 0) + box(None, None, 2, 2, "char", 0),) * 2, n=8)
    # elevating rams and the saddle the barrel slides in
    for x in (32, 58):
        c.box((x, 30, 19), (x + 6, 50, 27), fill("char", .8) + hseam(3, -4), only=FLAT)
        c.box((x + 1, 50, 21), (x + 5, 67, 25), fill("stainless", .8), only=FLAT)
    c.box((31, 67, 17), (65, 70, 29), D + bolts(y=1, pitch=5), only=(*FACES, "down"))
    for x in (31, 61):
        c.box((x, 70, 17), (x + 4, 82, 29), D + bolts(x=2, pitch=8) + bolts(x=-3, pitch=8), only=FACES)
    # trunnion cheeks
    for x0, x1, o, bx in ((25, 30, "west", 23), (66, 71, "east", 71)):
        ch = D + frame("drab", .4, 1) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6)
        c.box((x0, 21, 88), (x1, 50, 120), ch, only=FACES, **{o: ch + recess(9, 7, 14, 9, "char", -.4)})
        c.box((x0, 50, 94), (x1, 86, 114), ch, only=FACES)
        hcyl(c, "x", (Y, P[1]), 7, bx, bx + 2, lambda k: ("steel", -.2), tuple(fill("steel", .5) + bolts(y=2, pitch=4) + box(None, None, 4, 4, "char", 0) if q == o else None for q in ("west", "east")), n=8)
    # splinter shield: two raked wings and a sill, as the gun turret's
    ins = fill("drab", -.6) + frame("drab", -.2, 1)
    wing = lambda i: D + frame("drab", .5, 1) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6) + hseam(22) + (text("RG1", 9, 9) if i == 3 else text("38T", 9, 9))   # noqa: E731
    cone(c, P, 37, 28, 35, 92, wing, n=8, inside=ins, only=(3, 5))
    cone(c, P, 37, 34, 35, 56, D + frame("drab", .5, 1) + bolts(y=2, pitch=5), n=8, inside=ins, only=(4,))


def bored(p):
    """The bore seen from above: a black slot between two copper rails."""
    return p + Paint(lambda f: [f.set(f.w // 2 + i, y, T("copper", .3) if i in (-4, 3) else T("ink")) for y in range(f.h) for i in range(-4, 4)] and None)


def block(g, z0, z1, w, h, p, up=None, faces=(*FACES, "down"), **kw):
    """A box about the bore, w and h either side of it."""
    return g.box((P[0] - w, Y - h, z0), (P[0] + w, Y + h, z1), p, up=up, only=faces, **kw)


def breech(m):
    g = m.part("breech", parent="carriage", anim=anim("swing", (P[0], Y, P[1]), (1, 0, 0), "aim", scale=0, offset=4))
    side = D + frame("drab", .4, 1) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6)
    z0, z1 = 82, 114
    block(g, z0, z1, 17, 11, side, faces=("east", "west"))
    top = fill("drab", .3) + frame("drab", .6, 1) + box(4, 6, 14, 18, "steel", -.4) + box(5, 7, 12, 16, "steel", .3) + vseam(10, y0=7, y1=23) + bolts(y=7, pitch=9, start=6) + bolts(y=21, pitch=9, start=6)
    block(g, z0, z1, 11, 17, D, up=top, faces=("up", "down"))
    block(g, z0 + 1, z1 - 1, 13, 13, fill("drab", -1), faces=("up", "east", "west"), solid=False)   # behind the chamfers' joints
    n = math.sqrt(.5)
    for s in (1, -1):
        sheet(g, (P[0] + s * 13.6, Y + 13.6, (z0 + z1) / 2), (0, 0, -s), (-s * n, n, 0), z1 - z0, 10, D + bolts(y=4, pitch=7)).facet = "tb"

    def cut(p):
        def fn(f):
            p(f)
            for y in range(f.h):
                for x in range(f.w):
                    if min(x, f.w - 1 - x) + y < 5:
                        f.set(x, y, None)
        return Paint(fn)
    sockets = fill("copper", -.6) + frame("drab", .4, 4) + box(None, None, 4, 26, "drab", .2) + bolts(y=6, pitch=5) + bolts(y=-7, pitch=5)
    for x in (2, 8, 20, 26):
        sockets = sockets + box(x - 1, None, 8, 9, "char", .4)
    block(g, z0, z1, 17, 17, None, faces=("north", "south"), north=cut(fill("drab", -.3) + frame("drab", .4, 1)), south=cut(sockets), solid=False)
    # a hooded sight on the shoulder, and the lamp that says it is live
    g.box((55, Y + 11, 84), (65, Y + 26, 96), D, up=fill("drab", .5) + bolts(y=1, pitch=6), only=(*FACES, "down"), north=fill("ink") + frame("drab", .4, 1) + box(2, 2, 6, 4, "glass", 1) + light(3, 3, 3, 2, "cold", 4))
    g.box((38, Y + 17, 106), (43, Y + 19, 111), fill("char", .5), only=FACES)
    lamp(g, (39, Y + 19, 107), (42, Y + 22, 110), "amber", 0)


def barrel(m):
    g = m.part("barrel", parent="breech", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=8, rate=4, wave="tri"))
    # three clamped sections, each a size smaller; heavy drab couplings between
    for z0, z1, w, h, n in ((42, 84, 8, 10, 4), (-6, 42, 7, 9, 4), (-58, -6, 6, 8, 5)):
        core = fill("char", .4) + box(0, h - 2, 60, 3, "copper", -.1) + shade(0, h + 1, 60, 1, -1.3) + shade(0, 0, 60, 1, .5)
        block(g, z0, z1, w, h, core, up=bored(fill("char", .6)), faces=("up", "down", "east", "west"))
        for k in range(n):
            z = z0 + 12 + 9 * k + (0 if n == 4 else -1)
            if z > 76:
                continue
            cl = S + shade(0, 0, 1, 60, .7) + shade(-1, 0, 1, 60, -1.1) + bolts(x=1, pitch=2 * h - 1, start=2, d=1.6) + box(0, 5, 4, 2, "char", .4) + box(0, -6, 4, 2, "char", .4)
            block(g, z, z + 4, w + 3, h + 3, S, up=bored(fill("steel", .8)), east=cl, west=cl)
    for z0, w, h in ((40, 13, 15), (-8, 11, 13)):
        p = D + frame("drab", .5, 1) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5)
        block(g, z0, z0 + 8, w, h, p, up=bored(fill("drab", .5)))
        for x in (P[0] - w + 3, P[0] + w - 3):
            lug(g, x, Y + h, z0 + 3, "x", "char", 1.2)
    # the muzzle: a heavy end block, scorched, and the rails' own ends past it
    end = fill("steel", -.6) + frame("steel", .2, 2) + bolts(y=3, pitch=4) + bolts(y=-5, pitch=4) + box(None, None, 12, 14, "copper", -.6) + box(None, None, 6, 12, "ink")
    block(g, -70, -58, 11, 13, fill("steel", 0), up=bored(fill("steel", .4) + vseam(-30)) + smudge(11, 0, 14, 7, -1.5), north=end,
          east=fill("steel", 0) + vseam(5) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5) + smudge(12, 13, 7, 18, -1.5),
          west=fill("steel", 0) + vseam(5) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5) + smudge(0, 13, 7, 18, -1.5))
    for x in (42, 51):
        g.box((x, Y - 6, -76), (x + 3, Y + 6, -70), fill("copper", -.8), north=fill("char", -.4), up=fill("copper", -.1) + shade(0, 0, 3, 3, -1.4), only=(*FACES, "down"))


def railgun():
    m = Model("railgun-turret", (3, 5), "none", res=32, contact=0, pose={"aim": .03, "work": 0})
    b = m.part("body")
    base(b)
    bank(b)
    flank(b, -1), flank(b, 1)
    carriage(m)
    breech(m)
    barrel(m)
    return m


def models():
    return [railgun()]
