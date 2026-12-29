//! The railways of a real exported world, if there is one on this machine:
//! `TP_BUNDLE`, else `local/export/huel-v2` in this checkout or the one that
//! holds this worktree. Skipped otherwise. Nothing from it is kept here.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use tp_base::*;
use tp_rail::SignalState;
use tp_sim::entity::EntityInfo;
use tp_sim::proto::*;
use tp_sim::rail_build::{CarSetup, Guard, StopSetup, TrainSetup};
use tp_sim::rail_geom::{grid, on_grid, shape, track, RailEnd};
use tp_sim::rail_sched::{TrainRecord, TrainSchedule, WaitCond, WaitFor};
use tp_sim::rail_testing::rail_protos;
use tp_sim::*;

// --- just enough JSON -----------------------------------------------------------

#[derive(Debug, Clone, PartialEq)]
enum J {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    List(Vec<J>),
    Map(Vec<(String, J)>),
}
static NONE: J = J::Null;
impl J {
    fn parse(s: &str) -> J {
        let mut p = P(s.as_bytes(), 0);
        p.value()
    }
    fn get(&self, k: &str) -> &J {
        match self {
            J::Map(m) => m.iter().find(|e| e.0 == k).map_or(&NONE, |e| &e.1),
            _ => &NONE,
        }
    }
    fn at(&self, i: usize) -> &J {
        self.list().get(i).unwrap_or(&NONE)
    }
    fn list(&self) -> &[J] {
        if let J::List(v) = self { v } else { &[] }
    }
    fn num(&self) -> f64 {
        if let J::Num(n) = self { *n } else { 0.0 }
    }
    fn int(&self) -> i64 {
        self.num() as i64
    }
    fn str(&self) -> &str {
        if let J::Str(s) = self { s } else { "" }
    }
    fn is(&self) -> bool {
        *self != J::Null
    }
}
struct P<'a>(&'a [u8], usize);
impl P<'_> {
    fn next(&mut self) -> u8 {
        while self.0[self.1].is_ascii_whitespace() {
            self.1 += 1;
        }
        self.0[self.1]
    }
    fn value(&mut self) -> J {
        match self.next() {
            b'{' => {
                self.1 += 1;
                let mut m = vec![];
                while self.next() != b'}' {
                    let k = self.string();
                    assert_eq!(self.next(), b':');
                    self.1 += 1;
                    m.push((k, self.value()));
                    if self.next() == b',' {
                        self.1 += 1;
                    }
                }
                self.1 += 1;
                J::Map(m)
            }
            b'[' => {
                self.1 += 1;
                let mut v = vec![];
                while self.next() != b']' {
                    v.push(self.value());
                    if self.next() == b',' {
                        self.1 += 1;
                    }
                }
                self.1 += 1;
                J::List(v)
            }
            b'"' => J::Str(self.string()),
            _ => {
                let from = self.1;
                while self.1 < self.0.len() && !b",]} \n".contains(&self.0[self.1]) {
                    self.1 += 1;
                }
                match std::str::from_utf8(&self.0[from..self.1]).unwrap() {
                    "true" => J::Bool(true),
                    "false" => J::Bool(false),
                    "null" => J::Null,
                    n => J::Num(n.parse().unwrap()),
                }
            }
        }
    }
    /// Escapes are kept as they are: names only have to be told apart.
    fn string(&mut self) -> String {
        assert_eq!(self.next(), b'"');
        self.1 += 1;
        let from = self.1;
        while self.0[self.1] != b'"' {
            self.1 += 1 + (self.0[self.1] == b'\\') as usize;
        }
        self.1 += 1;
        String::from_utf8(self.0[from..self.1 - 1].to_vec()).unwrap()
    }
}

fn bundle() -> Option<PathBuf> {
    let given = std::env::var_os("TP_BUNDLE").map(PathBuf::from);
    let here = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let mut near = here.ancestors().map(|a| a.join("local/export/huel-v2"));
    let found = given.or_else(|| near.find(|p| p.join("trains.jsonl").exists()));
    if found.is_none() {
        eprintln!("no exported world here: skipped");
    }
    found
}

/// Lines that have one of these words, parsed.
fn rows(path: PathBuf, words: &[&str]) -> Vec<J> {
    let text = std::fs::read_to_string(&path).unwrap_or_default();
    text.lines().filter(|l| words.is_empty() || words.iter().any(|w| l.contains(w))).map(J::parse).collect()
}

struct Surf {
    index: i64,
    rails: Vec<J>,
    signals: Vec<J>,
    stops: Vec<J>,
    stock: Vec<J>,
    crossings: Vec<J>,
}

