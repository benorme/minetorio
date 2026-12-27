package dev.throughput.sim;

import dev.throughput.nat.Layout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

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
		return this.kind != Layout.AC_CREATE_SURFACE && this.kind != Layout.AC_SET_TILES;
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

	/** Tick 0 means the next tick. */
	public byte[] encode(long tick, int player, int seq) {
		return buf(Layout.ACTION_HEADER + this.payload.length).putLong(tick).putShort((short) player).putInt(seq).put(this.kind)
				.put(this.payload).array();
	}
}
