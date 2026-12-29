package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

/** What robots are seen to do at a roboport whose middle is at tile 10, 10. */
class DockingTest {
	private static final int PORT = 10 * 256;
	private static final double MIDDLE = 20;
	private final Docking docking = new Docking();
	private final Docking.Place at = new Docking.Place();

	DockingTest() {
		this.docking.port(10, 10, true);
	}

	private static SectionFrame.Robot robot(int id, int x, int z, int toX, int toZ, int vx, int state) {
		return new SectionFrame.Robot(id, x, z, toX, toZ, vx, 0, 5, 0xFFFF, 0, 0, 0, state);
	}

	private void frame(long tick, SectionFrame.Robot... robots) {
		this.docking.begin(tick, 0);

		for (SectionFrame.Robot r : robots) {
			this.docking.place(r, r.x() / 128.0, r.z() / 128.0, 0, 0, this.at);
		}
	}

	@Test
	void oneThatComesOutRisesFromTheShaft() {
		frame(1);
		double before = 0;

		for (int t = 2; t < 400; t++) {
			int x = PORT + (t - 2) * 13;
			frame(t, robot(1, x, PORT, PORT + 20000, PORT, 13, Layout.ROBOT_FLYING));

			if (t == 2) {
				assertEquals(Docking.FLOOR, this.at.y, 0.01);
				assertTrue(this.at.dim < 0.1);
			}

			if (this.at.y < Docking.MOUTH + 0.2) {
				assertEquals(MIDDLE, this.at.x, 0.02, "it leaves the opening before it is out of it");
			}

			assertTrue(this.at.y > before - 0.05, "it falls back at tick " + t);
			before = this.at.y;
		}

		assertEquals(Docking.HIGH, this.at.y, 0.2);
		assertEquals((PORT + 397 * 13) / 128.0, this.at.x, 0.01);
	}

	/** The core has robots wait at the door: they stand over the middle, on a way of no length. */
	private static SectionFrame.Robot atDoor(int id, int state) {
		return robot(id, PORT, PORT, PORT, PORT, 0, state);
	}

	@Test
	void oneRisesWhileItWaitsForTheDoor() {
		frame(1);
		double before = 0;

		for (int t = 2; t < 400; t++) {
			int x = PORT + Math.max(0, t - 36) * 30;
			frame(t, t < 36 ? atDoor(1, Layout.ROBOT_FLYING) : robot(1, x, PORT, PORT + 20000, PORT, 30, Layout.ROBOT_FLYING));

			if (this.at.y < Docking.MOUTH + 0.2) {
				assertEquals(MIDDLE, this.at.x, 0.02, "it leaves the opening before it is out of it");
				assertEquals(0, this.at.heading * 4 % 1, 0.3, "it stands askew in the opening");
			}

			if (t == 36) {
				assertTrue(this.at.y > Docking.MOUTH, "it is not out when the core lets it go: " + this.at.y);
			}

			assertTrue(this.at.y > before - 0.05, "it falls back at tick " + t);
			before = this.at.y;
		}

		assertEquals(Docking.HIGH, this.at.y, 0.2);
		assertEquals((PORT + 363 * 30) / 128.0, this.at.x, 0.01);
	}

	/** One comes home at 13 a tick, waits for {@code door} ticks, and is gone. How long it hangs still over the opening before it sinks. */
	private int comesHome(int door) {
		int stands = 0;
		double before = Docking.HIGH + 0.2;

		for (int t = 1; t < 300; t++) {
			if (t < 6) {
				frame(t, robot(1, PORT - (6 - t) * 13, PORT, PORT, PORT, 13, Layout.ROBOT_TO_DOCK));
			} else if (t < 6 + door) {
				frame(t, atDoor(1, Layout.ROBOT_TO_DOCK));
			} else {
				frame(t);

				if (this.docking.sinking() == 0) {
					// Seen as missing only a tick later.
					if (t > 8 + door) {
						assertEquals(Docking.FLOOR, before, 0.3);
						return stands;
					}

					continue;
				}

				this.docking.sinks(0, 0, this.at);
			}

			stands += t >= 6 && this.at.y > Docking.HIGH - 0.1 ? 1 : 0;
			assertTrue(this.at.y <= before + 0.07, "it rises again at tick " + t);
			assertTrue(before - this.at.y < 0.4, "it leaps down at tick " + t);
			before = this.at.y;
		}

		throw new AssertionError("it never went in");
	}

	@Test
	void oneSinksWhileItWaitsForTheDoor() {
		int without = comesHome(0);
		assertTrue(without <= 26, "without a wait it stands " + without);

		for (int door : new int[] {17, 34}) {
			this.docking.clear();
			this.docking.port(10, 10, true);
			int with = comesHome(door);
			assertTrue(with <= without, door + " ticks at the door: it stands " + with + " against " + without);
		}
	}

	@Test
	void oneThatIsCalledWhileItSinksComesUpAgain() {
		for (int t = 1; t < 60; t++) {
			frame(t, atDoor(1, Layout.ROBOT_TO_DOCK));
		}

		double before = this.at.y;
		assertTrue(before < Docking.HIGH - 1, "" + before);

		for (int t = 60; t < 300; t++) {
			int x = PORT + (t - 60) * 13;
			frame(t, robot(1, x, PORT, PORT + 20000, PORT, 13, Layout.ROBOT_FLYING));
			assertTrue(this.at.y > before - 0.05 && this.at.y < before + 0.4, "at tick " + t + " from " + before + " to " + this.at.y);
			before = this.at.y;
		}

		assertEquals(Docking.HIGH, before, 0.2);
		assertEquals((PORT + 239 * 13) / 128.0, this.at.x, 0.01);
		assertEquals(0, this.docking.sinking());
	}

