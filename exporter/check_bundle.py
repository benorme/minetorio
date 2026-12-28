#!/usr/bin/env python3
"""Validate a Throughput export bundle (see FORMAT.md).

    check_bundle.py <bundle-dir>

Reads formats 2 and 3. Exit status 0 when everything holds. Counts are compared with what the game
itself reported through its counting API, not with the writer's own tally.
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import railgeom  # noqa: E402

FORMATS = (2, 3)

SURFACE_FILES = ("surface.json", "tiles.jsonl", "resources.jsonl", "entities.jsonl", "fluids.jsonl",
                 "rail_segments.jsonl", "rail_crossings.jsonl")
ROOT_FILES = ("manifest.json", "prototypes.json", "locale.json", "defines.json", "footprints.json",
              "census.json",              "forces.jsonl", "trains.jsonl", "platforms.jsonl", "circuits.jsonl",
              "electric.jsonl", "logistics.jsonl", "players.jsonl")
# Since format 3.
ROOT_FILES_3 = ("combat.json", "space.json", "pods.jsonl", "requests.jsonl")
SURFACE_FILES_3 = ("unit_groups.jsonl",)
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


def check_rails(c, rails, signals, stops, segments, crossings, trains):
    """Rail records against each other and against the game's own answers."""
    sides = ("front", "back")
    joints = collections.defaultdict(set)
    for r in rails.values():
        for i, (x, y, _, layer) in enumerate(r["rail_ends"]):
            joints[x, y, layer].add((r["id"], i))
    pieces = {i: railgeom.Piece(r) for i, r in rails.items()}

    for r in rails.values():
        where = f"{r['name']} {r['id']}"
        c.expect(len(r["rail_ends"]) == 2, "two rail ends", where)
        layers = [e[3] for e in r["rail_ends"]]
        c.expect((layers[0] != layers[1]) == (r["type"] == "rail-ramp"), "only ramps change layer", where)
        p = pieces[r["id"]]
        if r["type"] != "rail-ramp":  # a ramp's length includes its climb
            # The inner curve's stated length is about 0.9 % over its line.
            slack = 13 if r["type"].endswith("curved-rail-b") else 1
            c.expect(abs(p.drawn_length - r["length"]) <= slack, "rebuilt line has the game's length",
                     f"{where}: {p.drawn_length:.1f} against {r['length']}")
        linked = collections.defaultdict(set)
        for end, _, other, other_end in r.get("rail_links", ()):
            linked[sides.index(end)].add((other, sides.index(other_end)))
        for i, (x, y, d, layer) in enumerate(r["rail_ends"]):
            facing = {(o, oi) for o, oi in joints[x, y, layer]
                      if o != r["id"] and rails[o]["rail_ends"][oi][2] == (d + 8) % 16}
            c.expect(facing == linked[i], "rail links match meeting ends",
                     f"{where} {sides[i]}: links {linked[i]}, geometry {facing}")

    for s in signals:
        guards = s.get("signal_guards", [])
        if s.get("status") in ("not_connected_to_rail", "cant_divide_segments"):
            c.notes[f"signals doing nothing, {s['status']}"] += 1
            c.expect(not guards, "idle signal guards nothing", s["id"])
            continue
        c.expect(guards, "signal guards a rail end", s["id"])
        c.expect({g[0] for g in guards} == set(s.get("signal_rails", ())), "signal slot found on every rail", s["id"])
    for s in stops:
        if "connected_rail" in s:
            on = s["stop_on"]
            c.expect(on["rail"] == s["connected_rail"], "stop rail", s["id"])
            c.expect(0 <= on["offset"] <= rails[on["rail"]]["length"], "stop inside its piece", s["id"])

    seen = set()
    for g in segments.values():
        c.expect(not seen & set(g["rails"]), "rail in one segment", g["id"])
        seen |= set(g["rails"])
        c.expect(all(rails[r]["rail_segment"] == g["id"] for r in g["rails"]), "segment membership", g["id"])
        c.expect(set(g.get("overlaps", ())) <= set(segments), "overlapping segment exists", g["id"])
        total = sum(rails[r]["length"] for r in g["rails"])
        c.expect(0 <= total - g["length"] <= len(g["rails"]), "segment length is its rails' sum", g["id"])
    c.expect(seen == set(rails), "every rail in a segment")

    explained = set()
    for x in crossings:
        a, b = rails[x["a"]]["rail_segment"], rails[x["b"]]["rail_segment"]
        explained.add((min(a, b), max(a, b)))
        c.expect(a == b or b in segments[a].get("overlaps", ()), "game agrees that crossing pieces overlap", x)
    c.notes["rail crossings"] += len(crossings)
    for g in segments.values():
        for o in g.get("overlaps", ()):
            if g["id"] < o:
                c.notes["overlapping segment pairs"] += 1
                if (g["id"], o) not in explained:
                    ends = [{(x, y, l) for r in segments[s]["rails"] for x, y, _, l in rails[r]["rail_ends"]}
                            for s in (g["id"], o)]
                    kind = "sharing an end" if ends[0] & ends[1] else "side by side"
                    c.notes[f"overlapping segment pairs without a crossing, {kind}"] += 1

    for t in trains:
        under, where = t.get("rails", []), f"train {t['id']}"
        if not under or under[0] not in rails:
            continue
        c.expect(under[0] == t["front_end"]["rail"] and under[-1] == t["back_end"]["rail"],
                 "train rails run head to tail", where)
        for a, b in zip(under, under[1:]):
            c.expect(any(l[2] == b for l in rails[a].get("rail_links", ())), "train rails connect", where)
        c.expect([r["id"] for r in t["carriage_track"]] == t["carriages"], "carriage track order", where)
        for r in t["carriage_track"]:
            c.expect(r["off_track"] <= 8, "carriage joints on the track", f"{where}: {r}")
            c.notes["largest carriage joint error, 1/256 tile"] = max(
                c.notes["largest carriage joint error, 1/256 tile"], r["off_track"])
            c.expect(r["front"][0] in under and r["back"][0] in under, "carriage on the train's rails", where)


