package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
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
}
