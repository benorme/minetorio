#!/usr/bin/env python3
"""Build every model and texture. Same input, same bytes.

Two sources: `field/` has every design the owner approved, and `models/` older
art for what nobody has drawn again. Where both have an item, `field/` wins.
Item icons are drawn by `field/icon.py` and effects by `field/effects.py`. That takes minutes, so here they
are only compared with the record of what was decided, and drawn again where they differ.

    python3 art/build.py              build and check
    python3 art/build.py --check      build in memory, fail if the output on disk differs
    python3 art/build.py --preview    build, then render contact sheets to local/art-preview
    python3 art/build.py --preview belts lab    only those sheets
"""
import argparse
import os
import fnmatch
import importlib
import importlib.util
import io
import json
import math
import pkgutil
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import models as model_pkg                                      # noqa: E402
import cut                                                      # noqa: E402
import standing                                                 # noqa: E402
import states                                                   # noqa: E402
import tones                                                    # noqa: E402
from tp_art import effects, ground, squeeze                     # noqa: E402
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


def field():
    """field/build.py, which has the name of this file."""
    if "field_build" not in sys.modules:
        spec = importlib.util.spec_from_file_location("field_build", HERE / "field/build.py")
        sys.modules["field_build"] = mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return sys.modules["field_build"]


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
    """One model, in a worker: (family, name, json, png, errors, stats)."""
    fam, k, feet = job
    m = importlib.import_module("models." + fam).models()[k]
    m.bake()
    quads = sum(len(b.uv) for p in m.parts for b in p.boxes)
    if m.variants:
        quads = max(sum(len(b.uv) for b in p.boxes) for p in m.parts)
    return fam, m.name, m.dumps().encode(), png(m.sheet), check(m, feet), (quads, m.name, "%dx%d" % (m.sheet.w, m.sheet.h))


def raw(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=False, compress_level=9)
    return buf.getvalue()


def tooltip():
    """The ground of a tooltip and its edge, for the game to stretch: in the colours the game shows them in, but nothing shines through."""
    size, dark, edge = 32, (16, 0, 16, 255), ((36, 0, 91), (24, 0, 51))
    ground, frame = Image.new("RGBA", (size, size)), Image.new("RGBA", (size, size))
    for x in range(8, size - 8):                    # a texel wider than its edge on each side, but not at the corners
        for y in range(8, size - 8):
            if x not in (8, size - 9) or y not in (8, size - 9):
                ground.putpixel((x, y), dark)
    for y in range(9, size - 9):
        t = min(1, max(0, (y - 10) / (size - 21)))
        for x in range(9, size - 9) if y in (9, size - 10) else (9, size - 10):
            frame.putpixel((x, y), (*(round(a + (b - a) * t) for a, b in zip(*edge)), 255))
    out = {}
    for name, im, more in (("background", ground, {"border": 9}), ("frame", frame, {"border": 10, "stretch_inner": True})):
        at = "textures/gui/sprites/tooltip/opaque_%s.png" % name
        out[at] = raw(im)
        out[at + ".mcmeta"] = (json.dumps({"gui": {"scaling": {"type": "nine_slice", "width": size, "height": size, **more}}}, indent=1) + "\n").encode()
    return out


THINNEST = .08      # the share of its square that an item's picture must cover; a needle of a thing covers .12


def seen(data):
    """How much of its square a picture covers."""
    h = Image.open(io.BytesIO(data)).convert("RGBA").getchannel("A").histogram()
    return sum(h[128:]) / sum(h)


def sheets(key, laid, made):
    """The sheets of a floor or of made ground, and what Laying.java has to know of it."""
    files, out = {}, {}
    for path, pic in made.items():
        stem = path.removesuffix(".png")
        if "/laid/" not in path or stem == path:
            continue
        files[path] = raw(whole(pic))
        if not stem.endswith("_e"):
            name = "throughput:" + stem.removeprefix("textures/")
            out[Path(stem).name.removeprefix(key + "_")] = {"texture": name, "size": list(whole(pic).size), **({"emissive": name + "_e"} if stem + "_e.png" in made else {})}
    return files, {**laid, "sheets": out}


