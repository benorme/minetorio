//! The player's own platforms, when their bundle is there: set `TP_BUNDLE` to
//! its folder, or keep it under `local/export/` of this checkout or of one this
//! worktree sits in. Loads map, asteroid kinds, platforms, schedules, requests
//! and fields, checks that nothing is lost, and prints what has no place here.

mod common;
use common::{step, Wheel};
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use tp_base::*;
use tp_space::*;

// ---- just enough JSON ----

#[derive(Debug, Clone, PartialEq)]
enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    List(Vec<Json>),
    Map(BTreeMap<String, Json>),
}
static NULL: Json = Json::Null;

impl std::ops::Index<&str> for Json {
    type Output = Json;
    fn index(&self, k: &str) -> &Json {
        match self {
            Json::Map(m) => m.get(k).unwrap_or(&NULL),
            _ => &NULL,
        }
    }
}
impl Json {
    fn parse(text: &str) -> Json {
        let mut at = 0;
        let v = Json::value(text.as_bytes(), &mut at);
        assert!(text[at..].trim().is_empty());
        v
    }
    fn space(b: &[u8], at: &mut usize) -> u8 {
        while b[*at].is_ascii_whitespace() || b[*at] == b',' || b[*at] == b':' {
            *at += 1;
        }
        b[*at]
    }
    fn value(b: &[u8], at: &mut usize) -> Json {
        match Json::space(b, at) {
            b'{' => {
                *at += 1;
                let mut m = BTreeMap::new();
                while Json::space(b, at) != b'}' {
                    let Json::Str(k) = Json::value(b, at) else { panic!("key") };
                    m.insert(k, Json::value(b, at));
                }
                *at += 1;
                Json::Map(m)
            }
            b'[' => {
                *at += 1;
                let mut l = vec![];
                while Json::space(b, at) != b']' {
                    l.push(Json::value(b, at));
                }
                *at += 1;
                Json::List(l)
            }
            b'"' => {
                *at += 1;
                let mut s = vec![];
                while b[*at] != b'"' {
                    if b[*at] == b'\\' {
                        *at += 1;
                        if b[*at] == b'u' {
                            let hex = std::str::from_utf8(&b[*at + 1..*at + 5]).unwrap();
                            let c = char::from_u32(u32::from_str_radix(hex, 16).unwrap()).unwrap_or('?');
                            s.extend(c.to_string().bytes());
                            *at += 5;
                            continue;
                        }
                        s.push(match b[*at] {
                            b'n' => b'\n',
                            b't' => b'\t',
                            c => c,
                        });
                    } else {
                        s.push(b[*at]);
                    }
                    *at += 1;
                }
                *at += 1;
                Json::Str(String::from_utf8(s).unwrap())
            }
            _ => {
                let start = *at;
                while *at < b.len() && !matches!(b[*at], b',' | b'}' | b']' | b':') && !b[*at].is_ascii_whitespace() {
                    *at += 1;
                }
                match std::str::from_utf8(&b[start..*at]).unwrap() {
                    "null" => Json::Null,
                    "true" => Json::Bool(true),
                    "false" => Json::Bool(false),
                    n => Json::Num(n.parse().unwrap()),
                }
            }
        }
    }
    fn num(&self) -> Option<f64> {
        if let Json::Num(n) = self { Some(*n) } else { None }
    }
    fn n(&self) -> i64 {
        f2i(self.num().unwrap_or(0.0))
    }
    fn s(&self) -> Option<&str> {
        if let Json::Str(s) = self { Some(s) } else { None }
    }
    fn is(&self) -> bool {
        *self == Json::Bool(true)
    }
    /// An empty table is exported as a map.
    fn list(&self) -> &[Json] {
        if let Json::List(l) = self { l } else { &[] }
    }
    fn map(&self) -> impl Iterator<Item = (&String, &Json)> {
        let m = if let Json::Map(m) = self { Some(m) } else { None };
        m.into_iter().flatten()
    }
}

fn real() -> Option<PathBuf> {
    let is_bundle = |p: &PathBuf| p.join("platforms.jsonl").is_file() && p.join("prototypes.json").is_file();
    let found = match std::env::var_os("TP_BUNDLE") {
        Some(p) => Some(PathBuf::from(p)).filter(is_bundle),
        None => Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .filter_map(|a| std::fs::read_dir(a.join("local/export")).ok())
            .flat_map(|dir| dir.flatten().map(|e| e.path()))
            .find(is_bundle),
    };
    if found.is_none() {
        eprintln!("skipped: no bundle");
    }
    found
}

