package dev.throughput.sim;

import dev.throughput.nat.Layout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.List;

/**
 * What a player asks the sim to do, without the header: the server stamps
 * player and sequence, so a client can never act as someone else.
 */
public record Action(byte kind, byte[] payload) {
	/** What a client may send. Whole-chunk tiles do not fit, by intent. */
	public static final int MAX_PAYLOAD = 256;

	private static ByteBuffer buf(int n) {
		return ByteBuffer.allocate(n).order(ByteOrder.LITTLE_ENDIAN);
	}

	/** Shaping the world itself is up to the server; players may do the rest. */
	public boolean allowedForPlayers() {
		return switch (this.kind) {
		case Layout.AC_CREATE_SURFACE, Layout.AC_SET_TILES, Layout.AC_SET_DAY, Layout.AC_SET_ORE -> false;
		default -> true;
		};
	}

	public static Action createSurface() {
		return new Action(Layout.AC_CREATE_SURFACE, new byte[0]);
	}

	/** 1024 tile ids, row by row. */
	public static Action setTiles(int surface, int cx, int cz, int[] tiles) {
		ByteBuffer b = buf(14 + tiles.length * 2).putShort((short) surface).putInt(cx).putInt(cz).putInt(tiles.length);

		for (int t : tiles) {
			b.putShort((short) t);
		}

		return new Action(Layout.AC_SET_TILES, b.array());
	}

	/** Position is the footprint centre in 1/256 tile. */
	public static Action build(int surface, int proto, int x, int z, int dir) {
		return build(surface, proto, x, z, dir, 0, 0);
	}

	public static Action build(int surface, int proto, int x, int z, int dir, int quality, int force) {
		return new Action(Layout.AC_BUILD, buf(15).putShort((short) surface).putShort((short) proto).putInt(x).putInt(z)
				.put((byte) dir).put((byte) quality).put((byte) force).array());
	}

	public static Action mine(int entity) {
		return new Action(Layout.AC_MINE, buf(4).putInt(entity).array());
	}

	public static Action rotate(int entity, int dir) {
		return new Action(Layout.AC_ROTATE, buf(5).putInt(entity).put((byte) dir).array());
	}

	/** A recipe of -1 clears it. */
	public static Action setRecipe(int entity, int recipe, int quality) {
		return new Action(Layout.AC_SET_RECIPE, buf(7).putInt(entity).putShort((short) recipe).put((byte) quality).array());
	}

	/** {@code role} is a {@code Layout.ROLE_*}; {@code slot} may be {@code ANY_SLOT}. */
	public static Action putStack(int entity, int role, int slot, int item, int quality, int count) {
		return new Action(Layout.AC_PUT_STACK, buf(14).putInt(entity).put((byte) role).putShort((short) slot).putShort((short) item)
				.put((byte) quality).putInt(count).array());
	}

	/** An item of -1 takes the first stack found. */
	public static Action takeStack(int entity, int role, int slot, int item, int count) {
		return new Action(Layout.AC_TAKE_STACK, buf(13).putInt(entity).put((byte) role).putShort((short) slot).putShort((short) item)
				.putInt(count).array());
	}

	/** An item of -1 clears the filter. */
	public static Action setFilter(int entity, int role, int slot, int item) {
		return new Action(Layout.AC_SET_FILTER, buf(9).putInt(entity).put((byte) role).putShort((short) slot).putShort((short) item).array());
	}

	/** Slots at or past the bar take nothing from machines. */
	public static Action setBar(int entity, int role, int bar) {
		return new Action(Layout.AC_SET_BAR, buf(7).putInt(entity).put((byte) role).putShort((short) bar).array());
	}

	/** Turns an underground entrance into an exit or back, or a loader round. */
	public static Action flip(int entity) {
		return new Action(Layout.AC_FLIP, buf(4).putInt(entity).array());
	}

	/** Sides are 0 left, 1 right, 2 none. A filter item of -1 clears it, else it goes to {@code outSide}. */
	public static Action setSplitter(int entity, int inSide, int outSide, int filter) {
		return new Action(Layout.AC_SET_SPLITTER, buf(8).putInt(entity).put((byte) inSide).put((byte) outSide).putShort((short) filter).array());
	}

	/** A {@code limit} of 0 is none; {@code lanes} is a bit per lane it may take from. */
	public static Action setInserter(int entity, int limit, boolean leaveListed, int lanes) {
		return new Action(Layout.AC_SET_INSERTER, buf(7).putInt(entity).put((byte) limit).put((byte) (leaveListed ? 1 : 0)).put((byte) lanes)
				.array());
	}

	/** Adds or cuts the wire between two poles. */
	public static Action wire(int a, int b, boolean on) {
		return new Action(Layout.AC_WIRE, buf(9).putInt(a).putInt(b).put((byte) (on ? 1 : 0)).array());
	}

	/** Now, or after what is queued. A tech of -1 stops research. */
	public static Action setResearch(int force, int tech, boolean queue) {
		return new Action(Layout.AC_SET_RESEARCH, buf(4).put((byte) force).putShort((short) tech).put((byte) (queue ? 1 : 0)).array());
	}

	/** {@code length} in ticks, {@code strength} in 1/65536, the rest in 1/2^24 day. */
	public record Day(int phase, int length, int dusk, int evening, int morning, int dawn, int strength) {
	}

	public static Action setDay(int surface, Day d) {
		return new Action(Layout.AC_SET_DAY, buf(30).putShort((short) surface).putInt(d.phase).putInt(d.length).putInt(d.dusk)
				.putInt(d.evening).putInt(d.morning).putInt(d.dawn).putInt(d.strength).array());
	}

	/** One tile; an amount of 0 clears it. */
	public record OreTile(int x, int z, int resource, int amount) {
	}

	public static Action setOre(int surface, List<OreTile> tiles) {
		ByteBuffer b = buf(6 + tiles.size() * 13).putShort((short) surface).putInt(tiles.size());

		for (OreTile t : tiles) {
			b.putInt(t.x).putInt(t.z).put((byte) t.resource).putInt(t.amount);
		}

		return new Action(Layout.AC_SET_ORE, b.array());
	}

	/** Tick 0 means the next tick. */
	public byte[] encode(long tick, int player, int seq) {
		return buf(Layout.ACTION_HEADER + this.payload.length).putLong(tick).putShort((short) player).putInt(seq).put(this.kind)
				.put(this.payload).array();
	}
}
