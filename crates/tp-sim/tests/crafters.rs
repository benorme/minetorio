//! Machine behaviour, tick-exact, on the invented prototype set.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::proto::{Effects, FLUID_ONE};
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const E0: EntityId = EntityId(0);

fn view(d: &Driver, e: EntityId) -> CrafterView {
    d.world.crafter_view(e).unwrap()
}
fn count(d: &Driver, e: EntityId, r: u8, item: &str) -> u32 {
    let id = d.world.protos().item(item).unwrap();
    d.world.slots(e, r).unwrap().iter().filter(|s| s.item == id).map(|s| s.count).sum()
}
/// One machine with a recipe, built and idle.
fn machine(name: &str, recipe: &str) -> Driver {
    let mut d = Driver::new(t::protos());
    d.build(name, 0, 0);
    d.run(1);
    if !recipe.is_empty() {
        d.recipe(E0, recipe);
    }
    d.run(1);
    d
}

#[test]
fn exact_tick_counts_at_several_speeds() {
    // 30 ticks of work at speed 1.
    // The tick it starts in counts. Whether one that ends with a tick is handed
    // over in that tick or the next depends on how seconds add up at its speed.
    for (name, ticks, early) in [("bench-slow", 60, 1), ("bench-mid", 40, 1), ("bench-quick", 24, 0)] {
        let mut d = machine(name, "press-ratchet");
        d.put(E0, role::INPUT, "plate-blank", 6);
        d.run(1 - early); // starts during this tick
        for done in 1..=3 {
            d.run(ticks - 1);
            assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), done - 1, "{name}");
            d.run(1);
            assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), done, "{name}");
        }
        assert_eq!(view(&d, E0).state, CrafterState::WaitIngredients);
    }
}

#[test]
fn faster_than_one_craft_per_tick() {
    // 0.4 ticks per craft: 40 crafts take exactly 16 ticks, the one it starts in
    // included, and one that ends with a tick is handed over in the next.
    let mut d = machine("bench-frantic", "press-ratchet");
    d.put(E0, role::INPUT, "plate-blank", 80);
    d.run(16);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 39);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 40);
}

#[test]
fn starved_sleeps_until_put_stack() {
    let mut d = machine("bench-slow", "string-beads");
    d.put(E0, role::INPUT, "plate-blank", 3);
    d.run(1);
    assert_eq!(view(&d, E0).state, CrafterState::WaitIngredients);
    d.world.set_timing(false);
    d.run(500);
    assert_eq!((d.world.stage_times().woken, d.world.stage_times().events_fired), (0, 0));
    d.put(E0, role::INPUT, "ratchet", 1);
    d.run(1);
    assert_eq!(view(&d, E0).state, CrafterState::Crafting);
    assert_eq!(count(&d, E0, role::INPUT, "plate-blank"), 0);
}

#[test]
fn full_output_sleeps_until_taken() {
    let mut d = machine("bench-frantic", "press-ratchet");
    d.put(E0, role::INPUT, "plate-blank", 200);
    d.run(60);
    assert_eq!(view(&d, E0).state, CrafterState::OutputFull);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 50);
    d.world.set_timing(false);
    d.run(100);
    assert_eq!(d.world.stage_times().woken, 0);
    d.events();
    d.take(E0, role::OUTPUT, 1);
    d.run(1);
    // It was holding a finished craft and has the next one ready at once.
    assert_eq!((view(&d, E0).state, view(&d, E0).cycles), (CrafterState::OutputFull, 51));
    assert_eq!((view(&d, E0).progress, count(&d, E0, role::OUTPUT, "ratchet")), (65536, 50));
    let stack = d.stack("ratchet", 1);
    assert_eq!(d.events(), vec![Event::GiveItems { player: PlayerId(0), seq: d.last_seq(), stack }]);
}

#[test]
fn productivity_yields_bonus_and_modules_change_speed_mid_craft() {
    let mut d = machine("bench-quick", "press-ratchet");
    for _ in 0..4 {
        d.put(E0, role::MODULES, "tuner-yield", 1);
    }
    d.put(E0, role::INPUT, "plate-blank", 100);
    d.run(40 * 10);
    // +40 % over 10 crafts at speed 1.25 * 0.6: 14 ratchets, 40 ticks each. A
    // bonus comes a tick after its bar is full.
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 13);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 14);
    assert_eq!(d.world.stats().made(d.stack("ratchet", 1).item), 14);
    assert_eq!(d.world.stats().used(d.stack("plate-blank", 1).item), 22);

    // 24-tick craft, 12 ticks in; speed x1.5 leaves 12 / 1.5 = 8 ticks.
    let mut d = machine("bench-quick", "press-ratchet");
    d.put(E0, role::INPUT, "plate-blank", 2);
    d.run(1 + 12);
    d.put(E0, role::MODULES, "tuner-swift", 1);
    d.run(7);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 0);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 1);
}

