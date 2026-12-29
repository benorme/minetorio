//! One arena for every inventory in the world.

use crate::entity::{Entities, WaitKey, WaitKind, WaitList};
use crate::proto::Prototypes;
use crate::snap::Snap;
use crate::stats::{Count, Stats};
use std::collections::BTreeMap;
use std::ops::Range;
use tp_base::*;

dense_id!(/// Index of an inventory. Stays valid while its owner lives, even when
    /// the inventory is resized.
    InvId, u32);

impl Snap for InvId {
    fn put(&self, w: &mut Writer) {
        w.u32(self.0)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(InvId(r.u32()?))
    }
    fn feed(&self, h: &mut Hasher64) {
        h.u32(self.0)
    }
}

state_struct! {
    /// Eight bytes. In a pinned inventory an empty slot keeps its item, which
    /// reserves it; elsewhere an empty slot has `item == NONE`.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Slot {
        pub count: u32,
        pub item: ItemId,
        pub quality: QualityId,
    }
}
impl Slot {
    pub const EMPTY: Slot = Slot { count: 0, item: ItemId::NONE, quality: QualityId(0) };
    pub fn reserved(item: ItemId, quality: QualityId) -> Slot {
        Slot { count: 0, item, quality }
    }
    #[inline]
    pub fn holds(&self, item: ItemId, quality: QualityId) -> bool {
        self.item == item && self.quality == quality
    }
    pub fn stack(&self) -> ItemStack {
        ItemStack { item: self.item, quality: self.quality, count: self.count }
    }
}

/// Variable-length runs carved from one `Vec`, recycled by exact length.
pub struct RangePool<T> {
    pub data: Vec<T>,
    free: BTreeMap<u32, Vec<u32>>,
}
impl<T> Default for RangePool<T> {
    fn default() -> Self {
        RangePool { data: Vec::new(), free: BTreeMap::new() }
    }
}
impl<T: Copy> RangePool<T> {
    pub fn alloc(&mut self, len: u32, fill: T) -> u32 {
        if len == 0 {
            return 0;
        }
        if let Some(start) = self.free.get_mut(&len).and_then(Vec::pop) {
            self.data[start as usize..(start + len) as usize].fill(fill);
            return start;
        }
        let start = self.data.len() as u32;
        self.data.resize(self.data.len() + len as usize, fill);
        start
    }
    pub fn free(&mut self, start: u32, len: u32) {
        if len > 0 {
            self.free.entry(len).or_default().push(start);
        }
    }
}
impl<T: Snap> Snap for RangePool<T> {
    fn put(&self, w: &mut Writer) {
        self.data.put(w);
        self.free.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(RangePool { data: Snap::get(r)?, free: Snap::get(r)? })
    }
    fn feed(&self, h: &mut Hasher64) {
        self.data.feed(h);
        self.free.feed(h);
    }
}

/// Slots a sorted stack may go to.
#[derive(Clone, Copy, PartialEq)]
enum Place {
    /// Those with a filter for the item.
    Meant,
    /// Those without a filter.
    Free,
    Any,
}
impl Place {
    /// What to try. The first is how it should be. The second always finds a way,
    /// for a filter may be set over something else.
    const ORDERS: [&[Place]; 2] = [&[Place::Meant, Place::Free], &[Place::Meant, Place::Free, Place::Any]];
}

/// `filters` value: slots are reserved by the item they name.
const PINNED: u32 = u32::MAX - 1;
const NO_FILTERS: u32 = u32::MAX;

state_struct! {
    #[derive(Clone, Copy, Debug)]
    struct Header {
        start: u32,
        len: u16,
        /// Slots at or past the bar take nothing from automation.
        bar: u16,
        on_add: WaitList,
        on_remove: WaitList,
        /// Start of a run of `ItemId` filters, or a sentinel.
        filters: u32,
    }
}

#[derive(Default)]
pub struct Inventories {
    head: Vec<Header>,
    free: Vec<u32>,
    slots: RangePool<Slot>,
    filters: RangePool<ItemId>,
    /// Stack size per item. Derived from prototypes, not saved.
    stack: Vec<u32>,
}

