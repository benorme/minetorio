//! Wires, combinators and what they control, on invented prototypes.

use std::sync::Arc;
use tp_base::*;
use tp_circuit::*;
use tp_sim::action::role;
use tp_sim::control::*;
use tp_sim::surface::TileRect;
use tp_sim::testing::{self as t, Driver};
use tp_sim::testing_circuits as c;
use tp_sim::Day;
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
use tp_sim::testing::PLAIN;

/// Sugar over the driver.
trait Wiring {
    fn sig(&self, name: &str) -> SignalId;
    fn item_sig(&self, name: &str) -> SignalId;
    fn wire(&mut self, a: WireEnd, b: WireEnd);
    fn control(&mut self, e: EntityId, c: Control);
    fn params(&mut self, e: EntityId, p: Params);
    fn copper(&mut self, a: WireEnd, b: WireEnd);
    fn device(&mut self, e: EntityId, s: DeviceSettings);
}
impl Wiring for Driver {
    fn sig(&self, name: &str) -> SignalId {
        let s = self.world.protos().signals.named(name);
        assert!(s.is_some(), "{name}");
        s
    }
    fn item_sig(&self, name: &str) -> SignalId {
        let p = self.world.protos();
        p.signals.item(p.item(name).unwrap(), PLAIN)
    }
    fn wire(&mut self, a: WireEnd, b: WireEnd) {
        self.act(ActionKind::WireSignal { a, b, green: false, on: true });
    }
    fn control(&mut self, entity: EntityId, control: Control) {
        self.act(ActionKind::SetControl { entity, control });
    }
    fn params(&mut self, entity: EntityId, params: Params) {
        self.act(ActionKind::SetCombinator { entity, params });
    }
    fn copper(&mut self, a: WireEnd, b: WireEnd) {
        self.act(ActionKind::WireCopper { a, b, on: true });
    }
    fn device(&mut self, entity: EntityId, settings: DeviceSettings) {
        self.act(ActionKind::SetDevice { entity, settings });
    }
}

fn when(first: SignalId, cmp: Cmp, n: i32) -> Control {
    Control { gated: true, when: Condition::new(first, cmp, Operand::constant(n)), ..Default::default() }
}
fn reads(bits: u32) -> Control {
    Control { reads: bits, ..Default::default() }
}
fn constant(values: &[Entry]) -> Params {
    Params::Constant { enabled: true, sections: vec![Section { active: true, values: values.to_vec() }] }
}
fn test_of(join: Join, first: SignalId, cmp: Cmp, n: i32) -> DeciderCondition {
    DeciderCondition { join, test: Condition::new(first, cmp, Operand::constant(n)) }
}
fn puts(signal: SignalId, constant: i32) -> DeciderOutput {
    DeciderOutput { signal, copy: false, constant, nets: Sel::BOTH }
}
fn refused(d: &mut Driver) -> usize {
    d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count()
}
fn quiet(d: &mut Driver, ticks: u64) -> (u64, u64, u64, u64) {
    d.world.set_timing(false);
    d.run(ticks);
    let s = d.world.stage_times();
    (s.events_fired, s.woken, s.sampled, s.evaluated)
}

/// bin (0,0) -> claw (1,0) -> bin (2,0), the arm wired to the second bin.
fn level_control(limit: i32) -> (Driver, [EntityId; 3]) {
    let mut d = Driver::new(c::protos());
    d.build("bin", 0, 0);
    d.build_dir("claw", 1, 0, Dir::W);
    d.build("bin", 2, 0);
    d.run(10); // its hand is reached out first
    let ids = [d.at(0, 0), d.at(1, 0), d.at(2, 0)];
    let ratchet = d.item_sig("ratchet");
    d.control(ids[1], when(ratchet, Cmp::Lt, limit));
    d.control(ids[2], reads(read::CONTENTS));
    d.wire((ids[1], 0), (ids[2], 0));
    d.put(ids[0], role::MAIN, "ratchet", 100);
    (d, ids)
}

#[test]
fn a_chest_level_controls_an_arm() {
    let (mut d, [_, arm, to]) = level_control(5);
    let ratchet = d.item_sig("ratchet");
    d.run(1);
    assert!(d.world.circuit_enabled(arm));
    // Twelve ticks each way: the fifth drop is at 9 swings.
    let start = d.world.now() - 1;
    while d.count(to, role::MAIN, "ratchet") < 5 {
        assert!(d.world.circuit_enabled(arm));
        d.run(1);
    }
    assert_eq!(d.world.now() - 1 - start, 9 * 12);
    // Sampled, compared and stopped in the tick of the drop.
    assert_eq!(d.world.signal_at((arm, 0), Sel::RED, ratchet), 5);
    assert!(!d.world.circuit_enabled(arm));
    d.run(200);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 5);
    assert_eq!(quiet(&mut d, 500), (0, 0, 0, 0));
    d.take(to, role::MAIN, 2);
    d.run(1);
    assert!(d.world.circuit_enabled(arm));
    d.run(200);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 5);
    // Without its wire it runs free.
    d.act(ActionKind::WireSignal { a: (arm, 0), b: (to, 0), green: false, on: false });
    d.run(400);
    assert!(d.count(to, role::MAIN, "ratchet") > 15);
    assert_eq!(refused(&mut d), 0);
}

#[test]
fn mining_an_end_frees_the_other() {
    let (mut d, [_, arm, to]) = level_control(1);
    d.run(100);
    assert!(!d.world.circuit_enabled(arm));
    d.act(ActionKind::Mine { entity: to });
    d.run(1);
    assert!(d.world.circuit_enabled(arm));
    assert_eq!(d.world.wire_ends(arm).count(), 0);
}

/// An arm drops onto a belt whose tile (8, 1) a decider latch gates: it opens
/// at 6 items in the bin at the end and closes only when a "sig-b" arrives.
#[test]
fn a_latch_gates_a_belt() {
    let mut d = Driver::new(c::protos());
    (0..14).for_each(|x| d.build_dir("slatway", x, 1, Dir::E));
    d.build("bin", 1, -1);
    d.build("claw", 1, 0);
    d.build_dir("claw", 12, 0, Dir::S);
    d.build("bin", 12, -1);
    d.build("judge", 7, 3);
    d.build("teller", 5, 3);
    d.run(1);
    let [from, to, gate, latch, reset] = [d.at(1, -1), d.at(12, -1), d.at(8, 1), d.at(7, 3), d.at(5, 3)];
    let (a, b, ratchet) = (d.sig("sig-a"), d.sig("sig-b"), d.item_sig("ratchet"));
    // Stop once six have arrived; hold until reset.
    d.params(latch, Params::Decider {
        conditions: vec![
            test_of(Join::Or, ratchet, Cmp::Ge, 6),
            test_of(Join::Or, a, Cmp::Gt, 0),
            test_of(Join::And, b, Cmp::Eq, 0),
        ],
        outputs: vec![puts(a, 1)],
        else_outputs: vec![],
    });
    d.control(to, reads(read::CONTENTS));
    d.control(gate, when(a, Cmp::Eq, 0));
    d.wire((to, 0), (latch, 0));
    d.wire((latch, 1), (latch, 0));
    d.wire((latch, 0), (gate, 0));
    d.wire((reset, 0), (latch, 0));
    d.put(from, role::MAIN, "ratchet", 200);
    d.run(3000);
    assert_eq!(refused(&mut d), 0);
    assert!(d.world.belt_stopped(gate));
    let held = d.count(to, role::MAIN, "ratchet");
    assert!((6..20).contains(&held), "{held}");
    // Emptying the bin does not open it: the latch holds.
    d.take(to, role::MAIN, held);
    d.run(500);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 0);
    assert!(d.world.belt_stopped(gate));
    // Building next to a stopped belt does not set it going.
    d.build_dir("slatway", 8, 2, Dir::N);
    d.run(300);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 0);
    let copy = World::load(&d.world.save()).unwrap();
    assert_eq!(copy.checksum(), d.world.checksum());
    d.params(reset, constant(&[(b, 1)]));
    d.run(3);
    assert!(!d.world.belt_stopped(gate));
    d.params(reset, constant(&[]));
    d.run(300);
    assert!(d.count(to, role::MAIN, "ratchet") > 0);
}

