"""Both robots large: corners from above, from below, plan, underside, front, side, silhouettes and far sizes."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P, render as R
from PIL import Image
OUT = ROOT / "local/art-directions/fp-robots/sheets"
lib = P.load("fp-robots", ao=False)
K, S = 7, 14


def under(k):
    """From below, off a corner."""
    return R.Ortho((2 * k, 0, 2 * k), (-k, -2 * k, k), (1, -1, -1))


VIEWS = [("front corner", R.iso(K), 10), ("front, other corner", R.iso(K), 6), ("rear corner", R.iso(K), 2), ("from below, front", under(K), 0), ("above, north up", R.top(S), 0),
         ("from straight below", R.Ortho((S, 0, 0), (0, 0, -S), (0, -1, 0)), 0), ("front", R.Ortho((-S, 0, 0), (0, -S, 0), (0, 0, -1)), 0), ("side", R.Ortho((0, 0, S), (0, -S, 0), (-1, 0, 0)), 0)]
ROWS = [("logistic-robot", 0, {"progress": 0}, "Logistic, empty"), ("logistic-robot", 3, None, "Logistic, loaded"), ("construction-robot", 0, None, "Construction"), ("construction-robot", 0, {"progress": 1}, "Construction, arms down")]
W, H = 400, 360
im = Image.new("RGB", (W * len(VIEWS), (H + 40) * len(ROWS)), P.BG)
for j, (n, sh, pose, name) in enumerate(ROWS):
    for i, (cap, cam, d) in enumerate(VIEWS):
        c, *_ = R.render(lib, cam, R.placed(lib.mesh(n, sh, pose), 1, 1, (0, 0), d))
        f = min(1, (W - 10) / c.width, (H - 10) / c.height)
        p = c.convert("RGB"), P.mask_of(c)
        if f < 1:
            p = [q.resize((round(c.width * f), round(c.height * f)), Image.LANCZOS) for q in p]
        im.paste(p[0], (i * W + (W - p[0].width) // 2, j * (H + 40) + (H - p[0].height) // 2), p[1])
        P.text(im, (i * W + W / 2, j * (H + 40) + H), (name + ": " if not i else "") + cap, 17, P.SOFT, "ma")
im.save(OUT / "look-large.png")
print(im.size)