impl Snap for Inventories {
    fn put(&self, w: &mut Writer) {
        self.head.put(w);
        self.free.put(w);
        self.slots.put(w);
        self.filters.put(w);
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        Ok(Inventories {
            head: Snap::get(r)?,
            free: Snap::get(r)?,
            slots: Snap::get(r)?,
            filters: Snap::get(r)?,
            stack: Vec::new(),
        })
    }
    fn feed(&self, h: &mut Hasher64) {
        self.head.feed(h);
        self.free.feed(h);
        self.slots.feed(h);
        self.filters.feed(h);
    }
}

impl Inventories {
    pub(crate) fn set_stack_sizes(&mut self, stack: Vec<u32>) {
        self.stack = stack;
    }
    #[inline]
    pub fn stack_size(&self, item: ItemId) -> u32 {
        self.stack[item.idx()]
    }

    /// `pinned` inventories keep an emptied slot reserved for its item.
    pub(crate) fn alloc(&mut self, len: u16, pinned: bool) -> InvId {
        let h = Header {
            start: self.slots.alloc(len as u32, Slot::EMPTY),
            len,
            bar: len,
            on_add: WaitList::EMPTY,
            on_remove: WaitList::EMPTY,
            filters: if pinned { PINNED } else { NO_FILTERS },
        };
        match self.free.pop() {
            Some(i) => {
                self.head[i as usize] = h;
                InvId(i)
            }
            None => {
                self.head.push(h);
                InvId(self.head.len() as u32 - 1)
            }
        }
    }

    /// Release an inventory, waking its waiters so they look for a new target.
    pub(crate) fn release(&mut self, ents: &mut Entities, id: InvId) {
        if id.is_none() {
            return;
        }
        self.wake_both(ents, id);
        let h = self.head[id.idx()];
        self.slots.free(h.start, h.len as u32);
        if h.filters < PINNED {
            self.filters.free(h.filters, h.len as u32);
        }
        self.free.push(id.0);
    }

    /// Replace the slots of an inventory, dropping its contents. The id and the
    /// waiters stay.
    pub(crate) fn reshape(&mut self, id: InvId, slots: impl ExactSizeIterator<Item = Slot>) {
        let h = &mut self.head[id.idx()];
        self.slots.free(h.start, h.len as u32);
        h.len = slots.len() as u16;
        h.bar = h.len;
        h.start = self.slots.alloc(h.len as u32, Slot::EMPTY);
        let start = h.start as usize;
        for (i, s) in slots.enumerate() {
            self.slots.data[start + i] = s;
        }
    }

    // --- space ---
    /// Give an inventory more or fewer slots, with its filters. Returns the
    /// stacks of those cut off. A bar behind the last slot stays there.
    pub(crate) fn resize(&mut self, ents: &mut Entities, id: InvId, len: u16) -> Vec<Slot> {
        let h = self.head[id.idx()];
        if h.len == len {
            return vec![];
        }
        let old = self.slots(id).to_vec();
        let (keep, cut) = old.split_at(old.len().min(len as usize));
        self.slots.free(h.start, h.len as u32);
        let start = self.slots.alloc(len as u32, Slot::EMPTY);
        self.slots.data[start as usize..][..keep.len()].copy_from_slice(keep);
        let mut filters = h.filters;
        if h.filters < PINNED {
            let old = self.filters_of(id).to_vec();
            self.filters.free(h.filters, h.len as u32);
            filters = self.filters.alloc(len as u32, ItemId::NONE);
            let n = keep.len();
            self.filters.data[filters as usize..][..n].copy_from_slice(&old[..n]);
        }
        let bar = if h.bar == h.len { len } else { h.bar.min(len) };
        self.head[id.idx()] = Header { start, len, bar, filters, ..h };
        self.wake_both(ents, id);
        cut.iter().filter(|s| s.count > 0).copied().collect()
    }

