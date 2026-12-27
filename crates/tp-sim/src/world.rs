//! The world: storage, the tick, actions, snapshots.

use crate::action::*;
use crate::crafter::Crafters;
use crate::entity::*;
use crate::inventory::*;
use crate::job::{ClockId, Clocks, Job};
use crate::proto::*;
use crate::snap::Snap;
use crate::stats::Stats;
use crate::surface::{Surface, TileRect};
use crate::timing::{Stage, StageTimes};
use crate::wheel::{TimerEvent, Wheel, BLOCK};
use std::collections::BTreeMap;
use std::sync::Arc;
use tp_base::*;

/// Bump on any change to saved fields or to the tick order.
pub const SNAPSHOT_VERSION: u32 = 1;
const MAGIC: u32 = u32::from_le_bytes(*b"TPSW");
/// Largest coordinate that can be built on, in position units.
const EDGE: u32 = 1 << 30;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct InertRow { pub id: EntityId }
}
state_struct! {
    #[derive(Clone, Copy, Debug)]
    pub struct ChestRow { pub id: EntityId, pub inv: InvId }
}
state_struct! {
    /// A consumer's electric draw changed by `delta` micro-joules per tick.
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct DrawChange { pub entity: EntityId, pub delta: i64 }
}
state_struct! {
    /// Mailbox from machines to the power stage.
    #[derive(Default)]
    pub struct PowerSeam {
        /// Written by machines, consumed by the next `stage_power`.
        pub(crate) draw_changes: Vec<DrawChange>,
    }
}

pub struct World {
    pub(crate) protos: Arc<Prototypes>,
    pub(crate) now: Tick,
    pub(crate) seed: u64,
    /// Random draws so far; with `seed` this is the whole generator state.
    pub(crate) draws: u64,
    pub(crate) clocks: Clocks,
    pub(crate) ents: Entities,
    pub(crate) inv: Inventories,
    pub(crate) wheel: Wheel,
    pub(crate) surfaces: Vec<Surface>,
    pub(crate) stats: Stats,
    pub(crate) power: PowerSeam,
    /// Fluid amounts held by machines, 1/65536 unit.
    pub(crate) fluids: RangePool<u64>,
    pub(crate) inert: Vec<InertRow>,
    pub(crate) chests: Vec<ChestRow>,
    pub(crate) crafters: Crafters,
    /// Saved but not hashed: peers may hold different future input.
    actions: BTreeMap<(Tick, (PlayerId, u32)), ActionKind>,
    /// Saved but not hashed: drained at the host's pace.
    events: Vec<Event>,
    pub(crate) times: StageTimes,
}

/// The hashed part of the world, in snapshot order. Add new classes here.
macro_rules! world_state {
    ($m:ident) => {
        $m!(now, seed, draws, clocks, ents, inv, wheel, surfaces, stats, power, fluids, inert, chests, crafters)
    };
}

/// One generator per draw, keyed by a counter, because `tp_base::Rng` cannot be
/// saved itself.
pub(crate) fn next_rng(seed: u64, draws: &mut u64) -> Rng {
    *draws += 1;
    Rng::new(seed ^ draws.wrapping_mul(0x9E37_79B9_7F4A_7C15))
}

impl World {
    pub fn new(protos: Arc<Prototypes>, seed: u64) -> World {
        let mut inv = Inventories::default();
        inv.set_stack_sizes(protos.items.iter().map(|(_, p)| p.stack_size).collect());
        World {
            protos,
            now: 0,
            seed,
            draws: 0,
            clocks: Clocks::default(),
            ents: Entities::default(),
            inv,
            wheel: Wheel::default(),
            surfaces: Vec::new(),
            stats: Stats::default(),
            power: PowerSeam::default(),
            fluids: RangePool::default(),
            inert: Vec::new(),
            chests: Vec::new(),
            crafters: Crafters::default(),
            actions: BTreeMap::new(),
            events: Vec::new(),
            times: StageTimes::default(),
        }
    }

    // --- the boundary ---------------------------------------------------------

    /// Queue an action for its stamped tick. Order of arrival does not matter.
    pub fn push_action(&mut self, a: Action) -> Result<(), PushError> {
        if a.tick < self.now {
            return Err(PushError::Late);
        }
        let key = (a.tick, (a.player, a.seq));
        if self.actions.contains_key(&key) {
            return Err(PushError::Duplicate);
        }
        self.actions.insert(key, a.kind);
        Ok(())
    }

