//! Every behavioural constant in one table. The defaults are this mod's own
//! choices; the caller may override them with [`crate::Logi::set_tuning`].
//! All are marked VERIFY: they are to be tuned with the comparison harness,
//! and nothing else in the crate hard-codes a behaviour.
//!
//! Structural rules, also VERIFY:
//! - A charge always fills the battery.
//! - Hovering and working cost no energy; crawling on an empty battery costs
//!   none either. Waiting for a pad or a door costs what a robot uses anyway.
//! - A docked robot keeps the energy it docked with.
//! - Logistic areas that only touch are connected.
//! - Work goes to robots that have none, wherever they are: at home, on their way
//!   there or to charge. One that has a pad, or waits for one, fills up first.
//!   Of those nearer than the nearest port with a robot the one that is out
//!   longest goes, else one of that port (measured: all 93 clear choices). With
//!   nobody at home the nearest goes (measured), and one at the pads counts as
//!   300 ticks further away (the original's figure lies between 270 and 310).
//! - Storage choice: matching filter, any-quality filter, unfiltered chest that
//!   already holds the item, any other unfiltered chest; nearest within each.

use crate::Mode;
use tp_base::{form, FX};

/// Source classes, best first. VERIFY: storage before buffer.
pub const PICK_ORDER: [Mode; 4] = [Mode::Active, Mode::Storage, Mode::Buffer, Mode::Passive];

record! {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Tuning {
        /// Assignments per network and tick, `[logistic, construction]`.
        /// VERIFY. Failed attempts are amortised (`dispatch.rs`), not capped.
        pub dispatch_per_tick: [u32; 2],
        /// A robot below its minimum charge counts as this many percent (100 or
        /// more) as far away, when the nearest is looked for. VERIFY.
        pub low_energy_estimate: u32,
        /// Choosing where to charge: each full round of robots already claiming
        /// a port's pads counts as this many extra ticks of flight. VERIFY.
        pub charge_round_ticks: u32,
        /// A robot below its minimum charge flies on when its target is nearer
        /// than the port it would charge at. Not in the original: one turned
        /// back two tiles before the chest.
        pub finish_if_nearer: bool [was bool, before form::DOORS, |_| false],
        /// Ticks between course corrections towards a moving target. VERIFY.
        pub reaim_ticks: u32,
        /// A moving target is reached within this distance. VERIFY.
        pub catch_distance: u32,
        /// Measured in the original: the door of a roboport takes this long to
        /// open, and to close,
        pub door_ticks: u32 [since form::DOORS, else 17],
        /// stays open this long after the last robot asked for it,
        pub door_stays: u32 [since form::DOORS, else 15],
        /// and a robot takes this long to rise out of it, or to sink in.
        pub rise_ticks: u32 [since form::DOORS, else 17],
    }
}

impl Default for Tuning {
    fn default() -> Self {
        Tuning {
            dispatch_per_tick: [8, 4],
            low_energy_estimate: 150,
            charge_round_ticks: 300,
            finish_if_nearer: false,
            reaim_ticks: 30,
            catch_distance: FX as u32,
            door_ticks: 17,
            door_stays: 15,
            rise_ticks: 17,
        }
    }
}
