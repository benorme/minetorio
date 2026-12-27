//! The per-tick pass over active flows and pumps.

use super::*;

impl Fluids {
    /// Runs one tick: sources, pumps, sinks. `advance(token)` says how far a
    /// pump's power clock moved, `0..=CLOCK_ONE`; it is asked only for pumps
    /// that have something to move.
    ///
    /// Something goes to sleep on the first visit that finds it blocked, not
    /// when it becomes so, which spares a link that is drained and refilled
    /// every tick from sleeping and waking every tick.
    pub fn tick(&mut self, mut advance: impl FnMut(u32) -> u64) {
        self.reports.clear();
        self.pump_changes.clear();
        self.work = Work::default();
        let mut at = 0;
        while let Some(f) = self.sources_on.next(at) {
            self.run_source(f);
            at = f + 1;
        }
        at = 0;
        while let Some(p) = self.pumps_on.next(at) {
            self.run_pump(p, &mut advance);
            at = p + 1;
        }
        at = 0;
        while let Some(f) = self.sinks_on.next(at) {
            self.run_sink(f);
            at = f + 1;
        }
        self.work.lists = std::mem::take(&mut self.lists);
    }

    fn report(&mut self, f: u32, moved: Parcel) {
        self.work.flows += 1;
        let flow = &mut self.flows[f as usize];
        flow.moved = moved.amount;
        self.reports.push(FlowReport { flow: FlowId(f), token: flow.token, moved });
    }

    fn run_source(&mut self, f: u32) {
        let Flow { rate, port, temp, fluid, .. } = self.flows[f as usize];
        let s = self.node_seg[self.ports[port as usize].node as usize];
        if !self.wait_room(port, s, fluid, 1) {
            self.sources_on.clear(f);
            return self.report(f, Parcel::default());
        }
        let seg = &self.segs[s as usize];
        let n = rate.min(tap_limit(false, seg.amount, seg.capacity));
        self.fill(s, fluid, n, temp);
        self.report(f, Parcel { fluid: FluidId(fluid), amount: n, temp });
    }

    fn run_sink(&mut self, f: u32) {
        let Flow { rate, port, .. } = self.flows[f as usize];
        let s = self.node_seg[self.ports[port as usize].node as usize];
        let seg = &self.segs[s as usize];
        if seg.blocked || seg.amount == 0 {
            let need = if seg.blocked { NEVER } else { 1 };
            self.wait(port, s, RISE, need);
            self.sinks_on.clear(f);
            return self.report(f, Parcel::default());
        }
        let n = rate.min(tap_limit(true, seg.amount, seg.capacity));
        let out = self.drain(s, n);
        self.report(f, out);
    }

    fn run_pump(&mut self, p: u32, advance: &mut impl FnMut(u32) -> u64) {
        self.work.pumps += 1;
        let Pump { rate, frac, from, to, token, filter, scaled, .. } = self.pumps[p as usize];
        let a = self.node_seg[self.ports[from as usize].node as usize];
        let b = self.node_seg[self.ports[to as usize].node as usize];
        let (src, dst) = (&self.segs[a as usize], &self.segs[b as usize]);

        // Each case waits for the only events that can end it: a list and an
        // amount for the source port, the sink port, or both.
        let waits = if a == b || src.blocked {
            Some((Some((FALL, NEVER)), None))
        } else if dst.blocked {
            Some((None, Some((FALL, NEVER))))
        } else if src.amount == 0 {
            Some((Some((RISE, 1)), None))
        } else if (filter != NO_FLUID && filter != src.fluid) || !dst.accepts(src.fluid) {
            Some((Some((FALL, src.capacity)), Some((FALL, dst.capacity))))
        } else if dst.room() == 0 {
            Some((None, Some((FALL, 1))))
        } else {
            None
        };
        if let Some((on_src, on_dst)) = waits {
            if let Some((list, need)) = on_src {
                self.wait(from, a, list, need);
            }
            if let Some((list, need)) = on_dst {
                self.wait(to, b, list, need);
            }
            self.pumps_on.clear(p);
            self.pumps[p as usize].moved = 0;
            self.pump_changes.push((token, false));
            return;
        }

        // VERIFY against the game: linear in how full the source is.
        let rate = if scaled {
            (rate as u128 * src.amount as u128).div_ceil(src.capacity as u128) as u64
        } else {
            rate
        };
        let owed = rate * advance(token).min(CLOCK_ONE) + frac;
        let n = (owed / CLOCK_ONE).min(src.amount).min(dst.room());
        let pump = &mut self.pumps[p as usize];
        pump.frac = owed % CLOCK_ONE;
        if pump.moved == 0 && n > 0 {
            self.pump_changes.push((token, true));
        }
        pump.moved = n;
        if n > 0 {
            let out = self.drain(a, n);
            self.fill(b, out.fluid.0, n, out.temp);
        }
    }
}
