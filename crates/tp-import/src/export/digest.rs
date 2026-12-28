//! Condenses the game's data dump into what the combat and space crates read;
//! `exporter/digest.py`.
//!
//! Nothing here is computed beyond following references: values are the dump's
//! own, with looks and sounds dropped.

use super::json::{Json, Number, Object};
use std::borrow::Cow;
use std::collections::{HashMap, HashSet};

type Res<T> = Result<T, String>;

/// Whether a key is about how something looks or sounds. A key's end is also
/// the place before a last line feed, as it is for Python's `$`.
fn is_looks(key: &str) -> bool {
    const ANYWHERE: [&[u8]; 23] = [
        b"sound", b"animation", b"sprite", b"picture", b"icon", b"graphics", b"particle", b"smoke_source", b"light",
        b"shadow", b"color", b"render", b"tint", b"corpse", b"working_visualisation", b"decorative", b"camera",
        b"localised", b"gun_barrel", b"shell", b"variation", b"scale", b"factoriopedia",
    ];
    let bytes = key.as_bytes();
    let line = key.strip_suffix('\n').unwrap_or(key);
    ["shift", "layer"].iter().any(|w| line.ends_with(w))
        || ["order", "flags"].contains(&line)
        || (0..bytes.len()).any(|i| ANYWHERE.iter().any(|w| w[0] == bytes[i] && bytes[i..].starts_with(w)))
}

const SHOW_ONLY: [&str; 8] = [
    "play-sound", "create-particle", "create-explosion", "create-trivial-smoke", "camera-effect", "create-decorative",
    "destroy-decoratives", "destroy-cliffs",
];

/// Where an effect can lead: field name -> it names a prototype to follow.
const FOLLOW: [&str; 8] =
    ["projectile", "stream", "beam", "entity_name", "sticker", "chain", "delayed_trigger", "spread_fire_entity"];
/// Of two prototypes with one name the earlier kind counts.
const EFFECT_TYPES: [&str; 13] = [
    "projectile", "artillery-projectile", "stream", "beam", "fire", "sticker", "smoke-with-trigger",
    "chain-active-trigger", "delayed-active-trigger", "combat-robot", "land-mine", "explosion", "lightning",
];

const COMBAT_KEYS: [&str; 71] = [
    "attack_parameters", "revenge_attack_parameters", "attack_reaction", "dying_trigger_effect",
    "action", "trigger_radius", "timeout", "call_for_help_radius", "distraction_cooldown",
    // turrets
    "rotation_speed", "folding_speed", "preparing_speed", "prepare_range", "prepared_speed",
    "starting_attack_speed", "ending_attack_speed", "attack_target_mask", "ignore_target_mask",
    "automated_ammo_count", "inventory_size", "gun", "min_range", "manual_range_modifier",
    "turret_rotation_speed", "fluid_buffer_size", "fluid_buffer_input_flow",
    "activation_buffer_ratio", "energy_source", "energy_per_shot", "start_attacking_only_when_can_shoot",
    // creatures
    "movement_speed", "distance_per_frame", "vision_distance", "min_pursue_time",
    "max_pursue_distance", "absorptions_to_join_attack", "spawning_time_modifier",
    "radar_range", "ai_settings", "healing_per_tick", "patrolling_speed", "attacking_speed",
    "enraged_speed", "investigating_speed", "enraged_duration", "territory_radius",
    "acceleration_rate", "ticks_per_scan",
    // nests
    "result_units", "spawning_cooldown", "spawning_radius", "spawning_spacing",
    "max_count_of_owned_units", "max_count_of_owned_defensive_units",
    "max_friends_around_to_spawn", "max_defensive_friends_around_to_spawn",
    "absorptions_per_second", "max_richness_for_spawn_shift", "max_spawn_shift",
    // demolishers
    "update_effects", "update_effects_while_enraged", "hurt_thresholds", "turn_radius",
    "patrolling_turn_radius", "forward_overlap", "forward_padding", "backward_padding",
    // asteroids
    "mass", "damage_per_hp", "overkill_fraction", "emissions_per_second",
];

