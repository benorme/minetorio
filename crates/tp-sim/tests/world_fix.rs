//! Beacons, consumer priorities, roboport stores, boiler sharing, network
//! contents on wires, forces, masks and the hosts' accessors. All prototypes are
//! invented.

use tp_base::*;
use tp_circuit::{Sel, SignalId, Wire};
use tp_sim::action::{role, NO_SEQ};
use tp_sim::control::{read, Control};
use tp_sim::entity::EntityInfo;
use tp_sim::extras::{priority, StoreProto};
use tp_sim::proto::*;
use tp_sim::surface::TileRect;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;
use tp_sim::testing::PLAIN;

const S: SurfaceId = SurfaceId(0);
const F0: ForceId = ForceId(0);

/// `base` with more entities.
fn with(mut base: Prototypes, more: Vec<(&str, u8, EntityData)>) -> Prototypes {
    let mut rows: Vec<_> = base.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    let like = base.entities[base.entity("trough").unwrap().idx()].clone();
    rows.extend(more.into_iter().map(|(n, w, data)| (n.to_string(), EntityProto { w, h: w, data, ..like.clone() })));
    base.entities = Table::new(rows).unwrap();
    base.index();
    base
}

fn spire(profile: Vec<f64>) -> EntityData {
    EntityData::Beacon {
        supply: 3 * FX,
        effectivity: 1.5,
        quality_bonus: 0.2,
        profile,
        usage: 480,
        source: EnergySource { kind: source::ELECTRIC, effectivity: BP as u32, ..Default::default() },
        module_slots: 2,
        allowed: allow::SPEED | allow::CONSUMPTION,
    }
}
fn spires() -> Prototypes {
    let mut p = with(t::protos(), vec![("spire", 3, spire(vec![1.0, 0.7, 0.5])), ("spire-old", 3, spire(vec![1.0]))]);
    p.extra.own_kind_beacons = vec![p.entity("spire").unwrap()];
    p
}
/// Ticks for one craft at the present speed.
fn craft_ticks(d: &Driver, e: EntityId) -> f64 {
    d.world.crafter_view(e).unwrap().craft_len as f64 / CLOCK_ONE as f64
}

#[test]
fn beacons_speed_up_what_they_reach() {
    let mut d = Driver::new(spires());
    d.build("bench-quick", 0, 0); // tiles 0..3, 24 ticks a craft
    d.build("spire", 6, 0); // covers from 3 on: just out of reach
    d.build("bench-quick", 10, 0);
    d.run(1);
    let (far, near) = (d.at(0, 0), d.at(10, 0));
    d.recipe(far, "press-ratchet");
    d.recipe(near, "press-ratchet");
    let a = d.at(6, 0);
    d.put(a, role::MODULES, "tuner-swift", 1);
    d.run(1);
    assert_eq!(craft_ticks(&d, far), 24.0);
    // +50 % times 1.5.
    assert!((craft_ticks(&d, near) - 24.0 / 1.75).abs() < 1e-5);
    d.put(a, role::MODULES, "tuner-swift", 1);
    d.run(1);
    assert!((craft_ticks(&d, near) - 24.0 / 2.5).abs() < 1e-5);
    // A second one of its kind: each now gives seven tenths.
    d.build("spire", 6, 4);
    d.run(1);
    let b = d.at(6, 4);
    assert_eq!(d.world.beacons_on(near).unwrap().0, [a, b]);
    assert!((craft_ticks(&d, near) - 24.0 / 2.05).abs() < 1e-5);
    // Another kind counts all beacons but does not count for the first.
    d.build("spire-old", 13, 4);
    d.run(1);
    d.put(d.at(13, 4), role::MODULES, "tuner-swift", 1);
    d.run(1);
    assert!((craft_ticks(&d, near) - 24.0 / 2.8).abs() < 1e-5);
    // Yield is not something a beacon passes on, so it does not go in.
    d.events();
    d.put(b, role::MODULES, "tuner-yield", 1);
    d.run(1);
    assert!(matches!(d.events()[..], [Event::GiveItems { .. }]));

    d.act(ActionKind::Mine { entity: b });
    d.act(ActionKind::Mine { entity: d.at(13, 4) });
    d.take(a, role::MODULES, 1);
    d.run(1);
    assert!((craft_ticks(&d, near) - 24.0 / 1.75).abs() < 1e-5);
    d.act(ActionKind::Mine { entity: a });
    d.run(1);
    assert_eq!(craft_ticks(&d, near), 24.0);
    // A machine built within reach gets it at once.
    d.build("spire", 6, 0);
    d.run(1);
    d.put(d.at(6, 0), role::MODULES, "tuner-swift", 1);
    d.act(ActionKind::Mine { entity: near });
    d.build("bench-quick", 10, 0);
    d.run(1);
    let new = d.at(10, 0);
    d.recipe(new, "press-ratchet");
    d.put(new, role::INPUT, "plate-blank", 20);
    d.run(137); // ten crafts of 13.71 ticks, the first counted at once
    assert_eq!(d.count(new, role::OUTPUT, "ratchet"), 9);
    d.run(1);
    assert_eq!(d.count(new, role::OUTPUT, "ratchet"), 10);
}

