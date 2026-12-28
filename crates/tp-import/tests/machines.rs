//! Machines against recorded ticks of the real game; see `replay/mod.rs`.
//! Skipped without the recordings, which are never part of the repository.
//!
//! Each test names a recording and the least share of entity-ticks that agreed
//! when it was written: a new world every few frames that runs one tick, then
//! one world that is never put right. What is left is listed in
//! `tp-sim/src/tune.rs`.

mod replay;
use replay::*;

/// `TP_TRACE=labs,drill TP_NOTES=5 cargo test --test machines look -- --nocapture`
/// prints how recordings compare and the first differences.
#[test]
fn look() {
    let notes = std::env::var("TP_NOTES").ok().and_then(|n| n.parse().ok()).unwrap_or(0);
    let names = std::env::var("TP_TRACE").unwrap_or_default();
    for name in names.split(',').filter(|n| !n.is_empty()) {
        let Some(t) = Trace::open(&(if name.starts_with("trace") { name.to_string() } else { format!("trace-m-{name}") }), 2000) else { continue };
        if std::env::var("TP_STEP").is_ok() {
            show(&format!("{name}, one step"), &stepwise(&t, 7), notes);
        }
        show(&format!("{name}, free"), &free(&t), notes);
    }
}

/// `(kind, one step, free running)`, shares in percent.
fn holds(name: &str, floors: &[(&str, f64, f64)]) {
    let Some(t) = Trace::open(&(if name.starts_with("trace") { name.to_string() } else { format!("trace-m-{name}") }), 2000) else { return };
    let (step, free) = (stepwise(&t, 7), free(&t));
    for (kind, a, b) in floors {
        for (how, r, least) in [("one step", &step, a), ("free", &free, b)] {
            let of = r.get(*kind).unwrap_or_else(|| panic!("{name}: nothing of kind {kind:?}"));
            let share = 100.0 * of.share();
            println!("{name}, {how}: {kind}: {share:.2} % of {}, first off at {:?}", of.seen, of.first);
            assert!(share >= *least, "{name}, {how}: {kind}: {share:.2} %, had {least}\n{:#?}", &of.notes[..of.notes.len().min(5)]);
        }
    }
}

/// Lanes left to run by themselves, and what else is on them.
#[test]
fn lanes_of_belts() {
    let lanes = |name: &str, floors: &[(&str, f64)]| {
        let Some(t) = Trace::open(name, 2000) else { return };
        let r = free(&t);
        for (kind, least) in floors {
            let of = r.get(*kind).unwrap_or_else(|| panic!("{name}: nothing of kind {kind:?}"));
            let share = 100.0 * of.share();
            println!("{name}: {kind}: {share:.2} % of {}, first off at {:?}", of.seen, of.first);
            assert!(share >= *least, "{name}: {kind}: {share:.2} %, had {least}\n{:#?}", &of.notes[..of.notes.len().min(5)]);
        }
    };
    lanes("trace-split", &[("lanes of splitter", 95.0), ("lanes of transport-belt", 97.0), ("lanes of underground-belt", 96.0)]);
    lanes("trace-curves", &[
        ("lanes of splitter", 99.5),
        ("lanes of transport-belt", 99.5),
        ("lanes of underground-belt", 99.5),
        ("bulk-inserter chest to belt: hand", 94.5),
    ]);
    lanes("trace-m-drill", &[("lanes of underground-belt", 99.0)]);
    lanes("trace-m-efurnace", &[("lanes of underground-belt", 99.5)]);
}

#[test]
fn furnaces_and_their_arms() {
    holds("furnace", &[
        ("fast-inserter belt to machine: hand", 99.5, 98.5),
        ("fast-inserter machine to belt: hand", 100.0, 100.0),
        ("fast-inserter machine to belt: pose", 100.0, 100.0),
        ("furnace: progress", 100.0, 98.5),
        ("furnace: stocks", 100.0, 98.5),
    ]);
    holds("efurnace", &[
        ("bulk-inserter belt to machine: hand", 98.5, 98.0),
        ("bulk-inserter machine to belt: hand", 100.0, 100.0),
        ("furnace: progress", 100.0, 100.0),
        ("furnace: bonus", 99.5, 100.0),
        ("furnace: stocks", 99.5, 99.5),
    ]);
}

