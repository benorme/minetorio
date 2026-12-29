//! Known scenarios, conservation, cost, snapshots and queries.

mod common;
use common::*;
use std::collections::BTreeMap;
use tp_base::*;
use tp_combat::*;

fn world(change: impl FnOnce(&mut Data)) -> World {
    let mut d = data();
    d.settings.expand = [0, 0];
    change(&mut d);
    World::new(&d, 5, Terrain(0))
}
fn count(effects: &[Effect], f: impl Fn(&Effect) -> bool) -> usize {
    effects.iter().filter(|e| f(e)).count()
}
fn died(effects: &[Effect], kind: Kind) -> usize {
    count(effects, |e| matches!(e, Effect::Died { kind: k, .. } if *k == kind))
}
fn tough_and_barren(d: &mut Data) {
    d.bodies[9].health = 1_000_000 * HP;
    d.nests[0].capacity = 0;
}
/// A nest with `n` creatures of one kind.
fn nest(w: &mut World, p: Pos, spec: CreatureSpecId, n: i32) -> BodyId {
    let id = w.c.add_nest(BURROW, S, HIVE, p, 1);
    for i in 0..n {
        w.c.add_creature(spec, S, HIVE, Pos::new(p.x + i * 300 - 600, p.y + 900), Some(id));
    }
    id
}
/// Turrets with plenty of rounds, or on clock 0.
fn turret(w: &mut World, spec: TurretSpecId, p: Pos) -> BodyId {
    let t = w.c.add_turret(spec, S, US, p, 0, if spec == LAMP { 0 } else { WORLD_CLOCK }, 9);
    if spec == POPPER {
        w.c.give_rounds(t, PELLETS, 100_000);
    }
    t
}

#[test]
fn a_nest_attacks_a_turret_line() {
    let mut w = world(|_| ());
    nest(&mut w, at(-80, 10), NIPPER, 5);
    for i in 0..6 {
        turret(&mut w, if i % 2 == 0 { POPPER } else { LAMP }, at(0, i * 5));
        w.c.add_structure(WALL, S, US, at(-4, i * 5), 0);
    }
    // The wind carries it to the nest.
    w.c.change_emission(S, 0, 0, POLLUTION as i64 / 2);
    let effects = w.run(15_000);
    assert!(died(&effects, Kind::Creature) >= 10, "{}", died(&effects, Kind::Creature));
    assert_eq!(died(&effects, Kind::Turret), 0);
    assert!(count(&effects, |e| matches!(e, Effect::Died { leaves: 20.., by: US, .. })) > 0);
    // Every start of the lamps' draw is followed by an end.
    let mut drawing = BTreeMap::new();
    for e in &effects {
        if let Effect::Draw { turret, rate, .. } = *e {
            assert_ne!(drawing.insert(turret, rate > 0), Some(rate > 0));
        }
    }
    assert!(!drawing.is_empty());
}

#[test]
fn a_wall_is_breached() {
    let mut w = world(|d| d.tuning.max_raids = 1);
    for i in 0..3 {
        nest(&mut w, at(-60, i * 9), GNASHER, 5);
    }
    let mut walls = vec![];
    for i in -6..=6 {
        for (x, y) in [(i, -6), (i, 6), (-6, i), (6, i)] {
            let p = Pos::new(4096 + x * 256 + 128, 4096 + y * 256 + 128);
            if !walls.iter().any(|&(_, q)| q == p) {
                walls.push((w.c.add_structure(WALL, S, US, p, 0), p));
            }
        }
    }
    let inside = w.c.add_structure(MACHINE, S, US, Pos::new(4096, 4096), 77);
    w.c.change_emission(S, 0, 0, POLLUTION as i64 / 4);
    let (mut fallen, mut effects) = (0, vec![]);
    for _ in 0..20_000 {
        effects = w.tick();
        fallen += count(&effects, |e| matches!(e, Effect::Died { leaves: 5, .. }));
        // Nobody gets through while the ring is whole.
        if fallen == 0 {
            let ring = Rect { min: Pos::new(4096 - 1400, 4096 - 1400), max: Pos::new(4096 + 1400, 4096 + 1400) };
            w.c.creatures_in(S, ring, |c| panic!("{c:?} is inside"));
        }
        if w.c.body(inside).is_none() {
            break;
        }
    }
    assert!(fallen > 0 && fallen < 24, "{fallen}");
    assert!(count(&effects, |e| matches!(e, Effect::Died { tag: 77, leaves: 6, kind: Kind::Structure, .. })) == 1);
}

