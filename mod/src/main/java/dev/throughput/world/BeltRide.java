package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;

/** Where a running belt takes whoever stands on it. Pure sums, in tiles. */
public final class BeltRide {
	/** At the inside of a bend one is turned no faster than this far from its corner. */
	private static final double NARROWEST = 0.15;

	private BeltRide() {
	}

	/** Whether it carries anybody: belts and splitters do; a way under the ground has a hood one does not fit into. */
	public static boolean carries(Protos.EntityProto p) {
		return p.speed() > 0 && (p.variant() == Layout.BELT_PLAIN || p.variant() == Layout.BELT_SPLITTER);
	}

	/**
	 * Takes the place {@code at}, x and z, as far as a belt carries it in some ticks, few enough
	 * that it stays about the same tile. On a bend one goes round its corner and keeps one's
	 * distance from it, as the goods on both lanes do.
	 */
	public static void carry(double[] at, ChunkData.Entity e, Protos.EntityProto p, double ticks) {
		double way = p.speed() * ticks / Layout.FX;
		double turn = e.dir() * Math.PI / 8;
		double fx = Math.round(Math.sin(turn));
		double fz = -Math.round(Math.cos(turn));
		int shape = p.variant() == Layout.BELT_PLAIN ? e.shape() & ~Layout.SHAPE_STOPPED : 0;

		if (shape != Layout.SHAPE_BELT_LEFT && shape != Layout.SHAPE_BELT_RIGHT) {
			at[0] += fx * way;
			at[1] += fz * way;
			return;
		}

		// The corner lies between the front and the side it is fed from; from the right one turns clockwise.
		int side = shape == Layout.SHAPE_BELT_RIGHT ? 1 : -1;
		double cx = (double) e.x() / Layout.FX + (fx - fz * side) / 2;
		double cz = (double) e.z() / Layout.FX + (fz + fx * side) / 2;
		double x = at[0] - cx;
		double z = at[1] - cz;
		double angle = side * way / Math.max(NARROWEST, Math.hypot(x, z));
		at[0] = cx + x * Math.cos(angle) - z * Math.sin(angle);
		at[1] = cz + x * Math.sin(angle) + z * Math.cos(angle);
	}
}
