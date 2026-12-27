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
        let mut changed = head.quality.0 & BY_WIRE == 0;
        head.quality.0 |= BY_WIRE;
        let mut items = items.map(|(item, quality)| Filter { item, quality, any: false });
        for s in slots {
            let new = items.next().unwrap_or_default();
            changed |= (s.item, s.quality, s.any) != (new.item, new.quality, new.any);
            *s = new;
        }
        changed
    }
}

/// Bits of `quality` in a list's header. With any set, an empty list means
/// "none of these" and not "no filter".
const BY_WIRE: u8 = 1;
const BY_PLAYER: u8 = 2;

impl World {
    /// Set or clear a header bit; true if that changed it.
    fn inserter_strict(&mut self, i: usize, bit: u8, on: bool) -> bool {
        let h = &self.inserters.hot[i];
        let Some(head) = self.inserters.filters.data.get_mut(h.filters as usize) else { return false };
        let new = if on { head.quality.0 | bit } else { head.quality.0 & !bit };
        let changed = std::mem::replace(&mut head.quality.0, new) != new;
        if changed {
            self.ents.enqueue(h.id);
        }
        changed
    }
    /// The filters stay as the network left them, but an empty list is no
    /// filter again, unless the player said so.
    pub(crate) fn inserter_release_filters(&mut self, i: usize) {
        self.inserter_strict(i, BY_WIRE, false);
    }
    /// Filter even by an empty list, which then lets nothing through.
    pub(crate) fn inserter_filtering(&mut self, id: EntityId, on: bool) -> Result<(), Reject> {
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let i = self.inserter_row(id).ok_or(Reject::NotSupported)?;
        if self.inserters.hot[i].filters == NOTHING {
            return Err(Reject::NotSupported);
        }
        self.inserter_strict(i, BY_PLAYER, on);
        Ok(())
    }
    pub fn arm_filtering(&self, id: EntityId) -> bool {
        let list = self.inserter_row(id).map_or(NOTHING, |i| self.inserters.hot[i].filters);
        self.inserters.filters.data.get(list as usize).is_some_and(|f| f.quality.0 & BY_PLAYER != 0)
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
