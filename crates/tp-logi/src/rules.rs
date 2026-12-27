//! Every behavioural constant in one table. The defaults are this mod's own
//! choices; the caller may override them with [`crate::Logi::set_tuning`].
//! All are marked VERIFY: they are to be tuned with the comparison harness,
//! and nothing else in the crate hard-codes a behaviour.
//!
//! Structural rules, also VERIFY:
//! - A charge always fills the battery.
//! - Hovering, waiting for a pad and working cost no energy; crawling on an
//!   empty battery costs none either.
//! - A docked robot keeps the energy it docked with.
//! - Logistic areas that only touch are connected.
//! - A robot may hold one follow-up task, taken while on its last leg.
//! - Storage choice: matching filter, any-quality filter, unfiltered chest that
//!   already holds the item, any other unfiltered chest; nearest within each.

use crate::Mode;
use tp_base::FX;

/// Source classes, best first. VERIFY: storage before buffer.
pub const PICK_ORDER: [Mode; 4] = [Mode::Active, Mode::Storage, Mode::Buffer, Mode::Passive];

record! {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Tuning {
        /// Assignments per network and tick, `[logistic, construction]`.
        /// VERIFY. Failed attempts are amortised (`dispatch.rs`), not capped.
        pub dispatch_per_tick: [u32; 2],
        /// A busy robot that will finish below its minimum charge has its
        /// travel estimate multiplied by this many percent (100 or more). VERIFY.
        pub low_energy_estimate: u32,
        /// Choosing where to charge: each full round of robots already claiming
        /// a port's pads counts as this many extra ticks of flight. VERIFY.
        pub charge_round_ticks: u32,
        /// A robot below its minimum charge flies on when its target is nearer
        /// than the port it would charge at. VERIFY.
        pub finish_if_nearer: bool,
        /// Ticks between course corrections towards a moving target. VERIFY.
        pub reaim_ticks: u32,
        /// A moving target is reached within this distance. VERIFY.
        pub catch_distance: u32,
    }
}

impl Default for Tuning {
    fn default() -> Self {
        Tuning {
            dispatch_per_tick: [8, 4],
            low_energy_estimate: 150,
            charge_round_ticks: 300,
            finish_if_nearer: true,
            reaim_ticks: 30,
            catch_distance: FX as u32,
        }
    }
}
