//! One tick.

use super::eval::{eval, lookup, normalise, Env, Inputs, Scratch};
use super::params::{Entry, Params, Sel, Selector, ANY};
use super::*;
use std::cmp::Reverse;

/// Set in a [`Net::subs`] target that is a reader, not a combinator.
const READER: u32 = 1 << 31;

/// Adds sorted, non-zero deltas to a sorted vector, keeping it free of zeros.
fn apply(value: &mut Vec<Entry>, deltas: &[Entry], tmp: &mut Vec<Entry>) {
    if deltas.len() <= 4 {
        for &(s, d) in deltas {
            match value.binary_search_by_key(&s, |e| e.0) {
                Ok(i) => {
                    value[i].1 = value[i].1.wrapping_add(d);
                    if value[i].1 == 0 {
                        value.remove(i);
                    }
                }
                Err(i) => value.insert(i, (s, d)),
            }
        }
        return;
    }
    tmp.clear();
    tmp.extend(Inputs { red: value, green: deltas }.sums(Sel::BOTH));
    value.clear();
    value.extend_from_slice(tmp);
}

impl Circuits {
    /// Runs one tick; see the crate docs for the timing. `now` must increase
    /// from call to call. `days` is indexed by surface; a missing one reads as
    /// zero.
    pub fn tick(&mut self, now: Tick, days: &[Day]) -> Changes<'_> {
        self.work = Work::default();
        self.flips.clear();
        self.changes.clear();
        if !self.net_queue.is_empty() {
            self.settle_networks();
        }
        self.draw_random(now);
        for i in 0..self.tickers.len() {
            self.wake_comb(self.tickers[i]);
        }
        if !self.comb_queue.is_empty() {
            self.run_combinators(now, days);
        }
        if !self.reader_queue.is_empty() {
            self.run_readers();
        }
        Changes { flips: &self.flips, values: &self.changes }
    }

    /// Folds staged output changes into network values and wakes what depends
    /// on the signals that changed.
    fn settle_networks(&mut self) {
        let mut queue = std::mem::take(&mut self.net_queue);
        let mut tmp = std::mem::take(&mut self.tmp);
        for &n in &queue {
            self.nets[n as usize].queued = false;
            if !self.nets[n as usize].alive {
                continue;
            }
            self.work.networks += 1;
            if self.nets[n as usize].stale {
                self.rebuild(n);
                self.index_subs(n);
                for i in 0..self.nets[n as usize].subs.len() {
                    self.wake(self.nets[n as usize].subs[i].1);
                }
                continue;
            }
            let mut deltas = std::mem::take(&mut self.nets[n as usize].pending);
            normalise(&mut deltas);
            if !deltas.is_empty() {
                apply(&mut self.nets[n as usize].value, &deltas, &mut tmp);
                for &(s, _) in &deltas {
                    self.wake_subs(n, s);
                }
                self.wake_subs(n, ANY);
            }
            deltas.clear();
            self.nets[n as usize].pending = deltas;
        }
        queue.clear();
        self.net_queue = queue;
        self.tmp = tmp;
    }

    /// Sums a network from all its emitters.
    fn rebuild(&mut self, n: u32) {
        let net = &mut self.nets[n as usize];
        net.stale = false;
        net.pending.clear();
        net.value.clear();
        for &node in &net.nodes {
            let mut e = self.conns[(node / 2) as usize].emitters;
            while e != NIL {
                let em = &self.emitters[e as usize];
                if em.sel.has(wire_of(node)) {
                    net.value.extend_from_slice(&em.out);
                }
                e = em.next;
            }
        }
        normalise(&mut net.value);
    }

    /// Rebuilds the signal-to-dependents index of a network.
    pub(crate) fn index_subs(&mut self, n: u32) {
        let mut subs = std::mem::take(&mut self.nets[n as usize].subs);
        subs.clear();
        for &node in &self.nets[n as usize].nodes {
            let c = &self.conns[(node / 2) as usize];
            let wire = wire_of(node);
            if c.comb != NIL {
                self.combs[c.comb as usize].params.deps(wire, |s| subs.push((s, c.comb)));
            }
            let mut r = c.readers;
            while r != NIL {
                let reader = &self.readers[r as usize];
                reader.deps(wire, |s| subs.push((s, r | READER)));
                r = reader.next;
            }
        }
        subs.sort_unstable();
        subs.dedup();
        self.nets[n as usize].subs = subs;
    }

    fn wake_subs(&mut self, n: u32, s: SignalId) {
        let subs = &self.nets[n as usize].subs;
        let mut i = subs.partition_point(|x| x.0 < s);
        while let Some(&(sig, target)) = self.nets[n as usize].subs.get(i) {
            if sig != s {
                break;
            }
            self.wake(target);
            i += 1;
        }
    }

    #[inline]
    fn wake(&mut self, target: u32) {
        if target & READER != 0 {
            self.wake_reader(target & !READER);
        } else {
            self.wake_comb(target);
        }
    }

    pub(crate) fn wake_comb(&mut self, c: u32) {
        let comb = &mut self.combs[c as usize];
        if !comb.queued {
            comb.queued = true;
            self.comb_queue.push(c);
        }
    }

    pub(crate) fn wake_reader(&mut self, r: u32) {
        let reader = &mut self.readers[r as usize];
        if !reader.queued {
            reader.queued = true;
            self.reader_queue.push(r);
        }
    }

    pub(crate) fn inputs(&self, conn: u32) -> Inputs<'_> {
        let of = |n: u32| match self.nodes[n as usize].net {
            NIL => &[][..],
            net => &self.nets[net as usize].value,
        };
        Inputs { red: of(conn * 2), green: of(conn * 2 + 1) }
    }

    /// Draws for the random selectors that are due, in `(due, id)` order.
    fn draw_random(&mut self, now: Tick) {
        while let Some(&Reverse((due, c))) = self.timers.peek() {
            if due > now {
                break;
            }
            self.timers.pop();
            let comb = &self.combs[c as usize];
            // An entry whose combinator was removed or re-timed is void.
            let Params::Selector(Selector::Random { interval }) = comb.params else { continue };
            if !comb.alive || comb.due != due {
                continue;
            }
            let mut held = SignalId::NONE;
            if comb.active {
                let count = self.inputs(comb.input).sums(Sel::BOTH).count() as u32;
                if count > 0 {
                    let pick = self.rng.below(count) as usize;
                    held = self.inputs(comb.input).sums(Sel::BOTH).nth(pick).expect("in range").0;
                }
            }
            let next = now + interval.max(1) as Tick;
            let comb = &mut self.combs[c as usize];
            comb.due = next;
            self.timers.push(Reverse((next, c)));
            if comb.held != held {
                comb.held = held;
                self.wake_comb(c);
            }
        }
    }

    /// Evaluates woken combinators on this tick's values and stages the
    /// results. Order does not matter: nothing evaluated here can see them.
    fn run_combinators(&mut self, now: Tick, days: &[Day]) {
        let mut queue = std::mem::take(&mut self.comb_queue);
        let mut out = std::mem::take(&mut self.tmp);
        let mut scratch = std::mem::take(&mut self.scratch);
        for &c in &queue {
            self.combs[c as usize].queued = false;
            if !self.combs[c as usize].alive {
                continue;
            }
            self.work.combinators += 1;
            self.output_of(c, now, days, &mut scratch, &mut out);
            self.stage(self.combs[c as usize].emitter, &out);
        }
        queue.clear();
        self.comb_queue = queue;
        self.tmp = out;
        self.scratch = scratch;
    }

    pub(crate) fn output_of(&self, c: u32, now: Tick, days: &[Day], tmp: &mut Scratch, out: &mut Vec<Entry>) {
        let comb = &self.combs[c as usize];
        if !comb.active {
            out.clear();
            return;
        }
        let day = days.get(comb.surface.idx()).copied().unwrap_or_default();
        let env = Env { signals: &self.signals, now, day, held: comb.held };
        eval(&comb.params, self.inputs(comb.input), &env, tmp, out);
    }

    /// Replaces an emitter's output with `new` (normalised) and queues the
    /// difference on its networks.
    pub(crate) fn stage(&mut self, e: u32, new: &[Entry]) {
        let em = &self.emitters[e as usize];
        if em.out == new {
            return;
        }
        let (conn, sel) = (em.conn, em.sel);
        for node in [conn * 2, conn * 2 + 1] {
            let net = self.nodes[node as usize].net;
            if net == NIL || !sel.has(wire_of(node)) {
                continue;
            }
            let n = &mut self.nets[net as usize];
            if !n.stale {
                let old = &self.emitters[e as usize].out;
                let both = Inputs { red: new, green: old }.both();
                n.pending.extend(both.map(|(s, a, b)| (s, a.wrapping_sub(b))).filter(|d| d.1 != 0));
            }
            self.queue_net(net);
        }
        let out = &mut self.emitters[e as usize].out;
        out.clear();
        out.extend_from_slice(new);
    }

    /// Adds to one signal of an emitter's output.
    pub(crate) fn stage_delta(&mut self, e: u32, sig: SignalId, delta: i32) {
        let em = &mut self.emitters[e as usize];
        let (conn, sel) = (em.conn, em.sel);
        apply(&mut em.out, &[(sig, delta)], &mut Vec::new());
        for node in [conn * 2, conn * 2 + 1] {
            let net = self.nodes[node as usize].net;
            if net != NIL && sel.has(wire_of(node)) {
                if !self.nets[net as usize].stale {
                    self.nets[net as usize].pending.push((sig, delta));
                }
                self.queue_net(net);
            }
        }
    }

    fn run_readers(&mut self) {
        let mut queue = std::mem::take(&mut self.reader_queue);
        queue.sort_unstable();
        for &r in &queue {
            self.readers[r as usize].queued = false;
            let reader = self.readers[r as usize];
            if !reader.alive {
                continue;
            }
            self.work.readers += 1;
            let i = self.inputs(reader.conn);
            let new = match reader.kind {
                ReaderKind::Condition(c) => i.test(&c, (0, 0)).0 as i32,
                ReaderKind::Value(s, sel) => i.get(sel, s),
                ReaderKind::Network(_) => {
                    self.changes.push((ReaderId(r), 0));
                    continue;
                }
            };
            if new != reader.last {
                self.readers[r as usize].last = new;
                match reader.kind {
                    ReaderKind::Condition(_) => self.flips.push((ReaderId(r), new != 0)),
                    _ => self.changes.push((ReaderId(r), new)),
                }
            }
        }
        queue.clear();
        self.reader_queue = queue;
    }

    /// Current value of one signal as seen from a connector.
    pub fn value(&self, at: ConnectorId, sel: Sel, signal: SignalId) -> i32 {
        self.inputs(at.0).get(sel, signal)
    }

    /// Every signal seen from a connector, in signal order.
    pub fn values(&self, at: ConnectorId, sel: Sel) -> impl Iterator<Item = Entry> + '_ {
        self.inputs(at.0).sums(sel)
    }

    /// Whole value of one network, sorted by signal.
    pub fn network_values(&self, net: NetId) -> &[Entry] {
        &self.nets[net.idx()].value
    }

    /// Value of one signal in a network.
    pub fn network_value(&self, net: NetId, signal: SignalId) -> i32 {
        lookup(&self.nets[net.idx()].value, signal)
    }
}
