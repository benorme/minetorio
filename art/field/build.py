"""Build the production art.

    python3 art/field/build.py [names]             into local/field/
    python3 art/field/build.py --check [names]     prove it against what the owner approved; writes nothing
    python3 art/field/build.py --accept [names]    the same, then record what was proven in approved.json
    python3 art/field/build.py --replace name...   record an approved design anew, once the owner has said yes to the change

See README.md. items.py is the table of items; machines/ holds the models."""
import os
import sys
sys.dont_write_bytecode = True
import argparse                                     # noqa: E402
import fnmatch                                      # noqa: E402
import hashlib                                      # noqa: E402
import importlib                                    # noqa: E402
import json                                         # noqa: E402
import subprocess                                   # noqa: E402
import time                                         # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed   # noqa: E402
from functools import reduce                        # noqa: E402
from pathlib import Path                            # noqa: E402
from PIL import Image                               # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "local/field"
ASSETS = OUT / "assets/throughput"                  # laid out as the mod's own resources are
APPROVED = "TP_ART_APPROVED"                        # an environment variable, so that the worker processes see it too
REGISTER = ROOT / "art/review/items.json"
LOCK = HERE / "approved.json"
ANSWERS = HERE / "laying.json"
TRACK, TRACK_DESIGN, TRACK_PNG = HERE / "track.json", "fp-track", "textures/block/track/track.png"
WORKERS = 3                                         # the Mac is shared
sys.path.insert(0, str(HERE))
import laying                                       # noqa: E402
import painters                                     # noqa: E402
import palette                                      # noqa: E402
import record                                       # noqa: E402
import track                                        # noqa: E402
from items import DECIDED, ITEMS                    # noqa: E402
from kit.model import dumps, image, quad            # noqa: E402


def approved_folder():
    """Where the review folders are: what --approved named, else this checkout's local/art-directions,
    else that of the main checkout. local/ is not in git, so a second worktree has none of its own."""
    if os.environ.get(APPROVED):
        return Path(os.environ[APPROVED]).resolve()
    here = ROOT / "local/art-directions"
    if not here.is_dir():
        git = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
        main = Path(git.stdout.strip()).parent / "local/art-directions"
        if git.returncode == 0 and main.is_dir():
            return main
    return here


DIRECTIONS = approved_folder()


# ---- one item ---------------------------------------------------------------
def bake(key):
    """The tpmodel of `key`, and its images by path."""
    it, code = ITEMS[key], importlib.import_module("machines." + ITEMS[key]["module"])
    m = code.MODELS[key]()
    if m.name != key:
        raise ValueError("its builder made a model named " + m.name)
    m.wear = painters.Wear(it["era"], it["tiles"], it["worn"])
    m.bake(palette.PALETTE, painters.finish)
    j, pics = m.export({**palette.SEE_THROUGH, **it["opacity"]})
    if it["codes"]:
        j["shape_key"], table = it["codes"]
        recode(j, table)
    for k, f in getattr(code, "SHEETS", {}).get(key, dict)().items():
        pics[sheet(key, k)] = image(f)
        if any(t and len(t) > 2 for row in f.px for t in row):
            pics[sheet(key, k) + "_e"] = image(f, True)
    return j, pics


def sheet(key, k):
    """A drawing beside the model's texture, in 8 by 8 tile patches: `laid/<item>_<sheet>`."""
    return "laid/%s_%s" % (key, k)


def recode(j, code):
    for p in j["parts"]:
        if "shapes" in p:
            p["shapes"] = [code[c] for c in p["shapes"]]


def files(j, pics):
    """{path under ASSETS: bytes, text or image} of one item."""
    out = {"tpmodels/%s.json" % j["name"]: dumps(j)}
    out.update({"textures/block/%s.png" % k: im for k, im in pics.items()})
    for s in j.get("strips", {}).values():
        w, h = s["frame"]
        for t in {s["texture"], s.get("emissive", s["texture"])}:
            out["textures/%s.png.mcmeta" % t.split(":")[1]] = json.dumps({"animation": {"width": w, "height": h, "frametime": 1}}) + "\n"
    if ITEMS.get(j["name"], {}).get("leafy"):                   # as Minecraft's own leaves are kept from thinning out far off
        for k in pics:
            out["textures/block/%s.png.mcmeta" % k] = json.dumps({"texture": {"mipmap_strategy": "dark_cutout"}}) + "\n"
    return out


