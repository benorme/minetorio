//! Pipes, tanks, pumps, steam, fluid recipes and heat inside the world tick.

use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::entity::EntityInfo;
use tp_sim::proto::{FluidIn, FLUID_ONE};
use tp_sim::testing::{demand, Driver};
use tp_sim::testing_fluids::{protos, GRUEL, ICHOR, VAPOUR};
use tp_sim::*;
use tp_sim::testing::PLAIN;

const S: SurfaceId = SurfaceId(0);

/// A lake north of y = 0 and dry land south of it.
fn yard() -> Driver {
    let mut d = Driver::powered(protos());
    lake(&mut d);
    d
}
fn lake(d: &mut Driver) {
    let bog = d.world.protos().tile("bog").unwrap();
    for cx in -2..4 {
        d.act(ActionKind::SetTiles { surface: S, cx, cy: -1, tiles: vec![bog; 1024] });
    }
}
fn ducts(d: &mut Driver, from: (i32, i32), to: (i32, i32)) {
    for y in from.1..=to.1 {
        (from.0..=to.0).for_each(|x| d.build("duct", x, y));
    }
}
fn made(d: &Driver, item: &str) -> u64 {
    d.world.stats().made(d.world.protos().item(item).unwrap())
}
fn total(d: &Driver, e: EntityId, b: usize) -> u64 {
    d.world.fluid_view(e, b).unwrap().total
}
fn rejected(d: &mut Driver) -> Vec<u8> {
    let why = |e| if let Event::ActionRejected { reason, .. } = e { Some(reason) } else { None };
    d.events().into_iter().filter_map(why).collect()
}
fn sums(w: &mut World, n: u32) -> Vec<u64> {
    (0..n).map(|_| { w.tick(); w.checksum() }).collect()
}
/// Nothing at all happens in a tick.
fn silent(d: &mut Driver) -> bool {
    d.run(1);
    d.world.set_timing(false);
    d.run(50);
    let t = d.world.stage_times();
    d.world.fluid_active() == 0 && (t.events_fired, t.woken, t.popped) == (0, 0, 0)
}

/// Runs, and then every fluid has changed by what was made and used, to the last
/// part of a unit. What a pump drew from the lake counts as made.
fn accounted(d: &mut Driver, ticks: u32) -> Vec<(u64, u64)> {
    let books = |d: &Driver| -> Vec<(u64, u64)> {
        let sum = |i: usize| (d.world.stats().fluid_made(FluidId(i as u16)), d.world.stats().fluid_used(FluidId(i as u16)));
        (0..d.world.protos().fluids.len()).map(sum).collect()
    };
    let (full, then) = (d.world.fluid_totals(), books(d));
    d.run(ticks as u64);
    let (now, after) = (d.world.fluid_totals(), books(d));
    let flows: Vec<_> = after.iter().zip(&then).map(|(a, b)| (a.0 - b.0, a.1 - b.1)).collect();
    for i in 0..full.len() {
        assert_eq!(now[i] + flows[i].1, full[i] + flows[i].0, "{}", d.world.protos().fluids.name(i));
    }
    flows
}

#[test]
fn boilers_and_generators_keep_books() {
    let mut d = yard();
    steam_plant(&mut d, 2);
    for i in 0..8 {
        d.build("bench-wet", i * 4, 20);
        if i % 2 == 0 {
            d.build("mast", i * 4 + 3, 19);
        }
    }
    d.run(1);
    for i in 0..8 {
        let e = d.at(i * 4, 20);
        d.recipe(e, "press-ratchet");
        d.put(e, role::INPUT, "plate-blank", 100);
    }
    stoke(&mut d, 2, 3);
    let flows = accounted(&mut d, 3000);
    assert!(flows[VAPOUR.idx()].0 > 0 && flows[VAPOUR.idx()].1 > 0);
    assert!(flows.iter().filter(|f| f.1 > 0).count() >= 2, "water was used too: {flows:?}");
}

/// A dredge, `n` scalders in a row and two whirlers for each. Water runs along
/// y = 5 through the scalders, vapour up into a header and down the whirlers.
fn steam_plant(d: &mut Driver, n: i32) {
    d.build("dredge", 0, 0);
    ducts(d, (0, 1), (0, 11));
    for k in 0..n {
        let x = 1 + k * 7;
        // Turned round, its water runs in the upper row and vapour leaves below.
        d.build_dir("scalder", x, 11, Dir::S);
        ducts(d, (x + 3, 11), (x + 6, 11));
        ducts(d, (x + 1, 13), (x + 5, 13));
        d.build("whirler", x, 14);
        d.build("whirler", x + 4, 14);
        d.build("mast", x + 3, 14);
    }
    d.run(1);
    assert_eq!(rejected(d), []);
}
fn stoke(d: &mut Driver, n: i32, bricks: u32) {
    for k in 0..n {
        let e = d.at(1 + k * 7, 11);
        d.put(e, role::FUEL, "peat-brick", bricks);
    }
}

#[test]
fn a_steam_plant_carries_its_load_goes_dark_and_comes_back() {
    let mut d = yard();
    steam_plant(&mut d, 2);
    // A row of machines that wants less than the plant can give.
    for i in 0..8 {
        d.build("bench-wet", i * 4, 20);
        if i % 2 == 0 {
            d.build("mast", i * 4 + 3, 19);
        }
    }
    d.run(1);
    for i in 0..8 {
        let e = d.at(i * 4, 20);
        d.recipe(e, "press-ratchet");
        d.put(e, role::INPUT, "plate-blank", 100);
    }
    d.run(300);
    assert_eq!(made(&d, "ratchet"), 0, "no fire, no power");
    let mast = d.at(4, 14);
    let net = |d: &Driver| *d.world.grid().power().flow(d.world.networks_of(mast)[0]);
    assert_eq!(net(&d).generated, 0);

    stoke(&mut d, 2, 3);
    d.run(120);
    assert_eq!(demand(&d.world, mast), net(&d).generated);
    let engines: Vec<_> = [(1, 14), (5, 14), (8, 14), (12, 14)].iter().map(|p| d.at(p.0, p.1)).collect();
    let v = d.world.generator_view(engines[0]).unwrap();
    assert_eq!(v.offered, 15_000_000_000, "900 kW from half a unit of vapour a tick");
    assert!(engines.iter().all(|e| d.world.generator_view(*e).unwrap().given == v.given && v.given > 0));

    // What was burnt is what was used, but for the vapour still in the pipes.
    let before = made(&d, "ratchet");
    d.run(6000);
    let held = total(&d, engines[0], 0) as u128 + total(&d, engines[2], 0) as u128;
    let heat = 200u128 * 150 * 1_000_000 * held / FLUID_ONE as u128;
    let used = d.world.grid().power().stats(d.world.networks_of(mast)[0]).generated;
    let brick = 300_000_000_000u128;
    let left: u128 = [1, 8].iter().map(|x| d.world.boiler_view(d.at(*x, 11)).unwrap().fuel_energy as u128).sum();
    let gone = 6 * brick - left;
    assert!(gone.abs_diff(used + heat) < brick / 1000, "{gone} burnt, {used} used, {heat} kept");
    let after = made(&d, "ratchet");
    assert!(after > before);

    // Dark now: nothing moves and nothing costs anything.
    assert_eq!(net(&d).generated, 0);
    assert!(silent(&mut d));
    assert_eq!(made(&d, "ratchet"), after);
    assert_eq!(d.world.boiler_view(d.at(1, 11)).unwrap().state, BoilerState::NoHeat);

    stoke(&mut d, 2, 5);
    d.run(200);
    assert!(made(&d, "ratchet") > after);
    assert_eq!(demand(&d.world, mast), net(&d).generated);
}

