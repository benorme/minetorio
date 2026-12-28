"""Does the gun clear its own hull? Every moving face, sampled, at every heading, level to raised, in and out of recoil."""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(ROOT / "art/explore/bw-field"), str(ROOT / "art/explore/_shared2")]
from kit.model import DIRS, spin                                  # noqa: E402
m = json.loads((ROOT / "local/art-directions/fp-wagon-artillery/models/artillery-wagon.json").read_text())
RING, TRUN = (32, 0, 112), (32, 80, 108)
half = lambda y: 20 + (y - 26) * 8 / 15 if y < 41 else 28 - (y - 41) * 10 / 24     # noqa: E731
cut = lambda z, y: z + (y - 26) * .75                             # noqa: E731


def hits(x, y, z):
    x = abs(x - 32)
    if y < 26 or not cut(-16, y) <= z <= cut(182, y):
        return False
    if y <= 41.9 and x > half(min(y, 41)) - 1.5 and x < 29:
        return "well side"
    if y < 60 and x < half(y) and (z < cut(37, y) or z > cut(148, y)):
        return "nose" if z < 100 else "locker"
    if x < 7 and 177 < z < 203 and y < 68 or x < 9 and 21 < z < 31 and y < 72:
        return "shell or rest"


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
