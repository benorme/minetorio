"""look.py <out folder> eye|roof|high|iso [floor ...]: one view of the working corner on each floor, day and night."""
import sys
from scene import *                                              # noqa: F403
out, what, names = sys.argv[1], sys.argv[2], sys.argv[3:] or FIVE
SKYN = (16, 22, 34)
ims = []
for n in names:
    f = field(n) if what != "low" else field(n)
    if what == "eye":
        c = f.eye(8.6, 1.6, 20.0, 20, -6, 960, 540)
    elif what == "low":
        c = f.eye(1.2, 1.6, 12.9, 82, -14, 960, 540)
    elif what == "roof":
        c = f.eye(-2.5, 14, 26, 42, -30, 960, 540)
    elif what == "high":
        c = f.top(1.5)
    elif what == "iso":
        c = f.iso(1, 60)
    im = c.image(P.BG)
    if what in ("eye", "roof"):
        ims += [im, c.night(P.BG)]
    else:
        ims.append(im)
    print(n, flush=True)
grid(ims, 2 if what in ("eye", "roof", "low") else 3).save("%s/fpfloors_%s.png" % (out, what))
