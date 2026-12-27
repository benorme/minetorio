//! What `check-world` asks of railways.

use crate::world::surfaces;
use std::collections::BTreeMap;
use tp_base::*;
use tp_rail::TrainState;
use tp_sim::action::role;
use tp_sim::{Class, Event, World};

const RUN: u64 = 3600;

/// What a carriage holds besides fuel: items and whole units of fluid.
fn load(w: &World, car: EntityId) -> u64 {
    let items = w.slots(car, role::MAIN).into_iter().flatten().map(|s| s.count as u64).sum::<u64>();
    items + w.wagon_fluid(car).map_or(0, |f| f.1 >> 16)
}

struct Row {
    cars: Vec<EntityId>,
    from: Pos,
    record: u32,
    state: TrainState,
    moving: bool,
    load: u64,
    arrivals: u32,
}

pub fn check(w: &mut World, say: &mut impl FnMut(&str, bool)) {
    for s in surfaces(w).collect::<Vec<_>>() {
        let r = w.rail_stats(s);
        if r.pieces > 0 {
            println!(
                "      surface {}: {} pieces of track, {} sections, {} blocks, {} signals, {} stops, {} trains",
                s.0, r.pieces, r.sections, r.blocks, r.signals, r.stops, r.trains
            );
        }
    }
    let mut rows: Vec<Row> = vec![];
    for (id, _) in w.entities().iter() {
        if let Some(v) = w.train_view(id).filter(|v| v.cars[0] == id) {
            rows.push(Row {
                cars: v.cars.to_vec(),
                from: w.carriage(id).map_or(Pos::default(), |c| c.pos),
                record: v.current,
                state: v.state,
                moving: false,
                load: v.cars.iter().map(|c| load(w, *c)).sum(),
                arrivals: 0,
            });
        }
    }
    let arms: Vec<EntityId> =
        w.entities().iter().filter(|e| w.entities().locate(e.0).is_some_and(|l| l.0 == Class::Inserter)).map(|e| e.0).collect();
    let at_wagons = |w: &World| {
        let is_car = |e: EntityId| w.entities().locate(e).is_some_and(|l| l.0 == Class::Stock);
        arms.iter().filter(|a| w.arm_targets(**a).is_some_and(|t| t.into_iter().any(is_car))).count()
    };
    println!("      {} arms take from or give to a berthed carriage", at_wagons(w));
    let (mut met, mut events) = (0, vec![]);
    for t in 0..RUN {
        w.tick();
        if t == 1 {
            // In the first tick every train finds out what it is doing.
            for r in &mut rows {
                let v = w.train_view(r.cars[0]).expect("trains last");
                (r.moving, r.state) = (v.speed != 0, v.state);
            }
        }
        w.drain_events(&mut events);
        for e in events.drain(..) {
            match e {
                Event::TrainsMet { a, b } => {
                    met += 1;
                    println!("      trains of {a:?} and {b:?} met at tick {t}");
                }
                Event::TrainArrived { train, .. } => {
                    rows.iter_mut().filter(|r| r.cars.contains(&train)).for_each(|r| r.arrivals += 1);
                }
                _ => {}
            }
        }
    }
    say(&format!("no trains met in {RUN} ticks"), met == 0);
    let mut states = BTreeMap::<String, u32>::new();
    let (mut left, mut arrived, mut loaded, mut unloaded, mut idle) = (0, 0, 0, 0, 0);
    let moving = rows.iter().filter(|r| r.moving).count();
    for r in &rows {
        let v = w.train_view(r.cars[0]).expect("trains last");
        *states.entry(format!("{:?} to {:?}", r.state, v.state)).or_default() += 1;
        let now: u64 = r.cars.iter().map(|c| load(w, *c)).sum();
        left += (v.current != r.record) as u32;
        arrived += (r.arrivals > 0) as u32;
        loaded += (now > r.load) as u32;
        unloaded += (now < r.load) as u32;
        let at = w.carriage(r.cars[0]).map_or(Pos::default(), |c| c.pos);
        if r.moving && r.arrivals == 0 && v.current == r.record && at == r.from {
            idle += 1;
            println!("      a train that moved stands still: {:?} {:?} at {at:?}", r.cars[0], v.state);
        }
    }
    println!("      of {} trains {left} went on in their schedules, {arrived} arrived somewhere, {loaded} hold more and {unloaded} less", rows.len());
    states.iter().for_each(|(s, n)| println!("      {n:>5}  {s}"));
    say(&format!("the {moving} trains that were moving got on"), idle == 0);
}
