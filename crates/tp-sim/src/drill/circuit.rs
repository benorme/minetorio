//! What signal wires do to drills; the same as to crafting machines.

use super::*;

/// In `Hot::flags`: its condition does not hold.
pub(super) const STOPPED: u8 = 2;

impl World {
    pub(crate) fn drill_stop(&mut self, i: usize, stop: bool) {
        let h = &mut self.drills.hot[i];
        h.flags = if stop { h.flags | STOPPED } else { h.flags & !STOPPED };
        let (id, mining) = (h.id, h.state == Mining as u8);
        let draw = self.drill_draw(i);
        self.grid.set_draw(id, draw);
        self.drill_emits(i); // combat
        self.freeze(id, stop);
        if !stop && !mining {
            self.ents.enqueue(id);
        }
    }
    pub(crate) fn drill_stopped(&self, i: usize) -> bool {
        self.drills.hot[i].flags & STOPPED != 0
    }
}
