#!/usr/bin/env python3
"""Build every model, texture and icon. Same input, same bytes.

    python3 art/build.py              build and check
    python3 art/build.py --check      build in memory, fail if the output on disk differs
    python3 art/build.py --preview    build, then render contact sheets to local/art-preview
    python3 art/build.py --preview belts lab    only those sheets
"""
import argparse
import importlib
import io
import json
import math
import pkgutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import models as model_pkg                                      # noqa: E402
from tp_art import effects, ground, icons                                # noqa: E402
from tp_art.model import DIRS, image                            # noqa: E402
from tp_art.palette import ALLOWED                              # noqa: E402

ASSETS = ROOT / "mod/src/main/resources/assets/throughput"
DUMP = ROOT / "local/factorio-run/data/script-output/data-raw-dump.json"


def families():
    for info in sorted(pkgutil.iter_modules(model_pkg.__path__), key=lambda i: i.name):
        yield info.name, importlib.import_module("models." + info.name)


def png(face, alpha=None):
    im = image(face)
    bad = {c for _, c in im.getcolors(65536)} - ALLOWED
    if bad:
        raise SystemExit("colour outside the palette: %s" % sorted(bad)[:3])
    if alpha:
        a = im.getchannel("A")
        a.putdata([v for row in alpha for v in row])
        im.putalpha(a)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=False, compress_level=9)
    return buf.getvalue()


# ---- rules -------------------------------------------------------------------
def footprints():
    """Tile footprints from the player's local prototype dump, if present."""
    if not DUMP.exists():
        print("note: no prototype dump, footprint check skipped")
        return None
    out = {}
    for group in json.loads(DUMP.read_text()).values():
        for name, e in group.items():
            if isinstance(e, dict) and "collision_box" in e and name not in out:
                box = e["collision_box"]
                if not (isinstance(box, list) and len(box) >= 2 and all(isinstance(p, list) for p in box[:2])):
                    continue
                (x0, y0), (x1, y1) = box[:2]
                out[name] = (max(1, e.get("tile_width") or math.ceil(x1 - x0)), max(1, e.get("tile_height") or math.ceil(y1 - y0)))
    return out


def check(m, feet):
    err = []
    if feet is not None and m.name.split("~")[0] not in feet:
        feet = None if m.virtual else feet      # kit pieces have no prototype
    W, H = m.sheet.w, m.sheet.h
    fw, fh = m.footprint[0] * 16, m.footprint[1] * 16
    if feet is not None and feet.get(m.name) != tuple(m.footprint):
        err.append("footprint %s, dump says %s" % (m.footprint, feet.get(m.name)))
    names = [p.name for p in m.parts]
    if len(set(names)) != len(names):
        err.append("duplicate part name")
    rects = {tuple(uv) for p in m.parts if not p.strip for b in p.boxes for uv in b.uv.values()}
    taken = bytearray(W * H)                        # every face owns a 1 px gutter
    for u0, v0, u1, v1 in sorted(rects):
        if u0 < 1 or v0 < 1 or u1 >= W or v1 >= H or any(any(taken[v * W + u0 - 1:v * W + u1 + 1]) for v in range(v0 - 1, v1 + 1)):
            err.append("face at %s has no clear gutter in the texture" % ((u0, v0, u1, v1),))
            continue
        for v in range(v0 - 1, v1 + 1):
            taken[v * W + u0 - 1:v * W + u1 + 1] = b"\1" * (u1 - u0 + 2)
    planes = {}
    for i, p in enumerate(m.parts):
        if p.parent and p.parent not in names[:i]:
            err.append("%s: parent must come first" % p.name)
        for b in p.boxes:
            if not all(isinstance(v, int) for v in b.lo + b.hi):
                err.append("%s: box off the grid %s %s" % (p.name, b.lo, b.hi))
            if not all(a < c for a, c in zip(b.lo, b.hi)):
                err.append("%s: empty box %s %s" % (p.name, b.lo, b.hi))
            if not p.moves and not m.overhang and not (b.lo[0] >= 0 and b.lo[2] >= 0 and b.hi[0] <= fw and b.hi[2] <= fh and b.lo[1] >= 0):
                err.append("%s: static box leaves the footprint %s %s" % (p.name, b.lo, b.hi))
            for d, (u0, v0, u1, v1) in b.uv.items():
                tw, th = m.strips[p.strip]["frame"] if p.strip else (W, H)
                if not (0 <= u0 < u1 <= tw and 0 <= v0 < v1 <= th):
                    err.append("%s: %s face outside its texture" % (p.name, d))
                if (u1 - u0, v1 - v0) != b.dims(d):
                    err.append("%s: %s face is not 1 texel per pixel" % (p.name, d))
                n, ua, _, va, _ = DIRS[d]
                ax = [k for k in range(3) if n[k]][0]
                plane = b.hi[ax] if n[ax] > 0 else b.lo[ax]
                planes.setdefault((p.name if p.moves else None, d, plane), []).append((b.lo[ua], b.lo[va], b.hi[ua], b.hi[va], p))
    for (_, d, plane), rs in planes.items():        # two faces in one plane flicker
        for i, a in enumerate(rs):
            for c in rs[i + 1:]:
                both = a[4].shapes is None or c[4].shapes is None or set(a[4].shapes) & set(c[4].shapes)
                if both and a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]:
                    err.append("z-fight: %s/%s %s plane %d %s %s" % (a[4].name, c[4].name, d, plane, a[:4], c[:4]))
    return ["%s: %s" % (m.name, e) for e in err]