#[test]
fn slow_clock_slows_the_machine_without_touching_it() {
    let mut d = machine("bench-quick", "press-ratchet");
    let slow = t::add_clock(&mut d.world);
    t::set_clock_step(&mut d.world, slow, CLOCK_ONE / 2);
    t::rehome(&mut d.world, E0, slow);
    d.run(1);
    d.put(E0, role::INPUT, "plate-blank", 4);
    d.run(1 + 47);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 0);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 1);
    assert_eq!(d.world.stage_times().events_fired, 0); // straight to the queue

    // Half way through the second craft, move back to full speed: 12 ticks left.
    d.run(24);
    t::rehome(&mut d.world, E0, ClockId::WORLD);
    d.run(11);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 1);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 2);
}

#[test]
fn kiln_picks_recipes_and_burns_fuel() {
    let mut d = machine("kiln", "");
    d.put(E0, role::INPUT, "murk-lump", 2);
    d.run(1);
    assert_eq!(view(&d, E0).state, CrafterState::NoPower);
    // 90 kW for 3.2 s is 288 kJ; a brick holds 300 kJ.
    d.put(E0, role::FUEL, "peat-brick", 1);
    d.run(1 + 191);
    assert_eq!(count(&d, E0, role::OUTPUT, "plate-blank"), 0);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "plate-blank"), 1);
    assert_eq!(count(&d, E0, role::BURNT, "ash"), 1);
    assert_eq!(view(&d, E0).state, CrafterState::NoPower);
    d.put(E0, role::FUEL, "peat-brick", 1);
    d.run(193);
    assert_eq!(count(&d, E0, role::OUTPUT, "plate-blank"), 2);
    // Another input means another recipe. It works on that and keeps the result
    // until the output is cleared.
    d.put(E0, role::INPUT, "ash", 1);
    d.put(E0, role::FUEL, "peat-brick", 1);
    d.run(1 + 96);
    assert_eq!(view(&d, E0).state, CrafterState::OutputFull);
    assert_eq!(count(&d, E0, role::OUTPUT, "glow-bead"), 0);
    d.take(E0, role::OUTPUT, 9);
    d.run(1);
    assert_eq!(count(&d, E0, role::OUTPUT, "glow-bead"), 1);
    // Things it cannot use come straight back.
    d.events();
    d.put(E0, role::INPUT, "ratchet", 3);
    d.run(1);
    assert_eq!(d.events(), vec![Event::GiveItems { player: PlayerId(0), seq: d.last_seq(), stack: d.stack("ratchet", 3) }]);
}

#[test]
fn fluids_gate_the_start() {
    let mut d = machine("bench-quick", "brew-ratchet");
    d.put(E0, role::INPUT, "glow-bead", 5);
    d.run(1);
    assert_eq!(view(&d, E0).state, CrafterState::WaitIngredients);
    assert_eq!(t::fluid_put(&mut d.world, E0, 0, 1000 * FLUID_ONE), 30 * FLUID_ONE);
    d.run(1 + 3 * 48);
    assert_eq!(count(&d, E0, role::OUTPUT, "ratchet"), 3);
    assert_eq!(view(&d, E0).state, CrafterState::WaitIngredients);
    // Three crafts of brine fill the machine; the fourth waits inside.
    t::fluid_put(&mut d.world, E0, 0, 1000 * FLUID_ONE);
    d.run(1 + 48);
    assert_eq!((view(&d, E0).state, count(&d, E0, role::OUTPUT, "ratchet")), (CrafterState::OutputFull, 3));
    assert_eq!(t::fluid_take(&mut d.world, E0, 0, u64::MAX), 12 * FLUID_ONE);
    d.run(1);
    assert_eq!((view(&d, E0).state, count(&d, E0, role::OUTPUT, "ratchet")), (CrafterState::Crafting, 4));
}

#[test]
fn chance_and_quality_products_match_their_odds() {
    let mut d = machine("bench-frantic", "sift-ash");
    let (ash, bead) = (d.stack("ash", 0).item, d.stack("glow-bead", 0).item);
    for _ in 0..4000 {
        let st = d.stack("ash", 50);
        t::put(&mut d.world, E0, st);
        d.run(1);
        while !t::take(&mut d.world, E0, 1000).is_empty() {}
    }
    let crafts = view(&d, E0).cycles as f64;
    assert!(crafts > 4000.0);
    let near = |n: u64, p: f64| (n as f64 / crafts - p).abs() < 0.04;
    let s = d.world.stats();
    assert!(near(s.made(ash), 0.5) && near(s.made(bead), 2.0));
    assert!(near(s.made(d.stack("ratchet", 0).item), 0.25));
    assert!(near(s.made(d.stack("plate-blank", 0).item), 1.25));

    let mut d = machine("bench-slow", "press-ratchet");
    d.put(E0, role::MODULES, "tuner-fine", 1);
    d.put(E0, role::INPUT, "plate-blank", 2);
    d.run(61);
    let fine: Vec<_> = d.world.slots(E0, role::OUTPUT).unwrap().iter().filter(|s| s.count > 0).collect();
    assert_eq!((fine.len(), fine[0].quality), (1, QualityId(0)));
}

