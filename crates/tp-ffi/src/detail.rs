//! `tp_query_entity` for the real world: head, inventories, facts.

use crate::encode::*;
use crate::layout::*;
use std::collections::BTreeMap;
use tp_base::*;
use tp_sim::proto::{EnergySource, EntityData, BP};
use tp_sim::surface::TileRect;
use tp_sim::*;

fn energy(d: &EntityData) -> Option<&EnergySource> {
    match d {
        EntityData::Crafter { c } => Some(&c.source),
        EntityData::Inserter { source, .. }
        | EntityData::Drill { source, .. }
        | EntityData::Generator { source, .. }
        | EntityData::Boiler { source, .. }
        | EntityData::Reactor { source, .. }
        | EntityData::Lab { source, .. }
        | EntityData::Beacon { source, .. }
        | EntityData::Device { source, .. }
        | EntityData::Pump { source, .. } => Some(source),
        EntityData::Roboport { r } => Some(&r.source),
        EntityData::Turret { source, .. } | EntityData::Radar { source, .. } => Some(source), // combat
        EntityData::Collector { c } => Some(&c.source), // space
        _ => None,
    }
}

/// `STATUS_*` of a machine from its class's own state.
pub fn status(class: Class, state: u8, electric: bool, step: u64) -> u8 {
    let s = match (class, state) {
        (Class::Crafter, STATE_NO_RECIPE) | (Class::Drill, DRILL_NO_ORE) | (Class::Lab, LAB_NO_RESEARCH) => STATUS_NO_TASK,
        (Class::Crafter, STATE_WAITING) | (Class::Lab, LAB_WAIT_PACKS) | (Class::Inserter, ARM_AT_PICKUP) => STATUS_WAIT_INPUT,
        (Class::Crafter, STATE_OUTPUT_FULL) | (Class::Drill, DRILL_OUTPUT_FULL) | (Class::Inserter, ARM_AT_DROP) => STATUS_WAIT_OUTPUT,
        (Class::Crafter, STATE_NO_FUEL) | (Class::Drill, DRILL_NO_FUEL) => STATUS_NO_FUEL,
        // --- fluids ---
        (Class::Drill, DRILL_NO_FLUID) | (Class::Boiler, BOILER_NO_INPUT) => STATUS_WAIT_INPUT,
        (Class::Boiler, BOILER_OUTPUT_FULL) => STATUS_WAIT_OUTPUT,
        (Class::Boiler, BOILER_NO_HEAT) | (Class::Reactor, 0) => STATUS_NO_FUEL,
        (Class::Boiler | Class::Reactor, _) | (Class::Pump | Class::Generator, 1..) => STATUS_WORKING,
        (Class::Thruster | Class::Collector, 1..) => STATUS_WORKING, // space
        (Class::Crafter | Class::Drill | Class::Lab | Class::Inserter, _) => STATUS_WORKING,
        _ => STATUS_NONE,
    };
    match s {
        STATUS_NONE => s,
        _ if electric && step == 0 => STATUS_NO_POWER,
        STATUS_WORKING if electric && step < CLOCK_ONE => STATUS_LOW_POWER,
        _ => s,
    }
}

/// Offsets of a prototype are for one facing north.
fn turned(p: Pos, d: Dir) -> Pos {
    match d.0 / 4 {
        0 => p,
        1 => Pos::new(-p.y, p.x),
        2 => Pos::new(-p.x, -p.y),
        _ => Pos::new(p.y, -p.x),
    }
}

struct Inventory {
    role: u8,
    flags: u8,
    bar: u16,
    slots: Vec<(ItemStack, ItemId)>,
}

impl Inventory {
    fn view(role: u8, slots: impl IntoIterator<Item = ItemStack>) -> Inventory {
        let slots: Vec<_> = slots.into_iter().map(|s| (s, ItemId::NONE)).collect();
        Inventory { role, flags: INV_READ_ONLY, bar: slots.len() as u16, slots }
    }
}

#[derive(Default)]
struct Facts(Vec<(u16, u8, i64)>);

