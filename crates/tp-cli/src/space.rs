//! What `check-world` asks of space platforms, silos and landing pads.

use crate::world::{changes, ledger, run_ticks};
use std::collections::BTreeMap;
use tp_base::*;
use tp_import::names::Names;
use tp_sim::action::{role, Action, ActionKind};
use tp_sim::testing_fluids::pour;
use tp_sim::timing::Stage;
use tp_sim::{Class, Event, World};
use tp_space::{Place, PlatformId, State};

const RUN: u64 = 3600;
/// Units given to each tank of a thruster for the trial flight.
const TANK: u64 = 1000 << 16;

/// What pods carry, rockets hold and hubs have no room for, and rocket parts.
pub fn holdings(w: &World, add: &mut impl FnMut(ItemId, i64)) {
    for (id, _) in w.entities().iter() {
        if let Some(v) = w.silo_view(id) {
            let recipe = w.crafter_view(id).and_then(|c| w.protos().recipes.get(c.recipe.idx()));
            if let Some(part) = recipe.and_then(|r| r.products.first()) {
                add(part.item, v.parts as i64);
            }
            w.slots(id, role::CARGO).into_iter().flatten().filter(|s| s.count > 0).for_each(|s| add(s.item, s.count as i64));
        }
        if let Some(d) = w.dock_view(id) {
            d.waiting.iter().for_each(|(k, n)| add(k.item(), *n as i64));
        }
    }
    for (p, _) in w.pods() {
        w.pod_cargo(p.id).iter().for_each(|(k, n)| add(k.item(), *n as i64));
    }
}

/// Kilometres from the start of the route.
fn way(p: Place) -> Option<f64> {
    match p {
        Place::On { pos, .. } => Some(pos as f64 / 4_294_967_296.0),
        Place::At(_) => None,
    }
}
fn show(w: &World, p: PlatformId, names: &Names) -> String {
    let Some(i) = w.platform(p) else { return "gone".into() };
    let speed = if let Place::On { speed, .. } = i.view.place { speed as f64 / 4_294_967_296.0 * 60.0 } else { 0.0 };
    let place = match (i.view.place, way(i.view.place)) {
        (Place::On { route, .. }, Some(km)) => format!("{km:.1} km along {} at {speed:.1} km/s", names.routes.name(route.0)),
        (Place::At(l), _) if l.is_some() => format!("at {}", names.locations.name(l.0)),
        _ => "nowhere".into(),
    };
    format!("{:?} {place}, {} asteroids around it", i.view.state, w.space().asteroids(p).count())
}

pub fn check(w: &mut World, names: &Names, say: &mut impl FnMut(&str, bool)) {
    let all: Vec<PlatformId> = w.platforms().map(|p| p.view.id).collect();
    if all.is_empty() {
        return println!("      no space platforms");
    }
    let before = ledger(w);
    run_ticks(w, 1);
    let start: Vec<String> = all.iter().map(|p| show(w, *p, names)).collect();
    let first = watch(w, &all);
    for (k, p) in all.iter().enumerate() {
        println!("      {}: {}; after {RUN} ticks {}", w.platform(*p).map_or("", |i| i.name), start[k], show(w, *p, names));
    }
    println!("      {}", first.told);
    let off = changes(names, &before, &ledger(w));
    let list: String = off.iter().map(|o| format!(", {o}")).collect();
    say(&format!("items are conserved over {RUN} ticks, pods, rockets and hubs included{list}"), off.is_empty());
    say(&format!("the {} platforms that were moving got on", first.moving), first.stalled.is_empty());
    first.stalled.iter().for_each(|p| println!("      stalled: {}", show(w, *p, names)));

    // Few saves catch platforms under way, so send off all that have thrusters.
    let sent = send_all(w, &all);
    run_ticks(w, 2);
    let trial = watch(w, &sent);
    for p in &sent {
        println!("      trial flight, {}: {}", w.platform(*p).map_or("", |i| i.name), show(w, *p, names));
    }
    println!("      {}", trial.told);
    let ok = trial.stalled.is_empty() && trial.moving == sent.len();
    say(&format!("trial flight with full tanks: {} of {} platforms with thrusters got on", trial.moving - trial.stalled.len(), sent.len()), ok);
}