#[test]
fn a_clock_runs_a_row_of_lamps() {
    let mut d = Driver::powered(c::protos());
    d.build("mast", 3, 3);
    d.build("dynamo", 0, 5);
    d.build("reckoner", 0, 1);
    d.build("teller", 1, 1);
    (0..6).for_each(|x| d.build("glim", x, 0));
    d.run(1);
    let (clock, one, power) = (d.at(0, 1), d.at(1, 1), d.at(0, 5));
    let lamps: Vec<_> = (0..6).map(|x| d.at(x, 0)).collect();
    let (a, b) = (d.sig("sig-a"), d.sig("sig-b"));
    // a = (a + b) mod 6 needs two combinators; here b = 1 and `And 7` with 8
    // steps, of which the lamps use six.
    d.build("reckoner", 2, 1);
    d.run(1);
    let wrap = d.at(2, 1);
    d.params(clock, Params::Arithmetic { first: Operand::signal(a), op: Op::Add, second: Operand::signal(b), output: a });
    d.params(wrap, Params::Arithmetic { first: Operand::signal(a), op: Op::And, second: Operand::constant(7), output: a });
    d.params(one, constant(&[(b, 1)]));
    d.wire((one, 0), (clock, 0));
    d.wire((clock, 1), (wrap, 0));
    d.wire((wrap, 1), (clock, 0));
    for (i, l) in lamps.iter().enumerate() {
        d.control(*l, when(a, Cmp::Eq, i as i32));
        d.wire((*l, 0), (clock, 0));
    }
    d.run(20);
    assert_eq!(refused(&mut d), 0);
    let lit = |d: &Driver| lamps.iter().map(|l| d.world.lamp(*l).is_some()).collect::<Vec<_>>();
    // Two combinators: one step every two ticks, on two interleaved counts.
    let mut on = [0; 6];
    for _ in 0..160 {
        d.run(1);
        let v = lit(&d);
        assert!(v.iter().filter(|x| **x).count() <= 1);
        let shown = d.world.signal_at((clock, 0), Sel::BOTH, a);
        assert_eq!(v.iter().position(|x| *x), Some(shown as usize).filter(|s| *s < 6));
        v.iter().enumerate().for_each(|(i, x)| on[i] += *x as u32);
    }
    assert_eq!(on, [20; 6]);
    // A lamp that shines draws its power: 5 kW next to the combinators' 2 kW.
    let kw = parse("1kW");
    let mast = d.at(3, 3);
    let demand = t::demand(&d.world, mast);
    assert_eq!(demand, 2 * kw + if lit(&d).contains(&true) { 5 * kw } else { 0 });
    // No power: the clock stops, and so do the lamps.
    d.act(ActionKind::Mine { entity: power });
    d.run(3);
    assert_eq!(d.world.combinator_output(clock), Some(&[][..]));
    assert_eq!(lit(&d), [false; 6]);
    d.build("dynamo", 0, 5);
    d.run(12);
    assert!((0..16).any(|_| {
        d.run(1);
        lit(&d).contains(&true)
    }));
}
fn parse(s: &str) -> u64 {
    proto::parse_energy(s).unwrap()
}

#[test]
fn lamps_follow_the_sun_and_take_colours() {
    let mut d = Driver::powered(c::protos());
    d.act(ActionKind::SetDay { surface: S, day: Day { length: 1000, ..Day::default() } });
    d.build("mast", 3, 3);
    d.build("dynamo", 5, 5);
    d.build("glim", 1, 1);
    d.build("glim", 2, 1);
    d.build("teller", 1, 2);
    d.run(1);
    let (plain, wired, teller) = (d.at(1, 1), d.at(2, 1), d.at(1, 2));
    let lamp = |coloured, mode| DeviceSettings::Lamp { always_on: true, coloured, mode, colour: 0x112233 };
    d.device(wired, lamp(true, colour_mode::NAMED));
    d.wire((wired, 0), (teller, 0));
    let (teal, a, b) = (d.sig("sig-teal"), d.sig("sig-a"), d.sig("sig-b"));
    d.params(teller, constant(&[(teal, 3), (a, 300), (b, 0x00AB_CDEF)]));
    d.run(100);
    assert_eq!((d.world.lamp(plain), d.world.lamp(wired)), (None, Some(0x008080)));
    d.run(400);
    assert_eq!(d.world.lamp(plain), Some(0xFFFFFF));
    d.device(wired, lamp(true, colour_mode::PARTS));
    d.control(wired, Control { signals: [a, SignalId::NONE, teal, b], ..Default::default() });
    d.run(1);
    assert_eq!(d.world.lamp(wired), Some(0xFF0003));
    d.device(wired, lamp(true, colour_mode::PACKED));
    d.run(500);
    assert_eq!((d.world.lamp(plain), d.world.lamp(wired)), (None, Some(0xABCDEF)));
}

/// A cell on the left, a load on the right, and a latch that opens the switch
/// below 20 % and closes it at 60 %.
#[test]
fn a_switch_islands_a_grid_when_its_cell_runs_low() {
    let mut d = Driver::powered(c::protos());
    d.build("mast", 0, 0); // left
    d.build("cell", 1, 1);
    d.build("sunplate", -3, 1);
    d.build("judge", 0, 1);
    d.build("breaker", 5, 0);
    d.build("mast", 9, 0); // right
    d.build("auger", 10, 1);
    d.build("bin", 11, 0);
    d.ore(8, -1, 8, 8, 1_000_000);
    d.run(1);
    let [left, cell, latch, switch, right, drill] = [d.at(0, 0), d.at(1, 1), d.at(0, 1), d.at(5, 0), d.at(9, 0), d.at(10, 1)];
    // Poles in reach of each other were joined when built.
    d.act(ActionKind::Wire { a: left, b: right, on: false });
    d.copper((left, 0), (switch, 0));
    d.copper((switch, 1), (right, 0));
    let (a, charge) = (d.sig("sig-a"), d.sig("sig-c"));
    d.control(cell, Control { reads: read::CONTENTS, signals: [charge, SignalId::NONE, SignalId::NONE, SignalId::NONE], ..Default::default() });
    // On while charge >= 60, or on already and charge >= 20.
    d.params(latch, Params::Decider {
        conditions: vec![
            test_of(Join::Or, charge, Cmp::Ge, 60),
            test_of(Join::Or, a, Cmp::Gt, 0),
            test_of(Join::And, charge, Cmp::Ge, 20),
        ],
        outputs: vec![puts(a, 1)],
        else_outputs: vec![],
    });
    d.control(switch, when(a, Cmp::Gt, 0));
    d.wire((cell, 0), (latch, 0));
    d.wire((latch, 1), (latch, 0));
    d.wire((latch, 0), (switch, 0));
    d.run(5);
    assert_eq!(refused(&mut d), 0);
    assert_eq!(d.world.switch_closed(switch), Some(false));
    let percent = |d: &Driver| (d.world.accumulator_charge(cell).unwrap() * 100 / parse("5MJ")) as i32;
    let islands = |d: &Driver| {
        let [l, r] = d.world.switch_networks(switch).unwrap();
        assert_eq!((l, r), (d.world.networks_of(left)[0], d.world.networks_of(right)[0]));
        l != r
    };
    assert!(islands(&d));
    let mut flips = vec![];
    let mut closed = false;
    for _ in 0..60_000 {
        let before = d.world.drill_view(drill).unwrap().progress;
        d.run(1);
        // The signal is the charge of this very tick, whatever the timer did.
        assert_eq!(d.world.signal_at((cell, 0), Sel::BOTH, charge), percent(&d));
        if d.world.switch_closed(switch) != Some(closed) {
            closed = !closed;
            flips.push(percent(&d));
            d.run(1);
            assert_eq!(islands(&d), !closed);
        } else if !closed && flips.len() > 1 {
            // Its job keeps its place on the dead island.
            assert_eq!(d.world.drill_view(drill).unwrap().progress, before);
        }
    }
    assert!(flips.len() >= 4, "{flips:?}");
    for (i, p) in flips.iter().enumerate() {
        assert_eq!(*p, if i % 2 == 0 { 60 } else { 19 }, "{flips:?}");
    }
    let mined = d.world.stats().made(d.stack("murk-lump", 0).item);
    assert!(mined > 20, "{mined}");
}

