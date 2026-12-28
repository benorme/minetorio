"""Artillery turret: a railway gun put down on a platform. One big built-up gun
lies in a cradle between two deep plate girders; the whole carriage turns on a
ring rail bolted together from sections, held level by four jacked legs. A shell
lies ready on a roller tray at the middle of every side (the base has no front),
and the davit at the tail lifts them to the breech."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING, T, add, bars, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, plate, recess, ribs,
                      run, shade, slots, text, vseam)
from shapes import FACES, bar, hcyl, lamp, lug, pipe, round_cap, strut, vcyl

NAME = "artillery-turret"
painters.PAINT.add("drab")
painters.ERA[NAME] = painters.NEW             # late plant that works in dirt: painted, sealed, few chips

C = (48, 48)
AX, TZ = 66, 44                               # the trunnion: height, and place along the carriage
ELEV = 32
D = fill("drab")
DK = fill("char", .2)
FLAT = ("north", "south", "east", "west")


# ---- the shell ---------------------------------------------------------------------
def shell(b, axis, c, a0, nose=1, under=False):
    """A shell lying along an axis: base, copper driving band, painted body, bare
    fuze. 26 long, 8 across; the nose points up the axis (nose 1) or down it."""
    def lay(z0, z1, r, tone):
        lo, hi = (a0 + z0, a0 + z1) if nose > 0 else (a0 + 26 - z1, a0 + 26 - z0)
        hcyl(b, axis, c, r, lo, hi, lambda a: tone(z0 + a if nose > 0 else z1 - 1 - a), n=8, under=under)
        if r <= 4:
            b.boxes.pop()                     # the dark core; the next length covers the joint
    lay(0, 17, 4, lambda a: ("copper", 1.2 if a == 4 else .3) if 3 <= a < 6 else ("steel", -.6) if a < 1 else ("safety", .2) if 14 <= a < 16 else ("graphite", 2))
    lay(17, 22, 3, lambda a: ("graphite", 2.1))
    lay(22, 26, 2, lambda a: ("steel", .8 if a < 25 else 0))
    back, front = {"x": ("west", "east"), "z": ("north", "south")}[axis][::nose]
    y, q = c
    for z, r, d, p in ((0, 4, back, fill("steel", -.4) + box(None, None, 2, 2, "char", 0)), (16, 4, front, fill("graphite", 1)), (21, 3, front, fill("graphite", 1)), (25, 2, front, fill("steel", .4))):
        k = a0 + z if nose > 0 else a0 + 25 - z
        lo, hi = ((k, y - r, q - r), (k + 1, y + r, q + r)) if axis == "x" else ((q - r, y - r, k), (q + r, y + r, k + 1))
        b.box(lo, hi, None, solid=False, **{d: round_cap(p, r + .2, 8)}).facet = "lrtb"


# ---- what stands still ---------------------------------------------------------------
def ring(f):
    """The ring girder unrolled: flanges, eight bolted splices, a shell door behind each tray."""
    fill("char", 0)(f)
    for x in range(f.w):
        for y, d in ((0, 1.2), (1, .6), (2, -1.5), (f.h - 1, .3), (f.h - 2, .7), (f.h - 3, -1)):
            add(f, x, y, d)
    for k in range(8):
        X = 16 + 32 * k
        f.rect(X - 5, 2, 10, f.h - 4, T("drab", .2))
        for y in range(2, f.h - 2):
            add(f, X - 1, y, -1.8), add(f, X, y, .5), add(f, X - 5, y, .5), add(f, X + 4, y, -.6)
            if y % 3 == 0:
                add(f, X - 4, y, 1.2), add(f, X + 3, y, 1.2)
    for k in range(4):
        X = 64 * k
        for i in range(-9, 9):
            for y in range(3, f.h - 2):
                x = (X + i) % f.w
                f.set(x, y, T("ink", 0) if abs(i + .5) < 7 else T("safety", .2) if (y + i) // 3 % 2 else T("ink", 1))


def reach(f, x, y, n=16):
    """How far out a texel lies, measured as the sixteen-sided ring is."""
    a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
    return max(a * math.sin(math.tau * k / n) + b * math.cos(math.tau * k / n) for k in range(n))


def bed(f):
    """Seen from above round the turntable: the rail, bright where the rollers run."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = reach(f, x, y)
            f.set(x, y, T("char", .9) if r > c - 1.3 else T("char", -.6) if r > c - 2.3 else T("steel", 1) if r > c - 4 else T("ink", 0))