fn surfaces(b: &std::path::Path) -> Vec<Surf> {
    let mut dirs: Vec<_> = std::fs::read_dir(b.join("surfaces")).unwrap().map(|d| d.unwrap().path()).collect();
    dirs.sort();
    dirs.into_iter()
        .map(|d| {
            let index = d.file_name().unwrap().to_str().unwrap().split('-').next().unwrap().parse().unwrap();
            let words = ["\"rail_ends\"", "\"signal_state\"", "\"type\":\"train-stop\"", "\"type\":\"rail-", "\"train\":"];
            let mut s = Surf { index, rails: vec![], signals: vec![], stops: vec![], stock: vec![], crossings: rows(d.join("rail_crossings.jsonl"), &[]) };
            for e in rows(d.join("entities.jsonl"), &words) {
                match e.get("type").str() {
                    _ if e.get("rail_ends").is() => s.rails.push(e),
                    "rail-signal" | "rail-chain-signal" => s.signals.push(e),
                    "train-stop" => s.stops.push(e),
                    "locomotive" | "cargo-wagon" | "fluid-wagon" | "artillery-wagon" => s.stock.push(e),
                    _ => {}
                }
            }
            s
        })
        .collect()
}

fn kind_of(e: &J) -> (u8, bool) {
    let n = e.get("type").str();
    let (n, up) = n.strip_prefix("elevated-").map_or((n, false), |n| (n, true));
    let kind = match n {
        "straight-rail" => track::STRAIGHT,
        "half-diagonal-rail" => track::HALF_DIAGONAL,
        "curved-rail-a" => track::CURVE_A,
        "curved-rail-b" => track::CURVE_B,
        "rail-ramp" => track::RAMP,
        _ => track::OTHER,
    };
    (kind, up)
}
fn pos(e: &J) -> Pos {
    Pos::new(e.get("x").int() as i32, e.get("y").int() as i32)
}
fn dir(e: &J) -> Dir {
    Dir(e.get("dir").int() as u8)
}
fn ends(e: &J) -> [RailEnd; 2] {
    [0, 1].map(|i| {
        let r = e.get("rail_ends").at(i);
        let n = |k: usize| r.at(k).int() as i32;
        RailEnd { pos: Pos::new(n(0), n(1)), dir: Dir(n(2) as u8), layer: n(3) as u8 }
    })
}
fn end_no(e: &J) -> u8 {
    (e.str() == "back") as u8
}

#[test]
fn the_table_has_the_shape_of_every_exported_piece() {
    let Some(b) = bundle() else { return };
    let mut seen: BTreeMap<(u8, bool, u8), u32> = BTreeMap::new();
    for e in surfaces(&b).iter().flat_map(|s| &s.rails) {
        let ((kind, up), c, d) = (kind_of(e), pos(e), dir(e));
        let (rel, len) = shape(kind, up, d).unwrap_or_else(|| panic!("no shape for {kind} {up} {d:?}"));
        let abs = rel.map(|r| RailEnd { pos: Pos::new(r.pos.x + c.x, r.pos.y + c.y), ..r });
        assert_eq!((abs, len as i64), (ends(e), e.get("length").int()), "{kind} {up} {d:?}");
        assert!(on_grid(c, grid(kind, d).unwrap()), "{kind} {up} {d:?} at {c:?}");
        *seen.entry((kind, up, d.0)).or_default() += 1;
    }
    println!("{} shapes seen on {} pieces", seen.len(), seen.values().sum::<u32>());
}

/// The invented prototypes with the wheelbase and room of the exported stock.
fn protos() -> Prototypes {
    let mut p = rail_protos();
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    rows.push(("any-track".into(), {
        let mut e = rows.iter().find(|r| r.0 == "tieway").unwrap().1.clone();
        e.data = EntityData::Track { kind: track::OTHER, elevated: false };
        e
    }));
    p.entities = Table::new(rows).unwrap();
    p.index();
    p
}