def check_combat_and_space(c, root, manifest, protos, combat, ids):
    for name, e in combat["entities"].items():
        raw = protos.get(e["type"], {}).get(name, {})
        c.expect(raw, "combat entity has a prototype", name)
        if "max_health" in raw:
            c.expect(abs(e["max_health"] - raw["max_health"]) <= 1e-3 * raw["max_health"], "max health agrees", name)
        for r in raw.get("resistances") or ():
            live = e.get("resistances", {}).get(r["type"], {"percent": 0, "decrease": 0})
            c.expect(abs(live["percent"] * 100 - r.get("percent", 0)) < 1e-3
                     and abs(live["decrease"] - r.get("decrease", 0)) < 1e-3, "resistance agrees", f"{name} {r}")
    damaging = {row["type"] for part in ("entities", "items") for e in combat[part].values() for row in e.get("damage", ())}
    c.expect(damaging <= set(protos["damage-type"]), "damage types exist", damaging)
    space = json.loads((root / "space.json").read_text(encoding="utf-8"))
    for name, link in space["connections"].items():
        c.expect({link["from"], link["to"]} <= set(space["locations"]) and link["length"] > 0, "connection ends exist", name)
    for p in c.lines(root / "platforms.jsonl"):
        c.expect("travel" in p, "platform has a travel record", p["name"])
        c.expect("connection" not in p or "connection_length" in p["travel"], "travelling platform is placed", p["name"])
    pods = list(c.lines(root / "pods.jsonl"))
    c.expect(len(pods) == sum(s["by_type"].get("cargo-pod", 0) for s in manifest["surfaces"]), "pod count", len(pods))
    for p in pods:
        c.expect(p["id"] in ids and p.get("origin", p["id"]) in ids, "pod and origin exist", p["id"])
    for r in c.lines(root / "requests.jsonl"):
        c.expect(r["id"] in ids, "requester exists", r["id"])
        c.expect(set(r["from"]) - {"any"} <= set(space["locations"]), "request location exists", r["id"])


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
    c.expect(manifest["format"] in FORMATS, "format version", manifest["format"])
    if c.failures:
        report(c)
    third = manifest["format"] >= 3
    surface_files = SURFACE_FILES + (SURFACE_FILES_3 if third else ())
    for name in ROOT_FILES_3 if third else ():
        c.expect((root / name).is_file(), "file present", name)
    if c.failures:
        report(c)
    footprints = json.loads((root / "footprints.json").read_text(encoding="utf-8"))
    protos = json.loads((root / "prototypes.json").read_text(encoding="utf-8"))
    for name in ("locale.json", "defines.json", "census.json"):
        json.loads((root / name).read_text(encoding="utf-8"))

    items = set().union(*(protos.get(t, {}) for t in ITEM_TYPES))
    # An entity's name must exist under its own type.
    qualities, recipes, fluids = protos["quality"], protos["recipe"], protos["fluid"]
    tiles, technologies = protos["tile"], protos["technology"]

    generated = {}
    combat = json.loads((root / "combat.json").read_text(encoding="utf-8")) if third else {}
    ids, refs, links = {}, [], []
    train_ids = collections.defaultdict(set)
    nets = collections.defaultdict(set)
    by_surface = []

    def stack(row, where):
        c.expect(row[1] in items, "item exists", f"{row[1]} in {where}")
        c.expect(row[2] in qualities, "quality exists", row[2])
        c.expect(row[3] > 0, "stack count positive", where)

    def reference(r, where):
        if isinstance(r, int):
            refs.append((r, where))

    for s in manifest["surfaces"]:
        folder = root / "surfaces" / s["folder"]
        missing = [n for n in surface_files if not (folder / n).is_file()]
        c.expect(not missing, "file present", f"{s['folder']}: {missing}")
        if missing:
            continue
        surface = json.loads((folder / "surface.json").read_text(encoding="utf-8"))
        label = s["name"]

        chunks, tile_counts, pollution = set(), collections.Counter(), 0
        for t in c.lines(folder / "tiles.jsonl"):
            chunks.add((t["cx"], t["cy"]))
            palette = t["palette"]
            pollution += t.get("pollution", 0)
            c.expect(len(t["tiles"]) == 1024, "1024 tiles per chunk", t["cx"])
            c.expect(all(0 <= i < len(palette) for i in t["tiles"]), "tile index in palette", label)
            c.expect(all(n in tiles for n in palette), "tile exists", palette)
            for i, n in collections.Counter(t["tiles"]).items():
                tile_counts[palette[i]] += n
        c.expect(len(chunks) == s["chunks"], "chunk count", label)
        c.expect(chunks == {tuple(x) for x in surface["chunks"]}, "chunk list", label)
        c.expect(tile_counts == s["tiles"], "tile counts", label)
        generated[s["index"]] = chunks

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

        for u in surface.get("segmented_units", ()):
            for i, one in enumerate(u.get("segments", ())):
                if "id" not in one:  # dormant: no live entity to count
                    continue
                kind = "segment" if i else "segmented-unit"
                names[one["name"]] += 1
                types[kind] += 1
                c.expect(one["id"] not in ids, "unit number unique", one["id"])
                ids[one["id"]] = 0
        rails, signals, stops = {}, [], []
        groups = {g["id"]: g for g in c.lines(folder / "unit_groups.jsonl")} if third else {}
        joined, nests, owned = collections.defaultdict(set), {}, {}
        if third:
            c.expect(len(groups) == s["unit_groups"], "unit group count", label)
            # The game adds its chunks up in another order, so allow rounding.
            c.expect(abs(pollution - s["pollution"]) <= 1e-6 * max(1, s["pollution"]),
                     "chunk pollution adds up to the game's total", f"{label}: {pollution} {s['pollution']}")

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
            c.expect(e["type"] not in ("segment", "segmented-unit"), "demolishers live in surface.json", where)
            if "rail_ends" in e:
                rails[e["id"]] = e
                for link in e.get("rail_links", ()):
                    reference(link[2], f"rail link of {where}")
            elif e["type"] in ("rail-signal", "rail-chain-signal"):
                signals.append(e)
            elif e["type"] == "train-stop":
                stops.append(e)
            f = footprints.get(e["name"])
            if f and "tiles" in e and e["type"] not in ("rail-ramp", "straight-rail", "elevated-straight-rail"):
                w, h = f["tiles"]
                if f["turns"] and e.get("dir", 0) % 8 >= 4:
                    w, h = h, w
                c.expect(e["tiles"] == [w, h], "tiles follow the footprint rule", f"{where}: {e['tiles']}")
            if "health" in e:
                c.notes[f"damaged: {e['type']}"] += 1
            if third:
                if e["type"] == "unit":
                    who = e.get("creature")
                    c.expect(who and "moving_state" in who, "unit has a creature record", where)
                    if "group" in who:
                        joined[who["group"]].add(e["id"])
                    if "nest" in who:
                        nests[e["id"]] = who["nest"]
                elif e["type"] == "unit-spawner":
                    owned.update((u, e["id"]) for u in e.get("units", ()))
                elif e["type"] == "asteroid":
                    c.expect(len(e.get("movement", ())) == 2, "asteroid has a velocity", where)
                elif e["type"] == "rocket-silo":
                    c.expect(e["silo"]["launch_ready"] == (e["rocket_silo_status"] == "rocket_ready"), "silo readiness", where)
                if "health" in e:
                    top = combat["entities"][e["name"]]["max_health"]
                    c.expect(0 <= e["health"] and (e["health"] <= top or e.get("quality")), "health below maximum", where)
            if "mining_time" in e:
                for key in ("mining_progress", "bonus_mining_progress"):
                    c.expect(0 <= e.get(key, 0) <= e["mining_time"] + 1e-9, f"{key} within mining_time", where)
                t = e["mining_target"]
                c.expect([t["x"], t["y"]] in e.get("resources", {}).get(t["name"], []), "drill's target is in its area", where)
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
                near = {(str(r[0]), r[1]) for r in f.get("connections", ())}
                ends = {(str(p["target"]), p["target_index"]) for p in f.get("ports", ()) if "target" in p}
                c.expect(near == ends, "ports agree with connections", where)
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
        if third:
            c.expect(nests == owned, "creatures and nests agree", f"{label}: {len(nests)} {len(owned)}")
            for g in groups.values():
                direct = {m for m in g.get("members", ()) if m in joined[g["id"]]}
                c.expect(joined[g["id"]] == direct, "group members agree", g["id"])
            c.expect({k for k, v in joined.items() if v} <= set(groups), "unit's group exists", label)
        segs = {g["id"]: g for g in c.lines(folder / "rail_segments.jsonl")}
        c.expect(len(segs) == s["rail_segments"], "rail segment count", label)
        by_surface.append((s["index"], rails, signals, stops, segs, list(c.lines(folder / "rail_crossings.jsonl"))))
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
    for index, rails, signals, stops, segs, crossings in by_surface:
        check_rails(c, rails, signals, stops, segs, crossings,
                    [t for t in trains.values() if t.get("surface") == index])
    electric = {n["id"] for n in c.lines(root / "electric.jsonl")}
    c.expect(nets["electric"] <= electric, "electric network exists", nets["electric"] - electric)
    for n in c.lines(root / "circuits.jsonl"):
        for r, _ in n.get("members", ()):
            c.expect(not isinstance(r, int) or r in ids, "circuit member exists", n["id"])
    for n in c.lines(root / "logistics.jsonl"):
        held = {(i["name"], i["quality"]): i["count"] for i in n.get("reserved", ())}
        for i in n.get("contents", ()):
            c.expect(i["count"] + held.get((i["name"], i["quality"]), 0) >= 0, "stock is not negative", f"{n['id']}: {i}")
        for r in n.get("cells", ()):
            c.expect(not isinstance(r, int) or r in ids, "logistic cell exists", n["id"])
    for p in c.lines(root / "platforms.jsonl"):
        c.expect("hub" not in p or p["hub"] in ids, "platform hub exists", p["name"])
    for f in c.lines(root / "forces.jsonl"):
        c.expect(set(f["technologies"]) <= set(technologies), "technology exists", f["name"])
        for index, s in f["surfaces"].items() if third else ():
            total = sum(s[f"evolution_by_{k}"] for k in ("time", "pollution", "killing_spawners"))
            # The game steps towards this limit, so it is a hair above it.
            c.expect(abs(total / (1 + total) - s["evolution"]) < 1e-5, "evolution follows from its parts", (f["name"], index))
    list(c.lines(root / "players.jsonl"))
    # Later than the other files, and added to older bundles by itself.
    for row in c.lines(root / "charted.jsonl") if (root / "charted.jsonl").is_file() else ():
        seen = {tuple(x) for x in row["chunks"]}
        c.expect(len(seen) == len(row["chunks"]) and seen <= generated.get(row["surface"], set()), "charted chunks exist",
                 (row["surface"], row["force"]))
    if third:
        check_combat_and_space(c, root, manifest, protos, combat, ids)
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