def tray(b, side):
    """A roller tray at the middle of a side with one shell on it. Shells go in here."""
    lo, hi = {"south": ((31, 87), (65, 96)), "north": ((31, 0), (65, 9)), "east": ((87, 31), (96, 65)), "west": ((0, 31), (9, 65))}[side]
    ns = side in ("north", "south")
    face = D + frame("drab", .4, 1) + box(4, 2, 14, 4, "ink") + text("", 0, 0) + box(-9, 2, 5, 4, "char", 0) + light(-7, 3, 2, 1, "amber", 0) + shade(0, -1, 40, 1, -1)
    top = fill("ink", 1) + Paint(lambda f: [f.set(x, y, T("steel", (.6, -.5)[(x if ns else y) % 4])) for y in range(f.h) for x in range(f.w) if (x if ns else y) % 4 < 2] and None)
    b.box((lo[0], 0, lo[1]), (hi[0], 8, hi[1]), D, up=top, only=("up", *FLAT), **{s: face if (s in ("north", "south")) == ns else D for s in FLAT})
    for a in (0, 32):                                         # end chocks
        c0 = (lo[0] + a, 8, lo[1]) if ns else (lo[0], 8, lo[1] + a)
        c1 = (lo[0] + a + 2, 13, hi[1]) if ns else (hi[0], 13, lo[1] + a + 2)
        b.box(c0, c1, D, up=fill("drab", .7), only=FACES)
    mid = {"south": 92, "north": 4, "east": 92, "west": 4}[side]
    shell(b, "x" if ns else "z", (12, mid), 35, 1 if side in ("south", "west") else -1)


def base(b):
    beam = DK + shade(0, 0, 200, 1, .9) + shade(0, 1, 200, 1, -1.2) + shade(0, -1, 200, 1, .5)
    for k, a in enumerate((45, -45)):
        b.box((42, 4, -8), (54, 15 - k, 104), beam, up=fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7), only=FACES, rot=("y", a, (48, 4, 48)), solid=False)
    for x in (8, 88):
        for z in (8, 88):
            b.box((x - 8, 0, z - 8), (x + 8, 3, z + 8), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6), only=FACES)
            s = D + hseam(3) + bolts(y=1, pitch=3) + shade(0, -3, 20, 3, -.8)
            b.box((x - 5, 3, z - 5), (x + 5, 20, z + 5), s, up=fill("drab", .6) + box(None, None, 6, 6, "ink"), only=FACES)
            b.box((x - 2, 20, z - 2), (x + 2, 25, z + 2), fill("steel", 0) + slots((.6, -1.2)), up=fill("steel", .8), only=FACES)
    b.box((20, 0, 20), (76, 5, 76), fill("ink", 0), only=FLAT).raw = True      # the dark under the ring
    vcyl(b, C, 40, 4, 18, Paint(ring), Paint(bed), rim=False)
    for s in FLAT:
        tray(b, s)


# ---- the carriage --------------------------------------------------------------------
WEB = ((13, 27), (13, 41), (34, 75), (54, 75), (89, 41), (89, 27))                 # (z, y), the girder's outline


def inside(z, y):
    lim = 41 + (z - 13) * 34 / 21 if z < 34 else 75 if z < 54 else 75 - (z - 54) * 34 / 35
    return y < lim


