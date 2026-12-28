//! What the caller describes once: bodies, attacks, creatures, nests, turrets,
//! and the settings of the map.

use crate::snap::Field;
use tp_base::{dense_id, Hasher64, Pos, Reader, SnapError, Writer};

/// One point of health or damage.
pub const HP: u64 = 1 << 16;
/// One unit of pollution.
pub const POLLUTION: u64 = 1 << 32;
/// A ratio of one, in 1/65536.
pub const ONE: u32 = 1 << 16;
/// Clock units per tick at full satisfaction (Q20).
pub const CLOCK_ONE: u64 = 1 << 20;
/// The evolution value 1.0 (Q48); also the scale of the evolution factors.
pub const EVOLUTION_ONE: u64 = 1 << 48;

/// Target classes, one bit each. A body has one; an attack has a mask.
pub mod class {
    pub const CREATURE: u8 = 1;
    /// Turrets, players, vehicles: what creatures turn on while marching.
    pub const MILITARY: u8 = 2;
    pub const STRUCTURE: u8 = 4;
    pub const NEST: u8 = 8;
    /// Walls and gates. Nobody goes for one, but whoever finds one in the way attacks it.
    pub const BARRIER: u8 = 16;
    pub const ALL: u8 = 31;
    /// How many there are.
    pub const COUNT: u8 = 5;
}

macro_rules! spec_id {
    ($($name:ident)*) => {$(
        dense_id!($name, u16);
        impl Field for $name {
            fn put(&self, w: &mut Writer) {
                w.u16(self.0)
            }
            fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
                Ok($name(r.u16()?))
            }
            fn feed(&self, h: &mut Hasher64) {
                h.u32(self.0 as u32)
            }
        }
    )*};
}
spec_id!(BodySpecId ShotSpecId PatchSpecId AmmoSpecId TurretSpecId CreatureSpecId NestSpecId);

record! {
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct Resist {
        pub kind: u8,
        /// Taken off first, in [`HP`].
        pub flat: u64,
        /// Share of the rest that goes through, in 1/65536.
        pub pass: u32,
    }
}

record! {
    /// Anything that can be hit.
    #[derive(Clone, Debug, Default)]
    pub struct BodySpec {
        /// In [`HP`].
        pub health: u64,
        /// Healed per tick.
        pub heal: u64,
        /// Half extents in position units.
        pub half: Pos,
        /// One bit of [`class`].
        pub class: u8,
        /// Stands in the way of hostile creatures.
        pub blocks: bool,
        /// For priority lists of turrets.
        pub group: u16,
        /// What death leaves behind; handed back in [`crate::Effect::Died`].
        pub leaves: u32,
        /// Ticks a gate takes to open or close; zero: not a gate.
        pub gate_ticks: u32,
        /// Ticks a gate stays open after the last approach.
        pub gate_hold: u32,
        pub resists: Vec<Resist>,
    }
}

int_enum! {
    /// Between which points of attacker and target a range is measured.
    pub enum RangeMode {
        Centres = 0,
        CentreToBox = 1,
        BoxToBox = 2,
    }
}

record! {
    #[derive(Clone, Copy, Debug)]
    pub struct Attack {
        /// Bonus category.
        pub category: u8,
        /// Position units.
        pub range: u32,
        /// Between centres.
        pub min_range: u32,
        /// [`RangeMode`] as a number.
        pub mode: u8,
        /// Bits of [`class`].
        pub mask: u8,
        /// Between shots, in clock units ([`CLOCK_ONE`] per tick).
        pub cooldown: u64,
        /// Creatures: each cooldown is off by up to this share, in 1/65536.
        pub deviation: u32,
        /// Creatures: ticks from standing still to the first hit.
        pub warmup: u32,
        /// Damage multiplier in 1/65536.
        pub power: u32,
        /// Turrets: arc in 1/65536 turn around the direction they were built in.
        pub arc: u32,
        /// Added to the distance of a target in the choice, in position units:
        /// times its share of health, times its share of a half turn away, and
        /// if it is burning.
        pub health_penalty: i32,
        pub turn_penalty: i32,
        pub fire_penalty: i32,
        /// Unused by turrets that need ammunition.
        pub shot: ShotSpecId,
    }
}

impl Default for Attack {
    fn default() -> Self {
        Attack {
            category: 0,
            range: 0,
            min_range: 0,
            mode: RangeMode::BoxToBox as u8,
            mask: class::ALL,
            cooldown: 60 * CLOCK_ONE,
            deviation: 0,
            warmup: 0,
            power: ONE,
            arc: ONE,
            health_penalty: 0,
            turn_penalty: 0,
            fire_penalty: 0,
            shot: ShotSpecId::NONE,
        }
    }
}

record! {
    #[derive(Clone, Copy, Debug, Default)]
    pub struct Hit {
        /// Damage type.
        pub kind: u8,
        /// In [`HP`].
        pub amount: u64,
        /// Zero: only the target. Otherwise all within, measured to their boxes.
        pub radius: u32,
        /// An area hit spares nobody.
        pub reckless: bool,
    }
}

