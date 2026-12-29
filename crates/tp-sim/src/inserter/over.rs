//! What an arm hands on to the one that is built in its place.

use super::*;

pub(crate) struct Kept {
    limit: u8,
    leave_listed: bool,
    lanes: u8,
    filtering: bool,
    filters: Vec<(ItemId, Option<QualityId>)>,
    heat: u64,
}

impl World {
    /// The settings of an arm that is about to go. Its hand goes with it, to whoever takes it
    /// down: the new one begins where any new one does.
    pub(crate) fn inserter_hand_on(&mut self, i: usize) -> Kept {
        let id = self.inserters.hot[i].id;
        let (limit, leave_listed, lanes) = self.arm_settings(id).expect("an arm");
        let (filtering, heat) = (self.arm_filtering(id), self.arm_heat(id).unwrap_or(0));
        let h = &self.inserters.hot[i];
        let mut filters = vec![];
        if h.filters != NOTHING {
            let all = &self.inserters.filters.data[h.filters as usize..];
            let n = all[0].item.0 as usize;
            filters = all[1..=n].iter().map(|f| (f.item, (!f.any).then_some(f.quality))).collect();
        }
        Kept { limit, leave_listed, lanes, filtering, filters, heat }
    }

    pub(crate) fn inserter_take_over(&mut self, i: usize, k: Kept) {
        let id = self.inserters.hot[i].id;
        for (slot, (item, quality)) in k.filters.into_iter().enumerate().filter(|f| f.1 .0.is_some()) {
            let _ = self.inserter_set_filter(i, slot as u16, item, quality);
        }
        let _ = self.inserter_set(id, k.limit, k.leave_listed, k.lanes);
        if k.filtering {
            let _ = self.inserter_filtering(id, true);
        }
        if k.heat > 0 {
            self.arm_heat_set(i, k.heat);
        }
    }
}
