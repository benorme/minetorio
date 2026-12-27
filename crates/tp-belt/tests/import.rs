//! Loads every belt piece of a real factory line by line, checks that each item
//! is where the export says, and runs it with invariants checked every tick.
mod export_data;
use export_data::*;
use std::collections::HashMap;
use tp_belt::*;

/// Ticks to run; `TP_TICKS=3600` for the full minute (a few minutes of checking).
fn ticks() -> u32 {
    std::env::var("TP_TICKS").ok().and_then(|t| t.parse().ok()).unwrap_or(120)
}

/// Per item in processing-independent terms: line and distance from its end.
fn places(net: &BeltNet) -> HashMap<(u32, i32), Vec<u32>> {
    let mut m: HashMap<(u32, i32), Vec<u32>> = HashMap::new();
    for seg in net.segments() {
        for it in net.items(seg, 0, i32::MAX) {
            let (l, p) = net.line_at(Loc { seg, pos: it.pos });
            m.entry((l.0, net.line_desc(l).len as i32 - p)).or_default().push(it.payload.0);
        }
    }
    m
}

#[test]
fn every_item_arrives_and_stays() {
    let Some(dir) = find("huel", "manifest.json") else { return };
    let (mut total, mut matched, mut close, mut crowded) = (0, 0, 0, 0);
    for (name, recs) in surfaces(&dir) {
        let recs: Vec<&Rec> = recs.iter().collect();
        if recs.is_empty() {
            continue;
        }
        let mut f = load(&recs, true);
        let spilled = f.net.commit();
        assert!(spilled.is_empty(), "{name}: {} items spilled", spilled.len());
        assert_eq!(f.open, 0, "{name}: links to unknown pieces");
        let have = places(&f.net);
        let mut items = 0;
        for r in &recs {
            for i in 0..r.line_count() {
                let (len, list) = &r.lines[i];
                close += list.windows(2).filter(|w| w[1].0 - w[0].0 < SPACING as u16).count();
                crowded += (list.len() > *len as usize / 64 + 1) as u32;
                for (lead, p) in list {
                    items += 1;
                    let ok = have.get(&(f.lines[&r.id][i].0, *lead as i32)).is_some_and(|v| v.contains(p));
                    matched += ok as u32;
                    assert!(ok, "{name} piece {} line {} item at {lead} is missing", r.id, i + 1);
                }
            }
        }
        assert_eq!(f.net.stats().items, items, "{name}: item count");
        total += items;

        // Lanes keep their items: nothing leaves an open end, so the count is
        // constant, no pair gets closer than it was (or SPACING), and a lane
        // passes its items on in the order it holds them.
        let net = &mut f.net;
        let mut before: HashMap<u32, Vec<(i32, u32)>> = HashMap::new();
        for t in 0..ticks() {
            before.clear();
            for seg in net.segments() {
                before.insert(seg.0, net.items(seg, 0, i32::MAX).map(|i| (i.pos, i.payload.0)).collect());
            }
            net.tick();
            assert_eq!(net.stats().items, items, "{name} tick {t}: item count");
            for seg in net.segments() {
                let old = &before[&seg.0];
                let now: Vec<LaneItem> = net.items(seg, 0, i32::MAX).collect();
                // `velocity` says where each item was. Those that were here
                // appear in the old order, at most the front one having left.
                let mut k = 0;
                let mut least = Vec::with_capacity(now.len());
                for it in &now {
                    let was = it.pos - it.velocity;
                    let found = old[k..].iter().take(2).position(|o| *o == (was, it.payload.0));
                    if let Some(d) = found {
                        assert!(k == 0 || d == 0, "{name} tick {t} seg {}: an item overtook or vanished", seg.0);
                        k += d + 1;
                    }
                    least.push(found.map(|_| was));
                }
                assert!(k == old.len() || (k == 0 && old.len() == 1), "{name} tick {t} seg {}: {} of {} items left", seg.0, k, old.len());
                for (w, p) in now.windows(2).zip(least.windows(2)) {
                    let gap = w[0].pos - w[1].pos;
                    let was = match (p[0], p[1]) { (Some(a), Some(b)) => a - b, _ => 0 };
                    assert!(gap >= SPACING.min(was), "{name} tick {t} seg {}: gap {gap}, was {was}", seg.0);
                }
            }
        }
        println!("{name:<16} pieces {:>6}  items {items:>8}  segments {:>6}  awake at the end {}", recs.len(), net.stats().segments, net.stats().awake);
    }
    println!("items {total}, matched {matched}, close pairs {close}, lines holding more than their length allows {crowded}");
}