#[test]
fn an_overloaded_plant_gives_all_it_has() {
    let mut d = yard();
    steam_plant(&mut d, 1);
    // One scalder makes 1.8 MW; these want about twice that.
    let n = 60;
    for i in 0..n {
        d.build("bench-wet", i % 15 * 4, 20 + i / 15 * 5);
        d.build("mast", i % 15 * 4 + 3, 19 + i / 15 * 5);
    }
    d.run(1);
    for i in 0..n {
        let e = d.at(i % 15 * 4, 20 + i / 15 * 5);
        d.recipe(e, "press-ratchet");
        d.put(e, role::INPUT, "plate-blank", 100);
    }
    stoke(&mut d, 1, 50);
    d.run(300);
    let mast = d.at(4, 14);
    let net = d.world.networks_of(mast)[0];
    let flow = *d.world.grid().power().flow(net);
    // Within a millionth: shares of the vapour are rounded down.
    assert!((29_999_900_000..=30_000_000_000).contains(&flow.generated), "{}", flow.generated);
    assert!(demand(&d.world, mast) > 2 * flow.generated * 95 / 100);
    assert!(d.world.grid().power().satisfaction(net, tp_power::Class::Secondary) < CLOCK_ONE * 6 / 10);
}

#[test]
fn a_burning_generator_uses_fuel_only_for_what_it_gives() {
    let mut d = Driver::powered(protos());
    d.build("putter", 0, 0);
    d.build("mast", 2, 0);
    d.run(1);
    let (e, mast) = (d.at(0, 0), d.at(2, 0));
    d.put(e, role::FUEL, "peat-brick", 1);
    d.run(5);
    assert_eq!(d.world.generator_view(e).unwrap().offered, 5_000_000_000);
    assert!(silent(&mut d), "ready, but nobody asks");
    // Asked for more than it has, it runs for one second on one brick.
    for i in 0..10 {
        d.build("bench-wet", i % 2 * 4, 3 + i / 2 * 4);
        d.build("mast", 3, 3 + i / 2 * 4);
    }
    d.run(1);
    for i in 0..10 {
        let b = d.at(i % 2 * 4, 3 + i / 2 * 4);
        d.recipe(b, "press-ratchet");
        d.put(b, role::INPUT, "plate-blank", 100);
    }
    d.run(300);
    let used = d.world.grid().power().stats(d.world.networks_of(mast)[0]).generated;
    let v = d.world.generator_view(e).unwrap();
    assert_eq!((v.offered, v.fuel_energy), (0, 0));
    assert!((300_000_000_000..310_000_000_000u128).contains(&used), "{used}");
    assert_eq!(d.count(e, role::BURNT, "ash"), 1);
}

/// gruel -> ichor -> ratchets, with a shunt between two pipes.
fn chain(d: &mut Driver) {
    d.build("dredge", 0, 0);
    ducts(d, (0, 1), (0, 1));
    d.build("duct-dive", 0, 2); // down, and up again six tiles on
    d.build_dir("duct-dive", 0, 8, Dir::S);
    d.build("bench-wet", 0, 9);
    d.build("duct", 0, 12);
    d.build_dir("shunt", 1, 12, Dir::E);
    d.build("duct", 3, 12);
    d.build("bench-wet", 3, 13);
    d.build("mast", 4, 11);
    d.build("dynamo", 5, 9);
    d.run(1);
    let (a, b) = (d.at(1, 10), d.at(4, 14));
    d.recipe(a, "t-stew");
    d.recipe(b, "v-set");
    d.put(b, role::INPUT, "plate-blank", 40);
}

#[test]
fn a_fluid_chain_runs_through_pipes_and_a_pump() {
    let mut d = yard();
    chain(&mut d);
    d.run(12000);
    assert_eq!(rejected(&mut d), []);
    let (a, b, shunt) = (d.at(1, 10), d.at(4, 14), d.at(1, 12));
    assert_eq!(made(&d, "ratchet"), 40);
    let v = d.world.fluid_view(d.at(3, 12), 0).unwrap();
    assert_eq!((v.fluid, v.filter, v.fill), (ICHOR, ICHOR, 65536));
    assert_eq!(v.temp, 2500);
    // All is full: the first machine's box holds 1000, the next 10 do not fit, and
    // it has stopped.
    assert_eq!(d.world.crafter_view(a).unwrap().state, CrafterState::OutputFull);
    let held = d.world.fluid_amounts(a).unwrap().to_vec();
    assert_eq!(held.len(), 2);
    // The second filled up its four crafts when it began its last, and stands with
    // three. Its two openings hold the least there is, and nothing else is missing.
    assert_eq!(d.world.fluid_amounts(b).unwrap()[0], 15 * FLUID_ONE);
    assert_eq!(held[1], 995 * FLUID_ONE - 2);
    assert_eq!(d.world.pump_moved(shunt), Some(0));
    // The shunt is down to its idle draw.
    let idle: u64 = 3 * 1000;
    assert_eq!(demand(&d.world, d.at(4, 11)), idle);
    assert!(silent(&mut d));

    // Every unit of ichor is somewhere.
    let made_units = d.world.crafter_view(a).unwrap().cycles as u64 * 10 * FLUID_ONE;
    let pipes = total(&d, d.at(0, 12), 0) + total(&d, d.at(3, 12), 0);
    let stock = d.world.fluid_amounts(b).unwrap()[0];
    assert_eq!(made_units, held[1] + pipes + stock + 40 * 5 * FLUID_ONE);

    // More plates start the whole chain again, though the pipes never run dry.
    d.take(b, role::OUTPUT, 40);
    d.put(b, role::INPUT, "plate-blank", 40);
    d.run(3000);
    assert_eq!(made(&d, "ratchet"), 80);
    assert!(d.world.crafter_view(a).unwrap().cycles as u64 * 10 * FLUID_ONE > made_units);
}

#[test]
fn a_machine_sleeps_while_its_fluid_is_out() {
    let mut d = Driver::new(protos());
    d.build("bench-wet", 0, 1);
    d.build("duct", 0, 0);
    d.run(1);
    let b = d.at(1, 2);
    d.recipe(b, "v-set");
    d.put(b, role::INPUT, "plate-blank", 40);
    d.run(5);
    assert_eq!(d.world.crafter_view(b).unwrap().state, CrafterState::WaitIngredients);
    assert!(silent(&mut d));
    // A second machine that makes some, joined on later.
    d.build("bench-wet", 0, -3);
    d.build("vat", 1, 5);
    d.run(1);
    let a = d.at(1, -2);
    d.recipe(a, "t-stew");
    d.run(1);
    let fed = testing::fluid_put(&mut d.world, a, 0, 40 * FLUID_ONE);
    assert_eq!(fed, 40 * FLUID_ONE);
    d.run(600);
    assert_eq!(made(&d, "ratchet"), 4);
    assert!(silent(&mut d));
}

#[test]
fn different_fluids_are_not_joined() {
    let mut d = yard();
    d.build("dredge", 0, 0);
    ducts(&mut d, (0, 1), (2, 1));
    d.build("bench-wet", 5, 2);
    d.build("bench-wet", 5, -2);
    d.build("mast", 9, 9);
    d.run(20);
    assert_eq!(rejected(&mut d).len(), 1, "the second bench stands in the lake");
    let b = d.at(6, 3);
    d.recipe(b, "v-set");
    ducts(&mut d, (4, 1), (5, 1));
    d.run(1);
    assert_eq!(rejected(&mut d), []);
    // The last gap would join gruel to a machine for ichor.
    d.build("duct", 3, 1);
    d.run(1);
    assert_eq!(rejected(&mut d), [Reject::FluidMix as u8]);
    assert_eq!(d.world.entity_at(S, 3, 1), None);
    // Nor can the recipe be set against what is in the pipes.
    d.act(ActionKind::SetRecipe { entity: b, recipe: RecipeId::NONE, quality: PLAIN });
    d.build("duct", 3, 1);
    d.run(20);
    assert_eq!(rejected(&mut d), []);
    d.recipe(b, "v-set");
    d.run(1);
    assert_eq!(rejected(&mut d), [Reject::FluidMix as u8]);
    assert_eq!(d.world.crafter_view(b).unwrap().recipe, RecipeId::NONE);
    d.recipe(b, "t-stew");
    d.run(1);
    assert_eq!(rejected(&mut d), []);
    assert_eq!(d.world.fluid_view(b, 0).unwrap().fluid, GRUEL);
    // A dredge on dry land has nothing to draw.
    d.build("dredge", 20, 20);
    d.run(1);
    assert_eq!(rejected(&mut d), [Reject::Blocked as u8]);
}

