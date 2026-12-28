"""Scratch views: a row of three beside an assembler and the chemical plant."""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_shared2"))
import present as P, render as R
lib = P.load("fp-centrifuge")
out = P.OUT / "fp-centrifuge" / "sheets"
what = sys.argv[1:] or ["iso", "eye", "sil", "top"]
N = "centrifuge"
items = [("assembling-machine-3", (1, 2), 0, 0, None)] + [(N, (5 + 3 * i, 2), 0, 0, {"work": .3 + .07 * i}) for i in range(3)] + [("chemical-plant", (15, 2), 0, 0, None)]
items += [("express-transport-belt", (x, 6), 4, 0, None) for x in range(19)] + [("fast-inserter", (x, 5), 0, 0, {"arm_rot": .1 * (x % 5)}) for x in (2, 6, 9, 12, 16)]
pl = P.Place(lib, "row", (19, 9), lambda x, z: "stone", items, [(8.2, 7.6), (13.5, 5.3)])
if "iso" in what:
    P.save(pl.iso(2), out / "row-iso.png")
if "eye" in what:
    P.save(pl.eye(dict(pos=(3.2 * 16, 12.8, 8.6 * 16), yaw=42, pitch=10), 1600, 900), out / "row-eye.png")
    P.save(pl.eye(dict(pos=(9.6 * 16, 12.8, 8.2 * 16), yaw=0, pitch=22), 1600, 900), out / "row-foot.png")
if "spin" in what:                                       # the wheels a few frames apart
    ims = [R.render(lib, R.iso(3), lib.mesh(N, 0, {"work": .3 + .02 * k}))[0] for k in range(4)]
    im = Image.new("RGB", (4 * ims[0].width, ims[0].height), (182, 186, 189))
    for k, i in enumerate(ims):
        im.paste(i.convert("RGB"), (k * i.width, 0), P.mask_of(i))
    P.save(im, out / "spin.png")
if "night" in what:                                      # only what gives light keeps its colour
    from PIL import ImageChops
    ims = [R.render(lib, R.iso(3), lib.mesh(N))[0], R.render(lib, R.top(5), lib.mesh(N))[0]]
    im = Image.new("RGB", (sum(i.width + 20 for i in ims), max(i.height for i in ims)), (14, 16, 22))
    x = 0
    for i in ims:
        lit = i.getchannel("A").point(lambda v: 255 if 0 < 255 - v < 60 else 0)
        c = Image.composite(i.convert("RGB"), i.convert("RGB").point(lambda v: int(v * .16)), lit)
        im.paste(c, (x, 0), P.mask_of(i))
        x += i.width + 20
    P.save(im, out / "night.png")
if "sil" in what:
    ims = [R.render(lib, R.iso(2), R.placed(lib.mesh(n), *lib.footprint(n), (0, 0)))[0] for n in (N, "chemical-plant", "lab", "electric-furnace", "storage-tank", "assembling-machine-3", "beacon")]
    ims += [R.render(lib, R.top(4), lib.mesh(N))[0]]
    w = sum(i.width + 30 for i in ims)
    im = Image.new("RGB", (w, max(i.height for i in ims) + 20), (182, 186, 189))
    x = 10
    for i in ims:
        im.paste((18, 19, 20), (x, im.height - i.height - 10), P.mask_of(i))
        x += i.width + 30
    P.save(im, out / "sil.png")
if "top" in what:
    from functools import reduce
    names = [N, N, N, "lab", "chemical-plant", "assembling-machine-3"]
    ims = [R.render(lib, R.top(3), lib.mesh(n))[0] for n in names]
    im = Image.new("RGB", (6 * 160 + 40, 176), (125, 128, 125))
    for j, i in enumerate(ims):
        im.paste(i.convert("RGB"), (j * 144 + 10 + (j > 2) * 16 * (j - 2), 16), P.mask_of(i))
    P.save(im, out / "row-top.png")
