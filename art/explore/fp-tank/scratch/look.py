"""Scratch: big crops of the tank, and the tank in company. Run from the repo root."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P, render as R
OUT = Path(__file__).resolve().parent
lib = P.load("fp-tank")
def one(d, k, pose=None, name="tank"):
    w, h = lib.footprint(name)
    return R.render(lib, R.iso(k), R.placed(lib.mesh(name, 0, pose), w, h, (0, 0), d))[0]
def flat(c, bg=(182, 186, 189)):
    from PIL import Image
    im = Image.new("RGB", (c.width + 20, c.height + 20), bg)
    im.paste(c.convert("RGB"), (10, 10), P.mask_of(c)); return im
def row(ims):
    from PIL import Image
    W, H = sum(i.width for i in ims), max(i.height for i in ims)
    im = Image.new("RGB", (W, H), (182, 186, 189)); x = 0
    for i in ims: im.paste(i, (x, (H - i.height) // 2)); x += i.width
    return im
if __name__ == "__main__":
    pose = eval(sys.argv[1]) if len(sys.argv) > 1 else None
    row([flat(one(0, 7, pose)), flat(one(4, 7, pose))]).save(OUT / "big1.png")
    row([flat(one(8, 7, pose)), flat(one(12, 7, pose))]).save(OUT / "big2.png")