#[test]
fn a_beacon_without_power_gives_nothing_and_costs_nothing() {
    let mut d = Driver::powered(spires());
    d.build("bench-quick", 0, 0);
    d.build("spire", 3, 0);
    d.build("mast", 3, 3);
    d.build("dynamo", 0, 3);
    d.run(1);
    let (bench, beacon, dynamo, mast) = (d.at(0, 0), d.at(3, 0), d.at(0, 3), d.at(3, 3));
    d.recipe(bench, "press-ratchet");
    d.put(beacon, role::MODULES, "tuner-swift", 2);
    d.run(2);
    assert!((craft_ticks(&d, bench) - 9.6).abs() < 1e-5);
    assert_eq!(t::demand(&d.world, mast), 480 + 40);
    assert!(d.world.beacon_view(beacon).unwrap().0);
    t::set_generator_output(&mut d.world, dynamo, 0);
    d.run(2);
    assert_eq!(craft_ticks(&d, bench), 24.0);
    // Slow power is power.
    t::set_generator_output(&mut d.world, dynamo, 100);
    d.run(2);
    assert!((craft_ticks(&d, bench) - 9.6).abs() < 1e-5);
    d.world.set_timing(false);
    d.run(100);
    assert_eq!(d.world.stage_times().woken + d.world.stage_times().events_fired, 0);
}