def digest(j, pics):
    h = hashlib.sha256(json.dumps(j, sort_keys=True, separators=(",", ":")).encode())
    for k in sorted(pics):
        h.update(("%s %dx%d" % (k, *pics[k].size)).encode() + pics[k].tobytes())
    return h.hexdigest()[:16]


def in_play(it):
    """{shape code as exported: what it means}."""
    return {it["codes"][1][c]: v for c, v in it["shapes"].items()} if it["codes"] else it["shapes"]


def base(part):
    """`pan@0` is the part `pan` as drawn for shape 0."""
    return part["name"].split("@")[0]


def matches(pattern, j):
    return [p for p in j["parts"] if fnmatch.fnmatchcase(p["name"], pattern) or fnmatch.fnmatchcase(base(p), pattern)]


def quads(j, lod="near"):
    """Total, and what is drawn at once for each shape code, near or far."""
    n = [(p.get("shapes"), sum(len(b["faces"]) for b in p["boxes"])) for p in j["parts"] if p.get("lod", lod) == lod]
    codes = sorted({c for s, _ in n for c in s or ()})
    return sum(q for _, q in n), {c: sum(q for s, q in n if s is None or c in s) for c in codes}


def entry(key, j, pics):
    """The item in manifest.json: the table, and what follows from the model."""
    it = ITEMS[key]
    total, by_shape = quads(j)
    far = quads(j, "far") if any("lod" in p for p in j["parts"]) else None
    moves = [{"part": p["name"], "driver": p.get("anim", {}).get("driver"), "kind": p.get("anim", {}).get("kind"), "means": means}
             for pattern, means in it["moves"].items() for p in matches(pattern, j)]
    e = {"module": it["module"], "design": it["design"], "variant_of": it["variant_of"], "caption": it["caption"],
         "footprint": j["footprint"], "height": j["height"], "overhang": bool(j.get("overhang")),
         "shape_key": j.get("shape_key"), "shapes": in_play(it), "moves": moves,
         "states": [{"parts": [p["name"] for p in matches(k, j)], "rule": v} for k, v in it["states"].items()],
         "attach": {k: {"at": j.get("attach", {}).get(k), "means": v} for k, v in it["attach"].items()},
         "screens": {k: {"from": a, "to": b, "faces": d, "means": v} for k, (a, b, d, v) in it["screens"].items()}, "notes": it["notes"],
         "glass": sorted({p["name"] for p in j["parts"] for b in p["boxes"] if "glass" in b}),
         "emissive": "emissive" in j, "strips": sorted(j.get("strips", ())), "texture_size": j["texture_size"],
         "bits": it["bits"], "laid": it["laid"], "solid": j.get("solid"), "hidden": [{"part": k, "faces": f, "when": w} for k, (f, w) in it["hidden"].items()],
         "sheets": {k: {"texture": "throughput:block/" + sheet(key, k), "size": list(pics[sheet(key, k)].size), "emissive": sheet(key, k) + "_e" in pics, "means": v}
                    for k, v in it["sheets"].items()},
         "quads": total, "quads_by_shape": None if it["bits"] else by_shape,
         "quads_far": far and (far[1] or far[0]), "quads_laid": quads_laid(key, j), "files": sorted(files(j, pics)), "hash": digest(j, pics)}
    return {k: v for k, v in e.items() if v not in (None, False, {}, [], "")}


def around(key, code, open_):
    """The world round a tile whose shape code is `code`; `open_` lies where the bits say nothing joins."""
    bits = {1: (0, -1), 2: (1, 0), 4: (0, 1), 8: (-1, 0), 16: (1, -1), 32: (1, 1), 64: (-1, 1), 128: (-1, -1)}
    near = {d: key if code & b else open_ for b, d in bits.items()}
    return lambda x, z, x0, z0: near.get((x - x0, z - z0), key)


def lay(key, code, open_, x=0, z=0):
    at = around(key, code, open_)
    return laying.quads(lambda a, b: at(a, b, x, z), x, z)


