"""Biters and spitters: two ground beetles gone wrong, in four sizes each.

A biter is a tiger beetle of the sand plains (Manticora): low, wide, all jaws. A spitter is a bombardier beetle: head
down, its tail held high over its back, for it shoots with that end. So the one is a wedge that points at you and the
other a bulb on stilts, and they cannot be taken for each other however far off. Sizes are ages: each grows something
that the younger has not."""
import math
from body import DUTY, around, at_rest, blade, cast, facet, flip, grain, hull, limb, lit, minus, plus, raised, ring, speck, step, tilted
from growth import tone
from kit.model import Model, anim, corners
from palette import PALETTE

C = 16                                              # the middle of the one tile they stand on
UP, DOWN = (0, 1, 0), (0, -1, 0)
WALKS = {"near": "within the walking distance", "far": "beyond it, in one piece"}


def creature(name):
    return Model(name, (1, 1), overhang=True, res=32)


# ---- skins -----------------------------------------------------------------------------
def shell(m, k=0.0, rim=.9, seam=False, ribs=0, pits=0.0, brim=None, s=1, eyes=None, mouth=None, crust=0.0, size=1.0):
    """Horny shell: a pale worn line where facets meet, a dark seam down the back, ribs along it. `eyes` is their middle on
    the right side and their radius, `mouth` its middle and radius on the front; `brim` is the height of a pale rim; `crust` is how much of its top is grown over with chalk."""
    def skin(p, n, e):
        t = k + lit(n) + 1.6 * (grain(p, 6 * size, s) - .5) + .7 * (speck(p, s) - .5)
        x = abs(p[0] - C)
        if eyes and math.dist((x, p[1], p[2]), eyes[0]) < eyes[1]:
            q = math.dist((x, p[1] - .5, p[2] + .3), eyes[0]) / eyes[1]
            return tone("ember", 1.6 - 2.6 * q + (.8 if speck(p, 2) > .7 else 0))
        if mouth and n[2] < -.6:
            u, v = x / mouth[1], (p[1] - mouth[0]) / mouth[1]
            if abs(u - .62 - .6 * min(v, .1)) < .17 and -.95 < v < .35:   # two short fangs that meet below, shut
                return tone("horn", -.4 + 1.1 * v)
            if u < .62 + .6 * v and v < .1:
                t -= 1.7
        if e < .9 and n[1] > -.2:
            t += rim
        if ribs and n[1] > .25:
            t += (.7, .1, -1.0)[int(x / ribs * 3) % 3]
        if pits and speck(tuple(v / 2 for v in p), s + 5) < pits:
            t -= 1.3
        if seam and x < .5 + .4 * size and n[1] > .2:
            t -= 1.6
        if crust and n[1] > .3 and grain(p, 9, s + 20) > 1 - crust:
            return tone("scale", t * .6 + .4)
        return tone("keel" if brim and abs(p[1] - brim) < .75 * size and n[1] < .45 else m, t)
    return skin


def horn(m="horn", k=.6):
    """A jaw or a spur: pale at the root, dark at the point."""
    def skin(p, at, g, side):
        return tone(m, k + 1.3 - 1.7 * at + (.7 if side < 0 else -.4) + .6 * (speck(p, 3) - .5))
    return skin


def spike(m="horn", p=(0, 0, 0), q=(0, 1, 0), k=.4):
    """The same on a solid one from p to q."""
    L = math.dist(p, q)
    return lambda x, n, e: tone(m, k + 1.1 + .6 * lit(n) - 2.8 * math.dist(x, p) / L + .7 * (speck(x, 3) - .5))


def leg_skin(m="joint", k=0.0, foot="chitin"):
    def skin(p, at, g, side):
        t = k + .9 - .6 * at + (.6 if g > .9 else -.5) + .8 * (speck(p, 7) - .5)
        return tone(foot if at > 1.75 or abs(at - 1) < .13 else m, t)
    return skin


