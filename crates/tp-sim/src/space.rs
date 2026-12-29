//! Platforms in the world (DESIGN section 21): the glue between `tp_space` and
//! surfaces, inventories, taps, wires and timers. `space_docks.rs` holds the
//! entities that take part.
//!
//! **What costs what.** [`World::stage_space`] is the last stage. While no
//! platform is under way and no timer of the crate is due it only counts the
//! tick. Hubs, landing pads and silos report their contents when something
//! wakes them, like logistic chests. A thruster is looked at only while its
//! platform travels, or when fluid comes that a platform about to leave lacks.
//!
//! **Order.** Everything that reports to the crate runs in earlier stages; the
//! crate then ticks once, and its effects are applied in the order it gave them.
//! What they wake runs in the next tick.
//!
//! **Time.** The crate's tick is the world's plus [`EPOCH`], so that imported
//! platforms can have waited since before the world began. A world's first tick
//! is 0, imported or not; the crate is made with the tick before it. So what is
//! due in crate tick `EPOCH + t` happens in the world's tick `t`.
//!
//! **Timers** share the wheel. Their events carry [`SPACE`] for an entity and
//! the crate's token, or `SILO_TOKEN` and the id of a silo, or of a
//! hub whose turrets wait for asteroids.

use crate::action::{ActionKind, Event, Reject};
use crate::entity::{Class, Entities, EntityInfo};
use crate::inventory::Inventories;
use crate::plumbing::Pipes;
use crate::proto::Prototypes;
use crate::snap::Snap;
use crate::stats::Count;
use crate::space_docks::{thrust_of, BayRow, CollectorRow, DockRow, SiloRow, ThrusterRow};
use crate::surface::{Surface, TileRect};
use crate::world::World;
use tp_base::*;
use tp_circuit::{Condition, ReaderId};
use tp_power::PoleId;
use tp_space::*;

ids!(Key, PlatformId, SiloId, PadId, CollectorId, LocationId);
foreign!(Space, Request, Schedule);

/// Stands for the space crate in timer events; no entity has this id.
pub(crate) const SPACE: EntityId = EntityId(u32::MAX - 100);
/// The crate's own tokens have less in the top two bits.
pub(crate) const SILO_TOKEN: u32 = 3 << 30;
pub(crate) const EPOCH: Tick = 1 << 32;

/// A request multiplier of one.
pub const TIMES_ONE: u32 = 1 << 16;

state_struct! {
    /// A schedule as it crosses the boundary.
    #[derive(Clone, Debug, Default, PartialEq)]
    pub struct PlatformSchedule {
        pub schedule: Schedule,
        /// `Interrupt::tag` counts these.
        pub names: Vec<String>,
        /// `Cond::Circuit` counts these. They look at the wires of the hub.
        pub conditions: Vec<Condition>,
    }
}
state_struct! {
    /// A section of what a hub or landing pad asks for.
    #[derive(Clone, Debug, PartialEq)]
    pub struct SpaceSection {
        pub active: bool,
        /// In 1/65536.
        pub multiplier: u32,
        /// For display.
        pub group: String,
        pub requests: Vec<Request>,
    }
}

state_struct! {
    /// By `PlatformId`. Rows stay when a platform is gone.
    #[derive(Clone, Debug)]
    pub(crate) struct PlatformRow {
        pub surface: SurfaceId,
        pub force: ForceId,
        pub name: String,
        /// `NONE` until it is founded.
        pub hub: EntityId,
        /// What its tiles weigh.
        pub tiles: u64,
        /// Powers everything on it.
        pub pole: PoleId,
        pub thrusters: Vec<EntityId>,
        names: Vec<String>,
        conditions: Vec<Condition>,
        /// Of those conditions that the schedule names, while the hub is wired.
        readers: Vec<(u32, ReaderId)>,
        /// Surface properties where it is.
        pub properties: Vec<i64>,
        pub watch: crate::space_guard::Watch,
    }
}

