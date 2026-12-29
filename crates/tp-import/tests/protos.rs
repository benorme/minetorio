use tp_base::*;
use tp_import::protos::parse;
use tp_sim::proto::*;

/// Invented prototypes in the dump's format.
const SMALL: &str = r#"{
  "item": {
    "zinc-peg": {"name": "zinc-peg", "type": "item", "stack_size": 40, "place_result": "hopper"},
    "wax-log": {"name": "wax-log", "type": "item", "stack_size": 20, "fuel_value": "2MJ", "fuel_categories": ["chemical"], "burnt_result": "zinc-peg"}
  },
  "module": {"hush-chip": {"name": "hush-chip", "type": "module", "stack_size": 5, "effect": {"consumption": -0.3, "speed": 0.015}}},
  "fluid": {"syrup": {"name": "syrup", "default_temperature": 15, "heat_capacity": "2kJ"}},
  "fuel-category": {"chemical": {}},
  "recipe-category": {"smelting": {}, "crafting": {}},
  "collision-layer": {"water_tile": {}, "object": {}, "ground_tile": {}},
  "planet": {"nauvis": {"surface_properties": {"day-night-cycle": 21000}}, "elsewhere": {"surface_properties": {"day-night-cycle": 9000}}},
  "quality": {"fine": {"level": 2}, "base": {"level": 0, "next": "fine", "next_probability": 1, "chain_probability": 0.1}},
  "tile": {"pond": {"collision_mask": {"layers": {"water_tile": true}}}, "loam": {"collision_mask": {"layers": {"ground_tile": true}}}},
  "recipe": {
    "melt": {"categories": ["smelting"], "energy_required": 3.5, "ingredients": [{"type": "item", "name": "zinc-peg", "amount": 2}],
             "results": [{"type": "item", "name": "wax-log", "amount": 1, "independent_probability": 0.5, "extra_count_fraction": 0.25}]},
    "mix": {"allow_productivity": true, "ingredients": [{"type": "fluid", "name": "syrup", "amount": 2.5}], "results": {}},
    "whittle": {"ingredients": [{"type": "item", "name": "wax-log", "amount": 1}], "results": [{"type": "item", "name": "zinc-peg", "amount": 3}]},
    "pry": {"ingredients": [{"type": "item", "name": "wax-log", "amount": 1}], "results": [{"type": "item", "name": "zinc-peg", "amount": 1, "probability": 0.5}]},
    "vanish": {"ingredients": [{"type": "item", "name": "wax-log", "amount": 1}], "results": {}}
  },
  "character": {"somebody": {"crafting_categories": ["crafting"]}},
  "container": {"hopper": {"collision_box": [[-0.7, -0.35], [0.7, 0.35]], "inventory_size": 12, "minable": {"result": "zinc-peg"}}},
  "simple-entity": {"boulder": {"collision_box": [[-1.5, -1], [1.5, 1]], "minable": {"results": [
              {"type": "item", "name": "wax-log", "amount_min": 19, "amount_max": 25}, {"type": "item", "name": "zinc-peg", "amount": 2, "probability": 0.5}]}}},
  "furnace": {"oven": {"collision_box": [[-1.2, -1.2], [1.2, 1.2]], "crafting_speed": 2, "crafting_categories": ["smelting"], "energy_usage": "90kW",
              "energy_source": {"type": "burner", "fuel_inventory_size": 1}, "source_inventory_size": 1, "result_inventory_size": 1}},
  "inserter": {"grabber": {"collision_box": [[-0.15, -0.15], [0.15, 0.15]], "rotation_speed": 0.014, "pickup_position": [0, -1], "insert_position": [0, 1.2],
               "energy_source": {"type": "electric", "drain": "0.4kW"}, "energy_per_rotation": "5kJ"}},
  "transport-belt": {"slats": {"collision_box": [[-0.4, -0.4], [0.4, 0.4]], "speed": 0.03125}}
}"#;

