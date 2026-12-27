"""Stone furnace, C: a field-built brick kiln. A steep firebrick pyramid drawn up
into a short square stack, its throat alight; splayed buttresses at the corners;
a hooded fire mouth with a pair of iron doors on each side; hoops, tie rods and
anchor plates in the furnace family's oxide red."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, h01, noise, planks, pocket, shade, smudge, text
from shapes import _cross, sheet

EARTH = {"firebrick": "#b28c5b", "burnt": "#7a5238"}
painters.PALETTE = palette.make(earth=EARTH)            # Field Plant's painters look tones up here

Y0, Y1 = 10, 84                                         # the pyramid's foot and shoulder
R0, R1 = 25, 9.5                                        # half its width at each
TOP = 102
BW, BH = 8, 4


def half(y):
    return R0 + (R1 - R0) * (y - Y0) / (Y1 - Y0)


def bricks(y0, scale=1, d=0, seed=0, off=0):
    """Firebrick in English bond, a course of stretchers over a course of headers:
    level, thin joints, each brick a shade of its own. `y0` is the height of the
    face's foot: the brick burns darker as it rises."""
    def fn(f):
        for y in range(f.h):
            v = f.h - 1 - y
            row, k = v // BH, v % BH
            burn = max(0, min(1, (y0 + v * scale - 40) / 64))
            bw = BW // 2 if row % 2 else BW
            for x in range(f.w):
                xx = x - f.w // 2 + 400 + off + (2 if row % 2 else 0)
                c, e = h01(xx // bw, row, 7 + seed), h01(xx // bw, row, 19 + seed)
                m = "burnt" if e < .05 + .6 * burn ** 1.5 else "firebrick"
                t = d + (c - .5) * 1.0 - .9 * burn + (.5 if m == "burnt" else 0)
                if k == BH - 1 or xx % bw == 0:
                    t -= 1.35
                elif k == BH - 2:
                    t += .3
                f.set(x, y, T(m, t))
    return Paint(fn)


def soot(depth, d=-2.4):
    """Smoke down from the upper edge, ragged."""
    def fn(f):
        for y in range(min(f.h, depth)):
            for x in range(f.w):
                k = 1 - y / depth + .5 * (noise(x, y, 5, 71) - .5)
                if k > 0:
                    add(f, x, y, d * min(1, k))
    return Paint(fn)


def coals(f):
    """A bed of fuel: white-hot in the middle, dark clinker about the edge."""
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - f.w / 2) / f.w, abs(y + .5 - f.h / 2) / f.h) * 2
            f.set(x, y, ("fire", max(0, min(4, int(4.3 - 2.2 * r + 2.6 * (noise(x, y, 3, 8) - .5)))), 1))


def hearth(f):
    """The fire seen through the mouth: coals heaped low, flame, a dark crown."""
    for y in range(f.h):
        for x in range(f.w):
            u, v = abs(x + .5 - f.w / 2) / (f.w / 2), (f.h - 1 - y) / f.h
            n = noise(x * 1.5, y * .7, 4, 23)
            f.set(x, y, ("fire", max(0, min(4, int(4.6 - 3.1 * v - 1.2 * u * u + 2.2 * (n - .5)))), 1))