def shin(m, k=0.0, foot="chitin"):
    """The lower half of a big leg: it darkens into the foot."""
    def skin(p, at, g, side):
        t = k + .8 - .25 * at + (.7 if g > .9 else -.5) + .8 * (speck(p, 7) - .5)
        return tone(foot if at > 1.2 + .5 * (speck(p, 9) - .5) or at < .12 else m, t)
    return skin


def shaft_skin(m, p, q, k=0.0, foot="chitin"):
    """A solid length of leg, dark at its joints."""
    L = math.dist(p, q)

    def skin(x, n, e):
        a = math.dist(x, p) / L
        return tone(foot if a < .1 or a > .9 else m, k + .6 * lit(n) + .3 - .5 * a + (.8 if e < .8 and n[1] > -.1 else 0) + 1.2 * (grain(x, 4, 7) - .5) + .6 * (speck(x, 7) - .5))
    return skin


# ---- legs ------------------------------------------------------------------------------
def legs(m, hips, feet, knee, wide, swing=22, lift=26, splay=.55, spurs=0, solid=False, skin="joint", k=0.0):
    """Six legs in two sets of three that take turns. `hips` and `feet` are (x from the middle, y, z) for the right side.
    Gives the steps to a tile, which must be the same for all: the shorter legs swing wider. `solid` draws the thighs as
    solids: True for all, 2 from the second pair on (the front one hangs under the head)."""
    reach = [f[0] - h[0] for h, f in zip(hips, feet)]
    rate = None
    for i, (h, f) in enumerate(zip(hips, feet)):
        for side in (1, -1):
            hip, foot = (C + side * h[0], h[1], h[2]), (C + side * f[0], .4, f[2])
            p = step(m, "leg%d%s" % (i, "r" if side > 0 else "l"), hip, foot, .5 * ((i + (side < 0)) % 2), math.degrees(math.asin(math.sin(math.radians(swing)) * reach[1] / reach[i])), lift)
            p.lod = "near"
            rate = rate or p.anim["rate"]
            p.anim["rate"] = rate
            out = minus(foot, hip)
            a = plus(hip, out, .4)
            top = knee[i] if isinstance(knee, tuple) else knee
            lean = (0, 1, -splay if i == 0 else splay)              # front knees point ahead, the others behind
            j = (a[0], top, a[2] + lean[2] * (top - a[1]))
            toe = plus(foot, out, .07)
            thorns = []
            for q in range(spurs):
                c = plus(j, minus(foot, j), .22 + .27 * q)
                thorns.append((c, plus(c, (side * 1.0, .5, lean[2] * 1.2), wide * 1.5), wide * .45))
            if solid and i >= solid - 1:
                limb(p, hip, plus(j, minus(j, hip), .06), wide * .95, wide * 1.3, shaft_skin(skin, hip, j, k), n=3, turn=0)
                blade(p, [plus(j, minus(j, foot), .05), plus(j, minus(foot, j), .5), foot, (toe[0], .5, toe[2])], (wide * 1.25, wide * .95, wide * .6, wide * .4), shin(skin, k), lean, spurs=thorns)
            else:
                blade(p, [hip, j, foot, (toe[0], .5, toe[2])], (wide, wide * 1.15, wide * .5, wide * .4), leg_skin(skin, k), lean, spurs=thorns)
    return rate


def jaws(m, root, bend, tip, wide, teeth=(), open_=24, drop=1.2, k=.6):
    """Two sickles, drawn from above and below, with a second sheet on edge so that they have a side too."""
    for side in (1, -1):
        def at(p):
            return p if side > 0 else flip(p, C)
        p = m.part("jaw_" + ("r" if side > 0 else "l"), parent="body", anim=anim("swing", [round(v, 2) for v in at(root)], (0, -side, 0), "attack", scale=open_, wave="tri"))
        p.lod = "near"
        pts = [at(q) for q in (root, bend, tip)]
        blade(p, pts, (wide, wide * .85, .35), horn(k=k), (side, 0, 0), spurs=[(at(a), at(b), r) for a, b, r in teeth])
        blade(p, pts, (wide * drop, wide * drop * .8, .3), horn(k=k - .3), UP)


def feelers(b, root, bend, tip, wide=.6):
    for side in (1, -1):
        blade(b, [p if side > 0 else flip(p, C) for p in (root, bend, tip)], (wide, wide * .8, .45), horn("joint", -.4), UP)