/// Everything about space that the world keeps.
#[derive(Default)]
pub struct Sky {
    pub(crate) core: Space,
    pub(crate) platforms: Vec<PlatformRow>,
    /// By surface: the place it is, or the platform.
    pub(crate) places: Vec<(LocationId, PlatformId)>,
    /// Both sorted by entity.
    pub(crate) docks: Vec<DockRow>,
    pub(crate) silos: Vec<SiloRow>,
    // Rows of classes.
    pub(crate) bays: Vec<BayRow>,
    pub(crate) thrusters: Vec<ThrusterRow>,
    pub(crate) collectors: Vec<CollectorRow>,
    /// A collector was put on another clock since power was last looked at.
    pub(crate) moved: bool,
    /// Asteroids that turrets may shoot at; see `space_guard.rs`.
    pub(crate) marks: Vec<crate::space_guard::Mark>,
    pub(crate) free_marks: Vec<u32>,
    // Scratch, empty between calls.
    pub(crate) seen: Vec<AsteroidView>,
    pub(crate) kept: Vec<(AsteroidId, u32)>,
    effects: Vec<Effect>,
    /// Where silos have to be told anew what to bring.
    pub(crate) unsettled: Vec<(LocationId, ForceId)>,
    pub(crate) needs: Vec<(Key, u32)>,
    pub(crate) burns: Vec<([tp_fluid::TapId; 2], u64)>,
}

macro_rules! saved {
    ($m:ident!($($to:tt)*)) => {
        $m!(($($to)*) core, platforms, places, docks, silos, bays, thrusters, collectors, moved, marks, free_marks)
    };
}
impl Snap for Sky {
    fn put(&self, w: &mut Writer) {
        saved!(put_columns!(self, w, Snap));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut s = Sky::default();
        saved!(get_columns!(s, r, Snap));
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        saved!(feed_columns!(self, h, Snap));
    }
}

impl Sky {
    pub(crate) fn new(p: &Prototypes) -> Sky {
        Sky { core: p.new_space(EPOCH - 1), ..Default::default() }
    }
    /// The platform a surface is, while it exists.
    #[inline]
    pub(crate) fn platform_on(&self, s: SurfaceId) -> Option<PlatformId> {
        self.places.get(s.idx()).map(|p| p.1).filter(|p| p.is_some())
    }
    /// The place a surface on the ground is.
    pub(crate) fn place_of(&self, s: SurfaceId) -> Option<LocationId> {
        self.places.get(s.idx()).map(|p| p.0).filter(|p| p.is_some())
    }
    pub(crate) fn pole_on(&self, s: SurfaceId) -> Option<PoleId> {
        self.platform_on(s).map(|p| self.platforms[p.idx()].pole)
    }
    fn set_place(&mut self, s: SurfaceId, l: LocationId, p: PlatformId) {
        if self.places.len() <= s.idx() {
            self.places.resize(s.idx() + 1, (LocationId::NONE, PlatformId::NONE));
        }
        self.places[s.idx()] = (l, p);
    }
}

// --- what the crate asks -----------------------------------------------------------

struct Outside<'a> {
    platforms: &'a [PlatformRow],
    docks: &'a [DockRow],
    thrusters: &'a [ThrusterRow],
    ents: &'a Entities,
    inv: &'a Inventories,
    pipes: &'a Pipes,
    protos: &'a Prototypes,
    wires: &'a tp_circuit::Circuits,
}

impl Outside<'_> {
    fn thrusters(&self, p: PlatformId) -> impl Iterator<Item = &ThrusterRow> + '_ {
        self.platforms[p.idx()].thrusters.iter().filter_map(|&t| self.ents.locate(t)).map(|(_, i)| &self.thrusters[i])
    }
    /// Whole units in everything the thrusters are joined to, each once.
    fn fluid(&self, p: PlatformId, fluid: FluidId) -> i64 {
        let net = &self.pipes.net;
        let segments = || self.thrusters(p).flat_map(|t| t.taps).filter(|t| t.is_some()).filter_map(|t| net.tap_segment(t));
        let firsts = segments().enumerate().filter(|&(i, s)| segments().position(|o| o == s) == Some(i));
        let held = firsts.map(|(_, s)| net.info(s)).filter(|s| s.fluid == fluid).map(|s| s.amount).sum::<u64>();
        (held / crate::proto::FLUID_ONE) as i64
    }
}

