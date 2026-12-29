//! Robots in the world: chests, inserters, power, construction.

use std::collections::BTreeMap;
use std::sync::Arc;
use tp_base::*;
use tp_logi::{Mode, State};
use tp_sim::action::role;
use tp_sim::robot_testing::{self as rt, BATTERY, PAYLOAD, SPEED};
use tp_sim::robots::{NO_MAX, TIMES_ONE};
use tp_sim::surface::TileRect;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const Q: QualityId = tp_sim::testing::PLAIN;
const ALL: TileRect = TileRect { x0: -2000, y0: -2000, w: 4000, h: 4000 };

fn yard() -> Driver {
    Driver::new(rt::protos())
}
fn item(d: &Driver, n: &str) -> ItemId {
    d.world.protos().item(n).unwrap()
}
fn want(d: &Driver, n: &str, min: u32, max: u32) -> RequestFilter {
    RequestFilter { item: item(d, n), quality: Q, min, max }
}
fn section(filters: Vec<RequestFilter>) -> RequestSection {
    RequestSection { active: true, multiplier: TIMES_ONE, group: String::new(), filters }
}
fn request(d: &mut Driver, e: EntityId, what: &[(&str, u32)]) {
    let filters = what.iter().map(|w| want(d, w.0, w.1, NO_MAX)).collect();
    d.act(ActionKind::SetRequests { entity: e, sections: vec![section(filters)] });
}
fn ghost(d: &mut Driver, n: &str, x: i32, y: i32) {
    let proto = d.world.protos().entity(n).unwrap();
    let (w, h) = d.world.protos().entities[proto.idx()].size(Dir::N);
    let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
    d.act(ActionKind::PlaceGhost { surface: S, proto, pos, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER });
}
fn robots(d: &mut Driver, nest: EntityId, kind: &str, n: u32) {
    d.put(nest, role::ROBOTS, kind, n);
}
fn no_rejects(d: &mut Driver) -> Vec<Event> {
    let ev = d.events();
    assert!(!ev.iter().any(|e| matches!(e, Event::ActionRejected { .. })), "{ev:?}");
    ev
}

/// Every item there is: in inventories, hands, robots and at sites, and the
/// robots themselves.
fn census(w: &World) -> BTreeMap<(ItemId, QualityId), i64> {
    let mut m = BTreeMap::new();
    let mut add = |s: ItemStack| {
        if s.count > 0 {
            *m.entry((s.item, s.quality)).or_default() += s.count as i64;
        }
    };
    for (id, _) in w.entities().iter() {
        for r in [role::MAIN, role::TRASH] {
            w.slots(id, r).unwrap_or(&[]).iter().for_each(|s| add(s.stack()));
        }
        if let Some(a) = w.arm(id) {
            add(a.held);
        }
    }
    for v in w.robots().robots() {
        add(World::robot_item(&v));
        if v.count > 0 {
            add(ItemStack { item: v.key.item(), quality: v.key.quality(), count: v.count });
        }
    }
    w.loose_items().for_each(|l| add(l.stack));
    m
}

/// A requester that an arm drains into a bin, `dist` tiles from its supplier.
fn supply_line(d: &mut Driver, dist: i32, porters: u32) -> [EntityId; 3] {
    d.build("zz-nest", 8, 6);
    d.build("zz-bin-offer", 0, 0);
    d.build("zz-bin-call", dist, 0);
    d.build("claw", dist, 1);
    d.build("bin", dist, 2);
    d.run(1);
    let (offer, call, bin) = (d.at(0, 0), d.at(dist, 0), d.at(dist, 2));
    d.act(ActionKind::Rotate { entity: d.at(dist, 1), dir: Dir::N });
    d.put(offer, role::MAIN, "ratchet", 600);
    request(d, call, &[("ratchet", 40)]);
    let nest = d.at(8, 6);
    robots(d, nest, "zz-porter", porters);
    [offer, call, bin]
}

#[test]
fn a_requester_stays_stocked_while_an_arm_drains_it() {
    let mut d = yard();
    let [offer, call, bin] = supply_line(&mut d, 16, 20);
    d.run(1500);
    no_rejects(&mut d);
    let (out, here) = (d.count(bin, role::MAIN, "ratchet"), d.count(call, role::MAIN, "ratchet"));
    assert!(out > 20 && (28..=42).contains(&here), "{out} taken, {here} in stock");
    let held: u32 = d.world.robots().robots().map(|v| v.count).sum::<u32>() + d.world.arm(d.at(16, 1)).unwrap().held.count;
    assert_eq!(out + here + held + d.count(offer, role::MAIN, "ratchet"), 600);
    let net = d.world.logistic_network_of(call).unwrap();
    assert_eq!(d.world.logistic_network_of(offer), Some(net));
    let v = d.world.logistic_networks().next().unwrap();
    assert_eq!((v.roboports, v.logistic.total, v.construction.total), (1, 20, 0));
    let totals = d.world.network_item(net, item(&d, "ratchet"), Q);
    assert!(totals.supply > 0);
    d.world.robots().audit();
}

/// One robot going to and fro without ever charging in between.
#[test]
fn throughput_follows_from_speed_payload_and_distance() {
    for (dist, bp, cargo) in [(16, 0, 0), (12, 10_000, 1)] {
        let mut b = tp_sim::testing::builder(Arc::new(rt::protos()), 1);
        b.surface("", Pos::new(0, 0), Day::default());
        b.free_power(S);
        let f = b.force(tp_sim::testing::PLAYER);
        (f.bonuses.robot_speed, f.bonuses.robot_cargo) = (bp, cargo);
        let mut d = yard();
        d = d.resume(b.finish());
        d.build("zz-nest", 6, 3);
        d.build("zz-bin-offer", 0, 0);
        d.build("zz-bin-call", dist, 0);
        d.run(1);
        let (nest, offer, call) = (d.at(6, 3), d.at(0, 0), d.at(dist, 0));
        d.put(offer, role::MAIN, "ratchet", 600);
        request(&mut d, call, &[("ratchet", 500)]);
        robots(&mut d, nest, "zz-porter", 1);
        d.run(600);
        let before = d.count(call, role::MAIN, "ratchet");
        d.run(1920); // too short to have to charge
        let got = (d.count(call, role::MAIN, "ratchet") - before) as f64;
        // There and back, each leg a whole number of ticks.
        let leg = (dist as f64 / (SPEED * (1.0 + bp as f64 / 1e4))).ceil();
        let rate = (PAYLOAD + cargo) as f64 / (2.0 * leg);
        let expect = 1920.0 * rate;
        assert!((got - expect).abs() <= (PAYLOAD + cargo) as f64, "{got} against {expect}");
    }
}