#[test]
fn assemblers_and_their_arms() {
    holds("asmasm", &[
        ("long-handed-inserter machine to machine: hand", 100.0, 100.0),
        ("long-handed-inserter machine to machine: pose", 100.0, 100.0),
        ("bulk-inserter machine to belt: hand", 100.0, 100.0),
        ("bulk-inserter belt to machine: hand", 98.0, 99.5),
        ("assembler: progress", 99.5, 99.5),
        ("assembler: stocks", 99.5, 99.5),
    ]);
    holds("longasm", &[
        ("long-handed-inserter belt to machine: hand", 99.0, 91.5),
        ("bulk-inserter belt to machine: hand", 100.0, 98.5),
        ("assembler: progress", 100.0, 94.5),
        ("assembler: bonus", 100.0, 94.5),
    ]);
    // Arms here pass items to each other over a belt within a tick, in an order
    // no recording shows.
    // The free share of the arms at machines was 83.9 before an arm brought what
    // it had begun to a machine that has its fill. The recording's arms do so, 22
    // ticks after their last pickup or once a full output has cleared; ours is
    // apart from it since tick 95, and leaves with one plate where that has six.
    holds("beltasm", &[
        ("long-handed-inserter machine to belt: hand", 100.0, 98.5),
        ("bulk-inserter machine to belt: hand", 100.0, 83.5),
        ("bulk-inserter belt to machine: hand", 98.5, 82.5),
        ("assembler: progress", 99.5, 66.5),
    ]);
}

/// Four arms at a train lay plates on bare ground for four others to pick up.
/// The wagons are not in the recording, so this is step by step only.
#[test]
fn a_hand_over_on_bare_ground() {
    let Some(t) = Trace::open("trace-m-beltasm", 2000) else { return };
    let r = stepwise(&t, 7);
    for (kind, least) in [("none to ground: hand", 100.0), ("none to ground: pose", 100.0), ("ground to belt: hand", 99.5), ("ground to belt: pose", 100.0)] {
        let of = &r[&format!("bulk-inserter {kind}")];
        let share = 100.0 * of.share();
        println!("{kind}: {share:.2} % of {}", of.seen);
        assert!(of.seen > 200 && share >= least, "{kind}: {share:.2} % of {}, had {least}\n{:#?}", of.seen, &of.notes[..of.notes.len().min(5)]);
    }
}

#[test]
fn chests_and_belts() {
    holds("chestbelt", &[
        ("bulk-inserter chest to belt: hand", 100.0, 100.0),
        ("bulk-inserter chest to belt: pose", 100.0, 100.0),
    ]);
    holds("beltchest", &[("bulk-inserter belt to chest: hand", 100.0, 100.0), ("chest: contents", 100.0, 100.0)]);
}

#[test]
fn drills_and_extractors() {
    holds("drill", &[("drill: progress", 99.5, 89.0), ("drill: bonus", 99.5, 89.0)]);
    holds("vdrill", &[("drill: progress", 100.0, 98.0), ("drill: bonus", 100.0, 98.0)]);
    holds("pumpjack", &[("drill: progress", 100.0, 100.0), ("drill: bonus", 100.0, 100.0)]);
}

#[test]
fn labs_and_the_arms_between_them() {
    holds("labs", &[("bulk-inserter lab to lab: hand", 99.5, 93.0), ("lab: packs", 99.0, 65.5)]);
}

/// Machines the game calls full: a few crafts' worth of product, no more
/// ingredients brought, and none of them starts again.
#[test]
fn full_machines() {
    let all = |k| (k, 0.0, 100.0);
    holds("fullsci", &["assembler: progress", "assembler: stocks", "bulk-inserter belt to machine: hand", "long-handed-inserter belt to machine: hand"].map(all));
    holds("fullcir", &["assembler: progress", "assembler: stocks", "bulk-inserter belt to machine: hand"].map(all));
}
