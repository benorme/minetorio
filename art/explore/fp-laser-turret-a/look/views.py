"""The three heads side by side, for judging them together:
    nice python3 art/explore/fp-laser-turret-a/look/views.py [aim]    -> local/art-directions/fp-laser-turret-a/sheets/three.png"""
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                       # noqa: E402
import render as R                        # noqa: E402
from PIL import Image                     # noqa: E402

N, W, H = "laser-turret", 780, 640
aim = float(sys.argv[1]) if len(sys.argv) > 1 else None
im = Image.new("RGB", (W * 3, H * 4), P.BG)
for k, v in enumerate("abc"):
    lib = P.load("fp-laser-turret-" + v)
    m = lib.mesh(N, 0, {} if aim is None else {"aim": aim})
    back = lib.mesh(N, 0, {"aim": .05, "work": .125})
    shots = [R.render(lib, R.iso(4), R.placed(m, 2, 2, (0, 0), 0))[0], R.render(lib, R.iso(4), R.placed(back, 2, 2, (0, 0), 12))[0], R.render(lib, R.top(8), back)[0]]
    for j, s in enumerate(shots):
        if s.width > W - 10 or s.height > H - 10:
            s.thumbnail((W - 10, H - 10))
        im.paste(s.convert("RGB"), (k * W + (W - s.width) // 2, j * H + (H - s.height) // 2), P.mask_of(s))
    im.paste(P.machine_eye(lib, N, None, W - 10, H - 10), (k * W, 3 * H))
f = ROOT / "local/art-directions/fp-laser-turret-a/sheets"
f.mkdir(exist_ok=True)
im.save(f / "three.png")
