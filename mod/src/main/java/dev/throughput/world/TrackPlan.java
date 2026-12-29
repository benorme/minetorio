package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import org.jspecify.annotations.Nullable;

/**
 * The way track takes from an end of it to a point: which pieces, one after the other, go nearest to it, by the shortest
 * way that is free. Straight on, left and right are what can follow an end, as in the original. Looking can be spread
 * over several pictures; at any time {@link #best()} is the best found so far. Lengths are the core's, 256 to a tile.
 */
public final class TrackPlan {
	/** As much track as is laid with one click at most: eleven straight pieces, or four bends. */
	public static final int MOST = 22 * Layout.FX;
	/** Near enough: along straight track there is an end every two tiles, so none is nearer than one that is within this. */
	private static final int NEAR = Layout.FX;
	/** So much further it is looked, in two pieces' lengths, once a way with bends has come near enough: a straighter one may end as near. */
	private static final int LONGER = 4 * Layout.FX;
	/** A bend counts for a little more than its length, or a way would weave where it can go straight. */
	private static final int BEND = Layout.FX / 2;

	/** Where track ends: its place, and the way out of it in sixteenths of a turn. */
	public record End(int x, int z, int dir) {
		public End back() {
			return new End(this.x, this.z, this.dir + 8 & 15);
		}

		public double from(double px, double pz) {
			return Math.hypot(this.x - px, this.z - pz);
		}
	}

	/** One piece, laid from {@code from} to {@code to}; both ends point the way one goes. */
	public record Piece(int kind, int x, int z, int dir, End from, End to, int length) {
		public ChunkData.Rail rail() {
			End a = this.from.back();
			return new ChunkData.Rail(0, a.x, a.z, this.to.x, this.to.z, a.dir, this.to.dir, false, false, this.kind);
		}
	}

	/** Tells whether a piece can lie where it would. */
	public interface Room {
		boolean at(Piece p);
	}

	/** Kind and direction, both ends about the middle as x, z and the way out, and the length. As in the core's own table. */
	private static final int[][] SHAPES = {
			{Layout.RAIL_STRAIGHT, 0, 0, -256, 0, 0, 256, 8, 512},
			{Layout.RAIL_STRAIGHT, 2, -256, 256, 10, 256, -256, 2, 725},
			{Layout.RAIL_SLANT, 0, 256, 512, 7, -256, -512, 15, 1145},
			{Layout.RAIL_SLANT, 2, -256, 512, 9, 256, -512, 1, 1145},
			{Layout.RAIL_CURVE_A, 0, 0, 512, 8, -256, -768, 15, 1314},
			{Layout.RAIL_CURVE_A, 2, 0, 512, 8, 256, -768, 1, 1314},
			{Layout.RAIL_CURVE_B, 0, 256, 512, 7, -512, -512, 14, 1300},
			{Layout.RAIL_CURVE_B, 2, -256, 512, 9, 512, -512, 2, 1300},
	};
	/** By the way out of an end, what can follow it if that end were at nought. */
	private static final List<List<Piece>> NEXT = next();

	private static List<List<Piece>> next() {
		List<List<Piece>> all = new ArrayList<>();

		for (int i = 0; i < 16; i++) {
			all.add(new ArrayList<>());
		}

		for (int[] s : SHAPES) {
			// The same either way round: half of the directions say all.
			boolean even = s[0] == Layout.RAIL_STRAIGHT || s[0] == Layout.RAIL_SLANT;

			for (int quarter = 0; quarter < (even ? 2 : 4); quarter++) {
				End a = turned(s[2], s[3], s[4], quarter);
				End b = turned(s[5], s[6], s[7], quarter);
				int dir = s[1] + 4 * quarter;
				all.get(a.dir + 8 & 15).add(piece(s[0], dir, a, b, s[8]));
				all.get(b.dir + 8 & 15).add(piece(s[0], dir, b, a, s[8]));
			}
		}

		// Straight on before the bends: of two ways as good as each other the first is taken.
		all.forEach(l -> l.sort(Comparator.comparingInt(p -> bends(p) ? 1 : 0)));
		return all.stream().map(List::copyOf).toList();
	}

	private static End turned(int x, int z, int dir, int quarter) {
		for (int i = 0; i < quarter; i++) {
			int was = x;
			x = -z;
			z = was;
		}

		return new End(x, z, dir + 4 * quarter & 15);
	}

