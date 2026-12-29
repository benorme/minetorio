//! Arms, belts, drills, labs and power, tick-exact, on invented prototypes.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

fn made(d: &Driver, item: &str) -> u64 {
    d.world.stats().made(d.stack(item, 0).item)
}
fn on_belts(d: &Driver) -> u32 {
    d.world.belt_net(S).unwrap().stats().items
}
/// Item names on the belts of a rectangle.
fn items_in(d: &Driver, x0: i32, y0: i32, w: i32, h: i32) -> Vec<(Pos, ItemId)> {
    let mut v = vec![];
    d.world.visit_belt_items(S, surface::TileRect { x0, y0, w, h }, |i| v.push((i.pos, i.payload.item())));
    v
}

/// bin (0,0) -> arm (1,0) -> bin (2,0). An arm picks from its front, so facing
/// west it takes from the bin on the left.
fn bins(arm: &str) -> Driver {
    let mut d = Driver::new(t::protos());
    d.build("bin", 0, 0);
    d.build_dir(arm, 1, 0, Dir::W);
    d.build("bin", 2, 0);
    d.run(10); // its hand is reached out first
    d
}

#[test]
fn chest_to_chest_cycle_is_two_whole_swings() {
    for (arm, half) in [("claw-slow", 35), ("claw", 12)] {
        let mut d = bins(arm);
        let (from, to) = (d.at(0, 0), d.at(2, 0));
        assert_eq!(d.world.arm_numbers(d.at(1, 0)), Some((half as u32, 1)));
        d.put(from, role::MAIN, "ratchet", 200);
        d.run(1); // picks up in this tick
        assert_eq!(d.count(from, role::MAIN, "ratchet"), 199);
        for n in 1..=5 {
            d.run(half - 1);
            assert_eq!(d.count(to, role::MAIN, "ratchet"), n - 1, "{arm}");
            d.run(1);
            assert_eq!(d.count(to, role::MAIN, "ratchet"), n, "{arm}");
            d.run(half);
        }
    }
}

#[test]
fn hand_size_follows_research_and_the_players_limit() {
    let mut d = bins("claw-bulk");
    let (from, arm, to) = (d.at(0, 0), d.at(1, 0), d.at(2, 0));
    let tech = d.world.protos().tech("broad-claws").unwrap();
    d.build("study", 5, 0);
    d.run(1);
    let lab = d.at(5, 0);
    d.put(lab, role::INPUT, "ratchet", 10);
    d.act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech, queue: false });
    // Four units of half a second.
    d.run(1 + 119);
    assert_eq!(d.world.force(tp_sim::testing::PLAYER).unwrap().levels[tech.idx()], 0);
    d.run(1);
    assert_eq!(d.world.force(tp_sim::testing::PLAYER).unwrap().levels[tech.idx()], 1);
    assert!(d.events().iter().any(|e| e.tech() == Some(tech)));
    assert_eq!(d.world.arm_numbers(arm).unwrap().1, 6);
    d.put(from, role::MAIN, "ratchet", 100);
    d.run(1 + 13);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 6);
    d.act(ActionKind::SetInserter { entity: arm, limit: 2, leave_listed: false, lanes: 0 });
    d.run(26 + 26);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 6 + 2 + 2);
}

#[test]
fn filters_let_through_or_leave_alone() {
    let mut d = bins("claw");
    let (from, arm, to) = (d.at(0, 0), d.at(1, 0), d.at(2, 0));
    let ash = d.stack("ash", 1).item;
    d.act(ActionKind::SetFilter { entity: arm, role: role::MAIN, slot: 2, item: ash });
    d.put(from, role::MAIN, "ratchet", 5);
    d.put(from, role::MAIN, "ash", 5);
    d.run(400);
    assert_eq!((d.count(to, role::MAIN, "ash"), d.count(to, role::MAIN, "ratchet")), (5, 0));
    assert_eq!(d.world.filter(arm, role::MAIN, 2), ash);
    d.put(from, role::MAIN, "ash", 5);
    d.act(ActionKind::SetInserter { entity: arm, limit: 0, leave_listed: true, lanes: 0 });
    d.run(400);
    assert_eq!((d.count(to, role::MAIN, "ash"), d.count(to, role::MAIN, "ratchet")), (5, 5));
}

/// Qualities are numbered by name, and what comes out of the ground has the
/// plain one, whatever its number: no recipe for plain things takes another.
#[test]
fn what_is_mined_has_the_plain_quality() {
    let mut d = Driver::new(t::protos());
    let plain = d.world.protos().plain();
    assert_ne!(plain, QualityId(0));
    d.ore(0, 0, 5, 5, 1000);
    // auger -> kiln -> arm -> bench -> arm -> bin
    d.build_dir("auger", 2, 2, Dir::E);
    d.build("kiln", 5, 3);
    d.build_dir("claw", 7, 3, Dir::W);
    d.build("bench-quick", 8, 2);
    d.build_dir("claw", 11, 3, Dir::W);
    d.build("bin", 12, 3);
    d.run(1);
    let (kiln, bench, bin) = (d.at(5, 3), d.at(8, 2), d.at(12, 3));
    d.recipe(bench, "press-ratchet");
    d.put(kiln, role::FUEL, "peat-brick", 50);
    d.run(6000);
    let got: Vec<ItemStack> = d.world.slots(bin, role::MAIN).unwrap().iter().map(|s| s.stack()).filter(|s| s.count > 0).collect();
    assert!(got.iter().map(|s| s.count).sum::<u32>() > 5, "{got:?}");
    assert!(got.iter().all(|s| s.quality == plain), "{got:?}");
}

/// A drill's modules count like a machine's. Seen in the game: 118 better pieces
/// among 1,199 with four modules, none without.
#[test]
fn a_drill_with_quality_modules_finds_better_pieces() {
    let mut d = Driver::new(t::protos());
    let plain = d.world.protos().plain();
    d.ore(0, 0, 5, 5, 1000);
    d.build_dir("auger", 1, 1, Dir::E);
    d.build("bin", 4, 2);
    d.run(1);
    let (auger, bin) = (d.at(1, 1), d.at(4, 2));
    let got = |d: &Driver, better: bool| -> u32 {
        d.world.slots(bin, role::MAIN).unwrap().iter().filter(|s| (s.quality != plain) == better).map(|s| s.count).sum()
    };
    d.run(2000);
    let before = got(&d, false);
    assert!(before > 5 && got(&d, true) == 0);
    // One that is always a step better.
    d.put(auger, role::MODULES, "tuner-fine", 1);
    d.run(2000);
    assert!(got(&d, true) > 5);
    // At most what was in the drill when the module came.
    assert!(got(&d, false) <= before + 1);
}

