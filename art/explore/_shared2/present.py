#!/usr/bin/env python3
"""Draw a direction's sheets from its exported models.

    python3 art/explore/_shared2/present.py <slug>                 every sheet
    python3 art/explore/_shared2/present.py <slug> lineup tiers    only these
    python3 art/explore/_shared2/present.py <slug> version         everything on one tall sheet, png and jpg
    python3 art/explore/_shared2/present.py <slug> --model lab     one model, large, all round

Reads local/art-directions/<slug>/models, writes .../<slug>/sheets.
"""
import argparse
import json
import math
import re
import sys
import time
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L                                              # noqa: E402
import render as R                                              # noqa: E402
from kit.heroes import HEROES, OUT, ROOT, title                       # noqa: E402
from kit.paint import hash_                                     # noqa: E402

BG, PLATE, PLATE2, INK, SOFT = (182, 186, 189), (170, 174, 177), (164, 168, 171), (28, 30, 32), (84, 88, 92)
PAPER, BLACK, SKY = (232, 233, 234), (18, 19, 20), (150, 186, 232)
GRASS, LINE = (109, 148, 71), (158, 162, 165)
HEAD = 64
_FONT = {}


def font(size):
    return _FONT.setdefault(size, ImageFont.load_default(size))


def text(im, xy, s, size=20, fill=INK, anchor="la", width=None):
    d, f = ImageDraw.Draw(im), font(size)
    while width and size > 9 and d.textlength(s, f) > width:
        size -= 1
        f = font(size)
    d.text(xy, s, fill, f, anchor=anchor)


def wrap(s, size, width):
    d, out = ImageDraw.Draw(Image.new("L", (1, 1))), [""]
    for w in s.split():
        t = (out[-1] + " " + w).strip()
        if d.textlength(t, font(size)) > width and out[-1]:
            out.append(w)
        else:
            out[-1] = t
    return out


def save(im, f):
    """Whole or not at all: other tools may be reading the old one."""
    t = f.with_name(f.name + ".part")
    im.save(t, "PNG", compress_level=3)
    t.replace(f)


def headed(im, name, caption, bg=BG, ink=INK):
    out = Image.new("RGB", (im.width, im.height + HEAD), bg)
    out.paste(im, (0, HEAD))
    d = ImageDraw.Draw(out)
    text(out, (24, 32), name, 26, ink, "lm")
    x = 24 + d.textlength(name, font(26)) + 24
    text(out, (x, 34), caption, 18, ink, "lm", im.width - x - 16)
    return out