#[test]
fn active_bins_empty_into_storage_and_filters_choose_it() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.build("zz-bin-shed", 0, 0);
    d.build("zz-bin-keep", 3, 0); // nearest
    d.build("zz-bin-keep", 12, 0);
    d.run(1);
    let (nest, shed, near, far) = (d.at(6, 6), d.at(0, 0), d.at(3, 0), d.at(12, 0));
    let ash = item(&d, "ash");
    d.act(ActionKind::SetStorageFilter { entity: far, item: ash, quality: QualityId::NONE });
    d.act(ActionKind::SetFilter { entity: far, role: role::MAIN, slot: 0, item: ash }); // not for these
    robots(&mut d, nest, "zz-porter", 10);
    d.put(shed, role::MAIN, "ash", 60);
    d.put(shed, role::MAIN, "ratchet", 70);
    d.run(6000);
    assert_eq!(d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count(), 1);
    assert_eq!(d.world.logistic_chest(far).unwrap().filter, (ash, QualityId::NONE));
    assert_eq!((d.count(far, role::MAIN, "ash"), d.count(far, role::MAIN, "ratchet")), (60, 0));
    assert_eq!((d.count(near, role::MAIN, "ash"), d.count(near, role::MAIN, "ratchet")), (0, 70));
    assert!(d.world.slots(shed, role::MAIN).unwrap().iter().all(|s| s.count == 0));
}

#[test]
fn unwanted_items_and_those_above_the_maximum_leave_through_the_trash() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.build("zz-bin-call", 0, 0);
    d.build("zz-bin-keep", 10, 0);
    d.run(1);
    let (nest, call, keep) = (d.at(6, 6), d.at(0, 0), d.at(10, 0));
    let sections = vec![section(vec![want(&d, "ratchet", 10, 30)])];
    d.act(ActionKind::SetRequests { entity: call, sections });
    d.put(call, role::MAIN, "ratchet", 100);
    d.put(call, role::MAIN, "ash", 400); // eight stacks, for a trash of four
    d.run(10);
    assert_eq!((d.count(call, role::MAIN, "ratchet"), d.count(call, role::TRASH, "ratchet")), (30, 70));
    assert_eq!(d.count(call, role::MAIN, "ash"), 400, "only with the rule set");
    d.act(ActionKind::SetRequestRules { entity: call, rules: RequestRules { trash_unrequested: true, ..Default::default() } });
    d.run(1);
    // Two stacks were taken already.
    assert_eq!((d.count(call, role::MAIN, "ash"), d.count(call, role::TRASH, "ash")), (300, 100));
    robots(&mut d, nest, "zz-porter", 40);
    d.run(8000);
    no_rejects(&mut d);
    assert_eq!((d.count(keep, role::MAIN, "ash"), d.count(keep, role::MAIN, "ratchet")), (400, 70));
    assert_eq!(d.count(call, role::MAIN, "ratchet"), 30);
    d.put(call, role::TRASH, "ash", 5);
    d.run(1000);
    assert_eq!(d.count(keep, role::MAIN, "ash"), 405);
}

#[test]
fn sections_multiply_add_up_and_share_their_group() {
    let mut d = yard();
    d.build("zz-bin-call", 0, 0);
    d.build("zz-bin-stock", 2, 0);
    d.build("zz-bin-offer", 4, 0);
    d.build("zz-nest", 6, 6);
    d.run(1);
    let (a, b) = (d.at(0, 0), d.at(2, 0));
    let grouped = |f: Vec<RequestFilter>, m: u32| RequestSection { group: "ammo".into(), multiplier: m, ..section(f) };
    let sections = vec![grouped(vec![want(&d, "ash", 10, NO_MAX)], TIMES_ONE / 4), section(vec![want(&d, "ash", 5, NO_MAX)])];
    d.act(ActionKind::SetRequests { entity: a, sections });
    let sections = vec![
        grouped(vec![want(&d, "ratchet", 3, NO_MAX)], 2 * TIMES_ONE),
        RequestSection { active: false, ..section(vec![want(&d, "ash", 99, NO_MAX)]) },
    ];
    d.act(ActionKind::SetRequests { entity: b, sections });
    let offer = d.at(4, 0);
    request(&mut d, offer, &[("ash", 1)]);
    d.run(1);
    let ev = d.events();
    assert_eq!(ev.iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count(), 1, "it only offers");
    let ratchet = item(&d, "ratchet");
    let v = d.world.logistic_chest(a).unwrap();
    assert_eq!((v.sections[0].filters[0].item, v.sections[1].filters.len()), (ratchet, 1));
    let net = v.network;
    assert_eq!(d.world.logistic_chest(b).unwrap().mode, Mode::Buffer);
    // A quarter of 3, rounded up, and twice 3.
    assert_eq!(d.world.network_item(net, ratchet, Q).demand, 1 + 6);
    assert_eq!(d.world.network_item(net, item(&d, "ash"), Q).demand, 5);
    assert_eq!(d.world.network_items(net).len(), 2);
}

/// A nest on a real grid with a bin run that makes its robot charge.
fn charge_time(share: u64) -> (u64, u64) {
    let mut b = tp_sim::testing::builder(Arc::new(rt::protos()), 1);
    let p = b.protos().clone();
    b.surface("", Pos::new(0, 0), Day::default());
    b.auto_wires(true);
    let mut put = |n: &str, x: i32, y: i32| {
        let proto = p.entity(n).unwrap();
        let (w, h) = p.entities[proto.idx()].size(Dir::N);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER }).unwrap()
    };
    put("mast", 0, 0);
    let (nest, dynamo) = (put("zz-nest", 1, 1), put("dynamo", -3, 0));
    let robot = RobotSetup {
        surface: S,
        force: tp_sim::testing::PLAYER,
        item: p.item("zz-porter").unwrap(),
        quality: Q,
        pos: Pos::new(3 * FX, 3 * FX),
        energy: BATTERY / 2,
        cargo: ItemStack::EMPTY,
        task: RobotTask::Home,
    };
    b.robot(robot);
    let mut w = b.finish();
    let full = rt::CHARGE_RATE + 1_000_000;
    t::set_generator_output(&mut w, dynamo, full * share / 100);
    let state = |w: &World| w.robots().robots().next().unwrap().state;
    while state(&w) != State::Charging {
        w.tick();
    }
    assert_eq!(w.roboport_view(nest).unwrap().charging, 1);
    let from = w.now();
    w.set_timing(false);
    let (mut visits, mut handed) = (w.robots().work().robots_visited, 0);
    while state(&w) == State::Charging {
        w.tick();
        if state(&w) == State::Charging {
            assert_eq!(w.robots().work().robots_visited, visits);
            visits = w.robots().work().robots_visited;
            let s = w.stage_times();
            handed = s.events_fired + s.popped;
            assert_eq!(w.grid().power().demand(w.networks_of(nest)[0]).iter().sum::<u64>(), full);
        }
    }
    (w.now() - from, handed)
}

