#!/usr/bin/env python3
"""Draw a direction's sheets from its exported models.

    python3 art/explore/_shared/present.py <slug>                 every sheet
    python3 art/explore/_shared/present.py <slug> lineup tiers    only these
    python3 art/explore/_shared/present.py <slug> --model lab     one model, large, all round

Reads local/art-directions/<slug>/models, writes .../<slug>/sheets.
"""
import argparse
import json
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L                                              # noqa: E402
import render as R                                              # noqa: E402
from kit.heroes import HEROES, OUT, title                       # noqa: E402
from kit.paint import hash_                                     # noqa: E402

BG, PLATE, PLATE2, INK, SOFT = (182, 186, 189), (170, 174, 177), (164, 168, 171), (28, 30, 32), (84, 88, 92)
PAPER, BLACK, SKY = (232, 233, 234), (18, 19, 20), (150, 186, 232)
GRASS = (109, 148, 71)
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
    return "water" if L.WATER(x, z) else "ore" if L.ORE(x, z) else "stone" if L.STONE(x, z) else "dirt" if L.DIRT(x, z) else "grass"


def ground_image(fn, x0, z0, x1, z1):
    im = Image.new("RGB", ((x1 - x0) * 16, (z1 - z0) * 16))
    for z in range(z0, z1):
        for x in range(x0, x1):
            im.paste(TILES[fn(x, z)][hash_(x, z, 6) % 4], ((x - x0) * 16, (z - z0) * 16))
    return im


def ground_quads(lib, key, fn, x0, z0, x1, z1, step=8):
    """Ground in chunks, so that distant ones can be minified on their own."""
    out = []
    for z in range(z0, z1, step):
        for x in range(x0, x1, step):
            a, b = min(x1, x + step), min(z1, z + step)
            ref = "%s:%d,%d,%d,%d" % (key, x, z, a, b)
            if ref not in lib.tex:
                lib.add(ref, ground_image(fn, x, z, a, b))
            w, h = (a - x) * 16, (b - z) * 16
            out.append(((x * 16, 0, z * 16), (1, 0, 0), (0, 0, 1), w, h, ref, (0, 0, w, h), False))
    return out


ALL = dict.fromkeys(("up", "north", "south", "east", "west"), (0, 0, 16, 16))


def block(lib, ref, lo, hi):
    if ref not in lib.tex:
        lib.add(ref, TILES[ref.split(":")[1]][0] if ref.startswith("cube:") else Image.new("RGB", (16, 16), (126, 130, 134)))
    return R.box_quads(R.IDENT, lo, hi, ALL, ref)


def cubes(lib):
    out = []
    for k, (x, z), y in L.CUBES:
        out += block(lib, "cube:" + k, (x * 16, y * 16, z * 16), (x * 16 + 16, y * 16 + 16, z * 16 + 16))
    return out


def person(lib, x=0, z=0):
    out = []
    for lo, hi in (((4, 0, 6), (12, 11, 10)), ((1, 11, 6), (15, 22, 10)), ((5, 22, 5), (12, 29, 11))):
        out += block(lib, "plain", tuple(a + b for a, b in zip(lo, (x, 0, z))), tuple(a + b for a, b in zip(hi, (x, 0, z))))
    return out


def load(slug):
    folder = OUT / slug / "models"
    if not folder.exists():
        raise SystemExit("no models in %s: run the direction's build.py first" % folder)
    lib = R.Library(folder)
    lib.missing = [n for n in HEROES if not lib.has(n)]
    hatch = Image.new("RGB", (16, 16), (150, 152, 155))
    for i in range(16):
        for j in range(16):
            if (i + j) % 8 == 0:
                hatch.putpixel((i, j), (110, 112, 115))
    lib.add("x/missing", hatch)
    for n in lib.missing:                       # a hatched box holds its place
        w, h = HEROES[n][0]
        lib.models[n] = {"footprint": [w, h], "height": 14, "texture": "x/missing",
                         "parts": [{"name": "box", "boxes": [{"from": [1, 0, 1], "to": [w * 16 - 1, 4 if "belt" in n else 14, h * 16 - 1], "faces": ALL}]}]}
    lib.title, lib.pitch = title(slug)
    lib.slug = slug
    return lib


