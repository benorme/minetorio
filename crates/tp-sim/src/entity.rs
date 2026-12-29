//! Entity identity, the sleep/wake machinery, and the shared cold fields.

use crate::proto::EntityData;
use crate::snap::Snap;
use tp_base::*;

/// Storage class. Each has its own dense rows with swap-remove.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Class {
    /// Exists in the world (footprint, prototype, direction) but does nothing.
    Inert = 0,
    Chest = 1,
    Crafter = 2,
    /// Belts, undergrounds, splitters: everything that is only lanes.
    Belt = 3,
    Loader = 4,
    Inserter = 5,
    Drill = 6,
    Lab = 7,
    Pole = 8,
    /// Solar panels, generators and accumulators.
    Source = 9,
    // --- circuits ---
    /// Combinators, lamps, power switches, speakers, display panels.
    Device = 10,
    // --- fluids ---
    /// Pipes, tanks and heat pipes: everything that is only connections.
    Pipe = 11,
    /// Pumps and offshore pumps.
    Pump = 12,
    /// Boilers and heat exchangers.
    Boiler = 13,
    /// Generators that use up fluid or fuel.
    Generator = 14,
    Reactor = 15,
    // --- robots ---
    Roboport = 16,
    // --- rail ---
    Track = 17,
    RailSignal = 18,
    TrainStop = 19,
    /// Locomotives and wagons.
    Stock = 20,
    // --- world-fix ---
    Beacon = 21,
    // --- combat ---
    Turret = 22,
    Wall = 23,
    Gate = 24,
    Radar = 25,
    /// What creatures come from.
    Nest = 26,
    Tree = 27,
    // --- space ---
    CargoBay = 30,
    Thruster = 31,
    Collector = 32,
}

impl Class {
    pub const COUNT: usize = 31;
    const ALL: [Class; Class::COUNT] = [
        Class::Inert,
        Class::Chest,
        Class::Crafter,
        Class::Belt,
        Class::Loader,
        Class::Inserter,
        Class::Drill,
        Class::Lab,
        Class::Pole,
        Class::Source,
        Class::Device,
        Class::Pipe,
        Class::Pump,
        Class::Boiler,
        Class::Generator,
        Class::Reactor,
        // --- robots ---
        Class::Roboport,
        // --- rail ---
        Class::Track,
        Class::RailSignal,
        Class::TrainStop,
        Class::Stock,
        // --- world-fix ---
        Class::Beacon,
        // --- combat ---
        Class::Turret,
        Class::Wall,
        Class::Gate,
        Class::Radar,
        Class::Nest,
        Class::Tree,
        // --- space ---
        Class::CargoBay,
        Class::Thruster,
        Class::Collector,
    ];

    /// By the value of the class field. Ids may leave gaps.
    const BY_ID: [Class; 1 << (32 - CLASS_SHIFT)] = {
        let mut t = [Class::Inert; 1 << (32 - CLASS_SHIFT)];
        let mut i = 0;
        while i < Class::COUNT {
            t[Class::ALL[i] as usize] = Class::ALL[i];
            i += 1;
        }
        t
    };

    pub fn of(data: &EntityData) -> Class {
        match data {
            EntityData::Chest { .. } => Class::Chest,
            EntityData::Crafter { .. } => Class::Crafter,
            EntityData::Belt { kind: 3, .. } => Class::Loader,
            EntityData::Belt { .. } => Class::Belt,
            EntityData::Inserter { .. } => Class::Inserter,
            EntityData::Drill { .. } => Class::Drill,
            EntityData::Lab { .. } => Class::Lab,
            EntityData::Pole { .. } => Class::Pole,
            // --- fluids --- (pipes: see `Prototypes::class_of`)
            EntityData::Pump { .. } => Class::Pump,
            EntityData::Boiler { .. } => Class::Boiler,
            EntityData::Reactor { .. } => Class::Reactor,
            EntityData::Generator { fluid_per_tick, source, .. }
                if *fluid_per_tick > 0 || source.kind == crate::proto::source::BURNER =>
            {
                Class::Generator
            }
            EntityData::Solar { .. } | EntityData::Accumulator { .. } | EntityData::Generator { .. } => Class::Source,
            EntityData::Device { .. } => Class::Device,
            // --- robots ---
            EntityData::Roboport { .. } => Class::Roboport,
            // --- rail ---
            EntityData::Track { .. } => Class::Track,
            EntityData::RailSignal { .. } => Class::RailSignal,
            EntityData::TrainStop {} => Class::TrainStop,
            EntityData::Stock { .. } => Class::Stock,
            EntityData::Beacon { .. } => Class::Beacon,
            // --- combat ---
            EntityData::Turret { .. } => Class::Turret,
            EntityData::Wall {} => Class::Wall,
            EntityData::Gate {} => Class::Gate,
            EntityData::Radar { .. } => Class::Radar,
            EntityData::Nest { .. } => Class::Nest,
            EntityData::Tree { .. } => Class::Tree,
            // --- space ---
            EntityData::CargoBay { .. } => Class::CargoBay,
            EntityData::Thruster { .. } => Class::Thruster,
            EntityData::Collector { .. } => Class::Collector,
            _ => Class::Inert,
        }
    }
}