#[test]
fn the_exported_railways_come_to_life() {
    let Some(bundle) = bundle() else { return };
    let protos = Arc::new(protos());
    let trains = rows(bundle.join("trains.jsonl"), &[]);
    let mut placed = 0;
    for s in surfaces(&bundle) {
        let mut b = tp_sim::testing::builder(protos.clone(), 1);
        let on = b.surface("", Pos::new(0, 0), Day::default());
        let info = |n: &str, e: &J| {
            let dir = if e.get("rail_ends").is() || n == "halt" || n.starts_with("lamp") { dir(e) } else { Dir::N };
            EntityInfo { pos: pos(e), proto: protos.entity(n).unwrap(), surface: on, dir, quality: QualityId(0), force: tp_sim::testing::PLAYER }
        };
        let mut ids: BTreeMap<i64, EntityId> = BTreeMap::new();
        for e in &s.rails {
            let shape = (ends(e), e.get("length").int() as u32);
            ids.insert(e.get("id").int(), b.track(info("any-track", e), Some(shape)).expect("track"));
        }
        // Looking for crossings finds those the export lists.
        for c in &s.crossings {
            b.crossing(ids[&c.get("a").int()], ids[&c.get("b").int()]);
        }
        assert_eq!(b.find_crossings() as usize, s.crossings.len(), "crossings");
        let mut guards = 0;
        for e in &s.signals {
            let name = if e.get("type").str() == "rail-signal" { "lamp" } else { "lamp-linked" };
            let g = e.get("signal_guards").at(0);
            let guard = g.is().then(|| Guard { rail: ids[&g.at(0).int()], end: end_no(g.at(1)), leaving: g.at(2).str().ends_with("out") });
            guards += guard.is_some() as usize;
            ids.insert(e.get("id").int(), b.signal(info(name, e), guard).expect("signal"));
        }
        for e in &s.stops {
            let on = e.get("stop_on");
            let at = on.is().then(|| (ids[&on.get("rail").int()], end_no(on.get("towards"))));
            let limit = if e.get("trains_limit").is() { e.get("trains_limit").num().min(u32::MAX as f64) as u32 } else { u32::MAX };
            let set = StopSetup { name: e.get("backer_name").str().into(), limit, priority: 50, enabled: true };
            ids.insert(e.get("id").int(), b.stop(info("halt", e), at, &set).expect("stop"));
        }
        let stock: BTreeMap<i64, &J> = s.stock.iter().map(|e| (e.get("id").int(), e)).collect();
        let mut made = vec![];
        for t in trains.iter().filter(|t| t.get("surface").int() == s.index) {
            let cars: Vec<_> = t.get("carriages").list().iter().map(|c| stock[&c.int()]).collect();
            let car = |e: &&J| {
                let name = match e.get("type").str() {
                    "locomotive" => "hauler",
                    "fluid-wagon" => "bowser",
                    _ => "tub",
                };
                CarSetup { info: info(name, e), forward: *e.get("is_headed_to_trains_front") == J::Bool(true) }
            };
            let rec = |r: &J| TrainRecord::stop(r.get("station").str(), vec![WaitFor::and(WaitCond::Time { ticks: 1 << 30 })]);
            let sched = t.get("schedule");
            let front = t.get("carriage_track").at(0).get("front");
            let waits = t.get("state").str() == "wait_station";
            let setup = TrainSetup {
                cars: cars.iter().map(car).collect(),
                joint: Some((ids[&front.at(0).int()], front.at(1).int() as u32)),
                rails: t.get("rails").list().iter().map(|r| ids[&r.int()]).collect(),
                schedule: TrainSchedule { records: sched.get("records").list().iter().map(rec).collect(), interrupts: vec![] },
                current: (sched.get("current").int() - 1).max(0) as u32,
                manual: *t.get("manual_mode") == J::Bool(true),
                speed: t.get("speed").num(),
                through: false,
                at_stop: waits.then(|| (ids[&t.get("station").int()], 0, 0)),
                bound_for: Some(t.get("path_end_stop")).filter(|e| e.is() && !waits).map(|e| ids[&e.int()]),
            };
            let got = b.train(&setup).unwrap_or_else(|e| panic!("train {}: {e:?}", t.get("id").int()));
            made.push((got, cars, waits));
        }
        assert_eq!(b.ignored, 0, "references that led nowhere");
        let mut w = b.finish();
        let mut worst = 0;
        for (got, cars, _) in &made {
            for (&id, e) in got.iter().zip(cars) {
                let (c, p) = (w.carriage(id).unwrap(), pos(e));
                worst = worst.max((c.pos.x - p.x).abs()).max((c.pos.y - p.y).abs());
            }
        }
        // Signals show what the export says, but for those a train had booked.
        w.tick();
        let (mut same, mut other) = (0, 0);
        for e in s.signals.iter().filter(|e| e.get("signal_guards").is() && e.get("type").str() == "rail-signal") {
            let now = w.signal_state(ids[&e.get("id").int()]).unwrap();
            match (e.get("signal_state").str(), now) {
                ("closed", SignalState::Closed) => same += 1,
                ("open" | "reserved", SignalState::Open | SignalState::Reserved) => same += 1,
                _ => other += 1,
            }
        }
        let st = w.rail_stats(on);
        if st.pieces > 0 {
            println!(
                "surface {}: {} pieces, {} sections, {} blocks, {} signals ({} inert), {} stops, {} trains; carriages at most {worst}/256 tile off; {same} signals as exported, {other} not",
                s.index, st.pieces, st.sections, st.blocks, st.signals, s.signals.len() - guards, st.stops, st.trains
            );
        }
        assert_eq!((st.pieces, st.signals, st.stops, st.trains), (s.rails.len(), guards, s.stops.len(), made.len()));
        assert!(worst <= 16, "a carriage is {worst} off");
        assert_eq!(other, 0);
        placed += made.len();
        // Those that waited at a stop still do, and nobody runs into anybody.
        let mut events = vec![];
        (0..600).for_each(|_| w.tick());
        w.drain_events(&mut events);
        assert!(!events.iter().any(|e| matches!(e, Event::TrainsMet { .. })));
        for (got, _, waits) in &made {
            if *waits {
                assert_eq!(w.train_view(got[0]).unwrap().state, tp_rail::TrainState::WaitStop);
            }
        }
    }
    assert_eq!(placed, trains.len());
}
