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
}

impl Class {
    pub const COUNT: usize = 3;
    const ALL: [Class; Class::COUNT] = [Class::Inert, Class::Chest, Class::Crafter];

    pub fn of(data: &EntityData) -> Class {
        match data {
            EntityData::Chest { .. } => Class::Chest,
            EntityData::Crafter { .. } => Class::Crafter,
            _ => Class::Inert,
        }
    }
}

const CLASS_SHIFT: u32 = 27;
const DEAD: u32 = u32::MAX;
const NONE: u32 = u32::MAX;

/// What a sleeping entity is registered on.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum WaitKind {
    /// Something was added to an inventory.
    InvAdd = 0,
    /// Something was removed from an inventory.
    InvRemove = 1,
    /// Reserved for belts: an item came into a watched window.
    LaneItem = 2,
    /// Reserved for belts: space opened in a watched window.
    LaneSpace = 3,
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
            1 => WaitKind::InvRemove,
            2 => WaitKind::LaneItem,
            _ => WaitKind::LaneSpace,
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
        /// Class in the top five bits, dense row index below; `DEAD` if removed.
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
    #[derive(Default)]
    pub struct Entities {
        slots: Vec<EntitySlot>,
        info: Vec<EntityInfo>,
        /// One bit per entity: already on the wake queue.
        queued: Vec<u64>,
        wake: Vec<EntityId>,
        live: u32,
    }
}

impl Entities {
    pub fn len(&self) -> usize {
        self.live as usize
    }
    pub fn is_empty(&self) -> bool {
        self.live == 0
    }

    pub(crate) fn add(&mut self, info: EntityInfo, class: Class, index: u32) -> EntityId {
        debug_assert!(index < 1 << CLASS_SHIFT);
        let id = EntityId(self.slots.len() as u32);
        let loc = (class as u32) << CLASS_SHIFT | index;
        self.slots.push(EntitySlot { loc, token: 0, next_waiter: NONE, wait_on: NONE });
        self.info.push(info);
        if self.slots.len() > self.queued.len() * 64 {
            self.queued.push(0);
        }
        self.live += 1;
        id
    }

    pub(crate) fn kill(&mut self, id: EntityId) {
        debug_assert_eq!(self.slots[id.idx()].wait_on, NONE);
        self.slots[id.idx()].loc = DEAD;
        self.live -= 1;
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
        let class = *Class::ALL.get((loc >> CLASS_SHIFT) as usize)?;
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
            self.wake.push(id);
        }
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

    // --- waiter lists -----------------------------------------------------

    pub fn waiting_on(&self, id: EntityId) -> WaitKey {
        WaitKey(self.slots[id.idx()].wait_on)
    }

    #[inline]
    pub(crate) fn link(&mut self, list: &mut WaitList, key: WaitKey, id: EntityId) {
        let next = if list.0 == NONE {
            id.0
        } else {
            std::mem::replace(&mut self.slots[list.0 as usize].next_waiter, id.0)
        };
        let s = &mut self.slots[id.idx()];
        debug_assert_eq!(s.wait_on, NONE);
        s.next_waiter = next;
        s.wait_on = key.0;
        list.0 = id.0;
    }

    /// Remove one waiter. Linear in the list, which only holds entities that
    /// touch the same inventory or lane window.
    pub(crate) fn unlink(&mut self, list: &mut WaitList, id: EntityId) {
        let mut prev = list.0;
        while self.slots[prev as usize].next_waiter != id.0 {
            prev = self.slots[prev as usize].next_waiter;
        }
        let next = self.slots[id.idx()].next_waiter;
        if prev == id.0 {
            *list = WaitList::EMPTY;
        } else {
            self.slots[prev as usize].next_waiter = next;
            if list.0 == id.0 {
                list.0 = prev;
            }
        }
        self.slots[id.idx()].wait_on = NONE;
    }

    /// Move a whole list onto the wake queue, oldest waiter first.
    #[inline]
    pub fn wake_list(&mut self, list: &mut WaitList) {
        if list.0 != NONE {
            self.wake_all(std::mem::replace(list, WaitList::EMPTY));
        }
    }
    fn wake_all(&mut self, list: WaitList) {
        let mut cur = self.slots[list.0 as usize].next_waiter;
        loop {
            let s = &mut self.slots[cur as usize];
            s.wait_on = NONE;
            let next = s.next_waiter;
            self.enqueue(EntityId(cur));
            if cur == list.0 {
                break;
            }
            cur = next;
        }
    }

    pub fn heap_bytes(&self) -> usize {
        self.slots.capacity() * size_of::<EntitySlot>()
            + self.info.capacity() * size_of::<EntityInfo>()
            + self.queued.capacity() * 8
            + self.wake.capacity() * 4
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
            (0..5).for_each(|i| e.link(&mut l, key, EntityId(i)));
            e.unlink(&mut l, EntityId(gone));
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
        e.link(&mut l, key, EntityId(0));
        e.unlink(&mut l, EntityId(0));
        assert!(l.is_empty());
    }
}
