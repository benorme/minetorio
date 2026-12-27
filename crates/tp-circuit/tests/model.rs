//! Random circuits against a naive model that floods every network, sums every
//! emitter and evaluates every combinator on every tick.

use std::collections::{BTreeMap, BTreeSet};
use tp_base::{Hasher64, QualityId, Reader, Rng, Snapshot, StateHash, SurfaceId, Writer};
use tp_circuit::*;

type Bag = BTreeMap<u32, i32>;

const SIGNALS: u32 = 12; // 4 bases in 3 qualities.
const EACH: SignalId = SignalId::EACH;
const ANYTHING: SignalId = SignalId::ANYTHING;
const EVERYTHING: SignalId = SignalId::EVERYTHING;
const NONE: SignalId = SignalId::NONE;

fn table() -> SignalTable {
    let info = (0..SIGNALS)
        .map(|i| SignalInfo {
            base: i / 3,
            quality: QualityId((i % 3) as u8),
            stack_size: if i < 9 { 50 * (i as i32 / 3 + 1) } else { 0 },
            rocket_capacity: if i < 6 { 10 } else { 0 },
        })
        .collect();
    SignalTable::new(info, vec![0, 1, 3])
}

fn add(b: &mut Bag, s: u32, v: i32) {
    let e = b.entry(s).or_insert(0);
    *e = e.wrapping_add(v);
}

fn clean(mut b: Bag) -> Bag {
    b.retain(|_, v| *v != 0);
    b
}

/// What one connector sees.
#[derive(Clone, Default)]
struct Seen {
    red: Bag,
    green: Bag,
}

impl Seen {
    fn on(&self, sel: Sel) -> Bag {
        let mut b = Bag::new();
        if sel.has(Wire::Red) {
            self.red.iter().for_each(|(&s, &v)| add(&mut b, s, v));
        }
        if sel.has(Wire::Green) {
            self.green.iter().for_each(|(&s, &v)| add(&mut b, s, v));
        }
        clean(b)
    }
    fn get(&self, sel: Sel, s: u32) -> i32 {
        self.on(sel).get(&s).copied().unwrap_or(0)
    }
    fn operand(&self, o: &Operand, each: Option<u32>) -> i32 {
        if o.signal == NONE {
            o.constant
        } else if o.signal == EACH {
            each.map_or(0, |s| self.get(o.nets, s))
        } else if o.signal.is_plain() {
            self.get(o.nets, o.signal.0)
        } else {
            0
        }
    }
    fn test(&self, c: &Condition, each: Option<u32>) -> (bool, Option<u32>) {
        let b = self.operand(&c.second, each);
        let ok = |a: i32| match c.cmp {
            Cmp::Lt => a < b,
            Cmp::Gt => a > b,
            Cmp::Eq => a == b,
            Cmp::Ge => a >= b,
            Cmp::Le => a <= b,
            Cmp::Ne => a != b,
        };
        let set = self.on(c.first.nets);
        if c.first.signal == NONE {
            (false, None)
        } else if c.first.signal == EVERYTHING {
            (set.values().all(|&v| ok(v)), None)
        } else if c.first.signal == ANYTHING {
            let hit = set.iter().find(|e| ok(*e.1)).map(|e| *e.0);
            (hit.is_some(), hit)
        } else {
            (ok(self.operand(&c.first, each)), None)
        }
    }
    /// The signals `EACH` stands for, given all operands.
    fn domain(&self, ops: &[Operand]) -> Option<BTreeSet<u32>> {
        let each: Vec<_> = ops.iter().filter(|o| o.signal == EACH).collect();
        if each.is_empty() {
            return None;
        }
        Some(each.iter().flat_map(|o| self.on(o.nets).into_keys()).collect())
    }
}

fn wide_op(op: Op, a: i32, b: i32) -> i32 {
    let (x, y) = (a as i64, b as i64);
    let v = match op {
        Op::Mul => x * y,
        Op::Div => if y == 0 { 0 } else { x / y },
        Op::Add => x + y,
        Op::Sub => x - y,
        Op::Mod => if y == 0 { 0 } else { x % y },
        Op::Pow if b < 0 => match a {
            1 => 1,
            -1 => if y % 2 == 0 { 1 } else { -1 },
            _ => 0,
        },
        Op::Pow => {
            let (mut r, mut base, mut n) = (1i32, a, b);
            while n > 0 {
                if n % 2 == 1 {
                    r = r.wrapping_mul(base);
                }
                base = base.wrapping_mul(base);
                n /= 2;
            }
            r as i64
        }
        Op::Shl => x << (y & 31),
        Op::Shr => x >> (y & 31),
        Op::And => x & y,
        Op::Or => x | y,
        Op::Xor => x ^ y,
    };
    v as i32
}