/// A wall across the way of a raid. Spitters press against it like the others,
/// as the turret behind it is too far away; one in range they spit at from there.
#[test]
fn creatures_stop_where_their_box_meets_a_wall() {
    for (spec, half, range) in [(NIPPER, 50, 130), (GNASHER, 80, 260), (HURLER, 70, 12 * FX)] {
        for behind in [20, 6] {
            let mut w = world(|_| ());
            for y in -30..30 {
                w.c.add_structure(WALL, S, US, Pos::new(128, y * 256 + 128), 0);
            }
            // Without rounds.
            let t = w.c.add_turret(POPPER, S, US, Pos::new(behind * 256, 0), 0, WORLD_CLOCK, 9);
            let who = w.c.add_creature(spec, S, HIVE, at(-25, 0), None);
            w.c.restore_group(&[who], at(-25, 0), Some(Pos::new(3, 0)), false);
            while w.c.creature(who).unwrap().state != State::Strike {
                w.tick();
            }
            let c = w.c.creature(who).unwrap();
            let gap = behind * 256 - 200 - half - c.pos.x;
            if spec == HURLER && behind == 6 {
                assert_eq!(c.target, Some(t));
                assert!(gap <= range && gap > range - 60, "{gap}");
            } else {
                // The wall's own box begins 28 units inside its tile, a real one's 54.
                assert_ne!(c.target, Some(t));
                assert_eq!(c.pos.x, -1 - (half - 54).max(0), "{spec:?}");
            }
        }
    }
}

/// With the turret near, one goes through the first gap; with it far off he
/// first takes the wall down for seven tiles to either side, and no more of it.
#[test]
fn a_wall_holds_up_a_raid() {
    for (behind, most) in [(9, 1), (19, 15)] {
        let mut w = world(|_| ());
        for y in -30..30 {
            w.c.add_structure(WALL, S, US, Pos::new(128, y * 256 + 128), 0);
        }
        let t = w.c.add_turret(POPPER, S, US, Pos::new(behind * 256, 0), 0, WORLD_CLOCK, 9);
        let who = w.c.add_creature(GNASHER, S, HIVE, at(-25, 0), None);
        w.c.restore_group(&[who], at(-25, 0), Some(Pos::new(3, 0)), false);
        let mut fallen = 0;
        while w.c.creature(who).unwrap().target != Some(t) || w.c.creature(who).unwrap().state != State::Strike {
            fallen += count(&w.tick(), |e| matches!(e, Effect::Died { leaves: 5, .. }));
        }
        assert_eq!(fallen, most, "a turret {behind} tiles away");
    }
}

/// Everybody has a place of his own, and no two are alike.
#[test]
fn a_raid_marches_loosely() {
    let mut w = world(|d| d.tuning.path_radius = 40);
    let all: Vec<BodyId> = (0..60).map(|i| w.c.add_creature([NIPPER, GNASHER][i as usize % 2], S, HIVE, at(-400 + i % 8, i / 8), None)).collect();
    w.c.add_structure(MACHINE, S, US, at(400, 0), 0);
    w.c.restore_group(&all, at(-400, 0), Some(Pos::new(12, 0)), false);
    w.run(1500);
    let p: Vec<Pos> = all.iter().map(|&b| w.c.creature(b).unwrap().pos).collect();
    let mut near: Vec<i32> = (0..60).map(|i| (0..60).filter(|j| *j != i).map(|j| ((p[i].x - p[j].x) as f64).hypot((p[i].y - p[j].y) as f64) as i32).min().unwrap()).collect();
    near.sort_unstable();
    assert!(p.iter().all(|p| p.x > at(-300, 0).x && p.x < at(300, 0).x), "on its way: {:?}", p[0]);
    assert!(near[0] > FX && (near[30] - 22 * FX / 10).abs() < FX / 4 && near[54] > near[6] + FX / 2, "{near:?}");
}