def quads_laid(key, j):
    """What the game draws for one tile, by how many of its sides are open, and for a whole patch of 8 by 8
    tiles once neighbours are joined."""
    it = ITEMS[key]
    if it["laid"].get("rule") == "soil":
        n = max(quads(j)[1].values())
        return {"inside": n - 4, "each open side": 1, "patch joined": 64 * (n - 4)}
    if it["laid"].get("rule") == "ore":
        lumps = [quads(j)[1][5 + 8 * v] - 1 for v in range(4)]
        return {"each tile": 1, "patch of one richness joined": 1, "lumps on a rich tile, by arrangement": lumps}
    if "sheets" not in it or not it["sheets"]:
        return None
    codes = (255, 254, 252, 248, 240)               # no side open, then north, east, south and west in turn
    return {"beside natural ground": [len(lay(key, c, laying.GROUND)) for c in codes], "beside a drop": [len(lay(key, c, laying.DROP)) for c in codes],
            "patch joined": len(laying.join({(x, z): laying.quads(lambda a, b: key, x, z) for x in range(8) for z in range(8)}))}


def wrong_laying(key, j, pics):
    """The rules in laying.py, tried on the approved model: for every shape it has, the sheets laid by the rules
    must show the very same texels in the same places, and what is left over must be said to be hidden."""
    it, seen, out = ITEMS[key], {}, []
    if it["laid"]["rule"] == "ore":                 # the model has one tile of each step, that at 3, 5
        im, me = pics[sheet(key, "sheet")], pics["machine/" + key]
        for s in range(6):
            (b,), (u, v) = next(p for p in j["parts"] if p["name"] == "bed%d" % s)["boxes"], laying.ore_patch(3, 5, s)
            if im.crop((u, v, u + 32, v + 32)).tobytes() != me.crop(b["faces"]["up"]).tobytes():
                out.append("laying: step %d is not the sheet's" % s)
        return out

    def cut(name, uv):
        """The texels between four corners, the way up they are seen."""
        if (name, *uv) not in seen:
            (a, b), (c, d), _, (e, f) = uv
            w, h = abs(e - a) + abs(f - b), abs(c - a) + abs(d - b)
            seen[(name, *uv)] = pics[name].transform((w, h), Image.Transform.AFFINE, ((e - a) / w, (c - a) / h, a, (f - b) / w, (d - b) / h, b), Image.Resampling.NEAREST).tobytes()
        return seen[(name, *uv)]
    x, z = {"floor": (3, 5), "ground": (0, 0)}[it["laid"]["rule"]]      # the tile that the model shows
    top = {"floor": 16, "ground": 32}[it["laid"]["rule"]]
    plain = {"hazard-concrete": "concrete", "refined-hazard-concrete": "refined-concrete"}.get(key)
    for code in sorted({c for p in j["parts"] for c in p.get("shapes", ())} | {0, 255}):
        if code == 255 and it["laid"].get("line"):  # there it wears the worn sheet, which the model does not have
            continue
        ours = {}
        for name, d, pos, uv in lay(key, code, laying.DROP if code < 256 else plain or laying.GROUND, x, z):
            flat = tuple(tuple(v for i, v in enumerate(p) if i != 1 or d not in ("up", "down")) for p in pos)
            ours.setdefault((d, flat), []).append((pos[0][1], cut(sheet(key, name), tuple(uv))))
        for p in j["parts"]:
            for b in p["boxes"] if code in p.get("shapes", (code,)) else ():
                for d in b["faces"]:
                    pos, uv = quad(b, d)
                    pos = [(round(a), round(y - top, 2) if d in ("up", "down") else round(y - top), round(c)) for a, y, c in pos]
                    flat = tuple(tuple(v for i, v in enumerate(q) if i != 1 or d not in ("up", "down")) for q in pos)
                    want = cut("machine/" + key, tuple(uv))
                    got = [q for q in ours.get((d, flat), []) if abs(q[0] - pos[0][1]) <= 1 and q[1] == want]
                    if got:
                        ours[d, flat].remove(got[0])
                    elif d not in it["hidden"].get(p["name"], ((),))[0]:
                        out.append("laying: shape %d: %s of %s is not drawn by the rule" % (code, d, p["name"]))
        out += ["laying: shape %d: the rule draws a quad that the model has not, facing %s" % (code, d) for (d, _), qs in ours.items() for _ in qs]
        if len(out) > 4:
            break
    return out


