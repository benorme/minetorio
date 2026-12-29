//! What a railway shares with the pipes and wires around it (DESIGN sections
//! 16 to 18).
//!
//! **Fluid wagons.** A berthed one is a node of the fluid network, joined to
//! every pump box whose connection point faces one of its tiles. Pumps then need
//! not know what they face. When the train leaves, the node goes and takes its
//! part of the fluid with it.
//!
//! **Circuit waits.** While a train stands at a wired stop, the circuit
//! conditions of its active record and its interrupts are readers on the stop's
//! connector. The circuit stage reports their flips; nothing polls.
//!
//! SEAM: a stop does not put its train's contents, identity or count on its
//! wires, and does not take its limit or priority from them.

use crate::action::{Reject, ANY_BOX};
use crate::entity::Class;
use crate::proto::stock;
use crate::rail_geom::Spot;
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_circuit::Condition;
use tp_fluid::{Fluids, NodeId, NodeSpec, MAX_AMOUNT};
use tp_rail::{Cond, TrainId};

impl World {
    // --- fluid wagons ---------------------------------------------------------

    fn is_fluid_wagon(&self, id: EntityId) -> Option<usize> {
        self.stock_row(id).filter(|&i| self.rails.stock[i].kind == stock::FLUID)
    }

    /// Make a carriage that was just berthed on `r` part of the pipes.
    pub(crate) fn wagon_join(&mut self, i: usize, at: &Spot, r: TileRect) {
        let c = self.rails.stock[i];
        if c.kind != stock::FLUID || c.node.is_some() {
            return;
        }
        let (x, y) = at.pos.tile();
        let capacity = self.stock_proto(i).capacity;
        // Too small to matter for how far a segment reaches.
        let spec = NodeSpec { capacity, filter: FluidId::NONE, tiles: [x, y, x + 1, y + 1], max_extent: u32::MAX };
        let node = self.pipes.net.add_node(spec);
        self.rails.stock[i].node = node;
        pour(&mut self.pipes.net, node, c.id, c.fluid, c.amount, c.temp);
        self.pipes.net.watch(node, Some(c.id.0));
        let mut pumps = vec![];
        for (x, y) in r.grown(1).tiles() {
            let e = self.surfaces[c.surface.idx()].at(x, y);
            if matches!(self.ents.locate(e), Some((Class::Pump, _))) && !pumps.contains(&e) {
                pumps.push(e);
            }
        }
        pumps.into_iter().for_each(|e| self.pump_meets_wagons(e));
        self.wagon_level(c.id);
    }

    /// Join a pump to the berthed wagons it faces. Different fluids stay apart.
    pub(crate) fn pump_meets_wagons(&mut self, pump: EntityId) {
        let Some(s) = self.ents.info(pump).map(|i| i.surface.idx()) else { return };
        if self.rails.nets.get(s).is_none_or(|n| n.berths.is_empty()) {
            return;
        }
        let mut met = false;
        for (node, tile) in self.open_points(pump) {
            let Some(wagon) = self.wagon_at(s, tile) else { continue };
            let _ = self.pipes.net.connect(wagon, node);
            met = true;
        }
        if met {
            self.pump_ends_changed(pump);
        }
    }
    /// The node of the fluid wagon that is berthed on a tile.
    pub(crate) fn wagon_at(&self, s: usize, tile: (i32, i32)) -> Option<NodeId> {
        let e = *self.rails.nets.get(s)?.berths.get(&tile)?;
        Some(self.rails.stock[self.is_fluid_wagon(e)?].node).filter(|n| n.is_some())
    }

    /// Take a carriage out of the pipes with what is in it.
    pub(crate) fn wagon_part(&mut self, i: usize) {
        let node = std::mem::replace(&mut self.rails.stock[i].node, NodeId::NONE);
        if node.is_some() {
            let p = self.pipes.net.remove_node(node);
            let c = &mut self.rails.stock[i];
            (c.fluid, c.amount, c.temp) = (if p.amount > 0 { p.fluid } else { FluidId::NONE }, p.amount, p.temp);
        }
    }

    /// Note what a berthed wagon holds now. False for anything else.
    pub(crate) fn wagon_level(&mut self, id: EntityId) -> bool {
        let Some(i) = self.is_fluid_wagon(id) else { return false };
        let c = self.rails.stock[i];
        if c.node.is_none() {
            return true;
        }
        let net = &self.pipes.net;
        let (seg, amount) = (net.info(net.segment(c.node)), net.node_amount(c.node));
        let r = &mut self.rails.stock[i];
        (r.fluid, r.amount, r.temp) = (if amount > 0 { seg.fluid } else { FluidId::NONE }, amount, seg.temp);
        if amount != c.amount && c.train.is_some() {
            self.rails.nets[c.surface.idx()].rail.touch(c.train, true);
        }
        true
    }

