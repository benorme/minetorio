//! Railways: track, crossings, signals, stops, and trains with their orders and
//! cargo.
//!
//! The builder wants all track first, then what stands beside it, then trains.
//! So everything here waits for `finish_rail` and is built in that order.

use super::*;
use tp_sim::proto::stock;
use tp_sim::rail_build::{CarSetup, Guard as Guarded, StopSetup, TrainSetup};
use tp_sim::rail_geom::{RailEnd as End, Shape};
use tp_sim::rail_sched::{TrainInterrupt, TrainRecord, TrainSchedule, WaitCond, WaitFor};

struct Piece {
    unit: u64,
    info: EntityInfo,
    shape: Option<Shape>,
}
struct Post {
    unit: u64,
    info: EntityInfo,
    /// Rail unit, end, for trains leaving by it.
    guard: Option<(u64, u8, bool)>,
}
struct Halt {
    unit: u64,
    info: EntityInfo,
    on: Option<(u64, u8)>,
    set: StopSetup,
}
struct Car {
    unit: u64,
    info: EntityInfo,
    forward: bool,
    slots: Vec<(InvRole, u16, ItemStack)>,
    bars: Vec<(InvRole, u16)>,
    filters: Vec<(InvRole, u16, ItemId)>,
    fluid: Option<FluidFill>,
    burning: Option<(ItemId, u64)>,
}
struct Consist {
    cars: Vec<u64>,
    joint: Option<(u64, u32)>,
    rails: Vec<u64>,
    schedule: TrainSchedule,
    current: u32,
    manual: bool,
    speed: f64,
    at: Option<(u64, u64, u64)>,
    through: bool,
    bound: Option<u64>,
}

#[derive(Default)]
pub(super) struct Railway {
    /// Of the bundle.
    pub tick: u64,
    track: Vec<Piece>,
    posts: Vec<Post>,
    halts: Vec<Halt>,
    /// By unit, in ascending order within a surface.
    cars: BTreeMap<u64, Car>,
    crossings: Vec<(u64, u64)>,
    trains: Vec<Consist>,
    braking: f64,
}

fn which(e: RailEnd) -> u8 {
    (e == RailEnd::Back) as u8
}

