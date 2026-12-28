package dev.throughput.client.screen;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import java.util.function.IntToDoubleFunction;
import org.junit.jupiter.api.Test;

/** The lines of a graph, painted as a graphics card would and measured. */
class GraphTest {
	private static final double STEP = 120;
	private static final float THICK = 1.75f;

	private static double[] points(int n, IntToDoubleFunction f) {
		double[] v = new double[n];
		Arrays.setAll(v, f);
		return v;
	}

	/** How solid every pixel is; what is drawn over something covers it as in the game. */
	private static double[][] paint(double[] points, int w, int h) {
		Graph g = new Graph();
		Graph.Line l = new Graph.Line(-1, "", points);
		g.set(0, STEP, STEP, 300 * STEP, 1, List.of(l));
		Graph.Mesh m = g.shape(l, w, h, THICK);
		assertEquals(0, m.n % 12);
		return cover(m, w, h);
	}

	static double[][] cover(Graph.Mesh m, int w, int h) {
		double[][] out = new double[h][w];

		for (int q = 0; q < m.n; q += 12) {
			for (int[] t : new int[][] {{0, 1, 2}, {2, 3, 0}}) {
				float ax = m.v[q + t[0] * 3], ay = m.v[q + t[0] * 3 + 1], aa = m.v[q + t[0] * 3 + 2];
				float bx = m.v[q + t[1] * 3], by = m.v[q + t[1] * 3 + 1], ba = m.v[q + t[1] * 3 + 2];
				float cx = m.v[q + t[2] * 3], cy = m.v[q + t[2] * 3 + 1], ca = m.v[q + t[2] * 3 + 2];
				double area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);

				// The other way round is a back, and is not drawn.
				if (area >= 0) {
					continue;
				}

				for (int y = (int) Math.max(0, Math.min(ay, Math.min(by, cy)) - 1); y < Math.min(h, Math.max(ay, Math.max(by, cy)) + 1); y++) {
					for (int x = (int) Math.max(0, Math.min(ax, Math.min(bx, cx)) - 1); x < Math.min(w, Math.max(ax, Math.max(bx, cx)) + 1); x++) {
						double px = x + 0.5 - ax;
						double py = y + 0.5 - ay;
						double b = (px * (cy - ay) - py * (cx - ax)) / area;
						double c = ((bx - ax) * py - (by - ay) * px) / area;

						if (b >= 0 && c >= 0 && b + c < 1) {
							double a = aa + b * (ba - aa) + c * (ca - aa);
							out[y][x] = a + (1 - a) * out[y][x];
						}
					}
				}
			}
		}