fn naive(p: &Params, i: &Seen, t: &SignalTable, now: u64, day: Day) -> Bag {
    let mut out = Bag::new();
    let all = i.on(Sel::BOTH);
    match p {
        Params::Constant { enabled, sections } => {
            for s in sections {
                for &(sig, v) in &s.values {
                    if *enabled && s.active {
                        add(&mut out, sig.0, v);
                    }
                }
            }
        }
        Params::Arithmetic { first, op, second, output } => {
            let run = |e| wide_op(*op, i.operand(first, e), i.operand(second, e));
            match i.domain(&[*first, *second]) {
                None if output.is_plain() => add(&mut out, output.0, run(None)),
                None => {}
                Some(d) => {
                    for s in d {
                        if *output == EACH {
                            add(&mut out, s, run(Some(s)));
                        } else if output.is_plain() {
                            add(&mut out, output.0, run(Some(s)));
                        }
                    }
                }
            }
        }
        Params::Decider { conditions, outputs, else_outputs } => {
            let decide = |e| {
                let mut groups: Vec<Vec<&Condition>> = Vec::new();
                for c in conditions {
                    if groups.is_empty() || c.join == Join::Or {
                        groups.push(Vec::new());
                    }
                    groups.last_mut().unwrap().push(&c.test);
                }
                for g in groups {
                    let r: Vec<_> = g.iter().map(|c| i.test(c, e)).collect();
                    if r.iter().all(|x| x.0) {
                        return (true, r.iter().find_map(|x| x.1));
                    }
                }
                (false, None)
            };
            let group = |o: &DeciderOutput, hit: Option<u32>, out: &mut Bag| {
                let from = i.on(o.nets);
                let value = |s: u32| if o.copy { from.get(&s).copied().unwrap_or(0) } else { o.constant };
                if o.signal == EVERYTHING {
                    from.keys().for_each(|&s| add(out, s, value(s)));
                } else if o.signal == ANYTHING {
                    if let Some(s) = hit.or(from.keys().next().copied()) {
                        add(out, s, value(s));
                    }
                }
            };
            let ops: Vec<Operand> = conditions.iter().flat_map(|c| [c.test.first, c.test.second]).collect();
            match i.domain(&ops) {
                None => {
                    let (ok, hit) = decide(None);
                    for o in if ok { outputs } else { else_outputs } {
                        if o.signal.is_plain() {
                            add(&mut out, o.signal.0, if o.copy { i.get(o.nets, o.signal.0) } else { o.constant });
                        }
                        group(o, hit, &mut out);
                    }
                }
                Some(d) => {
                    let results: Vec<_> = d.into_iter().map(|s| (s, decide(Some(s)))).collect();
                    for (want, list) in [(true, outputs), (false, else_outputs)] {
                        let these: Vec<_> = results.iter().filter(|r| r.1 .0 == want).collect();
                        let hit = these.iter().find_map(|r| r.1 .1);
                        for o in list {
                            for (s, _) in &these {
                                let v = if o.copy { i.get(o.nets, *s) } else { o.constant };
                                if o.signal == EACH {
                                    add(&mut out, *s, v);
                                } else if o.signal.is_plain() {
                                    add(&mut out, o.signal.0, v);
                                }
                            }
                            if !these.is_empty() {
                                group(o, hit, &mut out);
                            }
                        }
                    }
                }
            }
        }
        Params::Selector(s) => {
            let info = |s: u32| *t.get(SignalId(s)).unwrap();
            let level = |q: QualityId| [0, 1, 3][q.idx()];
            match *s {
                Selector::Select { max, index, cmp } => {
                    let index = i.operand(&index, None);
                    for (&s, &v) in &all {
                        let ahead = |(&s2, &v2): (&u32, &i32)| {
                            if v2 == v { s2 < s } else { (v2 > v) == max }
                        };
                        let rank = all.iter().filter(|e| ahead(*e)).count() as i32;
                        if cmp.test(rank, index) {
                            add(&mut out, s, v);
                        }
                    }
                }
                Selector::Count { output } => add(&mut out, output.0, all.len() as i32),
                Selector::Random { .. } => unreachable!("tested apart"),
                Selector::StackSize => all.keys().for_each(|&s| add(&mut out, s, info(s).stack_size)),
                Selector::RocketCapacity => all.keys().for_each(|&s| add(&mut out, s, info(s).rocket_capacity)),
                Selector::QualityFilter { cmp, quality } => {
                    for (&s, &v) in &all {
                        if cmp.test(level(info(s).quality), level(quality)) {
                            add(&mut out, s, v);
                        }
                    }
                }
                Selector::QualityTransfer { source, target } => {
                    let q = match source {
                        QualitySource::Static(q) => Some(q.0 as u32),
                        QualitySource::Signal(b) => (0..3).rev().find(|q| all.contains_key(&(b * 3 + q))),
                    };
                    for (&s, &v) in all.iter().filter(|e| target == EACH || target.0 == *e.0) {
                        if let Some(q) = q {
                            add(&mut out, s / 3 * 3 + q, v);
                        }
                    }
                }
                Selector::QualitySelect { highest } => {
                    for b in 0..SIGNALS / 3 {
                        let here = (0..3).map(|q| b * 3 + q).filter(|s| all.contains_key(s));
                        if let Some(s) = if highest { here.max() } else { here.min() } {
                            add(&mut out, s, all[&s]);
                        }
                    }
                }
                Selector::Time { game_tick, day_tick, day_length } => {
                    add(&mut out, game_tick.0, now as i32);
                    add(&mut out, day_tick.0, day.tick as i32);
                    if day_length.is_plain() {
                        add(&mut out, day_length.0, day.length as i32);
                    }
                }
            }
        }
    }
    clean(out)
}

