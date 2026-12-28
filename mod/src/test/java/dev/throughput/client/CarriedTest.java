package dev.throughput.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CarriedTest {
	@Test
	void whoeverRidesGoesOnEvenlyWhileTheClockIsSetBackAndStandsWhileItIsHeld() {
		double now = 1000;
		Carried.ticks(now);

		for (int i = 0; i < 20; i++) {
			assertEquals(3, Carried.ticks(now += 3), "as the game goes");
		}

		assertEquals(3, Carried.ticks(now += 18), "a frame that took long");
		assertEquals(3, Carried.ticks(now -= 15), "the sim gives up what it lost by that");
		assertEquals(3, Carried.ticks(now += 3), "and goes on");
		assertEquals(0, Carried.ticks(now), "held");

		double pace = 3;

		for (int i = 0; i < 100; i++) {
			pace = Carried.ticks(now += 1.5);
		}

		assertTrue(Math.abs(pace - 1.5) < 0.05, "a sim at half its pace is followed: " + pace);
	}

	@Test
	void noLateTickIsFelt() {
		double now = 5000;
		Carried.ticks(now);

		for (int i = 0; i < 200; i++) {
			Carried.ticks(now += 3);
		}

		for (int late = 2; late <= 20; late++) {
			assertEquals(3, Carried.ticks(now += 3 * late), "a frame that took " + late + " ticks");

			for (int i = 1; i < Math.min(late, 10); i++) {
				assertEquals(3, Carried.ticks(now += 0.001), "made up for, " + i + " of " + late);
			}

			for (int i = 0; i < 60; i++) {
				assertEquals(3, Carried.ticks(now += 3), "after " + late + ", tick " + i);
			}
		}

		// Where the game itself is too slow for its twenty ticks a second, belts are no faster in each of them.
		for (int i = 0; i < 100; i++) {
			assertEquals(3, Carried.ticks(now += 3.6), "slow ticks, " + i);
		}
	}
}
