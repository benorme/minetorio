import sys, math
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H), str(H.parent / "bw-field"), str(H.parent / "_shared2")]
import palette
palette.PAINTS["foil"] = "#8a6f3a"; palette.PALETTE = palette.make()
from painters import *
from painters import _round
from kit.model import image
from PIL import Image
def vor(d=0, seed=0, s=7, g=1.5, hi=1.3):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                best = []
                for i in range(int(x // s) - 1, int(x // s) + 2):
                    for j in range(int(y // s) - 1, int(y // s) + 2):
                        px, py = (i + .1 + .8 * h01(i, j, 70 + seed)) * s, (j + .1 + .8 * h01(i, j, 80 + seed)) * s
                        best.append((math.hypot(x + .5 - px, (y + .5 - py) * 1.25), i, j, x + .5 - px, y + .5 - py))
                best.sort()
                r, i, j, dx, dy = best[0]
                a = h01(i, j, 90 + seed) * math.tau
                t = (dx * math.cos(a) + dy * math.sin(a)) / (s * .5)
                e = best[1][0] - r
                f.set(x, y, T("foil", d + g * t + (hi if e < 1.1 and t > 0 else -.7 if e < 1.1 else 0)))
    return Paint(fn)
def blobs(d=0, seed=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                n = noise(x + y * .5, y * 1.2, 5, 3 + seed); q = noise(x + 1 + (y + 1) * .5, (y + 1) * 1.2, 5, 3 + seed)
                f.set(x, y, T("foil", d + 2 * (n - .5) + 7 * (n - q)))
    return Paint(fn)
ims = []
for p in (vor(), vor(s=9, g=1.2), vor(s=6, g=1.8, hi=1.6), vor(s=10, g=1.6, hi=1.8), blobs(), blobs(.3, 5)):
    f = Face(50, 24, pal=palette.PALETTE); p(f); _round(f); ims.append(image(f).resize((400, 192), 0))
im = Image.new("RGB", (1230, 400), "#b5babd")
for k, i in enumerate(ims): im.paste(i, (k % 3 * 410, k // 3 * 200))
im.save(H.parents[2] / "local/art-directions/fp-crusher/wip/foil.png")
