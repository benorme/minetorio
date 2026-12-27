#!/usr/bin/env python3
"""Validate a Throughput export bundle (see FORMAT.md).

    check_bundle.py <bundle-dir>

Exit status 0 when everything holds. Counts are compared with what the game
itself reported through its counting API, not with the writer's own tally.
"""
import collections
import json
import sys
from pathlib import Path

SURFACE_FILES = ("surface.json", "tiles.jsonl", "resources.jsonl", "entities.jsonl", "fluids.jsonl")
ROOT_FILES = ("manifest.json", "prototypes.json", "locale.json", "defines.json", "census.json",
              "forces.jsonl", "trains.jsonl", "platforms.jsonl", "circuits.jsonl",
              "electric.jsonl", "logistics.jsonl", "players.jsonl")
ITEM_TYPES = ("item", "ammo", "armor", "capsule", "gun", "module", "tool", "repair-tool",
              "rail-planner", "item-with-entity-data", "item-with-label", "item-with-inventory",
              "item-with-tags", "selection-tool", "blueprint", "blueprint-book",
              "copy-paste-tool", "deconstruction-item", "upgrade-item", "spidertron-remote",
              "space-platform-starter-pack")
SPACING = 64

# Record fields that hold references to other entities.
REF_FIELDS = ("pickup_target", "drop_target", "underground_belt_neighbour", "linked_belt_neighbour",
              "loader_container", "connected_rail", "cargo_bay_connection_owner", "mining_target",
              "proxy_target", "rocket", "beacon_receivers", "cargo_bays", "signal_rails",
              "inbound_signals", "outbound_signals", "child_signals", "heat_neighbours",
              "owned_plants")


def has_empty_field(value):
    if isinstance(value, dict):
        return any(v in ({}, []) or has_empty_field(v) for v in value.values())
    return isinstance(value, list) and any(map(has_empty_field, value))


