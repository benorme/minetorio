//! What automation sees of an entity: how much it wants, put, take, and what to
//! sleep on. Arms, drills and loaders use only this file, so they need not know
//! classes.

use crate::entity::{Class, WaitKind};
use crate::inventory::{InvId, Slot};
use crate::proto::stock;
use crate::tune::{FUEL_TARGET, LAB_TARGET};
use crate::world::World;
use tp_base::*;

/// A machine takes the whole hand it is brought, whatever a stack is. In the
/// reference save it holds 108 of what it keeps 100 of and stacks to 50, and of
/// 741 loaded arms at machines not one stood there with something left over.
const WHOLE_HAND: u32 = 1 << 24;

impl World {
    fn fuel_target(&self, fuel: InvId, item: ItemId, q: QualityId) -> (InvId, u32, u32) {
        let stack = self.inv.stack_size(item);
        let have: u32 = self.inv.slots(fuel).iter().map(|s| s.count).sum();
        (fuel, self.inv.space_for(fuel, item, q, stack, FUEL_TARGET.saturating_sub(have)), stack)
    }

    /// Inventory that would take `item`, how many are wanted, and the slot cap.
    /// Free room in storage is only counted up to `most`.
    fn port_target(&self, id: EntityId, item: ItemId, q: QualityId, most: u32) -> Option<(InvId, u32, u32)> {
        let (class, i) = self.ents.locate(id)?;
        match class {
            Class::Chest if self.chests[i].dock == crate::space_docks::dock::PAD => None, // space
            Class::Chest => {
                let stack = self.protos.items.get(item.idx())?.stack_size;
                let inv = self.chests[i].inv;
                Some((inv, self.inv.space_for(inv, item, q, stack, most), stack))
            }
            Class::Crafter => {
                let mut found = None;
                let input = self.crafters.hot[i].input;
                if let Some((want, _)) = self.crafter_input_caps(i, item, q) {
                    let want = if self.crafter_backed_up(i) { 0 } else { want };
                    let n = self.inv.space_for(input, item, q, want, want);
                    if n > 0 {
                        return Some((input, n, WHOLE_HAND));
                    }
                    found = Some((input, 0, WHOLE_HAND));
                }
                if self.crafter_burns(i, item) {
                    let t = self.fuel_target(self.crafters.side_inventories(i).0, item, q);
                    if t.1 > 0 || found.is_none() {
                        found = Some(t);
                    }
                }
                // --- space ---
                if self.crafter_is_silo(i) && found.is_none_or(|f| f.1 == 0) {
                    found = self.silo_target(id, item, q, most).filter(|t| t.1 > 0 || found.is_none()).or(found);
                }
                found
            }
            Class::Lab => {
                let inv = self.labs.hot[i].input;
                let k = (0..self.inv.slots(inv).len()).find(|&k| self.inv.filter(inv, k as u16) == item)?;
                let s = self.inv.slots(inv)[k];
                let ok = s.count == 0 || s.quality == q;
                let n = if ok { LAB_TARGET.saturating_sub(s.count) } else { 0 };
                Some((inv, n, self.inv.stack_size(item)))
            }
            // --- rail ---
            Class::Stock if self.rails.stock[i].main.is_some() => {
                let inv = self.rails.stock[i].main;
                if self.rails.stock[i].kind == stock::ENGINE {
                    return self.engine_burns(i, item).then(|| self.fuel_target(inv, item, q));
                }
                let stack = self.protos.items.get(item.idx())?.stack_size;
                Some((inv, self.inv.space_for(inv, item, q, stack, most), stack))
            }
            Class::Drill if self.drill_burns(i, item) => Some(self.fuel_target(self.drills.cold[i].fuel, item, q)),
            Class::Inserter if self.arm_burns(i, item) => Some(self.fuel_target(self.inserters.fuel_of(i), item, q)),
            Class::Roboport => self.roboport_kits(i, item, q, most), // robots
            Class::Turret => self.turret_port(i, item, q), // combat
            c if self.fire_burns(c, i, item) => Some(self.fuel_target(self.fire_of(c, i)?.fuel, item, q)),
            _ => None,
        }
    }

