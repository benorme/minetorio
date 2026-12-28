#!/usr/bin/env python3
"""Item icons: one 32 by 32 picture for everything that can be held, and for every fluid.

    python3 art/field/icon.py [names]          draw them into local/field, ready for the mod's textures/item
    python3 art/field/icon.py --check          the same, and compare with what was decided (icons.json)
    python3 art/field/icon.py --accept         draw, and record what they look like now
    python3 art/field/icon.py --sheet          the sheet of all of them side by side, into local/art-review
    python3 art/field/icon.py --record         put their numbers in the register, as `icon/<name>`

What can be placed is the approved model made small (icons/placed.py), but for the chests (icons/boxes.py). The rest is drawn as a solid thing (icons/solid.py)."""
import argparse
import hashlib
import json
import multiprocessing
import os
import shutil
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import record as proof                              # noqa: E402
from items import DECIDED, ITEMS                    # noqa: E402
from icons import boxes, fluids, lab, life, stuff, war     # noqa: E402
from icons.marks import marked                      # noqa: E402

ROOT = HERE.parents[1]
OUT, PROVEN, REGISTER = ROOT / "local/field/assets/throughput/textures/item", HERE / "icons.json", ROOT / "art/review/items.json"
SHEET, FIRST, SAID = 33, 240, "decided for the owner at their word (create the sheets for me to skim, but go ahead with what you decide), 2026-12-28"
DRAWN = {**stuff.THINGS, **fluids.THINGS, **lab.THINGS, **life.THINGS, **war.THINGS, **boxes.THINGS}
NOT_HELD = {"accumulator-full", "accumulator-draining", "cargo-pod", "space-platform-hub", "rocket-silo-rocket"}      # models that no item places
WILD = {"trees", "swamp", "ores", "wells", "rocks", "cliffs", "fish", "ruins", "wrecks", "salvage", "remains", "creatures", "nests", "demolishers", "asteroids"}


def placed():
    """Items that show their own model: everything approved that has no drawing of its own; and the chests, which have one
    because their models made small differ by nothing but colour."""
    return ["rail" if k == "straight-rail" else k for k, it in ITEMS.items() if it["module"] not in WILD and k not in NOT_HELD and (k not in DRAWN or k in boxes.THINGS)]


def groups():
    """[(title, names)], in the order of the sheet."""
    d = {k: list(m) for k, m in (("stuff", stuff.THINGS), ("fluids", fluids.FLUIDS), ("lab", lab.THINGS), ("life", life.THINGS))}
    dug = [k for k in d["life"] if k.endswith("-ore") or k in ("coal", "stone", "calcite", "scrap")] + ["wood", "ice", "holmium-ore"]
    rest = ["rocket-part", "missing"]
    rock = [k for k in d["stuff"] if k.endswith("-chunk")]
    fuel = ["solid-fuel", "rocket-fuel", "nuclear-fuel", "uranium-235", "uranium-238", "uranium-fuel-cell", "depleted-uranium-fuel-cell", "fusion-power-cell"]
    tools = ["repair-pack", "blueprint", "blueprint-book", "deconstruction-planner", "upgrade-planner", "red-wire", "green-wire", "copper-wire", "space-platform-starter-pack"]
    made = [k for k in d["stuff"] if k not in dug + rock + fuel + rest + ["barrel"]]
    out = [("Dug up, cut and caught in space", dug + rock), ("Plates and parts", made), ("Fuel", fuel), ("Science packs: a sample case each, with a sign", [k for k in d["lab"] if k.endswith("-pack")]),
           ("Modules: the kind by coat and sign, the level by the bars in the corner", [k for k in d["lab"] if "-module" in k]), ("Fluids: liquids in glass, gases in a bottle, melts in a crucible", d["fluids"]),
           ("Barrels", ["barrel"] + [k + "-barrel" for k in fluids.BARRELS]), ("What grows, crawls or rots", [k for k in d["life"] if k not in dug + tools]), ("Tools and plans", tools),
           ("Ammunition", list(war.AMMO)), ("Guns", list(war.GUNS)), ("Armour", list(war.ARMOUR)), ("Thrown, launched and steered", list(war.THROWN)), ("Worn inside armour", list(war.HELD)),
           ("What is placed: the designs you approved, made small, and the chests drawn for the size", placed()), ("Never held, but shown: a part of the rocket, and what stands in for a thing without an icon", rest)]
    seen = [n for _, g in out for n in g]
    assert len(seen) == len(set(seen)) and set(DRAWN) <= set(seen), sorted(set(DRAWN) ^ set(seen) & set(DRAWN))
    return out


def picture(name):
    os.nice(5) if multiprocessing.parent_process() else None
    if name in DRAWN:
        from icons import solid
        return name, marked(name, solid.draw(DRAWN[name]()))
    from icons import placed as p
    return name, marked(name, p.draw(name))