#[test]
fn filters_and_hand_size_come_from_a_constant_combinator() {
    let mut d = Driver::new(c::protos());
    d.build("bin", 0, 0);
    d.build_dir("claw-bulk", 1, 0, Dir::W);
    d.build("bin", 2, 0);
    d.build("teller", 1, 2);
    d.run(1);
    let [from, arm, to, teller] = [d.at(0, 0), d.at(1, 0), d.at(2, 0), d.at(1, 2)];
    let (n, ash, bead) = (d.sig("sig-a"), d.item_sig("ash"), d.item_sig("glow-bead"));
    d.control(arm, Control { sets: set::FILTERS | set::HAND_SIZE, signals: [n, n, n, n], ..Default::default() });
    d.wire((arm, 0), (teller, 0));
    d.run(1);
    ["ash", "glow-bead", "ratchet"].iter().for_each(|i| d.put(from, role::MAIN, i, 50));
    d.run(300);
    let have = |d: &Driver| ["ash", "glow-bead", "ratchet"].map(|i| d.count(to, role::MAIN, i));
    // No item on the wire: nothing may be moved.
    assert_eq!(have(&d), [0, 0, 0]);
    d.params(teller, constant(&[(bead, 1), (n, 2)]));
    d.run(300);
    assert!(have(&d)[1] > 5 && have(&d)[0] == 0 && have(&d)[2] == 0, "{:?}", have(&d));
    assert_eq!(d.world.filter(arm, role::MAIN, 0), d.stack("glow-bead", 1).item);
    d.params(teller, constant(&[(ash, 1), (bead, -1)]));
    d.run(30);
    let beads = have(&d)[1];
    d.run(300);
    assert!(have(&d)[0] > 5 && have(&d)[1] == beads && have(&d)[2] == 0);
    d.act(ActionKind::Mine { entity: teller });
    d.act(ActionKind::SetFilter { entity: arm, role: role::MAIN, slot: 0, item: ItemId::NONE });
    d.run(4000);
    assert_eq!(have(&d), [50, 50, 50]);
    assert_eq!(refused(&mut d), 0);
}

#[test]
fn a_stopped_machine_keeps_its_place() {
    let mut d = Driver::powered(c::protos());
    d.build("mast", 4, 4);
    d.build("dynamo", 5, 5);
    d.build("bench-mid", 0, 1);
    d.build("kiln", 0, 5);
    d.build("teller", 4, 1);
    d.run(1);
    let [bench, kiln, teller, mast] = [d.at(0, 1), d.at(0, 5), d.at(4, 1), d.at(4, 4)];
    let a = d.sig("sig-a");
    d.recipe(bench, "string-beads");
    d.put(bench, role::INPUT, "ratchet", 5);
    d.put(bench, role::INPUT, "plate-blank", 15);
    d.put(kiln, role::FUEL, "peat-brick", 5);
    d.put(kiln, role::INPUT, "murk-lump", 5);
    d.run(50);
    let progress = |d: &Driver, e| d.world.crafter_view(e).unwrap().progress;
    let running = t::demand(&d.world, mast);
    for e in [bench, kiln] {
        d.control(e, when(a, Cmp::Gt, 0));
        d.wire((e, 0), (teller, 0));
    }
    d.run(1);
    let held = [progress(&d, bench), progress(&d, kiln)];
    assert!(held.iter().all(|p| (1..65536).contains(p)));
    assert!(t::demand(&d.world, mast) < running);
    assert_eq!(quiet(&mut d, 1000), (2, 0, 0, 0)); // their old timers
    assert_eq!([progress(&d, bench), progress(&d, kiln)], held);
    // A pole more or less does not start it.
    d.build("mast", 4, 7);
    d.run(5);
    assert_eq!(progress(&d, bench), held[0]);
    let copy = World::load(&d.world.save()).unwrap();
    d.params(teller, constant(&[(a, 1)]));
    d.run(1);
    assert_eq!(progress(&d, bench), held[0]);
    let at = d.world.now();
    while d.world.crafter_view(bench).unwrap().cycles == 0 {
        d.run(1);
    }
    // 160 ticks per craft, less what was done.
    let left = (160 * (65536 - held[0] as u64)).div_ceil(65536);
    assert_eq!(d.world.now() - at, left);
    assert_eq!(t::demand(&d.world, mast), running);
    let mut e = d.resume(copy);
    e.params(teller, constant(&[(a, 1)]));
    e.run(500);
    assert_eq!(e.world.crafter_view(kiln).unwrap().cycles, 2);
}

#[test]
fn drills_stop_and_go_on() {
    let mut d = Driver::new(c::protos());
    d.ore(0, 0, 9, 9, 100_000);
    d.build("auger", 3, 3);
    d.build("bin", 4, 2);
    d.build("teller", 0, 0);
    d.run(1);
    let (drill, bin, teller) = (d.at(3, 3), d.at(4, 2), d.at(0, 0));
    let a = d.sig("sig-a");
    d.control(drill, when(a, Cmp::Eq, 0));
    d.wire((drill, 0), (teller, 0));
    d.run(300);
    let n = d.count(bin, role::MAIN, "murk-lump");
    assert!(n > 0);
    d.params(teller, constant(&[(a, 1)]));
    d.run(1);
    let v = d.world.drill_view(drill).unwrap();
    d.run(1000);
    assert_eq!((d.count(bin, role::MAIN, "murk-lump"), d.world.drill_view(drill)), (n, Some(v)));
    d.params(teller, constant(&[]));
    d.run(300);
    assert!(d.count(bin, role::MAIN, "murk-lump") > n);
}

