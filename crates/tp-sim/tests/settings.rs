//! Settings read off one entity and given to another.

use tp_base::*;
use tp_sim::settings::Setting;
use tp_sim::testing::Driver;
use tp_sim::testing_circuits as c;
use tp_sim::*;

/// What is read off an entity and given to a new one of its kind is read off that one again, and nothing is lost on the way.
#[test]
fn what_is_given_is_what_was_read() {
    let mut d = Driver::powered(c::protos());
    let kinds: Vec<String> = d.world.protos().entities.iter().map(|(n, _)| n.to_string()).collect();
    let mut have = std::collections::HashSet::new();
    for (i, n) in kinds.iter().enumerate() {
        let (x, y) = (i as i32 % 8 * 12, i as i32 / 8 * 12);
        d.build(n, x, y);
        d.build(n, x, y + 400);
        d.run(1);
        let (Some(a), Some(b)) = (d.world.entity_at(SurfaceId(0), x, y), d.world.entity_at(SurfaceId(0), x, y + 400)) else { continue };
        // New ones of a kind are set alike.
        assert_eq!(d.world.settings(a), d.world.settings(b), "{n}");
        for s in d.world.settings(a) {
            have.insert(std::mem::discriminant(&s));
        }
    }
    assert!(have.len() >= 6, "{have:?}");
}

#[test]
fn an_arm_keeps_its_whole_list() {
    let mut d = Driver::powered(c::protos());
    d.build("claw", 0, 0);
    d.run(1);
    let id = d.at(0, 0);
    let [Setting::Arm { limit: 0, leave_listed: false, lanes: 3, filtering: false, .. }, ..] = &d.world.settings(id)[..] else {
        panic!("{:?}", d.world.settings(id))
    };
    d.act(ActionKind::SetInserter { entity: id, limit: 2, leave_listed: true, lanes: 1 });
    d.act(ActionKind::SetFilter { entity: id, role: 0, slot: 0, item: ItemId(3) });
    d.run(1);
    let set = d.world.settings(id);
    assert!(matches!(&set[0], Setting::Arm { limit: 2, leave_listed: true, lanes: 1, filters, .. } if filters.first() == Some(&(ItemId(3), QualityId::NONE))), "{set:?}");
}

fn refused(d: &mut Driver) -> Vec<u8> {
    d.events().iter().filter_map(|e| if let Event::ActionRejected { reason, .. } = e { Some(*reason) } else { None }).collect()
}

/// From each kind to its like, and undone again by one that is as new.
#[test]
fn a_like_one_gets_all_of_it() {
    let mut d = Driver::powered(c::protos());
    for (n, x) in [("claw", 0), ("glim", 4), ("bin", 8), ("bench-mid", 12)] {
        for y in [0, 8, 16] {
            d.build(n, x, y);
        }
    }
    d.run(1);
    let [arm, lamp, chest, bench] = [0, 4, 8, 12].map(|x| d.at(x, 0));
    let recipe = d.world.recipe_choices(bench).unwrap().next().unwrap();
    d.act(ActionKind::SetInserter { entity: arm, limit: 3, leave_listed: true, lanes: 2 });
    d.act(ActionKind::SetFilter { entity: arm, role: 0, slot: 1, item: ItemId(2) });
    d.act(ActionKind::SetFiltering { entity: arm, on: true });
    d.act(ActionKind::SetDevice { entity: lamp, settings: control::DeviceSettings::Lamp { always_on: true, coloured: true, mode: 1, colour: 0x123456 } });
    d.act(ActionKind::SetControl { entity: lamp, control: control::Control { gated: true, reads: 1, ..Default::default() } });
    d.act(ActionKind::SetBar { entity: chest, role: 0, bar: 2 });
    d.act(ActionKind::SetFilter { entity: chest, role: 0, slot: 1, item: ItemId(1) });
    d.act(ActionKind::SetRecipe { entity: bench, recipe, quality: tp_sim::testing::PLAIN });
    d.run(1);
    assert_eq!(refused(&mut d), []);
    for x in [0, 4, 8, 12] {
        let (from, to, new) = (d.at(x, 0), d.at(x, 8), d.at(x, 16));
        let bare = d.world.settings(new);
        assert_ne!(d.world.settings(from), bare);
        d.act(ActionKind::CopySettings { from, to });
        d.run(1);
        assert_eq!(d.world.settings(to), d.world.settings(from));
        d.act(ActionKind::CopySettings { from: new, to });
        d.run(1);
        // A chest whose slots were free has no list at all; one that had some has a list of free ones.
        let plain = |v: Vec<Setting>| v.into_iter().map(|s| match s {
            Setting::Slots { role, bar, filters } if filters.iter().all(|f| f.is_none()) => Setting::Slots { role, bar, filters: vec![] },
            s => s,
        }).collect::<Vec<_>>();
        assert_eq!(plain(d.world.settings(to)), plain(bare));
    }
    assert_eq!(refused(&mut d), []);
}

/// Nothing goes from one to itself, to nothing, or to one that has nothing of it; and what is refused changes nothing.
#[test]
fn what_does_not_go_over_is_refused() {
    let mut d = Driver::powered(c::protos());
    for (n, x) in [("claw", 0), ("glim", 4), ("mast", 8)] {
        d.build(n, x, 0);
    }
    d.run(1);
    let (arm, pole) = (d.at(0, 0), d.at(8, 0));
    let before = d.world.settings(pole);
    for (from, to) in [(arm, arm), (arm, EntityId(999)), (EntityId(999), arm)] {
        d.act(ActionKind::CopySettings { from, to });
    }
    d.run(1);
    assert_eq!(refused(&mut d).len(), 3);
    assert_eq!(d.world.settings(pole), before);
}