# ---- our own ground and stand-ins --------------------------------------------------
def tile(tones, seed, size=2, weights=(0, 0, 0, 1, 1, 2)):
    im = Image.new("RGB", (16, 16))
    im.putdata([tones[weights[hash_(x // size, y // size, seed) % len(weights)]] for y in range(16) for x in range(16)])
    return im


def ore(seed):
    im = tile(((134, 104, 74), (122, 93, 65), (145, 114, 83)), seed)
    for i in range(9):
        x, y = hash_(seed, i, 1) % 14, hash_(seed, i, 2) % 14
        im.paste((96, 74, 62), (x, y, x + 3, y + 2)), im.paste((176, 150, 130), (x, y, x + 2, y + 1))
    return im


TILES = {
    "grass": [tile(((112, 152, 73), (105, 144, 68), (120, 160, 80)), s, 1) for s in range(4)],
    "dirt": [tile(((134, 97, 67), (121, 86, 59), (148, 109, 77)), s, 2) for s in range(4)],
    "stone": [tile(((126, 126, 126), (117, 117, 117), (134, 134, 134)), s, 2) for s in range(4)],
    "water": [tile(((52, 94, 190), (60, 104, 200), (47, 86, 178)), s, 4) for s in range(4)],
    "ore": [ore(s) for s in range(4)],
}


def kind(x, z):
    w, d = L.SCENE
    if not (0 <= x < w and 0 <= z < d):
        return "grass"
    return "water" if L.WATER(x, z) else "ore" if L.ORE(int(x), int(z)) else "stone" if L.STONE(x, z) else "dirt" if L.DIRT(int(x), int(z)) else "grass"


def ground_image(fn, x0, z0, x1, z1, dark=None):
    """32 px to a tile: a tile is two by two Minecraft blocks of 16 px."""
    im = Image.new("RGB", ((x1 - x0) * 32, (z1 - z0) * 32))
    for z in range(z0 * 2, z1 * 2):
        for x in range(x0 * 2, x1 * 2):
            im.paste(TILES[fn(x / 2, z / 2)][hash_(x, z, 6) % 4], ((x - x0 * 2) * 16, (z - z0 * 2) * 16))
    if dark:                                    # brightness, 16 px to a tile, from tile 0,0
        f = Image.new("L", ((x1 - x0) * 16, (z1 - z0) * 16), 255)
        f.paste(dark, (-x0 * 16, -z0 * 16))
        if f.getextrema()[0] < 255:
            f = f.resize(im.size, Image.BILINEAR)
            im = ImageChops.multiply(im, Image.merge("RGB", (f, f, f)))
    return im


def ground_quads(lib, key, fn, x0, z0, x1, z1, step=8, dark=None):
    """Ground in chunks, so that distant ones can be minified on their own."""
    out = []
    for z in range(z0, z1, step):
        for x in range(x0, x1, step):
            a, b = min(x1, x + step), min(z1, z + step)
            ref = "%s:%d,%d,%d,%d" % (key, x, z, a, b)
            if ref not in lib.tex:
                lib.add(ref, ground_image(fn, x, z, a, b, dark))
            w, h = (a - x) * 32, (b - z) * 32
            out.append(((x * 16, 0, z * 16), (.5, 0, 0), (0, 0, .5), w, h, ref, (0, 0, w, h), False, None))
    return out


ALL = dict.fromkeys(("up", "north", "south", "east", "west"), (0, 0, 16, 16))


def block(lib, ref, lo, hi):
    if ref not in lib.tex:
        lib.add(ref, TILES[ref.split(":")[1]][0] if ref.startswith("cube:") else Image.new("RGB", (16, 16), (126, 130, 134)))
    return R.box_quads(R.IDENT, lo, hi, ALL, ref)


def cubes(lib, blocks):
    """Plain Minecraft blocks: half a tile, 8 units. Positions are in blocks."""
    out = []
    for k, (x, z), y in blocks:
        out += block(lib, "cube:" + k, (x * 8, y * 8, z * 8), (x * 8 + 8, y * 8 + 8, z * 8 + 8))
    return out


def person(lib, x=0, z=0):
    """1.8 blocks tall and .6 wide: 29 by 10 pixels. x, z in tiles, feet centred
    on that tile's north-west block."""
    out = []
    for lo, hi in (((-3, 0, -2), (3, 11, 2)), ((-5, 11, -2), (5, 22, 2)), ((-3, 22, -3), (3, 29, 3))):
        out += block(lib, "plain", tuple(a / 2 + b for a, b in zip(lo, (x * 16 + 4, 0, z * 16 + 4))), tuple(a / 2 + b for a, b in zip(hi, (x * 16 + 4, 0, z * 16 + 4))))
    return out


# ---- what a direction shows ---------------------------------------------------------
def side_file(slug, name):
    """A settings file beside the direction's code, or beside its output."""
    for d in (ROOT / "art/explore" / slug, OUT / slug):
        if (d / name).exists():
            try:
                return json.loads((d / name).read_text())
            except ValueError as e:
                raise SystemExit("%s: %s" % (d / name, e))
    return None


def groups_of(slug):
    """heroes.json, checked: [{"title", "models": [(key, shapes or None, label or None)]}]"""
    raw = side_file(slug, "heroes.json") or (None if side_file(slug, "study.json") else L.GROUPS)
    if raw is None:
        raw = [{"title": t, "models": [{"key": k, "label": lb} for lb, k in alts]} for t, alts in studies_of(slug)]
    if isinstance(raw, dict):
        raw = raw.get("groups", raw)
    if isinstance(raw, dict):                       # {"title": [keys]} is accepted too
        raw = [{"title": t, "models": m} for t, m in raw.items()]
    out = []
    for g in raw:
        items = []
        for m in g.get("models", g.get("keys", [])):
            if isinstance(m, str):
                items.append((m, None, None))
            elif isinstance(m, dict):
                items.append((m.get("key") or m["model"], m.get("shapes"), m.get("label")))
            else:
                items.append((m[0], m[1] if len(m) > 1 else None, None))
        out.append({"title": g.get("title", ""), "models": items})
    return out


def studies_of(slug):
    """study.json, checked: [(title, [(label, model key)])]"""
    raw = side_file(slug, "study.json") or []
    f = OUT / slug / "level.txt"
    if not raw and f.exists() and f.read_text().strip().lower().startswith("study"):
        found = {}                                  # no list: go by the models' names
        for m in sorted((OUT / slug / "models").glob("*.json")):
            b = base_of(m.stem)
            if b and b != m.stem:
                rest = re.sub(r"\bassembler-(?=\d)", "assembling-machine-", m.stem).replace(b, "").strip("-_")
                found.setdefault(b, []).append((rest.replace("-", " ").capitalize(), m.stem))
        return [(b.replace("-", " ").capitalize(), alts) for b, alts in found.items()]
    if isinstance(raw, dict):
        raw = raw.get("machines") or raw.get("studies") or ([raw] if "alternatives" in raw else [])
    return [(s["title"], [(a["label"], a.get("model") or a["key"]) if isinstance(a, dict) else tuple(a) for a in s["alternatives"]]) for s in raw]


def glass_of(slug, folder):
    """glass.json maps a palette material to its opacity; here by colour."""
    out, want, f = {}, side_file(slug, "glass.json") or {}, folder / "palette.json"
    if want and f.exists():
        for ms in json.loads(f.read_text()).values():
            for m, ramp in ms.items():
                if m in want:
                    out.update((tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)), round(255 * want[m])) for c in ramp)
    return out


def load(slug, ao=True):
    folder = OUT / slug / "models"
    if not folder.exists():
        raise SystemExit("no models in %s: run the direction's build.py first" % folder)
    lib = R.Library(folder, glass_of(slug, folder), ao)
    lib.groups, lib.studies = groups_of(slug), studies_of(slug)
    hatch = Image.new("RGB", (16, 16), (150, 152, 155))
    for i in range(16):
        for j in range(16):
            if (i + j) % 8 == 0:
                hatch.putpixel((i, j), (110, 112, 115))
    lib.add("x/missing", hatch)
    listed = [k for g in lib.groups for k, *_ in g["models"]]
    lib.missing = [n for n in dict.fromkeys([*HEROES, *listed]) if not lib.has(n)]
    lib.absent = [n for n in listed if n in lib.missing]    # promised, not there
    for n in lib.missing:                       # a hatched box holds its place
        w, h = HEROES[n][0] if n in HEROES else FEET.get(n, (1, 1))
        lib.models[n] = {"footprint": [w, h], "height": 14, "texture": "x/missing",
                         "parts": [{"name": "box", "boxes": [{"from": [1, 0, 1], "to": [w * 16 - 1, 4 if "belt" in n else 14, h * 16 - 1], "faces": ALL}]}]}
    lib.title, lib.pitch = title(slug)
    lib.slug, lib.kept = slug, {}
    return lib


FEET = {"locomotive": (2, 6), "cargo-wagon": (2, 5), "fluid-wagon": (2, 5), "boiler": (3, 2), "steam-engine": (3, 5), "solar-panel": (3, 3), "accumulator": (2, 2),
        "pumpjack": (3, 3), "oil-refinery": (5, 5), "radar": (3, 3), "roboport": (4, 4), "gun-turret": (2, 2), "laser-turret": (2, 2), "splitter": (2, 1), "train-stop": (2, 2)}


# ---- line-ups ---------------------------------------------------------------------
def group(lib, items):
    qs = []
    for n, at, d, sh, pose in items:
        qs += R.placed(lib.mesh(n, sh, pose), *lib.footprint(n), at, d)
    return qs


KNOWN = sorted({*HEROES, *(n for _, ks in L.FAMILIES for n in ks), *L.WORKS_KEYS}, key=len, reverse=True)


def base_of(key):
    """The machine a study's design stands for: `inserter-a`, `crane-inserter`
    and `assembler-3-glass` are an inserter, an inserter, an assembler 3."""
    k = re.sub(r"\bassembler-(?=\d)", "assembling-machine-", key)
    return next((n for n in KNOWN if k == n or k.startswith((n + "-", n + "_")) or k.endswith(("-" + n, "_" + n))), None)


def posed(lib, key, shapes=None):
    """(footprint, placements) for one hero in the line-up."""
    if shapes:
        w, h = lib.footprint(key)
        return ((w + 1) * len(shapes) - 1, h), [(key, (i * (w + 1), 0), 0, s, None) for i, s in enumerate(shapes)]
    base = key if key in L.POSED else base_of(key)
    if base in L.POSED and tuple(lib.footprint(key)) == (1, 1):
        need = {p[3] for p in L.POSED[base][1]}
        tagged = {c for p in lib.model(key)["parts"] for c in p.get("shapes", [])}
        if key in L.POSED or need <= {0} | tagged:
            return L.POSED[base][0], [(key, *p[1:]) for p in L.POSED[base][1]]
    return tuple(lib.footprint(key)), L.one(key)


def label_of(lib, key, label=None, bare=False):
    s = label or (None if bare else L.LABELS.get(key)) or key.replace("-", " ")
    return s + ("  (missing)" if key in lib.missing else "")


def mask_of(c):
    return c.getchannel("A").point(lambda v: 255 if v else 0)


def plate_iso(d, ox, oy, w, h, k):
    """The tiles a group stands on, faintly, so sizes can be counted off. The
    fine lines are Minecraft blocks, two to a tile."""
    at = lambda a, b: (ox + (a - b) * 32 * k, oy + (a + b) * 16 * k)        # noqa: E731
    for x in range(w):
        for z in range(h):
            d.polygon([at(x, z), at(x + 1, z), at(x + 1, z + 1), at(x, z + 1)], PLATE if (x + z) % 2 else PLATE2)
    for i in range(1, 2 * w, 2):
        d.line((at(i / 2, 0), at(i / 2, h)), LINE)
    for i in range(1, 2 * h, 2):
        d.line((at(0, i / 2), at(w, i / 2)), LINE)


class Cell:
    """One thing in a flowing sheet: extents left, right, up and down of its
    middle, a label, and how to draw it."""

    def __init__(self, label, box, draw, size, soft=False):
        self.label, self.draw, self.size, self.soft = label, draw, size, soft
        self.l, self.r, self.u, self.d = box
        self.close = False                      # label right under it, not on the line's common level
        need = ImageDraw.Draw(Image.new("L", (1, 1))).textlength(label, font(size)) + 10
        half = max(self.l, self.r, need / 2)
        self.l, self.r = max(self.l, need / 2), max(self.r, need / 2)
        self.w = self.l + self.r if half else 0


def iso_cell(lib, label, size, qs, k, black=False, font_=None, soft=False):
    w, h = size
    c, _, x, y = R.render(lib, R.iso(k), qs)
    cx, cy = (w - h) * 16 * k, (w + h) * 8 * k
    box = [cx - min(x, -h * 32 * k), max(x + c.width, w * 32 * k) - cx, cy - min(y, 0), max(y + c.height, (w + h) * 16 * k) - cy]

    def draw(im, X, Y):
        ox, oy = round(X - cx), round(Y - cy)
        if black:
            im.paste(BLACK, (ox + x, oy + y), mask_of(c))
        else:
            plate_iso(ImageDraw.Draw(im), ox, oy, w, h, k)
            im.paste(c.convert("RGB"), (ox + x, oy + y), mask_of(c))
    return Cell(label, box, draw, font_ or max(14, round(8 * k)), soft)


def top_cell(lib, label, size, qs, s, soft=False):
    w, h = size
    c, _, x, y = R.render(lib, R.top(s), qs)
    cx, cy = w * 8 * s, h * 8 * s

    def draw(im, X, Y):
        ox, oy, d = round(X - cx), round(Y - cy), ImageDraw.Draw(im)
        for i in range(w):
            for j in range(h):
                d.rectangle((ox + i * 16 * s, oy + j * 16 * s, ox + (i + 1) * 16 * s - 1, oy + (j + 1) * 16 * s - 1), PLATE if (i + j) % 2 else PLATE2)
        im.paste(c.convert("RGB"), (ox + x, oy + y), mask_of(c))
    return Cell(label, [cx - min(x, 0), max(x + c.width, w * 16 * s) - cx, cy - min(y, 0), max(y + c.height, h * 16 * s) - cy], draw, 20, soft)


def stack(a, b, gap=24):
    """Two cells as one, the second below the first."""
    def draw(im, X, Y):
        a.draw(im, X, Y)
        b.draw(im, X, Y + a.d + gap + b.u)
    c = Cell(a.label, [max(a.l, b.l), max(a.r, b.r), a.u, a.d + gap + b.u + b.d], draw, a.size)
    c.close = True
    return c


def flow(groups, W, bg=BG, ink=INK, soft=SOFT, gap=28, head=26):
    """Groups of cells in lines no wider than W. A group stays on one line when
    it can, and shares a line with others when they fit."""
    lines, x = [], W + 1
    for title_, cells in groups:
        full = sum(c.w + gap for c in cells)
        if not cells:
            continue
        if x + full > W and x > gap:
            lines.append([])
            x = gap
        run = []
        lines[-1].append((title_, run))
        for c in cells:
            if x + c.w + gap > W and run:
                run = []
                lines.append([(title_ + ", continued" if title_ else "", run)])
                x = gap
            run.append(c)
            x += c.w + gap
        x += gap * 2
    y, width, plan = 16, 0, []
    for ln in lines:
        cs = [c for _, run in ln for c in run]
        up, down = max(c.u for c in cs), max(c.d for c in cs)
        th = head + 22 if any(t for t, _ in ln) else 0
        x = gap
        for t, run in ln:
            x0 = x
            for c in run:
                plan.append((c, x + c.l, y + th + up, y + th + up + down + 10))
                x += c.w + gap
            if t:
                plan.append((t, x0, y, x - gap))
            x += gap * 2
        width = max(width, x - gap * 2)
        y += th + up + down + 10 + max(c.size for c in cs) + 34
    width = max(width, 900)
    im = Image.new("RGB", (math.ceil(width), math.ceil(y)), bg)
    d = ImageDraw.Draw(im)
    for c, a, b, e in plan:
        if isinstance(c, str):
            d.line((a, b + head + 8, max(e, a + d.textlength(c, font(head))), b + head + 8), soft, 2)
            text(im, (a, b), c, head, ink)
    for c, a, b, e in plan:
        if not isinstance(c, str):
            c.draw(im, a, b)
            text(im, (a + (c.r - c.l) / 2, b + c.d + 8 if c.close else e), c.label, c.size, soft if c.soft else ink, "ma")
    return im


def heroes(lib):
    for g in lib.groups:
        yield g["title"], [(label_of(lib, k, lb), *posed(lib, k, sh)) for k, sh, lb in g["models"]]


def count(lib):
    return sum(len(g["models"]) for g in lib.groups)


def refs(lib, k):
    """A plain block, a player and a doorway-high stack, for size."""
    return "For size", [iso_cell(lib, "one block", (1, 1), block(lib, "plain", (0, 0, 0), (8, 8, 8)), k, soft=True),
                        iso_cell(lib, "a player", (1, 1), person(lib, .25, .25), k, soft=True)]


def lineup(lib, k=None, W=3800):
    k = k or (3 if count(lib) <= 26 else 2)
    return flow([(t, [iso_cell(lib, lb, size, group(lib, items), k) for lb, size, items in g]) for t, g in heroes(lib)] + [refs(lib, k)], W)


FAR = 1080 / 2 / .7002 / 30 / 16                # iso scale of a block 30 blocks away on a 1080-line screen


def silhouettes(lib, k=2, far=True, W=2500):
    hs = [(t, [(lb, size, group(lib, items)) for lb, size, items in g]) for t, g in heroes(lib)]
    a = flow([(t, [iso_cell(lib, lb, size, qs, k, True) for lb, size, qs in g]) for t, g in hs], W, PAPER)
    if not far:
        return a
    b = flow([("", [iso_cell(lib, "", size, qs, FAR, True) for _, g in hs for _, size, qs in g])], a.width, PAPER)
    im = Image.new("RGB", (max(a.width, b.width), a.height + b.height + 50), PAPER)
    im.paste(a, (0, 0)), im.paste(b, (0, a.height + 50))
    ImageDraw.Draw(im).line((24, a.height + 4, im.width - 24, a.height + 4), (190, 192, 194), 2)
    text(im, (24, a.height + 16), "The same shapes at the size they appear from thirty blocks away on a 1080p screen.", 20, SOFT)
    return im


def top(lib, s=None, W=3000):
    s = s or (6 if count(lib) <= 26 else 4)
    return flow([(t, [top_cell(lib, lb, size, group(lib, items), s) for lb, size, items in g]) for t, g in heroes(lib)]
                + [("For size", [top_cell(lib, "a player", (1, 1), person(lib, .25, .25), s, True)])], W)


def tiers(lib, k=3, s=4, W=3800):
    out = []
    for t, keys in L.FAMILIES:
        have = [n for n in keys if n not in lib.missing and lib.has(n)]
        if len(have) < 2:
            continue
        cells = []
        for n in have:
            size, items = ((3, 1), [(n, (i, 0), 4, 0, None) for i in range(3)]) if n.endswith("transport-belt") else (tuple(lib.footprint(n)), L.one(n))
            qs = group(lib, items)
            cells.append(stack(iso_cell(lib, label_of(lib, n, bare=True), size, qs, k), top_cell(lib, "", size, qs, s)))
        out.append((t[0].upper() + t[1:], cells))
    if not out:
        im = Image.new("RGB", (900, 120), BG)
        text(im, (24, 40), "No family here has two members yet.", 22)
        return im
    return flow(out, W)


# ---- scenes -------------------------------------------------------------------------
def contact(lib, items, w, d, cubes_=()):
    """Smooth-light darkening of the ground beside whatever stands on it."""
    if not lib.ao:
        return None
    im = Image.new("L", (w * 16, d * 16))
    for n, at, dr, sh, pose in items:
        lib.mesh(n, sh, pose)
        m = lib.low.get((n, sh, tuple(sorted(pose.items())) if pose else None))
        if m is None:
            continue
        fw, fh = lib.footprint(n)
        if (dr // 4) % 2:
            fw, fh = fh, fw
        if dr:
            m = m.rotate(-dr * 22.5, expand=True)
        x, y = round((at[0] + fw / 2) * 16 - m.width / 2), round((at[1] + fh / 2) * 16 - m.height / 2)
        box = (x, y, x + m.width, y + m.height)
        im.paste(ImageChops.lighter(im.crop(box), m), box[:2])
    for _, (x, z), y in cubes_:
        if not y:
            im.paste(255, (x * 8, z * 8, x * 8 + 8, z * 8 + 8))
    return im.filter(ImageFilter.BoxBlur(R.Solid.REACH)).point([round(255 * (1 - R.Solid.DEPTH * v / 255)) for v in range(256)])


class Place:
    """A piece of ground with things on it, seen from anywhere."""

    def __init__(self, lib, key, size, kind_, items, people=(), blocks=()):
        self.lib, self.key, self.size, self.kind, self.items = lib, key, size, kind_, items
        self.dark = contact(lib, items, *size, blocks)
        self.extra = cubes(lib, blocks) + [q for p in people for q in person(lib, *p)]

    def iso(self, k=2):
        (w, d), lib = self.size, self.lib
        up = 60                                 # room for whatever is tall at the back
        for n, (x, z), *_ in self.items:
            m = lib.model(n)
            up = max(up, math.ceil(4 * m["height"] * 16 / m.get("pixels_per_block", 16) - 2 * (x + z) * 16) + 30)
        cam = R.iso(k).to(d * 32 * k + 20, up * k // 2)
        c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up * k // 2 + 20)
        c.quads(lib, cam, ground_quads(lib, self.key, self.kind, 0, 0, w, d, dark=self.dark) + self.extra)
        for n, at, dr, sh, pose in self.items:
            R.place(c, lib, cam, n, at, dr, sh, pose, exact=True)
        return c.image(BG)

    def eye(self, spec, w=1920, h=1080, reach=48):
        lib, (sw, sd) = self.lib, self.size
        spec = {"fov": 70, **spec}
        c = R.Canvas(w, h, (*SKY, 255), persp=True)
        qs = group(lib, self.items) + self.extra + ground_quads(lib, self.key + "e", self.kind, -reach, -reach, sw + reach, sd + reach, dark=self.dark)
        return c.quads(lib, R.Eye(w, h, **spec), qs).image()


def small_factory(lib):
    if "factory" not in lib.kept:
        lib.kept["factory"] = Place(lib, "g", L.SCENE, kind, L.factory(), L.PEOPLE, L.CUBES)
    return lib.kept["factory"]


def scene_iso(lib, k=2):
    return small_factory(lib).iso(k)


def scene_eye(lib, w=1920, h=1080):
    return small_factory(lib).eye(L.EYE, w, h)


def scene_foot(lib, w=1920, h=1080):
    at = lambda v: v + 14           # the scene is laid out round 0,0; ground starts at 0      # noqa: E731
    items = [(n, (at(x), at(z)), d, s, p) for n, (x, z), d, s, p in L.FOOT]
    person_ = tuple(map(at, L.FOOT_PERSON))
    p = L.FOOT_EYE["pos"]
    spec = {**L.FOOT_EYE, "pos": (p[0] + 14 * 16, p[1], p[2] + 14 * 16)}
    return Place(lib, "foot", (30, 24), lambda x, z: "stone" if 9 <= x < 23 and 13 <= z < 18 else "grass", items, [person_]).eye(spec, w, h)


# ---- the works ------------------------------------------------------------------------
def works_kind(x, z):
    return "water" if L.W_WATER(x, z) else "stone" if L.W_STONE(x, z) else "dirt" if L.W_DIRT(x, z) else "grass"


def has_works(lib):
    return sum(lib.has(n) and n not in lib.missing for n in L.WORKS_KEYS) >= 4


def works(lib):
    if "works" not in lib.kept:
        items, corners = L.works(lambda n: lib.has(n) and n not in lib.missing)
        items = [i for i in items] + (track(lib, 0, L.TRACK_Z, L.WORKS[0]) if any(n == "locomotive" for n, *_ in items) else [])
        lib.kept["works"] = Place(lib, "w", L.WORKS, works_kind, items, L.W_PEOPLE, L.W_CUBES), corners
    return lib.kept["works"]


def track(lib, x0, z, n):
    """Straight track running east: the direction's own two-by-two rail if it has
    one, else its rail and sleeper pieces, else plain grey bars."""
    for key in ("straight-rail", "rail"):
        if lib.has(key):
            w, h = lib.footprint(key)
            return [(key, (x, z), 4, 0, None) for x in range(x0, x0 + n, h)]
    if lib.has("kit-rail") and lib.has("kit-sleeper"):
        w, h = lib.footprint("kit-sleeper")
        return [("kit-rail", (x, z + .5 + s * 9 / 16), 4, 0, None) for x in range(x0, x0 + n) for s in (-1, 1)] \
            + [("kit-sleeper", (x0 + (i + .5) * .625 - h / 2, z + 1 - w / 2), 4, 0, None) for i in range(int(n / .625))]
    lib.models["x-rail"] = {"footprint": [2, 1], "height": 3, "texture": "x/missing", "parts": [{"name": "r", "boxes": [
        {"from": [a, 0, 0], "to": [b, h, c], "faces": {"up": [0, 0, 2, 2], "west": [0, 0, 2, 2], "east": [0, 0, 2, 2], "south": [0, 0, 2, 2]}}
        for a, b, h, c in ((1, 31, 1, 6), (6, 8, 3, 16), (24, 26, 3, 16))]}]}
    lib.missing.append("x-rail")
    return [("x-rail", (x, z), 4, 0, None) for x in range(x0, x0 + n)]


def scene_works(lib, k=2):
    return works(lib)[0].iso(k)


def scene_works_eye(lib, w=1280, h=720):
    p, corners = works(lib)
    cols, G = 2, 16
    im = Image.new("RGB", (w * cols + G, -(-len(corners) // cols) * (h + 44)), BG)
    for i, (name, spec) in enumerate(corners):
        x, y = i % cols * (w + G), i // cols * (h + 44)
        text(im, (x + 12, y + 8), name, 24)
        spec = {**spec, "pos": (spec["pos"][0] * 16, 1.6 * 8, spec["pos"][1] * 16)}
        im.paste(p.eye(spec, w, h), (x, y + 44))
    return im


# ---- the yard -------------------------------------------------------------------------
def yard_kind(x, z):
    return "ore" if L.Y_ORE(int(x), int(z)) else "stone" if L.Y_STONE(x, z) else "grass"


def has_yard(lib):
    return any(lib.has(n) and n not in lib.missing for n in L.YARD_KEYS)


def yard(lib):
    if "yard" not in lib.kept:
        ok = lambda n: lib.has(n) and n not in lib.missing                                 # noqa: E731
        items = L.yard(ok)
        items += track(lib, 0, L.Y_TRACK, L.YARD[0]) if ok("locomotive") else []
        lib.kept["yard"] = Place(lib, "y", L.YARD, yard_kind, items, L.Y_PEOPLE)
    return lib.kept["yard"]


def scene_yard(lib, k=2):
    return yard(lib).iso(k)


def scene_yard_eye(lib, w=1280, h=720):
    p, cols, G = yard(lib), 2, 16
    im = Image.new("RGB", (w * cols + G, -(-len(L.Y_EYES) // cols) * (h + 44)), BG)
    for i, (name, spec) in enumerate(L.Y_EYES):
        x, y = i % cols * (w + G), i // cols * (h + 44)
        text(im, (x + 12, y + 8), name, 24)
        spec = {**spec, "pos": (spec["pos"][0] * 16, 1.6 * 8, spec["pos"][1] * 16)}
        im.paste(p.eye(spec, w, h), (x, y + 44))
    return im


# ---- the field ----------------------------------------------------------------------------
def field_kind(x, z):
    x, z = int(x), int(z)
    return "stone" if x % 40 >= 36 else "dirt" if z % 13 in (3, 6, 10, 12) and hash_(x // 3, z, 8) % 4 == 0 else "grass"


def field(lib, cam, tile, up=0):
    """The whole field on one canvas: the cell is drawn once and laid down
    twelve times. `tile` is the canvas position of a tile corner."""
    (w, d), (nx, nz) = L.CELL, L.REPEAT
    items = L.field_cell()
    if "field" not in lib.kept:
        lib.kept["field"] = contact(lib, items, w, d)
    g = ground_quads(lib, "f", field_kind, 0, 0, w, d, 80, lib.kept["field"])
    x0, y0, x1, y1 = R.bounds(cam, g)
    cell = R.Canvas(x1 - x0, y1 - y0 + 2 * up)
    at = cam.to(-x0, up - y0)
    cell.quads(lib, at, g)
    for n, p, dr, sh, pose in items:
        R.place(cell, lib, at, n, p, dr, sh, pose)
    cell.settle()
    spr = cell.col, cell.z, x0, y0 - up
    if tile is None:
        return cell
    X0, Y0, X1, Y1 = R.bounds(cam, [((0, 0, 0), (1, 0, 0), (0, 0, 1), w * nx * 16, d * nz * 16)])
    c = R.Canvas(X1 - X0, Y1 - Y0 + up)
    for i in range(nx):
        for j in range(nz):
            p = (i * w * 16, 0, j * d * 16)
            x, y = cam.at(p)
            c.sprite(spr, round(x) - X0, round(y) - Y0 + up, R.dot(cam.m[2], p))
    return c


def scale_high(lib):
    whole = field(lib, R.top(1.5), True).image(GRASS).reduce(2)
    near = field(lib, R.top(3), None).image(GRASS).reduce(2)
    im = Image.new("RGB", (whole.width, near.height + whole.height + 120), BG)
    text(im, (24, 30), "One cell of the field: 80 by 26 tiles, 96 machines, 464 belts", 20, INK, "lm")
    im.paste(near, (0, 60))
    text(im, (24, near.height + 90), "The whole field: twelve of those cells, 160 by 156 tiles, from high above", 20, INK, "lm")
    im.paste(whole, (0, near.height + 120))
    return im


def scale_oblique(lib):
    c = field(lib, R.oblique(8), True, up=96)
    return c.image(GRASS).reduce(2), c.night(GRASS).reduce(2)


# ---- palette ------------------------------------------------------------------------
def palette(lib, W=1400):
    f = lib.dir / "palette.json"
    roles = json.loads(f.read_text()) if f.exists() else {}
    sw, gap, x0 = 58, 14, 40
    pos, y = [], 24
    for role, ms in roles.items():
        pos.append((role, None, x0, y))
        x, y = x0, y + 40
        for m, ramp in ms.items():
            w = max(len(ramp) * sw, 130) + 28
            if x + w > W and x > x0:
                x, y = x0, y + sw + 58
            pos.append((m, ramp, x, y))
            x += w
        y += sw + 66
    im = Image.new("RGB", (W, y + gap), BG)
    d = ImageDraw.Draw(im)
    for name, ramp, x, y in pos:
        if ramp is None:
            text(im, (x, y), name, 24)
            continue
        for i, c in enumerate(ramp):
            d.rectangle((x + i * sw, y, x + i * sw + sw - 1, y + sw - 1), c)
        text(im, (x, y + sw + 5), name, 16, INK, width=max(130, len(ramp) * sw))
        text(im, (x, y + sw + 24), " ".join(c.lstrip("#") for c in ramp), 12, SOFT, width=max(130, len(ramp) * sw))
    return im


# ---- summary board ------------------------------------------------------------------
def fit(im, w):
    return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS if im.width > w else Image.NEAREST)


def board(lib, made):
    W, M, G = 2400, 40, 24
    full = W - 2 * M
    pitch = wrap(lib.pitch, 24, full)[:3]
    out, y = [], 100 + 32 * len(pitch) + 16

    def row(ims):
        nonlocal y
        x = M + (full - sum(i.width for i, _ in ims) - G * (len(ims) - 1)) // 2
        for im, cap in ims:
            out.append((im, cap, x, y))
            x += im.width + G
        y += 28 + max(i.height for i, _ in ims) + G

    def pair(a, ca, b, cb):
        """Two pictures at one height, filling the width."""
        ra, rb = a.width / a.height, b.width / b.height
        wa = round((full - G) * ra / (ra + rb))
        row([(fit(a, wa), ca), (fit(b, full - G - wa), cb)])
    row([(fit(made("lineup"), full), "Line-up")])
    if not lib.studies or not lib.missing:
        pair(made("scene-foot"), "At the foot of an assembler", made("scene-eye"), "From eye level, along the belt")
        pair(made("scene-iso"), "A small factory", silhouettes(lib, 1, far=False, W=1500), "Silhouettes")
    if has_works(lib):
        pair(made("scene-works"), "The works", made("scene-works-eye"), "The works at eye level")
    if not lib.studies or not lib.missing:
        hi, ob, ni = made("scale-high"), made("scale-oblique"), made("scale-night")
        w = (full - 2 * G) // 3
        hi = hi.crop((0, hi.height - 1872, hi.width, hi.height))
        h = round(1872 * w / 1920)
        crop = lambda im: (lambda f: f.crop(((f.width - w) // 2, (f.height - h) // 2, (f.width - w) // 2 + w, (f.height - h) // 2 + h)))(im.resize((round(im.width * h / im.height), h), Image.BOX))     # noqa: E731
        row([(fit(hi, w), "1,150 machines and 5,600 belts from straight above"), (crop(ob), "The same field from an angle"), (crop(ni), "The same at night")])
    im = Image.new("RGB", (W, y + 8), BG)
    text(im, (M, 30), lib.title, 48, width=full)
    for i, ln in enumerate(pitch):
        text(im, (M, 100 + 32 * i), ln, 24)
    for p, cap, x, b in out:
        text(im, (x, b), cap, 18, SOFT)
        im.paste(p, (x, b + 28))
    return im


# ---- one machine at a time ----------------------------------------------------------------
def machine_iso(lib, key, shapes=None, target=700):
    """Large, from the south-east, on its tiles, texels a whole number of pixels."""
    (w, h), items = posed(lib, key, shapes)
    c = iso_cell(lib, "", (w, h), group(lib, items), max(1, round(target / ((w + h) * 32))))
    im = Image.new("RGB", (math.ceil(c.l + c.r) + 20, math.ceil(c.u + c.d) + 20), BG)
    c.draw(im, c.l + 10, c.u + 10)
    return im


def tallness(lib, key, shapes=None):
    return max(lib.model(n)["height"] * 16 / lib.model(n).get("pixels_per_block", 16) for n, *_ in posed(lib, key, shapes)[1])


def machine_eye(lib, key, shapes=None, w=760, h=540, near=1.0, tall=None):
    """What a player sees standing a few blocks from its south-east corner."""
    (fw, fh), items = posed(lib, key, shapes)
    tall = tall or tallness(lib, key, shapes)
    m = max(fw, fh)
    at = [(n, (x + 8, z + 8), d, s, p) for n, (x, z), d, s, p in items]
    # step back until its top, its foot and both its sides are in view
    dist, deg = m * 8 + 14, lambda a, b: math.degrees(math.atan2(a, max(b, 1)))         # noqa: E731
    while deg(tall - 12.8, dist - m * 2) + deg(12.8, dist - m * 8) > 60 or deg(m * 10.5, dist - m * 4) > 41:
        dist += 1
    up = (deg(tall - 12.8, dist - m * 2) - deg(12.8, dist - m * 8)) / 2
    dist *= near
    a = math.radians(28)
    cx, cz = (8 + fw / 2) * 16, (8 + fh / 2) * 16
    pos = cx + dist * math.sin(a), 1.6 * 8, cz + dist * math.cos(a)
    who = (8 + .3, 8 + fh + .1) if m > 1 else (8 - .95, 8 + .25)             # in front of the south face, at its west end
    return Place(lib, "m%d,%d,%s" % (fw, fh, key), (fw + 16, fh + 16), lambda x, z: "grass", at, [who]).eye(dict(pos=pos, yaw=-28, pitch=up), w, h, 32)


def machine_tiles(specs, W=800):
    """[(lib, key, name, note)] -> [(heading, picture, eye picture)], every one
    at the same scale and from the same two cameras."""
    pics = [machine_iso(lib, k) if lib.has(k) else None for lib, k, *_ in specs]
    shrink = min([1.0] + [W / p.width for p in pics if p])
    tall = max([1] + [tallness(lib, k) for lib, k, *_ in specs if lib.has(k)])
    out = []
    for (lib, k, name, note), p in zip(specs, pics):
        head = Image.new("RGB", (W, 76), BG)
        text(head, (8, 6), name + ("" if p else "  (missing)"), 30, INK, width=W - 16)
        text(head, (8, 44), note, 19, SOFT, width=W - 16)
        if p and shrink < 1:
            p = p.resize((round(p.width * shrink), round(p.height * shrink)), Image.LANCZOS)
        out.append((head, p or Image.new("RGB", (W // 2, 200), PLATE), machine_eye(lib, k, None, W - 20, 540, tall=tall) if p else Image.new("RGB", (W - 20, 540), PLATE)))
    return out


def tile_grid(tiles, cols, W=800, G=24):
    """Machine tiles in rows, pictures standing on a common line."""
    rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    hs = [(max(t[1].height for t in r), r) for r in rows]
    im = Image.new("RGB", (G + min(cols, max(1, len(tiles))) * (W + G), sum(76 + h + 540 + 60 for h, _ in hs)), BG)
    y = 10
    for h, r in hs:
        for i, (head, a, e) in enumerate(r):
            x = G + i * (W + G)
            im.paste(head, (x, y)), im.paste(a, (x + (W - a.width) // 2, y + 76 + h - a.height)), im.paste(e, (x + 10, y + 76 + h + 10))
        y += 76 + h + 540 + 60
    return im


def study(lib):
    """Every alternative of every studied machine side by side, one row a machine."""
    ims = []
    for t, alts in lib.studies:
        g = tile_grid(machine_tiles([(lib, k, lb, "") for lb, k in alts]), min(4, len(alts)))
        ims.append((t, g))
    im = Image.new("RGB", (max(900, *(g.width for _, g in ims)), sum(g.height + 70 for _, g in ims)), BG)
    y = 0
    for t, g in ims:
        text(im, (24, y + 16), t, 36)
        ImageDraw.Draw(im).line((24, y + 62, im.width - 24, y + 62), SOFT, 2)
        im.paste(g, (0, y + 70))
        y += g.height + 70
    return im


FACTORY = ("scene-iso", "scene-eye", "scene-foot", "scale-high", "scale-oblique", "scale-night")
SHEETS = {
    "study": (study, "Alternative designs of the same machine, large and at a player's eye level. The grey figure is a player."),
    "lineup": (lineup, "Every machine at one scale, from the south-east. A pale tile is one factory tile, two Minecraft blocks across; thin lines are blocks."),
    "silhouettes": (silhouettes, "The same line-up as flat shapes. No two families should be confusable."),
    "top": (top, "The line-up from directly above, north up."),
    "tiers": (tiers, "Steps within a family, from an angle and from above."),
    "scene-iso": (scene_iso, "One small factory, the same for every direction. Small grey and brown cubes are single blocks; grey figures are players."),
    "scene-eye": (scene_eye, "The same factory from a player's eyes, 1.6 blocks up, looking along the plate belt."),
    "scene-foot": (scene_foot, "Standing at the foot of an assembling machine, looking up. The grey figure is a player."),
    "scene-works": (scene_works, "The works: rail, power, refining, defence, robots. Small cubes are single blocks; grey figures are players."),
    "scene-works-eye": (scene_works_eye, "Each corner of the works from a player's eyes, 1.6 blocks up."),
    "scene-yard": (scene_yard, "The yard: a mine, smelters, a refinery, the lab and beacon, and a train on rails. Grey figures are players."),
    "scene-yard-eye": (scene_yard_eye, "The yard from a player's eyes, 1.6 blocks up."),
    "scale-high": (scale_high, "The large-scale test, from straight above."),
    "scale-oblique": (None, "The large-scale test from a high angle: 160 by 156 tiles, about 1,150 machines."),
    "scale-night": (None, "The same view at night: only light-giving pixels keep their brightness."),
    "palette": (palette, "The declared palette, by role."),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("sheets", nargs="*", help=", ".join(SHEETS) + ", page, version (version only when named)")
    ap.add_argument("--model", action="append", default=[])
    ap.add_argument("--shape", type=int, default=0)
    ap.add_argument("--no-ao", action="store_true", help="flat light, as round one drew it")
    a = ap.parse_args()
    bad = set(a.sheets) - set(SHEETS) - {"page", "version"}
    if bad:
        ap.error("no such sheet: " + ", ".join(bad))
    lib = load(a.slug, not a.no_ao)
    out = OUT / a.slug / "sheets"
    out.mkdir(parents=True, exist_ok=True)
    for n in a.model:
        if not lib.has(n):
            raise SystemExit("no model called %s in %s" % (n, lib.dir))
        save(model_card(lib, n, a.shape), out / ("model-%s.png" % n))
        print(out / ("model-%s.png" % n))
    if a.model:
        return
    gone = lib.absent if lib.studies else lib.missing
    if gone:
        print("missing, drawn as hatched boxes: " + ", ".join(gone))
    want = a.sheets or [n for n in SHEETS if (n != "study" or lib.studies) and (n not in FACTORY or not lib.studies or not lib.missing)
                        and ("works" not in n or has_works(lib)) and ("yard" not in n or has_yard(lib))]
    if not a.sheets:                            # a sheet this direction no longer earns goes away
        for n in SHEETS:
            if n not in want:
                (out / (n + ".png")).unlink(missing_ok=True)
    raw = {}

    def made(name):
        """The sheet without its heading, drawn once."""
        if name not in raw:
            t = time.time()
            if name in ("scale-oblique", "scale-night"):
                raw["scale-oblique"], raw["scale-night"] = scale_oblique(lib)
            else:
                raw[name] = SHEETS[name][0](lib)
            print("%-16s %.1fs" % (name, time.time() - t), flush=True)
        return raw[name]
    t0 = time.time()
    for n in SHEETS:
        if n in want:
            save(headed(made(n), lib.title, SHEETS[n][1]), out / (n + ".png"))
    if not a.sheets or "page" in a.sheets:
        save(board(lib, made), out / "page.png")
    if "version" in a.sheets:
        import version                          # it imports this module, so not at the top
        version.write(lib, made, out)
    print("%.1fs -> %s" % (time.time() - t0, out))


def model_card(lib, name, shape=0):
    """For work in progress: the four corners, the top, the front, and the
    machine as a player meets it."""
    w, h = lib.footprint(name)
    k = max(1, round(760 / ((w + h) * 32)))
    ims = [R.render(lib, R.iso(k), R.placed(lib.mesh(name, shape), w, h, (0, 0), d))[0] for d in (0, 4, 8, 12)]
    s = max(2, round(640 / (max(w, h) * 32))) * 2
    ims.append(R.render(lib, R.top(s), lib.mesh(name, shape))[0])
    ims.append(R.render(lib, R.Ortho((s, 0, 0), (0, -s, 0), (0, 0, 1)), lib.mesh(name, shape))[0])
    caps = ["from the south-east", "from the north-east", "from the north-west", "from the south-west", "top", "front (south)", "at eye level, with a player", "closer"]
    cw, ch = max(620, *(i.width + 40 for i in ims)), max(500, *(i.height + 60 for i in ims))
    ims += [machine_eye(lib, name, [shape], cw - 20, ch - 60), machine_eye(lib, name, [shape], cw - 20, ch - 60, .72)]
    im = Image.new("RGB", (cw * 4, ch * 2), BG)
    for i, (c, cap) in enumerate(zip(ims, caps)):
        x, y = i % 4 * cw, i // 4 * ch
        p = (x + (cw - c.width) // 2, y + 20 + (ch - 60 - c.height) // 2)
        im.paste(c.convert("RGB"), p, mask_of(c) if c.mode == "RGBA" else None)
        text(im, (x + cw / 2, y + ch - 32), cap, 18, SOFT, "ma")
    m = lib.model(name)
    b = m["height"] / m.get("pixels_per_block", 16) * 2
    return headed(im, name, "shape %d, %d by %d tiles (%d by %d blocks), %.1f blocks tall" % (shape, w, h, w * 2, h * 2, b))


if __name__ == "__main__":
    main()
