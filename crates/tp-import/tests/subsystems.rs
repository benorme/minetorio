//! Fluids and circuits of the mini bundle, as the world has them.

use std::path::Path;
use tp_base::*;
use tp_circuit::{Cmp, Join, Params, Sel, Wire};
use tp_import::load::{build, Imported};
use tp_import::Bundle;
use tp_sim::control::DeviceSettings;
use tp_sim::BoilerState;

const UNIT: u64 = 1 << 16;

fn world() -> (Bundle, Imported) {
    let b = Bundle::open(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini")).unwrap();
    let i = build(&b).unwrap();
    (b, i)
}

#[test]
fn fluids_and_heat_arrive() {
    let (b, i) = world();
    let (w, p) = (&i.world, &b.names.protos);
    let id = |unit| i.entity(unit).unwrap();
    let (syrup, vapour) = (p.fluid("syrup").unwrap(), p.fluid("vapour").unwrap());
    // Tube and vat are one pool, filled from fluids.jsonl.
    let tube = w.fluid_view(id(23), 0).unwrap();
    let vat = w.fluid_view(id(24), 0).unwrap();
    assert_eq!((tube.fluid, tube.total, vat.total), (syrup, 1050 * UNIT + UNIT / 2, tube.total));
    assert_eq!((vat.total_capacity, vat.temp), (25_100 * UNIT, 1500));
    // The bench keeps its own stock; the kettle's output is a box of its own.
    assert_eq!(w.fluid_amounts(id(9)), Some(&[12 * UNIT + UNIT / 2][..]));
    assert!(w.is_mirrored(id(9)));
    let made = w.fluid_view(id(20), 1).unwrap();
    assert_eq!((made.fluid, made.amount, made.temp), (vapour, 50 * UNIT, 50_000));
    // A pump's one box is two here.
    let pump: u64 = (0..2).map(|k| w.fluid_view(id(25), k).unwrap().amount).sum();
    assert_eq!(pump, 200 * UNIT);
    assert_eq!([id(20), id(21), id(22)].map(|e| w.heat_temp(e)), [Some(16_550), Some(90_000), Some(50_025)]);
    let fire = w.reactor_view(id(21)).unwrap();
    assert_eq!((fire.burning, fire.progress), (p.item("ember-rod").unwrap(), 49_152));
    assert_eq!((w.open_joints(), i.summary.ignored), (0, 0));
}

#[test]
fn heat_reaches_the_kettle() {
    let (_, i) = world();
    let kettle = i.entity(20).unwrap();
    let mut w = i.world;
    let before = w.heat_temp(kettle);
    (0..60).for_each(|_| w.tick());
    assert!(w.heat_temp(kettle) > before);
    assert_eq!(w.boiler_view(kettle).unwrap().state, BoilerState::NoInput);
}

#[test]
fn power_comes_from_what_stands_there() {
    let mut b = Bundle::open(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini")).unwrap();
    // The game's own counts, which the mini bundle leaves out.
    b.manifest["surfaces"][0]["by_type"] = serde_json::json!({"solar-panel": 1, "generator": 1});
    let i = build(&b).unwrap();
    let free = |s: u16| i.world.surface(SurfaceId(s)).unwrap().has_free_power();
    // The meadow has a spinner and a panel. The barge has nothing, but one
    // network everywhere, so its machines stand still.
    assert_eq!((free(0), free(1)), (false, false));
    // Where nothing that is known gives power on the ground, machines just run.
    b.manifest["surfaces"][0]["by_type"] = serde_json::json!({});
    let i = build(&b).unwrap();
    assert!(i.world.surface(SurfaceId(0)).unwrap().has_free_power());
    assert!(i.summary.notes.iter().any(|n| n.starts_with("meadow:")), "{:?}", i.summary.notes);
}

#[test]
fn wires_and_settings_arrive() {
    let (b, i) = world();
    let (w, sig) = (&i.world, &b.names.protos.signals);
    let id = |unit| i.entity(unit).unwrap();
    // From the chooser's output, not its input, to the arm.
    let net = w.signal_network((id(7), 0), Wire::Red);
    assert!(net.is_some() && net == w.signal_network((id(30), 1), Wire::Red));
    assert_eq!(w.signal_network((id(30), 0), Wire::Red), None);
    let c = w.control(id(7)).unwrap();
    assert_eq!((c.gated, c.when.cmp, c.when.second.constant, c.input), (true, Cmp::Ge, 5, Sel::RED));
    assert_eq!(c.when.first.signal, sig.named("mark-a"));

    let Some(Params::Decider { conditions, outputs, .. }) = w.combinator(id(30)) else { panic!() };
    assert_eq!((conditions[1].join, conditions[1].test.cmp), (Join::Or, Cmp::Le));
    assert_eq!((outputs[0].signal, outputs[0].copy), (sig.named("mark-a"), true));
    assert_eq!(w.combinator_output(id(30)), Some(&[(sig.named("mark-a"), -3)][..]));

    // Multipliers are folded in, and rounded towards zero.
    let Some(Params::Constant { enabled, sections }) = w.combinator(id(31)) else { panic!() };
    let peg = sig.item(b.names.protos.item("zinc-peg").unwrap(), b.names.normal);
    assert_eq!((*enabled, &sections[0].values[..], &sections[1].values[..]), (true, &[(sig.named("mark-b"), 7)][..], &[(peg, 7)][..]));
    // Signals are numbered as they are shown: mark-b comes first.
    assert!(sig.named("mark-b") < sig.named("mark-a"));

    assert!(matches!(w.device_settings(id(32)), Some(DeviceSettings::Lamp { always_on: true, coloured: true, mode: 0, .. })));
    assert_eq!(w.switch_closed(id(40)), Some(true));
    assert_eq!(i.summary.placed_controls, 2);
}

#[test]
fn the_wires_carry_signals() {
    let (b, i) = world();
    let (lamp, mut w) = (i.entity(32).unwrap(), i.world);
    (0..3).for_each(|_| w.tick());
    let mark = b.names.protos.signals.named("mark-b");
    assert_eq!(w.signal_at((lamp, 0), Sel::BOTH, mark), 7);
    assert!(w.circuit_enabled(lamp));
}
