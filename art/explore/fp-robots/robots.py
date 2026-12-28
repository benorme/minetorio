"""The roboport's two aircraft, drawn as what they are: small working drones.

`logistic-robot`: a heavy-lift cargo quadcopter. Square, four big rotors on an X,
tall gear, two jaws under the belly. `construction-robot`: a contact-inspection
drone. Long and low, its four rotors in two stacked pairs, two folded tool arms
reaching out past the nose and a lamp under the chin.

Shapes: 0 in flight, 1 the same from far off (8 quads), 2 folded for a roboport
cell, 3 as 0 with a sample load, for pictures only: the game hangs the real item
at `attach.hand`."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T
from shapes import round_cap                                          # noqa: F401

for _k in ("logistic-robot", "construction-robot"):
    painters.ERA[_k] = painters.LATE
C = 16                                          # the middle of the one-tile footprint
SIDE = ("north", "south", "east", "west")
NEAR, FAR, FOLDED, SAMPLE = [0, 3], [1], [2], [3]


def art(rows, key):
    """A small face drawn texel by texel: one letter each, `.` is clear."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                c = rows[y][x]
                f.set(x, y, None if c == "." else key[c])
    return Paint(fn)


def inks(trim, lift=0):
    """The letters. `lift` lightens a face that looks down, where the light is half."""
    t = lambda m, d=0: T(m, d + lift)                                  # noqa: E731
    return {"C": t("cream", 1.6), "c": t("cream", .8), "k": t("cream", -.4), "s": t("cream", -1.6), "g": t("graphite", 1), "G": t("graphite", 2.6),
            "i": T("ink"), "T": t(trim, 1), "t": t(trim), "d": t(trim, -1.4), "S": t("stainless", 1), "m": t("steel", .4), "M": t("steel", -1.4), "u": t("copper", 1.4),
            "b": ("cold", 2), "B": ("cold", 4), "O": ("go", 0, 1), "L": ("room", 4, 1), "l": ("room", 3, 1), "r": t("rubber", 1)}


def rotor(trim, r, lift=0):
    """Two blades caught turning, each with a fading wake; painted tips smear a short arc."""
    import os
    st = os.environ.get("ROTOR", "D")

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x, y = i + .5 - f.w / 2, j + .5 - f.h / 2
                q = math.hypot(x, y)
                a = (math.atan2(y, x) / math.pi + .10 * q / r) % 1          # 0 to 1 over each half turn
                blade = abs(((a + .5) % 1) - .5) * math.pi * q < 1.0
                if q > r + .1:
                    v = None
                elif q < 1.5:
                    v = T("graphite", 1.6 + lift)
                elif st == "A":
                    v = T(trim, (.9 if a < .5 else 0) + lift) if q > r - 1.05 else T("steel", 1.6 + lift) if a < .16 else T("steel", -.4 + lift) if a < .36 else T("graphite", 2.4 + lift) if a < .62 else None
                elif st == "B":                 # solid, quiet
                    v = T(trim, 1 + lift) if blade and q > r - 1.6 else T("steel", 1.4 + lift) if blade else T("steel", (-.8 if a < .5 else -1.4) + lift)
                elif st == "C":                 # blades only
                    v = (T(trim, 1 + lift) if q > r - 1.6 else T("steel", .6 + lift)) if blade else T("graphite", 2 + lift) if a < .34 and q < r - 1 else None
                else:                           # D: solid wake over a dim ring of paint
                    v = T(trim, (.6 if a < .3 else -.8) + lift) if q > r - 1.05 else T("steel", .8 + lift) if blade else T("steel", -1 - .9 * a + lift)
                f.set(i, j, v)
    return Paint(fn)


def spin(m, name, x, z, y, r, trim, way):
    p = m.part(name, shapes=NEAR, anim=anim("spin", (C + x, 0, C + z), (0, 1, 0), "work", scale=900 * way))
    p.box((C + x - r, y, C + z - r), (C + x + r, y + 1, C + z + r), None, up=rotor(trim, r), down=rotor(trim, r, 1.4), solid=False).raw = True