const CLASS_SHIFT: u32 = 26;
const DEAD: u32 = u32::MAX;
const NONE: u32 = u32::MAX;
/// Marks an entity's second waiter link.
const SECOND: u32 = 1 << 31;
/// Lane tokens use the top two bits of an entity id.
pub const MAX_ENTITIES: u32 = 1 << 30;

/// What a sleeping entity is registered on. Lane conditions are kept by the
/// belt network itself, which hands back a token (see `belts::token`).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum WaitKind {
    /// Something was added to an inventory.
    InvAdd = 0,
    /// Something was removed from an inventory.
    InvRemove = 1,
}

/// `WaitKind` in the top three bits, source index in the rest.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct WaitKey(u32);

impl WaitKey {
    pub const NONE: WaitKey = WaitKey(NONE);
    #[inline]
    pub fn new(kind: WaitKind, index: u32) -> WaitKey {
        debug_assert!(index < 1 << 29);
        WaitKey((kind as u32) << 29 | index)
    }
    pub fn kind(self) -> WaitKind {
        match self.0 >> 29 {
            0 => WaitKind::InvAdd,
            _ => WaitKind::InvRemove,
        }
    }
    pub fn index(self) -> u32 {
        self.0 & ((1 << 29) - 1)
    }
}

state_struct! {
    /// Hot per-entity record, 16 bytes. Everything sleep and wake need is here,
    /// so that machinery is independent of the entity's class.
    #[derive(Clone, Copy, Debug)]
    pub struct EntitySlot {
        /// Class in the top six bits, dense row index below; `DEAD` if removed.
        loc: u32,
        /// Timer events carrying any other token are stale.
        pub token: u32,
        next_waiter: u32,
        wait_on: u32,
    }
}

state_struct! {
    /// Cold fields every entity has, kept by entity id.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct EntityInfo {
        /// Centre of the footprint.
        pub pos: Pos,
        pub proto: EntityProtoId,
        pub surface: SurfaceId,
        pub dir: Dir,
        pub quality: QualityId,
        pub force: ForceId,
    }
}

/// A waiter list: a circular singly linked list held by its tail, which gives
/// FIFO order and O(1) append from a single `u32`.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct WaitList(u32);

impl WaitList {
    pub const EMPTY: WaitList = WaitList(NONE);
    pub fn is_empty(self) -> bool {
        self.0 == NONE
    }
}

impl Snap for WaitList {
    fn put(&self, w: &mut Writer) {
        w.u32(self.0)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(WaitList(r.u32()?))
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u32(self.0)
    }
}

state_struct! {
    #[derive(Clone, Copy, Debug)]
    struct Second { next: u32, on: u32 }
}

/// On which surfaces anything stands. What runs every tick goes through these
/// only, so that one on which nothing was built, or no longer is, costs nothing.
/// It follows from the entities, so it is neither saved nor hashed.
#[derive(Default)]
struct Standing {
    /// Entities, by surface.
    count: Vec<u32>,
    /// Surfaces with any, ascending.
    on: Vec<u16>,
}

