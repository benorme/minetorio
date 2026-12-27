//! What automation sees of an entity: how much it wants, put, take, and what to
//! sleep on. Inserters use only this file, so they need not know classes.

use crate::entity::{Class, WaitKey, WaitKind};
use crate::inventory::{sleep_on, InvId, Slot};
use crate::world::World;
use tp_base::*;

/// Fuel items automation keeps in a burner.
const FUEL_TARGET: u32 = 5;

impl World {
    /// Inventory that would take `item`, how many are wanted, and the slot cap.
    fn port_target(&self, id: EntityId, item: ItemId, q: QualityId) -> Option<(InvId, u32, u32)> {
        let (class, i) = self.ents.locate(id)?;
        match class {
            Class::Inert => None,
            Class::Chest => {
                let stack = self.protos.items.get(item.idx())?.stack_size;
                let inv = self.chests[i].inv;
                Some((inv, self.inv.space_for(inv, item, q, stack, u32::MAX), stack))
            }
            Class::Crafter => {
                let mut found = None;
                let input = self.crafters.hot[i].input;
                if let Some((want, cap)) = self.crafter_input_caps(i, item, q) {
                    let n = self.inv.space_for(input, item, q, want, want);
                    if n > 0 {
                        return Some((input, n, cap));
                    }
                    found = Some((input, 0, cap));
                }
                if self.crafter_burns(i, item) {
                    let (fuel, stack) = (self.crafters.side_inventories(i).0, self.inv.stack_size(item));
                    let have: u32 = self.inv.slots(fuel).iter().map(|s| s.count).sum();
                    let n = self.inv.space_for(fuel, item, q, stack, FUEL_TARGET.saturating_sub(have));
                    if n > 0 || found.is_none() {
                        found = Some((fuel, n, stack));
                    }
                }
                found
            }
        }
    }

    /// How many of `item` an inserter should bring here now.
    pub(crate) fn port_wants(&self, id: EntityId, item: ItemId, q: QualityId) -> u32 {
        self.port_target(id, item, q).map_or(0, |t| t.1)
    }

    /// Drop a hand. A hand already on its way may exceed what is wanted, up to
    /// the slot cap. Returns how much moved.
    pub(crate) fn port_put(&mut self, id: EntityId, st: ItemStack) -> u32 {
        let Some((inv, _, cap)) = self.port_target(id, st.item, st.quality) else { return 0 };
        self.inv.insert(&mut self.ents, inv, st, cap, None)
    }

    fn port_source(&self, id: EntityId) -> Option<InvId> {
        match self.ents.locate(id)? {
            (Class::Inert, _) => None,
            (Class::Chest, i) => Some(self.chests[i].inv),
            (Class::Crafter, i) => Some(self.crafters.hot[i].output),
        }
    }

    /// Take up to `max` of the first kind of item that passes `pick`.
    pub(crate) fn port_take(&mut self, id: EntityId, max: u32, pick: impl Fn(&Slot) -> bool) -> ItemStack {
        match self.port_source(id) {
            Some(inv) => self.inv.remove(&mut self.ents, inv, max, None, pick),
            None => ItemStack::EMPTY,
        }
    }

    /// Sleep until something is added to what `port_take` draws from.
    pub(crate) fn port_wait_supply(&mut self, waiter: EntityId, id: EntityId) -> bool {
        self.port_sleep(waiter, self.port_source(id), WaitKind::InvAdd)
    }

    /// Sleep until something leaves the inventory that would take `item`.
    pub(crate) fn port_wait_room(&mut self, waiter: EntityId, id: EntityId, item: ItemId, q: QualityId) -> bool {
        self.port_sleep(waiter, self.port_target(id, item, q).map(|t| t.0), WaitKind::InvRemove)
    }

    fn port_sleep(&mut self, waiter: EntityId, inv: Option<InvId>, kind: WaitKind) -> bool {
        if let Some(inv) = inv {
            sleep_on(&mut self.ents, &mut self.inv, waiter, WaitKey::new(kind, inv.0));
        }
        inv.is_some()
    }
}
