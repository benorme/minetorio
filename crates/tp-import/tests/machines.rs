//! Machines against recorded ticks of the real game; see `replay/mod.rs`.
//! Skipped without the recordings. `TP_NOTES=5` prints the first differences.

mod replay;
use replay::*;

#[test]
fn look() {
    let notes = std::env::var("TP_NOTES").ok().and_then(|n| n.parse().ok()).unwrap_or(0);
    let names = std::env::var("TP_TRACE").unwrap_or_default();
    for name in names.split(',').filter(|n| !n.is_empty()) {
        let Some(t) = Trace::open(&format!("trace-m-{name}"), 2000) else { continue };
        if std::env::var("TP_STEP").is_ok() {
            show(&format!("{name}, one step"), &stepwise(&t, 7), notes);
        }
        show(&format!("{name}, free"), &free(&t), notes);
    }
}
