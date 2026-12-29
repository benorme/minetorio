//! The bundle made from the exporter mod's raw output, against what
//! `exporter/assemble.py` makes of the same files. Every name here is invented.
//!
//! `WANT` is the script's own output, not written by hand: put the files of
//! `RAW` in a folder, run the script on `raw` and `out`, and copy what it wrote.

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};
use tp_import::export::{assemble, ExportError, Watch};

/// A raw folder that can be damaged; removed when dropped.
struct Raw(PathBuf);
impl Raw {
    fn new(name: &str) -> Raw {
        let raw = Raw(std::env::temp_dir().join(format!("tp-export-{name}-{}", std::process::id())));
        RAW.iter().for_each(|(file, text)| raw.write(file, text));
        raw
    }
    fn write(&self, file: &str, text: &str) {
        let path = self.0.join(file);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(path, text).unwrap();
    }
    fn edit(&self, file: &str, from: &str, to: &str) {
        let text = std::fs::read_to_string(self.0.join(file)).unwrap();
        assert!(text.contains(from), "{file}: {from}");
        self.write(file, &text.replacen(from, to, 1));
    }
    fn run(&self) -> Result<PathBuf, ExportError> {
        let (done, stop) = (AtomicU32::new(0), AtomicU32::new(0));
        self.watched(&Watch { done: &done, stop: &stop })?;
        assert_eq!(done.load(Relaxed), 1000);
        Ok(self.0.join("bundle"))
    }
    fn watched(&self, watch: &Watch) -> Result<(), ExportError> {
        assemble(&self.0.join("raw"), &self.0.join("out"), &self.0.join("bundle"), watch)
    }
    /// The bad file's name, the line and what is said about it.
    fn complaint(&self) -> (String, u64, String) {
        match self.run() {
            Err(ExportError::Bad { file, line, message }) => {
                (file.file_name().unwrap().to_str().unwrap().into(), line, message)
            }
            other => panic!("{other:?}"),
        }
    }
}
impl Drop for Raw {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn files(folder: &Path, into: &mut Vec<PathBuf>) {
    for e in std::fs::read_dir(folder).unwrap().map(|e| e.unwrap().path()) {
        if e.is_dir() { files(&e, into) } else { into.push(e) }
    }
}

const ENTITIES: &str = "raw/surfaces/1-meadow/entities.jsonl";
const TILES: &str = "raw/surfaces/1-meadow/tiles.jsonl";

#[test]
fn the_same_bytes_as_the_script() {
    let raw = Raw::new("same");
    // What an earlier run left behind goes.
    raw.write("bundle/surfaces/9-gone/tiles.jsonl", "");
    let bundle = raw.run().unwrap();
    for (file, want) in WANT {
        assert_eq!(std::fs::read_to_string(bundle.join(file)).unwrap(), *want, "{file}");
    }
    let dump = RAW.iter().find(|(f, _)| *f == "out/data-raw-dump.json").unwrap().1;
    assert_eq!(std::fs::read_to_string(bundle.join("prototypes.json")).unwrap(), dump);
    let mut all = Vec::new();
    files(&bundle, &mut all);
    assert_eq!(all.len(), WANT.len() + 1);
}

/// Files of several parts, with lines across the borders and one longer than a part.
#[test]
fn a_large_file_is_put_together_in_order() {
    let raw = Raw::new("large");
    let entity = |i: u32| format!("{{\"id\":{i},\"type\":\"container\",\"note\":\"{}\"}}\n", "x".repeat(i as usize % 97));
    raw.write(ENTITIES, &(1..=50_000).rev().map(entity).collect::<String>());
    let row = |i: usize| format!("{{\"cx\":{i},\"tiles\":[{}7]}}\n", "0,".repeat(if i == 300 { 1_300_000 } else { i % 5000 }));
    let tiles: String = (0..600).map(row).collect();
    raw.write(TILES, &tiles);
    let bundle = raw.run().unwrap();
    let read = |f: &str| std::fs::read_to_string(bundle.join(f.strip_prefix("raw/").unwrap())).unwrap();
    assert!(read(TILES) == tiles);
    assert!(read(ENTITIES) == (1..=50_000).map(entity).collect::<String>());

    // The number of a bad line far into the file, and the first of two.
    let mut lines: Vec<String> = tiles.lines().map(|l| format!("{l}\n")).collect();
    lines[555] = "{\"cx\":}\n".into();
    lines[590] = "nothing\n".into();
    raw.write(TILES, &lines.concat());
    assert_eq!(raw.complaint(), ("tiles.jsonl".into(), 556, "expected a value at column 7".into()));
}

#[test]
fn what_is_wrong_is_said_with_its_place() {
    let raw = Raw::new("wrong");
    raw.edit(ENTITIES, r#""x":384,"y":128,"tree"#, r#""x":384 "y":128,"tree"#);
    assert_eq!(raw.complaint(), ("entities.jsonl".into(), 1, "expected ',' or '}' at column 38".into()));
    raw.write(ENTITIES, "{\"id\":1,\"type\":\"tree\"}\n\n");
    assert_eq!(raw.complaint(), ("entities.jsonl".into(), 2, "expected a value at column 1".into()));
    raw.write(ENTITIES, "{\"id\":1}\n");
    assert_eq!(raw.complaint(), ("entities.jsonl".into(), 1, "an entity without its type".into()));
    raw.write(ENTITIES, "{\"type\":\"tree\",\"x\":1}\n");
    assert_eq!(raw.complaint().2, "an entity with neither a number nor a place");
    raw.write(ENTITIES, "");
    raw.edit("out/data-raw-dump.json", r#""joint_distance":4"#, r#""length":4"#);
    assert_eq!(raw.complaint(), ("trains.jsonl".into(), 1, "no joint_distance for the carriage \"wagon\"".into()));
    raw.write("raw/footprints.json", "{\n \"peg\": 1,\n}");
    assert_eq!(raw.complaint(), ("footprints.json".into(), 3, "expected a key in quotes at column 1".into()));
    raw.edit("raw/manifest.json", "1-meadow", "../meadow");
    assert_eq!(raw.complaint(), ("manifest.json".into(), 0, "a surface's folder is not a plain name".into()));
    raw.edit("raw/manifest.json", r#""mode":"export""#, r#""mode":"trace""#);
    assert_eq!(raw.complaint(), ("manifest.json".into(), 0, "mode trace is not an export".into()));
}

#[test]
fn a_missing_file_is_named() {
    for file in ["raw/manifest.json", "raw/trains.jsonl", "raw/destructibles.json", "out/data-raw-dump.json", ENTITIES] {
        let raw = Raw::new("missing");
        // With the strokes that this computer puts between folders.
        let path = file.split('/').fold(raw.0.clone(), |p, part| p.join(part));
        std::fs::remove_file(&path).unwrap();
        match raw.run() {
            Err(e @ ExportError::Io { .. }) => {
                assert!(e.to_string().starts_with(path.to_str().unwrap()), "{e}");
                let ExportError::Io { error, .. } = e else { unreachable!() };
                assert_eq!(error.kind(), std::io::ErrorKind::NotFound);
            }
            other => panic!("{file}: {other:?}"),
        }
    }
}

/// Things a small or strange world has not, on which the script gives up.
#[test]
fn the_land_seen_is_taken_along_where_there_is_any() {
    let raw = Raw::new("charted");
    assert!(!raw.run().unwrap().join("charted.jsonl").exists());
    raw.write("raw/charted.jsonl", "{\"surface\":1,\"force\":\"crew\",\"chunks\":[[0,0],[-1,0]]}\n");
    let bundle = raw.run().unwrap();
    assert_eq!(std::fs::read_to_string(bundle.join("charted.jsonl")).unwrap(), "{\"surface\":1,\"force\":\"crew\",\"chunks\":[[0,0],[-1,0]]}\n");
}

#[test]
fn an_empty_surface_is_no_error() {
    let raw = Raw::new("empty");
    raw.edit("raw/manifest.json", r#""by_type":{"space-platform-hub":1,"cargo-pod":1},"tiles":{"deck":1024}"#, r#""by_type":{},"tiles":{}"#);
    let census = std::fs::read_to_string(raw.run().unwrap().join("census.json")).unwrap();
    assert!(census.contains("\"entities_by_type\": {},\n") && census.contains("\"tiles_by_name\": {},\n"));
}

#[test]
fn it_ends_when_asked_to() {
    let raw = Raw::new("stop");
    let (done, stop) = (AtomicU32::new(0), AtomicU32::new(1));
    let watch = Watch { done: &done, stop: &stop };
    assert!(matches!(raw.watched(&watch), Err(ExportError::Stopped)));

    let line = format!("{{\"cx\":0,\"tiles\":[{}7]}}\n", "0,".repeat(1023));
    raw.write(TILES, &line.repeat(10_000));
    // On a busy computer the work may be over before the other thread wakes up.
    let half_way = (0..20).any(|_| {
        stop.store(0, Relaxed);
        let over = std::sync::atomic::AtomicBool::new(false);
        std::thread::scope(|s| {
            s.spawn(|| {
                while done.load(Relaxed) < 100 && !over.load(Relaxed) {
                    std::thread::yield_now();
                }
                stop.store(1, Relaxed);
            });
            let result = raw.watched(&watch);
            over.store(true, Relaxed);
            matches!(result, Err(ExportError::Stopped)) && (100..1000).contains(&done.load(Relaxed))
        })
    });
    assert!(half_way);
}

const RAW: &[(&str, &str)] = &[
    ("raw/manifest.json", r#"{"format":3,"mode":"export","tick":128.0,"mods":{"base":"1.0"},"difficulty_settings":{},"map_settings":{"pollution":{"ageing":1.0,"min":0.00001}},
"surfaces":[{"index":1,"name":"meadow","folder":"1-meadow","chunks":2,"entities":9,"by_name":{"peg":1,"track":4,"wagon":1,"fern":3},"by_type":{"straight-rail":3,"tree":3,"cargo-wagon":1,"curved-rail-a":1,"logistic-robot":2},"written":{},"tiles":{"moss":2047,"sand":1},"belts":{"items":5,"stacks":4,"game_items":5},"fluid_segments":1},
{"index":3,"name":"barge \"é\"","folder":"3-barge","platform":"barge","chunks":1,"entities":2,"by_name":{"hub":1,"seed":1,"mound":1},"by_type":{"space-platform-hub":1,"cargo-pod":1},"tiles":{"deck":1024},"belts":{"items":0,"stacks":0,"game_items":0},"fluid_segments":0}],
"totals":{"trains":1,"entities":0,"platforms":1},"problems":[]}"#),
    ("raw/defines.json", r#"{"cargo_destination":{"invalid":0,"orbit":1,"station":2,"stop":2},"empty":{},"direction":{"north":0,"east":4}}"#),
    ("raw/footprints.json", r#"{"peg":{"tiles":[1,1],"turns":false},"wagon":{"tiles":[2.0,6.5],"turns":true}}"#),
    ("raw/destructibles.json", r#"{"grub":{"type":"unit","max_health":15.0,"collision_layers":["soil","body"],"resistances":{"heat":{"percent":0.1000000000000000055511151231257827}},"loot":[]},
"beetle":{"type":"unit","max_health":75,"collision_layers":["body","shell"]},
"walker":{"type":"character","max_health":250,"collision_layers":["person"]},
"mound":{"type":"unit-spawner","max_health":350,"collision_layers":["body"],"healing_per_tick":0.02},
"slinger":{"type":"ammo-turret","max_health":400,"collision_layers":["person"],"attack_parameters":null},
"pond":{"type":"simple-entity","max_health":1,"collision_layers":["body","person"],"collides_with_tiles_only":true}}"#),
    ("raw/trains.jsonl", r#"{"id":7,"surface":1,"rails":[21,22,23,99],"state":"wait_station","manual_mode":false,"speed":-0.0,"schedule":{"records":[]},"stock":[[40,"wagon",1040,512.5,0.25,true],[41,"wagon",300,512,0.75,false]],"carriages":[40,41]}
{"id":8,"surface":3,"rails":{},"stock":[[42,"wagon",0,0,0,true]]}
{"id":9,"surface":3,"stock":{}}
"#),
    ("raw/forces.jsonl", r#"{"name":"crew","index":1,"mining_drill_productivity_bonus":0.30000000000000004,"worker_robots_speed_modifier":2.0,"zero_bonus":0,"bonus_names":["a"],"stack_bonus_on":true,"technologies":{"weaving":{"researched":true,"level":1},"dyeing":{"researched":false,"level":3.0}},"current_research":"dyeing","research_progress":0.125,"recipe_productivity":{"cloth":0.1}}
{"name":"wild","index":2,"technologies":{"weaving":{"researched":false}},"recipe_productivity":{}}
"#),
    ("raw/platforms.jsonl", r#"{"index":1,"name":"barge \"\u00e9\"","speed":0.000012500000000000001,"weight":1e16,"tie":0.0000000298023223876953125,"distance":123456789012345680000.0}
"#),
    ("raw/circuits.jsonl", r#"{"id":1,"signals":[{},{"signal":{"name":"peg"},"count":-2147483648}],"members":[[12,"circuit_red"]]}
"#),
    ("raw/electric.jsonl", r#""#),
    ("raw/logistics.jsonl", r#"{"id":2,"id":3,"contents":{"peg":1},"contents":{"peg":2,"cloth":0.5}}
"#),
    ("raw/players.jsonl", r#"{"index":1,"force":"crew","tags":"tab\tline\nslash\/bell\u0007 \ud83d\ude00  "}"#),
    ("raw/surfaces/1-meadow/surface.json", r#"{"index":1,"name":"meadow","chunks":[[0,0],[-1,0]],"properties":{"gravity":10.0,"pressure":-0},"daytime":0.7071067811865476,"territories":[]}"#),
    ("raw/surfaces/1-meadow/tiles.jsonl", r#"{"cx":0,"cy":0,"palette":["moss"],"tiles":[0,0,0,0],"hidden":[]}
{"cx":-1,"cy":0,"palette":["moss","sand"],"tiles":[0,1,0,0],"pollution":3.5000000000000000}
"#),
    ("raw/surfaces/1-meadow/resources.jsonl", r#"{"cx":0,"cy":0,"resources":{"flint":[[128,128,500],[384,128,250.0]],"none":[]}}
"#),
    ("raw/surfaces/1-meadow/fluids.jsonl", r#"{"id":1,"capacity":100.0,"name":"brine","amount":33.333333333333335701809119200333952903747558593750}
"#),
    ("raw/surfaces/1-meadow/rail_segments.jsonl", r#"{"id":21,"length":2048,"rails":[21,22],"overlaps":{}}
"#),
    ("raw/surfaces/1-meadow/unit_groups.jsonl", r#""#),
    ("raw/surfaces/1-meadow/entities.jsonl", r#"{"name":"fern","type":"tree","x":384,"y":128,"tree_stage":1}
{"id":40,"name":"wagon","type":"cargo-wagon","x":1040,"y":512,"orientation":16384,"inventories":[{"index":1,"name":"cargo","size":40}]}
{"id":23,"name":"track","type":"straight-rail","x":1536,"y":512,"length":1024,"rail_ends":[[1536,0,0,0],[1536,1024,8,0]]}
{"id":21,"name":"track","type":"straight-rail","x":512,"y":512,"length":1024,"rail_ends":[[1024,512,4,0],[0,512,12,0]]}
{"id":22,"name":"track","type":"straight-rail","x":1536,"y":512,"length":1024,"rail_ends":[[2048,512,4,0],[1024,512,12,0]]}
{"id":24,"name":"bend","type":"curved-rail-a","x":2300,"y":300,"length":1314,"rail_ends":[[1408,1280,8,0],[1664,0,1,0]]}
{"id":25,"name":"bridge","type":"elevated-straight-rail","x":1536,"y":512,"length":724,"rail_ends":[[1280,256,14,1],[1792,768,6,1]]}
{"name":"fern","type":"tree","x":128,"y":128}
{"name":"alder","type":"tree","x":128.0,"y":128,"tree_grey":2}
{"name":"alder","type":"tree","x":128.0,"y":128,"tree_grey":15}
{"id":9,"name":"peg","type":"container","x":128,"y":-128,"status":"","inventories":[{"index":1,"size":4,"slots":[[1,"cloth","normal",50],[2,"cloth","normal",3,{"health":0.25}]]}],"sections":[{},{"filters":[{},[]]}],"backer_name":"\"Dock\" \\ 1"}
"#),
    ("raw/surfaces/3-barge/surface.json", r#"{"index":3,"name":"barge","chunks":[[0,0]]}"#),
    ("raw/surfaces/3-barge/tiles.jsonl", r#""#),
    ("raw/surfaces/3-barge/resources.jsonl", r#""#),
    ("raw/surfaces/3-barge/fluids.jsonl", r#""#),
    ("raw/surfaces/3-barge/rail_segments.jsonl", r#""#),
    ("raw/surfaces/3-barge/unit_groups.jsonl", r#""#),
    ("raw/surfaces/3-barge/entities.jsonl", r#"{"id":60,"name":"hub","type":"space-platform-hub","x":0,"y":0,"logistic_points":[{"sections":[{"active":true,"multiplier":1.5,"filters":[{},{"value":{"name":"cloth"},"min":10,"max":25,"import_from":"meadow"},{"value":{"name":"peg","quality":"fine"},"min":3,"minimum_delivery_count":5}]},{"active":false,"filters":[{"value":{"name":"flint"},"min":1}]},{"active":true,"filters":[{"value":{"name":"flint"},"min":0,"import_from":"meadow"}]},{"index":4}]}]}
{"id":61,"name":"seed","type":"cargo-pod","x":-64,"y":32,"force":"crew","procession_tick":12,"cargo_pod_state":"ascending","cargo_pod_origin":60,"cargo_pod_destination":{"type":2,"station":60},"inventories":[{"index":1,"size":10,"slots":[[1,"cloth","normal",20]]},{"index":2,"size":1}]}
{"id":62,"name":"seed","type":"cargo-pod","x":0,"y":0,"cargo_pod_state":"awaiting_launch","cargo_pod_destination":{"type":0},"inventories":{}}
{"id":63,"name":"pad","type":"cargo-landing-pad","x":0,"y":0,"logistic_points":[]}
"#),
    ("out/data-raw-dump.json", r#"{"cargo-wagon":{"wagon":{"type":"cargo-wagon","name":"wagon","joint_distance":4}},
"unit":{"grub":{"type":"unit","name":"grub","movement_speed":0.2,"order":"b","attack_parameters":{"type":"projectile","range":0.5,"cooldown":35,"sound":{"filename":"x"},"ammo_type":{"action":[{"type":"direct","action_delivery":{"type":"instant","target_effects":[{"type":"damage","damage":{"amount":7,"type":"bite"}},{"type":"play-sound","volume":1}]}}]}},"max_spawn_shift":3}},
"unit-spawner":{"mound":{"type":"unit-spawner","result_units":[["grub",[[0,0.3],[0.6,0.0]]],{"unit":"moth","spawn_points":[]}],"spawning_cooldown":[360,150],"absorptions_per_second":{"smoke":{"absolute":20}},"healing_per_tick":0.5}},
"ammo-turret":{"slinger":{"type":"ammo-turret","attack_parameters":{"range":18},"rotation_speed":0.015,"gun_barrel":{},"energy_source":{"type":"void","light":{"a":1}},"dying_trigger_effect":{"type":"create-entity","entity_name":"puff"}}},
"projectile":{"stone":{"type":"projectile","name":"stone","acceleration":0.005,"direction_only":true,"animation":{"a":1},"action":{"type":"area","radius":2.5,"action_delivery":{"type":"instant","target_effects":[{"type":"damage","damage":{"amount":4.5,"type":"impact"},"probability":0.5},{"type":"create-sticker","sticker":"itch"},{"type":"nested-result","projectile":"stone"}]}}}},
"sticker":{"itch":{"type":"sticker","name":"itch","duration_in_ticks":600,"damage_per_tick":{"amount":0.1,"type":"itch"},"flags":["a"],"spread_fire_entity":"ember"}},
"fire":{"ember":{"type":"fire","name":"ember","on_damage_tick_effect":{"type":"direct","action_delivery":{"target_effects":{"type":"damage","damage":{"amount":1,"type":"heat"},"lower_damage_modifier":0}}},"shift":[0,1]}},
"explosion":{"puff":{"type":"explosion","name":"puff","sound":{},"icons":[]}},
"ammo":{"pebbles":{"type":"ammo","magazine_size":10,"ammo_category":"pebble","ammo_type":{"action":{"type":"direct","repeat_count":3,"action_delivery":{"type":"projectile","projectile":"stone","starting_speed":1}}}},"dart":{"type":"ammo","ammo_category":"dart"}},
"gun":{"sling":{"type":"gun","attack_parameters":{"type":"projectile","range":15.0,"shell_particle":{"a":1}}}},
"capsule":{"flask":{"type":"capsule","capsule_action":{"type":"throw","attack_parameters":{"range":25,"ammo_type":{"action":[{"type":"direct","action_delivery":[{"type":"stream","stream":"nowhere"}]},{"type":"area","radius":0,"action_delivery":{"target_effects":{"damage":{"amount":2,"type":"cold"}}}}]}}}}},
"planet":{"meadow":{"type":"planet","distance":15,"orientation":0.275,"surface_properties":{},"asteroid_spawn_definitions":[{"asteroid":"pebble","spawn_points":[]}]},"fen":{"type":"planet","distance":10.0}},
"space-location":{"edge":{"type":"space-location","distance":50,"gravity_pull":-10,"icon":"x"}},
"space-connection":{"meadow-fen":{"type":"space-connection","from":"meadow","to":"fen","length":15000,"order":"a"}},
"utility-constants":{"default":{"space_platform_max_speed":3.3333333333333335,"space_platform_starfield_movement_vector":[0,1],"asteroid_spawning_offset":[[0,1],[2,3]],"asteroid_color":1,"other":2,"space_platform_scale":1}}}
"#),
    ("out/item-locale.json", r#"{"names":{"cloth":"Cloth \"A\"","peg":"Zapfen \u00fc\nx","odd":1.0,"none":{}},"descriptions":{"cloth":"x"}}"#),
    ("out/Fluid-locale.json", r#"{"names":{"brine":"Brine"}}"#),
    ("out/tile-locale.json", r#"{"names":{}}"#),
];

const WANT: &[(&str, &str)] = &[
    ("census.json", r#"{
 "tick": 128,
 "totals": {
  "trains": 1,
  "entities": 11,
  "platforms": 1,
  "belt_items": 5,
  "robots_in_flight": 2,
  "rolling_stock": 1
 },
 "surfaces": {
  "meadow": {
   "platform": null,
   "chunks": 2,
   "entities": 9,
   "entities_by_type": {
    "straight-rail": 3,
    "tree": 3,
    "logistic-robot": 2,
    "cargo-wagon": 1,
    "curved-rail-a": 1
   },
   "entities_by_name": {
    "track": 4,
    "fern": 3,
    "peg": 1,
    "wagon": 1
   },
   "tiles_by_name": {
    "moss": 2047,
    "sand": 1
   },
   "belt_items": 5,
   "belt_stacks": 4,
   "fluid_segments": 1
  },
  "barge \"é\"": {
   "platform": "barge",
   "chunks": 1,
   "entities": 2,
   "entities_by_type": {
    "space-platform-hub": 1,
    "cargo-pod": 1
   },
   "entities_by_name": {
    "hub": 1,
    "seed": 1,
    "mound": 1
   },
   "tiles_by_name": {
    "deck": 1024
   },
   "belt_items": 0,
   "belt_stacks": 0,
   "fluid_segments": 0
  }
 },
 "forces": {
  "crew": {
   "technologies_researched": 1,
   "technologies_total": 2,
   "current_research": "dyeing",
   "research_progress": 0.125,
   "bonuses": {
    "mining_drill_productivity_bonus": 0.30000000000000004,
    "worker_robots_speed_modifier": 2
   },
   "recipe_productivity": {
    "cloth": 0.1
   }
  },
  "wild": {
   "technologies_researched": 0,
   "technologies_total": 1,
   "current_research": null,
   "research_progress": 0,
   "bonuses": {},
   "recipe_productivity": {}
  }
 }
}
"#),
    ("circuits.jsonl", r#"{"id":1,"signals":[{},{"signal":{"name":"peg"},"count":-2147483648}],"members":[[12,"circuit_red"]]}
"#),
    ("combat.json", r#"{"entities":{"beetle":{"type":"unit","max_health":75,"collision_layers":["body","shell"],"in_use":false,"spawned":false,"blocks_creatures":true,"blocks_characters":false},"grub":{"type":"unit","max_health":15,"collision_layers":["soil","body"],"resistances":{"heat":{"percent":0.1}},"in_use":false,"spawned":true,"blocks_creatures":true,"blocks_characters":false,"attack_parameters":{"type":"projectile","range":0.5,"cooldown":35,"ammo_type":{"action":[{"type":"direct","action_delivery":{"type":"instant","target_effects":[{"type":"damage","damage":{"amount":7,"type":"bite"}}]}}]}},"movement_speed":0.2,"damage":[{"type":"bite","amount":7,"per":"hit","from":"attack_parameters"}]},"mound":{"type":"unit-spawner","max_health":350,"collision_layers":["body"],"healing_per_tick":0.02,"in_use":true,"spawned":false,"blocks_creatures":true,"blocks_characters":false,"result_units":[["grub",[[0,0.3],[0.6,0]]],{"unit":"moth"}],"spawning_cooldown":[360,150],"absorptions_per_second":{"smoke":{"absolute":20}}},"pond":{"type":"simple-entity","max_health":1,"collision_layers":["body","person"],"collides_with_tiles_only":true,"in_use":false,"spawned":false,"blocks_creatures":false,"blocks_characters":false},"slinger":{"type":"ammo-turret","max_health":400,"collision_layers":["person"],"attack_parameters":null,"in_use":false,"spawned":false,"blocks_creatures":false,"blocks_characters":true,"dying_trigger_effect":{"type":"create-entity","entity_name":"puff"},"rotation_speed":0.015,"energy_source":{"type":"void"}},"walker":{"type":"character","max_health":250,"collision_layers":["person"],"in_use":false,"spawned":false,"blocks_creatures":false,"blocks_characters":true}},"items":{"dart":{"type":"ammo","ammo_category":"dart","magazine_size":1},"pebbles":{"type":"ammo","ammo_type":{"action":{"type":"direct","repeat_count":3,"action_delivery":{"type":"projectile","projectile":"stone","starting_speed":1}}},"ammo_category":"pebble","magazine_size":10,"damage":[{"type":"impact","amount":4.5,"per":"hit","radius":2.5,"via":["stone"],"repeat":3,"probability":0.5},{"type":"itch","amount":0.1,"per":"tick","via":["stone","itch"]},{"type":"heat","amount":1,"per":"tick","via":["stone","itch","ember"],"repeat":3,"lower_damage_modifier":0}]},"sling":{"type":"gun","attack_parameters":{"type":"projectile","range":15}},"flask":{"type":"capsule","capsule_action":{"type":"throw","attack_parameters":{"range":25,"ammo_type":{"action":[{"type":"direct","action_delivery":[{"type":"stream","stream":"nowhere"}]},{"type":"area","radius":0,"action_delivery":{"target_effects":{"damage":{"amount":2,"type":"cold"}}}}]}}},"damage":[{"type":"cold","amount":2,"per":"hit"}]}},"effects":{"ember":{"type":"fire","on_damage_tick_effect":{"type":"direct","action_delivery":{"target_effects":{"type":"damage","damage":{"amount":1,"type":"heat"},"lower_damage_modifier":0}}}},"itch":{"type":"sticker","duration_in_ticks":600,"damage_per_tick":{"amount":0.1,"type":"itch"},"spread_fire_entity":"ember"},"puff":{"type":"explosion"},"stone":{"type":"projectile","acceleration":0.005,"direction_only":true,"action":{"type":"area","radius":2.5,"action_delivery":{"type":"instant","target_effects":[{"type":"damage","damage":{"amount":4.5,"type":"impact"},"probability":0.5},{"type":"create-sticker","sticker":"itch"},{"type":"nested-result","projectile":"stone"}]}}}}}
"#),
    ("defines.json", r#"{"cargo_destination":{"invalid":0,"orbit":1,"station":2,"stop":2},"direction":{"north":0,"east":4}}
"#),
    ("electric.jsonl", r#""#),
    ("footprints.json", r#"{"peg":{"tiles":[1,1],"turns":false},"wagon":{"tiles":[2,6.5],"turns":true}}
"#),
    ("forces.jsonl", r#"{"name":"crew","index":1,"mining_drill_productivity_bonus":0.30000000000000004,"worker_robots_speed_modifier":2,"zero_bonus":0,"bonus_names":["a"],"stack_bonus_on":true,"technologies":{"weaving":{"researched":true,"level":1},"dyeing":{"researched":false,"level":3}},"current_research":"dyeing","research_progress":0.125,"recipe_productivity":{"cloth":0.1}}
{"name":"wild","index":2,"technologies":{"weaving":{"researched":false}}}
"#),
    ("locale.json", r#"{"Fluid":{"brine":"Brine"},"item":{"cloth":"Cloth \"A\"","peg":"Zapfen ü\nx","odd":1.0,"none":{}}}
"#),
    ("logistics.jsonl", r#"{"id":3,"contents":{"peg":2,"cloth":0.5}}
"#),
    ("manifest.json", r#"{"format":3,"mode":"export","tick":128,"mods":{"base":"1.0"},"map_settings":{"pollution":{"ageing":1,"min":1e-05}},"surfaces":[{"index":1,"name":"meadow","folder":"1-meadow","chunks":2,"entities":9,"by_name":{"peg":1,"track":4,"wagon":1,"fern":3},"by_type":{"straight-rail":3,"tree":3,"cargo-wagon":1,"curved-rail-a":1,"logistic-robot":2},"tiles":{"moss":2047,"sand":1},"belts":{"items":5,"stacks":4,"game_items":5},"fluid_segments":1},{"index":3,"name":"barge \"é\"","folder":"3-barge","platform":"barge","chunks":1,"entities":2,"by_name":{"hub":1,"seed":1,"mound":1},"by_type":{"space-platform-hub":1,"cargo-pod":1},"tiles":{"deck":1024},"belts":{"items":0,"stacks":0,"game_items":0},"fluid_segments":0}],"totals":{"trains":1,"entities":0,"platforms":1}}
"#),
    ("platforms.jsonl", r#"{"index":1,"name":"barge \"é\"","speed":1.25e-05,"weight":1e+16,"tie":2.9802322387695312e-08,"distance":1.2345678901234568e+20}
"#),
    ("players.jsonl", r#"{"index":1,"force":"crew","tags":"tab\tline\nslash/bell\u0007 😀  "}
"#),
    ("pods.jsonl", r#"{"id":61,"force":"crew","x":-64,"y":32,"procession_tick":12,"surface":3,"state":"ascending","in_flight":true,"origin":60,"destination":{"type":"stop","station":60},"contents":[[1,"cloth","normal",20]]}
{"id":62,"x":0,"y":0,"surface":3,"state":"awaiting_launch","in_flight":false,"destination":{"type":"invalid"}}
"#),
    ("requests.jsonl", r#"{"id":60,"type":"space-platform-hub","surface":3,"from":{"meadow":[{"name":"cloth","quality":"normal","min":15,"max":37.5},{"name":"flint","quality":"normal","min":0}],"any":[{"name":"peg","quality":"fine","min":4.5,"minimum_delivery_count":5}]}}
"#),
    ("space.json", r#"{"locations":{"edge":{"type":"space-location","distance":50,"gravity_pull":-10},"fen":{"type":"planet","distance":10},"meadow":{"type":"planet","distance":15,"orientation":0.275,"asteroid_spawn_definitions":[{"asteroid":"pebble"}]}},"connections":{"meadow-fen":{"from":"meadow","to":"fen","length":15000}},"constants":{"space_platform_max_speed":3.3333333333333335,"asteroid_spawning_offset":[[0,1],[2,3]]}}
"#),
    ("surfaces/1-meadow/entities.jsonl", r#"{"id":9,"name":"peg","type":"container","x":128,"y":-128,"status":"","inventories":[{"index":1,"size":4,"slots":[[1,"cloth","normal",50],[2,"cloth","normal",3,{"health":0.25}]]}],"sections":[{},{"filters":[{},[]]}],"backer_name":"\"Dock\" \\ 1"}
{"id":21,"name":"track","type":"straight-rail","x":512,"y":512,"length":1024,"rail_ends":[[1024,512,4,0],[0,512,12,0]]}
{"id":22,"name":"track","type":"straight-rail","x":1536,"y":512,"length":1024,"rail_ends":[[2048,512,4,0],[1024,512,12,0]]}
{"id":23,"name":"track","type":"straight-rail","x":1536,"y":512,"length":1024,"rail_ends":[[1536,0,0,0],[1536,1024,8,0]]}
{"id":24,"name":"bend","type":"curved-rail-a","x":2300,"y":300,"length":1314,"rail_ends":[[1408,1280,8,0],[1664,0,1,0]]}
{"id":25,"name":"bridge","type":"elevated-straight-rail","x":1536,"y":512,"length":724,"rail_ends":[[1280,256,14,1],[1792,768,6,1]]}
{"id":40,"name":"wagon","type":"cargo-wagon","x":1040,"y":512,"orientation":16384,"inventories":[{"index":1,"name":"cargo","size":40}]}
{"name":"alder","type":"tree","x":128,"y":128,"tree_grey":15}
{"name":"alder","type":"tree","x":128,"y":128,"tree_grey":2}
{"name":"fern","type":"tree","x":128,"y":128}
{"name":"fern","type":"tree","x":384,"y":128,"tree_stage":1}
"#),
    ("surfaces/1-meadow/fluids.jsonl", r#"{"id":1,"capacity":100,"name":"brine","amount":33.333333333333336}
"#),
    ("surfaces/1-meadow/rail_crossings.jsonl", r#"{"a":22,"b":23,"x":1536,"y":512,"offset_a":512,"offset_b":512}
{"a":22,"b":24,"x":1498,"y":512,"offset_a":550,"offset_b":775}
{"a":23,"b":24,"x":1536,"y":366,"offset_a":366,"offset_b":926}
"#),
    ("surfaces/1-meadow/rail_segments.jsonl", r#"{"id":21,"length":2048,"rails":[21,22]}
"#),
    ("surfaces/1-meadow/resources.jsonl", r#"{"cx":0,"cy":0,"resources":{"flint":[[128,128,500],[384,128,250]]}}
"#),
    ("surfaces/1-meadow/surface.json", r#"{"index":1,"name":"meadow","chunks":[[0,0],[-1,0]],"properties":{"gravity":10,"pressure":0},"daytime":0.7071067811865476}
"#),
    ("surfaces/1-meadow/tiles.jsonl", r#"{"cx":0,"cy":0,"palette":["moss"],"tiles":[0,0,0,0]}
{"cx":-1,"cy":0,"palette":["moss","sand"],"tiles":[0,1,0,0],"pollution":3.5}
"#),
    ("surfaces/1-meadow/unit_groups.jsonl", r#""#),
    ("surfaces/3-barge/entities.jsonl", r#"{"id":60,"name":"hub","type":"space-platform-hub","x":0,"y":0,"logistic_points":[{"sections":[{"active":true,"multiplier":1.5,"filters":[{},{"value":{"name":"cloth"},"min":10,"max":25,"import_from":"meadow"},{"value":{"name":"peg","quality":"fine"},"min":3,"minimum_delivery_count":5}]},{"active":false,"filters":[{"value":{"name":"flint"},"min":1}]},{"active":true,"filters":[{"value":{"name":"flint"},"min":0,"import_from":"meadow"}]},{"index":4}]}]}
{"id":61,"name":"seed","type":"cargo-pod","x":-64,"y":32,"force":"crew","procession_tick":12,"cargo_pod_state":"ascending","cargo_pod_origin":60,"cargo_pod_destination":{"type":2,"station":60},"inventories":[{"index":1,"size":10,"slots":[[1,"cloth","normal",20]]},{"index":2,"size":1}]}
{"id":62,"name":"seed","type":"cargo-pod","x":0,"y":0,"cargo_pod_state":"awaiting_launch","cargo_pod_destination":{"type":0}}
{"id":63,"name":"pad","type":"cargo-landing-pad","x":0,"y":0}
"#),
    ("surfaces/3-barge/fluids.jsonl", r#""#),
    ("surfaces/3-barge/rail_crossings.jsonl", r#""#),
    ("surfaces/3-barge/rail_segments.jsonl", r#""#),
    ("surfaces/3-barge/resources.jsonl", r#""#),
    ("surfaces/3-barge/surface.json", r#"{"index":3,"name":"barge","chunks":[[0,0]]}
"#),
    ("surfaces/3-barge/tiles.jsonl", r#""#),
    ("surfaces/3-barge/unit_groups.jsonl", r#""#),
    ("trains.jsonl", r#"{"id":7,"surface":1,"rails":[21,22,23,99],"state":"wait_station","manual_mode":false,"speed":0,"schedule":{},"carriages":[40,41],"carriage_track":[{"id":40,"front":[22,496],"back":[21,496],"off_track":0.5},{"id":41,"front":[21,212],"back":[21,1024],"off_track":212}]}
{"id":8,"surface":3,"carriage_track":[{"id":42,"off_track":0}]}
{"id":9,"surface":3}
"#),
];