# ---- line-ups ---------------------------------------------------------------------
def group(lib, items):
    qs = []
    for n, at, d, sh, pose in items:
        qs += R.placed(lib.mesh(n, sh, pose), *lib.footprint(n), at, d)
    return qs


def plate_iso(d, cx, cy, w, h, k):
    """The tiles a group stands on, faintly, so sizes can be counted off."""
    ox, oy = cx - (w - h) * 16 * k, cy - (w + h) * 8 * k
    for x in range(w):
        for z in range(h):
            p = [(ox + (a - b) * 32 * k, oy + (a + b) * 16 * k) for a, b in ((x, z), (x + 1, z), (x + 1, z + 1), (x, z + 1))]
            d.polygon(p, PLATE if (x + z) % 2 else PLATE2)
    return round(ox), round(oy)


def rows_iso(k):
    """Cell centres for the line-up at scale k: [(item, cx, cy, w)], size."""
    out, y, W, i = [], 0, 0, 0
    for n in L.ROWS:
        x = 16 * k
        for it in L.LINEUP[i:i + n]:
            w = max(190 / 2, (it[1][0] + it[1][1]) * 32 + (48 if "inserter" in it[0] else 0)) * k + 10 * k
            out.append((it, x + w / 2, y + (136 + 48) * k, w))
            x += w
        W, i, y = max(W, x + 16 * k), i + n, y + (136 + 96 + 24) * k
    return out, (round(W), round(y + 10 * k))


def missing(lib, items):
    return "  (missing)" if any(n in lib.missing for n, *_ in items) else ""


def lineup(lib, k=2, refs=True):
    cells, size = rows_iso(k)
    im = Image.new("RGB", size, BG)
    d = ImageDraw.Draw(im)
    for (label, (w, h), items), cx, cy, cw in cells:
        o = plate_iso(d, cx, cy, w, h, k)
        c, _, x, y = R.render(lib, R.iso(k), group(lib, items))
        im.paste(c.convert("RGB"), (o[0] + x, o[1] + y), c.getchannel("A").point(lambda v: 255 if v else 0))
        text(im, (cx, cy + 60 * k), label + missing(lib, items), max(13, 10 * k), INK, "ma", cw - 4)
    if refs:                                    # a plain block and a player, for size
        cx = cells[-1][1] + cells[-1][3] / 2 + 80 * k
        cy = cells[-1][2]
        for qs, lb in ((block(lib, "plain", (0, 0, 0), (16, 16, 16)), "one block"), (person(lib), "a player")):
            o = plate_iso(d, cx, cy, 1, 1, k)
            c, _, x, y = R.render(lib, R.iso(k), qs)
            im.paste(c.convert("RGB"), (o[0] + x, o[1] + y), c)
            text(im, (cx, cy + 60 * k), lb, max(13, 10 * k), SOFT, "ma")
            cx += 90 * k
    return im


FAR = 1080 / 2 / .7002 / 30 / 32                # iso scale of a block 30 blocks away on a 1080-line screen