def whole(pic):
    """Sides of whole sixteens, with a margin of its own edge."""
    w, h = pic.size
    big = Image.new("RGBA", (squeeze.sixteens(w), squeeze.sixteens(h)))
    big.paste(pic, (0, 0))
    for x in range(w, big.width):
        big.paste(pic.crop((w - 1, 0, w, h)), (x, 0))
    for y in range(h, big.height):
        big.paste(big.crop((0, h - 1, big.width, h)), (0, y))
    return big


CELL, HEAD = 4, 30                                                      # pixels, 16 to a block: a cell of heights(), and what one walks under


def heights(j, sheet):
    """How high a rock stands over each cell of a square about its middle, for each look, in pixels: what a player bumps into follows
    what is drawn. A branch overhead is left out. The sheets are cut out, so it takes the texture to know where a face ends."""
    alpha, (w, h), out = sheet.convert("RGBA").getchannel("A").load(), j["footprint"], {}
    axis = {"east": 0, "west": 0, "up": 1, "down": 1, "south": 2, "north": 2}
    for look in range(j["variants"]):
        top, low = {}, {}
        for p in j["parts"]:
            if p.get("lod") == "near" or look not in p.get("shapes", [look]):
                continue
            for b in p["boxes"]:
                lo, hi, turn = b["from"], b["to"], b.get("rotation")
                for face, (u0, v0, u1, v1) in b["faces"].items():
                    k = axis[face]
                    across, up = (2, 1) if k == 0 else (0, 2) if k == 1 else (0, 1)
                    flip = face in ("east", "north")
                    n, m = 2 * max(1, round(hi[across] - lo[across])), 2 * max(1, round(hi[up] - lo[up]))
                    for a in range(n):
                        for c in range(m):
                            s, r = (a + .5) / n, (c + .5) / m
                            u, v = (1 - s if flip else s), (r if face == "up" else 1 - r)
                            if not alpha[int(u0 + (u1 - u0) * u), int(v0 + (v1 - v0) * v)]:
                                continue
                            q = [0, 0, 0]
                            q[k] = (hi if face in ("east", "up", "south") else lo)[k]
                            q[across], q[up] = lo[across] + (hi[across] - lo[across]) * s, lo[up] + (hi[up] - lo[up]) * r
                            if turn:
                                q = turned(q, turn)
                            at = math.floor(q[0] - w * 16), math.floor(q[2] - h * 16)
                            top[at], low[at] = max(top.get(at, 0), q[1]), min(low.get(at, 999), q[1])
        cells = max(max(abs(x + .5), abs(z + .5)) for x, z in top) // CELL + 1
        edge = int(cells) * CELL
        free, todo = {(-edge - 1, -edge - 1)}, [(-edge - 1, -edge - 1)]     # what can be walked to from outside
        while todo:
            x, z = todo.pop()
            for at in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if at not in free and max(map(abs, at)) <= edge + 1 and low.get(at, 999) > HEAD:
                    free.add(at)
                    todo.append(at)
        rows = []
        for z in range(-edge, edge, CELL):
            rows.append([])
            for x in range(-edge, edge, CELL):
                got = [top.get((x + a, z + c), 0) for a in range(CELL) for c in range(CELL) if (x + a, z + c) not in free]
                got = [y for y in got if y > 0]
                rows[-1].append(max(1, round(sum(got) / len(got))) if len(got) * 2 >= CELL * CELL else 0)
        out[str(look)] = rows
    return out


def turned(p, turn):
    a, n = math.radians(turn["angle"]), turn["axis"]
    long = math.sqrt(sum(x * x for x in n))
    x, y, z = (k / long for k in n)
    v = [p[i] - turn["origin"][i] for i in range(3)]
    d, cos, sin = x * v[0] + y * v[1] + z * v[2], math.cos(a), math.sin(a)
    cross = (y * v[2] - z * v[1], z * v[0] - x * v[2], x * v[1] - y * v[0])
    return [v[i] * cos + cross[i] * sin + (x, y, z)[i] * d * (1 - cos) + turn["origin"][i] for i in range(3)]


