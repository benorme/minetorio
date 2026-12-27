//! Known circuits, edge cases, cost, replay and snapshots.

use tp_base::{Hasher64, QualityId, Reader, Rng, Snapshot, StateHash, SurfaceId, Writer};
use tp_circuit::*;

const COPPERLEAF: SignalId = SignalId(0);
const BRINE: SignalId = SignalId(1);
const LOUD: SignalId = SignalId(2);
const SET: SignalId = SignalId(3);
const RESET: SignalId = SignalId(4);
const EACH: SignalId = SignalId::EACH;
const ANYTHING: SignalId = SignalId::ANYTHING;
const EVERYTHING: SignalId = SignalId::EVERYTHING;
const TOP: SurfaceId = SurfaceId(0);

fn sig(s: SignalId) -> Operand {
    Operand::signal(s)
}
fn num(v: i32) -> Operand {
    Operand::constant(v)
}
fn math(first: Operand, op: Op, second: Operand, output: SignalId) -> Params {
    Params::Arithmetic { first, op, second, output }
}
fn cond(join: Join, first: SignalId, cmp: Cmp, second: Operand) -> DeciderCondition {
    DeciderCondition { join, test: Condition::new(first, cmp, second) }
}
fn copy(signal: SignalId) -> DeciderOutput {
    DeciderOutput { signal, ..Default::default() }
}
fn one(signal: SignalId) -> DeciderOutput {
    DeciderOutput { signal, copy: false, ..Default::default() }
}
fn decider(conditions: Vec<DeciderCondition>, outputs: Vec<DeciderOutput>) -> Params {
    Params::Decider { conditions, outputs, else_outputs: vec![] }
}
fn constant(values: &[Entry]) -> Params {
    Params::Constant { enabled: true, sections: vec![Section { active: true, values: values.to_vec() }] }
}

/// A circuit world with a clock.
struct Rig {
    c: Circuits,
    now: u64,
}

impl Rig {
    fn new() -> Self {
        Rig { c: Circuits::new(1, SignalTable::default()), now: 0 }
    }
    fn tick(&mut self) -> Changes<'_> {
        self.now += 1;
        self.c.tick(self.now, &[])
    }
    fn add(&mut self, p: Params) -> CombinatorId {
        self.c.add_combinator(p, TOP)
    }
    /// Wires `from`'s output to `to`'s input.
    fn feed(&mut self, from: CombinatorId, to: CombinatorId, w: Wire) {
        assert!(self.c.connect(self.c.output_connector(from), self.c.input(to), w));
    }
    /// An emitter on a connector of its own, wired to `to`'s input.
    fn source(&mut self, to: CombinatorId, w: Wire) -> EmitterId {
        let at = self.c.add_connector();
        self.c.connect(at, self.c.input(to), w);
        self.c.add_emitter(at, Sel::BOTH)
    }
    fn out(&self, c: CombinatorId) -> Vec<Entry> {
        self.c.output(self.c.emitter(c)).to_vec()
    }
}

/// The output of one combinator for fixed red and green inputs.
fn result(p: Params, red: &[Entry], green: &[Entry]) -> Vec<Entry> {
    let mut r = Rig::new();
    let c = r.add(p);
    let (a, b) = (r.source(c, Wire::Red), r.source(c, Wire::Green));
    r.c.set_output(a, red);
    r.c.set_output(b, green);
    r.tick();
    r.out(c)
}

#[test]
fn counter_adds_one_per_tick() {
    let mut r = Rig::new();
    let c = r.add(math(sig(LOUD), Op::Add, num(1), LOUD));
    r.feed(c, c, Wire::Red);
    let at = r.c.input(c);
    for t in 0..10 {
        r.tick();
        assert_eq!(r.c.value(at, Sel::BOTH, LOUD), t);
    }
}

