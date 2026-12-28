"""The owner's pictures: sheets.py stages | field."""
import math
import sys
from look import P, R, ROOT
from ground import code, lay
from kit.paint import hash_
from PIL import Image

SHEETS = ROOT / "local/art-directions/fp-crops/sheets"
Y, J, T = "yumako-seed", "jellynut-seed", "tree-seed"
SKY = (*P.SKY, 255)


def turn(x, z):
    """A sixteenth of a turn picked by position."""
    return hash_(x, z, 17) >> 4 & 15


def plants(lib, items):
    return [q for n, at, d, s in items for q in R.placed(lib.mesh(n, s), 2, 2, at, d)]


def row(lib, key, soil, turns, W=1880, H=600):
    n, step, x0, w = 5, 3.4, 1, 17
    items = [(key, (x0 + i * step + .7, 2.5), turns[i], i) for i in range(n)]
    who = [(x0 + 3.15, 4.8), (x0 + 4 * step - .5, 4.8)]
    soils = P.group(lib, lay(soil, x0, 2, w, 3)) if soil else []
    dirt = lambda x, z: "dirt" if not soil and 2.5 <= z < 4.5 and x0 <= x < x0 + w else "grass"          # noqa: E731
    qs = plants(lib, items) + soils + [q for p in who for q in P.person(lib, *p)] + P.ground_quads(lib, "s" + key, dirt, -40, -60, 60, 40)
    mid = (x0 + w / 2) * 16

    def eye(ww, hh, pos, pitch, fov):
        c = R.Canvas(ww, hh, SKY, persp=True)
        return c.quads(lib, R.Eye(ww, hh, pos, 0, pitch, fov), qs).image()
    near = eye(W, H, (mid, 1.6 * 8 + 6, 56 + 172), 5.0, 31.5)
    far = eye(1920, 1080, (mid, 1.6 * 8, 56 + 320), 3, 70).crop((595, 440, 1325, 640))
    c = R.Canvas(730, 200)
    c.quads(lib, R.top(2).to(-mid * 2 + 365, -56 * 2 + 100), plants(lib, items) + soils + P.ground_quads(lib, "s" + key, dirt, -40, -60, 60, 40))
    return near, far, c.image()


def stages():
    lib = P.load("fp-crops", ao=False)
    names = ((Y, "artificial-yumako-soil", "yumako-seed", "from the fe'i banana (Musa x troglodytarum): the ripe bunch stands bolt upright over the leaves", (2, 0, 1, 0, 0)),
             (J, "artificial-jellynut-soil", "jellynut-seed", "from the Indian fig, or prickly pear (Opuntia ficus-indica): ripe fruit in rows along the rims of the pads", (0, 0, 0, 1, 0)),
             (T, None, "tree-seed", "Scots pine (Pinus sylvestris): a cone to the ground while young; ripe, a bare orange trunk under a high crown", (0, 1, 3, 2, 0)))
    W, H, G = 1880, 600, 20
    im = Image.new("RGB", (W + 730 + 3 * G, len(names) * (H + 70) + 60), P.BG)
    for i, (key, soil, name, note, turns) in enumerate(names):
        near, far, top = row(lib, key, soil, turns)
        y = 14 + i * (H + 70)
        P.text(im, (G, y + 8), name, 30)
        P.text(im, (G + 250, y + 16), note, 20, P.SOFT)
        im.paste(near, (G, y + 54)), im.paste(far, (W + 2 * G, y + 54)), im.paste(top, (W + 2 * G, y + 54 + 260))
        P.text(im, (W + 2 * G, y + 54 + 206), "forty blocks away, on a 1080-line screen", 18, P.SOFT)
        P.text(im, (W + 2 * G, y + 54 + 466), "from straight above", 18, P.SOFT)
    P.text(im, (G, im.height - 36), "Stages 0 to 4, left to right; 4 is ripe. The grey figures are players, 1.8 blocks tall.", 20, P.SOFT)
    P.save(im, SHEETS / "stages.png")
    print(im.size)