#[test]
fn belts_are_read_whole_by_the_piece_or_by_arrival() {
    let mut d = Driver::new(c::protos());
    // A bend and a tunnel are part of the run; it ends in the splitter, whose
    // way in still belongs to it.
    (0..6).for_each(|x| d.build_dir("slatway", x, 1, Dir::E));
    d.build_dir("slatway", 6, 1, Dir::S);
    d.build_dir("slat-dive", 6, 2, Dir::S);
    d.build_dir("slat-dive", 6, 6, Dir::S);
    d.build_dir("slatway", 6, 7, Dir::S);
    d.build_dir("slat-fork", 6, 8, Dir::S);
    d.build_dir("slatway", 6, 9, Dir::S);
    d.build("bin", 1, -1);
    d.build("claw", 1, 0);
    ["slate"; 3].iter().zip([2, 4, 6]).for_each(|(n, x)| d.build(n, x, -3));
    d.run(1);
    let (from, whole, piece, pulse) = (d.at(1, -1), d.at(3, 1), d.at(4, 1), d.at(5, 1));
    let watch = [d.at(2, -3), d.at(4, -3), d.at(6, -3)];
    let run = d.world.belt_read_run(whole);
    assert_eq!(run.len(), 11);
    assert_eq!((run[0], run[3], run[10]), (d.at(0, 1), whole, d.at(6, 8)));
    for (e, bits, w) in [(whole, read::WHOLE_BELT, 0), (piece, 0, 1), (pulse, read::PULSE, 2)] {
        d.control(e, reads(read::CONTENTS | bits));
        d.wire((e, 0), (watch[w], 0));
    }
    d.put(from, role::MAIN, "ratchet", 40);
    let ratchet = d.item_sig("ratchet");
    let on = |d: &Driver, k: usize| d.world.signal_at((watch[k], 0), Sel::BOTH, ratchet) as u32;
    let mut arrived = 0;
    let mut seen = [0; 2];
    let mut last = 0;
    for _ in 0..3000 {
        d.run(1);
        let mut count = [0, 0];
        for (k, r) in [(0, TileRect { x0: 0, y0: 1, w: 7, h: 7 }), (1, TileRect { x0: 4, y0: 1, w: 1, h: 1 })] {
            d.world.visit_belt_items(S, r, |i| count[k] += i.payload.count() as u32);
        }
        // The view leaves out what is underground, and what an arm has just
        // dropped shows a tick later.
        assert!(on(&d, 0) >= count[0].min(last), "{} {}", on(&d, 0), count[0]);
        last = count[0];
        assert_eq!(on(&d, 1), count[1]);
        seen = [seen[0].max(on(&d, 0)), seen[1].max(on(&d, 1))];
        arrived += on(&d, 2);
    }
    assert_eq!(arrived, 40);
    assert!(seen[0] > seen[1] && seen[1] > 0, "{seen:?}");
    assert_eq!(refused(&mut d), 0);
}

#[test]
fn hands_are_read_held_or_as_a_pulse() {
    for (bits, want) in [(0, 12), (read::PULSE, 1)] {
        let (mut d, [_, arm, to]) = level_control(1000);
        d.control(arm, reads(read::CONTENTS | bits));
        d.control(to, Control::default());
        d.run(40);
        let ratchet = d.item_sig("ratchet");
        let on = (0..24).filter(|_| {
            d.run(1);
            d.world.signal_at((to, 0), Sel::BOTH, ratchet) == 1
        });
        assert_eq!(on.count(), want);
    }
}

#[test]
fn speakers_panels_tanks_and_empty_slots() {
    let mut d = Driver::new(c::protos());
    for (n, x) in [("klaxon", 0), ("slate", 1), ("trough", 2), ("crate", 3)] {
        d.build(n, x, 0);
    }
    d.run(1);
    let [klaxon, slate, tank, crate_] = [0, 1, 2, 3].map(|x| d.at(x, 0));
    let brine = d.world.protos().signals.fluid(FluidId(0));
    let (a, b, none) = (d.sig("sig-a"), d.sig("sig-b"), SignalId::NONE);
    d.wire((klaxon, 0), (slate, 0));
    d.wire((slate, 0), (tank, 0));
    d.wire((tank, 0), (crate_, 0));
    d.control(tank, Control { reads: read::CONTENTS | read::TEMPERATURE, signals: [a, none, none, none], ..Default::default() });
    d.control(crate_, Control { reads: read::EMPTY_SLOTS, signals: [b, none, none, none], ..Default::default() });
    d.control(klaxon, when(brine, Cmp::Le, 100));
    let say = |when: Condition, text: &str| PanelMessage { when, icon: brine, text: text.into() };
    let full = Condition::new(b, Cmp::Eq, Operand::constant(0));
    let messages = vec![say(full, "full"), say(Condition::new(brine, Cmp::Gt, Operand::constant(500)), "wet"), say(Condition::default(), "idle")];
    d.device(slate, DeviceSettings::Panel { always_show: true, on_map: false, messages });
    d.run(1);
    let text = |d: &Driver| d.world.panel_message(slate).map(|m| m.text.clone());
    assert_eq!(text(&d).as_deref(), Some("idle"));
    assert_eq!(d.world.signal_at((slate, 0), Sel::BOTH, b), 4);
    let alarms = |d: &mut Driver| {
        let on = |e| if let Event::Speaker { playing, value, .. } = e { Some((playing, value)) } else { None };
        d.events().into_iter().filter_map(on).collect::<Vec<_>>()
    };
    assert_eq!(alarms(&mut d), [(true, 0)]);
    assert!(d.world.speaker_playing(klaxon));
    c::tank_reading(&mut d.world, tank, FluidId(0), 800, 165);
    d.run(1);
    assert_eq!(d.world.signals_at((klaxon, 0), Sel::RED).collect::<Vec<_>>().len(), 3);
    assert_eq!(d.world.signal_at((klaxon, 0), Sel::RED, a), 165);
    assert_eq!((alarms(&mut d), text(&d).as_deref()), (vec![(false, 800)], Some("wet")));
    d.put(crate_, role::MAIN, "ratchet", 200);
    d.run(1);
    assert_eq!(text(&d).as_deref(), Some("full"));
    assert_eq!(quiet(&mut d, 100), (0, 0, 0, 0));
    assert_eq!(refused(&mut d), 0);
}

#[test]
fn splitters_choose_sides_by_signal() {
    let mut d = Driver::new(c::protos());
    (0..4).for_each(|x| d.build_dir("slatway", x, 0, Dir::E));
    d.build_dir("slat-fork", 4, 0, Dir::E);
    for y in 0..2 {
        (5..20).for_each(|x| d.build_dir("slatway", x, y, Dir::E));
    }
    d.build("bin", 1, -2);
    d.build("claw", 1, -1);
    d.build("teller", 4, 3);
    d.run(1);
    let (from, fork, teller) = (d.at(1, -2), d.at(4, 0), d.at(4, 3));
    let a = d.sig("sig-a");
    let side = |cmp| Condition::new(a, cmp, Operand::constant(0));
    let sides = vec![Condition::default(), Condition::default(), side(Cmp::Lt), side(Cmp::Gt)];
    d.control(fork, Control { sets: set::OUT_SIDE, sides, ..Default::default() });
    d.wire((fork, 0), (teller, 0));
    d.put(from, role::MAIN, "ratchet", 200);
    let count = |d: &Driver| [0, 1].map(|y| {
        let mut n = 0;
        d.world.visit_belt_items(S, TileRect { x0: 5, y0: y, w: 15, h: 1 }, |_| n += 1);
        n
    });
    d.params(teller, constant(&[(a, 1)]));
    d.run(500);
    let c1 = count(&d);
    assert!(c1[0] == 0 && c1[1] > 5, "{c1:?}");
    d.params(teller, constant(&[(a, -1)]));
    d.run(300);
    let c2 = count(&d);
    assert!(c2[0] > 5 && c2[1] <= c1[1] + 4, "{c2:?}");
}

