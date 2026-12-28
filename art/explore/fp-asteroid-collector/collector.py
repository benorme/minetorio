"""Asteroid collector: a pair of station robot arms over an open hold. Each arm
is a yaw drum, a shoulder, two blanket-wrapped booms joined side by side at the
elbow, a wrist and a three-fingered grab. They work by turns: one reaches past
the platform's edge while the other rakes its catch in through the open mouth.
Behind the arms the hold's two bay doors stand open, black radiator inside.

An arm is authored folded: upper boom straight up, forearm hanging beside it.
Angles below are measured in the arm's own plane from straight up toward north."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, h01, hazard, hseam, light, louvre, noise, shade, slots, text, vseam
from shapes import FACES, boom, hcyl, round_cap, sheet, vcyl

painters.PAINT.add("foil")
painters.ERA["asteroid-collector"] = painters.LATE        # built in orbit: no rust, no mud
FLAT = ("north", "south", "east", "west")
RATE = .2                                                 # one arm's whole trip, in turns a second


# ---- surfaces of the space family --------------------------------------------------
def crinkle(d=0, s=7, cell=5, tape=0):
    """Thermal blanket: small flat facets thrown every way, each its own tone,
    with a bright crease where two meet. `tape` runs a silver strip every so many px."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = []
                cx, cy = x // cell, y // cell
                for i in range(cx - 1, cx + 2):
                    for j in range(cy - 1, cy + 2):
                        px, py = (i + h01(i, j, s)) * cell, (j + h01(i, j, s + 1)) * cell
                        near.append((math.hypot(x + .5 - px, y + .5 - py), i, j))
                a, b = sorted(near)[:2]
                k = 2.6 * (h01(a[1], a[2], s + 2) - .5)
                if b[0] - a[0] < .9 and h01(a[1], a[2], s + 2) > h01(b[1], b[2], s + 2):
                    k = 1.9 + k * .4
                f.set(x, y, T("foil", d + k))
                if tape and y % tape == tape - 2:
                    f.set(x, y, T("stainless", .3 if x % 6 else -1.2))
    return Paint(fn)


def quilt(d=.7, w=10, h=10, y0=0):
    """White insulation in stitched panels: big, quiet, a tuft at each crossing."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                X, Y = x % w, (y + y0) % h
                k = d + .5 * (h01(x // w, (y + y0) // h, 3) - .5)
                k += -.9 if Y == h - 1 else .35 if Y == 0 else 0
                k += -.7 if X == w - 1 else 0
                f.set(x, y, T("white", k))
    return Paint(fn)


def wrap(n, bands=(), d=.9):
    """Blanket sleeve on a boom: laced every eleven px, dark clamps at `bands`."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("white", d + .5 * (noise(x, y * .7, 9, n) - .5) - (.9 if y % 11 == 5 else 0) + (.4 if y % 11 == 6 else 0)))
        for y0, h in bands:
            for y in range(y0, y0 + h):
                for x in range(f.w):
                    if 0 <= y < f.h:
                        f.set(x, y, T("graphite", 1.6 if y == y0 else .7))
    return Paint(fn)


def under(top, y0):
    """Foil from row y0 down, the seam lapped with a dark line."""
    def fn(f):
        top(f)
        g = crinkle(-.2)(painters.Face(f.w, f.h, pal=f.pal))
        for y in range(y0, f.h):
            for x in range(f.w):
                if f.px[y][x]:
                    f.px[y][x] = T("graphite", .6) if y == y0 else g.px[y][x]
    return Paint(fn)


def ink(s, x, y):
    return text(s, x, y, "ink", 0)


def radiator(f):
    """Black panel, silver tubes across it, a manifold down each end."""
    for y in range(f.h):
        for x in range(f.w):
            t = T("graphite", -.4)
            if y % 5 == 2:
                t = T("steel", -.6)
            elif y % 5 == 3:
                t = T("graphite", -1.6)
            if x < 2 or x >= f.w - 2 or y < 1 or y >= f.h - 1:
                t = T("alu", .5 if x in (0, f.w - 1) or y in (0, f.h - 1) else -.8)
            f.set(x, y, t)


def alu(d=0):
    return fill("alu", d)


# ---- the hold ----------------------------------------------------------------------
def flip(s, lo, hi):
    """The same box on the west (s 0) or, mirrored, on the east."""
    return (lo, hi) if s == 0 else ((96 - hi[0], lo[1], lo[2]), (96 - lo[0], hi[1], hi[2]))