#[test]
fn turning_and_mirroring_move_the_connections_and_keep_the_fluid() {
    let mut d = yard();
    d.build("dredge", 0, 0);
    ducts(&mut d, (0, 1), (3, 1));
    d.build("vat", 4, 1); // its west side opens in the top row
    d.run(300);
    let (vat, duct) = (d.at(5, 2), d.at(3, 1));
    let full = total(&d, vat, 0);
    assert_eq!(full, total(&d, duct, 0));
    assert_eq!((d.world.shape_code(duct), d.world.shape_code(vat)), (2 | 8, 8));
    d.act(ActionKind::Rotate { entity: vat, dir: Dir::E });
    d.run(1);
    assert_eq!(rejected(&mut d), []);
    // Turned, it is on its own with its part of what there was.
    let v = d.world.fluid_view(vat, 0).unwrap();
    assert_eq!(v.total_capacity, 25_000 * FLUID_ONE);
    assert!(v.amount > full * 9 / 10);
    assert_eq!(d.world.shape_code(duct), 8);
    d.act(ActionKind::Flip { entity: vat });
    d.run(1);
    assert!(d.world.is_mirrored(vat));
    assert_eq!(d.world.shape_code(vat), 8, "the mirror image reaches the pipe again");
    assert!(total(&d, vat, 0) >= v.amount && total(&d, vat, 0) == total(&d, duct, 0));
    // Mining gives nothing back but leaves the pipes in order.
    d.act(ActionKind::Mine { entity: vat });
    d.run(30);
    assert_eq!(total(&d, duct, 0), d.world.fluid_view(duct, 0).unwrap().total_capacity);
}

#[test]
fn buried_pipes_join_the_nearest_end() {
    let mut d = Driver::powered(protos());
    d.build_dir("duct-dive", 0, 0, Dir::W); // the buried side looks east
    d.build_dir("duct-dive", 10, 0, Dir::E);
    d.build_dir("duct-dive", 0, 5, Dir::W);
    d.build_dir("duct-dive", 11, 5, Dir::E);
    d.run(1);
    let whole = |d: &Driver, x, y| d.world.fluid_view(d.at(x, y), 0).unwrap().total_capacity / FLUID_ONE;
    assert_eq!((whole(&d, 0, 0), whole(&d, 0, 5)), (200, 100));
    // A new end between two takes the place of the far one, and gives it back.
    d.build_dir("duct-dive", 6, 0, Dir::E);
    d.run(1);
    assert_eq!((whole(&d, 0, 0), whole(&d, 6, 0), whole(&d, 10, 0)), (200, 200, 100));
    let mid = d.at(6, 0);
    d.act(ActionKind::Mine { entity: mid });
    d.run(1);
    assert_eq!((whole(&d, 0, 0), whole(&d, 10, 0)), (200, 200));
}

#[test]
fn buried_pipes_pair_up_whatever_the_order() {
    // Two tunnels in one line: 0 to 2 and 3 to 5.
    let ends = [(0, Dir::W), (2, Dir::E), (3, Dir::W), (5, Dir::E)];
    let orders = [[0, 1, 2, 3], [3, 2, 0, 1], [3, 0, 2, 1], [1, 2, 3, 0], [0, 3, 1, 2], [2, 3, 0, 1]];
    for order in orders {
        let mut d = Driver::powered(protos());
        order.iter().for_each(|&k: &usize| d.build_dir("duct-dive", ends[k].0, 0, ends[k].1));
        d.run(1);
        let joined = |x: i32| {
            let e = d.at(x, 0);
            d.world.fluid_view(e, 0).unwrap().total_capacity / FLUID_ONE
        };
        // The inner two stand back to back, so the tunnels meet above ground.
        assert_eq!([0, 2, 3, 5].map(joined), [400; 4], "{order:?}");
        let mid = d.at(3, 0);
        d.act(ActionKind::Mine { entity: mid });
        d.run(1);
        let left = [0, 2, 5].map(|x| d.world.fluid_view(d.at(x, 0), 0).unwrap().total_capacity / FLUID_ONE);
        assert_eq!(left, [200, 200, 100], "{order:?}");
    }
}

/// Short of two fluids, a machine fills up with the one there is meanwhile, and
/// does not stand in line for the first before it asks for the second.
#[test]
fn a_machine_fills_with_all_its_fluids_at_once() {
    use tp_sim::proto::{EntityProto, FluidBox, PipePort, RecipeProto, Table};
    use tp_sim::testing_fluids::pour;
    let mut p = protos();
    let opening = |x: i32| FluidBox {
        volume: 1000 * FLUID_ONE,
        role: 1,
        filter: FluidId::NONE,
        through: false,
        ports: vec![PipePort { pos: Pos::new(x * FX, -FX), dir: Dir::N, underground: 0 }],
    };
    let wet = p.entities[p.entity("bench-wet").unwrap().idx()].clone();
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    rows.push(("bench-wide".into(), EntityProto { fluid_boxes: vec![opening(-1), opening(1)], ..wet }));
    p.entities = Table::new(rows).unwrap();
    let mut recipes: Vec<_> = p.recipes.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    let (parch, back) = (p.recipe("x-parch").unwrap(), p.recipe("u-return").unwrap());
    let fluids_in = [parch, back].map(|r| p.recipes[r.idx()].fluids_in[0].clone()).to_vec();
    recipes.push(("y-blend".into(), RecipeProto { fluids_in, ..p.recipes[parch.idx()].clone() }));
    p.recipes = Table::new(recipes).unwrap();
    p.plumbing.heat.clear();
    p.index();

    let mut d = Driver::new(p);
    d.build("bench-wide", 0, 1);
    ducts(&mut d, (0, -3), (0, 0));
    ducts(&mut d, (2, -3), (2, 0));
    d.run(1);
    let (bench, first, second) = (d.at(1, 2), d.at(0, 0), d.at(2, 0));
    d.recipe(bench, "y-blend");
    d.run(5);
    let held = |d: &Driver, e: EntityId| d.world.fluid_view(e, 0).unwrap().total / FLUID_ONE;
    pour(&mut d.world, second, 0, ICHOR, 100 * FLUID_ONE);
    d.run(120);
    // It has taken what one craft needs, though it cannot start.
    assert!(held(&d, second) <= 90, "{}", held(&d, second));
    assert_eq!(made(&d, "ash"), 0);
    pour(&mut d.world, first, 0, GRUEL, 200 * FLUID_ONE);
    d.run(400);
    assert_eq!(made(&d, "ash"), 1);
}

/// The fluid bench with two openings on either side; `through` says whether
/// fluid passes from one to the next.
fn wide(through: bool) -> Prototypes {
    use tp_sim::proto::{EntityProto, FluidBox, PipePort, Table};
    let mut p = protos();
    let wet = p.entities[p.entity("bench-wet").unwrap().idx()].clone();
    let opening = |role: u8, x: i32, dir: Dir| {
        let y = if role == 1 { -FX } else { FX };
        FluidBox { volume: 1000 * FLUID_ONE, role, filter: FluidId::NONE, through, ports: vec![PipePort { pos: Pos::new(x * FX, y), dir, underground: 0 }] }
    };
    let fluid_boxes = vec![opening(1, -1, Dir::N), opening(1, 1, Dir::N), opening(2, -1, Dir::S), opening(2, 1, Dir::S)];
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    rows.push(("bench-wide".into(), EntityProto { fluid_boxes, group: 0, ..wet }));
    p.entities = Table::new(rows).unwrap();
    // Ids moved with the new row, and only heat goes by entity id.
    p.plumbing.heat.clear();
    p.index();
    p
}

/// A single fluid on one side of a recipe goes through every opening there.
#[test]
fn a_lone_fluid_uses_all_openings() {
    let mut d = Driver::new(wide(false));
    lake(&mut d);
    // Water comes in at the second opening, and what it makes leaves there too.
    d.build("dredge", 2, 0);
    d.build("bench-wide", 0, 1);
    d.build("duct", 2, 4);
    d.run(1);
    let (bench, out) = (d.at(1, 2), d.at(2, 4));
    d.recipe(bench, "t-stew");
    d.run(400);
    assert_eq!(rejected(&mut d), []);
    assert!(d.world.fluid_view(out, 0).unwrap().amount > 0);
}

