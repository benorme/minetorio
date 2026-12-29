//! The entities that take part in space travel.
//!
//! **Hubs and landing pads** are chests with a row in `Sky::docks` that says what
//! they ask for and what the crate believes they hold. They sleep on their own
//! inventory and report when they wake. Cargo bays add slots to the one they
//! touch, straight or through other bays. What a pod brings and finds no room
//! for waits in the row and goes in as soon as there is some; it counts as held.
//!
//! **A rocket silo** is a crafting machine with a row in `Sky::silos`. Its
//! products are counted as rocket parts. With enough of them a rocket is raised,
//! which takes a while, and then the machine makes the parts for the next one
//! before it stops. Arms and robots fill the cargo at any time; every change
//! puts the machine on the wake queue, where it reports.
//!
//! An *automatic* silo is told what to bring. Each lack the crate announces is
//! given to as many silos as it takes rockets, those with a rocket ready first,
//! and one item to a silo.
//!
//! **A collector** tells the crate which chunks it would take at the moment:
//! those its filter lets through and it has room for, or none without power.
//!
//! **A thruster** is two taps. See [`thrust_of`].

use crate::action::Reject;
use crate::entity::{Class, Entities, WaitKind};
use crate::inserter::turned;
use crate::inventory::InvId;
use crate::job::ClockId;
use crate::plumbing::{by_quality, Pipes};
use crate::proto::*;
use crate::stats::Count;
use crate::robots::{RequestFilter, RequestRules, RequestSection, NO_MAX};
use crate::space::{SpaceSection, SILO_TOKEN, SPACE};
use crate::space_proto::CollectorProto;
use crate::tune;
use crate::world::World;
use tp_base::*;
use tp_fluid::TapId;
use tp_space::{CollectorId, CollectorSpec, End, Key, KindId as AsteroidKind, LocationId, PadId, PlatformId, Request, SiloId, Stage, State};

const NIL: u32 = u32::MAX;
/// VERIFY: how robots serve an automatic silo.
const SILO_RULES: RequestRules = RequestRules { trash_unrequested: false, exact: true, from_buffers: true };

/// `ChestRow::dock`.
pub(crate) mod dock {
    pub const HUB: u8 = 1;
    pub const PAD: u8 = 2;
}
/// `SiloRow::rocket`.
pub mod rocket {
    pub const NONE: u8 = 0;
    pub const RAISING: u8 = 1;
    pub const READY: u8 = 2;
}

