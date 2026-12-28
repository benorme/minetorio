"""Scratch views of the recycler: a row at work, eye level, silhouettes, plan."""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_shared2"))
import present as P, render as R                                 # noqa: E402
N = "recycler"
lib = P.load("fp-recycler")
out = P.OUT / "fp-recycler" / "sheets"
out.mkdir(parents=True, exist_ok=True)
what = sys.argv[1:] or ["iso", "eye", "sil", "top"]
items = [("assembling-machine-3", (1, 3), 0, 0, None)] + [(N, (5 + 2 * i, 2), 0, 0, {"work": .3 + .37 * i}) for i in range(4)] + [("electric-furnace", (14, 3), 0, 0, None)]
items += [("express-transport-belt", (x, 1), 4, 0, None) for x in range(18)] + [("express-transport-belt", (x, 7), 4, 0, None) for x in range(18)]
items += [("fast-inserter", (x, 6), 0, 0, {"arm_rot": .1 * (x % 5)}) for x in (2, 5, 8, 9, 12, 15)]
pl = P.Place(lib, "row", (18, 10), lambda x, z: "stone", items, [(8.4, 8.6), (13.6, 4.3), (4.4, .4)])
if "iso" in what:
    P.save(pl.iso(2), out / "row-iso.png")
if "eye" in what:
    P.save(pl.eye(dict(pos=(3.2 * 16, 12.8, -1.2 * 16), yaw=140, pitch=6), 1500, 850), out / "row-north.png")
    P.save(pl.eye(dict(pos=(15.6 * 16, 12.8, 9.6 * 16), yaw=305, pitch=10), 1500, 850), out / "row-south.png")
    P.save(pl.eye(dict(pos=(9.9 * 16, 60, 9.6 * 16), yaw=345, pitch=-32), 1500, 850), out / "row-over.png")
if "sil" in what:
    names = (N, "assembling-machine-3", "chemical-plant", "electric-mining-drill", "electric-furnace", "storage-tank", "locomotive")
    ims = [R.render(lib, R.iso(2), R.placed(lib.mesh(n), *lib.footprint(n), (0, 0)))[0] for n in names]
    ims += [R.render(lib, R.iso(2), R.placed(lib.mesh(N), 2, 4, (0, 0), 4))[0], R.render(lib, R.top(4), lib.mesh(N))[0]]
    im = Image.new("RGB", (sum(i.width + 30 for i in ims), max(i.height for i in ims) + 20), (182, 186, 189))
    x = 10
    for i in ims:
        im.paste((18, 19, 20), (x, im.height - i.height - 10), P.mask_of(i))
        x += i.width + 30
    P.save(im, out / "sil.png")
if "top" in what:
    names = [N, N, N, "assembling-machine-3", "electric-mining-drill", "chemical-plant"]
    ims = [R.render(lib, R.top(3), lib.mesh(n))[0] for n in names]
    im = Image.new("RGB", (sum(i.width + 12 for i in ims) + 10, 410), (125, 128, 125))
    x = 10
    for i in ims:
        im.paste(i.convert("RGB"), (x, 12), P.mask_of(i))
        x += i.width + 12
    P.save(im, out / "plan.png")
if "close" in what:
    a = R.render(lib, R.iso(8), R.placed(lib.mesh(N), 2, 4, (0, 0)))[0]
    c = R.render(lib, R.iso(8), R.placed(lib.mesh(N), 2, 4, (0, 0), 4))[0]
    im = Image.new("RGB", (a.width + c.width + 20, max(a.height, c.height)), (182, 186, 189))
    im.paste(a.convert("RGB"), (0, 0), P.mask_of(a)), im.paste(c.convert("RGB"), (a.width + 20, 0), P.mask_of(c))
    P.save(im, out / "close.png")
