//! Which two things may stand where in regard to each other, against the real game: `exporter/record_together.sh` asks it for every
//! two kinds of track in every direction at every distance, for track beside everything else, and for all the rest at the places
//! where two footprints begin to touch. Here the same is put to our own rule. Skipped without the recording, which is never part of
//! the repository.

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use tp_base::*;
use tp_import::Bundle;
use tp_sim::testing::Driver;
use tp_sim::{ActionKind, Event};

fn find(what: &str) -> Option<PathBuf> {
    Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local").join(what)).find(|p| p.exists())
}

/// A recording, and the rules to ask ours by. Without the original's rules there is nothing to ask; where they are, a missing recording must
/// not pass for one that agrees.
fn recorded(file: &str) -> Option<(PathBuf, PathBuf)> {
    let Some(bundle) = find("export/huel-v3") else {
        eprintln!("skipped: no export");
        return None;
    };
    let rec = find(&format!("together/{file}"));
    Some((rec.unwrap_or_else(|| panic!("no recording local/together/{file}")), bundle))
}

/// One line of the recording: two kinds, their directions, and for each distance whether the second may stand there.
struct Pair<'a> {
    names: [&'a str; 2],
    dirs: [u8; 2],
    places: Vec<(bool, f64, f64)>,
}

fn pairs(text: &str) -> impl Iterator<Item = Pair<'_>> {
    text.lines().map(|l| {
        let (head, places) = l.split_once(" : ").unwrap_or((l.trim_end_matches(" :"), ""));
        let h: Vec<&str> = head.split(' ').collect();
        let places = places.split_whitespace().map(|p| {
            let (x, y) = p[1..].split_once(',').expect("two numbers");
            (p.starts_with('+'), x.parse().unwrap(), y.parse().unwrap())
        });
        Pair { names: [h[0], h[1]], dirs: [h[2], h[3]].map(|d| d.parse().unwrap()), places: places.collect() }
    })
}

/// Where each thing comes to stand when it is put down at 0, 0, by name and direction.
fn stands(text: &str) -> BTreeMap<(&str, u8), Pos> {
    text.lines().filter(|l| !l.is_empty()).map(|l| {
        let h: Vec<&str> = l.split(' ').collect();
        ((h[0], h[2].parse().unwrap()), Pos::new(units(h[3].parse().unwrap()), units(h[4].parse().unwrap())))
    }).collect()
}
fn units(tiles: f64) -> i32 {
    (tiles * FX as f64).round() as i32
}

/// Whether both may stand there, by putting them there.
fn ours(d: &mut Driver, a: (EntityProtoId, Pos, Dir), b: (EntityProtoId, Pos, Dir)) -> [bool; 2] {
    d.events();
    for (proto, pos, dir) in [a, b] {
        d.act(ActionKind::Build { surface: SurfaceId(0), proto, pos, dir, quality: d.world.protos().plain(), force: tp_sim::testing::PLAYER });
    }
    d.run(1);
    let built: Vec<_> = d.events().into_iter().filter_map(|e| if let Event::EntityBuilt { entity, pos, proto, .. } = e { Some((entity, pos, proto)) } else { None }).collect();
    let has = |x: (EntityProtoId, Pos, Dir)| built.iter().any(|e| (e.2, e.1) == (x.0, x.1));
    let out = [has(a), if (a.0, a.1) == (b.0, b.1) { built.len() == 2 } else { has(b) }];
    for e in built.iter().rev() {
        d.act(ActionKind::Mine { entity: e.0 });
    }
    d.run(1);
    out
}

/// What is not judged: what the original keeps from older versions, what never stands still or grows by itself, what stands only with
/// something else beside it, and what is part of elevated track.
const APART: [&str; 25] = [
    "legacy", "dummy", "elevated", "support", "robot", "car", "tank", "spidertron", "plant", "stem", "mine", "signal", "train-stop", "offshore", "asteroid",
    "thruster", "cargo", "bay", "simple", "linked", "infinity", "proxy", "bottomless", "electric-energy", "heat-interface",
];
fn judged(name: &str, dir: u8) -> bool {
    // Turrets face one of four ways.
    !APART.iter().any(|a| if a.len() > 4 { name.contains(a) } else { name.split('-').any(|w| w == *a) }) && (!name.contains("turret") || dir % 4 == 0)
}

/// `most`: of how many places in a million it may be told otherwise than in the original.
fn compare(file: &str, most: usize) {
    let Some((rec, bundle)) = recorded(file) else { return };
    let stands_text = std::fs::read_to_string(rec.with_file_name("stands.txt")).unwrap();
    let stands = stands(&stands_text);
    let protos = Bundle::open(bundle).unwrap().names.protos.clone();
    let mut d = Driver::new((*protos).clone());
    let text = std::fs::read_to_string(&rec).unwrap();
    let (mut asked, mut wrong) = (0, vec![]);
    for p in pairs(&text) {
        let id = p.names.map(|n| d.world.protos().entity(n));
        let [Some(a), Some(b)] = id else { continue };
        if ![0, 1].iter().all(|&i| judged(p.names[i], p.dirs[i])) {
            continue;
        }
        let from = stands[&(p.names[0], p.dirs[0])];
        for &(real, dx, dy) in &p.places {
            let to = Pos::new(from.x + units(dx), from.y + units(dy));
            let [first, second] = ours(&mut d, (a, from, Dir(p.dirs[0])), (b, to, Dir(p.dirs[1])));
            asked += 1;
            if !first || second != real {
                wrong.push(format!("{} {} beside {} {} at {dx},{dy}: there {real}, here {first} {second}", p.names[1], p.dirs[1], p.names[0], p.dirs[0]));
            }
        }
    }
    eprintln!("{file}: {asked} asked, {} differ", wrong.len());
    if let Some(all) = std::env::var_os("TOGETHER_OUT") {
        std::fs::write(Path::new(&all).join(file), wrong.join("\n")).unwrap();
    }
    wrong.iter().take(12).for_each(|w| eprintln!("  {w}"));
    assert!(asked > 50_000 && wrong.len() * 1_000_000 <= most * asked, "{} of {asked} differ", wrong.len());
}

