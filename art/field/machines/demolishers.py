"""What burrows through Vulcanus: a giant millipede in slabs of basalt, in three sizes.

Arthropleura, two and a half metres long, was the largest land arthropod there ever was; this one is as long as a train.
Head, rings and tail are models of their own: the game lays the rings along the path the head has taken, each a little
over the next, and scales them, for the animal swells behind the neck and tapers to its tail. So one ring is drawn a size,
at the scale in its item's `at`. Every size has another ring: smooth plates, knobbed plates, a horn on every ring."""
import math
from body import around, blade, facet, grain, hull, limb, lit, minus, plus, ring, speck, step, unit
from growth import tone
from kit.model import Model, anim

UP, DOWN, EAST = (0, 1, 0), (0, -1, 0), (1, 0, 0)
FLOOR = [(DOWN, 0)]


def plate(front, rear, s=1, k=0.0, size=1.0, crust=.3):
    """A slab of the back: cooled basalt with growth lines across it, worn pale along its rear edge, sulphur in the joint."""
    def skin(p, n, e):
        a = (p[2] - front) / (rear - front)
        t = k + .9 * lit(n) + 1.9 * (grain(p, 8 * size, s) - .5) + .9 * (speck(tuple(v / 2 for v in p), s) - .5)
        crack = abs(grain(p, 11 * size, s + 3) - .5)
        if crack < .014:
            return tone("basalt", t - 1.9)
        if a > .9:
            return tone("scale", t + .1)
        if a < .3 + .25 * grain(p, 6, s + 7) and grain(p, 4 * size, s + 11) > 1 - crust:
            return tone("brimstone", t * .6 - .7)
        line = (a * 5 + .4 * grain(p, 9, s + 5)) % 1
        return tone("basalt", t + (.5 if line > .82 else -.5 if line < .15 else 0) + (.5 if e < .8 else 0))
    return skin


def flap(k=0.0, tip="scale"):
    """The plate's side, drawn out into a wing: ribbed, pale at the rim."""
    def skin(p, n, e):
        t = k + .7 * lit(n) + 1.4 * (grain(p, 6, 4) - .5)
        return tone(tip, t - .2) if e < 1.6 else tone("basalt", t + (.6 if (p[2] * .8 + abs(p[0]) * .3) % 7 < 1.6 else -.2))
    return skin


def spike(p, q, k=0.0, m="scale"):
    L = math.dist(p, q)
    return lambda x, n, e: tone(m if math.dist(x, p) / L > .25 + .2 * grain(x, 4, 3) else "basalt", k + .8 * lit(n) + .6 - 1.4 * math.dist(x, p) / L + 1.0 * (grain(x, 4, 8) - .5))


def leg_skin(p, at, g, side):
    return tone("basalt" if at < 1.6 else "scale", -.2 - .4 * at + (.7 if g > 1 else -.4) + .8 * (speck(p, 7) - .5))


def arch(c, w, h, n, power=2.4, low=.2):
    """Points over the back from the left foot to the right one, each (x, y); it starts `low` above the ground."""
    out = []
    for i in range(n + 1):
        a = math.pi * (i / n - .5) * .98
        s, k = math.sin(a), math.cos(a)
        out.append((c + w * math.copysign(abs(s) ** (2 / power), s), h * (low + (1 - low) * k ** (2 / power))))
    return out


def slab(b, c, z0, z1, w, h, skin, n=6, narrow=.9, flare=1.04):
    """The plate over a ring's back: narrow in front, where it sits under the one before, flared behind."""
    front, rear = arch(c, w * narrow, h * narrow, n), arch(c, w * flare, h * flare, n)
    for i in range(n):
        (a, b0), (d, e) = front[i], front[i + 1]
        (f, g), (j, k) = rear[i], rear[i + 1]
        m = (a + d + f + j) / 4 - c, (b0 + e + g + k) / 4 - h * .3, 0
        q = [(a, b0, z0), (f, g, z1), (j, k, z1), (d, e, z0)]
        n0 = unit(tuple(x for x in _normal(q)))
        facet(b, q, skin, n0 if n0[0] * m[0] + n0[1] * m[1] > 0 else tuple(-v for v in n0))
    # its thickness, seen from behind: one sheet with the arch drawn on it
    pts = [(x, y, z1) for x, y in rear]
    inner = h * flare * .13

    def rim(p, nn, e):
        x, y = (p[0] - c) / (w * flare), p[1] / (h * flare)
        d = 1 - (abs(x) ** 2.4 + max(0, (y - .2) / .8) ** 2.4) ** (1 / 2.4)
        return tone("scale", -1.1 + .8 * (speck(p, 3) - .5)) if d * h < inner else tone("basalt", -2.6)
    facet(b, pts, rim, (0, 0, 1))


