package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import org.junit.jupiter.api.Test;

/** One bumps into carriages, stands on them and slides along them, at any angle. */
class CarriageTest {
	private static final double R = 0.3;
	private static final double TALL = 1.8;

	private static Carriage named(String name) {
		return Carriage.of(new Protos.EntityProto(name, 2, 6, 3, 0, Layout.CLASS_STOCK, 0, 0));
	}

	/** Somebody of the game's size who falls and walks: 20 steps a second. */
	private static final class Walker {
		final Carriage c;
		final Carriage.Place at;
		double x;
		double y;
		double z;
		double fall;
		boolean ground;

		Walker(Carriage c, Carriage.Place at, double east, double up, double south) {
			this.c = c;
			this.at = at;
			this.x = at.x() + east * at.cos() - south * at.sin();
			this.y = at.y() + up;
			this.z = at.z() + east * at.sin() + south * at.cos();
		}

		/** So far a step to the carriage's own east and south; stops on the ground, and never sinks into it. */
		void walk(int steps, double east, double south) {
			for (int i = 0; i < steps; i++) {
				this.fall = this.ground ? -0.0784 : (this.fall - 0.08) * 0.98;
				double[] step = {east * this.at.cos() - south * this.at.sin(), this.fall, east * this.at.sin() + south * this.at.cos()};
				this.c.stop(this.at, this.x, this.y, this.z, TALL, R, this.ground, step);
				double floor = this.at.y() - this.y;
				this.ground = step[1] > this.fall || step[1] <= floor;
				this.x += step[0];
				this.y += Math.max(step[1], floor);
				this.z += step[2];
			}
		}

		double east() {
			return this.at.east(this.x - this.at.x(), this.z - this.at.z());
		}

		double south() {
			return this.at.south(this.x - this.at.x(), this.z - this.at.z());
		}

		double up() {
			return this.y - this.at.y();
		}
	}

	private static final double[] TURNS = {0, 0.25, 0.5, 0.75, 0.125, 0.0625, 0.31, 0.977};

	@Test
	void nobodyFallsThroughARoof() {
		for (double turns : TURNS) {
			Carriage.Place at = Carriage.Place.of(100.25, 65, -31.5, turns, 0);

			for (double from : new double[] {5, 8, 40}) {
				Walker w = new Walker(named("locomotive"), at, 0.4, from, 1.3);
				w.walk(80, 0, 0);
				assertEquals(4.25, w.up(), 1e-6, "on the engine, fallen from " + from + ", turned " + turns);
				assertTrue(w.ground);
				assertTrue(w.c.bears(at, w.x, w.y, w.z, R, 0.05));
			}
		}
	}

	@Test
	void nobodyWalksThroughASide() {
		for (double turns : TURNS) {
			Carriage.Place at = Carriage.Place.of(-8, 65, 12.75, turns, 0);
			Walker w = new Walker(named("cargo-wagon"), at, 6, 0, 1.3);
			w.walk(60, -0.21, 0);
			assertEquals(2 + R, w.east(), 1e-5, "against its side, turned " + turns);
			w.walk(20, -0.15, -0.15);
			assertEquals(2 + R, w.east(), 1e-5, "still, sliding along");
			assertEquals(1.3 - 20 * 0.15, w.south(), 1e-5, "as fast as one walks along it");
			w.walk(60, -0.15, -0.15);
			assertTrue(w.east() < 0, "round its end one goes on");
			assertEquals(0, w.up(), 1e-9);
			// And nobody at a run, with a leap of a block a step.
			Walker fast = new Walker(named("cargo-wagon"), at, 0.1, 0, -20);
			fast.walk(40, 0, 1.7);
			assertEquals(-6 - R, fast.south(), 1e-5, "against its end, turned " + turns);
		}
	}

	@Test
	void anOpenWagonIsATub() {
		for (double turns : TURNS) {
			Carriage.Place at = Carriage.Place.of(7, 65, 7, turns, 0);
			Walker w = new Walker(named("cargo-wagon"), at, 0, 6, 0);
			w.walk(60, 0, 0);
			assertEquals(1.75, w.up(), 1e-6, "on its floor");
			w.walk(40, 0.2, 0);
			assertEquals(1 - R, w.east(), 1e-5, "against its wall from inside");
			assertEquals(1.75, w.up(), 1e-6);
		}
	}

	@Test
	void aLowEdgeIsAStep() {
		Carriage.Place at = Carriage.Place.of(0, 65, 0, 0.125, 0);
		Walker w = new Walker(named("fluid-wagon"), at, 0, 6, -4);
		w.walk(60, 0, 0);
		assertEquals(4.25, w.up(), 1e-6);
		w.walk(40, 0, 0.1);
		assertEquals(4.5, w.up(), 1e-6, "from the tank up to what is over its middle");
	}

	@Test
	void whoeverIsInsideGetsOut() {
		Carriage.Place at = Carriage.Place.of(0, 65, 0, 0.1, 0);
		Walker w = new Walker(named("locomotive"), at, 0.5, 0, 0.5);
		w.walk(40, 0.2, 0);
		assertTrue(w.east() > 2 + R, "out at the side: " + w.east());
		assertEquals(0, w.up(), 1e-9, "and not lifted onto the roof");
	}

