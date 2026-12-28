"""`yumako-seed`. From the fe'i banana (Musa x troglodytarum), the Pacific banana
that carries its bunch bolt upright over the leaves instead of hanging it."""
import math
from kit import Model
from brush import ALLSIDES, bx, draw, h01, jit, noise, strip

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


def spear(y, h, w=3):
    """The next leaf, still rolled."""
    return draw(lambda x, yy, f: ("blade", 2.2 - 1.6 * x - 1.6 * yy / f.h + (1 if (yy + 3 * x) % 9 == 0 else 0)))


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


def models():
    return [plant()]
