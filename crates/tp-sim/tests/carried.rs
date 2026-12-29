//! What something unbuilt brings along: settings and wires come back with what was destroyed, whoever builds it again and in whatever order.

use tp_base::*;
use tp_sim::carried::Far;
use tp_sim::proto::{ItemProto, Table};
use tp_sim::settings::Setting;
use tp_sim::surface::TileRect;
use tp_sim::testing::{Driver, PLAIN, PLAYER};
use tp_sim::testing_circuits as c;
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const ALL: TileRect = TileRect { x0: -50, y0: -50, w: 100, h: 100 };
/// Name and tile of each: two poles, a lamp, a machine and an arm.
const ROW: [(&str, i32); 5] = [("mast", 0), ("mast", 4), ("glim", 6), ("bench-mid", 8), ("claw", 12)];

fn protos() -> Prototypes {
    let mut p = tp_sim::testing_combat::add(c::protos());
    let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
    for n in ["bench-mid", "claw", "glim", "mast"] {
        items.push((format!("zzzz-{n}"), ItemProto { stack_size: 50, places: p.entity(n).unwrap(), ..Default::default() }));
    }
    p.items = Table::new(items).unwrap();
    p.index();
    p
}
fn build(d: &mut Driver, i: usize) {
    d.build(ROW[i].0, ROW[i].1, 0);
    d.run(1);
}
fn at(d: &Driver, i: usize) -> EntityId {
    d.world.entity_at(S, ROW[i].1, 0).unwrap_or(EntityId::NONE)
}
/// Settings of all, and the wires between them by place.
fn state(d: &Driver) -> (Vec<Vec<Setting>>, Vec<String>) {
    let ids: Vec<_> = (0..ROW.len()).map(|i| at(d, i)).collect();
    let place = |id| ids.iter().position(|x| *x == id);
    let mut wires = vec![];
    for id in ids.iter().filter(|i| i.is_some()) {
        for w in d.world.wire_ends(*id).chain(d.world.copper_ends(*id)) {
            wires.push(format!("{:?} {} - {:?} {} {:?}", place(w.a.0), w.a.1, place(w.b.0), w.b.1, w.colour));
        }
    }
    wires.sort();
    (ids.iter().map(|id| if id.is_some() { d.world.settings(*id) } else { vec![] }).collect(), wires)
}
/// All as it was. When the second pole went, those it was wired to were wired to each other, as in the original, and stay so.
fn same(is: &(Vec<Vec<Setting>>, Vec<String>), was: &(Vec<Vec<Setting>>, Vec<String>), what: &str) {
    let joined = ["Some(0) 0 - Some(2) 0 Some(Green)", "Some(2) 0 - Some(0) 0 Some(Green)"];
    let wires: Vec<_> = is.1.iter().filter(|w| !joined.contains(&w.as_str())).cloned().collect();
    assert_eq!(wires, was.1, "wires, {what}");
    for i in 0..ROW.len() {
        assert_eq!(is.0[i], was.0[i], "{} at {}, {what}", ROW[i].0, ROW[i].1);
    }
}
fn site() -> Driver {
    let mut d = Driver::powered(protos());
    for i in 0..ROW.len() {
        build(&mut d, i);
    }
    let [a, b, lamp, bench, arm] = [0, 1, 2, 3, 4].map(|i| at(&d, i));
    let recipe = d.world.recipe_choices(bench).unwrap().next().unwrap();
    d.act(ActionKind::SetRecipe { entity: bench, recipe, quality: PLAIN });
    d.act(ActionKind::SetInserter { entity: arm, limit: 2, leave_listed: true, lanes: 1 });
    d.act(ActionKind::SetFilter { entity: arm, role: 0, slot: 0, item: ItemId(3) });
    d.act(ActionKind::SetControl { entity: lamp, control: control::Control { gated: true, ..Default::default() } });
    for green in [false, true] {
        d.act(ActionKind::WireSignal { a: (a, 0), b: (b, 0), green, on: true });
    }
    d.act(ActionKind::WireSignal { a: (b, 0), b: (lamp, 0), green: true, on: true });
    d.act(ActionKind::WireSignal { a: (lamp, 0), b: (bench, 0), green: true, on: true });
    d.act(ActionKind::WireCopper { a: (a, 0), b: (b, 0), on: true });
    d.act(ActionKind::SetRebuild { force: PLAYER, on: true });
    d.run(1);
    calm(&mut d);
    d
}
fn calm(d: &mut Driver) {
    let bad: Vec<_> = d.events().into_iter().filter(|e| matches!(e, Event::ActionRejected { .. })).collect();
    assert!(bad.is_empty(), "{bad:?}");
}
fn destroy(d: &mut Driver, i: usize) {
    let entity = at(d, i);
    d.act(ActionKind::DebugDamage { entity, kind: 0, amount: 1_000_000 });
    d.run(1);
    assert_eq!(at(d, i), EntityId::NONE);
}

