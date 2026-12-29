package dev.throughput.client.render;

import java.util.Arrays;

/**
 * The electricity between a roboport's coils and the feet of the robots that charge over them. Laid out anew every few ticks, never twice the
 * same; in between the GPU lets it die down by itself. Only of robots near the camera. Render thread.
 */
final class Arcs {
	/** Ticks from one lot to the next, and how long an arc is there: each lasts into the next lot. */
	private static final int EVERY = 5;
	private static final int LASTS = 8;
	/** At most so many robots, and arcs to each. */
	private static final int MOST = 256;
	private static final int EACH = 2;
	/** Of a robot: how far its feet are from its middle, in blocks. */
	private static final float FEET = 4.6f / 16;
	private static final int N = 4;

	final Shots.Volley volley = new Shots.Volley();
	/** What the volley counts from. */
	double x;
	double z;
	private double[] robots = new double[8 * N];
	private int charging;
	private long laid = Long.MIN_VALUE;

	void begin() {
		this.charging = 0;
	}

	void charges(int id, double x, double y, double z) {
		if (this.charging == MOST) {
			return;
		}

		if (this.robots.length == this.charging * N) {
			this.robots = Arrays.copyOf(this.robots, this.robots.length * 2);
		}

		int at = this.charging++ * N;
		this.robots[at] = x;
		this.robots[at + 1] = y;
		this.robots[at + 2] = z;
		this.robots[at + 3] = id;
	}

	/** @return whether there are others than before. */
	boolean end(Shots.Pictures pictures, long tick) {
		if (tick >= this.laid && tick < this.laid + EVERY) {
			return false;
		}

		this.laid = tick;
		boolean had = this.volley.count > 0;
		this.volley.begin(this.charging * EACH, tick);

		if (this.charging == 0) {
			return had;
		}

		this.x = this.robots[0];
		this.z = this.robots[2];

		for (int i = 0; i < this.charging; i++) {
			float rx = (float) (this.robots[i * N] - this.x);
			float ry = (float) this.robots[i * N + 1];
			float rz = (float) (this.robots[i * N + 2] - this.z);

			for (int k = 0; k < EACH; k++) {
				long h = ((long) this.robots[i * N + 3] * 31 + k + tick * 7919) * 0x9E3779B97F4A7C15L >>> 40;

				// Now and then there is one less.
				if ((h & 7) == 0) {
					continue;
				}

				double foot = Math.PI / 4 + (h >> 3 & 3) * Math.PI / 2;
				this.volley.arc(pictures, rx, Docking.TIP + 0.03f, rz, rx + FEET * (float) Math.cos(foot), ry + 0.06f, rz + FEET * (float) Math.sin(foot), tick + (h >> 5 & 1), LASTS);
			}
		}

		return true;
	}

	void clear() {
		this.charging = 0;
		this.volley.count = 0;
		this.laid = Long.MIN_VALUE;
	}
}