/// Dense ids in order of first use.
#[derive(Default)]
struct Names(BTreeMap<String, u16>);
impl Names {
    fn id(&mut self, n: &str) -> u16 {
        let next = self.0.len() as u16;
        *self.0.entry(n.to_string()).or_insert(next)
    }
}

const Q24: f64 = 16_777_216.0;
const Q32: f64 = 4_294_967_296.0;
/// A number from the bundle in fixed point, to the nearest step.
fn fx(j: &Json, one: f64) -> i64 {
    let v = j.num().unwrap_or(0.0) * one;
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 })
}

struct Load {
    s: Space,
    items: Names,
    places: BTreeMap<String, LocationId>,
    kinds: BTreeMap<String, KindId>,
    lost: BTreeSet<String>,
}

fn point(j: &Json) -> SpawnPoint {
    SpawnPoint {
        at: fx(&j["distance"], Q32) as u64,
        rate: fx(&j["probability"], Q32) as u64,
        speed: fx(&j["speed"], Q24) as u32,
        arc: j["angle_when_stopped"].num().map_or(65_536, |_| fx(&j["angle_when_stopped"], 65_536.0) as u32),
    }
}

impl Load {
    fn new(proto: &Json, now: Tick) -> Load {
        let mut l = Load { s: Space::new(now), items: Names::default(), places: Default::default(), kinds: Default::default(), lost: Default::default() };
        // Chunks first, then by health, so that pieces are known.
        let mut kinds: Vec<(i64, &String, &Json)> = proto["asteroid-chunk"].map().map(|(n, k)| (0, n, k)).collect();
        kinds.extend(proto["asteroid"].map().map(|(n, k)| (k["max_health"].n(), n, k)));
        kinds.sort_by_key(|k| (k.0, k.1.clone()));
        for (health, name, k) in kinds {
            let mut pieces = vec![];
            for e in k["dying_trigger_effect"].list() {
                let Some(&kind) = e["entity_name"].s().or(e["asteroid_name"].s()).and_then(|n| l.kinds.get(n)) else { continue };
                let spread = fx(&e["offset_deviation"].list()[1].list()[0], 256.0) as u32;
                for o in e["offsets"].list() {
                    pieces.push(Piece { kind, offset: Pos::new(fx(&o.list()[0], 256.0) as i32, fx(&o.list()[1], 256.0) as i32), spread });
                }
            }
            let half = k["collision_box"].list().get(1).map_or(0, |c| fx(&c.list()[0], 256.0)) as u32;
            let id = l.s.add_kind(Kind { health: health as u32, half, pieces }).unwrap();
            l.kinds.insert(name.clone(), id);
        }
        let props: Vec<(&String, f64)> = proto["surface-property"].map().map(|(n, p)| (n, p["default_value"].num().unwrap())).collect();
        for (name, p) in proto["planet"].map().chain(proto["space-location"].map()) {
            let trickle = p["asteroid_spawn_definitions"].list().iter().map(|d| Spawn { kind: l.kinds[d["asteroid"].s().unwrap()], points: vec![SpawnPoint { at: 0, ..point(d) }] });
            let mut properties: Vec<i64> = props
                .iter()
                .map(|(n, d)| match &p["surface_properties"][n.as_str()] {
                    Json::Null => f2i(d * 1000.0),
                    v => fx(v, 1000.0),
                })
                .collect();
            properties.push(fx(&p["solar_power_in_space"], 1000.0));
            let spec = LocationSpec { pull: fx(&p["gravity_pull"], Q32 / 60.0), properties, trickle: trickle.collect(), fly: p["fly_condition"].is() };
            let id = l.s.add_location(spec).unwrap();
            l.places.insert(name.clone(), id);
        }
        for (_, c) in proto["space-connection"].map() {
            let spawns = c["asteroid_spawn_definitions"].list().iter().map(|d| Spawn {
                kind: l.kinds[d["asteroid"].s().unwrap()],
                points: d["spawn_points"].list().iter().map(point).collect(),
            });
            let end = |k: &str| l.places[c[k].s().unwrap()];
            let r = RouteSpec { from: end("from"), to: end("to"), length: c["length"].n() as u32, spawns: spawns.collect() };
            l.s.add_route(r).unwrap();
        }
        l
    }

    fn key(&mut self, j: &Json) -> Key {
        assert!(matches!(j["quality"].s(), None | Some("normal")), "only one quality in this test");
        Key::new(ItemId(self.items.id(j["name"].s().unwrap())), QualityId(0))
    }