/// Seen in the game behind a machine that makes gears faster than the arm swings:
/// five every 48 ticks, and never less than a full hand.
#[test]
fn a_patient_arm_leaves_with_a_full_hand_only() {
    let loads = |arm: &str| {
        let mut d = Driver::new(t::protos());
        d.build("bench-quick", 0, 0);
        d.build_dir(arm, 3, 1, Dir::W);
        d.build("bin", 4, 1);
        d.run(1);
        let (bench, bin) = (d.at(0, 0), d.at(4, 1));
        d.recipe(bench, "press-ratchet");
        d.put(bench, role::INPUT, "plate-blank", 100);
        let (mut had, mut loads) = (0, vec![]);
        for _ in 0..1500 {
            d.run(1);
            let has = d.count(bin, role::MAIN, "ratchet");
            if has > had {
                loads.push(has - had);
            }
            had = has;
        }
        // It sleeps while it waits.
        d.world.set_timing(false);
        d.run(200);
        let s = d.world.stage_times();
        assert_eq!((s.events_fired, s.woken), (0, 0), "{arm}");
        loads
    };
    assert!(loads("claw").iter().all(|&n| n == 1));
    let got = loads("claw-patient");
    assert!(got.len() >= 5 && got.iter().all(|&n| n == 5), "{got:?}");
}

#[test]
fn a_patient_arm_waits_over_a_belt_too() {
    let mut d = belt_line(12);
    d.build("bin", 1, -1);
    d.build("claw-slow", 1, 0);
    d.build_dir("claw-patient", 8, 0, Dir::S);
    d.build("bin", 8, -1);
    d.run(1);
    let (from, to) = (d.at(1, -1), d.at(8, -1));
    d.put(from, role::MAIN, "ratchet", 13);
    for _ in 0..3000 {
        d.run(1);
        assert_eq!(d.count(to, role::MAIN, "ratchet") % 5, 0);
    }
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 10);
    // Three are in the hand and stay there; more of them set it going again.
    d.put(from, role::MAIN, "ratchet", 2);
    d.run(600);
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 15);
}

/// Onto a belt it lays its hand, and keeps in it what is left of the source if
/// that does not fill it. With piles on the belt it takes whole piles only.
#[test]
fn a_patient_arm_lays_full_hands_on_a_belt() {
    let mut d = belt_line(20);
    d.build("bin", 1, -1);
    d.build("claw-patient", 1, 0);
    d.build("study", 12, 5);
    d.run(1);
    let (bin, arm, study) = (d.at(1, -1), d.at(1, 0), d.at(12, 5));
    let held = |d: &Driver| d.world.arm(arm).unwrap().held.count;
    d.put(bin, role::MAIN, "ratchet", 7);
    d.run(600);
    assert_eq!((d.count(bin, role::MAIN, "ratchet"), held(&d)), (0, 2));
    d.run(1200);
    assert_eq!(held(&d), 2);
    // Three more fill it.
    d.put(bin, role::MAIN, "ratchet", 3);
    d.run(200);
    assert_eq!((d.count(bin, role::MAIN, "ratchet"), held(&d)), (0, 0));
    // Piles of two, and a hand that is held to five: it takes four.
    let tech = d.world.protos().tech("broad-claws").unwrap();
    d.act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech, queue: false });
    d.put(study, role::INPUT, "ratchet", 50);
    d.act(ActionKind::SetInserter { entity: arm, limit: 5, leave_listed: false, lanes: 0 });
    d.run(400);
    d.put(bin, role::MAIN, "ratchet", 20);
    let mut most = 0;
    for _ in 0..200 {
        d.run(1);
        most = most.max(held(&d));
    }
    assert_eq!(most, 4);
}

/// Lava, or the space around a platform: an arm over it throws its whole hand
/// away and has room for ever.
#[test]
fn an_arm_throws_where_the_ground_swallows() {
    let mut d = Driver::new(t::protos());
    let [turf, pit] = ["turf", "pit"].map(|n| d.world.protos().tile(n).unwrap());
    let ground = |d: &mut Driver, t: TileId| d.act(ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles: vec![t; 1024] });
    ground(&mut d, turf);
    d.build("bin", 4, 4);
    d.build_dir("claw", 5, 4, Dir::W);
    d.run(1);
    let (from, arm) = (d.at(4, 4), d.at(5, 4));
    let left = |d: &Driver| d.count(from, role::MAIN, "ratchet");
    // Bare ground: one lies there and one is in its hand.
    d.put(from, role::MAIN, "ratchet", 20);
    d.run(100);
    assert_eq!((left(&d), d.world.arm(arm).unwrap().held.count, d.world.lying().count()), (18, 1, 1));
    // The ground becomes a pit under its hand: one every two swings.
    ground(&mut d, pit);
    d.run(1);
    assert_eq!((d.world.arm(arm).unwrap().held.count, d.world.lying().count()), (0, 0), "both gone");
    for n in 1..=4 {
        d.run(12);
        assert_eq!((left(&d), d.world.arm(arm).unwrap().held.count), (18 - n, 1));
        d.run(12);
        assert_eq!(d.world.arm(arm).unwrap().held.count, 0, "gone in the tick it arrives");
    }
    // Neither made nor used: the game's statistics do not have it either.
    let item = d.stack("ratchet", 0).item;
    assert_eq!((d.world.stats().made(item), d.world.stats().used(item)), (0, 0));
    // Loaded, saved and loaded again it goes on as if nothing had been.
    let mut e = d.resume(World::load(&d.world.save()).unwrap());
    d.run(100);
    e.run(100);
    assert_eq!(d.world.checksum(), e.world.checksum());
    // Filled up again it lays one down, and takes nothing more.
    ground(&mut d, turf);
    d.run(60);
    let rest = left(&d);
    d.run(200);
    assert!(rest > 0 && left(&d) == rest, "{rest}");
    ground(&mut d, pit);
    d.run(24 * (rest as u64 + 2));
    assert_eq!(left(&d), 0);
    // Empty source: it sleeps until there is something to take.
    let before = d.world.stage_times().woken;
    d.run(500);
    assert_eq!(d.world.stage_times().woken, before);
    d.put(from, role::MAIN, "ratchet", 1);
    d.run(24);
    assert_eq!(left(&d), 0);
}

/// Off a belt it fills its hand first, as for any target.
#[test]
fn an_arm_throws_from_a_belt() {
    let mut d = Driver::new(t::protos());
    let pit = d.world.protos().tile("pit").unwrap();
    let row = |y: usize| if y == 7 { pit } else { TileId::NONE };
    d.act(ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles: (0..1024).map(|i| row(i / 32)).collect() });
    d.build("bin", 1, 5);
    d.build_dir("claw", 2, 5, Dir::W);
    for x in 3..12 {
        d.build_dir("slatway", x, 5, Dir::E);
    }
    d.build_dir("claw-bulk", 11, 6, Dir::N);
    d.run(1);
    let from = d.at(1, 5);
    d.put(from, role::MAIN, "ratchet", 60);
    d.run(4000);
    assert_eq!(d.count(from, role::MAIN, "ratchet"), 0);
    assert_eq!((on_belts(&d), d.world.arm(d.at(11, 6)).unwrap().held.count), (0, 0));
}

/// A belt running east from (0,1) with an arm above it at (x,0).
fn belt_line(len: i32) -> Driver {
    let mut d = Driver::new(t::protos());
    for x in 0..len {
        d.build_dir("slatway", x, 1, Dir::E);
    }
    d
}

