"""Eight moments of one stroke, from the north-east and the south-west, to look for parts that meet."""
import sys
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                             # noqa: E402
import render as R                                              # noqa: E402

lib = P.load("fp-burner-mining-drill")
im = Image.new("RGB", (2400, 1300), P.BG)
for i in range(8):
    for j, d in enumerate((4, 12)):
        t = R.render(lib, R.iso(2), R.placed(lib.mesh("burner-mining-drill", 0, {"work": i / 8 / .8}), 2, 2, (0, 0), d))[0]
        im.paste(t.convert("RGB"), (i * 300 + (300 - t.width) // 2, j * 650 + 640 - t.height), P.mask_of(t))
im.save(P.OUT / "fp-burner-mining-drill" / "sheets" / "frames.png")