def web(east, d=0, mark=None):
    """One girder's plate, 76 by 48, cut to its outline; stiffeners, rivets, stencils."""
    def fn(f):
        (fill("drab", d) + (mark or NOTHING))(f)
        for i in range(f.w):
            z = 13 + (f.w - 1 - i if east else i) + .5
            for j in range(f.h):
                y = 75 - j - .5
                if not inside(z, y):
                    f.set(i, j, None)
                    continue
                k = int(z) % 15
                if k == 9:
                    add(f, i, j, .9)
                elif k == 10:
                    add(f, i, j, .3)
                elif k == (11 if not east else 8):
                    add(f, i, j, -1.3)
                elif k in (7, 12) and j % 4 == 1:
                    add(f, i, j, .9)
    return Paint(fn)


def girder(t, x, out):
    """A fish-bellied plate girder, 7 across the flanges."""
    e = out == "east"
    marks = NOTHING if e else text("64T", 57, 38)
    sides = {out: web(e, 0, marks), "west" if e else "east": web(not e, -1)}
    t.box((x + 2, 27, 13), (x + 5, 75, 89), None, solid=False, **sides).facet = "lrtb"
    fl = fill("drab", .4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4)
    ed = fill("drab", .5)
    t.box((x, 27, 13), (x + 7, 31, 89), ed, up=fl, only=("up", "east", "west"))
    for a, b in (((41, 14), (75, 35)), ((41, 88), (75, 53))):
        strut(t, "x", (x, x + 7), a, b, ed, 3).paint.update(north=fl, south=fl, down=None, up=None)
    t.box((x - 1, 74, 33), (x + 8, 77, 55), ed, up=fl, only=FACES)
    t.box((x - 1, 27, 11), (x + 8, 42, 14), ed, north=fl, only=FACES), t.box((x - 1, 27, 87), (x + 8, 42, 90), ed, south=fl + hazard(0, -1, 9, 6), only=FACES)
    lug(t, x + 2, 77, 44, "z", "char", 1)
    # trunnion: a bearing let into the girder, its cap bolted down
    b0, b1 = (x + 4, x + 11) if e else (x - 4, x + 3)
    cap = fill("char", .6) + box(None, None, 6, 6, "steel", .4) + box(None, None, 2, 2, "ink")
    hcyl(t, "x", (AX, TZ), 7, b0, b1, lambda k: ("char", .7), (None, cap) if e else (cap, None), n=8)


def slit(x, y, w):
    """Vision blocks behind an armoured visor: a hood, a dark slot, dim lit glass."""
    def fn(f):
        X = x
        for i in range(X - 1, X + w + 1):
            f.set(i, y - 2, T("drab", 1.2)), f.set(i, y - 1, T("drab", .5)), f.set(i, y + 4, T("drab", .9))
            for j in range(4):
                f.set(i, y + j, T("ink", 0))
        for i in range(X, X + w):
            if (i - X) % 6 != 5:
                f.set(i, y + 1, ("cold", 2, 1)), f.set(i, y + 2, ("cold", 4 if (i - X) % 6 == 1 else 3, 1))
    return Paint(fn)


def deck(f):
    (fill("char", .5) + chequer())(f)
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            if reach(f, x, y) > c - 2:
                f.set(x, y, T("drab", .8))


def race(f):
    """The turntable's edge: rollers in a dark race under the deck's drab rim."""
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("drab", .3 + (.6 if y == 0 else -1.2 if y == 3 else 0)) if y < 4
                  else T("steel", (.2, 1, .2, -.8)[x % 7]) if x % 7 < 4 else T("ink", 0))


