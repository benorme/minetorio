//! What the renderer and the GUI read about platforms. Nothing here allocates
//! but the schedule (`World::platform_schedule`).

use crate::entity::Class;
use crate::proto::EntityData;
use crate::space::SpaceSection;
use crate::space_docks::{rocket, thrust_of};
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_space::{AsteroidView, Key, LocationId, PlatformId, PlatformView, PodId, PodView, Space};

/// A platform with what the world knows of it.
#[derive(Clone, Copy, Debug)]
pub struct PlatformInfo<'a> {
    /// State, place on its route, speed, mass, current record and the like.
    pub view: PlatformView,
    pub name: &'a str,
    /// `NONE` until it is founded.
    pub hub: EntityId,
    /// Surface properties where it is; the first is solar power in 1/65536.
    pub properties: &'a [i64],
    /// Part of the present route behind it, in 1/2^32; zero at a location.
    pub progress: u64,
    /// Where it is bound for on the present route, or where it is.
    pub ahead: LocationId,
    /// What its thrusters could give at the moment.
    pub thrust: u64,
}

#[derive(Clone, Copy, Debug)]
pub struct DockView<'a> {
    pub hub: bool,
    /// `NONE` for a landing pad.
    pub platform: PlatformId,
    /// `NONE` for a hub under way, and for a pad on a surface that is no place.
    pub location: LocationId,
    pub sections: &'a [SpaceSection],
    /// Arrived, but without room so far.
    pub waiting: &'a [(Key, u32)],
    /// Of a hub: there is a landing pad of its side where it is.
    pub pad: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SiloView {
    /// A constant of [`rocket`].
    pub rocket: u8,
    /// While one is raised, ticks until it is ready.
    pub ready_in: u32,
    /// Towards the next one, and what one takes.
    pub parts: u32,
    pub need: u32,
    pub automatic: bool,
    /// What an automatic one is to bring, `Key::NONE` for nothing.
    pub task: Key,
    pub location: LocationId,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CollectorView {
    pub arms: u32,
    pub arms_out: u32,
    /// A bit per asteroid kind its filter lets through.
    pub kinds: u64,
    pub centre: Pos,
    pub reach: u32,
}

impl World {
    /// The crate's own state, for counters and what is not here.
    pub fn space(&self) -> &Space {
        &self.space.core
    }
    pub fn platforms(&self) -> impl Iterator<Item = PlatformInfo<'_>> + '_ {
        (0..self.space.platforms.len() as u32).filter_map(|p| self.platform(PlatformId(p)))
    }
    pub fn platform(&self, p: PlatformId) -> Option<PlatformInfo<'_>> {
        let view = self.space.core.platform(p)?;
        let row = &self.space.platforms[p.idx()];
        let (progress, ahead) = match view.place {
            tp_space::Place::At(l) => (0, l),
            tp_space::Place::On { route, pos, forward, .. } => {
                let r = self.space.core.route(route)?;
                let part = pos as u64 / r.length as u64;
                if forward { (part, r.to) } else { ((1 << 32) - part, r.from) }
            }
        };
        let thrusters = row.thrusters.iter().filter_map(|&t| self.ents.locate(t)).map(|(_, i)| &self.space.thrusters[i]);
        let thrust = thrusters.map(|t| thrust_of(t, &self.pipes, &self.protos, &self.ents).1).sum();
        Some(PlatformInfo { view, name: &row.name, hub: row.hub, properties: &row.properties, progress, ahead, thrust })
    }
    /// The platform a surface is.
    pub fn platform_on(&self, s: SurfaceId) -> Option<PlatformId> {
        self.space.platform_on(s)
    }
    /// The place a surface on the ground is.
    pub fn planet_of(&self, s: SurfaceId) -> Option<LocationId> {
        self.space.place_of(s)
    }

    /// Asteroids of a platform's surface that touch `r`, where they are after
    /// the last tick. Their velocity is their own: while the platform travels
    /// they pass it by as well.
    pub fn visit_asteroids(&self, s: SurfaceId, r: TileRect, f: impl FnMut(AsteroidView)) {
        if let Some(p) = self.space.platform_on(s) {
            let (a, b) = (Pos::new(r.x0 * FX, r.y0 * FX), Pos::new((r.x0 + r.w) * FX, (r.y0 + r.h) * FX));
            self.space.core.asteroids_in(p, a, b).for_each(f);
        }
    }

    /// Pods in flight, with the entities at both ends. Times are world ticks.
    pub fn pods(&self) -> impl Iterator<Item = (PodView, [EntityId; 2])> + '_ {
        self.space.core.pods().map(|p| {
            let world = |t: Tick| t.saturating_sub(crate::space::EPOCH);
            let ends = [self.end_entity(p.from), self.end_entity(p.to)];
            (PodView { depart: world(p.depart), arrive: world(p.arrive), ..p }, ends)
        })
    }
    pub fn pod_cargo(&self, p: PodId) -> &[(Key, u32)] {
        self.space.core.pod_cargo(p)
    }

    /// Of a hub or landing pad. Its slots are those of any chest.
    pub fn dock_view(&self, id: EntityId) -> Option<DockView<'_>> {
        let d = &self.space.docks[self.dock_row(id)?];
        let platform = self.hub_platform(id).unwrap_or_default();
        let location = match self.space.core.platform(platform).map(|v| v.place) {
            Some(tp_space::Place::At(l)) => l,
            Some(_) => LocationId::NONE,
            None => self.silo_place(id).unwrap_or_default(),
        };
        Some(DockView { hub: d.hub, platform, location, sections: &d.sections, waiting: &d.waiting, pad: self.pad_below(id).is_some() })
    }

    /// The rocket's side of a silo; see also `crafter_view` and `role::CARGO`.
    pub fn silo_view(&self, id: EntityId) -> Option<SiloView> {
        let s = &self.space.silos[self.silo_row(id)?];
        Some(SiloView {
            rocket: s.rocket,
            ready_in: if s.rocket == rocket::RAISING { s.due.saturating_sub(self.now) as u32 } else { 0 },
            parts: s.parts,
            need: s.need,
            automatic: s.automatic,
            task: s.task,
            location: self.silo_place(id).unwrap_or_default(),
        })
    }

    pub fn collector_view(&self, id: EntityId) -> Option<CollectorView> {
        let Some((Class::Collector, i)) = self.ents.locate(id) else { return None };
        let (r, info) = (&self.space.collectors[i], self.ents.info(id)?);
        let EntityData::Collector { c } = &self.protos.entities[info.proto.idx()].data else { return None };
        let at = crate::inserter::turned(c.centre, info.dir);
        let centre = Pos::new(info.pos.x + at.x, info.pos.y + at.y);
        Some(CollectorView { arms: r.arms, arms_out: r.out, kinds: r.kinds, centre, reach: c.reach })
    }

    /// Part of its rated fluid a thruster burnt in the last tick, in 1/65536.
    pub fn thruster_level(&self, id: EntityId) -> Option<u32> {
        let Some((Class::Thruster, i)) = self.ents.locate(id) else { return None };
        let t = &self.space.thrusters[i];
        let info = self.ents.info(id)?;
        let EntityData::Thruster { high, .. } = &self.protos.entities[info.proto.idx()].data else { return None };
        let rated = crate::plumbing::by_quality(high.usage, &self.protos.qualities[info.quality.idx()]).max(1);
        let last = t.at + 1 == self.now;
        Some(if last { (t.burnt as u128 * 65536 / rated as u128).min(65536) as u32 } else { 0 })
    }
}
