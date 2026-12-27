"""Native wildlife, invented for this mod. Four sizes of each, marked by the
same enamel colours as machine tiers, worn as a stripe on the shell.

Ram beetle: a low wedge that charges behind a bone plough.
Kettle: a round-bellied browser that lobs acid from a spout on its back.
Siege polyp: a rooted stalk with a petalled mouth.
Stone borer: a long tunneller in ringed basalt plate.
"""
from tp_art import paint as P
from tp_art.model import Model, anim

SIZES = (("small", 1, 8), ("medium", 2, 11), ("big", 3, 14), ("behemoth", 4, 18))


def legs(m, c, xs, zs, h, w):
    """Stubby legs in two alternating sets."""
    for i, z in enumerate(zs):
        for k, x in enumerate(xs):
            s = 1 if (i + k) % 2 else -1
            p = m.part("leg%d%d" % (i, k), anim=anim("swing", (x, h, z), (1, 0, 0), "travel", scale=36 * s, offset=-18 * s, wave="tri"))
            p.box((x - w, 0, z - w), (x + w, h, z + w), P.shell("bone", 1, 3))


def beetle(size, tier, r):
    m = Model(size + "-biter", (1, 1), "none", overhang=True)
    c, h = 8, r // 3
    legs(m, c, (c - r + 2, c + r - 2), (c - r // 2, c + r // 4, c + r), h + 1, max(1, r // 6))
    b = m.part("body")
    b.box((c - r + 1, h, c - r + 2), (c + r - 1, h + r // 2, c + r + 3), P.shell("chitin", 1, 4))
    b.box((c - r + 3, h + r // 2, c - r // 2), (c + r - 3, h + r // 2 + r // 3, c + r + 1), P.shell("chitin", 2, 4), up=P.shell("chitin", 2, 5))
    b.box((c - 1, h + r // 2 + r // 3, c - r // 2), (c + 1, h + r // 2 + r // 3 + 1, c + r), P.solid("t%d" % tier, 2))
    b.box((c - r, 1, c - r - 2), (c + r, h + r // 2 - 1, c - r + 2), P.shell("bone", 2, 4))        # plough
    b.box((c - 2, 1, c - r - 5), (c + 2, h + 1, c - r - 2), P.solid("bone", 3))
    for x in (c - r // 2 - 1, c + r // 2 - 1):
        b.box((x, h + r // 2, c - r + 2), (x + 2, h + r // 2 + 1, c - r + 4), P.solid("glow", 1), glow=True)
    return m


def kettle(size, tier, r):
    m = Model(size + "-spitter", (1, 1), "none", overhang=True)
    c, h = 8, r // 2
    legs(m, c, (c - r // 2, c + r // 2), (c - r // 2, c + r // 2 + 1), h + 1, max(1, r // 6))
    b = m.part("body")
    b.round((c - r + 2, h, c - r + 3), (c + r - 2, h + r, c + r), [(r // 3, 0), (0, r // 3)], P.shell("russet", 2, 5))
    b.round((c - r + 1, h + r // 2, c - r + 2), (c + r - 1, h + r // 2 + 2, c + r + 1), [(r // 3, 0), (0, r // 3)], P.solid("t%d" % tier, 2))
    b.box((c - r // 3, h + r, c - 1), (c + r // 3, h + r + r // 2, c + r // 2 + 1), P.shell("straw", 2, 3), up=P.solid("acid", 3))
    b.box((c - r // 3, h + 1, c - r - 1), (c + r // 3, h + r // 2 + 1, c - r + 3), P.solid("bone", 2) + P.spot(0, 0, "coal", 0, 1, 1) + P.spot(-1, 0, "coal", 0, 1, 1))
    return m


def polyp(size, tier, fp, h):
    m = Model(size + "-worm-turret", fp, "none", overhang=True)
    cx, cz = fp[0] * 8, fp[1] * 8
    r = min(fp) * 8 - 6
    b = m.part("root")
    b.round((cx - r, 0, cz - r), (cx + r, 5, cz + r), [(r // 3, 0), (0, r // 3)], P.spoil("earth"))
    t = m.part("head", anim=anim("swing", (cx, 0, cz), (0, -1, 0), "aim", scale=360))
    s = max(3, r // 3)
    t.box((cx - s, 5, cz - s), (cx + s, h, cz + s), P.shell("raw", 1, 5))
    t.box((cx - s - 1, h // 2, cz - s - 1), (cx + s + 1, h // 2 + 3, cz + s + 1), P.enamel(tier))
    q = s + 3
    t.box((cx - q, h, cz - q - 2), (cx + q, h + q, cz + q - 2), P.shell("raw", 2, 4), north=P.solid("coal", 0) + P.panel(None, None, q, q, "acid", 2))
    for lo, hi in (((cx - q - 3, h - 1, cz - q - 8), (cx - q, h + q + 1, cz - q + 2)), ((cx + q, h - 1, cz - q - 8), (cx + q + 3, h + q + 1, cz - q + 2)),
                   ((cx - q, h + q, cz - q - 8), (cx + q, h + q + 3, cz - q + 2)), ((cx - q, h - 3, cz - q - 6), (cx + q, h, cz - q + 2))):
        t.box(lo, hi, P.shell("bone", 2, 4))            # petals
    return m


def mound(name, m1, lit, caged=False):
    """A nest: a terraced earth mound with breathing holes."""
    m = Model(name, (5, 5), "none", overhang=True)
    b = m.part("mound")
    for i, (r, y0, y1) in enumerate(((37, 0, 14), (28, 14, 30), (18, 30, 44), (9, 44, 58))):
        b.cyl((40 + i * 2, y0, 42 - i), r, y1 - y0, P.shell(m1, 2, 7), cap=P.spoil(m1))
    for x, z, s in ((12, 60, 9), (52, 66, 8), (62, 20, 10), (16, 16, 7)):
        b.box((x, 10, z), (x + s, 22, z + s), P.shell(m1, 1, 4), up=P.solid("coal", 1), south=P.solid("coal", 0), east=P.solid("coal", 0))
    b.box((40, 58, 34), (52, 60, 45), P.solid(lit, 2), up=P.solid(lit, 1), glow=True)
    if caged:
        for x in (3, 73):
            for z in (3, 73):
                b.box((x, 0, z), (x + 4, 62, z + 4), P.plate("iron", seam=0))
        for lo, hi in (((3, 62, 3), (77, 66, 7)), ((3, 62, 73), (77, 66, 77)), ((3, 62, 7), (7, 66, 73)), ((73, 62, 7), (77, 66, 73))):
            b.box(lo, hi, P.enamel(3))
    return m


def borer(name, fp, role, hot=True):
    """Body rings share a cross-section; the mod strings them on a curve."""
    m = Model(name, fp, "none", overhang=True)
    w, d = fp[0] * 16, fp[1] * 16
    h = max(10, round(w * .55))
    b = m.part("ring")
    seam = "glow" if hot else None
    k = max(2, h // 4)
    b.round((1, 0, 0), (w - 1, h, d), [(k, 0), (k // 2, k // 2), (0, k)], P.crag("basalt", seam, 2, w), axis="z")
    if role == "ring":
        b.box((w // 2 - 3, h, 2), (w // 2 + 3, h + max(3, h // 5), d - 2), P.shell("bone", 2, 4))
        b.round((0, 1, d // 2 - 2), (w, h + 1, d // 2 + 2), [(k, 0), (k // 2, k // 2), (0, k)], P.solid("basalt", 3), axis="z")
    elif role == "tail":
        for i, (q, z) in enumerate(((.7, d), (.4, d + 8))):
            a = round(w * (1 - q) / 2)
            b.box((a, 1, z), (w - a, round(h * q), z + 8), P.crag("basalt", seam, 1, i))
    else:                                               # head: a drill of bone teeth
        for i, q in enumerate((.8, .55, .28)):
            a = round(w * (1 - q) / 2)
            b.box((a, round(h * (1 - q) / 2), -8 * (i + 1)), (w - a, round(h * (1 + q) / 2), -8 * i), P.shell("bone", 2, 3))
        for x in (w // 5, w - w // 5 - 4):
            b.box((x, h - k, -2), (x + 4, h - k + 4, 0), P.solid("glow", 3), glow=True)
    return m


RINGS = (("small-demolisher-segment-x0_435", (3, 1)), ("small-demolisher-segment-x0_55", (4, 2)), ("medium-demolisher-segment-x0_7425", (5, 2)),
         ("medium-demolisher-segment-x0_9", (6, 2)), ("medium-demolisher-segment-x1_02", (7, 3)), ("big-demolisher-segment-x1_27", (8, 3)))


def models():
    out = [f(*s) for s in SIZES for f in (beetle, kettle)]
    out += [polyp("small", 1, (2, 2), 18), polyp("medium", 2, (3, 2), 24), polyp("big", 3, (3, 3), 34), polyp("behemoth", 4, (3, 3), 46)]
    out += [mound("biter-spawner", "earth", "glow"), mound("spitter-spawner", "russet", "acid"), mound("captive-biter-spawner", "earth", "raw", True)]
    out += [borer(n, f, "ring") for n, f in RINGS]
    out += [borer("small-demolisher-tail-x0_32", (2, 2), "tail"), borer("medium-demolisher-tail-x0_48", (3, 3), "tail")]
    out += [borer("small-demolisher", (3, 3), "head"), borer("medium-demolisher", (5, 5), "head"), borer("big-demolisher", (6, 6), "head")]
    out += [borer("small-demolisher-corpse", (4, 4), "ring", False), borer("medium-demolisher-corpse", (6, 6), "ring", False)]
    return out