#[test]
fn arms_load_and_unload_belts() {
    let mut d = belt_line(20);
    // Facing north an arm takes from above and drops below.
    d.build("bin", 1, -1);
    d.build("claw", 1, 0);
    // Facing south it takes from the belt.
    d.build_dir("claw", 15, 0, Dir::S);
    d.build("bin", 15, -1);
    d.run(1);
    let (from, to) = (d.at(1, -1), d.at(15, -1));
    d.put(from, role::MAIN, "ratchet", 50);
    d.run(14);
    assert_eq!(on_belts(&d), 1);
    // Dropped past the centre line: the lane on the far (right) side.
    let (p, _) = items_in(&d, 0, 1, 20, 1)[0];
    assert_eq!(p.y, FX + FX / 2 + 60);
    d.run(2000);
    assert_eq!((d.count(from, role::MAIN, "ratchet"), d.count(to, role::MAIN, "ratchet")), (0, 50));
    assert_eq!(on_belts(&d), 0);
    d.world.set_timing(false);
    d.run(200);
    let s = d.world.stage_times();
    assert_eq!((s.events_fired, s.woken), (0, 0));
}

#[test]
fn arms_drop_only_where_there_is_room() {
    let mut d = belt_line(6);
    for x in 0..6 {
        d.build("bin", x, -1);
        d.build("claw", x, 0);
    }
    d.run(1);
    (0..6).for_each(|x| d.put(d.at(x, -1), role::MAIN, "ratchet", 100));
    d.run(1500);
    // One lane from the end to a little before the first drop point. Whoever
    // drops looks only ahead, so an item or two stand closer than usual.
    let mut xs: Vec<i32> = items_in(&d, 0, 1, 6, 1).iter().map(|i| i.0.x).collect();
    xs.sort_unstable();
    assert_eq!(on_belts(&d), (6 * 256 - 128) / 64 + 2, "{xs:?}");
    assert!(xs[0] > 128 - 64 && xs.windows(2).all(|w| w[1] - w[0] >= 8), "{xs:?}");
    assert!(xs.windows(2).filter(|w| w[1] - w[0] < 64).count() <= 5, "{xs:?}");
    // Jammed: every arm asleep with a full hand.
    d.world.set_timing(false);
    d.run(300);
    let s = d.world.stage_times();
    assert_eq!((s.events_fired, s.woken, s.popped), (0, 0, 0));
    assert_eq!(d.world.belt_net(S).unwrap().stats().awake, 0);
    for x in 0..6 {
        assert_eq!(d.world.arm(d.at(x, 0)).unwrap().state, ArmState::AtDrop);
    }
}

#[test]
fn an_arm_waits_beside_a_standing_lane_of_unwanted_items() {
    let mut d = belt_line(8);
    d.build("bin", 0, -1);
    d.build("claw", 0, 0);
    d.build_dir("claw", 5, 0, Dir::S);
    d.build("bin", 5, -1);
    d.run(1);
    let (from, arm, to) = (d.at(0, -1), d.at(5, 0), d.at(5, -1));
    let bead = d.stack("glow-bead", 1).item;
    d.act(ActionKind::SetFilter { entity: arm, role: role::MAIN, slot: 0, item: bead });
    d.put(from, role::MAIN, "ash", 50);
    d.run(1500);
    d.put(from, role::MAIN, "glow-bead", 5);
    d.run(100);
    d.world.set_timing(false);
    d.run(300);
    let s = d.world.stage_times();
    assert_eq!((s.events_fired, s.woken), (0, 0), "nothing polls");
    // Let the lane run off the end into a bin: the beads come by.
    d.build_dir("claw", 8, 1, Dir::W);
    d.build("bin", 9, 1);
    d.run(3000);
    // Taking one pulls the queue up, so not every one is caught.
    assert!(d.count(to, role::MAIN, "glow-bead") >= 3);
    assert_eq!(d.count(to, role::MAIN, "ash"), 0);
}

#[test]
fn a_target_can_vanish_mid_swing_and_come_back() {
    let mut d = bins("claw");
    let (from, arm, to) = (d.at(0, 0), d.at(1, 0), d.at(2, 0));
    d.put(from, role::MAIN, "ratchet", 3);
    d.run(1 + 5);
    d.act(ActionKind::Mine { entity: to });
    d.run(100);
    let pose = d.world.arm(arm).unwrap();
    assert_eq!((pose.state, pose.held.count), (ArmState::AtDrop, 1));
    d.build("bin", 2, 0);
    d.run(1);
    assert_eq!(d.count(d.at(2, 0), role::MAIN, "ratchet"), 1);
    d.act(ActionKind::Mine { entity: from }); // the other one, on the way back
    d.run(100);
    assert_eq!(d.world.arm(arm).unwrap().state, ArmState::AtPickup);
    d.build("bin", 0, 0);
    d.run(1);
    d.put(d.at(0, 0), role::MAIN, "ratchet", 1);
    d.run(14);
    assert_eq!(d.count(d.at(2, 0), role::MAIN, "ratchet"), 2);
}

#[test]
fn a_pose_moves_from_pickup_to_drop() {
    let mut d = bins("claw");
    let arm = d.at(1, 0);
    d.put(d.at(0, 0), role::MAIN, "ratchet", 1);
    d.run(1);
    let at = |d: &Driver| d.world.arm(arm).unwrap();
    assert_eq!((at(&d).rotation, at(&d).extension), (49152, 256)); // west
    let mut last = 0;
    for _ in 0..11 {
        d.run(1);
        let gone = at(&d).rotation.wrapping_sub(49152);
        assert!(gone > last && at(&d).held.count == 1);
        last = gone;
    }
    d.run(1);
    assert_eq!(at(&d).rotation, 16384); // east, dropped, about to return
    assert!(at(&d).held.is_empty());
}

#[test]
fn a_furnace_line_keeps_its_rate() {
    // Murk by belt to a kiln, plates out to a bin: 3.2 s each.
    let mut d = belt_line(12);
    d.build("bin", 0, -1);
    d.build("claw", 0, 0);
    d.build("claw", 6, 2); // takes from the belt above, drops below
    d.build("kiln", 6, 3);
    d.build("claw", 6, 5);
    d.build("bin", 6, 6);
    d.run(1);
    let kiln = d.at(6, 3);
    d.put(d.at(0, -1), role::MAIN, "murk-lump", 400);
    for _ in 0..4 {
        d.put(kiln, role::FUEL, "peat-brick", 50);
        d.run(1920);
    }
    let before = d.count(d.at(6, 6), role::MAIN, "plate-blank");
    d.put(kiln, role::FUEL, "peat-brick", 50);
    d.run(192 * 10);
    assert_eq!(d.count(d.at(6, 6), role::MAIN, "plate-blank") - before, 10);
}

