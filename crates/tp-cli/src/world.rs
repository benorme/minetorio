//! Commands that build, run and measure a world.

use crate::{rail, robots}; // rail, robots
use crate::{open, text, verdict, Args, Outcome};
use std::collections::{BTreeMap, BTreeSet};
use std::process::ExitCode;
use std::time::Instant;
use tp_base::*;
use tp_import::load::{build, Imported};
use tp_import::verify::verify;
use tp_import::Bundle;
use tp_sim::action::role;
use tp_sim::timing::{Stage, STAGES};
use tp_sim::World;

/// Opens the bundle, keeping only the surface `--surface` names, if any.
fn bundle(args: &mut Args) -> Result<Bundle, String> {
    let only = args.option("--surface")?;
    let mut b = open(args)?;
    if let Some(name) = only {
        b.surfaces.retain(|s| s.name == name);
        if b.surfaces.is_empty() {
            return Err(format!("no surface is called {name:?}"));
        }
    }
    Ok(b)
}
fn imported(b: &Bundle) -> Result<Imported, String> {
    let start = Instant::now();
    let i = build(b).map_err(text)?;
    eprintln!("built in {:.2} s", start.elapsed().as_secs_f64());
    Ok(i)
}
fn world_file(args: &Args) -> Result<&str, String> {
    let [path] = &args.rest[..] else { return Err("expected one world file".into()) };
    Ok(path)
}
fn load(path: &str) -> Result<World, String> {
    let start = Instant::now();
    let bytes = std::fs::read(path).map_err(|e| format!("{path}: {e}"))?;
    let w = World::load(&bytes).map_err(|e| format!("{path}: {e:?}"))?;
    eprintln!("loaded in {:.2} s", start.elapsed().as_secs_f64());
    Ok(w)
}
fn save(w: &World, path: &str) -> Result<(), String> {
    let bytes = w.save();
    std::fs::write(path, &bytes).map_err(|e| format!("{path}: {e}"))?;
    eprintln!("wrote {:.1} MB to {path}", bytes.len() as f64 / 1e6);
    Ok(())
}
/// Events are the host's to read; here nobody does.
pub(crate) fn run_ticks(w: &mut World, n: u64) {
    let mut events = Vec::new();
    for _ in 0..n {
        w.tick();
        w.drain_events(&mut events);
        events.clear();
    }
}

pub fn import(mut args: Args) -> Outcome {
    let out = if args.rest.len() > 1 { args.rest.remove(1) } else { return Err("expected a bundle and a file to write".into()) };
    let i = imported(&bundle(&mut args)?)?;
    print!("{}", i.summary);
    save(&i.world, &out)?;
    Ok(ExitCode::SUCCESS)
}

pub fn run(mut args: Args) -> Outcome {
    let (ticks, out) = (args.number("--ticks")?.ok_or("--ticks is missing")?, args.option("--out")?);
    let mut w = load(world_file(&args)?)?;
    let start = Instant::now();
    run_ticks(&mut w, ticks);
    let took = start.elapsed().as_secs_f64();
    println!("tick {}: {:.3} ms per tick, checksum {:016x}", w.now(), took * 1e3 / ticks.max(1) as f64, w.checksum());
    out.map_or(Ok(()), |o| save(&w, &o))?;
    Ok(ExitCode::SUCCESS)
}

pub fn checksum(mut args: Args) -> Outcome {
    let ticks = args.number("--ticks")?.unwrap_or(0);
    let mut w = load(world_file(&args)?)?;
    run_ticks(&mut w, ticks);
    println!("tick {} {:016x}", w.now(), w.checksum());
    Ok(ExitCode::SUCCESS)
}

const STAGE_NAMES: [(Stage, &str); STAGES] = [
    (Stage::Actions, "actions"),
    (Stage::Power, "power"),
    (Stage::Deadlines, "deadlines"),
    (Stage::Belts, "belts"),
    (Stage::Wake, "wake"),
    (Stage::Fluids, "fluids"),
    (Stage::Circuits, "circuits"),
    (Stage::Trains, "trains"),
    (Stage::Robots, "robots"),
    (Stage::Combat, "combat"),
];

