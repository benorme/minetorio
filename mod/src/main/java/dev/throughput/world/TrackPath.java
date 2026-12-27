package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;

/**
 * The line a piece of track follows between its two ends, in tiles. It leaves
 * each end in that end's direction, which the core gives, so every kind of
 * piece is the same curve with different ends.
 */
public final class TrackPath {
	private static final int STEPS = 32;
	/** How high elevated track lies, in tiles. */
	private static final double RAISED = 52 / 16.0;

	/** A place on the line; {@code angle} is the heading in radians clockwise from north. */
	public record At(double x, double y, double z, double angle) {
	}

	private final double[] px = new double[4];
	private final double[] pz = new double[4];
	private final double y0;
	private final double y1;
	/** Distance travelled at each of the steps. */
	private final double[] along = new double[STEPS + 1];

	public TrackPath(ChunkData.Rail r) {
		double ax = r.ax() / (double) Layout.FX;
		double az = r.az() / (double) Layout.FX;
		double bx = r.bx() / (double) Layout.FX;
		double bz = r.bz() / (double) Layout.FX;
		// Handles a third of the way make a circle's arc of the small turns track has.
		double reach = Math.hypot(bx - ax, bz - az) / 3;
		double a = r.aDir() * Math.PI / 8;
		double b = r.bDir() * Math.PI / 8;
		// Directions point out of the piece; the handles go inwards.
		set(0, ax, az);
		set(1, ax - Math.sin(a) * reach, az + Math.cos(a) * reach);
		set(2, bx - Math.sin(b) * reach, bz + Math.cos(b) * reach);
		set(3, bx, bz);
		this.y0 = r.aHigh() ? RAISED : 0;
		this.y1 = r.bHigh() ? RAISED : 0;

		for (int i = 1; i <= STEPS; i++) {
			this.along[i] = this.along[i - 1] + Math.hypot(point(this.px, i / (double) STEPS) - point(this.px, (i - 1) / (double) STEPS),
					point(this.pz, i / (double) STEPS) - point(this.pz, (i - 1) / (double) STEPS));
		}
	}

	private void set(int i, double x, double z) {
		this.px[i] = x;
		this.pz[i] = z;
	}

	private static double point(double[] p, double t) {
		double u = 1 - t;
		return u * u * u * p[0] + 3 * u * u * t * p[1] + 3 * u * t * t * p[2] + t * t * t * p[3];
	}

	private static double slope(double[] p, double t) {
		double u = 1 - t;
		return u * u * (p[1] - p[0]) + 2 * u * t * (p[2] - p[1]) + t * t * (p[3] - p[2]);
	}

	public double length() {
		return this.along[STEPS];
	}

	public boolean raised() {
		return this.y0 > 0 || this.y1 > 0;
	}

	public At at(double distance) {
		int i = 1;

		while (i < STEPS && this.along[i] < distance) {
			i++;
		}

		double part = (distance - this.along[i - 1]) / Math.max(1e-9, this.along[i] - this.along[i - 1]);
		double t = Math.clamp((i - 1 + part) / STEPS, 0, 1);
		// Ramps ease in and out.
		double y = this.y0 + (this.y1 - this.y0) * t * t * (3 - 2 * t);
		return new At(point(this.px, t), y, point(this.pz, t), Math.atan2(slope(this.px, t), -slope(this.pz, t)));
	}

	/** Marks every tile of a sim chunk that the track, two tiles wide, lies on. */
	void mark(boolean[] tiles, int cx, int cz) {
		for (double s = 0; s <= length(); s += 0.25) {
			At p = at(s);

			for (double side = -0.95; side <= 0.96; side += 0.475) {
				int x = (int) Math.floor(p.x + Math.cos(p.angle) * side);
				int z = (int) Math.floor(p.z + Math.sin(p.angle) * side);

				if (x >> 5 == cx && z >> 5 == cz) {
					tiles[ChunkData.index(x, z)] = true;
				}
			}
		}
	}
}
