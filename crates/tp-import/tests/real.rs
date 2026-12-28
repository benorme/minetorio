//! The reader against the player's own bundle, when there is one. Set
//! `TP_BUNDLE` to its folder, or keep it under `local/export/` of this checkout
//! or of one this worktree sits in. Prints counts only.

use std::path::{Path, PathBuf};
use tp_base::Dir;
use tp_import::bundle::*;
use tp_import::{census, load, protos, report, verify};
use tp_sim::Prototypes;

fn real() -> Option<PathBuf> {
    // Its format, if this reader knows it.
    let format = |p: &PathBuf| {
        let manifest = std::fs::read(p.join("manifest.json")).ok()?;
        let m = serde_json::from_slice::<serde_json::Value>(&manifest).ok()?;
        let format = m["format"].as_i64().filter(|f| (FORMAT..=FORMAT_NEWEST).contains(f));
        format.filter(|_| m["mode"].as_str() == Some("export"))
    };
    let found = match std::env::var_os("TP_BUNDLE") {
        Some(p) => Some(PathBuf::from(p)).filter(|p| format(p).is_some()),
        None => Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .filter_map(|a| std::fs::read_dir(a.join("local/export")).ok())
            .flat_map(|dir| dir.flatten().map(|e| e.path()))
            // The newest of those that lie side by side.
            .filter_map(|p| Some((format(&p)?, p)))
            .max()
            .map(|f| f.1),
    };
    if found.is_none() {
        eprintln!("skipped: no bundle");
    }
    if let Some(p) = &found {
        eprintln!("bundle: {}", p.display());
    }
    found
}

#[test]
fn census_matches() {
    let Some(path) = real() else { return };
    let c = census::compare(&Bundle::open(path).unwrap()).unwrap();
    assert!(c.differences.is_empty(), "{:#?}", c.differences);
    assert!(c.lines > 500);
}

#[test]
fn report_is_clean() {
    let Some(path) = real() else { return };
    let r = report::check(&Bundle::open(path).unwrap(), OnBadLine::Stop).unwrap();
    assert!(r.is_clean(), "{r}");
    assert!(r.references > 1_000_000);
}

#[test]
fn it_becomes_a_world_and_runs() {
    let Some(path) = real() else { return };
    let b = Bundle::open(path).unwrap();
    let mut i = load::build(&b).unwrap();
    let s = &i.summary;
    let entities: u64 = b.manifest["surfaces"].as_array().unwrap().iter().map(|s| s["written"].as_object().unwrap().values().map(|n| n.as_u64().unwrap()).sum::<u64>()).sum();
    let ore: u64 = b.manifest["surfaces"].as_array().unwrap().iter().map(|s| s["by_type"]["resource"].as_u64().unwrap_or(0)).sum();
    assert_eq!((s.live_total() + s.inert_total(), s.refused.len(), s.ignored), (entities - ore, 0, 0), "{s}");
    let v = verify::verify(&b, &i).unwrap();
    for subject in [
        "belt line leads where it did", "belt line length", "machine recipe", "machine speed", "craft progress", "arm hand size", "inventory total", "pole network", "roboport's docked robots", "roboport in a network or not",
        "logistic chest in a network or not", "logistic network has the same roboports", "logistic network has the same robots",
        "network stock", "requests add up to the same", "ghost",
        "track ends and length", "signal guards something or not", "signal state", "chain signal state", "stop", "trains at or bound for a stop",
        "carriage on its place", "train has its carriages in order", "train stands at its stop",
    ] {
        assert_eq!(v.different.count(subject), 0, "{v}");
        assert!(v.same[subject] > 0, "{subject}");
    }
    // What a save without space travel, or an export of format 2, has none of.
    for subject in [
        "platform: state", "platform: place", "platform: speed", "platform: weight", "platform: schedule", "platform: number of asteroids",
        "asteroid in its place, at its speed", "asteroid chunk in its place, at its speed", "cargo item by item", "slots of hubs, pads and collectors",
        "fluid in all thrusters of a platform", "requests by location", "silo: rocket, parts, automatic or not", "pod waiting on a rocket",
        "place in space", "connection in space", "formula of platforms' motion is known",
    ] {
        assert_eq!(v.different.count(subject), 0, "{v}");
    }
    if b.manifest["format"].as_i64() >= Some(3) {
        for subject in [
            "census of combat, by prototype", "every creature in its place", "rounds in turrets", "health of damaged entities",
            "pollution of the world", "evolution", "creature groups",
        ] {
            assert_eq!(v.different.count(subject), 0, "{v}");
            assert!(v.same[subject] > 0, "{subject}");
        }
    }
    let mut again = tp_sim::World::load(&i.world.save()).unwrap();
    for _ in 0..60 {
        i.world.tick();
        again.tick();
    }
    assert_eq!(i.world.checksum(), again.checksum());
}

/// The key list of the slimmed parse misses nothing the tables use.
#[test]
fn slimmed_prototypes_equal_the_full_ones() {
    let Some(path) = real() else { return };
    let text = std::fs::read_to_string(path.join("prototypes.json")).unwrap();
    let full: Prototypes = protos::from_value(&serde_json::from_str(&text).unwrap()).unwrap();
    assert_eq!(protos::parse(&text).unwrap().digest(), full.digest());
}