def _normal(q):
    a, b, d = minus(q[1], q[0]), minus(q[2], q[0]), None
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def segment(name, at, *, knobs=False, horn=0, reach=1.0):
    """One ring at scale `at`: 6 `at` tiles over its wings, and `at` tiles on to the next."""
    fp = (math.ceil(6 * at), 2)
    m = Model(name, fp, overhang=True, res=32)
    cx, cz = fp[0] * 16, fp[1] * 16
    P, W, H = 32 * at, 96 * at, 66 * at
    z0, z1 = cz - P * .95, cz + P * .8
    b = m.part("ring")
    b.lod = "near"
    skin = plate(z0, z1, 3, size=1 + at)
    slab(b, cx, z0, z1, W * .64, H, skin)
    for s in (1, -1):
        def q(x, y, z):
            return cx + s * W * x, H * y, cz + P * z
        # the wing: out, down and back
        facet(b, [q(.56, .50, -.85), q(.86, .33, -.5), q(reach, .22, .62), q(.93, .24, .95), q(.6, .47, .8)], flap(), unit((s * .5, .86, 0)), both=True)
        facet(b, [q(.6, .24, -.45), q(.6, .24, .8), q(.56, .07, .8), q(.56, .07, -.45)], lambda p, n, e: tone("basalt", -1.4 + 1.2 * (grain(p, 5, 6) - .5)), (s, 0, 0))
        leg = step(m, "leg_" + ("r" if s > 0 else "l"), q(.5, .3, 0), (cx + s * W * .84, .4, cz + P * .1), .5 * (s < 0), 17, 16)
        leg.lod = "near"
        blade(leg, [q(.5, .3, -.05), q(.74, .36, 0), (cx + s * W * .84, .4, cz + P * .1)], (7 * at, 6.2 * at, 2.2 * at), leg_skin, (0, .2, 1))
        if knobs:                                           # a blunt boss on each shoulder
            hull(b, around(q(.36, .92, .25), (9 * at, 9 * at, 11 * at), [unit((s * .4, 1, .2))] + ring(5, 22, .2)) + [(DOWN, -H * .74)], skin, lambda n: n[1] > .1)
    if horn:
        a, c, d = (cx, H * .94, cz - P * .1), (cx, H * (1 + .62 * horn), cz + P * .5), (cx, H * (1 + horn), cz + P * 1.5)
        limb(b, a, c, 11 * at, 6.5 * at, spike(a, d), n=4, flat=1.3, across=EAST)
        limb(b, plus(c, minus(c, a), -.08), d, 6.9 * at, .6, spike(a, d), n=4, flat=1.3, across=EAST)
    f = m.part("far")
    f.lod = "far"
    slab(f, cx, z0, z1, W * .74, H * (1 + .12 * bool(horn)), skin, n=3)
    if horn:
        facet(f, [(cx, H * .9, cz - P * .5), (cx, H * (1 + horn), cz + P * 1.4), (cx, H * .9, cz + P * .7)], lambda p, n, e: tone("scale", -.6), (1, 0, 0), both=True)
    m.attach["next"] = [cx, 0, round(cz + P, 2)]
    return m


