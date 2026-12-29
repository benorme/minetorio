package dev.throughput.nat;

import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

/**
 * Mirror of {@code crates/tp-ffi/src/layout.rs}; see there for the formats. A
 * Rust test compares every constant here with that file.
 */
public final class Layout {
	private Layout() {
	}

	public static final ValueLayout.OfShort U16 = ValueLayout.JAVA_SHORT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);
	public static final ValueLayout.OfInt I32 = ValueLayout.JAVA_INT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);
	public static final ValueLayout.OfLong I64 = ValueLayout.JAVA_LONG_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);

	/** Fixed-point units per tile. */
	public static final int FX = 256;
	/** Tiles per sim chunk edge. */
	public static final int CHUNK = 32;

	public static final int ABI_VERSION = 81;

	public static final int E_SMALL = -2;
	public static final int E_NOT_FOUND = -3;
	public static final int E_POISONED = -6;
	public static final int E_STOPPED = -7;

	public static final int FRAME_HEADER = 72;
	public static final int SECTION = 160;
	public static final int KINDS = 12;
	public static final int KIND_ITEMS = 0;
	public static final int KIND_ARMS = 1;
	public static final int KIND_ANIMS = 2;
	public static final int KIND_ROBOTS = 3;
	public static final int KIND_CARRIAGES = 4;
	public static final int KIND_SIGNALS = 5;
	public static final int KIND_STALLS = 6;
	public static final int KIND_CREATURES = 7;
	public static final int KIND_SHOTS = 8;
	public static final int KIND_BEAMS = 9;
	public static final int KIND_ASTEROIDS = 10;
	public static final int KIND_EFFECTS = 11;
	public static final int SECTION_MOVES = 65535;
	public static final int SECTION_HAS_ITEMS = 65536;
	public static final int BELT_ITEM = 16;
	public static final int BELT_ITEM_Y = 5;
	public static final int ARM = 24;
	public static final int ANIM = 8;
	public static final int ROBOT = 32;
	public static final int ROBOT_LOGISTIC = 0;
	public static final int ROBOT_CONSTRUCTION = 1;
	public static final int ROBOT_FLYING = 2;
	public static final int ROBOT_TO_CHARGE = 3;
	public static final int ROBOT_WAITING = 4;
	public static final int ROBOT_TO_PAD = 5;
	public static final int ROBOT_CHARGING = 6;
	public static final int ROBOT_TO_DOCK = 7;
	public static final int ROBOT_HOVERING = 8;
	public static final int ROBOT_STUCK = 9;
	public static final int ROBOT_WORKING = 10;
	public static final int CARRIAGE = 36;
	public static final int SIGNAL = 8;
	public static final int SIGNAL_CLOSED = 0;
	public static final int SIGNAL_SHUT = 1;
	public static final int SIGNAL_RESERVED = 2;
	public static final int SIGNAL_PARTIAL = 3;
	public static final int SIGNAL_OPEN = 4;
	public static final int STALL = 8;
	public static final int STALL_TICKS = 30;
	public static final int CREATURE = 28;
	public static final int CREATURE_REST = 0;
	public static final int CREATURE_MARCH = 1;
	public static final int CREATURE_CHASE = 2;
	public static final int CREATURE_STRIKE = 3;
	public static final int CREATURE_HALT = 4;
	public static final int CREATURE_RETURN = 5;
	public static final int HEAL_TICKS = 30;
	public static final int SHOT = 32;
	public static final int BEAM = 24;
	public static final int BEAM_TICKS = 15;
	public static final int NO_ITEM = 0xFFFF;
	public static final int MAX_NEAR = 16;

	public static final int TILE_NONE = 0xFFFF;
	public static final int ENTITY = 18;
	public static final int PLANNED = 23;
	public static final int SHAPE_BELT_LEFT = 1;
	public static final int SHAPE_BELT_RIGHT = 2;
	public static final int SHAPE_ENTRY = 3;
	public static final int SHAPE_EXIT = 4;
	public static final int SHAPE_NORTH = 1;
	public static final int SHAPE_EAST = 2;
	public static final int SHAPE_SOUTH = 4;
	public static final int SHAPE_WEST = 8;
	/** A cliff's shape is 1 to this many for the way it runs, see {@code layout.rs}; 0 is not known. */
	public static final int SHAPE_CLIFF_WAYS = 20;
	/** Added to it where no other cliff carries on, on the side it comes from or goes to. */
	public static final int SHAPE_CLIFF_LOOSE_FROM = 32;
	public static final int SHAPE_CLIFF_LOOSE_TO = 64;
	public static final int SHAPE_STOPPED = 0x8000;
	public static final int ORE = 8;
	public static final int WIRE = 28;
	public static final int WIRE_COPPER = 0;
	public static final int WIRE_RED = 1;
	public static final int WIRE_GREEN = 2;
	public static final int WIRING_HEADER = 12;
	public static final int WIRING_PLACE = 20;
	/** Never a wire between these two. */
	public static final int WIRING_NO = 0;
	/** None, and it would be too long. */
	public static final int WIRING_FAR = 1;
	/** None yet: a click lays it. */
	public static final int WIRING_FREE = 2;
	/** There is one: a click cuts it. */
	public static final int WIRING_THERE = 3;
	public static final int RAIL = 24;
	public static final int RAIL_STRAIGHT = 0;
	public static final int RAIL_SLANT = 1;
	public static final int RAIL_CURVE_A = 2;
	public static final int RAIL_CURVE_B = 3;
	public static final int RAIL_RAMP = 4;
	public static final int RAIL_OTHER = 5;
	public static final int COLOUR = 8;

	public static final int DETAIL_HEAD = 60;
	public static final int INVENTORY = 6;
	public static final int SLOT = 10;
	public static final int INV_SETTINGS = 1;
	public static final int INV_READ_ONLY = 2;
	public static final int INV_FILTERS = 4;

	public static final int CLASS_INERT = 0;
	public static final int CLASS_CHEST = 1;
	public static final int CLASS_CRAFTER = 2;
	public static final int CLASS_BELT = 3;
	public static final int CLASS_LOADER = 4;
	public static final int CLASS_INSERTER = 5;
	public static final int CLASS_DRILL = 6;
	public static final int CLASS_LAB = 7;
	public static final int CLASS_POLE = 8;
	public static final int CLASS_SOURCE = 9;
	public static final int CLASS_DEVICE = 10;
	public static final int CLASS_PIPE = 11;
	public static final int CLASS_PUMP = 12;
	public static final int CLASS_BOILER = 13;
	public static final int CLASS_GENERATOR = 14;
	public static final int CLASS_REACTOR = 15;
	public static final int CLASS_ROBOPORT = 16;
	public static final int CLASS_TRACK = 17;
	public static final int CLASS_RAIL_SIGNAL = 18;
	public static final int CLASS_TRAIN_STOP = 19;
	public static final int CLASS_STOCK = 20;
	public static final int CLASS_BEACON = 21;
	public static final int CLASS_TURRET = 22;
	public static final int CLASS_WALL = 23;
	public static final int CLASS_GATE = 24;
	public static final int CLASS_RADAR = 25;
	public static final int CLASS_NEST = 26;
	public static final int CLASS_TREE = 27;
	public static final int CLASS_CARGO_BAY = 30;
	public static final int CLASS_THRUSTER = 31;
	public static final int CLASS_COLLECTOR = 32;

	public static final int STATUS_NONE = 0;
	public static final int STATUS_WORKING = 1;
	public static final int STATUS_LOW_POWER = 2;
	public static final int STATUS_NO_POWER = 3;
	public static final int STATUS_NO_FUEL = 4;
	public static final int STATUS_NO_TASK = 5;
	public static final int STATUS_WAIT_INPUT = 6;
	public static final int STATUS_WAIT_OUTPUT = 7;

	public static final int STATE_NO_RECIPE = 0;
	public static final int STATE_WAITING = 1;
	public static final int STATE_WORKING = 2;
	public static final int STATE_OUTPUT_FULL = 3;
	public static final int STATE_NO_FUEL = 4;
	public static final int DRILL_NO_ORE = 0;
	public static final int DRILL_MINING = 1;
	public static final int DRILL_OUTPUT_FULL = 2;
	public static final int DRILL_NO_FUEL = 3;
	public static final int DRILL_NO_FLUID = 4;
	public static final int BOILER_NO_INPUT = 0;
	public static final int BOILER_WORKING = 1;
	public static final int BOILER_OUTPUT_FULL = 2;
	public static final int BOILER_NO_HEAT = 3;
	public static final int LAB_NO_RESEARCH = 0;
	public static final int LAB_WAIT_PACKS = 1;
	public static final int LAB_WORKING = 2;
	public static final int ARM_TO_PICKUP = 0;
	public static final int ARM_AT_PICKUP = 1;
	public static final int ARM_TO_DROP = 2;
	public static final int ARM_AT_DROP = 3;

	public static final int ENERGY_VOID = 0;
	public static final int ENERGY_ELECTRIC = 1;
	public static final int ENERGY_BURNER = 2;
	public static final int ENERGY_HEAT = 3;
	public static final int ENERGY_FLUID = 4;

	public static final int FACT = 12;
	public static final int UNIT_COUNT = 0;
	public static final int UNIT_FRACTION = 1;
	public static final int UNIT_MICROJOULE = 2;
	public static final int UNIT_POWER = 3;
	public static final int UNIT_TICKS = 4;
	public static final int UNIT_POSITION = 5;
	public static final int UNIT_FLUID_AMOUNT = 6;
	public static final int UNIT_ITEM = 7;
	public static final int UNIT_FLUID = 8;
	public static final int UNIT_ENTITY = 9;
	public static final int UNIT_RESOURCE = 10;
	public static final int UNIT_TECH = 11;
	public static final int UNIT_NETWORK = 12;
	public static final int UNIT_TEMPERATURE = 13;
	public static final int UNIT_DAMAGE = 14;

	public static final int FACT_PICKUP_ENTITY = 1;
	public static final int FACT_PICKUP_X = 2;
	public static final int FACT_PICKUP_Z = 3;
	public static final int FACT_DROP_ENTITY = 4;
	public static final int FACT_DROP_X = 5;
	public static final int FACT_DROP_Z = 6;
	public static final int FACT_HAND_SIZE = 7;
	public static final int FACT_SWING_TICKS = 8;
	public static final int FACT_ORE = 9;
	public static final int FACT_ORE_LEFT = 10;
	public static final int FACT_RESEARCH = 11;
	public static final int FACT_RESEARCH_PROGRESS = 12;
	public static final int FACT_BELT_ITEMS = 13;
	public static final int FACT_BELT_SPEED = 14;
	public static final int FACT_FUEL_ENERGY = 15;
	public static final int FACT_CRAFT_ENERGY = 16;
	public static final int FACT_FLUID_IN = 17;
	public static final int FACT_FLUID_OUT = 18;
	public static final int FACT_FLUID_AMOUNT = 19;
	public static final int FACT_NETWORK = 20;
	public static final int FACT_NET_SATISFACTION = 21;
	public static final int FACT_NET_DEMAND = 22;
	public static final int FACT_NET_SUPPLY = 23;
	public static final int FACT_NET_STORED = 24;
	public static final int FACT_NET_CAPACITY = 25;
	public static final int FACT_CHARGE = 26;
	public static final int FACT_CHARGE_CAPACITY = 27;
	public static final int FACT_WIRE = 28;
	public static final int FACT_HAND_LIMIT = 29;
	public static final int FACT_LEAVE_LISTED = 30;
	public static final int FACT_LANES = 31;
	public static final int FACT_IN_SIDE = 32;
	public static final int FACT_OUT_SIDE = 33;
	public static final int FACT_SPLIT_FILTER = 34;
	public static final int FACT_STORE = 35;
	public static final int FACT_PRODUCED = 36;
	public static final int FACT_TEMPERATURE = 60;
	public static final int FACT_PUMP_FLOW = 61;
	public static final int FACT_MADE = 62;
	public static final int FACT_OFFERED = 63;
	public static final int FACT_BURNING = 64;
	public static final int FACT_NEIGHBOURS = 65;
	public static final int FACT_HEAT_OUTPUT = 66;
	public static final int FACT_PUMP_FILTER = 67;
	public static final int FACT_FILTERING = 68;
	public static final int FACT_HAND_MOST = 69;
	public static final int FACT_ORE_KIND = 70;
	public static final int FACT_ORE_KIND_LEFT = 71;
	public static final int FACT_PRODUCTIVITY = 72;
	public static final int FACT_TICK = 73;
	public static final int FACT_KILLS = 90;
	public static final int FACT_DAMAGE_DEALT = 91;

	public static final int PART_CONTROL = 1;
	public static final int PART_COMBINATOR = 2;
	public static final int PART_SIGNALS = 3;
	public static final int PART_DEVICE = 4;
	public static final int PART_FLUIDS = 5;
	public static final int PART_LOGISTIC_CHEST = 6;
	public static final int PART_ROBOPORT = 7;
	public static final int PART_LOGISTIC_NETWORK = 8;
	public static final int PART_STOP = 9;
	public static final int PART_RAIL_SIGNAL = 10;
	public static final int PART_TRAIN = 11;
	public static final int PART_STATIONS = 12;
	public static final int PART_CARRIAGE = 13;
	public static final int PART_RESEARCH = 14;
	public static final int PART_BEACON = 15;
	public static final int PART_RECIPES = 16;
	public static final int PART_SILO = 17;
	public static final int PART_TURRET = 18;
	public static final int PART_DOCK = 19;
	public static final int PART_PLATFORM = 20;
	public static final int PART_COLLECTOR = 21;

	public static final byte EV_SURFACE_CREATED = 0;
	public static final byte EV_TILES_CHANGED = 1;
	public static final byte EV_BUILT = 2;
	public static final byte EV_REMOVED = 3;
	public static final byte EV_CHANGED = 4;
	public static final byte EV_GIVE_ITEMS = 5;
	public static final byte EV_REJECTED = 6;
	public static final byte EV_ITEM_SPILLED = 7;
	public static final byte EV_RESEARCH_FINISHED = 8;
	public static final byte EV_ORE_GONE = 9;
	public static final byte EV_SPEAKER = 40;
	public static final byte EV_GHOST_PLACED = 60;
	public static final byte EV_GHOST_REMOVED = 61;
	public static final byte EV_DECONSTRUCT_MARKED = 62;
	public static final byte EV_ROBOT_LOST = 63;
	public static final byte EV_PLANS_CHANGED = 64;
	public static final byte EV_SIGNAL_CHANGED = 70;
	public static final byte EV_TRAIN_ARRIVED = 71;
	public static final byte EV_TRAIN_DEPARTED = 72;
	public static final byte EV_TRAINS_MET = 73;
	public static final byte EV_ENTITY_HURT = 90;
	public static final byte EV_ENTITY_MENDED = 91;
	public static final byte EV_ENTITY_DESTROYED = 92;
	public static final byte EV_CREATURE_DIED = 93;
	public static final byte EV_GATE_MOVED = 94;
	public static final byte EV_CHUNKS_SEEN = 95;
	public static final byte EV_PLATFORM_CREATED = 100;
	public static final byte EV_PLATFORM_STATE = 101;
	public static final byte EV_PLATFORM_ARRIVED = 102;
	public static final byte EV_PLATFORM_DEPARTED = 103;
	public static final byte EV_POD_SENT = 104;
	public static final byte EV_POD_LANDED = 105;
	public static final byte EV_ASTEROID_HIT = 106;
	public static final byte EV_PLATFORM_PASSED = 107;

	public static final int REJECT_NO_TRACK = 70;
	public static final int REJECT_WRONG_FORCE = 80;
	public static final int REJECT_LOCKED = 81;
	public static final int REJECT_NO_PLATFORM = 100;
	public static final int REJECT_NOT_THERE = 101;
	public static final int REJECT_NO_ROCKET = 102;
	public static final int REJECT_NO_FOUNDATION = 103;

	public static final int REJECT_NO_ENTITY = 1;
	public static final int REJECT_NO_SURFACE = 2;
	public static final int REJECT_BAD_PROTO = 3;
	public static final int REJECT_BLOCKED = 4;
	public static final int REJECT_UNSUPPORTED = 5;
	public static final int REJECT_BAD_RECIPE = 6;
	public static final int REJECT_FLUID_MIX = 50;
	public static final int REJECT_LATE = 240;
	public static final int REJECT_DUPLICATE = 241;

	public static final int ACTION_HEADER = 15;
	public static final byte AC_CREATE_SURFACE = 0;
	public static final byte AC_SET_TILES = 1;
	public static final byte AC_BUILD = 2;
	public static final byte AC_MINE = 3;
	public static final byte AC_ROTATE = 4;
	public static final byte AC_SET_RECIPE = 5;
	public static final byte AC_PUT_STACK = 6;
	public static final byte AC_TAKE_STACK = 7;
	public static final byte AC_SET_FILTER = 8;
	public static final byte AC_SET_BAR = 9;
	public static final byte AC_FLIP = 10;
	public static final byte AC_SET_SPLITTER = 11;
	public static final byte AC_SET_INSERTER = 12;
	public static final byte AC_WIRE = 13;
	public static final byte AC_SET_RESEARCH = 14;
	public static final byte AC_SET_DAY = 15;
	public static final byte AC_SET_ORE = 16;
	public static final byte AC_SET_OBSTACLES = 17;
	public static final byte AC_OPEN_SURFACE = 18;
	public static final byte AC_OPEN_LAND = 19;
	public static final byte AC_OPEN_CHUNKS = 20;
	public static final byte AC_SEE = 23;
	public static final byte AC_SORT = 24;
	/** Chunks to a side of a region of {@link Seen}. */
	public static final int SEEN_REGION = 32;
	public static final byte AC_LAY_FLOOR = 21;
	public static final byte AC_TAKE_FLOOR = 22;
	public static final int FLOORS_AT_ONCE = 1024;
	/** Who acts when no player does. */
	public static final int HOST = 0xFFFF;
	public static final byte AC_WIRE_SIGNAL = 40;
	public static final byte AC_WIRE_COPPER = 41;
	public static final byte AC_SET_CONTROL = 42;
	public static final byte AC_SET_COMBINATOR = 43;
	public static final byte AC_SET_DEVICE = 44;
	public static final byte AC_SET_FILTERING = 45;
	public static final byte AC_COPY_SETTINGS = 46;
	public static final byte AC_SET_PUMP_FILTER = 50;
	public static final byte AC_FLUSH = 51;
	public static final int ANY_BOX = 255;
	public static final byte AC_SET_REQUESTS = 60;
	public static final byte AC_SET_REQUEST_RULES = 61;
	public static final byte AC_SET_STORAGE_FILTER = 62;
	public static final byte AC_PLACE_GHOST = 63;
	public static final byte AC_CANCEL_GHOST = 64;
	public static final byte AC_MARK_DECONSTRUCT = 65;
	public static final byte AC_SET_STOP = 70;
	public static final byte AC_SET_SCHEDULE = 71;
	public static final byte AC_SET_TRAIN_MANUAL = 72;
	public static final byte AC_SEND_TRAIN = 73;
	public static final byte AC_PART_TRAIN = 74;
	public static final byte AC_JOIN_TRAIN = 75;
	public static final byte AC_SET_COLOUR = 76;
	public static final byte AC_DROP_RESEARCH = 80;
	public static final byte AC_HANDMADE = 81;
	public static final byte AC_GATHER = 82;
	public static final byte AC_SET_PRIORITY = 90;
	public static final byte AC_SET_REBUILD = 91;
	public static final byte AC_DEBUG_HIVE = 92;
	public static final byte AC_DEBUG_BUILD = 93;
	public static final byte AC_DEBUG_CREATURES = 94;
	public static final byte AC_DEBUG_DAMAGE = 95;
	public static final byte AC_DEBUG_POLLUTION = 96;
	public static final byte AC_CREATE_PLATFORM = 100;
	public static final byte AC_SET_PLANET = 101;
	public static final byte AC_SET_PLATFORM_SCHEDULE = 102;
	public static final byte AC_SET_PLATFORM_PAUSED = 103;
	public static final byte AC_SEND_PLATFORM = 104;
	public static final byte AC_LAUNCH_ROCKET = 105;
	public static final byte AC_SET_SPACE_REQUESTS = 106;
	public static final byte AC_SET_SILO = 107;
	public static final byte AC_SET_COLLECTOR = 108;
	public static final byte AC_DROP_CARGO = 109;

	public static final int ROLE_MAIN = 0;
	public static final int ROLE_INPUT = 1;
	public static final int ROLE_OUTPUT = 2;
	public static final int ROLE_FUEL = 3;
	public static final int ROLE_MODULES = 4;
	public static final int ROLE_BURNT = 5;
	public static final int ROLE_TRASH = 60;
	public static final int ROLE_ROBOTS = 61;
	public static final int ROLE_AMMO = 90;
	public static final int ROLE_CARGO = 100;
	public static final int ROLE_HAND = 16;
	public static final int ROLE_LANE = 17;
	public static final int ANY_SLOT = 0xFFFF;

	public static final int LAND_SETTINGS = 82;
	public static final int LAND_NEWEST = 1;
	public static final int LAND_KINDS = 6;
	public static final int LAND_PATCH = 24;
	public static final int LAND_WELL = 12;

	public static final int TABLE_TILES = 0;
	public static final int TABLE_ITEMS = 1;
	public static final int TABLE_ENTITIES = 2;
	public static final int TABLE_SURFACES = 3;
	public static final int TABLE_FLUIDS = 4;
	public static final int TABLE_RECIPES = 5;
	public static final int TABLE_QUALITIES = 6;
	public static final int TABLE_RESOURCES = 7;
	public static final int TABLE_TECHS = 8;
	public static final int TABLE_FORCES = 20;
	public static final int TABLE_SIGNALS = 21;
	public static final int TABLE_PLACES = 23;
	public static final int TABLE_SHOTS = 22;
	public static final int LOOK_NONE = 0;
	public static final int LOOK_BULLET = 1;
	public static final int LOOK_RAY = 2;
	public static final int LOOK_LIGHTNING = 3;
	public static final int LOOK_SPIT = 4;
	public static final int LOOK_FLAME = 5;
	public static final int LOOK_SHELL = 6;
	public static final int LOOK_ROCKET = 7;
	public static final int RECIPE_PART = 21;

	public static final int GROUND_SOIL = 0;
	public static final int GROUND_TURF = 1;
	public static final int GROUND_SAND = 2;
	public static final int GROUND_ROCK = 3;
	public static final int GROUND_PAVED = 4;
	public static final int GROUND_WATER = 5;
	public static final int GROUND_PATH = 6;
	public static final int GROUND_LAVA = 7;
	public static final int GROUND_SPACE = 8;

	public static final int BELT_PLAIN = 0;
	public static final int BELT_UNDERGROUND = 1;
	public static final int BELT_SPLITTER = 2;
	public static final int BELT_LOADER = 3;
	public static final int BELT_LINKED = 4;
	public static final int BELT_LANE_SPLITTER = 5;

	/** A pump that draws from the tile before it, not from a pipe. */
	public static final int PUMP_GROUND = 1;
	/** A robot: it is built by letting go of it, and then stands nowhere. */
	public static final int LET_GO = 1;

	/** What something does all round it: see {@link Protos.Area}. */
	public static final int AREA_POWER = 0;
	public static final int AREA_CARRY = 1;
	public static final int AREA_BUILD = 2;
	public static final int AREA_BEACON = 3;
	public static final int AREA_RANGE = 4;
	public static final int AREA_DIG = 5;

	public static final int PF_BELT = 1;
	public static final int PF_ARM = 2;
	public static final int PF_ANIMATED = 4;
	/** It matters which way it faces. */
	public static final int PF_FACES = 8;
	/** It has a direction at all; without this it stands one way only. */
	public static final int PF_TURNS = 16;
	/** It belongs in the supply area of a pole: it takes electricity or gives some. */
	public static final int PF_WIRED = 32;
	/** Track that stands on pillars. */
	public static final int PF_HIGH = 64;

	public static final int IF_FUEL = 1;
	public static final int IF_MODULE = 2;

	public static final int RF_ENABLED = 1;
	public static final int RF_HIDDEN = 2;
	public static final int RF_BY_HAND = 4;
	/** What a technology is given for. */
	public static final int TRIGGER_LAB = 0;
	public static final int TRIGGER_MAKE = 1;
	public static final int TRIGGER_MINE = 2;
	public static final int TRIGGER_BUILD = 3;
	public static final int TRIGGER_PLATFORM = 4;
	public static final int TRIGGER_OTHER = 5;

	public static final int STATS = 92;

	// What the Alt view shows.
	public static final int MARKS_HEADER = 16;
	public static final int MARKED = 20;
	public static final int MARK = 8;
	public static final int MARK_LETTERS = 32;
	public static final int MARK_MAKES = 0;
	public static final int MARK_MODULE = 1;
	public static final int MARK_FILTER = 2;
	public static final int MARK_HOLDS = 3;
	public static final int MARK_ASKS = 4;
	public static final int MARK_AMMO = 5;
	public static final int MARK_WAY_IN = 6;
	public static final int MARK_WAY_OUT = 7;
	public static final int MARK_CARRIES = 8;
	public static final int MARK_SIDE_IN = 9;
	public static final int MARK_SIDE_OUT = 10;
	public static final int MARK_FIRST = 11;
	public static final int MARK_SIGN = 12;
	public static final int MARK_SECOND = 13;
	public static final int MARK_RESULT = 14;
	public static final int MARK_SAYS = 15;
	public static final int MARK_JOINT = 16;
	public static final int MARK_ITEM = 0;
	public static final int MARK_FLUID = 1;
	public static final int MARK_RECIPE = 2;
	public static final int MARK_RESOURCE = 3;
	public static final int MARK_SIGNAL = 4;
	public static final int MARK_CHUNK = 5;
	public static final int MARK_NUMBER = 6;
	public static final int MARK_TEXT = 7;
	public static final int MARK_ARROW = 8;
	public static final int MARK_SYMBOL = 9;
	public static final int MARK_LEAVE = 1;
	public static final int MARK_TAKES = 2;
	public static final int MARK_GIVES = 4;
	public static final int SIGN_OP = 0;
	public static final int SIGN_CMP = 16;
	public static final int SIGN_SELECT = 32;
	public static final int SIGN_SWITCH = 48;
}
