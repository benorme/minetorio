//! `WorldBuilder` methods for platforms, silos and what flies between them.
//!
//! Locations, routes and asteroid kinds are in `Prototypes::space`, so ids of
//! `tp_space` are known from there. Order: surfaces with their tiles, then
//! [`WorldBuilder::planet`] and [`WorldBuilder::platform`], then entities like
//! any others (hub, bays, landing pads, silos, thrusters, collectors), then what
//! is in them:
//!
//! - hub and landing pad: `slot` with `role::MAIN` once all bays are placed, and
//!   `role::TRASH`;
//! - silo: the machine's own inventories, `craft` and `role::CARGO` for what is in
//!   the rocket, and [`WorldBuilder::silo`];
//! - collector: `slot` with `role::MAIN` and [`WorldBuilder::collector_filter`];
//! - thruster: its two boxes with `segment` or `box_contents`.
//!
//! A hub on a surface that is no platform yet joins when it becomes one.

use crate::action::Reject;
use crate::build::WorldBuilder;
use crate::proto::AsteroidChunkId;
use crate::space::{PlatformSchedule, SpaceSection};
use crate::space_docks::rocket;
use crate::world::World;
use tp_base::*;
use tp_space::{AsteroidId, End, History, Key, KindId as AsteroidKind, LocationId, PadId, Place, PlatformId, PodId, Stage};

/// A platform as an export describes it.
#[derive(Clone, Debug)]
pub struct PlatformSetup {
    pub surface: SurfaceId,
    pub force: ForceId,
    pub name: String,
    /// `Stage::Built` once it has a hub.
    pub stage: Stage,
    /// At a location, or on a route with its position and speed.
    pub place: Place,
    pub paused: bool,
    pub schedule: PlatformSchedule,
    /// The current record, from zero.
    pub current: u32,
    /// What it has been through; `last` may stay `NONE`.
    pub history: History,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct SiloSetup {
    /// Rocket parts at hand, those of a rocket that already stands apart.
    pub parts: u32,
    /// A rocket stands ready.
    pub rocket: bool,
    /// It asks for what platforms overhead lack.
    pub automatic: bool,
}

/// One end of a pod's way, by entity.
#[derive(Clone, Copy, Debug)]
pub enum PodEnd {
    /// A silo, hub or landing pad.
    Entity(EntityId),
    /// A platform without a hub yet.
    Platform(PlatformId),
    Ground { location: LocationId, pos: Pos },
}

#[derive(Clone, Debug)]
pub struct PodSetup {
    pub from: PodEnd,
    pub to: PodEnd,
    pub cargo: Vec<ItemStack>,
    /// Ticks until it lands.
    pub left: u32,
}

/// Kept back until `finish`.
#[derive(Default)]
pub(crate) struct Pending {
    silos: Vec<(EntityId, SiloSetup)>,
}

impl WorldBuilder {
    /// Say which place a surface on the ground is.
    pub fn planet(&mut self, surface: SurfaceId, at: LocationId) -> bool {
        let ok = self.w.set_planet(surface, at).is_ok();
        self.count(ok);
        ok
    }

    /// The place a surface on the ground was said to be.
    pub fn planet_of(&self, surface: SurfaceId) -> Option<LocationId> {
        self.w.planet_of(surface)
    }

    /// Make a surface a platform. Everything electric on it is on one network
    /// of its own, without poles.
    pub fn platform(&mut self, p: &PlatformSetup) -> Result<PlatformId, Reject> {
        let id = self.w.add_platform(p.surface, p.force, &p.name, p.stage, p.place, p.paused)?;
        self.w.set_platform_schedule(id, p.schedule.clone(), p.current)?;
        if p.history != History::default() {
            self.w.space.core.set_history(id, p.history).map_err(|_| Reject::NotThere)?;
        }
        Ok(id)
    }