    #[inline]
    pub(crate) fn start(&self, id: InvId) -> u32 {
        self.head[id.idx()].start
    }
    #[inline]
    pub fn slots(&self, id: InvId) -> &[Slot] {
        let h = &self.head[id.idx()];
        &self.slots.data[h.start as usize..][..h.len as usize]
    }
    /// Direct slot access for the owner. Follow a change with `wake_add` or
    /// `wake_remove`.
    #[inline]
    pub(crate) fn slots_mut(&mut self, id: InvId) -> &mut [Slot] {
        let h = &self.head[id.idx()];
        &mut self.slots.data[h.start as usize..][..h.len as usize]
    }

    pub fn bar(&self, id: InvId) -> u16 {
        self.head[id.idx()].bar
    }
    pub(crate) fn set_bar(&mut self, ents: &mut Entities, id: InvId, bar: u16) {
        let h = &mut self.head[id.idx()];
        h.bar = bar.min(h.len);
        ents.wake_list(&mut h.on_remove);
    }
    pub fn filter(&self, id: InvId, slot: u16) -> ItemId {
        match self.head[id.idx()].filters {
            f if f < PINNED => self.filters.data[f as usize + slot as usize],
            _ => ItemId::NONE,
        }
    }
    /// The filters of all slots, or nothing if none was ever set.
    pub fn filters_of(&self, id: InvId) -> &[ItemId] {
        let h = &self.head[id.idx()];
        if h.filters < PINNED { &self.filters.data[h.filters as usize..][..h.len as usize] } else { &[] }
    }
    pub(crate) fn set_filter(&mut self, ents: &mut Entities, id: InvId, slot: u16, item: ItemId) {
        let h = &mut self.head[id.idx()];
        if h.filters == PINNED || slot >= h.len {
            return;
        }
        if h.filters == NO_FILTERS {
            h.filters = self.filters.alloc(h.len as u32, ItemId::NONE);
        }
        self.filters.data[h.filters as usize + slot as usize] = item;
        ents.wake_list(&mut h.on_remove);
    }

    #[inline]
    pub(crate) fn wake_add(&mut self, ents: &mut Entities, id: InvId) {
        ents.wake_list_next(&mut self.head[id.idx()].on_add);
    }
    #[inline]
    pub(crate) fn wake_remove(&mut self, ents: &mut Entities, id: InvId) {
        ents.wake_list_next(&mut self.head[id.idx()].on_remove);
    }
    /// As `wake_add` for what lies on the ground: arms act in the same tick, and
    /// of several the one built last goes first.
    pub(crate) fn wake_add_now(&mut self, ents: &mut Entities, id: InvId) {
        ents.wake_list_last_first(&mut self.head[id.idx()].on_add);
    }
    pub(crate) fn wake_remove_now(&mut self, ents: &mut Entities, id: InvId) {
        ents.wake_list(&mut self.head[id.idx()].on_remove);
    }
    pub(crate) fn wake_both(&mut self, ents: &mut Entities, id: InvId) {
        self.wake_add(ents, id);
        self.wake_remove(ents, id);
    }

    pub(crate) fn list_mut(&mut self, key: WaitKey) -> Option<&mut WaitList> {
        let h = self.head.get_mut(key.index() as usize)?;
        match key.kind() {
            WaitKind::InvAdd => Some(&mut h.on_add),
            WaitKind::InvRemove => Some(&mut h.on_remove),
        }
    }

    /// Room in slot `i` for one item kind, with at most `cap` per slot.
    #[inline]
    fn room(&self, h: &Header, i: usize, item: ItemId, quality: QualityId, cap: u32) -> u32 {
        let s = &self.slots.data[h.start as usize + i];
        let fits = if s.count > 0 || h.filters == PINNED {
            s.holds(item, quality)
        } else if h.filters == NO_FILTERS {
            true
        } else {
            let f = self.filters.data[h.filters as usize + i];
            f.is_none() || f == item
        };
        if fits {
            cap.saturating_sub(s.count)
        } else {
            0
        }
    }

    /// Slots to consider: one named slot, or all up to the bar.
    fn span(h: &Header, only: Option<u16>) -> std::ops::Range<usize> {
        match only {
            Some(i) if i < h.len => i as usize..i as usize + 1,
            Some(_) => 0..0,
            None => 0..h.bar as usize,
        }
    }

