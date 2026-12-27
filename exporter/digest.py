"""Condenses the game's data dump into what the combat and space crates read.

Nothing here is computed beyond following references: values are the dump's own,
with looks and sounds dropped.
"""
import re

LOOKS = re.compile(
    r"sound|animation|sprite|picture|icon|graphics|particle|smoke_source|light|shadow|color|render|"
    r"tint|corpse|working_visualisation|decorative|camera|localised|gun_barrel|shell|variation|"
    r"shift$|scale|layer$|^order$|^flags$|factoriopedia")
SHOW_ONLY = {"play-sound", "create-particle", "create-explosion", "create-trivial-smoke",
             "camera-effect", "create-decorative", "destroy-decoratives", "destroy-cliffs"}

# Where an effect can lead: field name -> it names a prototype to follow.
FOLLOW = ("projectile", "stream", "beam", "entity_name", "sticker", "chain", "delayed_trigger",
          "spread_fire_entity")
EFFECT_TYPES = ("projectile", "artillery-projectile", "stream", "beam", "fire", "sticker",
                "smoke-with-trigger", "chain-active-trigger", "delayed-active-trigger",
                "combat-robot", "land-mine", "explosion", "lightning")

COMBAT_KEYS = (
    "attack_parameters", "revenge_attack_parameters", "attack_reaction", "dying_trigger_effect",
    "action", "trigger_radius", "timeout", "call_for_help_radius", "distraction_cooldown",
    # turrets
    "rotation_speed", "folding_speed", "preparing_speed", "prepare_range", "prepared_speed",
    "starting_attack_speed", "ending_attack_speed", "attack_target_mask", "ignore_target_mask",
    "automated_ammo_count", "inventory_size", "gun", "min_range", "manual_range_modifier",
    "turret_rotation_speed", "fluid_buffer_size", "fluid_buffer_input_flow",
    "activation_buffer_ratio", "energy_source", "energy_per_shot", "start_attacking_only_when_can_shoot",
    # creatures
    "movement_speed", "distance_per_frame", "vision_distance", "min_pursue_time",
    "max_pursue_distance", "absorptions_to_join_attack", "spawning_time_modifier",
    "radar_range", "ai_settings", "healing_per_tick", "patrolling_speed", "attacking_speed",
    "enraged_speed", "investigating_speed", "enraged_duration", "territory_radius",
    "acceleration_rate", "ticks_per_scan",
    # nests
    "result_units", "spawning_cooldown", "spawning_radius", "spawning_spacing",
    "max_count_of_owned_units", "max_count_of_owned_defensive_units",
    "max_friends_around_to_spawn", "max_defensive_friends_around_to_spawn",
    "absorptions_per_second", "max_richness_for_spawn_shift", "max_spawn_shift",
    # demolishers
    "update_effects", "update_effects_while_enraged", "hurt_thresholds", "turn_radius",
    "patrolling_turn_radius", "forward_overlap", "forward_padding", "backward_padding",
    # asteroids
    "mass", "damage_per_hp", "overkill_fraction", "emissions_per_second",
)


DAMAGE_FROM = ("attack_parameters", "revenge_attack_parameters", "attack_reaction",
               "update_effects", "update_effects_while_enraged", "dying_trigger_effect", "action")


def plain(value):
    """The value without looks and sounds; None when nothing is left."""
    if isinstance(value, dict):
        if value.get("type") in SHOW_ONLY:
            return None
        out = {k: plain(v) for k, v in value.items() if not LOOKS.search(k)}
        return {k: v for k, v in out.items() if v is not None} or None
    if isinstance(value, list):
        return [v for v in map(plain, value) if v is not None] or None
    return value


def as_list(value):
    return value if isinstance(value, list) else [] if value is None else [value]


class Effects:
    def __init__(self, dump):
        self.protos = {name: (kind, p) for kind in reversed(EFFECT_TYPES)
                       for name, p in dump.get(kind, {}).items()}
        self.used = {}

    def follow(self, value):
        """Record every effect prototype reachable from a (plain) value."""
        if isinstance(value, dict):
            for key, v in value.items():
                if key in FOLLOW and isinstance(v, str) and v in self.protos and v not in self.used:
                    kind, p = self.protos[v]
                    body = plain({k: x for k, x in p.items() if k not in ("name", "type")}) or {}
                    self.used[v] = {"type": kind, **body}
                    self.follow(body)
                else:
                    self.follow(v)
        elif isinstance(value, list):
            for v in value:
                self.follow(v)

    def damage(self, value, radius=None, repeat=1, via=(), per="hit"):
        """Flat list of the damage a trigger or attack leads to."""
        rows = []
        if isinstance(value, list):
            for v in value:
                rows += self.damage(v, radius, repeat, via, per)
        if not isinstance(value, dict):
            return rows
        if value.get("type") == "area" and "radius" in value:
            radius = value["radius"]
        times = value.get("repeat_count", 1)
        repeat *= times if isinstance(times, (int, float)) else 1
        hurt = value.get("damage")
        if isinstance(hurt, dict) and "amount" in hurt:
            row = {"type": hurt["type"], "amount": hurt["amount"], "per": per}
            row.update({k: v for k, v in (("radius", radius), ("via", list(via))) if v})
            if repeat != 1:
                row["repeat"] = repeat
            for key in ("probability", "lower_distance_threshold", "upper_distance_threshold",
                        "lower_damage_modifier", "upper_damage_modifier"):
                if key in value:
                    row[key] = value[key]
            rows.append(row)
        for key, v in value.items():
            if key == "damage_per_tick" and isinstance(v, dict) and "amount" in v:
                rows.append({"type": v["type"], "amount": v["amount"], "per": "tick",
                             **({"via": list(via)} if via else {})})
            elif key in FOLLOW and isinstance(v, str):
                if v in self.used and v not in via:
                    rows += self.damage(self.used[v], None, repeat, via + (v,), per)
            elif key != "damage" and isinstance(v, (dict, list)):
                rows += self.damage(v, radius, repeat, via,
                                    "tick" if key == "on_damage_tick_effect" else per)
        return rows