#[test]
fn turrets_run_out_of_ammunition() {
    let mut w = world(|_| ());
    let t = w.c.add_turret(POPPER, S, US, at(0, 0), 0, WORLD_CLOCK, 4);
    let victim = w.c.add_nest(BURROW, S, HIVE, at(12, 0), 0);
    assert_eq!(w.run(100), vec![], "nothing to shoot with");
    w.c.give_rounds(t, PELLETS, 5);
    let effects = w.run(200);
    let need = Effect::NeedRounds { turret: t, tag: 4 };
    // Asks once, at two rounds left, and shoots those too.
    assert_eq!(count(&effects, |e| *e == need), 1);
    assert_eq!(count(&effects, |e| matches!(e, Effect::Beam { .. })), 5);
    let at_need = effects.iter().position(|e| *e == need).unwrap();
    assert_eq!(count(&effects[..at_need], |e| matches!(e, Effect::Beam { .. })), 2);
    assert_eq!(w.c.turret(t).unwrap().rounds, 0);
    let before = w.c.work();
    assert_eq!(w.run(300), vec![]);
    assert_eq!(w.c.work().turrets_run, before.turrets_run, "an empty turret sleeps");
    // Better ammunition: more damage through the armour, fewer shots.
    w.c.set_health(victim, 280 * HP);
    w.c.give_rounds(t, SLUGS, 1000);
    let effects = w.run(3000);
    assert_eq!(died(&effects, Kind::Nest), 1);
}

#[test]
fn a_brownout_slows_electric_turrets() {
    let shots = |power: u64| {
        let mut w = world(tough_and_barren);
        let t = turret(&mut w, LAMP, at(0, 0));
        w.c.add_nest(BURROW, S, HIVE, at(12, 0), 0);
        let mut effects = w.run(100);
        let start = count(&effects, |e| matches!(e, Effect::Draw { rate: 1.., .. }));
        assert_eq!(start, 1);
        w.power[0] = power;
        let before = w.c.work().turrets_run;
        effects = w.run(3100);
        let n = count(&effects, |e| matches!(e, Effect::Beam { .. }));
        // The turret is visited for its shots and at no other time.
        assert_eq!(w.c.work().turrets_run - before, n as u64);
        assert!(w.c.turret(t).unwrap().target.is_some());
        n
    };
    assert_eq!(shots(CLOCK_ONE), 100);
    assert_eq!(shots(CLOCK_ONE / 2), 50);
    assert_eq!(shots(CLOCK_ONE / 4), 25);
    assert_eq!(shots(0), 0);
}

#[test]
fn a_turret_changes_networks() {
    let mut w = world(tough_and_barren);
    let t = turret(&mut w, LAMP, at(0, 0));
    w.c.add_nest(BURROW, S, HIVE, at(12, 0), 0);
    w.run(100);
    w.c.set_clock(t, NO_CLOCK, 0);
    assert_eq!(w.run(500), vec![]);
    // The other clock is far ahead.
    w.out.clocks[1] += 1000 * CLOCK_ONE;
    let ahead = w.out.clocks[1] as i64 - w.out.clocks[0] as i64;
    w.c.set_clock(t, 1, ahead);
    let n = count(&w.run(310), |e| matches!(e, Effect::Beam { .. }));
    assert!((10..=11).contains(&n), "{n}");
}

