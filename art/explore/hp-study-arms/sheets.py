#!/usr/bin/env python3
"""The study's own comparison sheets: families, poses, rows of twenty, summary.
    python3 art/explore/hp-study-arms/sheets.py [families poses rows summary]"""
import json
import sys
from view import DESIGNS, EAST, OUT, P, R, TYPES, Image, below, beside, draw, ground, item, label, lib, person, put

want = sys.argv[1:] or ["families", "poses", "rows", "field", "summary"]
SHORT = [t.replace("-inserter", "").replace("inserter", "inserter").replace("long-handed", "long-handed") for t in TYPES]
PITCH = {
    "knuckle": "Ancestor: the pedestal loader crane of timber wharves and scrapyards. Two folding members and rams; the grab hangs level.",
    "jib": "Ancestor: the foundry pillar crane with a rigid mast. The beam only slews; a trolley runs along it and the mast lifts.",
    "pallet": "Ancestor: the four-axis palletising robot. Upright lower arm, long forearm, tie rods that keep the head level.",
    "forge": "Ancestor: the manipulator that feeds billets to a forging hammer. A ram slides through a low slewing carriage.",
}
quads = {}
for d, _ in DESIGNS:
    for t in TYPES:
        m = lib.model(d + "-" + t)
        n = [(sum(len(b["faces"]) for b in p["boxes"]), "anim" in p or "parent" in p) for p in m["parts"]]
        quads[d + "-" + t] = (sum(a for a, _ in n), sum(a for a, mv in n if mv), sum(1 for a, mv in n if mv))

# Heavy Plant's own machines at double scale, for context, if they are built
BASE = P.OUT / "hp-base2x" / "models"


def base(name, at, d=0, **pose):
    if not (BASE / (name + ".json")).exists():
        return []
    if not hasattr(base, "lib"):
        base.lib = R.Library(BASE)
    w, h = base.lib.footprint(name)
    out = []
    for p, u, v, a, b, ref, uv, g in R.placed(base.lib.mesh(name, 0, pose or None), w, h, at, d):
        r = "base/" + ref
        if r not in lib.tex:
            lib.tex[r] = base.lib.texture(ref)
        out.append((p, u, v, a, b, r, uv, g))
    return out