#[test]
fn an_assembler_fed_by_belt_never_starves() {
    let mut d = belt_line(12);
    d.build("bin", 0, -1);
    d.build("claw", 0, 0);
    d.build("claw", 6, 2);
    d.build("bench-slow", 5, 3); // one ratchet from two plates every 60 ticks
    d.build("claw", 6, 6);
    d.build("bin", 6, 7);
    d.run(1);
    let bench = d.at(6, 3);
    d.recipe(bench, "press-ratchet");
    d.put(d.at(0, -1), role::MAIN, "plate-blank", 1000);
    d.run(1000);
    let before = d.world.crafter_view(bench).unwrap().cycles;
    d.run(6000);
    assert_eq!(d.world.crafter_view(bench).unwrap().cycles - before, 100);
    // Stock stays near the automation limit.
    assert!(d.count(bench, role::INPUT, "plate-blank") <= 5);
}

#[test]
fn two_ingredients_from_one_chest_do_not_lock_up() {
    let mut d = Driver::new(t::protos());
    d.build("bin", 1, -2);
    d.build("claw", 1, -1);
    d.build("bench-mid", 0, 0);
    d.run(1);
    let (bin, bench) = (d.at(1, -2), d.at(1, 1));
    d.recipe(bench, "string-beads"); // a ratchet and three plates
    d.put(bin, role::MAIN, "plate-blank", 100);
    d.run(600);
    assert_eq!(d.world.crafter_view(bench).unwrap().cycles, 0);
    d.world.set_timing(false);
    d.run(100);
    assert_eq!(d.world.stage_times().woken, 0);
    // The arm sleeps on both sides, so the missing part gets through.
    d.put(bin, role::MAIN, "ratchet", 5);
    for _ in 0..20 {
        d.run(100);
        // Or the arm stops feeding a bench with that many beads in it.
        t::take(&mut d.world, bench, 1000);
    }
    assert_eq!(d.world.crafter_view(bench).unwrap().cycles, 5);
}

#[test]
fn drills_mine_their_area_onto_a_belt_and_run_dry() {
    let mut d = belt_line(8);
    d.build_dir("auger", 2, 2, Dir::N); // drops on the belt above
    d.ore(1, 1, 5, 5, 3); // 75 lumps, two seconds each
    d.run(119); // the tick it starts in counts
    assert_eq!(made(&d, "murk-lump"), 0);
    d.run(1);
    assert_eq!((made(&d, "murk-lump"), on_belts(&d)), (1, 0));
    d.run(1); // handed over a tick later
    assert_eq!((made(&d, "murk-lump"), on_belts(&d)), (1, 1));
    d.build("bin", 7, -1);
    d.build_dir("claw", 7, 0, Dir::S);
    d.run(120 * 80);
    assert_eq!(made(&d, "murk-lump"), 75);
    assert_eq!(d.count(d.at(7, -1), role::MAIN, "murk-lump"), 75);
    let gone = d.events().iter().filter(|e| matches!(e, Event::OreGone { .. })).count();
    assert_eq!(gone, 25);
    let auger = d.at(3, 3);
    assert_eq!(d.world.drill_view(auger).unwrap().state, DrillState::NoOre);
    d.world.set_timing(false);
    d.run(100);
    assert_eq!(d.world.stage_times().woken + d.world.stage_times().events_fired, 0);
    d.ore(3, 3, 1, 1, 1);
    d.run(121);
    assert_eq!(made(&d, "murk-lump"), 76);
}

/// In the reference save every worn well stands at a fifth of what it began with,
/// at its kind's minimum if that is more, or above. None is below.
#[test]
fn an_endless_seam_falls_to_a_fifth_of_what_it_was() {
    // The kind's minimum is 50, and a cycle takes 10.
    for (began, least) in [(1007, 201), (180, 50)] {
        let mut d = Driver::new(t::protos());
        d.build("auger", 0, 0);
        d.build("bin", 1, -1);
        let seam = d.world.protos().resource("deep-seam").unwrap();
        d.act(ActionKind::SetOre { surface: S, tiles: vec![(Pos::new(1, 1), (seam, began))] });
        d.run(1);
        let left = |d: &Driver| d.world.surface(S).unwrap().ore(1, 1).unwrap().1;
        d.run(120 * 5);
        assert_eq!(left(&d), began - 50);
        // It is remembered in a saved world.
        let mut d = d.resume(World::load(&d.world.save()).unwrap());
        d.run(120 * 100);
        assert_eq!(left(&d), least);
        assert!(made(&d, "murk-lump") >= 104);
        // Other ore on the tile knows nothing of it.
        d.ore(1, 1, 1, 1, 3);
        d.run(1);
        assert_eq!(d.world.surface(S).unwrap().well(1, 1), None);
    }
}

#[test]
fn drill_productivity_comes_from_research() {
    let mut d = Driver::new(t::protos());
    d.build("auger", 0, 1);
    d.build("bin", 1, 0);
    d.build("study", 10, 0);
    d.ore(0, 1, 3, 3, 1000);
    d.run(1);
    let tech = d.world.protos().tech("rich-seams").unwrap();
    d.act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech, queue: false });
    d.put(d.at(10, 0), role::INPUT, "ratchet", 50);
    d.run(400); // levels of 2, 4 and 4 units of 30 ticks
    assert_eq!(d.world.force(tp_sim::testing::PLAYER).unwrap().levels[tech.idx()], 3);
    assert_eq!(d.world.research_progress(tp_sim::testing::PLAYER), None);
    let (before, bin) = (made(&d, "murk-lump"), d.at(1, 0));
    d.run(120 * 20);
    assert_eq!(made(&d, "murk-lump") - before, 50); // +150 %
    assert_eq!(d.count(bin, role::MAIN, "murk-lump") as u64, made(&d, "murk-lump"));
}

/// What the bar of a drill shows that finds no room for a piece: nothing yet of the next
/// one, and it stays so. In the original it is one tick.
#[test]
fn a_drill_without_room_stands_at_the_start() {
    let mut d = Driver::new(t::protos());
    d.build("auger-coal", 0, 1);
    d.build("bin", 1, 0);
    d.ore(0, 1, 3, 3, 1000);
    d.run(1);
    let (auger, bin) = (d.at(1, 2), d.at(1, 0));
    d.act(ActionKind::SetBar { entity: bin, role: role::MAIN, bar: 0 });
    d.put(auger, role::FUEL, "peat-brick", 5);
    d.run(500);
    let v = d.world.drill_view(auger).unwrap();
    assert_eq!((v.state, v.dig_len, v.progress), (DrillState::OutputFull, 120 << 20, 0));
    d.run(500);
    assert_eq!((d.world.drill_view(auger), d.count(bin, role::MAIN, "murk-lump")), (Some(v), 0));
}