#[test]
fn a_brownout_stretches_the_charge_without_work() {
    let (full, a) = charge_time(100);
    let (half, b) = charge_time(50);
    assert!((full as i64 - 250).abs() <= 2, "half a battery at full power took {full}");
    assert!((half as i64 - 500).abs() <= 3, "{half} at half power");
    // At most the one wheel event that came too early.
    assert!(a <= 1 && b <= 1, "{a} {b}");
}

#[test]
fn a_nest_can_go_while_its_robots_are_out() {
    for second in [true, false] {
        let mut d = yard();
        let [offer, call, _] = supply_line(&mut d, 16, 20);
        if second {
            d.build("zz-nest", 16, 6); // reaches both bins
        }
        d.run(90);
        let before = census(&d.world);
        let flying = |w: &World| { let mut n = 0; w.visit_robots(S, ALL, |_| n += 1); n };
        let out = flying(&d.world);
        assert!(out > 0);
        d.events();
        let entity = d.at(8, 6);
        d.act(ActionKind::Mine { entity });
        d.run(1);
        let mut given = BTreeMap::new();
        for e in no_rejects(&mut d) {
            if let Event::GiveItems { stack, .. } = e {
                *given.entry((stack.item, stack.quality)).or_insert(0i64) += stack.count as i64;
            }
        }
        let nest = (item(&d, "zz-nest"), Q);
        assert_eq!(given.remove(&nest), Some(1));
        let mut now = census(&d.world);
        given.into_iter().for_each(|(k, n)| *now.entry(k).or_default() += n);
        assert_eq!(now, before);
        assert_eq!(d.world.logistic_network_of(call).is_some(), second);
        d.world.robots().audit();
        d.run(3000);
        // With somewhere to go they carry on; without, they wait for a new one.
        assert_eq!(d.world.logistic_networks().count(), second as usize);
        if !second {
            assert_eq!(flying(&d.world), out);
            d.build("zz-nest", 8, 6);
            d.run(3000);
        }
        let left = d.count(offer, role::MAIN, "ratchet");
        d.run(1000);
        assert!(d.count(offer, role::MAIN, "ratchet") + 10 < left, "they still carry");
        d.world.robots().audit();
    }
}

#[test]
fn power_makes_a_nest_part_of_a_network() {
    let mut d = Driver::powered(rt::protos());
    d.build("zz-nest", 1, 1);
    d.build("zz-bin-offer", 6, 6);
    d.run(1);
    let (nest, bin) = (d.at(1, 1), d.at(6, 6));
    assert_eq!((d.world.logistic_networks().count(), d.world.logistic_network_of(bin)), (0, None));
    d.build("mast", 0, 0);
    d.run(1);
    assert!(d.world.logistic_network_of(bin).is_some());
    let mast = d.at(0, 0);
    assert_eq!(t::demand(&d.world, mast), 1_000_000);
    robots(&mut d, nest, "zz-porter", 300);
    d.run(1);
    let v = d.world.roboport_view(nest).unwrap();
    assert_eq!((v.docked, v.robots), ([200, 0], vec![d.stack("zz-porter", 50); 4]), "four stacks of fifty");
    assert!(d.events().contains(&Event::GiveItems { player: PlayerId(0), seq: d.last_seq(), stack: d.stack("zz-porter", 100) }));
    d.take(nest, role::ROBOTS, 60);
    d.act(ActionKind::Mine { entity: mast });
    d.run(1);
    assert!(d.events().contains(&Event::GiveItems { player: PlayerId(0), seq: d.last_seq() - 1, stack: d.stack("zz-porter", 60) }));
    assert_eq!((d.world.logistic_networks().count(), d.world.roboport_view(nest).unwrap().docked[0]), (0, 140));
}

/// The places of a port as a player sees them: all of them, also when nothing is in, and one takes what lies in the place one clicks.
#[test]
fn a_nest_has_places_for_robots() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.run(1);
    let nest = d.at(6, 6);
    let places = |d: &Driver| -> Vec<u32> { d.world.roboport_view(nest).unwrap().robots.iter().map(|s| s.count).collect() };
    assert_eq!(places(&d), [0; 4]);
    let put = |d: &mut Driver, count, quality| {
        let stack = ItemStack { quality, ..d.stack("zz-porter", count) };
        d.act(ActionKind::PutStack { entity: nest, role: role::ROBOTS, slot: 2, stack });
        d.run(1);
    };
    put(&mut d, 60, Q);
    let fine = QualityId(0);
    put(&mut d, 3, fine);
    assert_eq!(places(&d), [50, 10, 3, 0]);
    d.events();
    let item = d.world.protos().item("zz-porter").unwrap();
    d.act(ActionKind::TakeStack { entity: nest, role: role::ROBOTS, slot: 2, item, count: 3 });
    d.run(1);
    let given = ItemStack { quality: fine, ..d.stack("zz-porter", 3) };
    assert!(d.events().contains(&Event::GiveItems { player: PlayerId(0), seq: d.last_seq(), stack: given }), "those of the place that was clicked");
    // Looked at before the others went: there is nothing in it any more, and still one gets what one asked for.
    d.act(ActionKind::TakeStack { entity: nest, role: role::ROBOTS, slot: 2, item, count: 3 });
    d.run(1);
    assert_eq!(places(&d), [50, 7, 0, 0]);
    // As a click with Shift sends it, which names no place.
    let stack = d.stack("zz-porter", 5);
    d.act(ActionKind::PutStack { entity: nest, role: role::MAIN, slot: tp_sim::action::ANY_SLOT, stack });
    d.run(1);
    assert_eq!(places(&d), [50, 12, 0, 0]);
}

