#!/usr/bin/env python3
"""Turn the mod's raw output into the bundle layout.

Sorts entities by unit number, shortens numbers without losing precision,
gathers display names, and writes census.json. Works one surface at a time.
"""
import argparse
import json
import shutil
from pathlib import Path


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def tidy(value):
    """Shortest exact numbers (128.0 -> 128), and no empty fields: Lua cannot
    tell an empty list from an empty object, so neither is written. Inside a
    list an empty object is an empty slot and stays."""
    if isinstance(value, float):
        return int(value) if value.is_integer() and abs(value) < 2**53 else value
    if isinstance(value, list):
        return [tidy(v) for v in value]
    if isinstance(value, dict):
        return {k: tidy(v) for k, v in value.items() if v != {} and v != []}
    return value


def rewrite_lines(src, dst, key=None):
    """Copy a JSONL file in tidy form, optionally sorted by key(record)."""
    with src.open(encoding="utf-8") as f, dst.open("w", encoding="utf-8") as out:
        if key is None:
            for line in f:
                out.write(dump(tidy(json.loads(line))) + "\n")
            return
        rows = []
        for line in f:
            record = json.loads(line)
            rows.append((key(record), dump(tidy(record))))
        rows.sort()
        for _, text in rows:
            out.write(text + "\n")


def entity_key(r):
    # Entities without a unit number (trees, rocks) go last, by place.
    if "id" in r:
        return (0, r["id"], 0, "")
    return (1, r["y"], r["x"], r["name"])


def rewrite_document(src, dst):
    value = tidy(json.loads(src.read_text(encoding="utf-8")))
    dst.write_text(dump(value) + "\n", encoding="utf-8")
    return value


def locale(script_output):
    names = {}
    for path in sorted(script_output.glob("*-locale.json")):
        table = json.loads(path.read_text(encoding="utf-8")).get("names")
        if table:
            names[path.name.removesuffix("-locale.json")] = table
    return names


def census(manifest, forces):
    surfaces = {}
    for s in manifest["surfaces"]:
        surfaces[s["name"]] = {
            "platform": s.get("platform"), "chunks": s["chunks"], "entities": s["entities"],
            "entities_by_type": dict(sorted(s["by_type"].items(), key=lambda i: -i[1])),
            "entities_by_name": dict(sorted(s["by_name"].items(), key=lambda i: -i[1])),
            "tiles_by_name": dict(sorted(s["tiles"].items(), key=lambda i: -i[1])),
            "belt_items": s["belts"]["items"], "belt_stacks": s["belts"]["stacks"],
            "fluid_segments": s["fluid_segments"],
        }
    research = {}
    for f in forces:
        tech = f["technologies"].values()
        research[f["name"]] = {
            "technologies_researched": sum(t["researched"] for t in tech),
            "technologies_total": len(tech),
            "current_research": f.get("current_research"),
            "research_progress": f.get("research_progress", 0),
            "bonuses": {k: v for k, v in f.items()
                        if ("bonus" in k or "modifier" in k) and isinstance(v, (int, float))
                        and not isinstance(v, bool) and v},
            "recipe_productivity": f.get("recipe_productivity", {}),
        }
    totals = dict(manifest["totals"])
    by_type = lambda *types: sum(s["by_type"].get(t, 0) for s in manifest["surfaces"] for t in types)
    totals.update(
        entities=sum(s["entities"] for s in manifest["surfaces"]),
        belt_items=sum(s["belts"]["items"] for s in manifest["surfaces"]),
        robots_in_flight=by_type("logistic-robot", "construction-robot"),
        rolling_stock=by_type("locomotive", "cargo-wagon", "fluid-wagon", "artillery-wagon"),
    )
    return {"tick": manifest["tick"], "totals": totals, "surfaces": surfaces, "forces": research}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--script-output", type=Path, required=True)
    ap.add_argument("--bundle", type=Path, required=True)
    a = ap.parse_args()

    manifest = rewrite_document(a.raw / "manifest.json", a.bundle / "manifest.json")
    if manifest["mode"] == "trace":
        rewrite_lines(a.raw / "trace.jsonl", a.bundle / "trace.jsonl")
        print(f"assemble: {manifest['entities']} entities, {manifest['samples']} samples")
        return

    # Only this script's own folder is cleared.
    shutil.rmtree(a.bundle / "surfaces", ignore_errors=True)
    for s in manifest["surfaces"]:
        src = a.raw / "surfaces" / s["folder"]
        dst = a.bundle / "surfaces" / s["folder"]
        dst.mkdir(parents=True)
        rewrite_document(src / "surface.json", dst / "surface.json")
        for name in ("tiles", "resources", "fluids"):
            rewrite_lines(src / f"{name}.jsonl", dst / f"{name}.jsonl")
        rewrite_lines(src / "entities.jsonl", dst / "entities.jsonl", entity_key)
    rewrite_document(a.raw / "defines.json", a.bundle / "defines.json")
    for name in ("forces", "trains", "platforms", "circuits", "electric", "logistics", "players"):
        rewrite_lines(a.raw / f"{name}.jsonl", a.bundle / f"{name}.jsonl")

    shutil.copyfile(a.script_output / "data-raw-dump.json", a.bundle / "prototypes.json")
    (a.bundle / "locale.json").write_text(dump(locale(a.script_output)) + "\n", encoding="utf-8")
    forces = [json.loads(l) for l in (a.bundle / "forces.jsonl").open(encoding="utf-8")]
    text = json.dumps(census(manifest, forces), indent=1, ensure_ascii=False)
    (a.bundle / "census.json").write_text(text + "\n", encoding="utf-8")
    if manifest.get("problems"):
        print(f"assemble: {len(manifest['problems'])} kinds of read problem, see manifest.json")


if __name__ == "__main__":
    main()
