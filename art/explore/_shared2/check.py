#!/usr/bin/env python3
"""Check a direction's exported models against the rules every direction shares.

    python3 art/explore/_shared2/check.py <slug>

Prints quads against budget for every hero, then warnings, then failures. Exit
code 1 if anything failed. The heroes are the round-one 19, or what heroes.json or
study.json lists. Over budget is a warning; over 1.5 times is a failure.
"""
import json
import math
import sys
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit.heroes import DUMP, HEROES, OUT                         # noqa: E402
from kit.model import DIRS, corners                              # noqa: E402
from present import glass_of, groups_of                          # noqa: E402
from render import POSE, Library                                 # noqa: E402

GROSS = 1.5
EDGE = {"north": 1, "east": 2, "south": 4, "west": 8}


def footprints():
    if not DUMP.exists():
        print("note: no prototype dump, using the footprints in kit/heroes.py")
        return {k: v[0] for k, v in HEROES.items()}
    out = {}
    for group in json.loads(DUMP.read_text()).values():
        for name, e in group.items():
            if isinstance(e, dict) and "collision_box" in e:
                (x0, y0), (x1, y1) = e["collision_box"][:2]
                if name in out:
                    continue
                out[name] = max(1, e.get("tile_width") or math.ceil(x1 - x0)), max(1, e.get("tile_height") or math.ceil(y1 - y0))
    return out


def texture(folder, ref, size, allowed, bad):
    f = folder / (ref.rsplit("/", 1)[1] + ".png")
    if not f.exists():
        bad("texture %s is missing" % f.name)
        return
    im = Image.open(f).convert("RGBA")
    if size and im.size != tuple(size):
        bad("%s is %dx%d, the model says %s" % (f.name, *im.size, size))
    odd = set()
    for _, c in im.getcolors(im.width * im.height):
        if c[3] not in (0, 255):
            bad("%s has partly clear texels; the game draws cutout" % f.name)
            break
        if c[3] and c[:3] not in allowed:
            odd.add("#%02x%02x%02x" % c[:3])
    if odd:
        bad("%s uses %d colours outside the declared palette: %s" % (f.name, len(odd), " ".join(sorted(odd)[:5])))


