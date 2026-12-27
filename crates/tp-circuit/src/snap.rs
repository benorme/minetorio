//! Snapshot and hash. Both walk the same `emit`, so the hash covers exactly
//! what is saved. Lists, dependency indexes and timers are rebuilt on load:
//! their order cannot affect results.

use super::*;
use tp_base::{Hasher64, Reader, SnapError, Snapshot, StateHash, Writer};

const VERSION: u8 = 1;

trait Sink {
    fn n8(&mut self, v: u8);
    fn n32(&mut self, v: u32);
    fn n64(&mut self, v: u64);
    fn list(&mut self, v: &[u32]) {
        self.n32(v.len() as u32);
        v.iter().for_each(|&x| self.n32(x));
    }
    fn entries(&mut self, v: &[Entry]) {
        self.n32(v.len() as u32);
        v.iter().for_each(|e| {
            self.n32(e.0 .0);
            self.n32(e.1 as u32);
        });
    }
    fn operand(&mut self, o: &Operand) {
        self.n32(o.signal.0);
        self.n32(o.constant as u32);
        self.n8(o.nets.0);
    }
    fn condition(&mut self, c: &Condition) {
        self.operand(&c.first);
        self.n8(c.cmp as u8);
        self.operand(&c.second);
    }
    fn outputs(&mut self, v: &[DeciderOutput]) {
        self.n32(v.len() as u32);
        for o in v {
            self.n32(o.signal.0);
            self.n8(o.copy as u8);
            self.n32(o.constant as u32);
            self.n8(o.nets.0);
        }
    }
    fn params(&mut self, p: &Params) {
        match p {
            Params::Constant { enabled, sections } => {
                self.n8(0);
                self.n8(*enabled as u8);
                self.n32(sections.len() as u32);
                for s in sections {
                    self.n8(s.active as u8);
                    self.entries(&s.values);
                }
            }
            Params::Arithmetic { first, op, second, output } => {
                self.n8(1);
                self.operand(first);
                self.n8(*op as u8);
                self.operand(second);
                self.n32(output.0);
            }
            Params::Decider { conditions, outputs, else_outputs } => {
                self.n8(2);
                self.n32(conditions.len() as u32);
                for c in conditions {
                    self.n8(c.join as u8);
                    self.condition(&c.test);
                }
                self.outputs(outputs);
                self.outputs(else_outputs);
            }
            Params::Selector(s) => {
                self.n8(3);
                self.selector(s);
            }
        }
    }
    fn selector(&mut self, s: &Selector) {
        match *s {
            Selector::Select { max, index, cmp } => {
                self.n8(0);
                self.n8(max as u8);
                self.operand(&index);
                self.n8(cmp as u8);
            }
            Selector::Count { output } => {
                self.n8(1);
                self.n32(output.0);
            }
            Selector::Random { interval } => {
                self.n8(2);
                self.n32(interval);
            }
            Selector::StackSize => self.n8(3),
            Selector::RocketCapacity => self.n8(4),
            Selector::QualityFilter { cmp, quality } => {
                self.n8(5);
                self.n8(cmp as u8);
                self.n8(quality.0);
            }
            Selector::QualityTransfer { source, target } => {
                self.n8(6);
                match source {
                    QualitySource::Static(q) => {
                        self.n8(0);
                        self.n8(q.0);
                    }
                    QualitySource::Signal(base) => {
                        self.n8(1);
                        self.n32(base);
                    }
                }
                self.n32(target.0);
            }
            Selector::QualitySelect { highest } => {
                self.n8(7);
                self.n8(highest as u8);
            }
            Selector::Time { game_tick, day_tick, day_length } => {
                self.n8(8);
                [game_tick, day_tick, day_length].iter().for_each(|s| self.n32(s.0));
            }
        }
    }
}