/// An arrow on what is about to be built points to where it puts things: as the real
/// game's own numbers for a machine facing north have it.
#[test]
fn arrows_point_to_where_things_go() {
    let Some(path) = real() else { return };
    let p = protos::parse(&std::fs::read_to_string(path.join("prototypes.json")).unwrap()).unwrap();
    let forward = [
        "transport-belt", "underground-belt", "splitter", "loader", "electric-mining-drill", "burner-mining-drill", "big-mining-drill",
        "pumpjack", "recycler", "pump", "pipe-to-ground", "boiler", "heat-exchanger", "oil-refinery", "foundry", "arithmetic-combinator",
        "decider-combinator", "selector-combinator", "train-stop", "locomotive", "rail-ramp", "flamethrower-turret", "railgun-turret",
    ];
    // An arm takes from the side it faces, a shore pump stands with its back to where the water goes,
    // and a signal looks at the trains that heed it. The last ones let their fluids out at the back.
    let back = [
        "inserter", "fast-inserter", "long-handed-inserter", "bulk-inserter", "stack-inserter", "offshore-pump", "rail-signal",
        "rail-chain-signal", "chemical-plant", "assembling-machine-3",
    ];
    let none = [
        "iron-chest", "stone-furnace", "assembling-machine-1", "steam-engine", "steam-turbine", "storage-tank", "straight-rail", "gate",
        "cargo-wagon", "gun-turret", "pipe", "small-lamp", "beacon", "medium-electric-pole", "rocket-silo", "constant-combinator",
    ];
    let all = [(&forward[..], Some(Dir::N)), (&back[..], Some(Dir::S)), (&none[..], None)];
    for (name, want) in all.iter().flat_map(|(names, want)| names.iter().map(move |n| (*n, *want))) {
        let e = p.entity(name).unwrap_or_else(|| panic!("no {name}"));
        assert_eq!(p.entities[e.idx()].points(), want, "{name}");
    }
}

/// What turns and what does not is the real game's own word, `supports_direction`.
#[test]
fn walls_and_chests_stand_one_way() {
    let Some(path) = real() else { return };
    let text = |name: &str| std::fs::read_to_string(path.join(name)).unwrap();
    let [defines, footprints] = ["defines.json", "footprints.json"].map(|n| serde_json::from_str(&text(n)).unwrap());
    let p = tp_import::names::Names::new(&text("prototypes.json"), &defines, &footprints, &[], None).unwrap().protos;
    let stands = |name: &str| p.entities[p.entity(name).unwrap_or_else(|| panic!("no {name}")).idx()].stands(Dir::E);
    for name in ["stone-wall", "steel-chest", "medium-electric-pole", "small-lamp", "gun-turret", "beacon", "pipe", "solar-panel", "roboport", "lab"] {
        assert_eq!(stands(name), Dir::N, "{name}");
    }
    for name in ["gate", "transport-belt", "inserter", "pipe-to-ground", "oil-refinery", "locomotive", "cargo-wagon", "constant-combinator", "rail-signal"] {
        assert_eq!(stands(name), Dir::E, "{name}");
    }
}

/// Machines the real game calls full are left alone by arms at a few crafts'
/// worth of product, long before a stack: here too they stay as they were unless
/// something takes from them.
#[test]
fn full_machines_stay_full() {
    let Some(path) = real() else { return };
    let b = Bundle::open(path).unwrap();
    let mut i = load::build(&b).unwrap();
    let mut full = Vec::new();
    b.read(OnBadLine::Stop, &mut |_: &At<'_>, r: &Record<'_>| {
        if let Record::Entity(e) = r {
            let status = e.body.as_ref().and_then(|b| b.status.as_deref());
            if let (Some(unit), Some("full_output")) = (e.id, status) {
                full.push(unit);
            }
        }
        Ok(())
    })
    .unwrap();
    let made = |i: &load::Imported, unit| {
        let id = i.entity(unit)?;
        let v = i.world.crafter_view(id)?;
        let held: u32 = i.world.slots(id, tp_sim::action::role::OUTPUT).map_or(0, |s| s.iter().map(|s| s.count).sum());
        Some((v.cycles, held))
    };
    let before: Vec<_> = full.iter().filter_map(|u| Some((*u, made(&i, *u)?))).collect();
    let mut crafted = 0;
    for t in 1..=600 {
        i.world.tick();
        if [60, 600].contains(&t) {
            crafted = 0;
            let mut grown = 0;
            for (u, (cycles, held)) in &before {
                let now = made(&i, *u).unwrap();
                crafted += (now.0 != *cycles) as usize;
                grown += (now.1 > *held) as usize;
                if t == 600 && now.1 > *held + 20 {
                    println!("{u}: {held} -> {}", now.1);
                }
            }
            println!("{t} ticks: of {} full machines {crafted} crafted, {grown} hold more", before.len());
        }
    }
    // 165 of 3073 when written; none of the 23 on record did.
    assert!(before.len() > 1000 && crafted * 10 < before.len(), "{crafted} of {}", before.len());
}