    /// Move all events since the last drain into `out`, oldest first.
    pub fn drain_events(&mut self, out: &mut Vec<Event>) {
        out.append(&mut self.events);
    }

    // --- the tick ---------------------------------------------------------------

    /// Advance exactly one tick. The stage order is DESIGN section 5.
    pub fn tick(&mut self) {
        self.run(Stage::Actions, World::stage_actions);
        self.run(Stage::Power, World::stage_power);
        self.run(Stage::Deadlines, World::stage_deadlines);
        self.run(Stage::Belts, World::stage_belts);
        self.run(Stage::Wake, World::stage_wake);
        self.run(Stage::Fluids, World::stage_fluids);
        self.run(Stage::Circuits, World::stage_circuits);
        self.run(Stage::Trains, World::stage_trains);
        self.run(Stage::Robots, World::stage_robots);
        self.now += 1;
        self.times.ticks += 1;
    }

    #[inline]
    fn run(&mut self, stage: Stage, f: impl FnOnce(&mut World)) {
        let t = self.times.start();
        f(self);
        self.times.stop(stage, t);
    }

    fn stage_actions(&mut self) {
        while let Some(e) = self.actions.first_entry() {
            let (tick, (player, seq)) = *e.key();
            if tick > self.now {
                break;
            }
            let kind = e.remove();
            if let Err(why) = self.apply(player, kind) {
                self.events.push(Event::ActionRejected { player, seq, reason: why as u8 });
            }
        }
    }

    /// Seam: fold `power.draw_changes` into the networks and set each network
    /// clock's step to its satisfaction. Every clock then advances once.
    fn stage_power(&mut self) {
        self.power.draw_changes.clear();
        self.clocks.advance();
    }

    /// The wheel slot in insertion order, then each clock's queue while its head
    /// is due.
    fn stage_deadlines(&mut self) {
        let mut cursor = self.wheel.begin(self.now);
        while let Some(b) = self.wheel.next_block(&mut cursor) {
            self.times.events_fired += b.events().len() as u64;
            self.preload(b.events());
            b.events().iter().for_each(|e| self.fire(e));
        }
        let mut cursor = 0;
        while let Some(e) = self.clocks.pop_due(&mut cursor) {
            self.times.popped += 1;
            self.fire(&e);
        }
    }

    /// Read what a block of events is about to touch, one level of indirection
    /// at a time for the whole block, so the cache misses overlap instead of
    /// queueing up. Has no effect on state.
    #[inline]
    fn preload(&self, events: &[TimerEvent]) {
        let mut rows = [usize::MAX; BLOCK];
        for (r, e) in rows.iter_mut().zip(events) {
            if let Some((Class::Crafter, i)) = self.ents.locate(e.entity) {
                *r = i;
            }
        }
        let rows = &rows[..events.len()];
        self.crafters.preload(rows, &self.inv);
    }

    #[inline]
    fn fire(&mut self, e: &TimerEvent) {
        if let Some((class, i)) = self.ents.locate(e.entity) {
            if self.ents.token(e.entity) == e.token {
                self.on_timer(class, i);
            }
        }
    }

    // --- jobs -----------------------------------------------------------------------

    /// Fire this entity's timer when `job` is done: on the wheel while its clock
    /// runs at full speed, else in the clock's queue.
    #[inline]
    pub(crate) fn wait_for(&mut self, id: EntityId, job: &Job) {
        let token = self.ents.token(id);
        match self.clocks.due(job) {
            Some(at) => self.wheel.schedule(at, id, token),
            None => self.clocks.enqueue(job, id, token),
        }
    }

    /// For timer handlers: false if the clock slowed since the job was put on
    /// the wheel. The job then waits in the clock's queue; do nothing.
    #[inline]
    pub(crate) fn job_ready(&mut self, id: EntityId, job: &Job) -> bool {
        let done = job.done(self.clocks.value(job.clock));
        if !done {
            self.times.deferred += 1;
            self.clocks.enqueue(job, id, self.ents.token(id));
        }
        done
    }