impl Sink for Writer {
    fn n8(&mut self, v: u8) {
        self.u8(v)
    }
    fn n32(&mut self, v: u32) {
        self.u32(v)
    }
    fn n64(&mut self, v: u64) {
        self.u64(v)
    }
}

impl Sink for Hasher64 {
    fn n8(&mut self, v: u8) {
        self.u64(v as u64)
    }
    fn n32(&mut self, v: u32) {
        self.u64(v as u64)
    }
    fn n64(&mut self, v: u64) {
        self.u64(v)
    }
}

type Res<T> = Result<T, SnapError>;

fn bad<T>(what: &'static str) -> Res<T> {
    Err(SnapError::Invalid(what))
}

/// A list of `n` items. Capacity grows with what is really there, so a corrupt
/// length cannot reserve much.
fn many<T>(r: &mut Reader, mut f: impl FnMut(&mut Reader) -> Res<T>) -> Res<Vec<T>> {
    let n = r.u32()?;
    let mut v = Vec::with_capacity(n.min(1 << 12) as usize);
    for _ in 0..n {
        v.push(f(r)?);
    }
    Ok(v)
}

fn signal(r: &mut Reader) -> Res<SignalId> {
    Ok(SignalId(r.u32()?))
}

fn entries(r: &mut Reader) -> Res<Vec<Entry>> {
    many(r, |r| Ok((signal(r)?, r.i32()?)))
}

/// Entries as stored in values and outputs.
fn sorted_entries(r: &mut Reader) -> Res<Vec<Entry>> {
    let v = entries(r)?;
    if v.windows(2).any(|w| w[0].0 >= w[1].0) || v.iter().any(|e| e.1 == 0 || !e.0.is_plain()) {
        return bad("signal vector");
    }
    Ok(v)
}

fn sel(r: &mut Reader) -> Res<Sel> {
    match r.u8()? {
        v @ 0..=3 => Ok(Sel(v)),
        _ => bad("wire selection"),
    }
}

fn pick<T: Copy>(r: &mut Reader, all: &[T]) -> Res<T> {
    all.get(r.u8()? as usize).copied().ok_or(SnapError::Invalid("enum value"))
}

fn operand(r: &mut Reader) -> Res<Operand> {
    Ok(Operand { signal: signal(r)?, constant: r.i32()?, nets: sel(r)? })
}

fn condition(r: &mut Reader) -> Res<Condition> {
    Ok(Condition { first: operand(r)?, cmp: pick(r, &Cmp::ALL)?, second: operand(r)? })
}

fn outputs(r: &mut Reader) -> Res<Vec<DeciderOutput>> {
    many(r, |r| Ok(DeciderOutput { signal: signal(r)?, copy: r.bool()?, constant: r.i32()?, nets: sel(r)? }))
}

fn params(r: &mut Reader) -> Res<Params> {
    Ok(match r.u8()? {
        0 => Params::Constant {
            enabled: r.bool()?,
            sections: many(r, |r| Ok(Section { active: r.bool()?, values: entries(r)? }))?,
        },
        1 => Params::Arithmetic {
            first: operand(r)?,
            op: pick(r, &Op::ALL)?,
            second: operand(r)?,
            output: signal(r)?,
        },
        2 => Params::Decider {
            conditions: many(r, |r| {
                Ok(DeciderCondition { join: pick(r, &[Join::Or, Join::And])?, test: condition(r)? })
            })?,
            outputs: outputs(r)?,
            else_outputs: outputs(r)?,
        },
        3 => Params::Selector(match r.u8()? {
            0 => Selector::Select { max: r.bool()?, index: operand(r)?, cmp: pick(r, &Cmp::ALL)? },
            1 => Selector::Count { output: signal(r)? },
            2 => Selector::Random { interval: r.u32()? },
            3 => Selector::StackSize,
            4 => Selector::RocketCapacity,
            5 => Selector::QualityFilter { cmp: pick(r, &Cmp::ALL)?, quality: QualityId(r.u8()?) },
            6 => Selector::QualityTransfer {
                source: match r.u8()? {
                    0 => QualitySource::Static(QualityId(r.u8()?)),
                    1 => QualitySource::Signal(r.u32()?),
                    _ => return bad("quality source"),
                },
                target: signal(r)?,
            },
            7 => Selector::QualitySelect { highest: r.bool()? },
            8 => Selector::Time { game_tick: signal(r)?, day_tick: signal(r)?, day_length: signal(r)? },
            _ => return bad("selector mode"),
        }),
        _ => return bad("combinator kind"),
    })
}

