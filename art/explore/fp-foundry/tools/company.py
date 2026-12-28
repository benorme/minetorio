"""The foundry in company: Field Plant's yard with it standing where the refinery
does, since no shared scene places one. Writes swap-<scene>.png."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P
SLUG = "fp-foundry"
lib = P.load(SLUG)
real = P.L.yard


def yard(has):
    out = [("foundry", *p[1:]) if p[0] == "oil-refinery" else p for p in real(has)]
    return out + [("inserter", (25, 3), 12, 0, {"arm_rot": .4}), ("inserter", (28, 6), 0, 0, {"arm_rot": .2})]


P.L.yard = yard
for n in sys.argv[1:]:
    P.save(P.SHEETS[n][0](lib), ROOT / "local/art-directions" / SLUG / "sheets" / ("swap-%s.png" % n))