    /// How much of `item` would fit, counting up to `want`.
    pub fn space_for(&self, id: InvId, item: ItemId, quality: QualityId, cap: u32, want: u32) -> u32 {
        let h = &self.head[id.idx()];
        let mut n = 0u32;
        for i in Self::span(h, None) {
            n = n.saturating_add(self.room(h, i, item, quality, cap));
            if n >= want {
                return want;
            }
        }
        n
    }

    /// Put in as much as fits, topping up existing stacks first. Returns how
    /// much moved and wakes `on_add` waiters if anything did.
    pub(crate) fn insert(
        &mut self,
        ents: &mut Entities,
        id: InvId,
        st: ItemStack,
        cap: u32,
        only: Option<u16>,
    ) -> u32 {
        let h = self.head[id.idx()];
        let mut left = st.count;
        for topping_up in [true, false] {
            for i in Self::span(&h, only) {
                if left == 0 {
                    break;
                }
                let at = h.start as usize + i;
                if topping_up == (self.slots.data[at].count == 0) {
                    continue;
                }
                let n = self.room(&h, i, st.item, st.quality, cap).min(left);
                if n > 0 {
                    let s = &mut self.slots.data[at];
                    *s = Slot { count: s.count + n, item: st.item, quality: st.quality };
                    left -= n;
                }
            }
        }
        if left < st.count {
            self.wake_add(ents, id);
        }
        st.count - left
    }

    /// Take up to `max` items of the first occupied slot that passes `pick`
    /// (later slots of the same kind contribute too). Wakes `on_remove`.
    pub(crate) fn remove(
        &mut self,
        ents: &mut Entities,
        id: InvId,
        max: u32,
        only: Option<u16>,
        pick: impl Fn(&Slot) -> bool,
    ) -> ItemStack {
        let h = self.head[id.idx()];
        let mut out = ItemStack::EMPTY;
        let range = only.map_or(0..h.len as usize, |_| Self::span(&h, only));
        for i in range {
            let s = &mut self.slots.data[h.start as usize + i];
            if s.count == 0 || out.count == max {
                continue;
            }
            if out.count == 0 {
                if !pick(s) {
                    continue;
                }
                out = ItemStack { count: 0, ..s.stack() };
            } else if !s.holds(out.item, out.quality) {
                continue;
            }
            let n = s.count.min(max - out.count);
            out.count += n;
            s.count -= n;
            if s.count == 0 && h.filters != PINNED {
                *s = Slot::EMPTY;
            }
        }
        if out.count > 0 {
            self.wake_remove(ents, id);
        }
        out
    }

    /// Take up to `max` of one kind of item, last slots first. Wakes `on_remove`.
    pub(crate) fn remove_last(&mut self, ents: &mut Entities, id: InvId, max: u32, item: ItemId, quality: QualityId) -> u32 {
        let h = self.head[id.idx()];
        let mut got = 0;
        for s in self.slots.data[h.start as usize..][..h.len as usize].iter_mut().rev().filter(|s| s.holds(item, quality)) {
            let n = s.count.min(max - got);
            got += n;
            s.count -= n;
            if s.count == 0 && h.filters != PINNED {
                *s = Slot::EMPTY;
            }
            if got == max {
                break;
            }
        }
        if got > 0 {
            self.wake_remove(ents, id);
        }
        got
    }

    /// Put like things together in the order of `rank`, full stacks before what is
    /// left over. The bar parts the slots: each side is put in order by itself.
    /// Filters stay where they are: a stack goes to the first slot meant for it,
    /// else to the first one meant for nothing. Measured in small scenes. True if
    /// anything moved; waking whoever waits is up to the caller.
    pub(crate) fn sort<K: Ord>(&mut self, id: InvId, rank: impl Fn(ItemId, QualityId) -> K) -> bool {
        if self.head[id.idx()].filters == PINNED {
            return false;
        }
        let (bar, len) = (self.bar(id) as usize, self.slots(id).len());
        let mut moved = false;
        for side in [0..bar, bar..len] {
            let Some(new) = self.sorted(id, side.clone(), &rank) else { continue };
            moved |= self.slots(id)[side.clone()] != new;
            self.slots_mut(id)[side].copy_from_slice(&new);
        }
        moved
    }