def field_one(key):
    """One approved design, in a worker: (family, name, {path: bytes}, errors, stats, how it is laid, what differs from its record)."""
    src, err, said = field(), [], None
    if key in cut.MODELS:
        module, make = cut.MODELS[key]
        m = make(importlib.import_module("machines." + module), src.painters)
        m.bake(src.palette.PALETTE, src.painters.finish)
        j, pics = m.export({})
    else:
        j, pics = src.bake(key)
        said = src.wrong(key, j, pics)
    for pattern, rule in states.PARTS.get(key, {}).items():
        found = {p["name"] for p in src.matches(pattern, j)}
        if not found:
            err.append("%s: states.py names a part %r it does not have" % (key, pattern))
        if rule is states.GONE:
            if any(p.get("parent") in found and p["name"] not in found for p in j["parts"]):
                err.append("%s: something hangs on %r" % (key, pattern))
            j["parts"] = [p for p in j["parts"] if p["name"] not in found]
        else:
            for p in j["parts"]:
                if p["name"] in found:
                    p.update(rule)
    cut.bogies(j)
    if cut.couplers(j):
        j.setdefault("attach", {})["couplers"] = cut.couplers(j)
    if key in states.TURN:
        j["turn"] = states.TURN[key]
    if key in states.LIGHTS:
        j["lights_idle"] = 0
    if key in states.HOLD:
        j["hold"] = states.HOLD[key]
    for s in j.get("strips", {}).values():
        s["rate"] = states.strip_rate(key)
        s.pop("stopped", None)
    quads = sum(len(b["faces"]) for p in j["parts"] for b in p["boxes"])
    squeeze.lights(j, pics)
    squeeze.margins(j, pics)
    laid = src.ITEMS[key]["laid"] if key in src.ITEMS else {}
    if laid.get("rule") == "wild":                                      # field/laying.py: turned and sized by where it stands
        j["wild"], laid = {k: laid[k] for k in ("turns", "scale", "looks") if k in laid}, {}
        if "solid" in j and not isinstance(next(iter(j["solid"].values()))[0], list):   # width and depth of a lump, not a table of its blocks
            j["heights"] = heights(j, pics[j["texture"].split(":block/")[1]])
    if key in src.ITEMS and src.ITEMS[key]["module"] == "wrecks":        # they lie as they fell, and never turn
        j["wild"] = {"turns": 1, "scale": [1, 1]}
    if laid.get("rule") in ("cliff", "crater"):                         # field/laying.py: shape and direction from the way it runs
        rim = laid["rule"] == "crater"
        j["cliff"], laid = laid["rule"], {}
        alpha = np.asarray(pics[j["texture"].split(":block/")[1]].convert("RGBA"))[..., 3]
        j["solid"] = standing.closed(j["solid"], lambda code: standing.faces(j, code, alpha), rim)
    if laid.get("rule") in ("creature", "afloat"):                      # it walks and flies where the core says; nothing is laid
        if laid.get("scale", 1) != 1:
            j["size"] = laid["scale"]
        laid = {}
    leafy = key in src.ITEMS and src.ITEMS[key]["leafy"]                # of the rest, .mcmeta would make moving pictures of the strips
    files = {n: raw(d) if hasattr(d, "save") else d.encode() for n, d in src.files(j, pics).items()
             if not n.endswith("_stopped.png") and (leafy or not n.endswith(".mcmeta"))}
    if any("/laid/" in n for n in files):                               # by rule, from its sheets: field/laying.py
        laying, laid = sheets(key, laid, src.files(j, pics))
        files = {**files, **laying} if laid["rule"] == "ore" else laying     # what stands on ore is a model
    return cut.MODELS[key][0] if key in cut.MODELS else src.ITEMS[key]["module"], key, files, err, (quads, key, "%dx%d" % tuple(j["texture_size"])), laid, said


def compared(key):
    """For the designs that the mod has no use for yet."""
    return field().wrong(key, *field().bake(key))