def raw(b, *a, **k):
    x = b.box(*a, **k)
    x.raw = True
    return x


def logistic():
    m = Model("logistic-robot", (1, 1), "robot", res=32, contact=0, pose={"work": 0, "progress": 1})
    k, u = inks("freight"), inks("freight", 1.4)
    b = m.part("body", shapes=NEAR)
    front = art(["CCCCCCCCCC", "CiiiiiiiiC", "kibiiiiBik", "ssgggggkss"], k)
    rear = art(["CCCCCCCCCC", "cTiiiiiiTc", "kTimmmmiTO"[:10], "ssgggggkss"], k)
    flank = ["CCCCCTTCCC", "iicccTTcmc", "iikkkTTkmk", "ssgggddgss"]
    east = art([r[::-1] for r in flank], k)       # the east face runs south to north
    roof = art(["CCCCCCCCCC", "CccccccccC", "CcgccccgcC", "CccTTTTccC", "CccTttTccC", "CccTttTccC", "CccTTTTccC", "CcgccccgcC", "CccccccccC", "CCCCCCCCCC"], k)
    belly = art(["cccccccccc", "cggggggggc", "cgiiiiiigc", "cgiuuuuigc", "cgiuuuuigc", "cgiuuuuigc", "cgiuuuuigc", "cgiiiiiigc", "cggggggggc", "cccccccccc"], u)
    raw(b, (11, 6, 11), (21, 10, 21), None, north=front, south=rear, east=east, west=art(flank, k), up=roof, down=belly)
    # booms, motors and legs: one sheet to each diagonal, 26 long, 11 high
    half = ["........mmmgg", "........gggGG"]     # from the middle out
    def boom(f):
        f.rect(0, 0, f.w, f.h, None)
        for s in (0, 1):
            X = lambda r, w=1: 13 + r if s else 13 - r - w             # noqa: E731
            f.rect(X(5, 5), 2, 5, 2, T("graphite", 1.6)), f.rect(X(5, 5), 2, 5, 1, T("graphite", 2.8))
            f.rect(X(8, 4), 1, 4, 3, T("graphite", 1.2)), f.rect(X(8, 4), 2, 4, 1, T("freight", .6)), f.rect(X(9, 2), 0, 2, 1, T("steel", 1))
            f.rect(X(10, 1), 4, 1, 6, T("steel", .6)), f.rect(X(9, 3), 10, 3, 1, T("copper", 1.4))
    for a in (45, -45):
        raw(b, (3, 0, 16), (29, 11, 17), None, north=Paint(boom), south=Paint(boom), solid=False, rot=("y", a, (16, 0, 16.5)))
    for n, x, z, w in (("a", -7, -7, 1), ("b", 7, -7, -1), ("c", 7, 7, 1), ("d", -7, 7, -1)):
        spin(m, "rotor-" + n, x, z, 11, 5, "freight", w)
    # the grab: flat under the belly when empty, down round the load when not
    jaw = art(["gGGGGGGg", "gM....Mg", ".M....M.", ".M....M.", ".mTTTTm.", ".rrrrrr."], k)
    for s, x in ((-1, 11), (1, 20)):
        j = m.part("jaw-" + "wxe"[s + 1], shapes=NEAR, anim=anim("swing", (x + (s > 0), 6, 16), (0, 0, 1), "progress", scale=90 * s, offset=-90 * s))
        raw(j, (x, 0, 12), (x + 1, 6, 20), None, east=jaw, west=jaw, solid=False)
    m.attach = {"hand": {"part": "body", "pos": [16, 5, 16]}}           # top middle of the load, which is 8 across at most
    s = m.part("sample", shapes=SAMPLE, anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=0))
    side = painters.planks(1.2, w=4) + painters.frame("crate", .8, 1)
    s.box((12, -3, 12), (20, 5, 20), side, up=painters.planks(1.5, "v", 4))
    return m


