#!/usr/bin/env python3
"""The one colour a thing has for whoever sees only blocks: a map, and the land far away, which other mods draw from the blocks.

A block carries one of TONES, so there are few of them. Which one a model gets is measured: the mean of what it shows from straight
above, of a crown all its leaves, and over all its looks if it is of nature. `build.py` calls `table` and writes `tones.json` (the
tones, and for each model the number of its own) and a plain square of every tone. No model may be further than FAR from its tone: the
build says so, and `python3 art/tones.py --gather 48` prints a new list for the models that are there. `Look` in the mod has as many
names as there are tones.
"""
import argparse, io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image

ASSETS = Path(__file__).resolve().parent.parent / "mod/src/main/resources/assets/throughput"
TONES = (
    0x1c1c1c, 0x26272a, 0x393521, 0x373131, 0x563527, 0x39373b, 0x443c2f, 0x3b452d, 0x353847, 0x3d433f, 0x533c3e, 0x494739,
    0x584534, 0x5e463c, 0x4f5339, 0x704a32, 0x474b4e, 0x5e4f3d, 0x4f5a3a, 0x575a3d, 0x54534b, 0x3b5757, 0x684e4d, 0x6b5c3b,
    0x515556, 0x645c4a, 0x595c58, 0x60645e, 0x6b7162, 0x816e5e, 0x696e70, 0x797067, 0x92853c, 0x726b7e, 0x707575, 0x857b67,
    0x967d59, 0x747a78, 0x8a816f, 0x828886, 0x948b78, 0x99917e, 0x71979b, 0xb0a99d, 0xa7b1b4, 0xaab8be, 0xa5c0d3, 0xb0c6d3,
)
FAR = 10                                        # of 255, as `off` counts
WEIGHTS = np.array((2, 4, 3)) / 9               # the eye is keenest on green
AXES = {"up": (1, 1), "down": (1, -1), "north": (2, -1), "south": (2, 1), "west": (0, -1), "east": (0, 1)}


def off(a, b):
    """How far two colours are apart."""
    return np.sqrt((((np.asarray(a, float) - np.asarray(b, float)) ** 2) * WEIGHTS).sum(-1))


def corners(box, face):
    """The place of a face's upper left texel corner, and the ways to its right and lower ends, as the mod reads faces."""
    (x0, y0, z0), (x1, y1, z1) = box["from"], box["to"]
    a, r, d = {"up": ((x0, y1, z0), (x1, y1, z0), (x0, y1, z1)), "down": ((x0, y0, z1), (x1, y0, z1), (x0, y0, z0)),
               "north": ((x1, y1, z0), (x0, y1, z0), (x1, y0, z0)), "south": ((x0, y1, z1), (x1, y1, z1), (x0, y0, z1)),
               "west": ((x0, y1, z0), (x0, y1, z1), (x0, y0, z0)), "east": ((x1, y1, z1), (x1, y1, z0), (x1, y0, z1))}[face]
    a, r, d = (np.array(v, float) for v in (a, r, d))
    n = np.zeros(3)
    n[AXES[face][0]] = AXES[face][1]
    if "rotation" in box:
        t = box["rotation"]
        k, o, w = np.array(t["axis"], float), np.array(t["origin"], float), np.radians(t["angle"])
        k /= np.linalg.norm(k)
        def turn(v):
            return v * np.cos(w) + np.cross(k, v) * np.sin(w) + k * (k @ v) * (1 - np.cos(w))
        a, r, d, n = turn(a - o) + o, turn(r - o) + o, turn(d - o) + o, turn(n)
    return a, r - a, d - a, n


def shown(model, images, shape):
    """The texels of one look that show from straight above, as [n, 3]; of a crown, which is upright planes of leaves, all there are."""
    at, up, col, side = [], [], [], []
    parts = [p for p in model["parts"] if p["boxes"] and p.get("lod") != "far" and shape in p.get("shapes", (shape,))]
    # What is there near by only is small stuff, unless there is nothing else: a cliff.
    for p in [p for p in parts if "lod" not in p] or parts:
        sheet = images(model["strips"][p["strip"]]["texture"] if "strip" in p else model["texture"])
        for b in p["boxes"]:
            for face, uv in b["faces"].items():
                u0, v0, u1, v1 = (int(v) for v in uv[:4])
                t = sheet[v0:v1, u0:u1]
                if not t.size:
                    continue
                a, r, d, n = corners(b, face)
                if n[1] < .2:
                    side.append(t[t[..., 3] > 0][:, :3])
                    continue
                s, q = (np.arange(t.shape[1]) + .5) / t.shape[1], (np.arange(t.shape[0]) + .5) / t.shape[0]
                pos = a + s[None, :, None] * r + q[:, None, None] * d
                solid = t[..., 3] > 0
                at.append(np.floor(pos[solid][:, (0, 2)]).astype(int))
                up.append(pos[solid][:, 1])
                col.append(t[solid][:, :3])
    if not sum(len(v) for v in at):
        return np.concatenate(side or [np.zeros((0, 3))])
    at, up, col = np.concatenate(at), np.concatenate(up), np.concatenate(col)
    order = np.lexsort((-up, at[:, 1], at[:, 0]))
    at, col = at[order], col[order]
    first = np.ones(len(at), bool)
    first[1:] = (at[1:] != at[:-1]).any(1)
    return col[first]


