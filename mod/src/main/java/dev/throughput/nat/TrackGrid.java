package dev.throughput.nat;

/**
 * Track keeps to one grid of two tiles, so that what is begun in two places can meet and no piece lies half inside another. Where on it
 * the middle of a piece belongs depends on its kind and on the way it faces; the core refuses what lies elsewhere. A train stop, which
 * stands beside a piece, keeps to it as well.
 */
public final class TrackGrid {
	private static final int TILE = 256;

	private TrackGrid() {
	}

	/** Whether something keeps to the grid at all. */
	public static boolean keeps(Protos.EntityProto p) {
		return p.entityClass() == Layout.CLASS_TRACK && p.variant() != Layout.RAIL_OTHER || p.entityClass() == Layout.CLASS_TRAIN_STOP;
	}

	/** The place on the grid nearest to {@code x}, in 1/256 tile; {@code x} itself for what keeps to none. */
	public static int x(Protos.EntityProto p, int dir, int x) {
		return keeps(p) ? nearest(x, odd(p, dir, true)) : x;
	}

	/** The same from north to south. */
	public static int z(Protos.EntityProto p, int dir, int z) {
		return keeps(p) ? nearest(z, odd(p, dir, false)) : z;
	}

	/** Whether the middle lies on tiles of odd number, across or down. */
	private static boolean odd(Protos.EntityProto p, int dir, boolean across) {
		if (p.entityClass() != Layout.CLASS_TRACK) {
			return true;
		}

		return switch (p.variant()) {
		case Layout.RAIL_STRAIGHT -> (dir & 3) == 0;
		case Layout.RAIL_CURVE_A, Layout.RAIL_RAMP -> (dir & 4) == 0 == across;
		default -> true;
		};
	}

	private static int nearest(int at, boolean odd) {
		int from = odd ? TILE : 0;
		return Math.floorDiv(at - from + TILE, 2 * TILE) * 2 * TILE + from;
	}
}