#[test]
fn track_and_track() {
    // The outer corner of a bend beside the foot of a ramp.
    compare("tracks.txt", 1000);
}
#[test]
fn track_and_everything_else() {
    compare("track-and-things.txt", 6000);
}
#[test]
fn everything_and_everything() {
    compare("things.txt", 5000);
}

/// Every thing right over every other, turned each way: whether it takes the other's place.
#[test]
fn one_over_another() {
    let Some((rec, bundle)) = recorded("over.txt") else { return };
    let text = std::fs::read_to_string(&rec).unwrap();
    let there: std::collections::BTreeSet<&str> = text.lines().collect();
    let groups = std::fs::read_to_string(rec.with_file_name("groups.txt")).unwrap();
    // With a group, and able to stand where it was asked.
    let names: Vec<&str> = groups.lines().map(|l| l.split(' ').collect::<Vec<_>>()).filter(|l| l[2] != "-" && (judged(l[0], 0) || l[0] == "storage-tank")).map(|l| l[0]).collect();
    let protos = Bundle::open(bundle).unwrap().names.protos.clone();
    let mut d = Driver::new((*protos).clone());
    let (mut asked, mut allowed, mut wrong) = (0, 0, vec![]);
    for old in &names {
        let Some(a) = protos.entity(old).filter(|_| !there.contains(format!("{old} cannot stand").as_str())) else { continue };
        if protos.entities[a.idx()].group == 0 {
            // Track: never over anything here, and not there either.
            wrong.extend(there.iter().filter(|l| l.starts_with(&format!("{old} "))).map(|l| format!("{l}: only there")));
            continue;
        }
        let size = |p: EntityProtoId, dir: u8| protos.entities[p.idx()].size(Dir(dir));
        let middle = |n: i32| if n % 2 == 0 { 0 } else { FX / 2 };
        let from = Pos::new(middle(size(a, 0).0), middle(size(a, 0).1));
        let build = |proto, pos, dir| ActionKind::Build { surface: SurfaceId(0), proto, pos, dir, quality: protos.plain(), force: tp_sim::testing::PLAYER };
        d.events();
        d.act(build(a, from, Dir(0)));
        d.run(1);
        let Some(e) = d.events().into_iter().find_map(|e| if let Event::EntityBuilt { entity, .. } = e { Some(entity) } else { None }) else {
            wrong.push(format!("{old} does not stand here"));
            continue;
        };
        for new in &names {
            let Some(b) = protos.entity(new) else { continue };
            for (dx, dy) in [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (0.5, 0.0)] {
                for dir in [0, 4, 8, 12] {
                    let real = there.contains(format!("{old} {new} {dx} {dy} {dir}").as_str());
                    let pos = Pos::new(from.x + units(dx), from.y + units(dy));
                    let info = tp_sim::entity::EntityInfo {
                        pos, proto: b, surface: SurfaceId(0), dir: protos.entities[b.idx()].stands(Dir(dir)), quality: protos.plain(), force: tp_sim::testing::PLAYER,
                    };
                    let (w, h) = size(b, dir);
                    let stands = (pos.x - middle(w)) % FX == 0 && (pos.y - middle(h)) % FX == 0;
                    if !stands {
                        // The original moves it onto the grid before it asks.
                        continue;
                    }
                    let here = !d.world.gives_way(&info).is_empty();
                    if real && old == new && !protos.entities[b.idx()].turns {
                        // Four turrets have no front here, so there is nothing to turn.
                        assert!(["gun-turret", "laser-turret", "rocket-turret", "tesla-turret"].contains(new), "{new} has a front");
                        continue;
                    }
                    (asked, allowed) = (asked + 1, allowed + real as usize);
                    if here != real {
                        wrong.push(format!("{new} {dir} over {old} at {dx},{dy}: there {real}, here {here}"));
                    }
                }
            }
        }
        d.act(ActionKind::Mine { entity: e });
        d.run(1);
    }
    eprintln!("over.txt: {asked} asked, {allowed} allowed there, {} differ", wrong.len());
    if let Some(all) = std::env::var_os("TOGETHER_OUT") {
        std::fs::write(Path::new(&all).join("over.txt"), wrong.join("\n")).unwrap();
    }
    wrong.iter().take(30).for_each(|w| eprintln!("  {w}"));
    assert!(allowed > 500 && wrong.is_empty(), "{} of {asked} differ", wrong.len());
}
