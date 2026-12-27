//! `cargo run --release -p tp-space --example bench`
//!
//! 50 platforms under way through dense asteroid fields with 8 collectors
//! each, then the same number at rest with a trickle, 1,000 silos and pods
//! going up. Made-up numbers throughout.

use std::collections::BTreeMap;
use std::time::Instant;
use tp_base::*;
use tp_space::*;

const PLATFORMS: usize = 50;
const TICKS: usize = 3_600;
const Q32: u64 = 1 << 32;

struct Full;
impl Query for Full {
    fn thrust(&self, _: PlatformId) -> u64 {
        60_000
    }
    fn check(&self, _: PlatformId, _: &Cond) -> bool {
        false
    }
}

fn spawns(rate: u64) -> Vec<Spawn> {
    (0..8u16)
        .map(|k| {
            let p = |at, rate| SpawnPoint { at, rate, speed: 280_000, arc: 50_000 };
            Spawn { kind: KindId(k % 4), points: vec![p(Q32 / 10, rate), p(Q32 / 2, rate * 2), p(Q32 / 10 * 9, rate)] }
        })
        .collect()
}

fn build(at_rest: bool) -> Space {
    let mut s = Space::new(0);
    s.set_tuning(Tuning { max_asteroids: 1000, ..Default::default() });
    for (health, half) in [(0, 40), (0, 40), (100, 130), (400, 256)] {
        s.add_kind(Kind { health, half, pieces: vec![] }).unwrap();
    }
    for _ in 0..2 {
        let trickle = spawns(Q32 / 1000).into_iter().map(|w| Spawn { points: w.points[..1].to_vec(), ..w }).collect();
        s.add_location(LocationSpec { pull: 0, properties: vec![100, 5, 9], trickle, fly: false }).unwrap();
    }
    s.add_route(RouteSpec { from: LocationId(0), to: LocationId(1), length: 1 << 20, spawns: spawns(Q32 / 50) }).unwrap();
    s.set_item_loads(ItemId(0), 50, 100);
    for _ in 0..PLATFORMS {
        let spec = PlatformSpec { force: ForceId(0), surface: SurfaceId(0), tag: 0, stage: Stage::Built, place: Place::At(LocationId(0)), mass: 250_000, paused: false };
        let p = s.add_platform(spec).unwrap();
        for i in 0..1600 {
            s.set_tile(p, i % 40 - 20, i / 40 - 20, true).unwrap();
        }
        for c in 0..8 {
            let centre = Pos::from_tile(c * 5 - 18, -24);
            s.add_collector(p, CollectorSpec { centre, reach: 7 * FX as u32, arms: 3, arm_speed: 3 << 20, accept: 3 }).unwrap();
        }
        let to = LocationId(!at_rest as u16);
        let wait = [Wait::and(Cond::AllRequests), Wait::and(Cond::Circuit(0))];
        s.set_schedule(p, Schedule { records: vec![Record::new(to, &wait)], interrupts: vec![] }, 0).unwrap();
        s.set_requests(p, &[Request::from_planet(Key::new(ItemId(0), QualityId(0)), 1 << 20, LocationId(0))]).unwrap();
    }
    if at_rest {
        for _ in 0..1000 {
            let silo = s.add_silo(LocationId(0), ForceId(0), 0).unwrap();
            s.set_silo_stock(silo, Key::new(ItemId(0), QualityId(0)), 1 << 30).unwrap();
        }
    }
    s
}

fn run(name: &str, at_rest: bool, warm_up: usize) {
    let mut s = build(at_rest);
    let mut rng = Rng::new(1);
    let mut wheel: BTreeMap<Tick, Vec<u32>> = BTreeMap::new();
    let (mut ns, mut empty) = (vec![], vec![]);
    let mut counts = [0u32; 4];
    let mut before = s.work();
    for n in 0..warm_up + TICKS {
        for w in s.out.wakes.drain(..) {
            wheel.entry(w.at).or_default().push(w.token);
        }
        for e in s.out.effects.drain(..).filter(|_| n >= warm_up) {
            let i = match e {
                Effect::Caught { .. } => 0,
                Effect::Impact { .. } => 1,
                Effect::Send { .. } => 2,
                Effect::Property { .. } => 3,
                _ => continue,
            };
            counts[i] += 1;
        }
        if n == warm_up {
            before = s.work();
        }
        // At rest, one rocket is ready every ten ticks.
        if at_rest && n % 10 == 0 {
            s.set_silo_ready(SiloId((PLATFORMS + n / 10 % 1000) as u32), true).unwrap();
        }
        let now = s.now() + 1;
        let due = wheel.remove(&now);
        let quiet = due.is_none() && n % 10 != 0;
        let t = Instant::now();
        due.into_iter().flatten().for_each(|t| s.on_timer(t));
        s.tick(now, &mut rng, &Full);
        let t = t.elapsed().as_nanos();
        if n >= warm_up {
            ns.push(t);
            if quiet {
                empty.push(t);
            }
        }
    }
    let w = s.work();
    let show = |what: &str, v: &mut Vec<u128>| {
        v.sort_unstable();
        if let (Some(best), Some(worst)) = (v.first(), v.last()) {
            println!("  {what:<22} best {best:>7} ns  median {:>7} ns  worst {worst:>8} ns  ({} ticks)", v[v.len() / 2], v.len());
        }
    };
    println!("{name}: {} asteroids at the end, {} platform steps", s.platforms().map(|p| s.asteroids(p.id).count()).sum::<usize>(), w.platforms_moved - before.platforms_moved);
    show("tick", &mut ns);
    show("tick, nothing due", &mut empty);
    println!("  caught {}, impacts {}, pods sent {}, properties {}, field events {}", counts[0], counts[1], counts[2], counts[3], w.field_events - before.field_events);
}

fn main() {
    run("50 under way", false, 3_000);
    run("50 at rest, 1,000 silos", true, 3_000);
}
