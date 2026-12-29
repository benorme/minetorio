package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import org.jspecify.annotations.Nullable;

/**
 * Track keeps to one grid of two tiles, so that what is begun in two places can meet and no piece lies half inside another. Where on it
 * the middle of a piece belongs depends on its kind and on the way it faces; the core refuses what lies elsewhere. A train stop, which
 * stands beside a piece, keeps to it as well.
 */
public final class TrackGrid {
	private static final int TILE = 256;
	/** The room a piece takes to either side in regard to a ramp, and what a ramp takes to either side and along; the core's own numbers. */
	private static final int BED = 179;
	private static final int RAMP_SIDE = 409;
	private static final int RAMP_LONG = 1945;
	/** What a machine leaves free of its outer tiles beside track, on each side. */
	private static final int BESIDE = 38;
	/** How far from track one may point to put a carriage on it, in tiles, and how finely the way is looked through; the core's own numbers. */
	private static final double SNAP = 1.5;
	private static final double STEP = 1 / 32.0;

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

	/** Whether a piece lies on the grid. What the fourth demo let be laid need not, and nothing new joins that. */
	public static boolean on(ChunkData.Rail r) {
		return r.kind() == Layout.RAIL_OTHER || on(r.ax(), r.az(), r.aDir()) && on(r.bx(), r.bz(), r.bDir());
	}

	/** On which tiles an end belongs depends only on the line it lies on, of eight. */
	private static boolean on(int x, int z, int dir) {
		return Math.floorMod(x, 2 * TILE) == (0b0110_1101 >> (dir & 7) & 1) * TILE && Math.floorMod(z, 2 * TILE) == (0b1101_0110 >> (dir & 7) & 1) * TILE;
	}

	/** Both ends of a straight piece or a ramp that lies there, which is all that is held in the hand; null for any other. */
	public static ChunkData.@Nullable Rail piece(Protos.EntityProto p, int x, int z, int dir) {
		boolean ramp = p.variant() == Layout.RAIL_RAMP;

		if (p.entityClass() != Layout.CLASS_TRACK || !ramp && p.variant() != Layout.RAIL_STRAIGHT) {
			return null;
		}

		// Half its way, towards where it faces: straight or slanting.
		int half = ramp ? 8 * TILE : TILE;
		int ux = new int[] {0, 1, 1, 1, 0, -1, -1, -1}[dir >> 1 & 7] * half;
		int uz = new int[] {-1, -1, 0, 1, 1, 1, 0, -1}[dir >> 1 & 7] * half;
		return new ChunkData.Rail(0, x + ux, z + uz, x - ux, z - uz, dir, dir + 8 & 15, ramp, false, p.variant());
	}

	/**
	 * Whether two pieces of track cannot both lie where they are. On the ground any may cross any other, so only the same piece twice
	 * is one too many; but none may run into the bank of a ramp.
	 */
	public static boolean meet(ChunkData.Rail a, ChunkData.Rail b) {
		return same(a, b) || ramp(a) && into(b, a) || ramp(b) && into(a, b);
	}

	private static boolean same(ChunkData.Rail a, ChunkData.Rail b) {
		return a.ax() == b.ax() && a.az() == b.az() && a.bx() == b.bx() && a.bz() == b.bz() && a.aDir() == b.aDir() && a.bDir() == b.bDir() && a.aHigh() == b.aHigh() && a.bHigh() == b.bHigh()
				|| a.ax() == b.bx() && a.az() == b.bz() && a.bx() == b.ax() && a.bz() == b.az() && a.aDir() == b.bDir() && a.bDir() == b.aDir() && a.aHigh() == b.bHigh() && a.bHigh() == b.aHigh();
	}

	private static boolean ramp(ChunkData.Rail r) {
		return r.aHigh() != r.bHigh();
	}

	private static boolean into(ChunkData.Rail r, ChunkData.Rail ramp) {
		boolean along = ramp.ax() == ramp.bx();
		return in(r, (ramp.ax() + ramp.bx()) / 2.0 / TILE, (ramp.az() + ramp.bz()) / 2.0 / TILE, (along ? RAMP_SIDE : RAMP_LONG) / (double) TILE,
				(along ? RAMP_LONG : RAMP_SIDE) / (double) TILE);
	}

	/** The place on track nearest to a point, where a carriage put down there comes to stand, or null if none is near enough. In tiles. */
	public static TrackPath.@Nullable At near(Iterable<ChunkData.Rail> rails, double x, double z) {
		TrackPath.At best = null;
		double least = SNAP;

		for (ChunkData.Rail r : rails) {
			if (Math.min(r.ax(), r.bx()) > (x + 3) * TILE || Math.max(r.ax(), r.bx()) < (x - 3) * TILE || Math.min(r.az(), r.bz()) > (z + 3) * TILE || Math.max(r.az(), r.bz()) < (z - 3) * TILE) {
				continue;
			}

			TrackPath path = new TrackPath(r);

			for (double d = 0; d <= path.length(); d += STEP) {
				TrackPath.At p = path.at(d);
				double far = Math.hypot(p.x() - x, p.z() - z);

				if (far < least || best == null && far == least) {
					best = p;
					least = far;
				}
			}
		}

		return best;
	}

	/** The way, of sixteen, a carriage faces that is put on track running at {@code angle} by somebody who turned it to {@code dir}: along the track, and if both ways are as near, the one to the right. */
	public static int along(double angle, int dir) {
		int way = (int) Math.round(angle / (Math.PI / 8)) & 15;
		int off = dir - way & 15;
		return off < 4 || off >= 12 ? way : way + 8 & 15;
	}

	/** Whether a machine on these tiles would stand on a piece of track or in the bank of a ramp. Elevated track passes over it. */
	public static boolean under(ChunkData.Rail r, int minX, int minZ, int w, int d) {
		return !(r.aHigh() && r.bHigh()) && in(r, minX + w / 2.0, minZ + d / 2.0, w / 2.0 - BESIDE / (double) TILE, d / 2.0 - BESIDE / (double) TILE);
	}

	/** Whether some of the bed of a piece, cut off square at its ends, lies in a box, given by its middle and half its size, in tiles. */
	private static boolean in(ChunkData.Rail r, double x, double z, double w, double d) {
		if (Math.min(r.ax(), r.bx()) > (x + w + 3) * TILE || Math.max(r.ax(), r.bx()) < (x - w - 3) * TILE || Math.min(r.az(), r.bz()) > (z + d + 3) * TILE
				|| Math.max(r.az(), r.bz()) < (z - d - 3) * TILE) {
			return false;
		}

		TrackPath path = new TrackPath(r);
		double wide = (ramp(r) ? RAMP_SIDE : BED) / (double) TILE;

		for (int i = 0; i <= 40; i++) {
			TrackPath.At p = path.at(path.length() * i / 40);

			for (int k = -4; k <= 4; k++) {
				double side = wide * k / 4;

				if (Math.abs(p.x() + Math.cos(p.angle()) * side - x) < w && Math.abs(p.z() + Math.sin(p.angle()) * side - z) < d) {
					return true;
				}
			}
		}

		return false;
	}

	private static int nearest(int at, boolean odd) {
		int from = odd ? TILE : 0;
		return Math.floorDiv(at - from + TILE, 2 * TILE) * 2 * TILE + from;
	}
}