def hold(b):
    dk = fill("char", .1)
    web = dk + shade(0, 0, 99, 1, .9) + shade(0, 1, 99, 1, -1.1)
    deck = fill("char", .5) + slots((.9, .2, -.4, -.4, -.4, -.4, -1.3, 0), "v") + bolts(y=2, pitch=8)
    rubbed = Paint(lambda f: [add(f, x, z, 1.5 * (1 - z / 50)) for c in (25, 55) for x in range(c - 7, c + 7) for z in range(2, 48)
                              if h01(x, z // 16, 17) > .55 and h01(x, z, 18) > .12] and None)      # where rock is dragged in
    # berthing frame, held to the platform by four latches
    b.box((8, 2, 3), (88, 8, 93), web, up=deck + rubbed + box(0, 0, 80, 2, "alu", .4),
          north=web + hazard(10, 1, 14, 4) + hazard(-10, 1, 14, 4) + light(30, 2, 20, 2, "cold", 5))
    for x in (0, 84):
        for z in (0, 84):
            b.box((x, 0, z), (x + 12, 4, z + 12), fill("graphite", 1.2), up=fill("graphite", 1.8) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8))
            b.box((x + 3, 4, z + 3), (x + 9, 11, z + 9), alu(-.4) + hseam(3), up=alu(.4) + box(2, 2, 2, 2, "ink"))
    # side walls: foil below, tile above, a lit lining
    lining = fill("graphite", 1.3) + slots((0,) * 8 + (1.1, -1.2), "v") + light(3, 3, 99, 2, "cold", 5)
    for s, out, inn in ((0, "west", "east"), (1, "east", "west")):
        b.box(*flip(s, (16, 8, 26), (21, 37, 76)), under(quilt(), 15), up=alu(.7) + bolts(x=2, pitch=6), **{inn: lining})
        # flared cheek guiding rock into the mouth
        a = 28.5 if s == 0 else -28.5
        px = 16 if s == 0 else 80

        def cheek(f, near_left=(s == 0), p=under(quilt(), 18)):
            p(f)
            for x in range(f.w):
                u = (x if near_left else f.w - 1 - x) / f.w            # 0 at the tip
                for y in range(f.h):
                    if y < 14 * (1 - u):
                        f.set(x, y, None)

        def cheekin(f, near_left=(s == 1), p=lining):
            cheek(f, near_left, fill("graphite", 1.3) + slots((0,) * 8 + (1.1, -1.2), "v"))
        lo, hi = (px if s == 0 else px - 3, 8, 0), (px + 3 if s == 0 else px, 37, 26)
        b.box(lo, hi, None, solid=False, rot=("y", a, (px, 8, 26)), **{out: Paint(cheek), inn: Paint(cheekin)})
        d = 1 if s == 0 else -1
        boom(b, (px + 1.5 * d, 36.5, 27), (px - 11 * d, 23.5, 3.8), 5, 3, alu(.7) + bolts(y=2, pitch=5), alu(-.2))
        b.box(*flip(s, (3, 8, 2), (7, 25, 6)), alu(-.1) + light(1, 2, 2, 4, "amber", 0))
        # arm pedestal, standing on the frame outside the wall
        ped = crinkle(-.1, 5) + frame("alu", .3, 2) + bolts(y=0, pitch=4, start=3)
        lab = ped + box(3, 5, 10, 9, "white", 1.2) + ink("12"[s], 6, 7)
        b.box(*flip(s, (9, 8, 36), (23, 37, 52)), ped, up=alu(.5) + bolts(y=1, pitch=4), **{out: lab})
        vcyl(b, (18 if s == 0 else 78, 44), 7, 37, 44, fill("graphite", .9) + hseam(3), alu(.4) + bolts(y=2, pitch=4), n=8)
    # rear block: avionics, and the back wall of the hold, kept low so that the load shows over it
    pan = under(quilt(.8, 14, 11), 14)
    end = pan + box(0, 0, 2, 99, "alu", .2) + box(-1, 0, 2, 99, "alu", .2)
    b.box((14, 8, 74), (82, 32, 89), pan, north=lining, up=alu(.3) + vseam(22, 45) + frame("alu", .8, 2) + bolts(y=4, pitch=7),
          south=end + ink("9 T", 5, 4), east=end + louvre(4, 4, 7, 8), west=end + louvre(4, 4, 7, 8))
    # a sensor head on a mast looks out over the arms for rock
    b.box((17, 32, 82), (21, 56, 86), alu(.2) + hseam(11), up=None, down=None)


def lookout(m):
    p = m.part("lookout", anim=anim("swing", (19, 0, 84), (0, 1, 0), "work", scale=70, offset=-35, rate=RATE / 2, wave="tri"))
    p.box((12, 56, 79), (26, 63, 87), quilt(.8, 7, 9), up=alu(.2), down=fill("graphite", 0),
          north=fill("graphite", .4) + box(1, 1, 5, 5, "glass", 1) + box(2, 2, 2, 2, "glass", 4) + box(-2, 1, 5, 5, "glass", 1) + box(-3, 2, 2, 2, "glass", 4) + light(None, 3, 2, 2, "red", 0),
          south=fill("graphite", .8) + slots((.5, -1), "v"))
    p.box((11, 63, 76), (27, 65, 87), fill("graphite", 1), only=FACES, down=fill("graphite", -1))


def outlets(b):
    """The same delivery tray on the three sides that face the platform."""
    roll = fill("stainless", -.2) + slots((.6, 0, -1.7), "v")
    for d in ("south", "east", "west"):
        lo, hi = {"south": ((34, 8, 88), (62, 17, 96)), "west": ((4, 8, 57), (12, 17, 85)), "east": ((84, 8, 57), (92, 17, 85))}[d]
        up = roll if d == "south" else fill("stainless", -.2) + slots((.6, 0, -1.7), "h")
        b.box(lo, hi, fill("graphite", .8) + hseam(2), up=up + frame("char", .6, 1), only=FACES)
        # hatch over it
        lo, hi = {"south": ((34, 17, 88), (62, 32, 91)), "west": ((12, 17, 57), (16, 34, 85)), "east": ((80, 17, 57), (84, 34, 85))}[d]
        door = frame("alu", .5, 2) + box(2, 2, 24, 13, "graphite", -1) + light(4, 3, 20, 1, "cold", 6) + shade(2, 8, 24, 1, 1.4) + shade(2, 12, 24, 1, 1.4)
        b.box(lo, hi, alu(0), up=alu(.5), only=FACES, **{d: alu(0) + door})


def doors(b):
    """Bay doors folded back: radiator on the inside, tile on the outside."""
    for s in (0, 1):
        lo, hi = flip(s, (-1, 40, 54), (16, 42, 92))
        b.box(lo, hi, alu(.3), up=Paint(lambda f: _turned(radiator, f)), down=quilt(.6, 13, 12), solid=False,
              rot=("z", -16 if s == 0 else 16, (16 if s == 0 else 80, 40, 73)))
        for z in (60, 84):
            b.box(*flip(s, (13, 36, z), (19, 41, z + 4)), fill("graphite", 1))


def _turned(fn, f):
    """Paint a face on its side."""
    g = painters.Face(f.h, f.w, pal=f.pal)
    fn(g)
    for y in range(f.h):
        for x in range(f.w):
            f.px[y][x] = g.px[x][y]


def rock(m, s, d=0):
    """Broken rock: large flat facets, a lit arris between some, almost no grain."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = sorted((math.hypot(x + .5 - (i + h01(i, j, s)) * 8, y + .5 - (j + h01(i, j, s + 1)) * 8), h01(i, j, s + 2))
                              for i in range(x // 8 - 1, x // 8 + 2) for j in range(y // 8 - 1, y // 8 + 2))
                k = 2.4 * (near[0][1] - .5) + (.9 if near[1][0] - near[0][0] < .8 and near[0][1] > near[1][1] else 0)
                f.set(x, y, T(m, d + k - (.8 if h01(x, y, s) > .97 else 0)))
    return Paint(fn)


def load(m):
    """What is in the hold; its own part, so that the game can leave it out."""
    p = m.part("load")
    for c, r, ax, a, mat, d in (((37, 18, 64), (10, 10, 9), (.2, 1, .4), 31, "stone", .5), ((37, 19, 64), (8, 8, 9), (1, .2, .6), 52, "stone", 1),
                                ((61, 17, 63), (9, 9, 8), (.4, 1, 0), -27, "iron", 1), ((49, 29, 66), (7, 7, 7), (.6, 1, .3), 50, "steel", .3),
                                ((49, 12, 51), (6, 4, 5), (0, 1, .4), 12, "steel", -1)):
        lo, hi = [k - q for k, q in zip(c, r)], [k + q for k, q in zip(c, r)]
        p.box(lo, hi, rock(mat, c[0], d), only=("up", "north", "east", "west", "south"), solid=False, rot=(ax, a, c)).facet = "lr"


# ---- the arms ----------------------------------------------------------------------
SH, EL, WR = 51, 105, 53                                  # pivot heights, as authored
OUT, HOME = (60, 98, 95), (30, 205, 186)                  # upper boom, forearm, grab: reaching, and over the hold


def joint(p, x0, x1, y, z, r, m="graphite", d=.8):
    hcyl(p, "x", (y, z), r, x0, x1, lambda k, L=x1 - x0: (m, d + (.8 if k in (0, L - 1) else -1.2 if k in (1, L - 2) else 0)),
         (alu(.2) + box(None, None, 4, 4, "graphite", .5),) * 2, n=8)


def palm(f):
    """The grab's face: a ring of rubber pads round a small dark lens. No lamps:
    two of them made it a face."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, T("ink", 0) if r < 1.5 else T("graphite", 1.8) if r < 2.6 else T("graphite", .2) if r < 3.6
                  else T("rubber", -1 if math.degrees(math.atan2(y + .5 - c, x + .5 - c)) % 60 < 14 else 1.8) if r < 6 else T("alu", -.6))


def core(p, x, y0, y1):
    """Behind the hairline joints of a boom's facets."""
    p.box((x - 3, y0, 41), (x + 3, y1, 47), fill("white", -1.4), only=FLAT, solid=False).raw = True


def arm(m, s):
    """West arm (s 0) or its mirror image. They run half a trip apart."""
    X = (lambda v: v) if s == 0 else (lambda v: 96 - v)
    tag = "12"[s]
    a, b = (HOME, OUT) if s == 0 else (OUT, HOME)

    def swing(name, x, y, z, va, vb, parent=None):
        return m.part(name + tag, parent=parent, anim=anim("swing", (x, y, z), (-1, 0, 0), "work", scale=vb - va, offset=va, rate=RATE, wave="tri"))
    xs = lambda p, q: tuple(sorted((X(p), X(q))))         # noqa: E731
    # shoulder and upper boom
    u = swing("upper", X(18), SH, 44, a[0], b[0])
    joint(u, *xs(10, 26), SH, 44, 7)
    vcyl(u, (X(18), 44), 5, SH + 5, EL - 4, wrap(1, ((0, 4), (20, 2), (41, 5))), None, n=8)
    core(u, X(18), SH + 5, EL - 4)
    joint(u, *xs(11, 24), EL, 44, 6, "graphite", .8)
    # elbow and forearm
    f = swing("fore", X(33), EL, 44, a[1] - a[0] - 180, b[1] - b[0] - 180, "upper" + tag)
    joint(f, *xs(24, 40), EL, 44, 6, "alu", .1)
    vcyl(f, (X(33), 44), 5, WR + 4, EL - 4, wrap(4, ((0, 5), (27, 2), (43, 3))), None, n=8)
    core(f, X(33), WR + 4, EL - 4)
    # wrist and grab
    g = swing("grab", X(33), WR, 44, a[2] - a[1], b[2] - b[1], "fore" + tag)
    joint(g, *xs(27, 39), WR, 44, 6)
    vcyl(g, (X(33), 44), 7, WR - 12, WR - 5, fill("graphite", .7) + hseam(2), alu(0), n=8)
    g.box((X(33) - 7, WR - 12, 37), (X(33) + 7, WR - 11, 51), None, down=round_cap(Paint(palm), 7.2, 8), solid=False).facet = "lrtb"
    for k in range(3):
        q = math.tau * k / 3 + (math.pi / 2 if s == 0 else -math.pi / 2)     # one finger toward the middle, none square to the wall
        e, t = (math.sin(q), math.cos(q)), (math.cos(q), -math.sin(q))
        at = lambda r, y: (X(33) + e[0] * r, y, 44 + e[1] * r)   # noqa: E731
        p = m.part("finger%s%d" % (tag, k + 1), parent="grab" + tag,
                   anim=anim("swing", at(6, WR - 10), (-t[0], 0, -t[1]), "work", scale=-27, offset=27, rate=2 * RATE, wave="tri"))
        n = (e[0], 0, e[1])
        boom(p, at(6, WR - 9), at(12, WR - 20), 5, 4, alu(.3), alu(-.3), up=n)
        boom(p, at(12, WR - 19), at(5, WR - 31), 5, 3, fill("steel", .2) + shade(0, 0, 5, 3, 1.4), fill("steel", -.6), up=n)
        d = (-e[0] * 7 / 13.9, -12 / 13.9, -e[1] * 7 / 13.9)      # close the tip
        tt = (t[0], 0, t[1])
        uu = d[1] * tt[2] - d[2] * tt[1], d[2] * tt[0] - d[0] * tt[2], d[0] * tt[1] - d[1] * tt[0]
        tip = at(5, WR - 31)
        sheet(p, [a - .5 * b for a, b in zip(tip, d)], tt, uu, 5, 3, fill("steel", 1), raw=True)


def collector():
    m = Model("asteroid-collector", (3, 3), "none", res=32, contact=0, pose={"work": .925 / RATE})
    b = m.part("body")
    hold(b), outlets(b), doors(b)
    load(m), lookout(m)
    arm(m, 0), arm(m, 1)
    m.attach = {"hand": {"part": "grab1", "pos": [33, WR - 21, 44]}, "hand2": {"part": "grab2", "pos": [63, WR - 21, 44]}}
    return m


def models():
    return [collector()]
