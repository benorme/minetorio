//! Surfaces that are one electric network without poles.

use super::*;

impl World {
    /// Attach every member on a surface to one pole that stands nowhere. What is
    /// built there later is not attached: that needs a rule of the surface.
    pub(crate) fn share_grid(&mut self, s: SurfaceId) {
        // --- space --- A platform has such a pole already, for later arrivals too.
        if self.space.pole_on(s).is_some() {
            return;
        }
        let on = |w: &World, e: EntityId| w.grid.member_of(e).is_some() && w.ents.info(e).is_some_and(|i| i.surface == s);
        let all: Vec<EntityId> = self.ents.iter().map(|e| e.0).filter(|e| on(self, *e)).collect();
        if all.is_empty() {
            return;
        }
        let pole = self.grid.net.add_pole(s);
        *slot(&mut self.grid.pole_owner, pole.idx(), EntityId::NONE) = EntityId::NONE;
        for e in &all {
            self.grid.net.attach(self.grid.member_of(*e), pole);
        }
        for e in &all {
            self.sync_member(self.grid.member_of(*e));
        }
        self.drop_reported_jumps();
    }
}