    /// Replace what a wagon holds. For building worlds.
    pub(crate) fn wagon_fill(&mut self, i: usize, fluid: FluidId, amount: u64, temp: i32) {
        let c = &mut self.rails.stock[i];
        (c.fluid, c.amount, c.temp) = (if amount > 0 { fluid } else { FluidId::NONE }, amount, temp);
        let c = *c;
        if c.node.is_some() {
            let tap = self.pipes.net.add_tap(c.node, c.id.0);
            self.pipes.net.take(tap, MAX_AMOUNT);
            self.pipes.net.remove_tap(tap);
            pour(&mut self.pipes.net, c.node, c.id, c.fluid, c.amount, c.temp);
        }
    }

    /// Throw away what a fluid wagon holds, and with `all` what the pipes at its
    /// platform do.
    pub(crate) fn wagon_flush(&mut self, i: usize, slot: u8, all: bool) -> Result<(), Reject> {
        let c = &mut self.rails.stock[i];
        if c.kind != stock::FLUID || !matches!(slot, 0 | ANY_BOX) {
            return Err(Reject::NotSupported);
        }
        if c.node.is_some() {
            self.pipes.net.flush(c.node, all); // `wagon_level` follows
        } else {
            (c.fluid, c.amount, c.temp) = (FluidId::NONE, 0, 0);
        }
        Ok(())
    }

    // --- circuit waits --------------------------------------------------------

    /// Register what the train waits for, now that it stands at a stop, its
    /// orders changed, or the stop's wires did.
    pub(crate) fn train_listen(&mut self, s: usize, t: TrainId) {
        self.train_unlisten(s, t);
        let net = &self.rails.nets[s];
        let stop = net.rail.train_stop(t);
        if !net.rail.is_standing(t) || stop.is_none() {
            return;
        }
        let Some((sched, record)) = net.rail.schedule(t) else { return };
        let now = sched.records.get(record as usize).map_or(&[][..], |r| &r.wait);
        let mut wanted: Vec<u32> = vec![];
        for w in now.iter().chain(sched.interrupts.iter().flat_map(|i| &i.when)) {
            if let Cond::Circuit(h) = w.cond {
                if !wanted.contains(&h) {
                    wanted.push(h);
                }
            }
        }
        let stop = net.stops[stop.idx()];
        for h in wanted {
            let when = self.rails.conditions[h as usize];
            if let Some(r) = self.stop_condition(stop, &when) {
                self.rails.nets[s].trains[t.idx()].readers.push((h, r));
            }
        }
        self.rails.nets[s].rail.touch(t, false);
    }

    pub(crate) fn train_unlisten(&mut self, s: usize, t: TrainId) {
        let Some(row) = self.rails.nets[s].trains.get_mut(t.idx()) else { return };
        for (_, r) in std::mem::take(&mut row.readers) {
            self.circ.net.remove_reader(r);
        }
    }

    /// Trains that stand at a stop.
    fn trains_at(&self, stop: EntityId) -> Option<(usize, Vec<TrainId>)> {
        let (Class::TrainStop, i) = self.ents.locate(stop)? else { return None };
        let s = self.ents.info(stop)?.surface.idx();
        let rail = &self.rails.nets.get(s)?.rail;
        Some((s, rail.stop_trains(self.rails.stops[i].stop).filter(|&t| rail.is_standing(t) && rail.train_stop(t) == self.rails.stops[i].stop).collect()))
    }

    /// The wires of a stop changed, or it is about to go.
    pub(crate) fn stop_rewired(&mut self, stop: EntityId, gone: bool) {
        for t in self.trains_at(stop).into_iter().flat_map(|(s, v)| v.into_iter().map(move |t| (s, t))) {
            if gone { self.train_unlisten(t.0, t.1) } else { self.train_listen(t.0, t.1) }
        }
    }

    /// A condition some train waits for at this stop flipped.
    pub(crate) fn stop_told(&mut self, stop: EntityId) {
        for (s, t) in self.trains_at(stop).into_iter().flat_map(|(s, v)| v.into_iter().map(move |t| (s, t))) {
            self.rails.nets[s].rail.touch(t, false);
        }
    }

    /// A wired stop or signal is switched by its enable condition.
    pub(crate) fn rail_run(&mut self, id: EntityId, on: bool) {
        let Some(s) = self.ents.info(id).map(|i| i.surface.idx()) else { return };
        match self.ents.locate(id) {
            Some((Class::TrainStop, i)) => {
                let r = &self.rails.stops[i];
                if r.stop.is_some() {
                    let open = on && r.enabled;
                    self.rails.nets[s].rail.set_stop_enabled(r.stop, open).expect("a live stop");
                }
            }
            Some((Class::RailSignal, i)) => {
                let x = self.rails.signals[i].signal;
                if x.is_some() {
                    self.rails.nets[s].rail.set_signal_closed(x, !on).expect("a live signal");
                }
            }
            _ => {}
        }
    }
}

fn pour(net: &mut Fluids, node: NodeId, id: EntityId, fluid: FluidId, amount: u64, temp: i32) {
    if amount > 0 && fluid.is_some() {
        let tap = net.add_tap(node, id.0);
        net.put(tap, fluid, amount, temp);
        net.remove_tap(tap);
    }
}

/// Every signal a wait condition names.
pub(crate) fn condition_signals(c: &Condition) -> [tp_circuit::SignalId; 2] {
    [c.first.signal, c.second.signal]
}