const DAMAGE_FROM: [&str; 7] = [
    "attack_parameters", "revenge_attack_parameters", "attack_reaction", "update_effects",
    "update_effects_while_enraged", "dying_trigger_effect", "action",
];

/// The value without looks and sounds; `None` when nothing is left.
fn plain<'a>(value: &Json<'a>) -> Option<Json<'a>> {
    match value {
        Json::Null => None,
        Json::Object(o) => {
            if o.get("type").and_then(Json::as_str).is_some_and(|t| SHOW_ONLY.contains(&t)) {
                return None;
            }
            let kept = plain_entries(o, |_| true);
            (!kept.is_empty()).then_some(Json::Object(kept))
        }
        Json::List(l) => {
            let kept: Vec<Json> = l.iter().filter_map(plain).collect();
            (!kept.is_empty()).then_some(Json::List(kept))
        }
        other => Some(other.clone()),
    }
}

fn plain_entries<'a>(o: &Object<'a>, wanted: impl Fn(&str) -> bool) -> Object<'a> {
    let mut kept = Object::default();
    for (k, v) in o.entries() {
        if wanted(k) && !is_looks(k) {
            if let Some(v) = plain(v) {
                kept.push(k.clone(), v);
            }
        }
    }
    kept
}

/// The named fields that are there, in the order of the names and without looks.
fn plain_fields<'a>(o: &Object<'a>, keys: &[&'static str], wanted: impl Fn(&str) -> bool) -> Object<'a> {
    let mut kept = Object::default();
    for key in keys.iter().filter(|k| wanted(k) && !is_looks(k)) {
        if let Some(v) = o.get(key).and_then(plain) {
            kept.push(*key, v);
        }
    }
    kept
}

/// Entries sorted by name.
fn sorted<'o, 'a>(o: &'o Object<'a>) -> Vec<&'o (Cow<'a, str>, Json<'a>)> {
    let mut all: Vec<_> = o.entries().iter().collect();
    all.sort_by(|a, b| a.0.cmp(&b.0));
    all
}

struct Effects<'d, 'a> {
    protos: HashMap<&'d str, (&'static str, &'d Object<'a>)>,
    used: HashMap<&'d str, Object<'a>>,
    begun: HashSet<&'d str>,
}

/// One walk through a trigger: what holds at the place it has come to.
#[derive(Clone, Copy)]
struct At<'w, 'a> {
    radius: Option<&'w Json<'a>>,
    repeat: Number,
    via: &'w [&'w str],
    per: &'static str,
}
const START: At = At { radius: None, repeat: Number::ONE, via: &[], per: "hit" };

impl<'d, 'a> Effects<'d, 'a> {
    fn new(dump: &'d Json<'a>) -> Self {
        let mut protos = HashMap::new();
        for kind in EFFECT_TYPES {
            for (name, p) in dump.get(kind).map_or(&[][..], |k| k.object().entries()) {
                protos.entry(&**name).or_insert((kind, p.object()));
            }
        }
        Effects { protos, used: HashMap::new(), begun: HashSet::new() }
    }

    /// Record every effect prototype reachable from a (plain) value.
    fn follow(&mut self, value: &Json<'a>) {
        match value {
            Json::Object(o) => self.follow_fields(o),
            Json::List(l) => l.iter().for_each(|v| self.follow(v)),
            _ => {}
        }
    }

    fn follow_fields(&mut self, o: &Object<'a>) {
        for (key, v) in o.iter() {
            let Json::Str(name) = v else {
                self.follow(v);
                continue;
            };
            if !FOLLOW.contains(&key) {
                continue;
            }
            let Some((&name, &(kind, p))) = self.protos.get_key_value(&**name) else { continue };
            if self.begun.insert(name) {
                let body = plain_entries(p, |k| k != "name" && k != "type");
                self.follow_fields(&body);
                self.used.insert(name, with_type(kind, body));
            }
        }
    }