#[test]
fn coal_drills_burn_and_ask_for_fuel() {
    let mut d = Driver::new(t::protos());
    d.build("auger-coal", 0, 1);
    d.build("bin", 1, 0);
    d.build("bin", 5, 2);
    d.build_dir("claw", 4, 2, Dir::E); // takes from the east, drops west
    d.build_dir("claw", 3, 2, Dir::E);
    d.ore(0, 1, 3, 3, 1000);
    d.run(1);
    d.act(ActionKind::Mine { entity: d.at(3, 2) });
    d.act(ActionKind::Mine { entity: d.at(4, 2) });
    d.run(1);
    d.build("bin", 4, 2);
    d.build_dir("claw", 3, 2, Dir::E);
    d.run(1);
    let auger = d.at(1, 2);
    assert_eq!(d.world.drill_view(auger).unwrap().state, DrillState::NoFuel);
    d.put(d.at(4, 2), role::MAIN, "peat-brick", 20);
    d.run(2000);
    // 90 kW for two seconds is 180 kJ of a 300 kJ brick.
    assert!(made(&d, "murk-lump") >= 15);
    assert_eq!(d.count(auger, role::FUEL, "peat-brick"), 5);
}

#[test]
fn labs_need_every_pack_and_bonuses_apply_mid_unit() {
    let mut d = Driver::new(t::protos());
    d.build("study", 0, 0);
    d.run(1);
    let (lab, f) = (d.at(0, 0), tp_sim::testing::PLAYER);
    let (claws, study) = (TechId(0), TechId(1));
    d.act(ActionKind::SetResearch { force: f, tech: study, queue: false }); // needs the other
    d.run(1);
    assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
    d.act(ActionKind::SetResearch { force: f, tech: claws, queue: false });
    d.act(ActionKind::SetResearch { force: f, tech: study, queue: true });
    d.put(lab, role::INPUT, "ratchet", 10);
    d.run(1 + 120);
    assert_eq!(d.world.force(f).unwrap().current, study);
    assert_eq!(d.world.lab_view(lab).unwrap().state, LabState::WaitPacks);
    d.put(lab, role::INPUT, "glow-bead", 6);
    d.run(1 + 90);
    assert_eq!(d.world.force(f).unwrap().levels[1], 1);
    assert_eq!(d.count(lab, role::INPUT, "ratchet"), 3);
    assert_eq!(d.world.lab_view(lab).unwrap().state, LabState::NoResearch);
}

#[test]
fn loaders_fill_and_empty_stores_at_belt_speed() {
    let mut d = Driver::new(t::protos());
    d.build("bin", 0, 0);
    d.build_dir("slat-hopper", 1, 0, Dir::E); // tiles 1 and 2
    for x in 3..9 {
        d.build_dir("slatway", x, 0, Dir::E);
    }
    d.build_dir("slat-hopper", 9, 0, Dir::E);
    d.build("bin", 11, 0);
    d.run(1);
    let out = d.at(1, 0);
    d.act(ActionKind::Flip { entity: out });
    d.put(d.at(0, 0), role::MAIN, "ratchet", 400);
    d.run(1000);
    let n = d.count(d.at(11, 0), role::MAIN, "ratchet");
    d.run(800);
    // Two lanes, an item every 64 / 8 ticks.
    let got = d.count(d.at(11, 0), role::MAIN, "ratchet") - n;
    assert!((198..=202).contains(&got), "{got}");
    d.run(3000);
    assert_eq!(d.count(d.at(11, 0), role::MAIN, "ratchet"), 400);
    d.world.set_timing(false);
    d.run(100);
    assert_eq!(d.world.stage_times().woken, 0);
}

#[test]
fn undergrounds_pair_and_shapes_are_reported() {
    let mut d = Driver::new(t::protos());
    d.build_dir("slatway", 0, 0, Dir::E);
    d.build_dir("slat-dive", 1, 0, Dir::E);
    d.build_dir("slat-dive", 5, 0, Dir::E);
    d.build_dir("slatway", 6, 0, Dir::S);
    d.build_dir("slatway", 6, 1, Dir::S);
    d.build("bin", 0, -2);
    d.build("claw", 0, -1);
    d.run(1);
    let code = |d: &Driver, x, y| d.world.shape_code(d.at(x, y));
    assert_eq!(code(&d, 1, 0), view::shape::ENTRY);
    assert_eq!(code(&d, 5, 0), view::shape::EXIT);
    // Moving south, west is on the right.
    assert_eq!(code(&d, 6, 0), view::shape::FROM_RIGHT);
    assert_eq!(code(&d, 6, 1), view::shape::PLAIN);
    d.put(d.at(0, -2), role::MAIN, "ratchet", 3);
    d.run(500);
    let at: Vec<Pos> = items_in(&d, 6, 0, 1, 2).iter().map(|i| i.0).collect();
    assert_eq!(at.len(), 3);
    assert_eq!(at[0], Pos::new(6 * FX + FX / 2 - 60, 2 * FX));
    // Mining a piece gives its items to the player who did it.
    d.events();
    d.act(ActionKind::Mine { entity: d.at(6, 1) });
    d.run(1);
    let given: u32 = d.events().iter().filter_map(|e| match e {
        Event::GiveItems { stack, .. } if stack.item == d.stack("ratchet", 0).item => Some(stack.count),
        _ => None,
    }).sum();
    assert_eq!(given, 3);
}

/// What an arm lays past the mouth of a tunnel comes to lie at the mouth, where another arm gets hold of it.
#[test]
fn an_arm_takes_at_the_mouth_what_another_lays_there() {
    for (taker, y) in [("claw-wide", -1), ("claw-wide", 1), ("claw", -1), ("claw", 1)] {
        let mut d = Driver::new(t::protos());
        d.build("bin", -2, 0);
        d.build_dir("claw-wide", -1, 0, Dir::W);
        d.build_dir("slat-dive", 0, 0, Dir::E);
        d.build_dir("slat-dive", 5, 0, Dir::E);
        d.build_dir("claw-bulk", 6, 0, Dir::W);
        d.build("bin", 7, 0);
        d.build_dir(taker, 0, y, if y < 0 { Dir::S } else { Dir::N });
        d.build("bin", 0, 2 * y);
        d.run(1);
        d.put(d.at(-2, 0), role::MAIN, "ratchet", 100);
        d.run(4000);
        let (side, end) = (d.count(d.at(0, 2 * y), role::MAIN, "ratchet"), d.count(d.at(7, 0), role::MAIN, "ratchet"));
        assert_eq!(side + end, 100, "{taker} {y}");
        assert!(side > 10 && end > 10, "{taker} {y}: {side} beside the mouth, {end} at the end");
    }
}

/// A sorting line with every way to wait beside a belt: wanted, unwanted,
/// moving, standing, mixed lanes, partly filled hands.
fn sorter(seed: u64) -> Driver {
    let mut rng = Rng::new(seed);
    let mut d = belt_line(30);
    let items = ["ash", "glow-bead", "ratchet", "plate-blank"];
    for k in 0..6 {
        d.build("bin", k * 2, -1);
        d.build(["claw", "claw-bulk", "claw-slow"][k as usize % 3], k * 2, 0);
        d.build("bin", 14 + k * 2, 4);
        d.build(["claw-slow", "claw", "claw-bulk"][k as usize % 3], 14 + k * 2, 2);
        d.build("crate", 14 + k * 2, 3);
    }
    d.build_dir("claw", 30, 1, Dir::W);
    d.build("bin", 31, 1);
    d.run(1);
    for k in 0..6 {
        let item = d.stack(items[rng.below(4) as usize], 1).item;
        d.act(ActionKind::SetFilter { entity: d.at(14 + k * 2, 2), role: 0, slot: 0, item });
        for _ in 0..3 {
            d.put(d.at(k * 2, -1), role::MAIN, items[rng.below(4) as usize], 50 + rng.below(50));
        }
    }
    d.act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech: TechId(0), queue: false });
    d.build("study", 0, 10);
    d.run(1);
    d.put(d.at(0, 10), role::INPUT, "ratchet", 4);
    d
}

