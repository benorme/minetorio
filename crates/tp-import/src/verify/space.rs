//! Platforms with all that is on and around them, silos, landing pads, pods and
//! the map of space against the bundle.

use super::*;
use crate::load::space::{velocity, whereabouts};
use tp_sim::rocket;
use tp_space as sky;

/// Platforms wait for their world's first tick.
struct Given {
    unit: Option<u64>,
    state: Option<PlatformState>,
    name: String,
}
#[derive(Default)]
pub(super) struct Seen {
    platforms: Vec<Given>,
    /// Asteroids by surface of the source.
    asteroids: BTreeMap<u32, usize>,
    /// Fluid in the tanks of thrusters by surface and box, units: theirs, ours.
    tanks: BTreeMap<(SurfaceId, usize), [f64; 2]>,
}

fn round(v: f64) -> i64 {
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 })
}

/// The world's inventory for one of those that only space travel has.
pub(super) fn inventory(name: &str) -> Option<u8> {
    Some(match name {
        "hub_main" | "cargo_landing_pad_main" | "asteroid_collector_output" => role::MAIN,
        "hub_trash" | "cargo_landing_pad_trash" | "rocket_silo_trash" => role::TRASH,
        "rocket_silo_rocket" => role::CARGO,
        _ => return None,
    })
}