/// Recorded: from a full pipe on one side of a chemical plant to a dry one on the
/// other nothing flows, though both lead to the same box, and it draws from
/// either. Through an electromagnetic plant it does flow, and the plant's boxes
/// are a piece of that pipe.
#[test]
fn fluid_passes_only_through_openings_made_for_it() {
    use tp_sim::testing_fluids::pour;
    for through in [false, true] {
        let mut d = Driver::new(wide(through));
        d.build("bench-wide", 0, 1);
        ducts(&mut d, (0, -3), (0, 0));
        ducts(&mut d, (2, -3), (2, 0));
        d.build("duct", 0, 4);
        d.build("duct", 2, 4);
        d.run(1);
        let (bench, first, second) = (d.at(1, 2), d.at(0, 0), d.at(2, 0));
        d.recipe(bench, "t-stew");
        d.run(1);
        pour(&mut d.world, first, 0, GRUEL, 300 * FLUID_ONE);
        assert_eq!(total(&d, second, 0), if through { 300 * FLUID_ONE } else { 0 });
        let size = d.world.fluid_view(first, 0).unwrap().total_capacity / FLUID_ONE;
        assert_eq!(size, if through { 2 * 400 + 2 * 1000 } else { 400 });
        d.run(300);
        let used = d.world.stats().fluid_used(GRUEL);
        assert!(used > 0);
        // It empties through both openings, too.
        assert!(total(&d, d.at(0, 4), 0) > 0 && total(&d, d.at(2, 4), 0) > 0);
        if !through {
            // Fed from the other side it goes on, and nothing comes across.
            d.run(3000);
            let left = total(&d, first, 0);
            assert!(left < FLUID_ONE, "{left}");
            pour(&mut d.world, second, 0, GRUEL, 200 * FLUID_ONE);
            d.run(600);
            assert!(d.world.stats().fluid_used(GRUEL) > used);
            assert_eq!(total(&d, first, 0), left);
        }
        assert_eq!(rejected(&mut d), []);
        let mut again = World::load(&d.world.save()).unwrap();
        for _ in 0..200 {
            d.run(1);
            again.tick();
            assert_eq!(d.world.checksum(), again.checksum());
        }
    }
}

/// Whatever a machine is waiting for when a player empties one of its openings, nothing
/// is taken from a stock that is gone, and afterwards it works as before.
#[test]
fn an_emptied_opening_leaves_no_debts() {
    use tp_sim::action::ANY_BOX;
    use tp_sim::testing_fluids::pour;
    // What is there, had it neither been used nor made.
    let books = |d: &Driver| [GRUEL, ICHOR].map(|f| {
        let s = d.world.stats();
        d.world.fluid_totals()[f.idx()] as i128 + s.fluid_used(f) as i128 - s.fluid_made(f) as i128
    });
    for (through, slot, all, ticks) in [false, true].into_iter().flat_map(|t| {
        [0, 1, 2, 3, ANY_BOX].into_iter().flat_map(move |s| [false, true].into_iter().flat_map(move |a| [3, 37, 900, 4000].map(|n| (t, s, a, n))))
    }) {
        let mut d = Driver::new(wide(through));
        d.build("bench-wide", 0, 1);
        ducts(&mut d, (0, -3), (0, 0));
        ducts(&mut d, (2, -3), (2, 0));
        d.build("duct", 0, 4);
        d.build("duct", 2, 4);
        d.run(1);
        let (bench, ways) = (d.at(1, 2), [d.at(0, 0), d.at(2, 0)]);
        d.recipe(bench, "t-stew");
        d.run(1);
        let feed = |d: &mut Driver| for w in ways {
            pour(&mut d.world, w, 0, GRUEL, 300 * FLUID_ONE);
        };
        feed(&mut d);
        d.run(ticks);
        let before = books(&d);
        d.act(ActionKind::Flush { entity: bench, slot, all });
        d.run(1);
        let after = books(&d);
        let case = (through, slot, all, ticks);
        assert!(after[0] <= before[0] && after[1] <= before[1], "{case:?}: {before:?} became {after:?}");
        if (slot, all) == (ANY_BOX, true) {
            assert_eq!(d.world.fluid_totals()[GRUEL.idx()], 0, "{case:?}");
        }
        for _ in 0..60 {
            d.run(10);
            assert_eq!(books(&d), after, "{case:?}");
        }
        d.act(ActionKind::Flush { entity: bench, slot: ANY_BOX, all: true });
        d.run(1);
        feed(&mut d);
        let made = d.world.stats().fluid_made(ICHOR);
        d.run(600);
        assert!(d.world.stats().fluid_made(ICHOR) > made, "{case:?}: it goes on");
        assert_eq!(rejected(&mut d), []);
    }
}

/// A box that is a piece of the pipe keeps nothing apart. As in the game: what lies
/// anywhere in the pipe is enough to start, and a craft ends only when the pipe has
/// room for all of it.
#[test]
fn a_box_that_is_pipe_works_from_the_pipe() {
    use tp_sim::testing_fluids::{drain, pour};
    let mut d = Driver::new(wide(true));
    d.build("bench-wide", 0, 1);
    ducts(&mut d, (0, -3), (0, 0));
    ducts(&mut d, (0, 4), (0, 6));
    d.run(1);
    let (bench, first, last) = (d.at(1, 2), d.at(0, -3), d.at(0, 6));
    d.recipe(bench, "t-stew");
    d.run(1);
    let did = |d: &Driver| (d.world.stats().fluid_used(GRUEL) / FLUID_ONE, d.world.stats().fluid_made(ICHOR) / FLUID_ONE);
    let apart = |d: &Driver| d.world.fluid_amounts(d.at(1, 2)).unwrap().iter().sum::<u64>();

    // One craft takes 20: a hair less is not enough, and is left where it is.
    pour(&mut d.world, first, 0, GRUEL, 20 * FLUID_ONE - 1);
    d.run(300);
    assert_eq!((did(&d), apart(&d), total(&d, first, 0)), ((0, 0), 0, 20 * FLUID_ONE - 1));
    pour(&mut d.world, first, 0, GRUEL, 1);
    d.run(300);
    assert_eq!((did(&d), apart(&d), total(&d, first, 0)), ((20, 10), 0, 0));
    // It takes nothing ahead.
    pour(&mut d.world, first, 0, GRUEL, 45 * FLUID_ONE);
    d.run(2);
    assert_eq!((did(&d), total(&d, first, 0)), ((40, 10), 25 * FLUID_ONE));
    d.run(600);
    assert_eq!((did(&d), apart(&d), total(&d, first, 0)), ((60, 30), 0, 5 * FLUID_ONE));

    // One craft makes 10: with a hair less room it stays in the machine.
    let v = d.world.fluid_view(last, 0).unwrap();
    pour(&mut d.world, last, 0, ICHOR, v.total_capacity - v.total - 10 * FLUID_ONE + 1);
    pour(&mut d.world, first, 0, GRUEL, 15 * FLUID_ONE);
    d.run(600);
    assert_eq!((did(&d), apart(&d), total(&d, last, 0)), ((80, 30), 0, v.total_capacity - 10 * FLUID_ONE + 1));
    let mut again = World::load(&d.world.save()).unwrap();
    for w in [&mut d.world, &mut again] {
        drain(w, last, 0, 1);
    }
    for _ in 0..300 {
        d.run(1);
        again.tick();
        assert_eq!(d.world.checksum(), again.checksum());
    }
    assert_eq!((did(&d), apart(&d), total(&d, last, 0)), ((80, 40), 0, v.total_capacity));
    assert_eq!(rejected(&mut d), []);
}

