"""The trees of the first planet, from the ground and height each of the save's kinds grows at."""
import math
from kit import Model
from kit.paint import Paint
from growth import C, LEAF, Pic, bark, birchbark, card, h01, jit, lean, leaves, limb, noise, post, scatter, tone, turned
STAGES = 4


def bough(w, h, m, leaf, seed, k=0.0, full=1.0, r=5.0, step=None, lobes=.22, squash=.75, other=None, share=0.0, top=.5, bottom=.5, fall=0.0, spread=1.5,
          depth=2.4, twig=None):
    """A spray of foliage that fills a rounded, uneven outline; `full` is how much of it has leaves.
    `top` and `bottom` are its widths there, of its widest."""
    pic = Pic(w, h)
    cx, cy = w / 2, h / 2

    def inside(x, y):
        v = (y - cy) / cy
        a = math.atan2(x - cx, cy - y)
        side = (top if v < 0 else bottom) + (1 - (top if v < 0 else bottom)) * math.sqrt(max(0, 1 - v * v))
        edge = side * (cx - r * .8) * (1 - lobes + 2 * lobes * noise(math.sin(a) * 9 + 20, math.cos(a) * 9 + 20, 4, seed))
        return abs(x - cx) < edge and r * .5 < y < h - r * .6
    spots = scatter(inside, w, h, step or r * 1.25, seed)
    if full < 1:
        spots = [s for i, s in enumerate(spots) if noise(s[0], s[1], 11, seed + 40) * .6 + h01(i, seed, 41) * .4 < full * .92]
    leaves(pic, m, leaf, seed, [(x, y, k + 1.0 - depth * y / h + jit(i, seed, 42, 1.4)) for i, (x, y) in enumerate(spots)], r, squash, None if full == 1 else round(r * r * (.45 + .45 * full)), other=other,
           share=share, fall=fall, spread=spread)
    if twig and full < 1:                           # what shows once leaves are gone
        w2 = Pic(w, h)
        limb(w2, twig, w / 2, h - 1, jit(seed, 1, 1, 30), h * .8, 2.2, seed, forks=3, angle=44, curl=1)
        limb(w2, twig, w / 2, h - 1, -50 if seed % 2 else 50, w * .45, 1.6, seed + 1, rise=.5, forks=2, angle=40, curl=1)
        pic.under(w2)
    return pic


def ring(p, make, n, radius, y, pitch, az0=0.0, seed=0, uneven=.12, back=None, c=(C, C), kinds=2):
    """`n` boughs round the trunk, their lower edges at `radius` and height `y`. `make(i)` draws one; `kinds` are drawn in all."""
    pics = [make(i) for i in range(min(kinds, n))]
    for i in range(n):                              # uneven, or it would be a lampshade
        az = az0 + 360 / n * i + jit(i, seed, 21, 50 / n)
        r, up = radius * (1 + uneven * 2 * (h01(i, seed, 22) - .5)), y + jit(i, seed, 23, 60 * uneven)
        d = turned(az)
        lean(p, pics[i % len(pics)], (c[0] + d[0] * r, up, c[1] + d[2] * r), az, pitch + jit(i, seed, 24, 14), back)


def flat(p, pic, y, yaw=0, c=(C, C), up=True, down=None):
    """A level sheet: `pic` seen from above, `down` from below."""
    d = turned(yaw)
    lean(p, pic, (c[0] + d[0] * pic.h / 2, y, c[1] + d[2] * pic.h / 2), yaw, 90, down)


def below(p, pic, y, yaw=0, c=(C, C)):
    """The underside of a crown, one quad."""
    a = pic.w / 2
    post(p, (round(c[0] - a), y, round(c[1] - pic.h / 2)), (round(c[0] - a) + pic.w, y + 1, round(c[1] - pic.h / 2) + pic.h), None, yaw, only=("down",), c=(c[0], 0, c[1]), down=pic.paint())


def clothed(wood, m, leaf, seed, inside, k=0.0, full=1.0, r=5.0, step=None, squash=.75, other=None, share=0.0, fall=0.0, spread=1.5, depth=2.4, behind=.35, trim=False):
    """The whole tree from one side: its limbs, with leaves on them and a few behind. `inside(x, y)` is its outline;
    with `trim` no twig of a tree in full leaf reaches out of it."""
    if trim and full == 1:
        low = max((y for y in range(wood.h) if inside(wood.w / 2, y)), default=0)
        wood.cut(lambda x, y: y > low - 4 or abs(x - wood.w / 2) < 4 or inside(x, y))
    pic, back = Pic(wood.w, wood.h), Pic(wood.w, wood.h)
    spots = scatter(inside, pic.w, pic.h, step or r * 1.25, seed)
    if full < 1:
        near = {(x + a, y + b) for y, row in enumerate(wood.px) for x, c in enumerate(row) if c for a in (-4, 0, 4) for b in (-4, 0, 4)}
        spots = [s for i, s in enumerate(spots) if (int(s[0]), int(s[1])) in near and noise(s[0], s[1], 11, seed + 40) * .6 + h01(i, seed, 41) * .4 < full * 1.05]
    rows = [y for _, y in spots] or [0]
    y0, y1 = min(rows), max(rows) + 1
    lit = [(x, y, k + 1.0 - depth * (y - y0) / (y1 - y0) + jit(i, seed, 42, 1.4)) for i, (x, y) in enumerate(spots)]
    n = None if full == 1 else round(r * r * (.45 + .45 * full))
    leaves(back, m, leaf, seed + 1, [(x + 2, y + 1, q - 1.8) for i, (x, y, q) in enumerate(lit) if h01(i, seed, 43) < behind + .3 * (full == 1)], r, squash, n, fall=fall, spread=spread)
    leaves(pic, m, leaf, seed, [s for i, s in enumerate(lit) if h01(i, seed, 43) >= behind], r, squash, n, other=other, share=share, fall=fall, spread=spread)
    return pic.under(wood).under(back)


