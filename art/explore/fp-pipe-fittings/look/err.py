"""How far the grid throws each turned sheet of the bend and casing from its place."""
import sys, math
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H), str(H.parent / "bw-field"), str(H.parent / "_shared2")]
import fittings as F
real = F.sheet
def spy(p, C, t, u, w, h, *a, **k):
    if not isinstance(p, F.Probe):
        q = F.Probe(); real(q, C, t, u, w, h)
        n = F.line._x(t, u)
        e = [x - y for x, y in zip(q.c, C)]
        print("%-28s t %+.2f u %+.2f n %+.2f" % (tuple(round(v, 1) for v in C), F.dot(e, t), F.dot(e, u), F.dot(e, n)))
    return real(p, C, t, u, w, h, *a, **k)
F.sheet = spy
getattr(F, sys.argv[1])()