struct MComb {
    input: u32,
    output: u32,
    params: Params,
    active: bool,
    visible: Bag,
}

#[derive(Clone, Copy)]
enum Watch {
    Test(Condition),
    Value(SignalId, Sel),
}

#[derive(Default)]
struct Model {
    conns: BTreeSet<u32>,
    wires: BTreeSet<(Wire, u32, u32)>,
    emitters: BTreeMap<u32, (u32, Sel, Bag)>,
    combs: BTreeMap<u32, MComb>,
    readers: BTreeMap<u32, (u32, Watch, i32)>,
    seen: BTreeMap<u32, Seen>,
}

impl Model {
    fn component(&self, w: Wire, start: u32) -> BTreeSet<u32> {
        let mut found = BTreeSet::from([start]);
        let mut todo = vec![start];
        while let Some(n) = todo.pop() {
            for &(c, a, b) in &self.wires {
                let other = if a == n { b } else { a };
                if c == w && (a == n || b == n) && found.insert(other) {
                    todo.push(other);
                }
            }
        }
        found
    }

    fn sources(&self) -> Vec<(u32, Sel, &Bag)> {
        let e = self.emitters.values().map(|e| (e.0, e.1, &e.2));
        e.chain(self.combs.values().map(|c| (c.output, Sel::BOTH, &c.visible))).collect()
    }

    /// Returns the condition flips and the watched value changes.
    fn tick(&mut self, t: &SignalTable, now: u64, days: &[Day]) -> (Vec<(ReaderId, bool)>, Vec<(ReaderId, i32)>) {
        for c in self.combs.values_mut() {
            if matches!(c.params, Params::Constant { .. }) {
                c.visible = if c.active { naive(&c.params, &Seen::default(), t, now, days[0]) } else { Bag::new() };
            }
        }
        let mut seen: BTreeMap<u32, Seen> = BTreeMap::new();
        for w in [Wire::Red, Wire::Green] {
            let mut left = self.conns.clone();
            while let Some(&start) = left.iter().next() {
                let net = self.component(w, start);
                let mut sum = Bag::new();
                if net.len() > 1 {
                    for (_, _, bag) in self.sources().iter().filter(|s| net.contains(&s.0) && s.1.has(w)) {
                        bag.iter().for_each(|(&s, &v)| add(&mut sum, s, v));
                    }
                }
                let sum = clean(sum);
                for n in net {
                    left.remove(&n);
                    let s = seen.entry(n).or_default();
                    *if w == Wire::Red { &mut s.red } else { &mut s.green } = sum.clone();
                }
            }
        }
        for c in self.combs.values_mut() {
            c.visible = if c.active { naive(&c.params, &seen[&c.input], t, now, days[0]) } else { Bag::new() };
        }
        let (mut flips, mut values) = (vec![], vec![]);
        for (&r, (conn, watch, last)) in self.readers.iter_mut() {
            let new = match watch {
                Watch::Test(c) => seen[conn].test(c, None).0 as i32,
                Watch::Value(s, sel) => seen[conn].get(*sel, s.0),
            };
            if new != *last {
                *last = new;
                match watch {
                    Watch::Test(_) => flips.push((ReaderId(r), new != 0)),
                    Watch::Value(..) => values.push((ReaderId(r), new)),
                }
            }
        }
        self.seen = seen;
        (flips, values)
    }
}

