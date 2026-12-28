//! What `check-world` asks of logistic networks.

use crate::world::{changes, ledger, run_ticks};
use std::collections::BTreeMap;
use tp_base::*;
use tp_import::names::Names;
use tp_logi::{NetId, RobotId, State};
use tp_sim::action::role;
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
