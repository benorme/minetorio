//! Arms that burn fuel, held to what was recorded. The claw takes 34.7 kJ for a
//! swing of 38 ticks and comes with 500 kJ; a brick of peat holds 300 kJ.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

/// A claw at (5, 5) from a crate north of it to a bin south of it.
fn yard() -> (Driver, EntityId, EntityId, EntityId) {
    let mut d = Driver::new(t::protos());
    d.build("crate", 5, 4);
    d.build("bin", 5, 6);
    d.build("claw-coal", 5, 5);
    d.run(1);
    let (from, to, arm) = (d.at(5, 4), d.at(5, 6), d.at(5, 5));
    (d, from, arm, to)
}
fn fuel(d: &Driver, e: EntityId) -> u32 {
    d.count(e, role::FUEL, "peat-brick")
}
/// Nothing in the world does anything.
fn quiet(d: &mut Driver) -> bool {
    d.world.set_timing(false);
    d.run(200);
    d.world.stage_times().woken + d.world.stage_times().events_fired == 0
}
fn angle(d: &Driver, arm: EntityId) -> (u16, u16) {
    let p = d.world.arm(arm).unwrap();
    (p.rotation, p.extension)
}

/// Recorded: 7 pieces, the last in tick 495, and then it stands in mid-swing.
#[test]
fn a_new_one_makes_seven_trips_and_stops_in_mid_swing() {
    let (mut d, from, arm, to) = yard();
    d.put(from, role::MAIN, "ratchet", 50);
    d.run(700);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 7);
    assert!(d.world.arm_is_dry(arm));
    assert_eq!(d.world.arm(arm).unwrap().state, ArmState::ToDrop);
    let stands = angle(&d, arm);
    assert!(quiet(&mut d), "it costs nothing to be out of fuel");
    assert_eq!(angle(&d, arm), stands);

    // It goes on from there as soon as it is given some.
    d.put(arm, role::FUEL, "peat-brick", 1);
    d.run(2);
    assert!(!d.world.arm_is_dry(arm));
    assert_eq!(fuel(&d, arm), 0);
    let (a, b) = (angle(&d, arm).0, stands.0);
    assert!((a as i16).wrapping_sub(b as i16).unsigned_abs() < 3000, "no jump");
    d.run(700);
    // 300 kJ are for eight swings and a half: four more get there, a fifth does not.
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 11);
    assert!(d.world.arm_is_dry(arm));
}

#[test]
fn waiting_costs_no_fuel() {
    let (mut d, from, arm, to) = yard();
    let heat = d.world.arm_heat(arm);
    d.run(5000);
    assert_eq!(d.world.arm_heat(arm), heat);
    d.put(from, role::MAIN, "ratchet", 50);
    d.run(700);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 7);
}

/// It takes fuel before goods, but only when the slot is empty, a hand full, and
/// the last there is in the chest.
#[test]
fn it_fetches_its_own_fuel_out_of_the_chest() {
    let (mut d, from, arm, to) = yard();
    d.put(from, role::MAIN, "peat-brick", 3);
    d.put(from, role::MAIN, "ratchet", 50);
    d.run(66);
    assert_eq!((fuel(&d, arm), d.count(from, role::MAIN, "peat-brick")), (1, 2));
    assert_eq!(d.count(to, role::MAIN, "peat-brick") + d.count(to, role::MAIN, "ratchet"), 0);
    d.run(5000);
    // The arm burnt all three. Of 1,400 kJ three trips to itself took twice 67.2
    // each, the rest is for 14 there and back at 69.4.
    let (bricks, plates) = (d.count(to, role::MAIN, "peat-brick"), d.count(to, role::MAIN, "ratchet"));
    assert_eq!((d.count(from, role::MAIN, "peat-brick"), bricks, fuel(&d, arm)), (0, 0, 0));
    assert_eq!(plates, 14);
    assert!(d.world.arm_is_dry(arm));
}

/// Two arms of the kind keep each other alive; a burner drill is kept in fuel.
#[test]
fn it_gives_fuel_to_what_burns_it() {
    let (mut d, from, arm, _) = yard();
    d.build("bin", 6, 5);
    d.build_dir("claw-coal", 5, 3, Dir::N);
    d.run(1);
    let above = d.at(5, 3);
    d.put(above, role::FUEL, "peat-brick", 2);
    d.build("crate", 5, 2);
    d.run(1);
    let top = d.at(5, 2);
    d.put(top, role::MAIN, "peat-brick", 100);
    d.run(6000);
    // The upper one feeds itself and the crate between; the lower lives on that.
    assert!(!d.world.arm_is_dry(above) && !d.world.arm_is_dry(arm));
    assert!(d.count(from, role::MAIN, "peat-brick") + fuel(&d, arm) > 0);

    let mut d = Driver::new(t::protos());
    d.build("crate", 5, 4);
    d.build("claw-coal", 5, 5);
    d.build("auger-coal", 4, 6);
    d.run(1);
    d.put(d.at(5, 4), role::MAIN, "peat-brick", 40);
    d.run(3000);
    assert_eq!(fuel(&d, d.at(4, 6)), 5, "as many as an arm brings");
    assert_eq!(fuel(&d, d.at(5, 5)), 1);
    assert_eq!(d.count(d.at(5, 4), role::MAIN, "peat-brick"), 34);
}