#[test]
fn the_hive_expands() {
    let mut w = world(|d| {
        d.settings.expand = [300, 600];
        d.settings.settlers = [3, 3];
    });
    nest(&mut w, at(10, 10), NIPPER, 5);
    nest(&mut w, at(60, 10), NIPPER, 5);
    w.c.add_structure(MACHINE, S, US, at(50, 60), 0);
    let old_nests = w.c.counts().nests;
    w.c.start_expansion(HIVE, &mut w.rng);
    let effects = w.run(12_000);
    let sites: Vec<(i32, i32)> =
        effects.iter().filter_map(|e| if let Effect::Founded { pos, .. } = e { Some(pos.chunk()) } else { None }).collect();
    assert!(sites.len() > 5, "{sites:?}");
    assert!(!sites.contains(&(1, 1)), "not on top of a machine");
    let built = count(&effects, |e| matches!(e, Effect::Founded { kind: Kind::Nest, .. }));
    assert_eq!(w.c.counts().nests, old_nests + built);
    // New nests breed.
    assert!(w.c.counts().creatures > 10);
}

#[test]
fn gates_open_for_friends() {
    let mut w = world(|_| ());
    let g = w.c.add_structure(GATE, S, US, at(0, 0), 3);
    let gate = |open| vec![Effect::Gate { body: g, tag: 3, open }];
    w.c.approach_gate(g);
    // Fourteen ticks to open, counted from the next one.
    assert_eq!(w.run(14), vec![]);
    assert_eq!(w.tick(), gate(true));
    assert!(w.c.gate_open(g));
    assert_eq!(w.run(30), vec![]);
    w.c.approach_gate(g);
    assert_eq!(w.run(40), vec![], "held open");
    assert_eq!(w.tick(), gate(false));
    w.run(5);
    w.c.approach_gate(g);
    let again = w.run(14);
    assert_eq!(again, gate(true), "opens from where it was");
    w.run(500);
    assert!(!w.c.gate_open(g));
    assert_eq!(w.out.wheel.len(), 0);
}

#[test]
fn health_and_resistances() {
    let mut w = world(|_| ());
    let wall = w.c.add_structure(WALL, S, US, at(0, 0), 3);
    let hit = |w: &mut World, kind, amount: u64| {
        let before = w.c.health(wall);
        w.c.damage(wall, kind, amount, HIVE, None);
        before - w.c.health(wall)
    };
    let eighty = (ONE / 100 * 80) as u64;
    assert_eq!(hit(&mut w, HEAT, 10 * HP), 10 * HP);
    assert_eq!(hit(&mut w, BLUNT, 12 * HP), (10 * HP * eighty) >> 16);
    // Three points against two: one is left. Two against two: a half.
    assert_eq!(hit(&mut w, BLUNT, 3 * HP), (HP * eighty) >> 16);
    assert_eq!(hit(&mut w, BLUNT, 2 * HP), ((HP / 2) * eighty) >> 16);
    // Never more than there was.
    assert_eq!(hit(&mut w, BLUNT, 9), (9 * eighty) >> 16);
    assert_eq!(w.c.counts().damaged, 1);
    assert!(w.c.repair(wall, 5 * HP) > 0);
    assert_eq!(w.c.repair(wall, 500 * HP), 0);
    assert_eq!((w.c.health(wall), w.c.counts().damaged), (160 * HP, 0));
    // Creatures heal by themselves.
    let c = w.c.add_creature(GNASHER, S, HIVE, at(90, 90), None);
    w.c.set_health(c, 10 * HP);
    w.run(40);
    assert_eq!(w.c.health(c), 10 * HP + 40 * (HP / 40));
    w.run(9000);
    assert_eq!(w.c.health(c), 90 * HP);
}

