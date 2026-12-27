package dev.throughput.sim;

import dev.throughput.nat.Layout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/**
 * What a player asks the sim to do, without the header: the server stamps
 * player and sequence, so a client can never act as someone else.
 */
public record Action(byte kind, byte[] payload) {
	public static final int MAX_PAYLOAD = 256;

	private static ByteBuffer buf(int n) {
		return ByteBuffer.allocate(n).order(ByteOrder.LITTLE_ENDIAN);
	}

	/** Position is the footprint centre in 1/256 tile. */
	public static Action build(int surface, int proto, int x, int z, int dir) {
		return new Action(Layout.AC_BUILD, buf(14).putShort((short) surface).putShort((short) proto).putInt(x).putInt(z)
				.put((byte) dir).put((byte) 0).array());
	}

	public static Action mine(int entity) {
		return new Action(Layout.AC_MINE, buf(4).putInt(entity).array());
	}

	public static Action rotate(int entity, int dir) {
		return new Action(Layout.AC_ROTATE, buf(5).putInt(entity).put((byte) dir).array());
	}

	public static Action takeStack(int entity, int item, int count) {
		return new Action(Layout.AC_TAKE_STACK, buf(11).putInt(entity).putShort((short) item).put((byte) 0).putInt(count).array());
	}

	/** Tick 0 means the next tick. */
	byte[] encode(int player, int seq) {
		return buf(Layout.ACTION_HEADER + this.payload.length).putLong(0).putShort((short) player).putInt(seq).put(this.kind)
				.put(this.payload).array();
	}
}
