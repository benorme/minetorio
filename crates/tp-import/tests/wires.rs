//! Which of the real game's things take which wire, against what a player's wire did at each of them there.
//! Skipped without the recording, which is never part of the repository.

use serde_json::Value;
use std::path::{Path, PathBuf};
use tp_base::*;
use tp_circuit::Wire;
use tp_sim::testing::{Driver, PLAYER};
use tp_sim::*;

fn local(name: &str) -> Option<PathBuf> {
    let at = Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local").join(name)).find(|p| p.is_file());
    if at.is_none() {
        eprintln!("skipped: no local/{name}");
    }
    at
}

#[test]
fn who_takes_which_wire() {
    let (Some(file), Some(from)) = (local("bench/wires/takes.jsonl"), local("export/huel-v3/manifest.json")) else { return };
    let bundle = tp_import::bundle::Bundle::open(from.parent().unwrap()).unwrap();
    let protos = (*bundle.names.protos).clone();
    // These take none there. Only a wire distance in their prototypes, which is not kept yet, tells them from others of their class.
    // The wall stood alone: beside a gate it takes one, and the gate obeys that. Here the gate takes it itself.
    let known = ["captive-biter-spawner", "electric-energy-interface", "fusion-generator", "fusion-reactor", "gate", "heat-interface", "jellystem", "lightning-collector", "lightning-rod",
        "one-way-valve", "overflow-valve", "top-up-valve", "rail-support", "simple-entity-with-force", "simple-entity-with-owner", "spidertron", "car", "tank",
        "stone-wall", "tree-plant", "yumako-tree"];
    let (mut seen, mut wrong) = (0, vec![]);
    for line in std::fs::read_to_string(file).unwrap().lines() {
        let row: Value = serde_json::from_str(line).unwrap();
        let name = row["name"].as_str().unwrap();
        let Some(proto) = protos.entity(name) else { continue };
        let mut d = Driver::powered(protos.clone());
        d.run(1);
        let size = protos.entities[proto.idx()].size(Dir::N);
        let pos = Pos::new(size.0 as i32 * FX / 2, size.1 as i32 * FX / 2);
        d.act(ActionKind::Build { surface: SurfaceId(0), proto, pos, dir: Dir::N, quality: protos.quality("normal").unwrap(), force: PLAYER });
        d.run(1);
        let Some(id) = d.events().iter().find_map(|e| if let Event::EntityBuilt { entity, .. } = e { Some(*entity) } else { None }) else { continue };
        seen += 1;
        for (key, wire) in [("red", Some(Wire::Red)), ("green", Some(Wire::Green)), ("copper", None)] {
            let (there, here) = (row[key].as_i64().unwrap() != 0, !d.world.wire_places(id, wire).is_empty());
            if there != here && !(here && known.contains(&name)) {
                wrong.push(format!("{name}: {key} there {there}, here {here}"));
            }
        }
    }
    assert!(seen > 90, "only {seen} could be built");
    assert!(wrong.is_empty(), "{seen} looked at, {} differ:\n{}", wrong.len(), wrong.join("\n"));
}
