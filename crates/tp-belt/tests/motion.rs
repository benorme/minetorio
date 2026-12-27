//! Recorded motion of the real game against the crate: loads the first frame of
//! a trace, runs, and compares every line after every tick.
//!
//! Lines are cut off at the edge of the recorded area. What enters there is fed
//! in as recorded; where a line leads outside, a stand-in target lets its front
//! item go exactly as far as recorded. Items that machines put down or pick up
//! inside the area show as one item more or less away from a line's start and
//! end; they are applied and counted. Everything else that differs is a
//! divergence, after which the line is reset so that later ticks still count.
//!
//! What is left is nearly all of one kind: a queue at a splitter moves up one
//! tick later than here. The same splitter does it at some times and not at
//! others, so it is no rule of place; it looks like the order in which the game
//! happens to visit its active lanes, which no export shows.
mod export_data;
use export_data::*;
use std::collections::{BTreeMap, BTreeSet};
use tp_base::EntityId;
use tp_belt::*;

type Items = Vec<(u16, u32)>;

struct Report {
    ticks: usize,
    line_ticks: usize,
    fed: usize,
    edits: usize,
    first: Option<usize>,
    learnt: usize,
    kinds: BTreeMap<String, (usize, usize, String)>,
}

fn run(frames: &[Vec<Rec>]) -> Report {
    let start: Vec<&Rec> = frames[0].iter().collect();
    let by: BTreeMap<u32, &Rec> = start.iter().map(|r| (r.id, *r)).collect();
    let mut f = load(&start, true);
    // Stand-ins behind lines that lead outside: (piece, line, stand-in).
    let mut sinks = vec![];
    let mut edge: BTreeSet<(u32, usize)> = BTreeSet::new();
    for r in &start {
        let outside = |id: &u32| !by.contains_key(id);
        let mut open = vec![];
        match r.kind {
            Kind::In if r.pair.is_some_and(|p| outside(&p)) => open.extend([2, 3]),
            Kind::Splitter if r.outs.iter().any(outside) => {
                (0..2).filter(|&h| ahead(r, h, &by).is_none()).for_each(|h| open.extend([4 + 2 * h, 5 + 2 * h]));
            }
            Kind::Belt | Kind::Out if r.outs.iter().any(outside) => open.extend([0, 1]),
            _ => {}
        }
        for i in open {
            let owner = EntityId(u32::MAX - 1 - sinks.len() as u32);
            let s = f.net.add_line(LineDesc { owner, index: 0, speed: 1, len: 4096 }).unwrap();
            f.net.link(f.lines[&r.id][i], Some((s, 0))).unwrap();
            sinks.push((r.id, i, s));
        }
        if r.ins.iter().any(outside) || (r.kind == Kind::Out && r.pair.is_some_and(|p| outside(&p))) {
            edge.extend((0..if r.kind == Kind::Splitter { 4 } else { 2 }).map(|i| (r.id, i)));
        }
    }
    f.net.commit();
    let feeders = |id: u32| -> String {
        let mut v: Vec<String> = by[&id].ins.iter().filter_map(|i| by.get(i)).map(|p| {
            let turn = p.dir.0.wrapping_sub(by[&id].dir.0) & 15;
            let side = turn != 0 && (by[&id].kind != Kind::Belt || by[&id].shape == BeltShape::Straight);
            format!("{:?}{}", p.kind, if side { " from the side" } else { "" })
        }).collect();
        v.sort();
        v.join("+")
    };
    let mut learnt: BTreeSet<(u32, usize)> = BTreeSet::new();
    let mut turns: BTreeMap<(u32, usize), (u8, u8)> = BTreeMap::new();
    let mut rep = Report { ticks: frames.len() - 1, line_ticks: 0, fed: 0, edits: 0, first: None, learnt: 0, kinds: BTreeMap::new() };
    for (t, w) in frames.windows(2).enumerate() {
        let (old, new): (BTreeMap<u32, &Rec>, BTreeMap<u32, &Rec>) = (w[0].iter().map(|r| (r.id, r)).collect(), w[1].iter().map(|r| (r.id, r)).collect());
        for &(id, i, s) in &sinks {
            clear(&mut f.net, s);
            let (a, b) = (&old[&id].lines[i].1, &new[&id].lines[i].1);
            if let (Some(a), Some(b)) = (a.first(), b.first()) {
                let speed = by[&id].speed as u16;
                // The front item stayed on the line but fell short of its step.
                if b.0 <= a.0 && b.0 > a.0.saturating_sub(speed) || (a.0 < speed && b.0 == 0 && b.1 == a.1 && a.0 < 64) {
                    if b.0 < 64 {
                        f.net.seed_item(s, 63 - b.0, Payload(1)).unwrap();
                    }
                }
            }
        }
        f.net.commit();
        let before = f.net.clone();
        f.net.tick();
        // The game does not tell whose turn it is at a splitter. The first time
        // one acts otherwise than the crate, take the turn that explains it.
        for (id, sp) in &f.splitters {
            let r = new[id];
            for lane in 0..2 {
                let off = |n: &BeltNet| (0..4).map(|k| k * 2 + lane).filter(|&i| {
                    let len = r.lines[i].0;
                    // Entering items may be fed from outside: leave them out.
                    let cut = |v: &Items| v.iter().copied().filter(|x| i > 3 || x.0 + (r.speed as u16) < len).collect::<Items>();
                    cut(&items(n, f.lines[id][i])) != cut(&r.lines[i].1)
                }).count();
                let now = off(&f.net);
                if now == 0 || learnt.contains(&(*id, lane)) {
                    continue;
                }
                for turn in 0..4u8 {
                    let mut n = before.clone();
                    n.set_splitter_turn(*sp, lane as u8, turn & 1, turn >> 1);
                    n.tick();
                    if off(&n) == 0 {
                        // Keep it for the other splitters tried after this one.
                        let mut b = before.clone();
                        for (i2, s2) in &f.splitters {
                            for l2 in 0..2 {
                                let (x, y) = turns.get(&(*i2, l2)).copied().unwrap_or(before.splitter_turn(*s2, l2 as u8));
                                b.set_splitter_turn(*s2, l2 as u8, x, y);
                            }
                        }
                        turns.insert((*id, lane), (turn & 1, turn >> 1));
                        b.set_splitter_turn(*sp, lane as u8, turn & 1, turn >> 1);
                        b.tick();
                        f.net = b;
                        learnt.insert((*id, lane));
                        break;
                    }
                }
            }
        }
        turns.clear();
        let mut reset = vec![];
        for (id, r) in &new {
            for i in 0..r.line_count() {
                rep.line_ticks += 1;
                let want = &r.lines[i].1;
                let got = items(&f.net, f.lines[id][i]);
                if &got == want {
                    continue;
                }
                reset.push((f.lines[id][i], r.lines[i].0, want.clone()));
                let (len, speed) = (r.lines[i].0, r.speed as u16);
                // Exactly one item more or less than expected, and where.
                let lack = one_more(want, &got);
                let extra = one_more(&got, want);
                if edge.contains(&(*id, i)) && want.iter().filter(|x| x.0 + speed < len).eq(got.iter().filter(|x| x.0 + speed < len)) {
                    rep.fed += 1;
                    continue;
                }
                if lack.is_some_and(|k| want[k].0 + speed < len) && !feeders(*id).contains("side") {
                    rep.edits += 1;
                    continue;
                }
                if extra.is_some_and(|k| got[k].0 > 0 && got[k].0 + speed < len) && !feeders(*id).contains("side") {
                    rep.edits += 1;
                    continue;
                }
                rep.first.get_or_insert(t);
                let what = match (&lack, &extra) { (Some(_), _) => "item missing here", (_, Some(_)) => "item too many here", _ => "position" };
                let key = format!("{:?} {}, fed by {}: {what}", r.kind, if r.kind == Kind::Splitter { ["in", "out"][i / 4] } else { "line" }, feeders(*id));
                let e = rep.kinds.entry(key).or_insert_with(|| (0, t, String::new()));
                e.0 += 1;
                if e.0 <= 2 {
                    let show = |v: &Items| format!("{:?}", v.iter().map(|x| x.0).collect::<Vec<_>>());
                    e.2 += &format!("\n      tick {t} piece {id} line {}: was {} expected {} crate {}", i + 1, show(&old[id].lines[i].1), show(want), show(&got));
                }
            }
        }
        for (l, len, want) in &reset {
            clear(&mut f.net, *l);
            for (lead, p) in want {
                f.net.seed_item(*l, len - lead, Payload(*p)).unwrap();
            }
        }
        f.net.commit();
    }
    rep.learnt = learnt.len();
    rep
}

