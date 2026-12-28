#!/usr/bin/env python3
"""The heating tower in company: approved neighbours, heat pipes on it, a player.

    python3 art/explore/fp-heating-tower/tools/company.py
"""
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "art/explore/_shared2")]
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from kit.heroes import OUT                                       # noqa: E402

HERE = OUT / "fp-heating-tower"
DEST, D = HERE / "sheets", HERE / "models-company"
T, H, B = "heating-tower", "heat-pipe", "transport-belt"

shutil.rmtree(D, ignore_errors=True)
shutil.copytree(HERE / "models", D)
for slug, key in (("fp-pipe-c", "pipe"), ("fp-boiler", "boiler"), ("fp-steam-engine", "steam-engine"), ("fp-stone-furnace-b", "stone-furnace"),
                  ("fp-steel-furnace-d", "steel-furnace"), ("fp-heat", H), ("fp-heat", "heat-exchanger")):
    for end in (".json", ".png", "_e.png"):
        f = OUT / slug / "models" / (key + end)
        if f.exists():
            shutil.copyfile(f, D / f.name)
lb = R.Library(D, {"pane": .24}, True)
lb.missing, lb.kept, lb.slug = [], {}, "fp-heating-tower"

it = [(T, (4, 4), 0, 0, None), (T, (11, 4), 0, 0, None), ("boiler", (15, 4), 0, 0, None), ("stone-furnace", (0, 4), 0, 0, None), ("steel-furnace", (0, 7), 0, 0, None),
      ("chemical-plant", (15, 7), 0, 0, None), ("electric-furnace", (0, 0), 0, 0, None), ("oil-refinery", (13, -2 + 1), 0, 0, None)]
if lb.has(H):
    it += [(H, (x, 5), 0, 10, None) for x in range(7, 11)] + [(H, (5, z), 0, 5, None) for z in (2, 3)]
it += [(B, (x, 9), 4, 0, None) for x in range(0, 15)] + [("inserter", (x, z), 0 if z > 5 else 8, 0, {"arm_rot": r}) for x, z, r in ((4, 7, .5), (6, 7, .1), (11, 7, .35), (13, 7, .5))]
it += [("steel-chest", (4, 8), 0, 0, None), ("steel-chest", (6, 8), 0, 0, None), ("steel-chest", (11, 8), 0, 0, None), ("steel-chest", (13, 8), 0, 0, None)]
it = [i for i in it if lb.has(i[0])]
people = [(8.3, 7.2), (5.2, 7.4)]
grass = lambda x, z: "grass"                                     # noqa: E731
p = P.Place(lb, "c", (19, 11), grass, it, people)
P.save(p.iso(2), DEST / "company-iso.png")
P.save(p.eye(dict(pos=(9.9 * 16, 12.8, 10.4 * 16), yaw=-38, pitch=16), 1600, 1000), DEST / "company-eye.png")
P.save(p.eye(dict(pos=(9.3 * 16, 12.8, 7.9 * 16), yaw=-52, pitch=20, fov=80), 1600, 1000), DEST / "company-foot.png")

# black shapes, from the south-east
names = [n for n in (T, "boiler", "steam-engine", "stone-furnace", "steel-furnace", "electric-furnace", "chemical-plant", "oil-refinery", "lab", "beacon") if lb.has(n)]
im = P.Image.new("RGB", (330 * 5, 330 * 2), P.BG)
for i, n in enumerate(names):
    c, _, x, y = R.render(lb, R.iso(1), P.group(lb, [(n, (0, 0), 0, 0, None)]))
    black = P.Image.new("RGB", c.size, P.BLACK)
    X, Y = 330 * (i % 5) + (330 - c.width) // 2, 330 * (i // 5) + 320 - c.height
    im.paste(black, (X, Y), P.mask_of(c))
P.save(im, DEST / "company-shapes.png")
shutil.rmtree(D, ignore_errors=True)