#[test]
fn what_was_destroyed_comes_back_as_it_was() {
    let orders = [([0, 1, 2, 3, 4], [0, 1, 2, 3, 4]), ([0, 1, 2, 3, 4], [4, 3, 2, 1, 0]), ([3, 1, 4, 0, 2], [2, 0, 3, 1, 4])];
    for (gone, back) in orders {
        let mut d = site();
        let before = state(&d);
        assert_eq!(before.1.len(), 10, "five wires, each seen from both ends");
        for i in gone {
            destroy(&mut d, i);
        }
        assert_eq!(d.world.ghosts_in(S, ALL).len(), 5);
        assert_eq!(state(&d).1, [""; 0]);
        // A world saved in between knows it too.
        d.world = World::load(&d.world.save()).unwrap();
        for i in back {
            build(&mut d, i);
        }
        assert_eq!(d.world.ghosts_in(S, ALL), []);
        same(&state(&d), &before, &format!("{gone:?} {back:?}"));
        calm(&mut d);
    }
}

/// Only one end was lost: the wire goes back to what stood all the while. If that is taken away meanwhile, there is none.
#[test]
fn a_wire_needs_both_its_ends() {
    let mut d = site();
    let before = state(&d);
    destroy(&mut d, 1);
    build(&mut d, 1);
    same(&state(&d), &before, "one end");
    destroy(&mut d, 1);
    d.act(ActionKind::Mine { entity: at(&d, 0) });
    d.run(1);
    build(&mut d, 1);
    build(&mut d, 0);
    let wires = state(&d).1;
    // The poles find each other as new ones do; the first is new, and the second has nothing it had with that.
    let signals: Vec<_> = wires.iter().filter(|w| !w.ends_with("None")).collect();
    assert!(signals.len() == 4 && signals.iter().all(|w| !w.contains("Some(0)")), "{wires:?}");
    calm(&mut d);
}

/// A pole that somebody has cut off stays so.
#[test]
fn a_pole_has_the_wires_it_had_and_no_others() {
    let mut d = site();
    let [a, b] = [0, 1].map(|i| at(&d, i));
    d.act(ActionKind::WireCopper { a: (a, 0), b: (b, 0), on: false });
    d.run(1);
    destroy(&mut d, 0);
    build(&mut d, 0);
    assert_eq!(d.world.copper_ends(at(&d, 0)).count(), 0);
    destroy(&mut d, 0);
    let ghost = d.world.ghosts_in(S, ALL)[0];
    d.act(ActionKind::CancelGhost { ghost });
    build(&mut d, 0);
    assert_eq!(d.world.copper_ends(at(&d, 0)).count(), 1, "a new one finds some");
    calm(&mut d);
}

/// One that is taken back leaves no wire to it with the others, and one that something else is built over goes.
#[test]
fn a_ghost_that_goes_takes_its_wires_along() {
    let mut d = site();
    for i in [0, 1, 2] {
        destroy(&mut d, i);
    }
    let [a, b, lamp] = [0, 1, 2].map(|i| d.world.ghosts_in(S, TileRect { x0: ROW[i].1, y0: 0, w: 1, h: 1 })[0]);
    let to = |d: &Driver, g| d.world.carried(g).unwrap().wires.iter().map(|w| w.to).collect::<Vec<_>>();
    assert_eq!(to(&d, a), [Far::Planned { ghost: b }; 3]);
    d.act(ActionKind::CancelGhost { ghost: a });
    d.run(1);
    assert_eq!(d.world.carried(a), None);
    assert_eq!(to(&d, b), [Far::Planned { ghost: lamp }]);
    d.build("claw", ROW[2].1, 0);
    d.run(1);
    assert_eq!((d.world.ghost(lamp).is_none(), to(&d, b)), (true, vec![]));
    build(&mut d, 1);
    assert_eq!(state(&d).1, [""; 0]);
    calm(&mut d);
}
