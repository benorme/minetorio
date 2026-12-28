"""Do the moving parts pass through the hold at any point of the cycle?"""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parents[1] / "_shared2"))
from kit.model import spin
m = json.loads((H.parents[3] / "local/art-directions/fp-asteroid-collector/models/asteroid-collector.json").read_text())
parts = {p["name"]: p for p in m["parts"]}
solid = {"floor": ((8, 2, 3), (88, 8, 93)), "wall w": ((16, 8, 26), (21, 37, 76)), "wall e": ((75, 8, 26), (80, 37, 76)), "ped w": ((9, 8, 36), (23, 37, 52)), "ped e": ((73, 8, 36), (87, 37, 52)), "rear": ((14, 8, 74), (82, 32, 89))}
tri = lambda v: 1 - abs(2 * (v % 1) - 1)
hits = {}
for k in range(101):
    w = 5 * k / 100
    for n, p in parts.items():
        if n[:4] not in ("fore", "grab", "fing"):
            continue
        for b in p["boxes"]:
            r = b.get("rotation")
            lo, hi = b["from"], b["to"]
            for i in range(5):
                for j in range(5):
                    for l in (0, 1):
                        d = [hi[a] - lo[a] for a in range(3)]
                        thin = d.index(min(d)); o = [a for a in range(3) if a != thin]
                        q = [0, 0, 0]; q[thin] = lo[thin] + l * d[thin]; q[o[0]] = lo[o[0]] + d[o[0]] * i / 4; q[o[1]] = lo[o[1]] + d[o[1]] * j / 4
                        if r: q = spin(q, (r["axis"], r["angle"], r["origin"]))
                        c = p
                        while c:
                            a = c.get("anim")
                            if a: q = spin(q, (a["axis"], a.get("offset", 0) + a["scale"] * tri(a.get("rate", 1) * w), a["pivot"]))
                            c = parts.get(c.get("parent"))
                        for s, (u, v) in solid.items():
                            e = min(min(q[a] - u[a], v[a] - q[a]) for a in range(3))
                            if e > .5 and e > hits.get((n, s), (0,))[0]: hits[n, s] = (round(e, 1), k)
print(hits or "clear")