impl Check<'_> {
    /// Silos and docks ask in ways of their own.
    pub(super) fn space_asks(&self, id: EntityId) -> bool {
        self.to.world.dock_view(id).is_some() || self.to.world.silo_view(id).is_some()
    }

    /// Whether there is such an asteroid.
    fn asteroid(&self, s: SurfaceId, kind: Option<sky::KindId>, pos: Pos, v: (i32, i32)) -> bool {
        let w = &self.to.world;
        let Some(p) = w.platform_on(s) else { return false };
        let same = |a: sky::AsteroidView| Some(a.kind) == kind && a.pos == pos && a.velocity == v;
        w.space().asteroids(p).any(same)
    }
    fn surface(&self, index: u32) -> SurfaceId {
        self.to.surfaces.iter().find(|s| s.0 == index).map_or(SurfaceId::NONE, |s| s.1)
    }

    /// True if the entity is none in the world.
    pub(super) fn space_entity(&mut self, unit: u64, e: &Entity<'_>, body: &Body<'_>, surface: u32) -> bool {
        let w = &self.to.world;
        let space = &w.protos().space;
        if matches!(self.names.types.name(self.names.type_of(e.proto).0), "cargo-pod" | "rocket-silo-rocket") {
            return true;
        }
        if let Class::Space(s) = &e.class {
            let kind = space.asteroid_kind(e.proto);
            if kind.is_some() {
                let v = s.movement.as_ref().map_or((0, 0), velocity);
                let there = self.asteroid(self.surface(surface), kind, e.pos, v);
                self.out.check("asteroid in its place, at its speed", there, || unit.to_string());
                *self.space.asteroids.entry(surface).or_default() += 1;
                return true;
            }
        }
        let Some(id) = self.to.entity(unit) else { return false };
        for inv in &body.inventories {
            let Some(slots) = inventory(&inv.name).and_then(|r| w.slots(id, r)) else { continue };
            let mut sum: BTreeMap<(ItemId, QualityId), [i64; 2]> = BTreeMap::new();
            // A rocket's cargo comes in two parts, of which one is empty.
            inv.slots.iter().for_each(|s| sum.entry((s.item, s.quality)).or_default()[0] += s.count as i64);
            slots.iter().filter(|s| s.count > 0).for_each(|s| sum.entry((s.item, s.quality)).or_default()[1] += s.count as i64);
            let same = sum.values().all(|n| n[0] == n[1]);
            self.out.check("cargo item by item", same, || format!("{:?}, {} of {unit}", sum, &*inv.name));
            if inventory(&inv.name) != Some(role::CARGO) {
                let n = slots.len();
                self.out.check("slots of hubs, pads and collectors", n == inv.size as usize, || format!("{n} instead of {}, {} of {unit}", inv.size, &*inv.name));
            }
        }
        if let (Class::Crafter(c), Some(v)) = (&e.class, w.silo_view(id)) {
            let ready = c.rocket_silo_status.as_deref() == Some("rocket_ready");
            let same = (v.rocket == rocket::READY) == ready && v.parts == c.rocket_parts.unwrap_or(0) && v.automatic == c.use_transitional_requests;
            self.out.check("silo: rocket, parts, automatic or not", same, || format!("{v:?}, silo {unit}"));
            if let Some(s) = &c.silo {
                self.out.check("silo: parts a rocket takes", v.need == s.parts_required, || format!("{} instead of {}, silo {unit}", v.need, s.parts_required));
                self.out.check("silo: ready to launch", (v.rocket == rocket::READY) == s.launch_ready, || format!("{v:?}, silo {unit}"));
            }
            self.out.check("silo stands on a known place", v.location.is_some(), || unit.to_string());
        }
        if self.names.types.name(self.names.type_of(e.proto).0) == "thruster" {
            let at = w.entities().info(id).map_or(SurfaceId::NONE, |i| i.surface);
            for f in &body.fluids {
                let b = f.index as usize - 1;
                let ours = w.fluid_view(id, b);
                let kind = ours.is_some_and(|v| v.fluid == f.name || f.name.is_none());
                self.out.check("fluid in a thruster", kind, || format!("{ours:?}, thruster {unit}"));
                let sum = self.space.tanks.entry((at, b)).or_default();
                sum[0] += f.amount;
                sum[1] += ours.map_or(0.0, |v| v.amount as f64 / 65_536.0);
            }
        }
        false
    }

    pub(super) fn platform(&mut self, p: &Platform<'_>) {
        let w = &self.to.world;
        let hub = p.hub.and_then(|h| h.unit());
        self.space.platforms.push(Given { unit: hub, state: p.state, name: p.name.to_string() });
        let on = p.surface.map_or(SurfaceId::NONE, |s| self.surface(s));
        let ours = w.platform_on(on).and_then(|p| w.platform(p));
        self.out.check("platform", ours.is_some(), || p.name.to_string());
        let Some(i) = ours else { return };
        let v = &i.view;
        let named = i.name == &*p.name && v.force == p.force && v.paused == p.paused;
        self.out.check("platform: name, force, paused or not", named, || format!("{v:?}, {}", &*p.name));
        self.out.check("platform: hub", hub.and_then(|h| self.to.entity(h)).unwrap_or_default() == i.hub, || p.name.to_string());
        self.out.check("platform: weight", v.mass as i64 == round(p.weight), || format!("{} instead of {}, {}", v.mass, p.weight, &*p.name));
        let there = whereabouts(self.names, p);
        self.out.check("platform: place", v.place == there, || format!("{:?} instead of {there:?}, {}", v.place, &*p.name));
        // Told apart from how it was read: kilometres, and part of the way.
        let (km, speed) = match v.place {
            sky::Place::On { pos, speed, .. } => (Some(pos as f64 / 4_294_967_296.0), speed as f64 / 4_294_967_296.0),
            sky::Place::At(_) => (None, 0.0),
        };
        let near = |a: Option<f64>, b: Option<f64>| match (a, b) {
            (Some(a), Some(b)) => (a - b).abs() < 1e-3,
            // Without `travel` there is nothing to compare with.
            (a, None) => a.is_none() || p.travel.is_none(),
            (None, Some(_)) => false,
        };
        let way = p.travel.as_ref().and_then(|t| t.from_start);
        self.out.check("platform: way behind it", near(km, way), || format!("{km:?} instead of {way:?} km, {}", &*p.name));
        self.out.check("platform: speed", (speed - p.speed).abs() < 1e-6, || format!("{speed} instead of {}, {}", p.speed, &*p.name));
        self.out.check("platform: trips", v.trips as u64 == p.completed_trips, || format!("{}, {}", v.trips, &*p.name));
        if let Some(t) = p.travel.as_ref().filter(|t| t.connection_length.is_some()) {
            let bound = i.ahead.0 == t.next_location.0;
            self.out.check("platform: bound for", bound, || format!("{:?}, {}", i.ahead, &*p.name));
        }
        let ours = w.platform_schedule(v.id).unwrap_or_default().schedule;
        if let Some(s) = &p.schedule {
            let to = |r: &ScheduleRecord<'_>| r.station.as_deref().and_then(|n| self.names.locations.find(n)).map_or(u16::MAX, |l| l as u16);
            let theirs: Vec<_> = s.records.iter().map(|r| (to(r), r.wait_conditions.len())).collect();
            let mine: Vec<_> = ours.records.iter().map(|r| (r.to.0, r.wait.len())).collect();
            let same = theirs == mine && ours.interrupts.len() == s.interrupts.len();
            self.out.check("platform: schedule", same, || format!("{mine:?} instead of {theirs:?}, {}", &*p.name));
            let current = s.records.is_empty() || v.current + 1 == s.current;
            self.out.check("platform: current record", current, || format!("{} instead of {}, {}", v.current + 1, s.current, &*p.name));
        }
        for c in &p.asteroid_chunks {
            let there = self.asteroid(on, w.protos().space.chunk_kind(c.name), c.position, velocity(&c.movement));
            self.out.check("asteroid chunk in its place, at its speed", there, || format!("{:?}, {}", c.position, &*p.name));
        }
        // Entities come before platforms.
        let want = p.asteroid_chunks.len() + p.surface.and_then(|s| self.space.asteroids.get(&s)).copied().unwrap_or(0);
        let have = w.space().asteroids(v.id).count();
        self.out.check("platform: number of asteroids", want == have, || format!("{have} instead of {want}, {}", &*p.name));
    }

    pub(super) fn pod(&mut self, p: &Pod<'_>) {
        let w = &self.to.world;
        let from = p.origin.and_then(|o| self.to.entity(o.unit()?));
        if !p.in_flight {
            let ready = from.and_then(|s| w.silo_view(s)).is_some_and(|s| s.rocket == rocket::READY);
            self.out.check("pod waiting on a rocket", ready, || p.id.to_string());
            return;
        }
        let mut want: Vec<_> = p.contents.iter().map(|r| (sky::Key::new(r.item, r.quality), r.count)).collect();
        want.sort_unstable();
        let same = |(v, ends): (sky::PodView, [EntityId; 2])| {
            let mut have = w.pod_cargo(v.id).to_vec();
            have.sort_unstable();
            have == want && from.is_none_or(|f| f == ends[0])
        };
        self.out.check("pod in flight with its cargo", w.pods().any(same), || p.id.to_string());
    }

    pub(super) fn space_requests(&mut self, r: &LocationRequests<'_>) {
        type Wants = BTreeMap<(u16, ItemId, QualityId), i64>;
        let w = &self.to.world;
        let ours = self.to.entity(r.id).and_then(|id| w.dock_view(id));
        let mut want = Wants::new();
        for (from, list) in r.from.iter() {
            let at = if let Origin::Location(l) = from { l.0 } else { u16::MAX };
            for x in list.iter().filter(|x| x.min.unwrap_or(0.0) > 0.0) {
                *want.entry((at, x.name, x.quality)).or_default() += round(x.min.unwrap_or(0.0));
            }
        }
        let mut have = Wants::new();
        for s in ours.iter().flat_map(|d| d.sections).filter(|s| s.active) {
            for x in &s.requests {
                let n = (x.count as u64 * s.multiplier as u64).div_ceil(65_536) as i64;
                *have.entry((x.from.0, x.key.item(), x.key.quality())).or_default() += n;
            }
        }
        self.out.check("requests by location", want == have, || format!("{have:?} instead of {want:?}, {}", r.id));
    }

    /// The map as the running game had it against the prototypes.
    pub(super) fn space_map(&mut self, m: &SpaceMap<'_>) {
        let space = &self.to.world.protos().space;
        for (l, x) in m.locations.iter() {
            let ours = space.locations.get(l.idx());
            let same = ours.is_some_and(|o| {
                let sun = x.solar_power_in_space.is_none_or(|s| o.properties.first() == Some(&round(s * 655.36)));
                sun && o.fly == x.fly_condition && o.trickle.len() == x.asteroids.len()
            });
            self.out.check("place in space", same, || format!("{ours:?}, {}", self.names.locations.name(l.0)));
        }
        for (r, x) in m.connections.iter() {
            let ours = space.routes.get(r.idx());
            let points = |n: &mut dyn Iterator<Item = usize>| n.sum::<usize>();
            let same = ours.is_some_and(|o| {
                let ends = (o.from.0, o.to.0, o.length as i64) == (x.from.0, x.to.0, round(x.length));
                ends && points(&mut o.spawns.iter().map(|s| s.points.len())) == points(&mut x.asteroids.iter().map(|s| s.points.len()))
            });
            self.out.check("connection in space", same, || self.names.routes.name(r.0).to_string());
        }
        let text = m.constants.iter().find(|c| c.0 == "space_platform_acceleration_expression");
        if let Some(text) = text.and_then(|c| serde_json::from_str::<String>(c.1 .0.get()).ok()) {
            let known = crate::protos::space::motion(&text).is_some();
            self.out.check("formula of platforms' motion is known", known, || text);
        }
    }

    /// `later` is the world after its first tick, when platforms have found out
    /// what they are doing.
    pub(super) fn space(&mut self, later: &World) {
        for g in std::mem::take(&mut self.space.platforms) {
            let id = g.unit.and_then(|u| self.to.entity(u));
            let Some(i) = id.and_then(|h| later.platforms().find(|p| p.hub == h)) else { continue };
            use PlatformState as Theirs;
            use sky::State::*;
            let ours = i.view.state;
            let same = match g.state {
                Some(Theirs::Paused) => ours == Paused,
                Some(Theirs::WaitingAtStation) => ours == Waiting,
                Some(Theirs::WaitingForDeparture) => matches!(ours, NoThrust | Leaving),
                Some(Theirs::OnThePath) => ours == OnPath,
                Some(Theirs::NoSchedule) => ours == NoSchedule,
                Some(Theirs::NoPath) => ours == NoPath,
                _ => matches!(ours, StarterWanted | StarterRequested | StarterOnWay),
            };
            self.out.check("platform: state", same, || format!("{ours:?} instead of {:?}, {}", g.state, g.name));
        }
        for ((s, b), [want, have]) in std::mem::take(&mut self.space.tanks) {
            let near = (want - have).abs() <= want * 0.01 + 0.01;
            self.out.check("fluid in all thrusters of a platform", near, || format!("{have:.2} instead of {want:.2}, box {b}, surface {}", s.0));
        }
    }
}