/// Repair kits go into their own places by hand, with and without a place named; nothing else does, and what has no room comes back.
#[test]
fn a_nest_takes_repair_kits_by_hand() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.run(1);
    let nest = d.at(6, 6);
    let kit = d.world.protos().items.name(0).to_string();
    let most = d.world.protos().items[0].stack_size;
    let places = |d: &Driver| -> Vec<u32> { d.world.slots(nest, role::MAIN).unwrap().iter().map(|s| s.count).collect() };
    let put = |d: &mut Driver, name: &str, slot, count| {
        let stack = d.stack(name, count);
        d.events();
        d.act(ActionKind::PutStack { entity: nest, role: role::MAIN, slot, stack });
        d.run(1);
        d.events().iter().filter_map(|e| if let Event::GiveItems { stack, .. } = e { Some(stack.count) } else { None }).sum::<u32>()
    };
    let any = tp_sim::action::ANY_SLOT;
    assert_eq!((put(&mut d, &kit, any, 3), places(&d)), (0, vec![3, 0]));
    assert_eq!((put(&mut d, &kit, 1, 2), places(&d)), (0, vec![3, 2]));
    assert_eq!((put(&mut d, "zz-post", any, 4), places(&d)), (4, vec![3, 2]), "not a kit");
    assert_eq!((put(&mut d, "zz-porter", 0, 4), places(&d)), (4, vec![3, 2]), "a robot has places of its own");
    assert_eq!((put(&mut d, &kit, any, 2 * most), places(&d)), (5, vec![most, most]), "full");
    d.act(ActionKind::TakeStack { entity: nest, role: role::MAIN, slot: 0, item: ItemId(0), count: 7 });
    d.run(1);
    assert_eq!(places(&d), [most - 7, most]);
}

/// A robot is let go of anywhere, over anything, and flies to the port of its network. Where there is no network at all it stays in
/// the air, and comes in as soon as a port is built. Measured in the original, like this: from any distance (900 tiles) it sets out for the nearest
/// network, and it keeps to that one if a port is built right beside it afterwards.
#[test]
fn a_robot_is_let_go_out_of_the_hand() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.build("bin", 14, 0);
    d.run(1);
    let nest = d.at(6, 6);
    let docked = |d: &Driver, e: EntityId| d.world.roboport_view(e).unwrap().docked;
    let go = |d: &mut Driver, name: &str, x: i32, y: i32| {
        let proto = d.world.protos().entity(name).unwrap();
        d.act(ActionKind::Build { surface: SurfaceId(0), proto, pos: Pos::new(x * FX + 77, y * FX), dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER });
    };
    go(&mut d, "zz-porter", 14, 0);
    go(&mut d, "zz-porter", 7, 7);
    go(&mut d, "zz-mason", 0, 0);
    d.run(1);
    no_rejects(&mut d);
    assert!(docked(&d, nest).iter().sum::<u32>() < 3, "they fly there first");
    d.run(1200);
    assert_eq!(docked(&d, nest), [2, 1]);
    // They are robots like any other: out again by hand.
    d.act(ActionKind::TakeStack { entity: nest, role: role::ROBOTS, slot: tp_sim::action::ANY_SLOT, item: item(&d, "zz-porter"), count: 2 });
    d.run(1);
    assert_eq!(docked(&d, nest), [0, 1]);

    let mut d = yard();
    go(&mut d, "zz-porter", 9, 9);
    d.run(600);
    no_rejects(&mut d);
    d.build("zz-nest", 6, 6);
    d.run(1200);
    assert_eq!(docked(&d, d.at(6, 6)), [1, 0], "it waited in the air");
}

/// What nobody has anything to build from is no work: not one look at it in ten seconds, however much is planned. One thing that comes
/// into the store is used, and then all is quiet again.
#[test]
fn ten_thousand_plans_without_material_are_left_alone() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.build("zz-bin-keep", 0, 0);
    d.run(1);
    let (nest, keep) = (d.at(6, 6), d.at(0, 0));
    robots(&mut d, nest, "zz-mason", 5);
    d.run(600);
    let ticks = |d: &mut Driver| {
        let start = std::time::Instant::now();
        d.run(600);
        start.elapsed().as_secs_f64() * 1e6 / 600.0
    };
    let bare = ticks(&mut d);
    let start = std::time::Instant::now();
    for i in 0..10_000 {
        ghost(&mut d, "zz-post", i % 100 - 50, 12 + i / 100);
    }
    d.run(1);
    let placed = start.elapsed().as_secs_f64() * 1e3;
    no_rejects(&mut d);
    assert_eq!(d.world.ghosts_in(S, TileRect { x0: -60, y0: 0, w: 200, h: 200 }).len(), 10_000);
    d.run(10);
    let work = |d: &Driver| (d.world.robots().work().attempts, d.world.robots().work().robots_visited, d.world.robots().work().networks_visited);
    let before = work(&d);
    let full = ticks(&mut d);
    assert_eq!(work(&d), before);
    println!("placed in one tick: {placed:.1} ms; a tick {bare:.2} us without them, {full:.2} us with");
    d.put(keep, role::MAIN, "zz-post", 1);
    d.run(3000);
    assert_eq!(d.world.ghosts_in(S, TileRect { x0: -60, y0: 0, w: 200, h: 200 }).len(), 9_999);
    let before = work(&d);
    d.run(600);
    assert_eq!(work(&d), before);
}

/// In an ordinary world every height that machines stand on is a surface of its own, but a robot in the air belongs to all of them:
/// it finds a port at any height, whether that stands there already or is built later, in a saved world too. Not one in another world.
#[test]
fn a_robot_finds_a_port_at_another_height() {
    let mut d = yard();
    let there = (0..).take_while(|&i| d.world.surface(SurfaceId(i)).is_some()).count() as u16;
    let [low, high, cave, plain] = [0, 1, 2, 3].map(|i| SurfaceId(there + i));
    for name in ["mc:land@64", "mc:land@70", "mc:cave@64", "mc:land"] {
        d.act(ActionKind::OpenSurface { name: name.into() });
    }
    d.run(1);
    [low, high, cave, plain].into_iter().for_each(|s| t::free_power(&mut d.world, s));
    let build = |d: &mut Driver, name: &str, surface: SurfaceId, x: i32, y: i32| {
        let proto = d.world.protos().entity(name).unwrap();
        d.act(ActionKind::Build { surface, proto, pos: Pos::new(x * FX, y * FX), dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER });
        d.run(1);
        no_rejects(d);
    };
    let docked = |d: &Driver, s: SurfaceId, x: i32, y: i32| d.world.roboport_view(d.world.entity_at(s, x, y).unwrap()).unwrap().docked;
    build(&mut d, "zz-porter", low, 9, 9);
    build(&mut d, "zz-nest", cave, 8, 8);
    build(&mut d, "zz-nest", plain, 8, 8);
    d.run(600);
    assert_eq!((docked(&d, cave, 8, 8), docked(&d, plain, 8, 8)), ([0, 0], [0, 0]), "those are other worlds");
    d.world = World::load(&d.world.save()).unwrap();
    build(&mut d, "zz-nest", high, 40, 8);
    d.run(1200);
    assert_eq!(docked(&d, high, 40, 8), [1, 0], "one that waited, and was built higher up");
    // One that stands there already. Of two the nearer, though the other is on the robot's own height.
    build(&mut d, "zz-nest", low, 200, 8);
    build(&mut d, "zz-mason", low, 44, 20);
    d.run(1200);
    assert_eq!((docked(&d, high, 40, 8), docked(&d, low, 200, 8)), ([1, 1], [0, 0]));
}

