//! Every behavioural constant that is a choice of ours, in one place.
//!
//! "Measured" entries follow recorded ticks of the real game; tests in
//! `tp-import/tests/machines.rs` hold the crate to such recordings. "VERIFY"
//! entries are guesses that no recording has settled yet. Nothing else in the
//! crate may hard-code such a number. Machine speeds, reaches, sizes and
//! energies are not here: they come from prototypes at run time.

/// Measured: a hand arrives as soon as no more than this many ticks' movement
/// is left. A half turn at 1/50 turn a tick takes 24 ticks, at 1/25 it takes 12,
/// and hands jump to items up to two steps away.
pub const ARRIVE: u32 = 2;
/// How far short of its pickup point the hand of a newly built arm stands, in 1/65536
/// tile: 77/256 of one, recorded for four kinds, and reached out at once. It is 0.3 in
/// truth, where rounding decides; this way only the long-handed one is a tick late.
pub const NEW_ARM_SHORT: i32 = 19_712;

/// Measured on four cases: an outlet fills a crafting machine to a stack and this
/// many of the largest hands on top.
pub const OUTLET_HANDS: u32 = 4;
/// Measured: lane (0 left, 1 right) that gets an item dropped exactly on a
/// belt's centre line. Otherwise the side the drop point lies on decides.
pub const CENTRE_DROP_LANE: usize = 1;
/// Measured: an arm looks at the lane nearer to its base first, whatever is on
/// the other.
pub const NEAR_LANE_FIRST: bool = true;
/// Measured: on its way back an arm goes after items as soon as its hand is this
/// near the pickup point, in units. Hands 158 away did, hands 170 away did not
/// (a bulk arm and a plain one, tick by tick).
/// VERIFY: that it is a distance and not a number of ticks' movement.
pub const HUNT_FROM: i32 = 164;
/// Measured, for reading exports: how high the hand is drawn half way through a
/// swing, in units.
pub const ARM_LIFT: i32 = 140;
/// Measured: a partly filled hand leaves the belt this many ticks after its last
/// pickup if it has nothing to go after (62 of 62 such swings).
pub const FILL_WAIT: u64 = 21;
/// How close to each other two items cannot lie, in units: the game's item is
/// 0.28 of a tile wide. One 60 away was in the way of the next, one 100 was not.
pub const ITEM_WIDTH: i32 = 72;
/// Measured: a machine that wants any of an item is brought a whole hand of it,
/// even if that exceeds the stock it aims for. Storage never overfills.
pub const OVERFILL_MACHINES: bool = true;
/// Measured on the eight fuelled furnaces of the reference save: fuel items
/// automation keeps in a burner.
pub const FUEL_TARGET: u32 = 5;
/// Measured: science packs of each kind automation keeps in a lab (540 pickups
/// for labs that held none or one, none for more).
pub const LAB_TARGET: u32 = 2;
/// Measured: a drill mines the same tile this many cycles in a row, then moves
/// on, whatever is left there (401 ticks between changes of a drill with
/// 40-tick cycles, and the like). VERIFY: which tile comes next; here the next
/// one row by row.
pub const DRILL_STAY: u8 = 10;
/// VERIFY: an input loader takes items this close to its end, in units.
pub const LOADER_REACH: i32 = 0;
/// Most wires a newly built pole makes by itself, and as many as a pole may
/// have before new ones leave it out. By hand it may be given more.
pub const AUTO_WIRES: usize = 5;
/// VERIFY: distance of a lane from its belt's centre line, in units. Display
/// only; it matches the measured curve lengths.
pub const LANE_OFFSET: i32 = 60;

/// Measured on all 85 worn wells of the reference save: an infinite ore never
/// falls below what it began with divided by this, rounded down, nor below its
/// kind's minimum. 63 stood at the one, 11 at the other, 11 above, none below.
pub const WELL_FLOOR: u32 = 5;

/// Sorting puts the better ones of an item after the plain ones. Measured.
pub const SORT_BEST_LAST: bool = true;

// --- fluids ---

/// Measured on 34 full pumpjacks, all between 500 and 507 of 1000: an extractor
/// stops once its box is filled to one part in this many.
pub const EXTRACT_STOP: u64 = 2;
/// VERIFY: part of an ore's stated fluid amount that one mining cycle uses.
pub const MINING_FLUID_SHARE: u64 = 10;
/// Least volume of a machine's opening that faces another machine's, 1/65536
/// unit. One on a pipe adds nothing to it.
pub const PORT_VOLUME: u64 = 10 << 16;
/// Measured on the fluid stocks of the reference save: crafts' worth of a fluid
/// product, bonus included, that a crafter can hold if its fluid box is not
/// larger. A finished craft that does not fit waits in the machine.
pub const FLUID_OUTPUT_CRAFTS: u64 = 3;
/// Measured on 2,241 of 2,386 boxes of the reference save: crafts' worth of a
/// fluid ingredient that fit into a crafter's box. The others are larger: by the
/// recipe's own factor, or because the box is.
pub const FLUID_INPUT_CRAFTS: u64 = 4;
/// VERIFY: where an offshore pump draws if its prototype does not say, from its
/// centre when facing north.
pub const OFFSHORE_INTAKE: tp_base::Pos = tp_base::Pos::new(0, -tp_base::FX);
/// VERIFY: better pumps move more.
pub const QUALITY_SCALES_PUMPS: bool = true;
/// VERIFY: better boilers, generators and reactors do more per tick.
pub const QUALITY_SCALES_HEAT: bool = true;
/// VERIFY: a reactor's bonus counts only neighbours that burn at the moment.
pub const REACTOR_NEIGHBOURS_MUST_BURN: bool = true;
/// VERIFY: degrees of difference at which a heat connection carries the most it
/// can. The limit for a stable graph is usually lower.
pub const HEAT_FULL_GRADIENT: u64 = 1;
/// VERIFY: temperature of newly built heat buffers, hundredths of a degree.
pub const AMBIENT_TEMP: u32 = 1500;

// --- space ---
/// Thrust from burning one unit of each fluid per tick at full effectivity.
/// With it a thruster's rated numbers give the thrust the game shows.
pub const THRUST_PER_UNIT: u64 = 100_000;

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

/// Cost only, not behaviour that a trace could show: arrivals nearer than this
/// many ticks use the timing wheel, later ones a lane waiter.
pub const ARRIVAL_TIMER: u32 = 16;

// --- trees ---
/// Measured: a tree that suffers loses leaves one time in this many, else it
/// turns greyer by a step.
pub const TREE_LEAVES: u32 = 5;
/// Measured: grey steps after which only leaves are left to lose.
pub const TREE_GREY: u8 = 15;
/// Measured in the forests of a factory that ran for days: how grey a tree is
/// when nothing harms it any more, by the leaf stages it has left. With three
/// left it goes on. About half of all trees are of the first sort; what tells
/// them apart does not show from outside.
pub const TREE_SPENT: [[u8; 3]; 2] = [[0, 3, 11], [3, 9, 13]];
/// Trees that have lost leaves in air this dirty were all spent there, in
/// [`tp_combat::POLLUTION`]. For exports that do not tell how grey a tree is.
pub const TREE_SPENT_AIR: u64 = 100 * tp_combat::POLLUTION;
// --- copied settings ---
/// Measured: a machine's recipe copied to a chest asks for what so many seconds of its work take. A recipe can have a number of its own
/// (`RecipeProto::order_seconds`).
pub const ORDER_SECONDS: f64 = 30.0;