/// A world from before boxes were pieces of their pipe: when it is opened all fluid is
/// still there, to the last bit, in pipes that are full, nearly dry or in between and
/// in machines in the middle of a craft, and all of them go on.
#[test]
fn no_fluid_is_lost_when_an_older_world_is_opened() {
    use tp_sim::testing_fluids::{all_fluid, join_anew, pour};
    for (gruel, ichor, ticks) in [(300, 0, 40), (2_400, 0, 1), (2_400, 2_900, 333), (90_000, 90_000, 2_000), (7, 3, 90), (0, 0, 5)] {
        let mut d = Driver::new(wide(false));
        for x in [0, 4, 8] {
            d.build("bench-wide", x, 1);
            ducts(&mut d, (x, -3), (x, 0));
            ducts(&mut d, (x + 2, -3), (x + 2, 0));
            ducts(&mut d, (x, 4), (x, 6));
            d.build("duct", x + 2, 4);
        }
        // The middle one has its neighbours on the same pipe.
        ducts(&mut d, (0, -4), (10, -4));
        d.run(1);
        for x in [0, 4, 8] {
            let bench = d.at(x + 1, 2);
            d.recipe(bench, "t-stew");
        }
        d.run(1);
        let one = FLUID_ONE / 3;
        let first = d.at(0, 0);
        pour(&mut d.world, first, 0, GRUEL, gruel * one);
        for x in [0, 4, 8] {
            let below = d.at(x, 5);
            pour(&mut d.world, below, 0, ICHOR, ichor * one);
        }
        d.run(ticks);
        let before = all_fluid(&d.world);
        join_anew(&mut d.world, wide(true));
        assert_eq!(all_fluid(&d.world), before, "{gruel} {ichor} {ticks}");

        // Through the machines the pipes are one now, and what was made and used adds up.
        let v = |d: &Driver, x, y| d.world.fluid_view(d.at(x, y), 0).unwrap();
        assert_eq!(v(&d, 0, 5).total, v(&d, 2, 4).total);
        assert_eq!(v(&d, 0, 0).total_capacity, v(&d, 10, 0).total_capacity);
        let counts = |d: &Driver| [GRUEL, ICHOR].map(|f| (d.world.stats().fluid_used(f), d.world.stats().fluid_made(f)));
        let (then, mut again) = (counts(&d), World::load(&d.world.save()).unwrap());
        for _ in 0..600 {
            d.run(1);
            again.tick();
            assert_eq!(d.world.checksum(), again.checksum());
        }
        let (now, after) = (counts(&d), all_fluid(&d.world));
        for (k, f) in [GRUEL, ICHOR].into_iter().enumerate() {
            assert_eq!(before[f.idx()] + now[k].1 - then[k].1, after[f.idx()] + now[k].0 - then[k].0, "{gruel} {ichor} {ticks}");
        }
        if gruel == 90_000 && ichor == 0 {
            assert!(now[0].0 > then[0].0);
        }
        assert_eq!(rejected(&mut d), []);
    }
}

/// Openings that are over belong to the first fluid of a side, unless the recipe
/// names the box of each: what the game says for 122 pairs of recipe and machine.
#[test]
fn spare_openings_belong_to_the_first_fluid() {
    let mut p = protos();
    let (one, two) = (p.recipe("t-stew").unwrap(), RecipeId(p.recipes.len() as u16));
    let mut rows: Vec<_> = p.recipes.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    let mut both = p.recipes[one.idx()].clone();
    both.fluids_in.push(FluidIn { fluid: ICHOR, ..both.fluids_in[0] });
    rows.push(("z-both".into(), both));
    p.recipes = tp_sim::proto::Table::new(rows).unwrap();
    assert_eq!(p.recipe("z-both").unwrap(), two);
    assert_eq!(p.openings_of(one, false, 0, 3), 0..3);
    assert_eq!([0, 1].map(|k| p.openings_of(two, false, k, 3)), [0..2, 2..3]);
    assert_eq!([0, 1].map(|k| p.openings_of(two, false, k, 2)), [0..1, 1..2]);
    p.plumbing.recipe_boxes.insert(two, (vec![2, 0], vec![]));
    assert_eq!([0, 1].map(|k| p.openings_of(two, false, k, 3)), [2..3, 0..1]);
}

#[test]
fn a_tank_farm_fills_blocks_and_falls_silent() {
    let mut d = yard();
    d.build("dredge", 0, 0);
    ducts(&mut d, (0, 1), (0, 4));
    // Tanks corner to corner: each opens at two of them.
    for k in 0..3 {
        d.build("vat", k * 3, 5 + k * 3 - k);
    }
    d.run(1);
    let first = d.at(1, 6);
    let cap = d.world.fluid_view(first, 0).unwrap().total_capacity;
    assert!(cap >= 25_400 * FLUID_ONE);
    d.run(100);
    assert!(d.world.fluid_active() > 0);
    let v = d.world.fluid_view(first, 0).unwrap();
    assert!(v.fill > 0 && v.fill < 65536);
    d.run(cap / (20 * FLUID_ONE));
    assert_eq!(total(&d, first, 0), cap);
    assert!(silent(&mut d));
    // Room makes it run again.
    d.build("duct", 1, 4);
    d.run(1);
    assert!(d.world.fluid_active() > 0);
    d.run(20);
    assert_eq!(total(&d, first, 0), cap + 100 * FLUID_ONE);
    assert!(silent(&mut d));
}

/// A tank reports its level on a wire and shuts the shunt that fills it.
#[test]
fn a_wired_tank_stops_its_pump() {
    use tp_circuit::{Cmp, Condition, Operand, Sel, SignalId};
    use tp_sim::control::{read, Control};
    let mut d = yard();
    d.build("dredge", 0, 0);
    ducts(&mut d, (0, 1), (0, 1));
    d.build_dir("shunt", 0, 2, Dir::S);
    d.build("vat", 0, 4);
    d.build("mast", 3, 3);
    d.build("dynamo", 5, 2);
    d.run(1);
    let (shunt, vat, mast) = (d.at(0, 2), d.at(1, 5), d.at(3, 3));
    let gruel = d.world.protos().signals.fluid(GRUEL);
    let none = SignalId::NONE;
    d.act(ActionKind::WireSignal { a: (shunt, 0), b: (vat, 0), green: false, on: true });
    let mut control = Control { reads: read::CONTENTS, signals: [none; 4], ..Default::default() };
    d.act(ActionKind::SetControl { entity: vat, control: control.clone() });
    (control.reads, control.gated) = (0, true);
    control.when = Condition::new(gruel, Cmp::Lt, Operand::constant(1000));
    d.act(ActionKind::SetControl { entity: shunt, control });
    d.run(40);
    assert_eq!(rejected(&mut d), []);
    let level = |d: &Driver| (d.world.fluid_view(vat, 0).unwrap().amount / FLUID_ONE) as i32;
    let sign = |d: &Driver| d.world.signal_at((vat, 0), Sel::RED, gruel);
    assert!(level(&d) > 100 && (level(&d) - sign(&d)).abs() <= 20, "{} {}", level(&d), sign(&d));
    assert!(demand(&d.world, mast) > 1000);
    d.run(400);
    assert!(!d.world.circuit_enabled(shunt));
    let n = level(&d);
    assert!((980..1080).contains(&n), "{n}");
    assert_eq!((sign(&d), demand(&d.world, mast)), (n, 1000));
    assert!(silent(&mut d));
    // Turned while stopped, it stays stopped; saved, it goes on the same.
    d.act(ActionKind::Rotate { entity: shunt, dir: Dir::N });
    d.act(ActionKind::Rotate { entity: shunt, dir: Dir::S });
    d.run(1);
    // For a moment its full half was joined to the tank.
    let n = level(&d);
    assert!((1010..1450).contains(&n), "{n}");
    d.run(50);
    assert_eq!((level(&d), sign(&d)), (n, n));
    let mut c = World::load(&d.world.save()).unwrap();
    assert_eq!(sums(&mut c, 50), sums(&mut d.world, 50));
    // A second tank takes half: the level falls and the shunt runs again.
    d.build("vat", 3, 6);
    d.run(5);
    assert_eq!(rejected(&mut d), []);
    assert!(d.world.circuit_enabled(shunt));
    d.run(400);
    assert!((980..1080).contains(&level(&d)));
    assert!(silent(&mut d));
    // Without the wire nothing holds it.
    d.act(ActionKind::WireSignal { a: (shunt, 0), b: (vat, 0), green: false, on: false });
    d.run(200);
    assert!(level(&d) > 1500);
}