    /// Flat list of the damage a trigger or attack leads to.
    fn damage<'w>(&self, value: &'w Json<'a>, at: At<'w, 'a>, rows: &mut Vec<Object<'a>>) -> Res<()> {
        match value {
            Json::Object(o) => self.damage_of(o, at, rows),
            Json::List(l) => l.iter().try_for_each(|v| self.damage(v, at, rows)),
            _ => Ok(()),
        }
    }

    fn damage_of<'w>(&self, value: &'w Object<'a>, mut at: At<'w, 'a>, rows: &mut Vec<Object<'a>>) -> Res<()> {
        if value.get("type").and_then(Json::as_str) == Some("area") {
            at.radius = value.get("radius").or(at.radius);
        }
        if let Some(times) = value.get("repeat_count").and_then(Json::number) {
            at.repeat = at.repeat.times(times).ok_or("a repeat_count beyond all bounds")?;
        }
        let row = |hurt: &Object<'a>, per: &'static str| -> Res<Object<'a>> {
            let mut row = Object::default();
            row.push("type", hurt.get("type").ok_or("a damage without its type")?.clone());
            row.push("amount", hurt.get("amount").unwrap_or(&Json::Null).clone());
            row.push("per", Json::str(per));
            Ok(row)
        };
        let via = |row: &mut Object<'a>| {
            if !at.via.is_empty() {
                row.push("via", Json::List(at.via.iter().map(|v| Json::Str(Cow::Owned(v.to_string()))).collect()));
            }
        };
        let hurts = |v: Option<&'_ Json<'a>>| v.and_then(Json::as_object).is_some_and(|h| h.get("amount").is_some());
        if let Some(hurt) = value.get("damage").filter(|v| hurts(Some(v))) {
            let mut row = row(hurt.object(), at.per)?;
            if let Some(radius) = at.radius.filter(|r| r.is_true()) {
                row.push("radius", radius.clone());
            }
            via(&mut row);
            if !at.repeat.is(1) {
                row.push("repeat", Json::Number(at.repeat));
            }
            for key in [
                "probability", "lower_distance_threshold", "upper_distance_threshold", "lower_damage_modifier",
                "upper_damage_modifier",
            ] {
                if let Some(v) = value.get(key) {
                    row.push(key, v.clone());
                }
            }
            rows.push(row);
        }
        for (key, v) in value.iter() {
            if key == "damage_per_tick" && hurts(Some(v)) {
                let mut row = row(v.object(), "tick")?;
                via(&mut row);
                rows.push(row);
            } else if let (true, Json::Str(name)) = (FOLLOW.contains(&key), v) {
                if let Some(used) = self.used.get(&**name).filter(|_| !at.via.contains(&&**name)) {
                    let via: Vec<&str> = at.via.iter().copied().chain([&**name]).collect();
                    self.damage_of(used, At { radius: None, via: &via, ..at }, rows)?;
                }
            } else if key != "damage" {
                let per = if key == "on_damage_tick_effect" { "tick" } else { at.per };
                self.damage(v, At { per, ..at }, rows)?;
            }
        }
        Ok(())
    }
}

fn with_type<'a>(kind: &'static str, mut body: Object<'a>) -> Object<'a> {
    body.push_front("type", Json::str(kind));
    body
}

fn list_of(rows: Vec<Object>) -> Json {
    Json::List(rows.into_iter().map(Json::Object).collect())
}

fn layers<'r>(r: &'r Json) -> HashSet<&'r str> {
    r.get("collision_layers").map_or(&[][..], Json::list).iter().filter_map(Json::as_str).collect()
}