    /// `None` for what a platform cannot wait for.
    fn cond(&mut self, w: &Json) -> Option<Cond> {
        let ticks = w["ticks"].n() as u32;
        let cmp = match w["condition"]["comparator"].s() {
            Some("<") | None => Cmp::Lt,
            Some("≤" | "<=") => Cmp::Le,
            Some("=") => Cmp::Eq,
            Some("≥" | ">=") => Cmp::Ge,
            Some(">") => Cmp::Gt,
            Some(_) => Cmp::Ne,
        };
        let count = w["condition"]["constant"].n() as i32;
        if w["condition"]["second_signal"] != Json::Null {
            return None;
        }
        let place = |l: &Load, k: &str| w[k].s().map_or(LocationId::NONE, |n| l.places[n]);
        Some(match w["type"].s().unwrap() {
            "time" => Cond::Time(ticks),
            "inactivity" => Cond::Inactivity(ticks),
            "damage_taken" => Cond::Damage(w["damage"].n() as u32),
            "item_count" => Cond::Items { key: self.key(&w["condition"]["first_signal"]), cmp, count },
            "all_requests_satisfied" => Cond::AllRequests,
            "any_request_not_satisfied" => Cond::AnyRequestShort,
            "any_request_zero" => Cond::AnyRequestZero,
            "any_planet_import_zero" => Cond::AnyImportZero(place(self, "planet")),
            "request_satisfied" => Cond::Request(self.key(&w["condition"])),
            "request_not_satisfied" => Cond::NoRequest(self.key(&w["condition"])),
            "passenger_present" => Cond::Passenger,
            "passenger_not_present" => Cond::NoPassenger,
            "robots_inactive" => Cond::RobotsIdle,
            "full" => Cond::Full,
            "empty" => Cond::Empty,
            "not_empty" => Cond::NotEmpty,
            "circuit" => Cond::Circuit(0),
            "destination_full_or_no_path" => Cond::NoPath,
            "at_station" => Cond::At(place(self, "station")),
            "not_at_station" => Cond::NotAt(place(self, "station")),
            _ => return None,
        })
    }

    fn platform(&mut self, d: &Json) -> PlatformId {
        const KNOWN: &str = "index name force surface hub state paused speed weight location connection distance last_location schedule completed_trips asteroid_chunks";
        for (k, v) in d.map() {
            let empty = v.list().is_empty() && v.map().next().is_none() && v.num().unwrap_or(0.0) == 0.0;
            if !KNOWN.split(' ').any(|n| n == k) && !empty {
                self.lost.insert(k.clone());
            }
        }
        let place = match d["location"].s() {
            Some(l) => Place::At(self.places[l]),
            None => panic!("none is under way in this bundle"),
        };
        let stage = match d["state"].s().unwrap() {
            "waiting_for_starter_pack" => Stage::Wanted,
            "starter_pack_requested" => Stage::Requested,
            "starter_pack_on_the_way" => Stage::OnTheWay,
            _ => Stage::Built,
        };
        let spec = PlatformSpec {
            force: ForceId(0),
            surface: SurfaceId(d["surface"].n() as u16),
            tag: d["index"].n() as u32,
            stage,
            place,
            mass: d["weight"].n() as u64,
            paused: d["paused"].is(),
        };
        let id = self.s.add_platform(spec).unwrap();
        let sched = &d["schedule"];
        for (k, v) in sched.map() {
            let known = ["current", "records", "ticks_in_station", "tick_of_last_activity", "interrupts"];
            if !known.contains(&k.as_str()) && v.n() != 0 {
                self.lost.insert(format!("schedule.{k}"));
            }
        }
        assert!(sched["interrupts"].list().is_empty() && sched["group"] == Json::Null);
        let mut records = vec![];
        for r in sched["records"].list() {
            let mut wait = vec![];
            for w in r["wait_conditions"].list() {
                match self.cond(w) {
                    Some(cond) => wait.push(Wait { or: w["compare_type"].s() == Some("or"), cond }),
                    None => _ = self.lost.insert(format!("condition {}", w["type"].s().unwrap())),
                }
            }
            records.push(Record {
                to: self.places[r["station"].s().unwrap()],
                wait,
                temporary: r["temporary"].is(),
                by_interrupt: r["created_by_interrupt"].is(),
                unload: r["allows_unloading"].is(),
            });
        }
        let current = if records.is_empty() { 0 } else { sched["current"].n() as u32 - 1 };
        self.s.set_schedule(id, Schedule { records, interrupts: vec![] }, current).unwrap();
        let history = History {
            last: self.places[d["last_location"].s().unwrap()],
            trips: d["completed_trips"].n() as u32,
            waited: sched["ticks_in_station"].n() as u64,
            quiet: self.s.now() - sched["tick_of_last_activity"].n() as u64,
            damage: 0,
            leaving: d["state"].s() == Some("waiting_for_departure"),
        };
        self.s.set_history(id, history).unwrap();
        for a in d["asteroid_chunks"].list() {
            let v = |i: usize| fx(&a["movement"].list()[i], Q24) as i32;
            let pos = Pos::new(a["position"]["x"].n() as i32, a["position"]["y"].n() as i32);
            self.s.add_asteroid(id, self.kinds[a["name"].s().unwrap()], pos, (v(0), v(1)), 0).unwrap();
        }
        id
    }

