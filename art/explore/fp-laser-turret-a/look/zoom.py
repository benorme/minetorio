"""Close views of the three heads on magenta, where gaps show."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                       # noqa: E402
import render as R                        # noqa: E402
from PIL import Image                     # noqa: E402

N, S = "laser-turret", 640
im = Image.new("RGB", (S * 3, S * 3))
for k, v in enumerate("abc"):
    lib = P.load("fp-laser-turret-" + v)
    for j, (aim, eye, yaw, pitch) in enumerate(((.6, (4, 40, 52), 25, -14), (.42, (22, 44, 60), 10, -18), (.95, (40, 40, 52), -40, -14))):
        c = R.Canvas(S, S, (255, 60, 255, 255), persp=True)
        im.paste(c.quads(lib, R.Eye(S, S, eye, yaw, pitch, 62), R.placed(lib.mesh(N, 0, {"aim": aim}), 2, 2, (0, 0))).image(), (k * S, j * S))
im.save(ROOT / "local/art-directions/fp-laser-turret-a/sheets/zoom.png")
