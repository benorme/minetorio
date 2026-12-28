package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import org.junit.jupiter.api.Test;

class BeltRideTest {
	private static final int NORTH = 0;
	private static final int EAST = 4;
	private static final int SOUTH = 8;
	private static final int WEST = 12;

	private static Protos.EntityProto belt(int variant, int speed) {
		return new Protos.EntityProto("belt", 1, 1, 1, Layout.PF_BELT, Layout.CLASS_BELT, 0, 0, variant, 0, 0, speed, 0);
	}

	/** On the tile 10, 20. */
	private static ChunkData.Entity piece(int dir, int shape) {
		return new ChunkData.Entity(1, 0, 10 * Layout.FX + Layout.FX / 2, 20 * Layout.FX + Layout.FX / 2, dir, 0, shape);
	}

	private static double[] ride(int dir, int shape, double x, double z, int ticks) {
		double[] at = {10 + x, 20 + z};

		for (int i = 0; i < ticks; i++) {
			BeltRide.carry(at, piece(dir, shape), belt(Layout.BELT_PLAIN, 8), 1);
		}

		return new double[] {at[0] - 10, at[1] - 20};
	}

	private static void at(double x, double z, double[] is) {
		assertEquals(x, is[0], 0.03);
		assertEquals(z, is[1], 0.03);
	}

	/** Eight 256ths of a tile a tick: a tile in 32. */
	@Test
	void straightOnAtTheSpeedOfTheBelt() {
		at(0.3, 0, ride(NORTH, 0, 0.3, 1, 32));
		at(1, 0.3, ride(EAST, 0, 0, 0.3, 32));
		at(0.3, 1, ride(SOUTH, 0, 0.3, 0, 32));
		at(0, 0.3, ride(WEST, 0, 1, 0.3, 32));
	}

	/** In at the middle of one side and out at the middle of the next, a quarter of a turn half a tile wide. */
	@Test
	void roundABend() {
		int ticks = (int) Math.round(Math.PI / 4 * 32);
		at(0.5, 0, ride(NORTH, Layout.SHAPE_BELT_LEFT, 0, 0.5, ticks));
		at(0.5, 0, ride(NORTH, Layout.SHAPE_BELT_RIGHT, 1, 0.5, ticks));
		at(1, 0.5, ride(EAST, Layout.SHAPE_BELT_LEFT, 0.5, 0, ticks));
		at(1, 0.5, ride(EAST, Layout.SHAPE_BELT_RIGHT, 0.5, 1, ticks));
		at(0.5, 1, ride(SOUTH, Layout.SHAPE_BELT_LEFT, 1, 0.5, ticks));
		at(0, 0.5, ride(WEST, Layout.SHAPE_BELT_RIGHT, 0.5, 0, ticks));
	}

	/** Whoever stands to one side of the belt stays there round a bend: on the outer lane the way is longer. */
	@Test
	void theSideIsKept() {
		at(0.8, 0, ride(NORTH, Layout.SHAPE_BELT_LEFT, 0, 0.8, (int) Math.round(Math.PI / 2 * 0.8 * 32)));
		at(0.2, 0, ride(NORTH, Layout.SHAPE_BELT_LEFT, 0, 0.2, (int) Math.round(Math.PI / 2 * 0.2 * 32)));
	}

	@Test
	void whatCarries() {
		assertTrue(BeltRide.carries(belt(Layout.BELT_PLAIN, 8)));
		assertTrue(BeltRide.carries(belt(Layout.BELT_SPLITTER, 32)));
		assertFalse(BeltRide.carries(belt(Layout.BELT_UNDERGROUND, 8)));
		assertFalse(BeltRide.carries(belt(Layout.BELT_PLAIN, 0)));
	}
}