def spikes(b, spots, n=4, m="horn", k=.4, both=True):
    """Solid thorns: (foot, point, radius), on the right side and mirrored."""
    for a, c, r in spots:
        for side in (1, -1) if both else (1,):
            p, q = (a, c) if side > 0 else (flip(a, C), flip(c, C))
            limb(b, p, q, r, .35, spike(m, p, q, k), n=n)


def crest(b, spots, wide, m="horn", k=.4, both=True):
    """A row of thorns on one sheet: (foot, point, radius) each, on the right side and mirrored."""
    for side in (1, -1) if both else (1,):
        at = [tuple(p if side > 0 else flip(p, C) for p in s[:2]) + s[2:] for s in spots]
        feet = [s[0] for s in at]
        lean = minus(at[0][1], at[0][0])
        blade(b, feet, (wide,) * len(feet), lambda p, along, g, s: tone(m, k + .5 + (.6 if s < 0 else -.5) + .8 * (speck(p, 3) - .5)), lean, spurs=at)


def far(m, solids):
    """Beyond the walking distance, in one piece: fewer facets on each body, and all else drawn on sheets as it looks from
    there. The legs of each side hang on that side, and all six across the middle too, so that they show from everywhere."""
    f = m.part("far", parent="body")
    f.lod = "far"
    for planes, skin, keep in solids:
        hull(f, planes, skin, keep)
    limbs, bite = [p for p in m.parts if p.name.startswith("leg")], [p for p in m.parts if p.name.startswith("jaw")]
    cast(f, limbs + bite, PALETTE, "top", round(max(1, sum(p.anim["pivot"][1] for p in limbs) / 6)))
    for side in "rl":
        own = [p for p in limbs if p.name[-1] == side]
        cast(f, own, PALETTE, "side", round(sum(p.anim["pivot"][0] + _foot(p) for p in own) / 6))
    cast(f, limbs, PALETTE, "front", round(sum(p.anim["pivot"][2] for p in limbs) / 6))
    if bite:
        cast(f, bite, PALETTE, "side", C)
    trim = [p for p in m.parts if p.name.startswith("horns")]
    if trim:
        cast(f, trim, PALETTE, "side", C)
        top = [v for p in trim for b in p.boxes for v in (b.lo[1], b.hi[1])]
        cast(f, trim, PALETTE, "top", round(sum(top) / len(top)))


def _foot(p):
    """How far out a leg stands."""
    s = 1 if p.name[-1] == "r" else -1
    return C + s * max(abs(v[0] - C) for b in p.boxes for v in corners(b.lo, b.hi, b.rot) if v[1] < 3)


