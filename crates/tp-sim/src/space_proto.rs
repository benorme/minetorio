//! What travel through space needs to know beyond the entity prototypes:
//! asteroids, places, routes, and the numbers of hubs, pads and silos. Filled
//! by whoever fills the other tables; all of it may stay empty.
//!
//! The space crate's own types are used as they are. Its `LocationId` and
//! `RouteId` count like the tables `Prototypes::locations` and `routes`, its
//! `KindId` counts [`SpaceProtos::asteroids`].

use crate::proto::*;
use crate::snap::Snap;
use std::collections::BTreeMap;
use tp_base::*;
use tp_space::{KindId as AsteroidKind, LocationSpec, RouteSpec, Space};

foreign!(tp_space::Tuning, tp_space::Kind, LocationSpec, RouteSpec);

state_struct! {
    #[derive(Clone, Debug)]
    pub struct AsteroidProto {
        /// `NONE` for those that are no chunks.
        pub chunk: AsteroidChunkId,
        /// What a collector gets of a chunk.
        pub item: ItemId,
        /// `NONE` for chunks.
        pub entity: EntityProtoId,
        /// Its body in combat is that of `entity`, which must not block. What it
        /// does to what it hits: a damage type, and points for each point of
        /// health the collision costs it, in 1/65536. See
        /// [`SpaceProtos::impact`] for what is known of it.
        pub damage: u8,
        pub damage_per_health: u32,
        /// Its pieces must be listed before it.
        pub kind: tp_space::Kind,
    }
}
state_struct! {
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct SiloProto {
        /// Rocket parts a rocket takes.
        pub parts: u32,
        /// Slots of its cargo.
        pub slots: u16,
        /// Ticks from the last part, or the last launch if that is later, until
        /// a rocket stands ready.
        pub raise_ticks: u32,
        /// Robots bring cargo.
        pub logistic: bool,
    }
}
state_struct! {
    /// Storage that takes pods: `EntityData::Chest` prototypes only.
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct DockProto {
        /// The hub of a platform; else a landing pad on the ground.
        pub hub: bool,
        pub trash_slots: u16,
        /// Of a hub, in the unit of a platform's mass.
        pub weight: u32,
    }
}
state_struct! {
    /// Tiles whose centre lies in a box, relative to an entity facing north.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct GroundRule {
        pub lo: Pos,
        pub hi: Pos,
        /// They have to be foundation; else they have to be open space.
        pub solid: bool,
    }
}
state_struct! {
    /// What the first rocket brings to a new platform.
    #[derive(Clone, Debug, Default)]
    pub struct Starter {
        pub item: ItemId,
        /// Placed at the origin.
        pub hub: EntityProtoId,
        pub tiles: Vec<((i32, i32), TileId)>,
        pub items: Vec<(ItemId, u32)>,
    }
}
state_struct! {
    /// How a thruster runs at one level of its tanks.
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct ThrustPoint {
        /// Level of the emptier one, in 1/65536.
        pub level: u32,
        /// Of each fluid per tick, 1/65536 unit.
        pub usage: u64,
        /// Basis points.
        pub effectivity: u32,
    }
}
state_struct! {
    /// Lengths in 1/256 tile, power in micro-joules per tick.
    #[derive(Clone, Debug, Default)]
    pub struct CollectorProto {
        /// Centre of what it reaches, when facing north, and radius.
        pub centre: Pos,
        pub reach: u32,
        pub arms: u32,
        /// 1/65536 length unit per tick.
        pub arm_speed: u32,
        pub slots: u16,
        /// More of each per level of quality.
        pub arms_per_level: u32,
        pub arm_speed_per_level: u32,
        pub slots_per_level: u16,
        /// Always, and for each arm that is out.
        pub usage: u64,
        pub arm_usage: u64,
        pub source: EnergySource,
    }
}

state_struct! {
    #[derive(Clone, Debug)]
    pub struct SpaceProtos {
        /// Thrust is in kilonewtons as the game shows it, mass in its unit of
        /// weight: the unit of its acceleration formula.
        pub tuning: tp_space::Tuning,
        /// Chunks first. At most 64.
        pub asteroids: Vec<AsteroidProto>,
        /// By location. Property 0 is the solar power on a platform there, in
        /// 1/65536; the others are only shown.
        pub locations: Vec<LocationSpec>,
        /// By route.
        pub routes: Vec<RouteSpec>,
        /// Tiles a platform is made of, and what one weighs.
        pub foundation: BTreeMap<TileId, u32>,
        pub docks: BTreeMap<EntityProtoId, DockProto>,
        pub silos: BTreeMap<EntityProtoId, SiloProto>,
        /// Without a rule all tiles under an entity have to be foundation.
        pub ground: BTreeMap<EntityProtoId, Vec<GroundRule>>,
        pub starter: Starter,
        /// Weight a rocket lifts, in the unit of `ItemProto::weight`.
        pub rocket_lift: u64,
        /// Slots of a pod that a hub drops.
        pub pod_slots: u16,
        /// Asteroids do this part of their damage, in 1/65536, to a platform
        /// that stands still, and all of it from this speed on, in 1/2^32
        /// distance units per tick.
        pub impact_at_rest: u32,
        pub impact_full_speed: u64,
    }
}
impl Default for SpaceProtos {
    fn default() -> Self {
        SpaceProtos {
            tuning: Default::default(),
            asteroids: vec![],
            locations: vec![],
            routes: vec![],
            foundation: Default::default(),
            docks: Default::default(),
            silos: Default::default(),
            ground: Default::default(),
            starter: Default::default(),
            rocket_lift: 1_000_000,
            pod_slots: 10,
            impact_at_rest: 1 << 16,
            impact_full_speed: 0,
        }
    }
}