/// combat.json: destructible prototypes, ammunition, guns, capsules, effects.
pub fn combat<'a>(dump: &Json<'a>, runtime: &Json<'a>, in_use: &HashSet<&str>) -> Res<Json<'a>> {
    let mut effects = Effects::new(dump);
    let kind = |k: &str| dump.get(k).map_or(&[][..], |v| v.object().entries());
    let mut spawned = HashSet::new();
    for (_, nest) in kind("unit-spawner") {
        for row in nest.get("result_units").map_or(&[][..], Json::list) {
            spawned.extend(row.list().first().or(row.get("unit")).and_then(Json::as_str));
        }
    }
    let is = |r: &Json, t: &str| r.get("type").and_then(Json::as_str) == Some(t);
    let runtime = runtime.object();
    let mut creature: Option<HashSet<&str>> = None;
    for unit in runtime.values().filter(|r| is(r, "unit")).map(layers).filter(|l| !l.is_empty()) {
        creature = Some(match creature {
            None => unit,
            Some(so_far) => so_far.intersection(&unit).copied().collect(),
        });
    }
    let creature = creature.unwrap_or_default();
    let person = runtime.values().find(|r| is(r, "character")).map(layers).unwrap_or_default();

    let mut entities = Vec::new();
    for (name, live) in sorted(runtime) {
        let own_layers = layers(live);
        let solid = !live.get("collides_with_tiles_only").is_some_and(Json::is_true);
        let of = live.get("type").and_then(Json::as_str).ok_or_else(|| format!("{name} without a type"))?;
        let own = match dump.get(of).and_then(|k| k.get(name)) {
            Some(raw) => plain_fields(raw.object(), &COMBAT_KEYS, |k| live.get(k).is_none()),
            None => Object::default(),
        };
        effects.follow_fields(&own);
        let mut entity = live.object().clone();
        entity.set("in_use", Json::Bool(in_use.contains(&**name)));
        entity.set("spawned", Json::Bool(spawned.contains(&**name)));
        entity.set("blocks_creatures", Json::Bool(solid && !own_layers.is_disjoint(&creature)));
        entity.set("blocks_characters", Json::Bool(solid && !own_layers.is_disjoint(&person)));
        for (k, v) in own.entries() {
            entity.set(k.clone(), v.clone());
        }
        entities.push((name.clone(), entity));
    }
    let mut items = Object::default();
    for (of, keys) in [
        ("ammo", &["ammo_type", "ammo_category", "magazine_size", "reload_time"][..]),
        ("gun", &["attack_parameters"]),
        ("capsule", &["capsule_action"]),
    ] {
        for (name, p) in dump.get(of).map_or(Vec::new(), |k| sorted(k.object())) {
            let mut body = plain_fields(p.object(), keys, |_| true);
            if of == "ammo" && body.get("magazine_size").is_none() {
                body.push("magazine_size", Json::int(1));
            }
            effects.follow_fields(&body);
            items.set(name.clone(), Json::Object(with_type(of, body)));
        }
    }

    let mut out = Object::default();
    let mut section = Object::default();
    for (name, mut entity) in entities {
        let mut all = Vec::new();
        for from in DAMAGE_FROM {
            let mut rows = Vec::new();
            if let Some(v) = entity.get(from) {
                effects.damage(v, START, &mut rows).map_err(|e| format!("{name}: {e}"))?;
            }
            rows.iter_mut().for_each(|row| row.push("from", Json::str(from)));
            all.append(&mut rows);
        }
        if !all.is_empty() {
            entity.set("damage", list_of(all));
        }
        section.push(name, Json::Object(entity));
    }
    out.push("entities", Json::Object(section));
    let mut section = Object::default();
    for (name, item) in items.entries() {
        let mut item = item.object().clone();
        let mut body = item.clone();
        body.remove("type");
        let mut rows = Vec::new();
        effects.damage_of(&body, START, &mut rows).map_err(|e| format!("{name}: {e}"))?;
        if !rows.is_empty() {
            item.set("damage", list_of(rows));
        }
        section.push(name.clone(), Json::Object(item));
    }
    out.push("items", Json::Object(section));
    let mut used: Vec<_> = effects.used.into_iter().collect();
    used.sort_by(|a, b| a.0.cmp(b.0));
    let mut section = Object::default();
    for (name, body) in used {
        section.push(name.to_string(), Json::Object(body));
    }
    out.push("effects", Json::Object(section));
    Ok(Json::Object(out))
}