#[test]
fn clock_wraps_at_its_period() {
    let mut r = Rig::new();
    let step = r.add(constant(&[(LOUD, 1)]));
    let c = r.add(decider(vec![cond(Join::Or, LOUD, Cmp::Lt, num(5))], vec![copy(LOUD)]));
    r.feed(c, c, Wire::Red);
    r.feed(step, c, Wire::Red);
    let at = r.c.input(c);
    let seen: Vec<i32> = (0..12)
        .map(|_| {
            r.tick();
            r.c.value(at, Sel::BOTH, LOUD)
        })
        .collect();
    assert_eq!(seen, [1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 1, 2]);
}

#[test]
fn latch_holds_until_reset() {
    let mut r = Rig::new();
    let hold = vec![
        cond(Join::Or, SET, Cmp::Gt, num(0)),
        cond(Join::Or, LOUD, Cmp::Gt, num(0)),
        cond(Join::And, RESET, Cmp::Eq, num(0)),
    ];
    let c = r.add(decider(hold, vec![one(LOUD)]));
    r.feed(c, c, Wire::Green);
    let s = r.source(c, Wire::Red);
    let on = |r: &mut Rig, v: &[Entry]| {
        r.c.set_output(s, v);
        r.tick();
        r.tick();
        r.out(c) == [(LOUD, 1)]
    };
    assert!(!on(&mut r, &[]));
    assert!(on(&mut r, &[(SET, 1)]));
    assert!(on(&mut r, &[]));
    assert!(!on(&mut r, &[(RESET, 1)]));
    assert!(!on(&mut r, &[]));
}

#[test]
fn edge_detector_pulses_for_one_tick() {
    // The signal minus itself one tick ago.
    let mut r = Rig::new();
    let delay = r.add(math(sig(BRINE), Op::Mul, num(-1), BRINE));
    let s = r.source(delay, Wire::Red);
    let probe = r.c.add_connector();
    r.c.connect(probe, r.c.input(delay), Wire::Red);
    r.c.connect(probe, r.c.output_connector(delay), Wire::Green);
    let edge = r.c.add_condition(probe, Condition::new(BRINE, Cmp::Ne, num(0)));
    assert!(r.tick().flips.is_empty());
    r.c.set_output(s, &[(BRINE, 7)]);
    assert_eq!(r.tick().flips, [(edge, true)]);
    assert_eq!(r.tick().flips, [(edge, false)]);
    assert!(r.tick().flips.is_empty());
}

#[test]
fn each_combinator_in_a_chain_adds_one_tick() {
    let mut r = Rig::new();
    let chain: Vec<_> = (0..6).map(|_| r.add(math(sig(EACH), Op::Mul, num(2), EACH))).collect();
    chain.windows(2).for_each(|w| r.feed(w[0], w[1], Wire::Green));
    let s = r.source(chain[0], Wire::Red);
    let end = r.c.add_connector();
    r.c.connect(end, r.c.output_connector(chain[5]), Wire::Red);
    r.tick();
    r.c.set_output(s, &[(BRINE, 3)]);
    r.tick(); // The input is visible now.
    for _ in 0..5 {
        r.tick();
        assert_eq!(r.c.value(end, Sel::BOTH, BRINE), 0);
    }
    r.tick();
    assert_eq!(r.c.value(end, Sel::BOTH, BRINE), 3 << 6);
}

#[test]
fn operators() {
    let t = |op: Op, a, b, want| assert_eq!(op.apply(a, b), want, "{a} {op:?} {b}");
    t(Op::Mul, i32::MAX, 2, -2);
    t(Op::Div, -7, 2, -3);
    t(Op::Div, 7, 0, 0);
    t(Op::Div, i32::MIN, -1, i32::MIN);
    t(Op::Mod, -7, 3, -1);
    t(Op::Mod, 7, 0, 0);
    t(Op::Mod, i32::MIN, -1, 0);
    t(Op::Pow, 3, 4, 81);
    t(Op::Pow, 0, 0, 1);
    t(Op::Pow, 2, -1, 0);
    t(Op::Pow, -1, -3, -1);
    t(Op::Shl, 1, 33, 2);
    t(Op::Shr, -8, 1, -4);
    t(Op::Xor, 6, 3, 5);
}