    /// Seam for power topology changes: `id` now runs on `clock`, which reads
    /// `delta` more than its old one. Call during stage 1.
    pub(crate) fn shift_jobs(&mut self, id: EntityId, clock: ClockId, delta: i64) {
        match self.ents.locate(id) {
            Some((Class::Crafter, i)) => {
                self.crafters.hot[i].job.rehome(clock, delta);
                self.crafter_restart_timer(i);
            }
            Some((Class::Inert | Class::Chest, _)) | None => {}
        }
    }

    /// Seam: advance awake lanes; wake lane waiters with `ents.wake_list`.
    fn stage_belts(&mut self) {}

    fn stage_wake(&mut self) {
        let mut cursor = 0;
        while let Some(id) = self.ents.pop_wake(&mut cursor) {
            if let Some((class, i)) = self.ents.locate(id) {
                self.on_wake(class, i);
            }
        }
        self.times.woken += cursor as u64;
    }

    /// Seams for later phases. Anything they wake runs next tick.
    fn stage_fluids(&mut self) {}
    fn stage_circuits(&mut self) {}
    fn stage_trains(&mut self) {}
    fn stage_robots(&mut self) {}

    // --- class dispatch ---------------------------------------------------------

    fn on_timer(&mut self, class: Class, i: usize) {
        match class {
            Class::Crafter => self.crafter_timer(i),
            Class::Inert | Class::Chest => {}
        }
    }

    fn on_wake(&mut self, class: Class, i: usize) {
        match class {
            Class::Crafter => self.crafter_wake(i),
            Class::Inert | Class::Chest => {}
        }
    }

    fn class_insert(&mut self, class: Class, info: EntityInfo) -> EntityId {
        let protos = self.protos.clone();
        match (class, &protos.entities[info.proto.idx()].data) {
            (Class::Chest, EntityData::Chest { slots, .. }) => {
                let id = self.ents.add(info, class, self.chests.len() as u32);
                let power = protos.qualities[info.quality.idx()].power;
                let n = (*slots as i64 * power as i64 / BP as i64).clamp(0, u16::MAX as i64);
                self.chests.push(ChestRow { id, inv: self.inv.alloc(n as u16, false) });
                id
            }
            (Class::Crafter, EntityData::Crafter { c }) => {
                let id = self.ents.add(info, class, self.crafters.hot.len() as u32);
                self.crafter_insert(id, c, info.surface, info.force);
                id
            }
            _ => {
                let id = self.ents.add(info, Class::Inert, self.inert.len() as u32);
                self.inert.push(InertRow { id });
                id
            }
        }
    }

    /// Free the row, handing its contents to `player`.
    fn class_remove(&mut self, class: Class, i: usize, player: PlayerId) {
        match class {
            Class::Inert => {
                self.inert.swap_remove(i);
                if let Some(m) = self.inert.get(i) {
                    self.ents.moved(m.id, i as u32);
                }
            }
            Class::Chest => {
                let inv = self.chests[i].inv;
                self.give_all(inv, player);
                self.inv.release(&mut self.ents, inv);
                self.chests.swap_remove(i);
                if let Some(m) = self.chests.get(i) {
                    self.ents.moved(m.id, i as u32);
                }
            }
            Class::Crafter => self.crafter_remove(i, player),
        }
    }

    pub(crate) fn inventory_of(&self, id: EntityId, r: InvRole) -> Option<InvId> {
        let inv = match self.ents.locate(id)? {
            (Class::Inert, _) => return None,
            (Class::Chest, i) if r == role::MAIN => self.chests[i].inv,
            (Class::Chest, _) => return None,
            (Class::Crafter, i) => {
                let h = &self.crafters.hot[i];
                let (fuel, modules, burnt) = self.crafters.side_inventories(i);
                match r {
                    role::INPUT => h.input,
                    role::OUTPUT => h.output,
                    role::FUEL => fuel,
                    role::MODULES => modules,
                    role::BURNT => burnt,
                    _ => return None,
                }
            }
        };
        inv.is_some().then_some(inv)
    }

    pub(crate) fn crafter_row(&self, id: EntityId) -> Option<usize> {
        match self.ents.locate(id)? {
            (Class::Crafter, i) => Some(i),
            _ => None,
        }
    }

    /// Seam for beacons: replace the summed effect a machine receives.
    pub(crate) fn set_beacon_effects(&mut self, id: EntityId, e: Effects) {
        if let Some(i) = self.crafter_row(id) {
            self.crafter_set_beacon(i, e);
        }
    }