class Checker:
    def __init__(self, root):
        self.root = root
        self.failures = collections.Counter()
        self.examples = {}
        self.notes = collections.Counter()

    def expect(self, ok, what, detail=""):
        if not ok:
            self.failures[what] += 1
            self.examples.setdefault(what, str(detail)[:200])

    def lines(self, path):
        with path.open(encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                try:
                    yield json.loads(line)
                except ValueError as e:
                    self.expect(False, f"{path.name} parses", f"line {n}: {e}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    c = Checker(root)

    for name in ROOT_FILES:
        c.expect((root / name).is_file(), "file present", name)
    if c.failures:
        report(c)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    protos = json.loads((root / "prototypes.json").read_text(encoding="utf-8"))
    for name in ("locale.json", "defines.json", "census.json"):
        json.loads((root / name).read_text(encoding="utf-8"))

    items = set().union(*(protos.get(t, {}) for t in ITEM_TYPES))
    # An entity's name must exist under its own type.
    qualities, recipes, fluids = protos["quality"], protos["recipe"], protos["fluid"]
    tiles, technologies = protos["tile"], protos["technology"]

    ids, refs, links = {}, [], []
    train_ids = collections.defaultdict(set)
    nets = collections.defaultdict(set)

    def stack(row, where):
        c.expect(row[1] in items, "item exists", f"{row[1]} in {where}")
        c.expect(row[2] in qualities, "quality exists", row[2])
        c.expect(row[3] > 0, "stack count positive", where)

    def reference(r, where):
        if isinstance(r, int):
            refs.append((r, where))

    for s in manifest["surfaces"]:
        folder = root / "surfaces" / s["folder"]
        missing = [n for n in SURFACE_FILES if not (folder / n).is_file()]
        c.expect(not missing, "file present", f"{s['folder']}: {missing}")
        if missing:
            continue
        surface = json.loads((folder / "surface.json").read_text(encoding="utf-8"))
        label = s["name"]

        chunks, tile_counts = set(), collections.Counter()
        for t in c.lines(folder / "tiles.jsonl"):
            chunks.add((t["cx"], t["cy"]))
            palette = t["palette"]
            c.expect(len(t["tiles"]) == 1024, "1024 tiles per chunk", t["cx"])
            c.expect(all(0 <= i < len(palette) for i in t["tiles"]), "tile index in palette", label)
            c.expect(all(n in tiles for n in palette), "tile exists", palette)
            for i, n in collections.Counter(t["tiles"]).items():
                tile_counts[palette[i]] += n
        c.expect(len(chunks) == s["chunks"], "chunk count", label)
        c.expect(chunks == {tuple(x) for x in surface["chunks"]}, "chunk list", label)
        c.expect(tile_counts == s["tiles"], "tile counts", label)

        names, types = collections.Counter(), collections.Counter()
        for chunk in c.lines(folder / "resources.jsonl"):
            c.expect((chunk["cx"], chunk["cy"]) in chunks, "resource chunk exists", label)
            for name, rows in chunk["resources"].items():
                c.expect(name in protos["resource"], "resource exists", name)
                names[name] += len(rows)
                types["resource"] += len(rows)
                for x, y, amount, *_ in rows:
                    c.expect(x >> 13 == chunk["cx"] and y >> 13 == chunk["cy"], "resource in chunk", name)
                    c.expect(amount > 0, "resource amount positive", name)

        segments = {f["id"] for f in c.lines(folder / "fluids.jsonl")}
        c.expect(len(segments) == s["fluid_segments"], "fluid segment count", label)

        belt_items, last = 0, 0
        for e in c.lines(folder / "entities.jsonl"):
            where = f"{e['name']} {e.get('id')} on {label}"
            c.expect(not has_empty_field(e), "no empty fields", where)
            names[e["name"]] += 1
            types[e["type"]] += 1
            c.expect(e["name"] in protos.get(e["type"], {}), "entity prototype exists", where)
            c.expect(isinstance(e["x"], int) and isinstance(e["y"], int), "integer position", where)
            c.expect(0 <= e.get("dir", 0) <= 15, "direction range", where)
            c.expect(e.get("quality", "normal") in qualities, "quality exists", where)
            if "id" in e:
                c.expect(e["id"] not in ids, "unit number unique", where)
                c.expect(e["id"] > last, "sorted by unit number", where)
                last = e["id"]
                ids[last] = len(e.get("lines", ()))
            for field in REF_FIELDS:
                v = e.get(field)
                for r in v if isinstance(v, list) else (v,):
                    reference(r, f"{field} of {where}")
            for side in e.get("belt_neighbours", {}).values():
                for r in side:
                    reference(r, f"belt_neighbours of {where}")
            for i, line in enumerate(e.get("lines", ()), 1):
                c.expect(line["len"] >= 0, "line length", where)
                previous = None
                for row in line.get("items", ()):
                    stack(row, where)
                    belt_items += row[3]
                    c.expect(0 <= row[0] <= line["len"], "belt item inside line", f"{row} of {line['len']}, {where}")
                    if previous is not None:
                        c.expect(row[0] >= previous, "belt items front to back", where)
                        if row[0] - previous < SPACING:
                            c.notes["belt items closer than 64 units"] += 1
                    previous = row[0]
                for r in line.get("input_lines", []) + line.get("output_lines", []):
                    links.append((r[0], r[1], f"line {i} of {where}"))
            for inv in e.get("inventories", ()):
                for row in inv.get("slots", ()):
                    c.expect(1 <= row[0] <= inv["size"], "slot in range", where)
                    stack(row, where)
            for f in e.get("fluids", ()):
                if "name" in f:
                    c.expect(f["name"] in fluids, "fluid exists", where)
                if "segment" in f:
                    c.expect(f["segment"] in segments, "fluid segment exists", where)
                for r in f.get("connections", ()):
                    reference(r[0], f"fluid connection of {where}")
            if "recipe" in e:
                c.expect(e["recipe"]["name"] in recipes, "recipe exists", where)
            for w in e.get("wires", ()):
                c.expect(isinstance(w["connector"], str), "connector named", where)
                for r in w.get("connections", ()):
                    reference(r[0], f"wire of {where}")
            nets["electric"].update(e.get("electric_networks", ()))
            if "train" in e:
                train_ids[e["train"]].add(e["id"])
        c.expect(names == s["by_name"], "entity counts by name",
                 {n: (names[n], s["by_name"].get(n, 0)) for n in names | s["by_name"]
                  if names[n] != s["by_name"].get(n, 0)})
        c.expect(types == s["by_type"], "entity counts by type", label)
        c.expect(names.total() == s["entities"], "entity total", label)
        c.expect(belt_items == s["belts"]["game_items"], "belt item count",
                 f"{label}: {belt_items} written, game says {s['belts']['game_items']}")

    for r, where in refs:
        c.expect(r in ids, "referenced entity exists", f"{r}, {where}")
    for r, index, where in links:
        c.expect(r in ids and 1 <= index <= ids[r], "linked line exists", f"{r}/{index}, {where}")

    totals = manifest["totals"]
    trains = {t["id"]: t for t in c.lines(root / "trains.jsonl")}
    c.expect(len(trains) == totals["trains"], "train count")
    c.expect(set(trains) == set(train_ids), "every train id has a train record")
    for t in trains.values():
        c.expect(set(t["carriages"]) == train_ids[t["id"]], "train carriages match", t["id"])
    electric = {n["id"] for n in c.lines(root / "electric.jsonl")}
    c.expect(nets["electric"] <= electric, "electric network exists", nets["electric"] - electric)
    for n in c.lines(root / "circuits.jsonl"):
        for r, _ in n.get("members", ()):
            c.expect(not isinstance(r, int) or r in ids, "circuit member exists", n["id"])
    for n in c.lines(root / "logistics.jsonl"):
        for r in n.get("cells", ()):
            c.expect(not isinstance(r, int) or r in ids, "logistic cell exists", n["id"])
    for p in c.lines(root / "platforms.jsonl"):
        c.expect("hub" not in p or p["hub"] in ids, "platform hub exists", p["name"])
    for f in c.lines(root / "forces.jsonl"):
        c.expect(set(f["technologies"]) <= set(technologies), "technology exists", f["name"])
    list(c.lines(root / "players.jsonl"))
    c.notes["entities checked"] = sum(s["entities"] for s in manifest["surfaces"])
    c.notes["references checked"] = len(refs) + len(links)
    c.notes["read problems in manifest"] = len(manifest.get("problems", ()))
    report(c)


def report(c):
    for what, n in c.notes.items():
        print(f"note  {what}: {n}")
    for what, n in c.failures.most_common():
        print(f"FAIL  {what} ({n}x), first: {c.examples[what]}")
    print("bundle is NOT valid" if c.failures else "bundle ok")
    sys.exit(1 if c.failures else 0)


if __name__ == "__main__":
    main()