    /// The map's own factor on how many asteroids appear, in 1/65536.
    pub fn asteroid_rate(&mut self, times: u32) {
        let mut t = self.w.space.core.tuning();
        t.spawn_scale_q16 = times;
        self.w.space.core.set_tuning(t);
    }

    /// What a hub asks of places and platforms, or a landing pad of platforms.
    pub fn space_requests(&mut self, dock: EntityId, sections: Vec<SpaceSection>) -> bool {
        let ok = self.w.set_space_requests(dock, sections).is_ok();
        self.count(ok);
        ok
    }

    pub fn silo(&mut self, id: EntityId, s: SiloSetup) -> bool {
        let ok = self.w.silo_set_automatic(id, s.automatic).is_ok();
        self.space.silos.push((id, s));
        self.count(ok);
        ok
    }

    /// The chunks a collector takes; none for any.
    pub fn collector_filter(&mut self, id: EntityId, chunks: &[AsteroidChunkId]) -> bool {
        let ok = self.w.collector_filter(id, chunks).is_ok();
        self.count(ok);
        ok
    }

    /// An asteroid near a platform. `velocity` in 1/65536 position units per
    /// tick; `health` of `None` for a sound one. See `SpaceProtos::chunk_kind`
    /// and `asteroid_kind`.
    pub fn asteroid(&mut self, p: PlatformId, kind: AsteroidKind, pos: Pos, velocity: (i32, i32), health: Option<u32>) -> Option<AsteroidId> {
        let full = self.w.space.core.kinds().get(kind.idx()).map_or(0, |k| k.health);
        let id = self.w.space.core.add_asteroid(p, kind, pos, velocity, health.unwrap_or(full)).ok();
        self.count(id.is_some());
        id
    }

    /// A pod in flight. Both ends must have been placed.
    pub fn pod(&mut self, p: &PodSetup) -> Option<PodId> {
        let id = self.w.start_pod(p);
        self.count(id.is_some());
        id
    }

    /// After robots, the last step of `finish`.
    pub(crate) fn finish_space(&mut self) {
        let w = &mut self.w;
        for i in 0..w.space.platforms.len() as u32 {
            w.survey_platform(PlatformId(i));
        }
        let mut lost = 0;
        for (id, s) in std::mem::take(&mut self.space.silos) {
            let Some(k) = w.silo_row(id) else {
                lost += 1;
                continue;
            };
            let row = &mut w.space.silos[k];
            row.parts = s.parts;
            if s.rocket {
                row.rocket = rocket::READY;
                let _ = w.space.core.set_silo_ready(row.silo, true);
            }
            w.silo_advance(k);
        }
        // Only told, as in `finish_robots`: their first wake puts them to sleep.
        for k in 0..w.space.docks.len() {
            w.dock_report(k);
        }
        for k in 0..w.space.silos.len() {
            w.silo_wake(w.space.silos[k].id);
        }
        w.drain_space();
        w.events.retain(|e| matches!(e, crate::Event::ItemSpilled { .. }));
        self.ignored += lost;
    }
}

impl World {
    pub(crate) fn start_pod(&mut self, p: &PodSetup) -> Option<PodId> {
        let cargo: Vec<(Key, u32)> = p.cargo.iter().map(|s| (Key::new(s.item, s.quality), s.count)).collect();
        let (from, to) = (self.pod_end(p.from)?, self.pod_end(p.to)?);
        let id = self.space.core.add_pod(from, to, &cargo, 0, p.left).ok();
        self.drain_space();
        id
    }

    fn pod_end(&self, e: PodEnd) -> Option<End> {
        Some(match e {
            PodEnd::Platform(p) => End::Hub(p),
            PodEnd::Ground { location, pos } => End::Ground { location, pos },
            PodEnd::Entity(id) => {
                if let Some(p) = self.hub_platform(id) {
                    End::Hub(p)
                } else if let Some(k) = self.dock_row(id) {
                    End::Pad(PadId(self.space.docks[k].owner))
                } else {
                    End::Silo(self.space.silos[self.silo_row(id)?].silo)
                }
            }
        })
    }
}
