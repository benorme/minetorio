"""Build the production art.

    python3 art/field/build.py [names]             into local/field/
    python3 art/field/build.py --check [names]     prove it against what the owner approved; writes nothing
    python3 art/field/build.py --accept [names]    the same, then record what was proven in approved.json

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
from pathlib import Path                            # noqa: E402
from PIL import Image                               # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "local/field"
ASSETS = OUT / "assets/throughput"                  # laid out as the mod's own resources are
APPROVED = "TP_ART_APPROVED"                        # an environment variable, so that the worker processes see it too
REGISTER = ROOT / "art/review/items.json"
LOCK = HERE / "approved.json"
WORKERS = 3                                         # the Mac is shared
sys.path.insert(0, str(HERE))
import painters                                     # noqa: E402
import palette                                      # noqa: E402
from items import ITEMS                             # noqa: E402
from kit.model import dumps                         # noqa: E402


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
    it = ITEMS[key]
    m = importlib.import_module("machines." + it["module"]).MODELS[key]()
    if m.name != key:
        raise ValueError("its builder made a model named " + m.name)
    m.wear = painters.Wear(it["era"], it["tiles"], it["worn"])
    m.bake(palette.PALETTE, painters.finish)
    j, pics = m.export({**palette.SEE_THROUGH, **it["opacity"]})
    if it["codes"]:
        j["shape_key"], code = it["codes"]
        recode(j, code)
    return j, pics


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


def quads(j):
    """Total, and what is drawn at once for each shape code."""
    n = [(p.get("shapes"), sum(len(b["faces"]) for b in p["boxes"])) for p in j["parts"]]
    codes = sorted({c for s, _ in n for c in s or ()})
    return sum(q for _, q in n), {c: sum(q for s, q in n if s is None or c in s) for c in codes}


def entry(key, j, pics):
    """The item in manifest.json: the table, and what follows from the model."""
    it = ITEMS[key]
    total, by_shape = quads(j)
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
         "quads": total, "quads_by_shape": by_shape, "files": sorted(files(j, pics)), "hash": digest(j, pics)}
    return {k: v for k, v in e.items() if v not in (None, False, {}, [], "")}


def wrong_table(key, j):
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
    if codes - set(named) or set(named) - codes - {0}:
        out.append("shapes: the model has %s" % sorted(codes))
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
    return entry(key, j, pics), wrong_table(key, j)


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
    return {n: Image.open(folder / (n + ".png")).convert("RGBA") for n in names if (folder / (n + ".png")).exists()}


def check(key):
    """(what differs, table faults, hash, what it was compared with)."""
    j, pics = bake(key)
    now, faults = digest(j, pics), wrong_table(key, j)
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


def register():
    """What the owner has approved: {key: design}."""
    return {i["key"]: i.get("design") for i in json.loads(REGISTER.read_text())["items"] if i["status"] == "approved"}


def wrong_palette():
    """The review tools find see-through texels by colour, so nothing else may have one of theirs."""
    ramps = palette.PALETTE.ramps
    return ["palette: %s shares a colour with the see-through %s" % (m, g) for g in palette.SEE_THROUGH for m, r in ramps.items()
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
    if len(keys) == 1:
        yield keys[0], *attempt(job, keys[0])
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
    for d in ("tpmodels", "textures/block/machine", "textures/block/strip"):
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
        keep = {f for e in items.values() for f in e["files"]}
        for f in ASSETS.rglob("*"):
            if f.is_file() and f.relative_to(ASSETS).as_posix() not in keep:
                f.unlink()
    (OUT / "palette.json").write_text(json.dumps(palette.PALETTE.roles, indent=1) + "\n")
    (OUT / "glass.json").write_text(json.dumps(palette.SEE_THROUGH) + "\n")
    (OUT / "manifest.json").write_text(json.dumps({"format": 1, "items": items}, indent=1) + "\n")
    print("%d built, %d quads, %.0f s -> %s" % (len(new), sum(e["quads"] for e in new.values()), time.time() - t, OUT.relative_to(ROOT)))
    return report(bad)


def run_check(keys, whole, accept):
    t, bad, hashes = time.time(), {}, {}
    for key, got, error in each(check, keys):
        diffs, faults, now, how = got or ([error], [], None, "")
        if not diffs:
            hashes[key] = now
        print("%-28s %s" % (key, "DIFFERENT" if diffs else "same as " + how), flush=True)
        if diffs or faults:
            bad[key] = diffs + ["table: " + f for f in faults]
    lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    if accept:
        lock.update({k: {"design": ITEMS[k]["design"], "hash": h} for k, h in hashes.items()})
        LOCK.write_text("{\n" + ",\n".join(" %s: %s" % (json.dumps(k), json.dumps(lock[k])) for k in ITEMS if k in lock) + "\n}\n")
    for k, h in hashes.items():
        if lock.get(k, {}).get("hash") != h:
            bad.setdefault(k, []).append("not recorded yet: --accept it" if k not in lock else
                                         "no longer the version that was recorded, and the approved files have changed with it: --accept it if that was meant")
    if whole:
        reg, old = register(), built()
        for k in reg.keys() - ITEMS.keys():
            bad[k] = ["approved (%s) but not in the table: see README.md" % reg[k]]
        for k, it in ITEMS.items():
            if k not in reg and not it["variant_of"]:
                bad.setdefault(k, []).append("in the table but not approved in the register")
            elif reg.get(k, it["design"]) != it["design"]:
                bad.setdefault(k, []).append("the register now has %s, the table %s" % (reg[k], it["design"]))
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
    a.add_argument("--approved", metavar="DIR", help="the folder of approved designs; else local/art-directions, here or in the main checkout")
    a = a.parse_args()
    if a.approved:                                  # read by approved_folder, here and in the workers
        global DIRECTIONS
        os.environ[APPROVED], DIRECTIONS = a.approved, Path(a.approved).resolve()
        if not DIRECTIONS.is_dir():
            sys.exit("no such folder: " + a.approved)
    os.nice(10)
    lost = [n for n in a.names if not fnmatch.filter(ITEMS, n)]
    if lost:
        sys.exit("no such item: " + ", ".join(lost))
    keys = [k for k in ITEMS if not a.names or any(fnmatch.fnmatchcase(k, n) for n in a.names)]
    return run_check(keys, not a.names, a.accept) if a.check or a.accept else run_build(keys, not a.names)


if __name__ == "__main__":
    sys.exit(main())