def silhouettes(lib, k=2, far=True):
    cells, (W, H) = rows_iso(k)
    im = Image.new("RGB", (W, H + (400 if far else 0)), PAPER)
    small = [max(60, (w + h) * 32 * FAR) + 40 for (_, (w, h), _), *_ in cells]
    x, y = 24, H + 140
    for i, ((label, (w, h), items), cx, cy, cw) in enumerate(cells):
        if i == 10:
            x, y = 24, y + 175
        qs = group(lib, items)
        a = R.render(lib, R.iso(k), qs)
        ox, oy = round(cx - (w - h) * 16 * k), round(cy - (w + h) * 8 * k)
        im.paste(BLACK, (ox + a[2], oy + a[3]), a[0].getchannel("A").point(lambda v: 255 if v else 0))
        text(im, (cx, cy + 60 * k), label, max(12, 10 * k), SOFT, "ma", cw - 4)
        if far:
            a = R.render(lib, R.iso(FAR), qs)
            im.paste(BLACK, (round(x + small[i] / 2 - (w - h) * 16 * FAR) + a[2], round(y - (w + h) * 8 * FAR) + a[3]), a[0].getchannel("A").point(lambda v: 255 if v else 0))
        x += small[i]
    if far:
        ImageDraw.Draw(im).line((24, H + 4, W - 24, H + 4), (190, 192, 194), 2)
        text(im, (24, H + 372), "The same shapes at the size they appear from thirty blocks away on a 1080p screen.", 18, SOFT)
    return im


def top_group(im, lib, items, x, y, w, h, s):
    d = ImageDraw.Draw(im)
    for i in range(w):
        for j in range(h):
            d.rectangle((x + i * 16 * s, y + j * 16 * s, x + (i + 1) * 16 * s - 1, y + (j + 1) * 16 * s - 1), PLATE if (i + j) % 2 else PLATE2)
    c, _, a, b = R.render(lib, R.top(s), group(lib, items))
    im.paste(c.convert("RGB"), (x + a, y + b), c.getchannel("A").point(lambda v: 255 if v else 0))


def top(lib, s=4):
    cell = lambda it: max(150, it[1][0] * 16 * s + 40)         # noqa: E731
    rows, i = [], 0
    for n in L.ROWS:
        rows.append(L.LINEUP[i:i + n])
        i += n
    W = max(sum(map(cell, r)) for r in rows) + 60
    rh = 3 * 16 * s + 100
    im = Image.new("RGB", (W, rh * 3 + 20), BG)
    for j, r in enumerate(rows):
        x = 30
        for it in r:
            w, h = it[1]
            top_group(im, lib, it[2], x + (cell(it) - w * 16 * s) // 2, j * rh + 36 + (3 - h) * 8 * s, w, h, s)
            text(im, (x + cell(it) / 2, j * rh + 36 + 48 * s + 26), it[0] + missing(lib, it[2]), 17, INK, "ma", cell(it) - 6)
            x += cell(it)
    return im


def tiers(lib, k=2, s=4):
    rows = (L.TIERS[0], L.TIERS[1], L.TIERS[3]), (L.TIERS[2],)
    width = lambda g: sum(max(140, (w + h) * 32 * k) + 40 for _, (w, h), _ in g[1]) + 60       # noqa: E731
    W = max(sum(map(width, r)) for r in rows) + 40
    base, rh = 460, 460 + 96 + 50 + 192 + 70
    im = Image.new("RGB", (W, rh * len(rows)), BG)
    d = ImageDraw.Draw(im)
    for j, r in enumerate(rows):
        x = 40
        for label, g in r:
            x0 = x
            for _, (w, h), items in g:
                cw = max(140, (w + h) * 32 * k)
                cx = x + cw / 2
                o = plate_iso(d, cx, j * rh + base - 96, w, h, k)
                c, _, a, b = R.render(lib, R.iso(k), group(lib, items))
                im.paste(c.convert("RGB"), (o[0] + a, o[1] + b), c.getchannel("A").point(lambda v: 255 if v else 0))
                top_group(im, lib, items, round(cx - w * 8 * s), j * rh + base + 70 + (3 - h) * 8 * s, w, h, s)
                x += cw + 40
            d.line((x0, j * rh + rh - 52, x - 40, j * rh + rh - 52), SOFT, 2)
            text(im, ((x0 + x - 40) / 2, j * rh + rh - 42), label, 20, INK, "ma", x - 40 - x0)
            x += 60
    return im


# ---- scenes -------------------------------------------------------------------------
def scene_iso(lib, k=2):
    w, d = L.SCENE
    up = 150 * k // 2
    cam = R.iso(k).to(d * 32 * k + 20, up)
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up + 20)
    c.quads(lib, cam, ground_quads(lib, "g", kind, 0, 0, w, d) + cubes(lib) + R.placed(person(lib), 1, 1, (22, 16)))
    for n, at, dr, sh, pose in L.factory():
        R.place(c, lib, cam, n, at, dr, sh, pose)
    return c.image(BG)