def dome(cx, w, y0, y1, seed, waist=.55, lobes=.2, foot=.6):
    """A rounded crown between two heights of a picture, widest at `waist` of the way down; `foot` is its width at the bottom."""
    def inside(x, y):
        v = (y - y0) / (y1 - y0)
        if not 0 < v < 1:
            return False
        q = (waist - v) / waist if v < waist else (v - waist) / (1 - waist)
        side = math.sqrt(1 - q * q) if v < waist else foot + (1 - foot) * math.sqrt(1 - q * q)
        a = math.atan2(x - cx, .5 - v)
        return abs(x - cx) < w / 2 * side * (1 - lobes + 2 * lobes * noise(math.sin(a) * 9 + 20, v * 12, 4, seed))
    return inside


def within(pic, crowns, y, k=.7):
    """`pic`, a level sheet at height y, cut to the crown there: seen edge-on it must not stick out of the upright sheets
    from any side, and from half-way between them those look only `k` as wide as they are."""
    reach = []
    for c in crowns:
        rows = [c.px[r] for r in range(c.h - y - 5, c.h - y + 4)]
        left = max((c.w / 2 - x for row in rows for x in range(c.w // 2) if row[x]), default=0)
        right = max((x + 1 - c.w / 2 for row in rows for x in range(c.w // 2, c.w) if row[x]), default=0)
        reach.append(min(left, right))
    r = min(reach) * k
    pic.px = [[t and (t[0], t[1] - 1.7, *t[2:]) for t in row] for row in pic.px]      # the game lights a level face most: without this it is a pale line
    return pic.cut(lambda x, q: math.hypot(x + .5 - pic.w / 2, q + .5 - pic.h / 2) < r)


def tree(name, w, h, wood, crown, near, roof=None, trunk=None, bark_=None, footprint=(1, 1)):
    """One kind in its four stages. Two upright sheets, crossed, carry the whole tree: they alone are its far version, with
    `roof` over them for whoever looks down. `near` hangs boughs round them, `trunk` puts a post through them.
    wood(k, m) draws the limbs of sheet k in material m; crown(k, s, wood) its picture at stage s."""
    m = Model(name, footprint, "stage", overhang=True, res=32, contact=0)
    c = (16 * footprint[0], 16 * footprint[1])
    for s in range(STAGES):
        grey = s == STAGES - 1
        p = m.part("sheets%d" % s, shapes=[s])
        pics = [wood(k, "greywood" if grey else None).rooted() for k in range(1 if 0 < s < STAGES - 1 else 2)]
        pics = pics if grey else [crown(k, s, pic) for k, pic in enumerate(pics)]
        for k in range(2):
            card(p, pics[k % len(pics)], 20 + 90 * k, None, 0, c)
        p = m.part("near%d" % s, shapes=[s])
        p.lod = "near"
        if trunk:
            trunk(p, "greywood" if grey else None)
        if not grey:
            near(p, s)
            if roof:
                p = m.part("far%d" % s, shapes=[s])
                p.lod = "far"
                pic, y = roof(s)
                flat(p, within(pic, pics, y), y, 20, c)
    return m


FULL = ((1, .0), (.7, .25), (.36, .55))             # how many of its leaves a tree still has, and how many of those are sallow


def how(s, gone="sallow", **kw):
    full, share = FULL[s]
    return dict(full=full, other=gone, share=share, **kw)


# ---- the kinds ------------------------------------------------------------------------
def oak():
    L, B, W, H = "oakleaf", "oakbark", 104, 108

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        for a, ln, w, y in ((-44, 56, 4.6, 80), (36, 60, 5, 78), (-6, 70, 5.5, 76), (60, 46, 3.4, 72), (-64, 46, 3.4, 74)):
            limb(pic, m, W / 2 + a / 20, y, a + jit(k, a, 3, 14), ln, w, 11 + k * 31 + a, rise=.5, forks=3, angle=36, curl=1)
        pic.cut(lambda x, y: y < 80 - .16 * abs(x - W / 2))
        limb(pic, m, W / 2, H - 1, 0, 34, 10, 5, forks=0, thin=.9)
        return pic

    def near(p, s):
        ring(p, lambda i: bough(58, 40, L, "oak", 60 + i, -.3, r=5.5, twig=B, **how(s)), 5 - s, 36, 38, 16, 60, 3)
        if s < 2:
            ring(p, lambda i: bough(54, 40, L, "oak", 70 + i, .7, r=5.5, twig=B, **how(s)), 4, 31, 66, 46, 20, 4)
            below(p, bough(76, 76, L, "oak", 90, -2.6, r=6, lobes=.1, **how(s)), 44, 20)
    return tree("tree-01", W, H, wood, lambda k, s, pic: clothed(pic, L, "oak", 50 + k, dome(W / 2, W - 8, 2, 66, 5 + k), .3, r=5.5, **how(s)), near,
                lambda s: (bough(84, 84, L, "oak", 91, .4, r=6, lobes=.12, depth=.6, **how(s)), 74),
                lambda p, g: post(p, (C - 6, 0, C - 6), (C + 6, 38, C + 6), bark(g or B, 5, moss="lichenbark", foot=20), 12))


def whorls(pic, m, wood, seed, tiers, leaf="spruce", full=1.0, droop=.35, lift=.25, hang=5, other=None, share=0.0, needles=1.5, k=0.0, x=None, only=False):
    """A conifer from one side: at each height of `tiers` (y, reach) a bough to the left and one to the right, sinking
    and turned up at the end, with its needles hung under it."""
    x = pic.w / 2 if x is None else x
    for i, (y, reach) in enumerate(sorted(tiers, key=lambda t: -t[0])):
        for side in (-1, 1):
            n = i * 2 + (side > 0)
            L = reach * (.82 + .3 * h01(n, seed, 1)) * (1 if not only else .55 + .4 * h01(n, seed, 8))
            y0, path = y + jit(n, seed, 2, 3), []
            for d in range(round(L)):
                q = d / max(1, L)
                path.append((x + side * d, y0 + droop * d - lift * L * q ** 3))
            if h01(n, seed, 3) < full + .25 or only:
                for d, (a, b) in enumerate(path):
                    pic.set(a, b, wood, .2 - (d % 3 == 0) * .8)
                    if d < L * .4:
                        pic.set(a, b + 1, wood, -1.2)
            if only:
                for d in range(3, len(path), 4):
                    for e in range(1, 4 + (h01(d, n, seed) > .5) * 2):
                        pic.set(path[d][0] - side * e * .3, path[d][1] + e, wood, -.8)
                continue
            for d, (a, b) in enumerate(path):
                if h01(d // 5, n, seed + 4) > full * 1.05:
                    continue
                room = hang * (1 - .55 * (d / L)) * (.7 + .6 * h01(d // 3, n, seed + 5))
                for e in range(round(needles * room / 2)):
                    v = h01(d, e + 9 * n, seed + 6)
                    mat = other if other and h01(d // 3, n * 7 + e, seed + 7) < share else m
                    kk = k + 1.7 - 3.4 * v + jit(d, e + n, seed, .8) + .3 * (side < 0) + .9 * (d / L > .8)
                    for u, w, s in LEAF[leaf]:
                        pic.set(a + u + jit(d, e, seed, 2), b - 1 + v * room + w, mat, kk + s)
    return pic


def fan(w, h, m, wood, seed, n=4, leaf="spruce", hang=5, k=0.0, grow=.5, droop=.3, **kw):
    """A stretch of a conifer's flank: a few tiers of boughs that widen downward."""
    pic = Pic(w, h)
    step = (h - hang) / n
    whorls(pic, m, wood, seed, [(2 + step * (i + .1), (w / 2 - 1) * (grow + (1 - grow) * (i + 1) / n)) for i in range(n)], leaf, hang=hang, k=k, droop=droop, **kw)
    return pic


def spruce():
    L, B, W, H = "fir", "firbark", 68, 128
    tiers = [(6 + i * 8.6, 3 + 31 * ((i + .6) / 13) ** .85) for i in range(13)]

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        limb(pic, m, W / 2, H - 1, 0, H - 4, 5, 3, forks=0, thin=.2, least=1)
        return whorls(pic, m, m, 5 + k, tiers, only=True) if m == "greywood" else pic

    def crown(k, s, pic):
        front = Pic(W, H)
        whorls(front, L, B, 5 + k, tiers, k=.2, hang=9, needles=1.7, **how(s, "firbrown"))
        return front.under(pic)

    def near(p, s):
        for i, (n, w, h, r, y, pitch, t) in enumerate(((4, 58, 42, 25, 8, 25, 4), (4, 46, 40, 17, 40, 22, 4), (3, 30, 38, 10, 70, 16, 4))):
            if s < 2 or i < 2:
                ring(p, lambda j: fan(w, h, L, B, 60 + i * 7 + j, t, k=-.3 + .5 * i, hang=9, needles=1.7, **how(s, "firbrown")), n - (s == 2), r, y, pitch, 65 + 45 * i, i, .06, kinds=1)
        if s < 1:
            below(p, bough(48, 48, L, "spruce", 90, -2.8, r=5, lobes=.12), 15, 20)
    return tree("tree-07", W, H, wood, crown, near, lambda s: (star(58, L, B, 91, **how(s, "firbrown")), 44),
                lambda p, g: post(p, (C - 3, 0, C - 3), (C + 3, 26 if not g else 60, C + 3), bark(g or B, 5, 2.6), 12))


def star(w, m, wood, seed, full=1.0, other=None, share=0.0, arms=9, leaf="spruce"):
    """A conifer from above: boughs like spokes, shorter toward the top."""
    pic = Pic(w, w)
    for lap, (reach, k) in enumerate(((1, -1.0), (.68, .2), (.38, 1.3))):
        for i in range(arms - 2 * lap):
            a = math.tau * (i + .5 * lap + jit(i, lap, seed, .4)) / (arms - 2 * lap)
            for d in range(round(w / 2 * reach * (.85 + .15 * h01(i, lap, seed)))):
                for e in range(-2, 3):
                    if abs(e) <= 1.2 + 1.8 * d / (w / 2 * reach) and h01(d, e + 7 * i, seed + lap) < full:
                        x, y = w / 2 + math.sin(a) * d + math.cos(a) * e, w / 2 - math.cos(a) * d + math.sin(a) * e
                        mat = other if other and h01(d // 3, e + i, seed + 3) < share else m
                        pic.set(x, y, mat, k + .9 - .7 * abs(e) + jit(d, e + i, seed + 5, 1.2))
    return pic


def larch(name="tree-02", L="larchleaf", seed=5):
    """Open spire: level boughs with gaps between them, turned up at the ends, and tufts strung along them."""
    B, W, H = "firbark", 80, 134
    tiers = [(8 + i * 10.2, 4 + 36 * ((i + .5) / 11) ** .7) for i in range(10)]

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        limb(pic, m, W / 2, H - 1, 0, H - 4, 5.5, 3, forks=0, thin=.15, least=1)
        return whorls(pic, m, m, seed + k, tiers, only=True, droop=.12, lift=.45) if m == "greywood" else pic

    def crown(k, s, pic):
        front = Pic(W, H)
        whorls(front, L, B, seed + k, tiers, "larch", hang=6, needles=1.5, droop=.12, lift=.45, k=.3, **how(s, "firbrown"))
        return front.under(pic)

    def near(p, s):
        for i, (n, w, h, r, y, pitch, t) in enumerate(((3, 66, 44, 25, 26, 30, 4), (3, 50, 44, 16, 62, 24, 4))):
            ring(p, lambda j: fan(w, h, L, B, seed + 60 + i * 7 + j, t, "larch", k=-.1 + .5 * i, hang=6, needles=1.4, droop=.12, lift=.4, **how(s, "firbrown")), n - (s == 2), r, y, pitch, 65 + 60 * i, i, .06, kinds=1)
    return tree(name, W, H, wood, crown, near, lambda s: (star(66, L, B, seed + 91, arms=7, leaf="larch", **how(s, "firbrown")), 56),
                lambda p, g: post(p, (C - 3, 0, C - 3), (C + 3, 44, C + 3), bark(g or B, 5, 2.6), 12))


def poplar():
    """Lombardy poplar: every limb goes straight up, and so does the tree."""
    L, B, W, H = "aspen", "ashbark", 38, 150

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        limb(pic, m, W / 2, H - 1, 0, H - 6, 5, 3, forks=0, thin=.05, least=1)
        for i in range(11):
            y, side = H - 22 - i * 10, 1 if (i + k) % 2 else -1
            limb(pic, m, W / 2, y, side * (26 + jit(i, k, 1, 8)), 40 - i * 2.4, 2.0 - i * .08, 20 + i + 30 * k, rise=.7, forks=2, angle=16, curl=.5)
        return pic

    def spire(x, y):
        v = (y - 2) / (H - 20)
        return 0 < v < 1 and abs(x - W / 2) < (W / 2 - 2) * min(1, 1.9 * v ** .75, 2.6 * (1 - v) ** .6) * (.84 + .3 * noise(x * .2, y, 7, 3))

    def near(p, s):
        for i, (n, y) in enumerate(((4, 20), (4, 64))):
            if s < 2 or i:
                ring(p, lambda j: bough(28, 56, L, "poplar", 60 + i * 5 + j, .4 * i, r=4, squash=1.2, twig=B, lobes=.12, top=.55, bottom=.6, **how(s)), n - (s == 2), 12 - i, y, 5, 65 + 45 * i, i, .06)
    return tree("tree-03", W, H, wood, lambda k, s, pic: clothed(pic, L, "poplar", 50 + k, spire, .3, r=4, squash=1.2, trim=True, **how(s)), near,
                lambda s: (bough(32, 32, L, "poplar", 91, .8, r=4, lobes=.1, depth=.4, **how(s)), 96),
                lambda p, g: post(p, (C - 3, 0, C - 3), (C + 3, 30, C + 3), bark(g or B, 5, 2.6), 12))


def birch():
    """Silver birch: a thin white stem, and a loose crown that hangs in threads."""
    L, B, W, H = "birchleaf", "birchskin", 76, 122

    def stem_(pic, m, k):
        limb(pic, m, W / 2, H - 1, 1.5 - 3 * k, H - 16, 5, 3, forks=0, thin=.2, least=1.2)
        if m == B:                                  # the dark marks across it
            for y in range(H):
                if y > H - 12 and h01(y, k, 4) > .35 or h01(y // 2, k, 5) > .74:
                    for x in range(W // 2 - 5, W // 2 + 6):
                        if pic.get(x, y) and h01(x, y // 2, 6) > .3:
                            pic.set(x, y, "scar", jit(x, y, 1))

    def wood(k, m):
        pic, fine = Pic(W, H), m or "birchtwig"
        for i in range(8):
            y, side = H - 44 - i * 8, 1 if (i + k) % 2 else -1
            limb(pic, fine, W / 2, y, side * (24 + jit(i, k, 1, 10)), 40 - i * 3.0, 1.5, 20 + i + 30 * k, bend=side * 1.7, forks=3, angle=24, least=.6)
        stem_(pic, m or B, k)
        return pic

    def threads(pic, s, seed, x0=0, step=5):
        """Hanging twigs with small leaves along them."""
        full, share = FULL[s]
        for i in range(round(pic.w / step)):
            x = x0 + (i + h01(i, seed, 1)) * step
            top = next((y for y in range(pic.h) if pic.get(int(x), y)), None)
            if top is None or h01(i, seed, 2) > full + .15:
                continue
            y0 = top + (pic.h - top) * (.2 + .35 * h01(i, seed, 3))
            for d in range(round(12 + 22 * h01(i, seed, 4))):
                if y0 + d < pic.h and h01(i, d, seed) < .75 * full + .1:
                    pic.set(x + (d % 3 == 0) - (d % 5 == 0), y0 + d, "sallow" if h01(d, i, seed + 1) < share else L, 1.1 - d * .07 + jit(i, d, seed, 1.6))
        return pic

    def crown(k, s, pic):
        c = clothed(pic, L, "birch", 50 + k, dome(W / 2, W - 10, 1, 76, 5 + k, .6, .2, .35), .6, r=4.6, step=6.2, squash=.9, behind=.22, trim=True, **how(s))
        return threads(c, s, 7 + k).cut(lambda x, y: y < 92 or abs(x - W / 2) < 6)

    def near(p, s):
        for i, (n, w, h, r, y, pitch) in enumerate(((4, 44, 50, 24, 32, 8), (3, 40, 40, 15, 70, 30))):
            if s < 2 or not i:
                ring(p, lambda j: threads(bough(w, h, L, "birch", 60 + i * 5 + j, .4 * i, r=4.2, step=7.4, squash=.9, twig="birchtwig", top=.4, bottom=.3, **how(s)), s, 80 + j + i), n - (s == 2), r, y, pitch, 65 + 40 * i, i, .1)
    return tree("tree-04", W, H, wood, crown, near, lambda s: (bough(60, 60, L, "birch", 91, .6, r=4.4, step=7, lobes=.2, depth=.4, **how(s)), 78),
                lambda p, g: post(p, (C - 3, 0, C - 3), (C + 3, 44, C + 3), bark(g, 5, 2.6) if g else birchbark(B, "scar", 5), 12))


def hazel():
    """Coppiced hazel: no trunk, a sheaf of poles from one stool, low and wide."""
    L, B, W, H = "hazelleaf", "hazelwood", 92, 72

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        for i in range(7):
            a = (i - 3) * 13 + jit(i, k, 1, 7)
            limb(pic, m, W / 2 + (i - 3) * 1.7, H - 1, a, 62 - abs(i - 3) * 2, 2.6, 20 + i + 30 * k, bend=(i - 3) * .12, forks=2, split=(.4, .85), angle=24, curl=.7)
        return pic

    def near(p, s):
        ring(p, lambda j: bough(52, 44, L, "hazel", 60 + j, -.4, r=5.5, twig=B, bottom=.3, **how(s)), 5 - s, 24, 6, -4, 60, 3)
        if s < 2:
            ring(p, lambda j: bough(48, 36, L, "hazel", 70 + j, .7, r=5.5, twig=B, **how(s)), 4, 28, 40, 48, 20, 4)
    return tree("tree-05", W, H, wood, lambda k, s, pic: clothed(pic, L, "hazel", 50 + k, dome(W / 2, W - 6, 2, 60, 5 + k, .45, .2, .3), .3, r=5.5, behind=.3, trim=True, **how(s)), near,
                lambda s: (bough(80, 80, L, "hazel", 91, .5, r=6, lobes=.14, depth=.5, **how(s)), 48))


def olive(name="tree-06", L="oliveleaf", seed=5):
    """An old olive: a short twisted bole as thick as a man is wide, and small silver clouds of leaf, apart."""
    B, W, H = "olivebark", 88, 76
    pads = ((-27, 28, 17, 12), (-8, 13, 18, 11), (15, 16, 17, 11), (30, 31, 14, 10), (-2, 34, 15, 9))

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        for a, ln, w, y in ((-42, 38, 5, 50), (-12, 44, 5, 47), (18, 42, 5, 48), (44, 38, 4.4, 51)):
            limb(pic, m, W / 2 + a / 12, y, a + jit(k, a, seed, 16), ln, w, 11 + k * 31 + a + seed, rise=.7, forks=3, angle=34, curl=1.5)
        pic.cut(lambda x, y: y < 54 - .3 * abs(x - W / 2))
        limb(pic, m, W / 2, H - 1, 0, 28, 13, 5, forks=0, thin=.95)
        return pic

    def inside(k):
        def fn(x, y):
            return any(((x - W / 2 - dx * (1 - 2 * k)) / rx) ** 2 + ((y - dy) / ry) ** 2 < .8 + .5 * noise(x, y, 5, seed + k) for dx, dy, rx, ry in pads)
        return fn

    def near(p, s):
        for i, (az, r, y) in enumerate(((65, 26, 34), (150, 24, 42), (235, 27, 32), (320, 23, 40))[:4 - s]):
            d = turned(az)
            c = (C + d[0] * r * .6, C + d[2] * r * .6)
            pic = [bough(36, 26, L, "olive", seed + 60 + 5 * i + j, .2 + .5 * j, r=4.6, lobes=.25, twig=B, **how(s)) for j in range(2)]
            for t in (-48, 48):
                e = turned(az + t)
                lean(p, pic[0], (c[0] + e[0] * 13, y, c[1] + e[2] * 13), az + t, 28)
            lean(p, pic[1], (c[0] + d[0] * 10, y + 17, c[1] + d[2] * 10), az, 74)
        a = bark(p.wood or B, seed, 3.8, 2.6)
        post(p, (C - 7, 0, C - 6), (C + 6, 17, C + 7), a, 12)
        post(p, (C - 6, 0, C - 6), (C + 6, 30, C + 6), a, 48)
    return tree(name, W, H, wood, lambda k, s, pic: clothed(pic, L, "olive", seed + 50 + k, inside(k), .5, r=4.6, depth=1.6, **how(s)), near,
                lambda s: (bough(74, 74, L, "olive", seed + 91, .5, r=4.6, step=7.5, lobes=.35, depth=.4, **how(s)), 50),
                lambda p, g: setattr(p, "wood", g) or (g and [post(p, (C - 7, 0, C - 6), (C + 6, 17, C + 7), bark(g, seed, 3.8, 2.6), 12), post(p, (C - 6, 0, C - 6), (C + 6, 30, C + 6), bark(g, seed, 3.8, 2.6), 48)]))


def maple(name="tree-08", L="mapleleaf", seed=5):
    """Montpellier maple, of dry stony ground: a full egg of a crown on a clean bole, and it turns early."""
    B, W, H = "ashbark", 80, 124

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        for i in range(9):
            y, side = H - 36 - i * 7, 1 if (i + k) % 2 else -1
            limb(pic, m, W / 2, y, side * (44 - i * 2 + jit(i, k, seed, 10)), 42 - abs(i - 2) * 3.4, 2.8 - i * .1, 20 + i + 30 * k + seed, rise=.5, forks=3, angle=30, curl=.6)
        pic.cut(lambda x, y: y < H - 32 - .25 * abs(x - W / 2))
        limb(pic, m, W / 2, H - 1, 0, H - 22, 7, 3, forks=0, thin=.1, least=1)
        return pic

    def near(p, s):
        ring(p, lambda j: bough(46, 50, L, "maple", seed + 60 + j, -.4, r=5.5, twig=B, bottom=.4, **how(s)), 5 - s, 25, 32, 2, 60, seed)
        if s < 2:
            ring(p, lambda j: bough(44, 42, L, "maple", seed + 70 + j, .7, r=5.5, twig=B, **how(s)), 4, 24, 72, 40, 20, seed)
            below(p, bough(54, 54, L, "maple", seed + 90, -2.6, r=6, lobes=.1, **how(s)), 40, 20)
    return tree(name, W, H, wood, lambda k, s, pic: clothed(pic, L, "maple", seed + 50 + k, dome(W / 2, W - 6, 2, 92, seed + k, .62, .16, .4), .3, r=5.5, trim=True, **how(s)), near,
                lambda s: (bough(64, 64, L, "maple", seed + 91, .5, r=6, lobes=.12, depth=.5, **how(s)), 74),
                lambda p, g: post(p, (C - 4, 0, C - 4), (C + 4, 38, C + 4), bark(g or B, seed, 2.8), 12))


def thorn(name="tree-09", L="thornleaf", seed=5):
    """Umbrella thorn: a trunk that forks low, and one flat table of leaf."""
    B, W, H = "thornbark", 124, 92

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        for a, ln, w, y in ((-50, 58, 4.2, 64), (-24, 56, 4.4, 60), (14, 54, 4.4, 62), (45, 58, 4.2, 65)):
            limb(pic, m, W / 2 + a / 14, y, a + jit(k, a, seed, 10), ln, w, 11 + k * 31 + a + seed, rise=.12, forks=4, split=(.45, .85), angle=22, curl=.7)
        pic.cut(lambda x, y: y > 8 and y < 66 - .55 * abs(x - W / 2))
        limb(pic, m, W / 2, H - 1, jit(k, seed, 1, 6), 32, 7, 5, forks=0, thin=.9)
        return pic

    def table(x, y):
        v = abs(x - W / 2) / (W / 2 - 3)
        return v < 1 and 2 + 11 * v ** 2.2 + 3 * noise(x, 0, 9, seed) < y < 17 + 4 * noise(x, 5, 7, seed) + 4 * v

    def near(p, s):
        ring(p, lambda j: bough(68, 19, L, "thorn", seed + 60 + j, .5, r=5, squash=.5, step=5.4, top=.7, bottom=.8, depth=1.8, **how(s)), 6 - 2 * s, 44, H - 27, 38, 60, seed, .05)
        flat(p, bough(86, 86, L, "thorn", seed + 91, .1, r=5.5, squash=.6, step=8.4, lobes=.12, depth=.5, top=.42, bottom=.42, **how(s)), H - 13, 20)
        if s < 2:
            below(p, bough(104, 104, L, "thorn", seed + 92, -2.4, r=5.5, squash=.6, step=9, lobes=.12, depth=.3, top=.42, bottom=.42, **how(s)), H - 22, 20)
    return tree(name, W, H, wood, lambda k, s, pic: clothed(pic, L, "thorn", seed + 50 + k, table, .5, r=5, squash=.5, step=5.4, depth=1.8, **how(s)), near,
                lambda s: (bough(104, 104, L, "thorn", seed + 91, .9, r=5.5, squash=.6, step=8.4, lobes=.12, depth=.5, top=.42, bottom=.42, **how(s)), H - 14),
                lambda p, g: post(p, (C - 4, 0, C - 4), (C + 4, 29, C + 4), bark(g or B, seed, 2.8), 12))


# ---- the dead ---------------------------------------------------------------------------
def standing(name, w, h, wood, near=None, footprint=(2, 2), stages=None):
    """A dead tree: two crossed sheets, and whatever stands `near` them. Dirty air can do nothing more to it."""
    m = Model(name, footprint, None, overhang=True, res=32, contact=0)
    c = (16 * footprint[0], 16 * footprint[1])
    p = m.part("sheets")
    for k in range(2):
        card(p, wood(k), 25 + 90 * k, None, 0, c)
    if near:
        p = m.part("near")
        p.lod = "near"
        near(p, c)
    return m


def splinters(pic, m, x0, x1, y, high, seed):
    """Where a trunk broke: long shards, the heartwood dark between them."""
    for x in range(round(x0), round(x1)):
        t = high * h01(x // 2, seed, 1) * (.5 + .5 * noise(x, 0, 5, seed)) + jit(x, 0, seed, 3)
        for d in range(round(max(1, t))):
            pic.set(x, y - d, m, 1.2 - 2.6 * (x % 3 == 1) + jit(x, d, seed, .9))
    return pic


def snag():
    """An oak long dead: a hollow grey bole snapped off over a man's head, with two stubs of limbs."""
    B, W, H = "greywood", 76, 84

    def wood(k):
        pic = Pic(W, H)
        for a, ln, w, y in (((-58, 30, 5, 40), (40, 13, 4, 50)), ((52, 26, 4.6, 34), (-36, 17, 3.4, 46)))[k]:
            limb(pic, B, W / 2 + (6 if a > 0 else -6), y, a, ln, w, 31 + k * 7 + int(a), rise=.4, forks=2, angle=48, curl=2, thin=.5)
        splinters(pic, B, W / 2 - 9, W / 2 + 9, H - 50, 22, 5 + k * 3)
        limb(pic, B, W / 2, H - 1, 0, 50, 17, 7, forks=0, thin=1)
        for side in (-1, 1):                        # roots
            for d in range(16):
                for e in range(round(11 * (1 - d / 16) ** 1.7) + 1):
                    pic.set(W / 2 + side * (7 + d) - (side < 0), H - 1 - e, B, .6 - .22 * d + jit(d, e, 3, 1.4) - (.9 if side > 0 else 0))
        return pic

    def near(p, c):
        a, b = c[0] - 9, c[0] + 9
        post(p, (a, 0, a), (b, 51, b), bark(B, 9, 4.2, 2.8, moss="lichenbark", foot=22), 12, c=(c[0], 0, c[1]))
        post(p, (a + 1, 47, a + 1), (b - 1, 48, b - 1), None, 12, only=("up",), c=(c[0], 0, c[1]), up=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("charwood", 2))))
    return standing("dead-grey-trunk", W, H, wood, near)


def deadwood_desert():
    """A camel thorn dried where it stood: bleached, bent by the wind, its arms thrown wide."""
    B, W, H = "bleached", 112, 92

    def wood(k):
        pic, x, y = Pic(W, H), W / 2, H - 1
        lean_ = (14, -8)[k]
        ends = []
        limb(pic, B, x, y, lean_, 34, 7.5, 5 + k, bend=-.25 if k == 0 else .3, forks=0, thin=.75, curl=1, tips=ends)
        x, y = ends[-1]
        for a, ln, w in (((-56, 48, 4.6), (22, 46, 4.8), (64, 36, 3.6)), ((-38, 44, 4.4), (48, 44, 4.4), (2, 34, 3.4)))[k]:
            limb(pic, B, x, y + 2, a, ln, w, 17 + k * 9 + int(a), rise=.25, forks=3, angle=40, curl=2.6, thin=.55)
        for side in (-1, 1):
            limb(pic, B, W / 2 + side * 2, H - 7, side * 98, 13, 3, 3 + side + k, bend=side * 1.2, forks=0, thin=.4)
        return pic
    return standing("dead-tree-desert", W, H, wood, lambda p, c: post(p, (c[0] - 3, 0, c[1] - 3), (c[0] + 4, 16, c[1] + 4), bark(B, 9, 2.6, 2.2), 12, c=(c[0], 0, c[1])))


def pole():
    """A spruce that died young: a brown pole, its twigs snapped short, a few brown needles left."""
    B, W, H = "firbark", 44, 86
    tiers = [(9 + i * 7.6, 3 + 17 * ((i + .5) / 9) ** .8) for i in range(9)]

    def wood(k):
        pic = Pic(W, H)
        limb(pic, B, W / 2, H - 1, 2.5 - 5 * k, H - 5, 4, 3, forks=0, thin=.2, least=1)
        front = whorls(Pic(W, H), "firbrown", B, 15 + k, tiers, full=.22, hang=6)
        return whorls(front.under(pic), B, B, 5 + k, tiers, only=True)
    return standing("dry-tree", W, H, wood, lambda p, c: post(p, (c[0] - 2, 0, c[1] - 2), (c[0] + 2, 26, c[1] + 2), bark(B, 9, 2.2, 2), 12, c=(c[0], 0, c[1])), (1, 1))


def beard(pic, seed, share=.5, long=16, m="beard"):
    """Old man's beard: grey-green lichen hung from every limb, thinning to threads."""
    for x in range(pic.w):
        if noise(x, 0, 4, seed) > share + .12:
            continue
        lowest = [y for y in range(pic.h - 14) if pic.get(x, y) and not pic.get(x, y + 1)]
        for y in lowest:
            if h01(x // 3, y // 9, seed + 1) < share:
                n = long * (.3 + .9 * h01(x // 4, y // 9, seed + 2)) * (.6 + .5 * h01(x, 1, seed))
                for d in range(round(n)):
                    if h01(x, d + y, seed + 3) > .15 + .35 * d / n:
                        pic.set(x, y + 1 + d, m, 1.1 - 2.2 * d / n + 1.2 * (x % 2) - .6 + jit(x, d, seed, .8))
    return pic


def bearded():
    """Dying, not dead: an old crown with its last dry leaves, and lichen in curtains under every limb."""
    B, W, H = "oakbark", 104, 104

    def wood(k):
        pic = Pic(W, H)
        for a, ln, w, y in ((-52, 56, 4.4, 68), (-14, 62, 5, 64), (30, 60, 5, 66), (62, 48, 3.8, 70)):
            limb(pic, B, W / 2 + a / 16, y, a + jit(k, a, 3, 16), ln, w, 41 + k * 31 + a, rise=.3, forks=3, angle=36, curl=1.6)
        near = {(x + a, y + b) for y, row in enumerate(pic.px) for x, c in enumerate(row) if c for a in (-2, 0, 2) for b in (-2, 0, 2)}
        front = Pic(W, H)
        spots = [s for i, s in enumerate(scatter(lambda x, y: (int(x), int(y)) in near and y < 44, W, H, 6, 9 + k)) if h01(i, k, 2) < .34]
        leaves(front, "olivebrown", "oak", 9 + k, [(x, y, -.2) for x, y in spots], 4, .8, 9)
        pic = beard(front.under(pic), 7 + k, .62, 24)
        limb(pic, B, W / 2, H - 1, 0, 40, 8, 5, forks=0, thin=.9)
        return pic
    return standing("dry-hairy-tree", W, H, wood, lambda p, c: post(p, (c[0] - 5, 0, c[1] - 5), (c[0] + 5, 38, c[1] + 5), bark(B, 9, 3.2, 2.4, moss="beard", foot=40), 12, c=(c[0], 0, c[1])))


def fallen():
    """Blown over: the root plate on its edge, the bole on the ground, limbs still in the air with lichen on them."""
    B, W, H = "hazelwood", 100, 56
    m = Model("dead-dry-hairy-tree", (2, 2), None, overhang=True, res=32, contact=0)
    p, c = m.part("sheets"), (32, 32)
    pic = Pic(W, H)                                 # from the side: the plate at the left, the crown at the right
    for a, ln, w, x in ((24, 40, 3.6, 62), (58, 36, 3.2, 70), (-12, 30, 2.8, 52), (70, 20, 2.6, 76)):
        limb(pic, B, x, H - 12, a, ln, w, 11 + int(a), rise=.1, forks=3, angle=38, curl=2)
    beard(pic, 7, .6, 18)
    limb(pic, B, 16, H - 10, 90, 62, 13, 5, forks=0, thin=.6)
    for i in range(11):
        limb(pic, B, 14, H - 14, -100 + i * 19 + jit(i, 1, 1, 9), 13 + 9 * h01(i, 1, 2), 3, 60 + i, forks=1, angle=40, curl=3, thin=.4, dark=-.5)
    card(p, pic, 200, None, 0, c)
    end = Pic(48, 40)                               # the plate from its end: roots like a hand, earth between
    for i in range(13):
        limb(end, B, 24, 25, -95 + i * 16 + jit(i, 2, 1, 9), 14 + 9 * h01(i, 2, 2), 3.2, 80 + i, forks=1, angle=36, curl=3, thin=.4)
    for y in range(40):
        for x in range(48):
            if not end.get(x, y) and math.hypot(x - 24, (y - 26) * 1.1) < 13 + 4 * noise(x, y, 5, 4):
                end.set(x, y, "humus", -.5 + 2 * noise(x, y, 3, 6))
    d = turned(110)                                 # the way the bole lies
    card(p, end, 290, None, 0, (c[0] - d[0] * 33, c[1] - d[2] * 33))
    q = m.part("near")
    q.lod = "near"
    pic = beard(limbs_from(B, 62, 46), 9, .55, 16)
    card(q, pic, 290, None, 6, (c[0] + d[0] * 20, c[1] + d[2] * 20))
    post(q, (4, 1, 27), (54, 13, 38), bark_along(B, 5), -20, only=("north", "south", "up"), c=(32, 0, 32))
    return m


def limbs_from(m, w, h):
    pic = Pic(w, h)
    for a, ln, t in ((-48, 34, 3), (10, 40, 3.4), (54, 32, 2.8)):
        limb(pic, m, w / 2, h - 2, a, ln, t, 71 + int(a), rise=.2, forks=3, angle=36, curl=2)
    return pic


def bark_along(m, seed):
    """Bark of a trunk that lies down: the grain runs across the face."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = 1.3 - 2.6 * y / f.h if f.h < f.w and f.h != 11 else .8 - .3 * abs(y - f.h / 2) / f.h
                if (y + 3 * (noise(x, y, 9, seed) - .5)) % 3.4 < 1 and h01(int(y / 3.4), x // 6, seed) > .25:
                    k -= 2
                mat = "beard" if noise(x, y, 6, seed + 4) > .7 else m
                f.set(x, y, tone(mat, k + jit(x // 2, y, seed, .9)))
    return Paint(fn)


def lichen_tree(name="ashland-lichen-tree", burning=False):
    """Killed by a lava flow and still standing: charcoal, frosted with the pale lichen that comes first to new rock."""
    B, L, W, H = "charwood", "lavalichen", 84, 100

    def wood(k):
        pic = Pic(W, H)
        for a, ln, w, y in (((-40, 44, 4, 56), (6, 50, 4.6, 54), (46, 36, 3.4, 64)), ((36, 46, 4, 54), (-14, 44, 4.2, 52), (-54, 32, 3.2, 68)))[k]:
            limb(pic, B, W / 2, y, a, ln, w, 23 + k * 11 + int(a), rise=.2, forks=3, angle=46, curl=1.1, thin=.55)
        limb(pic, B, W / 2, H - 1, 0, 48, 8, 5, forks=0, thin=.75)
        crust = [(x, y) for y in range(1, H - 6) for x in range(W) if pic.get(x, y) and not pic.get(x, y - 1)]
        for x, y in crust:                          # it sits on the upper side of every limb
            if noise(x, y, 6, 7 + k) > .42:
                for d in range(-1 - (h01(x, y, 1) > .4), 1 + (h01(x // 2, y, 2) > .5)):
                    pic.set(x, y + d, L, .9 - .9 * d + jit(x, y + d, 5, 1.6))
        if burning:
            for y in range(H):
                for x in range(W):
                    if pic.get(x, y) and pic.get(x, y)[0] == B and noise(x, y, 5, 31 + k) > .66 and h01(x, y, 32) > .3:
                        pic.px[y][x] = "fire", 1 + (noise(x, y, 3, 33) > .5) + (h01(x, y, 34) > .85), 1
        return pic

    def near(p, c):
        def char(f):
            bark(B, 9, 3.4, 1.6, moss=L, foot=30)(f)
            if burning:
                for y in range(f.h):
                    for x in range(f.w):
                        if noise(x * 1.8, y, 6, 21) > .68 and f.px[y][x][0] == B:
                            f.px[y][x] = "fire", 1 + (h01(x, y, 5) > .5) + (h01(x, y, 6) > .85), 1
        post(p, (c[0] - 4, 0, c[1] - 4), (c[0] + 4, 40, c[1] + 4), Paint(char), 12, c=(c[0], 0, c[1]))
    return standing(name, W, H, wood, near, (1, 1))


MODELS = {"tree-01": oak, "tree-02": larch, "tree-02-red": lambda: larch("tree-02-red", "larchgold", 27), "tree-03": poplar, "tree-04": birch, "tree-05": hazel,
          "tree-06": olive, "tree-06-brown": lambda: olive("tree-06-brown", "olivebrown", 31), "tree-07": spruce,
          "tree-08": maple, "tree-08-brown": lambda: maple("tree-08-brown", "maplebrown", 23), "tree-08-red": lambda: maple("tree-08-red", "maplered", 41),
          "tree-09": thorn, "tree-09-brown": lambda: thorn("tree-09-brown", "thornbrown", 23), "tree-09-red": lambda: thorn("tree-09-red", "thornred", 41),
          "dead-grey-trunk": snag, "dead-tree-desert": deadwood_desert, "dry-tree": pole, "dry-hairy-tree": bearded, "dead-dry-hairy-tree": fallen,
          "ashland-lichen-tree": lichen_tree, "ashland-lichen-tree-flaming": lambda: lichen_tree("ashland-lichen-tree-flaming", True)}