#[test]
fn a_resting_nest_defends_itself_and_calms_down() {
    let mut w = world(|_| ());
    nest(&mut w, at(0, 0), GNASHER, 5);
    let player = w.c.add_structure(PLAYER, S, US, at(60, 0), 0);
    w.run(50);
    assert_eq!(w.c.counts().moving, 0);
    w.c.move_body(player, at(20, 0));
    let effects = w.run(200);
    assert!(count(&effects, |e| matches!(e, Effect::Damaged { body, .. } if *body == player)) > 0);
    w.c.move_body(player, at(300, 0));
    w.run(3000);
    assert_eq!(w.c.counts().moving, 0, "home again");
    let mut n = 0;
    w.c.creatures_in(S, Rect::around(at(0, 0), 10 * FX), |c| n += (c.state == State::Rest) as u32);
    assert_eq!(n, 5);
}

/// Emission, diffusion and absorption, one period at a time over the whole map.
#[test]
fn pollution_is_conserved_whatever_the_order() {
    let d = data();
    let s = d.settings;
    let land = Land { tiles: POLLUTION / 3000, trees: 0, per_tree: 0, tender: 0 };
    let sources: Vec<(i32, i32, u64)> = (0..9).map(|i| (i * 7 % 5, i * 3 % 4, POLLUTION / (3 + i as u64))).collect();
    // Moving the map changes the order of the visits.
    let run = |dx: i32, dy: i32, reversed: bool| {
        let mut w = World::new(&d, 1, Terrain(0));
        for x in -40..45 {
            for y in -40..45 {
                w.c.set_land(S, x + dx, y + dy, land);
            }
        }
        let mut order = sources.clone();
        if reversed {
            order.reverse();
        }
        w.run(63);
        order.iter().for_each(|&(x, y, r)| w.c.change_emission(S, x + dx, y + dy, r as i64));
        let mut maps = vec![];
        for p in 0..40 {
            w.run(1);
            for t in 0..63 {
                w.tick();
                if (p, t) == (12, 20) {
                    w.c.change_emission(S, order[0].0 + dx, order[0].1 + dy, -(order[0].2 as i64) / 2);
                    w.c.change_emission(S, order[0].0 + dx, order[0].1 + dy, (order[0].2 as i64) / 2);
                }
                let t = w.c.pollution_totals();
                assert_eq!(t.emitted, t.stored + t.absorbed);
            }
            let mut map = BTreeMap::new();
            w.c.pollution_in(S, (dx - 30, dy - 30), (dx + 35, dy + 35), |x, y, v| {
                map.insert((x - dx, y - dy), v);
            });
            maps.push(map);
        }
        assert!(w.c.pollution_totals().absorbed > 0);
        maps
    };
    let first = run(0, 0, false);
    assert_eq!(first, run(3, 5, true));
    assert_eq!(first, run(-17, 1, false));

    let mut now: BTreeMap<(i32, i32), u64> = BTreeMap::new();
    let mut inbox: BTreeMap<(i32, i32), u64> = BTreeMap::new();
    for (p, map) in first.iter().enumerate() {
        let mut next = BTreeMap::new();
        for (&at, v) in &inbox {
            *now.entry(at).or_default() += v;
        }
        for &(x, y, r) in sources.iter().filter(|_| p > 0) {
            *now.entry((x, y)).or_default() += r * PERIOD;
        }
        for (&(x, y), v) in now.iter_mut() {
            *v -= (*v).min(land.tiles * PERIOD);
            if *v >= s.min_to_diffuse {
                let part = ((*v as u128 * s.diffusion as u128) >> 16) as u64 / 4;
                for (a, b) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
                    *next.entry((x + a, y + b)).or_default() += part;
                    *v -= part;
                }
            }
        }
        inbox = next;
        now.retain(|_, v| *v > 0);
        assert_eq!(&now, map, "period {p}");
    }
}