def wrong_cliff(j):
    """A player at the foot of a cliff must not get to the top side, be it round, by a step, or by a jump of one block and a quarter."""
    out = []
    for shape, start, goal in (("0", (4, 7), (4, 0)), ("8", (4, 7), (4, 0)), ("1", (7, 7), (0, 0)), ("2", (0, 7), (7, 0))):
        rows = j["solid"][shape]
        seen, todo = {start}, [start]
        while todo:
            x, z = todo.pop()
            for a, b in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if 0 <= a < 8 and 0 <= b < 8 and (a, b) not in seen and rows[b][a] - rows[z][x] <= 1.25:
                    seen.add((a, b))
                    todo.append((a, b))
        if goal in seen:
            out.append("solid: shape %s can be crossed" % shape)
        if rows[start[1]][start[0]] > .5 or rows[goal[1]][goal[0]] > .5:
            out.append("solid: shape %s fills its cell" % shape)
    return out


def wrong_hidden(key, j):
    """A hidden face lies in the tile's own side, and a neighbour of its kind has the same face from the other side."""
    faces = {}
    for p in j["parts"]:
        for b in p["boxes"]:
            for d in b["faces"]:
                faces.setdefault((p["name"], d), []).append(quad(b, d)[0])
    out = []
    for part, (ds, _) in ITEMS[key]["hidden"].items():
        for d in ds:
            dx, dz = laying.SIDES[d]
            back = {s for s, v in laying.SIDES.items() if v == (-dx, -dz)}.pop()
            there = [{(x + 32 * dx, y, z + 32 * dz) for x, y, z in q} for q in faces[part, back]]
            if any(set(q) not in there for q in faces[part, d]):
                out.append("hidden: a neighbour does not cover the %s of %s" % (d, part))
    return out


def wrong_table(key, j, pics):
    """Where the table and the model disagree."""
    it, out = ITEMS[key], []
    named = in_play(it)
    if tuple(it["footprint"]) != tuple(j["footprint"]):
        out.append("footprint is %s in the model" % (j["footprint"],))
    for what in ("moves", "states"):
        out += ["%s: no part %r" % (what, k) for k in it[what] if not matches(k, j)]
    told = {p["name"] for k in it["moves"] for p in matches(k, j)}
    out += ["moves: %s is not described" % n for n in sorted({base(p) for p in j["parts"] if p.get("anim") and p["name"] not in told})]
    codes = {c for p in j["parts"] for c in p.get("shapes", ())}
    if it["bits"]:
        if sum(it["bits"]) != reduce(int.__or__, codes):
            out.append("bits: the model has shapes up to %d" % max(codes))
    elif codes - set(named) or set(named) - codes - {0}:
        out.append("shapes: the model has %s" % sorted(codes))
    drawn = {k.split("_", 1)[1] for k in pics if k.startswith("laid/") and not k.endswith("_e")}
    if set(it["sheets"]) != drawn:
        out.append("sheets: the module draws %s" % sorted(drawn))
    out += wrong_hidden(key, j) if it["hidden"] else []
    out += wrong_laying(key, j, pics) if drawn and drawn == set(it["sheets"]) else []
    out += wrong_cliff(j) if it["laid"].get("rule") == "cliff" else []
    if set(it["attach"]) != set(j.get("attach", ())):
        out.append("attach: the model has %s" % sorted(j.get("attach", ())))
    for k, (a, b, d, _) in it["screens"].items():
        on = next(i for i in range(3) if a[i] == b[i])
        plane = "to" if d in ("up", "south", "east") else "from"
        if not any(d in q["faces"] and q[plane][on] == a[on] and all(q["from"][i] <= a[i] and b[i] <= q["to"][i] for i in range(3) if i != on)
                   for p in j["parts"] for q in p["boxes"]):
            out.append("screens: no face of the model lies under %r" % k)
    if j.get("pixels_per_block") != 32:
        out.append("pixels_per_block is not 32")
    return out


def build(key):
    j, pics = bake(key)
    for name, what in files(j, pics).items():
        f = ASSETS / name
        what.save(f) if isinstance(what, Image.Image) else f.write_text(what)
    return entry(key, j, pics), wrong_table(key, j, pics)


