//! For tests and benchmarks only. These calls bypass the action queue, standing
//! in for stages that do not exist yet, so nothing the mod ships may use them.

use crate::action::*;
use crate::job::ClockId;
use crate::proto::*;
use crate::world::World;
use std::sync::Arc;
use tp_base::*;

pub fn put(w: &mut World, id: EntityId, st: ItemStack) -> u32 {
    w.port_put(id, st)
}
pub fn wants(w: &World, id: EntityId, item: ItemId) -> u32 {
    w.port_wants(id, item, QualityId(0))
}
pub fn take(w: &mut World, id: EntityId, max: u32) -> ItemStack {
    w.port_take(id, max, |_| true)
}
/// Register a sleeping entity on another, as an inserter would.
pub fn wait_supply(w: &mut World, waiter: EntityId, id: EntityId) -> bool {
    w.port_wait_supply(waiter, id)
}
pub fn wait_room(w: &mut World, waiter: EntityId, id: EntityId, item: ItemId) -> bool {
    w.port_wait_room(waiter, id, item, QualityId(0))
}
/// A clock as a power network would own it.
pub fn add_clock(w: &mut World) -> ClockId {
    w.clocks.add()
}
/// Units the clock gains per tick from now on, at most `CLOCK_ONE`.
pub fn set_clock_step(w: &mut World, c: ClockId, step: u64) {
    w.clocks.set_step(c, step);
}
/// Move an entity to another clock, as a power topology action would.
pub fn rehome(w: &mut World, id: EntityId, clock: ClockId) {
    let from = w.crafter_view(id).expect("a crafter").clock;
    let delta = w.clock_value(clock) as i64 - w.clock_value(from) as i64;
    w.shift_jobs(id, clock, delta);
}
/// Sum of draw changes not yet read by the power stage.
pub fn pending_draw(w: &World) -> i64 {
    w.power.draw_changes.iter().map(|d| d.delta).sum()
}
pub fn set_beacon_effects(w: &mut World, id: EntityId, e: Effects) {
    w.set_beacon_effects(id, e);
}
pub fn fluid_put(w: &mut World, id: EntityId, port: usize, n: u64) -> u64 {
    w.fluid_put(id, port, n)
}
pub fn fluid_take(w: &mut World, id: EntityId, port: usize, n: u64) -> u64 {
    w.fluid_take(id, port, n)
}

/// Drives a world through actions with automatic sequence numbers.
pub struct Driver {
    pub world: World,
    seq: u32,
}

impl Driver {
    pub fn new(protos: Prototypes) -> Driver {
        let mut d = Driver { world: World::new(Arc::new(protos), 77), seq: 0 };
        d.act(ActionKind::CreateSurface {});
        d
    }
    /// Continue with another world, such as a reloaded one.
    pub fn resume(&self, world: World) -> Driver {
        Driver { world, seq: self.seq }
    }
    pub fn act(&mut self, kind: ActionKind) {
        self.seq += 1;
        let a = Action { tick: self.world.now(), player: PlayerId(0), seq: self.seq, kind };
        self.world.push_action(a).expect("fresh sequence number");
    }
    pub fn build(&mut self, name: &str, x: i32, y: i32) {
        self.build_with(name, x, y, Dir::N, QualityId(0));
    }
    /// Tile coordinates of the north-west corner.
    pub fn build_with(&mut self, name: &str, x: i32, y: i32, dir: Dir, quality: QualityId) {
        let proto = self.world.protos().entity(name).expect("known entity");
        let (w, h) = self.world.protos().entities[proto.idx()].size(dir);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        self.act(ActionKind::Build { surface: SurfaceId(0), proto, pos, dir, quality, force: ForceId(0) });
    }
    pub fn put(&mut self, entity: EntityId, role: u8, item: &str, count: u32) {
        let stack = self.stack(item, count);
        self.act(ActionKind::PutStack { entity, role, slot: ANY_SLOT, stack });
    }
    pub fn take(&mut self, entity: EntityId, role: u8, count: u32) {
        self.act(ActionKind::TakeStack { entity, role, slot: ANY_SLOT, item: ItemId::NONE, count });
    }
    pub fn recipe(&mut self, entity: EntityId, name: &str) {
        let recipe = self.world.protos().recipe(name).expect("known recipe");
        self.act(ActionKind::SetRecipe { entity, recipe, quality: QualityId(0) });
    }
    pub fn stack(&self, item: &str, count: u32) -> ItemStack {
        let item = self.world.protos().item(item).expect("known item");
        ItemStack { item, quality: QualityId(0), count }
    }
    pub fn run(&mut self, ticks: u64) {
        (0..ticks).for_each(|_| self.world.tick());
    }
    pub fn events(&mut self) -> Vec<Event> {
        let mut v = Vec::new();
        self.world.drain_events(&mut v);
        v
    }
}