#[test]
fn ghosts_are_built_and_marked_entities_taken_to_storage() {
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.build("zz-bin-keep", 0, 0);
    d.build("bin", 14, 0);
    d.run(1);
    let (nest, keep, bin) = (d.at(6, 6), d.at(0, 0), d.at(14, 0));
    robots(&mut d, nest, "zz-mason", 5);
    d.put(keep, role::MAIN, "zz-bin-offer", 3);
    d.put(keep, role::MAIN, "zz-post", 1);
    d.put(bin, role::MAIN, "ratchet", 9);
    ghost(&mut d, "zz-bin-offer", 10, 2);
    ghost(&mut d, "zz-bin-offer", 14, 0); // in the way: the bin is not marked
    d.run(1);
    assert!(d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
    d.act(ActionKind::MarkDeconstruct { entity: bin, on: true });
    ghost(&mut d, "zz-bin-offer", 14, 0); // waits for the bin to go
    ghost(&mut d, "zz-post", 12, 4);
    ghost(&mut d, "zz-bin-offer", 12, 4); // taken
    ghost(&mut d, "zz-bin-keep", 16, 4); // nobody has one
    d.run(1);
    assert!(d.world.is_marked(bin));
    let ghosts = d.world.ghosts_in(S, ALL);
    assert_eq!(ghosts.len(), 4);
    assert!(d.world.ghost(ghosts[1]).unwrap().job.is_none());
    let before = census(&d.world);
    d.run(3000);
    let ev = d.events();
    let built = |x, y| d.world.entities().info(d.at(x, y)).map(|i| d.world.protos().entities.name(i.proto.idx()).to_string());
    assert_eq!(built(10, 2).as_deref(), Some("zz-bin-offer"));
    assert_eq!(built(14, 0).as_deref(), Some("zz-bin-offer"));
    assert_eq!(built(12, 4).as_deref(), Some("zz-post"));
    assert_eq!(ev.iter().filter(|e| matches!(e, Event::GhostRemoved { built, .. } if built.is_some())).count(), 3);
    assert_eq!(d.world.ghosts_in(S, ALL), [ghosts[3]]);
    assert_eq!((d.count(keep, role::MAIN, "ratchet"), d.count(keep, role::MAIN, "ash")), (9, 1), "contents and the bin's own item");
    // Used up by building, gained by taking apart.
    let mut now = census(&d.world);
    *now.entry((item(&d, "zz-bin-offer"), Q)).or_default() += 2;
    *now.entry((item(&d, "zz-post"), Q)).or_default() += 1;
    *now.entry((item(&d, "ash"), Q)).or_default() -= 1;
    now.retain(|_, n| *n != 0);
    assert_eq!(now, before);
    // The new bin works in the network and with arms like any other.
    assert!(d.world.logistic_network_of(d.at(14, 0)).is_some());

    d.act(ActionKind::CancelGhost { ghost: ghosts[3] });
    d.act(ActionKind::MarkDeconstruct { entity: keep, on: true });
    d.act(ActionKind::MarkDeconstruct { entity: keep, on: false });
    d.run(500);
    no_rejects(&mut d);
    assert_eq!((d.world.ghosts_in(S, ALL).len(), d.world.entity_at(S, 0, 0)), (0, Some(keep)));
    d.world.robots().audit();
}

#[test]
fn a_hundred_thousand_robots_in_flight_cost_the_stage_nothing() {
    let mut b = tp_sim::testing::builder(Arc::new(rt::protos()), 1);
    let p = b.protos().clone();
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    for i in 0..600 {
        let pos = Pos::new((i % 25) * 40 * FX, i / 25 * 40 * FX);
        let proto = p.entity("zz-nest").unwrap();
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER }).unwrap();
    }
    for i in 0..100_000i32 {
        b.robot(RobotSetup {
            surface: S,
            force: tp_sim::testing::PLAYER,
            item: p.item("zz-porter").unwrap(),
            quality: Q,
            pos: Pos::new(-2000 * FX - i % 1000 * 50, i / 1000 * 2000),
            energy: BATTERY,
            cargo: ItemStack::EMPTY,
            task: RobotTask::Home,
        });
    }
    let mut w = b.finish();
    assert_eq!(b_flying(&w), 100_000);
    w.tick();
    w.tick();
    w.set_timing(false);
    let work = w.robots().work();
    let at = w.robots().robots().next().unwrap().pos;
    (0..1000).for_each(|_| w.tick());
    let s = w.stage_times();
    assert_eq!((s.events_fired, s.woken, s.popped, s.deferred), (0, 0, 0, 0));
    assert_eq!(w.robots().work(), work);
    let moved = w.robots().robots().next().unwrap().pos.x - at.x;
    assert!((moved - 125 * FX).abs() <= 4 * FX, "but they do move: {moved}");
}
fn b_flying(w: &World) -> usize {
    w.robots().robots().filter(|v| v.state != State::Docked).count()
}

/// Bins of every mode with arms and belts between them, and a player who does
/// all sorts of things to them.
fn playground() -> Driver {
    let mut d = Driver::powered(rt::protos());
    d.build("dynamo", -20, -20);
    for i in 0..6 {
        let (x, y) = (i % 3 * 24, i / 3 * 24);
        d.build("zz-nest", x, y);
        d.build("mast-long", x + 4, y);
        d.build("mast", x + 5, y + 2);
        for (k, n) in ["zz-bin-offer", "zz-bin-shed", "zz-bin-keep", "zz-bin-stock", "zz-bin-call", "zz-bin-keep"].iter().enumerate() {
            d.build(n, x + 6 + k as i32 * 2, y + 5);
        }
        // From the requester by belt to the offer of the same yard.
        d.build_dir("claw", x + 14, y + 4, Dir::S);
        (0..9).for_each(|k| d.build_dir("slatway", x + 14 - k, y + 3, Dir::W));
        d.build("claw", x + 6, y + 4);
    }
    d.build("mast-long", -16, -16);
    d.run(1);
    for i in 0..6 {
        let nest = d.at(i % 3 * 24, i / 3 * 24);
        robots(&mut d, nest, "zz-porter", 20);
        robots(&mut d, nest, "zz-mason", 5);
    }
    d.run(1);
    d
}

