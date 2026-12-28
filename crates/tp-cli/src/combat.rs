//! The combat part of `check-world`.

use std::collections::BTreeMap;
use std::time::Instant;
use tp_base::*;
use tp_sim::combat_protos::POLLUTION;
use tp_sim::{Class, Event, Stage, World};

const QUIET: u64 = 600;
const WAR: u64 = 1800;
/// The war is saved so often, and what is loaded fights on beside it.
const PART: u64 = 300;

fn ms(mut v: Vec<u64>) -> String {
    v.sort_unstable();
    let at = |k: usize| v[k.min(v.len() - 1)] as f64 / 1e6;
    format!("best {:.4} median {:.4} p99 {:.4} worst {:.4} ms", at(0), at(v.len() / 2), at(v.len() * 99 / 100), at(v.len()))
}
fn balanced(w: &World) -> bool {
    let t = w.combat().pollution_totals();
    t.emitted == t.stored + t.absorbed
}
/// Runs and times the combat stage alone.
fn run(w: &mut World, ticks: u64, events: &mut Vec<Event>) -> Vec<u64> {
    w.set_timing(true);
    let mut v = vec![];
    for _ in 0..ticks {
        let from = w.stage_times().ns[Stage::Combat as usize];
        w.tick();
        v.push(w.stage_times().ns[Stage::Combat as usize] - from);
        w.drain_events(events);
    }
    v
}

pub fn check(w: &mut World, say: &mut impl FnMut(&str, bool)) {
    if w.protos().combat.bodies.is_empty() {
        return println!("no combat: the bundle is older than format 3");
    }
    println!("combat at the start: {:?}", w.combat().counts());
    let polluted = |w: &World| w.combat().pollution_totals().stored as f64 / POLLUTION as f64;
    let (air, emitted) = (polluted(w), w.combat().pollution_totals().emitted);
    let mut events = vec![];
    let start = Instant::now();
    let v = run(w, QUIET, &mut events);
    println!("combat stage as imported, {QUIET} ticks in {:.1} s: {}", start.elapsed().as_secs_f64(), ms(v));
    let given = (w.combat().pollution_totals().emitted - emitted) as f64 / POLLUTION as f64;
    println!("air: {air:.0} units, {:.0} after {QUIET} ticks, in which machines gave off {given:.0}", polluted(w));
    say("pollution adds up", balanced(w));
    say("machines pollute", given > 0.0);
    // The save sat in this air for hours, so it neither clears nor thickens.
    say("the air stays about as it was", (polluted(w) - air).abs() < air / 1000.0);

    // An attack: the largest party there is goes for the densest wall.
    let mut walls: BTreeMap<(SurfaceId, (i32, i32)), u32> = BTreeMap::new();
    for (id, i) in w.entities().iter() {
        if matches!(w.entities().locate(id), Some((Class::Wall, _))) {
            *walls.entry((i.surface, i.pos.chunk())).or_default() += 1;
        }
    }
    let Some((&(surface, (cx, cy)), _)) = walls.iter().max_by_key(|e| (*e.1, *e.0)) else { return };
    let hive = (0..64).map(ForceId).find(|f| w.is_hive(*f)).expect("an imported world has one");
    let of = |w: &World| w.combat().creatures().map(|c| c.body).max_by_key(|b| w.creature(*b).map(|c| (w.combat().max_health(*b), c.proto)));
    let Some(proto) = of(w).and_then(|b| w.creature(b)).map(|c| c.proto) else { return };
    let pos = Pos::from_tile(cx * CHUNK + CHUNK / 2, cy * CHUNK + CHUNK / 2);
    let kind = tp_sim::ActionKind::DebugCreatures { surface, proto, pos, count: 200, force: hive, raid: true };
    w.push_action(tp_sim::Action { tick: w.now(), player: PlayerId(0), seq: u32::MAX - 1, kind }).expect("a free number");
    events.clear();
    let (mut v, mut alike, mut spare) = (vec![], true, vec![]);
    for part in 0..WAR / PART {
        let copy = World::load(&w.save());
        v.extend(run(w, PART, &mut events));
        let same = copy.is_ok_and(|mut c| {
            run(&mut c, PART, &mut spare);
            spare.clear();
            c.checksum() == w.checksum()
        });
        if !same {
            println!("the war as saved after {} ticks went another way", part * PART);
        }
        alike &= same;
    }
    println!("combat stage with 200 raiders at chunk {cx} {cy}, {WAR} ticks: {}", ms(v));
    let count = |f: fn(&Event) -> bool| events.iter().filter(|e| f(e)).count();
    let died = count(|e| matches!(e, Event::CreatureDied { .. }));
    let lost = count(|e| matches!(e, Event::EntityDestroyed { .. }));
    let hurt = count(|e| matches!(e, Event::EntityHurt { .. }));
    let refused = count(|e| matches!(e, Event::ActionRejected { .. }));
    println!("{died} creatures died, {hurt} entities hurt, {lost} lost; now {:?}", w.combat().counts());
    say("the attack went ahead and was fought", refused == 0 && died + hurt > 0);
    say("pollution adds up after it", balanced(w));
    let copy = World::load(&w.save()).map(|c| c.checksum());
    say("a world at war saves and loads", copy == Ok(w.checksum()));
    say("and fights on as it would have", alike);
}