record! {
    #[derive(Clone, Debug, Default)]
    pub struct ShotSpec {
        /// 1/256 position units per tick; zero: arrives at once.
        pub speed: u32,
        pub homing: bool,
        /// Aims where the target will be.
        pub lead: bool,
        /// Not zero: also hits all enemies along a line of this length...
        pub line: u32,
        /// ...within this distance of it.
        pub width: u32,
        pub hits: Vec<Hit>,
        /// Left on the ground.
        pub patch: PatchSpecId,
        /// Sticks to everything it hits.
        pub sticker: PatchSpecId,
        /// One of [`look`], for whoever draws it.
        pub look: u8,
    }
}

/// What a shot is to look like. Means nothing here.
pub mod look {
    /// A bite or a blow: nothing flies.
    pub const NONE: u8 = 0;
    pub const BULLET: u8 = 1;
    /// A ray of light.
    pub const RAY: u8 = 2;
    pub const LIGHTNING: u8 = 3;
    /// Acid.
    pub const SPIT: u8 = 4;
    pub const FLAME: u8 = 5;
    pub const SHELL: u8 = 6;
    pub const ROCKET: u8 = 7;
}

record! {
    /// Fire or acid that goes on hurting, on the ground or on a body. A second
    /// one in the same tile or on the same body renews the first.
    #[derive(Clone, Copy, Debug, Default)]
    pub struct PatchSpec {
        pub hit: Hit,
        /// Ticks between pulses.
        pub interval: u32,
        pub pulses: u32,
    }
}

record! {
    /// Ammunition, or a fluid used as such.
    #[derive(Clone, Copy, Debug)]
    pub struct AmmoSpec {
        pub category: u8,
        pub shot: ShotSpecId,
        /// Damage and cooldown multipliers in 1/65536.
        pub power: u32,
        pub cooldown: u32,
    }
}

int_enum! {
    pub enum Supply {
        /// Shoots for nothing (hostile turrets).
        Free = 0,
        /// Rounds given with [`crate::Combat::give_rounds`]: magazines or a fluid.
        Rounds = 1,
        /// Draws power while it has a target.
        Power = 2,
    }
}

record! {
    #[derive(Clone, Copy, Debug)]
    pub struct TurretSpec {
        pub body: BodySpecId,
        pub attack: Attack,
        /// [`Supply`] as a number.
        pub supply: u8,
        /// Asks for more when this many rounds are left.
        pub low: u32,
        /// Microjoules per shot.
        pub energy: u64,
        /// Ticks to unfold, and how long it stays unfolded after a shot.
        pub prepare: u32,
        pub stay: u32,
        /// 1/65536 turns per tick; zero: instantly.
        pub turn: u32,
    }
}

record! {
    /// Something to choose by weight, which depends on the evolution.
    #[derive(Clone, Debug)]
    pub struct Choice {
        /// A turret instead of a nest; only for what settlers build.
        pub turret: bool,
        pub spec: u16,
        /// `[evolution, weight]` in 1/65536, by rising evolution.
        pub weights: Vec<[u32; 2]>,
    }
}

record! {
    #[derive(Clone, Debug)]
    pub struct CreatureSpec {
        pub body: BodySpecId,
        pub attack: Attack,
        /// 1/256 position units per tick.
        pub speed: u32,
        pub vision: u32,
        /// Pollution a nest pays to send it, in [`POLLUTION`].
        pub cost: u64,
        /// Gives up a chase after this long and this far.
        pub pursue_ticks: u32,
        pub pursue_dist: u32,
        /// What it may turn into when it settles.
        pub builds: Vec<Choice>,
    }
}

record! {
    #[derive(Clone, Debug)]
    pub struct NestSpec {
        pub body: BodySpecId,
        /// Absorbed per visit ([`crate::PERIOD`] ticks): this much...
        pub absorb: u64,
        /// ...and this share of what is there, in 1/65536.
        pub absorb_share: u32,
        /// Creatures it keeps around it.
        pub capacity: u32,
        /// Ticks between two spawns at evolution zero and one.
        pub cooldown: [u32; 2],
        /// Creatures appear this far from its edge.
        pub radius: u32,
        pub units: Vec<Choice>,
    }
}

record! {
    /// Settings of the map. Pollution amounts in [`POLLUTION`].
    #[derive(Clone, Copy, Debug, Default)]
    pub struct Settings {
        /// Share passed on per visit, in 1/65536, if there is this much.
        pub diffusion: u32,
        pub min_to_diffuse: u64,
        /// Trees suffer from this much on, see [`tree_suffers`]. Each time takes
        /// `tree_restores` out of the air.
        pub tree_min: u64,
        pub tree_restores: u64,
        /// In [`EVOLUTION_ONE`]: per tick, per unit of pollution produced, per
        /// nest destroyed. Each is scaled by the square of what is left to one.
        pub evolve_time: u64,
        pub evolve_pollution: u64,
        pub evolve_nest: u64,
        /// Raids: ticks of gathering, from and to; largest size; how many may
        /// gather at once.
        pub gather: [u32; 2],
        pub group_max: u32,
        pub gathering_max: u32,
        /// Expansion: ticks between parties, from and to; the upper end falls
        /// to the lower as evolution rises. Zero: none.
        pub expand: [u32; 2],
        /// Party size at evolution zero and one.
        pub settlers: [u32; 2],
        /// Distance in chunks from the nest it starts at, from and to.
        pub expand_dist: [i32; 2],
        /// A chunk's score rises with player structures and nests within
        /// `[structures, nests]` chunks; the lowest is taken.
        pub influence: [i32; 2],
        pub influence_weight: [u32; 2],
    }
}
