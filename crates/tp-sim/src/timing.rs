//! Per-stage cost and activity counters. Not part of sim state.

use std::time::Instant;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Stage {
    Actions,
    Power,
    Deadlines,
    Belts,
    Wake,
    Fluids,
    Circuits,
    Trains,
    Robots,
    // --- combat ---
    Combat,
    // --- space ---
    Space,
    Statistics,
}
pub const STAGES: usize = 12;

/// Counters always run (one add per batch); clocks are read only when enabled.
#[derive(Clone, Debug, Default)]
pub struct StageTimes {
    pub enabled: bool,
    pub ns: [u64; STAGES],
    pub ticks: u64,
    /// Timer events taken off the wheel, stale ones included.
    pub events_fired: u64,
    /// Entities taken off the wake queue.
    pub woken: u64,
    /// Wheel events that came before a slowed clock reached the deadline and
    /// moved to that clock's queue.
    pub deferred: u64,
    /// Deadlines taken off clock queues, stale ones included.
    pub popped: u64,
    // --- circuits ---
    /// Emitters looked at, and networks, combinators and readers evaluated.
    pub sampled: u64,
    pub evaluated: u64,
    // --- combat ---
    /// Chunks, timers, groups, creatures and turrets the combat stage visited.
    pub combat: u64,
    // --- space ---
    /// Ticks on which the space stage had anything to do.
    pub space_ticks: u64,
}

impl StageTimes {
    pub fn reset(&mut self) {
        *self = StageTimes { enabled: self.enabled, ..Default::default() };
    }
    #[inline]
    pub(crate) fn start(&self) -> Option<Instant> {
        self.enabled.then(Instant::now)
    }
    #[inline]
    pub(crate) fn stop(&mut self, stage: Stage, from: Option<Instant>) {
        if let Some(t) = from {
            self.ns[stage as usize] += t.elapsed().as_nanos() as u64;
        }
    }
}
