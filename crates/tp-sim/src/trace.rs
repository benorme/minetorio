//! Hooks for checking a world against a recording, tick by tick. Tests only:
//! hosts change the world through actions.

use crate::action::InvRole;
use crate::inventory::Slot;
use crate::world::World;
use tp_base::*;
use tp_belt::BeltNet;

impl World {
    #[doc(hidden)]
    pub fn trace_belts(&mut self, s: SurfaceId) -> &mut BeltNet {
        &mut self.belts[s.idx()].net
    }
    /// Overwrite an inventory with what was recorded, matching stacks to
    /// reserved slots where it has some. Wakes whoever waits on it.
    #[doc(hidden)]
    pub fn trace_fill(&mut self, id: EntityId, r: InvRole, stacks: &[ItemStack]) {
        let Some(inv) = self.inventory_of(id, r) else { return };
        let was = self.inv.slots(inv).to_vec();
        let named = was.iter().any(|s| s.count == 0 && s.item.is_some());
        let filters: Vec<ItemId> = (0..was.len()).map(|k| self.inv.filter(inv, k as u16)).collect();
        let slots = self.inv.slots_mut(inv);
        if named {
            slots.iter_mut().for_each(|s| s.count = 0);
        } else {
            slots.fill(Slot::EMPTY);
        }
        for (k, st) in stacks.iter().enumerate() {
            let own = filters.iter().position(|f| *f == st.item);
            let at = own.or_else(|| slots.iter().position(|s| s.count == 0 && s.holds(st.item, st.quality)));
            if let Some(s) = at.or(Some(k)).and_then(|i| slots.get_mut(i)) {
                *s = Slot { count: st.count, item: st.item, quality: st.quality };
            }
        }
        if self.inv.slots(inv) != was {
            self.inv.wake_both(&mut self.ents, inv);
        }
    }

    /// What no export shows of an arm: ticks since it last took something.
    #[doc(hidden)]
    pub fn trace_arm(&mut self, id: EntityId, since: u64) {
        if let Some(i) = self.inserter_row(id) {
            self.inserter_waited(i, since);
        }
    }

    /// The hand of an arm relative to its base, as an export gives it.
    #[doc(hidden)]
    pub fn trace_hand(&self, id: EntityId) -> Option<Pos> {
        self.inserter_row(id).map(|i| self.inserter_drawn(i))
    }
}