/// It cannot help itself, but another arm can, up to five pieces.
#[test]
fn another_arm_revives_it() {
    let (mut d, from, arm, to) = yard();
    d.put(from, role::MAIN, "ratchet", 200);
    d.run(700);
    assert!(d.world.arm_is_dry(arm));
    d.build_dir("claw", 6, 5, Dir::E);
    d.build("crate", 7, 5);
    d.run(1);
    d.put(d.at(7, 5), role::MAIN, "peat-brick", 40);
    d.run(400);
    assert_eq!(fuel(&d, arm), 5);
    let was = d.count(to, role::MAIN, "ratchet");
    d.run(3800);
    assert_eq!(fuel(&d, arm), 5);
    assert_eq!(d.count(to, role::MAIN, "ratchet") - was, 50, "one trip in 76 ticks");
}

/// Recorded: plates from the near lane, but fuel for itself from the far one.
#[test]
fn from_a_belt_it_takes_fuel_for_itself_first() {
    let mut d = Driver::new(t::protos());
    for x in 0..6 {
        d.build_dir("slatway", x, 4, Dir::E);
    }
    d.build("claw-coal", 5, 5);
    d.build("bin", 5, 6);
    for (x, y, dir, what) in [(1, 3, Dir::N, "ratchet"), (1, 5, Dir::S, "peat-brick")] {
        d.build_dir("claw", x, y, dir);
        d.build("crate", x, if y == 3 { 2 } else { 6 });
        d.run(1);
        d.put(d.at(x, if y == 3 { 2 } else { 6 }), role::MAIN, what, 200);
    }
    d.run(12_000);
    let (arm, bin) = (d.at(5, 5), d.at(5, 6));
    assert!(!d.world.arm_is_dry(arm));
    // A brick is good for two trips and a bit after its own; what it came with for
    // seven. How many it makes is held to the game by the bench's scene.
    let plates = d.count(bin, role::MAIN, "ratchet");
    assert!(plates > 90, "{plates}");
    assert_eq!(d.count(bin, role::MAIN, "peat-brick"), 0);
}

/// Whatever it is doing, a saved and loaded world goes on alike, tick by tick.
#[test]
fn it_survives_saving_at_any_moment() {
    let (mut d, from, arm, _) = yard();
    d.put(from, role::MAIN, "peat-brick", 2);
    d.put(from, role::MAIN, "ratchet", 50);
    let mut other = d.resume(World::load(&d.world.save()).unwrap());
    let mut seen_dry = false;
    for tick in 0..2500 {
        d.run(1);
        other.run(1);
        assert_eq!(d.world.checksum(), other.world.checksum(), "tick {tick}");
        if tick % 7 == 0 {
            other = d.resume(World::load(&d.world.save()).unwrap());
        }
        if d.world.arm_is_dry(arm) && !seen_dry {
            seen_dry = true;
            for w in [&mut d, &mut other] {
                w.put(arm, role::FUEL, "peat-brick", 2);
            }
        }
    }
    assert!(seen_dry);
}

#[test]
fn a_player_takes_the_fuel_and_gets_it_back_with_the_arm() {
    let (mut d, _, arm, _) = yard();
    d.put(arm, role::FUEL, "peat-brick", 50);
    d.run(1);
    assert_eq!(fuel(&d, arm), 50);
    d.put(arm, role::FUEL, "ratchet", 1);
    d.take(arm, role::FUEL, 10);
    d.run(1);
    assert_eq!((fuel(&d, arm), d.count(arm, role::FUEL, "ratchet")), (40, 0));
    d.act(ActionKind::Mine { entity: arm });
    d.events();
    d.run(1);
    let back: u32 = d.events().iter().filter_map(|e| match e {
        Event::GiveItems { stack, .. } if stack.item == d.stack("peat-brick", 0).item => Some(stack.count),
        _ => None,
    }).sum();
    assert_eq!(back, 40);
}

/// Recorded: the hand of a newly built one stands 0.7 of a tile out, reaches its
/// pickup point in 8 ticks and burns 14 kJ for that; then it waits for free.
#[test]
fn a_new_one_reaches_out_first() {
    let mut d = Driver::new(t::protos());
    d.build("crate", 5, 4);
    d.build("bin", 5, 6);
    d.build("claw-coal", 5, 5);
    let arm = loop {
        d.run(1);
        if d.world.entity_at(SurfaceId(0), 5, 5).is_some() {
            break d.at(5, 5);
        }
    };
    let far = |d: &Driver| angle(d, arm).1;
    let mut seen = vec![far(&d)];
    for _ in 0..12 {
        d.run(1);
        seen.push(far(&d));
    }
    let out = seen[12];
    assert!((seen[0] as f64 / out as f64 - 0.7).abs() < 0.04, "{seen:?}");
    assert!(seen.windows(2).all(|w| w[0] <= w[1]), "{seen:?}");
    let arrived = seen.iter().position(|&r| r == out).unwrap();
    assert!((7..=8).contains(&arrived), "{seen:?}");
    let left = d.world.arm_heat(arm).unwrap() / 1_000_000_000;
    assert!((485..=486).contains(&left), "{left} kJ");
    assert!(quiet(&mut d));
}