impl Query for Outside<'_> {
    fn thrust(&self, p: PlatformId) -> u64 {
        self.thrusters(p).map(|t| thrust_of(t, self.pipes, self.protos, self.ents).1).sum()
    }
    fn check(&self, p: PlatformId, cond: &Cond) -> bool {
        let row = &self.platforms[p.idx()];
        let Ok(k) = self.docks.binary_search_by_key(&row.hub, |d| d.id) else { return false };
        let inv = self.docks[k].inv;
        let slots = self.inv.slots(inv);
        match *cond {
            Cond::Full => {
                let open = &slots[..self.inv.bar(inv) as usize];
                open.iter().all(|s| s.count > 0 && s.count >= self.inv.stack_size(s.item))
            }
            Cond::Empty => slots.iter().all(|s| s.count == 0),
            Cond::NotEmpty => slots.iter().any(|s| s.count > 0),
            Cond::Items { key, cmp, count } => {
                let held = slots.iter().filter(|s| s.holds(key.item(), key.quality())).map(|s| s.count as i64).sum();
                cmp.holds(held, count as i64)
            }
            Cond::Fluid { fluid, cmp, count } => cmp.holds(self.fluid(p, fluid), count as i64),
            // Nobody rides yet, and robots do not work on platforms.
            Cond::Passenger => false,
            Cond::NoPassenger | Cond::RobotsIdle => true,
            Cond::Circuit(h) => row.readers.iter().any(|r| r.0 == h && self.wires.is_true(r.1)),
            // Answered by the crate itself.
            _ => false,
        }
    }
}

impl World {
    // --- the tick --------------------------------------------------------------------

    pub(crate) fn stage_space(&mut self) {
        let now = self.now + EPOCH;
        if self.space.core.rest(now) {
            if self.guards_alert() {
                self.times.space_ticks += 1;
                self.guard_platforms(false);
            }
            return;
        }
        self.times.space_ticks += 1;
        // A stream of its own per tick, so that nothing has to be kept and the
        // rest of the world draws as if there were no platforms.
        let mut rng = Rng::new(self.seed ^ now.wrapping_mul(0x9E37_79B9_7F4A_7C15));
        let World { space, ents, inv, pipes, protos, circ, .. } = self;
        let Sky { core, platforms, docks, thrusters, .. } = space;
        core.tick(now, &mut rng, &Outside { platforms, docks, thrusters, ents, inv, pipes, protos, wires: &circ.net });
        self.drain_space();
        self.guard_platforms(true);
        // Entities that were hit or founded: their neighbours look again.
        self.flush_edits();
    }

    /// A timer event of the crate or of a silo.
    pub(crate) fn space_timer(&mut self, token: u32) {
        if token >= SILO_TOKEN {
            let id = EntityId(token - SILO_TOKEN);
            match self.hub_platform(id) {
                Some(p) => self.guard_timer(p),
                None => self.silo_raised(id),
            }
        } else {
            self.space.core.on_timer(token);
        }
    }

    /// Carry out what the crate asked for. Call it after anything that may have
    /// made it ask.
    pub(crate) fn drain_space(&mut self) {
        loop {
            let World { space, wheel, now, .. } = self;
            for i in 0..space.core.out.wakes.len() {
                let w = space.core.out.wakes[i];
                match w.at.saturating_sub(EPOCH) {
                    // This tick's space stage is still to come.
                    at if at <= *now => space.core.on_timer(w.token),
                    at => wheel.schedule(at, SPACE, w.token),
                }
            }
            space.core.out.wakes.clear();
            if space.core.out.effects.is_empty() {
                if space.unsettled.is_empty() {
                    return;
                }
                self.settle_silos();
                continue;
            }
            let mut effects = std::mem::take(&mut space.effects);
            std::mem::swap(&mut effects, &mut space.core.out.effects);
            effects.iter().for_each(|e| self.space_effect(e));
            effects.clear();
            self.space.effects = effects;
        }
    }