def page(im, title, caption, W=None):
    out = Image.new("RGB", (max(W or 0, im.width + 48), im.height + 24), P.BG)
    out.paste(im, ((out.width - im.width) // 2, 0))
    return P.headed(out, title, caption)


def frame(name, pose, at=(0, 0), d=0, held=True):
    return put(name, at, d, **pose) + (item(name, at, d, pose) if held else [])


def families():
    for d, title in DESIGNS:
        cells = []
        for t, s in zip(TYPES, SHORT):
            n = d + "-" + t
            pose = {"arm_rot": .12}
            a = draw(R.iso(5), frame(n, pose) + (person(-.9, .45) if t == "burner-inserter" else []))
            b = draw(R.top(8), frame(n, {"arm_rot": .25}))
            cells.append((a, b, "%s  (%d quads)" % (s, quads[n][0])))
        W = [max(a.width, b.width) for a, b, _ in cells]
        H = max(a.height for a, _, _ in cells), max(b.height for _, b, _ in cells)
        rows, x = [], 0
        im = Image.new("RGB", (sum(W[:3]) + 60, 2 * (sum(H) + 70)), P.BG)
        cw = [max(W[i], W[i + 3]) for i in range(3)]
        im = Image.new("RGB", (sum(cw) + 40, 2 * (sum(H) + 60)), P.BG)
        for i, (a, b, c) in enumerate(cells):
            x = sum(cw[:i % 3]) + 20 * (i % 3) + cw[i % 3] // 2
            y = i // 3 * (sum(H) + 60)
            im.paste(a, (x - a.width // 2, y + H[0] - a.height)), im.paste(b, (x - b.width // 2, y + H[0] + (H[1] - b.height) // 2))
            P.text(im, (x, y + sum(H) + 8), c, 22, P.INK, "ma")
        page(im, title, PITCH[d]).save(OUT / ("family-%s.png" % d))


POSES = (("reaching to pick", {"arm_rot": 0}, 1.0), ("mid swing, load lifted", {"arm_rot": .25}, 1.1), ("reaching to drop", {"arm_rot": .5}, 1.2))


def poses():
    for d, title in DESIGNS:
        rows = []
        for t in ("inserter", "long-handed-inserter", "bulk-inserter"):
            n = d + "-" + t
            r = 2 if "long" in t else 1
            ctx = put("ctx-belt", (0, -r), 4) + put("ctx-crate", (0, r))
            for cam, floor in ((R.iso(4), True), (EAST(9), False)):
                ims = []
                for cap, p, e in POSES:
                    q = {**p, "arm_ext": e + r - 1}
                    qs = frame(n, q) + ctx + (ground(-1, -r, 2, r + 1) if floor and t != "" else [])
                    im = draw(cam, qs)
                    ims.append(label(im, cap) if not floor else im)
                w = max(i.width for i in ims)
                ims = [_center(i, w) for i in ims]
                rows.append(beside(ims, 12))
        im = below(rows, 10)
        page(im, title, "Three poses: inserter, long-handed, bulk. The belt it picks from is on one side, the bin it drops into on the other.").save(OUT / ("poses-%s.png" % d))


def _center(i, w):
    o = Image.new("RGB", (w, i.height), P.BG)
    o.paste(i, ((w - i.width) // 2, 0))
    return o


def row_quads(d, t=None):
    """Twenty along a belt, feeding presses, each at its own point in the swing."""
    qs = []
    for x in range(-2, 23):
        qs += put("ctx-belt", (x, -1), 4)
        if x % 2 == 0:
            qs += R.placed(lib.mesh("ctx-item"), 1, 1, (x, -1), 0, 5)
    cyc = (.0, .5, .12, .36, .0, .8, .25, .5, .06, .44, .62, .0, .31, .5, .18, .92, .0, .4, .5, .1)
    for x in range(20):
        n = d + "-" + (t or TYPES[x * 6 // 20])
        rot = cyc[x]
        r = 2 if "long" in n else 1
        qs += frame(n, {"arm_rot": rot, "arm_ext": r - 1 + 1 + .4 * min(rot, 1 - rot)}, (x, 0), held=0 < rot <= .5)
    for k in range(7):
        qs += base("assembling-machine-%d" % (1 + k // 3), (k * 3 - .0, 1.2 - .2))
    return qs


def rows():
    tops, eyes, obl = [], [], []
    for d, title in DESIGNS:
        for t, tag in (("inserter", "inserter"), (None, "all six types")):
            qs = row_quads(d, t)
            g = ground(-2, -3, 23, 4)
            c = R.Canvas(20 * 96 + 60 + 50, 5 * 96)
            c.quads(lib, R.top(6).to(30, 2.3 * 96), g + qs)
            tops.append((title + ": " + tag, c.image(P.BG)))
        cam = R.Eye(1600, 640, (-26, 1.62 * 8, -30), 112, 1, 48)
        for t in ("inserter", None):
            c = R.Canvas(1600, 640, (*P.SKY, 255), persp=True)
            c.quads(lib, cam, row_quads(d, t) + ground(-8, -14, 60, 30))
            eyes.append((title + (": inserter" if t else ": all six types"), c.image()))
    stack = lambda L, n: below([label(im, cap, 20, P.INK) for cap, im in L], 8)      # noqa: E731
    page(stack(tops, 1), "Twenty in a row, from above", "Belt to the north, presses to the south; each arm is at a different point in its swing.").save(OUT / "rows-top.png")
    page(below([beside([label(im, cap, 20, P.INK) for cap, im in eyes[i:i + 2]], 16) for i in range(0, 8, 2)], 8), "Twenty in a row, at eye level", "A player standing across the belt, 1.6 blocks up. Presses behind.").save(OUT / "rows-eye.png")


def field():
    """Many: forty arms to a line, four lines, over belts and presses."""
    ims = []
    for d, title in DESIGNS:
        s, W, Dp = 2, 40, 20
        cam = R.top(s)
        c = R.Canvas(W * 16 * s, Dp * 16 * s)
        c.quads(lib, cam, ground(0, 0, W, Dp))
        k = 0
        for z in range(0, Dp, 5):
            for x in range(W):
                R.place(c, lib, cam, "ctx-belt", (x, z), 4)
                t = TYPES[(x // 5 + z // 5 * 2) % 6]
                rot = (0, .5, .12, .36, .06, .44, .25, .5)[(x * 5 + z) % 8]
                if x % 3 != 2:
                    c.quads(lib, cam, put(d + "-" + t, (x, z + 1), 0, arm_rot=rot))
            qs = []
            for x in range(0, W - 2, 3):
                qs += base("assembling-machine-%d" % (1 + z // 5 % 3), (x, z + 2))
            c.quads(lib, cam, qs)
        ims.append(label(c.image(P.BG), title, 20, P.INK))
    page(below([beside(ims[:2], 16), beside(ims[2:], 16)], 8), "In quantity, from high above", "Each panel: 104 arms of all six types in blocks of five tiles, over belts and presses.").save(OUT / "field.png")


def summary():
    r = []
    for d, title in DESIGNS:
        a = [draw(R.iso(3), frame(d + "-" + t, {"arm_rot": .12}) + (person(-.9, .45) if t == TYPES[0] else [])) for t in TYPES]
        b = [draw(R.top(4), frame(d + "-" + t, {"arm_rot": 0}, held=False)) for t in TYPES]
        c = [_flat(d + "-" + t) for t in TYPES]
        cells = [below([x, beside([y, z], 24, align="m")], 6) for x, y, z in zip(a, b, c)]
        w = [cells[i].width for i in range(6)]
        r.append((title, cells))
    W = [max(c[i].width for _, c in r) for i in range(6)]
    out = []
    for title, cells in r:
        H = max(c.height for c in cells)
        im = Image.new("RGB", (sum(W) + 100, H + 80), P.BG)
        P.text(im, (0, 6), title, 28)
        d = [k for k, v in DESIGNS if v == title][0]
        P.text(im, (0, 42), PITCH[d], 18, P.SOFT)
        x = 0
        for c, w in zip(cells, W):
            im.paste(c, (x + (w - c.width) // 2, 80 + H - c.height))
            x += w + 20
        out.append(im)
    foot = Image.new("RGB", (out[0].width, 40), P.BG)
    x = 0
    for w, s in zip(W, SHORT):
        P.text(foot, (x + w / 2, 6), s, 22, P.INK, "ma")
        x += w + 20
    page(below(out + [foot], 14), "Heavy Plant arms", "Four designs, six types each: at an angle beside a player, from above, and as a shape.").save(OUT / "summary.png")


def _flat(n):
    c = R.render(lib, EAST(3), put(n, (0, 0), arm_rot=0))[0]
    im = Image.new("RGB", c.size, P.BG)
    im.paste(P.BLACK, (0, 0), c.getchannel("A").point(lambda v: 255 if v else 0))
    return im


for k in want:
    globals()[k]()
if "summary" in want:
    for d, _ in DESIGNS:
        print(d, [quads[d + "-" + t] for t in TYPES], "(quads, of which moving, moving parts)")
