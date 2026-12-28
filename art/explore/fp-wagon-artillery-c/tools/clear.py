"""Does the gun clear its own wagon? The wagon's faces are sampled into a height map for each stage of
`progress` (the outriggers, rest and cradle all move with it); every moving face of the gun is then turned
through every heading, 5 degrees at a time, and must stay above that map. Also prints the travelling reach."""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import render as R                                                # noqa: E402
D = ROOT / "local/art-directions/fp-wagon-artillery-c/models"
M = json.loads((D / "artillery-wagon.json").read_text())
GUN = ("carriage", "cradle", "barrel")
RING = 112
lib = R.Library(D, {}, False)


def points(parts, pose, step):
    keep = dict(lib.model("artillery-wagon"))
    names = {p["name"] for p in M["parts"] if (p["name"] in GUN) == parts}
    lib2 = lib.mesh("artillery-wagon", 0, pose)
    # the mesh keeps the parts' order: count the faces to find each part's
    out, i = [], 0
    for p in keep["parts"]:
        n = sum(len(b["faces"]) for b in p["boxes"])
        if p["name"] in names:
            for q in lib2[i:i + n]:
                o, u, v, w, h = q[:5]
                for a in range(0, math.ceil(w / step) + 1):
                    for b in range(0, math.ceil(h / step) + 1):
                        s, t = min(w, a * step), min(h, b * step)
                        out.append(tuple(2 * (o[k] + u[k] * s + v[k] * t) for k in range(3)))
        i += n
    assert i == len(lib2)
    return out


bad = 0
for prog, work in ((0, 0), (0, .125), (.1, 0), (.25, 0), (.5, 0), (.75, 0), (1, 0), (1, .125)):
    H = {}
    for x, y, z in points(False, {"aim": 0, "progress": prog, "work": work}, 1):
        k = round(x), round(z)
        if y > H.get(k, -99):
            H[k] = y
    top = max(H.values())
    cloud = points(True, {"aim": 0, "progress": prog, "work": work}, 2)
    low = [q for q in cloud if q[1] < top + 1]
    hits = {}
    for t in range(72):
        c, s = math.cos(math.radians(5 * t)), math.sin(math.radians(5 * t))
        for x, y, z in low:
            X, Z = 32 + (x - 32) * c - (z - RING) * s, RING + (x - 32) * s + (z - RING) * c
            h = H.get((round(X), round(Z)))
            if h is not None and y < h - .6 and math.hypot(X - 32, Z - RING) > 25.5:
                hits.setdefault(t * 5, []).append((round(X), round(y, 1), round(Z), round(h, 1)))
    bad += len(hits)
    print("progress %.2f recoil %.3f: highest fixed point %.1f; ahead of the ring %.0f, behind %.0f, up %.0f; %s" % (
        prog, work, top, RING - min(q[2] for q in cloud), max(q[2] for q in cloud) - RING, max(q[1] for q in cloud), "clear" if not hits else "HITS %s" % {k: v[:2] for k, v in list(hits.items())[:4]}))
    if prog in (0, 1):
        body = points(False, {"aim": 0, "progress": prog, "work": 0}, 1)
        print("   wagon x %.1f to %.1f, z %.1f to %.1f, lowest %.1f" % (*(f(q[k] for q in body) for k in (0, 2) for f in (min, max)), min(q[1] for q in body)))
print("clear at every heading" if not bad else "NOT CLEAR")
