package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import org.junit.jupiter.api.Test;

/** The lines track was approved on, with the ends of each kind of piece about its own position. */
class TrackPathTest {
	private static ChunkData.Rail piece(int ax, int az, int aDir, int bx, int bz, int bDir, boolean up) {
		return new ChunkData.Rail(0, ax * Layout.FX, az * Layout.FX, bx * Layout.FX, bz * Layout.FX, aDir, bDir, false, up, 0);
	}

	private static void halfWay(TrackPath p, double x, double z, double degrees) {
		TrackPath.At at = p.at(p.length() / 2);
		assertEquals(x, at.x(), 2e-3);
		assertEquals(z, at.z(), 2e-3);
		double off = Math.toDegrees(at.angle()) - degrees;
		assertEquals(0, off - 360 * Math.round(off / 360), 0.05);
	}

	@Test
	void curvesAreTheApprovedOnes() {
		TrackPath a = new TrackPath(piece(0, 2, 8, -1, -3, 15, false));
		TrackPath b = new TrackPath(piece(1, 2, 7, -2, -2, 14, false));
		assertEquals(164.83 / 32, a.length(), 0.01);
		assertEquals(160.77 / 32, b.length(), 0.01);
		halfWay(a, -0.1892, -0.5645, -10.47);
		halfWay(b, -0.3277, -0.1282, -37.30);
	}

	/** A run of half diagonals does not waver. */
	@Test
	void halfDiagonalsAreStraight() {
		TrackPath p = new TrackPath(piece(1, 2, 7, -1, -2, 15, false));

		for (double s = 0; s <= p.length(); s += p.length() / 8) {
			TrackPath.At at = p.at(s);
			assertEquals(at.z() / 2, at.x(), 1e-6);
		}
	}

	@Test
	void aRampClimbsAsItsModelDoes() {
		TrackPath p = new TrackPath(piece(0, 8, 8, 0, -8, 0, true));

		for (int s = 0; s <= 512; s += 16) {
			double y = s < 128 ? s * s / 1024.0 : s < 384 ? 16 + (s - 128) / 4.0 : 96 - (512 - s) * (512 - s) / 1024.0;
			assertEquals(y / 32, p.at(s / 32.0).y(), 1e-3, "at " + s);
		}

		assertEquals(TrackPath.RAISED, p.at(p.length()).y(), 1e-9);
	}

	/** The core eases a train's height all the way up the ramp; it is drawn where the ramp is. */
	@Test
	void trainsKeepToTheRamp() {
		double before = -1;

		for (double t = 0; t <= 1; t += 1 / 64.0) {
			double y = TrackPath.climbed(t * t * (3 - 2 * t));
			assertEquals(TrackPath.ramp(t), y, 1e-6, "at " + t);
			assertTrue(y > before);
			before = y;
		}
	}
}