# ---- the proof --------------------------------------------------------------
def as_approved(j, pics, codes, shape_key):
    """An exported item put back into the form of the review folders: see-through
    texels in the texture, its own shape codes, and none of what only the mod's
    loader needs."""
    j, flat = json.loads(json.dumps(j)), {}
    if codes:
        j["shape_key"] = shape_key
        recode(j, {new: old for old, new in codes[1].items()})
    j.pop("glass", None)
    for s in j.get("strips", {}).values():
        s.pop("stopped")
    for b in (b for p in j["parts"] for b in p["boxes"]):
        b.pop("glass", None)
    for k, im in pics.items():
        if k.endswith("_stopped") or k == "machine/%s_g" % j["name"]:
            continue
        g = pics.get(k + "_g")
        if g:
            im = Image.composite(Image.merge("RGBA", (*g.split()[:3], Image.new("L", g.size, 255))), im, g.getchannel("A").point(lambda a: 255 * (a > 0)))
        flat[k.split("/")[1]] = im
    return j, flat


def first_change(a, b, path=""):
    """The first place where two parsed JSON files differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in [*b, *(k for k in a if k not in b)]:
            if k not in a or k not in b:
                return "%s.%s is %s" % (path, k, "missing" if k not in a else "new")
            if a[k] != b[k]:
                return first_change(a[k], b[k], "%s.%s" % (path, k))
    if isinstance(a, list) and isinstance(b, list):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                name = "(%s)" % x["name"] if isinstance(x, dict) and "name" in x else ""
                return first_change(x, y, "%s[%d]%s" % (path, i, name))
        return "%s has %d entries, approved %d" % (path, len(a), len(b))
    return "%s: %r, approved %r" % (path, a, b)


def pictures(folder, key, j):
    """The images of an item in a review folder, by name."""
    names = [key, key + "_e"] + [k + e for k in ("%s_%s" % (key, s) for s in j.get("strips", ())) for e in ("", "_e")]
    found = {n: folder / (n + ".png") for n in names}
    if ITEMS[key]["laid"]:                          # sheets lie beside the model, or in a folder of their own
        found.update({f.stem: f for d in (folder, folder.parent / "tiles") for f in d.glob(key + "_*.png")})
    return {n: Image.open(f).convert("RGBA") for n, f in found.items() if f.exists()}


def check(key):
    return compare(key, *bake(key))


def compare(key, j, pics):
    """(what differs, table faults, hash, what it was compared with)."""
    now, faults = digest(j, pics), wrong_table(key, j, pics)
    if ITEMS[key]["design"] == DECIDED:
        lock = json.loads(LOCK.read_text()).get(key, {}) if LOCK.exists() else {}
        return [] if lock.get("hash") == now else ["not the recorded version"], faults, now, "the record"
    ref = DIRECTIONS / ITEMS[key]["design"] / "models"
    if not (ref / (key + ".json")).exists():
        lock = json.loads(LOCK.read_text()).get(key) if LOCK.exists() else None
        if not lock:
            return ["no approved version in %s/models, and none recorded" % ITEMS[key]["design"]], faults, now, "nothing"
        return [] if lock["hash"] == now else ["not the recorded version"], faults, now, "the record"
    old = json.loads((ref / (key + ".json")).read_text())
    j, ours = as_approved(j, pics, ITEMS[key]["codes"], old.get("shape_key"))
    theirs = pictures(ref, key, old)
    out = ["json" + first_change(j, old)] if j != old else []
    out += ["%s.png is new" % k for k in sorted(ours.keys() - theirs)] + ["%s.png is missing" % k for k in sorted(theirs.keys() - ours)]
    for k in sorted(theirs.keys() & ours):
        a, b = ours[k], theirs[k]
        if a.size != b.size:
            out.append("%s.png is %dx%d, approved %dx%d" % (k, *a.size, *b.size))
        elif a.tobytes() != b.tobytes():
            pa, pb = a.tobytes(), b.tobytes()
            n = [i // 4 for i in range(0, len(pa), 4) if pa[i:i + 4] != pb[i:i + 4]]
            at = n[0] % a.width, n[0] // a.width
            out.append("%s.png: %d of %d pixels, first %s is %s, approved %s" % (k, len(n), len(pa) // 4, at, a.getpixel(at), b.getpixel(at)))
    return out, faults, now, "the approved files"


def wrong(key, j, pics):
    """All that is wrong with a design as drawn just now, and what it was compared with. For art/build.py, which draws every one anyway."""
    diffs, faults, now, how = compare(key, j, pics)
    return diffs + ["table: " + f for f in faults] + ([] if diffs else not_recorded(key, now, recorded())), how


def answers():
    """laying.json as it should be: the rules' own answers, a line to a place and to a quad."""
    def line(v):
        return json.dumps(v, separators=(",", ":"))
    a = laying.answers()
    t = track.export()[0]
    for name, turn, q, up, front, back, ends in (("curve-a", 2, 3, False, 6, 0, (False, True)), ("straight", 0, 1, True, 0, 0, (True, False))):
        piece = next(p for p in t["pieces"] if (p["name"], p["direction"]) == (name, turn))
        a.setdefault("track", []).append({"piece": name, "direction": turn, "turns": q, "raised": up, "left_out": [front, back], "free_ends": ends, "quads": [
            {"side": s, "pos": [[round(v, 3) + 0. for v in c] for c in pos], "uv": uv} for s, pos, uv in track.all_of(track.mesh(t, piece, q, up), front, back, ends)]})
    laid = [line({k: v for k, v in w.items() if k != "quads"})[:-1] + ',"quads":[\n  ' + ",\n  ".join(map(line, w["quads"])) + "]}" for w in a["track"]]
    worlds = [line({k: v for k, v in w.items() if k != "quads"})[:-1] + ',"quads":[\n  ' + ",\n  ".join(map(line, w["quads"])) + "]}" for w in a["worlds"]]
    whole = {k: map(line, v) for k, v in a.items() if k not in ("worlds", "track")}
    return "{" + ",\n".join('"%s":[\n ' % k + ",\n ".join(v) + "]" for k, v in {**whole, "worlds": worlds, "track": laid}.items()) + "}\n"