    fn space_effect(&mut self, e: &Effect) {
        match *e {
            Effect::State { platform, state } => {
                self.events.push(Event::PlatformState { platform: platform.0, state: state as u8 });
                if state == State::NoThrust {
                    self.await_thrust(platform);
                }
            }
            Effect::Departed { platform, from, .. } => {
                self.events.push(Event::PlatformDeparted { platform: platform.0, location: from });
            }
            Effect::Passed { platform, location } => {
                self.events.push(Event::PlatformPassed { platform: platform.0, location });
            }
            Effect::Arrived { platform, location } => {
                self.events.push(Event::PlatformArrived { platform: platform.0, location });
            }
            Effect::Burn { platform, used, offered } => self.burn_thrust(platform, used, offered),
            Effect::Property { platform, index, value } => self.set_property(platform, index, value),
            Effect::Caught { platform, collector, .. } => self.arm_moved(platform, collector, true),
            Effect::Stored { platform, collector, kind } => {
                self.arm_moved(platform, collector, false);
                self.chunk_stored(platform, collector, kind);
            }
            // Chunks crumble and do no harm.
            Effect::Impact { health: 0, .. } => {}
            Effect::Impact { platform, kind, health, tile, .. } => {
                self.events.push(Event::AsteroidHit { platform: platform.0, x: tile.0, y: tile.1, health });
                self.asteroid_damage(platform, kind, tile, health);
            }
            // Its pieces are in the field; whoever shot it has shown it.
            Effect::Broke { .. } => {}
            Effect::Send { pod, from, key, count, .. } => {
                let id = self.end_entity(from);
                match from {
                    End::Silo(_) => self.silo_sends(id, key, count),
                    _ => self.dock_sends(id, key, count),
                }
                self.events.push(Event::PodSent { pod: pod.0, from: id });
            }
            Effect::Landed { pod, to, lost, .. } => {
                if let (End::Hub(p), false) = (to, lost) {
                    self.found_platform(p);
                }
                let at = if lost { EntityId::NONE } else { self.end_entity(to) };
                self.events.push(Event::PodLanded { pod: pod.0, at });
            }
            Effect::Unload { from, to, key, count, lost, .. } => {
                let stack = ItemStack { item: key.item(), quality: key.quality(), count };
                match to {
                    // The pad was taken away meanwhile: back to the hub.
                    End::Pad(_) if lost => self.dock_put(self.end_entity(from), stack),
                    // What it was sent to is gone, and the cargo with it.
                    _ if lost => {}
                    End::Ground { location, pos } => {
                        if let Some(surface) = self.surface_at(location) {
                            self.events.push(Event::ItemSpilled { surface, pos, stack });
                        }
                    }
                    // The pack has become the platform.
                    End::Hub(_) if stack.item == self.protos.space.starter.item => {}
                    _ => self.dock_put(self.end_entity(to), stack),
                }
            }
            Effect::Demand { location, force, .. } => self.space.unsettled.push((location, force)),
        }
    }

    /// The entity at one end of a pod's way, `NONE` for the bare ground.
    pub(crate) fn end_entity(&self, e: End) -> EntityId {
        let sky = &self.space;
        match e {
            End::Hub(p) => sky.platforms.get(p.idx()).map_or(EntityId::NONE, |p| p.hub),
            End::Silo(s) => sky.silos.iter().find(|r| r.silo == s).map_or(EntityId::NONE, |r| r.id),
            End::Pad(d) => sky.docks.iter().find(|r| !r.hub && r.owner == d.0).map_or(EntityId::NONE, |r| r.id),
            End::Ground { .. } => EntityId::NONE,
        }
    }

    /// The surface of a place on the ground.
    pub fn surface_at(&self, l: LocationId) -> Option<SurfaceId> {
        self.space.places.iter().position(|p| p.0 == l).map(|i| SurfaceId(i as u16))
    }

    // --- platforms ----------------------------------------------------------------------

    pub(crate) fn platform_row(&self, p: u32) -> Result<PlatformId, Reject> {
        let p = PlatformId(p);
        self.space.core.platform(p).map(|_| p).ok_or(Reject::NoSuchPlatform)
    }

