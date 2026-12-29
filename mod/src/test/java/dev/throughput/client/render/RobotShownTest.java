package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class RobotShownTest {
	private static final double[] AWAY = {10, RenderConfig.ROBOTS_HALF + 1, RenderConfig.ROBOTS_QUARTER + 1, 400};

	/** A factory has a hundred in the air: whoever looks for them from afar finds every one. */
	@Test
	void fewAreAllDrawn() {
		for (double d : AWAY) {
			assertTrue(IntStream.range(0, 64).allMatch(id -> RenderConfig.robotShown(id, d * d, RenderConfig.SWARM - 1)), () -> "at " + d);
		}
	}

	@Test
	void aSwarmIsThinnedOutFarOff() {
		int[] drawn = {64, 32, 16, 16};

		for (int i = 0; i < AWAY.length; i++) {
			double d2 = AWAY[i] * AWAY[i];
			assertEquals(drawn[i], IntStream.range(0, 64).filter(id -> RenderConfig.robotShown(id, d2, RenderConfig.SWARM)).count());
		}
	}
}
