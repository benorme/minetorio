//! A whole factory in one tick loop: drills, belts, kilns, a splitter, benches,
//! bins, and the grid that runs it. Built by actions and by `WorldBuilder`.

use std::sync::Arc;
use tp_base::*;
use tp_belt::Payload;
use tp_sim::action::role;
use tp_sim::build::{ArmSetup, CraftProgress};
use tp_sim::entity::EntityInfo;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;
use tp_sim::testing::PLAIN;

const S: SurfaceId = SurfaceId(0);
const DAY: u32 = 5000;

struct Part(&'static str, i32, i32, Dir);
struct Fill(i32, i32, u8, &'static str, u32);

/// Everything a layout is made of, in placing order.
#[derive(Default)]
struct Plan {
    parts: Vec<Part>,
    ore: Vec<(i32, i32, u32)>,
    recipes: Vec<(i32, i32, &'static str)>,
    fills: Vec<Fill>,
}

/// One production cell of 40 x 18 tiles, about ninety entities.
fn cell(p: &mut Plan, x: i32, y: i32, ore: u32, sink: &'static str, dynamo: bool) {
    let mut put = |n, dx, dy, d| p.parts.push(Part(n, x + dx, y + dy, d));
    (0..25).for_each(|i| put("slatway", i, 10, Dir::E));
    (12..26).for_each(|i| put("slatway", i, 5, Dir::E));
    put("slat-fork", 26, 5, Dir::E);
    for i in 27..35 {
        put("slatway", i, 5, Dir::E);
        put("slatway", i, 6, Dir::E);
    }
    [0, 3, 6].iter().for_each(|&i| put("auger", i, 7, Dir::S));
    for i in [12, 17, 22] {
        put("claw", i, 9, Dir::S);
        put("kiln", i, 7, Dir::N);
        put("claw-slow", i, 6, Dir::S);
        put("claw-slow", i + 2, 8, Dir::E);
        put("bin", i + 3, 8, Dir::N);
        p.fills.push(Fill(x + i + 3, y + 8, role::MAIN, "peat-brick", 2000));
    }
    let mut put = |n, dx, dy, d| p.parts.push(Part(n, x + dx, y + dy, d));
    put("claw", 29, 4, Dir::S);
    put("bench-mid", 28, 1, Dir::N);
    put("claw", 31, 2, Dir::W);
    put(sink, 32, 2, Dir::N);
    put("claw", 29, 7, Dir::N);
    put("bench-slow", 28, 8, Dir::N);
    put("claw", 31, 9, Dir::W);
    put(sink, 32, 9, Dir::N);
    for (i, j) in [(1, 11), (9, 8), (16, 8), (21, 8), (26, 8), (31, 8), (31, 4), (9, 12)] {
        put("mast", i, j, Dir::N);
    }
    put("cell", 0, 12, Dir::N);
    put("sunplate", 6, 12, Dir::N);
    put("sunplate", 10, 12, Dir::N);
    if dynamo {
        put("dynamo", 2, 12, Dir::N);
    }
    p.recipes.push((x + 29, y + 2, "press-ratchet"));
    p.recipes.push((x + 29, y + 9, "press-ratchet"));
    for i in 0..45 {
        p.ore.push((x + i % 9, y + 7 + i / 9 % 3, ore));
    }
}

fn plan(cells: i32, ore: u32, sink: &'static str) -> Plan {
    let mut p = Plan::default();
    for k in 0..cells {
        // Every third cell has only the sun and goes dark at night.
        cell(&mut p, k % 8 * 40 - 160, k / 8 * 18 - 40, ore, sink, k % 3 != 2);
    }
    p
}

fn day() -> Day {
    Day { length: DAY, ..Day::default() }
}

fn by_actions(p: &Plan, day: Day) -> Driver {
    let mut d = Driver::powered(t::protos());
    d.act(ActionKind::SetDay { surface: S, day });
    let kind = d.world.protos().resource("murk-seam").unwrap();
    let tiles = p.ore.iter().map(|o| (Pos::new(o.0, o.1), (kind, o.2))).collect();
    d.act(ActionKind::SetOre { surface: S, tiles });
    p.parts.iter().for_each(|q| d.build_dir(q.0, q.1, q.2, q.3));
    d.run(1); // from here on `Driver::at` finds them
    d
}

/// Ids by tile, as placing in order gives them.
fn ids(p: &Plan, protos: &Prototypes) -> std::collections::BTreeMap<(i32, i32), EntityId> {
    let mut m = std::collections::BTreeMap::new();
    for (i, q) in p.parts.iter().enumerate() {
        let (w, h) = protos.entities[protos.entity(q.0).unwrap().idx()].size(q.3);
        for n in 0..w * h {
            assert_eq!(m.insert((q.1 + n % w, q.2 + n / w), EntityId(i as u32)), None, "{} overlaps", q.0);
        }
    }
    m
}

/// All of it in tick 0.
fn all_at_once(p: &Plan) -> Driver {
    let mut d = Driver::powered(t::protos());
    let at = ids(p, &d.world.protos().clone());
    d.act(ActionKind::SetDay { surface: S, day: day() });
    let kind = d.world.protos().resource("murk-seam").unwrap();
    let tiles = p.ore.iter().map(|o| (Pos::new(o.0, o.1), (kind, o.2))).collect();
    d.act(ActionKind::SetOre { surface: S, tiles });
    p.parts.iter().for_each(|q| d.build_dir(q.0, q.1, q.2, q.3));
    p.recipes.iter().for_each(|r| d.recipe(at[&(r.0, r.1)], r.2));
    p.fills.iter().for_each(|f| d.put(at[&(f.0, f.1)], f.2, f.3, f.4));
    d
}

fn builder(p: &Plan) -> WorldBuilder {
    let mut b = tp_sim::testing::builder(Arc::new(t::protos()), 77);
    let protos = b.protos().clone();
    b.surface("", Pos::new(0, 0), day());
    let kind = protos.resource("murk-seam").unwrap();
    p.ore.iter().for_each(|o| b.ore(S, o.0, o.1, kind, o.2));
    b.auto_wires(true);
    for q in &p.parts {
        let proto = protos.entity(q.0).unwrap();
        let (w, h) = protos.entities[proto.idx()].size(q.3);
        let pos = Pos::new(q.1 * FX + w * FX / 2, q.2 * FX + h * FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir: q.3, quality: PLAIN, force: tp_sim::testing::PLAYER }).unwrap();
    }
    let at = ids(p, &protos);
    p.recipes.iter().for_each(|r| assert!(b.recipe(at[&(r.0, r.1)], protos.recipe(r.2).unwrap(), PLAIN)));
    b
}

fn fill(b: &mut WorldBuilder, p: &Plan) {
    let protos = b.protos().clone();
    let at = ids(p, &protos);
    for f in &p.fills {
        let item = protos.item(f.3).unwrap();
        let stack = protos.items[item.idx()].stack_size;
        for k in 0..f.4 / stack {
            assert!(b.slot(at[&(f.0, f.1)], f.2, k as u16, ItemStack { item, quality: PLAIN, count: stack }));
        }
    }
}

fn made(w: &World, item: &str) -> u64 {
    w.stats().made(w.protos().item(item).unwrap())
}
fn sums(w: &mut World, ticks: u64) -> Vec<u64> {
    let mut v = vec![];
    for _ in 0..ticks {
        w.tick();
        if w.now() % 100 == 0 {
            v.push(w.checksum());
        }
    }
    v
}

#[test]
fn a_big_factory_replays_and_survives_saving() {
    let p = plan(40, 5000, "bin");
    let run = || {
        let mut d = all_at_once(&p);
        let v = sums(&mut d.world, 6000);
        assert!(!d.events().iter().any(|e| matches!(e, Event::ActionRejected { .. })));
        (d, v)
    };
    let ((mut a, x), (_, y)) = (run(), run());
    assert_eq!(x, y);
    assert!(a.world.entities().len() > 3600);
    let (lumps, ratchets) = (made(&a.world, "murk-lump"), made(&a.world, "ratchet"));
    assert!(lumps > 3000 && ratchets > 300, "it must really run: {lumps} {ratchets}");
    assert!(a.world.stage_times().popped > 1000, "some cells brown out at night");

    let bytes = a.world.save();
    let mut c = World::load(&bytes).unwrap();
    assert_eq!(c.save(), bytes);
    assert_eq!(c.checksum(), a.world.checksum());
    assert_eq!(sums(&mut a.world, 3000), sums(&mut c, 3000));
    assert_eq!(a.world.save(), c.save());
}

#[test]
fn a_player_tearing_at_it_replays_too() {
    let p = plan(6, 5000, "bin");
    let names = ["slatway", "claw", "mast", "bin", "kiln", "slat-dive", "slat-fork", "slat-hopper", "auger", "dynamo", "sunplate", "cell"];
    let step = |d: &mut Driver, rng: &mut Rng| {
        for _ in 0..3 {
            let e = EntityId(rng.below(d.world.entities().next_id().0));
            let (x, y) = (rng.below(250) as i32 - 165, rng.below(24) as i32 - 42);
            let dir = Dir(rng.below(4) as u8 * 4);
            match rng.below(12) {
                0..=2 => d.act(ActionKind::Mine { entity: e }),
                3 => d.act(ActionKind::Rotate { entity: e, dir }),
                4 => d.act(ActionKind::Flip { entity: e }),
                5 => {
                    let b = EntityId(rng.below(d.world.entities().next_id().0));
                    d.act(ActionKind::Wire { a: e, b, on: rng.below(3) > 0 });
                }
                6 => d.act(ActionKind::SetSplitter { entity: e, in_side: rng.below(3) as u8, out_side: rng.below(3) as u8, filter: ItemId::NONE }),
                _ => d.build_dir(names[rng.below(12) as usize], x, y, dir),
            }
        }
        d.run(1);
    };
    let run = |n: u32, d: &mut Driver, rng: &mut Rng| {
        (0..n).map(|_| { step(d, rng); d.world.checksum() }).collect::<Vec<_>>()
    };
    let (mut a, mut b) = (all_at_once(&p), all_at_once(&p));
    a.run(1);
    b.run(1);
    let (mut ra, mut rb) = (Rng::new(4), Rng::new(4));
    assert_eq!(run(2500, &mut a, &mut ra), run(2500, &mut b, &mut rb));
    let mut c = a.resume(World::load(&a.world.save()).unwrap());
    let mut rc = ra.clone();
    assert_eq!(run(1500, &mut a, &mut ra), run(1500, &mut c, &mut rc));
}

#[test]
fn the_builder_and_the_player_build_the_same_world() {
    let p = plan(12, 5000, "bin");
    let mut a = all_at_once(&p);
    let mut b = builder(&p);
    fill(&mut b, &p);
    assert_eq!(b.ignored, 0);
    let mut b = b.finish();
    // Players' building is counted, an import is not.
    a.run(1);
    b.tick();
    tp_sim::testing::forget_stats(&mut a.world);
    tp_sim::testing::forget_stats(&mut b);
    assert_eq!(sums(&mut a.world, 5000), sums(&mut b, 5000));
    assert_eq!(a.world.checksum(), b.checksum());
}

/// Take a running factory apart into what an export holds and build it anew.
fn copy(w: &World, p: &Plan) -> World {
    let mut b = builder(p);
    let mut bends = vec![];
    for (id, info) in w.entities().iter() {
        for r in [role::MAIN, role::INPUT, role::OUTPUT, role::FUEL, role::BURNT] {
            for (k, s) in w.slots(id, r).unwrap_or(&[]).iter().enumerate() {
                b.slot(id, r, k as u16, s.stack());
            }
        }
        if let Some(v) = w.crafter_view(id) {
            if v.recipe.is_some() {
                b.recipe(id, v.recipe, v.quality);
            }
            // The recipe of a bench clears its buffers.
            for r in [role::INPUT, role::OUTPUT] {
                for (k, s) in w.slots(id, r).unwrap().iter().enumerate() {
                    b.slot(id, r, k as u16, s.stack());
                }
            }
            let done = matches!(v.state, CrafterState::Crafting | CrafterState::OutputFull).then_some(v.progress as f64 / 65536.0);
            b.craft(id, CraftProgress { done, bonus: v.bonus_progress, cycles: v.cycles, looked: false });
            b.burner(id, v.fuel_energy);
        }
        if let Some(v) = w.drill_view(id) {
            b.drill(id, v.progress as f64 / 65536.0, v.bonus_progress);
        }
        if let Some(a) = w.arm(id) {
            b.arm(id, ArmSetup { held: a.held, hand: w.trace_hand(id), ..Default::default() });
        }
        if let Some(q) = w.accumulator_charge(id) {
            b.charge(id, q);
        }
        if let Some(net) = w.belt_net(info.surface) {
            for k in 0..8 {
                let Some(l) = net.line_of(id, k) else { continue };
                let (at, len) = (net.locate(l, 0), net.line_desc(l).len);
                b.line_len(id, k, len);
                bends.push(id);
                if let Some((to, entry)) = net.line_target(l) {
                    let d = net.line_desc(to);
                    b.line_link(id, k, Some((d.owner, d.index, entry)));
                }
                for it in net.items(at.seg, at.pos + (at.pos > 0) as i32, at.pos + len as i32) {
                    let q: Payload = it.payload;
                    let st = ItemStack { item: q.item(), quality: q.quality(), count: q.count() as u32 };
                    b.line_item(id, k, (len as i32 - (it.pos - at.pos)) as u16, st);
                }
            }
        }
    }
    assert!(!bends.is_empty());
    assert_eq!(b.ignored, 0);
    b.finish()
}

#[test]
fn a_world_rebuilt_half_way_carries_on() {
    let p = plan(9, 50_000, "bin");
    let mut a = all_at_once(&p);
    a.run(DAY as u64 * 2); // whole days, since a new world starts at tick 0
    a.events();
    let mut b = copy(&a.world, &p);
    let items = |w: &World| w.belt_net(S).unwrap().stats().items;
    assert_eq!(items(&a.world), items(&b));
    let mut out = vec![];
    b.drain_events(&mut out);
    assert!(out.is_empty(), "nothing was lost: {out:?}");
    for (id, info) in a.world.entities().iter() {
        // On short power an arm stands between two ticks of its swing. The copy
        // has it on the nearer one: half a step off, and what rounding its hand
        // to 1/256 of a tile takes. That is what a right copy can be off by, not
        // a margin: slow arms are held to less than the 1000 all once had.
        let most = match a.world.protos().entities[info.proto.idx()].data {
            proto::EntityData::Inserter { rotation, .. } => (rotation * 65536.0 / 2.0) as i16 + 60,
            _ => 0,
        };
        let near = |x: Option<ArmPose>, y: Option<ArmPose>| match (x, y) {
            (Some(x), Some(y)) => x.held == y.held && (x.rotation.wrapping_sub(y.rotation) as i16).abs() <= most,
            (x, y) => x == y,
        };
        assert!(near(a.world.arm(id), b.arm(id)), "{:?} {:?}", a.world.arm(id), b.arm(id));
    }
    let before = made(&a.world, "ratchet");
    a.run(6000);
    let mut again = World::load(&b.save()).unwrap();
    assert_eq!(sums(&mut b, 6000), sums(&mut again, 6000));
    let (x, y) = (made(&a.world, "ratchet") - before, made(&b, "ratchet"));
    assert!(x > 300 && x.abs_diff(y) * 100 < x, "{x} against {y}");
}

fn idle(w: &mut World) -> bool {
    w.set_timing(false);
    (0..200).for_each(|_| w.tick());
    let s = w.stage_times();
    (s.events_fired, s.woken, s.popped, s.deferred) == (0, 0, 0, 0) && w.belt_net(S).unwrap().stats().awake == 0
}

#[test]
fn a_jammed_factory_and_a_starved_one_cost_nothing() {
    for (ore, sink) in [(1_000_000, "crate"), (30, "bin")] {
        let p = plan(6, ore, sink);
        let mut d = by_actions(&p, Day::default());
        for r in &p.recipes {
            let e = d.at(r.0, r.1);
            d.recipe(e, r.2);
        }
        for f in &p.fills {
            let e = d.at(f.0, f.1);
            d.put(e, f.2, f.3, f.4);
        }
        if sink == "crate" {
            for q in p.parts.iter().filter(|q| q.0 == "crate") {
                let entity = d.at(q.1, q.2);
                d.act(ActionKind::SetBar { entity, role: role::MAIN, bar: 1 });
            }
        }
        d.run(3000);
        assert!(!idle(&mut d.world));
        d.run(150_000);
        assert!(idle(&mut d.world), "{:?}", d.world.stage_times());
        assert!(made(&d.world, "ratchet") > 100);
        if sink == "crate" {
            // Room in one crate brings its bench back to life.
            let q = p.parts.iter().find(|q| q.0 == "crate").unwrap();
            let n = made(&d.world, "ratchet");
            let e = d.at(q.1, q.2);
            d.take(e, role::MAIN, 10);
            d.run(1000);
            assert!(made(&d.world, "ratchet") >= n + 9);
        }
    }
}

/// State an export gives outright, where the layout alone would say otherwise.
#[test]
fn explicit_wires_lines_and_close_items() {
    let mut b = tp_sim::testing::builder(Arc::new(t::protos()), 1);
    let protos = b.protos().clone();
    b.surface("yard", Pos::new(5, 6), Day::default());
    let mut put = |b: &mut WorldBuilder, n: &str, x: i32, y: i32, dir| {
        let proto = protos.entity(n).unwrap();
        let pos = Pos::new(x * FX + FX / 2, y * FX + FX / 2);
        b.entity(EntityInfo { pos, proto, surface: S, dir, quality: PLAIN, force: tp_sim::testing::PLAYER })
    };
    let masts: Vec<_> = (0..3).map(|i| put(&mut b, "mast", i * 4, 5, Dir::N).unwrap()).collect();
    b.wire(masts[0], masts[2]);
    b.wire(masts[2], masts[0]); // named from both ends
    let belts: Vec<_> = (0..3).map(|i| put(&mut b, "slatway", i, 0, Dir::E).unwrap()).collect();
    assert_eq!(put(&mut b, "bin", 1, 0, Dir::N), Err(Reject::Blocked));
    let item = ItemStack { item: protos.item("ratchet").unwrap(), quality: PLAIN, count: 1 };
    b.line_len(belts[2], 0, 200);
    [0, 56, 120].iter().for_each(|p| b.line_item(belts[2], 0, *p, item));
    b.line_link(belts[0], 1, None);
    b.line_item(belts[0], 1, 100, item);
    let mut w = b.finish();
    assert_eq!(w.surface_info(S), Some(("yard", Pos::new(5, 6))));
    assert_eq!(w.networks_of(masts[0]), w.networks_of(masts[2]));
    assert_ne!(w.networks_of(masts[0]), w.networks_of(masts[1]));
    assert_eq!(w.wires(masts[0]).collect::<Vec<_>>(), [masts[2]]);
    let net = w.belt_net(S).unwrap();
    let l = net.line_of(belts[2], 0).unwrap();
    assert_eq!((net.line_desc(l).len, net.stats().items), (200, 4));
    (0..200).for_each(|_| w.tick());
    let mut xs = vec![];
    w.visit_belt_items(S, surface::TileRect { x0: 0, y0: 0, w: 3, h: 1 }, |i| xs.push(i.pos.x));
    // The cut lane stops at the end of its own tile.
    assert!(xs.contains(&FX), "{xs:?}");
}