impl SignalTable {
    fn emit<S: Sink>(&self, s: &mut S) {
        s.n32(self.info.len() as u32);
        for x in &self.info {
            s.n32(x.base);
            s.n8(x.quality.0);
            s.n32(x.stack_size as u32);
            s.n32(x.rocket_capacity as u32);
        }
        s.list(&self.levels);
    }
    fn load(r: &mut Reader) -> Res<Self> {
        let info = many(r, |r| {
            Ok(SignalInfo {
                base: r.u32()?,
                quality: QualityId(r.u8()?),
                stack_size: r.i32()?,
                rocket_capacity: r.i32()?,
            })
        })?;
        Ok(SignalTable::new(info, many(r, |r| r.u32())?))
    }
}

impl Circuits {
    fn emit<S: Sink>(&self, s: &mut S) {
        s.n32(self.nets.len() as u32);
        for n in &self.nets {
            s.n8(n.alive as u8 | (n.stale as u8) << 1);
            if n.alive {
                s.entries(&n.value);
                s.entries(&n.pending);
            }
        }
        s.n32(self.conns.len() as u32);
        for (i, c) in self.conns.iter().enumerate() {
            s.n8(c.alive as u8);
            if c.alive {
                for n in &self.nodes[i * 2..i * 2 + 2] {
                    s.n32(n.net);
                    s.list(&n.wires);
                }
            }
        }
        s.n32(self.emitters.len() as u32);
        for e in &self.emitters {
            s.n8(e.alive as u8);
            if e.alive {
                s.n32(e.conn);
                s.n8(e.sel.0);
                s.entries(&e.out);
            }
        }
        s.n32(self.combs.len() as u32);
        for c in &self.combs {
            s.n8(c.alive as u8);
            if c.alive {
                s.n8(c.active as u8);
                s.n32(c.surface.0 as u32);
                s.list(&[c.input, c.output, c.emitter, c.held.0]);
                s.n64(c.due);
                s.params(&c.params);
            }
        }
        s.n32(self.readers.len() as u32);
        for r in &self.readers {
            s.n8(r.alive as u8);
            if r.alive {
                s.n32(r.conn);
                s.n32(r.last as u32);
                match &r.kind {
                    ReaderKind::Condition(c) => {
                        s.n8(0);
                        s.condition(c);
                    }
                    ReaderKind::Value(x, sel) => {
                        s.n8(1);
                        s.n32(x.0);
                        s.n8(sel.0);
                    }
                    ReaderKind::Network(sel) => {
                        s.n8(2);
                        s.n8(sel.0);
                    }
                }
            }
        }
        for l in [
            &self.free_nets,
            &self.free_conns,
            &self.free_emitters,
            &self.free_combs,
            &self.free_readers,
            &self.net_queue,
            &self.comb_queue,
            &self.reader_queue,
        ] {
            s.list(l);
        }
    }