fn picked<'a>(p: &Json<'a>, keys: &[&'static str], into: &mut Object<'a>) {
    for key in keys {
        if let Some(v) = p.get(key) {
            into.push(*key, v.clone());
        }
    }
}

/// space.json: locations, connections, and the constants platforms move by.
pub fn space<'a>(dump: &Json<'a>) -> Json<'a> {
    let mut locations = Object::default();
    for kind in ["planet", "space-location"] {
        for (name, p) in dump.get(kind).map_or(&[][..], |k| k.object().entries()) {
            let mut place = Object::default();
            place.push("type", Json::str(kind));
            let keys = [
                "distance", "orientation", "gravity_pull", "solar_power_in_space", "fly_condition",
                "asteroid_spawn_influence", "asteroid_spawn_definitions", "surface_properties",
            ];
            picked(p, &keys, &mut place);
            locations.set(name.clone(), Json::Object(place));
        }
    }
    let mut connections = Object::default();
    for (name, p) in dump.get("space-connection").map_or(&[][..], |k| k.object().entries()) {
        let mut way = Object::default();
        picked(p, &["from", "to", "length", "asteroid_spawn_definitions"], &mut way);
        connections.push(name.clone(), Json::Object(way));
    }
    let mut constants = Object::default();
    let all = dump.get("utility-constants").and_then(|k| k.object().values().next());
    for (k, v) in all.map_or(&[][..], |c| c.object().entries()) {
        let ours = k.starts_with("space_platform_") || k.starts_with("asteroid_");
        if ours && !is_looks(k) && k != "space_platform_starfield_movement_vector" {
            constants.push(k.clone(), v.clone());
        }
    }
    let by_name = |o: Object<'a>| {
        let mut out = Object::default();
        sorted(&o).into_iter().for_each(|(k, v)| out.push(k.clone(), v.clone()));
        Json::Object(out)
    };
    let mut out = Object::default();
    out.push("locations", by_name(locations));
    out.push("connections", by_name(connections));
    out.push("constants", Json::Object(constants));
    Json::Object(out)
}

/// `joint_distance` of every prototype that has one, by name.
pub fn joint_distances(dump: &Json) -> HashMap<String, f64> {
    let mut out = HashMap::new();
    for (name, p) in dump.object().values().flat_map(|kind| kind.object().iter()) {
        if let Some(d) = p.get("joint_distance").and_then(Json::number) {
            out.insert(name.to_string(), d.float());
        }
    }
    out
}

/// Row of pods.jsonl from a cargo pod's entity record. `destinations` names the
/// numbers a destination's type is written in.
pub fn pod<'a>(record: &Object<'a>, surface: &Json<'a>, destinations: &[(Number, String)]) -> Json<'a> {
    let mut row = Object::default();
    let mut put = |key: &'static str, value: Option<Json<'a>>| {
        if let Some(value) = value.filter(|v| !matches!(v, Json::Null)) {
            row.push(key, value);
        }
    };
    for key in ["id", "force", "x", "y", "procession_tick"] {
        put(key, record.get(key).cloned());
    }
    let state = record.get("cargo_pod_state");
    let mut to = record.get("cargo_pod_destination").map(Json::object).cloned().unwrap_or_default();
    if let Some(number) = to.get("type").and_then(Json::number) {
        // Several names may share a number; the last one counts.
        let named = destinations.iter().rfind(|(n, _)| n.order(number).is_eq());
        if let Some((_, name)) = named {
            to.set("type", Json::Str(Cow::Owned(name.clone())));
        }
    }
    put("surface", Some(surface.clone()));
    put("state", state.cloned());
    put("in_flight", Some(Json::Bool(state.and_then(Json::as_str) != Some("awaiting_launch"))));
    put("origin", record.get("cargo_pod_origin").cloned());
    put("destination", Some(Json::Object(to)));
    let inventories = record.get("inventories").map_or(&[][..], Json::list);
    let slots = inventories.iter().flat_map(|i| i.get("slots").map_or(&[][..], Json::list));
    put("contents", Some(Json::List(slots.cloned().collect())));
    Json::Object(row)
}