#[test]
fn a_segment_that_is_too_long_stops() {
    let mut p = protos();
    p.plumbing.max_extent = 10;
    let mut d = Driver::powered(p);
    lake(&mut d);
    d.build("dredge", 0, 0);
    ducts(&mut d, (0, 1), (0, 9));
    d.run(100);
    let e = d.at(0, 1);
    assert_eq!(d.world.fluid_view(e, 0).unwrap().fill, 65536);
    d.build("duct", 0, 10);
    d.run(50);
    let v = d.world.fluid_view(e, 0).unwrap();
    assert!(v.over_extent && v.fill < 65536);
}

#[test]
fn drills_use_and_extract_fluid() {
    let mut d = Driver::new(protos());
    let ore = |d: &Driver, n: &str| d.world.protos().resource(n).unwrap();
    let (well, sour) = (ore(&d, "ooze-well"), ore(&d, "sour-seam"));
    // The well is at half its normal yield.
    d.act(ActionKind::SetOre { surface: S, tiles: vec![(Pos::new(1, 11), (well, 5000))] });
    let seam = (0..9).map(|i| (Pos::new(4 + i % 3, 7 + i / 3), (sour, 1000))).collect();
    d.act(ActionKind::SetOre { surface: S, tiles: seam });
    d.build("gusher", 0, 10); // opens at (2, 9)
    d.build("auger-wet", 4, 7);
    d.build("bin", 5, 6);
    d.run(1);
    let (gusher, auger, bin) = (d.at(1, 11), d.at(5, 8), d.at(5, 6));
    d.run(300);
    assert_eq!(d.world.drill_view(auger).unwrap().state, DrillState::NoFluid);
    let v = d.world.fluid_amounts(gusher).unwrap()[1];
    assert!(v > 0);
    ducts(&mut d, (2, 9), (3, 9));
    d.build("duct", 3, 8);
    let drawn = accounted(&mut d, 3000);
    assert!(drawn.iter().filter(|f| f.1 > 0).count() == 1, "only the auger uses any: {drawn:?}");
    assert_eq!(rejected(&mut d), []);
    let n = d.count(bin, role::MAIN, "ash");
    assert!((45..=50).contains(&n), "{n}");
    // Five units a second shrinking slowly, less one for each ore.
    let made = d.world.stats().fluid_made(ICHOR);
    assert!(made < 55 * 5 * FLUID_ONE && made > 53 * 47 * FLUID_ONE / 10, "{made}");
    let pipes = d.world.fluid_view(auger, 0).unwrap();
    assert_eq!(pipes.total_capacity, (300 + 200) * FLUID_ONE + 1, "an opening adds nothing to speak of");
}

/// A well has its part in the rounds of a full pipe from its first ore on, though
/// that needs no fluid itself, and not only once the world was loaded.
#[test]
fn a_well_tells_its_pipe_of_its_box() {
    let mut d = Driver::new(protos());
    let ore = |n: &str| protos().resource(n).unwrap();
    let (well, sour) = (ore("ooze-well"), ore("sour-seam"));
    d.act(ActionKind::SetOre { surface: S, tiles: vec![(Pos::new(1, 11), (well, 90_000))] });
    d.act(ActionKind::SetOre { surface: S, tiles: (0..9).map(|i| (Pos::new(4 + i % 3, 7 + i / 3), (sour, 1000))).collect() });
    d.build("gusher", 0, 10);
    d.build("auger-wet", 4, 7);
    d.build("bin", 5, 6);
    ducts(&mut d, (2, 9), (3, 9));
    d.build("duct", 3, 8);
    d.run(1);
    assert_eq!(rejected(&mut d), []);
    let mut shared = 0;
    for k in 0..60 {
        let mut again = World::load(&d.world.save()).unwrap();
        for _ in 0..37 {
            d.run(1);
            again.tick();
            assert_eq!(d.world.checksum(), again.checksum(), "loaded at {k}");
            shared += d.world.fluid_net().work().shared;
        }
    }
    assert!(shared > 0, "a full pipe, and its well in the rounds");
}

#[test]
fn a_recipe_can_insist_on_a_temperature() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 1);
    let s = b.surface("lab", Pos::new(0, 0), Day::default());
    b.free_power(s);
    let duct = put(&mut b, "duct", 0, 0, Dir::N);
    let bench = put(&mut b, "bench-wet", 0, 1, Dir::N);
    let r = b.protos().recipe("w-press").unwrap();
    b.recipe(bench, r, PLAIN);
    b.segment(duct, 0, VAPOUR, 50 * FLUID_ONE, 5000);
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    (0..200).for_each(|_| w.tick());
    assert_eq!(w.crafter_view(bench).unwrap().cycles, 0);
    assert_eq!(w.fluid_view(duct, 0).unwrap().total, 50 * FLUID_ONE);
}

#[test]
fn an_imported_plant_gives_power_from_the_first_tick() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 1);
    b.surface("yard", Pos::new(0, 0), Day::default());
    let plant = put(&mut b, "whirler", 0, 0, Dir::N);
    b.segment(plant, 0, VAPOUR, 150 * FLUID_ONE, 16_500);
    put(&mut b, "bench-mid", 3, 0, Dir::N);
    put(&mut b, "mast", 3, 3, Dir::N);
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    // Nothing is used before there is a tick to use it in.
    assert_eq!(w.fluid_view(plant, 0).unwrap().total, 150 * FLUID_ONE);
    let g = w.generator_view(plant).unwrap();
    assert!(g.offered > 0 && g.given == 0, "{g:?}");
    w.tick();
    let g = w.generator_view(plant).unwrap();
    assert!(g.given > 0, "{g:?}");
    let mut again = World::load(&w.save()).unwrap();
    (0..50).for_each(|_| (w.tick(), again.tick()).0);
    assert_eq!(w.checksum(), again.checksum());
}

fn put(b: &mut WorldBuilder, name: &str, x: i32, y: i32, dir: Dir) -> EntityId {
    let proto = b.protos().entity(name).unwrap();
    let (w, h) = b.protos().entities[proto.idx()].size(dir);
    let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
    b.entity(EntityInfo { pos, proto, surface: S, dir, quality: PLAIN, force: tp_sim::testing::PLAYER }).unwrap()
}

/// Two piles side by side, a rod, a quencher and two hot whirlers.
#[test]
fn a_reactor_makes_vapour_through_a_quencher() {
    let mut d = yard();
    d.build("dredge", 9, 0);
    ducts(&mut d, (9, 1), (9, 7));
    d.build("quencher", 6, 6); // water in the lower row, heat from below
    ducts(&mut d, (7, 5), (7, 5));
    d.build("whirler-hot", 6, 0);
    d.build("mast", 5, 5);
    d.build("rod", 7, 8);
    d.build("pile", 6, 9);
    d.build("pile", 9, 9);
    d.run(1);
    let bad = rejected(&mut d);
    assert_eq!(bad, []);
    let (a, b, q) = (d.at(7, 10), d.at(10, 10), d.at(6, 6));
    d.put(a, role::FUEL, "glow-bead", 1);
    d.run(2);
    let v = d.world.reactor_view(a).unwrap();
    assert_eq!((v.neighbours, v.output), (0, parse("40MW")));
    d.put(b, role::FUEL, "glow-bead", 1);
    d.run(2);
    // Each now counts the other.
    assert_eq!(d.world.reactor_view(a).unwrap().output, 2 * parse("40MW"));
    assert_eq!(d.world.boiler_view(q).unwrap().state, BoilerState::NoHeat);
    // 800 MJ last 20 seconds; the second bead burns two ticks longer.
    d.run(1196);
    assert!(d.world.reactor_view(a).unwrap().burning.is_some());
    d.run(2);
    assert_eq!(d.world.reactor_view(a).unwrap().burning, ItemId::NONE);
    assert_eq!(d.world.reactor_view(b).unwrap().output, parse("40MW"));
    d.run(5);
    assert_eq!(d.count(a, role::BURNT, "ash"), 1);
    // Ten more each bring it to the boil, with the vapour at its target.
    d.put(a, role::FUEL, "glow-bead", 10);
    d.put(b, role::FUEL, "glow-bead", 10);
    d.run(12_010);
    assert_eq!(d.world.reactor_view(b).unwrap().burning, ItemId::NONE);
    let v = d.world.fluid_view(q, 1).unwrap();
    assert_eq!((v.fluid, v.temp), (VAPOUR, 50_000));
    assert!(d.world.heat_temp(a).unwrap() > 50_000);
    // The only load is a bench; the plant settles once the vapour is full.
    d.run(4000);
    let warm = d.world.heat_temp(a).unwrap();
    assert!(silent(&mut d), "{} active", d.world.fluid_active());
    assert_eq!(d.world.heat_temp(a).unwrap(), warm);
    let g = d.world.generator_view(d.at(7, 2)).unwrap();
    assert_eq!((g.offered, g.given), (parse("5820kW"), 0));
}