def lit(top=.5):
    """A brick lining red with heat: joints darker, cooler toward the top."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                j = (f.h - 1 - y) % BH == BH - 1 or (x + 4 * ((f.h - 1 - y) // BH % 2)) % BW == 0
                k = 2.5 * y / f.h + .9 * h01((x + 4 * ((f.h - 1 - y) // BH % 2)) // BW, (f.h - 1 - y) // BH, 5) - (1 if j else 0)
                f.set(x, y, T("burnt", -2.2) if k < top else ("fire", max(0, min(2, int(k))), 1))
    return Paint(fn)


class Quarter:
    """The south side, drawn once and turned to each of the four."""
    TURN = ("south", "east", "north", "west")

    def __init__(self, part, k):
        self.p, self.k = part, k

    def _pt(self, x, z):
        x, z = x - 32, z - 32
        for _ in range(self.k):
            x, z = z, -x
        return x + 32, z + 32

    def box(self, lo, hi, paint, rot=None, only=None, **kw):
        a, b = self._pt(lo[0], lo[2]), self._pt(hi[0], hi[2])
        n = lambda d: self.TURN[(self.TURN.index(d) + self.k) % 4] if d in self.TURN else d          # noqa: E731
        if rot:
            v = self._pt(rot[2][0], rot[2][2])
            rot = (rot[0], rot[1], (v[0], rot[2][1], v[1]))
        return self.p.box((min(a[0], b[0]), lo[1], min(a[1], b[1])), (max(a[0], b[0]), hi[1], max(a[1], b[1])), paint, rot=rot,
                          only=only and [n(d) for d in only], **{n(d): q for d, q in kw.items() if d in (*self.TURN, "up", "down")},
                          **{d: q for d, q in kw.items() if d in ("solid", "glow")})


def pyramid(b):
    lean, rise = R0 - R1, Y1 - Y0
    L = math.hypot(lean, rise)
    for k in range(4):
        a = math.pi / 2 * k
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        u = tuple((-e[j] * lean + (rise if j == 1 else 0)) / L for j in range(3))
        nn = _cross(t, u)
        C = [(32, 0, 32)[j] + e[j] * (R0 + R1) / 2 + ((Y0 + Y1) / 2 if j == 1 else 0) - nn[j] * .5 for j in range(3)]
        w, h = 2 * R0, round(L)

        def cut(f):
            (bricks(Y0, rise / L) + smudge(w / 2, h - 24, 13, 26, -2.2) + soot(16, -1.4))(f)
            for y in range(h):
                hw = R1 + (y + .5) / h * lean
                for x in range(w):
                    if abs(x + .5 - w / 2) > hw + .45 or (abs(x + .5 - w / 2) < 10 and y > h - 20):
                        f.set(x, y, None)
        sheet(b, C, t, u, w, h, Paint(cut))
    for y in range(Y0, Y1, 6):                          # unseen mass: shades what stands against it, leaves room for the hearths
        r = int(half(y + 6)) - 2
        if y < 34:
            r = 14
        b.box((32 - r, y, 32 - r), (32 + r, min(Y1, y + 6), 32 + r), None)


def buttress(b, k):
    """A brick pier on the diagonal, raking in to die under the lower hoop."""
    s = math.sqrt(.5)
    a = math.pi / 4 + math.pi / 2 * k
    e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    d0, y0, d1, y1, w, dp = 36, 8, 19, 44, 8, 8
    L = math.hypot(d0 - d1, y1 - y0)
    u = tuple((e[j] * (d1 - d0) + (y1 - y0 if j == 1 else 0)) / L for j in range(3))
    n = _cross(t, u)
    C = [(32, 0, 32)[j] + e[j] * (d0 + d1) / 2 + ((y0 + y1) / 2 if j == 1 else 0) for j in range(3)]
    h = round(L)
    front = bricks(y0, seed=k, d=.35) + box(0, 16, 8, 8, "oxide", .3) + shade(0, 24, 8, 1, -1.6) + box(3, 19, 2, 2, "steel", .6)
    side = bricks(y0, seed=k + 4, off=4)
    sheet(b, [C[j] + n[j] * (dp / 2 - .5) for j in range(3)], t, u, w, h, front)
    for q in (1, -1):
        tt = tuple(v * q for v in t)
        sheet(b, [C[j] + tt[j] * (w / 2 - .5) for j in range(3)], tuple(-v * q for v in n), u, dp, h, side)


def hoop(b, y, h, grow=1, m="oxide", d=.35):
    r = math.ceil(half(y) + grow - .01)
    face = fill(m, d) + shade(0, 0, 99, 1, .5) + shade(0, h - 1, 99, 1, -1) + bolts(y=1, pitch=6, start=3)
    # a clamp at the middle of each side, drawn up on its bolt
    clamp = box(None, 0, 6, h, "iron", .8) + box(None, 1, 2, 2, "steel", .6)
    b.box((32 - r, y, 32 - r), (32 + r, y + h, 32 + r), face, side=face + clamp, up=fill(m, d + .3), down=fill(m, -1.5))


def mouth(b, k):
    q = Quarter(b, k)
    jamb = bricks(Y0, d=.35, seed=9)
    for x in (19, 40):
        kw = {"east" if x == 19 else "west": lit()}
        q.box((x, Y0, 46), (x + 5, 28, 58), jamb, only=("south", "east", "west"), **kw)
    # the lintel: one iron beam, bolted, its underside lit
    q.box((17, 28, 46), (47, 33, 59), fill("iron", .5) + bolts(y=2, pitch=5) + shade(0, 4, 99, 1, -1), up=fill("iron", .5) + smudge(15, 7, 13, 9, -2),
          down=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 0, 1))), only=("south", "east", "west", "up", "down"))
    q.box((24, Y0, 46), (40, 28, 47), None, south=Paint(hearth))
    q.box((24, Y0, 47), (40, Y0 + 3, 56), None, up=Paint(coals), south=Paint(lambda f: [f.set(x, y, ("fire", 1 + (h01(x // 2, y, 3) > .5), 1)) for x in range(f.w) for y in range(f.h)] and None))
    # hearth plate
    q.box((22, Y0, 56), (42, Y0 + 2, 63), fill("steel", -1.2), up=fill("steel", -.5) + smudge(10, 3, 9, 6, -1.4), only=("south", "east", "west", "up"))
    # a pair of doors, thrown back: we see their linings
    leaf = fill("char", -.6) + frame("oxide", .6, 2) + box(2, 7, 4, 1, "iron", 1)
    for x, a, piv in ((42, -22, 42), (14, 22, 22)):
        q.box((x, Y0 + 2, 58), (x + 8, 27, 60), leaf, up=fill("iron", 1), rot=("y", a, (piv, Y0, 58)), only=("south", "east", "west", "north", "up"))


def furnace():
    m = Model("stone-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    # sleepers on bare ground, and an iron frame that can be forked
    for x in (3, 49):
        b.box((x, 0, 1), (x + 12, 4, 63), planks(-1), north=fill("crate", -.6) + frame("crate", -1.6, 1), south=fill("crate", -.6) + frame("crate", -1.6, 1), east=planks(-1), west=planks(-1))
    web = fill("iron", .2) + shade(0, 0, 99, 1, .9) + shade(0, 5, 99, 1, -.7) + pocket(6, -17, y=1, c="oxide") + text("4T", 27, 0)
    b.box((1, 4, 1), (63, Y0, 63), web, up=fill("iron", .1) + bolts(y=1, pitch=8) + bolts(y=-2, pitch=8) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), down=fill("iron", -2))
    pyramid(b)
    for k in range(4):
        buttress(b, k)
        mouth(b, k)
    hoop(b, 43, 4, 2)
    hoop(b, 63, 3)
    # tie rods, pier to pier, nutted at both ends
    for k in range(4):
        q = Quarter(b, k)
        y = 37 if k % 2 else 34
        q.box((9, y, 54), (55, y + 2, 56), fill("oxide", .8), only=("south", "up", "down"))
        for x in (7, 55):
            q.box((x, y - 1, 53), (x + 2, y + 3, 57), fill("iron", 1.2), only=("south", "east", "west", "up"))
    # shoulder, stack and corbelled rim round an open throat
    hoop(b, Y1 - 2, 4, 1)

    def well(r, i, y0, y1, side, up=None, down=None, inn=None):
        for k in range(4):
            q = Quarter(b, k)
            c = r if k % 2 == 0 else i
            q.box((32 - c, y0, 32 + i), (32 + c, y1, 32 + r), None, south=side, north=inn, up=up, down=down, **(dict(east=side, west=side) if k % 2 == 0 else {}))
    st = bricks(Y1, seed=3) + soot(14, -2)
    well(9, 6, Y1 - 1, 97, st, inn=lit())
    rim = bricks(97, seed=5, d=-.5) + soot(5, -1.3)
    well(12, 6, 97, TOP, rim, up=Paint(lambda f: [f.set(x, y, T("burnt", -2.1 + 1.5 * (h01(x // 5, y // 3, 6) - .3) - (1.2 if x % 5 == 4 else 0))) for x in range(f.w) for y in range(f.h)] and None),
         down=fill("burnt", -2), inn=lit(1.6))
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((26, 90, 26), (38, 91, 38), None, up=Paint(coals), solid=False)
    return m


def models():
    return [furnace()]