struct Gen(Rng);

impl Gen {
    fn n(&mut self, n: u32) -> u32 {
        self.0.below(n)
    }
    fn sig(&mut self) -> SignalId {
        SignalId(self.n(SIGNALS))
    }
    fn sel(&mut self) -> Sel {
        [Sel::BOTH, Sel::BOTH, Sel::RED, Sel::GREEN, Sel::NEITHER][self.n(5) as usize]
    }
    fn val(&mut self) -> i32 {
        match self.n(12) {
            0 => i32::MAX - self.n(3) as i32,
            1 => i32::MIN + self.n(3) as i32,
            2 => self.0.next_u32() as i32,
            _ => self.n(9) as i32 - 4,
        }
    }
    fn operand(&mut self, special: &[SignalId]) -> Operand {
        let signal = match self.n(6) {
            0 => NONE,
            1 | 2 if !special.is_empty() => special[self.n(special.len() as u32) as usize],
            _ => self.sig(),
        };
        Operand { signal, constant: self.val(), nets: self.sel() }
    }
    fn cond(&mut self) -> Condition {
        let cmp = [Cmp::Lt, Cmp::Gt, Cmp::Eq, Cmp::Ge, Cmp::Le, Cmp::Ne][self.n(6) as usize];
        let second = if self.n(2) == 0 { Operand::constant(self.val()) } else { self.operand(&[EACH]) };
        Condition { first: self.operand(&[EACH, ANYTHING, EVERYTHING]), cmp, second }
    }
    /// A condition for a reader: no `EACH`.
    fn entity_cond(&mut self) -> Condition {
        let mut c = self.cond();
        for o in [&mut c.first, &mut c.second] {
            if o.signal == EACH {
                o.signal = self.sig();
            }
        }
        c
    }
    fn outputs(&mut self) -> Vec<DeciderOutput> {
        (0..self.n(3))
            .map(|_| DeciderOutput {
                signal: self.operand(&[EACH, ANYTHING, EVERYTHING]).signal,
                copy: self.n(2) == 0,
                constant: self.val(),
                nets: self.sel(),
            })
            .collect()
    }
    fn values(&mut self) -> Vec<Entry> {
        (0..self.n(5)).map(|_| (self.sig(), self.val())).collect()
    }
    fn constant(&mut self) -> Params {
        let sections = (0..self.n(3)).map(|_| Section { active: self.n(4) > 0, values: self.values() }).collect();
        Params::Constant { enabled: self.n(4) > 0, sections }
    }
    fn params(&mut self) -> Params {
        let ops = [Op::Mul, Op::Div, Op::Add, Op::Sub, Op::Mod, Op::Pow, Op::Shl, Op::Shr, Op::And, Op::Or, Op::Xor];
        match self.n(5) {
            0 | 1 => Params::Arithmetic {
                first: self.operand(&[EACH]),
                op: ops[self.n(11) as usize],
                second: self.operand(&[EACH]),
                output: self.operand(&[EACH]).signal,
            },
            2 | 3 => Params::Decider {
                conditions: (0..self.n(5))
                    .map(|_| DeciderCondition { join: [Join::Or, Join::And][self.n(2) as usize], test: self.cond() })
                    .collect(),
                outputs: self.outputs(),
                else_outputs: self.outputs(),
            },
            _ => Params::Selector(match self.n(8) {
                0 => {
                    let cmp = self.cond().cmp;
                    Selector::Select { max: self.n(2) == 0, index: self.operand(&[]), cmp }
                }
                1 => Selector::Count { output: self.sig() },
                2 => Selector::StackSize,
                3 => Selector::RocketCapacity,
                4 => Selector::QualityFilter { cmp: self.cond().cmp, quality: QualityId(self.n(3) as u8) },
                5 => Selector::QualityTransfer {
                    source: match self.n(2) {
                        0 => QualitySource::Static(QualityId(self.n(3) as u8)),
                        _ => QualitySource::Signal(self.n(4)),
                    },
                    target: if self.n(2) == 0 { EACH } else { self.sig() },
                },
                6 => Selector::QualitySelect { highest: self.n(2) == 0 },
                _ => Selector::Time { game_tick: self.sig(), day_tick: self.sig(), day_length: NONE },
            }),
        }
    }
    fn of<T: Copy>(&mut self, v: impl ExactSizeIterator<Item = T>) -> Option<T> {
        let (mut v, n) = { let n = v.len() as u32; (v, n) };
        if n == 0 { None } else { v.nth(self.n(n) as usize) }
    }
}

