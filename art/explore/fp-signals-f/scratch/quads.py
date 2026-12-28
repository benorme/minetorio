import json
from pathlib import Path
D = Path(__file__).resolve().parents[4] / "local/art-directions/fp-signals-f/models"
for n in ("rail-signal", "rail-chain-signal"):
    m = json.loads((D / (n + ".json")).read_text())
    print(n, m["height"], "px", [sum(len(b["faces"]) for p in m["parts"] if k in p.get("shapes", [k]) for b in p["boxes"]) for k in range(3)], "quads a shape")
