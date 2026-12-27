"""The four conveyors. Each is a named piece of real plant."""
import math
from kit.paint import Paint, hash_, solid
from frame import CAP, HI, LO, R, TONE, Design, T, grain, plane, silhouette


def surf(m, base=3, n=11, seed=0, streak=None):
    """A quiet sheet: base tone, sparse one-tone grain, lit top row, dark foot."""
    def go(f):
        for j in range(f.h):
            for i in range(f.w):
                a, b = (i // 3, j) if streak == "h" else (i, j // 4) if streak == "v" else (i // 2, j // 2)
                f.set(i, j, T(m, base + grain(a, b, seed + f.w, n)))
    return Paint(go)


def edge(top=1, foot=-1):
    return Paint(lambda f: [(f.step(i, 0, top), f.step(i, f.h - 1, foot)) for i in range(f.w)])


def bolts(m, t, pitch=8, y=2, x0=3):
    return Paint(lambda f: [f.set(x, y if y >= 0 else f.h + y, T(m, t)) for x in range(x0, f.w - 1, pitch)])


def ticks(t, x, y, w=2, h=5, gap=2):
    """Tier bars as paint on a hood or housing."""
    def go(f):
        n = t * (w + gap) - gap
        X = x if x >= 0 else f.w + x - n
        Y = y if y >= 0 else f.h + y - h
        for i in range(t):
            f.rect(X + i * (w + gap), Y, w, h, T("t%d" % t, TONE[t]))
            f.rect(X + i * (w + gap), Y + h - 1, w, 1, T("t%d" % t, TONE[t] - 1))
    return Paint(go)


def box(p, lo, hi, paint, **kw):
    p.box(lo, hi, paint, solid=False, **kw)


def chevron(lat, m, pitch, arms=1, slope=.5, reach=11):
    """Distance test for a moulded cleat pointing the way the belt runs:
    2 on the lit leading edge, 1 on the body, -1 in its shadow."""
    d = int(abs(lat - 16))
    if d > reach:
        return 0
    k = (m + d * slope) % pitch
    for a in range(arms):
        q = (k - a * 5) % pitch
        if q < 1:
            return 1
        if q < 2:
            return 2
        if q >= pitch - 1:
            return -1
    return 0


class Hooded(Design):
    metal, tone = "charc", 3

    def cheek(self):
        return Paint(lambda f: [f.set(i, j, T("shadow", 1 if j < 2 else 0)) for i in range(f.w) for j in range(f.h)])

    def throat(self, mouth_left):
        """Lit a little near the mouth, black inside."""
        def go(f):
            for i in range(f.w):
                k = i if mouth_left else f.w - 1 - i
                f.rect(i, 0, 1, f.h, T(self.metal, 0) if k < 2 else ("shadow", 2 if k < 5 else 0))
        return Paint(go)

    def portal(self, top):
        """The front: a frame round a mouth, a lintel with a striped lip, and
        a curtain of rubber strips hanging in it."""
        def go(f):
            self.face(f)
            f.rect(LO - 1, 3, HI - LO, f.h - 3, None)
            for x in range(LO - 1, HI - 1):
                f.set(x, 2, T("safety", 1) if (x // 3) % 2 else ("ink", 0))
                if x % 4 != 3:
                    n = 3 + hash_(x // 4, 5) % 2
                    f.rect(x, 3, 1, n, T("rubber", 2 if x % 4 else 3))
        return Paint(go)

    def face(self, f):
        (surf(self.metal, self.tone) + edge())(f)

    def hoodback(self):
        return surf(self.metal, self.tone - 1) + edge()

    def hoodside(self, right):
        t = self.t
        return surf(self.metal, self.tone) + edge() + Paint(lambda f: at_foot(f, right, t))


def at_foot(f, right, t):
    n = t * 2 + 1
    x = 3 if right else f.w - 3 - n
    f.rect(x, f.h - 7, n, 4, ("ink", 0))
    for k in range(t):
        f.rect(x + 1 + 2 * k, f.h - 6, 1, 2, T("t%d" % t, TONE[t]))


# ---- A ------------------------------------------------------------------------------
class Trough(Hooded):
    """Ground-line quarry conveyor: a troughed rubber belt on idler sets, two
    rolled channels for stringers, sleepers laid straight on the ground."""
    key, label = "trough", "A  Quarry trough belt"
    wings = True
    hood = [(17, 18), (3, 18), (3, 0)]

    def __init__(self, t):
        super().__init__(t)
        self.inset, self.under = (2, 2, 1, 0)[t - 1], (4, 4, 2, 0)[t - 1]
        self.metal, self.tone = (("charc", 3), ("galv", 2), ("charc", 4), ("charc", 2))[t - 1]
        self.sleepers = (((11, 20),), ((4, 9), (20, 25)), ((8, 24),), ())[t - 1]
        self.curve_sleepers = ((45,), (22.5, 67.5), (45,), ())[t - 1]
        self.idle = (16, 16, 8, 8)[t - 1]

    def belt(self, lat, s, m):
        e = min(lat, R - lat) - LO                          # in from the edge
        if e < 3:                                           # the raised wing catches the light
            return T("rubber", 4 + (e < 1))
        if e < 4:
            return T("rubber", 0)                           # the crease
        c = chevron(lat, m, (32, 16, 16, 8)[self.t - 1], (1, 1, 2, 1)[self.t - 1], .5, 8)
        polish = 5 <= e < 10 and hash_(int(lat), int(m) // 16, 2) % 3 == 0          # worn smooth under the loads
        return T("rubber", 3 + (c if c else polish))

    def cap(self, lat, s):
        e = min(lat, R - lat)
        k = self.tick(lat, s) if e >= self.inset + (self.t > 2) else None
        if k:
            return k
        bracket = (s - self.idle // 2) % self.idle
        if e < self.inset:
            return T(self.metal, self.tone - 1) if bracket < 2 and e > self.inset - 1 else None
        if e >= 3.0 and self.t < 3:
            return T("shadow", 1) if bracket > 1 else T("bright", 0)    # gap at the belt's edge, roller shaft
        if self.t == 4 and s % 16 == 0:
            return T(self.metal, 1)
        if bracket == 1 and int(e) == self.inset:
            return T(self.metal, self.tone + 3)
        return T(self.metal, self.tone + 1 + (1 if int(e) == self.inset else 0) + grain(s // 2, e, 4, 8))

    def wall(self, s, y, right):
        k = self.plate(s, y, 5)
        if k:
            return k
        lo = self.under
        m, t = self.metal, self.tone
        r = (s - self.idle // 2) % self.idle
        if y == 8:
            return T(m, t + 2)
        if self.t < 3:                                      # a rolled channel: flange, shaded web, flange
            if r < 2 and y in (5, 6):
                return T("bright", 2 if y == 6 else 1)
            return T(m, t - 2) if y == 7 else T(m, t + 1) if y == lo else T(m, t - 1 + grain(s // 3, y, 6))
        if self.t == 3:                                     # fabricated box girder with lightening holes
            q = (s + 4) % 16
            if 5 < q < 11 and 3 < y < 7 and not (q in (6, 10) and y in (4, 6)):
                return ("shadow", 0)
            return T(m, t + (1 if y == lo else 0) - (y == 7) + grain(s // 3, y, 6))
        if s % 16 == 0:                                     # bolted skirt plate to the ground
            return T(m, 0)
        if y < 2:
            return T(m, t - 1 - (y == 0) + (hash_(s, 3) % 4 == 0))
        return T(m, t + 2) if s % 16 in (2, 14) and y in (3, 6) else T(m, t + (y == 7) + grain(s // 3, y, 6))

    def foot(self, s, y):
        if y == self.under - 1:
            return ("shadow", 0)
        return T("rubber", 2 + (y == 1)) if y else ("shadow", 0)        # the return strand

    def tie(self, up, turned=False):
        mat, base = (("timber", 3), ("galv", 2), ("concrete", 3), ("charc", 1))[self.t - 1]

        def go(f):
            for j in range(f.h):
                for i in range(f.w):
                    a, b = (j, i) if turned and up else (i, j)
                    f.set(i, j, T(mat, base - (0 if up else 1) + (grain(a // 7, b, 2, 3) if mat == "timber" else grain(a // 3, b // 2, 2, 7))))
        return Paint(go)

    def end(self, lat, y):
        e = min(lat, R - lat)
        if self.inset <= e < LO and y >= self.under:
            return T(self.metal, self.tone + (y == 8) - 1)
        if LO <= e:
            top = 9 if e < 7 else 8
            if y >= top:
                return None
            if y == top - 1 or (e < 7 and y == 7):
                return T("rubber", 4)
            if 3 <= y < 6:
                return T("bright", (0, 1, 2)[y - 3]) if e < 14.5 else ("shadow", 0)
            if y == 1:
                return T("rubber", 3)
            return ("shadow", 0)
        return None

    # a concrete headwall and slab, as where a haul road crosses the line
    def face(self, f):
        (surf("concrete", 3, 8) + edge(1, -1))(f)

    def hoodside(self, right):
        t = self.t
        return surf("concrete", 3, 8) + edge() + Paint(lambda f: [f.rect(0, f.h - 6, f.w, 1, T("concrete", 2)), f.rect(0, f.h - 1, f.w, 1, T("concrete", 1)), at_foot(f, right, t)])

    def hoodback(self):
        return surf("concrete", 3, 8) + edge()

    def roof(self, i, entry, L):
        t = self.t

        def go(f):
            surf("concrete", 4, 7)(f)
            f.rect(9, 3, 14, 8, T("charc", 1)), f.rect(10, 4, 12, 6, T("charc", 3))       # inspection plate
            for a in range(10, 22):
                for b in range(4, 10):
                    if (a + 2 * b) % 4 == 0:
                        f.step(a, b, 1)
            f.set(11, 4, T("bright", 3)), f.set(20, 9, T("bright", 3))
            for x in (2, 29):
                f.set(x, 2, T("concrete", 1)), f.set(x, f.h - 3, T("concrete", 1))
            ticks(t, 25, 4, 1, 5, 1)(f) if t < 4 else ticks(t, 24, 4, 1, 5, 1)(f)
        return Paint(go)

    def spine(self):
        d = self

        def go(f):
            for j in range(f.h):
                for i in range(f.w):
                    f.set(i, j, d.cap((HI if i < 4 else -4) + i + .5, 31 - j) or T("dust", 0))
            f.rect(1, 9, 6, 14, T("charc", 2))
        return Paint(go)

    def diverter(self, p, m):
        """A portal frame over both belts with a pivoting plough between them."""
        steel = surf("charc", 3) + edge()
        for x in (0, 60):
            box(p, (x, (2, 0, 2, CAP)[self.t - 1], 13), (x + 4, 17, 19), steel, only=("north", "south", "east", "west"))
        box(p, (29, (2, 0, 2, 0)[self.t - 1], 12), (35, 17, 20), steel, only=("north", "south", "east", "west"))
        box(p, (0, 17, 13), (64, 22, 19), surf("charc", 3) + Paint(lambda f: [f.rect(0, 1, f.w, f.h - 2, T("charc", 2)), f.rect(0, 0, f.w, 1, T("charc", 5)), [f.rect(x, 0, 1, f.h, T("charc", 4)) for x in (7, 22, 41, 56)]]) + ticks(self.t, 11, 1, 2, 3, 1),
            up=surf("charc", 4) + ticks(self.t, 8, 1, 2, 4))
        box(p, (28, 22, 12), (36, 28, 20), surf("black", 3) + edge() + Paint(lambda f: [f.rect(1, y, 6, 1, T("black", 1)) for y in (2, 4)]), up=surf("black", 4))
        box(p, (36, 22, 13), (46, 27, 18), Paint(lambda f: [f.rect(0, j, f.w, 1, T("galv", 3 - j % 2)) for j in range(f.h)]) + edge(1, -2), up=Paint(lambda f: [f.rect(0, j, f.w, 1, T("galv", 4 - j % 2)) for j in range(f.h)]))
        blade = Paint(lambda f: [f.rect(0, 0, f.w, f.h, T("charc", 4)), f.rect(0, f.h - 2, f.w, 2, T("bright", 2)), f.rect(0, 0, f.w, 1, T("charc", 6))])
        for lo, hi, piv, a in (((13, 10, 15), (30, 15, 17), (30, 0, 16), -24), ((34, 10, 15), (51, 15, 17), (34, 0, 16), 24)):
            box(p, lo, hi, blade, only=("east", "west", "up", "south", "north"), rot=("y", a, piv))        # hinged on the pier


# ---- B ------------------------------------------------------------------------------
class Apron(Hooded):
    """Steel apron feeder: overlapping cast pans on drag chains between solid
    side frames, the conveyor that sits under a crusher."""
    key, label = "apron", "B  Steel apron conveyor"
    metal, tone, under = "black", 4, 0
    hood = [(18, 20), (11, 20), (0, 7)]

    def __init__(self, t):
        super().__init__(t)
        self.inset = (2, 1, 1, 0)[t - 1]
        self.under = (3, 3, 0, 0)[t - 1]
        self.metal, self.tone = (("black", 4), ("charc", 3), ("charc", 4), ("black", 3))[t - 1]

    def belt(self, lat, s, m):
        e = min(lat, R - lat) - LO
        pitch = (16, 8, 8, 8)[self.t - 1]
        k = m % pitch
        if e < 2:                                           # upturned pan ends, lapped like scales
            return T("black", 1 if k < 1 else 5 if k > pitch - 2 else 3 + (e < 1))
        if k < 1:
            return ("shadow", 0)                            # the hinge gap
        if k >= pitch - 1:
            return T("black", 4)                            # rolled leading lip
        if k < 2:
            return T("black", 1)
        if self.t >= 3 and k == 4 and 3 < e < 11:
            return T("black", 4 if self.t == 3 else 5)      # grouser bar
        if pitch == 16 and k in (7, 8) and 3 < e < 11:
            return T("black", 3 if k == 7 else 1)           # one stiffening rib to a wide pan
        if 11 < e:
            return T("black", 1)
        if k == 3 and int(e) in (2, 10):
            return T("bright", 1)                           # chain bolts
        polish = 4 < e < 9 and hash_(int(lat), int(m // pitch), 5) % 3 == 0
        return T("black", 2 + polish + grain(lat // 3, m, 7, 9))

    def cap(self, lat, s):
        e = min(lat, R - lat)
        if e < self.inset:
            return None
        k = self.tick(lat, s) if e >= max(1, self.inset) else None
        if k:
            return k
        m, t = self.metal, self.tone
        if e >= 3:
            return ("shadow", 0)
        if self.t == 1:                                     # cast frame: bosses over the pedestals
            q = s % 16
            return T(m, t + (2 if q in (7, 8) and e < 3 else 0) + (e < 3) * grain(s // 2, e, 2, 6))
        if self.t == 2:
            return T(m, t + 1 + (1 if e < 2 else 0) - (s % 32 == 0) * 2 + grain(s // 2, e, 2, 8))
        q = s % 16 if self.t == 3 else s % 8                # chain-guard covers in short lengths
        return T(m, t - 2 if q == 0 else t + 1 + (1 if int(e) == self.inset else 0) + (1 if q in (2, 14) and int(e) == 2 and self.t == 3 else 0))

    def wall(self, s, y, right):
        k = self.plate(s, y, 4 if self.t < 3 else 3)
        if k:
            return k
        m, t = self.metal, self.tone
        if y == 8:
            return T(m, t + 2)
        if self.t < 3:                                      # an open slot shows the roller chain
            q = s % 8
            if 5 <= y <= 6 and not s % 16 in (15, 0, 1):
                return T("bright", 1 if y == 6 else 0) if q in (3, 4) else T("rust", 0) if y == 5 and q in (5, 6, 7, 2) else ("shadow", 0)
            return T(m, t - (y == 7) - (y == 3) + grain(s // 3, y, 6))
        q = s % 16 if self.t == 3 else s % 8
        if q == 0:
            return T(m, 0)
        if y < 2:
            return T(m, t - 2 + (hash_(s, 7) % 4 == 0))
        if self.t == 3 and 5 <= q <= 11 and y in (4, 6):
            return ("shadow", 1)                            # louvres in the guard
        if self.t == 4 and q in (1, 7):
            return T(m, t + (1 if q == 1 else -1))          # pressed ribs
        return T(m, t + grain(s // 3, y, 6))

    def foot(self, s, y):
        q = (s + 4) % 16                                    # cast pedestals, and dark between
        if q < 7:
            return T("black", 3 + (q == 0) - (q == 6) - (y == 0))
        return ("shadow", 0)

    def end(self, lat, y):
        e = min(lat, R - lat)
        if self.inset <= e < 3:
            return T(self.metal, self.tone - 1 + (y == 8)) if y >= self.under or self.under and y < self.under and e >= 1 else None
        if e < LO:
            return ("shadow", 0) if y < 8 else None
        if y == 8:
            return None
        if y == 7:
            return T("black", 5)
        if y == 6:
            return T("black", 2)
        if e < 8 and 2 < y < 6:                             # chain and carrier roller
            return T("bright", 1 + (y == 5)) if 5 < e < 7 else T("black", 3)
        return T("black", 2) if y in (1, 2) else ("shadow", 0)

    def roof(self, i, entry, L):
        t, m = self.t, "black" if self.t in (1, 4) else "charc"

        def go(f):
            surf(m, 4 if i == 0 else 3, 9)(f)
            f.rect(0, 0, 1, f.h, T(m, 5)), f.rect(31, 0, 1, f.h, T(m, 2))
            if i == 0:
                for x in range(3, 30, 5):
                    f.set(x, 1, T(m, 6)), f.set(x, f.h - 2, T(m, 6))
                ticks(t, -4, 1, 2, 5)(f)
            else:
                for x in (10, 21):                          # welded stiffeners down the slope
                    f.rect(x, 0, 1, f.h, T(m, 5)), f.rect(x + 1, 0, 1, f.h, T(m, 1))
                if not entry:
                    f.px.reverse()
        return Paint(go)

    def spine(self):
        d = self

        def go(f):
            for j in range(f.h):
                for i in range(f.w):
                    f.set(i, j, d.cap((HI if i < 4 else -4) + i + .5, 31 - j) or ("shadow", 1))
        return Paint(go)

    def diverter(self, p, m):
        """A plated transfer house, open front and back, drive on its roof."""
        k, t = self.metal, self.t
        wall = surf(k, self.tone) + edge()
        for x, f in ((0, "west"), (63, "east")):
            plane(p, (x, 0 if self.inset else CAP, 7), (x + 1, 22, 25), f, wall + Paint(lambda g: [g.rect(4, 6, 10, 12, T(k, 1)), g.rect(5, 7, 8, 10, T(k, self.tone)), g.set(6, 12, T("bright", 4)), at_foot(g, True, t)]))

        def mouth(f):
            wall(f)
            for x in (LO, R + LO):
                f.rect(x, 5, 24, 17, None)
                for q in range(24):
                    f.set(x + q, 4, T("safety", 1) if (q // 3) % 2 else ("ink", 0))
                    if q % 4 != 3:
                        f.rect(x + q, 5, 1, 4, T("rubber", 2 + (q % 4 == 0)))
        plane(p, (0, 0, 24), (64, 22, 25), "south", Paint(mouth))
        plane(p, (0, 0, 7), (64, 22, 8), "north", Paint(mouth))
        for x in (3, 35):
            plane(p, (x, CAP, 8), (x + 1, 17, 24), "east", solid("shadow", 1))
            plane(p, (x + 25, CAP, 8), (x + 26, 17, 24), "west", solid("shadow", 1))

        def lid(f):
            surf(k, self.tone + 1, 9)(f)
            for x in (0, 21, 42):
                f.rect(x, 0, 1, f.h, T(k, self.tone - 1))
            for x in range(3, 62, 6):
                f.set(x, 1, T(k, 6)), f.set(x, f.h - 2, T(k, 6))
            ticks(t, 5, 6, 2, 6)(f)
        plane(p, (0, 21, 7), (64, 22, 25), "up", Paint(lid))
        box(p, (26, 22, 11), (38, 27, 21), surf("black", 3) + edge(), up=surf("black", 4) + Paint(lambda f: f.rect(4, 3, 4, 4, T("bright", 1))))
        box(p, (38, 22, 13), (50, 28, 19), Paint(lambda f: [f.rect(0, j, f.w, 1, T("charc", 4 - 2 * (j % 2))) for j in range(f.h)]), up=Paint(lambda f: [f.rect(0, j, f.w, 1, T("charc", 5 - 2 * (j % 2))) for j in range(f.h)]))


# ---- C ------------------------------------------------------------------------------
class Rollers(Hooded):
    """Mill roller table: driven steel rollers across deep channels, split down
    the middle by a bearer rail so each lane has its own."""
    key, label = "roller", "C  Mill roller table"
    hood = [(16, 16), (13, 20), (5, 20), (0, 13)]

    def __init__(self, t):
        super().__init__(t)
        self.inset = (2, 1, 1, 0)[t - 1]
        self.under = (4, 3, 2, 0)[t - 1]
        self.metal, self.tone = (("charc", 3), ("charc", 3), ("galv", 1), ("charc", 2))[t - 1]
        self.pitch = (16, 8, 8, 8)[t - 1] if t != 1 else 16

    ROUND = {16: (-9, -9, 1, 2, 3, 3, 4, 4, 4, 4, 4, 3, 3, 2, 2, 1), 8: (-9, 1, 3, 5, 4, 3, 2, 0)}

    def belt(self, lat, s, m):
        e = min(lat, R - lat) - LO
        if e > 10.4:                                        # the bearer rail between the lanes
            q = s % 16
            return T("charc", 1) if e < 11.4 else T("charc", 5 if q in (3, 4) else 4)
        if e < 1:
            return T("shadow", 1)
        k = int(s) % self.pitch
        t = self.ROUND[self.pitch][k]
        if t < 0:
            return ("shadow", 0) if k != 1 else ("shadow", 2)
        if e < 2:
            return T("black", t - 2)                        # neck of the roller
        lag = self.t == 2 and 3 < e < 9                     # tier 2: lagged with rubber over the lanes
        if self.t >= 3 and int(e) in ((3, 8) if self.t == 3 else (2, 4, 7, 9)):
            return T("black", t - 2)                        # grooves for the drive bands
        mark = hash_(int(lat) // 2, int(m) // 2, 11) % 7 == 0           # scale and scuffs go round with it
        return T("rubber" if lag else "black", t - (1 if self.pitch == 16 else 0) + (0 if lag else 0) - mark)

    def cap(self, lat, s):
        e = min(lat, R - lat)
        if e < self.inset:
            return None
        k = self.tick(lat, s) if e >= max(1, self.inset) else None
        if k:
            return k
        m, t = self.metal, self.tone
        r = (s - self.pitch // 2) % self.pitch
        if e >= 3 and self.t < 4:
            return ("shadow", 1)
        if self.t < 4:
            return T(m, t + 1 + (1 if r in (0, 1) and int(e) == 2 else 0) + (int(e) == self.inset) + grain(s // 2, e, 2, 8))
        return T(m, t - 1 if s % 32 == 0 else t + 1 + (int(e) == 0) + (1 if 3 <= e else 0))

    def wall(self, s, y, right):
        k = self.plate(s, y, 5 if self.t < 4 else 1)
        if k:
            return k
        m, t, lo = self.metal, self.tone, self.under
        if y == 8:
            return T(m, t + 2)
        r = (s - self.pitch // 2 + 1) % self.pitch
        if r < (4 if self.pitch == 16 else 3) and 4 < y < 8:                   # bearing housings
            return T("black", 5 if y == 7 else 4) if r % 3 != 1 or y != 6 else T("bright", 3)
        if self.t < 4:
            return T(m, t + 1) if y == lo else T(m, t - 1 - (y == 7) + grain(s // 3, y, 6))
        return T(m, 1) if s % 32 == 0 or y == 4 else T(m, t - (y < 1) + (hash_(s, 2) % 5 == 0 and y < 2) + grain(s // 3, y, 6))

    def foot(self, s, y):
        q = (s + 3) % (32 if self.t == 1 else 16)           # splayed legs under the channel
        if q < 6:
            return T("charc", 3 + (q < 1) - (q > 4))
        return ("shadow", 0)

    def end(self, lat, y):
        e = min(lat, R - lat)
        if self.inset <= e < 3:
            return T(self.metal, self.tone + (y == 8)) if y >= self.under or e >= 1 + self.inset and self.under else None
        if e < LO or y == 8:
            return None if y == 8 or y < self.under else ("shadow", 0)
        if 3 <= y:
            return T("black", (1, 2, 3, 5, 4)[y - 3]) if e < 14.4 else T("charc", 3)
        return ("shadow", 0) if self.t > 1 or y else None

    def roof(self, i, entry, L):
        t = self.t

        def go(f):
            surf("charc", (3, 4, 3)[i], 9)(f)
            for x in (0, 11, 21, 31):
                f.rect(x, 0, 1, f.h, T("charc", 2))
            if i == 1:
                ticks(t, -5, 1, 2, 5)(f)
                for x in (5, 15):
                    f.rect(x, 3, 3, 1, T("bright", 2))      # lifting handles
        return Paint(go)

    def spine(self):
        d = self

        def go(f):
            for j in range(f.h):
                for i in range(f.w):
                    if 5 <= j < 27:                         # cross-transfer rollers, turned end on
                        q = i % 4
                        f.set(i, j, ("shadow", 0) if q == 0 or j in (5, 15, 16, 26) else T("black", (0, 3, 5, 2)[q]))
                    else:
                        f.set(i, j, d.cap((HI if i < 4 else -4) + i + .5, 31 - j) or T("shadow", 1))
        return Paint(go)

    def diverter(self, p, m):
        """No roof: a pop-up cross-transfer between the lines, a kick rail each
        side, and the gearmotor and valve box outboard on their own stools."""
        rail = Paint(lambda f: [f.set(i, j, T("safety", 1 + (j == 0)) if j < 1 or i % 11 in (0,) or i == f.w - 1 else None) for i in range(f.w) for j in range(f.h)])
        for x in (1, 62):
            box(p, (x, 9, 5), (x + 1, 16, 28), rail, only=("east", "west"))
        for x in (LO, R + LO):                              # lift bars between the rollers
            for z in (9, 21):
                box(p, (x + 1, 8, z), (x + 23, 9, z + 2), Paint(lambda f: [f.set(i, j, T("bright", 2 if i % 4 else 0)) for i in range(f.w) for j in range(f.h)]), only=("up", "south"))
        box(p, (28, 9, 11), (36, 18, 21), surf("charc", 3) + edge() + Paint(lambda f: [f.rect(1, 2, f.w - 2, 4, T("charc", 2)), f.set(2, 7, T("bright", 4))]), up=surf("charc", 4) + ticks(self.t, 0 if self.t == 4 else 1, 2, 1, 5, 1))
        box(p, (29, 18, 13), (35, 23, 19), Paint(lambda f: [f.rect(0, j, f.w, 1, T("black", 4 - 2 * (j % 2))) for j in range(f.h)]), up=surf("black", 4) + Paint(lambda f: f.rect(1, 1, 4, 4, T("black", 2))))


# ---- D ------------------------------------------------------------------------------
class Gallery(Hooded):
    """Power-station coal line: a steel-cord belt sunk in a closed casing whose
    cover plates are the walkway."""
    key, label = "gallery", "D  Covered gallery belt"
    inset, under = 0, 0
    hood = [(20, 17), (15, 17), (0, 3)]

    def __init__(self, t):
        super().__init__(t)
        self.metal, self.tone = (("charc", 3), ("charc", 3), ("charc", 4), ("black", 3))[t - 1]

    def belt(self, lat, s, m):
        e = min(lat, R - lat) - LO
        if e < 1:
            return ("shadow", 0)                            # under the cover's lip
        if e < 2:
            return T("rubber", 1)
        cord = int(e) % 3 == 0
        base = 3 + (cord and 3 < e < 11)
        c = chevron(lat, m, (32, 16, 16, 8)[self.t - 1], (1, 1, 2, 1)[self.t - 1], .5, 5)
        if c:
            return T("rubber", 3 + c)
        return T("rubber", base + grain(lat, m // 6, 8, 8))

    def cap(self, lat, s):
        e = min(lat, R - lat)
        k = self.tick(lat, s) if 1 <= e < 4 else None
        if k:
            return k
        m, t = self.metal, self.tone
        if e >= 3:
            return T(m, t + 2)                              # turned lip, worn
        if self.t == 1:                                     # corrugated sheet, bolted laps
            return T(m, t + (0, 1, 0, -1)[s % 4]) if e >= 1 else T(m, t - 1)
        if self.t == 2:                                     # chequer plate
            return T(m, t - 2) if s % 16 == 0 else T(m, t + (1 if (s + 2 * int(e)) % 4 == 0 else 0))
        if self.t == 3:                                     # formed panels, shadow gap
            return ("shadow", 1) if s % 16 == 0 else T(m, t - (e < 1) + grain(s // 4, e, 3, 9))
        return ("shadow", 0) if s % 32 == 0 or 1 <= e < 1.6 and self.t == 5 else T(m, t + (1 if e < 1 else 0))

    def wall(self, s, y, right):
        k = self.plate(s, y, 3)
        if k:
            return k
        m, t = self.metal, self.tone
        if y == 8:
            return T(m, t + 2)
        if y == 7:
            return T(m, t - 2)
        if y == 0:
            return T("shadow", 1) if self.t > 2 else T(m, t - 2 + (hash_(s, 5) % 3 == 0))
        if self.t == 1:
            return T(m, t + (0, 1, 0, -1)[s % 4] - (y == 1))
        if s % 16 == 0:
            return T(m, 0)
        if self.t == 2 and s % 16 in (3, 13) and y in (2, 6):
            return T(m, t + 2)
        if self.t == 4 and y == 5:
            return T("bright", 1)
        return T(m, t + grain(s // 3, y, 6) - (y == 1))

    def end(self, lat, y):
        e = min(lat, R - lat)
        if e < 1 or y == 8 and e < LO:
            return T(self.metal, self.tone + (y == 8))
        if y == 8:
            return None
        if e < LO:
            return T(self.metal, 1)
        return T("rubber", 4) if y == 7 else T("bright", (0, 1, 1)[y - 3]) if 3 <= y < 6 and e < 14.5 else T("rubber", 3) if y == 1 else ("shadow", 0)

    def roof(self, i, entry, L):
        d = self

        def go(f):
            m, t = d.metal, d.tone
            surf(m, t + (i == 0), 10)(f)
            if i == 0:
                ticks(d.t, -4, 0, 2, 4)(f)
            else:
                if d.t == 1:
                    for y in range(f.h):
                        for x in range(f.w):
                            f.set(x, y, T(m, t + (0, 1, 0, -1)[x % 4]))
                for x in (0, 16):
                    f.rect(x, 0, 1, f.h, T(m, t - 2))
                f.rect(0, f.h // 2, f.w, 1, T(m, t - 2))
        return Paint(go)

    def spine(self):
        d = self
        return Paint(lambda f: [f.set(i, j, d.cap((HI if i < 4 else -4) + i + .5, 31 - j)) for i in range(f.w) for j in range(f.h)])

    def diverter(self, p, m):
        """A sealed transfer enclosure with raked ends and roof hatches."""
        k, t, q = self.metal, self.tone, self.t
        prof = [(29, 9), (24, 18), (8, 18), (3, 9)]
        for face, x in (("west", 1), ("east", 62)):
            plane(p, (x, CAP, 3), (x + 1, 18, 29), face, silhouette([(z, y - CAP) for z, y in prof], 3, 29, face == "west",
                  surf(k, t) + Paint(lambda f: [f.rect(8, 2, 10, 5, T(k, t - 2)), f.rect(9, 3, 8, 3, T(k, t)), f.set(15, 4, T("bright", 4))])))
        for (z0, y0, a), nm in (((24, 18, 61), "s"), ((8, 18, -61), "n")):
            def front(f, flip=nm == "n"):
                surf(k, t)(f)
                for x in (LO, R + LO):
                    f.rect(x, 1, 24, f.h - 1, ("shadow", 0))
                    for i in range(24):
                        f.set(x + i, 1, T("safety", 1) if (i // 3) % 2 else ("ink", 0))
                        if i % 4 != 3:
                            f.rect(x + i, 2, 1, f.h - 2, T("rubber", 3 if i % 4 == 0 else 2))
                if flip:
                    f.px.reverse()
            lo, hi = ((0, 17, 24), (64, 18, 34)) if nm == "s" else ((0, 17, -2), (64, 18, 8))
            p.box(lo, hi, solid(k, 1), up=Paint(front), only=("up", "east", "west"), solid=False, rot=("x", a, (32, 18, z0)))

        def lid(f):
            surf(k, t + 1, 10)(f)
            for x in (4, 36):                               # two hatches
                f.rect(x, 3, 24, 10, T(k, t - 2)), f.rect(x + 1, 4, 22, 8, T(k, t + 1))
                f.rect(x + 10, 10, 4, 1, T("bright", 3))
            f.rect(31, 0, 1, f.h, T(k, t - 1))
            ticks(q, 6, 5, 2, 4)(f)
        plane(p, (0, 17, 8), (64, 18, 24), "up", Paint(lid))


DESIGNS = [Trough, Apron, Rollers, Gallery]