state_struct! {
    #[derive(Clone, Debug)]
    pub(crate) struct DockRow {
        pub id: EntityId,
        pub hub: bool,
        /// Its `PlatformId` or `PadId`, `u32::MAX` while it belongs nowhere.
        pub owner: u32,
        pub inv: InvId,
        /// `NONE` without.
        pub trash: InvId,
        /// Slots without bays.
        pub base: u16,
        pub sections: Vec<SpaceSection>,
        /// What the crate was last told.
        known: Vec<(Key, u32)>,
        /// Arrived, but found no room yet.
        pub waiting: Vec<(Key, u32)>,
    }
}
state_struct! {
    #[derive(Clone, Debug)]
    pub(crate) struct SiloRow {
        pub id: EntityId,
        /// `NONE` where there is no place to start from.
        pub silo: SiloId,
        pub cargo: InvId,
        /// Its side in `Robots::chests`, `u32::MAX` without.
        pub logi: u32,
        /// Parts at hand, and what a rocket takes.
        pub parts: u32,
        pub need: u32,
        pub rocket: u8,
        /// Tick a rocket being raised is ready.
        pub due: Tick,
        pub automatic: bool,
        /// What an automatic one was told to bring.
        pub task: Key,
        known: Vec<(Key, u32)>,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct BayRow {
        pub id: EntityId,
        /// The hub or landing pad it belongs to, or `NONE`.
        pub(crate) owner: EntityId,
        slots: u16,
        unloads: bool,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct ThrusterRow {
        pub id: EntityId,
        pub(crate) platform: PlatformId,
        /// Fuel and oxidizer.
        pub(crate) taps: [TapId; 2],
        /// Burnt of each in tick `at`, 1/65536 unit.
        pub(crate) burnt: u64,
        pub(crate) at: Tick,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct CollectorRow {
        pub id: EntityId,
        pub(crate) platform: PlatformId,
        /// `NONE` until it is on a platform.
        pub(crate) collector: CollectorId,
        pub(crate) inv: InvId,
        pub(crate) clock: ClockId,
        pub(crate) arms: u32,
        /// Arms that are out.
        pub(crate) out: u32,
        /// Kinds its filter lets through, a bit each.
        pub(crate) kinds: u64,
    }
}

/// What a thruster would burn of each fluid in a tick, 1/65536 unit, and the
/// thrust that gives.
///
/// VERIFY: the emptier of its tanks decides how it runs. Its tanks are its part
/// of the pipes they are joined to, so that thrusters on one pipe can never
/// count on the same fluid. Without a tick's worth of both it does nothing; that
/// is measured: an exported platform waits with traces of fuel in its tanks.
pub(crate) fn thrust_of(t: &ThrusterRow, pipes: &Pipes, protos: &Prototypes, ents: &Entities) -> (u64, u64) {
    let Some(info) = ents.info(t.id) else { return (0, 0) };
    let EntityData::Thruster { low, high } = &protos.entities[info.proto.idx()].data else { return (0, 0) };
    let (mut level, mut share) = (u64::MAX, u64::MAX);
    for (tap, tank) in t.taps.iter().zip(&protos.plans[info.proto.idx()]) {
        let Some(seg) = tap.is_some().then(|| pipes.net.tap_segment(*tap)).flatten() else { return (0, 0) };
        let s = pipes.net.info(seg);
        if s.amount == 0 || s.fluid != tank.filter || pipes.net.available(*tap, tank.filter) == 0 {
            return (0, 0);
        }
        let part = |of: u64| (s.amount as u128 * of as u128 / s.capacity.max(1) as u128) as u64;
        level = level.min(part(1 << 16));
        share = share.min(part(tank.capacity));
    }
    let mix = |a: u64, b: u64| {
        let (from, to) = (low.level as u64, high.level as u64);
        match level {
            l if l <= from => a,
            l if l >= to => b,
            l => (a as i128 + (b as i128 - a as i128) * (l - from) as i128 / (to - from) as i128) as u64,
        }
    };
    let quality = &protos.qualities[info.quality.idx()];
    let usage = by_quality(mix(low.usage, high.usage), quality);
    if share < usage {
        return (0, 0);
    }
    let effectivity = mix(low.effectivity as u64, high.effectivity as u64);
    let thrust = usage as u128 * effectivity as u128 * tune::THRUST_PER_UNIT as u128 / (FLUID_ONE as u128 * BP as u128);
    (usage, thrust as u64)
}

fn change(list: &mut Vec<(Key, u32)>, key: Key, n: u32) {
    match list.iter_mut().find(|e| e.0 == key) {
        Some(e) => e.1 = e.1.saturating_add(n),
        None => list.push((key, n)),
    }
}

impl World {
    // --- coming and going ------------------------------------------------------------------

    /// A new entity takes its part, or one that was there before its surface
    /// had a place.
    pub(crate) fn space_join(&mut self, id: EntityId) {
        let (Some((class, i)), Some(info)) = (self.ents.locate(id), self.ents.info(id).copied()) else { return };
        match class {
            Class::Chest if self.protos.space.docks.contains_key(&info.proto) => self.dock_join(id, i),
            Class::Crafter if self.protos.space.silos.contains_key(&info.proto) => self.silo_join(id, i),
            Class::CargoBay => self.gather_bays(info.surface, EntityId::NONE, PlayerId::NONE),
            Class::Thruster => {
                let Some(p) = self.space.platform_on(info.surface).filter(|_| self.space.thrusters[i].platform.is_none()) else { return };
                self.space.thrusters[i].platform = p;
                self.space.platforms[p.idx()].thrusters.push(id);
                self.ents.enqueue(id);
            }
            Class::Collector => self.collector_join(i),
            Class::Turret => self.guard_join(id, info.surface),
            _ => {}
        }
    }

    /// An entity is about to be removed; it still stands in its place.
    pub(crate) fn space_leave(&mut self, id: EntityId, player: PlayerId) {
        let (Some((class, i)), Some(info)) = (self.ents.locate(id), self.ents.info(id).copied()) else { return };
        match class {
            Class::Chest if self.chests[i].dock != 0 => self.dock_leave(id, info.surface, player),
            Class::Crafter if self.crafter_is_silo(i) => self.silo_leave(id, player),
            Class::CargoBay => self.gather_bays(info.surface, id, player),
            Class::Thruster => {
                let p = self.space.thrusters[i].platform;
                if p.is_some() {
                    self.space.platforms[p.idx()].thrusters.retain(|t| *t != id);
                }
            }
            Class::Collector => {
                let c = self.space.collectors[i];
                if c.collector.is_some() {
                    let _ = self.space.core.remove_collector(c.platform, c.collector);
                }
            }
            Class::Turret => self.guard_leave(id, info.surface),
            _ => return,
        }
        self.drain_space();
    }

    /// Make the row of one of the classes of this module.
    pub(crate) fn space_row_insert(&mut self, class: Class, info: crate::entity::EntityInfo) -> EntityId {
        let protos = self.protos.clone();
        let sky = &self.space;
        let index = match class {
            Class::CargoBay => sky.bays.len(),
            Class::Thruster => sky.thrusters.len(),
            _ => sky.collectors.len(),
        };
        let id = self.ents.add(info, class, index as u32);
        let q = &protos.qualities[info.quality.idx()];
        match &protos.entities[info.proto.idx()].data {
            EntityData::CargoBay { slots, unloads } => {
                let slots = by_quality(*slots as u64, q).min(u16::MAX as u64) as u16;
                self.space.bays.push(BayRow { id, owner: EntityId::NONE, slots, unloads: *unloads });
            }
            EntityData::Thruster { .. } => {
                self.space.thrusters.push(ThrusterRow { id, platform: PlatformId::NONE, taps: [TapId::NONE; 2], burnt: 0, at: 0 });
            }
            EntityData::Collector { c } => {
                let slots = (c.slots as u32 + c.slots_per_level as u32 * q.level).min(u16::MAX as u32) as u16;
                let inv = self.inv.alloc(slots, false);
                self.space.collectors.push(CollectorRow {
                    id,
                    platform: PlatformId::NONE,
                    collector: CollectorId::NONE,
                    inv,
                    clock: ClockId::WORLD,
                    arms: c.arms + c.arms_per_level * q.level,
                    out: 0,
                    kinds: u64::MAX,
                });
            }
            _ => unreachable!("a class of this module"),
        }
        id
    }

    pub(crate) fn space_row_remove(&mut self, class: Class, i: usize, player: PlayerId) {
        macro_rules! drop_row { ($rows:ident) => {{
            self.space.$rows.swap_remove(i);
            if let Some(m) = self.space.$rows.get(i) {
                self.ents.moved(m.id, i as u32);
            }
        }} }
        match class {
            Class::CargoBay => drop_row!(bays),
            Class::Thruster => drop_row!(thrusters),
            _ => {
                let inv = self.space.collectors[i].inv;
                self.give_all(inv, player);
                self.inv.release(&mut self.ents, inv);
                drop_row!(collectors)
            }
        }
    }

    // --- hubs and landing pads -------------------------------------------------------------

    pub(crate) fn dock_row(&self, id: EntityId) -> Option<usize> {
        self.space.docks.binary_search_by_key(&id, |d| d.id).ok()
    }

    fn dock_join(&mut self, id: EntityId, i: usize) {
        let info = *self.ents.info(id).expect("just located");
        let proto = self.protos.space.docks[&info.proto];
        let k = match self.space.docks.binary_search_by_key(&id, |d| d.id) {
            Ok(k) => k,
            Err(k) => {
                let inv = self.chests[i].inv;
                let trash = if proto.trash_slots > 0 { self.inv.alloc(proto.trash_slots, false) } else { InvId::NONE };
                self.chests[i].dock = if proto.hub { dock::HUB } else { dock::PAD };
                let base = self.inv.slots(inv).len() as u16;
                let row = DockRow { id, hub: proto.hub, owner: NIL, inv, trash, base, sections: vec![], known: vec![], waiting: vec![] };
                self.space.docks.insert(k, row);
                self.gather_bays(info.surface, EntityId::NONE, PlayerId::NONE);
                k
            }
        };
        if self.space.docks[k].owner == NIL {
            if proto.hub {
                let free = |p: &PlatformId| self.space.platforms[p.idx()].hub.is_none();
                if let Some(p) = self.space.platform_on(info.surface).filter(free) {
                    self.space.platforms[p.idx()].hub = id;
                    self.space.docks[k].owner = p.0;
                    let _ = self.space.core.set_stage(p, Stage::Built);
                    self.weigh_platform(p);
                    self.platform_listen(p, true);
                }
            } else if let Some(at) = self.space.place_of(info.surface) {
                if let Ok(d) = self.space.core.add_pad(at, info.force, id.0) {
                    self.space.docks[k].owner = d.0;
                }
            }
            self.dock_requests(k);
        }
        self.ents.enqueue(id);
    }

    fn dock_leave(&mut self, id: EntityId, surface: SurfaceId, player: PlayerId) {
        self.gather_bays(surface, id, player);
        let Some(k) = self.dock_row(id) else { return };
        if let Some(p) = self.hub_platform(id) {
            // A platform without its hub is none. What stands on it stays.
            self.platform_listen(p, false);
            self.guard_drop(p);
            self.space.platforms[p.idx()].watch = Default::default();
            let _ = self.space.core.remove_platform(p);
            self.space.platforms[p.idx()].hub = EntityId::NONE;
            self.space.places[surface.idx()].1 = PlatformId::NONE;
        }
        let d = self.space.docks.remove(k);
        if !d.hub && d.owner != NIL {
            let _ = self.space.core.remove_pad(PadId(d.owner));
        }
        self.give_all(d.trash, player);
        self.inv.release(&mut self.ents, d.trash);
        for (key, count) in d.waiting {
            self.give(player, ItemStack { item: key.item(), quality: key.quality(), count });
        }
        // Nothing sleeps on a row that is gone.
        if let Some((Class::Chest, i)) = self.ents.locate(id) {
            self.chests[i].dock = 0;
        }
    }

    /// Something in it changed.
    pub(crate) fn dock_wake(&mut self, id: EntityId) {
        let Some(k) = self.dock_row(id) else { return };
        self.dock_report(k);
        let inv = self.space.docks[k].inv;
        self.sleep_link(id, 0, inv, WaitKind::InvAdd);
        self.sleep_link(id, 1, inv, WaitKind::InvRemove);
    }

    /// Put in what waits, as far as there is room, and tell the crate what is
    /// there.
    pub(crate) fn dock_report(&mut self, k: usize) {
        if !self.space.docks[k].waiting.is_empty() {
            let mut waiting = std::mem::take(&mut self.space.docks[k].waiting);
            let inv = self.space.docks[k].inv;
            waiting.retain_mut(|(key, n)| {
                let st = ItemStack { item: key.item(), quality: key.quality(), count: *n };
                let cap = self.inv.stack_size(st.item);
                *n -= self.inv.insert(&mut self.ents, inv, st, cap, None);
                *n > 0
            });
            self.space.docks[k].waiting = waiting;
        }
        let World { space, inv, .. } = self;
        let d = &mut space.docks[k];
        let mut now = std::mem::take(&mut space.needs);
        tally_keys(inv.slots(d.inv), &mut now);
        for &(key, n) in &d.waiting {
            change(&mut now, key, n);
        }
        if d.owner != NIL {
            let (hub, owner) = (d.hub, d.owner);
            differences(&d.known, &now, |key, n| {
                let _ = if hub { space.core.set_hub_stock(PlatformId(owner), key, n) } else { space.core.set_pad_stock(PadId(owner), key, n) };
            });
            d.known.clear();
            d.known.extend_from_slice(&now);
        }
        now.clear();
        space.needs = now;
    }

    /// Cargo arrives. None of it is lost.
    pub(crate) fn dock_put(&mut self, id: EntityId, st: ItemStack) {
        let Some(k) = self.dock_row(id) else { return };
        let (inv, cap) = (self.space.docks[k].inv, self.inv.stack_size(st.item));
        let left = st.count - self.inv.insert(&mut self.ents, inv, st, cap, None);
        if left > 0 {
            change(&mut self.space.docks[k].waiting, Key::new(st.item, st.quality), left);
            self.ents.enqueue(id);
        }
    }

    /// The crate has a pod take `count` of what it was told is there.
    pub(crate) fn dock_sends(&mut self, id: EntityId, key: Key, count: u32) {
        let Some(k) = self.dock_row(id) else { return };
        let inv = self.space.docks[k].inv;
        let got = self.inv.remove(&mut self.ents, inv, count, None, |s| s.holds(key.item(), key.quality())).count;
        let waiting = &mut self.space.docks[k].waiting;
        if let Some(e) = waiting.iter_mut().find(|e| e.0 == key && got < count) {
            e.1 -= e.1.min(count - got);
        }
        waiting.retain(|e| e.1 > 0);
        self.ents.enqueue(id);
    }

    pub(crate) fn set_space_requests(&mut self, id: EntityId, sections: Vec<SpaceSection>) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let k = self.dock_row(id).ok_or(Reject::NotSupported)?;
        let (items, qualities, places) = (self.protos.items.len(), self.protos.qualities.len(), self.protos.space.locations.len());
        let known = |r: &Request| {
            r.key.is_some() && r.key.item().idx() < items && r.key.quality().idx() < qualities && (r.from.is_none() || r.from.idx() < places)
        };
        if !sections.iter().flat_map(|s| &s.requests).all(known) {
            return Err(Reject::BadPrototype);
        }
        self.space.docks[k].sections = sections;
        self.dock_requests(k);
        Ok(())
    }

    /// The active sections of a dock as one list for the crate.
    fn dock_requests(&mut self, k: usize) {
        let d = &self.space.docks[k];
        if d.owner == NIL {
            return;
        }
        let mut all = vec![];
        for s in d.sections.iter().filter(|s| s.active) {
            let times = |n: u32| (n as u64 * s.multiplier as u64).div_ceil(crate::space::TIMES_ONE as u64).min(u32::MAX as u64) as u32;
            // To a pad, where something was made is no matter: any platform
            // overhead that has it may bring it.
            let from = |r: &Request| if d.hub { r.from } else { LocationId::NONE };
            all.extend(s.requests.iter().map(|r| Request { count: times(r.count), from: from(r), ..*r }));
        }
        let (hub, owner) = (d.hub, d.owner);
        let core = &mut self.space.core;
        let _ = if hub { core.set_requests(PlatformId(owner), &all) } else { core.set_pad_requests(PadId(owner), &all) };
    }

    /// The landing pad of a hub's own side at the place it is over.
    pub(crate) fn pad_below(&self, hub: EntityId) -> Option<PadId> {
        let tp_space::Place::At(at) = self.space.core.platform(self.hub_platform(hub)?)?.place else { return None };
        let force = self.ents.info(hub)?.force;
        let there = |d: &&DockRow| {
            let i = self.ents.info(d.id);
            !d.hub && d.owner != NIL && i.is_some_and(|i| i.force == force && self.space.place_of(i.surface) == Some(at))
        };
        self.space.docks.iter().find(there).map(|d| PadId(d.owner))
    }

    pub(crate) fn drop_cargo(&mut self, hub: EntityId, pad: EntityId, key: Key, count: u32) -> Result<(), Reject> {
        self.ents.locate(hub).ok_or(Reject::NoSuchEntity)?;
        let p = self.hub_platform(hub).ok_or(Reject::NotSupported)?;
        let to = if pad.is_none() {
            // Nobody picks up what lies on open ground, so without a pad nothing is dropped.
            End::Pad(self.pad_below(hub).ok_or(Reject::NotThere)?)
        } else {
            let d = self.dock_row(pad).map(|k| &self.space.docks[k]).filter(|d| !d.hub && d.owner != NIL).ok_or(Reject::NotSupported)?;
            End::Pad(PadId(d.owner))
        };
        let item = self.protos.items.get(key.item().idx()).ok_or(Reject::BadPrototype)?;
        let inv = self.space.docks[self.dock_row(hub).expect("it steers a platform")].inv;
        let held: u32 = self.inv.slots(inv).iter().filter(|s| s.holds(key.item(), key.quality())).map(|s| s.count).sum();
        let count = count.min(held).min(self.protos.space.pod_slots as u32 * item.stack_size);
        if count == 0 {
            return Err(Reject::NotSupported);
        }
        let pod = self.space.core.drop_from(p, to, &[(key, count)], 0).map_err(|_| Reject::NotThere)?;
        self.dock_sends(hub, key, count);
        self.events.push(crate::Event::PodSent { pod: pod.0, from: hub });
        Ok(())
    }

    /// Find out anew which bays belong to which dock of a surface, and give each
    /// dock its slots. `except` is on its way out; what no longer fits goes to
    /// `player`, or waits if there is none.
    pub(crate) fn gather_bays(&mut self, surface: SurfaceId, except: EntityId, player: PlayerId) {
        let here = |w: &World, id: EntityId| w.ents.info(id).is_some_and(|i| i.surface == surface);
        let docks: Vec<usize> = (0..self.space.docks.len()).filter(|&k| here(self, self.space.docks[k].id)).collect();
        let mut taken: Vec<EntityId> = vec![];
        for i in 0..self.space.bays.len() {
            if here(self, self.space.bays[i].id) {
                self.space.bays[i].owner = EntityId::NONE;
            }
        }
        for k in docks {
            let (id, base) = (self.space.docks[k].id, self.space.docks[k].base);
            let mut slots = base as u32;
            let mut open = if id == except { vec![] } else { vec![id] };
            while let Some(e) = open.pop() {
                let r = self.rect_of(e).expect("a live entity");
                let from = taken.len();
                self.visit(surface, r.grown(1), |b, class, _| {
                    if class == Class::CargoBay && b != except && !taken.contains(&b) {
                        // Corners alone do not touch.
                        let o = self.rect_of(b).expect("just seen");
                        let beside = o.x0 < r.x0 + r.w && r.x0 < o.x0 + o.w || o.y0 < r.y0 + r.h && r.y0 < o.y0 + o.h;
                        if beside {
                            taken.push(b);
                        }
                    }
                });
                for &b in &taken[from..] {
                    let (_, i) = self.ents.locate(b).expect("just seen");
                    self.space.bays[i].owner = id;
                    slots += self.space.bays[i].slots as u32;
                    open.push(b);
                }
            }
            let cut = self.inv.resize(&mut self.ents, self.space.docks[k].inv, slots.min(u16::MAX as u32) as u16);
            for s in cut {
                let st = s.stack();
                let cap = self.inv.stack_size(st.item);
                let left = st.count - self.inv.insert(&mut self.ents, self.space.docks[k].inv, st, cap, None);
                if player.is_none() {
                    self.dock_put(id, ItemStack { count: left, ..st });
                } else {
                    self.give(player, ItemStack { count: left, ..st });
                }
            }
        }
        // Arms that take through a bay may have another store now.
        for i in 0..self.space.bays.len() {
            let b = self.space.bays[i];
            if b.unloads && here(self, b.id) {
                let r = self.rect_of(b.id).expect("a live entity");
                self.touched(surface, r);
            }
        }
    }

    /// Where arms take from through a bay.
    pub(crate) fn bay_store(&self, i: usize) -> Option<InvId> {
        let b = self.space.bays[i];
        self.dock_row(b.owner).filter(|_| b.unloads).map(|k| self.space.docks[k].inv)
    }

    // --- rocket silos -------------------------------------------------------------------------

    pub(crate) fn silo_row(&self, id: EntityId) -> Option<usize> {
        self.space.silos.binary_search_by_key(&id, |s| s.id).ok()
    }
    pub(crate) fn silo_cargo(&self, id: EntityId) -> Option<InvId> {
        self.silo_row(id).map(|k| self.space.silos[k].cargo)
    }
    pub(crate) fn silo_logi(&self, id: EntityId) -> Option<usize> {
        self.silo_row(id).map(|k| self.space.silos[k].logi).filter(|&l| l != NIL).map(|l| l as usize)
    }
    pub(crate) fn silo_set_logi(&mut self, id: EntityId, l: u32) {
        if let Some(k) = self.silo_row(id) {
            self.space.silos[k].logi = l;
        }
    }

    fn silo_join(&mut self, id: EntityId, i: usize) {
        let info = *self.ents.info(id).expect("just located");
        let proto = self.protos.space.silos[&info.proto];
        let k = match self.space.silos.binary_search_by_key(&id, |s| s.id) {
            Ok(k) => k,
            Err(k) => {
                let cargo = self.inv.alloc(proto.slots, false);
                self.crafter_mark_silo(i);
                let logi = if proto.logistic { self.logi_chest_insert(id, &info, 5, cargo) } else { NIL };
                let row = SiloRow {
                    id,
                    silo: SiloId::NONE,
                    cargo,
                    logi,
                    parts: 0,
                    need: proto.parts.max(1),
                    rocket: rocket::NONE,
                    due: 0,
                    automatic: false,
                    task: Key::NONE,
                    known: vec![],
                };
                self.space.silos.insert(k, row);
                k
            }
        };
        if let Some(at) = self.space.place_of(info.surface).filter(|_| self.space.silos[k].silo.is_none()) {
            if let Ok(s) = self.space.core.add_silo(at, info.force, id.0) {
                self.space.silos[k].silo = s;
                let _ = self.space.core.set_silo_ready(s, self.space.silos[k].rocket == rocket::READY);
            }
        }
        self.ents.enqueue(id);
    }

    fn silo_leave(&mut self, id: EntityId, player: PlayerId) {
        let Some(k) = self.silo_row(id) else { return };
        self.unsettle(id);
        let s = self.space.silos[k].clone();
        if s.silo.is_some() {
            let _ = self.space.core.remove_silo(s.silo);
        }
        self.logi_side_remove(s.logi as usize, player);
        self.space.silos.remove(k);
        self.give_all(s.cargo, player);
        self.inv.release(&mut self.ents, s.cargo);
    }

    /// Its machine finished `n` rocket parts.
    pub(crate) fn silo_parts(&mut self, id: EntityId, n: u32) {
        if let Some(k) = self.silo_row(id) {
            self.space.silos[k].parts += n;
            self.silo_advance(k);
        }
    }

    /// Raise the next rocket if there is place and parts for one, and have the
    /// machine make parts as long as they are of use.
    pub(crate) fn silo_advance(&mut self, k: usize) {
        let mut used = 0;
        let s = &mut self.space.silos[k];
        if s.rocket == rocket::NONE && s.parts >= s.need {
            used = s.need;
            s.parts -= s.need;
            s.rocket = rocket::RAISING;
            let proto = self.ents.info(s.id).map_or(EntityProtoId::NONE, |i| i.proto);
            let ticks = self.protos.space.silos.get(&proto).map_or(1, |p| p.raise_ticks.max(1));
            s.due = self.now + ticks as Tick;
            self.wheel.schedule(s.due, SPACE, SILO_TOKEN + s.id.0);
        }
        let (id, held) = (s.id, s.parts >= s.need);
        if let Some(i) = self.crafter_row(id) {
            if used > 0 {
                self.silo_use(i, used);
            }
            self.crafter_hold(i, held);
        }
    }

    pub(crate) fn silo_raised(&mut self, id: EntityId) {
        let Some(k) = self.silo_row(id) else { return };
        let s = &mut self.space.silos[k];
        if s.rocket == rocket::RAISING && s.due == self.now {
            s.rocket = rocket::READY;
            let _ = self.space.core.set_silo_ready(s.silo, true);
            self.changed(id);
        }
    }

    /// Its cargo may have changed.
    pub(crate) fn silo_wake(&mut self, id: EntityId) {
        let Some(k) = self.silo_row(id) else { return };
        if let Some(l) = self.silo_logi(id) {
            self.chest_tidy(l);
            self.chest_report(l);
        }
        let Self { space, inv, .. } = self;
        let s = &mut space.silos[k];
        let mut now = std::mem::take(&mut space.needs);
        tally_keys(inv.slots(s.cargo), &mut now);
        if s.silo.is_some() && now != s.known {
            differences(&s.known, &now, |key, n| {
                let _ = space.core.set_silo_stock(s.silo, key, n);
            });
            s.known.clear();
            s.known.extend_from_slice(&now);
        }
        now.clear();
        space.needs = now;
    }

    /// Arms that found nothing it wants look again.
    pub(crate) fn silo_arms(&mut self, id: EntityId) {
        let Some(k) = self.silo_row(id) else { return };
        self.inv.wake_remove(&mut self.ents, self.space.silos[k].cargo);
        if let Some(i) = self.crafter_row(id) {
            self.inv.wake_remove(&mut self.ents, self.crafters.hot[i].input);
        }
    }

    /// What of an item it would load: the inventory, how many, and the slot cap.
    pub(crate) fn silo_target(&self, id: EntityId, item: ItemId, q: QualityId, most: u32) -> Option<(InvId, u32, u32)> {
        let s = &self.space.silos[self.silo_row(id)?];
        let p = self.protos.items.get(item.idx())?;
        let slots = self.inv.slots(s.cargo);
        let want = if s.automatic {
            if s.task != Key::new(item, q) {
                return None;
            }
            let held: u32 = slots.iter().filter(|x| x.holds(item, q)).map(|x| x.count).sum();
            self.protos.rocket_load(item).saturating_sub(held)
        } else if self.crafter_row(id).is_some_and(|i| self.crafter_input_caps(i, item, q).is_some()) {
            // VERIFY: arms that feed the machine do not fill the rocket.
            return None;
        } else if p.weight > 0.0 {
            let load: f64 = slots.iter().filter(|x| x.count > 0).map(|x| x.count as f64 * self.protos.items[x.item.idx()].weight).sum();
            f2i((self.protos.space.rocket_lift as f64 - load) / p.weight).clamp(0, u32::MAX as i64) as u32
        } else {
            most
        };
        let room = self.inv.space_for(s.cargo, item, q, p.stack_size, want.min(most));
        Some((s.cargo, room, p.stack_size))
    }

    /// The rocket is gone, with `count` of `key` that the crate chose.
    pub(crate) fn silo_sends(&mut self, id: EntityId, key: Key, count: u32) {
        let Some(k) = self.silo_row(id) else { return };
        let cargo = self.space.silos[k].cargo;
        let got = self.inv.remove(&mut self.ents, cargo, count, None, |s| s.holds(key.item(), key.quality()));
        debug_assert_eq!(got.count, count, "the crate knew what was there");
        self.silo_empty(k);
    }
    fn silo_empty(&mut self, k: usize) {
        self.space.silos[k].rocket = rocket::NONE;
        self.silo_advance(k);
        let id = self.space.silos[k].id;
        self.ents.enqueue(id);
        self.silo_arms(id);
        self.unsettle(id);
    }

    /// Send up as much of the cargo as the rocket lifts, slot by slot.
    pub(crate) fn launch_rocket(&mut self, id: EntityId, p: PlatformId) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let k = self.silo_row(id).ok_or(Reject::NotSupported)?;
        let (silo, inv) = (self.space.silos[k].silo, self.space.silos[k].cargo);
        if self.space.silos[k].rocket != rocket::READY || silo.is_none() {
            return Err(Reject::NoRocket);
        }
        let mut left = self.protos.space.rocket_lift as f64;
        let mut load: Vec<(Key, u32)> = vec![];
        for s in self.inv.slots(inv).iter().filter(|s| s.count > 0) {
            let w = self.protos.items[s.item.idx()].weight;
            let n = if w > 0.0 { f2i(left / w).clamp(0, s.count as i64) as u32 } else { s.count };
            left -= n as f64 * w;
            if n > 0 {
                change(&mut load, Key::new(s.item, s.quality), n);
            }
        }
        let wild = self.space.platforms[p.idx()].hub.is_none();
        let pack = self.protos.space.starter.item;
        if wild && (pack.is_none() || !load.iter().any(|l| l.0.item() == pack)) {
            return Err(Reject::NotSupported);
        }
        let pod = self.space.core.launch(silo, p, &load, 0).map_err(|_| Reject::NotThere)?;
        for (key, n) in load {
            self.inv.remove(&mut self.ents, inv, n, None, |s| s.holds(key.item(), key.quality()));
        }
        self.silo_empty(k);
        self.events.push(crate::Event::PodSent { pod: pod.0, from: id });
        Ok(())
    }

    pub(crate) fn silo_set_automatic(&mut self, id: EntityId, on: bool) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let k = self.silo_row(id).ok_or(Reject::NotSupported)?;
        let s = &mut self.space.silos[k];
        if std::mem::replace(&mut s.automatic, on) == on {
            return Ok(());
        }
        s.task = Key::NONE;
        if s.logi != NIL {
            self.set_requests(id, vec![])?;
            self.set_request_rules(id, SILO_RULES)?;
        }
        self.silo_arms(id);
        self.unsettle(id);
        Ok(())
    }

    /// Look anew at what the silos around this one are to bring.
    fn unsettle(&mut self, id: EntityId) {
        let Some(info) = self.ents.info(id) else { return };
        if let Some(at) = self.space.place_of(info.surface) {
            let here = (at, info.force);
            if !self.space.unsettled.contains(&here) {
                self.space.unsettled.push(here);
            }
        }
    }

    /// Share out what is lacking overhead. See the head of this file.
    pub(crate) fn settle_silos(&mut self) {
        let Some((at, force)) = self.space.unsettled.pop() else { return };
        self.space.unsettled.retain(|u| *u != (at, force));
        let mut needs = std::mem::take(&mut self.space.needs);
        needs.clear();
        for (l, f, key, missing) in self.space.core.demands() {
            let load = self.protos.rocket_load(key.item());
            if (l, f) == (at, force) && load > 0 {
                needs.push((key, missing.div_ceil(load)));
            }
        }
        let Some(ground) = self.surface_at(at) else {
            self.space.needs = needs;
            return;
        };
        let mine = |w: &World, k: usize| {
            let s = &w.space.silos[k];
            s.automatic && w.ents.info(s.id).is_some_and(|i| i.surface == ground && i.force == force)
        };
        let mut news: Vec<EntityId> = vec![];
        for k in 0..self.space.silos.len() {
            let task = self.space.silos[k].task;
            if task.is_none() || !mine(self, k) {
                continue;
            }
            match needs.iter_mut().find(|n| n.0 == task && n.1 > 0) {
                Some(n) => n.1 -= 1,
                None => {
                    self.space.silos[k].task = Key::NONE;
                    news.push(self.space.silos[k].id);
                }
            }
        }
        for ready in [true, false] {
            for k in 0..self.space.silos.len() {
                let s = &self.space.silos[k];
                if s.task.is_some() || (s.rocket == rocket::READY) != ready || !mine(self, k) {
                    continue;
                }
                let Some(n) = needs.iter_mut().find(|n| n.1 > 0) else { break };
                n.1 -= 1;
                self.space.silos[k].task = n.0;
                news.push(self.space.silos[k].id);
            }
        }
        needs.clear();
        self.space.needs = needs;
        news.sort_unstable();
        news.dedup();
        for id in news {
            let task = self.space.silos[self.silo_row(id).expect("just seen")].task;
            if self.silo_logi(id).is_some() {
                let load = || RequestFilter { item: task.item(), quality: task.quality(), min: self.protos.rocket_load(task.item()), max: NO_MAX };
                let filters = if task.is_some() { vec![load()] } else { vec![] };
                let all = RequestSection { active: true, multiplier: crate::robots::TIMES_ONE, group: String::new(), filters };
                let _ = self.set_requests(id, vec![all]);
                // What an earlier task left makes way for the next one.
                let _ = self.set_request_rules(id, RequestRules { trash_unrequested: task.is_some(), ..SILO_RULES });
            }
            self.silo_arms(id);
        }
    }

    // --- collectors ------------------------------------------------------------------------------

    fn collector_proto(&self, i: usize) -> (&CollectorProto, &QualityProto) {
        let info = self.ents.info(self.space.collectors[i].id).expect("row without entity");
        match &self.protos.entities[info.proto.idx()].data {
            EntityData::Collector { c } => (c, &self.protos.qualities[info.quality.idx()]),
            _ => unreachable!("collector row with another prototype"),
        }
    }

    fn collector_join(&mut self, i: usize) {
        let row = self.space.collectors[i];
        let info = *self.ents.info(row.id).expect("row without entity");
        let Some(p) = self.space.platform_on(info.surface).filter(|_| row.collector.is_none()) else { return };
        let (c, q) = self.collector_proto(i);
        let at = turned(c.centre, info.dir);
        let spec = CollectorSpec {
            centre: Pos::new(info.pos.x + at.x, info.pos.y + at.y),
            reach: c.reach,
            arms: row.arms,
            arm_speed: c.arm_speed + c.arm_speed_per_level * q.level,
            accept: 0,
        };
        if let Ok(id) = self.space.core.add_collector(p, spec) {
            let r = &mut self.space.collectors[i];
            (r.platform, r.collector) = (p, id);
        }
        // Accepted from the next look at the clocks on.
        self.space.moved = true;
    }

    /// Tell the crate what a collector would take now.
    pub(crate) fn collector_refresh(&mut self, i: usize) {
        let r = self.space.collectors[i];
        if r.collector.is_none() {
            return;
        }
        let (mut accept, mut full) = (0u64, false);
        if self.clocks.step(r.clock) > 0 && self.circuit_enabled(r.id) {
            for (k, a) in self.protos.space.asteroids.iter().enumerate() {
                if a.item.is_none() || a.chunk.is_none() || r.kinds >> k & 1 == 0 {
                    continue;
                }
                // Room for all arms: they set out without asking each other.
                let cap = self.inv.stack_size(a.item);
                match self.inv.space_for(r.inv, a.item, self.protos.plain(), cap, r.arms) >= r.arms {
                    true => accept |= 1 << k,
                    false => full = true,
                }
            }
        }
        let _ = self.space.core.set_collector_accept(r.platform, r.collector, accept);
        if full {
            self.sleep_link(r.id, 0, r.inv, WaitKind::InvRemove);
        }
    }

    /// Clocks stopped or started, or collectors changed theirs.
    pub(crate) fn collectors_power(&mut self) {
        self.space.moved = false;
        (0..self.space.collectors.len()).for_each(|i| self.collector_refresh(i));
    }

    pub(crate) fn collector_draw(&self, i: usize) -> u64 {
        let c = self.collector_proto(i).0;
        c.usage + c.source.drain + c.arm_usage * self.space.collectors[i].out as u64
    }

    fn collector_of(&self, p: PlatformId, c: CollectorId) -> Option<usize> {
        self.space.collectors.iter().position(|r| (r.platform, r.collector) == (p, c))
    }
    /// An arm set out, or came back.
    pub(crate) fn arm_moved(&mut self, p: PlatformId, c: CollectorId, out: bool) {
        let Some(i) = self.collector_of(p, c) else { return };
        let r = &mut self.space.collectors[i];
        r.out = if out { r.out + 1 } else { r.out.saturating_sub(1) };
        let (id, draw) = (r.id, self.collector_draw(i));
        self.grid.set_draw(id, draw);
    }
    pub(crate) fn chunk_stored(&mut self, p: PlatformId, c: CollectorId, kind: AsteroidKind) {
        let (Some(i), Some(a)) = (self.collector_of(p, c), self.protos.space.asteroids.get(kind.idx())) else { return };
        let st = ItemStack { item: a.item, quality: self.protos.plain(), count: 1 };
        if st.item.is_some() {
            let (inv, cap) = (self.space.collectors[i].inv, self.inv.stack_size(st.item));
            let n = self.inv.insert(&mut self.ents, inv, st, cap, None);
            if let Some(info) = self.ents.info(self.space.collectors[i].id) {
                let row = self.stats.row(info.surface, info.force);
                self.stats.add_item(row, Count::Made, st.item, st.quality, n as u64);
            }
        }
        self.collector_refresh(i);
    }

    pub(crate) fn collector_filter(&mut self, id: EntityId, chunks: &[AsteroidChunkId]) -> Result<(), Reject> {
        let Some((Class::Collector, i)) = self.ents.locate(id) else {
            return Err(if self.ents.locate(id).is_some() { Reject::NotSupported } else { Reject::NoSuchEntity });
        };
        let mut kinds = 0;
        for &c in chunks {
            kinds |= 1 << self.protos.space.chunk_kind(c).ok_or(Reject::BadPrototype)?.0;
        }
        self.space.collectors[i].kinds = if chunks.is_empty() { u64::MAX } else { kinds };
        self.collector_refresh(i);
        Ok(())
    }

    // --- thrusters -------------------------------------------------------------------------------

    /// A platform would leave but for thrust: hear of the fluid its thrusters
    /// lack.
    pub(crate) fn await_thrust(&mut self, p: PlatformId) {
        for k in 0..self.space.platforms[p.idx()].thrusters.len() {
            let id = self.space.platforms[p.idx()].thrusters[k];
            if let Some((Class::Thruster, i)) = self.ents.locate(id) {
                self.await_fluid(i);
            }
        }
    }
    /// VERIFY: it wants its tanks up to the lowest level it is rated for.
    fn await_fluid(&mut self, i: usize) {
        let t = self.space.thrusters[i];
        let Some(info) = self.ents.info(t.id) else { return };
        let EntityData::Thruster { low, .. } = self.protos.entities[info.proto.idx()].data else { return };
        for (tap, tank) in t.taps.iter().zip(&self.protos.plans[info.proto.idx()]) {
            let Some(seg) = tap.is_some().then(|| self.pipes.net.tap_segment(*tap)).flatten() else { continue };
            let need = (self.pipes.net.info(seg).capacity as u128 * low.level as u128 >> 16) as u64;
            if self.pipes.net.wait_take(*tap, tank.filter, need.max(1)) {
                return;
            }
        }
    }

    /// New, or fluid came.
    pub(crate) fn thruster_wake(&mut self, i: usize) {
        let t = self.space.thrusters[i];
        let waits = t.platform.is_some() && self.space.core.platform(t.platform).is_some_and(|v| v.state == State::NoThrust);
        if waits {
            if thrust_of(&t, &self.pipes, &self.protos, &self.ents).1 > 0 {
                let _ = self.space.core.touch(t.platform, false);
            } else {
                self.await_fluid(i);
            }
        }
    }

    /// Burn fluid for `used` of the `offered` thrust, each thruster its share.
    pub(crate) fn burn_thrust(&mut self, p: PlatformId, used: u64, offered: u64) {
        let World { space, pipes, protos, ents, now, .. } = self;
        let mut burns = std::mem::take(&mut space.burns);
        // All of it is reckoned from what the crate was told, then taken.
        for id in &space.platforms[p.idx()].thrusters {
            let Some((Class::Thruster, i)) = ents.locate(*id) else { continue };
            let t = &mut space.thrusters[i];
            let usage = thrust_of(t, pipes, protos, ents).0;
            let part = (usage as u128 * used as u128).div_ceil(offered.max(1) as u128) as u64;
            (t.burnt, t.at) = (part, *now);
            burns.push((t.taps, part));
        }
        for (taps, n) in burns.drain(..).filter(|b| b.1 > 0) {
            for t in taps {
                let got = pipes.net.take(t, n).amount;
                debug_assert_eq!(got, n, "a thruster counts on its own tanks only");
            }
        }
        space.burns = burns;
    }

    /// The place a silo starts from.
    pub(crate) fn silo_place(&self, id: EntityId) -> Option<LocationId> {
        self.space.place_of(self.ents.info(id)?.surface)
    }
}

/// Totals per item, by key.
fn tally_keys(slots: &[crate::inventory::Slot], out: &mut Vec<(Key, u32)>) {
    out.clear();
    for s in slots.iter().filter(|s| s.count > 0) {
        change(out, Key::new(s.item, s.quality), s.count);
    }
}

/// Calls `f` for each item whose count is not the one last told.
fn differences(old: &[(Key, u32)], new: &[(Key, u32)], mut f: impl FnMut(Key, u32)) {
    for &(key, n) in new.iter().filter(|e| !old.contains(e)) {
        f(key, n);
    }
    for &(key, _) in old.iter().filter(|o| !new.iter().any(|n| n.0 == o.0)) {
        f(key, 0);
    }
}