    /// Some of the slots as they should be, or nothing if what they hold does not fit
    /// in proper stacks, as an import may have it.
    fn sorted<K: Ord>(&self, id: InvId, side: Range<usize>, rank: impl Fn(ItemId, QualityId) -> K) -> Option<Vec<Slot>> {
        let mut held: Vec<(ItemId, QualityId, u64)> = vec![];
        for s in self.slots(id)[side.clone()].iter().filter(|s| s.count > 0) {
            match held.iter_mut().find(|k| (k.0, k.1) == (s.item, s.quality)) {
                Some(k) => k.2 += s.count as u64,
                None => held.push((s.item, s.quality, s.count as u64)),
            }
        }
        held.sort_by_cached_key(|&(item, quality, _)| (rank(item, quality), item, quality));
        let mut stacks = vec![];
        for (item, quality, mut left) in held {
            let most = self.stack_size(item).max(1) as u64;
            while left > 0 {
                if stacks.len() == side.len() {
                    return None;
                }
                stacks.push(Slot { count: left.min(most) as u32, item, quality });
                left -= left.min(most);
            }
        }
        Place::ORDERS.iter().find_map(|order| self.laid_out(id, side.clone(), &stacks, order))
    }

    /// The slots with each stack at the first place that will have it, or nothing
    /// if one has none. Stacks of an item have to follow each other.
    fn laid_out(&self, id: InvId, side: Range<usize>, stacks: &[Slot], order: &[Place]) -> Option<Vec<Slot>> {
        let mut out = vec![Slot::EMPTY; side.len()];
        // Where to look on, for each place: what lies before is taken or unfit.
        let mut from = vec![0; order.len()];
        let mut last = ItemId::NONE;
        for s in stacks {
            let at = order.iter().zip(&mut from).find_map(|(&place, from)| {
                if place == Place::Meant && s.item != last {
                    *from = 0;
                }
                let fits = |i: &usize| {
                    let f = self.filter(id, (side.start + *i) as u16);
                    out[*i].count == 0
                        && match place {
                            Place::Meant => f == s.item,
                            Place::Free => f.is_none(),
                            Place::Any => true,
                        }
                };
                *from = (*from..side.len()).find(fits).unwrap_or(side.len());
                (*from < side.len()).then_some(*from)
            })?;
            out[at] = *s;
            last = s.item;
        }
        Some(out)
    }

    /// Take `need` micro-joules from a burner's store, lighting items of its
    /// fuel inventory as required, each of which counts as used in that row of the
    /// statistics. False if the fuel runs out first; what was lit stays in the store.
    pub(crate) fn burn(
        &mut self,
        ents: &mut Entities,
        protos: &Prototypes,
        (fuel, burnt): (InvId, InvId),
        store: &mut u64,
        need: u64,
        (stats, row): (&mut Stats, u16),
    ) -> bool {
        while *store < need {
            let one = self.remove(ents, fuel, 1, None, |_| true);
            if one.is_empty() {
                return false;
            }
            stats.add_item(row, Count::Used, one.item, one.quality, 1);
            let item = &protos.items[one.item.idx()];
            *store = store.saturating_add(item.fuel_value);
            if item.burnt_result.is_some() && burnt.is_some() {
                let ash = ItemStack { item: item.burnt_result, quality: one.quality, count: 1 };
                stats.add_item(row, Count::Made, ash.item, ash.quality, 1);
                self.insert(ents, burnt, ash, u32::MAX, None);
            }
        }
        *store -= need;
        true
    }

    /// Bytes per inventory header and per slot, for the layout report.
    pub const LAYOUT: (usize, usize) = (size_of::<Header>(), size_of::<Slot>());

    pub fn heap_bytes(&self) -> usize {
        self.head.capacity() * size_of::<Header>()
            + self.slots.data.capacity() * size_of::<Slot>()
            + self.filters.data.capacity() * size_of::<ItemId>()
    }
}

