//! Commands that build, run and measure a world.

use crate::{combat, rail, robots, space};
use crate::{open, text, verdict, Args, Outcome};
use std::collections::{BTreeMap, BTreeSet};
use std::process::ExitCode;
use std::time::Instant;
use tp_base::*;
use tp_import::load::{build, Imported};
use tp_import::verify::verify;
use tp_import::bundle::{At, Global, Record};
use tp_import::Bundle;
use tp_sim::action::role;
use tp_sim::stats::Count;
use tp_sim::timing::{Stage, STAGES};
use tp_sim::{Class, CrafterState, EntityInfo, World, WorldBuilder};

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
pub(crate) fn world_file(args: &Args) -> Result<&str, String> {
    let [path] = &args.rest[..] else { return Err("expected one world file".into()) };
    Ok(path)
}
pub(crate) fn load(path: &str) -> Result<World, String> {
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

/// One of each machine, a few tiles apart, on an empty field that gives power for free.
/// Rails and what runs on them are left out, for they do not stand alone.
pub fn showroom(mut args: Args) -> Outcome {
    let out = if args.rest.len() > 1 { args.rest.remove(1) } else { return Err("expected a bundle and a file to write".into()) };
    let names = bundle(&mut args)?.names;
    let protos = names.protos.clone();
    let force = names.forces.find("player").map_or(ForceId(0), |i| ForceId(i as u8));
    let mut b = WorldBuilder::new(protos.clone(), 7);
    b.default_force(force);
    let s = b.surface("showroom", Pos::from_tile(0, 0), Default::default());
    b.free_power(s);
    let land = protos.tiles.iter().position(|(_, t)| t.ground == 2).ok_or("no tile is grass")?;
    for (cx, cy) in (0..6).flat_map(|x| (0..6).map(move |y| (x, y))) {
        b.tiles(s, cx, cy, &[TileId(land as u16); 1024]);
    }
    let left_out = [Class::Inert, Class::Track, Class::RailSignal, Class::Stock, Class::Wall, Class::Nest, Class::Tree];
    // Each machine gets the recipe with the most parts of those it can make.
    let mut recipes: Vec<_> = protos.recipes.iter().enumerate().map(|(i, (_, r))| (r.ingredients.len(), i)).collect();
    recipes.sort_by_key(|&(parts, i)| (std::cmp::Reverse(parts), i));
    let (mut x, mut y, mut deep, mut n) = (4, 4, 0, 0);
    for (i, (name, p)) in protos.entities.iter().enumerate() {
        let id = EntityProtoId(i as u16);
        if left_out.contains(&protos.class_of(id)) {
            continue;
        }
        let (w, h) = (p.w as i32, p.h as i32);
        if x + w > 186 {
            (x, y, deep) = (4, y + deep + 3, 0);
        }
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        let info = EntityInfo { pos, proto: id, surface: s, dir: Dir(0), quality: protos.plain(), force };
        match b.entity(info) {
            Ok(e) => {
                n += 1;
                if protos.class_of(id) == Class::Crafter {
                    recipes.iter().any(|&(_, r)| b.recipe(e, RecipeId(r as u16), protos.plain()));
                }
            }
            Err(e) => println!("{name}: {e:?}"),
        }
        (x, deep) = (x + w + 3, deep.max(h));
    }
    println!("{n} kinds, down to row {}", y + deep);
    save(&b.finish(), &out)?;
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
    (Stage::Space, "space"),
    (Stage::Statistics, "statistics"),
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
    let (mut pumps, mut shared) = (0u64, 0u64);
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
        let fluid = w.fluid_net().work();
        (pumps, shared) = (pumps + fluid.pumps as u64, shared + fluid.shared as u64);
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
    println!("fluids: {:.0} pumps run, {:.1} machines served in rounds", pumps as f64 / n, shared as f64 / n);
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
    w.lying().for_each(|(_, _, s)| add(s.item, s.count as i64));
    robots::holdings(w, &mut add); // robots
    space::holdings(w, &mut add); // space
    for i in (0..w.protos().items.len() as u16).map(ItemId) {
        add(i, w.stats().used(i) as i64 - w.stats().made(i) as i64);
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
    let checked = verify(&b, &a).map_err(text)?;
    print!("{}\n{checked}\n", a.summary);
    let mut good = true;
    let mut say = |what: &str, ok: bool| {
        println!("{}  {what}", if ok { "ok  " } else { "FAIL" });
        good &= ok;
    };

    let start = a.world.save();
    // --- fluids ---
    let mut wet = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    let (full, books, then) = (wet.fluid_totals(), fluid_books(&wet), cycles(&wet));
    let given = run_watched(&mut wet, RUN);
    println!("fluid in units over {RUN} ticks: change, and what the books do not explain");
    let rows = fluid_ledger(&wet, &full, &books);
    for (name, change, gap) in &rows {
        println!("  {name:<24} {:>14.1} {:>14.4}", *change as f64 / 65536.0, *gap as f64 / 65536.0);
    }
    say("fluids are conserved", rows.iter().all(|r| r.2 == 0));
    println!("generators gave {:.1} MJ", given as f64 / 1e12);
    let [all, busy, done] = fluid_crafters(&wet, &then);
    println!("{all} machines with fluid ingredients: {busy} at work after {RUN} ticks, {done} finished two crafts or more");
    println!("power after {RUN} ticks");
    power_lines(&wet).iter().for_each(|l| println!("  {l}"));
    let empty = checked.different.0.get("beacon modules").map_or(0, |d| d.count);
    say(&format!("beacons have the modules they had: {} with some, {empty} differ", checked.beacons), empty == 0 && checked.beacons > 0);
    let (lines, sources) = against_source(&b, &checked.networks, &wet)?;
    lines.iter().for_each(|l| println!("  {l}"));
    say(&format!("electric networks have the sources they had: {} compared", lines.len() - 1), sources);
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
    // --- space ---
    let mut seven = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    space::check(&mut seven, names, &mut say);
    drop(seven);
    // --- combat ---
    let mut eight = World::load(&start).map_err(|e| format!("own snapshot: {e:?}"))?;
    combat::check(&mut eight, &mut say);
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

/// Each network of the source beside ours: load, and the most its sources can
/// give, in MW. False if one side has sources and the other has not.
fn against_source(b: &Bundle, ours: &BTreeMap<u64, u32>, w: &World) -> Result<(Vec<String>, bool), String> {
    let (p, mut good) = (w.grid().power(), true);
    let mw = |j: f64| j * 60.0 / 1e6;
    let mut lines = vec!["network: load and most supply in MW, in the source and here".to_string()];
    // Switches join networks that the source lists one by one, each with the
    // flow of them all.
    let mut groups: BTreeMap<u64, (tp_import::model::PowerFlow, BTreeSet<u32>)> = BTreeMap::new();
    b.read_global(Global::Electric, &mut |_: &At<'_>, r: &Record<'_>| {
        if let Record::ElectricNetwork(n) = r {
            if let (Some(flow), Some(id)) = (&n.flow, ours.get(&n.id)) {
                groups.entry(n.group).or_insert_with(|| (flow.clone(), BTreeSet::new())).1.insert(*id);
            }
        }
        Ok(())
    })
    .map_err(text)?;
    for (id, (flow, nets)) in &groups {
        if nets.iter().any(|n| w.surface(p.surface_of(tp_power::NetId(*n))).is_some_and(|s| s.has_free_power())) {
            continue;
        }
        let nets = || nets.iter().map(|n| tp_power::NetId(*n));
        let load = nets().map(|n| p.demand(n).iter().sum::<u64>()).sum::<u64>() as f64 / 1e6;
        // Accumulators apart: what they can give depends on their charge.
        let most = nets().map(|n| p.capacity(n) + p.flow(n).solar_available).sum::<u64>() as f64 / 1e6;
        let theirs = (
            flow.primary_demand + flow.secondary_demand + flow.tertiary_demand,
            flow.primary_output + flow.secondary_output + flow.solar_output,
        );
        good &= (most > 0.0) == (theirs.1 > 0.0);
        lines.push(format!("  {id:>6} {:>9.2} {:>9.2}   {:>9.2} {:>9.2}", mw(theirs.0), mw(theirs.1), mw(load), mw(most)));
    }
    good &= groups.len() > 0;
    Ok((lines, good))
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

/// Runs, and adds up what the generators gave.
fn run_watched(w: &mut World, ticks: u64) -> u64 {
    let of = |c: Class| -> Vec<EntityId> {
        w.entities().iter().map(|x| x.0).filter(|i| w.entities().locate(*i).is_some_and(|l| l.0 == c)).collect()
    };
    let generators = of(Class::Generator);
    let mut events = Vec::new();
    let mut given = 0;
    for _ in 0..ticks {
        w.tick();
        w.drain_events(&mut events);
        events.clear();
        given += generators.iter().filter_map(|g| w.generator_view(*g)).map(|v| v.given).sum::<u64>();
    }
    given
}

/// What each fluid gained or lost, and how much of that the statistics do not
/// account for, in 1/65536 unit. What an offshore pump draws counts as made.
fn fluid_ledger(w: &World, before: &[u64], books: &[i128]) -> Vec<(String, i128, i128)> {
    let (now, made) = (w.fluid_totals(), fluid_books(w));
    let row = |(i, (name, _)): (usize, (&str, &tp_sim::proto::FluidProto))| {
        let change = now[i] as i128 - before[i] as i128;
        let known = made[i] - books[i];
        (change != 0 || known != 0).then(|| (name.to_string(), change, change - known))
    };
    w.protos().fluids.iter().enumerate().filter_map(row).collect()
}
/// Made less used, by the statistics.
fn fluid_books(w: &World) -> Vec<i128> {
    let fluids = (0..w.protos().fluids.len() as u16).map(FluidId);
    let s = w.stats();
    fluids.map(|f| s.fluid_made(f) as i128 - s.fluid_used(f) as i128 + s.fluid_aside(f) as i128).collect()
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

/// What every surface made and used so far, and what its machines are at, once
/// every `--every` ticks: one JSON object a line.
pub fn made(mut args: Args) -> Outcome {
    let (ticks, every) = (args.number("--ticks")?.ok_or("--ticks is missing")?, args.number("--every")?.unwrap_or(600).max(1));
    let mut w = load(world_file(&args)?)?;
    loop {
        let p = w.protos().clone();
        let s = w.stats();
        let list = |n: usize, name: &dyn Fn(usize) -> String, of: &dyn Fn(usize) -> u64| {
            let some = (0..n).map(|i| (i, of(i))).filter(|x| x.1 > 0);
            some.map(|(i, n)| format!("{:?}:{n}", name(i))).collect::<Vec<_>>().join(",")
        };
        for (k, r) in s.rows().iter().enumerate().filter(|r| r.1.force.is_some()) {
            let items = |c| list(p.items.len(), &|i| p.items.name(i).to_string(), &|i| s.item_of(k, c, ItemId(i as u16)));
            let fluids = |c| list(p.fluids.len(), &|i| p.fluids.name(i).to_string(), &|i| s.get(k, c, i));
            println!(
                "{{\"tick\":{},\"surface\":{},\"name\":{:?},\"force\":{},\"made\":{{{}}},\"used\":{{{}}},\"fluid_made\":{{{}}},\"fluid_used\":{{{}}}}}",
                w.now(), r.surface.0, w.surface_info(r.surface).map_or("", |s| s.0), r.force.0, items(Count::Made), items(Count::Used), fluids(Count::FluidMade), fluids(Count::FluidUsed)
            );
        }
        let mut states: BTreeMap<(u16, String), u32> = BTreeMap::new();
        for (id, info) in w.entities().iter() {
            let state = if let Some(c) = w.crafter_view(id) {
                format!("{:?}", c.state)
            } else if let Some(d) = w.drill_view(id) {
                format!("{:?}", d.state)
            } else if let Some(l) = w.lab_view(id) {
                format!("{:?}", l.state)
            } else {
                continue;
            };
            *states.entry((info.surface.0, format!("{}|{state}", p.entities.name(info.proto.idx())))).or_default() += 1;
        }
        for s in states.keys().map(|k| k.0).collect::<BTreeSet<_>>() {
            let of: Vec<_> = states.iter().filter(|x| x.0.0 == s).map(|(k, n)| format!("{:?}:{n}", k.1)).collect();
            println!("{{\"tick\":{},\"surface\":{s},\"states\":{{{}}}}}", w.now(), of.join(","));
        }
        if w.now() >= ticks {
            return Ok(ExitCode::SUCCESS);
        }
        let to = (w.now() + every).min(ticks);
        let left = to - w.now();
        if to == ticks && every >= STILL && left >= STILL {
            run_ticks(&mut w, left - STILL);
            stuck_arms(&mut w);
        } else {
            run_ticks(&mut w, left);
        }
    }
}

/// Ticks an arm stands with the same in its hand before it counts as stuck.
const STILL: u64 = 1_800;

/// Run that long and name every arm that did nothing in it but hold something for
/// a machine that is not full of its own product. The real game has none of them:
/// of some 6,000 arms that stand loaded so long, those at machines all wait for a
/// full output. Such an arm keeps its machine from ever getting anything else.
fn stuck_arms(w: &mut World) {
    let hand = |w: &World, id| w.arm_brief(id).filter(|a| a.1.count > 0).map(|a| (a.0, a.1));
    let mut still: Vec<_> = w.entities().iter().filter_map(|(id, _)| Some((id, hand(w, id)?))).collect();
    for _ in 0..STILL / 60 {
        run_ticks(w, 60);
        still.retain(|(id, was)| hand(w, *id).as_ref() == Some(was));
    }
    let p = w.protos().clone();
    let mut found: BTreeMap<u16, Vec<String>> = BTreeMap::new();
    for (id, (_, held)) in still {
        let Some(to) = w.arm_feeds(id) else { continue };
        let (Some(c), Some(at)) = (w.crafter_view(to), w.entities().info(to)) else { continue };
        let idle = matches!(c.state, CrafterState::OutputFull | CrafterState::NoPower | CrafterState::NoRecipe);
        if !idle && !w.crafter_is_backed_up(to) {
            let (x, y) = (at.pos.x as f64 / 256.0, at.pos.y as f64 / 256.0);
            let what = format!("{} at {x},{y}: {:?}, the arm holds {} {}", p.entities.name(at.proto.idx()), c.state, held.count, p.items.name(held.item.idx()));
            found.entry(at.surface.0).or_default().push(format!("{what:?}"));
        }
    }
    for (s, which) in found {
        let name = w.surface_info(SurfaceId(s)).map_or("", |s| s.0);
        println!("{{\"tick\":{},\"surface\":{s},\"name\":{name:?},\"stuck\":[{}]}}", w.now(), which.join(","));
    }
}

/// Asks a world's statistics. Questions are words such as `kind=items span=1h`; each
/// `kind` begins a new one. See [`tp_sim::stats::text`].
pub fn stats(mut args: Args) -> Outcome {
    let ticks = args.number("--ticks")?.unwrap_or(0);
    let json = args.rest.iter().position(|a| a == "--json").map(|i| args.rest.remove(i)).is_some();
    let words: Vec<String> = args.rest.iter().position(|a| a.contains('=')).map_or(vec![], |i| args.rest.split_off(i));
    let mut w = load(world_file(&args)?)?;
    let mut questions: Vec<String> = Vec::new();
    for word in words {
        match questions.last_mut() {
            Some(q) if !word.starts_with("kind=") => *q += &format!("&{word}"),
            _ => questions.push(word),
        }
    }
    if questions.is_empty() {
        questions = ["kind=items&top=25", "kind=power&top=15", "kind=idle&top=25"].map(String::from).to_vec();
    }
    // A slip of the pen should not cost the whole run.
    let asked = questions.iter().map(|q| w.read_question(q)).collect::<Result<Vec<_>, _>>()?;
    run_ticks(&mut w, ticks);
    for a in asked {
        let told = w.tell(a);
        println!("{}", if json { told.json(w.protos()) } else { told.table(w.protos()) });
    }
    Ok(ExitCode::SUCCESS)
}
