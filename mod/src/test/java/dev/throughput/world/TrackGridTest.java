package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.List;
import org.junit.jupiter.api.Test;

/** Which pieces of track may lie over each other. What is expected here is what the original answered; the core is compared with all of its answers. */
class TrackGridTest {
	private static ChunkData.Rail straight(int x, int z, int dir) {
		int ux = new int[] {0, 256, 256, 256}[dir >> 1];
		int uz = new int[] {-256, -256, 0, 256}[dir >> 1];
		return new ChunkData.Rail(0, x * 256 + ux, z * 256 + uz, x * 256 - ux, z * 256 - uz, dir, dir + 8, false, false, Layout.RAIL_STRAIGHT);
	}

	private static ChunkData.Rail ramp(int x, int z) {
		return new ChunkData.Rail(0, x * 256, z * 256 - 2048, x * 256, z * 256 + 2048, 0, 8, true, false, Layout.RAIL_RAMP);
	}

	@Test
	void anyTrackCrossesAnyOther() {
		assertEquals(true, TrackGrid.meet(straight(1, 1, 0), straight(1, 1, 0)));
		ChunkData.Rail r = straight(1, 1, 0);
		assertEquals(true, TrackGrid.meet(r, new ChunkData.Rail(0, r.bx(), r.bz(), r.ax(), r.az(), r.bDir(), r.aDir(), false, false, r.kind())), "the other way round");
		assertEquals(false, TrackGrid.meet(straight(1, 1, 0), straight(1, 1, 4)));
		assertEquals(false, TrackGrid.meet(straight(0, 0, 2), straight(0, 0, 6)));
		assertEquals(false, TrackGrid.meet(straight(1, 1, 0), straight(1, 3, 0)));
		// A slanted piece with its middle in the same place.
		assertEquals(false, TrackGrid.meet(straight(1, 1, 0), new ChunkData.Rail(0, 512, 768, 0, -256, 7, 15, false, false, Layout.RAIL_SLANT)));
	}

	/** What the fourth demo let lie beside the grid is told from what lies on it. */
	@Test
	void trackBesideTheGrid() {
		for (int z = -2; z <= 2; z++) {
			for (int x = -2; x <= 2; x++) {
				boolean odd = (x & 1) == 1 && (z & 1) == 1;
				boolean even = (x & 1) == 0 && (z & 1) == 0;
				assertEquals(odd, TrackGrid.on(straight(x, z, 0)), "north at " + x + ", " + z);
				assertEquals(odd, TrackGrid.on(straight(x, z, 4)), "east at " + x + ", " + z);
				assertEquals(even, TrackGrid.on(straight(x, z, 2)), "slanting at " + x + ", " + z);
				assertEquals(even, TrackGrid.on(straight(x, z, 6)), "slanting the other way at " + x + ", " + z);
				assertEquals((x & 1) == 1 && (z & 1) == 0, TrackGrid.on(ramp(x, z)), "a ramp at " + x + ", " + z);
			}
		}
	}

	/** A machine may stand right at the end of straight track, beside it, and under what is elevated, but not in the bank of a ramp. */
	@Test
	void machinesStandBesideTrack() {
		for (int z = -4; z <= 4; z++) {
			for (int x = -4; x <= 4; x++) {
				// One tile, then two, then three.
				assertEquals((x == 0 || x == 1) && (z == 0 || z == 1), TrackGrid.under(straight(1, 1, 0), x, z, 1, 1), "one at " + x + ", " + z);
				assertEquals(x >= -1 && x <= 1 && z >= -1 && z <= 1, TrackGrid.under(straight(1, 1, 0), x, z, 2, 2), "two at " + x + ", " + z);
				assertEquals(x >= -2 && x <= 1 && z >= -2 && z <= 1, TrackGrid.under(straight(1, 1, 0), x, z, 3, 3), "three at " + x + ", " + z);
				assertEquals(x >= -1 && x <= 2, TrackGrid.under(ramp(1, 0), x, z, 1, 1), "beside a ramp at " + x + ", " + z);
			}
		}

		assertEquals(false, TrackGrid.under(ramp(1, 0), 0, 8, 1, 1));
		assertEquals(false, TrackGrid.under(new ChunkData.Rail(0, 256, 0, 256, 512, 0, 8, true, true, Layout.RAIL_STRAIGHT), 0, 0, 3, 3));
	}

