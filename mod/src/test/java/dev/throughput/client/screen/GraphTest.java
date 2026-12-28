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
	void theLineReachesBothEdges() {
		double[][] p = paint(points(300, i -> 3 + Math.sin(i / 9.0)), 700, 200);
		assertTrue(column(p, 0) > 1.5 && column(p, 699) > 1.5);
		// Of a young world there is less, and what is not known is not drawn.
		double[][] young = paint(points(30, i -> 3), 700, 200);
		assertTrue(column(young, 600) == 0 && column(young, 640) > 1.5);
	}
}
