#!/usr/bin/env python3
"""The study's own comparison sheets, drawn with the round-one renderer.

    python3 art/explore/hp-study-belts/sheets.py [pieces junction eye field] [--only trough]

One tile is two blocks, so 16 renderer units are 2 blocks here; the ground and
the player are drawn at half the round-one size to match."""
import colorsys
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "_shared")]
import render as R                                               # noqa: E402
import present as P                                              # noqa: E402
from kit.heroes import OUT                                       # noqa: E402
from kit.paint import hash_                                      # noqa: E402
from designs import DESIGNS                                      # noqa: E402

LIB = R.Library(OUT / HERE.name / "models")
SHEETS = OUT / HERE.name / "sheets"
PRE = ("", "fast-", "express-", "turbo-")
TNAME = ("transport", "fast", "express", "turbo")


# ---- ground, player, items at the new scale ----------------------------------------
def halve(qs):
    """Round-one stand-ins are 16 units to a block; here a block is 8."""
    return [(tuple(c / 2 for c in p), tuple(c / 2 for c in u), tuple(c / 2 for c in v), *r) for p, u, v, *r in qs]


def ground(fn, x0, z0, x1, z1):
    """fn(block x, block z) names a ground tile; the rectangle is in tiles."""
    return halve(P.ground_quads(LIB, "g%x" % (id(fn) & 0xffffff), fn, x0 * 2, z0 * 2, x1 * 2, z1 * 2))


def person(x, z):
    """A player with their feet at tile position (x, z)."""
    return [((p[0] + x * 16 - 4, p[1], p[2] + z * 16 - 4), u, v, *r) for p, u, v, *r in halve(P.person(LIB))]


def items():
    """Stand-in cargo, 8 px across: plate, ore, gear blank, board."""
    out = []
    for k, (a, b, c) in enumerate((((150, 152, 154), (112, 115, 118), (186, 188, 190)), ((150, 92, 60), (110, 64, 42), (190, 128, 90)),
                                   ((92, 112, 130), (62, 78, 94), (130, 150, 166)), ((70, 104, 62), (44, 70, 42), (150, 160, 90)))):
        im = Image.new("RGBA", (8, 8))
        for y in range(8):
            for x in range(8):
                if k in (0, 3):
                    on = 1 <= y <= 6
                elif k == 1:
                    on = (x - 3.5) ** 2 + (y - 3.5) ** 2 < 13 and hash_(x, y, k) % 9
                else:
                    on = (x - 3.5) ** 2 + (y - 3.5) ** 2 < 15 and not (2 < x < 5 and 2 < y < 5)
                if on:
                    im.putpixel((x, y), (*(c if y < 3 and x < 6 else b if y > 5 or hash_(x, y, 5) % 6 == 0 else a), 255))
        out.append(LIB.add("item%d" % k, im))
    return out


ITEMS = None


def cargo(x, z, d, kinds, density=1.0, seed=0):
    """Two lanes of items on a straight tile, four to a lane."""
    global ITEMS
    ITEMS = ITEMS or items()
    qs = []
    for lane, cx in enumerate((8, 24)):
        if kinds[lane] is None:
            continue
        for i in range(4):
            if hash_(x, z, lane * 9 + i, seed) % 100 < density * 100:
                qs.append(((cx / 2 - 2, 4.35, i * 4), (.5, 0, 0), (0, 0, .5), 8, 8, ITEMS[kinds[lane]], (0, 0, 8, 8), False))
    return R.placed(qs, 1, 1, (x, z), d)


def put(name, x, z, d=0, sh=0):
    return R.placed(LIB.mesh(name, sh), *LIB.footprint(name), (x, z), d)


def shot(cam, qs, bg=P.BG, pad=20):
    c, _, x, y = R.render(LIB, cam, qs)
    im = Image.new("RGB", (c.width + 2 * pad, c.height + 2 * pad), bg)
    im.paste(c.convert("RGB"), (pad, pad), c.getchannel("A").point(lambda v: 255 if v else 0))
    return im


def label(im, s, sub="", h=44):
    out = Image.new("RGB", (im.width, im.height + h), P.BG)
    out.paste(im, (0, h))
    P.text(out, (20, 22), s, 24, P.INK, "lm")
    if sub:
        P.text(out, (20 + ImageDraw.Draw(out).textlength(s, P.font(24)) + 18, 24), sub, 16, P.SOFT, "lm")
    return out


def stack(ims, cols=1, gap=12):
    w = max(i.width for i in ims)
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    H = sum(max(i.height for i in r) + gap for r in rows)
    out = Image.new("RGB", ((w + gap) * cols, H), P.BG)
    y = 0
    for r in rows:
        for k, i in enumerate(r):
            out.paste(i, (k * (w + gap), y))
        y += max(i.height for i in r) + gap
    return out


