//! What signal wires do to crafting machines.

use super::*;

/// In `Hot::flags`: its condition does not hold.
pub(super) const STOPPED: u8 = 8;

impl World {
    /// A machine that is stopped keeps the craft it is in, on a clock that
    /// stands still, and draws only its idle power.
    pub(crate) fn crafter_stop(&mut self, i: usize, stop: bool) {
        let h = &mut self.crafters.hot[i];
        h.flags = if stop { h.flags | STOPPED } else { h.flags & !STOPPED };
        let crafting = h.state == Crafting as u8;
        h.flags = if crafting && !stop { h.flags | WORKING } else { h.flags & !WORKING };
        let id = h.id;
        let draw = self.crafter_draw(i);
        self.grid.set_draw(id, draw);
        self.combat.emit(&self.ents, id, if crafting && !stop { crate::combat::FULL } else { 0 }); // combat
        self.freeze(id, stop);
        if !stop && !crafting {
            self.ents.enqueue(id);
        }
    }
    pub(crate) fn crafter_stopped(&self, i: usize) -> bool {
        self.crafters.hot[i].flags & STOPPED != 0
    }
}
