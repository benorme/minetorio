//! Prototype facts kept beside the entity prototypes, clocks that start, stop
//! or slow, and the energy store of roboports.
//!
//! **Roboport store.** A roboport lives off its own store, which the grid tops
//! up. While the grid gives all it is asked for and the store is full, nothing
//! happens here. Otherwise the port is on a list and its store is reckoned up
//! once a tick. An empty store takes the port out of its network, and it comes
//! back at the level its prototype names. Robots charge from the store, so for
//! them time runs at full speed as long as the port is active.

use crate::entity::Class;
use crate::job::{Follower, CLOCK_ONE};
use crate::proto::*;
use crate::world::World;
use std::collections::BTreeMap;
use tp_base::*;

/// Values of [`Extras::priority`].
pub mod priority {
    /// Served first.
    pub const PRIMARY: u8 = 0;
    /// The default.
    pub const SECONDARY: u8 = 1;
    /// Served from what generation is left over, never from accumulators.
    pub const TERTIARY: u8 = 2;
}

rule_struct! {
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct StoreProto {
        /// Micro-joules, and the most it takes per tick.
        pub capacity: u64,
        pub input: u64,
        /// An empty one is out of action until it holds this much again.
        pub restart: u64,
    }
}

rule_struct! {
    /// Filled by the importer. All may stay empty.
    #[derive(Clone, Debug, Default)]
    pub struct Extras {
        /// Consumers that are not `SECONDARY`.
        pub priority: BTreeMap<EntityProtoId, u8>,
        /// Roboports with an energy store.
        pub stores: BTreeMap<EntityProtoId, StoreProto>,
        /// Beacons whose `profile` goes by the number of beacons of their own
        /// kind on a machine. For others it is the number of all beacons.
        pub own_kind_beacons: Vec<EntityProtoId>,
        /// Things that visibly join their like, such as walls and gates: those
        /// with the same number join.
        pub joins: BTreeMap<EntityProtoId, u8>,
        /// Of a surface whose land is made up. No length if nobody said.
        pub day: crate::surface::Day,
        /// What items lay on the ground.
        // In an older world for which no rules are kept nothing can be laid.
        pub floors: crate::floors::FloorProtos [since form::FLOORS, else Default::default()],
    }
}

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct Store {
        pub(crate) level: u64,
        /// What it asked of the grid for this tick.
        asked: u64,
        active: bool,
        /// On `Watch::busy`.
        busy: bool,
    }
}

state_struct! {
    #[derive(Default)]
    pub struct Watch {
        /// By clock: 0 stands still, 1 is slow, 2 runs at full speed.
        pace: Vec<u8>,
        pub(crate) stores: BTreeMap<EntityId, Store>,
        /// Stores to reckon up every tick, in id order.
        busy: Vec<EntityId>,
    }
}

impl World {
    /// After the power stage: tell those concerned that a clock changed its
    /// pace.
    pub(crate) fn watch_clocks(&mut self) {
        let (mut slower, mut switched) = (false, false);
        let pace = |step: u64| match step {
            0 => 0u8,
            CLOCK_ONE => 2,
            _ => 1,
        };
        self.clocks.follow(Follower::Watch, &mut self.watch.pace, pace, |old, new| {
            slower = true;
            switched |= old.is_none_or(|old| (old == 0) != (new == 0));
        });
        if switched || self.beacons.moved {
            self.beacons_power();
        }
        // --- space ---
        if switched || self.space.moved {
            self.collectors_power();
        }
        if slower && !self.watch.stores.is_empty() {
            let all: Vec<EntityId> = self.watch.stores.keys().copied().collect();
            all.into_iter().for_each(|id| self.store_wake(id));
        }
        self.run_stores();
    }

    // --- roboport stores ----------------------------------------------------------

    fn store_proto(&self, id: EntityId) -> Option<StoreProto> {
        self.protos.extra.stores.get(&self.ents.info(id)?.proto).copied()
    }

    /// A new roboport. True if it has a store, which starts out with a tenth of
    /// what it holds and works at once, as measured in the original; only one
    /// that ran dry waits for the level at which it starts again.
    pub(crate) fn store_insert(&mut self, id: EntityId) -> bool {
        let proto = self.store_proto(id);
        let has = proto.is_some();
        if let Some(p) = proto {
            self.watch.stores.insert(id, Store { level: p.capacity / 10, asked: 0, active: true, busy: false });
            self.store_wake(id);
        }
        has
    }
    pub(crate) fn store_remove(&mut self, id: EntityId) {
        self.watch.stores.remove(&id);
        self.watch.busy.retain(|e| *e != id);
    }
    pub(crate) fn store_wake(&mut self, id: EntityId) {
        let Some(s) = self.watch.stores.get_mut(&id).filter(|s| !s.busy) else { return };
        s.busy = true;
        if let Err(at) = self.watch.busy.binary_search(&id) {
            self.watch.busy.insert(at, id);
        }
    }