# ---- views -------------------------------------------------------------------------
def pieces(D):
    """Every piece close up, on nothing."""
    k = D.key + "-"
    H = 520
    cells = [(TNAME[t], put(k + PRE[t] + "transport-belt", 0, 0, 4)) for t in range(4)]
    cells += [("curve", put(k + "transport-belt", 0, 0, 0, 1)), ("turbo curve", put(k + "turbo-transport-belt", 0, 0, 0, 2)),
              ("underground, in", put(k + "underground-belt", 0, 0, 4, 0)), ("underground, out", put(k + "express-underground-belt", 0, 0, 8, 1)),
              ("splitter", put(k + "splitter", 0, 0, 8)), ("turbo splitter", put(k + "turbo-splitter", 0, 0, 4))]
    ims = []
    for name, qs in cells:
        im = shot(R.iso(7), qs, pad=16)
        c = Image.new("RGB", (max(im.width, 480 if "splitter" not in name else 700), H), P.BG)
        c.paste(im, ((c.width - im.width) // 2, H - 50 - im.height))
        P.text(c, (c.width / 2, H - 35), name, 18, P.INK, "ma")
        ims.append(c)
    rows = [ims[:4], ims[4:8], ims[8:]]
    out = Image.new("RGB", (1920, H * 3), P.BG)
    for j, r in enumerate(rows):
        x = 0
        for c in r:
            out.paste(c, (x, H * j))
            x += c.width
    return label(out, D.label, D.__doc__.split(":")[1].strip().replace("\n    ", " "))


def grassy(x, z):
    return "dirt" if hash_(x // 3, z // 2, 4) % 11 == 0 else "grass"


def stony(x, z):
    return "stone"


def junction_quads(D, load=True):
    """Two lines meet a splitter; one output bends away, the other dives under
    a crossing pair of belts and comes up beyond."""
    k, q = D.key + "-", []

    def belt(x, z, d, t=0, sh=0, kinds=None):
        q.extend(put(k + PRE[t] + "transport-belt", x, z, d, sh))
        if kinds and load and not sh:
            q.extend(cargo(x, z, d, kinds, .85))
    for x in range(0, 3):                                   # in from the west
        belt(x, 3, 4, 0, 0, (0, 1)), belt(x, 4, 4, 0, 0, (0, None))
    q.extend(put(k + "splitter", 3, 3, 4))
    belt(4, 4, 4, 0, 0, (0, 1))
    belt(5, 4, 8, 0, 1)                                     # turns south
    for z in (5, 6, 7):
        belt(5, z, 8, 0, 0, (0, 1))
    belt(4, 3, 4, 0, 0, (0, 1)), belt(5, 3, 4, 0, 0, (0, 1))
    q.extend(put(k + "underground-belt", 6, 3, 4, 0))
    for z in range(0, 8):                                   # the crossing pair
        belt(7, z, 0, 1, 0, (2, 2)), belt(8, z, 0, 2, 0, (3, 1))
    q.extend(put(k + "underground-belt", 9, 3, 4, 1))
    belt(10, 3, 4, 0, 0, (0, 1)), belt(11, 3, 4, 0, 0, (0, 1))
    for z in range(0, 8):
        belt(12, z, 0, 3, 0, (None, None))
    return q


def junction(D):
    qs = ground(grassy, -1, -1, 14, 9) + junction_quads(D) + person(2.5, 6) + person(10.5, 5.2)
    return label(shot(R.iso(4), qs, pad=0), D.label, "splitter, bend, an underground pair under a fast and an express belt, a turbo belt on the right; player for size")


def eye(D, w=1280, h=720):
    qs = ground(grassy, -8, -14, 24, 14) + junction_quads(D)
    for x in range(-8, 0):
        qs += put(D.key + "-transport-belt", x, 3, 4) + put(D.key + "-transport-belt", x, 4, 4) + cargo(x, 3, 4, (0, 1), .85)
    qs += person(6.4, 5.6)
    out = []
    for pos, yaw, pitch in (((2.6 * 16, 12.96, 6.6 * 16), 25, -20), ((10.9 * 16, 12.96, 5.6 * 16), 315, -20)):
        c = R.Canvas(w, h, persp=True).quads(LIB, R.Eye(w, h, pos, yaw, pitch, 55), qs)
        out.append(c.image(P.SKY))
    im = Image.new("RGB", (w * 2 + 8, h), P.BG)
    im.paste(out[0], (0, 0)), im.paste(out[1], (w + 8, 0))
    return label(im, D.label, "from a player's eyes, 1.6 blocks up: beside the splitter, and at the underground exit")


# groups of parallel lines, west to east: (tier, lines, loaded)
BUS = [(0, 4, 1), (0, 4, 0), (1, 4, 1), (1, 4, 0), (2, 4, 1), (2, 4, 0), (3, 4, 1), (3, 4, 0), (0, 2, 0), (3, 2, 0), (1, 2, 0), (2, 2, 0)]
DEEP = 34


def field_canvas(D, cam, size, load=True, deep=DEEP):
    c = R.Canvas(*size, bg=(0, 0, 0, 0))
    c.quads(LIB, cam, ground(grassy, -2, -2, sum(n for _, n, _ in BUS) + 2 * len(BUS) + 1, deep + 2))
    x = 0
    k = D.key + "-"
    for t, n, full in BUS:
        for i in range(n):
            for z in range(deep):
                name, sh = k + PRE[t] + "transport-belt", 0
                if (z + 5 * t) % 17 == 9:
                    name, sh = k + PRE[t] + "underground-belt", 1
                elif (z + 5 * t) % 17 == 12:
                    name = k + PRE[t] + "underground-belt"
                elif (z + 5 * t) % 17 in (10, 11):
                    continue
                elif (z + 5 * t) % 17 == 3 and i % 2 == 0:
                    R.place(c, LIB, cam, k + PRE[t] + "splitter", (x + i, z))
                    continue
                elif (z + 5 * t) % 17 == 3:
                    continue
                R.place(c, LIB, cam, name, (x + i, z), 0, sh)
                if full and load and "underground" not in name:
                    c.quads(LIB, cam, cargo(x + i, z, 0, ((i + t) % 4, (i * 2 + 1) % 4), .8))
        x += n + 2
    return c


def tiles_wide():
    return sum(n for _, n, _ in BUS) + 2 * len(BUS)


def field(D):
    n = tiles_wide()
    s = 28 / 16
    a = field_canvas(D, R.top(s).to(16 * s, 16 * s), ((n + 1) * 28, (DEEP + 2) * 28)).image(GRASS)
    cam = R.oblique(20)
    b = R.bounds(cam, [((0, 0, 0), (n * 16, 0, 0), (0, 0, DEEP * 16), 1, 1)])
    o = field_canvas(D, cam.to(-b[0] + 10, -b[1] + 10), (b[2] - b[0] + 20, b[3] - b[1] + 20)).image(GRASS)
    out = Image.new("RGB", (a.width, a.height + 12 + round(o.height * a.width / o.width)), P.BG)
    out.paste(a, (0, 0)), out.paste(o.resize((a.width, round(o.height * a.width / o.width)), Image.LANCZOS), (0, a.height + 12))
    belts = sum(k for _, k, _ in BUS) * DEEP
    return label(out, D.label, "%d tiles, groups of four: transport, fast, express, turbo, each loaded then empty; then pairs 1, 4, 2, 3. A tile is %d px" % (belts, round(16 * s)))


GRASS = (109, 148, 71)


def high():
    """All four from a height where a tile is 8 px: does the lattice hold?"""
    global BUS
    keep, BUS = BUS, [(0, 6, 0), (1, 6, 0), (2, 6, 0), (3, 6, 0), (0, 4, 1), (3, 4, 1), (1, 4, 1), (2, 4, 1)]
    ims = []
    for D in DESIGNS:
        n = tiles_wide()
        c = field_canvas(D, R.top(.5).to(8, 8), ((n + 1) * 8, 54 * 8), deep=52).image(GRASS)
        ims.append(label(c.resize((c.width * 2, c.height * 2), Image.NEAREST), D.label, "a tile is 8 px, drawn twice up; tiers 1 2 3 4 empty, then 1 4 2 3 loaded"))
    BUS = keep
    return stack(ims, 2)


def tint(D):
    """Mean colour of an empty field of each tier, straight from above."""
    out = []
    for t in range(4):
        im = R.sprite(LIB, R.top(2), D.key + "-" + PRE[t] + "transport-belt")[0]
        px = [p[:3] for p in im.get_flattened_data() if p[3]]
        m = [sum(c) / len(px) for c in zip(*px)]
        h, s, v = colorsys.rgb_to_hsv(*[c / 255 for c in m])
        chroma = max(m) - min(m)
        shape = LIB.model(D.key + "-" + PRE[t] + "transport-belt")
        quads = {c: sum(len(b["faces"]) for p in shape["parts"] if "shapes" not in p or c in p["shapes"] for b in p["boxes"]) for c in (0, 1)}
        out.append("%-9s mean #%02x%02x%02x  chroma %4.1f of 255   straight %d quads, curve %d" % (TNAME[t], *[round(c) for c in m], chroma, quads[0], quads[1]))
    return out


VIEWS = {"pieces": pieces, "junction": junction, "eye": eye, "field": field}

if __name__ == "__main__":
    args = sys.argv[1:]
    if "high" in args:
        high().save(SHEETS / "field-high.png", compress_level=3)
        args.remove("high")
        if not args:
            raise SystemExit
    only = args[args.index("--only") + 1].split(",") if "--only" in args else [D.key for D in DESIGNS]
    views = [a for a in args if a in VIEWS] or list(VIEWS)
    for D in DESIGNS:
        if D.key not in only:
            continue
        for v in views:
            VIEWS[v](D).save(SHEETS / ("%s-%s.png" % (v, D.key)), compress_level=3)
        print(D.key, *tint(D), sep="\n  ")