    /// Make `surface` a platform. Its tiles count from `survey_platform` on.
    pub(crate) fn add_platform(&mut self, surface: SurfaceId, force: ForceId, name: &str, stage: Stage, place: Place, paused: bool) -> Result<PlatformId, Reject> {
        self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
        if self.space.platform_on(surface).is_some() || self.space.place_of(surface).is_some() {
            return Err(Reject::NotSupported);
        }
        self.force_mut(force);
        let tag = self.space.platforms.len() as u32;
        let spec = PlatformSpec { force, surface, tag, stage, place, mass: 1, paused };
        let p = self.space.core.add_platform(spec).map_err(|_| Reject::NotThere)?;
        debug_assert_eq!(p.0, tag);
        self.surfaces[surface.idx()].clean = true;
        let pole = self.grid.net.add_pole(surface);
        self.space.platforms.push(PlatformRow {
            surface,
            force,
            name: name.into(),
            hub: EntityId::NONE,
            tiles: 0,
            pole,
            thrusters: vec![],
            names: vec![],
            conditions: vec![],
            readers: vec![],
            properties: vec![],
            watch: Default::default(),
        });
        self.space.set_place(surface, LocationId::NONE, p);
        self.drain_space();
        self.join_surface(surface);
        Ok(p)
    }

    pub(crate) fn set_planet(&mut self, surface: SurfaceId, at: LocationId) -> Result<(), Reject> {
        self.surfaces.get(surface.idx()).ok_or(Reject::NoSuchSurface)?;
        self.space.core.location(at).ok_or(Reject::NotThere)?;
        // Once said it stays: pods may be under way already.
        if self.surface_at(at).is_some() || self.space.platform_on(surface).is_some() || self.space.place_of(surface).is_some() {
            return Err(Reject::NotSupported);
        }
        self.space.set_place(surface, at, PlatformId::NONE);
        self.join_surface(surface);
        Ok(())
    }

    /// Entities that were there first take part from now on.
    fn join_surface(&mut self, s: SurfaceId) {
        let all: Vec<EntityId> = self.ents.iter().filter(|(_, i)| i.surface == s).map(|(id, _)| id).collect();
        all.into_iter().for_each(|id| self.space_join(id));
    }

    fn set_property(&mut self, p: PlatformId, index: u32, value: i64) {
        let row = &mut self.space.platforms[p.idx()];
        if row.properties.len() <= index as usize {
            row.properties.resize(index as usize + 1, 0);
        }
        row.properties[index as usize] = value;
        if index == 0 {
            self.surfaces[row.surface.idx()].day.strength = value.clamp(0, u32::MAX as i64) as u32;
        }
    }

    /// Its tiles and its hub, as the crate wants it.
    pub(crate) fn weigh_platform(&mut self, p: PlatformId) {
        let row = &self.space.platforms[p.idx()];
        let docks = &self.protos.space.docks;
        let hub = self.ents.info(row.hub).and_then(|i| docks.get(&i.proto)).map_or(0, |d| d.weight);
        let _ = self.space.core.set_mass(p, (row.tiles + hub as u64).max(1));
    }

    /// Tell the crate of every tile a platform has.
    pub(crate) fn survey_platform(&mut self, p: PlatformId) {
        let surface = self.space.platforms[p.idx()].surface;
        let chunks: Vec<(i32, i32)> = self.surfaces[surface.idx()].chunk_coords().collect();
        for (cx, cy) in chunks {
            let tiles = self.surfaces[surface.idx()].chunk(cx, cy).map(|c| c.tiles.clone()).unwrap_or_default();
            self.platform_tiles(p, cx, cy, &vec![TileId::NONE; tiles.len()], &tiles);
        }
        self.weigh_platform(p);
    }

    /// The tiles of a chunk of a platform changed.
    pub(crate) fn platform_tiles(&mut self, p: PlatformId, cx: i32, cy: i32, old: &[TileId], new: &[TileId]) {
        let Sky { core, platforms, .. } = &mut self.space;
        let kinds = &self.protos.space.foundation;
        for (i, (a, b)) in old.iter().zip(new).enumerate().filter(|(_, (a, b))| a != b) {
            let (a, b) = (kinds.get(a), kinds.get(b));
            let weight = &mut platforms[p.idx()].tiles;
            *weight = weight.saturating_sub(a.copied().unwrap_or(0) as u64) + b.copied().unwrap_or(0) as u64;
            if a.is_some() != b.is_some() {
                let (x, y) = (cx * CHUNK + i as i32 % CHUNK, cy * CHUNK + i as i32 / CHUNK);
                let _ = core.set_tile(p, x, y, b.is_some());
            }
        }
    }

