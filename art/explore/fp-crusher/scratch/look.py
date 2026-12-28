"""Work-in-progress views of the crusher the presenter has no sheet for: in company, in silhouette, at night, at eye level."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from PIL import Image                                            # noqa: E402
lib = P.load("fp-crusher")
out = ROOT / "local/art-directions/fp-crusher/wip"
out.mkdir(exist_ok=True)
what = sys.argv[1:] or ["company", "eye", "shape"]
B = "transport-belt"
items = [("assembling-machine-3", (1, 2), 0, 0, None), ("crusher", (5, 2), 0, 0, None), ("crusher", (8, 2), 8, 0, {"work": .55}), ("crusher", (11, 3), 4, 0, {"work": .8}),
         ("chemical-plant", (15, 2), 0, 0, None), ("lab", (19, 2), 0, 0, None), ("inserter", (5, 5), 0, 0, {"arm_rot": .4}), ("inserter", (9, 5), 8, 0, {"arm_rot": .1}),
         ("electric-mining-drill", (15, 7), 0, 0, None), ("beacon", (19, 7), 0, 0, None), ("crusher", (12, 7.0), 0, 0, None)] + [(B, (x, 6), 4, 0, None) for x in range(0, 23)]
items = [i for i in items if not (i[0] == "crusher" and i[1] == (12, 7.0))] + [("crusher", (12, 7), 0, 0, None)]
pl = P.Place(lib, "co", (23, 11), lambda x, z: "stone", items, [(7.4, 5.4)])
if "company" in what:
    P.save(pl.iso(2), out / "company.png")
if "eye" in what:
    a = pl.eye(dict(pos=(12.5 * 16, 12.8, 11.5 * 16), yaw=-25, pitch=6), 1280, 720)
    b = pl.eye(dict(pos=(10.7 * 16, 12.8, 9.5 * 16), yaw=20, pitch=8), 1280, 720)
    im = Image.new("RGB", (2570, 720)); im.paste(a, (0, 0)); im.paste(b, (1290, 0)); P.save(im, out / "eye.png")
if "shape" in what:
    tiles = []
    for d in (0, 4, 8, 12):
        c = R.render(lib, R.iso(4), R.placed(lib.mesh("crusher", 0), 2, 3, (0, 0), d))
        c = c[0]
        k = Image.new("RGB", c.size, P.BG); k.paste((0, 0, 0), (0, 0), P.mask_of(c)); tiles.append(k)
    c = R.render(lib, R.top(8), lib.mesh("crusher", 0))[0]
    k = Image.new("RGB", c.size, P.BG); k.paste((0, 0, 0), (0, 0), P.mask_of(c)); tiles.append(k)
    im = Image.new("RGB", (sum(t.width + 20 for t in tiles), max(t.height for t in tiles)), P.BG)
    x = 0
    for t in tiles:
        im.paste(t, (x, 0)); x += t.width + 20
    P.save(im, out / "shape.png")
if "big" in what:
    c = R.render(lib, R.iso(8), R.placed(lib.mesh("crusher", 0), 2, 3, (0, 0), 0))[0]
    k = Image.new("RGB", c.size, P.BG); k.paste(c.convert("RGB"), (0, 0), P.mask_of(c)); P.save(k, out / "big.png")
