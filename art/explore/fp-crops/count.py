"""Quads per stage, and how far each reaches: count.py <name> ..."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[3] / "local/art-directions/fp-crops/models"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared2"))
from kit.model import corners
for n in sys.argv[1:]:
    m = json.loads((R / (n + ".json")).read_text())
    for s in sorted({c for p in m["parts"] for c in p.get("shapes", [0])}):
        bs = [b for p in m["parts"] if s in p.get("shapes", [s]) for b in p["boxes"]]
        cs = [c for b in bs for c in corners(b["from"], b["to"], (b["rotation"]["axis"], b["rotation"]["angle"], b["rotation"]["origin"]) if "rotation" in b else None)]
        w = m["footprint"][0] * 16
        print("%-12s %d  %3d quads  %4.1f blocks tall  reach %.1f blocks" % (n, s, sum(len(b["faces"]) for b in bs), max(c[1] for c in cs) / 16, max(max(abs(c[0] - w), abs(c[2] - w)) for c in cs) / 16))
