//! The bench's half of this repository (`bench/README.md`): builds each small
//! scene in an empty world by the actions a player's building uses, runs it, and
//! says what was made, used and moved, in the words the recording mod uses.

use crate::{open, Args, Outcome};
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::process::ExitCode;
use tp_base::*;
use tp_import::names::Names;
use tp_import::Bundle;
use tp_sim::action::{role, Action, ActionKind, Event, ANY_SLOT};
use tp_sim::build::WorldBuilder;
use tp_sim::proto::BP;
use tp_sim::robots::{RequestFilter, RequestRules, RequestSection, NO_MAX};
use tp_sim::rail_sched::{TrainRecord, TrainSchedule, WaitCond, WaitFor};
use tp_sim::stats::Count;
use tp_sim::surface::{Day, TileRect};
use tp_sim::{Class, World};

/// Ticks between building, setting up and filling, as in `bench/mod/control.lua`:
/// what is measured starts with machines that have power and stand still.
const SET: u64 = 30;
const GO: u64 = 60;
/// Arrivals written down per watched thing.
const ARRIVALS: usize = 60;
const HERE: SurfaceId = SurfaceId(0);

type Res<T> = Result<T, String>;

pub fn scenes(mut args: Args) -> Outcome {
    let only = args.option("--only")?;
    let store = args.option("--store")?;
    let file = if args.rest.len() == 2 { args.rest.remove(1) } else { return Err("expected a bundle and a file of scenes".into()) };
    let bundle = open(&args)?;
    let text = std::fs::read_to_string(&file).map_err(|e| format!("{file}: {e}"))?;
    let all: Vec<Value> = serde_json::from_str(&text).map_err(|e| format!("{file}: {e}"))?;
    for s in all.iter().filter(|s| only.as_deref().map_or(true, |o| s["name"].as_str() == Some(o))) {
        let name = s["name"].as_str().ok_or("a scene without a name")?;
        let play = |mut st: Stage| {
            let lines = st.play()?;
            match &store {
                Some(dir) => std::fs::write(std::path::Path::new(dir).join(format!("{name}.tps")), st.w.save()).map_err(|e| format!("{dir}: {e}"))?,
                None => {}
            }
            Ok(lines)
        };
        match Stage::new(&bundle, s).and_then(play) {
            Ok(lines) => lines.iter().for_each(|l| println!("{l}")),
            Err(e) => println!("{}", json!({"scene": name, "error": e})),
        }
    }
    Ok(ExitCode::SUCCESS)
}

fn list(v: &Value) -> impl Iterator<Item = &Value> {
    v.as_array().into_iter().flatten()
}
fn int(v: &Value) -> i64 {
    v.as_i64().unwrap_or(0)
}
fn pair(v: &Value) -> (i32, i32) {
    (int(&v[0]) as i32, int(&v[1]) as i32)
}

/// Robots in the air, tick by tick: how many, and what each takes and brings.
#[derive(Default)]
struct Flights {
    air: u64,
    trips: u32,
    items: u32,
    before: BTreeMap<u32, (String, u32)>,
    log: Vec<Value>,
}

struct Stage<'a> {
    names: &'a Names,
    scene: &'a Value,
    w: World,
    seq: u32,
    force: ForceId,
    /// What stands for each thing of the scene.
    ids: Vec<EntityId>,
    /// Things asked for in this tick.
    asked: Vec<usize>,
    /// Energy delivered since the scene started, micro-joules.
    energy: u128,
    drew: BTreeMap<String, f64>,
    /// Actions whose refusal is told and not fatal, and what was told.
    may_fail: BTreeMap<u32, String>,
    notes: Vec<String>,
    flights: Flights,
}