    /// Rebuilds everything derived, checking references as it goes.
    fn link(&mut self) -> Res<()> {
        for n in 0..self.nodes.len() {
            let net = self.nodes[n].net;
            let wires = &self.nodes[n].wires;
            if wires.is_empty() != (net == NIL) || wires.windows(2).any(|w| w[0] >= w[1]) {
                return bad("wires");
            }
            for &w in wires {
                let ok = self.nodes.get(w as usize).is_some_and(|q| {
                    w as usize != n && (w ^ n as u32) & 1 == 0 && q.net == net && q.wires.binary_search(&(n as u32)).is_ok()
                });
                if !ok {
                    return bad("wire end");
                }
            }
            if net != NIL {
                if !self.nets.get(net as usize).is_some_and(|x| x.alive) {
                    return bad("network id");
                }
                self.put_in_net(n as u32, net);
            }
        }
        let live = |conns: &[Conn], c: u32| conns.get(c as usize).is_some_and(|c| c.alive);
        for (i, e) in self.emitters.iter_mut().enumerate().filter(|e| e.1.alive) {
            if !live(&self.conns, e.conn) {
                return bad("emitter connector");
            }
            e.next = std::mem::replace(&mut self.conns[e.conn as usize].emitters, i as u32);
        }
        for (i, r) in self.readers.iter_mut().enumerate().filter(|r| r.1.alive) {
            if !live(&self.conns, r.conn) {
                return bad("reader connector");
            }
            r.next = std::mem::replace(&mut self.conns[r.conn as usize].readers, i as u32);
        }
        for (i, c) in self.combs.iter().enumerate().filter(|c| c.1.alive) {
            let constant = matches!(c.params, Params::Constant { .. });
            if !live(&self.conns, c.input)
                || !live(&self.conns, c.output)
                || constant != (c.input == c.output)
                || !self.emitters.get(c.emitter as usize).is_some_and(|e| e.alive && e.conn == c.output)
            {
                return bad("combinator");
            }
            if !constant {
                self.conns[c.input as usize].comb = i as u32;
            }
            match c.params {
                Params::Selector(Selector::Random { .. }) => self.timers.push(Reverse((c.due, i as u32))),
                Params::Selector(Selector::Time { .. }) => self.tickers.push(i as u32),
                _ => {}
            }
        }
        for &n in &self.net_queue {
            self.nets.get_mut(n as usize).ok_or(SnapError::Invalid("queue"))?.queued = true;
        }
        for &c in &self.comb_queue {
            self.combs.get_mut(c as usize).ok_or(SnapError::Invalid("queue"))?.queued = true;
        }
        for &r in &self.reader_queue {
            self.readers.get_mut(r as usize).ok_or(SnapError::Invalid("queue"))?.queued = true;
        }
        for n in 0..self.nets.len() {
            if self.nets[n].alive && !self.nets[n].stale {
                self.index_subs(n as u32);
            }
        }
        Ok(())
    }
}

/// A free list must name every dead slot once.
fn free_list(r: &mut Reader, dead: impl Iterator<Item = bool>) -> Res<Vec<u32>> {
    let v = many(r, |r| r.u32())?;
    let mut sorted = v.clone();
    sorted.sort_unstable();
    if sorted.into_iter().eq(dead.enumerate().filter(|d| d.1).map(|d| d.0 as u32)) {
        Ok(v)
    } else {
        bad("free list")
    }
}

impl Snapshot for Circuits {
    fn save(&self, w: &mut Writer) {
        w.u8(VERSION);
        self.rng.save(w);
        self.signals.emit(w);
        self.emit(w);
    }

