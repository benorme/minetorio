"""Telling them apart: near and far shapes against each other as they shrink, in colour and in black, from above and below."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R
from PIL import Image
lib = P.load("fp-robots", ao=False)
UP = lambda s: R.Ortho((s, 0, 0), (0, 0, -s), (0, -1, 0))                 # noqa: E731
ISO = lambda s: R.iso(s / 2)                                             # noqa: E731
UND = lambda s: R.Ortho((s, 0, s), (-s / 2, -s, s / 2), (1, -1, -1))      # noqa: E731
CAMS = [("above", R.top), ("at an angle", ISO), ("from below", UND), ("straight below", UP)]
SIZES = (6, 2.4, 1.2, .8, .5)                    # px to a unit; a block is 8 units
im = Image.new("RGB", (2300, 1720), P.BG)
im.paste((150, 186, 232), (1150, 0, 2300, 1720)), im.paste((109, 148, 71), (0, 0, 1150, 860))
y = 20
for black in (0, 1):
    for n, name in (("logistic-robot", "logistic"), ("construction-robot", "construction")):
        for sh in (0, 1):
            for c, (cap, cam) in enumerate(CAMS):
                x = 20 + c * 575
                for s in SIZES:
                    q, *_ = R.render(lib, cam(s), R.placed(lib.mesh(n, sh, {"progress": 0}), 1, 1, (0, 0), 6))
                    m = P.mask_of(q)
                    im.paste((18, 19, 20) if black else q.convert("RGB"), (x, y + 95 - q.height // 2) + ((x + q.width, y + 95 - q.height // 2 + q.height) if black else ()), m)
                    x += q.width + 22
                P.text(im, (20 + c * 575, y + 188), "%s, %s, %s" % (name, "far shape" if sh else "near", cap), 15, P.INK)
            y += 212
im.save(ROOT / "local/art-directions/fp-robots/sheets/look-far.png")
