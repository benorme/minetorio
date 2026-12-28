package dev.throughput.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class StrokeTest {
	/** The middle of a tile. */
	private static int mid(int tile) {
		return tile * 256 + 128;
	}

	private static String show(List<int[]> pieces) {
		StringBuilder out = new StringBuilder();
		pieces.forEach(p -> out.append(Math.floorDiv(p[0], 256)).append(',').append(Math.floorDiv(p[1], 256)).append(' '));
		return out.toString().trim();
	}

	@Test
	void walkingBackwardsLeavesNoGapHoweverLongTheStep() {
		Stroke s = new Stroke(mid(4), mid(4), 1, 1, Stroke.Ways.Z, 4.5, 4.9);
		assertEquals("", show(s.to(4.4, 4.95)), "still over the first one");
		assertEquals("4,5", show(s.to(4.4, 5.05)));
		assertEquals("", show(s.to(4.2, 5.6)));
		assertEquals("4,6 4,7 4,8 4,9", show(s.to(4.2, 9.5)));
	}

	@Test
	void beltsKeepToTheirLine() {
		Stroke s = new Stroke(mid(0), mid(0), 1, 1, Stroke.Ways.X, 0.5, 0.5);
		assertEquals("", show(s.to(0.5, 3.5)), "to the side there is nothing to lay");
		assertEquals("-1,0 -2,0", show(s.to(-1.5, 7.5)));
	}

	@Test
	void nothingFollowsWhileTheCrosshairRestsOnWhatItWasPutAgainst() {
		// Put at 6,2 against a machine whose side at 5,2 was pointed at.
		Stroke s = new Stroke(mid(6), mid(2), 1, 1, Stroke.Ways.ALL, 5.2, 2.5);
		assertEquals("", show(s.to(5.8, 2.1)));
		assertEquals("7,2", show(s.to(7.5, 2.5)));
	}

	@Test
	void wideThingsStandEdgeToEdge() {
		// Three tiles by two, the middle on an edge of tiles along the way.
		Stroke s = new Stroke(mid(1), 256, 3, 2, Stroke.Ways.ALL, 1.5, 1);
		List<int[]> got = s.to(8.9, 1.9);
		assertEquals(2, got.size());
		assertEquals(mid(4), got.get(0)[0]);
		assertEquals(mid(7), got.get(1)[0]);
		assertEquals(256, got.get(1)[1]);
		got = s.to(7.5, 2.1);
		assertEquals(1, got.size());
		assertEquals(256 * 3, got.get(0)[1]);
	}

	@Test
	void everyPieceTouchesTheOneBefore() {
		Random random = new Random(3);

		for (int n = 0; n < 200; n++) {
			Stroke s = new Stroke(mid(0), mid(0), 1, 1, Stroke.Ways.ALL, 0.5, 0.5);
			List<int[]> all = new ArrayList<>(List.of(new int[] {mid(0), mid(0)}));
			double x = 0;
			double z = 0;

			for (int k = 0; k < 6; k++) {
				x = random.nextDouble(-12, 12);
				z = random.nextDouble(-12, 12);
				all.addAll(s.to(x, z));
			}

			for (int k = 1; k < all.size(); k++) {
				assertEquals(256, Math.abs(all.get(k)[0] - all.get(k - 1)[0]) + Math.abs(all.get(k)[1] - all.get(k - 1)[1]));
			}

			assertEquals(mid((int) Math.floor(x)), all.getLast()[0]);
			assertEquals(mid((int) Math.floor(z)), all.getLast()[1]);
		}
	}

	@Test
	void aJumpIsNotFilled() {
		Stroke s = new Stroke(mid(0), mid(0), 1, 1, Stroke.Ways.ALL, 0.5, 0.5);
		assertEquals("300,0", show(s.to(300.5, 0.5)));
		assertTrue(s.to(300.2, 0.5).isEmpty());
	}
}
