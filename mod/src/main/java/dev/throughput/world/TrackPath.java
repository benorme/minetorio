package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.IntStream;
import org.jspecify.annotations.Nullable;

/**
 * The line a piece of track follows between its two ends, in tiles. It leaves
 * each end in that end's direction, which the core gives, so every kind of
 * piece is the same curve with different ends.
 */
public final class TrackPath {
	private static final int STEPS = 32;
	/** How high elevated track lies, in tiles. */
	public static final double RAISED = 3;
	/** What the directions between the main and the diagonal ones are off the nearest main one: a slope of one in two, which a half diagonal has. */
	private static final double ODD = Math.atan(0.5);
	/** How far the handles reach, in parts of the way from end to end: at a main or diagonal end, and at one between. */
	private static final double EVEN_REACH = 0.24;
	private static final double ODD_REACH = 0.43;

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
		double apart = Math.hypot(bx - ax, bz - az);
		double a = heading(r.aDir());
		double b = heading(r.bDir());
		double atA = apart * ((r.aDir() & 1) == 0 ? EVEN_REACH : ODD_REACH);
		double atB = apart * ((r.bDir() & 1) == 0 ? EVEN_REACH : ODD_REACH);
		// Directions point out of the piece; the handles go inwards.
		set(0, ax, az);
		set(1, ax - Math.sin(a) * atA, az + Math.cos(a) * atA);
		set(2, bx - Math.sin(b) * atB, bz + Math.cos(b) * atB);
		set(3, bx, bz);
		this.y0 = r.aHigh() ? RAISED : 0;
		this.y1 = r.bHigh() ? RAISED : 0;

		for (int i = 1; i <= STEPS; i++) {
			this.along[i] = this.along[i - 1] + Math.hypot(point(this.px, i / (double) STEPS) - point(this.px, (i - 1) / (double) STEPS),
					point(this.pz, i / (double) STEPS) - point(this.pz, (i - 1) / (double) STEPS));
		}
	}

	/** Of one of the sixteen directions, in radians clockwise from north. */
	public static double heading(int dir) {
		return (dir >> 2) * Math.PI / 2 + switch (dir & 3) {
		case 1 -> ODD;
		case 2 -> Math.PI / 4;
		case 3 -> Math.PI / 2 - ODD;
		default -> 0;
		};
	}

	/**
	 * How high a ramp is, of 1, so far along it, of 1: it eases in for a quarter of
	 * the way, climbs evenly for half, and eases out.
	 */
	public static double ramp(double t) {
		return t < 0.25 ? t * t * 8 / 3 : t < 0.75 ? (4 * t - 0.5) / 3 : 1 - (1 - t) * (1 - t) * 8 / 3;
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
		double way = Math.clamp(distance / length(), 0, 1);
		double up = this.y1 >= this.y0 ? ramp(way) : 1 - ramp(1 - way);
		double y = this.y0 + (this.y1 - this.y0) * up;
		return new At(point(this.px, t), y, point(this.pz, t), Math.atan2(slope(this.px, t), -slope(this.pz, t)));
	}

	/** A kind of piece: from its first end to its second, in the core's units, and where on its tile the first one is. */
	private record Shape(int x, int z, int fx, int fz, int aDir, int bDir) {
	}

	/** The tiles each shape lies on, x and z from the tile of its first end. There are some fifty shapes. */
	private static final Map<Shape, int[]> UNDER = new ConcurrentHashMap<>();

	private static int[] under(Shape s) {
		TrackPath path = new TrackPath(new ChunkData.Rail(0, s.fx, s.fz, s.fx + s.x, s.fz + s.z, s.aDir, s.bDir, false, false, 0));
		Set<Long> found = new LinkedHashSet<>();

		for (double d = 0; d <= path.length(); d += 0.25) {
			At p = path.at(d);

			for (double side = -0.95; side <= 0.96; side += 0.475) {
				int x = (int) Math.floor(p.x + Math.cos(p.angle) * side);
				int z = (int) Math.floor(p.z + Math.sin(p.angle) * side);
				found.add((long) x << 32 | z & 0xFFFFFFFFL);
			}
		}

		return found.stream().flatMapToInt(at -> IntStream.of((int) (at >> 32), (int) (long) at)).toArray();
	}

	/** From the tile of its first end. */
	private static int[] under(ChunkData.Rail r) {
		return UNDER.computeIfAbsent(new Shape(r.bx() - r.ax(), r.bz() - r.az(), r.ax() & Layout.FX - 1, r.az() & Layout.FX - 1, r.aDir(), r.bDir()), TrackPath::under);
	}

	/** Every tile a piece lies on, x and z in turn. */
	public static int[] tiles(ChunkData.Rail r) {
		int[] out = under(r).clone();

		for (int i = 0; i < out.length; i += 2) {
			out[i] += Math.floorDiv(r.ax(), Layout.FX);
			out[i + 1] += Math.floorDiv(r.az(), Layout.FX);
		}

		return out;
	}

	/** The piece of track, of those given, that lies on or over a tile, or null. */
	public static ChunkData.@Nullable Rail on(ChunkData.Rail[] rails, int x, int z) {
		for (ChunkData.Rail r : rails) {
			int[] under = under(r);
			int dx = x - Math.floorDiv(r.ax(), Layout.FX);
			int dz = z - Math.floorDiv(r.az(), Layout.FX);

			for (int i = 0; i < under.length; i += 2) {
				if (under[i] == dx && under[i + 1] == dz) {
					return r;
				}
			}
		}

		return null;
	}

	/** Marks every tile of a sim chunk that a piece of track, two tiles wide, lies on. */
	public static void mark(boolean[] tiles, ChunkData.Rail r, int cx, int cz) {
		int[] under = under(r);
		int x0 = Math.floorDiv(r.ax(), Layout.FX);
		int z0 = Math.floorDiv(r.az(), Layout.FX);

		for (int i = 0; i < under.length; i += 2) {
			int x = x0 + under[i];
			int z = z0 + under[i + 1];

			if (x >> 5 == cx && z >> 5 == cz) {
				tiles[ChunkData.index(x, z)] = true;
			}
		}
	}
}