    /// Whether a player may lay these tiles: on a platform nothing may lose the
    /// ground it stands on.
    pub(crate) fn tiles_fit(&self, s: SurfaceId, cx: i32, cy: i32, tiles: &[TileId]) -> Result<(), Reject> {
        if self.space.platform_on(s).is_none() {
            return Ok(());
        }
        let surface = &self.surfaces[s.idx()];
        for (i, t) in tiles.iter().enumerate() {
            let (x, y) = (cx * CHUNK + i as i32 % CHUNK, cy * CHUNK + i as i32 / CHUNK);
            let solid = self.protos.space.foundation.contains_key(t);
            let far = x.max(y) >= DECK_LIMIT || x.min(y) < -DECK_LIMIT;
            if solid && far || !solid && self.is_foundation(s, x, y) && surface.at(x, y).is_some() {
                return Err(Reject::Blocked);
            }
        }
        Ok(())
    }

    fn is_foundation(&self, s: SurfaceId, x: i32, y: i32) -> bool {
        self.protos.space.foundation.contains_key(&self.surfaces[s.idx()].tile(x, y))
    }

    /// Whether the ground is right for an entity: foundation under it on a
    /// platform, and a platform under what works only there.
    pub(crate) fn ground_fits(&self, info: &EntityInfo) -> Result<(), Reject> {
        let p = &self.protos.entities[info.proto.idx()];
        let dock = self.protos.space.docks.get(&info.proto);
        let hub = dock.is_some_and(|d| d.hub);
        let class = Class::of(&p.data);
        let Some(on) = self.space.platform_on(info.surface) else {
            let up_there = hub || matches!(class, Class::Thruster | Class::Collector);
            return if up_there { Err(Reject::NoFoundation) } else { Ok(()) };
        };
        if hub && self.space.platforms[on.idx()].hub.is_some() {
            return Err(Reject::Blocked);
        }
        // Rockets start and land on the ground only.
        if dock.is_some_and(|d| !d.hub) || self.protos.space.silos.contains_key(&info.proto) {
            return Err(Reject::NotSupported);
        }
        let r = self.rect(info);
        let fits = match self.protos.space.ground.get(&info.proto) {
            None => r.tiles().all(|(x, y)| self.is_foundation(info.surface, x, y)),
            Some(rules) => rules.iter().all(|g| {
                let (a, b) = (crate::inserter::turned(g.lo, info.dir), crate::inserter::turned(g.hi, info.dir));
                let middle = Pos::new(r.x0 * FX + r.w * FX / 2, r.y0 * FX + r.h * FX / 2);
                // Tiles whose centre is between the two.
                let span = |m: i32, a: i32, b: i32| {
                    let first = |v: i32| (v - FX / 2).div_euclid(FX) + ((v - FX / 2).rem_euclid(FX) > 0) as i32;
                    first(m + a.min(b))..first(m + a.max(b) + 1)
                };
                let s = &self.surfaces[info.surface.idx()];
                span(middle.y, a.y, b.y).all(|y| {
                    span(middle.x, a.x, b.x).all(|x| match self.is_foundation(info.surface, x, y) {
                        true => g.solid,
                        false => !g.solid && s.at(x, y).is_none(),
                    })
                })
            }),
        };
        if fits { Ok(()) } else { Err(Reject::NoFoundation) }
    }