/// Arms that sleep must do exactly what arms that look every tick would do.
#[test]
fn sleeping_arms_act_like_polling_ones() {
    let look = |d: &Driver| {
        let mut v = items_in(d, 0, 1, 30, 1).iter().map(|i| (i.0.x, i.0.y, i.1 .0 as u32)).collect::<Vec<_>>();
        v.sort_unstable();
        for (e, _) in d.world.entities().iter() {
            for s in d.world.slots(e, role::MAIN).unwrap_or(&[]) {
                v.push((e.0 as i32, s.item.0 as i32, s.count));
            }
            v.extend(d.world.arm(e).map(|a| (a.rotation as i32, a.held.item.0 as i32, a.held.count)));
        }
        v
    };
    for seed in 0..10 {
        let (mut a, mut b) = (sorter(seed), sorter(seed));
        for tick in 0..6000 {
            t::poke_arms(&mut b.world);
            a.run(1);
            b.run(1);
            let (x, y) = (look(&a), look(&b));
            if x != y {
                let diff: Vec<_> = x.iter().zip(&y).enumerate().filter(|(_, (p, q))| p != q).take(6).collect();
                let arms: Vec<_> = a.world.entities().iter().filter(|(e, _)| a.world.arm(*e) != b.world.arm(*e))
                    .map(|(e, i)| (e, i.pos.tile(), a.world.arm(e), b.world.arm(e))).collect();
                let near: Vec<_> = arms.first().map(|m| items_in(&a, m.1 .0 - 1, 1, 3, 1).iter().map(|i| (i.0.x, i.0.y, i.1)).collect()).unwrap_or(vec![]);
                panic!("seed {seed} tick {tick}: {diff:?}\narms {arms:#?}\nbelt {near:?}");
            }
        }
    }
}

#[test]
fn turning_a_belt_keeps_its_items() {
    let mut d = belt_line(3);
    d.build("bin", 1, -1);
    d.build("claw", 1, 0);
    d.run(1);
    d.put(d.at(1, -1), role::MAIN, "ratchet", 3);
    d.run(200);
    let n = on_belts(&d);
    d.act(ActionKind::Rotate { entity: d.at(2, 1), dir: Dir::S });
    d.run(1);
    let spilled = d.events().iter().filter(|e| matches!(e, Event::ItemSpilled { .. })).count() as u32;
    assert_eq!(on_belts(&d) + spilled, n);
    // The lane is now the inside of a curve. Items squeezed onto the shorter
    // lane keep their places, so nothing spills.
    assert_eq!(spilled, 0);
}

// --- power -------------------------------------------------------------------

/// `n` benches on one mast line with a dynamo that gives `uj` per tick.
fn powered(n: i32, uj: u64) -> (Driver, EntityId) {
    let mut d = Driver::powered(t::protos());
    d.build("mast", 0, 3);
    d.build("dynamo", -3, 0);
    for i in 0..n {
        d.build("bench-slow", i * 3, 0);
        d.build("mast", i * 3 + 1, 3);
    }
    d.run(1);
    let dynamo = d.at(-3, 0);
    t::set_generator_output(&mut d.world, dynamo, uj);
    for i in 0..n {
        let e = d.at(i * 3, 0);
        d.recipe(e, "press-ratchet");
        d.put(e, role::INPUT, "plate-blank", 100);
    }
    (d, dynamo)
}

/// A mast at (1,2) with a dynamo; what its network has delivered, less what an
/// arm draws at rest, in joules.
fn arm_power(d: &mut Driver) -> EntityId {
    d.build("mast", 1, 2);
    d.build("dynamo", -3, 2);
    d.run(1);
    let dynamo = d.at(-3, 2);
    t::set_generator_output(&mut d.world, dynamo, 1 << 40);
    d.at(1, 2)
}
fn moved_joules(d: &Driver, mast: EntityId, ticks: u64) -> f64 {
    let net = d.world.networks_of(mast)[0];
    let all: u128 = d.world.grid().power().stats(net).delivered.iter().sum();
    (all as f64 - (40 * ticks) as f64) / 1e6
}

#[test]
fn an_arm_pays_for_the_turn_and_the_reach_it_makes() {
    // Measured on five arms over ten minutes, to a part in ten thousand: the
    // ticks of a swing times the turn per tick, and the whole reach.
    for (arm, half, turn) in [("claw-slow", 35, 0.014), ("claw", 12, 0.04)] {
        let mut d = Driver::powered(t::protos());
        d.build("bin", 0, 0);
        d.build_dir(arm, 1, 0, Dir::W);
        d.build("bin", 2, 0);
        let mast = arm_power(&mut d);
        d.run(10); // its hand is reached out first
        let (from, start) = (d.at(0, 0), d.world.now());
        let before = moved_joules(&d, mast, start);
        d.run(10);
        assert!((moved_joules(&d, mast, start + 10) - before).abs() < 0.01, "at rest");
        d.put(from, role::MAIN, "ratchet", 100);
        d.run(100 * 2 * half + 100);
        let trip = (moved_joules(&d, mast, d.world.now()) - before) / 100.0;
        // Positions lie on a grid of 1/256 tile: a reach of 0.2 is 51 of them.
        let want = 5000.0 * 2.0 * (half as f64 * turn + 51.0 / 256.0);
        assert!((trip / want - 1.0).abs() < 1e-4, "{arm}: {trip} J a trip, not {want}");
    }
}

#[test]
fn arms_over_a_belt_pay_for_every_move() {
    let mut d = Driver::powered(t::protos());
    for x in 0..12 {
        d.build_dir("slatway", x, 1, Dir::E);
    }
    d.build("bin", 0, -1);
    d.build("claw-slow", 0, 0);
    d.build_dir("claw", 6, 0, Dir::S);
    d.build("bin", 6, -1);
    d.build("mast", 3, 3);
    d.build("dynamo", -1, 3);
    d.run(1);
    let dynamo = d.at(-1, 3);
    t::set_generator_output(&mut d.world, dynamo, 1 << 40);
    let (mast, from, to) = (d.at(3, 3), d.at(0, -1), d.at(6, -1));
    let arms = [(d.at(0, 0), 0.014), (d.at(6, 0), 0.04)];
    d.put(from, role::MAIN, "ratchet", 50);
    // Two arms, so twice the draw at rest.
    let drawn = |d: &Driver| moved_joules(d, mast, 2 * d.world.now());
    let before = drawn(&d);
    let mut poses = arms.map(|(e, _)| d.world.arm(e).unwrap());
    let mut moves = 0.0;
    for _ in 0..4000 {
        d.run(1);
        for (k, (e, step)) in arms.into_iter().enumerate() {
            let (was, is) = (poses[k], d.world.arm(e).unwrap());
            let turn = (is.rotation.wrapping_sub(was.rotation) as i16).unsigned_abs() as f64 / 65536.0;
            let reach = is.extension.abs_diff(was.extension) as f64 / 256.0;
            moves += 5000.0 * (turn.min(step) + reach);
            poses[k] = is;
        }
    }
    assert_eq!(d.count(to, role::MAIN, "ratchet"), 50);
    let paid = drawn(&d) - before;
    assert!((paid / moves - 1.0).abs() < 0.01, "paid {paid} J for {moves} J of movement");
}