#[test]
fn small_set_parses_to_exact_integers() {
    let p = parse(SMALL).unwrap();
    assert_eq!(p.extra.day.length, 21_000);
    let wax = &p.items[p.item("wax-log").unwrap().idx()];
    assert_eq!((wax.fuel_value, wax.fuel_mask, wax.burnt_result), (2_000_000_000_000, 1, p.item("zinc-peg").unwrap()));
    assert_eq!(p.items[p.item("zinc-peg").unwrap().idx()].places, p.entity("hopper").unwrap());
    let chip = &p.items[p.item("hush-chip").unwrap().idx()];
    assert_eq!((chip.is_module, chip.module.consumption, chip.module.speed), (true, -3000, 150));
    assert_eq!(p.fluids[0].heat_capacity, 2_000_000_000);

    let melt = &p.recipes[p.recipe("melt").unwrap().idx()];
    assert_eq!((melt.products[0].chance, melt.products[0].extra), (CERTAIN / 2, CERTAIN / 4));
    let mix = &p.recipes[p.recipe("mix").unwrap().idx()];
    assert_eq!((mix.energy, mix.fluids_in[0].amount, mix.products.len()), (0.5, 5 * FLUID_ONE / 2, 0));
    assert_eq!(mix.allowed & allow::PRODUCTIVITY, allow::PRODUCTIVITY);
    assert_eq!(melt.allowed & allow::PRODUCTIVITY, 0);

    // Hands do what is in their categories, takes no fluid and gives the same every time.
    let by_hand: Vec<_> = p.recipes.iter().filter(|(_, r)| r.by_hand).map(|(n, _)| n).collect();
    assert_eq!(by_hand, ["whittle"]);

    let ent = |n: &str| &p.entities[p.entity(n).unwrap().idx()];
    assert_eq!((ent("hopper").w, ent("hopper").h, ent("oven").w), (2, 1, 3));
    let EntityData::Crafter { c } = &ent("oven").data else { panic!() };
    assert_eq!((c.usage, c.source.drain, c.source.fuel_mask), (1_500_000_000, 0, 1));
    assert_eq!(p.recipe_for_input(c.categories, p.item("zinc-peg").unwrap()), p.recipe("melt"));
    let EntityData::Inserter { pickup, drop, source, .. } = &ent("grabber").data else { panic!() };
    assert_eq!((*pickup, *drop, source.drain), (Pos::new(0, -256), Pos::new(0, 307), 6_666_667));
    let gives = |name| ent(name).mined.iter().map(|m| (m.item, m.min, m.max, m.is_fixed())).collect::<Vec<_>>();
    let (wax, peg) = (p.item("wax-log").unwrap(), p.item("zinc-peg").unwrap());
    assert_eq!((gives("boulder"), gives("hopper")), (vec![(wax, 19, 25, false), (peg, 2, 2, false)], vec![(peg, 1, 1, true)]));
    assert!(matches!(ent("slats").data, EntityData::Belt { kind: 0, speed: 8, .. }));
    let (pond, loam) = (p.tile("pond").unwrap(), p.tile("loam").unwrap());
    assert_ne!(p.tiles[pond.idx()].mask & ent("oven").mask, 0);
    assert_eq!(p.tiles[loam.idx()].mask & ent("oven").mask, 0);
    let base = &p.qualities[p.quality("base").unwrap().idx()];
    assert_eq!((base.power, base.next), (BP, p.quality("fine").unwrap()));
    assert_eq!(p.qualities[p.quality("fine").unwrap().idx()].power, 16_000);
}

/// Molten ground and nothing at all both collide like water as well.
/// The lists a player picks from: groups, rows and what stands in them by the orders given, not by name; without what
/// the game hides and what only a cursor can hold.
#[test]
fn what_can_be_picked_stands_in_its_group_and_row() {
    use tp_sim::signals::SignalKind;
    let p = parse(
        r#"{
      "item-group": {"wares": {"name": "wares", "order": "b"}, "tools": {"name": "tools", "order": "a"}},
      "item-subgroup": {"raw": {"name": "raw", "group": "wares", "order": "a"}, "made": {"name": "made", "group": "wares", "order": "b"},
                        "blunt": {"name": "blunt", "group": "tools", "order": "z"}},
      "quality": {"base": {"level": 0}},
      "item": {
        "awl": {"name": "awl", "type": "item", "stack_size": 1, "subgroup": "blunt", "order": "b"},
        "maul": {"name": "maul", "type": "item", "stack_size": 1, "subgroup": "blunt", "order": "a"},
        "bung": {"name": "bung", "type": "item", "stack_size": 1, "subgroup": "made"},
        "clay": {"name": "clay", "type": "item", "stack_size": 1, "subgroup": "raw", "flags": ["always-show"]},
        "ghoul": {"name": "ghoul", "type": "item", "stack_size": 1, "subgroup": "raw", "hidden": true},
        "lasso": {"name": "lasso", "type": "item", "stack_size": 1, "subgroup": "raw", "flags": ["only-in-cursor", "not-stackable"]}
      },
      "fluid": {"brine": {"name": "brine", "subgroup": "raw", "order": "z"}}
    }"#,
    )
    .unwrap();
    let name = |kind: u8, i: u16| if kind == SignalKind::Item as u8 { p.items.name(i as usize) } else { p.fluids.name(i as usize) };
    let shown: Vec<_> = p.signals.places.iter().map(|at| (p.signals.groups[at.group as usize].as_str(), at.row, name(at.kind, at.index))).collect();
    assert_eq!(shown, [("tools", 0, "maul"), ("tools", 0, "awl"), ("wares", 1, "clay"), ("wares", 1, "brine"), ("wares", 2, "bung")]);
    // A circuit can still carry what is hidden, and shows it in its place.
    let order: Vec<_> = p.signals.order.iter().filter(|o| o.0 == SignalKind::Item as u8).map(|o| name(o.0, o.1)).collect();
    assert_eq!(order, ["maul", "awl", "clay", "ghoul", "lasso", "bung"]);
}

