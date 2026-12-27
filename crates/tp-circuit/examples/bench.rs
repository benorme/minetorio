//! `cargo run --release -p tp-circuit --example bench`
//!
//! 50,000 combinators in small circuits of five: a gated counter, a latch and
//! a scaler, a comparison and a filter, each with an entity condition.

use std::hint::black_box;
use std::time::Instant;
use tp_base::SurfaceId;
use tp_circuit::*;

const CELLS: usize = 10_000;
const CLOCK: SignalId = SignalId(0);
const LEVEL: SignalId = SignalId(1);
const RUN: SignalId = SignalId(2);
const STOCK: u32 = 10;

fn arith(first: Operand, op: Op, second: Operand, output: SignalId) -> Params {
    Params::Arithmetic { first, op, second, output }
}

fn decide(conds: &[(Join, SignalId, Cmp, i32)], signal: SignalId, copy: bool) -> Params {
    let test = |&(join, s, cmp, v)| DeciderCondition { join, test: Condition::new(s, cmp, Operand::constant(v)) };
    Params::Decider {
        conditions: conds.iter().map(test).collect(),
        outputs: vec![DeciderOutput { signal, copy, ..Default::default() }],
        else_outputs: vec![],
    }
}

fn build() -> (Circuits, Vec<EmitterId>, Vec<EmitterId>) {
    let mut c = Circuits::new(1, SignalTable::default());
    let (mut gates, mut stocks) = (vec![], vec![]);
    for _ in 0..CELLS {
        let mut add = |p| c.add_combinator(p, SurfaceId(0));
        // Counts while the gate feeds it 1 per tick, and wraps.
        let counter = add(decide(&[(Join::Or, CLOCK, Cmp::Lt, 600)], CLOCK, true));
        let scale = add(arith(Operand::signal(SignalId::EACH), Op::Mul, Operand::constant(2), SignalId::EACH));
        let latch = add(decide(
            &[(Join::Or, LEVEL, Cmp::Lt, 100), (Join::Or, RUN, Cmp::Gt, 0), (Join::And, LEVEL, Cmp::Lt, 900)],
            RUN,
            false,
        ));
        let over = add(decide(&[(Join::Or, SignalId::ANYTHING, Cmp::Gt, 500)], SignalId::ANYTHING, true));
        let filter = add(decide(&[(Join::Or, SignalId::EACH, Cmp::Gt, 40)], SignalId::EACH, true));
        let (ci, co) = (c.input(counter), c.output_connector(counter));
        c.connect(ci, co, Wire::Red);
        c.connect(ci, c.input(over), Wire::Red);
        c.connect(co, c.input(scale), Wire::Red);
        c.connect(c.output_connector(latch), c.input(latch), Wire::Green);
        c.connect(c.output_connector(scale), c.input(latch), Wire::Red);
        let chest = c.add_connector();
        c.connect(chest, c.input(filter), Wire::Red);
        let gate = c.add_connector();
        c.connect(gate, ci, Wire::Red);
        gates.push(c.add_emitter(gate, Sel::BOTH));
        let stock = c.add_emitter(chest, Sel::BOTH);
        c.set_output(stock, &(0..12).map(|i| (SignalId(STOCK + i), i as i32 * 10)).collect::<Vec<_>>());
        stocks.push(stock);
        let pump = c.add_connector();
        c.connect(pump, c.output_connector(filter), Wire::Red);
        c.add_condition(pump, Condition::new(SignalId(STOCK + 5), Cmp::Gt, Operand::constant(45)));
        c.add_condition(c.output_connector(latch), Condition::new(RUN, Cmp::Gt, Operand::constant(0)));
    }
    (c, gates, stocks)
}

fn main() {
    let t = Instant::now();
    let (mut c, gates, stocks) = build();
    let mut now = 0;
    for _ in 0..10 {
        now += 1;
        c.tick(now, &[]);
    }
    println!("build and settle {} combinators: {:.1} ms", CELLS * 5, t.elapsed().as_secs_f64() * 1e3);

    let mut run = |name: &str, ticks: u64, c: &mut Circuits, change: &mut dyn FnMut(&mut Circuits, u64)| {
        let (mut work, t) = ([0u64; 3], Instant::now());
        for _ in 0..ticks {
            now += 1;
            change(c, now);
            black_box(c.tick(now, &[]));
            let w = c.work();
            work[0] += w.networks as u64;
            work[1] += w.combinators as u64;
            work[2] += w.readers as u64;
        }
        let ns = t.elapsed().as_nanos() as f64 / ticks as f64;
        let [n, k, r] = work.map(|w| w as f64 / ticks as f64);
        let each = if k > 0.0 { format!(", {:.0} ns/combinator", ns / k) } else { String::new() };
        println!("{name}: {ns:.1} ns/tick ({n:.0} networks, {k:.0} combinators, {r:.0} readers{each})");
    };

    run("quiet", 10_000_000, &mut c, &mut |_, _| {});
    // One chest item changing: the filter of that cell runs. Different cells
    // each tick are mostly out of cache; the same ones are in it.
    for (name, stride) in [("1% active, chests, new cells", 501), ("1% active, chests, same cells", 0)] {
        run(name, 20_000, &mut c, &mut |c, now| {
            for i in 0..CELLS / 20 {
                let cell = (now as usize * stride + i * 20) % CELLS;
                c.add_output(stocks[cell], SignalId(STOCK + 5), if now % 40 < 20 { 1 } else { -1 });
            }
        });
    }
    // Running clocks: counter, threshold and scaler in each, then the latch.
    for g in gates.iter().step_by(60) {
        c.set_output(*g, &[(CLOCK, 1)]);
    }
    run("1% active, clocks", 20_000, &mut c, &mut |_, _| {});
}