#[test]
fn a_quencher_stops_at_its_working_temperature_and_waits() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 1);
    b.surface("yard", Pos::new(0, 0), Day::default());
    let q = put(&mut b, "quencher", 0, 3, Dir::N);
    let rod = put(&mut b, "rod", 1, 5, Dir::N);
    let vat = put(&mut b, "vat", -1, 0, Dir::N); // opens above the outlet
    let water = put(&mut b, "duct", -1, 4, Dir::N);
    b.segment(water, 0, GRUEL, 90 * FLUID_ONE, 1500);
    b.heat(q, 52_000);
    b.heat(rod, 52_000);
    assert_eq!(b.ignored, 0);
    let mut d = Driver::powered(protos()).resume(b.finish());
    d.run(2000);
    let v = d.world.fluid_view(vat, 0).unwrap();
    // 2 MJ a degree over 20 degrees, at 97 kJ a unit.
    let units = v.total / FLUID_ONE;
    assert_eq!((v.fluid, v.temp), (VAPOUR, 50_000));
    assert!((405..=413).contains(&units), "{units}");
    let t = d.world.heat_temp(q).unwrap();
    assert!((50_000..50_010).contains(&t), "{t}");
    assert_eq!(d.world.boiler_view(q).unwrap().state, BoilerState::NoHeat);
    // A tenth as much gruel as vapour is gone.
    let gone = 90 * FLUID_ONE - d.world.fluid_view(water, 0).unwrap().total;
    assert_eq!(gone, v.total / 10);
    assert!(silent(&mut d));
}
fn parse(s: &str) -> u64 {
    tp_sim::proto::parse_energy(s).unwrap()
}

// --- determinism -----------------------------------------------------------------

