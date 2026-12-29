//! Power switches, stopped machines and charge readings.
//!
//! A switch is two poles without a supply area, one per side. Closing it wires
//! them together, so all the rest is what happens to any two poles.

use super::*;
use crate::circuit_belts::CellGroup;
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
            _ => self.pole_of(id).filter(|_| side == 0),
        }
    }

    /// Add or cut a copper wire between any two of poles and switch sides.
    pub(crate) fn copper_wire(&mut self, a: WireEnd, b: WireEnd, on: bool, check: bool) -> bool {
        let (Some(p), Some(q)) = (self.copper_end(a), self.copper_end(b)) else { return false };
        if a.0 == b.0 || (on && check && !self.within_reach(a.0, b.0)) {
            return false;
        }
        // What is so already is as good as done: somebody else was quicker.
        self.join(p, q, on);
        true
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

    /// A cell starts or stops being read.
    pub(crate) fn cell_reads(&mut self, id: EntityId, on: bool) {
        let list = &mut self.circ.cells;
        match (list.binary_search(&id), on) {
            (Err(at), true) => list.insert(at, id),
            (Ok(at), false) => {
                list.remove(at);
            }
            _ => return,
        }
        self.circ.derived.groups = None;
    }

    /// Touch the cells whose percentage changed. Cells of one kind on the same
    /// grids hold the same charge, so one look at it does for all of them.
    pub(crate) fn watch_cells(&mut self) {
        if std::mem::take(&mut self.circ.regrid) {
            self.circ.derived.groups = None;
        }
        if self.circ.cells.is_empty() {
            return;
        }
        let mut groups = self.circ.derived.groups.take().unwrap_or_else(|| {
            let mut by = BTreeMap::<_, Vec<EntityId>>::new();
            for &c in &self.circ.cells {
                let info = self.ents.info(c).expect("listed while alive");
                let nets: Vec<u32> = self.grid.net.networks_of(self.grid.member_of(c)).iter().map(|n| n.0).collect();
                // One without a grid keeps its own charge.
                let alone = if nets.is_empty() { c } else { EntityId::NONE };
                by.entry((nets, info.proto, info.quality, alone)).or_default().push(c);
            }
            by.into_values().map(|cells| CellGroup { cells, window: 0..0 }).collect()
        });
        for g in &mut groups {
            if !g.window.contains(&self.grid.net.charge(self.grid.member_of(g.cells[0]))) {
                g.window = self.cell_reading(g.cells[0]).1;
                g.cells.iter().for_each(|c| self.circ.touch(*c));
            }
        }
        self.circ.derived.groups = Some(groups);
    }

    /// Charge in whole percent, and the charges for which that is the same.
    pub(crate) fn cell_reading(&self, id: EntityId) -> (i32, std::ops::Range<u64>) {
        let info = self.ents.info(id).expect("a cell");
        let EntityData::Accumulator { capacity, .. } = self.protos.entities[info.proto.idx()].data else {
            return (0, 0..u64::MAX);
        };
        let q = self.protos.qualities[info.quality.idx()].power as f64 / BP as f64;
        let cap = tp_power::to_uj(joules(capacity) * q, tp_power::MAX_CAPACITY_UJ).max(1) as u128;
        let charge = self.grid.net.charge(self.grid.member_of(id)) as u128;
        let percent = (charge * 100 / cap).min(100);
        let from = |p: u128| (p * cap).div_ceil(100) as u64;
        (percent as i32, from(percent)..if percent < 100 { from(percent + 1) } else { u64::MAX })
    }
}
