package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Entity;

/**
 * What one bumps into of a carriage. It moves and stands at any angle, so it has no blocks: the
 * columns of its model are asked instead, in its own frame, in which they lie along the axes. So
 * one slides along its side however the track runs, stands on its roof as high as it is drawn, and
 * in the tub of an open wagon. All in blocks.
 */
public final class Carriage {
	/** As the game has it for whoever walks. */
	private static final double STEP = 0.6;
	private static final double EPS = 1e-6;
	/** The gun of an artillery wagon, in blocks. */
	private static final int HIGHEST = 7;
	private static final double NONE = Double.NEGATIVE_INFINITY;
	/** How far in somebody is still moved out, and by how much in a tick. */
	private static final double SHALLOW = 0.8;
	private static final double PUSH = 0.25;
	/** How far its end takes somebody along for each block it moves them aside. */
	private static final double PLOUGH = 4;

	/** Of the footprint, facing north, and how high each block of it stands. */
	private final int w;
	private final int l;
	private final float[] up;
	private final float top;

	Carriage(int w, int l, float[] up) {
		this.w = w;
		this.l = l;
		this.up = up;
		float top = 0;

		for (float h : up) {
			top = Math.max(top, h);
		}

		this.top = top;
	}

	/** What has no model is a box, as every machine is then. */
	public static Carriage of(Protos.EntityProto p) {
		ModelInfo m = ModelInfo.of(p.name());
		return m == null ? new Carriage(Scale.block(p.w()), Scale.block(p.h()), Volume.filled(p).heights()) : new Carriage(Scale.block(m.w()), Scale.block(m.h()), Volume.filled(new Protos.EntityProto(p.name(), m.w(), m.h(), p.height(), 0, p.entityClass(), 0, 0)).heights());
	}

	/** Whether there may be a train under somebody in the air: something of ours, such as its track, no deeper than the highest of them is. */
	public static boolean overTrack(Entity entity) {
		BlockPos at = entity.blockPosition();

		for (BlockPos pos : BlockPos.betweenClosed(at.offset(-2, -HIGHEST, -2), at.offset(2, -1, 2))) {
			if (entity.level().getBlockState(pos).is(Throughput.PART)) {
				return true;
			}
		}

		return false;
	}

	/** Where one stands: its middle on the ground, where its front points, clockwise from north, and how much higher that is, a block. */
	public record Place(double x, double y, double z, double sin, double cos, double rise) {
		/** {@code turns} and {@code tilt} in turns. */
		public static Place of(double x, double y, double z, double turns, double tilt) {
			return new Place(x, y, z, Math.sin(turns * 2 * Math.PI), Math.cos(turns * 2 * Math.PI), Math.tan(tilt * 2 * Math.PI));
		}

		/** From the world's ways into its own: east, and south, as if it faced north. */
		double east(double dx, double dz) {
			return dx * this.cos + dz * this.sin;
		}

		double south(double dx, double dz) {
			return dz * this.cos - dx * this.sin;
		}

		/** Where somebody comes to be who stood so on it when it was at {@code before}: x, y and z. */
		public double[] carry(Place before, double px, double py, double pz) {
			double east = before.east(px - before.x, pz - before.z);
			double south = before.south(px - before.x, pz - before.z);
			double up = py - before.y + before.rise * south;
			return new double[] {this.x + east * this.cos - south * this.sin, this.y - this.rise * south + up, this.z + east * this.sin + south * this.cos};
		}
	}

	/** How high its highest block stands on level track. */
	public float top() {
		return this.top;
	}

	/** How high one of its blocks stands on a slope of {@code rise}, or {@link #NONE}, also if somebody up to {@code head} passes below it. */
	private double up(int i, int j, double rise, double head) {
		double lift = rise * (this.l / 2.0 - j - 0.5);
		float h = this.up[j * this.w + i];
		return h <= 0 || lift >= head ? NONE : h + lift;
	}