#[test]
fn wires_are_listed_once_and_bad_ones_refused() {
    let mut d = Driver::powered(c::protos());
    for (n, x, y) in [("mast", 0, 0), ("judge", 2, 0), ("breaker", 4, 0), ("bin", 6, 0), ("bin", 30, 0), ("mast", 8, 0), ("study", 10, 2)] {
        d.build(n, x, y);
    }
    d.run(1);
    let [mast, judge, breaker, bin, far, mast2, lab] =
        [(0, 0), (2, 0), (4, 0), (6, 0), (30, 0), (8, 0), (10, 2)].map(|(x, y)| d.at(x, y));
    d.wire((mast, 0), (judge, 0));
    d.act(ActionKind::WireSignal { a: (judge, 1), b: (bin, 0), green: true, on: true });
    d.wire((judge, 1), (judge, 0));
    d.copper((mast, 0), (breaker, 0));
    d.copper((breaker, 1), (mast2, 0));
    d.run(2);
    assert_eq!(refused(&mut d), 0);
    let all = |d: &Driver, r| {
        let mut v = vec![];
        d.world.visit_wires(S, r, |w| v.push((w.a, w.b, w.colour)));
        v.sort_by_key(|w| (w.0, w.1));
        v
    };
    let line = |a, b, c| (a, b, c);
    let want = vec![
        line((mast, 0), (judge, 0), Some(Wire::Red)),
        line((mast, 0), (breaker, 0), None),
        line((mast, 0), (mast2, 0), None),
        line((judge, 0), (judge, 1), Some(Wire::Red)),
        line((judge, 1), (bin, 0), Some(Wire::Green)),
        line((breaker, 1), (mast2, 0), None),
    ];
    assert_eq!(all(&d, TileRect { x0: -1, y0: -1, w: 40, h: 9 }), want);
    // One end inside is enough.
    assert_eq!(all(&d, TileRect { x0: 6, y0: 0, w: 1, h: 1 }), [((bin, 0), (judge, 1), Some(Wire::Green))]);
    d.wire((mast, 0), (far, 0));
    d.wire((mast, 0), (lab, 0));
    d.wire((mast, 1), (bin, 0));
    d.wire((bin, 0), (bin, 0));
    d.copper((bin, 0), (mast, 0));
    d.control(judge, Control::default());
    d.params(judge, constant(&[]));
    d.params(bin, constant(&[]));
    d.control(bin, when(SignalId(1 << 20), Cmp::Lt, 0));
    d.device(breaker, DeviceSettings::None {});
    d.wire((EntityId(999), 0), (bin, 0));
    d.run(1);
    assert_eq!(refused(&mut d), 11);
}

fn arithmetic(first: SignalId, output: SignalId) -> Params {
    Params::Arithmetic { first: Operand::signal(first), op: Op::Add, second: Operand::constant(1), output }
}

#[test]
fn idle_circuits_cost_nothing() {
    let mut b = tp_sim::testing::builder(Arc::new(c::protos()), 3);
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    let p = b.protos().clone();
    let put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, dir: Dir| {
        let proto = p.entity(n).unwrap();
        let (w, h) = p.entities[proto.idx()].size(dir);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir, quality: PLAIN, force: tp_sim::testing::PLAYER }).unwrap()
    };
    let (a, x) = (p.signals.named("sig-a"), p.signals.named("sig-b"));
    let mut last = None;
    for i in 0..50_000 {
        let e = put(&mut b, "reckoner", i % 250, i / 250 * 2, Dir::N);
        b.combinator(e, arithmetic(a, x), &[]);
        if let Some(l) = last {
            b.signal_wire((l, 1), (e, 0), if i % 2 == 0 { Wire::Red } else { Wire::Green });
        }
        last = Some(e);
    }
    let teller = put(&mut b, "teller", 0, -2, Dir::N);
    let peat = ItemStack { item: p.item("ratchet").unwrap(), quality: PLAIN, count: 50 };
    for i in 0..20_000 {
        let (x, y) = (i % 100 * 3, 500 + i / 100);
        let from = put(&mut b, "bin", x, y, Dir::N);
        let arm = put(&mut b, "claw", x + 1, y, Dir::W);
        put(&mut b, "bin", x + 2, y, Dir::N);
        b.slot(from, role::MAIN, 0, peat);
        b.control(arm, when(a, Cmp::Gt, 0), Some(false));
        b.signal_wire((arm, 0), (teller, 0), Wire::Red);
    }
    assert_eq!(b.ignored, 0);
    let mut d = Driver::powered(c::protos()).resume(b.finish());
    d.run(3);
    assert_eq!(d.world.stats().made(peat.item), 0);
    assert_eq!(quiet(&mut d, 200), (0, 0, 0, 0));
    // One signal starts them all, another stops them all.
    d.params(teller, constant(&[(a, 1)]));
    d.run(1);
    d.world.set_timing(false);
    d.run(1);
    assert_eq!(d.world.stage_times().woken, 20_000);
    d.params(teller, constant(&[]));
    d.run(100);
    assert_eq!(quiet(&mut d, 200), (0, 0, 0, 0));
}

