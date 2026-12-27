"""Field Plant's scenes with the late pair standing where the approved pair stand.
The foot scene is left out: it does not take its inserter from the shared layouts."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P
import layout as L
home = P.OUT / "fp-bulk-inserters"
swap = {"inserter": "bulk-inserter", "fast-inserter": "stack-inserter"}
def sub(fn):
    def g(*a, **k):
        out = fn(*a, **k)
        def fix(o):
            if isinstance(o, str): return swap.get(o, o)
            if isinstance(o, tuple): return tuple(map(fix, o))
            if isinstance(o, list): return [fix(x) for x in o]
            return o
        return fix(out)
    return g
for n in ("factory", "yard", "works"):
    if hasattr(L, n): setattr(L, n, sub(getattr(L, n)))
lib = P.load("fp-bulk-inserters")
for n, f in (("iso", P.scene_iso), ("yard", P.scene_yard), ("eye", P.scene_eye)):
    f(lib).convert("RGB").save(home / "sheets" / ("world-%s.png" % n))