    /// Hub, tiles, collectors and larger asteroids. Returns what the hub holds.
    fn surface(&mut self, id: PlatformId, dir: &Path) -> BTreeMap<Key, u32> {
        let read = |f: &str| std::fs::read_to_string(dir.join(f)).unwrap();
        for t in read("tiles.jsonl").lines().map(Json::parse) {
            let solid: Vec<bool> = t["palette"].list().iter().map(|n| n.s() != Some("empty-space")).collect();
            assert!(!t["tiles"].list().is_empty());
            for (i, n) in t["tiles"].list().iter().enumerate() {
                if solid.get(n.n() as usize).copied().unwrap_or(false) {
                    let (x, y) = (t["cx"].n() as i32 * 32 + i as i32 % 32, t["cy"].n() as i32 * 32 + i as i32 / 32);
                    self.s.set_tile(id, x, y, true).unwrap();
                }
            }
        }
        let mut held = BTreeMap::new();
        for e in read("entities.jsonl").lines().map(Json::parse) {
            let pos = Pos::new(e["x"].n() as i32, e["y"].n() as i32);
            match e["type"].s().unwrap() {
                "space-platform-hub" => {
                    for i in e["inventories"].list().iter().filter(|i| i["name"].s() == Some("hub_main")) {
                        for s in i["slots"].list() {
                            let k = Key::new(ItemId(self.items.id(s.list()[1].s().unwrap())), QualityId(0));
                            *held.entry(k).or_insert(0) += s.list()[3].n() as u32;
                        }
                    }
                    held.iter().for_each(|(&k, &n)| self.s.set_hub_stock(id, k, n).unwrap());
                    let mut wants = vec![];
                    let sections = e["logistic_points"].list().iter().filter(|p| p["mode"].s() == Some("requester")).flat_map(|p| p["sections"].list());
                    for s in sections.filter(|s| s["active"].is()) {
                        for f in s["filters"].list().iter().filter(|f| f["min"].n() > 0) {
                            let from = f["import_from"].s().map_or(LocationId::NONE, |n| self.places[n]);
                            let count = f2i(f["min"].num().unwrap() * s["multiplier"].num().unwrap_or(1.0)) as u32;
                            let min = f["minimum_delivery_count"].n() as u32;
                            wants.push(Request { min, ..Request::from_planet(self.key(&f["value"]), count, from) });
                        }
                    }
                    self.s.set_requests(id, &wants).unwrap();
                    assert_eq!(self.s.requests(id), wants);
                }
                "asteroid-collector" => {
                    let c = CollectorSpec { centre: pos, reach: 7 * 256, arms: 2, arm_speed: 1 << 21, accept: u64::MAX };
                    self.s.add_collector(id, c).unwrap();
                }
                "asteroid" => {
                    let k = self.kinds[e["name"].s().unwrap()];
                    let health = e["health"].num().map_or(self.s.kinds()[k.idx()].health, |_| e["health"].n() as u32);
                    self.s.add_asteroid(id, k, pos, (0, 0), health.max(1)).unwrap();
                    if e["movement"] == Json::Null && e["velocity"] == Json::Null {
                        self.lost.insert("movement of larger asteroids (not in the bundle)".into());
                    }
                }
                _ => {}
            }
        }
        held
    }
}