impl Facts {
    fn add(&mut self, key: u16, unit: u8, v: i64) {
        self.0.push((key, unit, v));
    }
    fn big(&mut self, key: u16, unit: u8, v: u128) {
        self.add(key, unit, v.min(i64::MAX as u128) as i64);
    }
    fn entity(&mut self, key: u16, e: Option<EntityId>) {
        self.add(key, UNIT_ENTITY, e.map_or(-1, |e| e.0 as i64));
    }
    /// An entity, x and z under three keys in a row.
    fn point(&mut self, key: u16, w: &World, s: SurfaceId, p: Pos) {
        let (x, y) = p.tile();
        self.entity(key, w.entity_at(s, x, y));
        self.add(key + 1, UNIT_POSITION, p.x as i64);
        self.add(key + 2, UNIT_POSITION, p.y as i64);
    }
}

/// Items of a belt piece by lane, summed by kind.
fn lanes(w: &World, info: &EntityInfo, bend: u16, tile: TileRect, splitter: bool) -> Vec<BTreeMap<(u16, u8), u32>> {
    let mut lanes = vec![BTreeMap::new(); if splitter { 4 } else { 2 }];
    let ((dx, dy), (rx, ry)) = (info.dir.step(), info.dir.rotated(4).step());
    w.visit_belt_items(info.surface, tile, |it| {
        let (x, y) = (it.pos.x - info.pos.x, it.pos.y - info.pos.y);
        let (along, right) = (x * dx + y * dy, x * rx + y * ry);
        let half = FX / 2;
        // On a bend the corner it turns around is on the left or the right.
        let around = |side: i32| {
            let (a, r) = ((along - half) as i64, (right - side * half) as i64);
            a * a + r * r > (half as i64).pow(2)
        };
        let k = match bend {
            SHAPE_BELT_LEFT => around(-1) as usize,
            SHAPE_BELT_RIGHT => !around(1) as usize,
            _ if splitter => {
                let side = (right >= 0) as usize;
                side * 2 + (right - (side as i32 * FX - half) >= 0) as usize
            }
            _ => (right >= 0) as usize,
        };
        *lanes[k].entry((it.payload.item().0, it.payload.quality().0)).or_default() += it.payload.count() as u32;
    });
    lanes
}