#[test]
fn a_clean_chunk_leaves_the_rotation() {
    let mut w = World::new(&data(), 1, Terrain(0));
    w.c.set_land(S, 0, 0, Land { tiles: POLLUTION / 10, trees: 0, per_tree: 0, tender: 0 });
    w.c.add_pollution(S, 0, 0, 4 * POLLUTION);
    assert_eq!(w.c.counts().polluted_chunks, 1);
    w.run(130);
    assert_eq!(w.c.counts().polluted_chunks, 0);
    let t = w.c.pollution_totals();
    assert_eq!((t.emitted, t.absorbed, t.stored), (4 * POLLUTION, 4 * POLLUTION, 0));
}

/// A machine that came and went before the first visit: the chunk is in the
/// rotation of the running game only, which must not show.
#[test]
fn a_chunk_listed_for_nothing_stays_untouched() {
    let mut w = World::new(&data(), 1, Terrain(0));
    w.c.change_emission(S, 0, 0, 5);
    w.c.change_emission(S, 0, 0, -5);
    w.run(130);
    assert!(!w.c.knows_land(S, 0, 0));
}

#[test]
fn a_sleeping_front_costs_nothing() {
    let mut w = world(|_| ());
    for i in 0..4000 {
        nest(&mut w, at(i % 80 * 12, 300 + i / 80 * 12), CreatureSpecId(i as u16 % 3), 5);
        if i % 2 == 0 {
            w.c.add_turret(STALK, S, HIVE, at(i % 80 * 12 + 6, 306 + i / 80 * 12), 0, WORLD_CLOCK, 0);
        }
    }
    for i in 0..10_000 {
        let p = at(i % 250 * 4, i / 250 * 4);
        turret(&mut w, if i % 2 == 0 { POPPER } else { LAMP }, p);
    }
    for i in 0..20_000 {
        w.c.add_structure(WALL, S, US, Pos::new(i % 1000 * 256 + 128, (165 + i / 1000) * 256 + 128), 0);
    }
    // Pollution that stays at home.
    w.c.add_pollution(S, 0, 0, 4 * POLLUTION);
    let n = w.c.counts();
    assert_eq!((n.creatures, n.turrets, n.nests), (20_000, 12_000, 4000));
    // Every turret looks once, and every new nest sees that it is full.
    w.run(300);
    let before = w.c.work();
    assert_eq!((before.turrets_run, before.timers), (12_000, 4000));
    assert_eq!(w.run(6400), vec![]);
    assert_eq!(w.c.work(), Work { chunks_visited: before.chunks_visited + 100, ..before });
    assert!(w.out.wheel.is_empty() && w.out.waiting.is_empty());
}

/// A bit of everything.
fn war(seed: u64) -> World {
    let mut d = data();
    d.settings.expand = [400, 900];
    let mut w = World::new(&d, seed, Terrain(seed));
    for i in 0..12 {
        let x = [-70, 75][i as usize % 2];
        nest(&mut w, at(x, i * 12 - 60), CreatureSpecId(i as u16 % 3), 5);
        turret(&mut w, [POPPER, LAMP][i as usize / 2 % 2], at(i * 6 - 33, i % 3 * 8));
        w.c.add_structure([WALL, GATE][i as usize % 2], S, US, at(i * 2 - 12, -12), 0);
    }
    let s = w.c.add_turret(SPRAY, S, US, at(-40, 0), 49152, WORLD_CLOCK, 0);
    w.c.give_rounds(s, TAR, 100_000);
    w.c.change_emission(S, 0, 0, 3 * POLLUTION as i64);
    w.c.start_expansion(HIVE, &mut w.rng);
    w
}

#[test]
fn replays_and_snapshots_agree() {
    for seed in 1..5 {
        let (mut a, mut b) = (war(seed), war(seed));
        for _ in 0..30 {
            assert_eq!(a.run(200), b.run(200));
            assert_eq!(a.hash(), b.hash());
            b = b.reload();
            assert_eq!(a.hash(), b.hash());
        }
        assert!(a.c.counts().moving > 0 || a.c.work().creatures_moved > 10_000);
    }
}