fn hash(c: &Circuits) -> u64 {
    let mut h = Hasher64::default();
    c.state_hash(&mut h);
    h.finish()
}

fn reload(c: &Circuits) -> Circuits {
    let mut w = Writer::default();
    c.save(&mut w);
    let mut r = Reader::new(&w.buf);
    let back = Circuits::load(&mut r).expect("loads");
    assert!(r.is_done());
    assert_eq!(hash(&back), hash(c));
    back
}

fn act(g: &mut Gen, c: &mut Circuits, m: &mut Model, structural: bool) {
    let kind = if structural { g.n(16) } else { 12 + g.n(4) };
    match kind {
        0 if m.conns.len() < 40 => {
            m.conns.insert(c.add_connector().0);
        }
        1 | 2 if m.combs.len() < 16 => {
            let p = if g.n(5) == 0 { g.constant() } else { g.params() };
            let id = c.add_combinator(p.clone(), SurfaceId(0));
            let (input, output) = (c.input(id).0, c.output_connector(id).0);
            m.conns.extend([input, output]);
            m.combs.insert(id.0, MComb { input, output, params: p, active: true, visible: Bag::new() });
        }
        3..=5 => {
            let (Some(a), Some(b)) = (g.of(m.conns.iter().copied()), g.of(m.conns.iter().copied())) else { return };
            let w = [Wire::Red, Wire::Green][g.n(2) as usize];
            let fresh = c.connect(ConnectorId(a), ConnectorId(b), w);
            assert_eq!(fresh, a != b && m.wires.insert((w, a.min(b), a.max(b))));
        }
        6 | 7 => {
            if let Some((w, a, b)) = g.of(m.wires.iter().copied()) {
                m.wires.remove(&(w, a, b));
                assert!(c.disconnect(ConnectorId(b), ConnectorId(a), w));
                assert!(!c.disconnect(ConnectorId(a), ConnectorId(b), w));
            }
        }
        8 => {
            if let Some(at) = g.of(m.conns.iter().copied()) {
                let sel = g.sel();
                let e = c.add_emitter(ConnectorId(at), sel);
                m.emitters.insert(e.0, (at, sel, Bag::new()));
            }
        }
        9 | 10 if m.readers.len() < 25 => {
            if let Some(at) = g.of(m.conns.iter().copied()) {
                let (r, w) = if g.n(3) > 0 {
                    let k = g.entity_cond();
                    (c.add_condition(ConnectorId(at), k), Watch::Test(k))
                } else {
                    let (s, sel) = (g.sig(), g.sel());
                    (c.watch_signal(ConnectorId(at), sel, s), Watch::Value(s, sel))
                };
                m.readers.insert(r.0, (at, w, 0));
            }
        }
        11 => match g.n(6) {
            0 => {
                if let Some(e) = g.of(m.emitters.keys().copied()) {
                    c.remove_emitter(EmitterId(e));
                    m.emitters.remove(&e);
                }
            }
            1 => {
                if let Some(r) = g.of(m.readers.keys().copied()) {
                    c.remove_reader(ReaderId(r));
                    m.readers.remove(&r);
                }
            }
            2 => {
                let gone = if g.n(2) == 0 {
                    let Some(k) = g.of(m.combs.keys().copied()) else { return };
                    c.remove_combinator(CombinatorId(k));
                    let k = m.combs.remove(&k).unwrap();
                    vec![k.input, k.output]
                } else {
                    let Some(k) = g.of(m.conns.iter().copied()) else { return };
                    if m.combs.values().any(|c| c.input == k || c.output == k) {
                        return;
                    }
                    c.remove_connector(ConnectorId(k));
                    vec![k]
                };
                for k in gone {
                    m.conns.remove(&k);
                    m.wires.retain(|w| w.1 != k && w.2 != k);
                    m.emitters.retain(|_, e| e.0 != k);
                    m.readers.retain(|_, r| r.0 != k);
                }
            }
            3 => {
                if let Some(k) = g.of(m.combs.keys().copied()) {
                    let k2 = m.combs.get_mut(&k).unwrap();
                    k2.active = !k2.active;
                    c.set_active(CombinatorId(k), k2.active);
                }
            }
            4 => {
                let r = g.of(m.readers.keys().copied());
                if let Some((r, (_, Watch::Test(old), _))) = r.and_then(|r| Some((r, m.readers.get_mut(&r)?))) {
                    *old = g.entity_cond();
                    c.set_condition(ReaderId(r), *old);
                }
            }
            _ => {
                if let Some(k) = g.of(m.combs.keys().copied()) {
                    let k2 = m.combs.get_mut(&k).unwrap();
                    let constant = matches!(k2.params, Params::Constant { .. });
                    k2.params = if constant { g.constant() } else { g.params() };
                    assert!(c.set_params(CombinatorId(k), k2.params.clone()));
                }
            }
        },
        12 | 13 => {
            if let Some(e) = g.of(m.emitters.keys().copied()) {
                let v = g.values();
                c.set_output(EmitterId(e), &v);
                let bag = &mut m.emitters.get_mut(&e).unwrap().2;
                bag.clear();
                v.iter().for_each(|x| add(bag, x.0 .0, x.1));
            }
        }
        14 | 15 => {
            if let Some(e) = g.of(m.emitters.keys().copied()) {
                let (s, d) = (g.sig(), g.val());
                c.add_output(EmitterId(e), s, d);
                add(&mut m.emitters.get_mut(&e).unwrap().2, s.0, d);
            }
        }
        _ => {}
    }
}