def pictures(names):
    drawn, models = [n for n in names if n in DRAWN], [n for n in names if n not in DRAWN]
    with multiprocessing.Pool(3) as pool:
        got = dict(pool.imap_unordered(picture, models + drawn, 2))
    return {n: got[n] for n in names}


def digest(a):
    """Of the shape and the colours in steps of eight, so that another machine's rounding does not count."""
    return hashlib.sha256((a // 8).tobytes()).hexdigest()[:16]


def digest_of(file):
    """The same of a file already drawn."""
    return digest(np.asarray(Image.open(file).convert("RGBA")))


def record():
    """Their numbers in the register. Decided is not approved: only the owner approves, by number."""
    reg, n = json.loads(REGISTER.read_text()), FIRST
    for k in ("items", "shown"):
        if any(i.get("status") == "approved" for i in reg[k] if i["key"].startswith("icon/")):
            sys.exit("one of these is approved already")
        reg[k] = [i for i in reg[k] if not i["key"].startswith("icon/")]
    for _, g in groups():
        for name in g:
            reg["items"].append({"key": "icon/" + name, "family": "Item icons", "status": DECIDED, "design": DECIDED, "n": n, "sheet": "sheet-%d" % SHEET, "said": SAID})
            reg["shown"].append({"n": n, "sheet": SHEET, "slug": DECIDED, "key": "icon/" + name})
            n += 1
    reg["next_number"] = max(reg["next_number"], n)
    REGISTER.write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n")
    print("%d icons recorded, next number %d" % (n - FIRST, reg["next_number"]))


def chests():
    """Sheet 45: the chests, whose icons have to be told apart by shape."""
    import sheets
    from icons import placed as p
    said = {i["key"]: i["n"] for i in json.loads(REGISTER.read_text())["items"] if "n" in i}
    got = pictures(list(boxes.THINGS))
    rows = [(said["icon/" + k], k.replace("-", " ").capitalize(), boxes.TELLS[k], Image.fromarray(got[k]), Image.fromarray(p.draw(k))) for k in boxes.THINGS]
    f = sheets.told_apart(rows, 45, "Icons of the chests, drawn anew (items %d to %d)" % (rows[0][0], rows[-1][0]), boxes.NOTE, "Sheet 45 - items %d to %d, chests.jpg" % (rows[0][0], rows[-1][0]))
    print(f)
    if sheets.DOWNLOADS.is_dir():
        shutil.copy2(f, sheets.DOWNLOADS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--accept", action="store_true")
    ap.add_argument("--replace", nargs="+", metavar="NAME", default=[], help="like --accept, for icons that the owner approved and said may change")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--groups", type=int, help="only so many groups on the sheet, and no copy to Downloads")
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--chests", action="store_true", help="the sheet of the eight chests alone, against what they replace")
    a = ap.parse_args()
    if a.record:
        return record()
    if a.chests:
        return chests()
    gs = groups()[:a.groups]
    names = a.replace or a.names or [n for _, g in gs for n in g]
    got = pictures(names)
    OUT.mkdir(parents=True, exist_ok=True)
    for n, im in got.items():
        Image.fromarray(im).save(OUT / (n + ".png"), optimize=True)
    print("%d icons -> %s" % (len(got), OUT.relative_to(ROOT)))
    now = {n: digest(im) for n, im in got.items()}
    if a.accept or a.replace:
        old = json.loads(PROVEN.read_text()) if PROVEN.exists() else {}
        kept = proof.kept(now, old, proof.approved("icon/"), a.replace)
        if kept:
            sys.exit(proof.refuse(kept, "art/field/icon.py"))
        old = old if a.names or a.replace else {}
        PROVEN.write_text(json.dumps({**old, **now}, indent=1) + "\n")
    if a.check:
        old = json.loads(PROVEN.read_text())
        said = {i["key"][5:]: i["n"] for i in json.loads(REGISTER.read_text())["items"] if i["key"].startswith("icon/")}
        if said != {n: FIRST + i for i, n in enumerate(n for _, g in groups() for n in g)}:
            sys.exit("the register has other icons, or other numbers: --record")
        bad = [n for n in now if now[n] != old.get(n)] + [n for n in old if n not in now and not a.names]
        twice = len(now) - len(set(now.values()))
        print("%d of %d as decided%s" % (len(now) - len(bad), len(now), "".join("\n  not: " + n for n in bad)))
        if bad or twice:
            sys.exit("%d differ, %d look the same as another" % (len(bad), twice))
    if a.sheet:
        import sheets
        ims = {n: Image.fromarray(im) for n, im in got.items()}
        f = sheets.icons(gs, ims, FIRST, SHEET, None if a.groups else sheets.carried(ims))
        print(f)
        if not a.groups and sheets.DOWNLOADS.is_dir():
            shutil.copy2(f, sheets.DOWNLOADS)


if __name__ == "__main__":
    main()
