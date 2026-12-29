//! Prototype data of pollution, fighting and damage, filled by the importer.
//!
//! The specs are those of `tp_combat`, in its units: health and damage in
//! [`HP`], pollution in [`POLLUTION`], ranges in 1/256 tile, creature speeds in
//! 1/65536 tile per tick, clock units for cooldowns. They refer to each other
//! by their place in the lists here. All may stay empty: then nothing pollutes
//! and nothing can be hurt.

use crate::older::{Names, Rules, Taking};
use crate::proto::{EntityData, EntityProto, Table};
use crate::snap::Snap;
use std::collections::BTreeMap;
use tp_base::*;
// All but `Field`, whose methods have the names of those of `Snap`.
pub use tp_combat::{
    class, gap2, heading, isqrt, look, turn_between, AmmoSpec, AmmoSpecId, Attack, BodyId, BodySpec, BodySpecId, Choice, Combat, Counts,
    CreatureSpec, CreatureSpecId, CreatureView, Effect, Hit, Kind, Land, NestSpec, NestSpecId, PatchSpec, PatchSpecId,
    PollutionTotals, Query, RangeMode, Rect, Resist, Settings, ShotSpec, ShotSpecId, ShotView, State, Supply, Tuning, TurretSpec,
    TurretSpecId, TurretView, Wake, Work, EVOLUTION_ONE, HP, MAX_FORCES, NO_CLOCK, ONE, PERIOD, POLLUTION, WORLD_CLOCK,
};

/// Adapts a type of the combat crate that is not a state of its own.
macro_rules! spec {
    ($($t:ty),*) => {$(
        impl Snap for $t {
            fn put(&self, w: &mut Writer) { tp_combat::Field::put(self, w) }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> { tp_combat::Field::get(r) }
            fn feed(&self, h: &mut Hasher64) { tp_combat::Field::feed(self, h) }
        }
    )*};
}
spec!(Settings, Tuning, BodySpec, ShotSpec, PatchSpec, AmmoSpec, TurretSpec, CreatureSpec, NestSpec);
spec!(BodySpecId, AmmoSpecId, TurretSpecId);

rule_struct! {
    /// What is left where something died.
    #[derive(Clone, Debug, Default)]
    pub struct Remains {
        /// Items dropped on the ground.
        pub loot: Vec<(ItemId, u32)>,
        /// Whether what it held is dropped as well, or lost.
        pub contents: bool,
    }
}
rule_struct! {
    /// An item construction robots repair things with.
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct Kit {
        pub item: ItemId,
        /// Health one of them restores, and how much of it per tick, in [`HP`].
        pub health: u64,
        pub per_tick: u64,
    }
}

/// Everything about combat that follows from the prototypes.
#[derive(Clone, Debug, Default)]
pub struct CombatProtos {
    pub settings: Settings,
    pub tuning: Tuning,
    /// `BodySpec::leaves` is a place in `remains`.
    pub bodies: Vec<BodySpec>,
    pub shots: Vec<ShotSpec>,
    pub patches: Vec<PatchSpec>,
    pub ammo: Vec<AmmoSpec>,
    pub turrets: Vec<TurretSpec>,
    pub creatures: Vec<CreatureSpec>,
    pub nests: Vec<NestSpec>,
    pub remains: Vec<Remains>,
    /// Entities that can be damaged. Turrets, nests and creatures have their
    /// body in their own spec.
    pub body_of: BTreeMap<EntityProtoId, BodySpecId>,
    /// What a magazine or a fluid is to a turret.
    pub ammo_of: BTreeMap<ItemId, AmmoSpecId>,
    pub fluid_ammo: BTreeMap<FluidId, AmmoSpecId>,
    /// Given off per tick by a machine at full work, in [`POLLUTION`].
    pub emission: BTreeMap<EntityProtoId, u64>,
    /// Taken in per tick by a tile and by a tree, in [`POLLUTION`].
    pub tile_absorbs: BTreeMap<TileId, u64>,
    pub tree_absorbs: BTreeMap<EntityProtoId, u64>,
    /// Tiles with one of these collision layers stop creatures, or nests.
    pub walk_mask: u64,
    pub nest_mask: u64,
    /// Turrets that research on artillery range is about.
    pub artillery: Vec<TurretSpecId>,
    /// In order of preference.
    pub kits: Vec<Kit>,
    // Derived by `index`.
    pub(crate) turret_protos: Vec<EntityProtoId>,
    pub(crate) creature_protos: Vec<EntityProtoId>,
    pub(crate) nest_protos: Vec<EntityProtoId>,
}

