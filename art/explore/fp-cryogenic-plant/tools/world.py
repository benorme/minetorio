"""Scratch views: the plant in the yard beside the refinery, its black shape, and the set from above."""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import layout as L, present as P, render as R
S, N = "fp-cryogenic-plant", "cryogenic-plant"
lib = P.load(S)
out = P.OUT / S / "sheets"
what = sys.argv[1:] or ["yard", "row", "eye", "sil", "top"]
items = [("oil-refinery", (1, 1), 0, 0, None), (N, (8, 1), 0, 0, None), ("lab", (15, 1), 0, 0, None), ("chemical-plant", (20, 2), 0, 0, None), ("storage-tank", (15, 6), 0, 0, None)]
items += [("pipe", (8 + i, 6 + k), 0, 5, None) for i in (0, 2, 4) for k in range(2)] + [("pipe", (8 + i, 0), 0, 5, None) for i in (0, 2, 4)]
items += [("express-transport-belt", (x, 8), 4, 0, None) for x in range(25)] + [("electric-furnace", (20, 9), 0, 0, None), ("assembling-machine-3", (14, 9), 0, 0, None)]
pl = P.Place(lib, "row", (25, 13), lambda x, z: "stone", items, [(12.2, 9.6), (7.3, 7.0)])
if "row" in what:
    P.save(pl.iso(2), out / "world-row.png")
if "eye" in what:
    P.save(pl.eye(dict(pos=(13.6 * 16, 12.8, 10.6 * 16), yaw=-38, pitch=14), 1400, 900), out / "world-eye.png")
if "close" in what:
    a = P.Place(lib, "row", (14, 12), lambda x, z: "stone", [(N, (4, 3), 0, 0, None)] + [("pipe", (4 + i, 8 + k), 0, 5, None) for i in (0, 2, 4) for k in range(2)], [(9.9, 5.4), (6.0, 8.7)])
    P.save(a.eye(dict(pos=(12.6 * 16, 12.8, 8.6 * 16), yaw=-68, pitch=14), 1200, 1000), out / "world-east.png")
    P.save(a.eye(dict(pos=(2.6 * 16, 12.8, 1.4 * 16), yaw=128, pitch=16), 1200, 1000), out / "world-back.png")
if "sil" in what:
    ims = [R.render(lib, R.iso(1), R.placed(lib.mesh(n), *lib.footprint(n), (0, 0)))[0] for n in (N, "oil-refinery", "lab", "chemical-plant", "storage-tank", "beacon", "assembling-machine-3")]
    im = Image.new("RGB", (sum(i.width + 24 for i in ims), max(i.height for i in ims) + 20), (182, 186, 189))
    x = 10
    for i in ims:
        im.paste((18, 19, 20), (x, im.height - i.height - 10), P.mask_of(i))
        x += i.width + 24
    P.save(im, out / "world-sil.png")
if "top" in what:
    ims = [R.render(lib, R.top(3), lib.mesh(n))[0] for n in (N, "oil-refinery", "lab", "chemical-plant")]
    im = Image.new("RGB", (sum(i.width + 20 for i in ims) + 10, 520), (125, 128, 125))
    x = 10
    for i in ims:
        im.paste(i.convert("RGB"), (x, 15), P.mask_of(i))
        x += i.width + 20
    P.save(im, out / "world-top.png")