def field():
    lib, tw = P.load("fp-crops", ao=False), P.load("fp-agricultural-tower")
    w = d = 21
    items, soils = [], []
    ages = {6: (0, 1, 2), 5: (2, 3, 4), 4: (4, 4, 3), 3: (4, 4, 4), 2: (4, 3, 4)}
    for b in range(7):
        for a in range(7):
            x, z = 3 * a, 3 * b
            if b < 2:
                items.append((T, (x + .5, z + .5), turn(x, z), (4, 4, 3, 4, 4, 2, 4)[a] if b else (4, 3, 4, 4, 4, 4, 3)[a]))
            elif a != 3:
                key = Y if a < 3 else J
                s = ages[b][a if a < 3 else 6 - a]
                if (a, b) == (2, 4):
                    s = 1
                items.append((key, (x + .5, z + .5), turn(x, z), s))
                soils += lay(("overgrowth-" if b < 5 else "artificial-") + ("yumako" if a < 3 else "jellynut") + "-soil", x, z, 3, 3)
    kind = lambda x, z: "dirt" if 0 <= z < 6 and 0 <= x < w and .5 <= x % 3 < 2.5 and .5 <= z % 3 < 2.5 else "grass"                 # noqa: E731
    works = [("agricultural-tower", (9, 9), 0, 0, {"arm_rot": .70, "arm_ext": .2, "progress": .35, "work": .2}), ("inserter", (9, 12), 0, 0, {"arm_rot": .1}), ("inserter", (11, 12), 0, 0, {"arm_rot": .55}),
             ("small-electric-pole", (10, 12), 0, 0, None)] + [("transport-belt", (x, 13), 4, 0, None) for x in range(9, 12)] + [("transport-belt", (11, z), 8, 0, None) for z in range(14, 21)]
    works = [i for i in works if not (i[0] == "transport-belt" and i[1] == (11, 13))] + [("transport-belt", (11, 13), 8, 1, None)]
    machine = P.group(tw, works)
    base = plants(lib, items) + P.group(lib, soils) + [q for p in ((9.6, 17.2),) for q in P.person(lib, *p)]
    k = 2
    cam = R.iso(k).to(d * 32 * k + 20, 200)
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + 220)
    c.quads(lib, cam, P.ground_quads(lib, "f", kind, 0, 0, w, d) + base).quads(tw, cam, machine)
    iso = c.image(P.BG)
    wide = base + P.ground_quads(lib, "f", kind, -48, -48, w + 48, d + 48)

    def eye(ww, hh, pos, yaw, pitch, fov):
        e = R.Eye(ww, hh, (pos[0] * 16, pos[1] * 8, pos[2] * 16), yaw, pitch, fov)
        return R.Canvas(ww, hh, SKY, persp=True).quads(lib, e, wide).quads(tw, e, machine).image()
    W = 2200
    a = eye(W, 1100, (9.9, 1.62, 24.2), 0, 11, 66)
    far = eye(1090, 560, (31, 1.62, 30), -47, 3.4, 34)
    low = eye(1090, 560, (13.2, 1.62, 21.6), -48, 8, 62)
    iso = iso.resize((W, round(iso.height * W / iso.width)), Image.LANCZOS)
    im = Image.new("RGB", (W + 40, 60 + 1100 + 60 + iso.height + 60 + 560 + 20), P.BG)
    P.text(im, (20, 16), "Rows round the agricultural tower, from a player's eyes: fe'i banana on red earth, prickly pear on black gravel, Scots pine behind.", 24)
    im.paste(a, (20, 60))
    P.text(im, (20, 1100 + 60 + 16), "From above. The two front rows are on the laid soils, the rows behind on the overgrown ones.", 24)
    im.paste(iso, (20, 1100 + 120))
    y = 1100 + 120 + iso.height
    P.text(im, (20, y + 16), "Among the rows; and from outside the field.", 24)
    im.paste(low, (20, y + 60)), im.paste(far, (20 + 1110, y + 60))
    P.save(im, SHEETS / "field.png")
    print(im.size)


{"stages": stages, "field": field}[sys.argv[1]]()
