//! What goes over when settings are copied, from every kind of thing to every other, against what the real game gave.
//! Skipped without the recording, which is never part of the repository.

use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use tp_base::*;
use tp_circuit::{Cmp, Condition, DeciderOutput, Operand, Params, Selector, SignalId};
use tp_sim::control::{Control, DeviceSettings};
use tp_sim::proto::{EntityData, RecipeProto, Table};
use tp_sim::robots::{RequestFilter, RequestSection, NO_MAX, TIMES_ONE};
use tp_sim::settings::Setting;
use tp_sim::testing::{Driver, PLAYER};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

fn local(name: &str) -> Option<PathBuf> {
    let at = Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local").join(name)).find(|p| p.is_file());
    if at.is_none() {
        eprintln!("skipped: no local/{name}");
    }
    at
}
fn rows(file: &Path) -> Vec<Value> {
    std::fs::read_to_string(file).unwrap().lines().map(|l| serde_json::from_str(l).unwrap()).collect()
}
fn protos() -> Option<Prototypes> {
    let from = local("export/huel-v3/manifest.json")?;
    let mut p = (*tp_import::bundle::Bundle::open(from.parent().unwrap()).unwrap().names.protos).clone();
    // There everything had been researched.
    p.recipes = Table::new(p.recipes.iter().map(|(n, r)| (n.to_string(), RecipeProto { enabled: true, ..r.clone() })).collect()).unwrap();
    p.index();
    Some(p)
}

fn put(d: &mut Driver, name: &str, x: i32, y: i32) -> Option<EntityId> {
    let proto = d.world.protos().entity(name)?;
    let p = &d.world.protos().entities[proto.idx()];
    let size = p.size(Dir::N);
    let mut places = vec![Pos::new(x * FX + size.0 as i32 * FX / 2, y * FX + size.1 as i32 * FX / 2)];
    // Carriages stand on track, stops and signals beside it. In halves of a tile, from where the track begins.
    let beside: &[(i32, i32)] = match p.data {
        EntityData::Stock { .. } => &[(2, 12)],
        EntityData::TrainStop { .. } => &[(6, 10), (6, 12)],
        EntityData::RailSignal { .. } => &[(5, 9), (5, 11), (-1, 9), (-1, 11)],
        _ => &[],
    };
    if !beside.is_empty() {
        for i in 0..6 {
            put(d, "straight-rail", x, y + 2 * i)?;
        }
        places = beside.iter().map(|p| Pos::new(x * FX + p.0 * FX / 2, y * FX + p.1 * FX / 2)).collect();
    }
    let quality = normal(d);
    places.into_iter().find_map(|pos| {
        d.events();
        d.act(ActionKind::Build { surface: S, proto, pos, dir: Dir::N, quality, force: PLAYER });
        d.run(1);
        d.events().iter().find_map(|e| if let Event::EntityBuilt { entity, .. } = e { Some(*entity) } else { None })
    })
}
fn item(d: &Driver, name: &str) -> ItemId {
    ItemId(d.world.protos().items.find(name).unwrap() as u16)
}
fn normal(d: &Driver) -> QualityId {
    d.world.protos().quality("normal").unwrap()
}
fn iron(d: &Driver) -> SignalId {
    d.world.protos().signals.item(item(d, "iron-plate"), normal(d))
}
/// The one condition everything in the recording was given.
fn when(d: &Driver) -> Condition {
    Condition::new(iron(d), Cmp::Gt, Operand::constant(42))
}

