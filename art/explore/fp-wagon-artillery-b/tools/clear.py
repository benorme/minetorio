"""Does the gun clear its own hull? Every moving face, sampled, at every heading, level to raised, in and out of recoil."""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(ROOT / "art/explore/bw-field"), str(ROOT / "art/explore/_shared2")]
from kit.model import DIRS, spin                                  # noqa: E402
m = json.loads((ROOT / "local/art-directions/fp-wagon-artillery-b/models/artillery-wagon.json").read_text())
RING, TRUN = (32, 0, 112), (32, 80, 108)


def hits(x, y, z):
    """The hull, and what stands on its deck."""
    x -= 32
    if 27 <= y <= 41.9:
        k = (y - 27) / 15
        return abs(x) < 30 - 8 * k and -16 + 20 * k < z < 182 - 20 * k and not (y > 40.9 and math.hypot(x, z - 112) < 24) and "hull"
    if y > 41.9:
        if abs(x) < 9 and 13 < z < 24 and y < 72 or abs(x) < 7 and 7 < z < 31 and y < 70:
            return "crutch"
        if 7 < z < 35 and 12 < abs(x) < 20 and y < 51:
            return "shell"
        if y < 49 and math.hypot(x + 10, z - 48) < 7.5 or y < 44 and 3 < x < 17 and 41 < z < 55:
            return "cupola or hatch"


def pts(p):
    for b in p["boxes"]:
        lo, hi, r = b["from"], b["to"], b.get("rotation")
        for d in b["faces"]:
            n, ua, _, va, _ = DIRS[d]
            a = 3 - ua - va
            for i in range(0, hi[ua] - lo[ua] + 1, max(1, min(3, hi[ua] - lo[ua]))):
                for j in range(0, hi[va] - lo[va] + 1, max(1, min(3, hi[va] - lo[va]))):
                    q = [0, 0, 0]
                    q[ua], q[va], q[a] = lo[ua] + i, lo[va] + j, hi[a] if n[a] > 0 else lo[a]
                    yield spin(q, (r["axis"], r["angle"], r["origin"])) if r else tuple(q)


P = {p["name"]: list(pts(p)) for p in m["parts"]}
bad, far, wide = {}, {}, {}
for e in (0, 8, 16, 24, 32):
    for rec in (0, 9):
        if rec and e < 32:
            continue
        cloud = P["carriage"] + [spin(q, ((1, 0, 0), e, TRUN)) for q in P["cradle"]] + [spin((q[0], q[1], q[2] + rec), ((1, 0, 0), e, TRUN)) for q in P["barrel"]]
        for name, k in (("ahead", -1), ("behind", 1)):
            far[name, e, rec] = round(max(k * (q[2] - 112) for q in cloud))
        low = [q for q in cloud if q[1] < 73]
        for t in range(72):
            c, s = math.cos(math.radians(5 * t)), math.sin(math.radians(5 * t))
            for x, y, z in low:
                h = hits(32 + (x - 32) * c - (z - 112) * s, y, 112 + (x - 32) * s + (z - 112) * c)
                if h:
                    bad.setdefault((h, e, rec), []).append((5 * t, round(x), round(y), round(z)))
print("reach from the ring:", far)
print("widest when travelling:", max(abs(q[0] - 32) for q in P["carriage"]))
for k, v in bad.items():
    print("HITS", k, len(v), v[:4])
print("clear" if not bad else "")