/// A bit of everything, ending on a grid that browns out.
struct Mix {
    parts: Vec<(&'static str, i32, i32, Dir)>,
}
impl Mix {
    fn new() -> Mix {
        let mut parts = vec![("mast", 0, 0, Dir::N), ("dynamo", 1, 1, Dir::N), ("mast", 8, 0, Dir::N), ("cell", 4, 2, Dir::N)];
        (0..12).for_each(|x| parts.push(("slatway", x, -3, Dir::E)));
        parts.extend([
            ("bin", 1, -5, Dir::N), ("claw", 1, -4, Dir::N), ("claw", 9, -4, Dir::S), ("bin", 9, -5, Dir::N),
            ("judge", 5, -5, Dir::N), ("reckoner", 6, -5, Dir::N), ("picker", 7, -5, Dir::N), ("teller", 4, -5, Dir::N),
            ("glim", 3, -5, Dir::N), ("klaxon", 3, -4, Dir::N), ("slate", 2, -2, Dir::N), ("breaker", 7, 2, Dir::N),
            ("mast", 11, 2, Dir::N), ("bench-mid", 8, 3, Dir::N),
        ]);
        Mix { parts }
    }
    fn wires(&self) -> Vec<((usize, u8), (usize, u8), Wire)> {
        use Wire::*;
        let [bin2, judge, reck, pick, tell, glim, klax, slate, brk, bench] = [19, 20, 21, 22, 23, 24, 25, 26, 27, 29];
        vec![
            ((bin2, 0), (judge, 0), Red), ((judge, 1), (reck, 0), Green), ((reck, 1), (reck, 0), Red), ((reck, 0), (glim, 0), Red),
            ((pick, 0), (reck, 1), Red), ((pick, 1), (slate, 0), Green), ((tell, 0), (reck, 0), Green), ((glim, 0), (klax, 0), Red),
            ((klax, 0), (brk, 0), Red), ((12, 0), (brk, 0), Red), ((bench, 0), (brk, 0), Red), ((3, 0), (judge, 0), Red),
            ((17, 0), (glim, 0), Red),
        ]
    }
    fn settings(&self, p: &Prototypes) -> (Vec<(usize, Control)>, Vec<(usize, Params)>) {
        let s = |n: &str| p.signals.named(n);
        let (a, b, ch, none) = (s("sig-a"), s("sig-b"), s("sig-c"), SignalId::NONE);
        let ratchet = p.signals.item(p.item("ratchet").unwrap(), PLAIN);
        let controls = vec![
            (19, reads(read::CONTENTS)),
            (3, Control { reads: read::CONTENTS, signals: [ch, none, none, none], ..Default::default() }),
            (12, reads(read::CONTENTS | read::WHOLE_BELT)),
            (17, when(a, Cmp::Lt, 900)),
            (24, when(a, Cmp::Gt, 300)),
            (25, when(a, Cmp::Gt, 500)),
            (27, when(a, Cmp::Lt, 700)),
            (29, when(a, Cmp::Lt, 400)),
            (10, when(a, Cmp::Lt, 600)),
        ];
        let params = vec![
            (20, Params::Decider {
                conditions: vec![test_of(Join::Or, ratchet, Cmp::Lt, 50), test_of(Join::And, ch, Cmp::Lt, 101)],
                outputs: vec![puts(b, 1)],
                else_outputs: vec![puts(b, 2)],
            }),
            (21, Params::Arithmetic { first: Operand::signal(a), op: Op::Add, second: Operand::signal(b), output: a }),
            (22, Params::Selector(Selector::Random { interval: 7 })),
            (23, constant(&[(ch, 5)])),
        ];
        (controls, params)
    }
}

fn mix_by_actions() -> Driver {
    let m = Mix::new();
    let mut d = Driver::powered(c::protos());
    m.parts.iter().for_each(|q| d.build_dir(q.0, q.1, q.2, q.3));
    let id = |i: usize| EntityId(i as u32);
    let protos = d.world.protos().clone();
    let (controls, params) = m.settings(&protos);
    controls.into_iter().for_each(|(e, k)| d.control(id(e), k));
    params.into_iter().for_each(|(e, k)| d.params(id(e), k));
    for ((a, i), (b, j), w) in m.wires() {
        d.act(ActionKind::WireSignal { a: (id(a), i), b: (id(b), j), green: w == Wire::Green, on: true });
    }
    d.copper((id(0), 0), (id(27), 0));
    d.copper((id(27), 1), (id(28), 0));
    d.recipe(id(29), "press-ratchet");
    d.put(id(16), role::MAIN, "ratchet", 90);
    d.put(id(29), role::INPUT, "plate-blank", 4);
    d
}

#[test]
fn the_builder_and_the_player_wire_the_same_world() {
    let m = Mix::new();
    let mut a = mix_by_actions();
    let mut b = tp_sim::testing::builder(Arc::new(c::protos()), 77);
    let protos = b.protos().clone();
    b.surface("", Pos::new(0, 0), Day::default());
    b.auto_wires(true);
    for q in &m.parts {
        let proto = protos.entity(q.0).unwrap();
        let (w, h) = protos.entities[proto.idx()].size(q.3);
        let pos = Pos::new(q.1 * FX + w * FX / 2, q.2 * FX + h * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: q.3, quality: PLAIN, force: tp_sim::testing::PLAYER }).unwrap();
    }
    let id = |i: usize| EntityId(i as u32);
    let (controls, params) = m.settings(&protos);
    controls.into_iter().for_each(|(e, k)| b.control(id(e), k, None));
    params.into_iter().for_each(|(e, k)| b.combinator(id(e), k, &[]));
    for ((x, i), (y, j), w) in m.wires() {
        b.signal_wire((id(x), i), (id(y), j), w);
        b.signal_wire((id(y), j), (id(x), i), w);
    }
    b.copper_wire((id(0), 0), (id(27), 0));
    b.copper_wire((id(27), 1), (id(28), 0));
    b.recipe(id(29), protos.recipe("press-ratchet").unwrap(), PLAIN);
    let st = |n: &str, count| ItemStack { item: protos.item(n).unwrap(), quality: PLAIN, count };
    b.slot(id(16), role::MAIN, 0, st("ratchet", 50));
    b.slot(id(16), role::MAIN, 1, st("ratchet", 40));
    b.slot(id(29), role::INPUT, 0, st("plate-blank", 4));
    assert_eq!(b.ignored, 0);
    let mut b = b.finish();
    a.run(1);
    assert_eq!(refused(&mut a), 0);
    b.tick();
    tp_sim::testing::forget_stats(&mut a.world);
    tp_sim::testing::forget_stats(&mut b);
    assert_eq!(a.world.checksum(), b.checksum());
    for _ in 0..3000 {
        a.run(1);
        b.tick();
        assert_eq!(a.world.checksum(), b.checksum(), "tick {}", b.now());
    }
}

#[test]
fn replays_and_reloads_agree() {
    // The mix changes under way, too.
    let step = |d: &mut Driver, n: u64| {
        let id = |i: u32| EntityId(i);
        let a = d.sig("sig-b");
        match n {
            200 => d.params(id(23), constant(&[(a, 1)])),
            350 => d.act(ActionKind::Mine { entity: id(1) }),
            450 => d.build("dynamo", 1, 1),
            500 => d.act(ActionKind::WireSignal { a: (id(24), 0), b: (id(25), 0), green: false, on: false }),
            620 => d.build_dir("slatway", 12, -3, Dir::E),
            700 => d.act(ActionKind::Mine { entity: id(27) }),
            _ => {}
        }
        d.run(1);
    };
    let run = |d: &mut Driver, from: u64, to: u64| {
        (from..to).map(|n| {
            step(d, n);
            d.world.checksum()
        }).collect::<Vec<_>>()
    };
    let whole = run(&mut mix_by_actions(), 0, 1500);
    let mut d = mix_by_actions();
    let mut at = 0;
    for stop in [0, 1, 2, 90, 351, 352, 501, 601, 602, 621, 701, 1500] {
        assert_eq!(run(&mut d, at, stop), whole[at as usize..stop as usize], "from {at}");
        at = stop;
        let saved = d.world.save();
        d = d.resume(World::load(&saved).unwrap());
        assert_eq!(d.world.save(), saved);
    }
    let mut seen = whole.clone();
    seen.sort_unstable();
    seen.dedup();
    assert_eq!(seen.len(), whole.len());
}

