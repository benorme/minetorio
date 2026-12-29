//! What `check-world` asks of logistic networks.

use crate::world::{changes, ledger, load, run_ticks, world_file};
use crate::{Args, Outcome};
use std::collections::BTreeMap;
use std::process::ExitCode;
use tp_base::*;
use tp_import::names::Names;
use tp_logi::{Key, NetCounts, NetId, RobotId, State};
use tp_sim::action::role;
use tp_sim::proto::EntityData;
use tp_sim::World;

const RUN: u64 = 3600;
/// Ticks for the last robot to arrive.
const PATIENCE: u64 = 10_000;
/// Ticks between looks at the robots.
const LOOK: u64 = 5;

/// Robots themselves, what they carry, and stacks that wait at a site.
pub fn holdings(w: &World, add: &mut impl FnMut(ItemId, i64)) {
    for v in w.robots().robots().filter(|v| v.state != State::Dead) {
        add(World::robot_item(&v).item, 1);
        if v.count > 0 {
            add(v.key.item(), v.count as i64);
        }
    }
    // One built from a ghost is an item less.
    for (_, i) in w.entities().iter() {
        if let Some(m) = w.protos().entities[i.proto.idx()].mined.first() {
            add(m.item, m.min as i64);
        }
    }
    w.loose_items().for_each(|l| add(l.stack.item, l.stack.count as i64));
}

struct Short {
    chest: EntityId,
    net: NetId,
    item: ItemId,
    quality: QualityId,
    want: u64,
    have: u64,
}

fn holds(w: &World, id: EntityId, item: ItemId, q: QualityId) -> u64 {
    let slots = w.slots(id, role::MAIN).into_iter().flatten();
    slots.filter(|s| s.count > 0 && (s.item, s.quality) == (item, q)).map(|s| s.count as u64).sum()
}

fn is_full(w: &World, id: EntityId) -> bool {
    let stack = |s: &tp_sim::Slot| w.protos().items[s.item.idx()].stack_size;
    w.slots(id, role::MAIN).is_some_and(|v| v.iter().all(|s| s.count > 0 && s.count >= stack(s)))
}

/// Requests of chests in a network that are not met by what is there.
fn shortages(w: &World) -> Vec<Short> {
    let mut all = vec![];
    for (id, _) in w.entities().iter() {
        let Some(c) = w.logistic_chest(id).filter(|c| c.network.is_some()) else { continue };
        let mut wants = BTreeMap::<_, u64>::new();
        for s in c.sections.iter().filter(|s| s.active) {
            for f in &s.filters {
                *wants.entry((f.item, f.quality)).or_default() += (f.min as u64 * s.multiplier as u64).div_ceil(65536);
            }
        }
        for ((item, quality), want) in wants {
            let have = holds(w, id, item, quality);
            if have < want {
                all.push(Short { chest: id, net: c.network, item, quality, want, have });
            }
        }
    }
    all
}

/// Robots of one kind in one network at one look.
#[derive(Default)]
struct Flying {
    air: u32,
    loaded: u32,
    empty_battery: u32,
    states: BTreeMap<String, u32>,
}

