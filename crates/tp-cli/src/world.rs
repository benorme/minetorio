//! Commands that build, run and measure a world.

use crate::{combat, rail, robots}; // rail, robots, combat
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
use tp_sim::{Class, World};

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
        // --- combat --- (shot, and used up in repairs)
        .chain(names.protos.combat.ammo_of.keys().copied())
        .chain(names.protos.combat.kits.iter().map(|k| k.item))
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
    // --- fluids ---
    let mut wet = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    let (full, books, then) = (wet.fluid_totals(), fluid_books(&wet), cycles(&wet));
    let edge = run_watched(&mut wet, RUN);
    println!("fluid in units over {RUN} ticks: change, and what the books do not explain");
    for (name, change, gap) in fluid_ledger(&wet, &full, &books, &edge) {
        println!("  {name:<24} {change:>14.1} {gap:>14.1}");
    }
    println!("generators gave {:.1} MJ", edge.given as f64 / 1e12);
    let [all, busy, done] = fluid_crafters(&wet, &then);
    println!("{all} machines with fluid ingredients: {busy} at work after {RUN} ticks, {done} finished two crafts or more");
    println!("power after {RUN} ticks");
    power_lines(&wet).iter().for_each(|l| println!("  {l}"));
    drop(wet);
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
    drop(six);
    // --- combat ---
    let mut seven = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    combat::check(&mut seven, &mut say);
    Ok(verdict(good))
}

// --- power --------------------------------------------------------------------

/// One line per surface: its networks with a load, how well they are served,
/// and by what.
fn power_lines(w: &World) -> Vec<String> {
    use tp_power::Class::Secondary;
    let p = w.grid().power();
    let mw = |uj: u64| uj as f64 * 60.0 / 1e12;
    surfaces(w)
        .map(|s| {
            let name = w.surface_info(s).map_or("?", |i| i.0);
            if w.surface(s).is_some_and(|s| s.has_free_power()) {
                return format!("{name}: free power");
            }
            let nets: Vec<_> = p.networks().filter(|n| p.surface_of(*n) == s && p.demand(*n).iter().sum::<u64>() > 0).collect();
            let served = |n: &tp_power::NetId| p.satisfaction(*n, Secondary) as f64 / tp_sim::CLOCK_ONE as f64;
            let short: Vec<_> = nets.iter().filter(|n| served(n) < 0.9999).collect();
            let sum = |f: fn(&tp_power::Flow) -> u64| mw(nets.iter().map(|n| f(p.flow(*n))).sum());
            let stored: u128 = nets.iter().map(|n| p.stored(*n).0).sum();
            let mut line = format!(
                "{name}: {} networks with a load, {} short; load {:.1} MW, generators {:.1}, solar {:.1}, from cells {:.1}, into cells {:.1}, stored {:.0} MJ",
                nets.len(), short.len(), sum(|f| f.demand.iter().sum()), sum(|f| f.generated), sum(|f| f.solar), sum(|f| f.discharged), sum(|f| f.charged), stored as f64 / 1e12
            );
            for n in short.iter().take(5) {
                let f = p.flow(**n);
                let kinds = |ids: &[tp_power::MemberId]| ids.len();
                line += &format!(
                    "\n    network {}: {:.1} % of {:.2} MW for {} consumers, {} sources giving {:.2} MW",
                    n.0, served(n) * 100.0, mw(f.demand.iter().sum()), kinds(p.consumers(**n)), kinds(p.suppliers(**n)), mw(f.generated + f.solar + f.discharged)
                );
            }
            line
        })
        .collect()
}

pub fn power(mut args: Args) -> Outcome {
    let ticks = args.number("--ticks")?.unwrap_or(1);
    let mut w = load(world_file(&args)?)?;
    run_ticks(&mut w, ticks);
    println!("after {ticks} ticks");
    power_lines(&w).iter().for_each(|l| println!("  {l}"));
    Ok(ExitCode::SUCCESS)
}

// --- fluids -------------------------------------------------------------------

/// Fluid that crossed the edge of what the statistics follow, by machine, in
/// 1/65536 unit over a run.
#[derive(Default)]
struct FluidEdge {
    /// Drawn from the ground by offshore pumps.
    drawn: BTreeMap<FluidId, u64>,
    /// Made by boilers.
    boiled: BTreeMap<FluidId, u64>,
    /// Used by boilers and by generators, worked out from heat, in units.
    spent: BTreeMap<FluidId, f64>,
    /// Energy generators gave, micro-joules.
    given: u64,
}