type Parts = Vec<(&'static str, i32, i32, Dir)>;

/// Belts, arms, wells, a chain of fluid recipes, a steam plant and a pile.
fn mixed() -> (Parts, Vec<(i32, i32, &'static str)>) {
    let mut p: Parts = vec![("dredge", 0, 0, Dir::N)];
    (1..12).for_each(|y| p.push(("duct", 0, y, Dir::N)));
    p.push(("scalder", 1, 11, Dir::S));
    (2..7).for_each(|x| p.push(("duct", x, 13, Dir::N)));
    p.extend([("whirler", 1, 14, Dir::N), ("whirler", 5, 14, Dir::N), ("mast", 4, 14, Dir::N)]);
    p.push(("sunplate", 4, 4, Dir::N)); // enough to start the arms
    p.extend([("mast", 4, 8, Dir::N), ("mast", 9, 4, Dir::N), ("mast", 10, 8, Dir::N), ("mast", 10, 14, Dir::N), ("mast", 16, 8, Dir::N)]);
    // Fuel by belt and arm.
    (3..9).for_each(|x| p.push(("slatway", x, 9, Dir::W)));
    p.extend([("bin", 10, 9, Dir::N), ("claw", 9, 9, Dir::E), ("claw", 3, 10, Dir::N)]);
    // Recipe chain with a shunt.
    (1..12).for_each(|x| p.push(("duct", x, 1, Dir::N)));
    p.push(("bench-wet", 11, 2, Dir::N));
    p.extend([("duct", 11, 5, Dir::N), ("shunt", 12, 5, Dir::E), ("duct", 14, 5, Dir::N), ("vat", 15, 5, Dir::N)]);
    p.extend([("bench-wet", 14, 9, Dir::N), ("duct", 14, 6, Dir::N), ("duct", 14, 7, Dir::N), ("duct", 14, 8, Dir::N)]);
    p.extend([("claw", 13, 10, Dir::W), ("bin", 12, 10, Dir::N), ("claw", 17, 10, Dir::W), ("bin", 18, 10, Dir::N)]);
    p.extend([("pile", 30, 11, Dir::N), ("pile", 33, 11, Dir::N), ("rod", 31, 10, Dir::N), ("quencher", 30, 8, Dir::N)]);
    (12..34).for_each(|x| p.push(("duct", x, 1, Dir::N)));
    (2..10).for_each(|y| p.push(("duct", 33, y, Dir::N)));
    p.push(("whirler-hot", 30, 3, Dir::N));
    (p, vec![(12, 3, "t-stew"), (15, 10, "v-set")])
}
const FILLS: [((i32, i32), u8, &str, u32); 4] = [
    ((10, 9), role::MAIN, "peat-brick", 200),
    ((12, 10), role::MAIN, "plate-blank", 900),
    ((31, 12), role::FUEL, "glow-bead", 3),
    ((34, 12), role::FUEL, "glow-bead", 1),
];

fn played() -> Driver {
    let mut d = yard();
    let (parts, recipes) = mixed();
    parts.iter().for_each(|p| d.build_dir(p.0, p.1, p.2, p.3));
    // Everything in the first tick, as the builder has it.
    let all = |d: &Driver, x: i32, y: i32| {
        let find = |p: &&(&str, i32, i32, Dir)| {
            let proto = d.world.protos().entity(p.0).unwrap();
            let (w, h) = d.world.protos().entities[proto.idx()].size(p.3);
            (p.1..p.1 + w).contains(&x) && (p.2..p.2 + h).contains(&y)
        };
        EntityId(parts.iter().position(|p| find(&p)).unwrap() as u32)
    };
    for r in recipes {
        let e = all(&d, r.0, r.1);
        d.recipe(e, r.2);
    }
    for (at, role, item, n) in FILLS {
        let e = all(&d, at.0, at.1);
        let stack = d.world.protos().items[d.world.protos().item(item).unwrap().idx()].stack_size;
        for k in 0..n.div_ceil(stack) {
            d.put(e, role, item, stack.min(n - k * stack));
        }
    }
    d
}
fn imported() -> World {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 77);
    b.surface("", Pos::default(), Day::default());
    let bog = b.protos().tile("bog").unwrap();
    (-2..4).for_each(|cx| b.tiles(S, cx, -1, &[bog; 1024]));
    b.auto_wires(true);
    let (parts, recipes) = mixed();
    let ids: Vec<_> = parts.iter().map(|p| put(&mut b, p.0, p.1, p.2, p.3)).collect();
    let at = |b: &WorldBuilder, x: i32, y: i32| {
        ids[parts.iter().position(|p| {
            let (w, h) = b.protos().entities[b.protos().entity(p.0).unwrap().idx()].size(p.3);
            (p.1..p.1 + w).contains(&x) && (p.2..p.2 + h).contains(&y)
        }).unwrap()]
    };
    for r in recipes {
        let recipe = b.protos().recipe(r.2).unwrap();
        let e = at(&b, r.0, r.1);
        assert!(b.recipe(e, recipe, PLAIN));
    }
    for (p, role, item, n) in FILLS {
        let e = at(&b, p.0, p.1);
        let item = b.protos().item(item).unwrap();
        let stack = b.protos().items[item.idx()].stack_size;
        for k in 0..n.div_ceil(stack) {
            b.slot(e, role, k as u16, ItemStack { item, quality: PLAIN, count: stack.min(n - k * stack) });
        }
    }
    assert_eq!(b.ignored, 0);
    b.finish()
}

/// A pipe that is short of fluid divides it in rounds, every eighth tick. What
/// belongs to them is not saved, so a world loaded in the middle of a round has to
/// go on as the one that was never put away.
#[test]
fn a_shared_pipe_reloads_in_the_middle_of_a_round() {
    // One lake pump, and machines that could use up several times as much.
    let make = || {
        let mut d = yard();
        d.build("dredge", 0, 0);
        ducts(&mut d, (0, 1), (79, 1));
        for i in 0..20 {
            d.build("bench-wet", i * 4, 2);
            d.build("mast", i * 4 + 3, 3);
            if i % 5 == 0 {
                d.build("dynamo", i * 4, 6);
            }
        }
        d.run(1);
        assert_eq!(rejected(&mut d), []);
        for i in 0..20 {
            let e = d.at(i * 4 + 1, 3);
            d.recipe(e, "x-parch");
        }
        d.run(400);
        d
    };
    let mut d = make();
    let (mut straight, mut shared) = (vec![], 0);
    for _ in 0..100 {
        d.run(1);
        straight.push(d.world.checksum());
        shared += (d.world.fluid_net().work().shared > 1) as u32;
    }
    assert!((5..=13).contains(&shared), "rounds with several in them: {shared}");
    for stop in 0..24 {
        let mut d = make();
        assert_eq!(sums(&mut d.world, stop), straight[..stop as usize]);
        let mut again = World::load(&d.world.save()).unwrap();
        assert_eq!(sums(&mut again, 100 - stop), straight[stop as usize..], "stopped after {stop}");
    }
}

#[test]
fn a_mixed_world_replays_and_reloads() {
    let (mut a, mut b) = (played(), played());
    let first = sums(&mut a.world, 4000);
    assert_eq!(first, sums(&mut b.world, 4000));
    assert_eq!(rejected(&mut a), []);
    assert!(made(&a, "ratchet") > 20, "{}", made(&a, "ratchet"));
    let mut c = World::load(&a.world.save()).unwrap();
    assert_eq!(c.checksum(), a.world.checksum());
    assert_eq!(sums(&mut c, 6000), sums(&mut a.world, 6000));
    assert_eq!(c.save(), a.world.save());
}

#[test]
fn the_builder_and_the_player_make_the_same_plumbing() {
    let (mut a, mut b) = (played(), imported());
    assert_eq!(b.open_joints(), 0);
    // Players' building is counted, an import is not.
    a.run(1);
    b.tick();
    tp_sim::testing::forget_stats(&mut a.world);
    tp_sim::testing::forget_stats(&mut b);
    assert_eq!(sums(&mut a.world, 3000), sums(&mut b, 3000));
}

#[test]
fn vandals_replay_too() {
    let names = ["duct", "duct-dive", "vat", "shunt", "scalder", "whirler", "bench-wet", "rod", "pile", "quencher", "mast", "dredge"];
    let recipes = ["t-stew", "u-return", "v-set", "press-ratchet"];
    let step = |d: &mut Driver, rng: &mut Rng| {
        for _ in 0..4 {
            let e = EntityId(rng.below(d.world.entities().next_id().0));
            let dir = Dir(rng.below(4) as u8 * 4);
            let (x, y) = (rng.below(36) as i32, rng.below(20) as i32);
            match rng.below(12) {
                0..=2 => d.act(ActionKind::Mine { entity: e }),
                3 => d.act(ActionKind::Rotate { entity: e, dir }),
                4 => d.act(ActionKind::Flip { entity: e }),
                5 => d.recipe(e, recipes[rng.below(4) as usize]),
                6 => d.act(ActionKind::SetPumpFilter { entity: e, fluid: FluidId(rng.below(4) as u16) }),
                _ => d.build_dir(names[rng.below(12) as usize], x, y, dir),
            }
        }
        d.run(1);
    };
    let run = |n: u32, d: &mut Driver, rng: &mut Rng| {
        (0..n).map(|_| { step(d, rng); d.world.checksum() }).collect::<Vec<_>>()
    };
    for seed in 0..4 {
        let (mut a, mut b) = (played(), played());
        a.run(1);
        b.run(1);
        let (mut ra, mut rb) = (Rng::new(seed), Rng::new(seed));
        assert_eq!(run(1500, &mut a, &mut ra), run(1500, &mut b, &mut rb));
        let mut c = a.resume(World::load(&a.world.save()).unwrap());
        let mut rc = ra.clone();
        assert_eq!(run(800, &mut a, &mut ra), run(800, &mut c, &mut rc));
    }
}

#[test]
fn saved_state_is_put_back() {
    let mut b = tp_sim::testing::builder(Arc::new(protos()), 1);
    b.surface("yard", Pos::new(0, 0), Day::default());
    let vat = put(&mut b, "vat", 0, 0, Dir::N);
    let duct = put(&mut b, "duct", 3, 2, Dir::N);
    let shunt = put(&mut b, "shunt", 4, 2, Dir::E);
    let bench = put(&mut b, "bench-wet", 10, 0, Dir::N);
    let flipped = put(&mut b, "bench-wet", 14, 0, Dir::N);
    let scalder = put(&mut b, "scalder", 20, 0, Dir::N);
    let dredge = put(&mut b, "dredge", 30, 0, Dir::N);
    let below = put(&mut b, "duct", 30, 1, Dir::N);
    let pile = put(&mut b, "pile", 40, 0, Dir::N);
    let stew = b.protos().recipe("t-stew").unwrap();
    b.mirrored(flipped);
    b.recipe(bench, stew, PLAIN);
    b.recipe(flipped, stew, PLAIN);
    b.segment(duct, 0, ICHOR, 9000 * FLUID_ONE, 2600);
    b.box_contents(shunt, 0, ICHOR, 300 * FLUID_ONE, 2600);
    b.box_contents(bench, 0, GRUEL, 33 * FLUID_ONE, 1500);
    b.box_contents(bench, 1, ICHOR, 7 * FLUID_ONE, 1500);
    b.burner(scalder, 123_456);
    b.pump_source(dredge, GRUEL);
    b.pump_filter(shunt, ICHOR);
    b.heat(pile, 61_234);
    let bead = b.protos().item("glow-bead").unwrap();
    b.reactor_fuel(pile, bead, PLAIN, parse("200MJ"));
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    let v = w.fluid_view(vat, 0).unwrap();
    assert_eq!((v.fluid, v.temp, v.total), (ICHOR, 2600, 9150 * FLUID_ONE));
    assert_eq!(w.fluid_view(shunt, 1).unwrap().total, 150 * FLUID_ONE);
    assert_eq!(w.fluid_amounts(bench).unwrap(), [33 * FLUID_ONE, 7 * FLUID_ONE]);
    assert!(w.is_mirrored(flipped));
    assert_eq!(w.boiler_view(scalder).unwrap().fuel_energy, 123_456);
    assert_eq!(w.heat_temp(pile), Some(61_234));
    let r = w.reactor_view(pile).unwrap();
    assert_eq!((r.burning, r.progress), (bead, 49152));
    (0..299).for_each(|_| w.tick());
    assert!(w.reactor_view(pile).unwrap().burning.is_some());
    (0..2).for_each(|_| w.tick());
    assert!(w.reactor_view(pile).unwrap().burning.is_none());
    assert_eq!(w.fluid_view(below, 0).unwrap().fill, 65536);
}

/// In the host's own world the sim knows no tiles but the one it is told of,
/// which is all a pump needs.
#[test]
fn a_pump_needs_to_know_of_one_tile_of_water() {
    let mut d = Driver::powered(protos());
    d.build("dredge", 5, 5);
    d.run(2);
    assert_eq!(rejected(&mut d).len(), 1, "nothing to draw from");

    let bog = d.world.protos().tile("bog").unwrap();
    let one = |t: TileId| {
        let mut tiles = vec![TileId::NONE; 1024];
        tiles[4 * 32 + 5] = t;
        ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles }
    };
    d.act(one(bog));
    d.build("dredge", 5, 5);
    d.build("duct", 5, 6);
    d.build("vat", 5, 8);
    d.run(120);
    assert!(rejected(&mut d).is_empty());
    let (pump, duct) = (d.at(5, 5), d.at(5, 6));
    assert!(total(&d, duct, 0) > 0);

    // Told that the water is gone, it can no longer be turned to where it was.
    d.act(ActionKind::Rotate { entity: pump, dir: Dir::E });
    d.run(2);
    assert_eq!(rejected(&mut d).len(), 1, "no water to the east");
    d.act(one(TileId::NONE));
    d.act(ActionKind::Rotate { entity: pump, dir: Dir::N });
    d.run(2);
    assert_eq!(rejected(&mut d).len(), 1, "nor to the north any more");
}