/// A small invented prototype set that exercises every crafter feature.
pub fn protos() -> Prototypes {
    let item = |n: &str, stack: u32| (n.to_string(), ItemProto { stack_size: stack, ..Default::default() });
    let module = |n: &str, e: Effects| {
        (n.to_string(), ItemProto { stack_size: 50, is_module: true, module: e, ..Default::default() })
    };
    // "ash" sorts first, so it is item 0.
    let peat = ItemProto {
        stack_size: 50,
        fuel_value: parse_energy("300kJ").unwrap(),
        fuel_mask: 1,
        burnt_result: ItemId(0),
        ..Default::default()
    };
    let items = Table::new(vec![
        item("ash", 50),
        item("glow-bead", 200),
        item("murk-lump", 50),
        item("plate-blank", 100),
        item("ratchet", 50),
        ("peat-brick".into(), peat),
        module("tuner-swift", Effects { speed: 5000, consumption: 5000, ..Default::default() }),
        module("tuner-yield", Effects { productivity: 1000, speed: -1000, consumption: 4000, ..Default::default() }),
        module("tuner-fine", Effects { quality: BP, ..Default::default() }),
    ])
    .unwrap();
    let id = |n: &str| ItemId(items.find(n).unwrap() as u16);
    let recipe = |cat: u64, energy: f64, ins: &[(&str, u32)], outs: Vec<Product>| RecipeProto {
        categories: cat,
        energy,
        ingredients: ins.iter().map(|i| Ingredient { item: id(i.0), count: i.1, no_stats: 0 }).collect(),
        products: outs,
        allowed: allow::ALL,
        max_productivity: 30_000,
        enabled: true,
        ..Default::default()
    };
    let one = |n: &str, c: u32| Product::plain(id(n), c);
    let mut brew = recipe(1, 1.0, &[("glow-bead", 1)], vec![one("ratchet", 1)]);
    brew.fluids_in.push(FluidIn { fluid: FluidId(0), amount: 10 * FLUID_ONE, min_temp: 0.0, max_temp: 100.0 });
    brew.fluids_out.push(FluidOut { fluid: FluidId(0), amount: 4 * FLUID_ONE, temp: 15.0, no_bonus: 0 });
    let chancy = vec![
        Product { chance: CERTAIN / 2, ..one("ash", 1) },
        Product { max: 3, ..one("glow-bead", 1) },
        Product { shared_hi: CERTAIN / 4, ..one("ratchet", 1) },
        Product { extra: CERTAIN / 4, no_bonus: 1, ..one("plate-blank", 1) },
    ];
    let recipes = Table::new(vec![
        ("press-ratchet".into(), recipe(1, 0.5, &[("plate-blank", 2)], vec![one("ratchet", 1)])),
        ("string-beads".into(), recipe(1, 2.0, &[("ratchet", 1), ("plate-blank", 3)], vec![one("glow-bead", 4)])),
        ("brew-ratchet".into(), brew),
        ("sift-ash".into(), recipe(1, 1.0, &[("ash", 2)], chancy)),
        ("fire-murk".into(), recipe(2, 3.2, &[("murk-lump", 1)], vec![one("plate-blank", 1)])),
        ("fire-ash".into(), recipe(2, 1.6, &[("ash", 1)], vec![one("glow-bead", 1)])),
    ])
    .unwrap();
    let ent = |n: &str, w: u8, h: u8, data: EntityData| {
        let mined = vec![(id("ash"), 1)];
        (n.to_string(), EntityProto { w, h, solid: true, mask: 1, mined, fluid_boxes: vec![], data })
    };
    let bench = |speed: f64, slots: u16| {
        let source = EnergySource { kind: source::ELECTRIC, drain: 40, effectivity: BP as u32, ..Default::default() };
        let c = CrafterProto { categories: 1, speed, usage: 1000, source, module_slots: slots, allowed: allow::ALL, ..Default::default() };
        EntityData::Crafter { c }
    };
    let kiln = CrafterProto {
        categories: 2,
        speed: 1.0,
        usage: parse_energy("90kW").unwrap(),
        source: EnergySource {
            kind: source::BURNER,
            effectivity: BP as u32,
            fuel_mask: 1,
            fuel_slots: 1,
            burnt_slots: 1,
            drain: 0,
        },
        auto_recipe: true,
        input_slots: 1,
        output_slots: 1,
        ..Default::default()
    };
    let streamer = EntityProto { solid: false, ..ent("", 2, 2, EntityData::Inert {}).1 };
    let entities = Table::new(vec![
        ent("crate", 1, 1, EntityData::Chest { slots: 4, logistic: 0 }),
        ent("bench-slow", 3, 3, bench(0.5, 2)),
        ent("bench-mid", 3, 3, bench(0.75, 2)),
        ent("bench-quick", 3, 3, bench(1.25, 4)),
        ent("bench-frantic", 3, 3, bench(75.0, 0)),
        ent("kiln", 2, 2, EntityData::Crafter { c: kiln }),
        ent("trough", 1, 3, EntityData::Inert {}),
        ("streamer".into(), streamer),
    ])
    .unwrap();
    let plain = QualityProto {
        power: BP,
        next: QualityId(1),
        next_chance: CERTAIN,
        chain_chance: CERTAIN / 10,
        level: 0,
    };
    let fine = QualityProto { power: 13_000, level: 1, ..Default::default() };
    let mut p = Prototypes::default();
    p.fluids = Table::new(vec![("brine".into(), FluidProto::default())]).unwrap();
    p.qualities = Table::new(vec![("a-plain".into(), plain), ("b-fine".into(), fine)]).unwrap();
    p.tiles = Table::new(vec![("bog".into(), TileProto { mask: 1 }), ("turf".into(), TileProto { mask: 0 })]).unwrap();
    p.items = items;
    p.recipes = recipes;
    p.entities = entities;
    p.index();
    p
}