#[test]
fn draw_is_reported_only_when_it_changes() {
    let mut d = Driver::powered(t::protos());
    d.build("bench-slow", 0, 0);
    d.build("mast", 4, 0);
    d.build("dynamo", 0, 3);
    d.run(1);
    d.recipe(E0, "press-ratchet");
    d.run(1);
    let mast = EntityId(1);
    assert_eq!((view(&d, E0).draw, t::demand(&d.world, mast)), (40, 40));
    d.put(E0, role::INPUT, "plate-blank", 4);
    d.run(1);
    assert_eq!((view(&d, E0).draw, t::demand(&d.world, mast)), (1040, 1040));
    d.run(60); // finish and restart in one tick: no change
    assert_eq!((view(&d, E0).cycles, t::demand(&d.world, mast)), (1, 1040));
    d.run(61);
    assert_eq!(t::demand(&d.world, mast), 40);
    t::set_beacon_effects(&mut d.world, E0, Effects { speed: 10_000, ..Default::default() });
    assert_eq!(view(&d, E0).craft_len, 30 * CLOCK_ONE);
}

/// Recorded in the original: a craft that no other follows costs its own ticks
/// and one more, two in a row without a pause cost that tick only once.
#[test]
fn the_tick_in_which_a_craft_ends_is_paid_for() {
    let mut d = Driver::powered(t::protos());
    d.build("bench-slow", 0, 0);
    d.build("mast", 4, 0);
    d.build("dynamo", 0, 3);
    d.run(1);
    d.recipe(E0, "press-ratchet");
    d.run(1);
    let demand = |w: &World| t::demand(w, EntityId(1));
    for crafts in 1..=2 {
        d.put(E0, role::INPUT, "plate-blank", 2 * crafts);
        d.run(1);
        // What an action puts in starts the machine before the power of that tick is reckoned.
        let (from, mut paid) = (view(&d, E0).cycles, 1);
        while demand(&d.world) == 1040 {
            paid += 1;
            let mut again = World::load(&d.world.save()).unwrap();
            d.run(1);
            again.tick();
            assert_eq!(again.checksum(), d.world.checksum(), "saved in tick {paid}");
        }
        assert_eq!((view(&d, E0).cycles - from, paid), (crafts, 60 * crafts + 1));
        assert_eq!(demand(&d.world), 40);
        d.run(20);
    }
}

#[test]
fn changing_recipe_or_mining_returns_everything() {
    let mut d = machine("bench-slow", "press-ratchet");
    d.put(E0, role::INPUT, "plate-blank", 5);
    d.run(10);
    d.events();
    d.recipe(E0, "string-beads");
    d.run(1);
    let given = |d: &mut Driver| {
        let ev = d.events();
        ev.iter().filter_map(|e| if let Event::GiveItems { stack, .. } = e { Some((stack.item, stack.count)) } else { None }).collect::<Vec<_>>()
    };
    let plate = d.stack("plate-blank", 0).item;
    assert_eq!(given(&mut d), vec![(plate, 2), (plate, 3)]);
    d.run(100); // the cancelled craft must not deliver
    assert_eq!(d.world.stats().made(d.stack("ratchet", 0).item), 0);
    d.act(ActionKind::Mine { entity: E0 });
    d.run(1);
    assert_eq!(given(&mut d), vec![(d.stack("ash", 0).item, 1)]);
    assert_eq!(d.world.crafter_view(E0), None);
    assert_eq!(d.world.entity_at(SurfaceId(0), 1, 1), None);
}