macro_rules! columns {
    ($m:ident!($($to:tt)*)) => {
        $m!(
            ($($to)*)
            settings, tuning, bodies, shots, patches, ammo, turrets, creatures, nests, remains, body_of, ammo_of,
            fluid_ammo, emission, tile_absorbs, tree_absorbs, walk_mask, nest_mask, kits, artillery
        )
    };
}
impl Snap for CombatProtos {
    fn put(&self, w: &mut Writer) {
        columns!(put_columns!(self, w, Snap));
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        let mut s = CombatProtos::default();
        columns!(get_columns!(s, r, Snap));
        Ok(s)
    }
    fn feed(&self, h: &mut Hasher64) {
        columns!(feed_columns!(self, h, Snap));
    }
}

impl Rules for CombatProtos {
    /// The specs refer to each other by their places.
    const BY_NAME: bool = false;
    fn rename(&mut self, _: &Names) -> bool {
        true
    }
    fn take(&mut self, new: &Self, of: &Taking, paired: bool) {
        if of.same {
            columns!(take_columns!(self, new, of, paired));
        }
    }
}

impl CombatProtos {
    /// Creatures and nests, by prototype.
    pub fn foes(&self) -> Vec<EntityProtoId> {
        let mut all = [&self.creature_protos[..], &self.nest_protos[..]].concat();
        all.sort();
        all.dedup();
        all.retain(|p| p.is_some());
        all
    }
    /// Which prototype each spec belongs to; the lowest if there are several.
    pub(crate) fn index(&mut self, entities: &Table<EntityProto>) {
        self.turret_protos = vec![EntityProtoId::NONE; self.turrets.len()];
        self.creature_protos = vec![EntityProtoId::NONE; self.creatures.len()];
        self.nest_protos = vec![EntityProtoId::NONE; self.nests.len()];
        for (i, (_, e)) in entities.iter().enumerate() {
            let slot = match e.data {
                EntityData::Turret { spec, .. } => self.turret_protos.get_mut(spec as usize),
                EntityData::Creature { spec } => self.creature_protos.get_mut(spec as usize),
                EntityData::Nest { spec } => self.nest_protos.get_mut(spec as usize),
                _ => None,
            };
            if let Some(p) = slot.filter(|p| p.is_none()) {
                *p = EntityProtoId(i as u16);
            }
        }
    }
    /// Whether an entity's data names a spec that exists.
    pub(crate) fn knows(&self, data: &EntityData) -> bool {
        match *data {
            EntityData::Turret { spec, .. } => (spec as usize) < self.turrets.len(),
            EntityData::Nest { spec } => (spec as usize) < self.nests.len(),
            EntityData::Creature { spec } => (spec as usize) < self.creatures.len(),
            _ => true,
        }
    }
    /// The crate with all specs and nobody in it.
    pub(crate) fn core(&self) -> Combat {
        let mut c = Combat::new(self.settings);
        c.set_tuning(self.tuning);
        for s in &self.bodies {
            c.add_body_spec(s.clone());
        }
        for s in &self.patches {
            c.add_patch_spec(*s);
        }
        for s in &self.shots {
            c.add_shot_spec(s.clone());
        }
        for s in &self.ammo {
            c.add_ammo_spec(*s);
        }
        for s in &self.turrets {
            c.add_turret_spec(*s);
        }
        for s in &self.creatures {
            c.add_creature_spec(s.clone());
        }
        for s in &self.nests {
            c.add_nest_spec(s.clone());
        }
        c
    }
}