    // --- actions ------------------------------------------------------------------

    fn apply(&mut self, player: PlayerId, kind: ActionKind) -> Result<(), Reject> {
        match kind {
            ActionKind::CreateSurface {} => {
                let surface = SurfaceId(self.surfaces.len() as u16);
                self.surfaces.push(Surface::default());
                self.events.push(Event::SurfaceCreated { surface });
            }
            ActionKind::SetTiles { surface, cx, cy, tiles } => {
                let s = self.surfaces.get_mut(surface.idx()).ok_or(Reject::NoSuchSurface)?;
                let known = |t: &TileId| t.is_none() || t.idx() < self.protos.tiles.len();
                if tiles.len() != (CHUNK * CHUNK) as usize || !tiles.iter().all(known) {
                    return Err(Reject::BadPrototype);
                }
                let edge = EDGE / (FX * CHUNK) as u32;
                if cx.unsigned_abs() > edge || cy.unsigned_abs() > edge {
                    return Err(Reject::Blocked);
                }
                s.set_tiles(cx, cy, &tiles);
                self.events.push(Event::TilesChanged { surface, cx, cy });
            }
            ActionKind::Build { surface, proto, pos, dir, quality, force } => {
                self.build(EntityInfo { pos, proto, surface, dir, quality, force })?;
            }
            ActionKind::Mine { entity } => self.mine(entity, player)?,
            ActionKind::Rotate { entity, dir } => self.rotate(entity, dir)?,
            ActionKind::SetRecipe { entity, recipe, quality } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                let i = self.crafter_row(entity).ok_or(Reject::NotSupported)?;
                if !self.crafter_set_recipe(i, recipe, quality, player) {
                    return Err(Reject::BadRecipe);
                }
                self.events.push(Event::EntityChanged { entity });
            }
            ActionKind::PutStack { entity, role, slot, stack } => {
                let n = self.put_stack(entity, role, slot, stack)?;
                self.give(player, ItemStack { count: stack.count - n, ..stack });
            }
            ActionKind::TakeStack { entity, role, slot, item, count } => {
                self.ents.locate(entity).ok_or(Reject::NoSuchEntity)?;
                let inv = self.inventory_of(entity, role).ok_or(Reject::NotSupported)?;
                let only = (slot != ANY_SLOT).then_some(slot);
                let st = self.inv.remove(&mut self.ents, inv, count, only, |s| item.is_none() || s.item == item);
                self.give(player, st);
                self.modules_changed(entity, role);
            }
            ActionKind::SetFilter { entity, role, slot, item } => {
                let inv = self.chest_setting(entity, role)?;
                if item.is_some() && item.idx() >= self.protos.items.len() {
                    return Err(Reject::BadPrototype);
                }
                self.inv.set_filter(&mut self.ents, inv, slot, item);
                self.events.push(Event::EntityChanged { entity });
            }
            ActionKind::SetBar { entity, role, bar } => {
                let inv = self.chest_setting(entity, role)?;
                self.inv.set_bar(&mut self.ents, inv, bar);
                self.events.push(Event::EntityChanged { entity });
            }
        }
        Ok(())
    }

    /// Filters and bars exist on plain storage only.
    fn chest_setting(&self, id: EntityId, r: InvRole) -> Result<InvId, Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        if r != role::MAIN {
            return Err(Reject::NotSupported);
        }
        self.inventory_of(id, r).ok_or(Reject::NotSupported)
    }

    fn rect(&self, info: &EntityInfo) -> TileRect {
        TileRect::footprint(info.pos, self.protos.entities[info.proto.idx()].size(info.dir))
    }

    /// Whether an entity may stand here, ignoring `except` itself.
    fn placeable(&self, info: &EntityInfo, except: EntityId) -> Result<(), Reject> {
        let p = &self.protos.entities[info.proto.idx()];
        let s = &self.surfaces[info.surface.idx()];
        for (x, y) in self.rect(info).tiles() {
            let (tile, at) = (s.tile(x, y), s.at(x, y));
            let bad_ground = tile.is_some() && self.protos.tiles[tile.idx()].mask & p.mask != 0;
            if bad_ground || (p.solid && at.is_some() && at != except) {
                return Err(Reject::Blocked);
            }
        }
        Ok(())
    }

    fn build(&mut self, info: EntityInfo) -> Result<(), Reject> {
        self.surfaces.get(info.surface.idx()).ok_or(Reject::NoSuchSurface)?;
        let p = self.protos.entities.get(info.proto.idx()).ok_or(Reject::BadPrototype)?;
        self.protos.qualities.get(info.quality.idx()).ok_or(Reject::BadPrototype)?;
        if info.dir.0 > 15 || info.pos.x.unsigned_abs() > EDGE || info.pos.y.unsigned_abs() > EDGE {
            return Err(Reject::Blocked);
        }
        self.placeable(&info, EntityId::NONE)?;
        let (class, solid, rect) = (Class::of(&p.data), p.solid, self.rect(&info));
        let id = self.class_insert(class, info);
        let s = &mut self.surfaces[info.surface.idx()];
        if solid {
            s.cover(rect, id);
        } else {
            s.add_overlay(rect, id);
        }
        let EntityInfo { pos, proto, surface, dir, quality, .. } = info;
        self.events.push(Event::EntityBuilt { entity: id, surface, proto, pos, dir, quality });
        Ok(())
    }

    fn mine(&mut self, id: EntityId, player: PlayerId) -> Result<(), Reject> {
        let (class, i) = self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let info = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        let rect = self.rect(&info);
        cancel_wait(&mut self.ents, &mut self.inv, id);
        self.class_remove(class, i, player);
        self.ents.kill(id);
        let protos = self.protos.clone();
        let p = &protos.entities[info.proto.idx()];
        let s = &mut self.surfaces[info.surface.idx()];
        if p.solid {
            s.cover(rect, EntityId::NONE);
        } else {
            s.drop_overlay(rect, id);
        }
        for &(item, count) in &p.mined {
            self.give(player, ItemStack { item, quality: info.quality, count });
        }
        self.events.push(Event::EntityRemoved { entity: id, surface: info.surface, pos: info.pos });
        Ok(())
    }

    fn rotate(&mut self, id: EntityId, dir: Dir) -> Result<(), Reject> {
        let old = *self.ents.info(id).ok_or(Reject::NoSuchEntity)?;
        if dir.0 > 15 {
            return Err(Reject::NotSupported);
        }
        let new = EntityInfo { dir, ..old };
        let (from, to) = (self.rect(&old), self.rect(&new));
        if from != to {
            self.placeable(&new, id)?;
            let solid = self.protos.entities[old.proto.idx()].solid;
            let s = &mut self.surfaces[old.surface.idx()];
            if solid {
                s.cover(from, EntityId::NONE);
                s.cover(to, id);
            } else {
                s.drop_overlay(from, id);
                s.add_overlay(to, id);
            }
        }
        *self.ents.info_mut(id) = new;
        self.events.push(Event::EntityChanged { entity: id });
        Ok(())
    }

    /// A player puts a stack in by hand. Returns how much fitted.
    fn put_stack(&mut self, id: EntityId, r: InvRole, slot: u16, st: ItemStack) -> Result<u32, Reject> {
        let (class, i) = self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let inv = self.inventory_of(id, r).ok_or(Reject::NotSupported)?;
        let stack = self.protos.items.get(st.item.idx()).ok_or(Reject::BadPrototype)?.stack_size;
        self.protos.qualities.get(st.quality.idx()).ok_or(Reject::BadPrototype)?;
        let cap = match (class, r) {
            (Class::Chest, _) => stack,
            (Class::Crafter, role::INPUT) => self.crafter_input_caps(i, st.item, st.quality).map_or(0, |c| c.1),
            (Class::Crafter, role::FUEL) if self.crafter_burns(i, st.item) => stack,
            (Class::Crafter, role::MODULES) if self.crafter_takes_module(i, st.item) => 1,
            _ => 0,
        };
        let only = (slot != ANY_SLOT).then_some(slot);
        let n = self.inv.insert(&mut self.ents, inv, st, cap, only);
        self.modules_changed(id, r);
        Ok(n)
    }

    fn modules_changed(&mut self, id: EntityId, r: InvRole) {
        if let (role::MODULES, Some(i)) = (r, self.crafter_row(id)) {
            self.crafter_refresh(i);
        }
    }

    pub(crate) fn give(&mut self, player: PlayerId, stack: ItemStack) {
        if stack.count > 0 {
            self.events.push(Event::GiveItems { player, stack });
        }
    }
    /// Announce the contents of an inventory as given; the caller then frees or
    /// reshapes it.
    pub(crate) fn give_all(&mut self, inv: InvId, player: PlayerId) {
        if inv.is_some() {
            for s in self.inv.slots(inv).iter().filter(|s| s.count > 0) {
                self.events.push(Event::GiveItems { player, stack: s.stack() });
            }
        }
    }

    // --- read-only views ------------------------------------------------------------

    /// The next tick to run.
    pub fn now(&self) -> Tick {
        self.now
    }
    pub fn protos(&self) -> &Arc<Prototypes> {
        &self.protos
    }
    pub fn entities(&self) -> &Entities {
        &self.ents
    }
    pub fn stats(&self) -> &Stats {
        &self.stats
    }
    pub fn clock_value(&self, c: ClockId) -> u64 {
        self.clocks.value(c)
    }
    pub fn surface(&self, s: SurfaceId) -> Option<&Surface> {
        self.surfaces.get(s.idx())
    }
    /// Solid entity on a tile.
    pub fn entity_at(&self, s: SurfaceId, x: i32, y: i32) -> Option<EntityId> {
        self.surface(s).map(|s| s.at(x, y)).filter(|e| e.is_some())
    }
    pub fn slots(&self, id: EntityId, r: InvRole) -> Option<&[Slot]> {
        self.inventory_of(id, r).map(|i| self.inv.slots(i))
    }
    pub fn stage_times(&self) -> &StageTimes {
        &self.times
    }
    /// Reset the counters and turn clock reading on or off. Host-side
    /// bookkeeping, not sim state.
    pub fn set_timing(&mut self, on: bool) {
        self.times = StageTimes { enabled: on, ..Default::default() };
    }

    /// Heap use by part, for the layout report.
    pub fn heap_report(&self) -> [(&'static str, usize); 4] {
        [
            ("entities", self.ents.heap_bytes()),
            ("inventories", self.inv.heap_bytes()),
            ("wheel", self.wheel.heap_bytes()),
            ("crafters", self.crafters.heap_bytes()),
        ]
    }

    // --- snapshots --------------------------------------------------------------------

    /// Hash of every sim-visible field. Equal on all peers after equal ticks.
    pub fn checksum(&self) -> u64 {
        let mut h = Hasher64::default();
        macro_rules! feed { ($($f:ident),*) => { $(self.$f.feed(&mut h);)* } }
        world_state!(feed);
        h.finish()
    }

    /// Exact state, prototypes included, so a save stands on its own.
    pub fn save(&self) -> Vec<u8> {
        let mut w = Writer::default();
        w.u32(MAGIC);
        w.u32(SNAPSHOT_VERSION);
        self.protos.put(&mut w);
        macro_rules! put { ($($f:ident),*) => { $(self.$f.put(&mut w);)* } }
        world_state!(put);
        self.actions.put(&mut w);
        self.events.put(&mut w);
        let mut h = Hasher64::default();
        h.bytes(&w.buf);
        w.u64(h.finish());
        w.buf
    }

    pub fn load(buf: &[u8]) -> Result<World, SnapError> {
        let body = buf.len().checked_sub(8).ok_or(SnapError::Truncated)?;
        let mut r = Reader::new(&buf[..body]);
        if r.u32()? != MAGIC {
            return Err(SnapError::Invalid("not a world snapshot"));
        }
        if r.u32()? != SNAPSHOT_VERSION {
            return Err(SnapError::Invalid("snapshot version"));
        }
        let mut h = Hasher64::default();
        h.bytes(&buf[..body]);
        if Reader::new(&buf[body..]).u64()? != h.finish() {
            return Err(SnapError::Invalid("snapshot is damaged"));
        }
        let mut world = World::new(Arc::new(Prototypes::get(&mut r)?), 0);
        macro_rules! get { ($($f:ident),*) => { $(world.$f = Snap::get(&mut r)?;)* } }
        world_state!(get);
        world.actions = Snap::get(&mut r)?;
        world.events = Snap::get(&mut r)?;
        // `inv` was replaced whole, so its derived table is set again.
        world.inv.set_stack_sizes(world.protos.items.iter().map(|(_, p)| p.stack_size).collect());
        if !r.is_done() {
            return Err(SnapError::Invalid("trailing bytes"));
        }
        Ok(world)
    }
}