#[test]
fn automation_port_limits_and_waiters() {
    let mut d = machine("bench-slow", "press-ratchet");
    d.build("crate", 5, 0);
    d.build("trough", 7, 0);
    d.run(1);
    let (crate_, arm) = (EntityId(1), EntityId(2));
    let plate = d.stack("plate-blank", 40);
    assert_eq!(t::wants(&d.world, E0, plate.item), 4);
    assert_eq!(t::wants(&d.world, E0, d.stack("ash", 1).item), 0);
    assert_eq!(t::wants(&d.world, crate_, plate.item), 400);
    assert_eq!(t::put(&mut d.world, E0, plate), 40); // a full hand may overshoot
    assert!(t::wait_room(&mut d.world, arm, E0, plate.item));
    d.world.set_timing(false);
    d.run(1); // machine starts, room appears
    assert_eq!(d.world.stage_times().woken, 1);
    d.run(1); // the waiter sees it a tick later
    assert_eq!(d.world.stage_times().woken, 2);
    assert!(t::wait_supply(&mut d.world, arm, E0));
    assert!(t::wait_supply(&mut d.world, arm, crate_)); // replaces the first
    d.run(55); // short of the end of the craft
    assert_eq!(d.world.stage_times().woken, 2);
    d.act(ActionKind::Mine { entity: crate_ }); // a vanished target wakes its waiters
    d.run(1);
    assert_eq!(d.world.stage_times().woken, 3);
}

#[test]
fn a_blackout_costs_nothing_and_ends_exactly() {
    let mut d = Driver::new(t::protos());
    let n = 500;
    (0..n).for_each(|i| d.build("bench-slow", i * 3, 0));
    d.run(1);
    let grid = t::add_clock(&mut d.world);
    for i in 0..n as u32 {
        t::rehome(&mut d.world, EntityId(i), grid);
        d.recipe(EntityId(i), "press-ratchet");
        d.put(EntityId(i), role::INPUT, "plate-blank", 2);
    }
    d.run(26); // of 60 ticks, at full power
    t::set_clock_step(&mut d.world, grid, 0);
    d.world.set_timing(false);
    d.run(100); // every wheel event fires short once and moves to the queue
    let s = d.world.stage_times().clone();
    assert_eq!((s.events_fired, s.deferred, s.popped), (500, 500, 0));
    d.world.set_timing(false);
    d.run(1000);
    let s = d.world.stage_times().clone();
    assert_eq!((s.events_fired, s.deferred, s.popped, s.woken), (0, 0, 0, 0));
    // 34 ticks of work left; at 3/8 speed that is 90.7 ticks.
    t::set_clock_step(&mut d.world, grid, CLOCK_ONE * 3 / 8);
    let made = |d: &Driver| d.world.stats().made(d.stack("ratchet", 0).item);
    d.run(90);
    assert_eq!(made(&d), 0);
    d.run(1);
    assert_eq!((made(&d), d.world.stage_times().popped), (500, 500));
}

#[test]
fn arms_stop_feeding_long_before_a_machine_stops() {
    let mut d = machine("bench-slow", "press-ratchet");
    let plate = d.stack("plate-blank", 1).item;
    d.put(E0, role::INPUT, "plate-blank", 6);
    d.run(61);
    // One ratchet a craft and stock for two crafts: two ratchets are enough.
    assert_eq!((count(&d, E0, role::OUTPUT, "ratchet"), t::wants(&d.world, E0, plate) > 0), (1, true));
    d.run(60);
    assert_eq!((count(&d, E0, role::OUTPUT, "ratchet"), t::wants(&d.world, E0, plate)), (2, 0));
    // The bench itself goes on.
    d.put(E0, role::INPUT, "plate-blank", 2);
    d.run(61);
    assert_eq!((count(&d, E0, role::OUTPUT, "ratchet"), count(&d, E0, role::INPUT, "plate-blank")), (3, 0));
    d.take(E0, role::OUTPUT, 2);
    d.run(1);
    assert!(t::wants(&d.world, E0, plate) > 0);
}

#[test]
fn a_bonus_that_does_not_fit_stops_the_craft_where_it_is() {
    let mut d = machine("bench-slow", "press-ratchet");
    d.put(E0, role::MODULES, "tuner-yield", 1);
    let len = view(&d, E0).craft_len / CLOCK_ONE;
    d.put(E0, role::INPUT, "plate-blank", 200);
    // Ten crafts to a bonus. Keep the output one short of full until the bar is
    // about to fill up, then full.
    let id = d.stack("ratchet", 1);
    d.run(5);
    while count(&d, E0, role::OUTPUT, "ratchet") < 50 {
        d.run(1);
    }
    d.run(2 * len);
    let v = view(&d, E0);
    assert_eq!((v.state, count(&d, E0, role::OUTPUT, "ratchet")), (CrafterState::OutputFull, 50));
    d.run(300);
    assert_eq!((view(&d, E0).progress, view(&d, E0).bonus_progress), (v.progress, v.bonus_progress));
    let before = d.world.stats().made(id.item);
    d.take(E0, role::OUTPUT, 5);
    d.run(1);
    assert_eq!((view(&d, E0).state, d.world.stats().made(id.item)), (CrafterState::Crafting, before + 1));
}
