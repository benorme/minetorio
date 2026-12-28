//! Machines that put their results out by themselves.
//!
//! Measured on 26 small scenes. What was left inside goes first, the first slot
//! first; while that finds no room nothing else of it goes. A craft that ends then
//! offers each kind it made at once: a machine takes those it wants, even if an
//! older kind is stuck, and a belt has room for two pieces or piles.
//!
//! A machine knows what is in front of it only once it has begun a tick with
//! something inside. Until then a chest or machine gets nothing at once, but all
//! of it a tick later, and a belt or the ground one piece of the first slot, which
//! lies where it was laid until the next tick.

use super::*;
use crate::inserter::turned;
use crate::outlet::Outlet;

/// Most kinds of result looked at; what is past them goes later, slot by slot.
const KINDS: usize = 16;

impl Crafters {
    pub(super) fn outlet_new(&mut self) -> u32 {
        match self.spare.pop() {
            Some(k) => k,
            None => {
                self.outlets.push(Outlet::NEW);
                self.outlets.len() as u32 - 1
            }
        }
    }
    /// Its wait at the belt is over.
    pub(crate) fn outlet_woken(&mut self, i: usize, bit: u8) {
        if let Some(o) = self.outlets.get_mut(self.hot[i].outlet as usize) {
            o.waits &= !bit;
        }
    }
}

impl World {
    /// Where it puts its results, if it does.
    pub(crate) fn crafter_outlet_point(&self, i: usize) -> Option<Pos> {
        let (c, _) = self.crafter_proto(i);
        if c.outlet == Pos::new(0, 0) {
            return None;
        }
        let info = self.ents.info(self.crafters.hot[i].id).expect("row without entity");
        let d = turned(c.outlet, info.dir);
        Some(Pos::new(info.pos.x + d.x, info.pos.y + d.y))
    }

    pub(crate) fn crafter_resolve(&mut self, i: usize) {
        let Some(at) = self.crafter_outlet_point(i) else { return };
        let Hot { id, outlet, .. } = self.crafters.hot[i];
        let was = self.crafters.outlets[outlet as usize];
        self.crafters.outlets[outlet as usize] = self.outlet_at(id, at, was);
        self.ents.enqueue(id);
    }

    pub(crate) fn crafter_outlet_known(&mut self, i: usize, known: bool) {
        if let Some(o) = self.crafters.outlets.get_mut(self.crafters.hot[i].outlet as usize) {
            o.known = known;
        }
    }

    pub(super) fn crafter_outlet_gone(&mut self, i: usize) {
        let k = self.crafters.hot[i].outlet;
        if k != NO_OUTLET {
            let was = std::mem::replace(&mut self.crafters.outlets[k as usize], Outlet::NEW);
            self.outlet_gone(was);
            self.crafters.spare.push(k);
        }
    }

    /// How much is in each slot of its output, to tell a craft's results from it.
    pub(super) fn crafter_holding(&self, i: usize) -> [u32; KINDS] {
        let mut had = [0; KINDS];
        let slots = self.inv.slots(self.crafters.hot[i].output);
        had.iter_mut().zip(slots).for_each(|(n, s)| *n = s.count);
        had
    }

    /// A timer has come. True if it was for the outlet and not for the craft,
    /// which then has a new one.
    pub(super) fn crafter_outlet_timer(&mut self, i: usize) -> bool {
        let h = self.crafters.hot[i];
        let again = self.crafters.outlets.get_mut(h.outlet as usize).is_some_and(|o| std::mem::take(&mut o.again));
        if again {
            self.ents.enqueue(h.id);
            if h.state == Crafting as u8 && !self.crafter_due(&h).done(self.crafter_clock(&h)) {
                self.crafter_restart_timer(i);
            }
        }
        again
    }

    /// Woken with an outlet: what was left inside goes before anything new.
    pub(super) fn crafter_put_out(&mut self, i: usize) {
        let Hot { output, outlet, .. } = self.crafters.hot[i];
        if self.inv.slots(output).iter().all(|s| s.count == 0) {
            return;
        }
        let o = &mut self.crafters.outlets[outlet as usize];
        if !std::mem::replace(&mut o.known, true) && o.is_store() {
            self.crafter_offer(i, [0; KINDS]);
        }
        self.crafter_hand_on(i);
    }

    /// Give away what a craft has just made; `had` was inside before.
    pub(super) fn crafter_give(&mut self, i: usize, had: [u32; KINDS]) {
        let Hot { id, output, outlet, .. } = self.crafters.hot[i];
        let o = self.crafters.outlets[outlet as usize];
        if o.waits != 0 {
            return;
        }
        if o.known {
            self.crafter_offer(i, had);
            return self.crafter_hand_on(i);
        }
        let first = |w: &World| w.inv.slots(output).iter().position(|s| s.count > 0);
        if let Some(k) = first(self).filter(|_| !o.is_store()) {
            let (st, pile) = (self.inv.slots(output)[k].stack(), self.crafter_pile(id, &o));
            let gone = self.outlet_give(id, &o, st, pile);
            self.inv.remove(&mut self.ents, output, gone, Some(k as u16), |_| true);
        }
        if first(self).is_some() {
            self.crafters.outlets[outlet as usize].again = true;
            self.wheel.schedule(self.now + 1, id, self.ents.token(id));
        }
    }

    /// Each kind of what came on top of `had`, as far as there is room for it.
    fn crafter_offer(&mut self, i: usize, had: [u32; KINDS]) {
        let Hot { id, output, outlet, .. } = self.crafters.hot[i];
        let o = self.crafters.outlets[outlet as usize];
        let (now, pile) = (self.crafter_holding(i), self.crafter_pile(id, &o));
        for k in (0..KINDS).filter(|&k| now[k] > had[k]) {
            let s = self.inv.slots(output)[k];
            let gone = self.outlet_give(id, &o, ItemStack { count: now[k] - had[k], ..s.stack() }, pile);
            if gone > 0 {
                self.inv.remove(&mut self.ents, output, gone, Some(k as u16), |_| true);
            }
        }
    }

    /// The first slot first, until nothing is left or there is no room for it.
    fn crafter_hand_on(&mut self, i: usize) {
        let Hot { id, output, outlet, .. } = self.crafters.hot[i];
        let mut o = self.crafters.outlets[outlet as usize];
        if o.waits != 0 {
            return;
        }
        let pile = self.crafter_pile(id, &o);
        while let Some(k) = self.inv.slots(output).iter().position(|s| s.count > 0) {
            let st = self.inv.slots(output)[k].stack();
            let gone = self.outlet_give(id, &o, st, pile);
            if gone == 0 {
                self.outlet_wait(id, &mut o, 1, st);
                self.crafters.outlets[outlet as usize] = o;
                return;
            }
            self.inv.remove(&mut self.ents, output, gone, Some(k as u16), |_| true);
        }
    }

    /// Pieces it lays on one another on a belt.
    fn crafter_pile(&self, id: EntityId, o: &Outlet) -> u32 {
        if !o.lane {
            return 1;
        }
        1 + self.bonuses(self.ents.info(id).expect("row without entity").force).belt_stack
    }
}