fn check(c: &Circuits, m: &Model, at: &str) {
    for &k in &m.conns {
        for (w, want) in [(Wire::Red, &m.seen[&k].red), (Wire::Green, &m.seen[&k].green)] {
            let got: Bag = match c.network(ConnectorId(k), w) {
                Some(n) => c.network_values(n).iter().map(|e| (e.0 .0, e.1)).collect(),
                None => Bag::new(),
            };
            assert_eq!(&got, want, "{at}: connector {k} {w:?}");
        }
    }
    for (&k, x) in &m.combs {
        let got: Bag = c.output(c.emitter(CombinatorId(k))).iter().map(|e| (e.0 .0, e.1)).collect();
        assert_eq!(got, x.visible, "{at}: output of {k}: {:?}", x.params);
    }
    for (&r, x) in &m.readers {
        let got = if matches!(x.1, Watch::Test(_)) { c.is_true(ReaderId(r)) as i32 } else { c.watched(ReaderId(r)) };
        assert_eq!(got, x.2, "{at}: reader {r}");
    }
}

fn run(seed: u64, ticks: u64) {
    let mut g = Gen(Rng::new(seed));
    let t = table();
    let mut c = Circuits::new(seed, t.clone());
    let mut m = Model::default();
    for _ in 0..80 {
        act(&mut g, &mut c, &mut m, true);
    }
    for now in 0..ticks {
        // Mostly value changes; now and then rewiring, and quiet stretches.
        if now % 100 < 80 && g.n(3) == 0 {
            for _ in 0..1 + g.n(3) {
                act(&mut g, &mut c, &mut m, false);
            }
        }
        if g.n(20) == 0 {
            for _ in 0..1 + g.n(4) {
                act(&mut g, &mut c, &mut m, true);
            }
        }
        if g.n(150) == 0 {
            c = reload(&c);
        }
        let days = [Day { tick: (now / 7) as u32, length: 100 }];
        let (flips, values) = m.tick(&t, now, &days);
        let got = c.tick(now, &days);
        assert_eq!(got.flips, flips, "seed {seed} tick {now}");
        assert_eq!(got.values, values, "seed {seed} tick {now}");
        check(&c, &m, &format!("seed {seed} tick {now}"));
    }
}

#[test]
fn matches_reference_model() {
    for seed in 0..60 {
        run(seed, 2000);
    }
}