def head(name, fp, w, h, l, *, horns=(), jaw=1.0, size=1.0):
    """A shield like a horseshoe crab's, made to push earth aside, and under its rim the jaws that loosen it. `w` is half its
    width, `l` how far it reaches ahead of the middle."""
    m = Model(name, fp, overhang=True, res=32)
    cx, cz = fp[0] * 16, fp[1] * 16
    b = m.part("shield")
    b.lod = "near"
    skin = plate(cz - l, cz + l * .75, 5, size=1.4 * size, crust=.14)

    def face(p, n, e):
        x, y, z = abs(p[0] - cx) / w, p[1] / h, (cz - p[2]) / l
        if y < .14 and z > -.3:                             # the cutting edge, scraped bright
            return tone("scale", .9 * lit(n) + .7 + 1.4 * (grain(p, 3, 9) - .5))
        return skin(p, n, e)

    def lens(p, n, e):                                      # a trilobite's eye: a bank of small lenses under a brow
        if n[1] > .6 or e < 1.2:
            return tone("basalt", .4 + .6 * lit(n))
        return tone("ember", -1.2 + .5 * lit(n)) if (int(p[2] / 1.5) + int(p[1] / 1.5)) % 2 else tone("basalt", -2.2)
    dome = around((cx, h * .02, cz), (w, h * .76, l), [UP] + ring(8, 60, .5) + ring(10, 32), 2.0)
    # the raised lobe down its middle, in three rings, and the eyes to either side of it
    hull(b, around((cx, h * .42, cz + l * .06), (w * .34, h * .56, l * .74), [UP] + ring(8, 40) + ring(4, 4), 2.3) + [((0, 0, 1), cz + l * .62)] + FLOOR, plate(cz - l, cz + l * .3, 9, size=size, crust=.2), lambda n: n[1] > -.1 and n[2] < .97)
    for s in (1, -1):
        hull(b, around((cx + s * w * .60, h * .56, cz - l * .10), (w * .11, h * .15, l * .19), [unit((s * .3, 1, 0))] + ring(6, 14), 2.6) + [(DOWN, -h * .3)], lens, lambda n, s=s: n[1] > .1 and n[0] * s > -.7)
    hull(b, dome + [((0, 0, 1), cz + l * .62), (DOWN, -h * .06)], face, lambda n: n[1] > -.1 and n[2] < .97)
    facet(b, [(cx - w * .8, h * .06, cz + l * .5), (cx - w * .7, h * .06, cz - l * .6), (cx + w * .7, h * .06, cz - l * .6), (cx + w * .8, h * .06, cz + l * .5)], lambda p, n, e: tone("basalt", -2.4), DOWN)
    for s in (1, -1):
        def q(x, y, z):
            return cx + s * w * x, h * y, cz - l * z
        a, c, d = q(.88, .16, .1), q(1.12, .14, -.5), q(1.02, .10, -1.25)       # the shield's corners run back in a spine
        horn = spike(a, d)
        ink = lambda p, at, g, side, horn=horn: horn(p, UP, 0 if g < .8 else 9)      # noqa: E731
        blade(b, [q(.80, .20, .30), c, d], (11 * size, 8 * size, .7), ink, UP)
        blade(b, [q(.86, .12, .20), minus(c, (0, h * .04, 0)), d], (4.5 * size, 3.5 * size, .6), ink, (s, 0, 0))
        p = m.part("jaw_" + ("r" if s > 0 else "l"), anim=anim("swing", [round(v, 2) for v in q(.36, .16, .72)], (0, -s, 0), "attack", scale=26, wave="tri"))
        p.lod = "near"
        j = jaw
        path = [q(.34, .16, .70), q(.62, .15, .9 + .28 * j), q(.10, .10, 1.02 + .55 * j)]
        teeth = [(q(.52, .15, .95 + .3 * j), q(.22, .13, .95 + .24 * j), 3.4 * size), (q(.36, .13, .98 + .42 * j), q(.12, .11, .98 + .32 * j), 2.8 * size)]
        ink = lambda p, at, g, side: tone("scale", 1.0 - 1.1 * at + (.5 if side < 0 else -.6) + .8 * (speck(p, 3) - .5))      # noqa: E731
        blade(p, path, (8.5 * size, 7.6 * size, .8), ink, (s, 0, 0), spurs=teeth)
        blade(p, path, (9 * size, 7 * size, .7), ink, UP)
    for a, c, d, r in horns:
        for s in (1, -1) if a[0] else (1,):
            v = [(cx + s * w * x, h * y, cz - l * z) for x, y, z in (a, c, d)]
            limb(b, v[0], v[1], r, r * .7, spike(v[0], v[2]), n=4, across=EAST)
            limb(b, plus(v[1], minus(v[1], v[0]), -.08), v[2], r * .74, .6, spike(v[0], v[2]), n=4, across=EAST)
    f = m.part("far")
    f.lod = "far"
    hull(f, around((cx, h * .1, cz), (w * .98, h * .84, l * .98), [UP] + ring(6, 52, .5) + ring(8, 24), 2.0) + [((0, 0, 1), cz + l * .62), (DOWN, -h * .06)], face, lambda n: n[1] > -.1 and n[2] < .97)
    from body import cast
    from palette import PALETTE
    cast(f, [p for p in m.parts if p.name.startswith("jaw")], PALETTE, "top", round(h * .15))
    if horns:
        for a, c, d, r in horns:
            for s in (1, -1) if a[0] else (1,):
                v = [(cx + s * w * x, h * y, cz - l * z) for x, y, z in (a, d)]
                limb(f, v[0], v[1], r, .6, spike(v[0], v[1]), n=3)
    m.attach["next"] = [cx, 0, round(cz + l * .62, 2)]
    return m