		return out;
	}

	private static double column(double[][] p, int x) {
		return Arrays.stream(p).mapToDouble(r -> r[x]).sum();
	}

	@Test
	void aLineIsEquallyThickHoweverItLies() {
		double[][] level = paint(points(300, i -> 4.7), 900, 300);
		double[][] slanting = paint(points(300, i -> i / 30.0), 900, 300);
		double steep = (300 - THICK - 1) / 900 * 300 / 299.0;

		for (int x = 30; x < 870; x++) {
			assertEquals(THICK, column(level, x), 0.05, "level at " + x);
			assertEquals(THICK * Math.hypot(1, steep), column(slanting, x), 0.12, "slanting at " + x);
		}
	}

	@Test
	void slantsHaveNoSteps() {
		double[][] p = paint(points(300, i -> i / 30.0), 900, 300);
		double before = Double.NaN;

		for (int x = 30; x < 870; x++) {
			double at = 0;

			for (int y = 0; y < 300; y++) {
				at += y * p[y][x];
			}

			at /= column(p, x);

			if (!Double.isNaN(before)) {
				// Every column is a third of a pixel higher than the last, and none keeps its place.
				assertEquals(1 / 3.0, before - at, 0.12, "at " + x);
			}

			before = at;
		}
	}

	@Test
	void noPeakIsLostWhereSeveralPointsFallOnOnePixel() {
		for (int w : new int[] {900, 300, 97, 40}) {
			for (int peak = 60; peak < 80; peak++) {
				int at = peak;
				double[][] p = paint(points(300, i -> i == at ? 10 : 1), w, 200);
				double top = 0;

				for (int x = 0; x < w; x++) {
					top = Math.max(top, Math.max(p[1][x], p[2][x]));
				}

				assertTrue(top > 0.4, "the peak at " + at + " does not reach the top in " + w + " pixels: " + top);
			}
		}
	}

	@Test
	void theHighestPointLiesAtTheTopWhateverItIs() {
		for (double peak : new double[] {0.07, 9, 65_100, 1.01e9}) {
			double[][] p = paint(points(300, i -> i == 150 ? peak : peak / 3), 900, 200);
			double[] row = Arrays.stream(p).mapToDouble(r -> Arrays.stream(r).max().orElse(0)).toArray();
			assertTrue(Math.max(row[1], row[2]) > 0.4, "of " + peak + " nothing reaches the top");
		}
	}

	@Test
	void theScaleGrowsAtOnceAndShrinksOnlyWhenThereIsMuchRoom() {
		Graph.Scale s = new Graph.Scale();
		s.start(1000);
		s.aim(900, false, 0);
		assertEquals(1000, s.at(1000), "a little less moves nothing");
		s.aim(1100, false, 1000);
		assertEquals(1100, s.at(1000), "more is never cut off");
		s.aim(500, false, 2000);
		assertEquals(1100, s.at(2000));
		assertTrue(s.at(2125) < 1100 && s.at(2125) > 500);
		assertEquals(500, s.at(2250), 1e-9, "a quarter of a second");
		// Another line is now the highest: the scale fits it, however little it differs.
		s.aim(480, true, 3000);
		assertEquals(480, s.at(3250), 1e-9);
		// Growing again on the way down.
		s.aim(100, false, 4000);
		s.aim(300, false, 4240);
		assertEquals(300, s.at(4240), 1e-9);
		s.aim(0, true, 5000);
		assertEquals(300, s.at(6000), 1e-9, "nothing has no scale");
	}

	@Test
	void theGridStandsAtRoundNumbers() {
		assertEquals(20_000, Graph.grid(65_100, 5), 1e-6);
		assertEquals(10_000, Graph.grid(50_000, 5), 1e-6);
		assertEquals(50_000, Graph.grid(120_000, 4), 1e-6);
		assertEquals(0.1, Graph.grid(0.3, 3), 1e-9);

		for (double top = 0.01; top < 1e12; top *= 1.037) {
			for (int most = 3; most <= 5; most++) {
				double lines = Math.floor(top / Graph.grid(top, most) * (1 + 1e-9));
				assertTrue(lines >= 1 && lines <= most, top + ": " + lines + " of " + most);
			}
		}

		assertEquals("20k 1.5M 50 0.2", String.join(" ", Graph.Unit.PER_MINUTE.figure(20_000, 6e4), Graph.Unit.PER_MINUTE.figure(1.5e6, 2e6), Graph.Unit.PER_MINUTE.figure(50, 80),
				Graph.Unit.PER_MINUTE.figure(0.2, 0.7)));
		assertEquals("GW 0.5 1.5", String.join(" ", Graph.Unit.WATT.name(1.9e9), Graph.Unit.WATT.figure(5e8, 1.9e9), Graph.Unit.WATT.figure(1.5e9, 1.9e9)));
	}

	@Test
	void theLineReachesBothEdges() {
		double[][] p = paint(points(300, i -> 3 + Math.sin(i / 9.0)), 700, 200);
		assertTrue(column(p, 0) > 1.5 && column(p, 699) > 1.5);
		// Of a young world there is less, and what is not known is not drawn.
		double[][] young = paint(points(30, i -> 3), 700, 200);
		assertTrue(column(young, 600) == 0 && column(young, 640) > 1.5);
	}

	/**
	 * As a player presses one button after the other when a factory has just begun: 1625 a minute go through it, and that is what
	 * the list says, the points of the graph and its line, whatever part of a step the first and the last of them stand for.
	 */
	@Test
	void shortlyAfterTheStartTheGraphSaysWhatTheListSays() {
		double[] steps = {1, 12, 120, 720, 7200, 36_000, 180_000, 720_000};
		double pace = 1625 / 3600.0;

		for (int r = 0; r < steps.length; r++) {
			double step = steps[r];

			for (double now : new double[] {1, 5, 7, 13, 300, 1800, 1805, 7000, 36_004, 36_005, 36_006, 40_000, 72_005, 100_000}) {
				// As the core tells it: the first point has the ticks before the ring began as well.
				double begun = Math.floor((now - r) / step) * step + r;
				List<Double> ticks = new java.util.ArrayList<>();

				if (now >= r + step) {
					ticks.add(step + r);

					for (double t = 2 * step + r; t <= now && ticks.size() < 300; t += step) {
						ticks.add(step);
					}

					if (now > begun) {
						ticks.add(now - begun);
					}
				} else {
					ticks.add(now);
				}

				com.google.gson.JsonArray counts = new com.google.gson.JsonArray();
				ticks.forEach(t -> counts.add(t * pace));
				double last = ticks.getLast();
				double[] rates = StatisticsScreen.rates(counts, 3600, ticks.getFirst(), step, last);

				for (double v : rates) {
					assertEquals(1625, v, 1e-6, "ring " + r + " at " + now);
				}

				Graph g = new Graph();
				g.set(now, step, last, 300 * step, 1, List.of(new Graph.Line(-1, "", rates)));
				assertEquals(1625, g.top(), 1e-6, "ring " + r + " at " + now);
			}
		}
	}
}
