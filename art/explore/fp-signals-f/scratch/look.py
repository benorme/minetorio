"""python3 look.py  ->  peek-look.png: as the review sheet shows it: three states of each from the south-east, and by eye"""
import sys
from pathlib import Path
R0 = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(R0 / "_shared2"))
import present as P                                             # noqa: E402
from PIL import Image                                            # noqa: E402
lib = P.load("fp-signals-f")
ims = []
for k in ("rail-signal", "rail-chain-signal"):
    ims += [P.machine_iso(lib, k, [0, 1, 2], 900), P.machine_eye(lib, k, [0, 1, 2], 1000, 700)]
W = max(ims[0].width + ims[1].width, ims[2].width + ims[3].width) + 10
H = max(i.height for i in ims[:2]) + max(i.height for i in ims[2:]) + 10
out = Image.new("RGB", (W, H), P.BG)
out.paste(ims[0], (0, 0)), out.paste(ims[1], (ims[0].width + 10, 0))
y = max(i.height for i in ims[:2]) + 10
out.paste(ims[2], (0, y)), out.paste(ims[3], (ims[2].width + 10, y))
out.save(R0.parents[1] / "local/art-directions/fp-signals-f/peek-look.png")
print(out.size)