impl Standing {
    fn add(&mut self, s: SurfaceId) {
        if self.count.len() <= s.idx() {
            self.count.resize(s.idx() + 1, 0);
        }
        self.count[s.idx()] += 1;
        if self.count[s.idx()] == 1 {
            let at = self.on.partition_point(|&o| o < s.0);
            self.on.insert(at, s.0);
        }
    }
    fn remove(&mut self, s: SurfaceId) {
        self.count[s.idx()] -= 1;
        if self.count[s.idx()] == 0 {
            self.on.retain(|&o| o != s.0);
        }
    }
}

impl Snap for Standing {
    fn put(&self, _: &mut Writer) {}
    fn get(_: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Standing::default())
    }
    fn feed(&self, _: &mut Hasher64) {}
}

state_struct! {
    #[derive(Default)]
    pub struct Entities {
        slots: Vec<EntitySlot>,
        /// Second waiter links, apart from the hot slots.
        second: Vec<Second>,
        info: Vec<EntityInfo>,
        /// One bit per entity: already on the wake queue.
        queued: Vec<u64>,
        wake: Vec<EntityId>,
        /// Machines: they run after everything else that was woken.
        wake_late: Vec<EntityId>,
        /// To be woken in the next tick.
        wake_next: Vec<EntityId>,
        live: u32,
        standing: Standing,
    }
}

impl Entities {
    pub fn len(&self) -> usize {
        self.live as usize
    }
    pub fn is_empty(&self) -> bool {
        self.live == 0
    }
    /// The id the next entity gets.
    pub fn next_id(&self) -> EntityId {
        EntityId(self.slots.len() as u32)
    }

    pub(crate) fn add(&mut self, info: EntityInfo, class: Class, index: u32) -> EntityId {
        debug_assert!(index < 1 << CLASS_SHIFT);
        let id = EntityId(self.slots.len() as u32);
        let loc = (class as u32) << CLASS_SHIFT | index;
        self.slots.push(EntitySlot { loc, token: 0, next_waiter: NONE, wait_on: NONE });
        self.second.push(Second { next: NONE, on: NONE });
        self.standing.add(info.surface);
        self.info.push(info);
        if self.slots.len() > self.queued.len() * 64 {
            self.queued.push(0);
        }
        self.live += 1;
        id
    }

    pub(crate) fn kill(&mut self, id: EntityId) {
        debug_assert!(self.slots[id.idx()].wait_on == NONE && self.second[id.idx()].on == NONE);
        self.slots[id.idx()].loc = DEAD;
        self.standing.remove(self.info[id.idx()].surface);
        self.live -= 1;
    }

    /// The surfaces on which anything stands, ascending.
    pub fn surfaces_in_use(&self) -> &[u16] {
        &self.standing.on
    }
    /// After loading: what is not saved.
    pub(crate) fn loaded(&mut self) {
        let mut standing = Standing::default();
        self.iter().for_each(|(_, i)| standing.add(i.surface));
        self.standing = standing;
    }

    /// Point `id` at its new dense row after a swap-remove.
    pub(crate) fn moved(&mut self, id: EntityId, index: u32) {
        let l = &mut self.slots[id.idx()].loc;
        *l = *l >> CLASS_SHIFT << CLASS_SHIFT | index;
    }

    /// Class and dense row index, or `None` if removed or never created.
    #[inline]
    pub fn locate(&self, id: EntityId) -> Option<(Class, usize)> {
        let loc = self.slots.get(id.idx())?.loc;
        if loc == DEAD {
            return None;
        }
        let class = Class::BY_ID[(loc >> CLASS_SHIFT) as usize];
        Some((class, (loc & ((1 << CLASS_SHIFT) - 1)) as usize))
    }

    pub fn info(&self, id: EntityId) -> Option<&EntityInfo> {
        self.locate(id).map(|_| &self.info[id.idx()])
    }
    pub(crate) fn info_mut(&mut self, id: EntityId) -> &mut EntityInfo {
        &mut self.info[id.idx()]
    }

    /// Live entities in id order.
    pub fn iter(&self) -> impl Iterator<Item = (EntityId, &EntityInfo)> {
        let live = self.slots.iter().zip(&self.info).enumerate().filter(|(_, (s, _))| s.loc != DEAD);
        live.map(|(i, (_, info))| (EntityId(i as u32), info))
    }

