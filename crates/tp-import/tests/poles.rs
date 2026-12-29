//! Poles against small scenes recorded in the real game: which wires a new one
//! gets, what becomes of them when one goes, and who is supplied, tile by tile.
//! Skipped without the recordings, which are never part of the repository.

use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use tp_base::*;
use tp_sim::testing::{Driver, PLAYER};
use tp_sim::*;

fn local(name: &str) -> Option<PathBuf> {
    let at = Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local").join(name)).find(|p| p.is_file());
    if at.is_none() {
        eprintln!("skipped: no local/{name}");
    }
    at
}

/// The game's own prototypes, and the lines of a recording.
fn open(name: &str) -> Option<(proto::Prototypes, Vec<Value>)> {
    let lines = std::fs::read_to_string(local(&format!("bench/poles/{name}.jsonl"))?).unwrap();
let bundle = tp_import::bundle::Bundle::open(local("export/huel-v3/manifest.json")?.parent().unwrap()).unwrap();
    Some(((*bundle.names.protos).clone(), lines.lines().map(|l| serde_json::from_str(l).unwrap()).collect()))
}

/// An empty table of the game's is written `{}`.
fn list(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], |a| a)
}
fn int(v: &Value) -> i64 {
    v.as_f64().unwrap() as i64
}
fn units(v: &Value) -> i32 {
    (v.as_f64().unwrap() * FX as f64).round() as i32
}

struct Scene {
    d: Driver,
    /// By their number in the recording, from one.
    up: Vec<EntityId>,
}

impl Scene {
    fn new(protos: &proto::Prototypes) -> Scene {
        let mut d = Driver::powered(protos.clone());
        d.run(1);
        Scene { d, up: vec![] }
    }
    /// `None` if it may not stand there.
    fn put(&mut self, name: &str, quality: Option<&str>, x: i32, y: i32, dir: u8) -> Option<EntityId> {
        let p = self.d.world.protos();
        let (proto, quality) = (p.entity(name).unwrap(), p.quality(quality.unwrap_or("normal")).unwrap());
        self.d.act(ActionKind::Build { surface: SurfaceId(0), proto, pos: Pos::new(x, y), dir: Dir(dir), quality, force: PLAYER });
        self.d.run(1);
        self.d.events().iter().find_map(|e| if let Event::EntityBuilt { entity, .. } = e { Some(*entity) } else { None })
    }
    /// All wires, each end as its entity and connector in the game's numbers.
    fn wires(&self) -> BTreeSet<[(i64, i64); 2]> {
        let number = |e: EntityId| self.up.iter().position(|u| *u == e).expect("a known end") as i64 + 1;
        let world = &self.d.world;
        let up = self.up.iter().filter(|e| e.is_some());
        let lines = up.flat_map(|&e| world.wire_ends(e).chain(world.copper_ends(e)));
        lines.map(|w| wire([w.a, w.b].map(|(e, side)| (number(e), w.colour.map_or(5 + side as i64, |c| 1 + c as i64 + 2 * side as i64))))).collect()
    }
    /// Pull and lay wires by hand until they are these.
    fn rewire(&mut self, want: &BTreeSet<[(i64, i64); 2]>) {
        let have = self.wires();
        for (w, on) in have.difference(want).map(|w| (w, false)).chain(want.difference(&have).map(|w| (w, true))) {
            let [a, b] = w.map(|(e, _)| self.up[e as usize - 1]);
            let side = w.map(|(_, k)| if k >= 5 { k - 5 } else { (k - 1) / 2 } as u8);
            self.d.act(match w[0].1 {
                5 | 6 => ActionKind::WireCopper { a: (a, side[0]), b: (b, side[1]), on },
                k => ActionKind::WireSignal { a: (a, side[0]), b: (b, side[1]), green: k % 2 == 0, on },
            });
        }
        self.d.run(1);
        let have = self.wires();
        let kind = |e: i64| *self.d.world.entities().info(self.up[e as usize - 1]).unwrap();
        let missing: Vec<_> = want.difference(&have).map(|w| (w, w.map(|e| kind(e.0)))).collect();
        assert!(have == *want, "wires laid by hand: missing {missing:?}, too many {:?}", have.difference(want).collect::<Vec<_>>());
    }
}

/// The same whichever way round.
fn wire(mut ends: [(i64, i64); 2]) -> [(i64, i64); 2] {
    ends.sort();
    ends
}

#[test]
fn a_new_pole_gets_the_wires_it_gets_there() {
    for (name, least) in [("wires", 100.0), ("hands", 100.0)] {
        let Some((protos, rows)) = open(name) else { continue };
        let (mut same, mut of, mut notes) = (0, 0, vec![]);
        for r in rows.iter().filter(|r| r["steps"].is_array()) {
            let mut s = Scene::new(&protos);
            for (i, step) in list(&r["steps"]).iter().enumerate() {
                let had = list(&step["had"]).iter().enumerate();
                let want = had.flat_map(|(k, h)| list(h).iter().map(move |o| wire([(k as i64 + 1, 5), (int(o), 5)]))).collect();
                s.rewire(&want);
                let e = s.put(step["n"].as_str().unwrap(), step["q"].as_str(), units(&step["x"]), units(&step["y"]), 0).expect("room for a pole");
                s.up.push(e);
                let me = i as i64 + 1;
                let ours: Vec<i64> = s.wires().iter().filter(|w| w[1].0 == me).map(|w| w[0].0).collect();
                let theirs: Vec<i64> = list(&step["got"]).iter().map(int).collect();
                of += 1;
                same += (ours == theirs) as u32;
                if ours != theirs && notes.len() < 5 {
                    notes.push(format!("{} step {me}: ours {ours:?}, theirs {theirs:?}", r["scene"]));
                }
            }
        }
        let share = 100.0 * same as f64 / of as f64;
        println!("{name}: {same} of {of} new poles have the same wires, {share:.2} %");
        assert!(of > 500 && share >= least, "{name}: {share:.2} %, had {least}\n{notes:#?}");
    }
}

