"""What does not walk: worms in four sizes, and the two nests.

A worm is a lamprey stood on end: it rises out of its burrow like a snake about to strike and turns a round mouth full of
horn at you. The nests are the wild form of the thing in the captive nest: the same pitted flesh, the same chimneys, with
nobody's columns round it. That of the biters is a mound held between tusks; that of the spitters a cluster of open jars."""
import math
from body import around, blade, cast, facet, grain, hull, limb, lit, minus, plus, ring, speck, unit
from growth import tone
from kit.model import Model, anim
from machines.biology import cells
from palette import PALETTE

UP, DOWN, EAST = (0, 1, 0), (0, -1, 0), (1, 0, 0)
FLOOR = [(DOWN, 0)]                                  # what stands in the ground ends there: open sides would run on for ever


# ---- worms -----------------------------------------------------------------------------
def earth(c, s=0, hole=0.0):
    """Loose soil, thrown up in clods; `hole` is the radius of the burrow in it."""
    def skin(p, n, e):
        r = math.hypot(p[0] - c[0], p[2] - c[1])
        if r < hole:
            return tone("loam", -3.4 + (1.6 if r > hole - 1.6 else 0))
        t = 1.1 * lit(n) - .7 + 2.6 * (grain(p, 5, s) - .5) + 1.2 * (speck(tuple(v / 2 for v in p), s) - .5) - (1.6 if grain(p, 3, s + 7) < .34 else 0)
        return tone("loam", t - (1.0 if p[1] < 1.5 else 0) + (.7 if hole and r < hole + 2.5 else 0))
    return skin


def slick(p0, p1, belly, k=0.0, rings=0.0, pores=(), s=3):
    """Wet skin: mottled on the back, pale in front, with creases round it. `pores` are the seven holes behind its mouth."""
    d = unit(minus(p1, p0))
    gap = .3 * math.dist(*pores[:2]) if pores else 0

    def skin(p, n, e):
        a = sum(u * v for u, v in zip(minus(p, p0), d))
        f = sum(u * v for u, v in zip(n, belly))
        t = k + .55 * lit(n) + 1.4 * (grain(p, 7, s) - .5) + .5 * (speck(p, s) - .5)
        if rings:
            q = a / rings % 1
            t += .35 if q > .8 else -.9 if q < 1.1 / rings * (.7 + .8 * grain(p, 5, s + 4)) else 0
        for y, z in pores:
            if abs(n[0]) > .6 and math.hypot(p[1] - y, p[2] - z) < gap:
                return tone("slime", -3.4)
        if f > .8:
            return tone("belly", t - .5 - (.8 if e < .7 else 0))
        if grain(p, 5, s + 9) > .56:
            t -= 1.5
        return tone("slime", t + (.5 if e < .7 else 0))
    return skin


def maw(c, d, r, teeth):
    """The inside of a round mouth: rings of horn, closer and darker toward the throat."""
    def skin(p, n, e):
        q = minus(p, c)
        a = sum(u * v for u, v in zip(q, d))
        h = math.sqrt(max(0, sum(v * v for v in q) - a * a))
        w = math.atan2(q[0], q[1] + .01)
        u = (h / r - .3) / .7
        if u > .93:
            return tone("slime", -.3 - .5 * (speck(p, 2) > .6))
        row = u / .93 * teeth
        k, f = int(row), row % 1                            # a tooth is broad outside and comes to a point inward
        n = round((9 + 3 * r / 8) * (.45 + .55 * (k + 1) / teeth))
        a = (w / math.tau * n + .5 * (k % 2)) % 1
        if u > 0 and f > .1 and abs(a - .5) < .46 * f:
            return tone("horn", .4 + 1.2 * (k + 1) / teeth - .9 * (f > .85))
        return tone("gum", -1.6 - 1.6 * (1 - u) + .6 * (speck(p, 4) - .5))
    return skin


def fin(m="slime", k=0.0, gap=2.6):
    """A fin on rays."""
    def skin(p, at, g, side):
        ray = (p[1] * .7 - p[2] * .5) / gap % 1
        return tone(m, k + (.9 if ray < .35 else -.7) + (.6 if g < 1 else 0) + .8 * (speck(p, 5) - .5))
    return skin