#[test]
fn cut_snapshots_are_refused() {
    let mut w = war(3);
    w.run(3000);
    let mut out = Writer::default();
    w.c.save(&mut out);
    let mut dice = Rng::new(8);
    for _ in 0..400 {
        let cut = dice.below(out.buf.len() as u32) as usize;
        assert!(Combat::load(&mut Reader::new(&out.buf[..cut])).is_err());
    }
}

#[test]
fn rectangles_show_what_is_in_them() {
    let mut w = war(2);
    let (mut creatures, mut shots) = (0, 0);
    for i in 0..200 {
        w.run(20);
        let all = Rect::around(at(0, 0), 1 << 22);
        let part = Rect { min: at(-95, -60 + i % 30), max: at(20, 45) };
        let collect = |r: Rect| {
            let (mut c, mut s) = (vec![], vec![]);
            w.c.creatures_in(S, r, |v| c.push((v.body, v.pos)));
            w.c.shots_in(S, r, |v| s.push((v.from, v.to, v.depart, v.arrive)));
            c.sort();
            s.sort();
            (c, s)
        };
        let (mut c, mut s) = collect(all);
        assert_eq!((c.len(), s.len()), (w.c.counts().creatures, w.c.counts().shots));
        c.retain(|x| part.contains(x.1));
        let crosses = |a: i32, b: i32, lo: i32, hi: i32| a.min(b) <= hi && a.max(b) >= lo;
        s.retain(|x| crosses(x.0.x, x.1.x, part.min.x, part.max.x) && crosses(x.0.y, x.1.y, part.min.y, part.max.y));
        creatures += c.len();
        shots += s.len();
        assert_eq!(collect(part), (c, s));
    }
    assert!(creatures > 100 && shots > 10, "{creatures} {shots}");
}

/// Evolution follows its three causes and never passes one.
#[test]
fn hives_evolve() {
    let mut w = world(|d| (d.settings.evolve_pollution, d.settings.evolve_nest) = (0, EVOLUTION_ONE / 10));
    w.run(64 * 100);
    let e = w.c.evolution(HIVE) as f64 / EVOLUTION_ONE as f64;
    // e' = r (1 - e)^2 has the solution r t / (1 + r t).
    let rt = 6400.0 / 400_000.0;
    assert!((e - rt / (1.0 + rt)).abs() < 1e-4, "{e}");
    assert_eq!(w.c.evolution(US), 0);
    let n = w.c.add_nest(BURROW, S, HIVE, at(0, 0), 0);
    w.c.damage(n, HEAT, 9999 * HP, US, None);
    let f = w.c.evolution(HIVE) as f64 / EVOLUTION_ONE as f64;
    assert!((f - e - (1.0 - e) * (1.0 - e) / 10.0).abs() < 1e-6);
}

#[test]
fn turrets_are_credited_with_what_they_do() {
    let tally = |w: &World, t| w.c.turret(t).map(|v| (v.kills, v.dealt)).unwrap();
    let mut w = world(|d| d.nests[0].capacity = 0);
    let (a, b) = (turret(&mut w, POPPER, at(0, 0)), turret(&mut w, LAMP, at(0, 40)));
    assert_eq!(tally(&w, a), (0, 0));
    let victim = w.c.add_nest(BURROW, S, HIVE, at(12, 0), 0);
    let full = w.c.max_health(victim);
    w.run(40);
    let (kills, dealt) = tally(&w, a);
    assert_eq!(kills, 0);
    // It mends while it is shot at.
    assert!(dealt > 0 && dealt >= full - w.c.health(victim));
    // Never more than was left, however hard the last blow is.
    w.c.damage(victim, 0, 10 * full, US, Some(a));
    let left = tally(&w, a);
    assert_eq!(left.0, 1);
    assert!(left.1 > dealt && left.1 <= 2 * full);

    // Neither friends nor those nobody shot count, and nobody else is credited.
    let wall = w.c.add_structure(WALL, S, US, at(3, 0), 0);
    w.c.damage(wall, 0, HP, US, Some(a));
    let other = w.c.add_nest(BURROW, S, HIVE, at(-90, 0), 0);
    w.c.damage(other, 0, HP, US, None);
    w.c.damage(other, 0, HP, US, Some(wall));
    assert_eq!((tally(&w, a), tally(&w, b)), (left, (0, 0)));
    w.run(1);
    let w = w.reload();
    assert_eq!(tally(&w, a), left);
}