#[test]
fn everything_is_true_and_anything_false_on_no_input() {
    let test = |s| result(decider(vec![cond(Join::Or, s, Cmp::Gt, num(5))], vec![one(LOUD)]), &[], &[]);
    assert_eq!(test(EVERYTHING), [(LOUD, 1)]);
    assert_eq!(test(ANYTHING), []);
    assert_eq!(test(EACH), []);
    assert_eq!(test(SignalId::NONE), []);
    // An absent signal reads as zero.
    let zero = decider(vec![cond(Join::Or, BRINE, Cmp::Eq, num(0))], vec![one(LOUD)]);
    assert_eq!(result(zero, &[], &[]), [(LOUD, 1)]);
}

#[test]
fn opposite_values_on_two_wires_cancel() {
    let p = decider(vec![cond(Join::Or, EVERYTHING, Cmp::Gt, num(5))], vec![one(LOUD)]);
    assert_eq!(result(p, &[(BRINE, 4)], &[(BRINE, -4)]), [(LOUD, 1)]);
}

#[test]
fn special_outputs() {
    let input = [(COPPERLEAF, 3), (BRINE, 8), (LOUD, 9)];
    let when = |s| vec![cond(Join::Or, s, Cmp::Gt, num(5))];
    let run = |p| result(p, &input, &[]);
    assert_eq!(run(decider(when(EACH), vec![copy(EACH)])), [(BRINE, 8), (LOUD, 9)]);
    assert_eq!(run(decider(when(EACH), vec![one(SET)])), [(SET, 2)]);
    assert_eq!(run(decider(when(EACH), vec![copy(SET)])), [(SET, 17)]);
    assert_eq!(run(decider(when(ANYTHING), vec![copy(ANYTHING)])), [(BRINE, 8)]);
    assert_eq!(run(decider(when(ANYTHING), vec![copy(EVERYTHING)])), input);
    assert_eq!(run(decider(when(EVERYTHING), vec![copy(EVERYTHING)])), []);
    assert_eq!(run(math(sig(EACH), Op::Add, num(1), SET)), [(SET, 23)]);
}

#[test]
fn else_outputs_take_what_fails() {
    let p = |s| Params::Decider {
        conditions: vec![cond(Join::Or, s, Cmp::Gt, num(5))],
        outputs: vec![],
        else_outputs: vec![copy(if s == EACH { EACH } else { EVERYTHING })],
    };
    let input = [(COPPERLEAF, 3), (BRINE, 8)];
    assert_eq!(result(p(EACH), &input, &[]), [(COPPERLEAF, 3)]);
    assert_eq!(result(p(COPPERLEAF), &input, &[]), input);
    assert_eq!(result(p(BRINE), &input, &[]), []);
}

#[test]
fn operands_and_outputs_choose_their_wires() {
    let p = math(sig(EACH).on(Sel::RED), Op::Mul, sig(EACH).on(Sel::GREEN), EACH);
    assert_eq!(result(p, &[(COPPERLEAF, 3), (BRINE, 2)], &[(BRINE, 5)]), [(BRINE, 10)]);
    let out = DeciderOutput { nets: Sel::GREEN, ..copy(BRINE) };
    let p = decider(vec![cond(Join::Or, BRINE, Cmp::Eq, num(7))], vec![out]);
    assert_eq!(result(p, &[(BRINE, 2)], &[(BRINE, 5)]), [(BRINE, 5)]);
}

