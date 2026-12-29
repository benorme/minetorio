//! The test prototypes of [`crate::testing`] with invented fluids and machines
//! that use them. For tests and benchmarks only.

use crate::plumbing::{HeatProto, Plumbing};
use crate::proto::*;
use crate::testing;
use tp_base::*;

pub const GRUEL: FluidId = FluidId(1);
pub const ICHOR: FluidId = FluidId(2);
pub const VAPOUR: FluidId = FluidId(3);

/// Connection points in half tiles from the centre.
fn ports(at: &[(i32, i32, Dir)]) -> Vec<PipePort> {
    at.iter().map(|&(x, y, dir)| PipePort { pos: Pos::new(x * FX / 2, y * FX / 2), dir, underground: 0 }).collect()
}
fn fluid_box(units: u64, role: u8, filter: FluidId, at: &[(i32, i32, Dir)]) -> FluidBox {
    FluidBox { volume: units * FLUID_ONE, role, filter, through: false, ports: ports(at) }
}

pub fn protos() -> Prototypes {
    let mut p = testing::protos();
    let id = |p: &Prototypes, n: &str| p.item(n).unwrap();
    // Names after "brine" and items after the others would shift ids that the
    // base set has already used, so new items only replace what is unused.
    let fluid = |temp: f64, max: f64, heat: &str| FluidProto {
        default_temp: temp,
        max_temp: max,
        heat_capacity: parse_energy(heat).unwrap(),
        fuel_value: 0,
    };
    p.fluids = Table::new(vec![
        ("brine".into(), fluid(15.0, 100.0, "1kJ")),
        ("gruel".into(), fluid(15.0, 100.0, "2kJ")),
        ("ichor".into(), fluid(25.0, 100.0, "1kJ")),
        ("vapour".into(), fluid(15.0, 500.0, "0.2kJ")),
    ])
    .unwrap();

    let mut recipes: Vec<_> = p.recipes.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    let fin = |fluid, n: u64| FluidIn { fluid, amount: n * FLUID_ONE, min_temp: -1e9, max_temp: 1e9, no_stats: 0 };
    let fout = |fluid, n: u64| FluidOut { fluid, amount: n * FLUID_ONE, temp: f64::MIN, no_bonus: 0, no_stats: 0 };
    let base = RecipeProto { categories: 1, energy: 1.0, allowed: allow::ALL, max_productivity: 30_000, enabled: true, ..Default::default() };
    // The last names keep every earlier recipe's id.
    recipes.push(("t-stew".into(), RecipeProto { fluids_in: vec![fin(GRUEL, 20)], fluids_out: vec![fout(ICHOR, 10)], ..base.clone() }));
    recipes.push(("u-return".into(), RecipeProto { fluids_in: vec![fin(ICHOR, 10)], fluids_out: vec![fout(GRUEL, 20)], ..base.clone() }));
    recipes.push(("v-set".into(), RecipeProto {
        ingredients: vec![Ingredient { item: id(&p, "plate-blank"), count: 1, no_stats: 0 }],
        products: vec![Product::plain(id(&p, "ratchet"), 1)],
        fluids_in: vec![fin(ICHOR, 5)],
        ..base.clone()
    }));
    let warm = FluidIn { min_temp: 100.0, max_temp: 600.0, ..fin(VAPOUR, 10) };
    recipes.push(("w-press".into(), RecipeProto { fluids_in: vec![warm], products: vec![Product::plain(id(&p, "ash"), 1)], ..base.clone() }));
    recipes.push(("x-parch".into(), RecipeProto { fluids_in: vec![fin(GRUEL, 200)], products: vec![Product::plain(id(&p, "ash"), 1)], ..base }));
    p.recipes = Table::new(recipes).unwrap();

    let electric = EnergySource { kind: source::ELECTRIC, drain: 1_000, effectivity: BP as u32, ..Default::default() };
    let fire = |mask: u64, effectivity: u32| EnergySource {
        kind: source::BURNER,
        effectivity,
        fuel_mask: mask,
        fuel_slots: 1,
        burnt_slots: 1,
        drain: 0,
        start: 0,
    };
    let power = |s: &str| parse_energy(s).unwrap();
    let none = FluidId::NONE;
    let (n, e, s, w) = (Dir::N, Dir::E, Dir::S, Dir::W);
    let cross = [(0, 0, n), (0, 0, e), (0, 0, s), (0, 0, w)];
    let ent = |name: &str, w: u8, h: u8, fluid_boxes: Vec<FluidBox>, data: EntityData| {
        let mined = vec![Product::plain(ItemId(0), 1)];
        (name.to_string(), EntityProto { w, h, kind: KindId::NONE, turns: true, solid: true, mask: 1, mined, fluid_boxes, group: 0, data })
    };
    let mut dive = fluid_box(100, 0, none, &[(0, 0, n), (0, 0, s)]);
    dive.ports[1].underground = 10;
    let wet = |speed: f64| EntityData::Crafter {
        c: CrafterProto { categories: 1, speed, usage: power("60kW"), source: electric, module_slots: 2, allowed: allow::ALL, ..Default::default() },
    };
    let drill = |category: u64| EntityData::Drill {
        speed: 1.0,
        radius: 3 * FX / 2,
        categories: category,
        usage: power("90kW"),
        source: electric,
        module_slots: 0,
        allowed: allow::ALL,
        base: Effects::default(),
        drop: Pos::new(0, -3 * FX / 2 - FX / 4),
        drain_percent: 100,
    };
    let boiler_boxes = || {
        vec![
            fluid_box(200, 1, GRUEL, &[(-2, 1, w), (2, 1, e)]),
            fluid_box(200, 2, VAPOUR, &[(0, -1, n)]),
        ]
    };
    let turbine = |per_tick: u64, max_temp: f64| EntityData::Generator {
        fluid_per_tick: per_tick,
        max_temp,
        effectivity: 1.0,
        max_output: 0,
        source: EnergySource::default(),
    };
    let new = vec![
        ent("duct", 1, 1, vec![fluid_box(100, 0, none, &cross)], EntityData::Inert {}),
        ent("duct-dive", 1, 1, vec![dive], EntityData::Inert {}),
        ent("vat", 3, 3, vec![fluid_box(25_000, 0, none, &[(-2, -2, n), (2, 2, e), (2, 2, s), (-2, -2, w)])], EntityData::Inert {}),
        ent("shunt", 1, 2, vec![fluid_box(400, 0, none, &[(0, -1, n), (0, 1, s)])], EntityData::Pump {
            rate: 20 * FLUID_ONE,
            usage: power("30kW"),
            source: electric,
        }),
        ent("dredge", 1, 1, vec![fluid_box(100, 2, none, &[(0, 0, s)])], EntityData::Pump {
            rate: 20 * FLUID_ONE,
            usage: 0,
            source: EnergySource::default(),
        }),
        ent("scalder", 3, 2, boiler_boxes(), EntityData::Boiler { usage: power("1.8MW"), target_temp: 165.0, source: fire(1, BP as u32) }),
        ent("quencher", 3, 2, boiler_boxes(), EntityData::Boiler {
            usage: power("10MW"),
            target_temp: 500.0,
            source: EnergySource { kind: source::HEAT, ..Default::default() },
        }),
        ent("whirler", 3, 5, vec![fluid_box(200, 1, VAPOUR, &[(0, -4, n), (0, 4, s)])], turbine(FLUID_ONE / 2, 165.0)),
        ent("whirler-hot", 3, 5, vec![fluid_box(200, 1, VAPOUR, &[(0, -4, n), (0, 4, s)])], turbine(FLUID_ONE, 500.0)),
        ent("putter", 2, 2, vec![], EntityData::Generator {
            fluid_per_tick: 0,
            max_temp: 0.0,
            effectivity: 1.0,
            max_output: power("300kW"),
            source: fire(1, BP as u32),
        }),
        ent("bench-wet", 3, 3, vec![fluid_box(1000, 1, none, &[(-2, -2, n)]), fluid_box(1000, 2, none, &[(-2, 2, s)])], wet(1.0)),
        ent("auger-wet", 3, 3, vec![fluid_box(200, 0, none, &[(-2, 0, w), (2, 0, e), (0, 2, s)])], drill(4)),
        ent("gusher", 3, 3, vec![fluid_box(1000, 0, none, &[(2, -2, n)])], drill(2)),
        ent("pile", 3, 3, vec![], EntityData::Reactor { usage: power("40MW"), neighbour_bonus: 1.0, source: fire(2, BP as u32) }),
        ent("rod", 1, 1, vec![], EntityData::Inert {}),
    ];
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    rows.extend(new);
    p.entities = Table::new(rows).unwrap();

    // Two items nothing else uses get a second life as reactor fuel and rods.
    let mut items: Vec<_> = p.items.iter().map(|(n, i)| (n.to_string(), i.clone())).collect();
    let bead = items.iter_mut().find(|i| i.0 == "glow-bead").unwrap();
    (bead.1.fuel_value, bead.1.fuel_mask, bead.1.burnt_result) = (power("800MJ"), 2, ItemId(0));
    p.items = Table::new(items).unwrap();

    let mut ores: Vec<_> = p.resources.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    ores.push(("ooze-well".into(), ResourceProto {
        categories: 2,
        mining_time: 1.0,
        infinite: true,
        minimum: 1000,
        depletion: 10,
        normal: 10_000,
        fluids_out: vec![fout(ICHOR, 10)],
        ..Default::default()
    }));
    ores.push(("sour-seam".into(), ResourceProto {
        categories: 4,
        mining_time: 1.0,
        products: vec![Product::plain(ItemId(0), 1)],
        needs_fluid: true,
        fluid: ICHOR,
        fluid_amount: 10 * FLUID_ONE,
        ..Default::default()
    }));
    p.resources = Table::new(ores).unwrap();

    let around = |half: i32| ports(&[(0, -half, n), (half, 0, e), (0, half, s), (-half, 0, w)]);
    let hot = |per: &str, most: &str, working: f64, ports| HeatProto {
        per_degree: parse_energy(per).unwrap(),
        max_transfer: parse_energy(most).unwrap(),
        max_temp: 1000.0,
        min_gradient: 0.0,
        min_working: working,
        ports,
    };
    let find = |n: &str| p.entity(n).unwrap();
    p.plumbing = Plumbing {
        max_extent: 320,
        heat: [
            (find("pile"), hot("10MJ", "10GW", 0.0, around(2))),
            (find("rod"), hot("1MJ", "1GW", 0.0, around(0))),
            (find("quencher"), hot("1MJ", "2GW", 500.0, ports(&[(0, 1, s)]))),
        ]
        .into(),
        tile_fluids: [(p.tile("bog").unwrap(), GRUEL)].into(),
        ..Default::default()
    };
    p.index();
    p
}