	/** How high it stands under a body {@code r} to each side, or {@link #NONE} beside it. */
	private double under(double a, double b, double r, double rise, double head, double most) {
		double high = NONE;

		for (int j = Math.max(0, (int) Math.floor(b - r + EPS)); j < this.l && j < b + r - EPS; j++) {
			for (int i = Math.max(0, (int) Math.floor(a - r + EPS)); i < this.w && i < a + r - EPS; i++) {
				double h = up(i, j, rise, head);
				high = h <= most ? Math.max(high, h) : high;
			}
		}

		return high;
	}

	/** Whether there is something of it to stand on, no further than {@code drop} below somebody's feet. */
	public boolean bears(Place at, double px, double feet, double pz, double r, double drop) {
		double a = at.east(px - at.x, pz - at.z) + this.w / 2.0;
		double b = at.south(px - at.x, pz - at.z) + this.l / 2.0;
		double low = feet - at.y;
		double high = under(a, b, r, at.rise, Double.MAX_VALUE, low + 0.05);
		return low - high < drop;
	}

	/**
	 * How much of a step it leaves: {@code step} is changed. The body is as wide as {@code r} to each
	 * side, along the carriage. Whoever is inside already is held by nothing, and so gets out; see {@link #out}.
	 */
	public void stop(Place at, double px, double feet, double pz, double tall, double r, boolean ground, double[] step) {
		stop(at, px, pz, at, px, feet, pz, tall, r, ground, step);
	}

	/**
	 * The same of one that comes from {@code was} in the time of the step, when somebody stood at {@code wx, wz}. Whether they walk into it or
	 * it goes at them is one and the same: its end pushes them along as far as it goes, and off the track as a plough does, and never runs them over.
	 */
	public void stop(Place was, double wx, double wz, Place at, double px, double feet, double pz, double tall, double r, boolean ground, double[] step) {
		double dx = px - at.x;
		double dz = pz - at.z;
		double far = (this.w + this.l) / 2.0 + r + Math.abs(step[0]) + Math.abs(step[2]) + Math.hypot(at.x - was.x, at.z - was.z);
		double lean = Math.abs(at.rise) * this.l / 2;
		double low = feet - at.y;
		double head = low + tall;

		if (Math.abs(dx) > far || Math.abs(dz) > far || low + Math.min(0, step[1]) > this.top + lean + EPS || head + Math.max(0, step[1]) < -lean) {
			return;
		}

		double a = was.east(wx - was.x, wz - was.z) + this.w / 2.0;
		double b = was.south(wx - was.x, wz - was.z) + this.l / 2.0;

		if (!at.equals(was) && under(a, b, r, at.rise, head, Double.MAX_VALUE) > low + EPS) {
			// Inside it before it went.
			stop(at, px, feet, pz, tall, r, ground, step);
			return;
		}

		double east = at.east(dx + step[0], dz + step[2]) + this.w / 2.0 - a;
		double south = at.south(dx + step[0], dz + step[2]) + this.l / 2.0 - b;
		double down = step[1];

		if (down < 0) {
			double floor = under(a, b, r, at.rise, head, low + EPS);

			if (floor - low > down) {
				down = Math.min(0, floor - low);
				ground = true;
			}
		}

		if (under(a, b, r, at.rise, head, Double.MAX_VALUE) > low + Math.max(0, down) + EPS) {
			step[1] = down;
			out(at, a, b, r, east, south, step);
			return;
		}

		double[] way = slide(a, b, low + Math.max(0, down), r, at.rise, head, east, south);

		if (ground && down <= 0 && (way[0] != east || way[1] != south)) {
			// Up a low edge, as onto a slab.
			double edge = low;

			for (double part = 1; part > 0.1; part -= 0.25) {
				edge = Math.max(edge, under(a + east * part, b + south * part, r, at.rise, head, low + STEP));
			}

			if (edge > low + EPS) {
				double[] higher = slide(a, b, edge, r, at.rise, head, east, south);

				if (higher[0] * higher[0] + higher[1] * higher[1] > way[0] * way[0] + way[1] * way[1] + EPS) {
					way = higher;
					down = edge - low;
				}
			}
		}

		double own = at.south(at.x - was.x, at.z - was.z);
		double pushed = way[1] - south;

		if (pushed * own > 0) {
			// The way they walk already, or else the shorter one: against it they would be held in balance, and taken along for good.
			double side = Math.abs(way[0]) > 0.05 ? Math.signum(way[0]) : a < this.w / 2.0 ? -1 : 1;
			double free = this.w / 2.0 + r - side * (a - this.w / 2.0);
			double aside = Math.clamp(Math.min(Math.abs(pushed), Math.abs(own)) / PLOUGH, 0, Math.max(0, free));
			way[0] = east(a, b + way[1], low + Math.max(0, down), r, at.rise, head, way[0] + side * aside);
		}

		step[1] = down;

		if (way[0] != east || way[1] != south) {
			double e = a + way[0] - this.w / 2.0;
			double o = b + way[1] - this.l / 2.0;
			step[0] = e * at.cos - o * at.sin - dx;
			step[2] = e * at.sin + o * at.cos - dz;
		}
	}