#[test]
fn and_binds_tighter_than_or() {
    let p = |a, b, c| {
        let conds = vec![
            cond(Join::And, COPPERLEAF, Cmp::Eq, num(1)),
            cond(Join::Or, BRINE, Cmp::Eq, num(1)),
            cond(Join::And, LOUD, Cmp::Eq, num(1)),
        ];
        !result(decider(conds, vec![one(SET)]), &[(COPPERLEAF, a), (BRINE, b), (LOUD, c)], &[]).is_empty()
    };
    assert!(p(1, 0, 0) && p(0, 1, 1) && p(1, 1, 0));
    assert!(!p(0, 1, 0) && !p(0, 0, 1));
}

#[test]
fn select_by_rank() {
    let input = [(COPPERLEAF, 3), (BRINE, 8), (LOUD, 8), (SET, -1)];
    let run = |max, index, cmp| result(Params::Selector(Selector::Select { max, index, cmp }), &input, &[]);
    assert_eq!(run(true, num(0), Cmp::Eq), [(BRINE, 8)]);
    assert_eq!(run(true, num(1), Cmp::Eq), [(LOUD, 8)]);
    assert_eq!(run(false, num(0), Cmp::Eq), [(SET, -1)]);
    assert_eq!(run(true, num(3), Cmp::Lt), [(COPPERLEAF, 3), (BRINE, 8), (LOUD, 8)]);
    assert_eq!(run(true, num(9), Cmp::Eq), []);
    assert_eq!(run(true, sig(COPPERLEAF), Cmp::Eq), [(SET, -1)]);
}

#[test]
fn random_draws_on_its_interval_and_then_holds() {
    let mut r = Rig::new();
    let c = r.add(Params::Selector(Selector::Random { interval: 10 }));
    let s = r.source(c, Wire::Red);
    r.c.set_output(s, &[(COPPERLEAF, 1), (BRINE, 2), (LOUD, 3)]);
    let mut counts = [0; 3];
    for _ in 0..300 {
        r.tick();
        let first = r.out(c);
        assert_eq!(first.len(), 1);
        assert_eq!(first[0].1, first[0].0 .0 as i32 + 1);
        counts[first[0].0.idx()] += 1;
        for _ in 0..9 {
            r.tick();
            assert_eq!(r.out(c), first);
        }
    }
    assert!(counts.iter().all(|&n| n > 60), "{counts:?}");
}

#[test]
fn time_selector_follows_its_surface() {
    let mut c = Circuits::new(1, SignalTable::default());
    let time = Selector::Time { game_tick: COPPERLEAF, day_tick: BRINE, day_length: LOUD };
    let id = c.add_combinator(Params::Selector(time), SurfaceId(1));
    c.tick(500, &[Day::default(), Day { tick: 20, length: 90 }]);
    assert_eq!(c.output(c.emitter(id)), [(COPPERLEAF, 500), (BRINE, 20), (LOUD, 90)]);
}

#[test]
fn a_disabled_or_unpowered_combinator_is_silent() {
    let mut r = Rig::new();
    let k = r.add(constant(&[(BRINE, 4)]));
    let c = r.add(math(sig(BRINE), Op::Add, num(1), LOUD));
    r.feed(k, c, Wire::Red);
    r.tick();
    assert_eq!(r.out(c), [(LOUD, 5)]);
    r.c.set_params(k, Params::Constant { enabled: false, sections: vec![] });
    r.tick();
    assert_eq!(r.out(c), [(LOUD, 1)]);
    r.c.set_active(c, false);
    r.tick();
    assert_eq!(r.out(c), []);
    assert!(!r.c.set_params(k, math(num(1), Op::Add, num(1), LOUD)));
}