	@Test
	void whereManyComeHomeAtOnceNoneIsGoneBeforeItIsDown() {
		double[] y = new double[12];
		java.util.Arrays.fill(y, Docking.HIGH);

		for (int t = 1; t < 400; t++) {
			this.docking.begin(t, 0);

			for (int i = 0; i < y.length && t < 40; i++) {
				if (t > i) {
					SectionFrame.Robot r = atDoor(1 + i, Layout.ROBOT_TO_DOCK);
					this.docking.place(r, MIDDLE, MIDDLE, 0, i, this.at);
					y[i] = this.at.y;
				}
			}

			for (int i = 0; i < this.docking.sinking(); i++) {
				if (this.docking.sinks(i, 0, this.at) >= 0) {
					y[this.docking.light(i)] = this.at.y;
				}
			}
		}

		assertEquals(0, this.docking.sinking());

		for (double last : y) {
			assertEquals(Docking.FLOOR, last, 0.7, java.util.Arrays.toString(y));
		}
	}

	@Test
	void oneThatIsHomeSinksAndIsGone() {
		int left = 60;

		for (int t = 1; t < 7; t++) {
			frame(t, robot(1, PORT - left, PORT, PORT, PORT, 13, Layout.ROBOT_TO_DOCK));
			left = Math.max(0, left - 13);
		}

		frame(7);
		frame(8);
		assertEquals(1, this.docking.sinking());
		double before = Docking.HIGH + 0.2;
		int seen = 0;

		for (int t = 9; t < 200; t++) {
			frame(t);

			if (this.docking.sinking() > 0 && this.docking.sinks(0, 0, this.at) >= 0) {
				assertTrue(this.at.y <= before + 0.01, "it rises again at tick " + t);
				before = this.at.y;
				seen++;
			}
		}

		assertTrue(seen > 60, "only " + seen);
		assertEquals(Docking.FLOOR, before, 0.3);
		assertEquals(0, this.docking.sinking());
	}

	@Test
	void oneThatWasTakenOutByHandDoesNotSink() {
		for (int t = 1; t < 5; t++) {
			frame(t, robot(1, PORT + 5000, PORT, PORT, PORT, 13, Layout.ROBOT_FLYING));
		}

		frame(5);
		frame(6);
		assertEquals(0, this.docking.sinking());
	}

	@Test
	void twoDoNotUseTheOpeningAtOnce() {
		frame(1);
		double near = 99;

		for (int t = 2; t < 300; t++) {
			this.docking.begin(t, 0);
			double[] y = new double[2];

			for (int i = 0; i < 2; i++) {
				this.docking.place(robot(1 + i, PORT + (t - 2) * 13, PORT, PORT + 20000, PORT, 13, Layout.ROBOT_FLYING), (PORT + (t - 2) * 13) / 128.0, MIDDLE, 0, 0, this.at);
				y[i] = this.at.y;
			}

			if (y[0] > Docking.FLOOR + 0.1 && y[1] < Docking.MOUTH) {
				near = Math.min(near, y[0] - y[1]);
			}
		}

		assertTrue(near > -0.01 && near < 99, "" + near);
	}

	@Test
	void thoseThatWaitHangOneAboveAnother() {
		SectionFrame.Robot[] four = new SectionFrame.Robot[4];

		for (int t = 1; t < 120; t++) {
			for (int i = 0; i < 4; i++) {
				four[i] = robot(1 + i, PORT + 1280, PORT, PORT, PORT, 0, t < 3 ? Layout.ROBOT_TO_CHARGE : Layout.ROBOT_WAITING);
			}

			frame(t, four);
		}

		double[] y = new double[4];

		for (int i = 0; i < 4; i++) {
			this.docking.place(four[i], (PORT + 1280) / 128.0, MIDDLE, 0, 0, this.at);
			y[i] = this.at.y;
		}

		java.util.Arrays.sort(y);

		for (int i = 1; i < 4; i++) {
			assertTrue(y[i] - y[i - 1] > 0.6, java.util.Arrays.toString(y));
		}
	}

	@Test
	void oneThatChargesComesDownOnTheCoilWithoutAJump() {
		double before = Double.NaN;

		for (int t = 1; t < 400; t++) {
			int left = Math.max(0, 1500 - t * 13);
			frame(t, robot(1, PORT + 384 + left, PORT + 256, PORT + 384, PORT + 256, left > 0 ? -13 : 0, left > 0 ? Layout.ROBOT_TO_PAD : Layout.ROBOT_CHARGING));

			if (before == before) {
				assertTrue(Math.abs(this.at.y - before) < 0.3, "it jumps at tick " + t);
			}

			before = this.at.y;
			assertEquals(1, this.at.dim, "it is as dark as in the shaft at tick " + t);
		}

		assertTrue(this.at.charges);
		assertEquals(Docking.TIP + Docking.OVER, this.at.y, 0.1);
	}

	@Test
	void anotherWorldStartsOver() {
		frame(1, robot(1, PORT, PORT, PORT, PORT, 0, Layout.ROBOT_CHARGING));
		assertEquals(1, this.docking.remembered());
		this.docking.clear();
		assertEquals(0, this.docking.remembered() + this.docking.ports());
	}
}
