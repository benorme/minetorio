"""The ore side from a player's eyes, and the three drills in black."""
import sys
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                             # noqa: E402
import render as R                                              # noqa: E402

lib = P.load("fp-burner-mining-drill")
pl = P.Place(lib, "close", (12, 10), lambda x, z: "ore" if 2 < x < 9 and 2 < z < 9 else "grass",
             [("burner-mining-drill", (5, 5), 0, 0, {"work": .7})] + [("transport-belt", (x, 4), 4, 0, None) for x in range(0, 12)], [(7.6, 5.6)])
im = Image.new("RGB", (2400, 1500), P.BG)
for i, (x, z, y, p) in enumerate(((3.6, 3.0, 146, 20), (8.4, 3.1, 216, 20))):
    im.paste(pl.eye(dict(pos=(x * 16, 14, z * 16), yaw=y, pitch=p, fov=75), 1200, 900).convert("RGB"), (i * 1200, 0))
x = 40
for n, f in (("burner-mining-drill", 2), ("electric-mining-drill", 3), ("big-mining-drill", 5)):
    for d in (0, 4):
        t = R.render(lib, R.iso(1), R.placed(lib.mesh(n, 0), f, f, (0, 0), d))[0]
        im.paste((18, 19, 20), (x, 1460 - t.height), P.mask_of(t))
        x += t.width + 60
im.save(P.OUT / "fp-burner-mining-drill" / "sheets" / "close.png")