pub fn detail(w: &World, e: &Static, info: &EntityInfo) -> Vec<u8> {
    let id = EntityId(e.id);
    let class = w.entities().locate(id).expect("the caller found it").0;
    let proto = &w.protos().entities[info.proto.idx()];
    let mut d = Detail::idle(info.surface.0, class as u8);
    let mut facts = Facts::default();
    d.force = info.force.0;
    d.energy = energy(&proto.data).map_or(ENERGY_VOID, |s| s.kind);
    if d.energy == ENERGY_ELECTRIC {
        d.draw = w.draw_of(id);
    }

    let mut invs: Vec<Inventory> = (0..ROLE_HAND)
        .chain([ROLE_TRASH, ROLE_AMMO, ROLE_CARGO])
        .filter_map(|role| {
            let slots = w.slots(id, role)?;
            let settings = matches!(class, Class::Chest | Class::Stock) && role == ROLE_MAIN;
            let filter = |i: usize| if settings { w.filter(id, role, i as u16) } else { ItemId::NONE };
            Some(Inventory {
                role,
                flags: if settings { INV_SETTINGS } else { 0 },
                bar: w.bar(id, role).unwrap_or(slots.len() as u16),
                slots: slots.iter().enumerate().map(|(i, s)| (s.stack(), filter(i))).collect(),
            })
        })
        .collect();

    facts.add(FACT_TICK, UNIT_TICKS, w.now() as i64);
    let mut richer = 0;
    if let Some(c) = w.crafter_view(id) {
        richer = c.bonus;
        d.recipe = c.recipe.0;
        d.recipe_quality = c.quality.0;
        d.bonus_progress = c.bonus_progress as u16;
        d.cycles = c.cycles;
        d.craft_len = c.craft_len;
        if d.energy == ENERGY_BURNER {
            facts.big(FACT_FUEL_ENERGY, UNIT_MICROJOULE, c.fuel_energy as u128);
            facts.big(FACT_CRAFT_ENERGY, UNIT_MICROJOULE, c.craft_energy as u128);
        }
        if let (Some(have), Some(r)) = (w.fluid_amounts(id), w.protos().recipes.get(c.recipe.idx())) {
            let ins = r.fluids_in.iter().map(|f| (FACT_FLUID_IN, f.fluid));
            let outs = r.fluids_out.iter().map(|f| (FACT_FLUID_OUT, f.fluid));
            for ((key, fluid), &n) in ins.chain(outs).zip(have) {
                facts.add(key, UNIT_FLUID, fluid.0 as i64);
                facts.big(FACT_FLUID_AMOUNT, UNIT_FLUID_AMOUNT, n as u128);
            }
        }
    }
    if let Some(a) = w.anim(id) {
        d.state = a.state;
        d.progress = a.progress.min(0xFFFF) as u16;
    }

    match &proto.data {
        EntityData::Inserter { pickup, drop, filter_slots, .. } => {
            let pose = w.arm(id).expect("an inserter has an arm");
            let (from, to) = (turned(*pickup, info.dir), turned(*drop, info.dir));
            d.state = pose.state as u8;
            d.progress = match pose.state {
                ArmState::ToDrop | ArmState::ToPickup => w.arm_progress(id).map_or(0, |p| p.min(0xFFFF) as u16),
                ArmState::AtPickup | ArmState::AtDrop => 0,
            };
            if let Some((limit, leave, lanes)) = w.arm_settings(id) {
                facts.add(FACT_HAND_LIMIT, UNIT_COUNT, limit as i64);
                facts.add(FACT_LEAVE_LISTED, UNIT_COUNT, leave as i64);
                facts.add(FACT_LANES, UNIT_COUNT, lanes as i64);
                facts.add(FACT_HAND_MOST, UNIT_COUNT, w.arm_most(id).unwrap_or(1) as i64);
                facts.add(FACT_FILTERING, UNIT_COUNT, w.arm_filtering(id) as i64);
            }
            invs.push(Inventory::view(ROLE_HAND, [pose.held]));
            if *filter_slots > 0 {
                let slots = (0..*filter_slots).map(|i| (ItemStack::EMPTY, w.filter(id, ROLE_MAIN, i))).collect();
                invs.push(Inventory { role: ROLE_MAIN, flags: INV_SETTINGS | INV_READ_ONLY | INV_FILTERS, bar: *filter_slots, slots });
            }
            let at = |p: Pos| Pos::new(info.pos.x + p.x, info.pos.y + p.y);
            facts.point(FACT_PICKUP_ENTITY, w, info.surface, at(from));
            facts.point(FACT_DROP_ENTITY, w, info.surface, at(to));
            let (ticks, size) = w.arm_numbers(id).expect("an inserter has an arm");
            facts.add(FACT_HAND_SIZE, UNIT_COUNT, size as i64);
            facts.add(FACT_SWING_TICKS, UNIT_TICKS, ticks as i64);
            if let Some(heat) = w.arm_heat(id) {
                facts.big(FACT_FUEL_ENERGY, UNIT_MICROJOULE, heat as u128);
            }
        }
        EntityData::Drill { drop, radius, categories, .. } => {
            let v = w.drill_view(id).expect("a drill has a view");
            d.bonus_progress = v.bonus_progress as u16;
            d.craft_len = v.dig_len;
            richer = v.bonus;
            // One that yields only fluid has no drop point.
            if *drop != Pos::default() {
                let to = turned(*drop, info.dir);
                facts.point(FACT_DROP_ENTITY, w, info.surface, Pos::new(info.pos.x + to.x, info.pos.y + to.y));
            }
            facts.add(FACT_ORE, UNIT_RESOURCE, if v.ore.is_some() { v.ore.0 as i64 } else { -1 });
            let s = w.surface(info.surface).expect("the entity stands on it");
            let span = |c: i32| (c - radius).div_euclid(FX)..=(c + radius - 1).div_euclid(FX);
            let tiles = span(info.pos.y).flat_map(|y| span(info.pos.x).map(move |x| (x, y)));
            let mine = |k: ResourceId| w.protos().resources[k.idx()].categories & categories != 0;
            let mut left: Vec<(ResourceId, u128)> = vec![];
            for (kind, n) in tiles.filter_map(|(x, y)| s.ore(x, y)).filter(|o| mine(o.0)) {
                match left.iter_mut().find(|l| l.0 == kind) {
                    Some(l) => l.1 += n as u128,
                    None => left.push((kind, n as u128)),
                }
            }
            left.sort();
            facts.big(FACT_ORE_LEFT, UNIT_COUNT, left.iter().map(|l| l.1).sum());
            for (kind, n) in left {
                facts.add(FACT_ORE_KIND, UNIT_RESOURCE, kind.0 as i64);
                facts.big(FACT_ORE_KIND_LEFT, UNIT_COUNT, n);
            }
        }
        EntityData::Lab { .. } => {
            d.craft_len = w.lab_view(id).map_or(0, |v| v.unit_len);
            let now = w.research_progress(info.force);
            facts.add(FACT_RESEARCH, UNIT_TECH, now.map_or(-1, |n| n.0 .0 as i64));
            facts.add(FACT_RESEARCH_PROGRESS, UNIT_FRACTION, now.map_or(0, |n| n.1 as i64));
        }
        EntityData::Belt { speed, kind, .. } => {
            let tile = TileRect::footprint(e.pos, e.size);
            let lanes = lanes(w, info, e.shape & !SHAPE_STOPPED, tile, *kind == BELT_SPLITTER);
            facts.add(FACT_BELT_ITEMS, UNIT_COUNT, lanes.iter().flat_map(|l| l.values()).map(|&n| n as i64).sum());
            facts.add(FACT_BELT_SPEED, UNIT_COUNT, *speed as i64);
            if let Some(c) = w.splitter_config(id) {
                let side = |s: Option<u8>| s.map_or(2, |s| s as i64);
                facts.add(FACT_IN_SIDE, UNIT_COUNT, side(c.in_prio));
                facts.add(FACT_OUT_SIDE, UNIT_COUNT, side(c.out_prio));
                facts.add(FACT_SPLIT_FILTER, UNIT_ITEM, c.filter.map_or(-1, |f| (f.0 & 0xFFFF) as i64));
            }
            if class == Class::Loader {
                facts.entity(FACT_STORE, w.loader_store(id));
            }
            for (k, lane) in lanes.into_iter().enumerate() {
                let stack = |(&(item, q), &count): (&(u16, u8), &u32)| ItemStack { item: ItemId(item), quality: QualityId(q), count };
                invs.push(Inventory::view(ROLE_LANE + k as u8, lane.iter().map(stack)));
            }
        }
        EntityData::Accumulator { capacity, .. } => {
            facts.big(FACT_CHARGE, UNIT_MICROJOULE, w.accumulator_charge(id).unwrap_or(0) as u128);
            facts.big(FACT_CHARGE_CAPACITY, UNIT_MICROJOULE, *capacity as u128);
        }
        EntityData::Pump { .. } => {
            facts.big(FACT_PUMP_FLOW, UNIT_FLUID_AMOUNT, w.pump_moved(id).unwrap_or(0) as u128 * TICKS_PER_SECOND as u128);
            if let Some(f) = w.pump_filter(id) {
                facts.add(FACT_PUMP_FILTER, UNIT_FLUID, if f.is_some() { f.0 as i64 } else { -1 });
            }
        }
        EntityData::Boiler { .. } => {
            let v = w.boiler_view(id).expect("a boiler has a view");
            facts.big(FACT_FUEL_ENERGY, UNIT_MICROJOULE, v.fuel_energy as u128);
            facts.big(FACT_MADE, UNIT_FLUID_AMOUNT, v.made as u128 * TICKS_PER_SECOND as u128);
        }
        EntityData::Generator { .. } if class == Class::Generator => {
            let v = w.generator_view(id).expect("a generator has a view");
            facts.big(FACT_OFFERED, UNIT_POWER, v.offered as u128);
        }
        EntityData::Reactor { .. } => {
            let v = w.reactor_view(id).expect("a reactor has a view");
            d.progress = v.progress.min(0xFFFF) as u16;
            facts.add(FACT_BURNING, UNIT_ITEM, if v.burning.is_some() { v.burning.0 as i64 } else { -1 });
            facts.add(FACT_NEIGHBOURS, UNIT_COUNT, v.neighbours as i64);
            facts.big(FACT_HEAT_OUTPUT, UNIT_POWER, v.output as u128);
        }
        EntityData::Turret { .. } => {
            let v = w.turret_view(id).expect("a turret has a view");
            facts.add(FACT_KILLS, UNIT_COUNT, v.kills as i64);
            facts.big(FACT_DAMAGE_DEALT, UNIT_DAMAGE, v.dealt as u128);
        }
        EntityData::Pole { .. } => w.wires(id).for_each(|p| facts.entity(FACT_WIRE, Some(p))),
        _ => {}
    }

    if richer > 0 {
        facts.big(FACT_PRODUCTIVITY, UNIT_FRACTION, (richer as u128 * 65536).div_ceil(BP as u128));
    }
    if let Some(t) = w.heat_temp(id) {
        facts.add(FACT_TEMPERATURE, UNIT_TEMPERATURE, t as i64);
    }
    if let Some(v) = w.roboport_view(id) {
        invs.push(Inventory { role: ROLE_ROBOTS, flags: 0, bar: v.robots.len() as u16, slots: v.robots.iter().map(|s| (*s, ItemId::NONE)).collect() });
    }
    if let Some(uj) = w.produced(id) {
        facts.big(FACT_PRODUCED, UNIT_POWER, uj as u128);
    }
    let power = w.grid().power();
    for n in w.networks_of(id) {
        let f = power.flow(n);
        let sum = |v: &[u64]| v.iter().map(|&x| x as u128).sum::<u128>();
        let (stored, capacity) = power.stored(n);
        let (want, got) = (sum(&f.demand), sum(&f.delivered));
        facts.add(FACT_NETWORK, UNIT_NETWORK, n.0 as i64);
        facts.big(FACT_NET_SATISFACTION, UNIT_FRACTION, (got << 16).checked_div(want).map_or(65536, |v| v.min(65536)));
        facts.big(FACT_NET_DEMAND, UNIT_POWER, want);
        facts.big(FACT_NET_SUPPLY, UNIT_POWER, sum(&[f.solar, f.generated, f.discharged]));
        facts.big(FACT_NET_STORED, UNIT_MICROJOULE, stored);
        facts.big(FACT_NET_CAPACITY, UNIT_MICROJOULE, capacity);
    }

    let step = w.clock_of(id).map_or(CLOCK_ONE, |c| w.clock_step(c));
    d.clock_rate = (step.min(CLOCK_ONE) * 0xFFFF / CLOCK_ONE) as u16;
    d.status = if w.arm_is_dry(id) { STATUS_NO_FUEL } else { status(class, d.state, d.energy == ENERGY_ELECTRIC, step) };

    let mut out = Writer::default();
    d.put(&mut out, e, invs.len() as u8);
    for i in invs {
        out.u8(i.role);
        out.u8(i.flags);
        out.u16(i.bar);
        out.u16(i.slots.len() as u16);
        for (s, filter) in i.slots {
            out.u16(s.item.0);
            out.u8(s.quality.0);
            out.u8(0);
            out.u32(s.count);
            out.u16(filter.0);
        }
    }
    out.u16(facts.0.len() as u16);
    for (key, unit, v) in facts.0 {
        out.u16(key);
        out.u8(unit);
        out.u8(0);
        out.i64(v);
    }
    crate::parts::put(w, id, info, class, &mut out);
    out.buf
}