def build(all_=False):
    """The mod's files, and how each design stands to its record, {key: (faults, compared with what)}; with `all_` of those too that are not in the mod."""
    files, errors, index, stats, drawn, designs = {}, [], {}, [], set(), {}
    feet = footprints()
    new = [k for k, it in field().ITEMS.items() if k not in states.UNUSED and it["module"] not in states.NOT_YET] + list(cut.MODELS)
    jobs = [(fam, k, feet) for fam, mod in families() for k, m in enumerate(mod.models()) if m.name not in new]
    laid = {}
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:        # the Mac is shared
        rest = [k for k in field().ITEMS if k not in new] if all_ else []
        others = pool.map(compared, rest)
        for fam, name, made, err, st, rule, said in pool.map(field_one, new):
            if said:
                designs[name] = said
            files.update(made)
            errors += err
            if rule:
                laid[name] = rule
            if "tpmodels/%s.json" % name in made:
                index.setdefault(fam, []).append(name)
                stats.append(st)
        designs.update(zip(rest, others))
        for fam, name, js, tex, err, st in pool.map(bake_one, jobs, chunksize=2):
            if name in drawn:
                errors.append(name + ": defined twice")
            files["tpmodels/%s.json" % name] = js
            files["textures/block/machine/%s.png" % name] = tex
            drawn.add(name)
            errors += err
            index.setdefault(fam, []).append(name)
            stats.append(st)
    from models.belts import FAMILY, strips
    for tier in FAMILY:
        for name, face, *_ in strips(tier).values():
            files["textures/block/strip/%s.png" % name] = png(face)
    for name, face in ground.textures().items():
        files["textures/block/ground/%s.png" % name] = png(face)
    for name, face in effects.sprites().items():
        files["textures/effect/%s.png" % name] = png(face)
    for s in effects.HAZE:                          # the one place alpha is not 0 or 255
        files["textures/effect/haze_%d.png" % s] = png(*effects.haze(s))
    files.update(tooltip())
    files["laying.json"] = (json.dumps(laid, indent=1) + "\n").encode()
    files["track.json"] = field().track_json().encode()                 # the rule and its one texture: field/TRACK.md
    files[field().TRACK_PNG] = raw(field().image(field().track.export()[1]))
    from models import ALIASES, SKIPPED
    names = {n for v in index.values() for n in v}
    aliases = {a: t for a, t in ALIASES.items() if a not in new}
    for a, t in aliases.items():
        if t["model"] not in names or a in names:
            errors.append("alias %s -> %s is broken" % (a, t["model"]))
    files["tpmodels/index.json"] = (json.dumps({"format": 1, "models": sorted(n for v in index.values() for n in v),
                                                "aliases": aliases, "skipped": {n: w for n, w in SKIPPED.items() if n not in new},
                                                "effects": effects.manifest(),
                                                "gives_off": gives_off(),
                                                "families": index}, indent=1) + "\n").encode()
    far, wrong = tones.table(files)
    files.update(far)
    apart(files)
    return files, errors + wrong, index, stats, designs


def apart(files):
    """The pictures of creatures go onto a sheet of their own: they are drawn by a path of their own (Herd.java), and never as part of
    the ground, whose sheet has no room to spare. Creatures are what walks, what has others in a row behind it, and the last of a row."""
    models = {n[len("tpmodels/"):-len(".json")]: json.loads(d) for n, d in files.items() if n.startswith("tpmodels/") and not n.startswith("tpmodels/index")}
    those = {n for n, j in models.items() if "next" in j.get("attach", {}) or any(p.get("anim", {}).get("kind") == "step" for p in j.get("parts", ()))}
    for n in sorted(those | {n + "-tail" for n in those} & models.keys()):
        old, new = "block/machine/" + n, "creature/" + n
        told = b'"throughput:%s"' % old.encode()
        js = files["tpmodels/%s.json" % n]
        if js.count(b'"throughput:block/') != 1 or js.count(told) != 1:
            raise ValueError(n + ": a creature has one picture, and it is its own")
        files["tpmodels/%s.json" % n] = js.replace(told, b'"throughput:%s"' % new.encode())
        files["textures/%s.png" % new] = files.pop("textures/%s.png" % old)


def gives_off():
    """Where machines smoke, steam and spark: field/effects.py."""
    sys.path.insert(0, str(HERE / "field"))
    return importlib.import_module("effects").gives_off()


ELSEWHERE = {"icon": "textures/item", "effects": "textures/block/effect"}      # by which of field/ and where they go
# Pictures taken in the game, not drawn here: nobody can draw them again from this, so they are let be.
TAKEN = ("textures/gui/worlds",)