def worm(name, fp, *, mound, height, line, mouth, sides=8, rings=6.0, fins=(), hood=None, barbs=0, crown=(), size=1.0, teeth=3):
    """`line` is its neck, from the ground up: (y, z behind the middle, radius) at each joint. `mouth` is the radius of its rim and
    how far it stands out ahead."""
    m = Model(name, fp, overhang=True, res=32)
    cx, cz = fp[0] * 16, fp[1] * 16
    R, H = mound
    b = m.part("mound")
    hole = line[0][2] + 1.5
    lip = [(n, d) for n, d in around((cx, 0, cz), (R, H, R), ring(8, 62, .5) + ring(8, 80, .1), 2.0)]
    hull(b, lip + [(UP, H * .93)] + FLOOR, earth((cx, cz), 1, hole), lambda n: n[1] > .1)
    clods = m.part("clods")
    clods.lod = "near"
    for i in range(5):                                      # clods round about
        a, q = math.tau * (i * .39 + .1), R * (.86 + .1 * (i % 3))
        c, r = (cx + q * math.sin(a), 1, cz + q * math.cos(a)), 2.4 * size + 1.1 * (i % 2)
        hull(clods, around(c, (r * 1.2, r, r), [unit((.2, 1, .1))] + ring(4, 12, .3 + i * .21)) + FLOOR, earth((cx, cz), 5 + i), lambda n: n[1] > .1)
    turn = m.part("turn", anim=anim("swing", (cx, 0, cz), (0, -1, 0), "aim", scale=360))
    pts = [((cx, y, cz + z), r) for y, z, r in line]
    names, spread, up, turned = [], [], turn.name, 0 if sides == 6 else .5
    for i, ((p, r), (q, r1)) in enumerate(zip(pts, pts[1:])):
        d = unit(minus(q, p))
        belly = (0, d[2], -d[1]) if d[1] > 0 else (0, d[2], -d[1])
        if i == 0:                                          # it comes up out of the ground, and goes back down there
            a = anim("slide", (0, 0, 0), (0, 1, 0), "rise", scale=height, offset=-height)
        else:                                               # it draws its neck in and lifts its mouth to spit
            a = anim("swing", [round(v, 2) for v in p], (-1, 0, 0), "attack", scale=(18, 28, 20, 14)[i - 1], wave="tri")
        part = m.part("neck%d" % i, parent=up, anim=a)
        up = part.name
        names.append(part)
        lo = plus(p, d, -r * .35) if i else (p[0], -2, p[2])
        pores = [(p[1] + (q[1] - p[1]) * t - .1 * r * d[2], p[2] + (q[2] - p[2]) * t) for t in (.12, .26, .4, .54, .68, .82, .96)] if i == len(pts) - 3 else ()
        limb(part, lo, plus(q, d, r1 * .12), r, r1, slick(p, q, belly, rings=rings, pores=pores, s=3 + i), n=sides, turn=turned, across=EAST)
        for j, tall in fins:
            if i == j:                                      # a fin along its back
                back = tuple(-v for v in belly)
                a0, a1 = plus(p, back, r * .7), plus(q, back, r1 * .7)
                blade(part, [a0, plus(plus(a0, minus(a1, a0), .5), back, tall * .5), a1], (tall * .45, tall * .62, tall * .4), fin("slime", .2), back)
        if hood and i == hood[0]:                           # the skin of its neck spread like a cobra's, on ribs
            for s in (1, -1):
                c0, c1 = plus(p, (s * r * .7, 0, 0)), plus(q, (s * r1 * .7, 0, 0))
                edge = [plus(plus(c0, minus(c1, c0), a), (s * w * hood[1], 0, 0)) for a, w in ((-.3, 0), (-.02, .62), (.3, .95), (.62, 1), (.92, .72), (1.15, 0))]
                facet(part, edge, _hood(c0, c1, belly), belly, both=True)
                spread.append((edge, _hood(c0, c1, belly), belly))
    # the head: a funnel of lip round a throat
    (q, r), (rim, out) = pts[-1], mouth
    d = unit((0, -.3, -1))
    head = m.part("head", parent=up, anim=anim("swing", [round(v, 2) for v in q], (1, 0, 0), "attack", scale=56, wave="tri"))
    c = plus(q, d, out)
    limb(head, plus(q, d, -r * .8), plus(q, d, out * .45), r * 1.08, r * 1.2, slick(q, c, DOWN, .2, s=8), n=sides, turn=turned, across=EAST)
    limb(head, plus(q, d, out * .42), c, r * 1.2, rim, slick(q, c, DOWN, .3, s=9), n=sides, turn=turned, across=EAST)
    inner = maw(c, d, rim, teeth)
    deep = plus(c, d, -rim * .45)                             # a shallow dish of teeth, a dark throat in the middle
    limb(head, deep, c, rim * .3, rim * .985, None, n=sides, turn=turned, across=EAST, inside=inner)
    facet(head, [plus(deep, (math.sin(a) * rim * .33, math.cos(a) * rim * .33, 0)) for a in (math.tau * (i + .5) / 6 for i in range(6))], lambda p, n, e: tone("gum", -4), d)
    for i in range(barbs):                                  # feelers round its lip, or horns
        a = math.tau * (i + .5) / barbs
        o = (math.sin(a), math.cos(a), 0)
        root = plus(c, o, rim * .92)
        L = crown[0] if crown else rim * .8
        tip = plus(plus(root, o, L * (.45 if crown else .8)), d, L * (.9 if crown else .5))
        if crown:
            limb(head, root, tip, crown[1], .4, _thorn(root, tip), n=3)
        else:
            blade(head, [root, plus(plus(root, o, L * .5), d, L * .1), tip], (1.0 * size, .8 * size, .4), lambda p, at, g, side: tone("slime", .8 - at * .6), d)
    m.attach["muzzle"] = {"part": "head", "pos": [round(v, 2) for v in c]}
    # far off it is one piece that still turns and sinks
    stem = [pts[0][0], pts[len(pts) // 2][0], pts[-1][0]]
    f = m.part("far", parent="neck0")
    f.lod = "far"
    for p in names + [head]:
        p.lod = "near"
    names[0].lod = None
    boxes, names[0].boxes = names[0].boxes, []
    near = m.part("neck", parent="neck0")
    near.lod, near.boxes = "near", boxes
    rs = [pts[0][1], pts[len(pts) // 2][1], pts[-1][1]]
    for i in (0, 1):
        dd = unit(minus(stem[i + 1], stem[i]))
        limb(f, (stem[i][0], -2, stem[i][2]) if i == 0 else plus(stem[i], dd, -rs[i] * .3), stem[i + 1], rs[i], rs[i + 1], slick(stem[i], stem[i + 1], (0, dd[2], -dd[1]), rings=rings), n=5, across=EAST)
    limb(f, plus(q, d, -r * .8), c, r, rim, slick(q, c, DOWN, .2, s=8), n=6, across=EAST)
    facet(f, [plus(c, (math.sin(a) * rim * 1.12, math.cos(a) * rim * 1.12, 0)) for a in (math.tau * (i + .5) / 6 for i in range(6))], inner, d)
    for edge, skin, belly in spread:                        # by its hood it is known from far away
        facet(f, [edge[i] for i in (0, 2, 3, 5)], skin, belly, both=True)
    trim = [p for p in m.parts if p.lod == "near" and p.name not in ("neck", "clods")]
    if fins or crown:
        cast(f, trim, PALETTE, "side", cx)
    return m


def _hood(a, b, belly):
    L = math.dist(a, b)

    def skin(p, n, e):
        t = math.dist(p, a) / L * 6
        rib = abs(t % 1 - .5) < .14
        front = sum(u * v for u, v in zip(n, belly)) > 0
        return tone("belly" if front else "slime", (-1.7 if front else -.3) + (.9 if rib else -.4) + (.8 if e < 1.2 else 0) + 1.0 * (grain(p, 5, 6) - .5))
    return skin


def _thorn(p, q, k=.4, m="horn"):
    L = math.dist(p, q)
    return lambda x, n, e: tone(m, k + 1.1 + .6 * lit(n) - 2.8 * math.dist(x, p) / L + .7 * (speck(x, 3) - .5))


def small_worm():
    return worm("small-worm-turret", (2, 2), mound=(23, 6), height=50, line=[(0, 3, 7.4), (15, 7, 7), (28, 5, 6.6), (37, -3, 6.4)], mouth=(8.2, 11), sides=6, rings=5, teeth=2)


def medium_worm():
    return worm("medium-worm-turret", (3, 2), mound=(33, 9), height=76, line=[(0, 5, 11.4), (24, 11, 10.8), (45, 8, 10), (58, -5, 9.6)], mouth=(12.4, 16), rings=7, fins=((0, 9), (1, 10), (2, 7)), size=1.4)


def big_worm():
    return worm("big-worm-turret", (3, 3), mound=(46, 13), height=116, line=[(0, 8, 16.5), (35, 18, 15.5), (66, 15, 14.5), (86, -5, 13.5)], mouth=(17.6, 23), rings=10, fins=((0, 11), (2, 9)), hood=(1, 29), size=1.9, teeth=3)


def behemoth_worm():
    return worm("behemoth-worm-turret", (3, 3), mound=(50, 17), height=160, line=[(0, 8, 22), (46, 25, 21), (88, 24, 19.5), (117, 0, 18)], mouth=(23.5, 31), rings=13, fins=((0, 18), (1, 20), (2, 15)), hood=(1, 40), barbs=8, crown=(22, 4.2), size=2.4, teeth=4)


# ---- nests -----------------------------------------------------------------------------
C = (80, 80)


def flesh(c, r, seed, k=0.0, w=10, h=9, lit_=.12, bone="nestbone", hide="hide", low=0.0):
    """The pitted skin of the captive nest, drawn round an upright axis at c: pale ribs, dark pits, a little amber deep in some."""
    wrap = max(5, round(math.tau * r / w))

    def skin(p, n, e):
        a = math.atan2(p[0] - c[0], p[2] - c[1]) / math.tau * wrap * w
        flat = max(0, n[1] - .75) * 4                       # toward the top it is seen from above: go by distance instead
        y = -p[1] - flat * math.hypot(p[0] - c[0], p[2] - c[1])
        wob = 2.5 * (grain(p, 5, seed + 2) - .5)
        (q, dy, i, j), wall = cells(a + wob, y + wob, w, h * 1.4, wrap, seed)
        t = k + 1.1 * lit(n) - .5 + 1.2 * (grain(p, 15, seed) - .5) - low * max(0, 1 - p[1] / 26)
        if wall < 1.5:
            return nine(bone, t + (.3 if dy > 0 else -.8))
        if q < 1.9 and speck((i, j, 1), seed + 3) < lit_:
            return ("ichor", 4 if q < 1.1 else 2, 1)
        return nine(hide, t + max(-1.9, min(1.1, -.5 - .34 * dy)) + (.5 if wall < 2.6 and dy < 0 else 0))
    return skin


def nine(m, t):
    """A texel of any ramp, `t` steps from its middle."""
    n = PALETTE.tones(m)
    mid = 3 if n == 7 else (n - 1) / 2
    return m, max(0, min(n - 1, math.floor(mid + t + .5)))


def outward(c, a, least=-.2):
    """Facets that do not look back into the nest."""
    return lambda n: n[0] * math.sin(a) + n[2] * math.cos(a) > least - max(0, n[1]) and n[1] > -.7


def chimney(b, p, q, r0, r1, lip=1.25, n=6, k=0.0, deep=None, m="hide", bone="nestbone", full=0.0):
    """A pipe of flesh with a pale lip, open at the top. `full` is how far up the acid stands in it."""
    d = unit(minus(q, p))
    L = math.dist(p, q)

    def skin(x, nn, e):
        a = sum(u * v for u, v in zip(minus(x, p), d)) / L
        t = k + .8 * lit(nn) - .4 - .8 * (1 - a) + 1.3 * (grain(x, 4, 12) - .5)
        return nine(bone, t + .9) if a > .86 or grain((x[0], x[1] * .3, x[2]), 3, 9) > .62 else nine(m, t)
    limb(b, p, plus(p, minus(q, p), .72), r0, r1, skin, n=n)
    limb(b, plus(p, minus(q, p), .72), q, r1, r1 * lip, skin, n=n)
    if deep:
        limb(b, plus(q, d, -deep), q, r1 * .72, r1 * lip * .97, None, n=n, inside=lambda x, nn, e: nine(bone if math.dist(x, q) < r1 * lip * 1.1 and e < 1.3 else m, -1.6 if x[1] < q[1] - 2 else -.4))
    s = unit((d[1], -d[0], 0)) if abs(d[1]) > .3 else (1, 0, 0)
    t = (d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0])
    o, w = plus(q, d, -(deep or .5)), r1 * (.76 if deep else lip)
    pool = (lambda x, nn, e: ("ichor", 1 + (e > 1.5) + (grain(x, 4, 3) > .5), 1)) if full else (lambda x, nn, e: nine("hide", -2.6 + (.8 if e < 1.2 else 0)))
    facet(b, [plus(plus(o, s, w * math.sin(a)), t, w * math.cos(a)) for a in (math.tau * i / n for i in range(n))], pool, d)


def skirt(b, r, h, s):
    planes = [(n, r * math.cos(math.radians(24)) + n[0] * C[0] + n[2] * C[1]) for n in ring(10, 66, .3)]
    hull(b, [(n, r * math.sin(math.acos(max(-1, min(1, n[1])))) + n[0] * C[0] + n[2] * C[1]) for n, _ in planes] + [(UP, h), (DOWN, 0)], earth(C, s), lambda n: n[1] > .1)


def burrow(b, a, r, w, h):
    """A way in: a dark arch at the foot, on a heap of what was dug out."""
    o, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    c = (C[0] + o[0] * r, 0, C[1] + o[2] * r)
    pts = [plus(plus(c, t, w * x), UP, h * y) for x, y in ((-1, 0), (-.95, .5), (-.6, .88), (0, 1), (.6, .88), (.95, .5), (1, 0))]
    tilt = unit(plus(o, UP, .35))
    pts = [plus(p, o, -p[1] * .35) for p in pts]
    facet(b, pts, lambda p, n, e: nine("nestbone", .4 - .5 * (speck(p, 2) > .5)) if e < 2.2 and p[1] > 1.5 else nine("hide", -3.2 + (1.2 if e < 4 else 0)), tilt)


def lobes(m, spots, seeds, flesh_, dirs, breath=3):
    """Bulges round the trunk. They fill and fall back in two turns; each turn is one part."""
    for k in (0, 1):
        p = m.part("lungs%d" % k, anim=anim("slide", (0, 0, 0), UP, "work", scale=breath if k else -breath, rate=.35, wave="tri"))
        p.lod = "near"
        for i, (deg, r, y, s, tall) in enumerate(spots):
            if i % 2 == k:
                a = math.radians(deg)
                c = C[0] + r * math.sin(a), y, C[1] + r * math.cos(a)
                hull(p, around(c, (s, s * tall, s), dirs, 2.1) + FLOOR, flesh_((c[0], c[2]), s, seeds + 7 * i), outward(C, a))


def biter_nest():
    m = Model("biter-spawner", (5, 5), overhang=True, res=32)
    b = m.part("nest")
    skirt(b, 79, 9, 3)
    t = m.part("trunk")
    t.lod = "near"
    dirs = [UP] + ring(8, 58) + ring(8, 22) + ring(8, -12)
    hull(t, around((80, 44, 82), (44, 56, 42), dirs, 2.2) + FLOOR, flesh((80, 82), 44, 21, -.1), lambda n: n[1] > -.5)
    lobes(m, [(20, 40, 30, 27, .95), (68, 42, 38, 23, 1.05), (118, 38, 28, 28, .8), (165, 41, 36, 24, 1.0), (212, 38, 30, 27, .85), (258, 42, 40, 22, 1.1), (305, 39, 29, 26, .9)], 40,
          lambda c, r, s: flesh(c, r, s, .1, low=1.6), [UP] + ring(8, 45) + ring(8, 4))
    k = m.part("crown", anim=anim("slide", (0, 0, 0), UP, "work", scale=4, rate=.35, wave="tri"))
    k.lod = "near"
    far = m.part("far")
    far.lod = "far"
    hull(k, around((78, 100, 78), (30, 22, 29), [UP] + ring(8, 48) + ring(8, 8) + ring(8, -40), 2.1), flesh((78, 78), 30, 33, .3), lambda n: n[1] > -.8)
    for p, q, r0, r1, deep in (((77, 112, 76), (73, 154, 71), 14, 8.5, 12), ((95, 106, 88), (106, 131, 97), 8, 5, 0), ((64, 106, 94), (54, 128, 106), 8, 5, 0), ((60, 108, 66), (47, 134, 55), 8, 5.5, 0), ((97, 106, 66), (110, 126, 54), 7, 4.6, 0)):
        chimney(k, p, q, r0, r1, deep=deep or None, n=7 if deep else 5)
    # tusks: horn that it grows out of the ground round itself, the wall that a biter comes from
    wall = m.part("wall")
    wall.lod = "near"
    for i, (deg, h, lean) in enumerate(((44, 74, 0), (93, 60, 4), (140, 80, -3), (188, 58, 3), (236, 76, 0), (283, 62, -4), (333, 70, 3))):
        a = math.radians(deg)
        at = lambda r, y, w=0: (C[0] + r * math.sin(a + w), y, C[1] + r * math.cos(a + w))      # noqa: E731
        p, q, s = at(74, -3), at(80, h * .52, lean / 100), at(58, h * 1.12, lean / 50)
        limb(wall, p, q, 8.5, 6.2, tusk(p, s), n=4, flat=1.2)
        limb(wall, plus(q, minus(q, p), .02), s, 6.4, .5, tusk(p, s), n=4, flat=1.2)
        limb(far, p, q, 8.5, 6.2, tusk(p, s), n=3)
        limb(far, q, s, 6.2, .5, tusk(p, s), n=3)
    for deg in (0, 115, 262):
        burrow(wall, math.radians(deg), 66, 15, 19)
    hull(far, around((78, 100, 78), (30, 22, 29), ring(6, 40) + ring(6, -20), 2.1) + [(UP, 118), (DOWN, -84)], flesh((78, 78), 30, 33, .3), lambda n: n[1] > -.8)
    limb(far, (77, 110, 76), (73, 154, 71), 14, 9.5, lambda p, n, e: nine("nestbone" if p[1] > 146 else "hide", .8 * lit(n) - .6), n=5, end=True)
    hull(far, around((80, 40, 81), (60, 58, 59), [UP] + ring(8, 45) + ring(8, 0), 2.1) + FLOOR, flesh((80, 81), 60, 21, 0, low=1.2), lambda n: n[1] > -.5)
    return m


def tusk(p, q):
    L = math.dist(p, q)

    def skin(x, n, e):
        a = math.dist(x, p) / L
        return tone("horn", 1.5 + .6 * lit(n) - 2.6 * a + (.6 if e < 1 else 0) + 1.3 * (grain((x[0], x[1] * .35, x[2]), 4, 5) - .5) - (1.4 if a < .16 else 0))
    return skin


def clay(c, r, y0, seed, k=0.0, runs=0.0, top=60):
    """Mud laid in courses round a jar, a mouthful at a time, as a potter wasp does it; under the lip the runs of what is in it."""
    def skin(p, n, e):
        a = math.atan2(p[0] - c[0], p[2] - c[1])
        way = math.hypot(p[0] - c[0], p[2] - c[1])
        y = (p[1] - .55 * max(0, n[1]) * way - y0) / 5.2 + 1.9 * (grain((r * math.cos(a), p[1] * .3, r * math.sin(a)), 9, seed) - .5)
        row, rest = math.floor(y), y % 1
        t = k + 1.0 * lit(n) + 1.2 * (grain(p, 13, seed + 1) - .5) + .6 * (speck(p, seed) - .5) + .9 * (grain((a * r * .5, row * 7, 3), 3, seed) - .5)
        if runs and grain((a * r, 0, 5), 4, seed + 5) > .74 - .3 * runs and p[1] > top - 26 * grain((a * r, 0, 9), 3, seed + 6):
            return tone("amber skin", t * .6 - 1.9)
        if rest < .2:
            return tone("slate skin", t - 1.0 - .6 * (speck(p, 4) > .5))
        return tone("slate skin", t + (.6 if rest > .7 else -.4) - 1.0 * max(0, 1 - p[1] / 16))
    return skin


def spitter_nest():
    m = Model("spitter-spawner", (5, 5), overhang=True, res=32)
    b = m.part("nest")
    skirt(b, 79, 8, 9)
    low = m.part("trunk")
    low.lod = "near"
    hull(low, around((80, 14, 80), (56, 26, 56), [UP] + ring(8, 50) + ring(8, 12), 2.3) + FLOOR, clay(C, 56, 0, 61, -.6), lambda n: n[1] > -.5)
    # jars: (degrees, how far out, half-axes of the belly, height of its middle, lean outward, mouth)
    jars = [(0, 6, 34, 44, 44, 0, 17), (38, 50, 22, 27, 26, .34, 11), (98, 52, 19, 22, 22, .42, 10), (150, 50, 23, 29, 29, .3, 11.5), (207, 52, 18, 21, 20, .44, 9.5), (254, 50, 22, 26, 26, .34, 11), (312, 51, 20, 24, 23, .4, 10)]
    far = []
    turns = [m.part("jars%d" % k, anim=anim("slide", (0, 0, 0), UP, "work", scale=3 if k else -3, rate=.3, wave="tri")) for k in (0, 1)]
    for i, (deg, out, r, tall, y, lean, mouth) in enumerate(jars):
        a = math.radians(deg)
        c = C[0] + out * math.sin(a), y, C[1] + out * math.cos(a)
        d = unit((math.sin(a) * lean, 1, math.cos(a) * lean))
        part = turns[i % 2]
        big = i == 0
        if i < 5 and i != 2:
            far.append((c, r, tall, y, d, mouth, big))
        hull(part, around(c, (r, tall, r), (ring(8, 48) + ring(8, 8) + ring(8, -34)) if big else ring(6, 45) + ring(6, 6) + ring(6, -32), 2.1) + FLOOR, clay((c[0], c[2]), r, 0, 70 + 5 * i, -.1, .5, y + tall * .8), None if big else outward(C, a, -.4))
        p, q = plus(c, d, tall * .72), plus(c, d, tall * .72 + r * .62)
        chimney(part, p, q, r * .62, mouth, lip=1.42, n=8 if big else 6, deep=8 if big else 5, m="slate skin", bone="slate skin", full=1, k=-.3)
    for deg, r, s in ((18, 74, 6), (70, 72, 8), (125, 75, 6.5), (178, 71, 7), (231, 74, 6), (284, 72, 7.5), (338, 73, 6)):      # what has run over and set
        a = math.radians(deg)
        c = C[0] + r * math.sin(a), 2, C[1] + r * math.cos(a)
        hull(b, around(c, (s * 1.3, s * .7, s), [UP] + ring(5, 40, i * .3), 2.0) + FLOOR, lambda p, n, e: tone("amber skin", -2.3 + .6 * lit(n) + 1.3 * (grain(p, 3, 5) - .5)), lambda n: n[1] > .1)
    for p in turns:
        p.lod = "near"
    f = m.part("far")
    f.lod = "far"
    hull(f, around((80, 14, 80), (62, 30, 62), [UP] + ring(7, 48) + ring(7, 8), 2.3) + FLOOR, clay(C, 60, 0, 61, -.6), lambda n: n[1] > -.5)
    for i, (c, r, tall, y, d, mouth, big) in enumerate(far):
        limb(f, plus(c, d, -tall * .3), plus(c, d, tall * .95), r, r * .55, clay((c[0], c[2]), r, 0, 70 + 5 * i, -.1), n=6 if big else 4)
        limb(f, plus(c, d, tall * .95), plus(c, d, tall * .75 + r * .62), r * .55, mouth * 1.35, lambda p, n, e: tone("slate skin", .5 * lit(n) - .3), n=6 if big else 4, end=True)
    return m


MODELS = {"small-worm-turret": small_worm, "medium-worm-turret": medium_worm, "big-worm-turret": big_worm, "behemoth-worm-turret": behemoth_worm,
          "biter-spawner": biter_nest, "spitter-spawner": spitter_nest}