/// The figures `exporter/mod/lib/robots.lua` takes of the game, taken in the same way.
pub fn watch(mut args: Args) -> Outcome {
    let (ticks, every) = (args.number("--ticks")?.ok_or("--ticks is missing")?, args.number("--every")?.unwrap_or(30).max(1));
    let mut w = load(world_file(&args)?)?;
    let end = w.now() + ticks;
    // By robot: network, and what it carried when last looked at.
    let mut carried: BTreeMap<u32, (NetId, Key, u32)> = BTreeMap::new();
    loop {
        let mut nets: BTreeMap<u32, [Flying; 2]> = BTreeMap::new();
        let mut now = BTreeMap::new();
        for r in w.robots().robots().filter(|r| !matches!(r.state, State::Dead | State::Docked) && r.net.is_some()) {
            let builds = matches!(&w.protos().entities[w.protos().items[World::robot_item(&r).item.idx()].places.idx()].data, EntityData::Robot { r } if r.construction);
            let f = &mut nets.entry(r.net.0).or_default()[builds as usize];
            f.air += 1;
            f.loaded += (r.count > 0) as u32;
            f.empty_battery += (r.energy == 0) as u32;
            *f.states.entry(format!("{:?}{}", r.state, if r.state == State::Flying && r.count > 0 { "Loaded" } else { "" })).or_default() += 1;
            now.insert(r.robot.0, (r.net, r.key, r.count));
        }
        let mut brought: BTreeMap<u32, (u32, u32, BTreeMap<String, [u32; 2]>)> = BTreeMap::new();
        for (id, &(net, key, count)) in carried.iter().filter(|c| c.1 .2 > 0) {
            let left = now.get(id).filter(|n| n.1 == key).map_or(0, |n| n.2);
            if left < count {
                let b = brought.entry(net.0).or_default();
                (b.0, b.1) = (b.0 + 1, b.1 + count - left);
                let of = b.2.entry(w.protos().items.name(key.item().idx()).to_string()).or_default();
                *of = [of[0] + 1, of[1] + count - left];
            }
        }
        for n in w.logistic_networks() {
            let f = nets.remove(&n.id.0).unwrap_or_default();
            let kind = |f: &Flying, c: NetCounts| {
                let states: Vec<_> = f.states.iter().map(|(s, n)| format!("{s:?}:{n}")).collect();
                format!(
                    "{{\"all\":{},\"available\":{},\"air\":{},\"loaded\":{},\"empty_battery\":{},\"orders\":{{{}}}}}",
                    c.total, c.available, f.air, f.loaded, f.empty_battery, states.join(",")
                )
            };
            let (trips, items, by) = brought.remove(&n.id.0).unwrap_or_default();
            let by: Vec<_> = by.iter().map(|(item, [t, n])| format!("{item:?}:[{t},{n}]")).collect();
            println!(
                "{{\"tick\":{},\"force\":{},\"surface\":{:?},\"net\":{},\"cells\":{},\"logistic\":{},\"construction\":{},\"charging\":{},\"to_charge\":{},\"trips\":{trips},\"items\":{items},\"by\":{{{}}}}}",
                w.now(), n.force.0, w.surface_info(n.surface).map_or("", |s| s.0), n.id.0, n.roboports, kind(&f[0], n.logistic), kind(&f[1], n.construction),
                n.logistic.charging + n.construction.charging, n.logistic.waiting + n.construction.waiting, by.join(",")
            );
        }
        carried = now;
        let left = end - w.now();
        if left == 0 {
            return Ok(ExitCode::SUCCESS);
        }
        run_ticks(&mut w, every.min(left));
    }
}

pub fn check(w: &mut World, names: &Names, say: &mut impl FnMut(&str, bool)) {
    w.robots().audit();
    let before = ledger(w);
    let short = shortages(w);
    let (stocked, bare): (Vec<_>, Vec<_>) =
        short.into_iter().partition(|s| w.network_item(s.net, s.item, s.quality).supply > 0);
    // Robots in the air, with what they carry. Few of them dock when they are
    // done, for there is other work; what counts is the errand they came with.
    let mut air: Vec<(RobotId, u32)> =
        w.robots().robots().filter(|v| !matches!(v.state, State::Docked | State::Dead)).map(|v| (v.robot, v.count)).collect();
    let flew = air.len();
    println!("      {flew} robots in the air; {} requests short, {} of them with stock in the network", stocked.len() + bare.len(), stocked.len());
    let made = w.robots().work().assignments;
    let mut look = |w: &mut World| {
        run_ticks(w, LOOK);
        air.retain_mut(|(r, load)| {
            let Some(v) = w.robots().robot(*r) else { return false };
            let before = std::mem::replace(load, v.count);
            v.state != State::Docked && (before == 0 || v.count > 0)
        });
        air.len()
    };
    let mut out = flew;
    for _ in 0..RUN / LOOK {
        out = look(w);
    }
    println!("      {} orders given to robots in {RUN} ticks", w.robots().work().assignments - made);
    let off = changes(names, &before, &ledger(w));
    say(&format!("items are conserved over {RUN} ticks, robots and their cargo included{}", off.iter().map(|o| format!(", {o}")).collect::<String>()), off.is_empty());
    let mut served = [0; 5];
    for s in &stocked {
        let now = holds(w, s.chest, s.item, s.quality);
        let left = w.network_item(s.net, s.item, s.quality).supply;
        let k = if now >= s.want {
            0
        } else if now > s.have || w.robots_due(s.chest, s.item, s.quality).1 > 0 {
            1
        } else if is_full(w, s.chest) {
            2
        } else if left == 0 {
            3
        } else {
            println!("      not served: {now} {} of {} at {:?}, {left} left in the network", names.items.name(s.item.0), s.want, s.chest);
            4
        };
        served[k] += 1;
    }
    let [met, partly, full, gone, not] = served;
    say(
        &format!("short requests with stock: {met} met, {partly} partly, {full} at full chests, {gone} when the stock was gone, {not} not served"),
        not == 0,
    );
    // Some have the whole map to cross.
    let (then, mut ticks) = (out, RUN);
    while out > 0 && ticks < PATIENCE {
        out = look(w);
        ticks += LOOK;
    }
    w.robots().audit();
    // No verdict: over a gap in the network that is wider than a battery lasts,
    // a robot turns back to charge again and again.
    println!("      of {flew} robots in the air, all but {then} brought their cargo or docked in {RUN} ticks, all but {out} in {ticks}");
}