pub fn bench(mut args: Args) -> Outcome {
    let ticks = args.number("--ticks")?.ok_or("--ticks is missing")?.max(1) as usize;
    let warm = args.number("--warm")?.unwrap_or(60);
    let mut w = load(world_file(&args)?)?;
    // The first ticks put every machine to work or to sleep.
    run_ticks(&mut w, warm);
    w.set_timing(true);
    // Nanoseconds by stage, and all of them, per tick.
    let mut rows: Vec<[u64; STAGES + 1]> = Vec::with_capacity(ticks);
    let mut before = [0; STAGES];
    let (mut events, mut awake) = (Vec::new(), 0u64);
    for _ in 0..ticks {
        let start = Instant::now();
        w.tick();
        let whole = start.elapsed().as_nanos() as u64;
        let ns = w.stage_times().ns;
        let mut row = [whole; STAGES + 1];
        (0..STAGES).for_each(|k| row[k] = ns[k] - before[k]);
        before = ns;
        rows.push(row);
        w.drain_events(&mut events);
        events.clear();
        awake += surfaces(&w).map(|s| w.belt_net(s).map_or(0, |n| n.stats().awake as u64)).sum::<u64>();
    }
    println!("{:<10} {:>9} {:>9} {:>9} {:>9}  ms", "stage", "best", "median", "mean", "worst");
    let print = |name: &str, k: usize| {
        let mut v: Vec<u64> = rows.iter().map(|r| r[k]).collect();
        v.sort_unstable();
        let ms = |ns: u64| ns as f64 / 1e6;
        if v[v.len() - 1] > 1000 {
            let mean = v.iter().sum::<u64>() as f64 / v.len() as f64 / 1e6;
            println!("{name:<10} {:>9.3} {:>9.3} {mean:>9.3} {:>9.3}", ms(v[0]), ms(v[v.len() / 2]), ms(v[v.len() - 1]));
        }
    };
    STAGE_NAMES.iter().for_each(|(s, name)| print(name, *s as usize));
    print("whole tick", STAGES);
    let (t, n) = (w.stage_times(), ticks as f64);
    println!("per tick: {:.0} timer events, {:.0} wakes, {:.0} deferred", t.events_fired as f64 / n, t.woken as f64 / n, t.deferred as f64 / n);
    let nets: Vec<_> = surfaces(&w).filter_map(|s| w.belt_net(s)).map(|n| n.stats()).collect();
    let sum = |f: fn(&tp_belt::Stats) -> u32| nets.iter().map(f).sum::<u32>();
    println!("lanes: {:.0} awake of {} segments, {} items", awake as f64 / n, sum(|s| s.segments), sum(|s| s.items));
    let heap = w.heap_report();
    let parts: Vec<String> = heap.iter().map(|(p, b)| format!("{p} {:.1}", *b as f64 / 1e6)).collect();
    println!("memory, MB: {} (together {:.1})", parts.join(", "), heap.iter().map(|p| p.1).sum::<usize>() as f64 / 1e6);
    Ok(ExitCode::SUCCESS)
}

pub(crate) fn surfaces(w: &World) -> impl Iterator<Item = SurfaceId> + '_ {
    (0..).map(SurfaceId).take_while(|s| w.surface(*s).is_some())
}

/// Every item in the world by kind: belts, hands and inventories, plus what
/// machines used up, minus what they made. Constant while nothing leaks.
pub(crate) fn ledger(w: &World) -> BTreeMap<ItemId, i64> {
    let mut sum = BTreeMap::new();
    let mut add = |item: ItemId, n: i64| *sum.entry(item).or_insert(0) += n;
    for net in surfaces(w).filter_map(|s| w.belt_net(s)) {
        let lanes = net.segments().flat_map(|s| net.items(s, 0, i32::MAX - 1)).map(|i| i.payload);
        lanes.chain(net.held_items().map(|h| h.1)).for_each(|p| add(p.item(), p.count() as i64));
    }
    for (id, _) in w.entities().iter() {
        if let Some(a) = w.arm(id).filter(|a| a.held.count > 0) {
            add(a.held.item, a.held.count as i64);
        }
        for r in [role::MAIN, role::INPUT, role::OUTPUT, role::FUEL, role::MODULES, role::BURNT, role::TRASH] {
            w.slots(id, r).into_iter().flatten().filter(|s| s.count > 0).for_each(|s| add(s.item, s.count as i64));
        }
    }
    robots::holdings(w, &mut add); // robots
    for row in &w.stats().rows {
        for (i, (made, used)) in row.made.iter().zip(&row.used).enumerate() {
            add(ItemId(i as u16), *used as i64 - *made as i64);
        }
    }
    sum.retain(|_, n| *n != 0);
    sum
}