/// Put fluid straight into what box `b` of an entity is joined to.
pub fn pour(w: &mut crate::World, id: EntityId, b: usize, fluid: FluidId, amount: u64) -> u64 {
    let temp = w.protos.default_temp(fluid);
    // A fluid wagon has no boxes; it is filled whole.
    if let Some(i) = w.stock_row(id) {
        let room = w.wagon_fluid(id).is_some();
        if room {
            w.wagon_fill(i, fluid, amount, temp);
        }
        return if room { amount } else { 0 };
    }
    w.pour_into_box(id, b, fluid, amount, temp)
}
/// Take fluid straight out of what box `b` of an entity is joined to.
pub fn drain(w: &mut crate::World, id: EntityId, b: usize, amount: u64) -> u64 {
    w.drain_box(id, b, amount)
}
/// All there is of each fluid in pipes, tanks and machines, by its number.
pub fn all_fluid(w: &crate::World) -> Vec<u64> {
    let mut sum = vec![0; w.protos.fluids.len()];
    let net = w.fluid_net();
    for s in net.segments().map(|s| net.info(s)).filter(|s| s.amount > 0) {
        sum[s.fluid.idx()] += s.amount;
    }
    for i in 0..w.crafters.hot.len() {
        let (from, n) = w.crafter_tanks(i);
        let Some(r) = w.protos.recipes.get(w.crafter_recipe(i).idx()) else { continue };
        let fluids = r.fluids_in.iter().map(|f| f.fluid).chain(r.fluids_out.iter().map(|f| f.fluid));
        fluids.zip(&w.fluids.data[from..from + n]).for_each(|(f, have)| sum[f.idx()] += have);
    }
    sum
}
/// Goes on with a world by rules in which other fluid boxes are a piece of their
/// pipe, as one does that was stored before `form::FLUIDS`.
pub fn join_anew(w: &mut crate::World, rules: Prototypes) {
    w.protos = std::sync::Arc::new(rules);
    w.join_pipes_anew();
    w.restock();
}