/// Register link `link` of `id` on a source, dropping its earlier registration.
#[inline]
pub(crate) fn sleep_on(ents: &mut Entities, inv: &mut Inventories, id: EntityId, link: usize, key: WaitKey) {
    let cur = ents.waiting_on(id, link);
    if cur == key {
        return;
    }
    if cur != WaitKey::NONE {
        cancel_link(ents, inv, id, link);
    }
    if let Some(list) = inv.list_mut(key) {
        ents.link(list, key, id, link);
    }
}

pub(crate) fn cancel_link(ents: &mut Entities, inv: &mut Inventories, id: EntityId, link: usize) {
    let key = ents.waiting_on(id, link);
    if key != WaitKey::NONE {
        if let Some(list) = inv.list_mut(key) {
            ents.unlink(list, id, link);
        }
    }
}

pub(crate) fn cancel_waits(ents: &mut Entities, inv: &mut Inventories, id: EntityId) {
    cancel_link(ents, inv, id, 0);
    cancel_link(ents, inv, id, 1);
}

#[cfg(test)]
mod tests {
    use super::*;

    const A: ItemId = ItemId(0);
    const B: ItemId = ItemId(1);
    const Q: QualityId = QualityId(0);

    fn st(item: ItemId, count: u32) -> ItemStack {
        ItemStack { item, quality: Q, count }
    }
    fn setup(len: u16, pinned: bool) -> (Inventories, Entities, InvId) {
        let mut inv = Inventories::default();
        inv.set_stack_sizes(vec![50, 100]);
        let id = inv.alloc(len, pinned);
        (inv, Entities::default(), id)
    }

    #[test]
    fn stacks_bar_and_filters() {
        let (mut v, mut e, id) = setup(3, false);
        assert_eq!(v.insert(&mut e, id, st(A, 70), 50, None), 70);
        assert_eq!(v.insert(&mut e, id, st(B, 10), 100, None), 10);
        // Tops up slot 1 before failing: no empty slot is left.
        assert_eq!(v.insert(&mut e, id, st(A, 99), 50, None), 30);
        assert_eq!(v.remove(&mut e, id, 60, None, |s| s.item == A), st(A, 60));
        assert_eq!(v.slots(id)[0], Slot::EMPTY);
        v.set_bar(&mut e, id, 1);
        assert_eq!(v.insert(&mut e, id, st(B, 500), 100, None), 100);
        v.set_bar(&mut e, id, 3);
        let taken = v.remove(&mut e, id, u32::MAX, None, |_| true);
        assert_eq!(taken, st(B, 110));
        v.set_filter(&mut e, id, 0, A);
        assert_eq!(v.insert(&mut e, id, st(B, 500), 100, None), 100);
        assert_eq!(v.slots(id)[0], Slot::EMPTY);
        assert_eq!(v.space_for(id, A, Q, 50, 1000), 60);
    }

    #[test]
    fn pinned_slots_stay_reserved_and_ranges_recycle() {
        let (mut v, mut e, id) = setup(0, true);
        v.reshape(id, [Slot::reserved(A, Q), Slot::reserved(B, Q)].into_iter());
        assert_eq!(v.insert(&mut e, id, st(B, 7), 5, None), 5);
        assert_eq!(v.insert(&mut e, id, ItemStack { quality: QualityId(1), ..st(B, 7) }, 5, None), 0);
        assert_eq!(v.remove(&mut e, id, 9, None, |_| true), st(B, 5));
        assert_eq!(v.slots(id)[1], Slot::reserved(B, Q));
        let bytes = v.slots.data.len();
        v.release(&mut e, id);
        let again = v.alloc(2, false);
        assert_eq!((again, v.slots.data.len()), (id, bytes));
        assert_eq!(v.slots(again), &[Slot::EMPTY; 2]);
    }

    /// `(item, count)` by slot.
    fn seen(v: &Inventories, id: InvId) -> Vec<(ItemId, u32)> {
        v.slots(id).iter().map(|s| (s.item, s.count)).collect()
    }
    const NOTHING: (ItemId, u32) = (ItemId::NONE, 0);