/// Set something else than usual on everything that can be set on it, as it was done there.
fn dress(d: &mut Driver, entity: EntityId, there: &Value) {
    let recipe = there["recipe"].as_str();
    // A plain chest, say, has no condition, though ours keeps one without a use.
    let switched = there["control_behavior"]["circuit_condition"]["constant"] == 42;
    let (plate, quality, signal) = (item(d, "iron-plate"), normal(d), iron(d));
    for s in d.world.settings(entity) {
        let a = match s {
            Setting::Recipe { .. } => match recipe.and_then(|r| d.world.protos().recipes.find(r)) {
                Some(r) => ActionKind::SetRecipe { entity, recipe: RecipeId(r as u16), quality },
                None => continue,
            },
            Setting::Slots { role, .. } => ActionKind::SetBar { entity, role, bar: 4 },
            Setting::Arm { .. } => {
                d.act(ActionKind::SetFilter { entity, role: 0, slot: 0, item: plate });
                d.act(ActionKind::SetFiltering { entity, on: true });
                ActionKind::SetInserter { entity, limit: 2, leave_listed: true, lanes: 3 }
            }
            Setting::Splitter { .. } => ActionKind::SetSplitter { entity, in_side: 0, out_side: 1, filter: plate },
            Setting::Control { .. } if switched => ActionKind::SetControl { entity, control: Control { gated: true, when: when(d), ..Default::default() } },
            Setting::Combinator { params } => {
                let params = match params {
                    Params::Constant { sections, .. } => Params::Constant { enabled: false, sections },
                    Params::Arithmetic { first, op, second, .. } => Params::Arithmetic { first, op, second, output: signal },
                    Params::Decider { conditions, .. } => {
                        Params::Decider { conditions, outputs: vec![DeciderOutput { signal, ..Default::default() }], else_outputs: vec![] }
                    }
                    Params::Selector(_) => Params::Selector(Selector::Count { output: signal }),
                };
                ActionKind::SetCombinator { entity, params }
            }
            Setting::Device { settings } => {
                let settings = match settings {
                    DeviceSettings::Lamp { coloured, mode, colour, .. } => DeviceSettings::Lamp { always_on: true, coloured, mode, colour },
                    DeviceSettings::Panel { on_map, messages, .. } => DeviceSettings::Panel { always_show: true, on_map, messages },
                    DeviceSettings::Switch { closed } => DeviceSettings::Switch { closed: !closed },
                    DeviceSettings::Speaker { instrument, note, pitched, stop, polyphony, volume_from, reach, alert, on_map, icon, .. } => {
                        DeviceSettings::Speaker { instrument, note, pitched, stop, polyphony, volume: 3000, volume_from, reach, alert, on_map, icon, text: "copied".into() }
                    }
                    s => s,
                };
                ActionKind::SetDevice { entity, settings }
            }
            Setting::Requests { .. } => {
                let filters = vec![RequestFilter { item: plate, quality, min: 123, max: NO_MAX }];
                ActionKind::SetRequests { entity, sections: vec![RequestSection { active: true, multiplier: TIMES_ONE, group: String::new(), filters }] }
            }
            Setting::Storage { .. } => ActionKind::SetStorageFilter { entity, item: item(d, "copper-plate"), quality },
            Setting::Stop { enabled, .. } => ActionKind::SetStop { entity, name: "Copied".into(), limit: 3, priority: 77, enabled },
            Setting::Schedule { .. } => {
                let full = tp_sim::rail_sched::WaitFor::and(tp_sim::rail_sched::WaitCond::Full {});
                let records = vec![tp_sim::rail_sched::TrainRecord::stop("Copied", vec![full])];
                ActionKind::SetSchedule { entity, schedule: tp_sim::rail_sched::TrainSchedule { records, interrupts: vec![] }, current: 0 }
            }
            Setting::Paint { .. } if there["color"].is_object() => ActionKind::SetColour { entity, colour: 0x1A99E6 },
            Setting::Priority { .. } => ActionKind::SetPriority { entity, targets: vec![d.world.protos().entity("small-biter").unwrap()], only: true },
            Setting::SpaceRequests { .. } => {
                let requests = vec![tp_space::Request { key: tp_space::Key::new(plate, quality), count: 123, ..Default::default() }];
                ActionKind::SetSpaceRequests { entity, sections: vec![tp_sim::space::SpaceSection { active: true, multiplier: TIMES_ONE, group: String::new(), requests }] }
            }
            _ => continue,
        };
        d.act(a);
    }
    d.run(1);
}

