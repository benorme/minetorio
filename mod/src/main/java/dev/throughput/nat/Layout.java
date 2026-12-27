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

	public static final int ABI_VERSION = 2;

	public static final int E_SMALL = -2;
	public static final int E_NOT_FOUND = -3;
	public static final int E_POISONED = -6;

	public static final int FRAME_HEADER = 24;
	public static final int BELT_ITEM = 16;
	public static final int ARM = 24;
	public static final int ANIM = 8;
	public static final int NO_ITEM = 0xFFFF;

	public static final int TILE_NONE = 0xFFFF;
	public static final int ENTITY = 18;

	public static final int DETAIL_HEAD = 56;
	public static final int INVENTORY = 6;
	public static final int SLOT = 10;
	public static final int INV_SETTINGS = 1;

	public static final int CLASS_INERT = 0;
	public static final int CLASS_CHEST = 1;
	public static final int CLASS_CRAFTER = 2;

	public static final int STATE_NO_RECIPE = 0;
	public static final int STATE_WAITING = 1;
	public static final int STATE_WORKING = 2;
	public static final int STATE_OUTPUT_FULL = 3;
	public static final int STATE_NO_FUEL = 4;

	public static final int ENERGY_VOID = 0;
	public static final int ENERGY_ELECTRIC = 1;
	public static final int ENERGY_BURNER = 2;
	public static final int ENERGY_HEAT = 3;
	public static final int ENERGY_FLUID = 4;

	public static final byte EV_SURFACE_CREATED = 0;
	public static final byte EV_TILES_CHANGED = 1;
	public static final byte EV_BUILT = 2;
	public static final byte EV_REMOVED = 3;
	public static final byte EV_CHANGED = 4;
	public static final byte EV_GIVE_ITEMS = 5;
	public static final byte EV_REJECTED = 6;

	public static final int REJECT_NO_ENTITY = 1;
	public static final int REJECT_NO_SURFACE = 2;
	public static final int REJECT_BAD_PROTO = 3;
	public static final int REJECT_BLOCKED = 4;
	public static final int REJECT_UNSUPPORTED = 5;
	public static final int REJECT_BAD_RECIPE = 6;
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

	public static final int ROLE_MAIN = 0;
	public static final int ROLE_INPUT = 1;
	public static final int ROLE_OUTPUT = 2;
	public static final int ROLE_FUEL = 3;
	public static final int ROLE_MODULES = 4;
	public static final int ROLE_BURNT = 5;
	public static final int ANY_SLOT = 0xFFFF;

	public static final int TABLE_TILES = 0;
	public static final int TABLE_ITEMS = 1;
	public static final int TABLE_ENTITIES = 2;
	public static final int TABLE_SURFACES = 3;
	public static final int TABLE_FLUIDS = 4;
	public static final int TABLE_RECIPES = 5;
	public static final int TABLE_QUALITIES = 6;
	public static final int RECIPE_PART = 21;

	public static final int GROUND_SOIL = 0;
	public static final int GROUND_TURF = 1;
	public static final int GROUND_SAND = 2;
	public static final int GROUND_ROCK = 3;
	public static final int GROUND_PAVED = 4;
	public static final int GROUND_WATER = 5;

	public static final int PF_BELT = 1;
	public static final int PF_ARM = 2;
	public static final int PF_ANIMATED = 4;

	public static final int IF_FUEL = 1;
	public static final int IF_MODULE = 2;

	public static final int RF_ENABLED = 1;
	public static final int RF_HIDDEN = 2;

	public static final int STATS = 92;
}
