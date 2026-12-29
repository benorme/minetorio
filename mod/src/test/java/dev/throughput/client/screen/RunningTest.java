package dev.throughput.client.screen;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import java.util.List;
import org.junit.jupiter.api.Test;

/** The bars of a machine's menu in 144 pictures a second, of which the core answers only some. */
class RunningTest {
	private static final int DIG = 240;

	/** What the core says of a drill that takes {@code DIG} ticks for a piece and gets {@code each} more with it. */
	private static EntityDetail drill(long tick, double jobs, int status, int clock, double each) {
		return detail(tick, jobs % 1, each * jobs % 1, status, clock, DIG, each);
	}

	private static EntityDetail detail(long tick, double job, double bonus, int status, int clock, int length, double each) {
		return new EntityDetail(0, null, Layout.CLASS_DRILL, 0, (int) (job * 65536), -1, 0, 0, (int) (bonus * 10000), 0, clock, 0, (long) length << 20, 0, status, List.of(),
				List.of(new EntityDetail.Fact(Layout.FACT_PRODUCTIVITY, Layout.UNIT_FRACTION, Math.round(each * 65536)),
						new EntityDetail.Fact(Layout.FACT_TICK, Layout.UNIT_TICKS, tick)), List.of());
	}

	@Test
	void barsMoveWithEveryPictureAndNeverBack() {
		for (int clock : new int[] {65535, 65535 / 3}) {
			double speed = clock / 65535.0 / DIG;
			double before = -1;
			double bonusBefore = -1;
			int ends = 0;
			int fills = 0;

			for (int picture = 1; picture < 144 * 30; picture++) {
				double now = picture * 60 / 144.0;
				// An answer every three ticks, which is up to two more on its way.
				long told = Math.max(0, ((long) now - 2) / 3 * 3);
				EntityDetail d = drill(told, told * speed, clock == 65535 ? Layout.STATUS_WORKING : Layout.STATUS_LOW_POWER, clock, 3.4);
				double job = Running.job(d, now);
				double bonus = Running.bonus(d, now);
				double real = now * speed;

				// At the end of a job it stays full until the core has said that the next has begun.
				if ((long) real == (long) (told * speed)) {
					assertEquals(real % 1, job, 2e-4);

					// So does what comes free: it empties with the core's word that the piece is there.
					if ((long) (real * 3.4) == (long) (told * speed * 3.4)) {
						assertEquals(real * 3.4 % 1, bonus, 1e-3);
					} else {
						assertEquals(1, bonus, 1e-9);
					}
				} else {
					assertEquals(1, job, 1e-9);
				}

				if (before >= 0) {
					double step = job - before;

					if (step < -1e-4) {
						ends++;
						assertEquals(1, before, 1e-9);
					} else {
						// No standing still and no leap.
						assertTrue(job == 1 || Math.abs(step - 60 / 144.0 * speed) < 2e-4, step + " at " + now);
					}

					if (bonus < bonusBefore - 1e-3) {
						fills++;
						// The core tells it in ten thousandths, and at the end of a job it stands where it was told.
						assertEquals(1, bonusBefore, 1e-3);
					}
				}

				before = job;
				bonusBefore = bonus;
			}

			assertEquals((int) (1800 * speed), ends, 1);
			assertEquals((int) (1800 * speed * 3.4), fills, 1);
		}
	}

	@Test
	void aMachineThatStandsStandsInItsMenu() {
		for (int status : new int[] {Layout.STATUS_NO_POWER, Layout.STATUS_NO_FUEL, Layout.STATUS_WAIT_INPUT, Layout.STATUS_WAIT_OUTPUT, Layout.STATUS_NO_TASK}) {
			EntityDetail d = drill(100, 0.4, status, 65535, 3.4);
			assertEquals(0.4, Running.job(d, 130), 1e-4);
			assertEquals(0.4 * 3.4 % 1, Running.bonus(d, 130), 1e-3);
		}

		// Full, and nowhere to put what is free: not empty.
		assertEquals(1, Running.bonus(detail(100, 0, 1, Layout.STATUS_WAIT_OUTPUT, 65535, DIG, 3.4), 200));
	}

	@Test
	void nothingIsMadeUp() {
		// No answer for a long time: it does not run on by itself.
		assertEquals(0.1 + 20.0 / DIG, Running.job(drill(100, 0.1, Layout.STATUS_WORKING, 65535, 0), 100_000), 1e-4);
		// Of an older tick than the clock of the pictures says, or without a job.
		assertEquals(0.1, Running.job(drill(100, 0.1, Layout.STATUS_WORKING, 65535, 0), 99.5), 1e-4);
		assertEquals(0, Running.job(detail(100, 0, 0, Layout.STATUS_WORKING, 65535, 0, 0), 110));
		assertEquals(0, Running.bonus(drill(100, 0.1, Layout.STATUS_WORKING, 65535, 0), 105));
	}
}