def construction():
    m = Model("construction-robot", (1, 1), "robot", res=32, contact=0, pose={"work": 0, "progress": 0})
    k, u = inks("works"), inks("works", 1.4)
    b = m.part("body", shapes=NEAR)
    front = art(["CCCCCCCC", "CiiiiiiC", "kiBiibik", "sgLLLLgs"], k)
    rear = art(["CCCTTCCC", "ciiiiiic", "kimmmmik", "sgggOggs"], k)
    flank = ["CCCCCCCCCCCCCC", "iiccTTTTccmcmc", "iikkkTTTkkmkmk", "ssgggggggggggs"]
    roof = art(["CCCTTCCC"] + ["CccTTccC"] * 3 + ["CgcTTcgC"] + ["CccTTccC"] * 4 + ["CgcTTcgC"] + ["CccTTccC"] * 3 + ["CCCTTCCC"], k)
    belly = art(["cggggggc"] + ["cgiiiigc"] * 2 + ["cgguuggc"] + ["cguuuugc"] * 4 + ["cgguuggc"] + ["cgiiiigc"] * 2 + ["cgLLLLgc", "cglllggc"[:8], "ccccccccc"[:8]], u)
    raw(b, (12, 5, 9), (20, 9, 23), None, north=front, south=rear, east=art([r[::-1] for r in flank], k), west=art(flank, k), up=roof, down=belly)

    def boom(f):                                 # 26 wide, 14 high: boom, two motors on one mast, leg
        f.rect(0, 0, f.w, f.h, None)
        for s in (0, 1):
            X = lambda r, w=1: 13 + r if s else 13 - r - w             # noqa: E731
            f.rect(X(4, 4), 6, 4, 2, T("graphite", 1.6)), f.rect(X(4, 4), 6, 4, 1, T("graphite", 2.8))
            f.rect(X(7, 2), 1, 2, 8, T("steel", .4)), f.rect(X(6, 4), 5, 4, 3, T("graphite", 1.2)), f.rect(X(6, 4), 6, 4, 1, T("works", .6)), f.rect(X(6, 4), 2, 4, 2, T("graphite", 1.2))
            f.rect(X(9, 1), 8, 1, 5, T("steel", .6)), f.rect(X(8, 3), 13, 3, 1, T("copper", 1.4))
    raw(b, (3, 0, 16), (29, 14, 17), None, north=Paint(boom), south=Paint(boom), solid=False)
    for n, x, y, w in (("a", -8, 13, 1), ("b", 8, 13, -1), ("c", -8, 9, -1), ("d", 8, 9, 1)):
        spin(m, "rotor-" + n, x, 0, y, 5, "works", w)
    # tool arms, folded: out along the top to the elbow, back underneath to the tool
    grip = ["mmmgg.......", "mTTmSSSSSSgg", "mTTm.....ggg", ".mmSSSSm....", "...M..mMM...", "........MM.."]
    torch = ["mmmgg.......", "mTTmSSSSSSgg", "mTTm.....ggg", ".mmSSSSSm...", "...M..gguu..", "............"]
    for n, s, rows in (("w", -1, grip), ("e", 1, torch)):
        x = 9 if s < 0 else 21
        j = m.part("arm-" + n, shapes=NEAR, anim=anim("swing", (x + 1, 6, 12), (1, 0, 0), "progress", scale=-55))
        up, down = art([[c] * 2 for c in "mTTmSSSSSSgg"], k), art([[c] * 2 for c in "ggmmMSSSSTTm"], u)
        raw(j, (x, 2, 1), (x + 2, 8, 13), None, west=art(rows, k), east=art([r[::-1] for r in rows], k), up=up, down=down, solid=False, rot=("y", -9 * -s, (x + 1, 0, 13)))
    return m


def models():
    return [logistic(), construction()]