    /// A starter pack has arrived: lay its tiles and set up its hub.
    fn found_platform(&mut self, p: PlatformId) {
        let row = &self.space.platforms[p.idx()];
        let (surface, force) = (row.surface, row.force);
        if row.hub.is_some() {
            return;
        }
        let protos = self.protos.clone();
        let start = &protos.space.starter;
        let mut chunks: Vec<(i32, i32)> = start.tiles.iter().map(|((x, y), _)| (x.div_euclid(CHUNK), y.div_euclid(CHUNK))).collect();
        chunks.sort_unstable();
        chunks.dedup();
        for (cx, cy) in chunks {
            let area = TileRect { x0: cx * CHUNK, y0: cy * CHUNK, w: CHUNK, h: CHUNK };
            let old: Vec<TileId> = area.tiles().map(|(x, y)| self.surfaces[surface.idx()].tile(x, y)).collect();
            let mut new = old.clone();
            for &((x, y), t) in start.tiles.iter().filter(|t| area.contains(t.0 .0, t.0 .1)) {
                new[((y - area.y0) * CHUNK + x - area.x0) as usize] = t;
            }
            self.surfaces[surface.idx()].set_tiles(cx, cy, &new);
            self.ground_changed(surface, cx, cy, &old, &new);
            self.platform_tiles(p, cx, cy, &old, &new);
            self.events.push(Event::TilesChanged { surface, cx, cy });
        }
        let Some(hub) = protos.entities.get(start.hub.idx()) else { return self.weigh_platform(p) };
        let info = EntityInfo { pos: Pos::new(0, 0), proto: start.hub, surface, dir: Dir::N, quality: protos.plain(), force };
        let id = self.place(info, protos.class_of(start.hub), hub.solid, true);
        let EntityInfo { pos, proto, dir, quality, .. } = info;
        self.count_entity(Count::Built, surface, force, proto);
        self.events.push(Event::EntityBuilt { entity: id, surface, proto, pos, dir, quality });
        for &(item, count) in &start.items {
            self.dock_put(id, ItemStack { item, quality: protos.plain(), count });
        }
    }

    // --- schedules -------------------------------------------------------------------------

    pub(crate) fn set_platform_schedule(&mut self, p: PlatformId, s: PlatformSchedule, current: u32) -> Result<(), Reject> {
        let signals = &self.protos.signals;
        let known = |c: &Condition| signals.is_known(c.first.signal) && signals.is_known(c.second.signal);
        let (items, fluids, qualities) = (self.protos.items.len(), self.protos.fluids.len(), self.protos.qualities.len());
        let is_item = |k: Key| k.is_some() && k.item().idx() < items && k.quality().idx() < qualities;
        let sound = |w: &Wait| match w.cond {
            Cond::Circuit(h) => (h as usize) < s.conditions.len(),
            Cond::Items { key, .. } | Cond::Request(key) | Cond::NoRequest(key) => is_item(key),
            Cond::Fluid { fluid, .. } => fluid.idx() < fluids,
            _ => true,
        };
        let sched = &s.schedule;
        let targets = sched.interrupts.iter().flat_map(|i| i.when.iter().chain(i.targets.iter().flat_map(|r| &r.wait)));
        let named = sched.interrupts.iter().all(|i| (i.tag as usize) < s.names.len());
        if !named || !s.conditions.iter().all(known) || !sched.records.iter().flat_map(|r| &r.wait).chain(targets).all(sound) {
            return Err(Reject::BadPrototype);
        }
        self.space.core.set_schedule(p, s.schedule, current).map_err(|_| Reject::NotThere)?;
        let row = &mut self.space.platforms[p.idx()];
        (row.names, row.conditions) = (s.names, s.conditions);
        self.platform_listen(p, true);
        self.drain_space();
        Ok(())
    }

    /// The schedule as it stands, for the GUI. Interrupts may have added to it.
    pub fn platform_schedule(&self, p: PlatformId) -> Option<PlatformSchedule> {
        let row = self.space.platforms.get(p.idx())?;
        let schedule = self.space.core.schedule(p)?.clone();
        Some(PlatformSchedule { schedule, names: row.names.clone(), conditions: row.conditions.clone() })
    }

