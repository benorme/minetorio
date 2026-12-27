//! Power switches, stopped machines and charge readings.
//!
//! A switch is two poles without a supply area, one per side. Closing it wires
//! them together, so all the rest is what happens to any two poles.

use super::*;
use crate::control::{WireEnd, WireLine};

impl World {
    /// Move a machine to the clock that stands still, or back to its own.
    /// Its class says which through `is_stopped`.
    pub(crate) fn freeze(&mut self, id: EntityId, stop: bool) {
        let m = self.grid.member_of(id);
        if m.is_some() {
            self.sync_member(m);
        } else {
            self.set_clock(id, if stop { ClockId::FROZEN } else { ClockId::WORLD });
        }
    }
    pub(super) fn is_stopped(&self, id: EntityId) -> bool {
        match self.ents.locate(id) {
            Some((Class::Crafter, i)) => self.crafter_stopped(i),
            Some((Class::Drill, i)) => self.drill_stopped(i),
            _ => false,
        }
    }

    // --- switches -------------------------------------------------------------

    pub(crate) fn add_switch_poles(&mut self, id: EntityId, surface: SurfaceId) -> [PoleId; 2] {
        [0, 1].map(|_| {
            let p = self.grid.net.add_pole(surface);
            *slot(&mut self.grid.pole_owner, p.idx(), EntityId::NONE) = id;
            p
        })
    }

    fn copper_end(&self, (id, side): WireEnd) -> Option<PoleId> {
        match self.ents.locate(id)? {
            (Class::Device, i) => self.circ.devices[i].poles.get(side as usize).copied().filter(|p| p.is_some()),
            _ => self.pole_of(id),
        }
    }

    /// Add or cut a copper wire between any two of poles and switch sides.
    pub(crate) fn copper_wire(&mut self, a: WireEnd, b: WireEnd, on: bool, check: bool) -> bool {
        let (Some(p), Some(q)) = (self.copper_end(a), self.copper_end(b)) else { return false };
        if a.0 == b.0 || (on && check && !self.within_reach(a.0, b.0)) {
            return false;
        }
        self.join(p, q, on)
    }
    fn join(&mut self, p: PoleId, q: PoleId, on: bool) -> bool {
        let net = &mut self.grid.net;
        let done = if on { net.connect(p, q) } else { net.disconnect(p, q) };
        if done {
            for n in [self.grid.net.network_of(p), self.grid.net.network_of(q)] {
                self.sync_net(n);
            }
            self.drop_reported_jumps();
        }
        done
    }

    /// Stage 1 only.
    pub(crate) fn set_switch(&mut self, i: usize, closed: bool) {
        let [l, r] = self.circ.devices[i].poles;
        if l.is_some() {
            self.join(l, r, closed);
        }
    }

    pub(crate) fn remove_switch_poles(&mut self, i: usize) {
        for p in self.circ.devices[i].poles.into_iter().filter(|p| p.is_some()) {
            let near: Vec<PoleId> = self.grid.net.wires(p).collect();
            self.grid.net.remove_pole(p);
            self.grid.pole_owner[p.idx()] = EntityId::NONE;
            for q in near {
                self.sync_net(self.grid.net.network_of(q));
            }
        }
        self.drop_reported_jumps();
    }

    /// Networks on the left and right side of a switch.
    pub fn switch_networks(&self, id: EntityId) -> Option<[NetId; 2]> {
        let (a, b) = (self.copper_end((id, 0))?, self.copper_end((id, 1))?);
        self.switch_closed(id).map(|_| [a, b].map(|p| self.grid.net.network_of(p)))
    }

    /// Copper wires of a pole or switch, seen from it. The inside of a closed
    /// switch is not one.
    pub fn copper_ends(&self, id: EntityId) -> impl Iterator<Item = WireLine> + '_ {
        let side_of = |e: EntityId, p: PoleId| (self.copper_end((e, 1)) == Some(p) && self.pole_of(e).is_none()) as u8;
        let sides = if self.pole_of(id).is_some() { 1 } else { 2 };
        (0..sides).filter_map(move |s| Some((s, self.copper_end((id, s))?))).flat_map(move |(s, p)| {
            self.grid.net.wires(p).filter_map(move |q| {
                let o = self.grid.pole_owner[q.idx()];
                (o != id).then(|| WireLine { a: (id, s), b: (o, side_of(o, q)), colour: None })
            })
        })
    }

    // --- cells ------------------------------------------------------------------

    /// Charge in whole percent, and in how many ticks that can change at the
    /// earliest given the most a cell takes and gives per tick.
    pub(crate) fn cell_reading(&self, id: EntityId) -> (i32, u64) {
        let info = self.ents.info(id).expect("a cell");
        let EntityData::Accumulator { capacity, input, output } = self.protos.entities[info.proto.idx()].data else {
            return (0, u32::MAX as u64);
        };
        let q = self.protos.qualities[info.quality.idx()].power as f64 / BP as f64;
        let real = |uj: u64, most: u64| tp_power::to_uj(joules(uj) * q, most).max(1) as u128;
        let cap = real(capacity, tp_power::MAX_CAPACITY_UJ);
        let (up, down) = (real(input, tp_power::MAX_RATE_UJ), real(output, tp_power::MAX_RATE_UJ));
        let charge = (self.grid.net.charge(self.grid.member_of(id)) as u128).min(cap);
        let percent = charge * 100 / cap;
        let floor = (percent * cap).div_ceil(100);
        let fall = (charge - floor) / down + 1;
        let rise = if percent < 100 { (((percent + 1) * cap).div_ceil(100) - charge).div_ceil(up) } else { u128::MAX };
        (percent as i32, fall.min(rise).clamp(1, u32::MAX as u128) as u64)
    }
}
