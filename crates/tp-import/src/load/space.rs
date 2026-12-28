//! Platforms, what is on them and around them, silos, landing pads and pods.
//!
//! Platforms have to be there before the first entity of their surface, so they
//! are read ahead of everything else. What is in a hub or landing pad waits
//! until all cargo bays stand, and pods until both their ends do.

use super::*;
use crate::names::LocationId;
use tp_sim::space::{PlatformSchedule, SpaceSection, TIMES_ONE};
use tp_sim::space_build::{PlatformSetup, PodEnd, PodSetup, SiloSetup};
use tp_space as sky;
use tp_space::{Cond, Key as Goods, PlatformId};

const Q24: f64 = 16_777_216.0;
const Q32: f64 = 4_294_967_296.0;

/// A platform read ahead, until its surface comes.
struct Awaited {
    index: u32,
    setup: PlatformSetup,
    chunks: Vec<FloatingChunk>,
}
struct Flight {
    from: Option<Ref>,
    to: Goal,
    surface: u32,
    state: String,
    tick: u32,
    cargo: Vec<ItemStack>,
}
enum Goal {
    Unit(u64),
    Platform(u32),
    Ground(u32, Pos),
    Nowhere,
}

#[derive(Default)]
pub(super) struct Travels {
    awaited: BTreeMap<u32, Awaited>,
    /// Platforms by the source's index, and the one whose surface is arriving.
    platforms: BTreeMap<u32, PlatformId>,
    here: Option<PlatformId>,
    /// What is in hubs, landing pads and rockets.
    held: Vec<(EntityId, InvRole, u16, ItemStack)>,
    bars: Vec<(EntityId, InvRole, u16)>,
    filters: Vec<(EntityId, InvRole, u16, ItemId, Option<QualityId>)>,
    silos: Vec<(EntityId, SiloSetup)>,
    /// The asteroid whose state is arriving: kind, place, velocity, health.
    asteroid: Option<(sky::KindId, Pos, Velocity, Option<f64>)>,
    /// The current entity is a pod or a rocket.
    aloft: bool,
    pods: Vec<Flight>,
}

pub(super) fn place(l: LocationId) -> sky::LocationId {
    sky::LocationId(l.0)
}
fn fixed(v: f64, one: f64) -> i64 {
    let v = v * one;
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 })
}
/// Tiles per tick to 1/65536 position unit.
pub(crate) fn velocity(v: &Velocity) -> (i32, i32) {
    let one = |v: f64| fixed(v, Q24).clamp(i32::MIN as i64, i32::MAX as i64) as i32;
    (one(v.x), one(v.y))
}

/// Where the source has a platform, in the terms of the space crate.
pub(crate) fn whereabouts(names: &Names, p: &Platform<'_>) -> sky::Place {
    let route = names.protos.space.routes.get(p.connection.idx()).filter(|_| p.connection.is_some());
    let Some(r) = route else {
        let at = if p.location.is_some() { p.location } else { p.last_location };
        return sky::Place::At(place(at));
    };
    let length = r.length as f64;
    let from_start = p.travel.as_ref().and_then(|t| t.from_start).unwrap_or(p.distance.unwrap_or(0.0) * length);
    let forward = match p.travel.as_ref().and_then(|t| t.direction) {
        Some(d) => d > 0,
        // Towards the end that it did not come from.
        None => place(p.last_location) != r.to,
    };
    sky::Place::On {
        route: sky::RouteId(p.connection.0),
        pos: fixed(from_start.clamp(0.0, length), Q32),
        // The crate's platforms never drift back.
        speed: fixed(p.speed.max(0.0), Q32).min((1 << 40) - 1),
        forward,
    }
}