    #[inline]
    pub fn token(&self, id: EntityId) -> u32 {
        self.slots[id.idx()].token
    }
    /// Invalidate any scheduled event and return the token for a new one.
    #[inline]
    pub fn bump_token(&mut self, id: EntityId) -> u32 {
        let t = &mut self.slots[id.idx()].token;
        *t = t.wrapping_add(1);
        *t
    }

    // --- wake queue -------------------------------------------------------

    /// Put an entity on the wake queue unless it is already there.
    #[inline]
    pub fn enqueue(&mut self, id: EntityId) {
        let (w, b) = (id.idx() / 64, 1u64 << (id.0 % 64));
        if self.queued[w] & b == 0 {
            self.queued[w] |= b;
            let late = matches!(self.locate(id), Some((Class::Crafter | Class::Drill | Class::Lab, _)));
            if late { &mut self.wake_late } else { &mut self.wake }.push(id);
        }
    }

    /// The same onto a list of the caller's, which takes it off again (`unqueue`)
    /// before it runs.
    #[inline]
    pub(crate) fn enqueue_on(&mut self, id: EntityId, list: &mut Vec<EntityId>) {
        let (w, b) = (id.idx() / 64, 1u64 << (id.0 % 64));
        if self.queued[w] & b == 0 {
            self.queued[w] |= b;
            list.push(id);
        }
    }
    #[inline]
    pub(crate) fn unqueue(&mut self, id: EntityId) {
        self.queued[id.idx() / 64] &= !(1u64 << (id.0 % 64));
    }