/// Row of requests.jsonl: what a hub or landing pad asks for, by source location.
pub fn requests<'a>(record: &Object<'a>, surface: &Json<'a>) -> Res<Option<Json<'a>>> {
    fn all<'r, 'a>(v: &'r Json<'a>, key: &str) -> &'r [Json<'a>] {
        v.get(key).map_or(&[], Json::list)
    }
    let mut by_place: Vec<(Cow<'a, str>, Vec<Json<'a>>)> = Vec::new();
    let points = record.get("logistic_points").map_or(&[][..], Json::list);
    let sections = points.iter().flat_map(|p| all(p, "sections"));
    for section in sections.filter(|s| s.get("active").is_some_and(Json::is_true)) {
        let times = match section.get("multiplier") {
            Some(m) => m.number().ok_or("a multiplier that is not a number")?,
            None => Number::ONE,
        };
        for f in all(section, "filters") {
            let Some(value) = f.get("value").filter(|v| v.is_true()) else { continue };
            let mut want = Object::default();
            want.push("name", value.get("name").ok_or("a request without the name of an item")?.clone());
            want.push("quality", value.get("quality").cloned().unwrap_or(Json::str("normal")));
            for key in ["min", "max"] {
                if let Some(n) = f.get(key) {
                    let product = n.number().and_then(|n| n.times(times));
                    want.push(key, Json::Number(product.ok_or("a request for no number")?));
                }
            }
            picked(f, &["minimum_delivery_count"], &mut want);
            let from = match f.get("import_from") {
                Some(Json::Str(s)) => s.clone(),
                Some(_) => return Err("import_from is not a name".into()),
                None => Cow::Borrowed("any"),
            };
            match by_place.iter_mut().find(|(place, _)| *place == from) {
                Some((_, wants)) => wants.push(Json::Object(want)),
                None => by_place.push((from, vec![Json::Object(want)])),
            }
        }
    }
    if by_place.is_empty() {
        return Ok(None);
    }
    let mut row = Object::default();
    row.push("id", record.get("id").ok_or("a hub or landing pad without a number")?.clone());
    row.push("type", record.get("type").cloned().unwrap_or(Json::Null));
    row.push("surface", surface.clone());
    let mut from = Object::default();
    by_place.into_iter().for_each(|(place, wants)| from.push(place, Json::List(wants)));
    row.push("from", Json::Object(from));
    Ok(Some(Json::Object(row)))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Checked against the pattern in digest.py.
    #[test]
    fn keys_about_looks() {
        for key in [
            "sound", "working_sound", "soundtrack", "animations", "sprite", "pictures", "icon", "icons", "graphics_set",
            "particle_name", "smoke_sources", "light", "flight_speed", "highlight", "shadow_offset", "color", "colors",
            "render_layer", "tint", "footprints_tinted", "corpse", "working_visualisations", "decoratives", "camera_x",
            "localised_name", "gun_barrel_length", "shell", "variation_count", "shift", "max_spawn_shift", "scale",
            "scale_animation", "upscaled", "layer", "sprite_layer", "player", "order", "flags", "factoriopedia_alternative",
            "shift\n", "layer\n", "order\n",
        ] {
            assert!(is_looks(key), "{key:?}");
        }
        for key in [
            "shifted", "shift_x", "shifts", "layers", "layer_count", "orders", "border", "order_by", "flagship", "my_flags",
            "flag", "soun", "smoke_sourc", "smoke", "gun", "barrel", "corp", "variant", "cooldown", "", "\n", "shift\n\n",
            "projectile", "damage", "Sound", "icOn",
        ] {
            assert!(!is_looks(key), "{key:?}");
        }
    }
}