#[test]
fn a_brownout_halves_the_rate_without_visiting_anyone() {
    let n = 40;
    let (mut d, dynamo) = powered(n, 1040 * n as u64);
    d.run(1 + 60 * 3);
    assert_eq!(made(&d, "ratchet"), 3 * n as u64);
    t::set_generator_output(&mut d.world, dynamo, 520 * n as u64);
    // One tick of the fourth craft is done.
    d.run(118); // every wheel event falls short once
    assert_eq!(made(&d, "ratchet"), 4 * n as u64);
    assert_eq!(d.world.clock_step(d.world.clock_of(d.at(0, 0)).unwrap()), CLOCK_ONE / 2);
    d.world.set_timing(false);
    d.run(119);
    let s = d.world.stage_times();
    assert_eq!((s.events_fired, s.woken, s.popped, s.deferred), (0, 0, 0, 0));
    assert_eq!(made(&d, "ratchet"), 4 * n as u64);
    d.run(1);
    assert_eq!(made(&d, "ratchet"), 5 * n as u64);
}

#[test]
fn a_blackout_stalls_and_resumes_on_the_exact_tick() {
    let (mut d, dynamo) = powered(3, 1 << 40);
    d.run(1 + 25);
    t::set_generator_output(&mut d.world, dynamo, 0);
    d.run(777);
    assert_eq!(made(&d, "ratchet"), 0);
    t::set_generator_output(&mut d.world, dynamo, 1 << 40);
    d.run(33);
    assert_eq!(made(&d, "ratchet"), 0);
    d.run(1);
    assert_eq!(made(&d, "ratchet"), 3);
}

#[test]
fn the_sun_and_cells_carry_machines_through_the_night() {
    let mut d = Driver::powered(t::protos());
    d.act(ActionKind::SetDay { surface: S, day: Day { length: 2000, ..Day::default() } });
    d.build("mast", 3, 3);
    d.build("sunplate", 0, 0);
    d.build("cell", 4, 0);
    d.build("bench-slow", 0, 4);
    d.run(1);
    let (cell, bench) = (d.at(4, 0), d.at(0, 4));
    d.recipe(bench, "press-ratchet");
    d.put(bench, role::INPUT, "plate-blank", 200);
    d.run(400);
    let full = d.world.accumulator_charge(cell).unwrap();
    assert!(full > 0);
    d.run(600); // to midnight
    assert_eq!(d.world.surface(S).unwrap().day().sun(d.world.now()), 0);
    d.run(1000);
    // 60 ticks per craft and never a tick lost.
    assert_eq!(d.world.crafter_view(bench).unwrap().cycles, 2000 / 60);
}

/// Machines on grids that are joined, cut and starved at random, against a
/// model that adds up every machine's own satisfaction tick by tick.
#[test]
fn merging_and_splitting_grids_keeps_every_deadline() {
    let mut d = Driver::powered(t::protos());
    let n = 12;
    for i in 0..n {
        d.build("mast", i * 8, 3);
        d.build("dynamo", i * 8 - 1, 4);
        d.build("bench-slow", i * 8, 0);
        d.build("bench-mid", i * 8 + 3, 0); // reaches the next mast's area too
    }
    d.run(1);
    let mut rng = Rng::new(9);
    let masts: Vec<_> = (0..n).map(|i| d.at(i * 8, 3)).collect();
    let dynamos: Vec<_> = (0..n).map(|i| d.at(i * 8, 5)).collect();
    let benches: Vec<_> = (0..n).flat_map(|i| [d.at(i * 8, 0), d.at(i * 8 + 4, 0)]).collect();
    for &b in &benches {
        d.recipe(b, "press-ratchet");
        d.put(b, role::INPUT, "plate-blank", 100);
    }
    d.run(1);
    // What its networks gave a bench this tick: the mean, as the clock says.
    let given = |d: &Driver, b: EntityId| {
        let nets = d.world.networks_of(b);
        let sat: u64 = nets.iter().map(|n| d.world.grid().power().satisfaction(*n, tp_power::Class::Secondary)).sum();
        sat.checked_div(nets.len() as u64).unwrap_or(0)
    };
    // Work done, in clock units, by the model. The tick a craft starts in counts.
    let mut work: Vec<u64> = benches.iter().map(|b| given(&d, *b)).collect();
    let len = |i: usize| if i % 2 == 0 { 60 * CLOCK_ONE } else { 40 * CLOCK_ONE };
    let mut changes = 0;
    for tick in 0..6000 {
        if tick % 7 == 0 {
            let k = rng.below(n as u32 - 1) as usize;
            let on = rng.below(2) == 0;
            d.act(ActionKind::Wire { a: masts[k], b: masts[k + 1], on });
            changes += 1;
        }
        if tick % 11 == 0 {
            let k = rng.below(n as u32) as usize;
            let part = [0, 500, 1000, 5000][rng.below(4) as usize];
            t::set_generator_output(&mut d.world, dynamos[k], part);
        }
        if tick == 3000 {
            d.act(ActionKind::Mine { entity: masts[4] });
        }
        let plates = d.stack("plate-blank", 10);
        for &b in &benches {
            t::put(&mut d.world, b, plates);
            t::take(&mut d.world, b, 50);
        }
        d.run(1);
        for (i, &b) in benches.iter().enumerate() {
            let v = d.world.crafter_view(b).unwrap();
            work[i] += given(&d, b);
            let want = work[i] / len(i);
            // Means are rounded once per clock, so allow a few units.
            let near = work[i] % len(i);
            let edge = near < 4000 || len(i) - near < 4000;
            assert!(v.cycles as u64 == want || edge && v.cycles.abs_diff(want as u32) <= 1, "bench {i} tick {tick}: {} {want}", v.cycles);
        }
    }
    assert!(changes > 800 && work.iter().all(|w| *w > 0));
}

// --- rules read off recorded ticks -------------------------------------------

#[test]
fn arms_empty_an_inventory_from_the_back() {
    let mut d = bins("claw");
    let (from, to) = (d.at(0, 0), d.at(2, 0));
    d.put(from, role::MAIN, "ratchet", 5);
    d.put(from, role::MAIN, "ash", 1);
    d.run(1 + 12);
    assert_eq!((d.count(to, role::MAIN, "ash"), d.count(to, role::MAIN, "ratchet")), (1, 0));
}

