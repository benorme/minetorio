"""This furnace between the approved stone and electric ones: the shared yard and
factory with one stone furnace swapped for it. Writes swap-*.png."""
import shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "art/explore/_shared2")]
import present as P
D = ROOT / "local/art-directions"
SLUG = "fp-steel-furnace-e"
for f in (D / "fp-stone-furnace-b/models").glob("stone-furnace*"):
    shutil.copyfile(f, D / SLUG / "models" / f.name)
lib = P.load(SLUG)
out = D / SLUG / "sheets"
def swap(fn, xs):
    def g(*a):
        return [("steel-furnace", *p[1:]) if p[0] == "stone-furnace" and p[1][0] in xs else p for p in fn(*a)]
    return g


L = P.L
L.factory, L.yard = swap(L.factory, (4, 7)), swap(L.yard, (18,))
L.ROW_B = tuple(tuple("steel-furnace" if k == "stone-furnace" else k for k in r) for r in L.ROW_B)
for n in sys.argv[1:]:
    im = P.scale_oblique(lib)[1] if n == "scale-night" else P.SHEETS[n][0](lib)
    P.save(im, out / ("swap-%s.png" % n))