def check(lib, name, feet, allowed):
    fails, warns = [], []
    bad, warn = fails.append, warns.append
    m = lib.model(name)
    R = m.get("pixels_per_block", 16)
    if R != 32:
        bad("author at 32 pixels per tile (res=32); this model has %s" % R)
    # Vehicles run 7 tiles from centre to centre whatever their collision box says: 6 of body leaves the approved
    # gap. Field Plant's own first wagon, which stands in every task's scenes, still has the 5 of the box.
    long = name in ("cargo-wagon", "fluid-wagon", "artillery-wagon") and tuple(m["footprint"]) == (2, 6)
    if name in feet and tuple(m["footprint"]) != feet[name] and not long:
        bad("footprint %s, the dump says %s" % (m["footprint"], list(feet[name])))
    W, H = m["texture_size"]
    texture(lib.dir, m["texture"], (W, H), allowed, bad)
    for e in [m] + list(m.get("strips", {}).values()):
        if "emissive" in e:
            texture(lib.dir, e["emissive"], None, allowed, bad)
    for s in m.get("strips", {}).values():
        texture(lib.dir, s["texture"], (s["frame"][0], s["frame"][1] * s["frames"]), allowed, bad)
    fw, fd = m["footprint"][0] * R, m["footprint"][1] * R
    rects, planes, names = set(), {}, []
    for p in m["parts"]:
        if p["name"] in names:
            bad("two parts are called %s" % p["name"])
        if p.get("parent") and p["parent"] not in names:
            bad("%s: its parent must come first" % p["name"])
        names.append(p["name"])
        if "anim" in p and p["anim"]["driver"] not in {*POSE, "arm_ext"}:
            bad("%s: unknown driver %s" % (p["name"], p["anim"]["driver"]))
        moves = "anim" in p or "parent" in p
        for b in p["boxes"]:
            lo, hi, r = b["from"], b["to"], b.get("rotation")
            where = "%s: box %s %s" % (p["name"], lo, hi)
            if not all(isinstance(v, int) for v in lo + hi):
                bad(where + " is off the pixel grid")
            if not all(a < c for a, c in zip(lo, hi)):
                bad(where + " is empty")
            cs = corners(lo, hi, (r["axis"], r["angle"], r["origin"]) if r else None)
            if not moves and not m.get("overhang") and any(c[0] < -.5 or c[2] < -.5 or c[1] < -.5 or c[0] > fw + .5 or c[2] > fd + .5 for c in cs):
                bad(where + " leaves the footprint; move it, or set overhang=True if it should")
            for d, uv in b["faces"].items():
                n, ua, _, va, _ = DIRS[d]
                u0, v0, u1, v1 = uv
                tw, th = m["strips"][p["strip"]]["frame"] if "strip" in p else (W, H)
                if not (0 <= u0 < u1 <= tw and 0 <= v0 < v1 <= th):
                    bad("%s %s face is outside its texture" % (where, d))
                if (u1 - u0, v1 - v0) != (hi[ua] - lo[ua], hi[va] - lo[va]):
                    bad("%s %s face is not one texel per pixel" % (where, d))
                if "strip" not in p:
                    rects.add(tuple(uv))
                if not r:
                    ax = 3 - ua - va
                    planes.setdefault((p["name"] if moves else None, d, hi[ax] if n[ax] > 0 else lo[ax]), []).append((lo[ua], lo[va], hi[ua], hi[va], p))
    taken = bytearray(W * H)
    for u0, v0, u1, v1 in sorted(rects):
        if u0 < 1 or v0 < 1 or u1 >= W or v1 >= H or any(any(taken[v * W + u0 - 1:v * W + u1 + 1]) for v in range(v0 - 1, v1 + 1)):
            bad("the face at %s has no clear one-texel gutter" % ((u0, v0, u1, v1),))
            continue
        for v in range(v0 - 1, v1 + 1):
            taken[v * W + u0 - 1:v * W + u1 + 1] = b"\1" * (u1 - u0 + 2)
    n = 0
    for (_, d, plane), rs in planes.items():
        for i, a in enumerate(rs):
            for c in rs[i + 1:]:
                both = "shapes" not in a[4] or "shapes" not in c[4] or set(a[4]["shapes"]) & set(c[4]["shapes"])
                if both and a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]:
                    n += 1
                    if n <= 3:
                        bad("flicker: %s and %s both have an %s face at %d over %s" % (a[4]["name"], c[4]["name"], d, plane, (max(a[0], c[0]), max(a[1], c[1]), min(a[2], c[2]), min(a[3], c[3]))))
    if n > 3:
        bad("... and %d more overlapping faces" % (n - 3))
    if m["height"] > 7.5 * R:
        warn("%.1f tiles (%.1f blocks) tall; is that meant?" % (m["height"] / R, m["height"] / R * 2))
    shapes = HEROES[name][1] if name in HEROES else (0,)
    quads = {}
    for c in {*shapes, 0}:
        quads[c] = sum(len(b["faces"]) for p in m["parts"] if "shapes" not in p or c in p["shapes"] for b in p["boxes"])
        if not quads[c] and c in shapes:
            bad("shape %d draws nothing" % c)
    if name in HEROES and name == "transport-belt":
        if not any(p.get("shapes") and 1 in p["shapes"] and 0 not in p["shapes"] for p in m["parts"]):
            bad("shape 1 (the curve, fed from the west) is no different from the straight")
        if not any(2 in p.get("shapes", []) for p in m["parts"]):
            warn("no shape 2 (curve fed from the east); the sheets do not use it, the game will")
    if len(shapes) == 16:                       # walls and pipes must meet their neighbours
        for c in shapes:
            pts = [[p[i] + a * u[i] + b * v[i] for i in range(3)] for p, u, v, w, h, *_ in lib.mesh(name, c) for a in (0, w) for b in (0, h)]
            if not pts:
                continue
            ends = {"north": min(p[2] for p in pts) < .01, "south": max(p[2] for p in pts) > 15.99,
                    "west": min(p[0] for p in pts) < .01, "east": max(p[0] for p in pts) > 15.99}
            for side, bit in EDGE.items():
                if c & bit and not ends[side]:
                    bad("shape %d is joined to the %s but stops short of that edge" % (c, side))
    area = m["footprint"][0] * m["footprint"][1]
    budget = HEROES[name][2] if name in HEROES else 600 if area > 4 else 350 if area == 4 else 200 if area > 1 else 150
    most = max(quads.values())
    if most > budget * GROSS:
        bad("%d quads, budget %d" % (most, budget))
    elif most > budget:
        warn("%d quads, budget %d" % (most, budget))
    return most, budget, fails, warns


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    lib = Library(OUT / sys.argv[1] / "models")
    f = lib.dir / "palette.json"
    if not f.exists():
        raise SystemExit("no %s: run the direction's build.py first" % f)
    allowed = {tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for ms in json.loads(f.read_text()).values() for ramp in ms.values() for c in ramp}
    feet, fails, warns = footprints(), [], []
    heroes = list(dict.fromkeys(k for g in groups_of(sys.argv[1]) for k, *_ in g["models"]))
    lib.glass = glass_of(sys.argv[1], lib.dir)
    for name in [*heroes, *sorted(p.stem for p in lib.dir.glob("*.json") if p.stem not in heroes and p.stem != "palette")]:
        if not lib.has(name):
            fails.append(name + ": missing" + ("" if name not in HEROES else " (if this direction does not include it, list what it does in heroes.json)"))
            continue
        most, budget, a, b = check(lib, name, feet, allowed)
        m = lib.model(name)
        print("%-24s %4d / %d quads   %4dx%-4d %d px" % (name, most, budget, *m["texture_size"], m.get("pixels_per_block", 16)))
        fails += ["%s: %s" % (name, e) for e in a]
        warns += ["%s: %s" % (name, e) for e in b]
    print("".join("\nwarning  " + w for w in warns) + "".join("\nFAIL     " + e for e in fails))
    if fails:
        raise SystemExit("%d failures" % len(fails))
    print("all rules pass")


if __name__ == "__main__":
    main()
