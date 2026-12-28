//! Every behavioural constant in one table. The defaults are this mod's own
//! choices; the caller may override them with [`crate::Combat::set_tuning`].
//! All are marked VERIFY: they are to be tuned with the comparison harness,
//! and nothing else in the crate hard-codes a behaviour. Numbers that belong
//! to a map or a prototype are in [`crate::Settings`] and the specs instead.
//!
//! Structural rules, also VERIFY:
//! - Pollution visit: emission of the last period, inflow, nests, trees, tiles,
//!   then diffusion of what is left.
//! - Damage: flat reduction, never below `1 / (flat - amount + 2)` once the
//!   rest would be under one point, then the percentage.
//! - A turret reconsiders its target when a shot is due and right after it: if
//!   the target is dead or out of reach it takes the one with the lowest score,
//!   which is distance plus penalties.
//! - A turret is credited with the damage of its shots, and of the fires they
//!   light, after what the victim withstands: all of it, also beyond the health
//!   that was left, and whoever it hits, enemies, walls of its own side, or trees.
//!   The same goes for what dies of it. A fire, on the ground or on a body, is that
//!   of whoever lit it, also while another feeds it, and nobody's once that turret
//!   is gone. (Recorded.)
//! - A turret does not hold fire for damage that is already on its way.
//! - Projectiles fly at constant speed; homing ones hit where the target is on
//!   arrival, others where it was (or was predicted to be) at launch.
//! - Creatures do not collide with each other or with friendly bodies; hostile
//!   blocking bodies in their way are attacked.
//! - Creatures on the march turn on military targets only; at the end of the
//!   path they take the nearest of these in sight, else the nearest target of
//!   any class but walls and gates, which are attacked when in the way only.
//! - Whoever has broken a piece of wall goes for what is armed if that is near,
//!   else for the next pieces of the wall, a stretch to either side.
//! - A raid heads up the pollution gradient from where it gathered.
//! - Nobody on the march waits for those who fight. Recorded: once the first of
//!   a raid are at a wall, all the others come up to it.
//! - Spawn weights are linear between points, zero before the first and
//!   constant after the last.

use tp_base::FX;

/// Ticks between two visits of a polluted chunk. VERIFY.
pub const PERIOD: u64 = 64;

record! {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Tuning {
        /// A nest stops absorbing once it has stored this many times its flat
        /// absorption. VERIFY.
        pub nest_hold: u32,
        /// A nest hit again within this many ticks does not call again. VERIFY.
        pub alert_ticks: u32,
        /// A nest notices a player or vehicle this near. VERIFY.
        pub nest_sight: u32,
        /// Nests this near (centres) send their creatures to the same rally
        /// point. VERIFY.
        pub gather_radius: u32,
        /// Distance between the places of a group's members, and how far each is
        /// off, along either axis. Recorded: a mixed raid of 67 is 23 tiles long
        /// and 22 wide, and the nearest neighbour is 1.6, 2.1 or 3.0 tiles away
        /// (tenth, middle, nine tenths).
        pub spacing: i32,
        pub scatter: i32,
        /// Speed of a member that is more than `lag` behind its place, in 1/256. VERIFY.
        pub catch_up: u32,
        pub lag: u32,
        /// A travelling raid below this share (1/65536) of its starting size
        /// turns back. VERIFY.
        pub retreat_share: u32,
        /// A raid that finds nothing more looks for another target if it still
        /// has this many members, at most `max_raids` times. VERIFY.
        pub regroup_min: u32,
        pub max_raids: u8,
        /// Steps a raid climbs up the pollution to choose its target chunk. VERIFY.
        pub climb: u32,
        /// How far a raider looks for something to attack. VERIFY.
        pub hunt_radius: u32,
        /// Ticks between looks for enemies on the march. VERIFY.
        pub look_ticks: u32,
        /// Every attack reaches at least this far, so whatever blocks the way
        /// can be hit.
        pub touch: u32,
        /// Whoever has broken a wall on the way of a raid goes for what is armed
        /// if it is this near; else on along the wall, so far to either side.
        pub armed_near: u32,
        pub along_wall: u32,
        /// How far inside its tiles the box of whatever blocks the way begins.
        /// A wall's, as recorded: creatures stand 0.19, 0.09 and 0 tiles before
        /// its tile, by their size.
        pub inset: i32,
        /// Paths stay within this many chunks of their target. VERIFY.
        pub path_radius: i32,
        /// Ticks a settling party gathers. VERIFY.
        pub settle_gather: u32,
        /// Distance between the buildings of a new nest site. VERIFY.
        pub site_spacing: i32,
    }
}

impl Default for Tuning {
    fn default() -> Self {
        Tuning {
            nest_hold: 20,
            alert_ticks: 60,
            nest_sight: 24 * FX as u32,
            gather_radius: 96 * FX as u32,
            spacing: 43 * FX / 16,
            scatter: 3 * FX / 4,
            catch_up: 358,
            lag: FX as u32 / 2,
            retreat_share: 65536 / 5,
            regroup_min: 5,
            max_raids: 3,
            climb: 64,
            hunt_radius: 64 * FX as u32,
            look_ticks: 16,
            touch: FX as u32 / 2,
            armed_near: 12 * FX as u32,
            along_wall: 7 * FX as u32,
            inset: 54,
            path_radius: 96,
            settle_gather: 1800,
            site_spacing: 7 * FX,
        }
    }
}