	private static Piece piece(int kind, int dir, End in, End out, int length) {
		return new Piece(kind, -in.x, -in.z, dir, new End(0, 0, in.dir + 8 & 15), new End(out.x - in.x, out.z - in.z, out.dir), length);
	}

	private static boolean bends(Piece p) {
		return p.kind == Layout.RAIL_CURVE_A || p.kind == Layout.RAIL_CURVE_B;
	}

	/** What can follow an end: straight on, and a bend to either side. */
	public static List<Piece> after(End e) {
		return NEXT.get(e.dir).stream().map(p -> new Piece(p.kind, p.x + e.x, p.z + e.z, p.dir, e, new End(p.to.x + e.x, p.to.z + e.z, p.to.dir), p.length)).toList();
	}

	/** Both ends of a straight piece that lies there. */
	public static List<End> ends(int x, int z, int dir) {
		int[] s = SHAPES[(dir & 3) == 0 ? 0 : 1];
		End a = turned(s[2], s[3], s[4], dir >> 2 & 1);
		End b = turned(s[5], s[6], s[7], dir >> 2 & 1);
		return List.of(new End(a.x + x, a.z + z, a.dir), new End(b.x + x, b.z + z, b.dir));
	}

	/** The straight piece that lies there. */
	public static Piece straight(int x, int z, int dir) {
		List<End> ends = ends(x, z, dir);
		return new Piece(Layout.RAIL_STRAIGHT, x, z, dir & 7, ends.getFirst().back(), ends.getLast(), SHAPES[(dir & 3) == 0 ? 0 : 1][8]);
	}

	/** An end that was reached: over which piece, from where, how long the track to it is, and what it counts for. */
	private record Step(End end, @Nullable Piece by, @Nullable Step before, int length, int way, double guess) {
	}

	private final double x;
	private final double z;
	private final int most;
	private final Room room;
	private final PriorityQueue<Step> open = new PriorityQueue<>(Comparator.comparingDouble(Step::guess).thenComparingInt(Step::length));
	private final Map<End, Integer> done = new HashMap<>();
	private @Nullable Step best;
	/** What a way may count for at most to be looked at still. */
	private double enough = Double.MAX_VALUE;
	private boolean over;

	/** From whichever of {@code from} is the better start, towards a point, over at most so much track. */
	public TrackPlan(List<End> from, double x, double z, int most, Room room) {
		this.x = x;
		this.z = z;
		this.most = most;
		this.room = room;

		for (End e : from) {
			Step s = new Step(e, null, null, 0, 0, e.from(x, z));
			this.open.add(s);

			if (this.best == null || worth(s) < worth(this.best)) {
				this.best = s;
			}
		}
	}

	/** The less the better: how far off the point it ends, and what its bends count for. Whoever points straight ahead gets it straight, even if a bend would end a hair nearer. */
	private double worth(Step s) {
		return s.end.from(this.x, this.z) + s.way - s.length;
	}

	/** Looks on, over at most so many ends. True once there is nothing better to be found. */
	public boolean look(int ends) {
		while (!this.over && ends-- > 0) {
			Step s = this.open.poll();

			if (s == null || s.guess > this.enough) {
				this.over = true;
			} else if (s.way < this.done.getOrDefault(s.end, Integer.MAX_VALUE) && (s.by == null || this.room.at(s.by))) {
				this.done.put(s.end, s.way);
				boolean near = s.end.from(this.x, this.z) <= NEAR;

				if (worth(s) < worth(this.best)) {
					this.best = s;
				}

				if (near && s.way == s.length) {
					this.over = true;
				} else if (near) {
					this.enough = Math.min(this.enough, s.guess + LONGER);
				} else {
					for (Piece p : after(s.end)) {
						int way = s.way + p.length + (bends(p) ? BEND : 0);

						if (s.length + p.length <= this.most && way < this.done.getOrDefault(p.to, Integer.MAX_VALUE)) {
							this.open.add(new Step(p.to, p, s, s.length + p.length, way, way + p.to.from(this.x, this.z)));
						}
					}
				}
			}
		}

		return this.over;
	}

	/** The pieces of the best way found, in the order they are laid; none if the point is no nearer than where it starts. */
	public List<Piece> best() {
		Deque<Piece> way = new ArrayDeque<>();

		for (Step s = this.best; s != null && s.by != null; s = s.before) {
			way.addFirst(s.by);
		}

		return List.copyOf(way);
	}
}
