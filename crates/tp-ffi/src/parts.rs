//! The tail of `tp_query_entity`: settings and state too rich for a fact. Each
//! part is self-contained and carries its length, so a reader skips what it does
//! not know. What an action can set is written exactly as the action carries it.

use crate::layout::*;
use tp_base::*;
use tp_circuit::{Sel, Wire};
use tp_logi::NetId;
use tp_sim::proto::EntityData;
use tp_sim::snap::Snap;
use tp_sim::surface::TileRect;
use tp_sim::*;

#[derive(Default)]
struct Parts {
    n: u16,
    out: Writer,
}

impl Parts {
    fn add(&mut self, tag: u16, f: impl FnOnce(&mut Writer)) {
        self.out.u16(tag);
        let at = self.out.buf.len();
        self.out.u32(0);
        f(&mut self.out);
        let len = (self.out.buf.len() - at - 4) as u32;
        self.out.buf[at..at + 4].copy_from_slice(&len.to_le_bytes());
        self.n += 1;
    }
}

/// A count, then the rows, for lists whose length is known only at the end.
fn list(w: &mut Writer, f: impl FnOnce(&mut Writer) -> u32) {
    let at = w.buf.len();
    w.u32(0);
    let n = f(w);
    w.buf[at..at + 4].copy_from_slice(&n.to_le_bytes());
}

fn network(w: &World, n: NetId, out: &mut Writer) {
    let v = w.logistic_networks().find(|v| v.id == n).expect("the network of an entity");
    out.u32(n.0 as u32);
    out.u32(v.roboports);
    for c in [v.logistic, v.construction] {
        [c.total, c.docked, c.available, c.charging, c.waiting].iter().for_each(|v| out.u32(*v));
    }
    let items = w.network_items(n);
    out.u32(items.len() as u32);
    for (k, t) in items {
        out.u16(k.item().0);
        out.u8(k.quality().0);
        out.u64(t.supply);
        out.u64(t.demand);
    }
}

fn research(w: &World, f: &Force, p: &mut Parts) {
    p.add(PART_RESEARCH, |o| {
        f.current.put(o);
        f.queue.put(o);
        o.u32(f.levels.len() as u32);
        for (t, (&level, &done)) in f.levels.iter().zip(&f.done).enumerate() {
            let units = &w.protos().techs[t].units;
            let k = (level as usize).min(units.len().saturating_sub(1));
            let goal = units.get(k).copied().unwrap_or(1).max(1);
            o.u32(level);
            o.u64(goal);
            o.u32(((done as u128 * 65536) / (goal as u128 * tp_sim::force::UNIT as u128)) as u32);
        }
    });
}

/// The answer of `tp_query_force`. False if there is no such force.
pub fn force(w: &World, id: ForceId, out: &mut Writer) -> bool {
    let Some(f) = w.force(id) else { return false };
    let mut p = Parts::default();
    research(w, f, &mut p);
    p.add(PART_RECIPES, |o| {
        let all = w.protos().recipes.iter().enumerate().filter(|(_, (_, r))| r.by_hand && !r.hidden);
        let open: Vec<_> = all.map(|(i, _)| RecipeId(i as u16)).filter(|r| w.recipe_open(id, *r)).collect();
        o.u32(open.len() as u32);
        open.iter().for_each(|r| o.u16(r.0));
    });
    out.u16(p.n);
    out.buf.extend_from_slice(&p.out.buf);
    true
}