impl<'a> Stage<'a> {
    fn new(b: &'a Bundle, scene: &'a Value) -> Res<Stage<'a>> {
        let names = &b.names;
        let force = names.forces.find("player").map(|i| ForceId(i as u8)).ok_or("no force of the player")?;
        let mut wb = WorldBuilder::new(names.protos.clone(), 1);
        let protos = wb.protos().clone();
        wb.default_force(force);
        for i in 0..names.forces.len() as u8 {
            wb.force(ForceId(i)).name = names.forces.name(i as u16).into();
        }
        // Recipes in use are open; nothing else is researched but what the scene says.
        let f = wb.force(force);
        for r in list(&scene["recipes"]) {
            let r = names.recipe(r)?;
            if let Some(t) = protos.unlocked_by(r).next() {
                f.levels[t.idx()] = f.levels[t.idx()].max(1);
            }
        }
        let bonus = &scene["bonus"];
        let whole = |k: &str| int(&bonus[k]) as u32;
        let part = |v: &Value| f2i(v.as_f64().unwrap_or(0.0) * BP as f64 + 0.5) as i32;
        let to = &mut f.bonuses;
        (to.hand, to.bulk_hand, to.belt_stack) = (whole("hand"), whole("bulk_hand"), whole("belt_stack"));
        to.mining_productivity = part(&bonus["mining"]);
        (to.lab_speed, to.lab_productivity) = (part(&bonus["lab_speed"]), part(&bonus["lab_productivity"]));
        to.robot_speed = part(&bonus["robot_speed"]);
        to.robot_cargo = whole("robot_cargo");
        for (r, v) in bonus["recipes"].as_object().into_iter().flatten() {
            to.add_recipe(names.recipe(&json!(r))?, part(v));
        }
        wb.train_braking(bonus["braking"].as_f64().unwrap_or(0.0));
        Ok(Stage { names, scene, w: wb.finish(), seq: 0, force, ids: vec![], asked: vec![], energy: 0, drew: BTreeMap::new(), may_fail: BTreeMap::new(), notes: vec![], flights: Flights::default() })
    }

    fn act(&mut self, kind: ActionKind) -> u32 {
        self.seq += 1;
        let a = Action { tick: self.w.now(), player: PlayerId(0), seq: self.seq, kind };
        self.w.push_action(a).expect("a fresh number");
        self.seq
    }
    /// One tick. An action the core refuses spoils the scene.
    fn tick(&mut self) -> Res<Vec<Event>> {
        self.w.tick();
        let mut events = vec![];
        self.w.drain_events(&mut events);
        for e in &events {
            if let Event::ActionRejected { seq, reason, .. } = e {
                if let Some(note) = self.may_fail.remove(seq) {
                    self.notes.push(note);
                    continue;
                }
                return Err(format!("action {seq} refused, reason {reason}"));
            }
        }
        let p = self.w.grid().power();
        self.energy += p.networks().map(|n| p.flow(n).delivered.iter().sum::<u64>() as u128).sum::<u128>();
        Ok(events)
    }

    fn things(&self) -> impl Iterator<Item = (usize, &'a Value)> {
        let scene = self.scene;
        list(&scene["things"]).enumerate()
    }

    fn ground(&mut self) -> Res<()> {
        self.act(ActionKind::OpenSurface { name: "bench".into() });
        let day = Day { strength: f2i(self.scene["sun"].as_f64().unwrap_or(1.0) * 65536.0) as u32, ..Day::default() };
        self.act(ActionKind::SetDay { surface: HERE, day });
        let (w, h) = pair(&self.scene["size"]);
        let base = self.names.tile("grass-1")?;
        let mut patches = vec![];
        for p in list(&self.scene["ground"]) {
            let (x, y) = pair(&p["at"]);
            let (pw, ph) = pair(&p["size"]);
            patches.push((self.names.tile(p["is"].as_str().unwrap_or(""))?, x, y, pw, ph));
        }
        for cy in -1..=h.div_euclid(CHUNK) + 1 {
            for cx in -1..=w.div_euclid(CHUNK) + 1 {
                let tiles = (0..CHUNK * CHUNK).map(|i| {
                    let (x, y) = (cx * CHUNK + i % CHUNK, cy * CHUNK + i / CHUNK);
                    let on = patches.iter().rev().find(|p| (p.1..p.1 + p.3).contains(&x) && (p.2..p.2 + p.4).contains(&y));
                    on.map_or(base, |p| p.0)
                });
                let tiles = tiles.collect();
                self.act(ActionKind::SetTiles { surface: HERE, cx, cy, tiles });
            }
        }
        Ok(())
    }

    /// Builds what is due `after` so many ticks of the run, or all that is there from the start.
    fn build(&mut self, after: Option<u64>) -> Res<()> {
        let protos = self.w.protos().clone();
        let mut asked = vec![];
        for (i, t) in self.things().filter(|t| t.1["later"].as_u64() == after) {
            let what = t["is"].as_str().unwrap_or("");
            let proto = protos.entity(what).ok_or_else(|| format!("{what:?} is unknown here"))?;
            let (x, y) = pair(&t["at"]);
            let dir = Dir(int(&t["dir"]) as u8);
            let (w, h) = protos.entities[proto.idx()].size(dir);
            let mut pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
            // Carriages are given by their middle.
            if t["mid"].is_array() {
                let mid = |k: usize| f2i(t["mid"][k].as_f64().unwrap_or(0.0) * FX as f64) as i32;
                pos = Pos::new(mid(0), mid(1));
            }
            let quality = self.names.quality(&t["q"])?;
            self.act(ActionKind::Build { surface: HERE, proto, pos, dir, quality, force: self.force });
            asked.push((i, what, x, y, t["type"].as_str()));
        }
        self.asked = asked.iter().map(|a| a.0).collect();
        if after.is_some() {
            return Ok(());
        }
        let events = self.tick().map_err(|e| format!("building: {e}"))?;
        self.built(&events)?;
        // An underground end pairs by itself; what a scene says goes.
        for (i, what, x, y, kind) in asked {
            let Some(kind) = kind.filter(|_| what.contains("underground")) else { continue };
            let exit = self.w.shape_code(self.ids[i]) == tp_sim::view::shape::EXIT;
            if exit != (kind == "output") {
                return Err(format!("{what} at {x},{y} did not become {kind}"));
            }
        }
        Ok(())
    }

    /// Keeps the names of what was asked for and built in this tick.
    fn built(&mut self, events: &[Event]) -> Res<()> {
        let new = events.iter().filter_map(|e| if let Event::EntityBuilt { entity, .. } = e { Some(*entity) } else { None });
        let new: Vec<EntityId> = new.collect();
        let asked = std::mem::take(&mut self.asked);
        if new.len() != asked.len() {
            return Err(format!("{} of {} things were built", new.len(), asked.len()));
        }
        self.ids.resize(list(&self.scene["things"]).count(), EntityId::NONE);
        for (i, id) in asked.into_iter().zip(new) {
            self.ids[i] = id;
        }
        Ok(())
    }

    /// Recipes, modules, filters: everything set by hand before it starts.
    fn set(&mut self) -> Res<()> {
        let names = self.names;
        for (i, t) in self.things() {
            let entity = self.ids[i];
            if t["recipe"].is_string() {
                let (recipe, quality) = (names.recipe(&t["recipe"])?, names.quality(&t["recipe_q"])?);
                self.act(ActionKind::SetRecipe { entity, recipe, quality });
            }
            for m in list(&t["modules"]) {
                for _ in 0..int(&m[1]) {
                    let stack = ItemStack { item: names.item(&m[0])?, quality: names.quality(&m[2])?, count: 1 };
                    self.act(ActionKind::PutStack { entity, role: role::MODULES, slot: ANY_SLOT, stack });
                }
            }
            for (slot, item) in list(&t["filter"]).enumerate() {
                self.act(ActionKind::SetFilter { entity, role: role::MAIN, slot: slot as u16, item: names.item(item)? });
            }
            if !t["limit"].is_null() {
                self.act(ActionKind::SetInserter { entity, limit: int(&t["limit"]) as u8, leave_listed: false, lanes: 0 });
            }
            if let Some(s) = t["splitter"].as_object() {
                let side = |k: &str| match s.get(k).and_then(Value::as_str) {
                    Some("left") => 0,
                    Some("right") => 1,
                    _ => 2,
                };
                let filter = s.get("filter").map_or(Ok(ItemId::NONE), |f| names.item(f))?;
                self.act(ActionKind::SetSplitter { entity, in_side: side("in"), out_side: side("out"), filter });
            }
            if let Some(name) = t["station"].as_str() {
                self.act(ActionKind::SetStop { entity, name: name.into(), limit: t["places"].as_u64().map_or(u32::MAX, |n| n as u32), priority: 50, enabled: true });
            }
            if let Some(bar) = t["bar"].as_u64() {
                self.act(ActionKind::SetBar { entity, role: role::MAIN, bar: bar as u16 });
            }
            if t["requests"].is_array() {
                let want = |r: &Value| Ok(RequestFilter { item: names.item(&r[0])?, quality: names.quality(&Value::Null)?, min: int(&r[1]) as u32, max: NO_MAX });
                let filters = list(&t["requests"]).map(want).collect::<Res<_>>()?;
                self.act(ActionKind::SetRequests { entity, sections: vec![RequestSection { active: true, multiplier: 65536, group: String::new(), filters }] });
            }
            if t["from_buffers"] == true {
                self.act(ActionKind::SetRequestRules { entity, rules: RequestRules { from_buffers: true, ..Default::default() } });
            }
            if t["stores"].is_string() {
                self.act(ActionKind::SetStorageFilter { entity, item: names.item(&t["stores"])?, quality: names.quality(&Value::Null)? });
            }
        }
        self.tick().map_err(|e| format!("setting up: {e}")).map(|_| ())
    }

    /// What is put in, and ore: from here on it runs.
    fn fill(&mut self) -> Res<()> {
        let names = self.names;
        for (i, t) in self.things() {
            let entity = self.ids[i];
            let class = self.w.entities().locate(entity).map(|l| l.0);
            let main = match class {
                Some(Class::Crafter | Class::Lab) => role::INPUT,
                Some(Class::Turret) => role::AMMO,
                Some(Class::Roboport) => role::ROBOTS,
                _ => role::MAIN,
            };
            if let Some(name) = t["fluid"][0].as_str() {
                // By hand it would come out of barrels; the recording mod pours it in as well.
                let fluid = names.fluids.find(name).map(FluidId).ok_or_else(|| format!("no fluid {name}"))?;
                let amount = f2i(t["fluid"][1].as_f64().unwrap_or(0.0) * FLUID_UNIT) as u64;
                if tp_sim::testing_fluids::pour(&mut self.w, entity, 0, fluid, amount) != amount {
                    return Err(format!("{name} did not fit"));
                }
            }
            for (key, role) in [("holds", main), ("fuel", role::FUEL)] {
                for h in list(&t[key]) {
                    let item = names.item(&h[0])?;
                    let stack = ItemStack { item, quality: names.quality(&h[2])?, count: int(&h[1]) as u32 };
                    let seq = self.act(ActionKind::PutStack { entity, role, slot: ANY_SLOT, stack });
                    if key == "fuel" {
                        self.may_fail.insert(seq, format!("{} takes no fuel", t["is"].as_str().unwrap_or("")));
                    }
                }
            }
        }
        for (i, t) in self.things().filter(|t| t.1["orders"].is_array()) {
            // A station, and how many ticks it stays there; without a number for good.
            let stay = |o: &Value| vec![WaitFor::and(WaitCond::Time { ticks: o[1].as_u64().unwrap_or(1 << 30) as u32 })];
            let name = |o: &'a Value| o.as_str().or(o[0].as_str()).unwrap_or("");
            let records = list(&t["orders"]).map(|o| TrainRecord::stop(name(o), stay(o))).collect();
            let entity = self.ids[i];
            self.act(ActionKind::SetSchedule { entity, schedule: TrainSchedule { records, interrupts: vec![] }, current: 0 });
            self.act(ActionKind::SetTrainManual { entity, manual: false });
        }
        for o in list(&self.scene["ore"]) {
            let kind = self.w.protos().resource(o["is"].as_str().unwrap_or("")).ok_or("unknown ore")?;
            let ((x, y), (w, h)) = (pair(&o["at"]), pair(&o["size"]));
            let each = int(&o["amount"]) as u32;
            let tiles = (0..w * h).map(|i| (Pos::new(x + i % w, y + i / w), (kind, each))).collect();
            self.act(ActionKind::SetOre { surface: HERE, tiles });
        }
        Ok(())
    }

    fn play(&mut self) -> Res<Vec<Value>> {
        self.ground()?;
        self.build(None)?;
        while self.w.now() < SET {
            self.tick()?;
        }
        self.set()?;
        while self.w.now() < GO {
            self.tick()?;
        }
        self.fill()?;
        self.energy = 0;
        self.drew = self.asked_of("power", "used_total_j");
        let marks: Vec<u64> = list(&self.scene["ticks"]).filter_map(Value::as_u64).collect();
        let end = marks.iter().copied().max().unwrap_or(0);
        let watched: Vec<(EntityId, String)> =
            self.things().filter(|t| t.1["watch"] == true).map(|(i, t)| (self.ids[i], label(i, t))).collect();
        let mut seen: Vec<(u32, Vec<[u64; 2]>)> = watched.iter().map(|_| (0, vec![])).collect();
        // Where a carriage is, 1/256 tile along x, before the first tick and after each.
        let traced: Vec<(EntityId, String)> =
            self.things().filter(|t| t.1["trace"] == true).map(|(i, t)| (self.ids[i], label(i, t))).collect();
        let place = |w: &World, id: EntityId| w.carriage(id).map_or(0, |c| c.pos.x);
        let mut paths: Vec<Vec<i32>> = traced.iter().map(|t| vec![place(&self.w, t.0)]).collect();
        // Its speed after each, in millionths of a tile per tick.
        let speed = |w: &World, id: EntityId| {
            w.carriage(id).map_or(0, |c| ((c.speed.unsigned_abs() as u64 * 1_000_000 + (1 << 23)) >> 24) as i64)
        };
        let mut speeds: Vec<Vec<i64>> = traced.iter().map(|t| vec![speed(&self.w, t.0)]).collect();
        // What an arm holds, a tank contains (thousandths) or an engine has burnt (joules): written down when it changes.
        let looked: Vec<(usize, String, u64)> =
            self.things().filter_map(|(i, t)| Some((i, label(i, t), t["look"].as_u64()?))).collect();
        let mut looks: Vec<Vec<(u64, u64, String)>> = looked.iter().map(|_| vec![]).collect();
        let mut lines = vec![];
        let later: Vec<u64> = self.things().filter_map(|t| t.1["later"].as_u64()).collect();
        for ran in 1..=end {
            if later.contains(&(ran - 1)) {
                self.build(Some(ran - 1))?;
            }
            let events = self.tick()?;
            if !self.asked.is_empty() {
                self.built(&events)?;
            }
            // Something put in by hand that did not fit is a fault of the scene.
            if ran == 1 {
                if let Some(Event::GiveItems { stack, .. }) = events.iter().find(|e| matches!(e, Event::GiveItems { .. })) {
                    return Err(format!("{} {} did not fit", stack.count, self.names.items.name(stack.item.0)));
                }
            }
            if self.scene["robots"] == true {
                self.watch_robots(ran);
            }
            for ((id, _), (last, log)) in watched.iter().zip(&mut seen) {
                if log.len() < ARRIVALS {
                    let n = held(&self.w, *id).values().sum::<u32>();
                    if n != *last {
                        *last = n;
                        log.push([ran, n as u64]);
                    }
                }
            }
            for ((i, _, _), log) in looked.iter().zip(&mut looks).filter(|l| ran <= l.0 .2) {
                let (n, what) = self.seen(*i);
                if log.last().map_or((0, ""), |l| (l.1, &l.2)) != (n, &what) {
                    log.push((ran, n, what));
                }
            }
            for ((id, _), path) in traced.iter().zip(&mut paths) {
                path.push(place(&self.w, *id));
            }
            for ((id, _), v) in traced.iter().zip(&mut speeds) {
                v.push(speed(&self.w, *id));
            }
            if marks.contains(&ran) {
                lines.push(self.report(ran));
            }
        }
        let arrivals: Map<String, Value> = watched.iter().zip(&seen).map(|(w, s)| (w.1.clone(), json!(s.1))).collect();
        let speeds: Map<String, Value> = traced.iter().zip(&speeds).map(|(t, v)| (t.1.clone(), json!(v))).collect();
        let paths: Map<String, Value> = traced.iter().zip(&paths).map(|(t, p)| (t.1.clone(), json!(p))).collect();
        let looks: Map<String, Value> = looked.iter().zip(&looks).map(|(l, v)| (l.1.clone(), json!(v))).collect();
        lines.push(json!({"scene": self.scene["name"], "arrivals": arrivals, "paths": paths, "speeds": speeds, "looks": looks, "flights": self.flights.log, "notes": self.notes}));
        Ok(lines)
    }

    fn named(&self, m: &BTreeMap<(ItemId, QualityId), u32>) -> Value {
        let name = |k: &(ItemId, QualityId)| {
            let (item, q) = (self.names.items.name(k.0 .0), self.names.qualities.name(k.1 .0 as u16));
            if q == "normal" { item.to_string() } else { format!("{item}|{q}") }
        };
        m.iter().filter(|e| *e.1 > 0).map(|(k, n)| (name(k), json!(n))).collect::<Map<_, _>>().into()
    }

    fn watch_robots(&mut self, ran: u64) {
        let mut now = BTreeMap::new();
        for r in self.w.robots().robots().filter(|r| !matches!(r.state, tp_logi::State::Dead | tp_logi::State::Docked)) {
            let item = if r.count > 0 { self.names.items.name(r.key.item().0).to_string() } else { String::new() };
            now.insert(r.robot.0, (item, r.count));
        }
        let f = &mut self.flights;
        f.air += now.len() as u64;
        let mut told = |what: &str, n: u32, item: &str| {
            if f.log.len() < 200 {
                f.log.push(json!([ran, what, n, item]));
            }
        };
        for (id, (item, n)) in &now {
            let was = f.before.get(id).map_or(0, |b| b.1);
            if *n > was {
                told("takes", n - was, item);
            }
        }
        for (id, (item, n)) in &f.before {
            let left = now.get(id).map_or(0, |b| b.1);
            if left < *n {
                (f.trips, f.items) = (f.trips + 1, f.items + n - left);
                told("brings", n - left, item);
            }
        }
        f.before = now;
    }

    fn seen(&self, i: usize) -> (u64, String) {
        let id = self.ids[i];
        if let Some((_, heat)) = self.w.engine_fuel(id) {
            let worth = |item: ItemId| self.w.protos().items[item.idx()].fuel_value as u128;
            let fuel = &list(&self.scene["things"]).nth(i).map_or(&Value::Null, |t| &t["fuel"]);
            let put = list(fuel).filter_map(|h| Some(worth(self.names.item(&h[0]).ok()?) * int(&h[1]) as u128)).sum::<u128>();
            let stock = self.w.slots(id, role::FUEL).into_iter().flatten().filter(|s| s.count > 0);
            let left = heat as u128 + stock.map(|s| worth(s.item) * s.count as u128).sum::<u128>();
            return ((put.saturating_sub(left) / 1_000_000) as u64, String::new());
        }
        if let Some(a) = self.w.arm(id) {
            let what = self.named(&BTreeMap::from([((a.held.item, a.held.quality), a.held.count)]));
            return (a.held.count as u64, what.as_object().and_then(|m| m.keys().next().cloned()).unwrap_or_default());
        }
        let of = list(&self.scene["things"]).nth(i).unwrap_or(&Value::Null);
        match self.w.entities().locate(id).map(|l| l.0) {
            Some(Class::Belt) => return self.on_belt(of),
            Some(Class::Crafter) => return self.told(id, role::OUTPUT),
            Some(Class::Chest) => return self.told(id, role::MAIN),
            _ => {}
        }
        let sum = self.w.fluid_view(id, 0).map_or(0, |v| v.amount);
        (((sum as u128 * 1000 + 32768) / 65536) as u64, String::new())
    }

    /// Asked of our statistics as a player would: a figure by name.
    fn asked_of(&self, kind: &str, figure: &str) -> BTreeMap<String, f64> {
        let q = self.w.read_question(&format!("kind={kind}&span=all")).expect("a question of our own");
        let v: Value = serde_json::from_str(&self.w.tell(q).json(self.w.protos())).expect("our own answer");
        let rows = v["rows"].as_array().cloned().unwrap_or_default();
        rows.iter().map(|r| (r["name"].as_str().unwrap_or("?").to_string(), r[figure].as_f64().unwrap_or(0.0))).filter(|r| r.1 > 0.0).collect()
    }

    /// Stacks as text, slot by slot: `3 iron-plate, 1 coal`.
    fn told(&self, id: EntityId, role: u8) -> (u64, String) {
        let stacks: Vec<_> = self.w.slots(id, role).into_iter().flatten().filter(|s| s.count > 0).collect();
        let text: Vec<String> = stacks.iter().map(|s| self.stack(s.item, s.quality, s.count)).collect();
        (stacks.iter().map(|s| s.count as u64).sum(), text.join(", "))
    }
    fn stack(&self, item: ItemId, quality: QualityId, count: u32) -> String {
        let of = self.named(&BTreeMap::from([((item, quality), count)]));
        format!("{count} {}", of.as_object().and_then(|m| m.keys().next().cloned()).unwrap_or_default())
    }
    /// What lies on a belt's tile, the left lane and the right one, the foremost first.
    fn on_belt(&self, of: &Value) -> (u64, String) {
        let (x, y) = pair(&of["at"]);
        let (fx, fy) = Dir(int(&of["dir"]) as u8).step();
        let mut lanes: [Vec<(i32, String)>; 2] = Default::default();
        let mut n = 0;
        self.w.visit_belt_items(HERE, TileRect { x0: x, y0: y, w: 1, h: 1 }, |i| {
            let (dx, dy) = (i.pos.x - x * FX - FX / 2, i.pos.y - y * FX - FX / 2);
            let p = i.payload;
            n += p.count() as u64;
            lanes[(dy * fx - dx * fy > 0) as usize].push((dx * fx + dy * fy, self.stack(p.item(), p.quality(), p.count() as u32)));
        });
        let [left, right] = lanes.map(|mut l| {
            l.sort_by_key(|i| -i.0);
            l.into_iter().map(|i| i.1).collect::<Vec<_>>().join(", ")
        });
        (n, if n > 0 { format!("{left} / {right}") } else { String::new() })
    }

    fn report(&self, ran: u64) -> Value {
        let (mut items, mut fluids) = ([BTreeMap::new(), BTreeMap::new()], [BTreeMap::new(), BTreeMap::new()]);
        let s = self.w.stats();
        for (k, _) in s.rows().iter().enumerate().filter(|r| r.1.force == self.force) {
            for (to, c) in items.iter_mut().zip([Count::Made, Count::Used]) {
                for i in 0..self.w.protos().items.len() {
                    let n = s.item_of(k, c, ItemId(i as u16));
                    if n > 0 {
                        *to.entry(self.names.items.name(i as u16).to_string()).or_insert(0) += n;
                    }
                }
            }
            for (to, c) in fluids.iter_mut().zip([Count::FluidMade, Count::FluidUsed]) {
                for i in 0..self.w.protos().fluids.len() {
                    let n = s.get(k, c, i);
                    if n > 0 {
                        *to.entry(self.names.fluids.name(i as u16).to_string()).or_insert(0.0) += n as f64 / FLUID_UNIT;
                    }
                }
            }
        }
        let mut energy_by = self.asked_of("power", "used_total_j");
        for (k, v) in &mut energy_by {
            *v -= self.drew.get(k).unwrap_or(&0.0);
        }
        let mut at = Map::new();
        for (i, t) in self.things().filter(|t| t.1["name"].is_string()) {
            let mut inside = self.named(&held(&self.w, self.ids[i]));
            if let Some(v) = Some(self.ids[i]).filter(|_| t["is"] == "storage-tank").and_then(|id| self.w.fluid_view(id, 0)) {
                if v.amount > 0 {
                    inside[self.names.fluids.name(v.fluid.0)] = json!(v.amount as f64 / FLUID_UNIT);
                }
            }
            // Robots at home, all of the one kind the scenes put there.
            if let Some(v) = self.w.roboport_view(self.ids[i]).filter(|v| v.docked[0] > 0) {
                inside["logistic-robot"] = json!(v.docked[0]);
            }
            at.insert(label(i, t), inside);
        }
        let mut belts = BTreeMap::new();
        if let Some(net) = self.w.belt_net(HERE) {
            let lanes = net.segments().flat_map(|s| net.items(s, 0, i32::MAX - 1)).map(|i| i.payload);
            for p in lanes.chain(net.held_items().map(|h| h.1)) {
                *belts.entry((p.item(), p.quality())).or_insert(0) += p.count() as u32;
            }
        }
        let mut hands = BTreeMap::new();
        for id in &self.ids {
            if let Some(a) = self.w.arm(*id).filter(|a| a.held.count > 0) {
                *hands.entry((a.held.item, a.held.quality)).or_insert(0) += a.held.count;
            }
        }
        let mut lying = BTreeMap::new();
        for (_, _, st) in self.w.lying().filter(|l| l.0 == HERE) {
            *lying.entry((st.item, st.quality)).or_insert(0) += st.count;
        }
        let mut told = json!({
            "scene": self.scene["name"], "tick": ran,
            "made": items[0], "used": items[1], "fluid_made": fluids[0], "fluid_used": fluids[1],
            "energy": self.energy as f64 / 1e6, "energy_by": energy_by, "fumes": self.asked_of("pollution", "given_off_total"),
            "at": at, "belts": self.named(&belts), "hands": self.named(&hands), "lying": self.named(&lying),
        });
        if self.scene["robots"] == true {
            let f = &self.flights;
            told["robots"] = json!({"in the air": f.air as f64 / ran as f64, "trips": f.trips, "items": f.items});
        }
        told
    }
}