const KINDS: [&str; 4] = ["ash", "ratchet", "murk-lump", "plate-blank"];

/// Returns the stack a player puts in, if that is what happens.
/// What was put in, and where something was built by hand.
fn meddle(d: &mut Driver, rng: &mut Rng) -> (Option<ItemStack>, Option<(i32, i32)>) {
    let (mut put, mut hand) = (None, None);
    let e = EntityId(rng.below(d.world.entities().next_id().0));
    let (x, y) = (rng.below(80) as i32 - 4, rng.below(60) as i32 - 4);
    let bins = ["zz-bin-offer", "zz-bin-shed", "zz-bin-keep", "zz-bin-stock", "zz-bin-call"];
    let any = KINDS[rng.below(4) as usize];
    match rng.below(60) {
        0 => {
            // Not the grid, or everything soon stands still.
            if matches!(d.world.entities().locate(e), Some((Class::Chest | Class::Roboport | Class::Belt, _))) {
                d.act(ActionKind::Mine { entity: e })
            }
        }
        1 => {
            d.build(bins[rng.below(5) as usize], x, y);
            hand = Some((x, y));
        }
        2 => {
            d.build("zz-nest", x, y);
            hand = Some((x, y));
        }
        3..=6 => {
            let max = if rng.below(2) == 0 { NO_MAX } else { 60 };
            let sections = vec![section(vec![want(d, any, rng.below(50), max)])];
            d.act(ActionKind::SetRequests { entity: e, sections });
        }
        7 => {
            let rules = RequestRules { from_buffers: rng.below(2) == 0, exact: rng.below(2) == 0, trash_unrequested: rng.below(2) == 0 };
            d.act(ActionKind::SetRequestRules { entity: e, rules });
        }
        8 => {
            let item = if rng.below(2) == 0 { ItemId::NONE } else { item(d, any) };
            d.act(ActionKind::SetStorageFilter { entity: e, item, quality: Q });
        }
        9 | 10 => {
            let kind = ["zz-porter", "zz-mason"][rng.below(2) as usize];
            put = Some(d.stack(kind, 5));
            robots(d, e, kind, 5);
        }
        11 => d.take(e, role::ROBOTS, 3),
        12 => d.act(ActionKind::SetBar { entity: e, role: role::MAIN, bar: rng.below(13) as u16 }),
        13 => ghost(d, bins[rng.below(5) as usize], x, y),
        14 => d.act(ActionKind::MarkDeconstruct { entity: e, on: rng.below(4) > 0 }),
        15 => d.act(ActionKind::CancelGhost { ghost: rng.below(400) }),
        16..=20 => d.take(e, [role::MAIN, role::TRASH][rng.below(2) as usize], rng.below(80)),
        21..=31 => {
            let r = [role::MAIN, role::MAIN, role::TRASH][rng.below(3) as usize];
            let (what, n) = if rng.below(4) == 0 { (bins[rng.below(5) as usize], 2) } else { (any, 1 + rng.below(90)) };
            put = Some(d.stack(what, n));
            d.put(e, r, what, n);
        }
        _ => {}
    }
    (put, hand)
}

/// `SEEDS` runs more of them.
#[test]
fn a_long_random_run_loses_nothing() {
    let seeds = std::env::var("SEEDS").ok().and_then(|s| s.parse().ok()).unwrap_or(2);
    (0..seeds).for_each(|s| random_run(11 + s));
    // A delivery that fits only once half stacks are put together.
    random_run(1139);
}
fn random_run(seed: u64) {
    let mut d = playground();
    let mut rng = Rng::new(seed);
    // What the player put in and got out, and what building used up.
    let mut book = census(&d.world);
    d.events();
    let (mut built, mut delivered) = (0, 0u64);
    for tick in 0..12_000 {
        let n = d.world.robots().work().assignments;
        let (puts, hand) = meddle(&mut d, &mut rng);
        d.run(1);
        delivered += d.world.robots().work().assignments - n;
        let ev = d.events();
        let refused = ev.iter().any(|e| matches!(e, Event::ActionRejected { .. }));
        let add = |b: &mut BTreeMap<_, i64>, s: ItemStack, n: i64| *b.entry((s.item, s.quality)).or_insert(0i64) += n;
        if !refused {
            puts.iter().for_each(|s| add(&mut book, *s, s.count as i64));
        }
        for e in &ev {
            match *e {
                Event::GiveItems { stack, .. } => add(&mut book, stack, -(stack.count as i64)),
                Event::ItemSpilled { stack, .. } => add(&mut book, stack, -(stack.count as i64)),
                Event::RobotLost { robot, cargo } => {
                    add(&mut book, robot, -1);
                    add(&mut book, cargo, -(cargo.count as i64));
                }
                // By hand it costs nothing here; a robot has brought one.
                Event::GhostRemoved { built: b, .. } if b.is_some() && hand.is_none_or(|(x, y)| d.world.entity_at(S, x, y) != Some(b)) => {
                    let proto = d.world.entities().info(b).unwrap().proto;
                    let used = d.world.protos().items.iter().position(|(_, i)| i.places == proto).unwrap();
                    add(&mut book, ItemStack { item: ItemId(used as u16), quality: Q, count: 1 }, -1);
                    built += 1;
                }
                // The product of taking apart comes from nowhere.
                Event::EntityRemoved { proto, quality, .. } => {
                    for p in &d.world.protos().entities[proto.idx()].mined {
                        add(&mut book, ItemStack { item: p.item, quality, count: p.min }, p.min as i64);
                    }
                }
                _ => {}
            }
        }
        if tick % 100 == 0 {
            d.world.robots().audit();
            let mut now = census(&d.world);
            let on_belts = d.world.belt_net(S).unwrap().stats().items as i64;
            let mut diff = 0;
            book.retain(|_, n| *n != 0);
            for (k, n) in &book {
                let have = now.remove(k).unwrap_or(0);
                assert!(have <= *n, "seed {seed} tick {tick}: {k:?} from nothing, {have} of {n}");
                diff += n - have;
            }
            now.retain(|_, n| *n != 0);
            assert!(now.is_empty(), "seed {seed} tick {tick}: {now:?}");
            assert_eq!(diff, on_belts, "seed {seed} tick {tick}");
        }
    }
    assert!(delivered > 500 && built > 3, "seed {seed}: {delivered} assignments, {built} ghosts");
}