    /// Draw of a roboport with a store: what it uses, and what tops it up.
    pub(crate) fn store_draw(&self, id: EntityId, used: u64) -> Option<u64> {
        let (s, p) = (self.watch.stores.get(&id)?, self.store_proto(id)?);
        Some((used + (p.capacity - s.level.min(p.capacity))).min(p.input.max(1)))
    }

    fn run_stores(&mut self) {
        if self.watch.busy.is_empty() {
            return;
        }
        let mut busy = std::mem::take(&mut self.watch.busy);
        busy.retain(|&id| self.run_store(id));
        self.watch.busy = busy;
    }

    /// One tick of one store. False once it is full and the grid keeps up.
    fn run_store(&mut self, id: EntityId) -> bool {
        let (Some(i), Some(p)) = (self.roboport_row(id), self.store_proto(id)) else { return false };
        let clock = self.robots.ports[i].clock;
        let step = self.clocks.step(clock);
        let used = self.roboport_use(i);
        let s = self.watch.stores.get_mut(&id).expect("listed while it exists");
        let got = (s.asked as u128 * step as u128 / CLOCK_ONE as u128) as u64;
        // One that is out of action only fills up.
        let spent = if s.active { used } else { 0 };
        let have = s.level.saturating_add(got);
        let empty = s.active && have < spent;
        s.level = have.saturating_sub(spent).min(p.capacity);
        let active = if s.active { !empty } else { s.level >= p.restart.min(p.capacity) };
        let turned = active != s.active;
        s.active = active;
        let full = s.level == p.capacity;
        if turned {
            self.roboport_active(i, active);
        }
        let draw = self.roboport_draw(i);
        self.watch.stores.get_mut(&id).expect("listed while it exists").asked = draw;
        self.grid.set_draw(id, draw);
        let stay = !full || step < CLOCK_ONE || turned || draw > p.input;
        self.watch.stores.get_mut(&id).expect("listed while it exists").busy = stay;
        stay
    }

    /// Set a store's level before the first tick.
    pub(crate) fn store_set(&mut self, id: EntityId, uj: u64) -> bool {
        let (Some(i), Some(p)) = (self.roboport_row(id), self.store_proto(id)) else { return false };
        let s = self.watch.stores.get_mut(&id).expect("every such port has one");
        s.level = uj.min(p.capacity);
        // Whether an exported one was out of action is not known; one that has
        // anything left is taken to be working.
        let active = s.level > 0;
        let turned = std::mem::replace(&mut s.active, active) != active;
        if turned {
            self.roboport_active(i, active);
        }
        let draw = self.roboport_draw(i);
        self.watch.stores.get_mut(&id).expect("every such port has one").asked = draw;
        self.grid.set_draw(id, draw);
        self.store_wake(id);
        true
    }

    /// Energy stored in a roboport in micro-joules, and its capacity.
    pub fn roboport_energy(&self, id: EntityId) -> Option<(u64, u64)> {
        Some((self.watch.stores.get(&id)?.level, self.store_proto(id)?.capacity))
    }
    /// What an entity shows itself joined to, a bit each for north, east, south
    /// and west: walls and gates here, pipes in `joined_sides`.
    pub(crate) fn wall_sides(&self, id: EntityId) -> u16 {
        let Some(info) = self.ents.info(id) else { return 0 };
        let joins = &self.protos.extra.joins;
        let Some(own) = joins.get(&info.proto) else { return 0 };
        let (r, s) = (self.rect(info), &self.surfaces[info.surface.idx()]);
        let beside = |x: i32, y: i32| {
            let e = s.at(x, y);
            e.is_some() && e != id && self.ents.info(e).is_some_and(|o| joins.get(&o.proto) == Some(own))
        };
        let row = |y: i32| (r.x0..r.x0 + r.w).any(|x| beside(x, y));
        let column = |x: i32| (r.y0..r.y0 + r.h).any(|y| beside(x, y));
        row(r.y0 - 1) as u16 | (column(r.x0 + r.w) as u16) << 1 | (row(r.y0 + r.h) as u16) << 2 | (column(r.x0 - 1) as u16) << 3
    }

    /// Mask of everything beside a footprint that has one, before an edit.
    pub(crate) fn masks_around(&self, s: SurfaceId, r: crate::surface::TileRect) -> Vec<(EntityId, u16)> {
        let mut v = vec![];
        self.visit(s, r.grown(1), |id, class, _| {
            let joins = self.ents.info(id).is_some_and(|i| self.protos.extra.joins.contains_key(&i.proto));
            if class == Class::Pipe || joins {
                v.push((id, self.shape_code(id)));
            }
        });
        v
    }
    /// After the edit: announce those that look different now.
    pub(crate) fn masks_changed(&mut self, before: Vec<(EntityId, u16)>, but: EntityId) {
        for (id, mask) in before {
            if id != but && self.ents.locate(id).is_some() && self.shape_code(id) != mask {
                self.changed(id);
            }
        }
    }
}

impl Prototypes {
    /// Priority of an electric consumer; see [`priority`].
    pub fn priority_of(&self, id: EntityProtoId) -> u8 {
        self.extra.priority.get(&id).copied().unwrap_or(priority::SECONDARY).min(priority::TERTIARY)
    }
}
