"""The four inserters side by side: large, at eye level, black, from above."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P
import version as V
lib = P.load("fp-bulk-inserters")
ks = ["inserter", "fast-inserter", "bulk-inserter", "stack-inserter"]
im = V.panels([(lib, k, k, "") for k in ks], most=4, same=True)
im = V.down([im, P.silhouettes(lib, W=im.width), P.top(lib, W=im.width)], 20)
im.convert("RGB").save(P.OUT / "fp-bulk-inserters/sheets/family.png")