/// In `reach` there are combinators, switches and lamps too, and they go as well.
/// Four of its ties are between the two sides of one of them, and two sides of
/// one switch are never joined here.
#[test]
fn what_a_pole_that_goes_leaves_behind() {
    for (name, least) in [("gone", 100.0), ("reach", 99.5)] {
        let Some((protos, rows)) = open(name) else { continue };
        let (mut same, mut of, mut notes) = (0, 0, vec![]);
        for r in rows.iter().filter(|r| r["scene"].is_string()) {
            let mut s = Scene::new(&protos);
            for w in list(&r["what"]) {
                let e = s.put(w[0].as_str().unwrap(), None, units(&w[1]), units(&w[2]), w[3].as_f64().unwrap_or(0.0) as u8).expect("room");
                s.up.push(e);
            }
            for step in list(&r["steps"]) {
                let wires = |k: &str| -> BTreeSet<_> { list(&step[k]).iter().map(|w| wire([(int(&w[0]), int(&w[2])), (int(&w[1]), int(&w[3]))])).collect() };
                if wires("had").iter().any(|w| w[0].0 == w[1].0) {
                    break;
                }
                s.rewire(&wires("had"));
                let k = int(&step["gone"]) as usize - 1;
                s.d.act(ActionKind::Mine { entity: s.up[k] });
                s.d.run(1);
                s.up[k] = EntityId::NONE;
                let (ours, mut theirs) = (s.wires(), wires("after"));
                theirs.retain(|w| w[0].1 < 5 || w[0].0 != w[1].0);
                of += 1;
                same += (ours == theirs) as u32;
                if ours != theirs && notes.len() < 5 {
                    let (more, less): (Vec<_>, Vec<_>) = (ours.difference(&theirs).collect(), theirs.difference(&ours).collect());
                    notes.push(format!("{} {}, {} gone: only ours {more:?}, only theirs {less:?}", r["scene"], r["how"], k + 1));
                }
            }
        }
        let share = 100.0 * same as f64 / of as f64;
        println!("{name}: {same} of {of} leave the same wires, {share:.2} %");
        assert!(of > 500 && share >= least, "{name}: {same} of {of}\n{notes:#?}");
    }
}

/// Kinds that take no part in an electric network here yet, whatever stands
/// beside them.
const NOT_YET: [&str; 6] = ["agricultural-tower", "fusion-generator", "fusion-reactor", "lightning-collector", "lightning-rod", "railgun-turret"];

/// Tile by tile over the edge of each pole's area, on all sides and at a corner,
/// every machine in its four directions, built before the pole and after it.
#[test]
fn the_same_machines_have_power() {
    let Some((protos, rows)) = open("supply") else { return };
    let (mut same, mut of, mut refused, mut notes) = (0, 0, BTreeMap::<&str, u32>::new(), BTreeMap::<(&str, i64), (u32, String)>::new());
    let mut s = Scene::new(&protos);
    for r in rows.iter().filter(|r| r["m"].as_str().is_some_and(|m| !NOT_YET.contains(&m))) {
        let (pole, machine, level) = (r["p"].as_str().unwrap(), r["m"].as_str().unwrap(), r["q"].as_str());
        for at in list(&r["at"]) {
            let (dx, dy, x, y) = (units(&at[0]), units(&at[1]), units(&at[4]), units(&at[5]));
            for first in 0..2 {
                let theirs = int(&at[2 + first]);
                if theirs < 0 {
                    continue;
                }
                let mut made = vec![];
                for part in [first, 1 - first] {
                    made.push(if part == 0 { s.put(pole, level, x, y, 0) } else { s.put(machine, None, x + dx, y + dy, int(&r["d"]) as u8) });
                }
                if made.iter().any(Option::is_none) {
                    *refused.entry(machine).or_default() += 1; // it would stand on the pole
                } else {
                    let ours = !s.d.world.networks_of(made[1 - first].unwrap()).is_empty() as i64;
                    of += 1;
                    same += (ours == theirs) as u32;
                    if ours != theirs {
                        let example = format!("{pole} {}, facing {} at {}, {}, {} first", level.unwrap(), r["d"], at[0], at[1], ["pole", "machine"][first]);
                        notes.entry((machine, ours)).or_insert((0, example)).0 += 1;
                    }
                }
                made.into_iter().flatten().for_each(|e| s.d.act(ActionKind::Mine { entity: e }));
                s.d.run(1);
                s.d.events();
            }
        }
    }
    println!("{same} of {of} have power alike; not built here: {refused:?}");
    assert!(of > 10_000 && same == of, "{same} of {of}\n{notes:#?}");
}