# ---- build -------------------------------------------------------------------
def bake_one(job):
    """One model, in a worker: (family, name, json, png, icon, errors, stats)."""
    fam, k, feet = job
    m = importlib.import_module("models." + fam).models()[k]
    m.bake()
    quads = sum(len(b.uv) for p in m.parts for b in p.boxes)
    if m.variants:
        quads = max(sum(len(b.uv) for b in p.boxes) for p in m.parts)
    return fam, m.name, m.dumps().encode(), png(m.sheet), icons.model_icon(m), check(m, feet), (quads, m.name, "%dx%d" % (m.sheet.w, m.sheet.h))


def build():
    files, errors, index, stats, drawn = {}, [], {}, [], {}
    feet = footprints()
    jobs = [(fam, k, feet) for fam, mod in families() for k in range(len(mod.models()))]
    with ProcessPoolExecutor() as pool:
        for fam, name, js, tex, icon, err, st in pool.map(bake_one, jobs, chunksize=2):
            if name in drawn:
                errors.append(name + ": defined twice")
            files["tpmodels/%s.json" % name] = js
            files["textures/block/machine/%s.png" % name] = tex
            drawn[name] = icon
            errors += err
            index.setdefault(fam, []).append(name)
            stats.append(st)
    from models.belts import FAMILY, strips
    for tier in FAMILY:
        for name, face, step, ticks in strips(tier).values():
            files["textures/block/strip/%s.png" % name] = png(face)
            files["textures/block/strip/%s_stopped.png" % name] = png(face.crop(0, 0, 16, 16))
            meta = {"animation": {"width": 16, "height": 16, "frametime": ticks,
                                  "frames": [k * step % 16 for k in range(16 if step % 2 else 16 // step)]}}
            files["textures/block/strip/%s.png.mcmeta" % name] = (json.dumps(meta, separators=(",", ":")) + "\n").encode()
    for name, face in ground.textures().items():
        files["textures/block/ground/%s.png" % name] = png(face)
    for name, face in effects.sprites().items():
        files["textures/effect/%s.png" % name] = png(face)
    for s in effects.HAZE:                          # the one place alpha is not 0 or 255
        files["textures/effect/haze_%d.png" % s] = png(*effects.haze(s))
    from models import ALIASES, SKIPPED
    wild = {n for f in ("nature", "fauna", "wrecks") for n in index[f]} - {"captive-biter-spawner"}
    wild |= {a for a, t in ALIASES.items() if t["model"] in wild or t["model"].startswith("kit-")}
    for name, face in icons.icons(drawn, ALIASES, wild).items():
        files["textures/item/%s.png" % name] = png(face)
    names = {n for v in index.values() for n in v}
    for a, t in ALIASES.items():
        if t["model"] not in names or a in names:
            errors.append("alias %s -> %s is broken" % (a, t["model"]))
    files["tpmodels/index.json"] = (json.dumps({"format": 1, "models": sorted(n for v in index.values() for n in v),
                                                "aliases": ALIASES, "skipped": SKIPPED, "effects": effects.manifest(),
                                                "families": index}, indent=1) + "\n").encode()
    return files, errors, index, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", nargs="*")
    ap.add_argument("--stats", action="store_true")
    a = ap.parse_args()
    files, errors, index, stats = build()
    if errors:
        print("\n".join(errors[:60]))
        raise SystemExit("%d rule failures" % len(errors))
    if a.check:
        diff = [n for n, d in files.items() if not (ASSETS / n).exists() or (ASSETS / n).read_bytes() != d]
        if diff:
            raise SystemExit("out of date: " + ", ".join(diff[:10]))
        print("%d files match" % len(files))
        return
    for sub in ("tpmodels", "textures"):
        for old in (ASSETS / sub).rglob("*"):
            if old.is_file() and old.relative_to(ASSETS).as_posix() not in files:
                old.unlink()
    for n, d in files.items():
        f = ASSETS / n
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.exists() or f.read_bytes() != d:
            f.write_bytes(d)
    print("%d models, %d files" % (len(stats), len(files)))
    if a.stats:
        for q, n, t in sorted(stats, reverse=True):
            print("%5d quads  %-8s %s" % (q, t, n))
    if a.preview is not None:
        import preview
        preview.run(ASSETS, ROOT / "local/art-preview", index, a.preview)


if __name__ == "__main__":
    main()
