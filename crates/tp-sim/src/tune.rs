//! Every behavioural constant that is a choice of ours, in one place.
//!
//! VERIFY: all of these are to be tuned against recorded traces. Nothing else
//! in the crate may hard-code such a number. Machine speeds, reaches, sizes and
//! energies are not here: they come from prototypes at run time.

/// VERIFY: half the length of lane an arm can pick from, around the pickup
/// point, in units.
pub const PICKUP_REACH: i32 = 48;
/// VERIFY: lane (0 left, 1 right) that gets an item dropped exactly on a
/// belt's centre line. Otherwise the side the drop point lies on decides.
pub const CENTRE_DROP_LANE: usize = 1;
/// VERIFY: an arm looks at the lane nearer to its base first.
pub const NEAR_LANE_FIRST: bool = true;
/// VERIFY: ticks a partly filled hand waits for the next item from a belt,
/// counted from the last pickup.
pub const FILL_WAIT: u64 = 10;
/// VERIFY: a machine that wants any of an item is brought a whole hand of it,
/// even if that exceeds the stock it aims for. Storage never overfills.
pub const OVERFILL_MACHINES: bool = true;
/// VERIFY: fuel items automation keeps in a burner.
pub const FUEL_TARGET: u32 = 5;
/// VERIFY: science packs of each kind automation keeps in a lab.
pub const LAB_TARGET: u32 = 2;
/// VERIFY: a half-turn swing goes clockwise from pickup to drop.
pub const HALF_TURN_CLOCKWISE: bool = true;
/// VERIFY: an input loader takes items this close to its end, in units.
pub const LOADER_REACH: i32 = 0;
/// VERIFY: most wires a newly built pole makes by itself.
pub const AUTO_WIRES: usize = 5;
/// VERIFY: distance of a lane from its belt's centre line, in units. Display
/// only; it matches the measured curve lengths.
pub const LANE_OFFSET: i32 = 60;

// --- circuits ---
/// VERIFY: wire reach of entities that are neither poles nor circuit devices,
/// for wires made by a player, in units.
pub const CIRCUIT_REACH: i32 = 9 * tp_base::FX;
/// VERIFY: an arm whose condition fails still delivers what it holds and
/// swings back; otherwise it stops at either end of its swing. (Machines
/// freeze in mid-craft; that is measured.)
pub const STOPPED_ARM_DELIVERS: bool = true;
/// VERIFY: lamps without a condition shine while sunlight is at most this much
/// of full, in 1/2^32.
pub const LAMP_LIGHT: u64 = 1 << 31;
/// VERIFY: weight one rocket lifts, for the rocket capacity signal.
pub const ROCKET_LIFT: f64 = 1_000_000.0;

/// Cost only, not behaviour that a trace could show: arrivals nearer than this
/// many ticks use the timing wheel, later ones a lane waiter.
pub const ARRIVAL_TIMER: u32 = 16;