#[test]
fn robots_belts_and_arms_replay_and_survive_saving() {
    let seeds = std::env::var("SEEDS").ok().and_then(|s| s.parse().ok()).unwrap_or(2);
    (0..seeds).for_each(|s| replay(3 + s));
}
fn replay(seed: u64) {
    let run = |d: &mut Driver, rng: &mut Rng, n: u32| -> Vec<u64> {
        (0..n)
            .filter_map(|i| {
                meddle(d, rng);
                d.run(1);
                (i % 25 == 0).then(|| d.world.checksum())
            })
            .collect()
    };
    let (mut a, mut b) = (playground(), playground());
    let (mut ra, mut rb) = (Rng::new(seed), Rng::new(seed));
    assert_eq!(run(&mut a, &mut ra, 4000), run(&mut b, &mut rb, 4000));
    assert!(a.world.robots().work().assignments > 200);
    let bytes = a.world.save();
    let mut c = a.resume(World::load(&bytes).unwrap());
    assert_eq!(c.world.save(), bytes);
    assert_eq!(c.world.checksum(), a.world.checksum());
    let mut rc = ra.clone();
    assert_eq!(run(&mut a, &mut ra, 3000), run(&mut c, &mut rc, 3000));
    assert_eq!(a.world.save(), c.world.save());
}

#[test]
fn builder_and_actions_make_the_same_robots() {
    let parts = [("zz-nest", 6, 6), ("claw", 16, 1), ("bin", 16, 0), ("zz-bin-offer", 0, 0), ("zz-bin-call", 16, 2), ("zz-bin-keep", 3, 0), ("zz-bin-shed", 5, 0)];
    let mut d = Driver::powered(rt::protos());
    let mut b = tp_sim::testing::builder(Arc::new(rt::protos()), 77);
    let p = b.protos().clone();
    b.surface("", Pos::new(0, 0), Day::default());
    b.auto_wires(true);
    let parts: Vec<_> = parts.into_iter().chain([("mast", 5, 5), ("mast", 14, 4), ("dynamo", 10, 12), ("mast", 9, 11)]).collect();
    for &(n, x, y) in &parts {
        d.build(n, x, y);
        let proto = p.entity(n).unwrap();
        let (w, h) = p.entities[proto.idx()].size(Dir::N);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER }).unwrap();
    }
    let id = |n: &str| EntityId(parts.iter().position(|p| p.0 == n).unwrap() as u32);
    let sections = vec![section(vec![want(&d, "ratchet", 45, 90)])];
    let rules = RequestRules { trash_unrequested: true, ..Default::default() };
    let ash = item(&d, "ash");
    d.act(ActionKind::SetRequests { entity: id("zz-bin-call"), sections: sections.clone() });
    d.act(ActionKind::SetRequestRules { entity: id("zz-bin-call"), rules });
    d.act(ActionKind::SetStorageFilter { entity: id("zz-bin-keep"), item: ash, quality: QualityId::NONE });
    for (n, what, c) in [("zz-bin-offer", "ratchet", 100), ("zz-bin-call", "murk-lump", 20), ("zz-bin-shed", "ash", 30)] {
        d.put(id(n), role::MAIN, what, c);
    }
    d.act(ActionKind::MarkDeconstruct { entity: id("bin"), on: true });
    ghost(&mut d, "zz-post", 12, 9);
    for (kind, n) in [("zz-porter", 12), ("zz-mason", 3)] {
        robots(&mut d, id("zz-nest"), kind, n);
    }

    assert!(b.requests(id("zz-bin-call"), sections, rules));
    assert!(b.storage_filter(id("zz-bin-keep"), ash, None));
    for (n, what, c) in [("zz-bin-offer", "ratchet", 50), ("zz-bin-call", "murk-lump", 20), ("zz-bin-shed", "ash", 30)] {
        assert!(b.slot(id(n), role::MAIN, 0, d.stack(what, c)));
        if n == "zz-bin-offer" {
            assert!(b.slot(id(n), role::MAIN, 1, d.stack(what, c)));
        }
    }
    b.deconstruct(id("bin"));
    let post = p.entity("zz-post").unwrap();
    let pos = Pos::new(12 * FX + FX / 2, 9 * FX + FX / 2);
    b.ghost(EntityInfo { pos, proto: post, surface: S, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER }).unwrap();
    for (kind, n) in [("zz-porter", 12), ("zz-mason", 3)] {
        b.docked_robots(id("zz-nest"), d.stack(kind, n), None);
    }
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    for i in 0..3000 {
        d.run(1);
        w.tick();
        if i == 0 {
            // Players' building is counted, an import is not.
            tp_sim::testing::forget_stats(&mut d.world);
            tp_sim::testing::forget_stats(&mut w);
        }
        assert_eq!(d.world.checksum(), w.checksum(), "tick {i}");
    }
    no_rejects(&mut d);
    assert!(d.count(id("zz-bin-call"), role::MAIN, "ratchet") >= 45);
}