/// A hand goes after items anywhere on the piece, the nearer lane first, and
/// leaves part full once nothing has come for a while.
#[test]
fn a_part_filled_hand_waits_and_then_goes() {
    let mut d = belt_line(8);
    d.build("bin", 0, -1);
    d.build("claw", 0, 0);
    d.build_dir("claw-bulk", 5, 0, Dir::S);
    d.build("bin", 5, -1);
    d.build("study", 12, 0);
    d.run(1);
    // Research gives the bulk arm a hand for more than one.
    let tech = d.world.protos().tech("broad-claws").unwrap();
    d.act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech, queue: false });
    d.put(d.at(12, 0), role::INPUT, "ratchet", 50);
    d.run(400);
    let arm = d.at(5, 0);
    assert!(d.world.arm_numbers(arm).unwrap().1 > 1);
    d.put(d.at(0, -1), role::MAIN, "ash", 1);
    while d.world.arm(arm).unwrap().held.count == 0 {
        d.run(1);
    }
    // Twenty-one ticks over the belt, then the swing.
    let swing = d.world.arm_numbers(arm).unwrap().0 as u64;
    d.run(21);
    assert_ne!(d.world.arm(arm).unwrap().state, ArmState::AtPickup);
    d.run(swing - 1);
    assert_eq!(d.count(d.at(5, -1), role::MAIN, "ash"), 0);
    d.run(2);
    assert_eq!(d.count(d.at(5, -1), role::MAIN, "ash"), 1);
}

/// A machine for two things, and one arm for both: what the arm has begun to
/// gather it brings, though the machine has its fill of that by then. Else it
/// would keep it in hand for ever and never fetch the other.
#[test]
fn an_arm_brings_what_it_has_begun() {
    let mut d = belt_line(20);
    // One arm on each side of the belt at 1, and again at 2.
    for x in [1, 2] {
        d.build("bin", x, -1);
        d.build("claw", x, 0);
        d.build_dir("claw", x, 2, Dir::S);
        d.build("bin", x, 3);
    }
    d.build("bench-quick", 8, -3);
    // Its hand holds five.
    d.build_dir("claw-wide", 9, 0, Dir::S);
    d.run(1);
    let feed = |d: &mut Driver, x: i32, item: &str, n: u32| [-1, 3].map(|y| d.put(d.at(x, y), role::MAIN, item, n));
    let (bench, arm) = (d.at(9, -2), d.at(9, 0));
    d.recipe(bench, "string-beads");
    // Two arrive, and two more ten ticks later: a tile is 32 ticks.
    feed(&mut d, 1, "plate-blank", 1);
    d.run(42);
    feed(&mut d, 2, "plate-blank", 1);
    let held = |d: &Driver| d.world.arm(arm).unwrap().held.count;
    while held(&d) < 2 {
        d.run(1);
        assert!(d.world.now() < 400, "{:?}", d.world.arm(arm));
    }
    let last = d.world.now();
    // Now the machine has more than it keeps.
    d.put(bench, role::INPUT, "plate-blank", 40);
    while held(&d) > 0 {
        assert_eq!(held(&d), 2);
        d.run(1);
        assert!(d.world.now() < last + 100, "{:?}", d.world.arm(arm));
    }
    assert_eq!(d.count(bench, role::INPUT, "plate-blank"), 42);
    // Twenty-one ticks after its last pickup it left.
    let swing = d.world.arm_numbers(arm).unwrap().0 as u64;
    assert_eq!(d.world.now() - last, 21 + swing);
    feed(&mut d, 1, "ratchet", 3);
    d.run(900);
    assert!(made(&d, "glow-bead") >= 12, "{}", made(&d, "glow-bead"));
}

/// What a machine keeps and what a stack holds are no measure for the hand it is
/// brought. An arm left with a rest would never bring it the other thing.
#[test]
fn a_machine_takes_the_whole_hand() {
    use tp_sim::proto::Table;
    let mut p = t::protos();
    let blank = p.item("plate-blank").unwrap();
    let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
    items[blank.idx()].1.stack_size = 4;
    p.items = Table::new(items).unwrap();
    p.index();
    let mut d = Driver::new(p);
    d.build("bench-quick", 0, 0);
    d.build_dir("claw-patient", 3, 1, Dir::E);
    d.build("bin", 4, 1);
    d.run(1);
    let (bench, bin) = (d.at(0, 0), d.at(4, 1));
    d.recipe(bench, "string-beads");
    // The arm looks at the last slot first: nothing but blanks at first.
    d.put(bin, role::MAIN, "ratchet", 5);
    for _ in 0..5 {
        d.put(bin, role::MAIN, "plate-blank", 4);
    }
    let mut most = 0;
    for _ in 0..1500 {
        d.run(1);
        most = most.max(d.count(bench, role::INPUT, "plate-blank"));
    }
    assert_eq!(most % 5, 0, "{most}");
    assert!(most > 6, "{most}");
    assert_eq!(made(&d, "glow-bead"), 20);
}

/// The first lump goes onto the bare ground, and there is no room for the second.
#[test]
fn a_blocked_drill_stands_still_with_its_yield_inside() {
    let mut d = Driver::new(t::protos());
    d.build("auger", 0, 1);
    d.ore(0, 1, 3, 3, 1000);
    d.run(240);
    assert_eq!(made(&d, "murk-lump"), 2);
    d.run(50);
    let v = d.world.drill_view(d.at(1, 2)).unwrap();
    assert_eq!((v.state, made(&d, "murk-lump")), (DrillState::OutputFull, 2));
    d.build("bin", 1, 0);
    d.run(2);
    assert_eq!((d.count(d.at(1, 0), role::MAIN, "murk-lump"), made(&d, "murk-lump")), (1, 2));
    // Then it takes a whole cycle for the next.
    d.run(115);
    assert_eq!(made(&d, "murk-lump"), 2);
    d.run(5);
    assert_eq!((d.count(d.at(1, 0), role::MAIN, "murk-lump"), made(&d, "murk-lump")), (2, 3));
}

#[test]
fn packs_wear_down_one_by_one() {
    let mut d = Driver::new(t::protos());
    d.build("study", 0, 0);
    d.run(1);
    let lab = d.at(0, 0);
    let tech = d.world.protos().tech("rich-seams").unwrap();
    d.act(ActionKind::SetResearch { force: tp_sim::testing::PLAYER, tech, queue: false });
    d.put(lab, role::INPUT, "ratchet", 1);
    d.run(10);
    // Opened at once, worn down bit by bit.
    assert_eq!(d.count(lab, role::INPUT, "ratchet"), 0);
    let left = d.world.lab_opened(lab, 0).unwrap();
    assert!((1..65536).contains(&left), "{left}");
    d.run(5);
    assert!(d.world.lab_opened(lab, 0).unwrap() < left);
    d.run(100);
    assert_eq!((d.world.lab_opened(lab, 0), d.world.lab_view(lab).unwrap().state), (Some(0), LabState::WaitPacks));
}