struct Watched {
    moving: usize,
    /// Were moving, and neither got further nor arrived.
    stalled: Vec<PlatformId>,
    told: String,
}

/// Runs the world with an eye on platforms.
fn watch(w: &mut World, all: &[PlatformId]) -> Watched {
    let state = |w: &World, p: PlatformId| w.platform(p).map(|i| (i.view.state, i.view.place));
    let from: Vec<_> = all.iter().map(|p| state(w, *p)).collect();
    let mut stops = BTreeMap::<u32, u32>::new();
    let (mut sent, mut landed, mut hits, mut events) = (0, 0, 0, vec![]);
    let chunks = w.space().work();
    w.set_timing(true);
    for _ in 0..RUN {
        w.tick();
        w.drain_events(&mut events);
        for e in events.drain(..) {
            match e {
                Event::PlatformArrived { platform, .. } | Event::PlatformPassed { platform, .. } => *stops.entry(platform).or_default() += 1,
                Event::PodSent { .. } => sent += 1,
                Event::PodLanded { .. } => landed += 1,
                Event::AsteroidHit { .. } => hits += 1,
                _ => {}
            }
        }
    }
    let us = w.stage_times().ns[Stage::Space as usize] as f64 / RUN as f64 / 1e3;
    w.set_timing(false);
    let moving: Vec<_> = all.iter().zip(from).filter(|(_, f)| f.is_some_and(|f| f.0 == State::OnPath)).collect();
    let got_on = |p: PlatformId, was: Place| {
        let now = state(w, p).map(|s| s.1);
        stops.contains_key(&p.0) || now.is_some_and(|n| way(n) != way(was))
    };
    let stalled = moving.iter().filter(|(p, f)| !got_on(**p, f.expect("filtered").1)).map(|(p, _)| **p).collect();
    let done = w.space().work();
    Watched {
        moving: moving.len(),
        stalled,
        told: format!(
            "{} arrivals or passes, {sent} pods sent, {landed} landed, {hits} hits by asteroids, {} moves of asteroids; the space stage took {us:.1} us per tick",
            stops.values().sum::<u32>(),
            done.asteroids_moved - chunks.asteroids_moved
        ),
    }
}

/// Fill the tanks of all thrusters and send their platforms to a neighbouring
/// place.
fn send_all(w: &mut World, all: &[PlatformId]) -> Vec<PlatformId> {
    let protos = w.protos().clone();
    let thrusters: Vec<(EntityId, SurfaceId, EntityProtoId)> = w
        .entities()
        .iter()
        .filter(|e| w.entities().locate(e.0).is_some_and(|l| l.0 == Class::Thruster))
        .map(|(id, i)| (id, i.surface, i.proto))
        .collect();
    let mut sent = vec![];
    for (seq, &p) in all.iter().enumerate() {
        let Some(v) = w.platform(p).map(|i| i.view) else { continue };
        let Place::At(at) = v.place else { continue };
        let other = protos.space.routes.iter().find_map(|r| if r.from == at { Some(r.to) } else { (r.to == at).then_some(r.from) });
        let own: Vec<_> = thrusters.iter().filter(|t| t.1 == v.surface).collect();
        let Some(to) = other.filter(|_| !own.is_empty()) else { continue };
        for (id, _, proto) in own {
            for (b, f) in protos.entities[proto.idx()].fluid_boxes.iter().enumerate() {
                pour(w, *id, b, f.filter, TANK);
            }
        }
        let orders = [ActionKind::SetPlatformPaused { platform: p.0, paused: false }, ActionKind::SendPlatform { platform: p.0, to }];
        for (k, kind) in orders.into_iter().enumerate() {
            let a = Action { tick: w.now() + 1, player: PlayerId(0), seq: (seq * 2 + k) as u32, kind };
            w.push_action(a).expect("an order for the next tick");
        }
        sent.push(p);
    }
    sent
}
