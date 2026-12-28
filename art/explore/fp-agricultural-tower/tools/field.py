"""The tower where it works, which the shared scenes do not show: in the yard
beside Field Plant's machines, and at the middle of its own field of trees.

    python3 art/explore/fp-agricultural-tower/tools/field.py          writes scene-yard, scene-field and silhouette sheets
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402

SLUG, KEY = "fp-agricultural-tower", "agricultural-tower"
OUT = P.OUT / SLUG / "sheets"
P.TILES["leaf"] = [P.tile(((62, 88, 44), (54, 78, 38), (72, 100, 52)), s, 1) for s in range(4)]
P.TILES["log"] = [P.tile(((78, 62, 44), (68, 54, 38), (88, 70, 50)), s, 2) for s in range(4)]


def tree(x, z, h=5):
    """A plain Minecraft tree, its trunk in block x, z."""
    out = [("log", (x, z), y) for y in range(h - 1)]
    for y, r in ((h - 3, 2), (h - 2, 2), (h - 1, 1), (h, 1)):
        out += [("leaf", (x + i, z + j), y) for i in range(-r, r + 1) for j in range(-r, r + 1)
                if (i, j) != (0, 0) or y >= h - 1 if not (abs(i) == r and abs(j) == r and (r == 2 or y == h))]
    return out


def field(lib):
    """15 by 15 tiles: the tower, three-tile plots round it, a belt taking the crop away."""
    c = 6
    items = [(KEY, (c, c), 0, 0, {"arm_rot": .118, "arm_ext": .22, "progress": .62, "work": .2}), ("inserter", (c + 1, c + 3), 0, 0, {"arm_rot": .1}), ("inserter", (c, c + 3), 0, 0, {"arm_rot": .55}),
             ("small-electric-pole", (c + 3, c + 3), 0, 0, None)]
    items += [("transport-belt", (x, c + 4), 4, 0, None) for x in range(0, 15)]
    blocks = []
    for a in range(5):
        for b in range(4):
            x, z = a * 3 + 1, b * 3 + 1
            if (a, b) in ((2, 2), (3, 1), (2, 3), (1, 3), (3, 3), (0, 3), (4, 3), (4, 2), (3, 2)):
                continue
            blocks += tree(x * 2, z * 2, 5 + (a * 2 + b) % 2)
    dirt = lambda x, z: "dirt" if z < 9 and int(x) % 3 == 1 and int(z) % 3 == 1 else "grass"           # noqa: E731
    return P.Place(lib, "field", (15, 13), dirt, items, [(c - .7, c + 3.4)], blocks)


def main():
    lib = P.load(SLUG)
    f = field(lib)
    P.save(P.headed(f.iso(2), lib.title, "The tower in its field: seed in and crop out by inserter, the head at a tree. Trees are plain blocks."), OUT / "scene-field.png")
    P.save(P.headed(f.eye(dict(pos=(10.6 * 16, 1.6 * 8, 12.6 * 16), yaw=-24, pitch=17), 1600, 1000), lib.title, "The same, from a player's eyes."), OUT / "scene-field-eye.png")
    old = P.L.yard
    P.L.yard = lambda has: old(has) + [(KEY, (17, 1), 0, 0, None)]
    P.save(P.headed(P.scene_yard(lib), lib.title, "The yard, with the tower added at the back."), OUT / "scene-yard.png")
    names = [KEY, "electric-mining-drill", "chemical-plant", "oil-refinery", "inserter", "fast-inserter", "beacon"]
    ims = []
    for n in names:
        w, h = lib.footprint(n)
        im = R.render(lib, R.iso(2), R.placed(lib.mesh(n, 0), w, h, (0, 0), 0))[0]
        ims.append(im)
    W, H = sum(i.width + 30 for i in ims), max(i.height for i in ims) + 40
    out = P.Image.new("RGB", (W, H), P.PAPER)
    x = 15
    for im in ims:
        out.paste((18, 19, 20), (x, H - 20 - im.height), im.convert("RGBA").getchannel("A"))
        x += im.width + 30
    P.save(out, OUT / "silhouette.png")
    ims = []
    for pose in ({"arm_ext": 0, "progress": 0}, {"arm_ext": .3, "progress": 1, "work": .5, "aim": .5}, {"arm_ext": 0, "progress": .05, "travel": 1, "aim": .5}, {"arm_ext": 1, "progress": .6}):
        ims.append(R.render(lib, R.iso(2), R.placed(lib.mesh(KEY, 0, pose), 3, 3, (0, 0), 0))[0].convert("RGBA"))
    out = P.Image.new("RGB", (sum(i.width + 30 for i in ims), max(i.height for i in ims) + 40), P.BG)
    x = 15
    for im in ims:
        out.paste(im, (x, 20), im)
        x += im.width + 30
    P.save(P.headed(out, "Poses", "Raised and home; planting; over the hopper; full reach."), OUT / "poses.png")


main()