#[test]
fn split_keeps_the_larger_side_and_unwired_reads_nothing() {
    let mut c = Circuits::new(1, SignalTable::default());
    let k: Vec<_> = (0..7).map(|_| c.add_connector()).collect();
    k.windows(2).for_each(|w| assert!(c.connect(w[0], w[1], Wire::Red)));
    let e = c.add_emitter(k[0], Sel::BOTH);
    c.set_output(e, &[(BRINE, 5)]);
    c.tick(1, &[]);
    assert_eq!(c.value(k[6], Sel::BOTH, BRINE), 5);
    let old = c.network(k[6], Wire::Red);
    assert!(c.disconnect(k[1], k[2], Wire::Red));
    assert_eq!(c.network(k[6], Wire::Red), old);
    assert_ne!(c.network(k[0], Wire::Red), old);
    c.tick(2, &[]);
    assert_eq!(c.value(k[6], Sel::BOTH, BRINE), 0);
    assert_eq!(c.value(k[1], Sel::BOTH, BRINE), 5);
    assert!(c.disconnect(k[0], k[1], Wire::Red));
    c.tick(3, &[]);
    assert_eq!(c.network(k[0], Wire::Red), None);
    assert_eq!(c.value(k[0], Sel::BOTH, BRINE), 0);
}

/// Pairs feeding each other, all settled.
fn quiet(n: usize) -> Rig {
    let mut r = Rig::new();
    let mut last = r.add(constant(&[(BRINE, 3), (LOUD, 1)]));
    for i in 0..n {
        let c = r.add(match i % 2 {
            0 => math(sig(EACH), Op::Add, num(1), EACH),
            _ => decider(vec![cond(Join::Or, BRINE, Cmp::Gt, num(0))], vec![copy(EVERYTHING)]),
        });
        r.feed(last, c, Wire::Red);
        last = if i % 10 == 9 { r.add(constant(&[(BRINE, i as i32)])) } else { c };
    }
    for _ in 0..12 {
        r.tick();
    }
    r
}

#[test]
fn quiet_combinators_cost_nothing_and_a_clock_costs_itself() {
    let mut r = quiet(100_000);
    for _ in 0..100 {
        r.tick();
        assert_eq!(r.c.work(), Work::default());
    }
    let clock = r.add(math(sig(LOUD), Op::Add, num(1), LOUD));
    r.feed(clock, clock, Wire::Red);
    r.tick();
    for _ in 0..100 {
        r.tick();
        assert_eq!(r.c.work(), Work { networks: 1, combinators: 1, readers: 0 });
    }
}

#[test]
fn only_dependents_of_a_changed_signal_wake() {
    let mut r = Rig::new();
    let hub = r.c.add_connector();
    let e = r.c.add_emitter(hub, Sel::BOTH);
    for i in 0..1000 {
        let c = r.add(math(sig(SignalId(i)), Op::Add, num(1), SignalId(i)));
        r.c.connect(hub, r.c.input(c), Wire::Red);
        r.c.add_condition(hub, Condition::new(SignalId(i), Cmp::Gt, num(5)));
    }
    r.tick();
    r.c.add_output(e, SignalId(77), 9);
    assert_eq!(r.tick().flips.len(), 1);
    assert_eq!(r.c.work(), Work { networks: 1, combinators: 1, readers: 1 });
    // Changes that cancel within a tick are no change.
    r.c.add_output(e, SignalId(5), 9);
    r.c.add_output(e, SignalId(5), -9);
    r.tick();
    assert_eq!(r.c.work(), Work { networks: 1, combinators: 0, readers: 0 });
}

fn hash(c: &Circuits) -> u64 {
    let mut h = Hasher64::default();
    c.state_hash(&mut h);
    h.finish()
}

fn save(c: &Circuits) -> Vec<u8> {
    let mut w = Writer::default();
    c.save(&mut w);
    w.buf
}

/// A busy circuit with clocks, random selectors, latches and readers.
fn busy() -> (Rig, Vec<EmitterId>) {
    let info = |i: u32| SignalInfo { base: i / 2, quality: QualityId((i % 2) as u8), stack_size: 50, rocket_capacity: 5 };
    let mut r = Rig { c: Circuits::new(9, SignalTable::new((0..8).map(info).collect(), vec![0, 1])), now: 0 };
    let mut sources = vec![];
    for i in 0..40u32 {
        let c = r.add(decider(vec![cond(Join::Or, LOUD, Cmp::Lt, num(20 + i as i32))], vec![copy(LOUD)]));
        let k = r.add(constant(&[(LOUD, 1)]));
        r.feed(c, c, Wire::Red);
        r.feed(k, c, Wire::Red);
        let pick = r.add(Params::Selector(Selector::Random { interval: i % 7 }));
        sources.push(r.source(pick, Wire::Green));
        r.feed(c, pick, Wire::Red);
        let at = r.c.input(pick);
        r.c.add_condition(at, Condition::new(ANYTHING, Cmp::Gt, num(30)));
        r.c.watch_all(at, Sel::BOTH);
    }
    (r, sources)
}