pub fn put(w: &World, id: EntityId, info: &EntityInfo, class: Class, out: &mut Writer) {
    let mut p = Parts::default();
    let data = &w.protos().entities[info.proto.idx()].data;

    // Circuits.
    if let Some(params) = w.combinator(id) {
        p.add(PART_COMBINATOR, |o| {
            params.put(o);
            w.combinator_output(id).map(|v| v.to_vec()).unwrap_or_default().put(o);
        });
    } else if let Some(c) = w.control(id) {
        p.add(PART_CONTROL, |o| {
            o.bool(w.circuit_enabled(id));
            c.put(o);
        });
    }
    let nets = [0u8, 1].into_iter().flat_map(|side| [(side, Wire::Red), (side, Wire::Green)]);
    let nets: Vec<_> = nets.filter_map(|(side, c)| Some((side, c, w.signal_network((id, side), c)?))).collect();
    if !nets.is_empty() {
        p.add(PART_SIGNALS, |o| {
            o.u32(nets.len() as u32);
            for (side, colour, net) in nets {
                o.u8(side);
                o.u8(colour as u8);
                o.u32(net.0);
                let sel = Sel::new(colour == Wire::Red, colour == Wire::Green);
                w.signals_at((id, side), sel).collect::<Vec<_>>().put(o);
            }
        });
    }
    if let (EntityData::Device { kind, .. }, Some(s)) = (data, w.device_settings(id)) {
        p.add(PART_DEVICE, |o| {
            o.u8(*kind);
            s.put(o);
            // Lamp colour, or whether a switch is closed or a speaker plays.
            o.u32(w.lamp(id).unwrap_or(u32::MAX));
            o.bool(w.switch_closed(id).unwrap_or_else(|| w.speaker_playing(id)));
        });
    }

    // Fluids.
    let boxes: Vec<_> = (0..w.fluid_boxes(id)).filter_map(|b| Some((b, w.fluid_view(id, b)?))).collect();
    if !boxes.is_empty() {
        p.add(PART_FLUIDS, |o| {
            o.u32(boxes.len() as u32);
            for (b, f) in boxes {
                // Those its recipe has no use for are left out, so each has its number.
                o.u8(b as u8);
                o.u16(f.fluid.0);
                o.u16(f.filter.0);
                [f.amount, f.capacity, f.total, f.total_capacity].iter().for_each(|v| o.u64(*v));
                o.i32(f.temp);
                o.bool(f.over_extent);
            }
        });
    }

    // Robots.
    if let Some(c) = w.logistic_chest(id) {
        p.add(PART_LOGISTIC_CHEST, |o| {
            o.u8(c.mode as u8);
            c.sections.to_vec().put(o);
            c.rules.put(o);
            c.filter.0.put(o);
            c.filter.1.put(o);
        });
    }
    if let Some(r) = w.roboport_view(id) {
        p.add(PART_ROBOPORT, |o| {
            [r.docked[0], r.docked[1], r.charging, r.waiting, r.power].iter().for_each(|v| o.u32(*v));
            o.u64(r.draw);
            o.i32(r.logistic_radius);
            o.i32(r.construction_radius);
        });
    }
    if let Some(n) = w.logistic_network_of(id) {
        p.add(PART_LOGISTIC_NETWORK, |o| network(w, n, o));
    }

    // Rail.
    if let Some(s) = w.stop_view(id) {
        p.add(PART_STOP, |o| {
            s.name.to_string().put(o);
            o.u32(s.limit);
            o.u8(s.priority);
            o.bool(s.enabled);
            o.u32(s.trains);
            o.u32(s.rail.map_or(u32::MAX, |r| r.0 .0));
            o.u32(w.colour(id).unwrap_or(NO_COLOUR));
        });
    }
    if let Some((block, occupied, claimed)) = w.signal_block(id) {
        p.add(PART_RAIL_SIGNAL, |o| {
            o.u8(w.signal_state(id).map_or(0, |s| s as u8));
            o.u32(block);
            o.bool(occupied);
            o.u32(claimed.0);
        });
    }
    if let (Some(t), Some(s)) = (w.train_view(id), w.train_schedule(id)) {
        p.add(PART_TRAIN, |o| {
            o.u8(t.state as u8);
            o.bool(t.manual);
            o.i32(t.speed);
            o.u32(t.current);
            o.u32(t.stop.0);
            t.cars.to_vec().put(o);
            s.put(o);
        });
        p.add(PART_STATIONS, |o| w.stop_names(info.surface).put(o));
    }
    if let EntityData::Stock { s } = data {
        p.add(PART_CARRIAGE, |o| {
            o.u8(s.kind);
            let (burning, heat) = w.engine_fuel(id).unwrap_or((ItemId::NONE, 0));
            o.u16(burning.0);
            o.u64(heat);
            let (fluid, amount) = w.wagon_fluid(id).unwrap_or((FluidId::NONE, 0));
            o.u16(fluid.0);
            o.u64(amount);
            o.u64(s.capacity);
            o.u32(w.colour(id).unwrap_or(NO_COLOUR));
        });
    }

    // Research, on whatever does it.
    if class == Class::Lab {
        if let Some(f) = w.force(info.force) {
            research(w, f, &mut p);
        }
    }

    if let EntityData::Beacon { supply, .. } = data {
        p.add(PART_BEACON, |o| {
            o.bool(w.beacon_view(id).is_some_and(|b| b.0));
            let r = TileRect::footprint(info.pos, w.protos().entities[info.proto.idx()].size(info.dir)).grown(supply / FX);
            list(o, |o| {
                let mut n = 0;
                w.visit_entities(info.surface, r, |e, _| {
                    if w.beacons_on(e).is_some_and(|b| b.0.contains(&id)) {
                        o.u32(e.0);
                        n += 1;
                    }
                });
                n
            });
        });
    }

    if let Some(s) = w.silo_view(id) {
        p.add(PART_SILO, |o| {
            o.u8(s.rocket);
            [s.ready_in, s.parts, s.need].iter().for_each(|v| o.u32(*v));
            o.bool(s.automatic);
            let nothing = s.task == tp_space::Key::NONE;
            o.u16(if nothing { ItemId::NONE.0 } else { s.task.item().0 });
            o.u8(if nothing { QualityId::NONE.0 } else { s.task.quality().0 });
            list(o, |o| {
                let mut n = 0;
                for v in w.platforms().filter(|v| v.view.force == info.force && v.view.place == tp_space::Place::At(s.location)) {
                    o.u32(v.view.id.0 as u32);
                    v.name.to_string().put(o);
                    n += 1;
                }
                n
            });
            o.u16(s.location.0);
        });
    }
    if let Some(v) = w.dock_view(id) {
        p.add(PART_DOCK, |o| {
            o.bool(v.hub);
            o.u16(v.location.0);
            v.sections.to_vec().put(o);
            o.u32(v.waiting.len() as u32);
            v.waiting.iter().for_each(|(k, n)| [k.0, *n].iter().for_each(|v| o.u32(*v)));
            o.bool(v.pad);
        });
        if let (Some(q), Some(schedule)) = (w.platform(v.platform), w.platform_schedule(v.platform)) {
            p.add(PART_PLATFORM, |o| {
                let (at, speed) = match q.view.place {
                    tp_space::Place::At(l) => (l, 0),
                    tp_space::Place::On { speed, .. } => (tp_space::LocationId::NONE, speed),
                };
                o.u32(q.view.id.0 as u32);
                q.name.to_string().put(o);
                o.u8(q.view.state as u8);
                o.bool(q.view.paused);
                o.u16(at.0);
                o.u16(q.ahead.0);
                o.u32(q.progress.min(u32::MAX as u64) as u32);
                o.i64(speed);
                o.u64(q.view.mass);
                o.u64(q.thrust);
                o.u32(q.view.current);
                schedule.put(o);
            });
        }
    }
    if let Some(c) = w.collector_view(id) {
        p.add(PART_COLLECTOR, |o| {
            o.u32(c.arms);
            o.u32(c.arms_out);
            o.bool(c.kinds == u64::MAX);
            let kinds = w.protos().space.asteroids.iter().enumerate();
            let taken: Vec<u16> = kinds.filter(|(i, a)| a.chunk.is_some() && c.kinds != u64::MAX && c.kinds >> i & 1 != 0).map(|(_, a)| a.chunk.0).collect();
            o.u32(taken.len() as u32);
            taken.iter().for_each(|v| o.u16(*v));
        });
    }
    if let (Some(t), Some((health, full))) = (w.turret_view(id), w.health(id)) {
        p.add(PART_TURRET, |o| {
            o.u32(t.rounds);
            o.bool(t.target.is_some());
            o.bool(t.empty);
            o.u64(health);
            o.u64(full);
            let (first, only) = w.turret_priority(id).unwrap_or((&[], false));
            o.bool(only);
            let ids = |o: &mut Writer, v: &[EntityProtoId]| {
                o.u32(v.len() as u32);
                v.iter().for_each(|e| o.u16(e.0));
            };
            ids(o, first);
            ids(o, &w.protos().combat.foes());
        });
    }

    // What it can be set to. Only the core knows what its force has researched.
    if let Some(open) = w.recipe_choices(id) {
        p.add(PART_RECIPES, |o| {
            list(o, |o| {
                let mut n = 0;
                open.for_each(|r| (o.u16(r.0), n += 1).1);
                n
            })
        });
    }

    out.u16(p.n);
    out.buf.extend_from_slice(&p.out.buf);
}