def carriage(m):
    t = m.part("carriage", anim=anim("swing", (48, 0, 48), (0, -1, 0), "aim", scale=360))
    vcyl(t, C, 35, 18, 27, Paint(race), Paint(deck), rim=False)
    girder(t, 27, "west"), girder(t, 62, "east")
    t.box((34, 27, 14), (62, 38, 19), D + frame("drab", .3, 1) + bolts(y=2, pitch=5), only=("north", "south", "up"))
    t.box((34, 27, 83), (62, 39, 89), D, up=fill("drab", .5) + bolts(y=1, pitch=6), only=("north", "south", "up"), south=D + bolts(y=1, pitch=5) + hazard(0, -1, 28, 6))
    # the elevating ram, under the cradle's nose
    vcyl(t, (48, 24), 5, 27, 50, D + hseam(3, 18) + bolts(y=1, pitch=3), fill("char", .6), n=8, rim=False)
    vcyl(t, (48, 24), 2, 50, 68, fill("stainless", .8), None, n=8)
    # layer's cab one side: sealed, a lit slit, a hooded sight on its roof
    k = D + bolts(y=1, pitch=5) + shade(0, 4, 40, 1, -.8)
    b = t.box((69, 27, 32), (83, 58, 58), k, only=FACES, up=fill("drab", .5) + frame("drab", .9, 1) + recess(3, 10, 8, 12, None, -.6),
              east=k + slit(4, 8, 17) + text("F2", 4, 20) + door(-13, 5, 11, 25) + slit(16, 8, 5), north=k + slit(2, 8, 11),
              south=k + louvre(2, 14, 10, 12) + light(-4, 3, 2, 1, "amber", 0))
    t.box((73, 58, 36), (79, 65, 44), DK, up=fill("char", .8), north=fill("ink", 0) + frame("char", .8, 1) + light(2, 2, 2, 2, "cold", 4), only=FACES)
    t.box((74, 58, 52), (78, 60, 56), fill("char", .6), only=FACES)
    lamp(t, (75, 60, 53), (77, 63, 55), "amber", 0)
    # power pack the other side: pump, radiator, hoses to the ram
    q = D + frame("drab", .3, 1)
    t.box((13, 27, 34), (27, 47, 62), q, west=q + louvre(3, 4, 12, 12) + recess(17, 4, 8, 12, None, -.3), south=q + plate(3, 4), up=fill("char", 0) + frame("drab", .6, 2), only=FACES)
    pipe(t, [(22, 48, 36), (22, 48, 24), (22, 33, 24), (31, 33, 24)], 2, "rubber", 1.2)
    # the davit on the tail
    t.box((62, 27, 72), (75, 33, 84), DK + bolts(y=1, pitch=5), up=fill("char", .6), only=FACES)
    t.box((69, 33, 75), (74, 92, 80), D + hseam(20, 40) + frame("drab", .3, 1), up=fill("drab", .8), only=FACES)
    with t.rotated("y", 30, (71.5, 86, 77.5)):
        t.box((40, 85, 75), (69, 90, 80), D + bolts(y=1, pitch=5) + hazard(0, 0, 4, 5, 2), up=fill("drab", .7), only=("up", "down", "north", "south", "west"))
        t.box((44, 81, 74), (51, 87, 81), fill("char", .6), only=FACES)
    bar(t, (71, 62, 77), (56, 85, 86), fill("steel", 0), 2)
    t.box((50, 71, 89), (51, 82, 90), None, only=FLAT, side=Paint(lambda f: [f.set(0, y, T("steel", .8 if y % 2 else -1)) for y in range(f.h)] and None))
    shell(t, "x", (67, 89), 38, under=True)
    return t