# ---- biters ----------------------------------------------------------------------------
def biter(name, *, back, waist, head, belly, legs_, jaw, eye, ribs=0, pits=0.0, keel=None, k=0.0, power=2.3, size=1.0, crust=0.0, more=None):
    """`back`, `waist` and `head` are eggs: (middle, half axes). `belly` is how high it carries itself, `keel` how high
    the brim of its shell is, if it has one."""
    m = creature(name)
    b = m.part("body", anim=anim("slide", (0, 0, 0), (0, 1, 0), "travel", scale=round(legs_["wide"] * .6, 2), rate=0, wave="tri"))
    n8 = m.part("back", parent="body")
    n8.lod = "near"
    floor = [(DOWN, -belly)]
    skins = (shell("chitin", k, seam=True, ribs=ribs, pits=pits, brim=keel, size=size, crust=crust),
             shell("chitin", k + .35, pits=pits, s=4, size=size, crust=crust * .7),
             shell("chitin", k + .1, s=9, eyes=eye, size=size))
    planes = (around(*back, [UP] + ring(8, 42) + (ring(8, 14) if keel else ring(6, -8)), power) + floor,
              around(*waist, [UP] + ring(4, 40) + ring(4, -4), 2.4) + floor,
              around(*head, [UP] + ring(6, 36, .5) + ring(6, -10, .5), 2.6) + floor)
    proud = back[0][1] + back[1][1] > waist[0][1] + waist[1][1] + 2.5       # the back stands over the waist: its front shows
    keeps = (lambda n: n[1] > -.8 and (n[2] > -.8 or proud), lambda n: n[1] > -.5 and abs(n[2]) < .8, lambda n: n[1] > -.5 and n[2] < .4)
    for q in zip(planes, skins, keeps):
        hull(n8, *q)
    (c, r), (d, s) = back, head
    facet(n8, [(C - r[0] * .7, belly, c[2] + r[2] * .8), (C - s[0] * .8, belly, d[2]), (C + s[0] * .8, belly, d[2]), (C + r[0] * .7, belly, c[2] + r[2] * .8)], shell("joint", -1.2, 0), DOWN)
    b.anim["rate"] = round(2 * legs(m, **legs_), 4)     # it dips as each three take over
    jaws(m, *jaw)
    if more:
        h = m.part("horns", parent="body")
        h.lod = "near"
        more(h)
    lean = (around(*back, [UP] + ring(6, 38) + (ring(6, 12) if keel else ring(4, -6)), power) + floor, planes[1][:1] + around(*waist, ring(4, 30, .5) + ring(4, -4), 2.4) + floor, around(*head, [UP] + ring(4, 20), 2.6) + floor)
    far(m, [(lean[0], skins[0], lambda n: n[1] > -.2 and (n[2] > -.8 or proud)), (lean[1], skins[1], lambda n: n[1] > -.2 and abs(n[2]) < .7 and abs(n[0]) > .3), (lean[2], skins[2], lambda n: n[1] > -.2 and n[2] < .4)])
    return m


def small_biter():
    return biter("small-biter", back=((C, 9, 20), (8, 5.2, 10)), waist=((C, 8.8, 9), (6, 4.2, 4)), head=((C, 8.4, 2.6), (6.4, 4, 4.4)), belly=5.5, eye=((5.6, 9.6, 1.5), 1.9),
                 legs_=dict(hips=[(4, 7, 6), (5, 7, 12), (5, 7, 17)], feet=[(15, 0, -4), (18, 0, 13), (16, 0, 31)], knee=13.5, wide=1.25),
                 jaw=((C + 4, 7.8, -.5), (C + 8, 7.4, -7), (C + 1.2, 6.6, -14), 2.1), more=lambda b: feelers(b, (C + 3, 10, -1), (C + 9, 14, -8), (C + 16, 10, -13)))


def medium_biter():
    return biter("medium-biter", back=((C, 13, 24), (15.5, 8.5, 15.5)), waist=((C, 12.5, 7.5), (11, 6.8, 6)), head=((C, 12, -2.5), (10.5, 5.8, 6)), belly=7, eye=((9, 13.8, -4.2), 2.6), keel=7.8, pits=.1, size=1.3,
                 legs_=dict(hips=[(7, 9, 3), (8, 9, 12), (8, 9, 20)], feet=[(24, 0, -10), (29, 0, 12), (26, 0, 40)], knee=20, wide=1.9, spurs=2),
                 jaw=((C + 6.5, 11, -7), (C + 13, 10.4, -17), (C + 2, 9, -27), 3.2, (((C + 12, 10.4, -15), (C + 4.5, 10, -17.5), 1.6),)))


def big_biter():
    def more(b):
        for side in (1, -1):                        # bull horns: out from the shoulders, then ahead
            a, c, d = ((C + side * x, y, z) for x, y, z in ((12, 25, 6), (24, 33, -3), (21, 38, -24)))
            limb(b, a, c, 4.8, 3.6, spike("horn", a, d, .5))
            limb(b, c, d, 3.6, .4, spike("horn", a, d, .5))
    return biter("big-biter", back=((C, 21, 31), (20, 14.5, 23)), waist=((C, 20, 5.5), (17, 11.5, 11.5)), head=((C, 17, -8), (14, 8.5, 8)), belly=10, eye=((12.4, 19.5, -10.5), 3.2), ribs=6.4, pits=.06, size=1.7, power=2.5,
                 legs_=dict(hips=[(11, 14, 1), (12, 14, 13), (12, 14, 26)], feet=[(33, 0, -19), (40, 0, 12), (36, 0, 54)], knee=(29, 31, 32), wide=2.3, spurs=2, solid=True),
                 jaw=((C + 9, 15, -14), (C + 19, 14, -29), (C + 2, 12, -45), 5.2, (((C + 18, 14, -25), (C + 6, 13.5, -27), 2.6), ((C + 14, 14, -35), (C + 5, 13, -36), 2.0))), more=more)