    fn load(r: &mut Reader<'_>) -> Res<Self> {
        if r.u8()? != VERSION {
            return bad("circuit version");
        }
        let mut c = Circuits::new(0, SignalTable::default());
        c.rng = Rng::load(r)?;
        c.signals = SignalTable::load(r)?;
        c.nets = many(r, |r| {
            let flags = r.u8()?;
            let mut n = Net { alive: flags & 1 != 0, stale: flags & 2 != 0, ..Net::default() };
            if n.alive {
                n.value = sorted_entries(r)?;
                n.pending = entries(r)?;
            }
            Ok(n)
        })?;
        let nodes = &mut c.nodes;
        c.conns = many(r, |r| {
            let alive = r.bool()?;
            for _ in 0..2 {
                let mut n = Node::NEW;
                if alive {
                    n.net = r.u32()?;
                    n.wires = many(r, |r| r.u32())?;
                }
                nodes.push(n);
            }
            Ok(Conn { alive, comb: NIL, emitters: NIL, readers: NIL })
        })?;
        c.emitters = many(r, |r| {
            let mut e = Emitter { alive: r.bool()?, conn: NIL, sel: Sel::NEITHER, next: NIL, out: Vec::new() };
            if e.alive {
                e.conn = r.u32()?;
                e.sel = sel(r)?;
                e.out = sorted_entries(r)?;
            }
            Ok(e)
        })?;
        c.combs = many(r, |r| {
            let mut c = Comb {
                alive: r.bool()?,
                active: false,
                queued: false,
                surface: SurfaceId::NONE,
                input: NIL,
                output: NIL,
                emitter: NIL,
                held: SignalId::NONE,
                due: 0,
                params: Params::Constant { enabled: false, sections: Vec::new() },
            };
            if c.alive {
                c.active = r.bool()?;
                c.surface = SurfaceId(u16::try_from(r.u32()?).or(bad("surface"))?);
                let ids = many(r, |r| r.u32())?;
                let [input, output, emitter, held] = ids[..] else { return bad("combinator ids") };
                (c.input, c.output, c.emitter, c.held) = (input, output, emitter, SignalId(held));
                c.due = r.u64()?;
                c.params = params(r)?;
            }
            Ok(c)
        })?;
        c.readers = many(r, |r| {
            let mut x = ReaderState {
                alive: r.bool()?,
                queued: false,
                conn: NIL,
                next: NIL,
                kind: ReaderKind::Network(Sel::NEITHER),
                last: 0,
            };
            if x.alive {
                x.conn = r.u32()?;
                x.last = r.i32()?;
                x.kind = match r.u8()? {
                    0 => ReaderKind::Condition(condition(r)?),
                    1 => ReaderKind::Value(signal(r)?, sel(r)?),
                    2 => ReaderKind::Network(sel(r)?),
                    _ => return bad("reader kind"),
                };
            }
            Ok(x)
        })?;
        c.free_nets = free_list(r, c.nets.iter().map(|x| !x.alive))?;
        c.free_conns = free_list(r, c.conns.iter().map(|x| !x.alive))?;
        c.free_emitters = free_list(r, c.emitters.iter().map(|x| !x.alive))?;
        c.free_combs = free_list(r, c.combs.iter().map(|x| !x.alive))?;
        c.free_readers = free_list(r, c.readers.iter().map(|x| !x.alive))?;
        c.net_queue = many(r, |r| r.u32())?;
        c.comb_queue = many(r, |r| r.u32())?;
        c.reader_queue = many(r, |r| r.u32())?;
        c.link()?;
        Ok(c)
    }
}

impl StateHash for Circuits {
    fn state_hash(&self, h: &mut Hasher64) {
        self.rng.state_hash(h);
        self.signals.emit(h);
        self.emit(h);
    }
}

/// Settings travel in actions and are stored outside [`Circuits`] too, in the
/// same encoding.
macro_rules! plain {
    ($($t:ty: $emit:expr, $load:expr;)*) => {$(
        impl Snapshot for $t {
            fn save(&self, w: &mut Writer) {
                $emit(self, w)
            }
            fn load(r: &mut Reader<'_>) -> Res<Self> {
                $load(r)
            }
        }
        impl StateHash for $t {
            fn state_hash(&self, h: &mut Hasher64) {
                $emit(self, h)
            }
        }
    )*};
}
plain! {
    Params: |p: &Params, s: &mut dyn Sink| s.params(p), params;
    Condition: |c: &Condition, s: &mut dyn Sink| s.condition(c), condition;
    Sel: |x: &Sel, s: &mut dyn Sink| s.n8(x.0), sel;
}