#[test]
fn lava_and_the_void_are_told_from_water_and_earth() {
    let tile = |layers: &str| {
        let text = format!(r#"{{"tile": {{"x": {{"collision_mask": {{"layers": {{{layers}}}}}}}}}}}"#);
        parse(&text).unwrap().tiles[0].ground
    };
    assert_eq!(tile(r#""water_tile": true"#), 6);
    assert_eq!(tile(r#""water_tile": true, "lava_tile": true"#), 8);
    assert_eq!(tile(r#""water_tile": true, "ground_tile": true, "empty_space": true"#), 9);
    assert_eq!(tile(r#""water_tile": true, "ground_tile": true, "out_of_map": true"#), 9);
    assert_eq!(tile(r#""ground_tile": true"#), 1);
}

#[test]
fn bad_input_is_an_error_not_a_panic() {
    assert!(parse("[]").is_err());
    assert!(parse("{").is_err());
    let e = parse(r#"{"item": {"x": {"stack_size": 1, "fuel_value": "lots"}}}"#).unwrap_err();
    assert!(e.contains("lots"), "{e}");
}

/// Uses the player's own dump when it is there; counts only, no content.
#[test]
fn real_dump_when_present() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../local/factorio-run/data/script-output/data-raw-dump.json");
    let Ok(text) = std::fs::read_to_string(path) else {
        eprintln!("skipped: no local dump");
        return;
    };
    let p = parse(&text).unwrap();
    let count = |f: fn(&EntityData) -> bool| p.entities.iter().filter(|(_, e)| f(&e.data)).count();
    let belts = count(|d| matches!(d, EntityData::Belt { .. }));
    let inserters = count(|d| matches!(d, EntityData::Inserter { .. }));
    let crafters = count(|d| matches!(d, EntityData::Crafter { .. }));
    eprintln!(
        "items {} fluids {} recipes {} qualities {} tiles {} entities {} (belts {belts}, inserters {inserters}, crafters {crafters})",
        p.items.len(), p.fluids.len(), p.recipes.len(), p.qualities.len(), p.tiles.len(), p.entities.len()
    );
    assert!(p.items.len() > 200 && p.recipes.len() > 200 && p.fluids.len() > 10);
    assert!(belts >= 6 && inserters >= 4 && crafters >= 10);

    let by_hand = p.recipes.iter().filter(|(_, r)| r.by_hand && !r.hidden).count();
    assert!((100..p.recipes.len()).contains(&by_hand), "{by_hand} by hand");

    for (name, r) in p.recipes.iter() {
        assert!(r.energy > 0.0, "{name}");
        assert!(r.ingredients.iter().all(|i| i.item.is_some() && i.count > 0), "{name}");
        assert!(r.products.iter().all(|i| i.item.is_some()), "{name}");
        assert!(r.fluids_in.iter().all(|f| f.fluid.is_some()) && r.fluids_out.iter().all(|f| f.fluid.is_some()), "{name}");
    }
    for (name, e) in p.entities.iter() {
        match &e.data {
            EntityData::Crafter { c } => assert!(c.speed > 0.0 && c.categories != 0, "{name}"),
            EntityData::Belt { speed, .. } => assert!((1..256).contains(speed), "{name}"),
            EntityData::Inserter { rotation, drop, .. } => assert!(*rotation > 0.0 && *drop != Pos::default(), "{name}"),
            EntityData::Pole { wire_reach, .. } => assert!(*wire_reach > 0, "{name}"),
            _ => {}
        }
    }
    // The tables survive a snapshot unchanged.
    use tp_sim::snap::Snap;
    let mut w = Writer::default();
    p.put(&mut w);
    assert_eq!(Prototypes::get(&mut Reader::new(&w.buf)).unwrap().digest(), p.digest());
}