fn clear(net: &mut BeltNet, l: LineId) {
    let at = net.locate(l, 0);
    let len = net.line_desc(l).len as i32;
    let lo = at.pos + (at.pos > 0) as i32;
    while let Some(h) = net.peek(at.seg, lo, at.pos + len) {
        net.take(at.seg, h.index);
    }
}

fn items(net: &BeltNet, l: LineId) -> Items {
    let at = net.locate(l, 0);
    let len = net.line_desc(l).len as i32;
    let lo = at.pos + (at.pos > 0) as i32;
    net.items(at.seg, lo, at.pos + len).map(|i| ((at.pos + len - i.pos) as u16, i.payload.0)).collect()
}

/// `a` is `b` plus one item: its index.
fn one_more(a: &Items, b: &Items) -> Option<usize> {
    if a.len() != b.len() + 1 {
        return None;
    }
    let k = (0..b.len()).find(|&k| a[k] != b[k]).unwrap_or(b.len());
    (a[k + 1..] == b[k..]).then_some(k)
}

#[test]
fn recorded_motion_is_reproduced() {
    for name in ["trace-blocked", "trace-curves", "trace-split", "trace-tight", "trace-side", "trace-side3", "trace-side4", "trace-side5", "trace-side6"] {
        let Some(dir) = find(name, "trace.jsonl") else { continue };
        let frames = trace(&dir);
        let r = run(&frames);
        let bad: usize = r.kinds.values().map(|k| k.0).sum();
        println!("{name}: {} pieces, {} ticks, {} line states, fed {}, machine edits {}, turns learnt {}, diverged {bad}, first at {:?}", frames[0].len(), r.ticks, r.line_ticks, r.fed, r.edits, r.learnt, r.first);
        assert!(bad * 100 < r.line_ticks * 3, "{name}: {bad} of {} line states differ", r.line_ticks);
        for (k, v) in &r.kinds {
            println!("   {:>6}  {k} (first at {}){}", v.0, v.1, v.2);
        }
    }
}
