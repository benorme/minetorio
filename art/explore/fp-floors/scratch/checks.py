"""What the shared checker cannot see: the sheets' colours, their seams, their repeats and how even they are from afar."""
import json
import numpy as np
from scene import *                                              # noqa: F403
allowed = {tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for ms in json.loads((M / "palette.json").read_text()).values() for r in ms.values() for c in r}
L = lambda a: a @ np.array([.299, .587, .114])                  # noqa: E731
print("%-34s %6s %7s %7s %7s %8s %8s %8s %8s" % ("sheet", "light", "colours", "seam", "within", "repeat8", "repeat16", "repeat32", "tiles sd"))
for f in sorted(M.glob("*_sheet*.png")):
    a = np.asarray(Image.open(f).convert("RGB")).astype(float)
    odd = {c for _, c in Image.open(f).convert("RGB").getcolors(1 << 20)} - allowed
    P4 = [L(a[y:y + 256, x:x + 256]) for y in (0, 256) for x in (0, 256)]
    seam = np.mean([np.abs(p[:, 255] - q[:, 0]).mean() + np.abs(p[255] - q[0]).mean() for p in P4 for q in P4]) / 2
    within = np.mean([np.abs(np.diff(p, axis=0))[31:255:32].mean() + np.abs(np.diff(p, axis=1))[:, 31:255:32].mean() for p in P4]) / 2
    n = 16                                       # 128 by 128 tiles, laid by the rule, 8 px to a cell
    big = np.block([[P4[patch(x, z)].reshape(32, 8, 32, 8).mean((1, 3)) for x in range(n)] for z in range(n)])
    big -= big.mean()
    rep = [max(float((big[:, :-d * 4] * big[:, d * 4:]).mean() / big.var()), float((big[:-d * 4] * big[d * 4:]).mean() / big.var())) for d in (8, 16, 32)]
    tiles = big.reshape(n * 8, 4, n * 8, 4).mean((1, 3)).std()
    print("%-34s %6.1f %7s %7.2f %7.2f %8.2f %8.2f %8.2f %8.2f" % (f.stem, L(a.reshape(-1, 3)).mean(), "ok" if not odd else "BAD %d" % len(odd), seam, within, *rep, tiles))

# the one-tile models against the floor as the scenes lay it: every neighbourhood of one tile, all its neighbours the same or bare
import itertools                                                 # noqa: E402
AROUND = {1: (0, -1), 2: (1, 0), 4: (0, 1), 8: (-1, 0), 16: (1, -1), 32: (1, 1), 64: (-1, 1), 128: (-1, -1)}
CODES = [c for c in range(256) if all(not c & b or (c & p and c & q) for b, p, q in ((16, 1, 2), (32, 2, 4), (64, 4, 8), (128, 8, 1)))]
for n in FIVE:
    lb, worst = P.R.Library(M, ao=False), 0
    for code, plain in itertools.product(CODES, (0, 1) if "hazard" in n else (0,)):
        near = {(3 + d[0], 5 + d[1]): bool(code & b) for b, d in AROUND.items()}
        other = n.replace("hazard-", "") if plain else None
        at = lambda x, z: n if (x, z) == (3, 5) or near.get((x, z)) else other          # noqa: E731
        a = np.asarray(tile_image(at, 3, 5).convert("RGB")).astype(int)
        b = np.asarray(R.Canvas(32, 32).quads(lb, R.top(2), lb.mesh(n, code + 256 * plain)).image()).astype(int)
        if code != 255:                          # wholly surrounded hazard floor wears the other sheet
            worst = max(worst, int((np.abs(a - b).max(2) > 0).sum()))
    print("%-26s texels that differ between model and scene, worst of %d neighbourhoods: %d" % (n, len(CODES) * (2 if "hazard" in n else 1), worst))
