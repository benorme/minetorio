"""Robots."""
import math
import painters
from kit import anim, Model
from kit.paint import Face, Paint
from painters import T
from shapes import boom


# ==== logistic-robot, construction-robot ==== from fp-robots/robots.py
# The roboport's two aircraft: small working drones, not toys.
#
# `logistic-robot`: a heavy-lift cargo quadcopter. Square, four rotors on an X,
# tall gear that straddles the load, two jaws under the belly.
# `construction-robot`: a contact-inspection drone. Long and low, its four rotors
# in two stacked pairs, two folded tool arms past the nose, a lamp under the chin.
#
# Shapes: 0 in flight; 1 the same from far off, 8 quads; 2 folded up for a cell of
# the roboport; 3 as 0 with a sample load, for pictures only (the game hangs the
# real item at `attach.hand`, the middle of its top face).

C_ROBOT = 16                                          # the middle of the one-tile footprint
NEAR, FAR, FOLDED, SAMPLE = [0, 3], [1], [2], [3]
DOWN = 1.4                                      # tones added to what faces the ground, where the light is half


def art(rows, key):
    """A small face drawn texel by texel, a letter each; `.` is clear."""
    def fn(f):
        assert len(rows) == f.h and all(len(r) == f.w for r in rows), (rows, f.w, f.h)
        for y, r in enumerate(rows):
            for x, c in enumerate(r):
                f.set(x, y, None if c == "." else key[c])
    return Paint(fn)


def flip(rows):
    return [r[::-1] for r in rows]


def inks(trim, lift=0):
    t = lambda m, d=0: T(m, d + lift)                                  # noqa: E731
    return {"C": t("cream", 1.9), "c": t("cream", 1), "k": t("cream", -.2), "s": t("cream", -1.6), "g": t("graphite", 1), "G": t("graphite", 2.8), "i": T("ink"),
            "T": t(trim, 1), "t": t(trim), "d": t(trim, -1.4), "S": t("stainless", .8), "m": t("steel", .2), "M": t("steel", -1.4), "u": t("copper", 1.2),
            "b": ("cold", 2), "B": ("cold", 4), "O": ("go", 0, 1), "L": ("room", 4, 1), "l": ("room", 3, 1), "r": t("rubber", 1.4)}


