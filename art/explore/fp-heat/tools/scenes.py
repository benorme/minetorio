#!/usr/bin/env python3
"""This task's own pictures and the sixteen-shape check for the heat pipe.

    python3 art/explore/fp-heat/tools/scenes.py shapes | row | cold | check
"""
import shutil
import sys
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "art/explore/_shared2")]
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
import check as C                                                # noqa: E402
from kit.heroes import HEROES, OUT                               # noqa: E402

HERE, DEST = OUT / "fp-heat", OUT / "fp-heat/sheets"
H = "heat-pipe"
GRASS = lambda x, z: "grass"                                     # noqa: E731


def lib(cold=False):
    """The task's models, with the approved pipe, boiler and engine beside them."""
    d = HERE / ("models-cold" if cold else "models-scene")
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(HERE / "models", d)
    for slug, key in (("fp-pipe-c", "pipe"), ("fp-boiler", "boiler"), ("fp-steam-engine", "steam-engine")):
        for f in (OUT / slug / "models").glob(key + "*"):
            if f.stem in (key, key + "_e"):
                shutil.copyfile(f, d / f.name)
    if cold:                                                     # what the game would draw with the core turned down
        for k in (H, "heat-exchanger"):
            lit = Image.open(d / (k + "_e.png")).convert("RGBA")
            im = Image.open(d / (k + ".png")).convert("RGBA")
            dark = Image.merge("RGBA", (*[lit.getchannel(c).point(lambda v, q=q: round(v * q)) for c, q in zip("RGB", (.16, .28, .5))], lit.getchannel("A")))
            im.paste(dark, (0, 0), lit.getchannel("A")), im.save(d / (k + ".png")), dark.save(d / (k + "_e.png"))
    lb = R.Library(d, {"pane": .24}, True)
    lb.missing, lb.kept, lb.slug = [], {}, "fp-heat"
    return lb


def shapes(lb):
    items = [(H, (1 + 2 * (c % 8), 1 + 2 * (c // 8)), 0, c, None) for c in range(16)]
    p = P.Place(lb, "s", (17, 5), GRASS, items)
    P.save(p.iso(2), DEST / "shapes.png")
    big = P.Place(lb, "s2", (9, 5), GRASS, [(H, (1 + 2 * i, 1), 0, c, None) for i, c in enumerate((5, 3, 7, 15))] + [(H, (1 + 2 * i, 3), 0, c, None) for i, c in enumerate((10, 12, 1, 0))])
    P.save(big.iso(4), DEST / "shapes-large.png")
    plan(p, 5, "shapes-top.png")


def close(lb):
    """A run with a bend and a tee, at a player's feet."""
    it = [(H, (x, 3), 0, c, None) for x, c in ((1, 3), (2, 10), (3, 11), (4, 10), (5, 12))] + [(H, (1, z), 0, 5, None) for z in (0, 1, 2)]
    it += [(H, (3, z), 0, 5, None) for z in (0, 1, 2)] + [(H, (5, 4), 0, 5, None), (H, (5, 5), 0, 1, None)]
    it += [("pipe", (x, 6), 0, 10, None) for x in range(0, 4)]
    p = P.Place(lb, "c", (7, 8), GRASS, it, [(4.2, 4.2)])
    P.save(p.iso(4), DEST / "close-iso.png")
    P.save(p.eye(dict(pos=(3.3 * 16, 12.8, 5.6 * 16), yaw=5, pitch=-22), 1600, 900), DEST / "close-eye.png")
    P.save(p.eye(dict(pos=(-1.5 * 16, 12.8, 5.2 * 16), yaw=65, pitch=-12), 1600, 900), DEST / "close-eye2.png")


def plan(p, s, name):
    lb, (w, d) = p.lib, p.size
    cam = R.top(s * 2)
    c = R.Canvas(w * 32 * s, d * 32 * s)
    c.quads(lb, cam, P.ground_quads(lb, p.key, p.kind, 0, 0, w, d, dark=p.dark) + p.extra + P.group(lb, p.items))
    P.save(c.image(P.BG), DEST / name)


def layout(lb):
    """Heat from the west along a run with a corner, to a tee and three exchangers
    end to end; a boiler and the round pipe stand by for comparison."""
    X = "heat-exchanger" if lb.has("heat-exchanger") else "boiler"
    it = [(X, (2 + 3 * i, 3), 0, 0, None) for i in range(3)]
    mask = {3: 3, 4: 10, 5: 10, 6: 11, 7: 10, 8: 14, 9: 9}
    mask = {3: 3, 4: 10, 5: 10, 6: 11, 7: 10, 8: 10, 9: 13}
    it += [(H, (x, 5), 0, c, None) for x, c in mask.items()]
    it += [(H, (9, z), 0, 5, None) for z in (6, 7)] + [(H, (9, 8), 0, 9, None), (H, (8, 8), 0, 10, None), (H, (7, 8), 0, 2, None)]
    it += [("pipe", (x, 4), 0, 10, None) for x in (0, 1, 11, 12)]
    it += [("pipe", (3 + 3 * i, 2), 0, 5 if i else 5, None) for i in range(3)]
    it += [("pipe", (x, 1), 0, c, None) for x, c in ((3, 6), (4, 10), (5, 10), (6, 14), (7, 10), (8, 10), (9, 14), (10, 10), (11, 10), (12, 10))]
    it += [("pipe", (x, 10), 0, 10, None) for x in range(4, 10)]
    it += [("boiler", (11, 6), 0, 0, None)]
    return P.Place(lb, "r", (15, 12), GRASS, it, [(5.3, 6.6), (10.6, 8.9)])


EYES = {"row-eye": dict(pos=(3.0 * 16, 1.6 * 8, 9.2 * 16), yaw=38, pitch=2),
        "row-eye2": dict(pos=(7.6 * 16, 1.6 * 8, 7.3 * 16), yaw=-20, pitch=2),
        "row-eye3": dict(pos=(10.6 * 16, 1.6 * 8, 5.6 * 16), yaw=-80, pitch=-8)}


def row(lb, tag=""):
    p = layout(lb)
    P.save(p.iso(2), DEST / ("row%s.png" % tag))
    plan(p, 3, "row-top%s.png" % tag)
    for k, e in EYES.items():
        P.save(p.eye(e, 1600, 900), DEST / (k + tag + ".png"))


def check(lb):
    HEROES[H] = ((1, 1), tuple(range(16)), 100)
    pal = __import__("json").loads((HERE / "models/palette.json").read_text())
    allowed = {tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for ms in pal.values() for r in ms.values() for c in r}
    most, _, a, b = C.check(lb, H, {}, allowed)
    m = lb.model(H)
    n = [sum(len(q["faces"]) for p in m["parts"] if c in p["shapes"] for q in p["boxes"]) for c in range(16)]
    print("quads by shape", dict(enumerate(n)), "\nfails", a, "\nwarns", b)


if __name__ == "__main__":
    for what in sys.argv[1:]:
        lb = lib(what == "cold")
        {"shapes": shapes, "row": row, "close": close, "check": check, "cold": lambda q: row(q, "-cold")}[what](lb)
