"""The pod shut and open, side by side, then in the yard's company. Run from the repo root.
Writes sheets/states.png and sheets/company.png in this task's own output folder."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
from PIL import Image                                            # noqa: E402

SLUG = "fp-cargo-pod"
lib = P.load(SLUG)
out = ROOT / "local/art-directions" / SLUG / "sheets"
grass = lambda x, z: "stone" if 2 <= x < 10 and 2 <= z < 8 else "grass"      # noqa: E731
shut, open_ = {"progress": 0}, {"progress": 1}
pl = P.Place(lib, "states", (12, 10), grass, [("cargo-pod", (3, 4), 0, 0, shut), ("cargo-pod", (7, 4), 0, 0, open_)], [(5.3, 5.6)])
iso = pl.iso(4)
eye = pl.eye(dict(pos=(6.6 * 16, 12.8, 9.2 * 16), yaw=-14 + 0, pitch=2, fov=60), 1600, 800)
im = Image.new("RGB", (max(iso.width, eye.width), iso.height + eye.height + 20), P.BG)
im.paste(iso, ((im.width - iso.width) // 2, 0)), im.paste(eye, ((im.width - eye.width) // 2, iso.height + 20))
P.save(im, out / "states.png")
items = [("lab", (1, 1), 0, 0, None), ("beacon", (5, 1), 0, 0, None), ("assembling-machine-3", (9, 1), 0, 0, None), ("stone-furnace", (13, 2), 0, 0, None),
         ("cargo-pod", (3, 6), 0, 0, open_), ("cargo-pod", (6, 7), 4, 0, shut), ("cargo-pod", (9, 6), 8, 0, open_), ("storage-tank", (12, 6), 0, 0, None)]
c = P.Place(lib, "company", (17, 11), lambda x, z: "stone" if 2 <= x < 11 and 5 <= z < 10 else "grass", items, [(4.6, 7.6), (8, 8.5)])
a, e = c.iso(2), c.eye(dict(pos=(3 * 16, 12.8, 10.6 * 16), yaw=24, pitch=6, fov=70), 1400, 760)
im = Image.new("RGB", (max(a.width, e.width), a.height + e.height + 20), P.BG)
im.paste(a, ((im.width - a.width) // 2, 0)), im.paste(e, ((im.width - e.width) // 2, a.height + 20))
P.save(im, out / "company.png")
print(out / "states.png", out / "company.png")