/// Filter mode with nothing listed moves nothing, from a bin or a belt, by the
/// builder or by an action; a list, or leaving the listed alone, works as ever.
#[test]
fn filtering_by_an_empty_list_moves_nothing() {
    let mut b = tp_sim::testing::builder(Arc::new(c::protos()), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    let p = b.protos().clone();
    let put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, dir: Dir| {
        let pos = Pos::new(x * FX + FX / 2, y * FX + FX / 2);
        b.entity(EntityInfo { pos, proto: p.entity(n).unwrap(), surface: S, dir, quality: PLAIN, force: tp_sim::testing::PLAYER }).unwrap()
    };
    let ratchets = ItemStack { item: p.item("ratchet").unwrap(), quality: PLAIN, count: 20 };
    let mut rows = vec![];
    // Filtering, leaving the listed, and one ratchet listed.
    for (y, (filtering, leave_listed, listed)) in
        [(true, false, false), (true, true, false), (true, false, true), (false, false, false)].into_iter().enumerate()
    {
        let y = y as i32 * 3;
        let from = put(&mut b, "bin", 0, y, Dir::N);
        let arm = put(&mut b, "claw", 1, y, Dir::W);
        let to = put(&mut b, "bin", 2, y, Dir::N);
        let belt = put(&mut b, "slatway", 5, y, Dir::N);
        let other = put(&mut b, "claw", 6, y, Dir::W);
        let end = put(&mut b, "bin", 7, y, Dir::N);
        b.slot(from, role::MAIN, 0, ratchets);
        // Upstream of the arm, so it passes within reach.
        b.line_item(belt, 0, 200, ItemStack { count: 1, ..ratchets });
        for a in [arm, other] {
            if listed {
                b.filter(a, role::MAIN, 3, ratchets.item, None);
            }
            b.arm(a, tp_sim::build::ArmSetup { filtering, leave_listed, ..Default::default() });
        }
        rows.push((arm, to, end));
    }
    assert_eq!(b.ignored, 0);
    let mut d = Driver::powered(c::protos()).resume(b.finish());
    d.run(1200);
    let have = |d: &Driver| rows.iter().map(|r| (d.count(r.1, role::MAIN, "ratchet"), d.count(r.2, role::MAIN, "ratchet"))).collect::<Vec<_>>();
    assert_eq!(have(&d), [(0, 0), (20, 1), (20, 1), (20, 1)]);
    assert!(d.world.arm_filtering(rows[0].0) && !d.world.arm_filtering(rows[3].0));
    assert_eq!(quiet(&mut d, 500), (0, 0, 0, 0));
    // A wire that comes and goes leaves the player's choice alone.
    let teller = { d.build("teller", 1, -2); d.run(1); d.at(1, -2) };
    d.control(rows[0].0, Control { sets: set::FILTERS, ..Default::default() });
    d.wire((rows[0].0, 0), (teller, 0));
    d.run(100);
    d.act(ActionKind::Mine { entity: teller });
    d.run(300);
    assert_eq!(have(&d)[0], (0, 0));
    d.act(ActionKind::SetFiltering { entity: rows[0].0, on: false });
    d.run(1200);
    assert_eq!(have(&d)[0], (20, 0));
    assert_eq!(refused(&mut d), 0);
}

/// Every item on the belts of a rectangle, sorted.
fn lying(d: &Driver, r: TileRect) -> Vec<(i32, i32, u32)> {
    let mut v = vec![];
    d.world.visit_belt_items(S, r, |i| v.push((i.pos.x, i.pos.y, i.payload.0)));
    v.sort_unstable();
    v
}

#[test]
fn a_stopped_belt_keeps_every_item_in_place() {
    let build = || {
        let mut d = Driver::new(c::protos());
        (0..30).for_each(|x| d.build_dir("slatway", x, 1, Dir::E));
        d.build("bin", 1, -1);
        d.build("claw", 1, 0);
        d.build("teller", 14, 3);
        d.run(1);
        let from = d.at(1, -1);
        d.put(from, role::MAIN, "ratchet", 12);
        d
    };
    let (mut d, mut free) = (build(), build());
    let (gate, teller, a) = (d.at(14, 1), d.at(14, 3), d.sig("sig-a"));
    for x in [&mut d, &mut free] {
        x.control(gate, when(a, Cmp::Eq, 0));
        x.wire((gate, 0), (teller, 0));
    }
    // Stop it with an item in the middle of the piece.
    let on_gate = TileRect { x0: 14, y0: 1, w: 1, h: 1 };
    while lying(&d, on_gate).is_empty() {
        d.run(1);
        free.run(1);
    }
    d.run(4);
    free.run(4);
    let topology = d.world.belt_net(S).unwrap().version();
    d.params(teller, constant(&[(a, 1)]));
    d.run(1); // told at the end of this tick
    free.run(1);
    assert!(d.world.belt_stopped(gate));
    let held = lying(&d, on_gate);
    let beyond = TileRect { x0: 15, y0: 1, w: 15, h: 1 };
    let ahead = lying(&d, beyond).len();
    assert_eq!((held.len(), lying(&free, on_gate)), (1, held.clone()));
    for _ in 0..1000 {
        d.run(1);
        assert_eq!(lying(&d, on_gate), held);
    }
    // What had passed went on; the rest waits upstream.
    assert_eq!(lying(&d, beyond).len(), ahead);
    assert_eq!(lying(&d, TileRect { x0: 0, y0: 1, w: 30, h: 1 }).len(), 12);
    d.params(teller, constant(&[]));
    d.run(1);
    // From where it stood it moves just as the one that never stopped.
    for _ in 0..8 {
        d.run(1);
        free.run(1);
        assert_eq!(lying(&d, on_gate).last(), lying(&free, on_gate).last());
    }
    assert_eq!(d.world.belt_net(S).unwrap().version(), topology, "no topology change");
    d.run(1500);
    assert_eq!(lying(&d, beyond).len(), 12);
    // A piece that is turned round and back is a new one, but still stopped.
    d.params(teller, constant(&[(a, 1)]));
    d.act(ActionKind::Rotate { entity: gate, dir: Dir::S });
    d.run(2);
    d.act(ActionKind::Rotate { entity: gate, dir: Dir::E });
    d.run(1);
    let from = d.at(1, -1);
    d.put(from, role::MAIN, "ratchet", 5);
    d.run(1500);
    assert_eq!(lying(&d, beyond).len(), 12);
    assert_eq!(refused(&mut d), 0);
}

#[test]
fn belts_that_stand_still_cost_their_readers_nothing() {
    let mut b = tp_sim::testing::builder(Arc::new(c::protos()), 3);
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    let p = b.protos().clone();
    let put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, dir: Dir| {
        let pos = Pos::new(x * FX + FX / 2, y * FX + FX / 2);
        b.entity(EntityInfo { pos, proto: p.entity(n).unwrap(), surface: S, dir, quality: PLAIN, force: tp_sim::testing::PLAYER }).unwrap()
    };
    let one = ItemStack { item: p.item("ratchet").unwrap(), quality: PLAIN, count: 1 };
    let teller = put(&mut b, "teller", -2, 0, Dir::N);
    for i in 0..20_000 {
        let e = put(&mut b, "slatway", i % 100, i / 100 * 2, Dir::E);
        // Every third row stays empty, the others jam at their ends.
        if i / 100 % 3 != 0 {
            (0..4).for_each(|k| b.line_item(e, 1, k * 64, one));
        }
        let bits = [read::CONTENTS, read::CONTENTS | read::PULSE][i as usize % 2];
        b.control(e, reads(bits), None);
        b.signal_wire((e, 0), (teller, 0), Wire::Red);
    }
    // And one closed loop going round for ever, read whole.
    let ring = [(0, 0, Dir::E), (1, 0, Dir::S), (1, 1, Dir::W), (0, 1, Dir::N)];
    let ring = ring.map(|(x, y, dir)| put(&mut b, "slatway", x + 200, y, dir));
    ring.iter().for_each(|e| b.line_item(*e, 0, 0, one));
    let slate = put(&mut b, "slate", 203, 0, Dir::N);
    b.control(ring[0], reads(read::CONTENTS | read::WHOLE_BELT), None);
    b.signal_wire((ring[0], 0), (slate, 0), Wire::Red);
    assert_eq!(b.ignored, 0);
    let mut d = Driver::powered(c::protos()).resume(b.finish());
    d.run(200);
    let ratchet = d.item_sig("ratchet");
    let all = d.world.signal_at((teller, 0), Sel::BOTH, ratchet);
    assert!(all > 20_000, "{all}");
    assert_eq!(quiet(&mut d, 300), (0, 0, 0, 0));
    assert_eq!(d.world.signal_at((slate, 0), Sel::BOTH, ratchet), 4);
    let v = d.world.belt_net(S).unwrap().stats().awake;
    assert!(v > 0, "the loop goes round");
}

/// Mixed traffic with arms taking and dropping: each reader against a count
/// made from the items themselves.
#[test]
fn belt_readers_agree_with_a_brute_force_count() {
    let mut d = Driver::new(c::protos());
    (0..20).for_each(|x| d.build_dir("slatway", x, 1, Dir::E));
    // A side feed, and arms in the middle.
    (2..6).rev().for_each(|y| d.build_dir("slatway", 8, y, Dir::N));
    for (bin, claw, x, y, dir) in [(-1, 0, 1, 1, Dir::N), (-1, 0, 16, 1, Dir::S), (-1, 0, 12, 1, Dir::N), (-1, 0, 5, 1, Dir::S)] {
        d.build("bin", x, y + bin - 1);
        d.build_dir("claw", x, y + claw - 1, dir);
    }
    d.build("bin", 6, 5);
    d.build_dir("claw", 7, 5, Dir::W);
    let near = [5, 8, 12, 10, 9, 16];
    near.iter().for_each(|x| d.build("slate", *x, -4));
    d.run(1);
    for (x, y, item, n) in [(1, -1, "ratchet", 60), (1, -1, "ash", 100), (12, -1, "ash", 200), (6, 5, "glow-bead", 200)] {
        let e = d.at(x, y);
        d.put(e, role::MAIN, item, n);
    }
    // The first arm on the way takes ash only, so the rest gets past it.
    let (arm, ash) = (d.at(5, 0), d.stack("ash", 1).item);
    d.act(ActionKind::SetFilter { entity: arm, role: role::MAIN, slot: 0, item: ash });
    let spots = [(5, 1), (8, 1), (12, 1), (10, 1), (8, 3), (16, 1)];
    let kinds: Vec<(ItemId, SignalId)> = ["ratchet", "ash", "glow-bead"].iter().map(|n| (d.stack(n, 1).item, d.item_sig(n))).collect();
    let slates: Vec<_> = near.iter().map(|x| d.at(*x, -4)).collect();
    for (i, (x, y)) in spots.into_iter().enumerate() {
        let e = d.at(x, y);
        d.control(e, reads(read::CONTENTS | if i % 2 == 1 { read::PULSE } else { 0 }));
        d.wire((e, 0), (slates[i], 0));
    }
    d.run(2);
    assert_eq!(refused(&mut d), 0);
    let count = |d: &Driver, (x, y): (i32, i32)| {
        let mut n = [0i32; 3];
        d.world.visit_belt_items(S, TileRect { x0: x, y0: y, w: 1, h: 1 }, |i| {
            n[kinds.iter().position(|k| k.0 == i.payload.item()).unwrap()] += i.payload.count() as i32;
        });
        n
    };
    let shown = |d: &Driver, i: usize| [0, 1, 2].map(|k| d.world.signal_at((slates[i], 0), Sel::BOTH, kinds[k].1));
    let mut late = [0; 6];
    let mut pulses = [0i32; 3];
    let past = |d: &Driver, from: i32| {
        let mut n = [0i32; 3];
        d.world.visit_belt_items(S, TileRect { x0: from, y0: 1, w: 20 - from, h: 1 }, |i| {
            n[kinds.iter().position(|k| k.0 == i.payload.item()).unwrap()] += 1;
        });
        n
    };
    let start = past(&d, 10);
    for _ in 0..4000 {
        d.run(1);
        for i in [0, 2, 4] {
            let now = count(&d, spots[i]);
            // An arm's own move shows a tick later; belt motion at once.
            if shown(&d, i) != now {
                late[i] += 1;
                assert_eq!(shown(&d, i).iter().zip(now).filter(|(a, b)| **a != *b).count(), 1, "{i}: {:?} {now:?}", shown(&d, i));
                assert!(i != 4, "no arm there");
            }
        }
        let p = shown(&d, 3);
        (0..3).for_each(|k| pulses[k] += p[k]);
    }
    assert!(late[0] + late[2] > 0);
    // Everything beyond (10, 1) came past it, except the ash dropped at 12.
    let taken = d.count(d.at(16, -1), role::MAIN, "ratchet") as i32;
    let beads = d.count(d.at(16, -1), role::MAIN, "glow-bead") as i32;
    let end = past(&d, 10);
    let mut gone = [end[0] - start[0] + taken, 0, end[2] - start[2] + beads];
    let in_hand = d.world.arm(d.at(16, 0)).unwrap().held;
    for (k, kind) in kinds.iter().enumerate() {
        gone[k] += if in_hand.item == kind.0 { in_hand.count as i32 } else { 0 };
    }
    assert_eq!([pulses[0], pulses[2]], [gone[0], gone[2]]);
    assert!(pulses[0] > 10 && pulses[2] > 10, "{pulses:?}");

}

#[test]
fn full_and_hovering_cells_are_left_alone() {
    let mut d = Driver::powered(c::protos());
    d.build("mast", 0, 0);
    [(1, 1), (1, -2), (-3, 1)].iter().for_each(|c| d.build("cell", c.0, c.1));
    d.build("dynamo", -3, -3);
    d.build("glim", 0, 1);
    d.build("teller", -1, 0);
    d.run(1);
    let (dynamo, lamp, teller) = (d.at(-3, -3), d.at(0, 1), d.at(-1, 0));
    let cells = [d.at(1, 1), d.at(1, -2), d.at(-3, 1)];
    let charge = d.sig("sig-c");
    let read = Control { reads: read::CONTENTS, signals: [charge, SignalId::NONE, SignalId::NONE, SignalId::NONE], ..Default::default() };
    for e in cells {
        d.control(e, read.clone());
        d.wire((e, 0), (teller, 0));
    }
    let shown = |d: &Driver| d.world.signal_at((teller, 0), Sel::BOTH, charge);
    let real = |d: &Driver| cells.iter().map(|e| (d.world.accumulator_charge(*e).unwrap() * 100 / parse("5MJ")) as i32).sum::<i32>();
    // Charging: right in every tick, but looked at once per percent.
    d.world.set_timing(false);
    for _ in 0..4000 {
        d.run(1);
        assert_eq!(shown(&d), real(&d));
    }
    assert_eq!(shown(&d), 300);
    assert!(d.world.stage_times().sampled <= 3 * 101);
    assert_eq!(quiet(&mut d, 500), (0, 0, 0, 0));
    // A small load alone on the cells: they creep down and hover for long.
    t::set_generator_output(&mut d.world, dynamo, 0);
    let always = DeviceSettings::Lamp { always_on: true, coloured: false, mode: 0, colour: 0xFFFFFF };
    d.device(lamp, always);
    d.world.set_timing(false);
    for _ in 0..3000 {
        d.run(1);
        assert_eq!(shown(&d), real(&d));
    }
    let falls = 300 - shown(&d);
    assert!(falls > 0 && d.world.stage_times().sampled <= falls as u64 + 6, "{falls}");
    // One leaves, a grid splits: still right.
    d.act(ActionKind::Mine { entity: cells[1] });
    d.run(1);
    assert_eq!(refused(&mut d), 0);
    let two: i32 = [0, 2].map(|k: usize| (d.world.accumulator_charge(cells[k]).unwrap() * 100 / parse("5MJ")) as i32).iter().sum();
    assert_eq!(shown(&d), two);
}