def land(model):
    """Whether it is something the land is made of: trees, rocks, cliffs."""
    return "wild" in model or "cliff" in model


def mean(model, images):
    """What a model shows from above, as r, g, b; None if that is nothing."""
    looks = {s for p in model["parts"] for s in p.get("shapes", ())} or {0}
    seen = sorted(looks) if land(model) else [0]
    seen = [m.mean(0) for m in (shown(model, images, s) for s in seen) if len(m)]
    return np.mean(seen, 0) if seen else None


def means(files):
    """Of every model among the files of a build, by name, and whether it is land."""
    kept = {}
    def images(name):
        path = "textures/%s.png" % name.split(":")[1]
        if path not in kept:
            kept[path] = np.asarray(Image.open(io.BytesIO(files[path])).convert("RGBA"))
        return kept[path]
    out = {}
    for path in sorted(files):
        if path.startswith("tpmodels/") and path != "tpmodels/index.json":
            m = json.loads(files[path])
            kept.clear()
            out[path[9:-5]] = mean(m, images) if "texture" in m else None, land(m)
    return {k: v for k, v in out.items() if v[0] is not None}


def gather(points, weight, n):
    """So many tones that no point is far from the nearest, in units of its weight: begun with the points that are furthest from all
    chosen before, then each moved to the middle of what is nearest to it. Always the same for the same points."""
    p, w = np.array(points), np.array(weight, float)
    def far(tones):
        return np.array([off(p, t) * w for t in tones])
    tones = [p[off(p, p.mean(0)).argmin()]]
    while len(tones) < n:
        tones.append(p[far(tones).min(0).argmax()])
    best = None
    for _ in range(100):
        d = far(tones)
        if best is None or d.min(0).max() < best[0] - 1e-9:
            best = d.min(0).max(), np.array(tones)
        near = d.argmin(0)
        for k in range(n):
            own = near == k
            if own.any():
                c = np.average(p[own], 0, w[own])
                for step in range(1, 60):                           # towards the furthest, less and less
                    c = c + (p[own][(off(p[own], c) * w[own]).argmax()] - c) / (step + 1) ** 1.2
                tones[k] = c
    tones = np.round(best[1])
    return tones[np.lexsort((tones @ WEIGHTS,))]


def table(files):
    """The files of the tones for the files of a build, and what is wrong."""
    tones = np.array([[t >> 16, t >> 8 & 255, t & 255] for t in TONES])
    own, errors = {}, []
    for name, (m, _) in means(files).items():
        d = off(tones, m)
        own[name] = int(d.argmin())
        if d.min() > FAR:
            errors.append("%s: from above it is #%02x%02x%02x, %.0f from the nearest tone, more than %d: art/tones.py" % (name, *np.round(m).astype(int), d.min(), FAR))
    out = {"tones.json": (json.dumps({"format": 1, "tones": ["%06x" % t for t in TONES], "models": own}, indent=1) + "\n").encode()}
    for i, t in enumerate(TONES):
        b = io.BytesIO()
        Image.new("RGB", (16, 16), (t >> 16, t >> 8 & 255, t & 255)).save(b, "PNG", optimize=True)
        out["textures/block/tone/%02d.png" % i] = b.getvalue()
    return out, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gather", type=int, metavar="N", help="print a list of N tones for the models that are there")
    ap.add_argument("assets", nargs="*", type=Path, default=[ASSETS], help="folders with models, the mod's own if none")
    a = ap.parse_args()
    all_ = {}
    for root in a.assets:
        files = {str(f.relative_to(root)): f.read_bytes() for sub in ("tpmodels", "textures/block") for f in (root / sub).rglob("*") if f.suffix in (".json", ".png")}
        all_.update({(str(root), k): v for k, v in means(files).items()})
    if a.gather:
        # What the land is made of is seen most: it counts twice.
        points = np.array([m for m, _ in all_.values()])
        t = gather(points, [1 + big for _, big in all_.values()], a.gather)
        d = np.min([off(points, x) for x in t], 0)
        print("furthest %.1f, on the whole %.1f" % (d.max(), d.mean()), file=sys.stderr)
        print("TONES = (" + ", ".join("0x%02x%02x%02x" % tuple(int(c) for c in x) for x in t) + ")")
    else:
        for (_, k), (m, _) in all_.items():
            print(k, *(round(c) for c in m))


if __name__ == "__main__":
    main()