#[test]
fn an_imported_beacon_overrules_the_sum_it_came_with() {
    let protos = std::sync::Arc::new(spires());
    let mut b = WorldBuilder::new(protos.clone(), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    let info = |n: &str, x: i32| EntityInfo {
        pos: Pos::new(x * FX + 3 * FX / 2, 3 * FX / 2), proto: protos.entity(n).unwrap(), surface: S, dir: Dir::N, quality: QualityId(0), force: F0,
    };
    let bench = b.entity(info("bench-quick", 0)).unwrap();
    b.recipe(bench, protos.recipe("press-ratchet").unwrap(), PLAIN);
    let swift = ItemStack { item: protos.item("tuner-swift").unwrap(), quality: PLAIN, count: 1 };
    b.beacon(info("spire", 3), &[swift, swift]).unwrap();
    b.beacon_effects(bench, Effects { speed: 1, ..Default::default() });
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    // Better by a level: 1.5 + 0.2 of twice +50 %, on a machine 1.3 as fast.
    let len = |w: &World| w.crafter_view(bench).unwrap().craft_len as f64 / CLOCK_ONE as f64;
    assert!((len(&w) - 24.0 / 1.3 / 2.7).abs() < 1e-5, "{}", len(&w));
    let mut again = World::load(&w.save()).unwrap();
    (0..50).for_each(|_| (w.tick(), again.tick()).0);
    assert_eq!(w.checksum(), again.checksum());
}

#[test]
fn primary_consumers_are_served_before_the_others() {
    let mut p = t::protos();
    p.extra.priority = [(p.entity("bench-mid").unwrap(), priority::PRIMARY), (p.entity("bench-quick").unwrap(), priority::TERTIARY)].into();
    let mut d = Driver::powered(p);
    for (i, n) in ["bench-slow", "bench-mid", "bench-quick"].into_iter().enumerate() {
        d.build(n, i as i32 * 3, 0);
    }
    d.build("mast", 4, 3);
    d.build("dynamo", 1, 3);
    d.run(1);
    let at: Vec<_> = (0..3).map(|i| d.at(i * 3, 0)).collect();
    for &e in &at {
        d.recipe(e, "press-ratchet");
        d.put(e, role::INPUT, "plate-blank", 100);
    }
    let steps = |d: &Driver| at.iter().map(|e| d.world.clock_step(d.world.clock_of(*e).unwrap())).collect::<Vec<_>>();
    let dynamo = d.at(1, 3);
    t::set_generator_output(&mut d.world, dynamo, 3 * 1040);
    d.run(2);
    assert_eq!(steps(&d), [CLOCK_ONE; 3]);
    assert_eq!(d.world.produced(dynamo), Some(3 * 1040));
    // Enough for one and a half: first the primary one, then the ordinary one.
    t::set_generator_output(&mut d.world, dynamo, 1040 * 3 / 2);
    d.run(2);
    assert_eq!(steps(&d), [CLOCK_ONE / 2, CLOCK_ONE, 0]);
    // Machines finish as their own clocks say.
    let made = |d: &Driver, k: usize| d.world.crafter_view(at[k]).unwrap().cycles;
    let before = [made(&d, 0), made(&d, 1), made(&d, 2)];
    d.run(240);
    assert_eq!([made(&d, 0) - before[0], made(&d, 1) - before[1], made(&d, 2) - before[2]], [2, 6, 0]);
    let mut c = d.resume(World::load(&d.world.save()).unwrap());
    d.run(100);
    c.run(100);
    assert_eq!(d.world.checksum(), c.world.checksum());
}

// --- roboports -------------------------------------------------------------------

const NEST_USE: u64 = 1_000_000;

fn nests() -> Prototypes {
    let mut p = tp_sim::robot_testing::protos();
    let nest = p.entity("zz-nest").unwrap();
    p.extra.stores = [(nest, StoreProto { capacity: 100 * NEST_USE, input: 5 * NEST_USE, restart: 40 * NEST_USE })].into();
    p
}

#[test]
fn a_roboport_lives_off_its_store_until_it_is_empty() {
    let mut d = Driver::powered(nests());
    d.build("zz-nest", 0, 0);
    d.build("mast", 4, 0);
    d.build("dynamo", 5, 0);
    d.run(3);
    let (nest, dynamo) = (d.at(0, 0), d.at(5, 0));
    let up = |d: &Driver| d.world.logistic_network_of(nest).is_some();
    let level = |d: &Driver| d.world.roboport_energy(nest).unwrap().0;
    // A tenth full at first, and at work all the same.
    assert!(up(&d) && level(&d) < 25 * NEST_USE, "{}", level(&d));
    d.run(9);
    assert!(up(&d));
    d.run(60);
    assert_eq!(level(&d), 100 * NEST_USE);
    assert_eq!(t::demand(&d.world, d.at(4, 0)), NEST_USE);
    // The lights go out: a hundred ticks of its own.
    t::set_generator_output(&mut d.world, dynamo, 0);
    d.run(95);
    assert!(up(&d) && level(&d) < 10 * NEST_USE);
    d.run(10);
    assert!(!up(&d));
    // Back only once it holds forty again, five units a tick.
    t::set_generator_output(&mut d.world, dynamo, u64::MAX >> 24);
    d.run(5);
    assert!(!up(&d));
    d.run(10);
    assert!(up(&d));
    // A replay and a reload agree half way through topping up.
    let mut c = d.resume(World::load(&d.world.save()).unwrap());
    d.run(50);
    c.run(50);
    assert_eq!((d.world.checksum(), level(&d)), (c.world.checksum(), 100 * NEST_USE));
    d.act(ActionKind::Mine { entity: nest });
    d.run(2);
    assert_eq!(d.world.roboport_energy(nest), None);
}

#[test]
fn network_contents_are_pushed_onto_wires() {
    let mut d = Driver::new(tp_sim::robot_testing::protos());
    d.build("zz-nest", 0, 0);
    d.build("zz-bin-offer", 5, 0);
    d.build("zz-bin-keep", 6, 0);
    d.build("mast", 4, 2);
    d.run(1);
    let (nest, offer, keep, mast) = (d.at(0, 0), d.at(5, 0), d.at(6, 0), d.at(4, 2));
    d.act(ActionKind::WireSignal { a: (nest, 0), b: (mast, 0), green: false, on: true });
    let control = Control { reads: read::NETWORK, output: Sel::RED, ..Default::default() };
    d.act(ActionKind::SetControl { entity: nest, control });
    d.put(offer, role::MAIN, "ratchet", 30);
    d.run(3);
    let item = d.stack("ratchet", 0).item;
    let signal: SignalId = d.world.protos().signals.item(item, PLAIN);
    let seen = |d: &Driver| d.world.signal_at((mast, 0), Sel::RED, signal);
    assert!(d.world.signal_network((mast, 0), Wire::Red).is_some());
    assert_eq!(seen(&d), 30);
    d.put(keep, role::MAIN, "ratchet", 12);
    d.run(2);
    assert_eq!(seen(&d), 42);
    d.world.set_timing(false);
    d.run(50);
    assert_eq!(d.world.stage_times().sampled, 0, "nothing polls");
    d.take(offer, role::MAIN, 5);
    d.run(2);
    assert_eq!(seen(&d), 37);
    d.act(ActionKind::Mine { entity: offer });
    d.run(2);
    assert_eq!(seen(&d), 12);
    let mut c = d.resume(World::load(&d.world.save()).unwrap());
    for w in [&mut d, &mut c] {
        w.put(keep, role::MAIN, "ratchet", 1);
        w.run(5);
    }
    assert_eq!((d.world.checksum(), seen(&d)), (c.world.checksum(), 13));
}

// --- boilers ------------------------------------------------------------------------

/// Boilers side by side on one water line, their steam joined above. `order` is
/// the order they are built in.
fn plant(order: &[i32]) -> Driver {
    let mut d = Driver::powered(tp_sim::testing_fluids::protos());
    let n = order.len() as i32;
    for &k in order {
        d.build("scalder", 2 + k * 3, 20);
        d.build("duct", 3 + k * 3, 19);
    }
    for x in 1..3 * n + 2 {
        d.build("duct", x, 18);
    }
    d.run(1);
    d
}

#[test]
fn boilers_on_one_run_burn_alike_in_whatever_order() {
    let run = |order: &[i32]| {
        let mut d = plant(order);
        let at = |k: i32| (2 + k * 3 + 1, 20);
        let boilers: Vec<_> = (0..order.len() as i32).map(|k| d.at(at(k).0, at(k).1)).collect();
        for &b in &boilers {
            d.put(b, role::FUEL, "peat-brick", 50);
        }
        d.run(1);
        // Fill the shared water line, and draw steam off slowly by hand.
        let pipe = d.at(1, 18);
        for _ in 0..600 {
            fill(&mut d, boilers[0]);
            drain(&mut d, pipe);
            d.run(1);
        }
        boilers
            .iter()
            .map(|&b| d.count(b, role::FUEL, "peat-brick") as u64 * 300_000_000_000 + d.world.boiler_view(b).unwrap().fuel_energy)
            .collect::<Vec<u64>>()
    };
    let a = run(&[0, 1, 2, 3]);
    let b = run(&[2, 0, 3, 1]);
    assert!(a.iter().all(|x| *x == a[0]), "all burn the same: {a:?}");
    assert!(a[0] < 50 * 300_000_000_000, "and they do burn");
    assert_eq!(a, b);
}
fn fill(d: &mut Driver, boiler: EntityId) {
    tp_sim::testing_fluids::pour(&mut d.world, boiler, 0, tp_sim::testing_fluids::GRUEL, 100 * FLUID_ONE);
}
fn drain(d: &mut Driver, pipe: EntityId) {
    tp_sim::testing_fluids::drain(&mut d.world, pipe, 0, 3 * FLUID_ONE);
}

// --- forces, unlocks, events -----------------------------------------------------------

/// `string-beads` waits for the first technology.
fn beads_locked() -> (std::sync::Arc<Prototypes>, RecipeId) {
    let mut p = t::protos();
    let beads = p.recipe("string-beads").unwrap();
    let mut recipes: Vec<_> = p.recipes.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    recipes[beads.idx()].1.enabled = false;
    p.recipes = Table::new(recipes).unwrap();
    let mut techs: Vec<_> = p.techs.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    techs[0].1.effects.push(TechEffect::UnlockRecipe { recipe: beads });
    p.techs = Table::new(techs).unwrap();
    p.index();
    (std::sync::Arc::new(p), beads)
}

#[test]
fn a_machine_offers_exactly_what_it_takes() {
    let (protos, beads) = beads_locked();
    let all = || (0..protos.recipes.len()).map(|r| RecipeId(r as u16));
    let offers = |level: u32| {
        let mut b = WorldBuilder::new(protos.clone(), 1);
        b.surface("", Pos::new(0, 0), Day::default());
        b.force(ForceId(0));
        b.force(ForceId(2)).levels[0] = level;
        b.default_force(ForceId(2));
        let put = |b: &mut WorldBuilder, name: &str, x: i32, force| {
            let proto = protos.entity(name).unwrap();
            b.entity(EntityInfo { pos: Pos::new(x * FX + 384, 384), proto, surface: S, dir: Dir::N, quality: PLAIN, force }).unwrap()
        };
        let (own, other, crate_) = (put(&mut b, "bench-slow", 0, ForceId(2)), put(&mut b, "bench-slow", 3, ForceId(0)), put(&mut b, "crate", 9, ForceId(2)));
        let mut w = b.finish();
        assert!(w.recipe_choices(crate_).is_none());
        for e in [own, other] {
            let offered: Vec<_> = w.recipe_choices(e).unwrap().collect();
            let mut seq = 0;
            let mut takes = |recipe| {
                seq += 1;
                let kind = ActionKind::SetRecipe { entity: e, recipe, quality: PLAIN };
                w.push_action(Action { tick: w.now(), player: PlayerId(e.0 as u16), seq, kind }).unwrap();
                w.tick();
                let mut ev = vec![];
                w.drain_events(&mut ev);
                !ev.iter().any(|e| matches!(e, Event::ActionRejected { .. }))
            };
            assert_eq!(offered, all().filter(|r| takes(*r)).collect::<Vec<_>>());
        }
        [own, other].map(|e| w.recipe_choices(e).unwrap().any(|r| r == beads))
    };
    assert_eq!(offers(0), [false, false]);
    assert_eq!(offers(1), [true, false]); // for the force that did the research
}

#[test]
fn players_act_for_their_own_force_and_use_what_it_unlocked() {
    let (protos, beads) = beads_locked();
    let mut b = WorldBuilder::new(protos.clone(), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    b.force(ForceId(0)).name = "hermits".into();
    b.force(ForceId(2)).name = "guild".into();
    b.default_force(ForceId(2));
    b.player(PlayerId(7), ForceId(0));
    let mut w = b.finish();
    assert_eq!(w.forces().map(|f| f.1).collect::<Vec<_>>(), ["hermits", "", "guild"]);
    assert_eq!((w.player_force(PlayerId(7)), w.player_force(PlayerId(1))), (ForceId(0), ForceId(2)));
    let mut seq = 0;
    let mut act = |w: &mut World, player: u16, kind: ActionKind| {
        seq += 1;
        w.push_action(Action { tick: w.now(), player: PlayerId(player), seq, kind }).unwrap();
        w.tick();
        let mut ev = vec![];
        w.drain_events(&mut ev);
        ev.into_iter().find_map(|e| if let Event::ActionRejected { reason, .. } = e { Some(reason) } else { None })
    };
    let bench = |x: i32, force| ActionKind::Build {
        surface: S, proto: protos.entity("bench-slow").unwrap(), pos: Pos::new(x * FX + 384, 384), dir: Dir::N, quality: PLAIN, force,
    };
    assert_eq!(act(&mut w, 1, bench(0, ForceId(0))), Some(Reject::WrongForce as u8));
    assert_eq!(act(&mut w, 1, bench(0, ForceId(2))), None);
    assert_eq!(act(&mut w, 7, bench(3, ForceId::NONE)), None);
    let (a, b) = (w.entity_at(S, 0, 0).unwrap(), w.entity_at(S, 3, 0).unwrap());
    assert_eq!([a, b].map(|e| w.entities().info(e).unwrap().force), [ForceId(2), ForceId(0)]);
    let research = |force| ActionKind::SetResearch { force, tech: TechId(0), queue: false };
    assert_eq!(act(&mut w, 1, research(ForceId(0))), Some(Reject::WrongForce as u8));
    assert_eq!(act(&mut w, 1, research(ForceId::NONE)), None);
    assert_eq!(w.force(ForceId(2)).unwrap().current, TechId(0));

    let set = |entity| ActionKind::SetRecipe { entity, recipe: beads, quality: PLAIN };
    assert_eq!(act(&mut w, 1, set(a)), Some(Reject::Locked as u8));
    let mut b2 = WorldBuilder::new(protos.clone(), 1);
    b2.surface("", Pos::new(0, 0), Day::default());
    b2.force(F0).levels[0] = 1;
    let w2 = b2.finish();
    assert!(w2.recipe_open(F0, beads) && !w.recipe_open(ForceId(2), beads));
    assert!(w.recipe_open(ForceId(2), protos.recipe("press-ratchet").unwrap()));
}

#[test]
fn queued_research_is_dropped_by_the_players_of_its_force() {
    let mut p = t::protos();
    let mut techs: Vec<_> = p.techs.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    techs.iter_mut().for_each(|t| (t.1.needs.clear(), t.1.max_level = 9).1);
    p.techs = Table::new(techs).unwrap();
    p.index();
    let mut b = WorldBuilder::new(std::sync::Arc::new(p), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.default_force(ForceId(1));
    b.player(PlayerId(7), ForceId(0));
    let mut w = b.finish();
    let mut seq = 0;
    let mut act = |w: &mut World, player: u16, kind: ActionKind| {
        seq += 1;
        w.push_action(Action { tick: w.now(), player: PlayerId(player), seq, kind }).unwrap();
        w.tick();
        let mut ev = vec![];
        w.drain_events(&mut ev);
        ev.into_iter().find_map(|e| if let Event::ActionRejected { reason, .. } = e { Some(reason) } else { None })
    };
    let (a, b) = (TechId(0), TechId(1));
    let line = |w: &World, f| (w.force(ForceId(f)).unwrap().current, w.force(ForceId(f)).unwrap().queue.clone());
    for player in [7, 1] {
        for t in [a, b, a, b] {
            assert_eq!(act(&mut w, player, ActionKind::SetResearch { force: ForceId::NONE, tech: t, queue: true }), None);
        }
    }
    let drop = |force, tech| ActionKind::DropResearch { force: ForceId(force), tech };
    // The other force's queue is out of reach, and stays as it was.
    assert_eq!(act(&mut w, 1, drop(0, a)), Some(Reject::WrongForce as u8));
    // Two players of one force at once: each takes one entry off, the last first.
    assert_eq!((act(&mut w, 1, drop(1, b)), line(&w, 1)), (None, (a, vec![b, a])));
    assert_eq!((act(&mut w, 2, drop(1, b)), line(&w, 1)), (None, (a, vec![a])));
    assert_eq!(act(&mut w, 2, drop(1, b)), Some(Reject::NotSupported as u8));
    assert_eq!((act(&mut w, 2, drop(1, a)), line(&w, 1)), (None, (a, vec![])));
    assert_eq!((act(&mut w, 2, drop(1, a)), line(&w, 1)), (None, (TechId::NONE, vec![])));
    assert_eq!(act(&mut w, 2, ActionKind::DropResearch { force: ForceId(1), tech: TechId::NONE }), Some(Reject::NotSupported as u8));
    // What is under way gives way to the next.
    assert_eq!(line(&w, 0), (a, vec![b, a, b]));
    assert_eq!((act(&mut w, 7, drop(0, a)), line(&w, 0)), (None, (a, vec![b, b])));
    assert_eq!((act(&mut w, 7, drop(0, a)), line(&w, 0)), (None, (b, vec![b])));
}

#[test]
fn given_items_name_the_action_they_answer() {
    let mut d = Driver::new(t::protos());
    d.build("bin", 0, 0);
    d.run(1);
    let bin = d.at(0, 0);
    d.events();
    d.put(bin, role::INPUT, "ash", 3); // there is no such inventory
    d.put(bin, role::MAIN, "ash", 3);
    d.take(bin, role::MAIN, 2);
    let seq = d.last_seq();
    d.act(ActionKind::Mine { entity: bin });
    d.run(1);
    let got: Vec<_> = d.events().iter().filter_map(|e| if let Event::GiveItems { seq, stack, .. } = e { Some((*seq, stack.count)) } else { None }).collect();
    assert_eq!(got, [(seq, 2), (seq + 1, 1), (seq + 1, 1)]);
    assert!(seq < NO_SEQ);
}

// --- masks ---------------------------------------------------------------------------------

#[test]
fn walls_and_pipes_show_what_they_join_and_say_when_it_changes() {
    let mut p = with(tp_sim::testing_fluids::protos(), vec![("zz-rampart", 1, EntityData::Inert {}), ("zz-portcullis", 1, EntityData::Inert {})]);
    p.extra.joins = ["zz-rampart", "zz-portcullis"].map(|n| (p.entity(n).unwrap(), 1)).into();
    let mut d = Driver::new(p);
    let changed = |d: &mut Driver| {
        let mut v: Vec<_> = d.events().iter().filter_map(|e| if let Event::EntityChanged { entity, .. } = e { Some(*entity) } else { None }).collect();
        v.sort_unstable();
        v
    };
    for kind in ["zz-rampart", "duct", "rod"] {
        let y = [("zz-rampart", 0), ("duct", 10), ("rod", 20)].iter().find(|k| k.0 == kind).unwrap().1;
        d.build(kind, 5, y + 5);
        d.run(1);
        let a = d.at(5, y + 5);
        assert_eq!((d.world.shape_code(a), changed(&mut d)), (0, vec![]), "{kind}");
        d.build(kind, 6, y + 5); // east of it
        d.build(kind, 5, y + 4); // north
        d.run(1);
        assert_eq!((d.world.shape_code(a), changed(&mut d)), (0b0011, vec![a, a]), "{kind}");
        d.build("crate", 4, y + 5); // joins nothing
        d.run(1);
        assert_eq!((d.world.shape_code(a), changed(&mut d)), (0b0011, vec![]), "{kind}");
        d.act(ActionKind::Mine { entity: d.at(6, y + 5) });
        d.run(1);
        assert_eq!((d.world.shape_code(a), changed(&mut d)), (0b0001, vec![a]), "{kind}");
    }
    d.build("zz-portcullis", 5, 6);
    d.run(1);
    assert_eq!(d.world.shape_code(d.at(5, 5)), 0b0101);
}

// --- accessors --------------------------------------------------------------------------------

#[test]
fn hosts_can_read_settings_and_see_all_in_one_pass() {
    let mut d = Driver::new(t::protos());
    d.build("bin", 0, 0);
    d.build_dir("claw", 1, 0, Dir::W);
    for x in 2..10 {
        d.build_dir("slatway", x, 0, Dir::E);
    }
    d.build_dir("slat-hopper", 10, 0, Dir::E);
    d.build("bin", 12, 0);
    d.build_dir("slat-fork", 4, 2, Dir::E);
    d.build("bench-slow", 0, 3);
    d.build("sunplate", 5, 5);
    d.run(1);
    let (bin, arm, fork, bench) = (d.at(0, 0), d.at(1, 0), d.at(4, 2), d.at(0, 3));
    assert_eq!(d.world.arm_settings(arm), Some((0, false, 3)));
    d.act(ActionKind::SetInserter { entity: arm, limit: 4, leave_listed: true, lanes: 2 });
    let ash = d.stack("ash", 1).item;
    d.act(ActionKind::SetSplitter { entity: fork, in_side: 1, out_side: 0, filter: ash });
    d.act(ActionKind::SetFilter { entity: bin, role: role::MAIN, slot: 39, item: ash });
    d.act(ActionKind::SetBar { entity: bin, role: role::MAIN, bar: 7 });
    d.recipe(bench, "brew-ratchet");
    d.put(bin, role::MAIN, "ratchet", 100);
    d.run(1);
    assert_eq!(d.world.arm_settings(arm), Some((4, true, 2)));
    assert_eq!(d.world.arm_settings(bin), None);
    let cfg = d.world.splitter_config(fork).unwrap();
    assert_eq!((cfg.in_prio, cfg.out_prio, cfg.filter.map(|f| f.0)), (Some(1), Some(0), Some(ash.0 as u32)));
    assert_eq!(d.world.splitter_config(bin), None);
    let (bar, filters) = d.world.inventory_settings(bin, role::MAIN).unwrap();
    assert_eq!((bar, filters.len(), filters[39], filters[0]), (7, 40, ash, ItemId::NONE));
    assert_eq!(d.world.inventory_settings(d.at(12, 0), role::MAIN).unwrap().1.len(), 0);
    assert_eq!(d.world.loader_store(d.at(10, 0)), Some(d.at(12, 0)));
    assert_eq!(t::fluid_put(&mut d.world, bench, 0, 5 * FLUID_ONE), 5 * FLUID_ONE);
    assert_eq!(d.world.crafter_fluids(bench), Some((&[5 * FLUID_ONE][..], &[0][..])));
    assert_eq!(d.world.crafter_fluids(bin), None);
    assert_eq!(d.world.produced(d.at(5, 5)), Some(0));
    assert_eq!(d.world.produced(bin), None);
    d.run(6);
    let p = d.world.arm_progress(arm).unwrap();
    assert!((20_000..45_000).contains(&p), "{p}");
    d.run(200);

    let r = TileRect { x0: -3, y0: -3, w: 20, h: 20 };
    let (mut items, mut arms, mut anims) = (vec![], vec![], vec![]);
    d.world.visit_belt_items(S, r, |i| items.push(i));
    d.world.visit_arms(S, r, |a| arms.push(a));
    d.world.visit_anims(S, r, |a| anims.push(a));
    assert!(items.len() > 3 && arms.len() == 1 && anims.len() == 1);
    let mut all = (vec![], vec![], vec![]);
    d.world.visit_all(S, r, |s| match s {
        view::Seen::Item(i) => all.0.push(i),
        view::Seen::Arm(a) => all.1.push(a),
        view::Seen::Anim(a) => all.2.push(a),
    });
    assert_eq!(all, (items, arms, anims));
}

#[test]
fn a_panel_says_what_it_gave() {
    let mut d = Driver::powered(t::protos());
    d.build("sunplate", 0, 0);
    d.build("sunplate", 3, 0);
    d.build("mast", 3, 3);
    d.build("bench-slow", 0, 3);
    d.run(3);
    let given: u64 = [0, 3].iter().map(|x| d.world.produced(d.at(*x, 0)).unwrap()).sum();
    assert_eq!(given, 40);
}

/// A cliff tells on which side none carries on from it, and the ones next to it
/// are announced when it goes, as they end there now.
#[test]
fn cliffs_know_their_neighbours() {
    // One builds over the first, not over the second.
    for name in ["streamer", "trough"] {
        neighbours_of_cliffs(name);
    }
}
fn neighbours_of_cliffs(name: &str) {
    let protos = std::sync::Arc::new(t::protos());
    let mut b = WorldBuilder::new(protos.clone(), 5);
    let s = b.surface("moor", Pos::new(0, 0), Default::default());
    let mut put = |way: &str, x: i32, y: i32| {
        let pos = Pos::new(x * 1024 + 512, y * 1024 + 640);
        let id = b.entity(EntityInfo { pos, proto: protos.entity(name).unwrap(), surface: s, dir: Dir::N, quality: QualityId(0), force: F0 }).unwrap();
        assert!(b.cliff(id, way));
        id
    };
    // From the west, across a chunk's edge at 32 tiles, then round to the south.
    let line = [put("none-to-east", 6, 0), put("west-to-east", 7, 0), put("west-to-south", 8, 0), put("north-to-none", 8, 1)];
    // Beside the line, but it runs the other way: no part of it.
    let other = put("east-to-west", 9, 0);
    let mut w = b.finish();
    let told = |w: &World| line.map(|id| w.shape_code(id));
    let way = |n: &str| 1 + tp_sim::view::shape::CLIFF.iter().position(|c| *c == n).unwrap() as u16;
    let whole = [way("none-to-east"), way("west-to-east"), way("west-to-south"), way("north-to-none")];
    assert_eq!((told(&w), w.shape_code(other)), (whole, way("east-to-west") + 32 + 64));

    w.tick();
    let mut heard = vec![];
    let mut events = vec![];
    w.push_action(Action { tick: w.now(), player: PlayerId(0), seq: 1, kind: ActionKind::Mine { entity: line[1] } }).unwrap();
    w.tick();
    w.drain_events(&mut events);
    for e in events {
        if let Event::EntityChanged { entity, .. } = e {
            heard.push(entity);
        }
    }
    assert_eq!(heard, [line[0], line[2]]);
    assert_eq!((w.shape_code(line[0]), w.shape_code(line[2]), w.shape_code(line[3])), (whole[0] + 64, whole[2] + 32, whole[3]));
}

/// A cliff keeps the way it runs until it is gone, and nothing else has one.
#[test]
fn a_cliff_keeps_its_way() {
    let protos = std::sync::Arc::new(t::protos());
    let mut b = WorldBuilder::new(protos.clone(), 5);
    let s = b.surface("moor", Pos::new(0, 0), Default::default());
    let mut put = |name: &str, x: i32, y: i32| {
        let proto = protos.entity(name).unwrap();
        b.entity(EntityInfo { pos: Pos::new(x, y), proto, surface: s, dir: Dir::N, quality: PLAIN, force: F0 }).unwrap()
    };
    // The second lies off the grid.
    let (one, two, chest) = (put("trough", 640, 640), put("trough", 2701, 733), put("crate", 5248, 5248));
    assert!(b.cliff(one, "north-to-east") && b.cliff(two, "none-to-west"));
    assert!(!b.cliff(one, "north-to-north") && !b.cliff(chest, "north-to-east"));
    let w = b.finish();
    assert_eq!((w.shape_code(one), w.shape_code(two), w.shape_code(chest)), (1 + 32 + 64, 20 + 64, 0));
    assert_eq!(w.entities().info(two).unwrap().pos, Pos::new(2701, 733));

    let saved = w.save();
    let mut back = World::load(&saved).unwrap();
    assert_eq!((back.cliff(two), back.checksum()), (Some(20), w.checksum()));
    // One from before they were kept is refused, not read as if there were none.
    let at = saved.windows(4).position(|b| b == tp_sim::world::SNAPSHOT_VERSION.to_le_bytes()).unwrap();
    let mut old = saved.clone();
    old[at..at + 4].copy_from_slice(&14u32.to_le_bytes());
    assert!(matches!(World::load(&old), Err(SnapError::Invalid("older snapshot version than any that opens"))));

    let a = Action { tick: back.now(), player: PlayerId(0), seq: 1, kind: ActionKind::Mine { entity: one } };
    back.push_action(a).unwrap();
    back.tick();
    assert_eq!((back.cliff(one), back.cliffs().collect::<Vec<_>>()), (None, vec![(two, 20)]));
}
