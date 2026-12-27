package dev.throughput.nat;

import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

/** Mirror of {@code crates/tp-ffi/src/layout.rs}; see there for the formats. */
public final class Layout {
	private Layout() {
	}

	public static final int ABI_VERSION = 1;
	public static final int E_SMALL = -2;
	public static final int E_NOT_FOUND = -3;

	public static final ValueLayout.OfShort U16 = ValueLayout.JAVA_SHORT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);
	public static final ValueLayout.OfInt I32 = ValueLayout.JAVA_INT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);
	public static final ValueLayout.OfLong I64 = ValueLayout.JAVA_LONG_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);

	/** Fixed-point units per tile. */
	public static final int FX = 256;
	/** Tiles per sim chunk edge. */
	public static final int CHUNK = 32;

	public static final int FRAME_HEADER = 24;
	public static final int BELT_ITEM = 16;
	public static final int ARM = 24;
	public static final int ANIM = 8;
	public static final int NO_ITEM = 0xFFFF;

	public static final int TILE_NONE = 0xFFFF;
	public static final int ENTITY = 18;

	public static final int EVENT_HEADER = 4;
	public static final byte EV_BUILT = 1;
	public static final byte EV_REMOVED = 2;
	public static final byte EV_CHANGED = 3;
	public static final byte EV_GIVE_ITEMS = 4;

	public static final int ACTION_HEADER = 15;
	public static final byte AC_BUILD = 1;
	public static final byte AC_MINE = 2;
	public static final byte AC_ROTATE = 3;
	public static final byte AC_SET_RECIPE = 4;
	public static final byte AC_PUT_STACK = 5;
	public static final byte AC_TAKE_STACK = 6;
	public static final byte AC_SET_FILTER = 7;

	public static final int TABLE_TILES = 0;
	public static final int TABLE_ITEMS = 1;
	public static final int TABLE_ENTITIES = 2;
	public static final int TABLE_SURFACES = 3;

	public static final int PF_BELT = 1;
	public static final int PF_ARM = 2;
	public static final int PF_ANIMATED = 4;
}