def elsewhere(write):
    """What field/ draws by itself, against its record: the names that differ, after drawing those again if `write`."""
    sys.path.insert(0, str(HERE / "field"))
    out = []
    for tool, sub in ELSEWHERE.items():
        mod, at = importlib.import_module(tool), ASSETS / sub
        said = json.loads(mod.PROVEN.read_text())
        old = {f.stem: f for f in at.glob("*.png")}
        bad = [n for n in said if n not in old or mod.digest_of(old[n]) != said[n]]
        if write:
            for n in old.keys() - said.keys():
                old[n].unlink()
            at.mkdir(parents=True, exist_ok=True)
            if bad:                                 # in a process of its own: field/ has modules of the same names as here
                subprocess.run([sys.executable, str(HERE / "field" / (tool + ".py")), *bad], check=True)
            for n in bad:
                shutil.copyfile(mod.OUT / (n + ".png"), at / (n + ".png"))
            bad, old = [], {n: at / (n + ".png") for n in said}
        out += bad + sorted(old.keys() - said.keys())
        if tool == "icon":
            out += ["%s is all but empty" % n for n in said if n in old and n not in bad and seen(old[n].read_bytes()) < THINNEST]
    return out


def crooked():
    """Pictures that would cost every block in the game a mipmap: all of textures/block lie in one atlas, and the smallest of them says how often it can be halved."""
    sizes = {f: Image.open(f).size for f in sorted((ASSETS / "textures/block").rglob("*.png"))}
    bad = ["%s is %d by %d" % (f.relative_to(ASSETS), *s) for f, s in sizes.items() if s[0] % 16 or s[1] % 16]
    if bad:
        raise SystemExit("block textures whose sides are not multiples of 16: " + ", ".join(bad[:10]))


def refuse(bad):
    if bad:
        raise SystemExit("item icons or effects are not as decided: " + ", ".join(bad[:10]))


def unlike(designs):
    """The designs that are not as the owner approved them or as they were decided, after saying what differs."""
    bad = {k: v for k, (v, _) in designs.items() if v}
    for k in sorted(bad):
        for line in bad[k]:
            print("%-28s %s" % (k, line))
    return sorted(bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", nargs="*")
    ap.add_argument("--stats", action="store_true")
    a = ap.parse_args()
    files, errors, index, stats, designs = build(a.check)
    if errors:
        print("\n".join(errors[:60]))
        raise SystemExit("%d rule failures" % len(errors))
    if a.check:                                     # the designs first: nothing is worse than one that changed and nobody saw it
        bad, _ = field().wrong_set()
        bad = unlike({**designs, **{k: (designs.get(k, ([],))[0] + v, "") for k, v in bad.items()}})
        if bad:
            raise SystemExit("%d designs are not as approved or decided: %s" % (len(bad), ", ".join(bad)))
        diff = [n for n, d in files.items() if not (ASSETS / n).exists() or (ASSETS / n).read_bytes() != d]
        if diff:
            raise SystemExit("out of date: " + ", ".join(diff[:10]))
        refuse(elsewhere(False))
        crooked()
        n = sum(how == "the approved files" for _, how in designs.values())
        print("%d designs are as recorded, %d of them compared with the approved files too" % (len(designs), n))
        print("%d files match, and the item icons and the effects" % len(files))
        return
    bad = unlike(designs)
    if bad:
        print("not as recorded, see field/README.md: " + ", ".join(bad))
    own = [ASSETS / sub for sub in ELSEWHERE.values()] + [ASSETS / sub for sub in TAKEN]
    for sub in ("tpmodels", "textures"):
        for old in (ASSETS / sub).rglob("*"):
            if old.is_file() and old.relative_to(ASSETS).as_posix() not in files and old.parent not in own:
                old.unlink()
    for n, d in files.items():
        f = ASSETS / n
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.exists() or f.read_bytes() != d:
            f.write_bytes(d)
    refuse(elsewhere(True))
    crooked()
    print("%d models, %d files" % (len(stats), len(files)))
    if a.stats:
        for q, n, t in sorted(stats, reverse=True):
            print("%5d quads  %-8s %s" % (q, t, n))
    if a.preview is not None:
        import preview
        preview.run(ASSETS, ROOT / "local/art-preview", index, a.preview)


if __name__ == "__main__":
    main()