def behemoth_biter():
    def more(b):
        # one horn from the neck over the head, one from the brow up to meet it
        a, c, d = (C, 37, 6), (C, 60, -13), (C, 50, -50)
        limb(b, a, c, 8, 5.6, spike("horn", a, d, .6), flat=1.2)
        limb(b, c, d, 5.6, .5, spike("horn", a, d, .6), flat=1.2)
        a, d = (C, 25, -20), (C, 40, -52)
        limb(b, a, d, 5.6, .5, spike("horn", a, d, .4), across=(1, 0, 0))
        crest(b, [((C + 29, 20, z), (C + 31 + x, y, z + w), 4.2) for z, x, y, w in ((20, 16, 26, -6), (38, 19, 27, 2), (56, 14, 25, 9))], 1.5)
        crest(b, [((C + 10, 43, 24), (C + 15, 62, 26), 5.4), ((C + 10, 43, 40), (C + 15, 60, 47), 5.4), ((C + 10, 38, 56), (C + 14, 51, 67), 4.6)], 1.5)
    return biter("behemoth-biter", back=((C, 28, 40), (29, 19, 32)), waist=((C, 27, 4), (24, 15, 16)), head=((C, 22, -14), (18, 11, 11)), belly=13, eye=((16.2, 25, -18), 3.8), ribs=9, pits=.05, keel=14.5, size=2.2, power=2.6, crust=.42, k=-.2,
                 legs_=dict(hips=[(15, 18, -2), (17, 18, 14), (17, 18, 32)], feet=[(45, 0, -30), (55, 0, 12), (50, 0, 72)], knee=(39, 41, 43), wide=3.2, spurs=2, solid=2),
                 jaw=((C + 12, 19, -22), (C + 26, 17.5, -43), (C + 2.5, 15, -64), 7.0, (((C + 24, 18, -36), (C + 8, 17, -38), 3.6), ((C + 20, 17.5, -50), (C + 8, 16.5, -51), 2.8))), more=more)


# ---- spitters --------------------------------------------------------------------------
def bulb(m, k, joint, back, rings, s, size=1.0, sacs=()):
    """The tail: dark plates, amber skin showing in the joints between them. Thought of as level, before it is tilted."""
    def skin(p, n, e):
        along = (p[2] - joint[2]) / rings
        q = along - math.floor(along)
        t = k + lit(n) + 1.5 * (grain(p, 6 * size, s) - .5) + .7 * (speck(p, s) - .5)
        for c, r in sacs:
            d = math.dist((abs(p[0] - C), p[1], p[2]), c) / r
            if d < 1:
                return tone("amber skin", 1.6 - 2.2 * d + 1.5 * (grain(p, 4, s + 2) - .5) + .6 * lit(n) - (1.4 if d > .82 else 0))
        gap = .6 * size / rings
        if along > .4 and q < gap:
            return tone("amber skin", -.4 + .7 * lit(n) + .8 * (speck(p, s + 1) - .5))
        t += .9 if q < gap * 2.2 else -.9 * q
        return tone(m, t + (.5 if e < .9 else 0))
    return skin


