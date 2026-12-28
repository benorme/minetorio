//! The part of a rocket silo that is a crafting machine. The rest is in
//! `space_docks.rs`.

use super::*;

/// In `Hot::flags`: its products are rocket parts, which it keeps count of.
pub(super) const SILO: u8 = 16;
/// It has all the parts it can use.
pub(super) const HELD: u8 = 32;

impl World {
    pub(crate) fn crafter_mark_silo(&mut self, i: usize) {
        self.crafters.hot[i].flags |= SILO;
    }
    #[inline]
    pub(crate) fn crafter_is_silo(&self, i: usize) -> bool {
        self.crafters.hot[i].flags & SILO != 0
    }
    /// Start no further craft, or go on.
    pub(crate) fn crafter_hold(&mut self, i: usize, held: bool) {
        let h = &mut self.crafters.hot[i];
        let was = h.flags & HELD != 0;
        h.flags = if held { h.flags | HELD } else { h.flags & !HELD };
        if was && !held {
            self.ents.enqueue(h.id);
        }
    }
    /// `n` parts became a rocket: they count as used, so that books of items
    /// need not know of rockets.
    pub(crate) fn silo_use(&mut self, i: usize, n: u32) {
        let h = &self.crafters.hot[i];
        let part = self.protos.recipes.get(h.recipe.idx()).and_then(|r| r.products.first());
        if let Some(p) = part {
            self.stats.add_item(h.stat_row, crate::stats::Count::Used, p.item, h.recipe_quality, n as u64);
        }
    }
    /// Parts just made go to the rocket.
    pub(super) fn silo_gather(&mut self, i: usize) {
        let (id, output) = (self.crafters.hot[i].id, self.crafters.hot[i].output);
        let mut n = 0;
        self.inv.slots_mut(output).iter_mut().for_each(|s| n += std::mem::take(&mut s.count));
        self.silo_parts(id, n);
    }
}
