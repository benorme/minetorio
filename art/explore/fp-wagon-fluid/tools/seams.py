"""How far each flat of the barrel lands from where it should: python3 seams.py"""
import json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE.parent / "_shared2")]
sys.dont_write_bytecode = True
import render as R                                                # noqa: E402
m = json.loads((HERE.parents[2] / "local/art-directions/fp-wagon-fluid/models/fluid-wagon.json").read_text())
for b in m["parts"][next(i for i, p in enumerate(m["parts"]) if p["name"] == "body")]["boxes"]:
    d = [q - p for p, q in zip(b["from"], b["to"])]
    if d[2] == 164 and d[0] in (9, 10) and d[1] == 1 and b.get("rotation"):
        r = b["rotation"]
        t = R.rotate(r["axis"], r["angle"], r["origin"])
        P = [R.point(t, (x, b["to"][1], b["to"][2])) for x in (b["from"][0], b["to"][0])]
        print([tuple(round(v, 2) for v in p) for p in P], "radius %.2f" % (sum(math.hypot(p[0] - 32, p[1] - 43.5) for p in P) / 2))