const FLUID_UNIT: f64 = 65536.0;

fn label(i: usize, t: &Value) -> String {
    t["name"].as_str().map_or_else(|| format!("#{i}"), String::from)
}

/// Everything inside an entity but its modules.
fn held(w: &World, id: EntityId) -> BTreeMap<(ItemId, QualityId), u32> {
    let mut sum = BTreeMap::new();
    for r in [role::MAIN, role::INPUT, role::OUTPUT, role::FUEL, role::BURNT, role::TRASH, role::AMMO, role::CARGO] {
        for s in w.slots(id, r).into_iter().flatten().filter(|s| s.count > 0) {
            *sum.entry((s.item, s.quality)).or_insert(0) += s.count;
        }
    }
    sum
}

/// Ids by the names a scene uses.
trait Find {
    fn item(&self, v: &Value) -> Res<ItemId>;
    fn recipe(&self, v: &Value) -> Res<RecipeId>;
    fn quality(&self, v: &Value) -> Res<QualityId>;
    fn tile(&self, name: &str) -> Res<TileId>;
}
impl Find for Names {
    fn item(&self, v: &Value) -> Res<ItemId> {
        v.as_str().and_then(|n| self.items.find(n)).map(ItemId).ok_or_else(|| format!("no item {v}"))
    }
    fn recipe(&self, v: &Value) -> Res<RecipeId> {
        v.as_str().and_then(|n| self.recipes.find(n)).map(RecipeId).ok_or_else(|| format!("no recipe {v}"))
    }
    fn quality(&self, v: &Value) -> Res<QualityId> {
        let name = v.as_str().unwrap_or("normal");
        self.qualities.find(name).map(|q| QualityId(q as u8)).ok_or_else(|| format!("no quality {name}"))
    }
    fn tile(&self, name: &str) -> Res<TileId> {
        self.tiles.find(name).map(TileId).ok_or_else(|| format!("no tile {name}"))
    }
}