impl Builder<'_> {
    /// Takes track, signals, stops and rolling stock.
    pub(super) fn rail_place(&mut self, p: &Placement, info: EntityInfo, class: Live) -> bool {
        let (unit, r) = (p.unit, &mut self.rail);
        if unit == 0 {
            return false;
        }
        match class {
            Live::Track => r.track.push(Piece { unit, info, shape: None }),
            Live::RailSignal => r.posts.push(Post { unit, info, guard: None }),
            Live::TrainStop => {
                let set = StopSetup { name: String::new(), limit: u32::MAX, priority: 50, enabled: true };
                r.halts.push(Halt { unit, info, on: None, set });
            }
            Live::Stock => {
                let car = Car { unit, info, forward: true, slots: vec![], bars: vec![], filters: vec![], fluid: None, burning: None };
                r.cars.insert(unit, car);
            }
            _ => return false,
        }
        if p.health.is_some() {
            self.summary.wait("damage");
        }
        if p.to_be_deconstructed {
            self.summary.wait("marks for removal: railways");
        }
        self.cur.class = class;
        true
    }
    fn car(&mut self, unit: u64) -> Option<&mut Car> {
        if self.cur.class != Live::Stock { None } else { self.rail.cars.get_mut(&unit) }
    }
    fn car_role(name: &str) -> Option<InvRole> {
        Some(match name {
            "cargo_wagon" | "artillery_wagon_ammo" => role::MAIN,
            "fuel" => role::FUEL,
            "burnt_result" => role::BURNT,
            _ => return None,
        })
    }
    pub(super) fn rail_inventory(&mut self, unit: u64, inv: &Inventory<'_>) -> bool {
        let Some((car, r)) = self.car(unit).zip(Self::car_role(&inv.name)) else { return false };
        car.bars.extend(inv.bar.map(|b| (r, (b - 1).min(u16::MAX as u32) as u16)));
        car.filters.extend(inv.filters.iter().map(|f| (r, (f.slot - 1) as u16, f.filter.item)));
        true
    }
    pub(super) fn rail_stack(&mut self, unit: u64, inv: &Inventory<'_>, row: &ItemRow<'_>) -> bool {
        let Some((car, r)) = self.car(unit).zip(Self::car_role(&inv.name)) else { return false };
        car.slots.push((r, (row.lead - 1) as u16, row.stack()));
        if row.extra.is_some() {
            self.summary.wait("stack details (wear, partial magazines, contents)");
        }
        true
    }
    pub(super) fn rail_fluid(&mut self, unit: u64, fill: FluidFill) -> bool {
        self.car(unit).map(|c| c.fluid = Some(fill)).is_some()
    }
    pub(super) fn rail_burning(&mut self, unit: u64, fuel: ItemId, left: u64) -> bool {
        self.car(unit).map(|c| c.burning = Some((fuel, left))).is_some()
    }

    pub(super) fn rail_piece(&mut self, unit: u64, r: &crate::model::Rail) {
        let Some(p) = self.rail.track.last_mut().filter(|p| p.unit == unit) else { return };
        if let (Some(len), [a, b]) = (r.length, &r.rail_ends[..]) {
            let end = |e: &RailPoint| End { pos: Pos::new(e.x, e.y), dir: Dir(e.dir), layer: (e.layer == RailLayer::Elevated) as u8 };
            p.shape = Some(([end(a), end(b)], len.max(1) as u32));
        }
    }
    pub(super) fn rail_post(&mut self, unit: u64, s: &RailSignal) {
        let Some(p) = self.rail.posts.last_mut().filter(|p| p.unit == unit) else { return };
        // At a junction there is a row for every piece; they share the joint.
        p.guard = s.signal_guards.first().and_then(|g| {
            Some((g.rail.unit()?, which(g.end), matches!(g.slot, GuardSlot::Out | GuardSlot::SecondOut)))
        });
    }
    pub(super) fn rail_halt(&mut self, unit: u64, name: &str, s: &TrainStop) {
        let Some(h) = self.rail.halts.last_mut().filter(|h| h.unit == unit) else { return };
        h.on = s.stop_on.as_ref().and_then(|o| Some((o.rail?.unit()?, which(o.towards?))));
        h.set.name = name.into();
        h.set.limit = s.trains_limit.unwrap_or(u32::MAX);
        h.set.priority = s.train_stop_priority.unwrap_or(50).min(255) as u8;
    }
    pub(super) fn rail_car(&mut self, unit: u64, s: &RollingStock) {
        if let Some(c) = self.car(unit) {
            c.forward = s.is_headed_to_trains_front;
        }
    }
    pub(super) fn rail_cross(&mut self, c: &RailCrossing) {
        self.rail.crossings.push((c.a, c.b));
    }
    pub(super) fn rail_braking(&mut self, bonus: f64) {
        // The world has one figure for everybody.
        self.rail.braking = self.rail.braking.max(bonus);
    }

    // --- trains ---------------------------------------------------------------

    pub(super) fn rail_train(&mut self, t: &Train<'_>) {
        let units = |v: &[Ref]| v.iter().filter_map(|r| r.unit()).collect::<Vec<_>>();
        let (schedule, mut current, idle, waited) = match &t.schedule {
            Some(s) => {
                let idle = self.rail.tick.saturating_sub(s.tick_of_last_activity.unwrap_or(self.rail.tick));
                (self.rail_schedule(s), s.current.saturating_sub(1), idle, s.ticks_in_station.unwrap_or(0))
            }
            None => Default::default(),
        };
        let mut at = None;
        if let Some(stop) = t.station.and_then(Ref::unit) {
            let done = t.state == Some(TrainState::DestinationFull);
            // One that is through at its stop already names the next in the
            // source. In the world it leaves its record when it leaves.
            if done && !schedule.records.is_empty() {
                let n = schedule.records.len() as u32;
                current = (current + n - 1) % n;
            }
            at = Some((stop, if done { idle.max(waited) } else { waited }, idle));
        }
        let joint = t.carriage_track.first().and_then(|c| Some((c.front.rail.unit()?, c.front.offset.max(0) as u32)));
        self.rail.trains.push(Consist {
            cars: units(&t.carriages),
            joint,
            rails: units(&t.rails),
            schedule,
            current,
            manual: t.manual_mode,
            speed: t.speed,
            through: at.is_some() && t.state == Some(TrainState::DestinationFull),
            bound: t.path_end_stop.and_then(Ref::unit).filter(|_| at.is_none()),
            at,
        });
    }

    fn rail_schedule(&mut self, s: &Schedule<'_>) -> TrainSchedule {
        let records = s.records.iter().map(|r| self.rail_record(r)).collect();
        let interrupts = s
            .interrupts
            .iter()
            .map(|i| TrainInterrupt {
                name: i.name.as_deref().unwrap_or("").into(),
                when: self.rail_waits(&i.conditions),
                targets: i.targets.iter().map(|r| self.rail_record(r)).collect(),
                inside_interrupt: i.inside_interrupt,
            })
            .collect();
        TrainSchedule { records, interrupts }
    }
    fn rail_record(&mut self, r: &ScheduleRecord<'_>) -> TrainRecord {
        if r.rail.is_some() {
            self.summary.wait("schedule records that name a rail");
        }
        TrainRecord {
            temporary: r.temporary,
            by_interrupt: r.created_by_interrupt,
            ..TrainRecord::stop(r.station.as_deref().unwrap_or(""), self.rail_waits(&r.wait_conditions))
        }
    }
    fn rail_waits(&mut self, list: &[WaitCondition<'_>]) -> Vec<WaitFor> {
        let mut out = vec![];
        for w in list {
            let cond = self.rail_wait(w).unwrap_or_else(|| {
                let what = format!("wait conditions that never hold: {}", w.kind.as_deref().unwrap_or("?"));
                self.summary.wait(what);
                // A blank condition is never true.
                WaitCond::Circuit { when: Default::default() }
            });
            out.push(WaitFor { or: w.compare_type == Some(Join::Or), cond });
        }
        out
    }
    fn rail_wait(&self, w: &WaitCondition<'_>) -> Option<WaitCond> {
        let ticks = w.ticks.unwrap_or(0).min(u32::MAX as u64) as u32;
        let name = || w.station.as_deref().unwrap_or("").to_string();
        // `(what, comparison, number)` of a condition against a constant.
        let test = || {
            let c = w.condition.as_ref().filter(|c| c.second_signal.is_none())?;
            let cmp = match c.comparator.unwrap_or(Comparator::Lt) {
                Comparator::Lt => 0,
                Comparator::Le => 1,
                Comparator::Eq => 2,
                Comparator::Ge => 3,
                Comparator::Gt => 4,
                Comparator::Ne => 5,
                Comparator::Other => return None,
            };
            let count = c.constant.unwrap_or(0).clamp(i32::MIN as i64, i32::MAX as i64) as i32;
            Some((c.first_signal?, cmp, count))
        };
        let item = || match test()? {
            (Signal { id: SignalId::Item(item), quality, .. }, cmp, count) => {
                Some((item, quality.unwrap_or(self.names.normal), cmp, count))
            }
            _ => None,
        };
        Some(match w.kind.as_deref()? {
            "time" => WaitCond::Time { ticks },
            "inactivity" => WaitCond::Inactivity { ticks },
            "full" => WaitCond::Full {},
            "empty" => WaitCond::Empty {},
            "not_empty" => WaitCond::NotEmpty {},
            "item_count" => {
                let (item, quality, cmp, count) = item()?;
                WaitCond::Items { item, quality, cmp, count }
            }
            "fuel_item_count_all" => {
                let (item, quality, cmp, count) = item()?;
                WaitCond::FuelAll { item, quality, cmp, count }
            }
            "fuel_item_count_any" => {
                let (item, quality, cmp, count) = item()?;
                WaitCond::FuelAny { item, quality, cmp, count }
            }
            "fluid_count" => match test()? {
                (Signal { id: SignalId::Fluid(fluid), .. }, cmp, count) => WaitCond::Fluid { fluid, cmp, count },
                _ => return None,
            },
            "fuel_full" => WaitCond::FuelFull {},
            "passenger_present" => WaitCond::Passenger {},
            "passenger_not_present" => WaitCond::NoPassenger {},
            "robots_inactive" => WaitCond::RobotsIdle {},
            "damage_taken" => WaitCond::Damage { amount: f2i(w.damage.unwrap_or(0.0)).clamp(0, u32::MAX as i64) as u32 },
            "destination_full_or_no_path" => WaitCond::FullOrNoPath {},
            "specific_destination_full" => WaitCond::StopFull { name: name() },
            "specific_destination_not_full" => WaitCond::StopNotFull { name: name() },
            "at_station" => WaitCond::AtStop { name: name() },
            "not_at_station" => WaitCond::NotAtStop { name: name() },
            // SEAM: "circuit" needs the condition of a wired stop.
            _ => return None,
        })
    }

    // --- building ---------------------------------------------------------------

    fn rail_built(&mut self, unit: u64, class: Live, made: Result<EntityId, tp_sim::Reject>) -> Option<EntityId> {
        match made {
            Ok(id) => {
                self.units.push((unit, id));
                *self.summary.live.entry(format!("{class:?}")).or_default() += 1;
                Some(id)
            }
            Err(why) => {
                *self.summary.refused.entry(format!("{class:?}: {why:?}")).or_default() += 1;
                None
            }
        }
    }

    /// Leaves `units` sorted.
    pub(super) fn finish_rail(&mut self) {
        let rail = std::mem::take(&mut self.rail);
        for p in rail.track {
            let made = self.b.track(p.info, p.shape);
            self.rail_built(p.unit, Live::Track, made);
        }
        self.units.sort_unstable();
        for (a, b) in rail.crossings {
            match (find(&self.units, a), find(&self.units, b)) {
                (Some(a), Some(b)) => self.b.crossing(a, b),
                _ => self.summary.wait("crossings of missing track"),
            }
        }
        // Signals and stops only ask for track.
        let track = self.units.clone();
        let mut inert = 0;
        for p in rail.posts {
            let at = p.guard.and_then(|(rail, end, leaving)| Some(Guarded { rail: find(&track, rail)?, end, leaving }));
            inert += at.is_none() as u32;
            let made = self.b.signal(p.info, at);
            self.rail_built(p.unit, Live::RailSignal, made);
        }
        for h in rail.halts {
            let at = h.on.and_then(|(rail, end)| Some((find(&track, rail)?, end)));
            let made = self.b.stop(h.info, at, &h.set);
            self.rail_built(h.unit, Live::TrainStop, made);
        }
        self.units.sort_unstable();
        if inert > 0 {
            self.summary.notes.push(format!("{inert} rail signals are connected to nothing, as in the source"));
        }
        self.b.train_braking(rail.braking);
        let mut cars = rail.cars;
        let mut made = 0;
        for t in rail.trains {
            made += self.finish_train(t, &mut cars) as u32;
        }
        if made > 0 {
            self.summary.notes.push(format!("{made} trains stand on their track"));
        }
        for (_, c) in cars {
            // Its train is not in the bundle or did not fit.
            let made = self.b.entity(c.info);
            if let Some(id) = self.rail_built(c.unit, Live::Stock, made) {
                self.fill_car(id, c);
            }
        }
        self.units.sort_unstable();
    }

    /// Whether it is on its track now.
    fn finish_train(&mut self, t: Consist, cars: &mut BTreeMap<u64, Car>) -> bool {
        if !t.cars.iter().all(|c| cars.contains_key(c)) {
            self.summary.wait("trains with missing carriages");
            return false;
        }
        let unit = |u: u64| find(&self.units, u);
        let setup = TrainSetup {
            cars: t.cars.iter().map(|c| CarSetup { info: cars[c].info, forward: cars[c].forward }).collect(),
            joint: t.joint.and_then(|(rail, at)| Some((unit(rail)?, at))),
            rails: t.rails.iter().filter_map(|r| unit(*r)).collect(),
            schedule: t.schedule,
            current: t.current,
            manual: t.manual,
            speed: t.speed,
            through: t.through,
            at_stop: t.at.and_then(|(stop, waited, idle)| Some((unit(stop)?, waited, idle))),
            bound_for: t.bound.and_then(unit),
        };
        match self.b.train(&setup) {
            Ok(ids) => {
                for (id, unit) in ids.into_iter().zip(&t.cars) {
                    let car = cars.remove(unit).expect("checked above");
                    self.rail_built(*unit, Live::Stock, Ok(id));
                    self.fill_car(id, car);
                }
            }
            Err(why) => {
                self.summary.wait(format!("trains that did not fit, {why:?}"));
                return false;
            }
        }
        true
    }

    fn fill_car(&mut self, id: EntityId, c: Car) {
        for (r, bar) in c.bars {
            self.b.bar(id, r, bar);
        }
        for (r, slot, item) in c.filters {
            self.b.filter(id, r, slot, item, None);
        }
        for (r, slot, st) in c.slots {
            let ok = self.b.slot(id, r, slot, st);
            if ok {
                self.summary.items("trains", st.count);
            } else {
                self.summary.wait_items("trains", st.count);
            }
        }
        if let Some(f) = c.fluid {
            self.b.wagon_fluid(id, f.fluid, f.amount, f.temperature);
        }
        let engine = matches!(&self.names.protos.entities[c.info.proto.idx()].data, EntityData::Stock { s } if s.kind == stock::ENGINE);
        if let Some((item, left)) = c.burning.filter(|_| engine) {
            self.b.engine_heat(id, item, left);
        }
    }
}
