//! cargo run -p tp-belt --release --example real
//! Times the belts of a local export, all surfaces, and says what they weigh.
#[path = "../tests/export_data/mod.rs"]
mod export_data;
use export_data::*;
use std::time::Instant;

fn main() {
    let Some(dir) = find("huel", "manifest.json") else { return };
    let all = surfaces(&dir);
    let mut nets = vec![];
    let (mut pieces, mut heap, mut items) = (0, 0, 0);
    let t = Instant::now();
    for (_, recs) in all.iter().filter(|s| !s.1.is_empty()) {
        let mut f = load(&recs.iter().collect::<Vec<_>>(), true);
        f.net.commit();
        let s = f.net.stats();
        pieces += recs.len();
        heap += s.heap_bytes;
        items += s.items;
        nets.push(f.net);
    }
    println!("build {:.0} ms, {pieces} pieces, {items} items, {:.0} bytes per piece", t.elapsed().as_secs_f64() * 1e3, heap as f64 / pieces as f64);
    for (from, to) in [(0, 60), (60, 600), (600, 3600)] {
        let mut v: Vec<u64> = (from..to).map(|_| {
            let t = Instant::now();
            nets.iter_mut().for_each(|n| { n.tick(); });
            t.elapsed().as_nanos() as u64
        }).collect();
        v.sort_unstable();
        let awake: u32 = nets.iter().map(|n| n.stats().awake).sum();
        println!("ticks {from:>4}..{to:<4}  best {:>8} ns  median {:>8} ns  awake segments at the end {awake}", v[0], v[v.len() / 2]);
    }
}