    /// Entries of the wake queue from `cursor` on.
    pub(crate) fn upcoming(&self, cursor: usize) -> impl Iterator<Item = EntityId> + '_ {
        self.wake.get(cursor..).unwrap_or(&[]).iter().copied()
    }

    /// Take the entry at `cursor`; the queue is reset once it is exhausted.
    #[inline]
    pub(crate) fn pop_wake(&mut self, cursor: &mut usize) -> Option<EntityId> {
        match self.wake.get(*cursor) {
            Some(&id) => {
                *cursor += 1;
                self.queued[id.idx() / 64] &= !(1u64 << (id.0 % 64));
                Some(id)
            }
            None => {
                self.wake.clear();
                None
            }
        }
    }

    /// Wake a list, but arms only in the next tick. Measured: one that waits for
    /// an inventory to change acts a tick after the change, whoever made it.
    pub fn wake_list_next(&mut self, list: &mut WaitList) {
        if list.0 != NONE {
            self.wake_all(std::mem::replace(list, WaitList::EMPTY), true);
        }
    }
    /// The wake stage begins: what was put off is due.
    pub(crate) fn wake_put_off(&mut self) {
        self.wake.append(&mut self.wake_next);
    }

    /// The machines woken so far. Those woken from now on run next tick, as
    /// does everything else that machines wake.
    pub(crate) fn late_len(&self) -> usize {
        self.wake_late.len()
    }
    pub(crate) fn upcoming_late(&self, from: usize, to: usize) -> impl Iterator<Item = EntityId> + '_ {
        self.wake_late[from..to].iter().copied()
    }
    #[inline]
    pub(crate) fn take_late(&mut self, at: usize) -> EntityId {
        let id = self.wake_late[at];
        self.queued[id.idx() / 64] &= !(1u64 << (id.0 % 64));
        id
    }
    pub(crate) fn drop_late(&mut self, n: usize) {
        self.wake_late.drain(..n);
    }

    // --- waiter lists -----------------------------------------------------
    //
    // A list links *nodes*. Node `id` is an entity's first link, `id | SECOND`
    // its second. Nearly everything needs only the first; an arm between a
    // source and a machine can be blocked by either and uses both.

    /// `(next, on)` of a node.
    #[inline]
    fn node(&mut self, n: u32) -> (&mut u32, &mut u32) {
        if n & SECOND == 0 {
            let s = &mut self.slots[n as usize];
            (&mut s.next_waiter, &mut s.wait_on)
        } else {
            let l = &mut self.second[(n & !SECOND) as usize];
            (&mut l.next, &mut l.on)
        }
    }

    /// What link 0 or 1 of an entity is registered on.
    pub fn waiting_on(&self, id: EntityId, link: usize) -> WaitKey {
        WaitKey(if link == 0 { self.slots[id.idx()].wait_on } else { self.second[id.idx()].on })
    }

    #[inline]
    pub(crate) fn link(&mut self, list: &mut WaitList, key: WaitKey, id: EntityId, link: usize) {
        let n = id.0 | if link == 0 { 0 } else { SECOND };
        let next = if list.0 == NONE { n } else { std::mem::replace(self.node(list.0).0, n) };
        let (nx, on) = self.node(n);
        debug_assert_eq!(*on, NONE);
        *nx = next;
        *on = key.0;
        list.0 = n;
    }

    /// Remove one waiter. Linear in the list, which only holds entities that
    /// touch the same inventory.
    pub(crate) fn unlink(&mut self, list: &mut WaitList, id: EntityId, link: usize) {
        let n = id.0 | if link == 0 { 0 } else { SECOND };
        let mut prev = list.0;
        while *self.node(prev).0 != n {
            prev = *self.node(prev).0;
        }
        let next = *self.node(n).0;
        if prev == n {
            *list = WaitList::EMPTY;
        } else {
            *self.node(prev).0 = next;
            if list.0 == n {
                list.0 = prev;
            }
        }
        *self.node(n).1 = NONE;
    }

    /// Move a whole list onto the wake queue, oldest waiter first.
    #[inline]
    pub fn wake_list(&mut self, list: &mut WaitList) {
        if list.0 != NONE {
            self.wake_all(std::mem::replace(list, WaitList::EMPTY), false);
        }
    }
    /// The same for arms only, highest id first.
    pub(crate) fn wake_list_last_first(&mut self, list: &mut WaitList) {
        let from = self.wake.len();
        self.wake_list(list);
        self.wake[from..].sort_unstable_by(|a, b| b.cmp(a));
    }
    fn wake_all(&mut self, list: WaitList, put_off: bool) {
        let mut cur = *self.node(list.0).0;
        loop {
            let (next, on) = self.node(cur);
            *on = NONE;
            let next = *next;
            let id = EntityId(cur & !SECOND);
            if put_off && matches!(self.locate(id), Some((Class::Inserter, _))) {
                let (w, b) = (id.idx() / 64, 1u64 << (id.0 % 64));
                if self.queued[w] & b == 0 {
                    self.queued[w] |= b;
                    self.wake_next.push(id);
                }
            } else {
                self.enqueue(id);
            }
            if cur == list.0 {
                break;
            }
            cur = next;
        }
    }

    pub fn heap_bytes(&self) -> usize {
        self.slots.capacity() * size_of::<EntitySlot>()
            + self.second.capacity() * size_of::<Second>()
            + self.info.capacity() * size_of::<EntityInfo>()
            + self.queued.capacity() * 8
            + (self.wake.capacity() + self.wake_late.capacity() + self.wake_next.capacity()) * 4
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn world(n: u32) -> Entities {
        let mut e = Entities::default();
        let info = EntityInfo {
            pos: Pos::new(0, 0),
            proto: EntityProtoId(0),
            surface: SurfaceId(0),
            dir: Dir::N,
            quality: QualityId(0),
            force: ForceId(0),
        };
        (0..n).for_each(|i| {
            e.add(info, Class::Inert, i);
        });
        e
    }
    fn drain(e: &mut Entities) -> Vec<u32> {
        let mut c = 0;
        std::iter::from_fn(|| e.pop_wake(&mut c)).map(|x| x.0).collect()
    }

    #[test]
    fn waiters_wake_fifo_once_and_unlink_anywhere() {
        let key = WaitKey::new(WaitKind::InvAdd, 0);
        for gone in 0..5u32 {
            let mut e = world(5);
            let mut l = WaitList::EMPTY;
            (0..5).for_each(|i| e.link(&mut l, key, EntityId(i), i as usize % 2));
            e.unlink(&mut l, EntityId(gone), gone as usize % 2);
            e.enqueue(EntityId(4));
            e.wake_list(&mut l);
            assert!(l.is_empty());
            let mut want = vec![4];
            want.extend((0..4).filter(|&i| i != gone));
            assert_eq!(drain(&mut e), want);
            assert_eq!(drain(&mut e), Vec::<u32>::new());
        }
        let mut e = world(1);
        let mut l = WaitList::EMPTY;
        e.link(&mut l, key, EntityId(0), 0);
        e.unlink(&mut l, EntityId(0), 0);
        assert!(l.is_empty());
    }
}