def spitter(name, *, fine=8, tail, tilt, joint, waist, head, belly, legs_, eye, rings, spout, sacs=(), size=1.0, k=0.0, lift=38, more=None, power=2.1):
    """`tail` is an egg as it would lie level behind `joint`, which it is then raised about by `tilt` degrees. `spout` is its
    nozzle, a line of (point, radius), level too."""
    m = creature(name)
    b = m.part("body", anim=anim("slide", (0, 0, 0), (0, 1, 0), "travel", scale=round(legs_["wide"] * .6, 2), rate=0, wave="tri"))
    n8 = m.part("fore", parent="body")
    n8.lod = "near"
    floor = [(DOWN, -belly)]
    skins = (shell("rufous", k, pits=.05, s=4, size=size), shell("rufous", k + .2, s=9, eyes=eye, mouth=(head[0][1] - head[1][1] * .3, head[1][1] * .8), size=size))
    planes = (around(*waist, [UP] + (ring(6, 40) + ring(6, -6) if size < 1.5 else ring(4, 40) + ring(4, -6)), 2.4) + floor, around(*head, [UP, DOWN] + ring(6, 36, .5) + ring(4, -14), 2.3))
    keeps = (lambda n: n[1] > -.5 and abs(n[2]) < .9, lambda n: n[2] < .5)
    for q in zip(planes, skins, keeps):
        hull(n8, *q)
    # it aims by raising its tail still higher, until the nozzle points ahead over its head
    t = m.part("tail", parent="body", anim=anim("swing", [round(v, 2) for v in joint], (-1, 0, 0), "attack", scale=lift, wave="tri"))
    t.lod = "near"
    skin = at_rest(bulb("slate", k, joint, tail, rings, 2, size, sacs), tilt, joint)

    def up(p):
        return plus(joint, raised(minus(p, joint), tilt))
    egg = around(*tail, [UP, DOWN] + ring(fine, 45) + ring(fine, 0) + ring(6, -45), power)
    hull(t, tilted(egg, tilt, joint), skin, lambda n: raised(n, -tilt)[2] > -.9)
    nozzle = m.part("horns_nozzle", parent="tail")
    nozzle.lod = "near"
    for (a, r), (c, q) in zip(spout, spout[1:]):
        a, c = up(a), up(c)
        limb(nozzle, a, c, r, q, spike("joint", a, c, 0), n=4, end=size > 1.5)
    m.attach["muzzle"] = {"part": "tail", "pos": [round(v, 2) for v in up(spout[-1][0])]}
    b.anim["rate"] = round(2 * legs(m, **legs_), 4)
    if more:
        h, q = m.part("horns", parent="body"), m.part("horns_tail", parent="tail")
        h.lod = q.lod = "near"
        more(h, q, up)
    few = around(*tail, [UP, DOWN] + ring(6, 30) + ring(6, -30), power)
    far(m, [(tilted(few, tilt, joint), skin, lambda n: raised(n, -tilt)[2] > -.9), (around(*waist, [UP] + ring(4, 20, .5), 2.4) + floor, skins[0], lambda n: n[1] > -.2), (around(*head, [UP] + ring(4, 10), 2.3) + floor, skins[1], lambda n: n[1] > -.2 and n[2] < .5)])
    return m


def small_spitter():
    return spitter("small-spitter", fine=6, tail=((C, 8.5, 23), (6.4, 6, 10)), tilt=34, joint=(C, 8.5, 13), waist=((C, 8, 9), (5, 3.8, 4.6)), head=((C, 6.6, 2.5), (3.8, 3.1, 3.6)), belly=5, eye=((3.5, 7.6, 1.6), 1.4), rings=5,
                   spout=[((C, 9.5, 31), 1.9), ((C, 13.5, 35), 1.2)], legs_=dict(hips=[(3, 6.5, 6), (4, 6.5, 10), (4, 7, 13)], feet=[(12, 0, -3), (14, 0, 11), (14, 0, 25)], knee=(9.5, 13, 16), wide=1.1, skin="rufous", k=-.3),
                   more=lambda b, t, up: feelers(b, (C + 1.6, 7.6, -.5), (C + 5.5, 9, -5), (C + 8, 4, -9), .7))