/// Items whose number differs between two ledgers, by name.
pub(crate) fn changes(names: &tp_import::names::Names, before: &BTreeMap<ItemId, i64>, after: &BTreeMap<ItemId, i64>) -> Vec<String> {
    let untold = untold(names);
    let kinds: BTreeSet<_> = before.keys().chain(after.keys()).filter(|i| !untold.contains(i)).collect();
    let change = |i: &ItemId| after.get(i).unwrap_or(&0) - before.get(i).unwrap_or(&0);
    kinds.into_iter().filter(|i| change(i) != 0).map(|i| format!("{} {:+}", names.items.name(i.0), change(i))).collect()
}
/// Recipes that hand part of an ingredient back keep it out of the
/// statistics, so the ledger cannot follow those items.
fn untold(names: &tp_import::names::Names) -> BTreeSet<ItemId> {
    let recipes = names.protos.recipes.iter().map(|r| r.1);
    recipes
        .flat_map(|r| {
            let used = r.ingredients.iter().filter(|i| i.no_stats > 0).map(|i| i.item);
            used.chain(r.products.iter().filter(|p| p.no_stats > 0).map(|p| p.item))
        })
        .collect()
}

const RUN: u64 = 600;
const EVERY: u64 = 60;

/// Checksums every `EVERY` ticks of a run.
fn trail(w: &mut World, ticks: u64) -> Vec<u64> {
    (0..ticks / EVERY)
        .map(|_| {
            run_ticks(w, EVERY);
            w.checksum()
        })
        .collect()
}

/// Everything that should hold for a world built from this bundle.
pub fn check_world(mut args: Args) -> Outcome {
    let b = bundle(&mut args)?;
    let a = imported(&b)?;
    print!("{}\n{}\n", a.summary, verify(&b, &a).map_err(text)?);
    let mut good = true;
    let mut say = |what: &str, ok: bool| {
        println!("{}  {what}", if ok { "ok  " } else { "FAIL" });
        good &= ok;
    };

    let start = a.world.save();
    let mut one = a.world;
    let mut two = imported(&b)?.world;
    say("two imports are the same world", one.checksum() == two.checksum());
    let before = ledger(&one);
    let first = trail(&mut one, RUN);
    say(&format!("replay: {RUN} ticks twice, equal every {EVERY}"), first == trail(&mut two, RUN));
    drop(two);

    let mut three = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    let half = trail(&mut three, RUN / 2);
    let mut four = World::load(&three.save()).map_err(|e| format!("own snapshot: {e:?}"))?;
    drop(three);
    let rest = trail(&mut four, RUN / 2);
    say("snapshots before and half way change nothing", [half, rest].concat() == first);
    drop(four);

    let after = ledger(&one);
    let names = &b.names;
    let (untold, off) = (untold(names), changes(names, &before, &after));
    let followed = before.keys().filter(|i| !untold.contains(i)).count();
    println!("      {followed} kinds of item followed for {RUN} ticks, {} left out", before.len() - followed);
    say(&format!("items are conserved{}", if off.is_empty() { String::new() } else { format!(", except {}", off.join(", ")) }), off.is_empty());
    drop(one);
    // --- robots ---
    let mut five = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    robots::check(&mut five, names, &mut say);
    // --- rail ---
    let mut six = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    drop(five);
    rail::check(&mut six, &mut say);
    Ok(verdict(good))
}