	/** A train goes into a bend: its side comes a little nearer at each tick, and whoever stands there gives way. */
	@Test
	void theSideOfATrainMovesOneAside() {
		Carriage c = named("cargo-wagon");
		double x = 2.35;

		for (int i = 0; i < 40; i++) {
			double[] step = {0, -0.0784, 0};
			c.stop(Carriage.Place.of(0.05 * i, 65, 0, 0, 0), x, 65, 1.3, TALL, R, true, step);
			x += step[0];
		}

		assertTrue(x >= 0.05 * 39 + 2 + R - 0.06, "beside it, not in it: " + x);
	}

	@Test
	void oneIsTakenAlong() {
		Carriage.Place before = Carriage.Place.of(10, 65, 10, 0, 0);
		Carriage.Place now = Carriage.Place.of(13, 66, 10, 0.25, 0);
		double[] to = now.carry(before, 11, 69.25, 8);
		// One block east and two ahead of its middle; it has turned to face east.
		assertEquals(15, to[0], 1e-9);
		assertEquals(70.25, to[1], 1e-9);
		assertEquals(11, to[2], 1e-9);
		assertFalse(named("locomotive").bears(now, 10, 69.25, 20, R, 0.05), "nobody beside it is");
	}

	/** On a ramp of raised track: one stands as high as the roof is there, walks up it, and passes below where there is room. */
	@Test
	void aSlopeIsWalkedUp() {
		double tilt = Math.atan(0.2) / 2 / Math.PI;
		Carriage c = named("locomotive");
		Carriage.Place at = Carriage.Place.of(3, 65, 3, 0.25, tilt);
		Walker w = new Walker(c, at, 0, 9, 3.2);
		w.walk(80, 0, 0);
		// The higher of the blocks under somebody 3.2 behind the middle.
		assertEquals(4.25 - 0.2 * 2.5, w.up(), 1e-6);
		w.walk(50, 0, -0.1);
		assertEquals(4.25 + 0.2 * 2.5, w.up(), 1e-6, "five blocks ahead, one higher");
		Carriage.Place high = Carriage.Place.of(3, 65 + 3, 3, 0.25, tilt);
		double[] step = {0, 0, 0.5};
		c.stop(high, 3 + 4.5, 65, 0.2, TALL, R, true, step);
		assertEquals(0.5, step[2], 1e-9, "below its front");
		double[] back = {0, 0, 0.5};
		c.stop(Carriage.Place.of(3, 65 + 2, 3, 0.25, tilt), 3 - 4.5, 65, 0.65, TALL, R, true, back);
		assertEquals(0.05, back[2], 1e-6, "but not through its lower end");
	}

	/** Two wagons with a gap between them come along, slowly or at full speed: whoever is on the track goes along a little and off it, and is in neither at any time. */
	@Test
	void whoeverIsOnTheTrackIsPushedOffIt() {
		Carriage c = named("cargo-wagon");

		for (double turns : TURNS) {
			double sin = Math.sin(turns * 2 * Math.PI);
			double cos = Math.cos(turns * 2 * Math.PI);

			for (double speed : new double[] {0.05, 0.3, 0.9, 2.5, 8.3}) {
				for (double east : new double[] {-2.2, -1, 0, 0.7, 2.1}) {
					for (double walks : new double[] {0, -0.21}) {
						// In its own frame at the start: just before the first one, or between the two.
						for (double south : new double[] {-9, 7}) {
							String what = "turned " + turns + ", at " + speed + " a tick, from " + east + ", " + south + ", walking " + walks;
							double x = east * cos - south * sin;
							double z = east * sin + south * cos;
							double[] gone = new double[2];

							for (int t = 1; t < 40 + 40 / speed; t++) {
								double[] step = {walks * cos, -0.0784, walks * sin};

								for (int k = 0; k < 2; k++) {
									Carriage.Place was = Carriage.Place.of(sin * speed * (t - 1) - 14 * k * sin, 65, -cos * speed * (t - 1) + 14 * k * cos, turns, 0);
									Carriage.Place at = Carriage.Place.of(sin * speed * t - 14 * k * sin, 65, -cos * speed * t + 14 * k * cos, turns, 0);
									c.stop(was, x, z, at, x, 65, z, TALL, R, true, step);
								}

								x += step[0];
								z += step[2];
								gone[0] += step[0];
								gone[1] += step[2];

								for (int k = 0; k < 2; k++) {
									Carriage.Place at = Carriage.Place.of(sin * speed * t - 14 * k * sin, 65, -cos * speed * t + 14 * k * cos, turns, 0);
									double e = Math.abs(at.east(x - at.x(), z - at.z()));
									double o = Math.abs(at.south(x - at.x(), z - at.z()));
									assertTrue(e > 2 + R - 1e-5 || o > 6 + R - 1e-5, what + ": in tick " + t + " inside, " + e + " across and " + o + " along");
								}
							}

							double along = gone[0] * sin - gone[1] * cos;
							assertTrue(along < 30 + speed && along > -1e-6, what + ": taken along " + along);

							if (walks == 0) {
								assertEquals(2 + R, Math.abs(x * cos + z * sin), 0.01 + (speed > 8 ? 2 : 0), what + ": beside the track");
							}
						}
					}
				}
			}
		}
	}
}