    /// How many of `item` an arm should bring here now. Storage says at most
    /// `most`, so that it need not look through all its slots.
    #[inline]
    pub(crate) fn port_wants(&self, id: EntityId, item: ItemId, q: QualityId, most: u32) -> u32 {
        self.port_target(id, item, q, most).map_or_else(|| self.robot_room(id, item), |t| t.1)
    }

    /// Whether it takes what an arm has begun to gather for it, although it has
    /// its fill of that by now. Measured: a machine that keeps 21 cables and held
    /// 32 was brought the nine an arm had in hand, 21 ticks after the ninth; of
    /// those that passed meanwhile the arm took none. Only a full output held it.
    /// VERIFY for labs and fuel, which no recording shows; they do not.
    pub(crate) fn port_takes(&self, id: EntityId, item: ItemId, q: QualityId) -> bool {
        let Some((Class::Crafter, i)) = self.ents.locate(id) else { return false };
        !self.crafter_backed_up(i) && self.crafter_input_caps(i, item, q).is_some()
    }

    /// Whether there is anything at all it wants. May say yes when in doubt.
    pub(crate) fn port_wants_any(&self, id: EntityId) -> bool {
        let Some((class, i)) = self.ents.locate(id) else { return false };
        let low_fuel = |fuel: InvId| {
            fuel.is_some() && self.inv.slots(fuel).iter().map(|s| s.count).sum::<u32>() < FUEL_TARGET
        };
        match class {
            Class::Chest => {
                let inv = self.chests[i].inv;
                let open = &self.inv.slots(inv)[..self.inv.bar(inv) as usize];
                open.iter().any(|s| s.count == 0 || s.count < self.inv.stack_size(s.item))
            }
            Class::Crafter => self.crafter_wants_any(i) || low_fuel(self.crafters.side_inventories(i).0) || self.crafter_is_silo(i),
            Class::Lab => self.inv.slots(self.labs.hot[i].input).iter().any(|s| s.count < LAB_TARGET),
            Class::Drill => low_fuel(self.drills.cold[i].fuel),
            Class::Inserter => low_fuel(self.inserters.fuel_of(i)),
            // --- rail ---
            Class::Stock if self.rails.stock[i].kind == stock::ENGINE => low_fuel(self.rails.stock[i].main),
            Class::Stock if self.rails.stock[i].main.is_some() => {
                let inv = self.rails.stock[i].main;
                let open = &self.inv.slots(inv)[..self.inv.bar(inv) as usize];
                open.iter().any(|s| s.count == 0 || s.count < self.inv.stack_size(s.item))
            }
            Class::Roboport => self.roboport_wants_any(i), // robots
            Class::Turret => self.turret_wants_any(i), // combat
            c => self.fire_of(c, i).is_some_and(|f| low_fuel(f.fuel)),
        }
    }

    /// The inventory whose emptying can make an entity want something again. A
    /// burner takes fuel only when it starts, and that takes input as well.
    pub(crate) fn port_room(&self, id: EntityId) -> Option<InvId> {
        let inv = match self.ents.locate(id)? {
            (Class::Chest, i) => self.chests[i].inv,
            (Class::Crafter, i) if self.crafter_backed_up(i) => self.crafters.hot[i].output,
            (Class::Crafter, i) => self.crafters.hot[i].input,
            (Class::Lab, i) => self.labs.hot[i].input,
            (Class::Drill, i) => self.drills.cold[i].fuel,
            (Class::Inserter, i) => self.inserters.fuel_of(i),
            (Class::Stock, i) => self.rails.stock[i].main, // --- rail ---
            (Class::Roboport, i) => self.robots.ports[i].material, // robots
            (Class::Turret, i) => self.combat.turrets[i].ammo, // combat
            (c, i) => self.fire_of(c, i)?.fuel,
        };
        inv.is_some().then_some(inv)
    }

