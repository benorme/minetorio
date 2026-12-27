//! Building circuits in a given state.
//!
//! Order: entities and their recipes first, then wires, settings and outputs
//! in any order.

use super::*;
use crate::control::{Control, DeviceSettings, WireEnd};
use tp_circuit::{Entry, Params, Wire};

impl WorldBuilder {
    /// The world so far, to look at.
    pub fn world(&self) -> &World {
        &self.w
    }
    /// A signal wire, whatever its length. Naming it from both ends is fine.
    pub fn signal_wire(&mut self, a: WireEnd, b: WireEnd, wire: Wire) {
        let ok = self.w.signal_wire(a, b, wire, true, false).is_ok();
        self.count(ok);
    }
    /// A copper wire with a power switch at one end or both; side 0 is left.
    /// Works for two poles as well.
    pub fn copper_wire(&mut self, a: WireEnd, b: WireEnd) {
        let ends = [a, b].iter().all(|e| self.w.pole_of(e.0).is_some() || self.w.switch_closed(e.0).is_some() && e.1 < 2);
        self.w.copper_wire(a, b, true, false);
        self.count(ends && a.0 != b.0);
    }
    /// A combinator's settings and what it put out in the last tick, which it
    /// goes on from (`&[]` if not known).
    pub fn combinator(&mut self, id: EntityId, params: Params, last: &[Entry]) {
        let ok = self.w.set_combinator(id, params).is_ok();
        if ok && !last.is_empty() {
            self.w.set_combinator_output(id, last);
        }
        self.count(ok);
    }
    /// Circuit settings of any other entity. `on` says whether its condition
    /// held when it was saved; `None` starts it as working. Give it, or a
    /// machine that should stand still works for one tick.
    pub fn control(&mut self, id: EntityId, c: Control, on: Option<bool>) {
        let ok = self.w.set_control(id, c).is_ok();
        if let (true, Some(on)) = (ok, on) {
            self.running.push((id, on));
        }
        self.count(ok);
    }
    pub fn device(&mut self, id: EntityId, s: DeviceSettings) {
        let ok = self.w.set_device(id, s).is_ok();
        self.count(ok);
    }
    /// What a tank holds, whole units and degrees, for its signals. Stands until
    /// its level changes; not needed if `segment` fills it. After `control`.
    pub fn tank_reading(&mut self, id: EntityId, fluid: FluidId, amount: i32, degrees: i32) {
        self.count(self.w.control(id).is_some());
        self.w.set_tank_reading(id, fluid, amount, degrees);
    }

    /// Belts and switches, before belts are committed.
    pub(super) fn finish_wires(&mut self) {
        for (id, on) in &self.running {
            if matches!(self.w.ents.locate(*id), Some((Class::Belt | Class::Device, _))) {
                self.w.set_running(*id, *on);
            }
        }
        self.w.apply_toggles();
    }
    /// Machines, once their jobs are in place.
    pub(super) fn finish_running(&mut self) {
        std::mem::take(&mut self.running).into_iter().for_each(|(id, on)| self.w.set_running(id, on));
    }
}