	@Test
	void noneRunsIntoARamp() {
		for (int z = -11; z <= 11; z += 2) {
			for (int x = -6; x <= 6; x += 2) {
				assertEquals(Math.abs(x) <= 2 && Math.abs(z) <= 7, TrackGrid.meet(ramp(1, 0), straight(1 + x, z, 0)), "beside it at " + x + ", " + z);
				assertEquals(Math.abs(x) <= 2 && Math.abs(z) <= 7, TrackGrid.meet(straight(1 + x, z, 4), ramp(1, 0)), "across it at " + x + ", " + z);
			}
		}

		for (int z = -10; z <= 10; z += 2) {
			for (int x = -5; x <= 5; x += 2) {
				boolean there = Math.abs(x) <= 3 && Math.abs(z) <= 8 && !(x == -3 && z == -8) && !(x == 3 && z == 8);
				assertEquals(there, TrackGrid.meet(ramp(1, 0), straight(1 + x, z, 2)), "slanting at " + x + ", " + z);
			}
		}

		assertEquals(true, TrackGrid.meet(ramp(1, 0), ramp(3, 10)));
		assertEquals(false, TrackGrid.meet(ramp(1, 0), ramp(5, 0)));
		assertEquals(false, TrackGrid.meet(ramp(1, 0), ramp(1, 16)));
	}

	/** Wherever one points across the track, and from either side, a carriage comes to stand on its middle line; past a tile and a half on nothing. */
	@Test
	void aCarriageGoesOntoTheNearestTrack() {
		List<ChunkData.Rail> row = List.of(straight(1, 1, 4), straight(3, 1, 4), straight(5, 1, 4));

		for (int i = -23; i <= 23; i++) {
			TrackPath.At at = TrackGrid.near(row, 3.3, 1 + i / 16.0);
			assertNotNull(at, "at " + i + " sixteenths");
			assertEquals(1, at.z(), 1e-9);
			assertEquals(3.3, at.x(), 1 / 32.0);
			assertEquals(4, TrackGrid.along(at.angle(), 4) & 7);
		}

		assertNull(TrackGrid.near(row, 3.3, 2.6));
		assertNull(TrackGrid.near(List.of(), 3.3, 1));
	}

	/** It faces the way it was turned to as far as the track goes there; across the track it is the way to the right, so that turning it by half turns it round. */
	@Test
	void aCarriageFacesAlongTheTrack() {
		double east = Math.PI / 2;
		assertEquals(4, TrackGrid.along(east, 4));
		assertEquals(12, TrackGrid.along(east, 12));
		assertEquals(4, TrackGrid.along(east, 0));
		assertEquals(12, TrackGrid.along(east, 8));
		assertEquals(4, TrackGrid.along(-east, 0), "whichever way the piece was laid");
		assertEquals(2, TrackGrid.along(Math.PI / 4, 0));
		assertEquals(10, TrackGrid.along(Math.PI / 4, 8));
	}

	/** The first piece of a line, shown before it lies there, is the piece the core will have. */
	@Test
	void theFirstPieceIsWhereItWillLie() {
		for (int dir = 0; dir < 16; dir += 2) {
			ChunkData.Rail r = TrackPlan.straight(256, 768, dir).rail();
			ChunkData.Rail want = straight(1, 3, dir & 7);
			assertEquals(true, TrackGrid.meet(r, want), "facing " + dir + ": " + r);
		}
	}
}