fn run_watched(w: &mut World, ticks: u64) -> FluidEdge {
    let mut e = FluidEdge::default();
    let protos = w.protos().clone();
    let of = |w: &World, c: Class| -> Vec<EntityId> {
        w.entities().iter().map(|x| x.0).filter(|i| w.entities().locate(*i).is_some_and(|l| l.0 == c)).collect()
    };
    let output = |w: &World, id: EntityId| {
        let p = w.entities().info(id).map(|i| i.proto);
        let boxes = p.map_or(&[][..], |p| &protos.entities[p.idx()].fluid_boxes);
        (boxes.iter().position(|b| b.role == 2), boxes.iter().any(|b| b.role != 2))
    };
    let (pumps, boilers, generators) = (of(w, Class::Pump), of(w, Class::Boiler), of(w, Class::Generator));
    let offshore: Vec<_> = pumps.into_iter().filter(|p| !output(w, *p).1).collect();
    let mut events = Vec::new();
    for _ in 0..ticks {
        w.tick();
        w.drain_events(&mut events);
        events.clear();
        for &p in &offshore {
            if let Some(v) = w.fluid_view(p, 0) {
                *e.drawn.entry(v.fluid).or_default() += w.pump_moved(p).unwrap_or(0);
            }
        }
        for &b in &boilers {
            let made = w.boiler_view(b).map_or(0, |v| v.made);
            if let Some(v) = output(w, b).0.filter(|_| made > 0).and_then(|k| w.fluid_view(b, k)) {
                *e.boiled.entry(v.fluid).or_default() += made;
                let heat = |f: FluidId| protos.fluids[f.idx()].heat_capacity as f64;
                if let Some(from) = w.fluid_view(b, 0).filter(|v| v.fluid.is_some()) {
                    *e.spent.entry(from.fluid).or_default() += made as f64 / 65536.0 * heat(v.fluid) / heat(from.fluid);
                }
            }
        }
        for &g in &generators {
            let given = w.generator_view(g).map_or(0, |v| v.given);
            e.given += given;
            let Some(v) = w.fluid_view(g, 0).filter(|v| given > 0 && v.fluid.is_some()) else { continue };
            let info = w.entities().info(g).expect("a generator");
            let tp_sim::proto::EntityData::Generator { max_temp, effectivity, .. } = &protos.entities[info.proto.idx()].data else { continue };
            let f = &protos.fluids[v.fluid.idx()];
            let warm = (v.temp as f64 / 100.0).min(*max_temp) - f.default_temp;
            *e.spent.entry(v.fluid).or_default() += given as f64 / (f.heat_capacity as f64 * warm * effectivity);
        }
    }
    e
}

/// What each fluid gained or lost that nothing explains, in units, with what the
/// plain bookkeeping says. What boilers and generators use follows from heat;
/// fluid that drills use up is in no book.
fn fluid_ledger(w: &World, before: &[u64], books: &[i128], e: &FluidEdge) -> Vec<(String, f64, f64)> {
    let p = w.protos();
    let now = w.fluid_totals();
    let units = |v: i128| v as f64 / 65536.0;
    let mut rows = vec![];
    for (i, (name, _)) in p.fluids.iter().enumerate() {
        let f = FluidId(i as u16);
        let change = now[i] as i128 - before[i] as i128;
        let known = fluid_books(w)[i] - books[i] + e.drawn.get(&f).copied().unwrap_or(0) as i128 + e.boiled.get(&f).copied().unwrap_or(0) as i128;
        if now[i] > 0 || before[i] > 0 {
            let spent = e.spent.get(&f).copied().unwrap_or(0.0);
            rows.push((name.to_string(), units(change), units(change - known) + spent));
        }
    }
    rows
}
/// Made less used, by the statistics.
fn fluid_books(w: &World) -> Vec<i128> {
    let mut v = vec![0i128; w.protos().fluids.len()];
    for r in &w.stats().rows {
        r.fluid_made.iter().zip(&r.fluid_used).enumerate().for_each(|(i, (m, u))| v[i] += *m as i128 - *u as i128);
    }
    v
}

/// Machines with a fluid recipe: how many there are, are at work, and finished
/// at least two crafts since `then`. Two, because the first may be the one the
/// save caught them in.
fn fluid_crafters(w: &World, then: &BTreeMap<EntityId, u32>) -> [usize; 3] {
    let mut n = [0; 3];
    for (id, _) in w.entities().iter() {
        let Some(v) = w.crafter_view(id) else { continue };
        if w.protos().recipes.get(v.recipe.idx()).is_some_and(|r| !r.fluids_in.is_empty()) {
            n[0] += 1;
            n[1] += (v.state == tp_sim::CrafterState::Crafting) as usize;
            n[2] += then.get(&id).is_some_and(|c| v.cycles.wrapping_sub(*c) >= 2) as usize;
        }
    }
    n
}
fn cycles(w: &World) -> BTreeMap<EntityId, u32> {
    w.entities().iter().filter_map(|(id, _)| Some((id, w.crafter_view(id)?.cycles))).collect()
}