impl SpaceProtos {
    /// Damage in 1/65536 point from an asteroid of a kind with `health` left to
    /// what it hits, on a platform at `speed`.
    ///
    /// The game's data gives points per point of health lost in the collision,
    /// and the part of it done at rest, rising evenly to all of it at a certain
    /// speed. VERIFY: that it loses all its health at the first thing it hits;
    /// that the speed is the platform's alone, whatever its own; and the damage
    /// type, which the data does not name (hubs and silos resist "impact").
    pub fn impact(&self, kind: AsteroidKind, health: u32, speed: i64) -> u64 {
        let Some(a) = self.asteroids.get(kind.idx()) else { return 0 };
        let (rest, speed) = (self.impact_at_rest as u128, speed.unsigned_abs());
        let part = match self.impact_full_speed {
            full if speed >= full => 1 << 16,
            full => rest + (65_536u128.saturating_sub(rest)) * speed as u128 / full as u128,
        };
        (health as u128 * a.damage_per_health as u128 * part >> 16) as u64
    }
    pub fn chunk_kind(&self, c: AsteroidChunkId) -> Option<AsteroidKind> {
        self.asteroids.iter().position(|a| c.is_some() && a.chunk == c).map(|i| AsteroidKind(i as u16))
    }
    pub fn asteroid_kind(&self, e: EntityProtoId) -> Option<AsteroidKind> {
        self.asteroids.iter().position(|a| e.is_some() && a.entity == e).map(|i| AsteroidKind(i as u16))
    }
}

impl Prototypes {
    /// The most of an item one rocket carries. Zero: too heavy. The one place
    /// that knows: silos, the space crate and the capacity signal ask here.
    pub fn rocket_load(&self, item: ItemId) -> u32 {
        let Some(p) = self.items.get(item.idx()) else { return 0 };
        let lift = if p.weight > 0.0 { f2i(self.space.rocket_lift as f64 / p.weight).clamp(0, u32::MAX as i64) as u32 } else { u32::MAX };
        match self.space.silos.values().map(|s| s.slots).max() {
            Some(slots) => lift.min((slots as u32).saturating_mul(p.stack_size)),
            // No silo is known; an item without a weight has no capacity then.
            None if lift == u32::MAX => 0,
            None => lift,
        }
    }

    /// The map and its rules, without platforms. Empty if the tables do not
    /// make sense, so that nothing can be numbered wrongly.
    pub(crate) fn new_space(&self, now: Tick) -> Space {
        let p = &self.space;
        let make = || {
            let mut s = Space::new(now);
            s.set_tuning(p.tuning);
            for a in &p.asteroids {
                s.add_kind(a.kind.clone()).ok()?;
            }
            for l in &p.locations {
                s.add_location(l.clone()).ok()?;
            }
            for r in &p.routes {
                s.add_route(r.clone()).ok()?;
            }
            Some(s)
        };
        let mut s = make().unwrap_or_else(|| Space::new(now));
        if !p.locations.is_empty() {
            for (i, (_, item)) in self.items.iter().enumerate() {
                let id = ItemId(i as u16);
                s.set_item_loads(id, self.rocket_load(id), p.pod_slots as u32 * item.stack_size);
            }
        }
        s
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_impact_grows_with_speed_up_to_a_limit() {
        let mut p = SpaceProtos { impact_at_rest: 1 << 14, impact_full_speed: 1000, ..Default::default() };
        p.asteroids.push(AsteroidProto {
            chunk: AsteroidChunkId::NONE,
            item: ItemId::NONE,
            entity: EntityProtoId::NONE,
            damage: 0,
            damage_per_health: 3 << 16,
            kind: tp_space::Kind { health: 100, half: 1, pieces: vec![] },
        });
        let points = |health, speed| p.impact(AsteroidKind(0), health, speed) as f64 / 65_536.0;
        assert_eq!([0, 500, 1000, 9000].map(|v| points(100, v)), [75.0, 187.5, 300.0, 300.0]);
        // What is shot off it does no harm.
        assert_eq!(points(10, 1000), 30.0);
        assert_eq!(p.impact(AsteroidKind(1), 100, 1000), 0);
    }
}
