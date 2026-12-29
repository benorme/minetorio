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
    w.port_wants(id, item, PLAIN, u32::MAX)
}
pub fn take(w: &mut World, id: EntityId, max: u32) -> ItemStack {
    w.port_take(id, max, |_| true)
}
/// Register a sleeping entity on another, as an inserter would.
pub fn wait_supply(w: &mut World, waiter: EntityId, id: EntityId) -> bool {
    w.port_wait_supply(waiter, 0, id)
}
pub fn wait_room(w: &mut World, waiter: EntityId, id: EntityId, item: ItemId) -> bool {
    w.port_wait_room(waiter, 0, id, item, PLAIN)
}
/// A clock as a power network would own it.
pub fn add_clock(w: &mut World) -> ClockId {
    w.clocks.add()
}
/// Have every arm look around next tick, as if it polled.
pub fn poke_arms(w: &mut World) {
    let ids: Vec<EntityId> = w.inserters.hot.iter().map(|h| h.id).collect();
    ids.into_iter().for_each(|id| w.ents.enqueue(id));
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
/// Let electric machines on a surface run at full speed without a network.
pub fn free_power(w: &mut World, s: SurfaceId) {
    w.surfaces[s.idx()].free_power = true;
}
/// Total demand of the network a pole is in, micro-joules per tick.
pub fn demand(w: &World, pole: EntityId) -> u64 {
    w.grid().power().demand(w.networks_of(pole)[0]).iter().sum()
}
/// What a generator can give from now on, as the fluid stage would say.
pub fn set_generator_output(w: &mut World, id: EntityId, uj: u64) {
    w.set_generator_output(id, uj);
}
/// So that two worlds that came about in different ways can be compared: what players
/// build is counted, what an import puts down is not.
pub fn forget_stats(w: &mut World) {
    w.stats.forget(&w.protos);
    w.combat.fumes.iter_mut().for_each(|f| f.at = 0);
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

/// Lay two items on every lane of a belt, an underground or a splitter that `n` is even or odd for.
pub fn strew(w: &mut World, id: EntityId, item: ItemId, n: u32) {
    let s = w.entities().info(id).expect("a belt").surface.idx();
    let lines = *w.belts[s].tiles.lines(id).expect("a belt");
    for (k, l) in lines.into_iter().enumerate().filter(|l| l.1.is_some()) {
        let len = w.belts[s].net.line_desc(l).len;
        // One on each line of a splitter, two on those of a belt.
        for part in 0..if lines[4].is_some() { (k as u32 + n) % 2 } else { 1 } {
            let at = len / 5 * (1 + (n + k as u32) as u16 % 4) + part as u16;
            w.reseed.push((s as u16, l, at, tp_belt::Payload::new(item, w.protos.plain(), 1)));
        }
    }
    w.edits.push((SurfaceId(s as u16), crate::surface::TileRect { x0: 0, y0: 0, w: 0, h: 0 }));
}
/// Put something into the hand of an arm.
pub fn hold(w: &mut World, id: EntityId, st: ItemStack) {
    let i = w.inserter_row(id).expect("an arm");
    w.inserter_restore(i, st, None);
}

/// The same rules with the things of one kind in one group, so that they may be built straight
/// over each other.
pub fn grouped(mut p: Prototypes) -> Prototypes {
    let groups = ["bench-", "kiln", "slat", "claw", "b", "crate", "mast", "auger", "pipe", "tube"];
    let of = |n: &str| match n {
        "claw-long" => 20,
        "crate" | "bin" => 21,
        _ if n.starts_with("zz-bin") => 21,
        _ => groups.iter().position(|g| n.starts_with(g)).map_or(0, |i| i as u16 + 1),
    };
    let rows = p.entities.iter().map(|(n, e)| (n.to_string(), EntityProto { group: of(n), ..e.clone() })).collect();
    p.entities = Table::new(rows).expect("the same names");
    p.index();
    p
}

/// Drives a world through actions with automatic sequence numbers.
pub struct Driver {
    pub world: World,
    seq: u32,
}

impl Driver {
    /// One surface on which electric machines need no network.
    pub fn new(protos: Prototypes) -> Driver {
        let mut d = Driver::powered(protos);
        d.world.tick();
        free_power(&mut d.world, SurfaceId(0));
        d
    }
    /// One surface with nothing on it.
    pub fn powered(protos: Prototypes) -> Driver {
        let mut d = Driver { world: builder(protos, 77).finish(), seq: 0 };
        d.act(ActionKind::CreateSurface {});
        d
    }
    /// The entity on a tile.
    pub fn at(&self, x: i32, y: i32) -> EntityId {
        self.world.entity_at(SurfaceId(0), x, y).expect("an entity here")
    }
    pub fn build_dir(&mut self, name: &str, x: i32, y: i32, dir: Dir) {
        self.build_with(name, x, y, dir, self.world.protos().plain());
    }
    pub fn ore(&mut self, x0: i32, y0: i32, w: i32, h: i32, amount: u32) {
        let kind = self.world.protos().resource("murk-seam").expect("known ore");
        let tiles = (0..w * h).map(|i| (Pos::new(x0 + i % w, y0 + i / w), (kind, amount))).collect();
        self.act(ActionKind::SetOre { surface: SurfaceId(0), tiles });
    }
    /// Items of a kind in one inventory.
    pub fn count(&self, e: EntityId, role: u8, item: &str) -> u32 {
        let id = self.world.protos().item(item).expect("known item");
        self.world.slots(e, role).unwrap_or(&[]).iter().filter(|s| s.item == id).map(|s| s.count).sum()
    }
    /// Continue with another world, such as a reloaded one.
    pub fn resume(&self, world: World) -> Driver {
        Driver { world, seq: self.seq }
    }
    /// Sequence number of the last action.
    pub fn last_seq(&self) -> u32 {
        self.seq
    }
    pub fn act(&mut self, kind: ActionKind) {
        self.seq += 1;
        let a = Action { tick: self.world.now(), player: PlayerId(0), seq: self.seq, kind };
        self.world.push_action(a).expect("fresh sequence number");
    }
    pub fn build(&mut self, name: &str, x: i32, y: i32) {
        self.build_with(name, x, y, Dir::N, self.world.protos().plain());
    }
    /// Tile coordinates of the north-west corner.
    pub fn build_with(&mut self, name: &str, x: i32, y: i32, dir: Dir, quality: QualityId) {
        let proto = self.world.protos().entity(name).expect("known entity");
        let (w, h) = self.world.protos().entities[proto.idx()].size(dir);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        self.act(ActionKind::Build { surface: SurfaceId(0), proto, pos, dir, quality, force: PLAYER });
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
        self.act(ActionKind::SetRecipe { entity, recipe, quality: self.world.protos().plain() });
    }
    pub fn stack(&self, item: &str, count: u32) -> ItemStack {
        let item = self.world.protos().item(item).expect("known item");
        ItemStack { item, quality: self.world.protos().plain(), count }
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

/// The plain quality of the prototypes here. As in the game, where qualities are
/// numbered by name, it is not number zero: a line that takes zero for "the usual
/// one" fails at once.
pub const PLAIN: QualityId = QualityId(1);
/// The force of the players here. As in the game, where forces are numbered by
/// name too, number zero is the enemy's.
pub const PLAYER: ForceId = ForceId(2);

/// A builder of a world whose players are of `PLAYER`.
pub fn builder(protos: impl Into<Arc<Prototypes>>, seed: u64) -> crate::WorldBuilder {
    let mut b = crate::WorldBuilder::new(protos.into(), seed);
    b.default_force(PLAYER);
    b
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
    brew.fluids_in.push(FluidIn { fluid: FluidId(0), amount: 10 * FLUID_ONE, min_temp: 0.0, max_temp: 100.0, no_stats: 0 });
    brew.fluids_out.push(FluidOut { fluid: FluidId(0), amount: 4 * FLUID_ONE, temp: 15.0, no_bonus: 0, no_stats: 0 });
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
        ("undo-bead".into(), recipe(4, 0.5, &[("glow-bead", 1)], vec![one("plate-blank", 2), one("ratchet", 1)])),
    ])
    .unwrap();
    let ent = |n: &str, w: u8, h: u8, data: EntityData| {
        let mined = vec![Product::plain(id("ash"), 1)];
        (n.to_string(), EntityProto { w, h, kind: KindId::NONE, turns: true, solid: true, mask: 1, mined, fluid_boxes: vec![], group: 0, data })
    };
    let bench = |speed: f64, slots: u16| {
        let source = EnergySource { kind: source::ELECTRIC, drain: 40, effectivity: BP as u32, ..Default::default() };
        let c = CrafterProto { categories: 1, speed, usage: 1000, source, module_slots: slots, allowed: allow::ALL, ..Default::default() };
        EntityData::Crafter { c }
    };
    let electric = EnergySource { kind: source::ELECTRIC, drain: 40, effectivity: BP as u32, ..Default::default() };
    let kiln_fire = EnergySource {
        kind: source::BURNER,
        effectivity: BP as u32,
        fuel_mask: 1,
        fuel_slots: 1,
        burnt_slots: 1,
        drain: 0,
        start: 0,
    };
    let arm = |rotation: f64, reach: i32, bulk: bool| EntityData::Inserter {
        rotation,
        extension: 0.1,
        pickup: Pos::new(0, -reach * FX),
        drop: Pos::new(0, reach * FX + FX / 5),
        filter_slots: 5,
        bulk,
        waits_full: false,
        stack_bonus: 0,
        belt_stack: 1,
        move_energy: parse_energy("5kJ").unwrap(),
        turn_energy: parse_energy("5kJ").unwrap(),
        source: electric,
    };
    // One that burns fuel and comes with some of it lit.
    let mut coal = arm(0.013, 1, false);
    if let EntityData::Inserter { extension, move_energy, turn_energy, source, .. } = &mut coal {
        let start = parse_energy("500kJ").unwrap();
        (*extension, *source) = (0.035, EnergySource { burnt_slots: 0, start, ..kiln_fire });
        (*move_energy, *turn_energy) = (parse_energy("50kJ").unwrap(), parse_energy("50kJ").unwrap());
    }
    // One with a hand of five that leaves with a full one only.
    let mut patient = arm(0.04, 1, true);
    if let EntityData::Inserter { waits_full, stack_bonus, belt_stack, .. } = &mut patient {
        (*waits_full, *stack_bonus, *belt_stack) = (true, 4, 4);
    }
    // And one with the same hand that does not wait.
    let mut wide = arm(0.04, 1, true);
    if let EntityData::Inserter { stack_bonus, .. } = &mut wide {
        *stack_bonus = 4;
    }
    let auger = |source: EnergySource| EntityData::Drill {
        speed: 0.5,
        radius: 5 * FX / 2,
        categories: 1,
        usage: parse_energy("90kW").unwrap(),
        source,
        module_slots: 3,
        allowed: allow::ALL,
        base: Effects::default(),
        drop: Pos::new(0, -3 * FX / 2 - FX / 4),
        drain_percent: 100,
    };
    let study = EntityData::Lab {
        speed: 1.0,
        inputs: vec![id("ratchet"), id("glow-bead")],
        usage: parse_energy("60kW").unwrap(),
        source: electric,
        module_slots: 2,
        allowed: allow::ALL,
        base: Effects::default(),
        drain_percent: 100,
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
            start: 0,
        },
        auto_recipe: true,
        input_slots: 1,
        output_slots: 1,
        ..Default::default()
    };
    // Takes things apart and puts out what comes of it by itself.
    let undoer = CrafterProto {
        categories: 4,
        speed: 1.0,
        usage: 1000,
        source: electric,
        module_slots: 4,
        allowed: allow::ALL,
        auto_recipe: true,
        input_slots: 1,
        output_slots: 4,
        outlet: Pos::new(-90, -589),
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
        ent("bin", 1, 1, EntityData::Chest { slots: 40, logistic: 0 }),
        ent("slatway", 1, 1, EntityData::Belt { kind: 0, speed: 8, max_distance: 0 }),
        ent("slatway-swift", 1, 1, EntityData::Belt { kind: 0, speed: 16, max_distance: 0 }),
        ent("slat-dive", 1, 1, EntityData::Belt { kind: 1, speed: 8, max_distance: 5 }),
        ent("slat-fork", 2, 1, EntityData::Belt { kind: 2, speed: 8, max_distance: 0 }),
        ent("slat-hopper", 1, 2, EntityData::Belt { kind: 3, speed: 8, max_distance: 0 }),
        ent("claw-coal", 1, 1, coal),
        ent("claw-slow", 1, 1, arm(0.014, 1, false)),
        ent("claw", 1, 1, arm(0.04, 1, false)),
        ent("claw-long", 1, 1, arm(0.02, 2, false)),
        ent("claw-bulk", 1, 1, arm(0.04, 1, true)),
        ent("auger", 3, 3, auger(electric)),
        ent("auger-coal", 3, 3, auger(kiln_fire)),
        ent("study", 3, 3, study),
        ent("mast", 1, 1, EntityData::Pole { wire_reach: 9 * FX, supply: 7 * FX / 2 }),
        ent("mast-long", 1, 1, EntityData::Pole { wire_reach: 30 * FX, supply: 2 * FX }),
        ent("sunplate", 3, 3, EntityData::Solar { output: parse_energy("60kW").unwrap() }),
        ent("cell", 2, 2, EntityData::Accumulator {
            capacity: parse_energy("5MJ").unwrap(),
            input: parse_energy("300kW").unwrap(),
            output: parse_energy("300kW").unwrap(),
        }),
        ent("dynamo", 3, 3, EntityData::Generator {
            fluid_per_tick: 0,
            max_temp: 0.0,
            effectivity: 1.0,
            max_output: parse_energy("900kW").unwrap(),
            source: EnergySource::default(),
        }),
        ent("claw-patient", 1, 1, patient),
        ent("claw-wide", 1, 1, wide),
        ent("undoer", 2, 4, EntityData::Crafter { c: undoer }),
    ])
    .unwrap();
    let plain = QualityProto {
        power: BP,
        next: QualityId(0),
        next_chance: CERTAIN,
        chain_chance: CERTAIN / 10,
        level: 0,
    };
    let fine = QualityProto { power: 13_000, level: 1, ..Default::default() };
    let mut p = Prototypes::default();
    p.fluids = Table::new(vec![("brine".into(), FluidProto::default())]).unwrap();
    p.qualities = Table::new(vec![("b-fine".into(), fine), ("c-plain".into(), plain)]).unwrap();
    p.tiles = Table::new(vec![
        ("bog".into(), TileProto { mask: 1, ground: 6, swallows: false, holds: false }),
        ("turf".into(), TileProto { mask: 0, ground: 2, swallows: false, holds: true }),
        ("pit".into(), TileProto { mask: 1, ground: 8, swallows: true, holds: false }),
    ]).unwrap();
    let seam = |minimum: u32| ResourceProto {
        categories: 1,
        mining_time: 1.0,
        products: vec![Product::plain(id("murk-lump"), 1)],
        infinite: minimum > 0,
        minimum,
        depletion: 10,
        ..Default::default()
    };
    p.resources = Table::new(vec![("murk-seam".into(), seam(0)), ("deep-seam".into(), seam(50))]).unwrap();
    let tech = |packs: Vec<(ItemId, u32)>, units: Vec<u64>, max_level: u32, needs: Vec<TechId>, effects: Vec<TechEffect>| {
        TechProto { trigger: Default::default(), packs, time: 0.5, units, first_level: 1, max_level, needs, effects }
    };
    // Sorted: broad-claws 0, keen-study 1, rich-seams 2.
    p.techs = Table::new(vec![
        ("broad-claws".into(), tech(vec![(id("ratchet"), 1)], vec![4], 1, vec![], vec![
            TechEffect::HandSize { add: 2 }, TechEffect::BulkHandSize { add: 5 }, TechEffect::BeltStack { add: 1 },
        ])),
        ("keen-study".into(), tech(vec![(id("ratchet"), 1), (id("glow-bead"), 2)], vec![3], 1, vec![TechId(0)], vec![
            TechEffect::LabSpeed { bp: 10_000 }, TechEffect::LabProductivity { bp: 5_000 },
        ])),
        ("rich-seams".into(), tech(vec![(id("ratchet"), 1)], vec![2, 4], 3, vec![], vec![
            TechEffect::MiningProductivity { bp: 5_000 },
            TechEffect::RecipeProductivity { recipe: RecipeId(recipes.find("press-ratchet").unwrap() as u16), bp: 1_000 },
        ])),
    ]).unwrap();
    p.items = items;
    p.recipes = recipes;
    p.entities = entities;
    p.index();
    p
}
