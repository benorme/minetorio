//! Every tunable number of the crate.

/// Penalties are in tiles of extra distance, times in ticks.
///
/// VERIFY: the defaults are placeholders chosen for this crate. The caller
/// fills the penalties from the player's own exported data, and the times and
/// rules marked in the field docs should be checked with the comparison
/// harness.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Tuning {
    /// Passing a stop that is not the destination.
    pub pass_stop: u32,
    /// A signal held shut by the circuit network.
    pub circuit_signal: u32,
    /// Another train in the section, by what it is doing.
    pub train_manual: u32,
    pub train_at_stop: u32,
    pub train_arriving_stop: u32,
    pub train_arriving_signal: u32,
    pub train_at_signal: u32,
    /// Added for every tick that train has waited, in 1/65536 tile.
    pub train_at_signal_per_tick_q16: u32,
    pub train_no_path: u32,
    pub train_no_schedule: u32,
    /// A train held at a signal looks for a better way this often.
    pub signal_repath_ticks: u32,
    /// No search is started in a tick once this many nodes were expanded in
    /// it; the rest queue in order. Spreads the load when many trains leave at
    /// once, by work and not by count.
    pub nodes_per_tick: u32,
    /// Multiplies every braking force (researched bonus), Q16.
    pub braking_q16: u32,
}

impl Default for Tuning {
    fn default() -> Tuning {
        Tuning {
            pass_stop: 1500,
            circuit_signal: 800,
            train_manual: 3000,
            train_at_stop: 400,
            train_arriving_stop: 120,
            train_arriving_signal: 120,
            train_at_signal: 120,
            train_at_signal_per_tick_q16: 1 << 13,
            train_no_path: 800,
            train_no_schedule: 3000,
            signal_repath_ticks: 600,
            nodes_per_tick: 10_000,
            braking_q16: 1 << 16,
        }
    }
}

impl Tuning {
    pub(crate) fn fields(&self) -> [u32; 13] {
        [
            self.pass_stop,
            self.circuit_signal,
            self.train_manual,
            self.train_at_stop,
            self.train_arriving_stop,
            self.train_arriving_signal,
            self.train_at_signal,
            self.train_at_signal_per_tick_q16,
            self.train_no_path,
            self.train_no_schedule,
            self.signal_repath_ticks,
            self.nodes_per_tick,
            self.braking_q16,
        ]
    }

    pub(crate) fn from_fields(f: [u32; 13]) -> Tuning {
        Tuning {
            pass_stop: f[0],
            circuit_signal: f[1],
            train_manual: f[2],
            train_at_stop: f[3],
            train_arriving_stop: f[4],
            train_arriving_signal: f[5],
            train_at_signal: f[6],
            train_at_signal_per_tick_q16: f[7],
            train_no_path: f[8],
            train_no_schedule: f[9],
            signal_repath_ticks: f[10],
            nodes_per_tick: f[11],
            braking_q16: f[12],
        }
    }
}
