"""Stone furnace A: a charcoal blast furnace stack. A square, very steep pyramid
of firebrick in iron corner straps, open at the top, an arched fire mouth low on
each of its four faces, standing on an iron pallet over timber sleepers."""
import math
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, fill, h01, noise, planks, pocket, run, shade, smudge, text
from shapes import lug, sheet

EARTH = {"firebrick": "#a88e62", "burnt": "#7d5836"}
palette.PALETTE.ramps.update({k: palette.make(earth=EARTH).ramps[k] for k in EARTH})     # the painters look tones up here
C = 32
Y0, Y1, R0, R1 = 9, 109, 27, 10                  # foot and lip of the stack: height, half width
RISE, LEAN = Y1 - Y0, R0 - R1
ANG = math.degrees(math.atan2(LEAN, RISE))
L = round(math.hypot(RISE, LEAN)) - 3                # the plates stop inside the collar
SIDES = ("south", "north", "east", "west")
BW, BH = 8, 4


def half(y):
    return R0 - LEAN * (y - Y0) / RISE


def tone(row, col, s):
    """One brick: mostly straw, a few pale, a few burnt brown."""
    h = h01(col, row, 7 + s)
    return ("burnt", .9 + h01(col, row, 3)) if h > .9 else ("firebrick", (h01(col, row, 11 + s) - .5) * 1.7 + .15)