impl Builder<'_> {
    // --- platforms ------------------------------------------------------------

    pub(super) fn space_ahead(&mut self, p: &Platform<'_>) {
        let Some(surface) = p.surface else {
            return self.summary.wait("platforms without a surface");
        };
        use PlatformState::*;
        let stage = match p.state {
            Some(WaitingForStarterPack) => sky::Stage::Wanted,
            Some(StarterPackRequested) => sky::Stage::Requested,
            Some(StarterPackOnTheWay) => sky::Stage::OnTheWay,
            _ => sky::Stage::Built,
        };
        let now = self.rail.tick;
        let (schedule, current, waited, quiet) = match &p.schedule {
            Some(s) => (
                self.space_schedule(s),
                // Without records it says 1 as well.
                if s.records.is_empty() { 0 } else { s.current.saturating_sub(1) },
                s.ticks_in_station.unwrap_or(0),
                now.saturating_sub(s.tick_of_last_activity.unwrap_or(now)),
            ),
            None => Default::default(),
        };
        self.summary.wait_n("damaged tiles of platforms", p.damaged_tiles.len());
        self.summary.wait_n("items adrift around platforms", p.ejected_items.len());
        if p.scheduled_for_deletion > 0 {
            self.summary.wait("platforms about to be deleted");
        }
        let setup = PlatformSetup {
            surface: SurfaceId::NONE,
            force: p.force,
            name: p.name.to_string(),
            stage,
            place: whereabouts(self.names, p),
            paused: p.paused,
            schedule,
            current,
            history: sky::History {
                last: place(p.last_location),
                trips: p.completed_trips.min(u32::MAX as u64) as u32,
                waited,
                quiet,
                damage: 0,
                leaving: p.state == Some(WaitingForDeparture),
            },
        };
        self.space.awaited.insert(surface, Awaited { index: p.index, setup, chunks: p.asteroid_chunks.clone() });
    }

    /// Say what place a new surface is.
    pub(super) fn space_surface(&mut self, s: &Surface<'_>) {
        self.space.here = None;
        if let Some(mut a) = self.space.awaited.remove(&s.index) {
            a.setup.surface = self.surface;
            match self.b.platform(&a.setup) {
                Ok(id) => {
                    self.space.here = Some(id);
                    self.space.platforms.insert(a.index, id);
                    for c in a.chunks {
                        let kind = self.names.protos.space.chunk_kind(c.name);
                        let ok = kind.and_then(|k| self.b.asteroid(id, k, c.position, velocity(&c.movement), None));
                        if ok.is_none() {
                            self.summary.wait("asteroid chunks of no known kind");
                        }
                    }
                }
                Err(why) => self.summary.wait(format!("platforms the world refuses: {why:?}")),
            }
        } else if let Some(at) = s.planet.filter(|p| p.is_some() && !self.names.protos.space.locations.is_empty()) {
            self.b.planet(self.surface, place(at));
        }
    }

    fn space_schedule(&mut self, s: &Schedule<'_>) -> PlatformSchedule {
        let mut out = PlatformSchedule::default();
        out.schedule.records = s.records.iter().map(|r| self.space_record(r, &mut out.conditions)).collect();
        for i in &s.interrupts {
            let when = self.space_waits(&i.conditions, &mut out.conditions);
            let targets = i.targets.iter().map(|r| self.space_record(r, &mut out.conditions)).collect();
            let tag = out.names.len() as u32;
            out.names.push(i.name.as_deref().unwrap_or("").into());
            out.schedule.interrupts.push(sky::Interrupt { tag, when, targets, inside_interrupt: i.inside_interrupt });
        }
        out
    }
    fn space_record(&mut self, r: &ScheduleRecord<'_>, circuits: &mut Vec<tp_circuit::Condition>) -> sky::Record {
        let to = r.station.as_deref().map_or(sky::LocationId::NONE, |n| self.space_place(n));
        if to.is_none() {
            self.summary.wait("schedule records to no known place");
        }
        sky::Record {
            to,
            wait: self.space_waits(&r.wait_conditions, circuits),
            temporary: r.temporary,
            by_interrupt: r.created_by_interrupt,
            unload: r.allows_unloading,
        }
    }
    fn space_place(&self, name: &str) -> sky::LocationId {
        self.names.locations.find(name).map_or(sky::LocationId::NONE, |i| sky::LocationId(i as u16))
    }
    fn space_waits(&mut self, list: &[WaitCondition<'_>], circuits: &mut Vec<tp_circuit::Condition>) -> Vec<sky::Wait> {
        let mut out = vec![];
        for w in list {
            let cond = self.space_wait(w, circuits).unwrap_or_else(|| {
                let what = format!("wait conditions of platforms that never hold: {}", w.kind.as_deref().unwrap_or("?"));
                self.summary.wait(what);
                // A blank condition is never true.
                circuits.push(Default::default());
                Cond::Circuit(circuits.len() as u32 - 1)
            });
            out.push(sky::Wait { or: w.compare_type == Some(Join::Or), cond });
        }
        out
    }
    fn space_wait(&self, w: &WaitCondition<'_>, circuits: &mut Vec<tp_circuit::Condition>) -> Option<Cond> {
        let ticks = w.ticks.unwrap_or(0).min(u32::MAX as u64) as u32;
        let first = || w.condition.as_ref()?.first_signal;
        let goods = || match first()? {
            Signal { id: SignalId::Item(item), quality, .. } => Some(Goods::new(item, quality.unwrap_or(self.names.normal))),
            _ => None,
        };
        // Comparison and number of a condition against a constant.
        let test = || {
            let c = w.condition.as_ref().filter(|c| c.second_signal.is_none())?;
            let cmp = match c.comparator.unwrap_or(Comparator::Lt) {
                Comparator::Lt => sky::Cmp::Lt,
                Comparator::Le => sky::Cmp::Le,
                Comparator::Eq => sky::Cmp::Eq,
                Comparator::Ge => sky::Cmp::Ge,
                Comparator::Gt => sky::Cmp::Gt,
                Comparator::Ne => sky::Cmp::Ne,
                Comparator::Other => return None,
            };
            Some((cmp, c.constant.unwrap_or(0).clamp(i32::MIN as i64, i32::MAX as i64) as i32))
        };
        let station = || w.station.as_deref().map(|n| self.space_place(n)).filter(|l| l.is_some());
        Some(match w.kind.as_deref()? {
            "time" => Cond::Time(ticks),
            "inactivity" => Cond::Inactivity(ticks),
            "damage_taken" => Cond::Damage(f2i(w.damage.unwrap_or(0.0)).clamp(0, u32::MAX as i64) as u32),
            "destination_full_or_no_path" => Cond::NoPath,
            "at_station" => Cond::At(station()?),
            "not_at_station" => Cond::NotAt(station()?),
            "request_satisfied" => Cond::Request(goods()?),
            "request_not_satisfied" => Cond::NoRequest(goods()?),
            "all_requests_satisfied" => Cond::AllRequests,
            "any_request_not_satisfied" => Cond::AnyRequestShort,
            "any_request_zero" => Cond::AnyRequestZero,
            "any_planet_import_zero" => Cond::AnyImportZero(w.planet.map_or(sky::LocationId::NONE, place)),
            "full" => Cond::Full,
            "empty" => Cond::Empty,
            "not_empty" => Cond::NotEmpty,
            "item_count" => {
                let ((cmp, count), key) = (test()?, goods()?);
                Cond::Items { key, cmp, count }
            }
            "fluid_count" => match (first()?.id, test()?) {
                (SignalId::Fluid(fluid), (cmp, count)) => Cond::Fluid { fluid, cmp, count },
                _ => return None,
            },
            "passenger_present" => Cond::Passenger,
            "passenger_not_present" => Cond::NoPassenger,
            "robots_inactive" => Cond::RobotsIdle,
            "circuit" => {
                circuits.push(self.test(w.condition.as_ref()?));
                Cond::Circuit(circuits.len() as u32 - 1)
            }
            _ => return None,
        })
    }

    // --- entities -------------------------------------------------------------

    /// Takes asteroids, pods and rockets: none of them is an entity here.
    pub(super) fn space_place_entity(&mut self, p: &Placement) -> bool {
        self.space.asteroid = None;
        self.space.aloft = matches!(self.kind(), "cargo-pod" | "rocket-silo-rocket");
        if self.space.aloft {
            // A standing one is its silo's; those in flight come as `pod`.
            *self.summary.live.entry("Rocket or pod".into()).or_default() += 1;
            return true;
        }
        let kind = self.names.protos.space.asteroid_kind(p.proto);
        let Some(kind) = kind.filter(|_| self.space.here.is_some()) else { return false };
        self.space.asteroid = Some((kind, p.pos, Velocity::default(), p.health));
        true
    }
    pub(super) fn space_movement(&mut self, v: &Velocity) -> bool {
        self.space.asteroid.as_mut().map(|a| a.2 = v.clone()).is_some()
    }
    /// The end of what is told of an entity of space travel.
    pub(super) fn space_special(&mut self, e: &Entity<'_>) -> bool {
        let Class::Space(s) = &e.class else { return false };
        if let (Some((kind, pos, v, health)), Some(p)) = (self.space.asteroid.take(), self.space.here) {
            let left = health.map(|h| f2i(h + 0.999).max(1) as u32);
            let made = self.b.asteroid(p, kind, pos, velocity(&v), left);
            let rows = if made.is_some() { &mut self.summary.live } else { &mut self.summary.refused };
            *rows.entry("Asteroid".into()).or_default() += 1;
            return true;
        }
        if s.request_missing_construction_materials && self.names.protos.space.docks.contains_key(&self.cur.proto) {
            self.summary.wait("hubs that ask for what their ghosts lack: as of now");
        }
        self.cur.id.is_some() || self.space.aloft
    }

    fn is_silo(&self) -> bool {
        self.names.protos.space.silos.contains_key(&self.cur.proto)
    }
    fn space_role(&self, inv: &str) -> Option<InvRole> {
        self.cur.id?;
        Some(match inv {
            "hub_main" | "cargo_landing_pad_main" | "asteroid_collector_output" => role::MAIN,
            "hub_trash" | "cargo_landing_pad_trash" | "rocket_silo_trash" => role::TRASH,
            "rocket_silo_rocket" | "rocket_silo_attached_cargo_unit" => role::CARGO,
            _ => return None,
        })
    }
    pub(super) fn space_inventory(&mut self, inv: &Inventory<'_>) -> bool {
        let (Some(id), Some(r)) = (self.cur.id, self.space_role(&inv.name)) else { return self.space.aloft };
        self.space.bars.extend(inv.bar.map(|b| (id, r, (b - 1).min(u16::MAX as u32) as u16)));
        self.space.filters.extend(inv.filters.iter().map(|f| (id, r, (f.slot - 1) as u16, f.filter.item, f.filter.quality)));
        true
    }
    pub(super) fn space_stack(&mut self, inv: &Inventory<'_>, row: &ItemRow<'_>) -> bool {
        let (Some(id), Some(r)) = (self.cur.id, self.space_role(&inv.name)) else {
            // What is in a standing pod its silo lists as well, and what is in
            // one that flies comes with `pod`.
            return self.space.aloft;
        };
        // A rocket's cargo is listed in two parts, here it has one.
        let slot = match r {
            role::CARGO => self.space.held.iter().rev().take_while(|h| h.0 == id).filter(|h| h.1 == r).count() as u16,
            _ => u16::try_from(row.lead - 1).unwrap_or(u16::MAX),
        };
        self.space.held.push((id, r, slot, row.stack()));
        if row.extra.is_some() {
            self.summary.wait("stack details (wear, partial magazines, contents)");
        }
        true
    }

    pub(super) fn space_filters(&mut self, filters: &[SlotFilter]) -> bool {
        let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Collector) else { return false };
        let chunks: Vec<_> = filters
            .iter()
            .filter_map(|f| match f.what {
                FilterTarget::AsteroidChunk(c) => Some(c),
                _ => None,
            })
            .collect();
        self.b.collector_filter(id, &chunks);
        true
    }

    /// Takes the logistic points of hubs and landing pads.
    pub(super) fn space_point(&mut self, p: &LogisticPoint<'_>) -> bool {
        let Some(id) = self.cur.id.filter(|_| self.names.protos.space.docks.contains_key(&self.cur.proto)) else {
            // A silo's requests are its own, made from what is lacking above.
            return self.is_silo();
        };
        // That it hands things out follows from what it is.
        if p.mode != Some(LogisticMode::Requester) {
            return true;
        }
        if !p.enabled {
            self.summary.wait("request points switched off");
        }
        let sections = p.sections.iter().map(|s| self.space_section(s)).collect();
        self.b.space_requests(id, sections);
        true
    }
    fn space_section(&mut self, s: &Section<'_>) -> SpaceSection {
        if s.kind == Some(SectionKind::Circuit) {
            self.summary.wait("request sections filled by something else");
        }
        let mut requests = vec![];
        for f in &s.filters {
            // An empty slot has no value, and nothing is asked for with none.
            let (Some(v), Some(min)) = (&f.value, f.min.filter(|n| *n > 0)) else { continue };
            match (v.id, v.comparator) {
                (SignalId::Item(item), None | Some(Comparator::Eq)) => {
                    let key = Goods::new(item, v.quality.unwrap_or(self.names.normal));
                    let from = f.import_from.map_or(sky::LocationId::NONE, place);
                    let amount = |n: i64| n.clamp(0, u32::MAX as i64) as u32;
                    let least = amount(f.minimum_delivery_count.unwrap_or(0));
                    requests.push(sky::Request { min: least, ..sky::Request::from_planet(key, amount(min), from) });
                }
                _ => self.summary.wait("requests for a range of qualities"),
            }
        }
        SpaceSection {
            active: s.active,
            multiplier: fixed(s.multiplier, TIMES_ONE as f64).clamp(0, u32::MAX as i64) as u32,
            group: s.group.as_deref().unwrap_or("").into(),
            requests,
        }
    }

    pub(super) fn space_crafter(&mut self, id: EntityId, s: &CraftState) {
        if self.is_silo() {
            self.space.silos.push((id, SiloSetup { parts: s.rocket_parts, rocket: s.rocket_up, automatic: s.automatic }));
        }
    }

    pub(super) fn space_rules(&mut self, r: &Rules) {
        if let Some(a) = r.asteroids.as_ref().filter(|a| a.spawning_rate != 1.0) {
            self.b.asteroid_rate(fixed(a.spawning_rate, 65_536.0).clamp(0, u32::MAX as i64) as u32);
        }
    }

    // --- pods -----------------------------------------------------------------

    pub(super) fn space_pod(&mut self, p: &Pod<'_>) {
        if !p.in_flight {
            return;
        }
        let to = match &p.destination {
            Some(d) => match d.kind {
                Some(CargoGoal::Station) => d.station.and_then(Ref::unit).map_or(Goal::Nowhere, Goal::Unit),
                Some(CargoGoal::Platform) => d.space_platform.map_or(Goal::Nowhere, Goal::Platform),
                Some(CargoGoal::Surface) => d.surface.map_or(Goal::Nowhere, |s| Goal::Ground(s, d.position.unwrap_or_default())),
                // Into orbit, for good.
                _ => Goal::Nowhere,
            },
            None => Goal::Nowhere,
        };
        self.space.pods.push(Flight {
            from: p.origin,
            to,
            surface: p.surface,
            state: p.state.as_deref().unwrap_or("").into(),
            tick: p.procession_tick.clamp(0, u32::MAX as i64) as u32,
            cargo: p.contents.iter().map(|r| r.stack()).collect(),
        });
    }

    /// Needs `units` sorted.
    pub(super) fn finish_space(&mut self) {
        let t = std::mem::take(&mut self.space);
        t.bars.into_iter().for_each(|(id, r, bar)| self.b.bar(id, r, bar));
        t.filters.into_iter().for_each(|(id, r, slot, item, q)| self.b.filter(id, r, slot, item, q));
        for (id, r, slot, st) in t.held {
            if self.b.slot(id, r, slot, st) {
                self.summary.items("hubs, landing pads, rockets, collectors", st.count);
            } else {
                self.summary.wait_items("hubs, landing pads and rockets without the slot", st.count);
            }
        }
        for (id, s) in t.silos {
            self.b.silo(id, s);
        }
        for a in t.awaited.into_values() {
            self.summary.wait(format!("platforms whose surface is missing: {}", a.setup.name));
        }
        for f in t.pods {
            let n = f.cargo.iter().map(|s| s.count).sum();
            let made = self.space_flight(&f, &t.platforms).and_then(|p| self.b.pod(&p));
            if made.is_some() {
                self.summary.items("cargo pods in flight", n);
            } else {
                self.summary.wait("cargo pods in flight with no way to be found");
                self.summary.wait_items("cargo pods in flight", n);
            }
        }
        self.space.platforms = t.platforms;
    }

    fn space_flight(&self, f: &Flight, platforms: &BTreeMap<u32, PlatformId>) -> Option<PodSetup> {
        let ground = |surface: u32, pos: Pos| {
            let s = self.surfaces.iter().find(|s| s.0 == surface)?.1;
            Some(PodEnd::Ground { location: self.b.planet_of(s)?, pos })
        };
        // The one that has a hub is known by it.
        let to = match f.to {
            Goal::Unit(u) => PodEnd::Entity(find(&self.units, u)?),
            Goal::Platform(i) => PodEnd::Platform(*platforms.get(&i)?),
            Goal::Ground(s, pos) => ground(s, pos)?,
            Goal::Nowhere => return None,
        };
        let from = f.from.and_then(Ref::unit).and_then(|u| find(&self.units, u)).map(PodEnd::Entity);
        // Where it came from may be gone; it is somewhere on its way then.
        let from = from.or_else(|| ground(f.surface, Pos::default())).unwrap_or(to);
        let t = &self.names.protos.space.tuning;
        let is_up = |e: PodEnd| match e {
            PodEnd::Platform(_) => true,
            PodEnd::Entity(id) => self.b.info(id).is_some_and(|i| self.names.protos.space.docks.get(&i.proto).is_some_and(|d| d.hub)),
            PodEnd::Ground { .. } => false,
        };
        let whole = match (is_up(from), is_up(to)) {
            (true, true) => t.pod_across,
            (true, false) => t.pod_down,
            _ => t.pod_up,
        };
        // The source has no time of arrival. VERIFY: the ascent is the longer
        // part of the way up; half of the way is taken for each part.
        let left = if f.state == "ascending" { whole } else { whole / 2 };
        Some(PodSetup { from, to, cargo: f.cargo.clone(), left: left.saturating_sub(f.tick).max(1) })
    }
}