# ---- the gun -----------------------------------------------------------------------
def gun(m):
    g = m.part("cradle", parent="carriage", anim=anim("swing", (48, AX, TZ), (1, 0, 0), "aim", scale=0, offset=ELEV))
    side = D + hseam(3) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + shade(0, -2, 60, 2, -.9)
    g.box((36, 53, 12), (60, 66, 60), side, up=fill("ink", 1) + frame("drab", .7, 2), east=side + text("380", -16, 5), west=side + text("380", 6, 5), down=fill("drab", -1), north=D + frame("drab", .4, 1), south=D + frame("drab", .3, 1))
    for x in (42, 54):                                        # recuperators over the gun
        hcyl(g, "z", (81, x), 4, 8, 58, lambda k: ("char", .9) if k in (2, 3, 46, 47) else ("drab", .3), (fill("char", .5) + box(None, None, 2, 2, "steel", 1), fill("char", .3) + box(None, None, 2, 2, "steel", 1)), n=8)
    for z in (13, 50):                                        # the yokes that hold them
        g.box((36, 66, z), (60, 79, z + 5), D + bolts(y=1, pitch=4), only=FACES)
    r = m.part("barrel", parent="cradle", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=9, rate=4, wave="tri"))
    c = (AX, 48)
    hcyl(r, "z", c, 10, -2, 62, lambda k: ("char", 1 if k < 2 else -1 if k == 2 else .5) if k < 5 else ("steel", 1.1 if k < 14 else -.4), (fill("char", .4), None), n=16)
    r.boxes.pop()
    hcyl(r, "z", c, 7, -74, -2, lambda k: ("char", 1.5 if k in (22, 23, 46, 47, 68, 69) else -.9 if k in (24, 48, 70) else .6) if k > 16 else ("steel", -1.4), n=8)
    # muzzle brake: a forged block with two gas ports right through each side, the tube showing inside
    def port(f):
        (fill("char", .7) + shade(0, 0, 30, 1, .8) + shade(0, -1, 30, 1, -.8))(f)
        for x in (3, 11):
            f.rect(x, 3, 5, f.h - 6, None)
            for j in range(3, f.h - 3):
                add(f, x - 1, j, .7), add(f, x + 5, j, -.7)
    cheek = Paint(port)
    vents = fill("char", 1) + shade(3, 0, 16, 40, -.4) + box(5, 3, 12, 2, "ink") + box(5, 11, 12, 2, "ink")
    r.box((37, 58, -75), (59, 74, -57), cheek, up=vents, down=fill("char", -.4), north=fill("char", 1.1) + frame("char", 1.5, 1), south=fill("char", .2), only=("up", "down", *FLAT), solid=False)
    r.box((41, 59, -76), (55, 73, -75), None, solid=False, north=round_cap(fill("steel", .4), 6.6, 8) + Paint(lambda f: [f.set(x, y, T("ink", 0)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 4.4] and None)).facet = "lrtb"
    for lo, hi, d in (((37, 59, -74), (59, 60, -58), "up"), ((37, 72, -74), (59, 73, -58), "down"), ((37, 58, -74), (59, 74, -73), "south"), ((37, 58, -59), (59, 74, -58), "north")):
        r.box(lo, hi, fill("ink", 0) if d in ("up", "down") else fill("char", -1.6), only=(d,), solid=False).raw = True      # the chamber the ports open into
    # breech ring and its sliding block
    e = fill("char", .3) + frame("char", .8, 1)
    r.box((36, 54, 62), (60, 78, 80), e + bolts(y=2, pitch=5) + vseam(6), up=fill("char", .7) + hseam(5) + bolts(y=2, pitch=5),
          south=e + box(None, None, 14, 14, "steel", -.2) + frame("char", .8, 1) + box(None, None, 8, 8, "steel", .8) + box(None, None, 3, 3, "ink") + box(3, 3, 2, 18, "steel", .5))
    r.box((60, 62, 66), (66, 70, 76), fill("steel", 0) + hseam(3), only=FACES)
    return g


def artillery():
    m = Model(NAME, (3, 3), "none", res=32, contact=0, pose={"aim": .08, "work": 0})
    base(m.part("body"))
    carriage(m)
    gun(m)
    for p in m.parts[1:]:
        for q in p.boxes:
            q.clean = True
    return m


def models():
    return [artillery()]