def medium_spitter():
    return spitter("medium-spitter", fine=6, tail=((C, 12.5, 29), (11, 10, 15)), tilt=36, joint=(C, 12, 13), waist=((C, 11.5, 7), (8, 5.8, 7)), head=((C, 9.4, -3), (5.8, 4.8, 5.4)), belly=7, eye=((5.3, 11, -4.4), 2.0), rings=7, size=1.3,
                   spout=[((C, 14, 41), 3.2), ((C, 20.5, 47), 2.0)], sacs=(((10, 11, 29), 6.0),),
                   legs_=dict(hips=[(5, 9, 2), (6, 9, 8), (6, 10, 13)], feet=[(18, 0, -11), (22, 0, 9), (22, 0, 33)], knee=(14, 20, 25), wide=1.8, spurs=1, skin="rufous", k=-.3),
                   more=lambda b, t, up: feelers(b, (C + 2.5, 11, -7), (C + 8, 13, -14), (C + 12, 6, -20), 1.0))


def big_spitter():
    def more(b, t, up):
        spikes(b, [((C + 9, 20, 3), (C + 21, 27, -3), 3.2)], n=3, k=.2)
        crest(t, [(up((C, y, z)), up((C, y + h, z + 5)), 3.0) for y, z, h in ((30, 27, 10), (31, 39, 12), (28, 51, 11))], 1.5, both=False)
        feelers(b, (C + 4, 14, -15), (C + 12, 16, -25), (C + 16, 6, -33), 1.5)
    return spitter("big-spitter", fine=6, tail=((C, 17.5, 40), (15.5, 14.5, 23)), tilt=38, joint=(C, 17, 14), waist=((C, 16.5, 4), (12, 8.4, 12)), head=((C, 13, -9), (8.4, 6.8, 8)), belly=10, eye=((7.7, 15.4, -11), 2.7), rings=9, size=1.7,
                   spout=[((C, 19, 59), 5.2), ((C, 29, 67), 3.0)], sacs=(((14, 15, 34), 6.5), ((13, 15, 48), 5.5)),
                   legs_=dict(hips=[(8, 13, -1), (9, 13, 7), (9, 14, 14)], feet=[(26, 0, -21), (32, 0, 8), (33, 0, 44)], knee=(20, 30, 38), wide=2.0, spurs=2, solid=True, skin="rufous", k=-.3), more=more)


def behemoth_spitter():
    def more(b, t, up):
        spikes(b, [((C + 12, 28, 4), (C + 31, 41, -5), 5.0)], n=3, k=.2)
        # vents along its back, open at the top like the chimneys of its nest
        for y, z, x, h in ((44, 42, 10, 14), (43, 62, 10, 15)):
            for side in (1, -1):
                a, c = up((C + side * x, y, z)), up((C + side * (x + 4), y + h, z + 3))
                limb(t, a, c, 5.4, 3.3, spike("joint", a, c, .2), n=4, across=(1, 0, 0))
                facet(t, [plus(c, raised((3.1 * math.sin(q), 0, 3.1 * math.cos(q)), 38)) for q in (math.tau * (i + .5) / 4 for i in range(4))], lambda p, n, e: tone("joint", 1.0) if e < .8 else tone("amber skin", -1.6 + .5 * speck(p, 2)), raised(UP, 38))
    return spitter("behemoth-spitter", fine=6, tail=((C, 25, 55), (22, 20.5, 33)), tilt=38, joint=(C, 24, 18), waist=((C, 23, 3), (17, 12, 17)), head=((C, 17.5, -15), (11.5, 9.4, 11)), belly=13, eye=((10.6, 20.6, -18), 3.5), rings=12, size=2.2, k=-.1,
                   spout=[((C, 27, 82), 7.4), ((C, 41, 93), 4.4)], sacs=(((20, 21, 42), 7.5), ((21, 21, 57), 7.0), ((17, 21, 71), 6)),
                   legs_=dict(hips=[(11, 17, -3), (12, 17, 8), (12, 19, 18)], feet=[(37, 0, -32), (46, 0, 9), (48, 0, 62)], knee=(28, 42, 54), wide=2.9, spurs=2, solid=2, skin="rufous", k=-.3), more=more)


MODELS = {"small-biter": small_biter, "medium-biter": medium_biter, "big-biter": big_biter, "behemoth-biter": behemoth_biter,
          "small-spitter": small_spitter, "medium-spitter": medium_spitter, "big-spitter": big_spitter, "behemoth-spitter": behemoth_spitter}
