"""Three crops in five stages, and the four soils they grow in."""
import math
from kit import Model
from kit.paint import Paint
from painters import h01, noise
from shapes import sheet


# ==== yumako-seed ==== from fp-crops/banana.py
# `yumako-seed`. From the fe'i banana (Musa x troglodytarum), the Pacific banana
# that carries its bunch bolt upright over the leaves instead of hanging it.
#
# Helpers for things that grow: finer tones, cut-out drawing, leaves as folded strips.

ALLSIDES = ("north", "south", "east", "west")


def t(m, d=0.0):
    """A texel of a nine-tone ramp, `d` steps from its middle."""
    return m, max(0, min(8, round(4 + d)))


def draw(fn):
    """`fn(x, y, f)` gives (material, step) or None for clear."""
    def paint(f):
        for y in range(f.h):
            for x in range(f.w):
                c = fn(x, y, f)
                f.set(x, y, c and (c if len(c) == 2 and isinstance(c[1], int) and c[0] in ("ink",) else t(*c)))
    return Paint(paint)


def jit(x, y, s, a=1.0):
    return (h01(x, y, s) - .5) * a


def bx(p, lo, hi, paint, yaw=0, pivot=(32, 0, 32), **kw):
    kw.setdefault("solid", False)
    b = p.box(lo, hi, paint, rot=("y", yaw, pivot) if yaw else None, **kw)
    b.raw = True
    return b


def out(az):
    """Unit vector on the ground; 0 is north, 90 east."""
    a = math.radians(az)
    return math.sin(a), 0, -math.cos(a)


def strip(p, start, az, folds, wide, top, under=None, twist=0):
    """A leaf as a folded strip. `folds` lists (length, pitch in degrees above
    level) from the stem outward. `top(x, s)` and `under(x, s)` colour the
    texel x across and s along; under=None leaves the lower side undrawn."""
    d, P, s0 = out(az), list(start), 0
    total = sum(L for L, _ in folds)
    for L, pitch in folds:
        a = math.radians(pitch)
        u = (d[0] * math.cos(a), math.sin(a), d[2] * math.cos(a))
        n = (-d[0] * math.sin(a), math.cos(a), -d[2] * math.sin(a))
        c = (u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0])
        if twist:
            k, s = math.cos(math.radians(twist)), math.sin(math.radians(twist))
            c, n = tuple(c[i] * k + n[i] * s for i in range(3)), tuple(n[i] * k - c[i] * s for i in range(3))
        C = [P[i] + u[i] * L / 2 for i in range(3)]
        up = draw(lambda x, y, f, s0=s0, L=L: top(x, s0 + L - 1 - y))
        dn = under and draw(lambda x, y, f, s0=s0, L=L: under(wide - 1 - x, s0 + L - 1 - y))
        sheet(p, C, c, u, wide, L, up, dn).raw = True
        P = [P[i] + u[i] * L for i in range(3)]
        s0 += L
    return P, total
C = 32


def blade(L, W, seed, petiole=8, tears=5, age=0.0, stiff=0.0):
    """One paddle leaf: (top, under) colour functions. `age` 0 to 1 browns the tip and rim."""
    mid = (W - 1) / 2
    slits = []
    for k in range(tears):
        side = 1 if h01(k, seed, 1) > .5 else -1
        slits.append((side, petiole + 6 + (L - petiole - 12) * (k + .2 + .6 * h01(k, seed, 2)) / max(1, tears), .12 + .3 * h01(k, seed, 3), 1.0 + 1.0 * h01(k, seed, 4)))

    def half(s):
        if s < petiole:
            return 1.0
        q = (s - petiole) / (L - petiole)
        w = min(1, (q / .2) ** .55) if q < .2 else 1
        if q > .7:
            w = math.sqrt(max(0, 1 - ((q - .7) / .31) ** 2))
        return max(.6, w * (mid + .5))

    def look(x, s, m, face):
        dx = x - mid
        a, h = abs(dx), half(s)
        if a > h:
            return None
        if s < petiole:
            return "rib", (.4 if dx <= 0 else -1.2) - 1.2 * (s < 2) + jit(x, s, seed, .8)
        for side, at, deep, wide in slits:
            if dx * side > deep * h and abs(s - (at + .5 * a)) < wide * (a / h - deep) / (1 - deep) + .3:
                return None
        if a < .6:
            return "rib", (.9 if face else 1.4) - 1.5 * s / L
        vein = (s - .4 * a) % 5
        k = (.9 if dx < 0 else -.7) * (1 if face else .6)            # the two halves fold up from the rib: one catches the light
        k += -.9 if vein < 1 else .25 if vein < 2 else 0
        k += -1.3 if a < 1.6 else 0
        k += .8 * math.exp(-((a / h - .5) / .22) ** 2) if dx < 0 else 0
        k += 1.8 * (noise(x, s, 7, seed) - .5) + jit(x, s, seed + 9, .5) - 1.0 * (1 - s / L) + .3
        rim = min(h - a, (L - s) * .6)
        if rim < age * 5 * noise(s, seed, 6, 5) or (age and s > L * (1 - .1 * age) + 3 * noise(x, 0, 3, seed)):
            return "straw", k * .6 + (.4 if rim > .8 else -1)
        return m, k
    return (lambda x, s: look(x, s, "blade", True)), (lambda x, s: look(x, s, "under", False))