    #[test]
    fn sorting_merges_and_keeps_to_filters_and_bar() {
        let (mut v, mut e, id) = setup(6, false);
        let fill = |v: &mut Inventories, s: [(ItemId, u32); 6]| {
            let slots = s.map(|(item, count)| if count > 0 { st(item, count) } else { ItemStack::EMPTY });
            for (to, s) in v.slots_mut(id).iter_mut().zip(slots) {
                *to = Slot { count: s.count, item: s.item, quality: s.quality };
            }
        };
        let by_id = |i: ItemId, q: QualityId| (i, q);
        let mess = [(B, 30), (A, 20), NOTHING, (B, 90), (A, 45), (A, 5)];
        fill(&mut v, mess);
        assert!(v.sort(id, by_id));
        let tidy = [(A, 50), (A, 20), (B, 100), (B, 20), NOTHING, NOTHING];
        assert_eq!(seen(&v, id), tidy);
        assert!(!v.sort(id, by_id), "in order already");
        assert!(v.sort(id, |i, q| (std::cmp::Reverse(i), q)));
        assert_eq!(seen(&v, id), [(B, 100), (B, 20), (A, 50), (A, 20), NOTHING, NOTHING]);

        // Each side of the bar for itself, as measured.
        v.set_bar(&mut e, id, 3);
        fill(&mut v, [(B, 30), (A, 20), NOTHING, (B, 90), (A, 45), (A, 5)]);
        assert!(v.sort(id, by_id));
        assert_eq!(seen(&v, id), [(A, 20), (B, 30), NOTHING, (A, 50), (B, 90), NOTHING]);
        v.set_bar(&mut e, id, 6);

        // A slot meant for B takes the first of them.
        v.set_filter(&mut e, id, 1, B);
        v.set_filter(&mut e, id, 5, A);
        fill(&mut v, mess);
        assert!(v.sort(id, by_id));
        assert_eq!(seen(&v, id), [(A, 20), (B, 100), (B, 20), NOTHING, NOTHING, (A, 50)]);
        // With a bar as well.
        v.set_bar(&mut e, id, 3);
        fill(&mut v, mess);
        assert!(v.sort(id, by_id));
        assert_eq!(seen(&v, id), [(A, 20), (B, 30), NOTHING, (B, 90), NOTHING, (A, 50)]);
        // Too few free slots: then a stack lies where something else is meant.
        v.set_bar(&mut e, id, 6);
        fill(&mut v, [(A, 49), (A, 50), (A, 50), (A, 50), (A, 50), (A, 50)]);
        assert!(v.sort(id, by_id));
        assert_eq!(seen(&v, id), [(A, 50), (A, 49), (A, 50), (A, 50), (A, 50), (A, 50)]);
        // B holds slots that are meant for something else. Nothing gets lost.
        (0..6).for_each(|i| v.set_filter(&mut e, id, i, A));
        fill(&mut v, [(B, 7), NOTHING, (A, 10), (B, 100), (A, 41), (B, 2)]);
        assert!(v.sort(id, by_id));
        assert_eq!(seen(&v, id), [(A, 50), (A, 1), (B, 100), (B, 9), NOTHING, NOTHING]);
    }

    #[test]
    fn sorting_leaves_what_it_cannot_lay_out() {
        let (mut v, mut e, id) = setup(2, false);
        // More than two proper stacks, as only an import could have put there.
        v.insert(&mut e, id, st(A, 170), 500, None);
        assert!(!v.sort(id, |i, q| (i, q)));
        assert_eq!(seen(&v, id), [(A, 170), NOTHING]);
        let pinned = v.alloc(0, true);
        v.reshape(pinned, [Slot::reserved(B, Q), Slot::reserved(A, Q)].into_iter());
        assert!(!v.sort(pinned, |i, q| (i, q)));
        assert_eq!(v.slots(pinned)[0], Slot::reserved(B, Q));
        let none = v.alloc(0, false);
        assert!(!v.sort(none, |i, q| (i, q)));
    }
}