struct Held(Vec<BTreeMap<Key, u32>>);
impl Query for Held {
    fn thrust(&self, _: PlatformId) -> u64 {
        0
    }
    fn check(&self, p: PlatformId, c: &Cond) -> bool {
        match *c {
            Cond::Items { key, cmp, count } => cmp.holds(self.0[p.idx()].get(&key).copied().unwrap_or(0) as i64, count as i64),
            Cond::NoPassenger => true,
            _ => false,
        }
    }
}

#[test]
fn platforms_load_without_loss() {
    let Some(path) = real() else { return };
    let read = |f: &str| std::fs::read_to_string(path.join(f)).unwrap();
    let manifest = Json::parse(&read("manifest.json"));
    let mut l = Load::new(&Json::parse(&read("prototypes.json")), manifest["tick"].n() as Tick);
    let lines: Vec<Json> = read("platforms.jsonl").lines().map(Json::parse).collect();
    assert_eq!(lines.len(), 7);
    let mut held = vec![];
    for d in &lines {
        let id = l.platform(d);
        // What went in comes out.
        let v = l.s.platform(id).unwrap();
        let place = |n: &Json| l.places[n.s().unwrap()];
        assert_eq!((v.place, v.last), (Place::At(place(&d["location"])), place(&d["last_location"])));
        assert_eq!((v.mass as i64, v.trips as i64, v.paused), (d["weight"].n(), d["completed_trips"].n(), d["paused"].is()));
        assert_eq!(l.s.now() - v.since, d["schedule"]["ticks_in_station"].n() as u64);
        assert_eq!(v.activity, d["schedule"]["tick_of_last_activity"].n() as u64);
        let (sched, records) = (l.s.schedule(id).unwrap(), d["schedule"]["records"].list());
        assert_eq!(sched.records.len(), records.len());
        for (r, j) in sched.records.iter().zip(records) {
            assert_eq!((r.to, r.wait.len(), r.unload), (place(&j["station"]), j["wait_conditions"].list().len(), j["allows_unloading"].is()));
        }
        assert!(records.is_empty() || v.current as i64 + 1 == d["schedule"]["current"].n());
        let chunks = d["asteroid_chunks"].list();
        assert_eq!(l.s.asteroids(id).count(), chunks.len());
        for (a, j) in l.s.asteroids(id).zip(chunks) {
            assert_eq!((a.pos.x as i64, a.pos.y as i64), (j["position"]["x"].n(), j["position"]["y"].n()));
            for (v, m) in [a.velocity.0, a.velocity.1].into_iter().zip(j["movement"].list()) {
                assert!((v as f64 / Q24 - m.num().unwrap()).abs() < 1.0 / Q24);
            }
        }
        let surface = manifest["surfaces"].list().iter().find(|s| s["index"] == d["surface"]).unwrap();
        held.push(l.surface(id, &path.join("surfaces").join(surface["folder"].s().unwrap())));
    }
    let q = Held(held);
    let (mut w, mut rng) = (Wheel::default(), Rng::new(1));
    l.s.out.effects.clear();
    step(&mut l.s, &mut w, &mut rng, &q);
    // Each goes on doing what it did. With no thrust, the one about to leave
    // says so.
    for (d, v) in lines.iter().zip(l.s.platforms().collect::<Vec<_>>()) {
        let state = match d["state"].s().unwrap() {
            "paused" => State::Paused,
            "waiting_at_station" => State::Waiting,
            "waiting_for_departure" => State::NoThrust,
            s => panic!("{s}"),
        };
        assert_eq!((v.state, v.current as i64 + 1), (state, d["schedule"]["current"].n()), "platform {}", v.tag);
    }
    let before = l.s.work();
    let mut tally = BTreeMap::new();
    for _ in 0..36_000 {
        for e in step(&mut l.s, &mut w, &mut rng, &q) {
            let name = format!("{e:?}");
            *tally.entry(name.split(' ').next().unwrap().to_string()).or_insert(0) += 1;
        }
    }
    let after = l.s.work();
    assert_eq!((after.platforms_moved, after.asteroids_moved), (0, 0));
    eprintln!("kinds {}, places {}, field looked at {} times in 36000 ticks, effects {tally:?}", l.kinds.len(), l.places.len(), after.field_events - before.field_events);
    eprintln!("no place here for: {:?}", l.lost);
    let mut buf = Writer::default();
    l.s.save(&mut buf);
    let back = Space::load(&mut Reader::new(&buf.buf)).unwrap();
    let hash = |s: &Space| {
        let mut h = Hasher64::default();
        s.state_hash(&mut h);
        h.finish()
    };
    assert_eq!(hash(&back), hash(&l.s));
}