def husk(L, W, seed):
    """A dead leaf, hanging folded down the stem."""
    def look(x, s):
        mid = (W - 1) / 2
        a = abs(x - mid)
        q = s / L
        h = (mid + .5) * min(1, .35 + 1.5 * q) * (1 if q < .75 else max(.25, 1 - (q - .75) * 2.6))
        if a > h or (q > .3 and int(x * .5 + h01(x // 3, seed) * 3) % 4 == 0 and h01(x, seed, 5) < q * .8):
            return None
        return "straw", (1.0 if a < .6 else -.4 + .9 * math.sin(x * 2.1 + seed)) - 2.0 * (1 - q) * .6 + jit(x, s, seed, 1.0)
    return look, look


def sheaths(seed, y0, total):
    """The false stem: leaf bases wrapped round one another, green above, dry and black-blotched below."""
    def fn(x, y, f):
        up = (y0 + f.h - 1 - y) / total
        lap = (y0 + f.h - y + (x if seed % 2 else f.w - x) * 1.1 + seed * 5) % 19
        k = .9 * math.sin((x + .5) / f.w * math.pi) - .6 + (1.5 if lap < 1 else -1.7 if lap < 2.4 else 0)
        k += jit(x, y // 3, seed, 1.1)
        dry = noise(x, y, 5, seed) * .8 + .25 - up * 1.15
        if dry > .12:
            return "straw", k - .8
        if noise(x, y * .4, 4, seed + 3) > .72:
            return "bract", k + .3                                    # the black blotching of the wild bananas
        return "sheath", k + 1.2 * up
    return draw(fn)


def hand(seed, m="russet", tip="bract", wide=5, long=11, dark=0.0):
    """One whorl of the bunch from outside: two rows of blunt, upturned fingers,
    the upper row set in the gaps of the lower; the tips are cut out against what is behind."""
    def finger(x, y, f, row):
        n = max(1, round(f.w / wide))
        w = f.w / n
        off = .5 * row
        k = math.floor(x / w + off)
        dx = (x + .5 - (k + .5 - off) * w) / (w / 2)
        top = (f.h - long - 1 if row == 0 else 0) + 2.2 * h01(k, seed, 3 + row)
        q = (y + .5 - top) / long                                     # 0 at the tip, 1 at the stalk end
        if q < 0 or q < .24 * dx * dx or abs(dx) > 1 - .25 * max(0, q - .5):
            return None
        if q < .13:
            return tip, -.2                                           # the dried flower end
        c = 2.3 - 2.3 * (dx + .25) ** 2 - 2.6 * max(0, q - .35) - (1.0 if row else 0) + jit(x, y, seed, .6) + dark
        return m, c - (1.0 if noise(x, y, 3, seed + 4) > .84 else 0)

    def fn(x, y, f):
        return finger(x, y, f, 0) or finger(x, y, f, 1) or ((m, -3.4) if y > 5 else None)
    return draw(fn)


def whorl(seed, m="russet", tip="bract", dark=0.0):
    """The same whorl from above: finger ends round the stalk."""
    def fn(x, y, f):
        a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
        r, q = max(abs(a), abs(b)) / (f.w / 2), (math.atan2(b, a) / math.tau * 14) % 1
        if q < .16 and r > .35:
            return m, -3.6
        return m, 2.2 * r - 1.9 + .8 * (q > .4) + jit(x, y, seed, .8) + dark
    return draw(fn)


def bunch(p, y, sizes, m="russet", dark=0.0):
    """Upright bunch: whorls stacked up the stalk, each turned an eighth from the last."""
    for i, (w, h, step) in enumerate(sizes):
        lo, hi = C - w // 2, C + w // 2
        yaw = 45 * (i % 2) + 11
        bx(p, (lo, y, lo), (hi, y + h, hi), hand(20 + i + 7, m, dark=dark), yaw, only=ALLSIDES)
        bx(p, (lo, y, lo), (hi, y + h - 5, hi), whorl(30 + i, m, dark=dark), yaw, only=("up",))
        y += step
    return y


def crown(p, y, leaves, r=2):
    for i, (az, W, folds, pet, tears, age) in enumerate(leaves):
        L = sum(a for a, _ in folds)
        a = math.radians(az)
        top, under = blade(L, W, 40 + i * 7 + L, pet, tears, age)
        strip(p, (C + r * math.sin(a), y + (i % 3), C - r * math.cos(a)), az, folds, W, top, under)


def stem(p, parts, yaw=0):
    y, total = 0, sum(h for _, h in parts)
    for i, (w, h) in enumerate(parts):
        a = C - w // 2
        last = i == len(parts) - 1
        bx(p, (a, y, a), (a + w, y + h, a + w), sheaths(i, y, total), yaw, only=ALLSIDES + (() if last else ("up",)), up=draw(lambda x, yy, f: ("straw", -1.5 + jit(x, yy, 3))))
        y += h
    return y


def plant():
    m = Model("yumako-seed", (2, 2), "stage", overhang=True, res=32, contact=0)
    # 0: a sword sucker, narrow blades straight out of the ground
    p = m.part("stage0", shapes=[0])
    crown(p, 0, [(20, 5, ((15, 78),), 3, 0, 0), (145, 5, ((13, 66),), 3, 0, 0), (260, 5, ((10, 58),), 2, 0, 0)], 1)
    # 1
    p = m.part("stage1", shapes=[1])
    y = stem(p, ((5, 11),))
    crown(p, y - 2, [(10, 9, ((14, 74), (11, 40)), 5, 1, 0), (130, 9, ((13, 68), (11, 30)), 5, 1, 0), (245, 9, ((13, 62), (9, 22)), 5, 1, 0)], 1)
    # 2
    p = m.part("stage2", shapes=[2])
    y = stem(p, ((9, 14), (7, 13)), 20)
    crown(p, y - 3, [(0, 13, ((21, 76), (18, 44)), 7, 2, 0), (75, 13, ((20, 66), (18, 26)), 7, 2, 0), (150, 13, ((20, 72), (17, 36)), 7, 2, 0),
                     (222, 13, ((19, 60), (18, 14)), 7, 3, .1), (290, 13, ((20, 66), (17, 24)), 7, 2, 0)])
    # 3: full height, closed up like a vase, the bud just clear of the leaves
    p = m.part("stage3", shapes=[3])
    y = stem(p, ((12, 20), (9, 24)), 20)
    crown(p, y - 3, [(8, 17, ((28, 72), (26, 40)), 9, 3, 0), (68, 17, ((28, 62), (26, 16)), 9, 4, .1), (128, 17, ((28, 70), (26, 34)), 9, 3, 0),
                     (188, 17, ((27, 58), (26, 8)), 9, 4, .2), (248, 17, ((28, 68), (26, 30)), 9, 3, 0), (308, 17, ((27, 60), (26, 12)), 9, 4, .1)])
    bx(p, (C - 3, y, C - 3), (C + 3, y + 26, C + 3), draw(lambda x, yy, f: ("bract", 1.6 - .5 * abs(x - 2) - 1.8 * yy / f.h + (-2 if (yy + 2 * x) % 11 == 0 else 0)) if yy > abs(x - 2.5) * 1.6 else None), 33, only=ALLSIDES)
    # 4: the leaves have come down and the bunch stands over them
    p = m.part("stage4", shapes=[4])
    y = stem(p, ((13, 24), (10, 28)), 20)
    crown(p, y - 3, [(12, 18, ((31, 44), (30, -16)), 9, 4, .3), (64, 18, ((30, 34), (30, -34)), 9, 5, .6), (118, 18, ((31, 46), (30, -12)), 9, 4, .3),
                     (168, 18, ((30, 32), (30, -30)), 9, 5, .5), (222, 18, ((31, 44), (30, -18)), 9, 4, .3), (276, 18, ((30, 36), (30, -36)), 9, 5, .6), (325, 18, ((31, 48), (28, -8)), 9, 4, .2)])
    for az, L in ((95, 34), (250, 30)):
        a = math.radians(az)
        top, under = husk(L, 11, az)
        strip(p, (C + 5 * math.sin(a), y - 4, C - 5 * math.cos(a)), az, ((L, -78),), 11, top, under)
    bx(p, (C - 2, y - 2, C - 2), (C + 3, y + 8, C + 3), draw(lambda x, yy, f: ("sheath", 1.4 - .7 * x - .1 * yy)), 11, only=ALLSIDES)
    bunch(p, y + 6, ((23, 20, 15), (20, 19, 14), (14, 18, 12)))
    return m


# ==== jellynut-seed ==== from fp-crops/prickly.py
# `jellynut-seed`. From the Indian fig (Opuntia ficus-indica), the prickly pear
# grown in orchard rows on black volcanic gravel: no leaves, a corky trunk, and pad
# upon pad set edge to edge. The fruit stands in a row along the rims of the top pads.
#
# Helpers for things that grow: finer tones, cut-out drawing, leaves as folded strips.

C_PRICKLY = 32
UP = (0, 1, 0)


def norm(v):
    L = math.sqrt(sum(a * a for a in v)) or 1
    return tuple(a / L for a in v)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def frame(u, roll):
    """The across direction of a pad that points along `u`, rolled about it."""
    t = norm(cross(u, UP)) if abs(u[1]) < .98 else (1, 0, 0)
    n = cross(t, u)
    a = math.radians(roll)
    return tuple(t[i] * math.cos(a) + n[i] * math.sin(a) for i in range(3))


def _half(W, H, s):
    """Half the pad's width a height `s` up it: egg-shaped, narrow end down."""
    b = (s - H * .56) / (H * (.44 if s > H * .56 else .56))
    return 0 if abs(b) >= 1 else W / 2 * math.sqrt(1 - b * b) * (1 + .2 * min(0, b))


def _fruit(dx, dy, ang, seed, ripe):
    """One pear standing on the rim, about its middle; `ang` is the way it leans."""
    q, r = dx * math.sin(ang) + dy * math.cos(ang), dx * math.cos(ang) - dy * math.sin(ang)
    L, R = (4.2, 2.7) if ripe else (2.4, 1.5)
    if abs(q) > L or abs(r) > R * (1 - .28 * (q / L) ** 2):
        return None
    if q > L - 1.3:
        return ("bract", -1.2 if abs(r) < R * .5 else 1.0) if ripe else ("rib", -.5)
    k = 1.5 - 1.5 * (r + .7) ** 2 / R + .16 * q - (1.6 if q < -L + 1.6 else 0)
    if ripe and (int(q + 9) + 2 * int(r + 9)) % 5 == 0:
        k += .9
    return ("skin" if ripe else "wax"), k + (h01(seed, 3) - .5) * 1.4 + (0 if ripe else 1.0)


def face(W, H, seed, age, fruits, ripe, flip):
    """Both sides of a pad with whatever stands on its rim, one drawing. `age` 0 to 1 corks it from the base."""
    M = 6                                                             # room round the pad for fruit

    def fn(x, y, f):
        dx = (x + .5 - f.w / 2) * (-1 if flip else 1)
        s = f.h - y - .5
        h = _half(W, H, s)
        if abs(dx) > h or h <= 0:
            for i, a in enumerate(fruits):
                cx = math.sin(a) * (W / 2 + 2.2)
                cy = H * .56 + math.cos(a) * (H * .44 + 2.6)
                c = _fruit(dx - cx, s - cy, a * .8, seed + i, ripe)
                if c:
                    return c
            return None
        rim = h - abs(dx) if s < H * .56 else min(h - abs(dx), (H - s) * 1.0)
        k = 1.0 * s / H - .4 - .05 * dx * (-1 if flip else 1) + 1.6 * (noise(dx + 40, s, 6, seed) - .5) + jit(x, y, seed, .5)
        old = age * 1.2 - s / H + .5 * (noise(dx + 40, s, 4, seed + 5) - .5)
        if rim < 1.1:                                                 # the pad's thickness, seen along its rim
            k += 1.5 if s > H * .45 else -1.8
        elif rim < 2.2:
            k -= .7
        if old > 0:
            return "cork", k * .8 + (.6 if (int(s) + int(dx / 3)) % 4 == 0 else -.4)
        iu, iv = round((dx + s * .5) / 5.4), round((s - dx * .5) / 5.4)   # areoles in a slanting net
        ax, ay = (iu - .5 * iv) * 5.4 / 1.25, (iv + .5 * iu) * 5.4 / 1.25
        if rim > 1.5 and -.5 <= dx - ax < .5:
            if -.5 <= s - ay < .5:
                return "spine", .2
            if -1.5 <= s - ay < -.5:
                return "wax", k - 2.2
        return "wax", k
    return draw(fn), W + 2 * M, H + 7


def pad(p, at, u, roll, W, H, seed, age=0.0, fruits=(), ripe=False):
    """One pad rising from the point `at` along `u`. Returns a function giving points on its rim."""
    u = norm(u)
    t = frame(u, roll)
    a, w, h = face(W, H, seed, age, fruits, ripe, False)
    b, _, _ = face(W, H, seed + 50, age, fruits, ripe, True)
    sheet(p, [at[i] + u[i] * h / 2 for i in range(3)], t, u, w, h, a, b).raw = True

    def rim(deg):
        """Where a child pad sits on this one's rim, and the way out from it there."""
        q = math.radians(deg)
        x, s = math.sin(q) * W / 2 * .86, H * .56 + math.cos(q) * H * .44 * .88
        way = norm(tuple(u[i] * math.cos(q) + t[i] * math.sin(q) + (.45 if i == 1 else 0) for i in range(3)))
        return tuple(at[i] + u[i] * s + t[i] * x for i in range(3)), way
    return rim


def rads(*deg):
    return tuple(math.radians(d) for d in deg)
ROW = rads(-62, -31, 0, 31, 62)


def trunk(p, w, h, seed=1):
    """Old pads thickened into a stem: cork with the joints still showing."""
    def fn(x, y, f):
        up = f.h - 1 - y
        k = 1.1 * math.sin((x + .5) / f.w * math.pi) - .8 + jit(x, y, seed, 1.0) + (-2.0 if up % 13 == 12 else .7 if up % 13 == 11 else 0)
        if noise(x, up, 4, seed) + .35 * up / f.h > .86:
            return "wax", k - .6
        return "cork", k + (1.0 if (x * 2 + up // 3) % 5 == 0 else 0)
    bx(p, (C_PRICKLY - w // 2, 0, C_PRICKLY - w // 2), (C_PRICKLY - w // 2 + w, h, C_PRICKLY - w // 2 + w), draw(fn), 24, only=ALLSIDES + ("up",), up=draw(lambda x, y, f: ("cork", -1.6 + jit(x, y, 2))))


def bush(p, g, stem, first, ripe=False, buds=False, third=True):
    """Trunk; a ring of pads on it and one standing in the middle; two pads on
    each of those; one more on most of those. `g` scales the pads."""
    s = lambda v: max(6, round(v * g))                                # noqa: E731
    row = ROW if ripe or buds else ()
    trunk(p, *stem)
    for i, (az, pitch, roll) in enumerate(first):
        a, b = math.radians(az), math.radians(pitch)
        u = (math.sin(a) * math.cos(b), math.sin(b), -math.cos(a) * math.cos(b))
        mid = pitch > 80
        at = (C_PRICKLY + math.sin(a) * stem[0] * .3, stem[1] - 4 - 3 * (i % 2), C_PRICKLY - math.cos(a) * stem[0] * .3)
        rim = pad(p, at, u, roll, s(20), s(29 if mid else 26), 10 + i, .3)
        for j, deg in enumerate((-38, 40)):
            at2, u2 = rim(deg + 8 * (i % 2))
            up = third and ((i + j) % 2 == 0 or i % 2 == 0)
            r2 = pad(p, at2, u2, roll + (62 if j else -48) + 9 * i, s(17 + (i + j) % 2), s(23 - i % 3), 30 + 3 * i + j, 0, rads(-66, 40, 66) if up and row else row, ripe)
            if up:
                at3, u3 = r2(-14 if j else 16)
                pad(p, at3, (u3[0] * .7, u3[1] + .25, u3[2] * .7), roll + (110 if j else 20) + 25 * i, s(16), s(20), 60 + 3 * i + j, 0, row, ripe)


#       azimuth, pitch, roll of the pads the trunk bears
RING = ((10, 60, 35), (100, 52, -40), (190, 58, 30), (280, 54, -30), (55, 86, 80))


def plant_prickly():
    m = Model("jellynut-seed", (2, 2), "stage", overhang=True, res=32, contact=0)
    # 0: a cutting, one pad stood in the ground with the first bud on it
    p = m.part("stage0", shapes=[0])
    r = pad(p, (C_PRICKLY, -3, C_PRICKLY), (.1, 1, .05), 20, 10, 14, 1)
    pad(p, r(30)[0], (.3, 1, -.2), 70, 5, 6, 2)
    # 1
    p = m.part("stage1", shapes=[1])
    r = pad(p, (C_PRICKLY, -3, C_PRICKLY), (0, 1, 0), 15, 15, 21, 1, .2)
    for d, roll in ((-40, 60), (36, -50)):
        at, u = r(d)
        q = pad(p, at, u, roll, 12, 15, 5 + d)
    at, u = q(-10)
    pad(p, at, (u[0] * .5, 1, u[2] * .5), 20, 8, 9, 9)
    # 2
    p = m.part("stage2", shapes=[2])
    bush(p, .74, (8, 12), ((15, 60, 35), (135, 56, -40), (255, 62, 60)), third=False)
    # 3: full spread, green buds along the rims
    p = m.part("stage3", shapes=[3])
    bush(p, .88, (11, 20), RING, buds=True)
    # 4: laden
    p = m.part("stage4", shapes=[4])
    bush(p, 1.1, (13, 28), RING, ripe=True)
    return m


# ==== tree-seed ==== from fp-crops/pine.py
# `tree-seed`. Scots pine (Pinus sylvestris), the plantation pine of northern
# Europe: a cone of needles down to the ground while it is young; at felling age
# a clean bole, grey plates below and flaking orange above, under a high broken crown.
#
# Helpers for things that grow: finer tones, cut-out drawing, leaves as folded strips.


def dome(p, c, y0, y1, base, crown, yaw, side, top=None, down=None, drop=0, sunk=0):
    """A square cap: four sloping sides cut to meet at the corners, base and
    crown widths given as (x, z), and a flat top. `side(x, y, f)`, `top`, `down`
    are drawing functions; `drop` lets the sides hang below y0,
    `sunk` sets the top that far down inside them."""
    a = math.radians(yaw)
    ex, ez = (math.cos(a), 0, -math.sin(a)), (math.sin(a), 0, math.cos(a))       # the model's x and z after the turn
    for k, (w0, w1, r0, r1, t_, o) in enumerate((
            (base[0], crown[0], base[1] / 2, crown[1] / 2, ex, ez), (base[0], crown[0], base[1] / 2, crown[1] / 2, tuple(-v for v in ex), tuple(-v for v in ez)),
            (base[1], crown[1], base[0] / 2, crown[0] / 2, tuple(-v for v in ez), ex), (base[1], crown[1], base[0] / 2, crown[0] / 2, ez, tuple(-v for v in ex)))):
        H, run = y1 - y0, r0 - r1
        L = math.hypot(H, run)
        u = tuple(-o[i] * run / L + (H / L if i == 1 else 0) for i in range(3))
        full = round(L) + drop
        W = max(1, round(max(w0, w1)))
        mid = [c[0] + o[0] * r0, y0, c[1] + o[2] * r0]
        C = [mid[i] + u[i] * (L - full / 2) - (o[i] * H / L + (run / L if i == 1 else 0)) * .5 for i in range(3)]

        def cut(x, y, f, w0=w0, w1=w1, L=L, k=k):
            half = (w1 + (w0 - w1) * min(1.0, (y + .5) / L)) / 2
            e = half - abs(x + .5 - f.w / 2)
            return None if e < -.3 else side(x, y, f, e, k)
        sheet(p, C, t_, u, W, full, draw(cut)).raw = True
    v = (c[0], 0, c[1])
    for fn, w, y, d in ((top, crown, y1, "up"), (down, base, y0, "down")):
        if fn:
            if d == "up":                                             # a hair wide and low, so no light shows at the seam
                w = (w[0] + 1, w[1] + 1)
            lo = (round(c[0] - w[0] / 2), y - 2 - sunk if d == "up" else y, round(c[1] - w[1] / 2))
            bx(p, lo, (lo[0] + round(w[0]), lo[1] + 1, lo[2] + round(w[1])), draw(fn), yaw, v, only=(d,))
C_PINE = 32


def tufts(x, y, seed, size=5):
    """Needle clusters: 0 in the dark between them, 1 on a lit tip. Each is a little upturned fan."""
    best = 0
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            a, b = x // size + i, y // size + j
            cx, cy = (a + .2 + .6 * h01(a, b, seed)) * size, (b + .3 + .6 * h01(a, b, seed + 1)) * size
            dx, dy = x + .5 - cx, y + .5 - cy
            r = math.hypot(dx, dy * (1.0 if dy < 0 else 1.5)) / (size * .72)
            v = (1 - r) * (.65 + .5 * h01(a, b, seed + 2)) + (.16 if (x + 2 * y) % 3 == 0 else 0)
            best = max(best, v)
    return best


def side(seed, dark=0.0, bough=0):
    """The flank of a cloud of needles: lit along the shoulder, dark below, its
    lower edge hanging in a few broad lobes."""
    def fn(x, y, f, e, k):
        s = seed + 13 * k
        low = f.h - 5.5 * noise(x, k, 7, s) - (1.5 if e < 2 else 0)
        if y > low:
            return None
        v = y / f.h
        g = tufts(x, y, s)
        return "needle", 5.0 * g - 1.4 - 2.6 * v + (-.8 if e < 1 else 0) + jit(x, y, s, .6) + dark
    return fn


def canopy(seed, dark=0.0):
    """Its top."""
    return lambda x, y, f: ("needle", 5.0 * tufts(x, y, seed + 7) - .7 + jit(x, y, seed, .6) + dark)


def shade(seed):
    """Its underside: bare twigs and dead needles."""
    return lambda x, y, f: ("plate", -1.4) if (x * 3 + y * 5) % 17 < 2 else ("needle", -2.8 + 2.2 * tufts(x, y, seed + 3))


def cloud(p, x, y, z, w, h, d, yaw, seed, dark=0.0, under=True, crown=.62, top=True):
    """A pad of foliage, domed: `crown` is how much of its width is flat on top."""
    dome(p, (C_PINE + x, C_PINE + z), y, y + h, (w, d), (w * crown, d * crown), yaw, side(seed, dark), canopy(seed, dark) if top else None, shade(seed) if under else None, drop=2)


def bark(seed, y0, turn=40):
    """Grey fissured plates low down, thin orange flakes above; the change comes over a player's height or so."""
    def fn(x, y, f):
        up = y0 + f.h - 1 - y
        k = 1.0 * math.sin((x + .5) / f.w * math.pi) - .5 + jit(x, y, seed, .8)
        high = (up - turn) / 14 + 1.6 * (noise(x, up, 4, seed) - .5)
        if high > 0:
            scale = noise(x * 1.6, up, 4, seed + 2)
            return "flake", k + (1.4 if scale > .62 else -1.3 if scale < .3 else 0) + min(.8, high * .5)
        lean = x + 2.4 * (noise(x, up, 9, seed + 5) - .5) * 2             # long fissures that wander and close, few cross cracks
        c, col = math.floor(lean / 3.6), (lean / 3.6) % 1
        if col < .28 and h01(c, up // 7, seed) > .16:
            return "plate", k - 2.6
        end = (up + 7 * c) % 13 == 0 and h01(c, (up + 7 * c) // 13, seed + 1) > .35
        return "plate", k + .4 + (.9 if col < .56 else 0) - (2.2 if end else 0) + 1.2 * (h01(c, (up + 7 * c) // 13, seed) - .5)
    return draw(fn)


def branch(p, az, y0, y1, r):
    """A limb from the trunk to the pad it carries, cut out of one upright sheet: it leaves level and turns up."""
    H = y1 - y0 + 4

    def fn(x, y, f):
        q = (x if near else f.w - 1 - x) / (f.w - 1)
        mid = (f.h - 3) - (f.h - 5) * q ** 1.5
        d = y + .5 - mid
        return ("flake", 1.2 - .8 * d - 1.2 * q + jit(x, y, az, .8)) if abs(d) < 2.4 - 1.0 * q else None
    faces = []
    for near in (True, False):
        g = [[fn(x, y, type("F", (), {"w": r, "h": H})) for x in range(r)] for y in range(H)]
        faces.append(draw(lambda x, y, f, g=g: g[y][x]))
    bx(p, (C_PINE, y0 - 3, C_PINE), (C_PINE + r, y0 - 3 + H, C_PINE + 1), faces[0], 90 - az, (C_PINE, 0, C_PINE), only=("south", "north"), north=faces[1])


def plant_pine():
    m = Model("tree-seed", (2, 2), "stage", overhang=True, res=32, contact=0)
    # 0: a planted seedling, one leader and a whorl
    p = m.part("stage0", shapes=[0])
    for yaw in (20, 110):
        def seedling(x, y, f):
            a = abs(x - 5)
            if a < 1 and y > 6:
                return "plate", 0 - .4 * (y % 2)
            top = a * .9 + (0 if a < 1.5 else 3)
            if a > (y - top + 1) * .9 + 1 or y > 11 + (a > 2) * 1 or (y > 6 and (x + y) % 3 == 0) or y < top - 1:
                return None
            return "needle", 2.4 - .35 * y + jit(x, y, 3, 1.4)
        bx(p, (C_PINE - 5, 0, C_PINE), (C_PINE + 6, 15, C_PINE + 1), draw(seedling), yaw, only=("north", "south"))
    # 1 to 3: a cone, whorl on whorl, dense to the ground; by the third the lowest are shaded off
    p = m.part("stage1", shapes=[1])
    bx(p, (C_PINE - 1, 0, C_PINE - 1), (C_PINE + 2, 6, C_PINE + 2), bark(1, 0), 10, only=ALLSIDES)
    cloud(p, 0, 4, 0, 21, 12, 21, 12, 3, 0, False, .3, False)
    cloud(p, 0, 12, 0, 13, 17, 13, 57, 4, .4, False, .1, False)
    p = m.part("stage2", shapes=[2])
    bx(p, (C_PINE - 2, 0, C_PINE - 2), (C_PINE + 3, 8, C_PINE + 3), bark(1, 0), 10, only=ALLSIDES)
    cloud(p, 0, 5, 0, 36, 17, 36, 12, 3, -.2, False, .5, False)
    cloud(p, 0, 17, 0, 28, 17, 28, 55, 4, .1, False, .4, False)
    cloud(p, 0, 30, 0, 18, 22, 18, 20, 5, .4, False, .1, False)
    p = m.part("stage3", shapes=[3])
    bx(p, (C_PINE - 4, 0, C_PINE - 4), (C_PINE + 4, 26, C_PINE + 4), bark(1, 0, 60), 10, only=ALLSIDES)
    cloud(p, 0, 17, 0, 46, 19, 46, 12, 3, -.4, True, .6, False)
    cloud(p, 0, 31, 0, 38, 19, 38, 55, 4, -.1, False, .55, False)
    cloud(p, 0, 45, 0, 30, 19, 30, 20, 5, .1, False, .45, False)
    cloud(p, 0, 59, 0, 19, 27, 19, 62, 6, .4, False, .1, False)
    # 4: felling age
    p = m.part("stage4", shapes=[4])
    bx(p, (C_PINE - 6, 0, C_PINE - 6), (C_PINE + 6, 36, C_PINE + 6), bark(1, 0, 34), 10, only=ALLSIDES)
    bx(p, (C_PINE - 5, 36, C_PINE - 5), (C_PINE + 5, 86, C_PINE + 5), bark(1, 36, 34), 10, only=ALLSIDES)
    bx(p, (C_PINE - 6, 35, C_PINE - 6), (C_PINE + 6, 36, C_PINE + 6), draw(lambda x, y, f: ("flake", -1.5)), 10, only=("up",))
    for az, y0, y1, r in ((62, 48, 68, 25), (300, 52, 75, 25), (222, 34, 57, 24)):
        branch(p, az, y0, y1, r)
    # the crown: one broad broken head and three pads carried out below it
    dome(p, (C_PINE + 1, C_PINE - 1), 84, 98, (50, 46), (36, 32), 14, side(11, .2), None, shade(11), drop=2)
    dome(p, (C_PINE + 1, C_PINE - 1), 92, 110, (43, 39), (13, 11), 14, side(17, .9), canopy(17, .5), drop=3)
    cloud(p, 21, 66, -11, 38, 17, 33, -24, 13, -.1, crown=.45)
    cloud(p, -21, 73, -10, 36, 17, 32, 38, 12, 0, crown=.45)
    cloud(p, 3, 76, 24, 40, 16, 30, 8, 14, .1, crown=.45)
    cloud(p, -17, 55, 18, 24, 12, 22, 50, 15, -.2, True, .4)
    return m


# ==== artificial-yumako-soil, overgrowth-yumako-soil, artificial-jellynut-soil, overgrowth-jellynut-soil ==== from fp-crops/soils.py
# Four planting soils, one tile each. Red laterite for the banana, black volcanic
# gravel for the prickly pear; each laid in ridges with a drip line, or given over to
# what is let grow under the crop.
#
# Every variant is drawn from the kinds of its four corners (code = north-west 1,
# north-east 2, south-west 4, south-east 8). What lies on a corner is fixed by that
# corner, and what crosses an edge by the two corners at its ends, so any two tiles
# that share an edge always meet, and no two variants repeat side by side by rule.
#
# Helpers for things that grow: finer tones, cut-out drawing, leaves as folded strips.

N = 32


def tnoise(x, y, cells, s):
    """Smooth noise that repeats every tile, so it runs on across any edge."""
    a, b = x / N * cells, y / N * cells
    i, j = math.floor(a), math.floor(b)
    u, v = a - i, b - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    h = lambda p, q: h01(p % cells, q % cells, s)                     # noqa: E731
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def spots(seed, code, r, corner=1, edge=1, inner=2):
    """Patches (x, z, radius) spread evenly over the tile and its edges."""
    nw, ne, sw, se = (code >> k & 1 for k in range(4))
    out = []

    def one(key, x0, x1, z0, z1):
        a, b, q = (h01(key, seed, j) for j in (1, 2, 3))
        out.append((x0 + (x1 - x0) * a, z0 + (z1 - z0) * b, r * (.45 + .95 * q)))
    for i in range(corner):
        for k, x, z in ((nw, 0, 0), (ne, N, 0), (sw, 0, N), (se, N, N)):
            one(100 + 10 * i + k, x - 4, x + 4, z - 4, z + 4)
    for i in range(edge):
        for a, b, z in ((nw, ne, 0), (sw, se, N)):
            one(200 + 10 * i + 2 * a + b, 10, 22, z - 5, z + 5)
        for a, b, x in ((nw, sw, 0), (ne, se, N)):
            one(300 + 10 * i + 2 * a + b, x - 5, x + 5, 10, 22)
    for i in range(inner):
        one(400 + 10 * i + 100 * code, 8, 24, 8, 24)
    return out


def cover(x, y, ps, seed, rough=3.0):
    """How deep inside a patch a texel lies, negative outside."""
    best = max(r - math.hypot(x + .5 - a, y + .5 - b) for a, b, r in ps)
    return best + rough * (tnoise(x, y, 8, seed) - .5) + rough * .6 * (tnoise(x, y, 16, seed + 1) - .5)


def lump(x, y, ps):
    """Clods and stones: lit on the near-north side, shaded on the other. None off them."""
    for a, b, r in ps:
        dx, dy = x + .5 - a, y + .5 - b
        if dx * dx + dy * dy * 1.4 < r * r:
            return 1.5 if dy + .4 * dx < -r * .15 else -.3
        if dx * dx + (dy - 1) ** 2 * 1.4 < r * r:
            return -1.8
    return None


def bed(x, y, code, depth):
    """Two ridges to a tile, running west to east, crumbled at their edges."""
    y = y + 2.2 * (tnoise(x, y, 6, 71) - .5)
    v = (y + .5 - 8) / 16 * math.tau
    return depth * (math.cos(v) + .35 * math.sin(v))


def grit(x, y, code, a):
    return jit(x, y, code, a) + a * 1.1 * (tnoise(x, y, 11, 5) - .5)


def drip(x, y):
    """One line to a tile, a dripper to every block; the ground under each is wet."""
    if y == 11:
        return "hose", 1.6 if x % 16 == 8 else .2 + .4 * (x % 2)
    if y == 12 and x % 16 not in (7, 8, 9):
        return "shadow", 0
    q = math.hypot((x % 16) - 8, (y - 13) * 1.3)
    return ("wet", 0) if q < 2.9 else None


def laterite(code):
    clods = spots(11, code, 1.6, 1, 2, 5)

    def fn(x, y, f):
        k = bed(x, y, code, 1.15) + grit(x, y, code, 1.5) + (lump(x, y, clods) or 0)
        d = drip(x, y)
        if d and d[0] == "hose":
            return d
        return "laterite", k + (0 if not d else -1.1 if d[0] == "shadow" else -1.7)
    return draw(fn)


def mulched(code):
    mats, trash, clods = spots(21, code, 6.6), spots(31, code, 3.2, 0, 1, 1), spots(11, code, 1.5, 1, 1, 3)

    def fn(x, y, f):
        d = cover(x, y, mats, 21, 4.5)
        if d > 0:                                                     # living mulch: a creeping legume
            if d > 1.5 and h01(x, y, code + 3) > .993:
                return "straw", 3
            return "clover", 4.2 * (tnoise(x, y, 16, 7) - .5) + 1.0 * (tnoise(x, y, 8, 9) - .5) + jit(x, y, 5, 1.6) - (1.7 if d < .9 else 0)
        q = cover(x, y, trash, 31, 4.0)
        if q > 0:                                                     # torn banana leaf, left where it fell
            return ("straw", (.6 if (x + 3 * y) % 5 < 2 else -1.2) + jit(x, y, 9, 1.0)) if (x + 3 * y) % 5 < 4 else ("humus", -1.5)
        k = bed(x, y, code, .5) + grit(x, y, code, 1.5) + (lump(x, y, clods) or 0) - (1.2 if d > -1.3 else 0)
        return ("humus", k + .7) if tnoise(x, y, 8, 41) + .35 * h01(x, y, 6) > .62 else ("laterite", k - 1.5)
    return draw(fn)


def ash(code):
    stones = spots(41, code, 1.35, 1, 1, 4)

    def fn(x, y, f):
        k = bed(x, y, code, .95) + jit(x, y, code, 2.4)                # loose cinders, not earth
        d = drip(x, y)
        if d and d[0] == "hose":
            return "hose", d[1] - 1.8
        s = lump(x, y, stones)
        if s is not None and s > -1:
            return "pumice", s * .9 - 1.1
        return "ash", k + (s or 0) + (0 if not d else -1.0 if d[0] == "shadow" else -1.6)
    return draw(fn)


def lichened(code):
    mats, sed, stones = spots(51, code, 6.6), spots(61, code, 3.0, 1, 0, 1), spots(41, code, 1.35, 1, 1, 3)

    def fn(x, y, f):
        q = cover(x, y, sed, 61, 6.0)
        if q > 0:                                                     # stonecrop, red where the ground is poor
            return "sedum", 3.6 * (tnoise(x, y, 16, 17) - .5) + jit(x, y, 8, 1.4) - (1.5 if q < .9 else 0)
        d = cover(x, y, mats, 51, 4.5)
        if d > 0:                                                     # foam lichen, the first thing to take on lava
            return "lichen", 3.4 * (tnoise(x, y, 16, 27) - .5) + 1.2 * (tnoise(x, y, 8, 19) - .5) + jit(x, y, 6, 1.6) - (1.6 if d < .9 else 0)
        s = lump(x, y, stones)
        if s is not None and s > -1:
            return "pumice", s * .8 - 1.8
        return "ash", bed(x, y, code, .5) + jit(x, y, code, 2.2) - .4 + (s or 0) - (1.2 if max(q, d) > -1.3 else 0)
    return draw(fn)


def soil(name, top, edge):
    m = Model(name, (1, 1), "variant", res=32, contact=0)
    m.variants = 16
    m.part("edge").box((0, 0, 0), (N, 1, N), draw(lambda x, y, f: (edge, -1.4 + jit(x, 0, 3))), only=("north", "south", "east", "west"), solid=False).raw = True
    for code in range(16):
        m.part("top%d" % code, shapes=[code]).box((0, 0, 0), (N, 1, N), top(code), only=("up",), solid=False).raw = True
    return m


MODELS = {
    "yumako-seed": plant,
    "jellynut-seed": plant_prickly,
    "tree-seed": plant_pine,
    "artificial-yumako-soil": lambda: soil("artificial-yumako-soil", laterite, "laterite"),
    "overgrowth-yumako-soil": lambda: soil("overgrowth-yumako-soil", mulched, "humus"),
    "artificial-jellynut-soil": lambda: soil("artificial-jellynut-soil", ash, "ash"),
    "overgrowth-jellynut-soil": lambda: soil("overgrowth-jellynut-soil", lichened, "ash"),
}