/// A machine's recipe goes to another that can make it, becomes the list of an arm, and in a chest that robots fill the order for half
/// a minute of its work: no more than the chest holds, and for as long as the recipe says if it says so.
#[test]
fn a_recipe_becomes_a_list_and_an_order() {
    let mut p = c::protos();
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    let bin = rows.iter().find(|r| r.0 == "bin").unwrap().1.clone();
    for (name, slots) in [("wide-asker", 48), ("small-asker", 1)] {
        rows.push((name.to_string(), proto::EntityProto { data: proto::EntityData::Chest { slots, logistic: 5 }, ..bin.clone() }));
    }
    p.entities = proto::Table::new(rows).unwrap();
    let ratchet = p.recipe("press-ratchet").unwrap();
    let blank = p.recipes[ratchet.idx()].ingredients[0].item;
    let mut recipes: Vec<_> = p.recipes.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    for (name, order_seconds) in [("zy-ratchet", 60), ("zz-ratchet", 1)] {
        recipes.push((name.to_string(), proto::RecipeProto { order_seconds, ..p.recipes[ratchet.idx()].clone() }));
    }
    p.recipes = proto::Table::new(recipes).unwrap();
    p.index();
    let [long, short] = ["zy-ratchet", "zz-ratchet"].map(|n| p.recipe(n).unwrap());
    let mut d = Driver::powered(p);
    for (n, x) in [("bench-mid", 0), ("bench-mid", 4), ("claw", 8), ("wide-asker", 10), ("small-asker", 12), ("kiln", 14), ("bin", 18)] {
        d.build(n, x, 0);
    }
    d.run(1);
    let [bench, other, arm, wide, small, kiln, bin] = [0, 4, 8, 10, 12, 14, 18].map(|x| d.at(x, 0));
    let bare = [kiln, bin].map(|id| d.world.settings(id));
    d.act(ActionKind::SetRecipe { entity: bench, recipe: ratchet, quality: tp_sim::testing::PLAIN });
    d.run(1);
    assert_eq!(refused(&mut d), []);
    let asked = |d: &Driver, id| {
        let s = d.world.settings(id).into_iter().find_map(|s| if let Setting::Requests { sections, .. } = s { Some(sections) } else { None }).unwrap();
        s.iter().flat_map(|s| &s.filters).map(|f| (f.item, f.min)).collect::<Vec<_>>()
    };
    for to in [other, arm, wide] {
        d.act(ActionKind::CopySettings { from: bench, to });
    }
    d.run(1);
    assert_eq!(refused(&mut d), []);
    assert!(d.world.settings(other).contains(&Setting::Recipe { recipe: ratchet, quality: tp_sim::testing::PLAIN }));
    let list = d.world.settings(arm);
    assert!(matches!(&list[0], Setting::Arm { filtering: true, filters, .. } if filters[0].0 == blank && filters[1..].iter().all(|f| f.0.is_none())), "{list:?}");
    // Two for each piece, half a second at three quarters of the speed.
    assert_eq!(asked(&d, wide), [(blank, 90)]);
    // Neither what makes something else nor a plain chest has anything of it.
    for to in [kiln, bin] {
        d.act(ActionKind::CopySettings { from: bench, to });
    }
    d.run(1);
    assert_eq!([kiln, bin].map(|id| d.world.settings(id)), bare);
    let _ = d.events();
    // A minute's work takes 180, and the one slot of the small one holds a hundred.
    for (recipe, there) in [(long, [180, 100]), (short, [3, 3])] {
        d.act(ActionKind::SetRecipe { entity: bench, recipe, quality: tp_sim::testing::PLAIN });
        for to in [wide, small] {
            d.act(ActionKind::CopySettings { from: bench, to });
        }
        d.run(1);
        assert_eq!(refused(&mut d), []);
        assert_eq!([wide, small].map(|id| asked(&d, id)), there.map(|n| vec![(blank, n)]));
    }
}

/// Between things that are not alike only the condition goes over that switches them on and off, and to what has none nothing at all.
#[test]
fn unlike_things_share_their_condition_alone() {
    let mut d = Driver::powered(c::protos());
    for (n, x) in [("glim", 0), ("claw", 2), ("claw", 4), ("mast", 6)] {
        d.build(n, x, 0);
    }
    d.run(1);
    let [lamp, arm, like, pole] = [0, 2, 4, 6].map(|x| d.at(x, 0));
    let set = control::Control { gated: true, reads: 1, ..Default::default() };
    d.act(ActionKind::SetControl { entity: arm, control: set.clone() });
    d.run(1);
    for to in [lamp, like] {
        d.act(ActionKind::CopySettings { from: arm, to });
    }
    d.run(1);
    assert_eq!(refused(&mut d), []);
    let of = |id| d.world.settings(id).into_iter().find_map(|s| if let Setting::Control { control } = s { Some(control) } else { None });
    assert_eq!(of(like), Some(set));
    assert_eq!(of(lamp), Some(control::Control { gated: true, ..Default::default() }));
    let bare = d.world.settings(pole);
    assert_eq!(d.world.copies(arm, pole), Some(false));
    d.act(ActionKind::CopySettings { from: arm, to: pole });
    d.run(1);
    assert_eq!((refused(&mut d).len(), d.world.settings(pole)), (1, bare));
}
