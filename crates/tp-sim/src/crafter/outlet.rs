//! Machines that put their results out by themselves.
//!
//! Measured on 26 small scenes. When a craft ends each kind of result goes out at
//! once, as far as there is room for it: into a chest all of them, and into a
//! machine those it takes, even if an older kind is stuck. Onto a belt that is two
//! kinds, one piece of each, if nothing was left inside. What stays inside goes
//! later, the first slot first, and while that finds no room nothing else goes.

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

    /// Give away what a craft has just made; `had` was inside before.
    pub(super) fn crafter_give(&mut self, i: usize, had: [u32; KINDS]) {
        let Hot { id, output, outlet, .. } = self.crafters.hot[i];
        let o = self.crafters.outlets[outlet as usize];
        let store = !o.lane && crate::ground::pile_of(o.dst).is_none();
        if store || had.iter().all(|&n| n == 0) {
            let now = self.crafter_holding(i);
            let kinds = (0..KINDS).filter(|&k| now[k] > had[k]).count();
            let mut nth = 0;
            for k in 0..KINDS {
                if now[k] <= had[k] {
                    continue;
                }
                let s = self.inv.slots(output)[k];
                let st = ItemStack { count: now[k] - had[k], ..s.stack() };
                let gone = self.outlet_give(id, &o, st, self.crafter_pile(id, &o), kinds > 1 && nth == 0);
                if gone > 0 {
                    self.inv.remove(&mut self.ents, output, gone, None, |x| x.holds(s.item, s.quality));
                }
                nth += 1;
                if !store && (gone == 0 || nth == 2) {
                    break;
                }
            }
        }
        self.crafter_hand_on(i);
    }

    /// Give away what is left inside, the first slot first, and wait for room.
    pub(super) fn crafter_hand_on(&mut self, i: usize) {
        let Hot { id, output, outlet, .. } = self.crafters.hot[i];
        let mut o = self.crafters.outlets[outlet as usize];
        if o.waits != 0 {
            return;
        }
        while let Some(s) = self.inv.slots(output).iter().find(|s| s.count > 0).copied() {
            let gone = self.outlet_give(id, &o, s.stack(), self.crafter_pile(id, &o), false);
            if gone == 0 {
                self.outlet_wait(id, &mut o, 1, s.stack());
                self.crafters.outlets[outlet as usize] = o;
                return;
            }
            self.inv.remove(&mut self.ents, output, gone, None, |x| x.holds(s.item, s.quality));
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