/// The words of the recording for one of ours, and which part of a circuit behaviour it was.
fn ours(d: &Driver, before: &[Setting], after: &[Setting]) -> BTreeSet<&'static str> {
    let gate = when(d);
    let news = after.iter().filter(|s| !before.contains(s));
    news.filter_map(|s| {
        Some(match s {
            Setting::Recipe { .. } => "recipe",
            Setting::Slots { .. } => "bar",
            Setting::Arm { .. } => "filters",
            Setting::Splitter { .. } => "splitter",
            // What else there is about circuits has a recording of its own.
            Setting::Control { control } if control.when == gate => "gate",
            Setting::Combinator { .. } => "combinator",
            Setting::Device { .. } => "device",
            Setting::Requests { .. } | Setting::Storage { .. } | Setting::SpaceRequests { .. } => "requests",
            Setting::Stop { .. } => "stop",
            Setting::Priority { .. } => "priority",
            Setting::Paint { .. } => "paint",
            Setting::Schedule { .. } => "schedule",
            _ => return None,
        })
    })
    .collect()
}
fn theirs(got: &Value, to: &str) -> BTreeSet<&'static str> {
    let mut out = BTreeSet::new();
    for (key, v) in got.as_object().into_iter().flatten() {
        out.insert(match key.as_str() {
            "recipe" => "recipe",
            "bar" => "bar",
            "inventory" => "bar",
            "filters" => "filters",
            "output_priority" => "splitter",
            // Without any it says no more than whether buffer chests may bring them.
            "request_filters" if v["sections"].is_array() => "requests",
            "priority-list" => "priority",
            "manual_trains_limit" => "stop",
            // A lamp's is among its circuit settings here.
            "schedule" => "schedule",
            "color" if !to.contains("lamp") => "paint",
            "switch_state" | "parameters" | "always_on" | "always_show" if to != "display-panel" || key == "always_show" => "device",
            "control_behavior" => {
                if v["circuit_condition"]["constant"] == 42 {
                    "gate"
                } else if v.get("arithmetic_conditions").or(v.get("decider_conditions")).or(v.get("operation")).is_some() || to == "constant-combinator" {
                    "combinator"
                } else {
                    continue;
                }
            }
            _ => continue,
        });
    }
    out
}

#[test]
fn what_goes_over_from_each_kind_to_each() {
    let (Some(file), Some(protos)) = (local("night/land-wires/hands/copy.jsonl"), protos()) else { return };
    let sources: Vec<Value> = rows(&file).into_iter().filter(|r| r["from"].is_string()).collect();
    let names: Vec<String> = sources.iter().map(|r| r["from"].as_str().unwrap().to_string()).collect();
    // Had not been found out there, and could be set by the script only.
    let shut = |row: &Value| ["biochamber", "fusion-reactor"].iter().any(|r| row["dressed"]["recipe"] == **r);
    // The tower does nothing here yet, so it has no condition either, and nor have mines; roboports ask for no robots, vehicles for
    // nothing.
    let missing = |from: &str, to: &str, part: &str| match part {
        "gate" => [from, to].iter().any(|n| ["agricultural-tower", "land-mine"].contains(n)),
        "requests" => from == "roboport" && to == "roboport" || [from, to].iter().any(|n| ["tank", "spidertron"].contains(n)),
        "paint" => from == "spidertron",
        _ => false,
    };
    let (mut pairs, mut same, mut wrong) = (0, 0, BTreeMap::<String, Vec<String>>::new());
    let mut left_out = BTreeSet::new();
    for row in &sources {
        let from = row["from"].as_str().unwrap();
        let mut d = Driver::powered(protos.clone());
        d.run(1);
        let Some(a) = put(&mut d, from, 0, 0) else {
            left_out.insert(from);
            continue;
        };
        dress(&mut d, a, &row["dressed"]);
        let mut there = vec![];
        for (i, n) in names.iter().enumerate() {
            if let Some(b) = put(&mut d, n, i as i32 % 12 * 16, 16 + i as i32 / 12 * 16) {
                there.push((n, b, d.world.settings(b)));
            }
        }
        let refused = |d: &mut Driver| d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
        refused(&mut d);
        for (n, b, before) in there {
            let said = d.world.copies(a, b).unwrap();
            d.act(ActionKind::CopySettings { from: a, to: b });
            d.run(1);
            assert_eq!(said, refused(&mut d) == 0, "{from} to {n}: what is said beforehand");
            let (mut us, mut them) = (ours(&d, &before, &d.world.settings(b)), theirs(&row["to"][n.as_str()][0], n));
            them.retain(|part| !missing(from, n, part));
            us.retain(|part| !missing(from, n, part) && !(*part == "recipe" && shut(row)));
            pairs += 1;
            if us == them {
                same += (!us.is_empty()) as usize;
            } else {
                wrong.entry(format!("here {us:?}, there {them:?}")).or_default().push(format!("{from} > {n}"));
            }
        }
    }
    println!("{pairs} pairs; cannot be put up here: {left_out:?}");
    assert!(pairs > 5000 && same > 500, "{pairs} pairs, {same} that give something");
    let list: Vec<String> = wrong.iter().map(|(k, v)| format!("{} x {k}: {}", v.len(), v[..v.len().min(24)].join(", "))).collect();
    println!("{same} pairs give something, and the same");
    assert!(wrong.is_empty(), "{pairs} pairs, {same} give the same; these differ:\n{}", list.join("\n"));
}