def combat(dump, runtime, in_use):
    """combat.json: destructible prototypes, ammunition, guns, capsules, effects."""
    effects = Effects(dump)
    spawned = {row[0] if isinstance(row, list) else row["unit"]
               for nest in dump.get("unit-spawner", {}).values() for row in nest["result_units"]}
    creature_layers = [set(r["collision_layers"]) for r in runtime.values()
                       if r["type"] == "unit" and r.get("collision_layers")]
    creature = set.intersection(*creature_layers) if creature_layers else set()
    person = next((set(r.get("collision_layers", ())) for r in runtime.values()
                   if r["type"] == "character"), set())
    entities = {}
    for name, live in sorted(runtime.items()):
        layers = set(live.get("collision_layers", ()))
        solid = not live.get("collides_with_tiles_only")
        raw = dump.get(live["type"], {}).get(name, {})
        own = plain({k: raw[k] for k in COMBAT_KEYS if k in raw and k not in live}) or {}
        effects.follow(own)
        entities[name] = {**live, "in_use": name in in_use, "spawned": name in spawned,
                          "blocks_creatures": solid and bool(layers & creature),
                          "blocks_characters": solid and bool(layers & person), **own}
    items = {}
    for kind, keys in (("ammo", ("ammo_type", "ammo_category", "magazine_size", "reload_time")),
                       ("gun", ("attack_parameters",)), ("capsule", ("capsule_action",))):
        for name, p in sorted(dump.get(kind, {}).items()):
            body = plain({k: p[k] for k in keys if k in p}) or {}
            if kind == "ammo":
                body.setdefault("magazine_size", 1)
            effects.follow(body)
            items[name] = {"type": kind, **body}
    for r in entities.values():
        rows = [{**row, "from": key} for key in DAMAGE_FROM for row in effects.damage(r.get(key))]
        if rows:
            r["damage"] = rows
    for r in items.values():
        rows = effects.damage({k: v for k, v in r.items() if k != "type"})
        if rows:
            r["damage"] = rows
    return {"entities": entities, "items": items, "effects": dict(sorted(effects.used.items()))}


def space(dump):
    """space.json: locations, connections, and the constants platforms move by."""
    location_keys = ("distance", "orientation", "gravity_pull", "solar_power_in_space",
                     "fly_condition", "asteroid_spawn_influence", "asteroid_spawn_definitions",
                     "surface_properties")
    locations = {name: {"type": kind, **{k: p[k] for k in location_keys if k in p}}
                 for kind in ("planet", "space-location") for name, p in dump.get(kind, {}).items()}
    connections = {name: {k: p[k] for k in ("from", "to", "length", "asteroid_spawn_definitions") if k in p}
                   for name, p in dump.get("space-connection", {}).items()}
    constants = next(iter(dump["utility-constants"].values()))
    keep = {k: v for k, v in constants.items() if re.match(r"space_platform_|asteroid_", k)
            and not LOOKS.search(k) and k != "space_platform_starfield_movement_vector"}
    return {"locations": dict(sorted(locations.items())), "connections": dict(sorted(connections.items())),
            "constants": keep}


def pod(record, surface, destinations):
    """pods.jsonl row from a cargo pod's entity record."""
    row = {k: record[k] for k in ("id", "force", "x", "y", "procession_tick") if k in record}
    state = record.get("cargo_pod_state")
    to = dict(record.get("cargo_pod_destination", {}))
    if "type" in to:
        to["type"] = destinations.get(to["type"], to["type"])
    row.update(surface=surface, state=state, in_flight=state != "awaiting_launch",
               origin=record.get("cargo_pod_origin"), destination=to,
               contents=[s for inv in record.get("inventories", ()) for s in inv.get("slots", ())])
    return {k: v for k, v in row.items() if v is not None}


def requests(record, surface):
    """requests.jsonl row: what a hub or landing pad asks for, by source location."""
    by_place = {}
    for point in record.get("logistic_points", ()):
        for section in point.get("sections", ()):
            if not section.get("active"):
                continue
            for f in section.get("filters", ()):
                if not f.get("value"):
                    continue
                times = section.get("multiplier", 1)
                want = {"name": f["value"]["name"], "quality": f["value"].get("quality", "normal")}
                want.update({k: f[k] * times for k in ("min", "max") if k in f})
                if "minimum_delivery_count" in f:
                    want["minimum_delivery_count"] = f["minimum_delivery_count"]
                by_place.setdefault(f.get("import_from", "any"), []).append(want)
    if not by_place:
        return None
    return {"id": record["id"], "type": record["type"], "surface": surface, "from": by_place}