    /// Drop a hand. A hand already on its way may exceed what is wanted. Returns
    /// how much moved.
    pub(crate) fn port_put(&mut self, id: EntityId, st: ItemStack) -> u32 {
        let Some((inv, _, cap)) = self.port_target(id, st.item, st.quality, 0) else {
            return self.put_robots(id, st, u64::MAX).unwrap_or(0); // robots
        };
        self.kits_came(id); // combat
        // --- space --- Nothing sleeps on the cargo of a silo; it is told.
        if matches!(self.ents.locate(id), Some((Class::Crafter, i)) if self.crafter_is_silo(i)) {
            self.ents.enqueue(id);
        }
        self.inv.insert(&mut self.ents, inv, st, cap, None)
    }

    /// What a machine's outlet puts in here. A crafting machine takes far more from
    /// one than arms would bring. Measured: 120 and 164 of what stacks to 100, 114
    /// of what stacks to 50, the first without and the others with research.
    pub(crate) fn port_pour(&mut self, id: EntityId, st: ItemStack, force: ForceId) -> u32 {
        if let Some((Class::Crafter, i)) = self.ents.locate(id) {
            if !self.crafter_is_silo(i) && self.crafter_input_caps(i, st.item, st.quality).is_some() {
                let hand = self.protos.max_hand + self.bonuses(force).bulk_hand;
                let most = self.inv.stack_size(st.item) + crate::tune::OUTLET_HANDS * hand;
                let input = self.crafters.hot[i].input;
                return self.inv.insert(&mut self.ents, input, st, most, None);
            }
        }
        self.port_put(id, st)
    }

    /// Where `port_take` draws from. Labs only give to other labs.
    pub(crate) fn port_source(&self, id: EntityId, for_lab: bool) -> Option<InvId> {
        match self.ents.locate(id)? {
            (Class::Chest, i) => Some(self.chests[i].inv),
            (Class::Crafter, i) => Some(self.crafters.hot[i].output),
            (Class::Lab, i) if for_lab => Some(self.labs.hot[i].input),
            // --- space ---
            (Class::Collector, i) => Some(self.space.collectors[i].inv),
            (Class::CargoBay, i) => self.bay_store(i),
            // --- rail ---
            (Class::Stock, i) if self.rails.stock[i].kind != stock::ENGINE => {
                Some(self.rails.stock[i].main).filter(|inv| inv.is_some())
            }
            (c, i) => self.fire_of(c, i).map(|f| f.burnt).filter(|b| b.is_some()),
        }
    }

    /// Take up to `max` of the first kind of item that passes `pick`.
    pub(crate) fn port_take(&mut self, id: EntityId, max: u32, pick: impl Fn(&Slot) -> bool) -> ItemStack {
        match self.port_source(id, false) {
            Some(inv) => self.inv.remove(&mut self.ents, inv, max, None, pick),
            None => ItemStack::EMPTY,
        }
    }

    /// Sleep on `link` until something is added to what `port_take` draws from.
    pub(crate) fn port_wait_supply(&mut self, waiter: EntityId, link: usize, id: EntityId) -> bool {
        let inv = self.port_source(id, false);
        self.port_sleep(waiter, link, inv, WaitKind::InvAdd)
    }

    /// Sleep on `link` until something leaves the inventory that would take
    /// `item`, or that would tell of a change if none would.
    pub(crate) fn port_wait_room(&mut self, waiter: EntityId, link: usize, id: EntityId, item: ItemId, q: QualityId) -> bool {
        let inv = self.port_target(id, item, q, 0).map(|t| t.0).or_else(|| self.port_room(id));
        self.port_sleep(waiter, link, inv, WaitKind::InvRemove)
    }

    fn port_sleep(&mut self, waiter: EntityId, link: usize, inv: Option<InvId>, kind: WaitKind) -> bool {
        if let Some(inv) = inv {
            self.sleep_link(waiter, link, inv, kind);
        }
        inv.is_some()
    }
}
