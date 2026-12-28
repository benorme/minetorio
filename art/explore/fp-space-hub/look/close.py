"""The hub large, and both as black shapes."""
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                              # noqa: E402

lib = P.load("fp-space-hub", True)
a = P.machine_iso(lib, "space-platform-hub", target=1600)
a.save(sys.argv[1] + "/hub.png")
im = Image.new("RGB", (1500, 560), P.BG)
x = 20
for k in ("space-platform-hub", "cargo-bay", "storage-tank", "lab", "electric-furnace"):
    c = P.iso_cell(lib, "", tuple(lib.footprint(k)), P.group(lib, [(k, (0, 0), 0, 0, None)]), 1, black=True)
    c.draw(im, x + c.l, 330 + c.u - 180)
    x += int(c.l + c.r) + 20
im.save(sys.argv[1] + "/sil.png")
print(a.size)