def track_json():
    """track.json as it should be: a line to a strip, a face and each list of a piece."""
    def text(v, deep):
        if deep == 0 or not isinstance(v, (dict, list)) or not any(isinstance(x, (dict, list)) for x in (v.values() if isinstance(v, dict) else v)):
            return json.dumps(v, separators=(",", ":"))
        inner = ["%s:%s" % (json.dumps(k), text(x, deep - 1)) for k, x in v.items()] if isinstance(v, dict) else [text(x, deep - 1) for x in v]
        return ("{\n%s}" if isinstance(v, dict) else "[\n%s]") % ",\n".join(inner)
    return text(track.export()[0], 3) + "\n"


def wrong_track():
    """The track that the rule lays against the design's own models, and whether pieces that lie over each other can flicker."""
    ref, (t, sheet_) = DIRECTIONS / TRACK_DESIGN / "models", track.export()
    apart = track.flat_faces_apart(t)
    if apart:
        return apart, {}
    if not (ref / "straight-rail.json").exists():
        return ["no approved version to compare with"], {}
    return track.wrong(t, image(sheet_), ref)


def register():
    """What the owner has approved, and what was decided for them and shown: {key: design}. Icons and effects, `icon/` and `effect/`, have checks of their own."""
    return {i["key"]: i.get("design") for i in json.loads(REGISTER.read_text())["items"] if i["status"] in ("approved", DECIDED) and "/" not in i["key"]}


def wrong_palette():
    """A name means one colour: the later of two would change what is drawn with the earlier. And the review tools find see-through
    texels by colour, so nothing else may have one of theirs."""
    ramps = palette.PALETTE.ramps
    names = [k for t in ("PAINTS", "METALS", "EARTH", "MARKS", "LIGHT", "GLASS", "FLOOR", "GROUND", "GROWING", "WILD", "MINERAL", "FAUNA", "SOIL") for k in getattr(palette, t)]
    return ["palette: %s is the name of two colours" % k for k in sorted(set(names)) if names.count(k) > 1] + ["palette: %s shares a colour with the see-through %s" % (m, g) for g in palette.SEE_THROUGH for m, r in ramps.items()
            if m != g and set(r) & set(ramps[g])]


