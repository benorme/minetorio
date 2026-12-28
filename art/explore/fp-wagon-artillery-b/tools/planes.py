"""Faces that share a plane, turned boxes included (the shared checker skips those): prints pairs whose texels differ where they overlap."""
import json, math, sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import render as R                                                # noqa: E402
D = ROOT / "local/art-directions/fp-wagon-artillery-b/models"
NAME = sys.argv[1] if len(sys.argv) > 1 else "artillery-wagon"
lib = R.Library(D, {}, False)
im = Image.open(D / (NAME + ".png")).convert("RGBA")
dot, cross = R.dot, R.cross
for pose in ({"progress": 0}, {"progress": 1}):
    Q, n_, same = [], 0, 0
    for q in lib.mesh(NAME, 0, pose):
        p, u, v, w, h, ref, uv, *_ = q
        p, u, v = [c * 2 for c in p], [c * 2 for c in u], [c * 2 for c in v]        # back to the model's own pixels
        n = cross(u, v)
        Q.append((p, u, v, w, h, uv, n, dot(n, p)))
    for i, a in enumerate(Q):
        for b in Q[i + 1:]:
            if dot(a[6], b[6]) < .9999 or abs(dot(a[6], b[0]) - a[7]) > .03:
                continue
            bad = tot = 0
            s = max(1, min(a[3], a[4]) / 12)
            for x in range(int(a[3] * 2)):
                for y in range(int(a[4] * 2)):
                    X, Y = x / 2 + .25, y / 2 + .25
                    P = [a[0][k] + a[1][k] * X + a[2][k] * Y - b[0][k] for k in range(3)]
                    U, V = dot(P, b[1]), dot(P, b[2])
                    if .05 < U < b[3] - .05 and .05 < V < b[4] - .05:
                        c, d = im.getpixel((a[5][0] + int(X), a[5][1] + int(Y))), im.getpixel((b[5][0] + int(U), b[5][1] + int(V)))
                        if c[3] and d[3]:
                            tot += 1
                            bad += c != d
            same += tot > 0
            if bad > 3:
                n_ += 1
                print(pose, bad / 4, "of", tot / 4, "px", [round(c, 1) for c in a[0]], a[3:5], "|", [round(c, 1) for c in b[0]], b[3:5], "n", [round(c, 2) for c in a[6]])
    print(pose, n_, "pairs differ,", same, "share a plane at all")