def rotor_robot(trim, r, lift=0):
    """Two pale blades on the grey of their own wake; the painted tips draw a dim ring."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x, y = i + .5 - f.w / 2, j + .5 - f.h / 2
                q = math.hypot(x, y)
                a = (math.atan2(y, x) / math.pi + .1 * q / r) % 1          # 0 to 1 over each half turn, a blade at 0
                blade = min(a, 1 - a) * math.pi * q < 1
                f.set(i, j, None if q > r + .1 else T("graphite", 1.6 + lift) if q < 1.5 else T(trim, (.7 if a < .22 else -1) + lift) if q > r - 1.05
                      else T("steel", 1.7 + lift) if blade else T("steel", .3 - 1.1 * a + lift))
    return Paint(fn)


def spinner(m, name, x, z, y, r, trim, way):
    p = m.part(name, shapes=NEAR, anim=anim("spin", (C_ROBOT + x, 0, C_ROBOT + z), (0, 1, 0), "work", scale=900 * way))
    raw(p, (C_ROBOT + x - r, y, C_ROBOT + z - r), (C_ROBOT + x + r, y + 1, C_ROBOT + z + r), None, up=rotor_robot(trim, r), down=rotor_robot(trim, r, DOWN), solid=False)


def raw(b, *a, **k):
    x = b.box(*a, **k)
    x.raw = True
    return x


def plan(discs, trim, r, lift=0, more=()):
    """All the rotors on one sheet, for the far shape; `more` is (x, z, w, h, texel) from its middle."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, None)
        for x, z, w, h, t in more:
            f.rect(f.w // 2 + x, f.h // 2 + z, w, h, t)
        for x, z in discs:
            d = rotor_robot(trim, r, lift)(Face(2 * r, 2 * r, pal=f.pal))
            for j, row in enumerate(d.px):
                for i, t in enumerate(row):
                    if t:
                        f.set(f.w // 2 + x - r + i, f.h // 2 + z - r + j, t)
        if lift:                                # a face seen from below has south at its top
            f.px.reverse()
    return Paint(fn)


def hull(b, lo, hi, front, rear, flank, roof, belly, k, u):
    raw(b, lo, hi, None, north=art(front, k), south=art(rear, k), east=art(flip(flank), k), west=art(flank, k), up=art(roof, k), down=art(belly, u))


def logistic():
    m = Model("logistic-robot", (1, 1), "robot", res=32, contact=0, pose={"work": 0, "progress": 1})
    k, u = inks("freight"), inks("freight", DOWN)
    front = ["CCCCCCCCCC", "ciiiiiiiic", "kiiiiiibBk", "ttggggggtt"]
    rear = ["CCCCCCCCCC", "ciiiiiitTc", "kimmmmitOk", "sggggggggs"]
    flank = ["CCCCCCTTCC", "iiicccTTmc", "iiikkkTTmk", "ggggggddgg"]
    roof = ["cccccccccc", "cccccccccc", "gcssssssck", "ccsttttscc", "kksttttskk", "ccsMSSMscc", "ccsttttscc", "gcssssssck", "cccccccccc", "cccmccmccc"]
    belly = ["cccccccccc", "ccccsscccc", "ccgiiiigcc", "ctiuuuuitc", "ctiuiiuitc", "ctiuiiuitc", "ctiuuuuitc", "ccgiiiigcc", "ccccsscccc", "cccccccccc"]
    b = m.part("body", shapes=NEAR + FAR)
    hull(b, (11, 7, 11), (21, 11, 21), front, rear, flank, roof, belly, k, u)

    D, Q = 7, 4                                  # rotor centres from the middle, and their radius: the roboport's own
    M = round(D * 2 ** .5) - 2                   # inner side of the motor, along the diagonal

    def boom(f):                                 # a sheet to each diagonal, 30 long, 12 high: boom, motor, leg, charging foot
        f.rect(0, 0, f.w, f.h, None)
        for s in (0, 1):
            X = lambda r, w=1: 15 + r if s else 15 - r - w             # noqa: E731
            f.rect(X(4, M - 4), 2, M - 4, 1, T("graphite", 2.8)), f.rect(X(4, M - 4), 3, M - 4, 1, T("graphite", 1.2))
            f.rect(X(M, 4), 1, 4, 3, T("graphite", 1.4)), f.rect(X(M, 4), 2, 4, 1, T("freight", .5)), f.rect(X(M + 1, 2), 0, 2, 1, T("steel", 1))
            f.rect(X(M + 2, 1), 4, 1, 7, T("steel", .2)), f.rect(X(M + 1, 3), 11, 3, 1, T("copper", 1.2))
    g = m.part("gear", shapes=NEAR)
    for a in (45, -45):
        raw(g, (1, 0, 16), (31, 12, 17), None, north=Paint(boom), south=Paint(boom), solid=False, rot=("y", a, (16, 0, 16.5)))
    at = [(-D, -D), (D, -D), (D, D), (-D, D)]
    for i, (x, z) in enumerate(at):
        spinner(m, "rotor-" + "abcd"[i], x, z, 12, Q, "freight", 1 if i % 2 else -1)
    # the grab: flat under the belly when empty, down round the load when not
    jaw = art(["gGGGGGGg", ".M....M.", ".m....m.", ".m....m.", ".TTTTTT.", ".rrrrrr."], k)
    for s, x in ((-1, 11), (1, 20)):
        j = m.part("jaw-" + "w e"[s + 1], shapes=NEAR, anim=anim("swing", (x + (s > 0), 7, 16), (0, 0, 1), "progress", scale=84 * s, offset=-84 * s))
        raw(j, (x, 1, 12), (x + 1, 7, 20), None, east=jaw, west=jaw, solid=False)
    m.attach = {"hand": {"part": "body", "pos": [16, 6, 16]}}          # up to 8 across and 8 tall
    f = m.part("far", shapes=FAR)
    e = D + Q
    raw(f, (16 - e, 11, 16 - e), (16 + e, 12, 16 + e), None, up=plan(at, "freight", Q), down=plan(at, "freight", Q, DOWN), solid=False)
    # folded: booms swung in, blades stopped, gear up. At y 1, as the roboport's own noses hang; the kit drops an underside at y 0
    f = m.part("folded", shapes=FOLDED)
    low = "gggmggmggg"
    hull(f, (11, 1, 11), (21, 6, 21), front + [low], rear + [low], flank + ["gggggggggg"], roof, belly, k, u)
    pack = ["gggg..gggg", "gSSg..gSSg", "gSSg..gSSg", "gggg..gggg"]
    raw(f, (11, 6, 11), (21, 7, 21), None, up=art(pack + ["....gg...."] * 2 + pack, k), solid=False)
    s = m.part("sample", shapes=SAMPLE, anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=0))
    raw(s, (12, -2, 12), (20, 6, 20), painters.planks(1.4, w=4) + painters.frame("crate", 1, 1), up=painters.planks(1.5, "v", 4))
    return m


def construction():
    m = Model("construction-robot", (1, 1), "robot", res=32, contact=0, pose={"work": 0, "progress": 0})
    k, u = inks("works"), inks("works", DOWN)
    front = ["CCCCCCCC", "ciiiiiic", "kibBiiik", "gggggLLL"]
    rear = ["CCCCCCCC", "ciiiitTc", "kimmitOk", "sggggggs"]
    flank = ["CCCCCCCCCCCCCC", "iiiccTTTTccmcm", "iiikkttttkkmkm", "gggggggggggggg"]
    roof = ["ccsTTscc", "ccsTTscc", "ccsttscc", "gcsttscg", "kksddskk", "ccsttscc", "ccsMMscc", "ccsSSscc", "ccsttscc", "kksddskk", "gcsttscg", "cmsttsmc", "cmsttsmc", "kkkkkkkk"]
    belly = ["cccccccc", "ccggggcc", "ctgiigtc", "ctiuuitc", "ctuuuutc", "ctuiiutc", "ctuiiutc", "ctuuuutc", "ctiuuitc", "ccgiigcc", "cccccccc", "cggggggc", "ggLLLLgg", "ggllllgg"]
    b = m.part("body", shapes=NEAR + FAR)
    hull(b, (12, 6, 9), (20, 10, 23), front, rear, flank, roof, belly, k, u)

    def boom(f):                                 # one sheet across, 26 wide, 15 high: boom, two motors on a mast, leg, foot
        f.rect(0, 0, f.w, f.h, None)
        for s in (0, 1):
            X = lambda r, w=1: 13 + r if s else 13 - r - w             # noqa: E731
            f.rect(X(3, 5), 6, 5, 1, T("graphite", 2.8)), f.rect(X(3, 5), 7, 5, 1, T("graphite", 1.2))
            f.rect(X(7, 2), 0, 2, 8, T("steel", .4)), f.rect(X(6, 4), 5, 4, 3, T("graphite", 1.4)), f.rect(X(6, 4), 6, 4, 1, T("works", .5)), f.rect(X(6, 4), 2, 4, 1, T("graphite", 1.4))
            f.rect(X(9, 1), 8, 1, 6, T("steel", .2)), f.rect(X(8, 3), 14, 3, 1, T("copper", 1.2))
    g = m.part("gear", shapes=NEAR)
    raw(g, (3, 0, 16), (29, 15, 17), None, north=Paint(boom), south=Paint(boom), solid=False)
    for n, x, y, w in (("a", -8, 14, 1), ("b", 8, 14, -1), ("c", -8, 10, -1), ("d", 8, 10, 1)):
        spinner(m, "rotor-" + n, x, 0, y, 4, "works", w)
    # tool arms, folded: out to the elbow and back underneath to the tool
    grip = ["TTTTSSSSSSgg", "TTTTSSSSSSgg", "TggTMMMMMMgg", "tttt......g.", "tttmmmmM.S..", "..MmmmmMSS.."]
    torch = ["TTTTSSSSSSgg", "TTTTSSSSSSgg", "TggTMMMMMMgg", "tttt......g.", "tttmmmmgguu.", "..Mmmmmgg..."]
    for n, s, rows in (("w", -1, grip), ("e", 1, torch)):
        x = 9 if s < 0 else 21
        j = m.part("arm-" + n, shapes=NEAR, anim=anim("swing", (x + 1, 7, 12), (1, 0, 0), "progress", scale=-55))
        raw(j, (x, 3, 1), (x + 2, 9, 13), None, west=art(rows, k), east=art(flip(rows), k), up=art([[c] * 2 for c in rows[0]], k),
            down=art([[c] * 2 for c in rows[5][::-1]], u), solid=False, rot=("y", 8 * s, (x + 1, 0, 13)))
    def far(d):
        bits = [(q, -15, 2, 11, T("stainless", .4 + d)) for q in (-6, 4)] + [(q, -15, 2, 3, T("works", .6 + d)) for q in (-6, 4)]
        return plan([(-8, 0), (8, 0)], "works", 4, d, bits)
    f = m.part("far", shapes=FAR)
    raw(f, (4, 10, 1), (28, 11, 31), None, up=far(0), down=far(DOWN), solid=False)
    f = m.part("folded", shapes=FOLDED)
    hull(f, (12, 1, 10), (20, 6, 22), ["CCCCCCCC", "TiiiiiiT", "TibBiiiT", "tggggLLt", "dgmggmgd"], rear + ["gggggggg"],
         ["CCCCCCCCCCCC", "TccccccccccS", "TSSSSSSSSSgg", "TkkkkkkkkkkS", "dmmmmmmMgggg"], roof[1:13], belly[1:13], k, u)
    pack = [".gggggg."] + [".gSSSSg."] * 2 + [".gggggg."]
    raw(f, (12, 6, 10), (20, 7, 22), None, up=art(pack + ["...gg..."] * 4 + pack, k), solid=False)
    return m


MODELS = {
    "logistic-robot": logistic,
    "construction-robot": construction,
}