	/** Whoever is a little way inside, as beside a train that goes into a bend, is moved out; further in they walk as they like. */
	private void out(Place at, double a, double b, double r, double east, double south, double[] step) {
		double[] ways = {-(a + r), this.w - (a - r), -(b + r), this.l - (b - r)};
		int least = 0;

		for (int i = 1; i < 4; i++) {
			least = Math.abs(ways[i]) < Math.abs(ways[least]) ? i : least;
		}

		if (Math.abs(ways[least]) > SHALLOW) {
			return;
		}

		double push = Math.copySign(Math.min(PUSH, Math.abs(ways[least])), ways[least]);

		if (least < 2) {
			east = push > 0 ? Math.max(east, push) : Math.min(east, push);
		} else {
			south = push > 0 ? Math.max(south, push) : Math.min(south, push);
		}

		step[0] = east * at.cos - south * at.sin;
		step[2] = east * at.sin + south * at.cos;
	}

	/** Along the longer way first, as the game does. */
	private double[] slide(double a, double b, double low, double r, double rise, double head, double east, double south) {
		if (Math.abs(east) >= Math.abs(south)) {
			east = east(a, b, low, r, rise, head, east);
			south = south(a + east, b, low, r, rise, head, south);
		} else {
			south = south(a, b, low, r, rise, head, south);
			east = east(a, b + south, low, r, rise, head, east);
		}

		return new double[] {east, south};
	}

	private double east(double a, double b, double low, double r, double rise, double head, double way) {
		for (int j = Math.max(0, (int) Math.floor(b - r + EPS)); j < this.l && j < b + r - EPS; j++) {
			for (int i = 0; i < this.w; i++) {
				if (up(i, j, rise, head) > low + EPS) {
					way = stop(way, i - (a + r), a - r - (i + 1));
				}
			}
		}

		return way;
	}

	private double south(double a, double b, double low, double r, double rise, double head, double way) {
		for (int i = Math.max(0, (int) Math.floor(a - r + EPS)); i < this.w && i < a + r - EPS; i++) {
			for (int j = 0; j < this.l; j++) {
				if (up(i, j, rise, head) > low + EPS) {
					way = stop(way, j - (b + r), b - r - (j + 1));
				}
			}
		}

		return way;
	}

	/** A way along one axis before something that begins {@code ahead} of it or ends {@code behind} it; both below 0 when one is inside. */
	private static double stop(double way, double ahead, double behind) {
		if (way > 0 && ahead >= -EPS) {
			return Math.min(way, Math.max(0, ahead));
		}

		return way < 0 && behind >= -EPS ? Math.max(way, Math.min(0, -behind)) : way;
	}
}