def brick(x, y, s=0):
    """Texel of the wall, y counted up from the foot. Every fourth course is headers."""
    row, k = y // BH, y % BH
    w = BW // 2 if row % 4 == 3 else BW
    xx = x + 400 + (w // 2 if row % 2 else 0)
    if k == BH - 1 or xx % w == 0:
        return "burnt", -1.0
    m, t = tone(row, xx // w, s)
    return m, t + (.45 if k == BH - 2 else -.25 if k == 0 else 0)


def soot(f, i, j, a):
    """Darken by a (0 to 1): straw, then brown, then black."""
    t = f.get(i, j)
    if t and len(t) == 2:
        a += .28 * (noise(i, j, 5, 4) - .5) * min(1, a * 4)
        m, k = t
        if a > .3 and m == "firebrick":
            m, k = "burnt", k + .8
        f.px[j][i] = (m, k - 3.4 * max(0, a))


def wall(s, mouth):
    def fn(f):
        for j in range(f.h):
            y = f.h - 1 - j
            for i in range(f.w):
                u = i + .5 - f.w / 2
                if mouth and abs(u) < 10 and y < 23:
                    f.set(i, j, None)
                    continue
                m, k = brick(i - f.w // 2, y, s)
                f.set(i, j, T(m, k))
                top = max(0, (y - 62) / 34) ** 1.3 * (.75 + .6 * noise(i, 0, 4, s))
                plume = max(0, 1 - abs(u) / max(1, 12 - (y - 22) * .16)) * max(0, 1 - (y - 22) / 34) * 1.0 if y >= 20 else 0
                soot(f, i, j, max(top, plume))
    return Paint(fn)


def straps(b, w=5):
    """Angle iron up each arris, a leg on either face, bolted through the brick."""
    def leg(f, side):
        for j in range(f.h):
            for i in range(f.w):
                e = i if side > 0 else f.w - 1 - i           # 0 at the arris
                k = .9 if e == 0 else .3 if e < f.w - 1 else -.6
                if j % 9 == 4 and e == 2:
                    k = 2.3
                elif j % 9 == 5 and e == 2:
                    k = -.8
                f.set(i, j, T("iron", k))
    ya, yb = Y0, Y1 - 4
    rise, ra, rb = yb - ya, half(ya) + .4, half(yb) + .4
    for ox, oz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        for q in (-1, 1):
            tx, tz = oz, -ox                                 # along the face
            p, u = [], [ox * (rb - ra) + tx * q * (rb - ra), rise, oz * (rb - ra) + tz * q * (rb - ra)]
            n = math.sqrt(sum(c * c for c in u))
            u = [c / n for c in u]
            nn = [ox * rise, ra - rb, oz * rise]
            k = math.sqrt(sum(c * c for c in nn))
            nn = [c / k for c in nn]
            t = (u[1] * nn[2] - u[2] * nn[1], u[2] * nn[0] - u[0] * nn[2], u[0] * nn[1] - u[1] * nn[0])
            m = (ra + rb) / 2
            mid = (C + ox * m + tx * q * m, (ya + yb) / 2, C + oz * m + tz * q * m)
            p = [mid[i] - t[i] * q * w / 2 - nn[i] * .5 for i in range(3)]
            sheet(b, p, t, tuple(u), w, round(n), Paint(lambda f, q=q: leg(f, -q)))


def plates(p, r, paint, y0=Y0):
    """Four leaning plates, r from the middle at the foot, cut to the arris."""
    a, b = C - r, C + r

    def cut(q):
        def fn(f):
            q(f)
            for j in range(f.h):
                t = (f.h - 1 - j) / (L + 3) * LEAN
                for i in range(f.w):
                    if min(i, f.w - 1 - i) + .5 < t + 3.2:      # the straps cover the rest
                        f.set(i, j, None)
        return Paint(fn)
    for n, s in enumerate(SIDES):
        lo, hi, rot = {"south": ((a, y0, b - 1), (b, y0 + L, b), ("x", -ANG, (a, y0, b))),
                       "north": ((a, y0, a), (b, y0 + L, a + 1), ("x", ANG, (a, y0, a))),
                       "east": ((b - 1, y0, a), (b, y0 + L, b), ("z", ANG, (b, y0, a))),
                       "west": ((a, y0, a), (a + 1, y0 + L, b), ("z", -ANG, (a, y0, a)))}[s]
        x = p.box(lo, hi, None, **{s: cut(paint(n))}, solid=False, rot=rot)
        x.facet, x.plain = "lr", True


def on(p, s, u, y, d, paint=None, out=None, back=None, left=None, right=None, up=None, down=None, **kw):
    """A box on side s: u across it, y up, d out from the middle. left and right
    are the faces toward -u and +u as the box lies on the south side."""
    (u0, u1), (y0, y1), (d0, d1) = u, y, d
    if s in ("south", "north"):
        g = 1 if s == "south" else -1
        xs, zs = sorted((C + g * u0, C + g * u1)), sorted((C + g * d0, C + g * d1))
        names = ("south", "north", "west", "east") if g > 0 else ("north", "south", "east", "west")
    else:
        g = 1 if s == "east" else -1
        xs, zs = sorted((C + g * d0, C + g * d1)), sorted((C - g * u0, C - g * u1))
        names = ("east", "west", "south", "north") if g > 0 else ("west", "east", "north", "south")
    return p.box((xs[0], y0, zs[0]), (xs[1], y1, zs[1]), paint, up=up, down=down, **dict(zip(names, (out, back, left, right))), **kw)


MW, SPRING, FLOOR = 7, 20, 11                    # mouth: half width, springing line, hearth level


def arch(s):
    """The front of a mouth: brick, a ring of brick on edge, the opening cut out."""
    def fn(f):
        for j in range(f.h):
            y = Y0 + f.h - 1 - j
            for i in range(f.w):
                u = i + .5 - f.w / 2
                v = y + .5 - SPRING
                r = math.hypot(u, v) if v > 0 else abs(u)
                if r < MW and y >= FLOOR:
                    f.set(i, j, None)
                    continue
                if r < MW + 4 and v > 0:
                    a = math.atan2(v, u) / math.pi * 9
                    joint = abs(a - round(a)) * math.pi / 9 * r < .5
                    m, k = ("burnt", -1.5) if joint or r > MW + 3.2 else ("firebrick", .5 + 1.1 * (h01(int(a), s, 5) - .5))
                else:
                    m, k = brick(i - f.w // 2, y - Y0, s + 3)
                f.set(i, j, T(m, k))
                soot(f, i, j, max(0, 1 - (r - MW) / 6) * (.62 if v > 0 else .4))
    return Paint(fn)


def blaze(s):
    """The fire behind the arch: white at the bed, dark under the crown."""
    def fn(f):
        for j in range(f.h):
            h = 1 - j / f.h
            for i in range(f.w):
                u = abs(i + .5 - f.w / 2) / (f.w / 2)
                n = noise(i * 1.6, j * .8, 4, 3 + s)
                k = 4.7 - 3.3 * h - 1.1 * u * u + 2.2 * (n - .5)
                f.set(i, j, ("fire", max(0, min(4, int(k))), 1))
    return Paint(fn)


def hot(d0, d1):
    """Brick lit by the fire: glowing at one end of the face, sooted at the other."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = d0 + (d1 - d0) * (i + .5) / f.w
                if q > .35 + .3 * (noise(i, j, 3, 2) - .5):
                    f.set(i, j, ("fire", 1 if q > .7 else 0, 1))
                else:
                    f.set(i, j, T("burnt", -1.6 if (f.h - j) % 4 == 0 else -.4))
    return Paint(fn)


def throat():
    """Inside of the lip: soot, then brick lit from below."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = j / f.h + .3 * (noise(i, j, 4, 9) - .5)
                f.set(i, j, T("oil", .5) if q < .2 else ("fire", 0 if q < .3 else 1 if q < .5 else 2, 1))
    return Paint(fn)


def edge(d):
    """Brick laid on edge, seen from above."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                q = i if f.w > f.h else j
                f.set(i, j, T("burnt", d - .9) if q % 4 == 0 else T("firebrick", d + 1.2 * (h01(q // 4, 2, 6) - .5)))
    return Paint(fn)


def coals(f):
    """Charcoal alight: lumps with their edges burnt white, and dead ones between."""
    for y in range(f.h):
        for x in range(f.w):
            xx = x + (2 if y // 4 % 2 else 0)
            h = h01(xx // 4, y // 4, 8)
            r = max(abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)) / (f.w / 2)
            k = 4.7 - 1.0 * r - 1.6 * h - (1.4 if xx % 4 == 0 or y % 4 == 0 else 0) + h01(x, y, 3) * .8
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def band(b, y, h, r, m="oxide"):
    """A tie band: four flat bars, a bolted clamp at every corner."""
    for s in SIDES:
        long = r if s in ("south", "north") else r - 2
        x = on(b, s, (-long, long), (y, y + h), (r - 2, r), out=fill(m, .4) + bolts(y=h // 2, pitch=8, start=5), up=fill(m, .6), down=fill(m, -1))
        x.clean = True                               # a narrow bar: no room for the wear pass's big chips
    for x in (-1, 1):
        for z in (-1, 1):
            q = sorted((C + x * (r - 3), C + x * (r + 1))), sorted((C + z * (r - 3), C + z * (r + 1)))
            b.box((q[0][0], y, q[1][0]), (q[0][1], y + h, q[1][1]), fill("iron", .7) + bolts(y=h // 2 - 1, pitch=9, start=1))


def models():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    # sleepers, and the iron pallet it was carried on
    end = fill("crate", -.6)
    for x in (3, 26, 49):
        b.box((x, 0, 1), (x + 12, 3, 63), planks(-1), north=end, south=end, up=planks(-.4, "v", 6))
    side = fill("iron", .3) + bolts(y=1, pitch=8) + pocket(8, -19, y=1, w=11, h=4, c="oxide") + text("18T", 26, 1)
    b.box((2, 3, 2), (62, Y0, 62), side + run(5, 1, 5) + run(-4, 2, 4), up=fill("iron", .1) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8)).clean = True
    for x in (4, 60):
        for z in (4, 60):
            lug(b, x, Y0, z - 1, "x", "iron", 1.4)
    # the stack
    for y in range(Y0, Y1 - 12, 4):
        r = min(int(half(y + 4)) - 2, 19 if y < 33 else 99)
        b.box((C - r, y, C - r), (C + r, y + 4, C + r), None)
    plates(b, R0, lambda n: wall(n, True))
    straps(b)
    band(b, 45, 4, round(half(45)) + 2)
    band(b, 78, 4, round(half(78)) + 2)
    # the lip: an iron collar round a course of brick on edge, open in the middle
    r = R1 + 2
    lip = edge(-2.3)
    for s in SIDES:
        long = r if s in ("south", "north") else r - 4
        on(b, s, (-long, long), (Y1 - 6, Y1), (r - 4, r), out=fill("iron", .6) + bolts(y=2, pitch=5), up=lip, down=fill("iron", -1.2), solid=False,
           **(dict(left=fill("iron", .6) + bolts(y=2, pitch=5), right=fill("iron", .6) + bolts(y=2, pitch=5)) if long == r else {}))
        on(b, s, (-(r - 4), r - 4), (Y1 - 12, Y1), (r - 4, r - 3), back=throat(), solid=False)
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box(
        (C - r + 3, Y1 - 10, C - r + 3), (C + r - 3, Y1 - 6, C + r - 3), None, up=Paint(coals), solid=False)
    # four mouths
    for n, s in enumerate(SIDES):
        W, D, top = 12, R0 + 1, 33
        cheek = Paint(lambda f, n=n: [f.set(i, j, T(*brick(i, f.h - 1 - j, n))) for j in range(f.h) for i in range(f.w)] and None)
        cap = edge(-.3)
        on(b, s, (-W, W), (Y0, top), (21, D), out=arch(n), left=cheek, right=cheek, up=cap, solid=False)
        on(b, s, (-MW - 1, -MW), (FLOOR, SPRING + MW), (21, D), right=hot(0, 1), solid=False)
        on(b, s, (MW, MW + 1), (FLOOR, SPRING + MW), (21, D), left=hot(1, 0), solid=False)
        on(b, s, (-MW, MW), (SPRING + MW, SPRING + MW + 1), (21, D), down=fill("burnt", -1.5), solid=False)
        on(b, s, (-MW - 2, MW + 2), (FLOOR, SPRING + MW + 1), (20, 21), out=blaze(n), solid=False)
        on(b, s, (-MW - 1, MW + 1), (Y0, FLOOR), (21, D + 2), fill("steel", -1.3), out=fill("steel", -.6), up=fill("steel", -.5) + smudge(8, 4, 8, 6, -1))
    return [m]