/// Guns side by side, each with plenty of shells, and what they fired.
fn battery(w: &mut World, n: i32) -> Vec<BodyId> {
    let guns: Vec<BodyId> = (0..n).map(|i| w.c.add_turret(MORTAR, S, US, at(0, 5 * i), 0, WORLD_CLOCK, 9)).collect();
    guns.iter().for_each(|&g| w.c.give_rounds(g, SHELLS, 1000));
    guns
}
fn fired(w: &World, guns: &[BodyId]) -> u32 {
    guns.iter().map(|&g| 1000 - w.c.turret(g).unwrap().rounds).sum()
}
/// A shell takes 60.7 off a nest that has 280, and guns want 14 more than that.
const ENOUGH: u32 = 5;

#[test]
fn guns_send_no_shell_more_once_those_in_the_air_are_enough() {
    let run = |guns: i32, nests: &[Pos]| {
        let mut w = world(|d| d.nests[0].capacity = 0);
        let guns = battery(&mut w, guns);
        for &p in nests {
            w.c.add_nest(BURROW, S, HIVE, p, 0);
        }
        // Until the first are under way.
        while w.c.shot_count() == 0 {
            w.run(1);
        }
        let mut copy = w.reload();
        let effects = w.run(4000);
        assert_eq!(copy.run(4000), effects);
        assert_eq!(copy.hash(), w.hash());
        assert_eq!(died(&effects, Kind::Nest), nests.len());
        fired(&w, &guns)
    };
    for guns in [3, 5, 12] {
        assert_eq!(run(guns, &[at(60, 0)]), ENOUGH, "{guns} guns");
    }
    // One alone is so slow that the nest heals between its shells.
    assert_eq!(run(1, &[at(60, 0)]), ENOUGH + 1);
    // One that the blast reaches needs none of its own, one farther off does.
    assert_eq!(run(12, &[at(60, 0), at(60, 5)]), ENOUGH);
    assert_eq!(run(12, &[at(60, 0), at(60, 9)]), 2 * ENOUGH);
}

#[test]
fn what_the_shells_did_not_finish_off_is_shot_at_again() {
    let mut w = world(|d| d.nests[0].capacity = 0);
    let guns = battery(&mut w, 6);
    let nest = w.c.add_nest(BURROW, S, HIVE, at(60, 0), 0);
    w.c.set_health(nest, 90 * HP);
    while fired(&w, &guns) < 2 {
        assert_eq!(died(&w.run(1), Kind::Nest), 0);
    }
    // Two are enough for that, but it is whole again before they land.
    w.c.set_health(nest, 280 * HP);
    let effects = w.run(3000);
    assert_eq!(died(&effects, Kind::Nest), 1);
    assert_eq!(fired(&w, &guns), ENOUGH);
    let before = w.c.work();
    w.run(500);
    assert_eq!(w.c.work().turrets_run, before.turrets_run, "guns without a target sleep");
}

#[test]
fn guns_search_ring_by_ring_and_row_by_row() {
    let mut w = world(|d| d.nests[0].capacity = 0);
    battery(&mut w, 1);
    // In the order they fall: the ring one chunk out from its upper row on, whatever is nearer, then the next ring.
    let places = [at(61, -30), at(33, 8), at(40, 40), at(-40, -10)];
    for &p in places.iter().rev() {
        w.c.add_nest(BURROW, S, HIVE, p, 0);
    }
    let fell: Vec<Pos> = w.run(8000).iter().filter_map(|e| if let Effect::Died { pos, .. } = e { Some(*pos) } else { None }).collect();
    assert_eq!(fell, places);
}