    /// Watch the wires of the hub for the conditions of the schedule, or stop.
    pub(crate) fn platform_listen(&mut self, p: PlatformId, on: bool) {
        let row = &mut self.space.platforms[p.idx()];
        for (_, r) in std::mem::take(&mut row.readers) {
            self.circ.net.remove_reader(r);
        }
        let hub = row.hub;
        for h in 0..if on { row.conditions.len() } else { 0 } {
            let when = self.space.platforms[p.idx()].conditions[h];
            if let Some(r) = self.stop_condition(hub, &when) {
                self.space.platforms[p.idx()].readers.push((h as u32, r));
            }
        }
        let _ = self.space.core.touch(p, false);
    }
    /// The hub was wired anew.
    pub(crate) fn hub_rewired(&mut self, id: EntityId) {
        if let Some(p) = self.hub_platform(id) {
            self.platform_listen(p, true);
        }
    }
    /// A condition on the wires of a hub flipped.
    pub(crate) fn hub_told(&mut self, id: EntityId) {
        if let Some(p) = self.hub_platform(id) {
            let _ = self.space.core.touch(p, false);
        }
    }
    /// The platform a hub steers.
    pub(crate) fn hub_platform(&self, id: EntityId) -> Option<PlatformId> {
        let d = &self.space.docks[self.dock_row(id)?];
        (d.hub && d.owner != u32::MAX).then_some(PlatformId(d.owner))
    }

    fn send_platform(&mut self, p: PlatformId, to: LocationId) -> Result<(), Reject> {
        self.space.core.location(to).ok_or(Reject::NotThere)?;
        let mut sched = self.space.core.schedule(p).ok_or(Reject::NoSuchPlatform)?.clone();
        let at = match sched.records.iter().position(|r| r.to == to) {
            Some(i) => i as u32,
            None => {
                let now = self.space.core.platform(p).map_or(0, |v| v.current).min(sched.records.len() as u32);
                sched.records.insert(now as usize, Record { temporary: true, ..Record::new(to, &[]) });
                self.space.core.set_schedule(p, sched, now).map_err(|_| Reject::NotThere)?;
                now
            }
        };
        self.space.core.go_to(p, at).map_err(|_| Reject::NotThere)
    }

    // --- actions ------------------------------------------------------------------------------

    /// The space actions of `World::apply`.
    pub(crate) fn space_action(&mut self, player: PlayerId, kind: ActionKind) -> Result<(), Reject> {
        match kind {
            ActionKind::CreatePlatform { force, location, name } => {
                let force = self.acting_force(player, force)?;
                self.space.core.location(location).ok_or(Reject::NotThere)?;
                let surface = self.add_surface(Surface::default());
                self.surfaces[surface.idx()].name = name.clone();
                self.find_kin();
                self.events.push(Event::SurfaceCreated { surface });
                let p = self.add_platform(surface, force, &name, Stage::Wanted, Place::At(location), false)?;
                self.events.push(Event::PlatformCreated { platform: p.0, surface });
                self.did(force, crate::deeds::Deed::Platform);
            }
            ActionKind::SetPlanet { surface, location } => self.set_planet(surface, location)?,
            ActionKind::SetPlatformSchedule { platform, schedule, current } => {
                let p = self.platform_row(platform)?;
                self.set_platform_schedule(p, schedule, current)?;
            }
            ActionKind::SetPlatformPaused { platform, paused } => {
                let p = self.platform_row(platform)?;
                let _ = self.space.core.set_paused(p, paused);
            }
            ActionKind::SendPlatform { platform, to } => {
                let p = self.platform_row(platform)?;
                self.send_platform(p, to)?;
            }
            ActionKind::LaunchRocket { silo, platform } => {
                let p = self.platform_row(platform)?;
                self.launch_rocket(silo, p)?;
            }
            ActionKind::SetSpaceRequests { entity, sections } => {
                self.set_space_requests(entity, sections)?;
                self.changed(entity);
            }
            ActionKind::SetSilo { entity, automatic } => {
                self.silo_set_automatic(entity, automatic)?;
                self.changed(entity);
            }
            ActionKind::SetCollector { entity, chunks } => {
                self.collector_filter(entity, &chunks)?;
                self.changed(entity);
            }
            ActionKind::DropCargo { hub, pad, item, quality, count } => {
                self.drop_cargo(hub, pad, Key::new(item, quality), count)?;
            }
            _ => return Err(Reject::NotSupported),
        }
        self.drain_space();
        Ok(())
    }
}