# ---- the whole set ----------------------------------------------------------
def attempt(job, key):
    try:
        return job(key), None
    except Exception as e:                          # one bad model must not stop the rest
        tb = e.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        return None, "%s: %s (%s:%d)" % (type(e).__name__, e, Path(tb.tb_frame.f_code.co_filename).name, tb.tb_lineno)


def each(job, keys):
    """Run `job(key)` for all, the largest first; yields (key, result, error)."""
    old = built()
    keys = sorted(keys, key=lambda k: -old.get(k, {}).get("quads", 10 ** 6))
    if len(keys) < 2:
        yield from ((k, *attempt(job, k)) for k in keys)
        return
    with ProcessPoolExecutor(min(WORKERS, len(keys))) as pool:
        jobs = {pool.submit(attempt, job, k): k for k in keys}
        for f in as_completed(jobs):
            yield jobs[f], *f.result()


def built():
    f = OUT / "manifest.json"
    return json.loads(f.read_text())["items"] if f.exists() else {}


def run_build(keys, whole):
    t, bad, new = time.time(), {}, {}
    for d in ("tpmodels", "textures/block/machine", "textures/block/strip", "textures/block/laid"):
        (ASSETS / d).mkdir(parents=True, exist_ok=True)
    for key, got, error in each(build, keys):
        if error:
            bad[key] = [error]
            continue
        new[key], faults = got
        if faults:
            bad[key] = ["table: " + f for f in faults]
    items = {**built(), **new}
    items = {k: items[k] for k in ITEMS if k in items}
    if whole:                                       # what no item in the table makes goes away
        (ASSETS / TRACK_PNG).parent.mkdir(parents=True, exist_ok=True)
        image(track.export()[1]).save(ASSETS / TRACK_PNG)
        (ASSETS / "track.json").write_text(track_json())
        keep = {f for e in items.values() for f in e["files"]} | {"track.json", TRACK_PNG}
        for f in ASSETS.rglob("*"):
            if f.is_file() and f.relative_to(ASSETS).as_posix() not in keep:
                f.unlink()
    (OUT / "palette.json").write_text(json.dumps(palette.PALETTE.roles, indent=1) + "\n")
    (OUT / "glass.json").write_text(json.dumps(palette.SEE_THROUGH) + "\n")
    (OUT / "manifest.json").write_text(json.dumps({"format": 1, "track": {"files": ["track.json", TRACK_PNG], "quads": track.counts(track.export()[0])}, "items": items}, indent=1) + "\n")
    print("%d built, %d quads, %.0f s -> %s" % (len(new), sum(e["quads"] for e in new.values()), time.time() - t, OUT.relative_to(ROOT)))
    return report(bad)


def recorded():
    return json.loads(LOCK.read_text()) if LOCK.exists() else {}


def not_recorded(key, now, lock):
    """What is wrong with the record of a design that is as its approved files have it."""
    if lock.get(key, {}).get("hash") == now:
        return []
    return ["not recorded yet: --accept it" if key not in lock else
            "no longer the version that was recorded, and the approved files have changed with it: --replace it if the owner said yes to that"]


def wrong_set():
    """What no single item shows: the rules' own answers, the track, and the table against the register. {name: faults}, and how near the track comes."""
    bad, reg = {}, register()
    if not ANSWERS.exists() or ANSWERS.read_text() != answers():
        bad["laying.json"] = ["is not what laying.py answers now: --accept anything to write it again"]
    if not TRACK.exists() or TRACK.read_text() != track_json():
        bad["track.json"] = ["is not what track.py says now: --replace track.json if the owner said yes to that"]
    faults, far = wrong_track()
    if faults:
        bad["track"] = faults[:9]
    for k in reg.keys() - ITEMS.keys():
        bad[k] = ["approved (%s) but not in the table: see README.md" % reg[k]]
    for k, it in ITEMS.items():
        if k not in reg and not it["variant_of"]:
            bad.setdefault(k, []).append("in the table but neither approved nor decided in the register")
        elif reg.get(k, it["design"]) != it["design"]:
            bad.setdefault(k, []).append("the register now has %s, the table %s" % (reg[k], it["design"]))
    return bad, "DIFFERENT" if faults else "as the approved models: at most %.2f px from their line, straight track the same texel for texel" % max(v[0] for v in far.values())