/// Robots set down in the middle of what an export says they were doing.
#[test]
fn robots_in_flight_take_up_their_tasks() {
    let mut b = tp_sim::testing::builder(Arc::new(rt::protos()), 1);
    let p = b.protos().clone();
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(S);
    let mut put = |n: &str, x: i32, y: i32| {
        let proto = p.entity(n).unwrap();
        let w = p.entities[proto.idx()].w as i32;
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + w * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER }).unwrap()
    };
    let (_, offer, call, keep, old) = (put("zz-nest", 6, 6), put("zz-bin-offer", 0, 0), put("zz-bin-call", 16, 0), put("zz-bin-keep", 3, 0), put("bin", 10, 0));
    let stack = |n: &str, count| ItemStack { item: p.item(n).unwrap(), quality: Q, count };
    b.slot(offer, role::MAIN, 0, stack("ratchet", 2));
    b.slot(keep, role::MAIN, 0, stack("zz-post", 1));
    let f = RequestFilter { item: stack("ratchet", 1).item, quality: Q, min: 4, max: NO_MAX };
    b.requests(call, vec![section(vec![f])], RequestRules::default());
    b.deconstruct(old);
    let post = |x: i32| EntityInfo { pos: Pos::new(x * FX + 128, 128), proto: p.entity("zz-post").unwrap(), surface: S, dir: Dir::N, quality: Q, force: tp_sim::testing::PLAYER };
    let (g1, g2) = (b.ghost(post(12)).unwrap(), b.ghost(post(14)).unwrap());
    let none = ItemStack::EMPTY;
    let robots = [
        ("zz-porter", none, RobotTask::Fetch { from: offer, to: call, stack: stack("ratchet", 2) }),
        ("zz-porter", stack("ratchet", 2), RobotTask::Bring { to: call }),
        ("zz-porter", stack("ash", 1), RobotTask::Bring { to: EntityId(99) }), // impossible: stored
        ("zz-porter", none, RobotTask::Fetch { from: offer, to: call, stack: stack("ash", 1) }), // likewise: goes home
        ("zz-mason", none, RobotTask::Build { from: Some(keep), ghost: g1 }),
        ("zz-mason", stack("zz-post", 1), RobotTask::Build { from: None, ghost: g2 }),
        ("zz-mason", none, RobotTask::TakeApart { entity: old }),
    ];
    for (i, (kind, cargo, task)) in robots.into_iter().enumerate() {
        let pos = Pos::new(4 * FX, i as i32 * FX);
        b.robot(RobotSetup { surface: S, force: tp_sim::testing::PLAYER, item: p.item(kind).unwrap(), quality: Q, pos, energy: BATTERY, cargo, task });
    }
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    let v: Vec<_> = w.robots().robots().collect();
    let state = |i: usize| v[i].state;
    assert_eq!([0, 1, 2, 4, 5, 6].map(state), [State::Flying; 6]);
    assert_eq!(state(3), State::ToDock);
    let ratchet = stack("ratchet", 1).item;
    assert_eq!((w.robots_due(offer, ratchet, Q), w.robots_due(call, ratchet, Q)), ((2, 0), (0, 4)));
    w.tick();
    w.robots().audit();
    (0..600).for_each(|_| w.tick());
    assert_eq!(w.robots().work().assignments, 0, "nobody else was needed");
    let count = |e, n: &str| w.slots(e, role::MAIN).unwrap().iter().filter(|s| s.item == p.item(n).unwrap()).map(|s| s.count).sum::<u32>();
    assert_eq!((count(call, "ratchet"), count(keep, "ash")), (4, 2));
    assert!(w.entity_at(S, 12, 0).is_some() && w.entity_at(S, 14, 0).is_some() && w.entity_at(S, 10, 0).is_none());
    assert_eq!(w.robots().robots().filter(|v| v.state == State::Docked).count(), 7);
}

#[test]
fn the_view_shows_robots_where_they_are() {
    let mut d = yard();
    supply_line(&mut d, 16, 20);
    d.run(60);
    let mut seen = vec![];
    d.world.visit_robots(S, ALL, |v| seen.push((v.robot, v.pos, v.count)));
    assert!(!seen.is_empty());
    d.run(1);
    let mut moved = 0;
    d.world.visit_robots(S, ALL, |v| {
        if let Some(b) = seen.iter().find(|s| s.0 == v.robot) {
            let step = (v.pos.x - b.1.x).abs().max((v.pos.y - b.1.y).abs());
            assert!(step <= 33);
            moved += (step > 0) as u32;
        }
    });
    assert!(moved > 0);
    let mut none = 0;
    d.world.visit_robots(S, TileRect { x0: 500, y0: 500, w: 100, h: 100 }, |_| none += 1);
    assert_eq!(none, 0);
}

#[test]
fn arms_stock_a_nest_with_robots_and_kits_until_it_is_full() {
    let mut d = yard();
    d.build("zz-nest", 0, 0);
    d.build("claw", 1, 5);
    d.build("claw", 1, 4);
    d.build("bin", 1, 6);
    d.build("bin", 2, 5);
    d.build("claw", 2, 4);
    d.run(1);
    let mine = d.at(1, 5);
    d.act(ActionKind::Mine { entity: mine });
    d.build("bin", 1, 5);
    for x in [1, 2] {
        let entity = d.at(x, 4);
        d.act(ActionKind::Rotate { entity, dir: Dir::S });
    }
    d.run(1);
    let (nest, robots_in, kits) = (d.at(0, 0), d.at(1, 5), d.at(2, 5));
    d.put(robots_in, role::MAIN, "zz-porter", 230);
    d.put(kits, role::MAIN, "ash", 130); // two stacks fit
    d.put(kits, role::MAIN, "ratchet", 5); // no business there
    d.run(20_000);
    let docked = |d: &Driver| d.world.roboport_view(nest).unwrap().docked[0];
    let held = |d: &Driver, x| d.world.arm(d.at(x, 4)).unwrap().held.count;
    assert_eq!((docked(&d), d.count(robots_in, role::MAIN, "zz-porter") + held(&d, 1)), (200, 30));
    assert_eq!((d.count(nest, role::MAIN, "ash"), d.count(kits, role::MAIN, "ratchet")), (100, 5));
    // Full and asleep, until one robot leaves.
    d.world.set_timing(false);
    d.run(500);
    let s = d.world.stage_times();
    assert_eq!((s.woken, s.events_fired), (0, 0));
    d.take(nest, role::ROBOTS, 7);
    d.run(2000);
    assert_eq!((docked(&d), d.count(robots_in, role::MAIN, "zz-porter") + held(&d, 1)), (200, 23));
}

/// Its wires and its network both follow a chest's contents by the same two
/// waiter links.
#[test]
fn a_wired_chest_tells_its_network_and_its_wires() {
    use tp_sim::control::{read, Control};
    let mut d = yard();
    d.build("zz-nest", 6, 6);
    d.build("zz-bin-offer", 0, 0);
    d.build("zz-bin-call", 12, 0);
    d.build("bin", 3, 0); // the other end of the wire
    d.run(1);
    let (nest, offer, call, end) = (d.at(6, 6), d.at(0, 0), d.at(12, 0), d.at(3, 0));
    d.act(ActionKind::SetControl { entity: offer, control: Control { reads: read::CONTENTS, ..Default::default() } });
    d.act(ActionKind::WireSignal { a: (offer, 0), b: (end, 0), green: false, on: true });
    d.put(offer, role::MAIN, "ratchet", 90);
    robots(&mut d, nest, "zz-porter", 10);
    request(&mut d, call, &[("ratchet", 30)]);
    let ratchet = item(&d, "ratchet");
    let signal = d.world.protos().signals.item(ratchet, Q);
    let shown = |d: &Driver| d.world.signal_at((end, 0), tp_circuit::Sel::RED, signal);
    d.run(5);
    no_rejects(&mut d);
    assert_eq!(shown(&d), 90);
    d.run(1500);
    no_rejects(&mut d);
    let left = d.count(offer, role::MAIN, "ratchet");
    assert!(left <= 60);
    assert_eq!(shown(&d), left as i32);
    let net = d.world.logistic_network_of(offer).unwrap();
    assert_eq!(d.world.network_item(net, ratchet, Q).supply, left as u64);
    d.world.robots().audit();
}
