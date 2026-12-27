//! What signal wires do to arms.

use super::*;

/// Kept in the upper bits of `Hot::lanes`.
pub(super) const LANES: u8 = 3;
/// Its condition does not hold.
pub(super) const STOPPED: u8 = 1 << 4;
/// The hand is reported to a network.
pub(super) const WATCHED: u8 = 1 << 5;

impl Inserters {
    /// Replace an arm's filters. True if they changed.
    pub(crate) fn circuit_filters(&mut self, i: usize, items: impl Iterator<Item = (ItemId, QualityId)>) -> bool {
        let at = self.hot[i].filters;
        if at == NOTHING {
            return false;
        }
        let list = &mut self.filters.data[at as usize..];
        let (head, slots) = list.split_first_mut().expect("has a header");
        let slots = &mut slots[..head.item.idx()];
        let mut changed = head.quality != STRICT;
        head.quality = STRICT;
        let mut items = items.map(|(item, quality)| Filter { item, quality, any: false });
        for s in slots {
            let new = items.next().unwrap_or_default();
            changed |= (s.item, s.quality, s.any) != (new.item, new.quality, new.any);
            *s = new;
        }
        changed
    }
}

/// In a list's header: filters come from a network, so an empty list means
/// "none of these" and not "no filter".
pub(super) const STRICT: QualityId = QualityId(1);

impl World {
    /// The filters stay as the network left them, but an empty list is no
    /// filter again.
    pub(crate) fn inserter_release_filters(&mut self, i: usize) {
        let h = &self.inserters.hot[i];
        if h.filters != NOTHING && self.inserters.filters.data[h.filters as usize].quality == STRICT {
            self.inserters.filters.data[h.filters as usize].quality = QualityId(0);
            self.ents.enqueue(h.id);
        }
    }

    /// Zero gives the hand back its own size.
    pub(crate) fn inserter_circuit_size(&mut self, i: usize, n: u8) {
        if self.inserters.cold[i].wire_limit != n {
            self.inserters.cold[i].wire_limit = n;
            self.inserter_refresh(i);
            self.ents.enqueue(self.inserters.hot[i].id);
        }
    }

    pub(crate) fn inserter_stop(&mut self, i: usize, stop: bool) {
        let h = &mut self.inserters.hot[i];
        h.lanes = if stop { h.lanes | STOPPED } else { h.lanes & !STOPPED };
        // One look either way: to go to sleep for good, or to go on.
        self.ents.enqueue(h.id);
    }
    pub(crate) fn inserter_watch_hand(&mut self, i: usize, on: bool) {
        let h = &mut self.inserters.hot[i];
        h.lanes = if on { h.lanes | WATCHED } else { h.lanes & !WATCHED };
    }
    pub(crate) fn inserter_hand(&self, i: usize) -> ItemStack {
        let h = &self.inserters.hot[i];
        match h.count {
            0 => ItemStack::EMPTY,
            n => ItemStack { item: h.item, quality: h.quality, count: n as u32 },
        }
    }

    /// Whether an arm that would now act has to stand still instead.
    #[inline]
    pub(super) fn inserter_held(&mut self, i: usize) -> bool {
        let h = &self.inserters.hot[i];
        let held = h.lanes & STOPPED != 0 && (h.state == AtPickup as u8 || !tune::STOPPED_ARM_DELIVERS);
        if held {
            self.inserter_working(i, false);
        }
        held
    }
}