def scene_eye(lib, w=1920, h=1080):
    cam = R.Eye(w, h, **L.EYE)
    c = R.Canvas(w, h, (*SKY, 255), persp=True)
    qs = group(lib, L.factory()) + cubes(lib) + ground_quads(lib, "g", kind, -8, -40, 96, 48)
    # nearest first: what lies behind is then rejected by the depth test
    c.quads(lib, cam, qs)
    return c.image()


def field_kind(x, z):
    return "stone" if x % 40 >= 36 else "dirt" if z % 13 in (3, 6, 10, 12) and hash_(x // 3, z, 8) % 4 == 0 else "grass"


def field(lib, cam, tile, up=0):
    """The whole field on one canvas: the cell is drawn once and laid down
    twelve times. `tile` is the canvas position of a tile corner."""
    (w, d), (nx, nz) = L.CELL, L.REPEAT
    g = ground_quads(lib, "f", field_kind, 0, 0, w, d, 80)
    x0, y0, x1, y1 = R.bounds(cam, g)
    cell = R.Canvas(x1 - x0, y1 - y0 + 2 * up)
    at = cam.to(-x0, up - y0)
    cell.quads(lib, at, g)
    for n, p, dr, sh, pose in L.field_cell():
        R.place(cell, lib, at, n, p, dr, sh, pose)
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
    """Whole-number shrink by picking texels where it fits, else by averaging."""
    if im.width % w == 0:
        n = im.width // w
        return im.resize((w, im.height // n), Image.NEAREST)
    return im.resize((w, round(im.height * w / im.width)), Image.BOX)


def board(lib, made):
    W, M, G = 2400, 40, 24
    pitch = wrap(lib.pitch, 24, W - 2 * M)[:3]
    y = 100 + 32 * len(pitch) + 16
    out = Image.new("RGB", (W, 4600), BG)
    text(out, (M, 30), lib.title, 48, width=W - 2 * M)
    for i, ln in enumerate(pitch):
        text(out, (M, 100 + 32 * i), ln, 24)

    def row(ims):
        nonlocal y
        total = sum(i.width for i, _ in ims) + G * (len(ims) - 1)
        x = (W - total) // 2
        for im, cap in ims:
            text(out, (x, y), cap, 18, SOFT)
            out.paste(im, (x, y + 28))
            x += im.width + G
        y += 28 + max(i.height for i, _ in ims) + G
    small = lineup(lib, 1, refs=True)
    k = (W - 2 * M - G - small.width) / small.width
    row([(small, "Line-up"), (silhouettes(lib, k, far=False), "Silhouettes")])
    iso, eye = made("scene-iso"), made("scene-eye")
    a = fit(iso, 1330)
    row([(a, "A small factory"), (fit(eye, W - 2 * M - G - 1330), "From eye level, along the belt")])
    hi = made("scale-high")
    ob, ni = made("scale-oblique"), made("scale-night")
    w = (W - 2 * M - 2 * G) // 3
    hi = hi.crop((0, hi.height - 1872, hi.width, hi.height))
    h = round(1872 * w / 1920)
    crop = lambda im: (lambda f: f.crop(((f.width - w) // 2, (f.height - h) // 2, (f.width - w) // 2 + w, (f.height - h) // 2 + h)))(im.resize((round(im.width * h / im.height), h), Image.BOX))     # noqa: E731
    row([(fit(hi, w), "1,150 machines and 5,600 belts from straight above"), (crop(ob), "The same field from an angle"), (crop(ni), "The same at night")])
    return out.crop((0, 0, W, y + 8))


SHEETS = {
    "lineup": (lineup, "Every hero machine at one scale, from the south-east. Pale tiles are one block."),
    "silhouettes": (silhouettes, "The same line-up as flat shapes. No two families should be confusable."),
    "top": (top, "The line-up from directly above, north up."),
    "tiers": (tiers, "Steps within a family, from an angle and from above."),
    "scene-iso": (scene_iso, "One small factory, the same for every direction. Grey and brown cubes are plain blocks; the grey figure is a player."),
    "scene-eye": (scene_eye, "The same factory from a player's eyes, 1.6 blocks up, looking along the plate belt."),
    "scale-high": (scale_high, "The large-scale test, from straight above."),
    "scale-oblique": (None, "The large-scale test from a high angle: 160 by 156 tiles, about 1,150 machines."),
    "scale-night": (None, "The same view at night: only light-giving pixels keep their brightness."),
    "palette": (palette, "The declared palette, by role."),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("sheets", nargs="*", help=", ".join(SHEETS) + ", page")
    ap.add_argument("--model", action="append", default=[])
    ap.add_argument("--shape", type=int, default=0)
    a = ap.parse_args()
    bad = set(a.sheets) - set(SHEETS) - {"page"}
    if bad:
        ap.error("no such sheet: " + ", ".join(bad))
    lib = load(a.slug)
    out = OUT / a.slug / "sheets"
    out.mkdir(parents=True, exist_ok=True)
    for n in a.model:
        im = model_card(lib, n, a.shape)
        im.save(out / ("model-%s.png" % n))
        print(out / ("model-%s.png" % n))
    if a.model:
        return
    if lib.missing:
        print("missing, drawn as hatched boxes: " + ", ".join(lib.missing))
    raw = {}

    def made(name):
        """The sheet without its heading, drawn once."""
        if name not in raw:
            t = time.time()
            if name in ("scale-oblique", "scale-night"):
                raw["scale-oblique"], raw["scale-night"] = scale_oblique(lib)
            else:
                raw[name] = SHEETS[name][0](lib)
            print("%-14s %.1fs" % (name, time.time() - t))
        return raw[name]
    t0 = time.time()
    for n in SHEETS:
        if not a.sheets or n in a.sheets:
            headed(made(n), lib.title, SHEETS[n][1]).save(out / (n + ".png"), compress_level=3)
    if not a.sheets or "page" in a.sheets:
        board(lib, made).save(out / "page.png", compress_level=3)
    print("%.1fs -> %s" % (time.time() - t0, out))


def model_card(lib, name, shape=0, k=4):
    """For work in progress: the four corners, the top and the front, large."""
    w, h = lib.footprint(name)
    ims = []
    for d in (0, 4, 8, 12):
        ims.append(R.render(lib, R.iso(k), R.placed(lib.mesh(name, shape), w, h, (0, 0), d))[0])
    ims.append(R.render(lib, R.top(6), lib.mesh(name, shape))[0])
    front = R.Ortho((6, 0, 0), (0, -6, 0), (0, 0, 1))
    ims.append(R.render(lib, front, lib.mesh(name, shape))[0])
    caps = ("from the south-east", "from the north-east", "from the north-west", "from the south-west", "top", "front (south)")
    cw, ch = max(i.width for i in ims) + 40, max(i.height for i in ims) + 60
    im = Image.new("RGB", (cw * 3, ch * 2), BG)
    for i, (s, c) in enumerate(zip(ims, caps)):
        x, y = i % 3 * cw, i // 3 * ch
        im.paste(s.convert("RGB"), (x + (cw - s.width) // 2, y + 20 + (ch - 60 - s.height) // 2), s.getchannel("A").point(lambda v: 255 if v else 0))
        text(im, (x + cw / 2, y + ch - 32), c, 16, SOFT, "ma")
    return headed(im, name, "shape %d" % shape)


if __name__ == "__main__":
    main()
