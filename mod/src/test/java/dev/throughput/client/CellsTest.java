package dev.throughput.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Random;
import org.junit.jupiter.api.Test;

/** Tiles gathered into rectangles: all of them, none twice, and lines round them. */
class CellsTest {
	private static double area(float[] r) {
		double out = 0;

		for (int i = 0; i < r.length; i += 4) {
			out += (double) (r[i + 2] - r[i]) * (r[i + 3] - r[i + 1]);
		}

		return out;
	}

	@Test
	void aSquareIsOnePiece() {
		Cells c = new Cells(20);
		c.add(2, 3, 7, 8);
		assertEquals(4, c.sheets().length);
		assertEquals(25, area(c.sheets()));
		assertEquals(4 * 5 * 0.1 - 4 * 0.01, area(c.edges(0.1f)), 1e-4);
	}

	@Test
	void whatIsTouchedCountsWhole() {
		Cells c = new Cells(8);
		c.add(1.5, 1.5, 3.5, 2.5);
		assertEquals(6, area(c.sheets()));
	}

	@Test
	void whatLiesOutsideIsCutOff() {
		Cells c = new Cells(8);
		c.add(-5, -5, 2, 2);
		c.add(20, 20, 30, 30);
		assertEquals(4, area(c.sheets()));
	}

	@Test
	void manyThatOverlap() {
		Random random = new Random(7);

		for (int turn = 0; turn < 50; turn++) {
			Cells c = new Cells(40);

			for (int i = 0; i < 12; i++) {
				int x = random.nextInt(40);
				int z = random.nextInt(40);
				c.add(x, z, x + 1 + random.nextInt(9), z + 1 + random.nextInt(9));
			}

			int[] times = new int[40 * 40];
			float[] r = c.sheets();

			for (int i = 0; i < r.length; i += 4) {
				for (int z = (int) r[i + 1]; z < r[i + 3]; z++) {
					for (int x = (int) r[i]; x < r[i + 2]; x++) {
						times[z * 40 + x]++;
					}
				}
			}

			int sides = 0;

			for (int z = 0; z < 40; z++) {
				for (int x = 0; x < 40; x++) {
					assertEquals(c.at(x, z) ? 1 : 0, times[z * 40 + x]);
					sides += !c.at(x, z) ? 0 : (c.at(x - 1, z) ? 0 : 1) + (c.at(x + 1, z) ? 0 : 1) + (c.at(x, z - 1) ? 0 : 1) + (c.at(x, z + 1) ? 0 : 1);
				}
			}

			// Outer corners are shared by two lines.
			double lines = area(c.edges(0.01f));
			assertTrue(lines <= sides * 0.01 + 1e-3 && lines > sides * 0.01 * 0.95, lines + " for " + sides + " sides");
		}
	}

	@Test
	void whereSeveralLieOverOneAnotherIsTakenOnce() {
		Random random = new Random(5);
		Cells[] all = {new Cells(40), new Cells(40), new Cells(40)};

		for (int i = 0; i < 12; i++) {
			int x = random.nextInt(40);
			int z = random.nextInt(40);
			all[i % 3].add(x, z, x + 3 + random.nextInt(12), z + 3 + random.nextInt(12));
		}

		double[] of = new double[3];

		for (int which = 1; which < 8; which++) {
			Cells just = Cells.just(all, which);

			for (int k = 0; just != null && k < 3; k++) {
				of[k] += (which >> k & 1) * area(just.sheets());
			}

			for (int i = 0; just != null && i < 1600; i++) {
				for (int k = 0; k < 3; k++) {
					assertTrue(!just.at(i % 40, i / 40) || all[k].at(i % 40, i / 40) == ((which >> k & 1) != 0));
				}
			}
		}

		for (int k = 0; k < 3; k++) {
			assertEquals(area(all[k].sheets()), of[k]);
		}

		assertNull(Cells.just(new Cells[] {new Cells(4)}, 1));
	}

	/** One sheet looks as all of them do that it stands for, over whatever it lies. */
	@Test
	void oneSheetHasTheColourOfAll() {
		for (float seen : new float[] {1, 0.5f}) {
			for (int kinds = 1; kinds < 64; kinds++) {
				int one = Beyond.sheet(kinds, seen);

				for (int ground : new int[] {0, 0x60, 0xFF}) {
					for (int shift = 0; shift < 24; shift += 8) {
						double each = ground;

						for (int k = 0; k < 6; k++) {
							int sheet = Beyond.sheet(1 << k, seen);
							each = (kinds >> k & 1) == 0 ? each : over(each, sheet, shift);
						}

						assertEquals(each, over(ground, one, shift), 1.6, kinds + " over " + ground);
					}
				}
			}
		}
	}

	private static double over(double ground, int argb, int shift) {
		double a = (argb >>> 24) / 255.0;
		return ground * (1 - a) + (argb >> shift & 0xFF) * a;
	}

	@Test
	void aSquareRoundAnotherLeavesItOut() {
		Beyond.Square small = new Beyond.Square(-3, -2, 4, 5);
		Beyond.Square large = new Beyond.Square(-10, -10, 11, 12);
		assertEquals(49, area(small.around(null)));
		assertEquals(21 * 22 - 49, area(large.around(small)));
		assertEquals(0, area(large.around(large)));
	}
}