fn drive(r: &mut Rig, s: &[EmitterId], g: &mut Rng) -> (Vec<(ReaderId, bool)>, Vec<(ReaderId, i32)>) {
    let e = s[g.below(s.len() as u32) as usize];
    r.c.add_output(e, SignalId(g.below(8)), g.below(90) as i32 - 40);
    let ch = r.tick();
    (ch.flips.to_vec(), ch.values.to_vec())
}

#[test]
fn replay_gives_the_same_state() {
    let ((mut a, s), (mut b, _)) = (busy(), busy());
    let (mut ga, mut gb) = (Rng::new(5), Rng::new(5));
    for _ in 0..2000 {
        assert_eq!(drive(&mut a, &s, &mut ga), drive(&mut b, &s, &mut gb));
        assert_eq!(hash(&a.c), hash(&b.c));
    }
}

#[test]
fn a_loaded_snapshot_continues_identically() {
    let (mut a, s) = busy();
    let mut g = Rng::new(6);
    for round in 0..20 {
        for _ in 0..round * 7 {
            drive(&mut a, &s, &mut g);
        }
        // Between a change and the tick that applies it, too.
        a.c.add_output(s[0], LOUD, 3);
        let buf = save(&a.c);
        let mut b = Rig { c: Circuits::load(&mut Reader::new(&buf)).unwrap(), now: a.now };
        assert_eq!(save(&b.c), buf);
        let mut gb = g.clone();
        for _ in 0..100 {
            assert_eq!(drive(&mut a, &s, &mut g), drive(&mut b, &s, &mut gb));
            assert_eq!(a.c.work(), b.c.work());
            assert_eq!(hash(&a.c), hash(&b.c));
        }
    }
}

#[test]
fn damaged_snapshots_never_panic() {
    let (mut a, s) = busy();
    let mut g = Rng::new(7);
    (0..50).for_each(|_| drop(drive(&mut a, &s, &mut g)));
    let buf = save(&a.c);
    for n in (0..buf.len()).step_by(97) {
        assert!(Circuits::load(&mut Reader::new(&buf[..n])).is_err());
    }
    for _ in 0..3000 {
        let mut bad = buf.clone();
        bad[g.below(buf.len() as u32) as usize] ^= 1 << g.below(8);
        if let Ok(mut c) = Circuits::load(&mut Reader::new(&bad)) {
            for t in 1000..1005 {
                c.tick(t, &[]);
            }
        }
    }
}

#[test]
fn parameters_have_an_encoding_of_their_own() {
    use tp_base::{Reader, Snapshot, Writer};
    let test = Condition::new(SignalId::ANYTHING, Cmp::Ge, Operand::constant(-7)).within(Sel::RED);
    assert_eq!((test.first.nets, test.second.nets), (Sel::RED, Sel::RED));
    let p = Params::Decider {
        conditions: vec![DeciderCondition { join: Join::And, test }],
        outputs: vec![DeciderOutput { signal: SignalId(3), copy: false, constant: 2, nets: Sel::GREEN }],
        else_outputs: vec![],
    };
    let mut w = Writer::default();
    p.save(&mut w);
    assert_eq!(Params::load(&mut Reader::new(&w.buf)), Ok(p));
    assert!(Params::load(&mut Reader::new(&w.buf[..w.buf.len() - 1])).is_err());
}