def run_check(keys, whole, accept, replace=()):
    t, bad, hashes = time.time(), {}, {}
    for key, got, error in each(check, keys):
        diffs, faults, now, how = got or ([error], [], None, "")
        if accept and now and how == "the record" and (key in replace or ITEMS[key]["design"] == DECIDED):      # nothing to prove: it is what the design is held to from now on
            diffs, how = [], "the record" if not diffs else "nothing: recorded anew"
        if not diffs:
            hashes[key] = now
        print("%-28s %s" % (key, "DIFFERENT" if diffs else "same as " + how), flush=True)
        if diffs or faults:
            bad[key] = diffs + ["table: " + f for f in faults]
    lock = recorded()
    if accept:
        mine = record.approved() | {k for k in keys if ITEMS[k]["design"] != DECIDED}
        kept = record.kept(hashes, {k: v["hash"] for k, v in lock.items()}, mine, replace)
        if TRACK.exists() and TRACK.read_text() != track_json() and TRACK.name not in replace:
            kept.append(TRACK.name)                 # the rule that lays the approved track
        if kept:
            sys.exit(record.refuse(kept, "art/field/build.py"))
        if ANSWERS.exists() and ANSWERS.read_text() != answers():
            print("laying.json is written anew: what the rules answer has changed")
        lock.update({k: {"design": ITEMS[k]["design"], "hash": h} for k, h in hashes.items()})
        ANSWERS.write_text(answers())
        TRACK.write_text(track_json())
        LOCK.write_text("{\n" + ",\n".join(" %s: %s" % (json.dumps(k), json.dumps(lock[k])) for k in ITEMS if k in lock) + "\n}\n")
    for k, h in hashes.items():
        if not_recorded(k, h, lock):
            bad.setdefault(k, []).extend(not_recorded(k, h, lock))
    if whole:
        more, said = wrong_set()
        for k, v in more.items():
            bad.setdefault(k, []).extend(v)
        print("%-28s %s" % ("track, laid by the rule", said))
        old = built()
        stale = [k for k in hashes if old.get(k, {}).get("hash") != hashes[k]]
        if stale:
            print("\nlocal/field is out of date for %d items: run the build" % len(stale))
    print("\n%d of %d identical to the approved version, %.0f s" % (len(hashes), len(keys), time.time() - t))
    return report(bad)


def report(bad):
    faults = wrong_palette()
    for k in sorted(bad):
        for line in bad[k]:
            print("%-28s %s" % (k, line))
    for line in faults:
        print(line)
    return 1 if bad or faults else 0


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("names", nargs="*", help="items, or patterns such as '*-belt'; all when left out")
    a.add_argument("--check", action="store_true")
    a.add_argument("--accept", action="store_true")
    a.add_argument("--replace", nargs="+", metavar="NAME", default=[], help="like --accept, for approved designs that changed because the owner said so; by their full names")
    a.add_argument("--approved", metavar="DIR", help="the folder of approved designs; else local/art-directions, here or in the main checkout")
    a = a.parse_args()
    if a.approved:                                  # read by approved_folder, here and in the workers
        global DIRECTIONS
        os.environ[APPROVED], DIRECTIONS = a.approved, Path(a.approved).resolve()
        if not DIRECTIONS.is_dir():
            sys.exit("no such folder: " + a.approved)
    os.nice(10)
    if a.replace:
        lost = set(a.replace) - ITEMS.keys() - {TRACK.name}
        if lost:
            sys.exit("no such item: " + ", ".join(sorted(lost)))
        return run_check([k for k in ITEMS if k in a.replace], False, True, a.replace)
    lost = [n for n in a.names if not fnmatch.filter(ITEMS, n)]
    if lost:
        sys.exit("no such item: " + ", ".join(lost))
    keys = [k for k in ITEMS if not a.names or any(fnmatch.fnmatchcase(k, n) for n in a.names)]
    return run_check(keys, not a.names, a.accept) if a.check or a.accept else run_build(keys, not a.names)


if __name__ == "__main__":
    sys.exit(main())