def tail(name, fp, at, *, spines=2):
    """The last ring runs out into a horseshoe crab's spike, with which it props and turns itself."""
    m = Model(name, fp, overhang=True, res=32)
    cx, cz = fp[0] * 16, fp[1] * 16
    P, W, H = 32 * at, 96 * at, 66 * at
    b = m.part("tail")
    b.lod = "near"
    skin = plate(cz - P, cz + P * 1.6, 7, size=1 + at)
    egg = around((cx, H * .1, cz + P * .1), (W * .62, H * .82, P * 1.9), [UP] + ring(6, 46) + ring(6, 6), 2.2) + [(DOWN, -1)]
    hull(b, egg, skin, lambda n: n[1] > -.2)
    a, c, d = (cx, H * .42, cz + P * 1.2), (cx, H * .52, cz + P * 3.2), (cx, H * .2, cz + P * 6.2)
    limb(b, a, c, 13 * at, 9 * at, spike(a, d), n=4, flat=1.3, across=EAST)
    limb(b, plus(c, minus(c, a), -.08), d, 9.3 * at, .6, spike(a, d), n=4, flat=1.3, across=EAST)
    for s in (1, -1):
        for i in range(spines):
            p, q = (cx + s * W * .5, H * .25, cz + P * (.1 + .8 * i)), (cx + s * W * (.98 - .12 * i), H * .16, cz + P * (1.5 + 1.1 * i))
            limb(b, p, q, 8 * at, .6, spike(p, q), n=3)
    f = m.part("far")
    f.lod = "far"
    hull(f, egg, skin, lambda n: n[1] > .1)
    limb(f, a, d, 12 * at, .6, spike(a, d), n=3)
    return m


SMALL, MEDIUM, BIG = .68, 1.02, 1.36
MODELS = {
    "small-demolisher": lambda: head("small-demolisher", (3, 3), 56, 42, 54, size=1.0),
    "small-demolisher-segment": lambda: segment("small-demolisher-segment", SMALL),
    "small-demolisher-tail": lambda: tail("small-demolisher-tail", (2, 2), .40),
    "medium-demolisher": lambda: head("medium-demolisher", (5, 5), 86, 64, 82, horns=[((0, .80, .45), (0, 1.02, .95), (0, 1.42, 1.25), 11)], jaw=1.1, size=1.5),
    "medium-demolisher-segment": lambda: segment("medium-demolisher-segment", MEDIUM, knobs=True),
    "medium-demolisher-tail": lambda: tail("medium-demolisher-tail", (3, 3), .60),
    "big-demolisher": lambda: head("big-demolisher", (6, 6), 116, 88, 108, horns=[((0, .84, .30), (0, 1.12, .80), (0, 1.55, 1.05), 15), ((.52, .66, .30), (.72, .98, .85), (.60, 1.22, 1.40), 13)], jaw=1.2, size=2.0),
    "big-demolisher-segment": lambda: segment("big-demolisher-segment", BIG, horn=.42, reach=1.06),
    "big-demolisher-tail": lambda: tail("big-demolisher-tail", (4, 4), .80, spines=3)}
